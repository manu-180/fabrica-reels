import json
import math
import os

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

from .tiempo import lim, suave

"""Personas con esqueleto. Un movimiento capturado se guarda como giros en el mundo respecto de la pose de descanso, así el
mismo gesto sirve para cualquier esqueleto: el realista, el anime o uno armado con bloques."""

AQUI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'personajes')


# ---- cuaterniones en lote: (..., 4) con w primero ----
def qm(a, b):
    aw, ax, ay, az = np.moveaxis(np.asarray(a), -1, 0)
    bw, bx, by, bz = np.moveaxis(np.asarray(b), -1, 0)
    return np.stack([aw * bw - ax * bx - ay * by - az * bz, aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw], -1)


def qi(a):
    return np.asarray(a) * np.array([1.0, -1, -1, -1])


def qv(q, v):
    q, v = np.asarray(q), np.asarray(v, float)
    u = q[..., 1:]
    t = 2 * np.cross(u, np.broadcast_to(v, u.shape[:-1] + (3,)))
    return v + q[..., :1] * t + np.cross(u, t)


def qn(q):
    return q / np.linalg.norm(q, axis=-1, keepdims=True)


def qmez(a, b, k):
    """Mezcla corta y normalizada; alcanza para cuadros vecinos y fundidos de medio segundo."""
    k = np.asarray(k)[..., None] if np.ndim(k) else k
    s = np.where((a * b).sum(-1, keepdims=True) < 0, -1.0, 1.0)
    return qn(a * (1 - k) + b * s * k)


def qeje(eje, ang):
    ang = np.asarray(ang, float)
    e = np.asarray(eje, float)
    return np.concatenate([np.cos(ang / 2)[..., None], np.sin(ang / 2)[..., None] * e], -1)


def qentre(a, b):
    a, b = Vector(a).normalized(), Vector(b).normalized()
    return np.array(tuple(a.rotation_difference(b)))


class Movimiento:
    _cache = {}

    def __new__(cls, nombre):
        if nombre not in cls._cache:
            m = super().__new__(cls)
            d = np.load(os.path.join(AQUI, 'mov', nombre + '.npz'))
            q = d['q'].astype(np.float64)
            m.q, m.p, m.fps = qn(q), d['p'].astype(np.float64), float(d['fps'])
            m.nombres = {str(n): i for i, n in enumerate(d['nombres'])}
            m.dirs = d['dirs']
            m.n = len(q)
            m.dur = (m.n - 1) / m.fps
            cls._cache[nombre] = m
        return cls._cache[nombre]

    def en(self, t, vuelta=True):
        """Giros y cadera en los tiempos `t` del clip (s). Fuera del clip va y vuelve, sin saltos."""
        f = np.asarray(t, float) * self.fps
        u = self.n - 1
        f = np.abs((f + u) % (2 * u) - u) if vuelta else np.clip(f, 0, u)
        i = np.minimum(f.astype(int), u - 1)
        k = f - i
        q = qmez(self.q[i], self.q[i + 1], np.repeat(k[:, None], self.q.shape[1], 1))
        return q, self.p[i] * (1 - k[:, None]) + self.p[i + 1] * k[:, None]


VISEMAS = {'a': 'aa', 'á': 'aa', 'e': 'E', 'é': 'E', 'i': 'I', 'í': 'I', 'y': 'I', 'o': 'O', 'ó': 'O', 'u': 'U', 'ú': 'U', 'w': 'U', 'm': 'PP', 'b': 'PP', 'p': 'PP', 'v': 'PP', 'f': 'FF', 's': 'SS', 'z': 'SS', 'c': 'SS', 'x': 'SS'}


def silabeo(palabras):
    """De las palabras con tiempo a formas de boca: [(t, forma)]."""
    r = []
    for p in palabras:
        ls = [VISEMAS[l] for l in p['texto'].lower() if l in VISEMAS]
        if not ls:
            continue
        a, b = p['inicio_s'], p['fin_s']
        pesos = [1.0 if v in ('aa', 'E', 'I', 'O', 'U') else 0.45 for v in ls]
        t = a
        for v, k in zip(ls, pesos):
            r.append((t, v))
            t += (b - a) * k / sum(pesos)
        r.append((b, None))
    limpio = []
    for t, v in r:
        if limpio and limpio[-1][1] is None and t - limpio[-1][0] < 0.09:
            limpio.pop()
        limpio.append((t, v))
    return limpio


class Persona:
    """Un cuerpo con esqueleto. Las órdenes se acumulan y `hornear` las resuelve todas juntas."""

    def __init__(self, mundo, carpeta, padre=None, nombre='persona', alto=None):
        self.w, self.ctx = mundo, mundo.ctx
        self.dir = os.path.join(AQUI, carpeta)
        self.info = json.load(open(os.path.join(self.dir, 'persona.json'), encoding='utf8'))
        with bpy.data.libraries.load(os.path.join(self.dir, 'persona.blend')) as (a, b):
            b.objects = [n for n in a.objects if n != 'Icosphere']
        self.raiz = self.ctx.vacio(nombre, padre)
        self.arm = next(o for o in b.objects if o.type == 'ARMATURE')
        self.mallas = [o for o in b.objects if o.type == 'MESH']
        for o in b.objects:
            self.ctx.col.objects.link(o)
            o.parent = self.raiz
        for o in self.mallas:
            for m in o.modifiers:
                if m.type == 'ARMATURE':
                    m.object = self.arm
        self.k = (alto / self.info['alto']) if alto else 1.0
        self.raiz.scale = (self.k,) * 3
        self.clips, self.miradas, self.gestos, self.boca, self.manos, self.punos, self.agarres = [], [], [], [], [], {}, {}
        self.cuando, self.corridas = {}, []
        self.pasos = []
        self.lugar = (0.0, 0.0, 0.0, 0.0)
        self.fase = self.ctx.rnd.uniform(0, 9)
        self.huesos = self.info['huesos']
        self.grupos = self.info.get('gestos')
        if self.grupos is not None:
            self.GESTOS, self.BOCA, self.PARPADO = self.GESTOS_VRM, self.BOCA_VRM, ('Blink',)

    # ---- órdenes ----
    def en(self, x=0.0, y=0.0, giro=0.0, z=0.0):
        self.lugar = (x, y, z, giro)
        self.raiz.location = (x, y, z)
        self.raiz.rotation_euler = (0, 0, math.radians(giro))
        return self

    def hace(self, t, clip, desde=0.0, vel=1.0, mezcla=0.45, vuelta=True):
        """Desde `t` actúa el movimiento `clip`, arrancando en su segundo `desde`."""
        self.clips.append((t, Movimiento(clip), desde, vel, mezcla, vuelta))
        return self

    def mira(self, t, punto, fuerza=1.0, dur=0.35):
        """Desde `t` busca un punto del mundo con la cabeza y los ojos; `None` lo suelta."""
        self.miradas.append((t, punto, fuerza if punto is not None else 0.0, dur))
        return self

    def cara(self, t, gesto, fuerza=1.0, dur=0.22):
        self.gestos.append((t, gesto, fuerza, dur))
        return self

    def habla(self, palabras):
        self.boca += silabeo(palabras)
        return self

    def mano(self, lado, f, t0=-9.0, t1=99.0, dur=0.35, giro=None):
        """Lleva la mano ('i' o 'd') a un punto del mundo `f(t)` entre t0 y t1."""
        self.manos.append((lado, f if callable(f) else (lambda t, p=f: p), t0, t1, dur, giro))
        return self

    def cierra(self, lado, clip, seg, cuanto=1.0, pulgar=None, ventanas=None):
        """Los dedos de esa mano quedan como en el segundo `seg` de `clip`, haga lo que haga el resto del cuerpo.
        `ventanas`: [[desde, hasta]] en que la mano está tomada; sin eso, siempre."""
        self.cuando[lado] = ventanas
        self.punos[lado] = (Movimiento(clip), seg, [cuanto if pulgar is None else pulgar] + [cuanto] * 4)
        return self

    def muestra(self, t0, t1, punto, camara, lado='d', dur=0.42, ladeo=0.0):
        """Le enseña a la cámara lo que sostiene: lleva el objeto a `punto` y lo pone de frente. Va después de `sostiene`."""
        g = math.radians(self.lugar[3])
        f = punto if callable(punto) else (lambda t: punto)

        def frente(t):
            y = (Vector(f(t)) - Vector(camara(t))).normalized()
            z = (Vector((0, 0, 1)) - y * y.z).normalized()
            z = Quaternion(y, math.radians(ladeo)) @ z
            return Matrix((y.cross(z), y, z)).transposed().to_quaternion() @ self.agarres[lado][0].inverted()

        def donde(t):
            return tuple(Vector(f(t)) - frente(t) @ self.agarres[lado][1] * self.k)

        def giro(t):
            return np.array(tuple(Quaternion((0, 0, 1), -g) @ frente(t)))
        return self.mano(lado, donde, t0, t1, dur, giro)

    # ---- esqueleto ----
    def _reposo(self):
        ad = self.arm.data.bones
        self.orden = [b.name for b in ad]
        listo, orden = set(), []
        while len(orden) < len(ad):
            for b in ad:
                if b.name not in listo and (b.parent is None or b.parent.name in listo):
                    orden.append(b.name)
                    listo.add(b.name)
        self.orden = orden
        self.R = {b.name: np.array(tuple(b.matrix_local.to_quaternion())) for b in ad}
        self.H = {b.name: np.array(tuple(b.head_local)) for b in ad}
        self.P = {b.name: (b.parent.name if b.parent else None) for b in ad}
        self.de = {v: k for k, v in self.huesos.items()}

    HIJO = {'cadera': 'col0', 'col0': 'col1', 'col1': 'col2', 'col2': 'cuello', 'cuello': 'cabeza'}
    for _s in 'id':
        HIJO.update({f'clav_{_s}': f'brazo_{_s}', f'brazo_{_s}': f'ante_{_s}', f'ante_{_s}': f'mano_{_s}', f'mano_{_s}': f'd20_{_s}', f'muslo_{_s}': f'pant_{_s}', f'pant_{_s}': f'pie_{_s}', f'pie_{_s}': f'punta_{_s}'})
        for _f in range(5):
            HIJO.update({f'd{_f}0_{_s}': f'd{_f}1_{_s}', f'd{_f}1_{_s}': f'd{_f}2_{_s}'})

    def _direccion(self, k):
        h = self.HIJO.get(k)
        if h in self.huesos and k in self.huesos:
            v = self.H[self.huesos[h]] - self.H[self.huesos[k]]
            if np.linalg.norm(v) > 1e-4:
                return v / np.linalg.norm(v)
        return None

    def _cinematica(self, W, base):
        """Posición de la cabeza de cada hueso a partir de los giros en el mundo del esqueleto."""
        X = {}
        for b in self.orden:
            p = self.P[b]
            X[b] = base.get(b) if b in base else (np.broadcast_to(self.H[b], (len(W[b]), 3)) if p is None else X[p] + qv(W[p], qv(qi(self.R[p]), self.H[b] - self.H[p])))
        return X

    def _abrir_manos(self, D, col, dirs):
        """Un dedo solo levantado, con el dorso hacia la cámara, se lee como un insulto: los otros tres lo acompañan y la mano queda
        abierta. Los puños no se tocan: para contar, el dedo tiene que estar estirado."""
        for s in 'id':
            ks = [[f'd{f}{j}_{s}' for j in range(3)] for f in range(1, 5)]
            if f'mano_{s}' not in col or any(k not in col for f in ks for k in f):
                continue
            palma = D[:, col[f'mano_{s}']].copy()
            r = np.stack([np.stack([qm(qi(palma), D[:, col[k]]) for k in f], 1) for f in ks], 1)
            recta = dirs[col[f'mano_{s}']]
            e = np.stack([(qv(r[:, f, 1], dirs[col[ks[f][1]]]) * recta).sum(-1) for f in range(4)], 1)
            guia = e.argmax(1)
            orden = np.sort(e, 1)
            a, b = np.clip((orden[:, 3] - orden[:, 2] - 0.12) / 0.3, 0, 1), np.clip((orden[:, 3] - 0.1) / 0.3, 0, 1)
            solo = a * a * (3 - 2 * a) * b * b * (3 - 2 * b)
            sigue = r[np.arange(len(D)), guia]
            for f in range(4):
                k = solo * np.array([0.0, 0.85, 0.72, 0.62])[np.abs(guia - f)]
                for j in range(3):
                    D[:, col[ks[f][j]]] = qm(palma, qmez(r[:, f, j], sigue[:, j], k))

    def resolver(self, medir=False):
        """Giros en el mundo y posición de cada hueso, sin escribir nada en la escena. Para medir no hacen falta el pelo ni los ojos."""
        self._reposo()
        c = self.ctx
        ts = np.array(c.de_a)
        n = len(ts)
        clips = sorted(self.clips, key=lambda x: x[0]) or [(0.0, Movimiento('m_idle_breathe_01'), 0.0, 1.0, 0.0, True)]
        ref = self.ref = clips[0][1]
        nom = list(ref.nombres)
        D, p = None, None
        for t0, m, desde, vel, mez, vuelta in clips:
            q, pos = m.en(np.maximum(0, ts - t0) * vel + desde, vuelta)
            q = q[:, [m.nombres[x] for x in nom]]
            if D is None:
                D, p = q, pos
                continue
            k = np.array([suave(lim((t - t0) / max(1e-3, mez))) for t in ts])
            D = qmez(D, q, np.repeat(k[:, None], q.shape[1], 1))
            p = p * (1 - k[:, None]) + pos * k[:, None]
        for a, b, v in self.corridas:
            p[(ts >= a - 1e-4) & (ts < b - 1e-4)] += np.asarray(v) / self.H[self.huesos['cadera']][2]
        col = {x: i for i, x in enumerate(nom)}
        self._abrir_manos(D, col, ref.dirs)
        for lado, (m, seg, cierre) in self.punos.items():
            q = m.en(np.array([seg]))[0][0]
            palma = qi(q[m.nombres[f'mano_{lado}']])
            v = self.cuando.get(lado)
            si = np.ones(n, bool) if v is None else np.any([(ts >= a - 1e-4) & (ts < b - 1e-4) for a, b in v], axis=0)
            for k in nom:
                if k[0] == 'd' and k[-1] == lado and k[1].isdigit():
                    D[si, col[k]] = qm(D[:, col[f'mano_{lado}']], qmez(np.array([1.0, 0, 0, 0]), qm(palma, q[m.nombres[k]]), cierre[int(k[1])]))[si]
        # Un gesto capturado con otro cuerpo se corrige con la diferencia de pose de descanso entre los dos.
        A = {}
        for k, b in self.huesos.items():
            v = self._direccion(k)
            A[k] = qentre(v, ref.dirs[col[k]]) if v is not None and k in col else np.array([1.0, 0, 0, 0])
        for k in self.huesos:
            if k.startswith('d') and k[2] == '2':
                A[k] = A.get(k[0:2] + '1' + k[3:], A[k])
        W = {}
        for b in self.orden:
            k = self.de.get(b)
            pa = self.P[b]
            if k in col:
                W[b] = qm(D[:, col[k]], np.broadcast_to(qm(A[k], self.R[b]), (n, 4)))
            else:
                L = self.R[b] if pa is None else qm(qi(self.R[pa]), self.R[b])
                W[b] = np.broadcast_to(L, (n, 4)).copy() if pa is None else qm(W[pa], np.broadcast_to(L, (n, 4)))
        cad = self.huesos['cadera']
        base = {cad: p * self.H[cad][2]}
        self._mirar(W, base, ts)
        for m in self.manos:
            self._alcanzar(W, base, ts, *m)
        if not medir:
            self._girar_ojos(W)
            self._colgar(W, base, ts)
        X = self._cinematica(W, base)
        self.W, self.X = W, X
        return ts, W, X, base

    def hornear(self):
        c = self.ctx
        ts, W, X, base = self.resolver()
        n = len(ts)
        cad = self.huesos['cadera']
        ad = self.arm
        for b in self.orden:
            pa = self.P[b]
            L = self.R[b] if pa is None else qm(qi(self.R[pa]), self.R[b])
            q = qm(qi(L), W[b] if pa is None else qm(qi(W[pa]), W[b]))
            s = np.cumprod(np.where((q[1:] * q[:-1]).sum(-1) < 0, -1.0, 1.0))
            q[1:] *= s[:, None]
            if np.abs(q - np.array([1.0, 0, 0, 0])).max() < 1e-5:
                continue
            ad.pose.bones[b].rotation_mode = 'QUATERNION'
            for i in range(4):
                c._curva(ad, f'pose.bones["{b}"].rotation_quaternion', i, q[:, i])
        pa = self.P[cad]
        loc = qv(qi(np.broadcast_to(self.R[cad], (n, 4))), base[cad] - self.H[cad])
        for i in range(3):
            c._curva(ad, f'pose.bones["{cad}"].location', i, loc[:, i])
        self._gesticular(ts)
        return self

    def _al_mundo(self, v):
        x, y, z, g = self.lugar
        q = qeje((0, 0, 1), math.radians(g))
        return qv(q, np.asarray(v) * self.k) + np.array([x, y, z])

    def _del_mundo(self, v):
        x, y, z, g = self.lugar
        q = qeje((0, 0, 1), -math.radians(g))
        return qv(q, np.asarray(v, float) - np.array([x, y, z])) / self.k

    def _mirar(self, W, base, ts):
        self.ojos = np.zeros((len(ts), 2))
        if not self.miradas:
            return
        X = self._cinematica(W, base)
        cab, cue = self.huesos['cabeza'], self.huesos['cuello']
        orden = sorted(self.miradas, key=lambda m: m[0])
        obj = np.zeros((len(ts), 3))
        peso = np.zeros(len(ts))
        for i, t in enumerate(ts):
            v, f = None, 0.0
            for t0, punto, fuerza, dur in orden:
                if t < t0 - 1e-6:
                    break
                k = suave(lim((t - t0) / max(1e-3, dur)))
                q = np.array(punto(t) if callable(punto) else punto) if punto is not None else v
                v = q if v is None else v * (1 - k) + q * k
                f = f * (1 - k) + fuerza * k
            if v is not None:
                obj[i] = self._del_mundo(v)
                peso[i] = f
        altura = np.array([0, 0, 0.09])
        f0 = qv(qm(W[cab], np.broadcast_to(qi(self.R[cab]), W[cab].shape)), np.array([0.0, -1.0, 0.0]))
        d = obj - (X[cab] + altura)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        yaw = lambda v: np.arctan2(v[:, 0], -v[:, 1])
        pit = lambda v: np.arcsin(np.clip(v[:, 2], -1, 1))
        dy = (yaw(d) - yaw(f0) + math.pi) % (2 * math.pi) - math.pi
        dp = pit(d) - pit(f0)
        ky, kp = np.clip(dy, -0.95, 0.95) * peso, np.clip(dp, -0.5, 0.5) * peso
        # La cabeza hace la mayor parte y los ojos completan: es lo que hace que parezca que mira y no que apunta.
        cy, cp = ky * 0.78, kp * 0.72
        self.ojos = np.stack([ky - cy, kp - cp], 1)
        for b, r in ((cue, 0.4), (cab, 1.0)):
            lado = np.stack([-np.cos(yaw(f0) + cy * r), -np.sin(yaw(f0) + cy * r), np.zeros(len(ts))], -1)
            g = qm(np.concatenate([np.cos(-cp * r / 2)[:, None], np.sin(-cp * r / 2)[:, None] * -lado], -1), qeje((0, 0, 1), cy * r))
            W[b] = qm(g, W[b])
        self._arrastrar(W, cab)

    def _girar_ojos(self, W):
        """En los modelos con hueso de ojo la mirada fina va ahí; los realistas la llevan en las formas de la cara."""
        cab = self.huesos['cabeza']
        for b in self.info.get('ojos') or []:
            if not b:
                continue
            giro = qm(W[cab], np.broadcast_to(qi(self.R[cab]), W[cab].shape))
            y = np.clip(self.ojos[:, 0], -0.22, 0.22)
            p = np.clip(self.ojos[:, 1], -0.14, 0.14)
            loc = qm(qeje((0, 0, 1), y), qeje((1, 0, 0), -p))
            W[b] = qm(qm(giro, loc), qm(qi(giro), W[b]))

    def _arrastrar(self, W, desde):
        """Los huesos sueltos que cuelgan de `desde` (pelo, mandíbula) lo siguen."""
        for b in self.orden:
            pa = self.P[b]
            if pa is None or self.de.get(b) or not self._cuelga(b, desde):
                continue
            W[b] = qm(W[pa], np.broadcast_to(qm(qi(self.R[pa]), self.R[b]), W[pa].shape))

    def _cuelga(self, b, de):
        p = self.P[b]
        while p:
            if p == de:
                return True
            p = self.P[p]
        return False

    def _alcanzar(self, W, base, ts, lado, f, t0, t1, dur, giro):
        hb, ha, hm = (self.huesos[f'{x}_{lado}'] for x in ('brazo', 'ante', 'mano'))
        X = self._cinematica(W, base)
        l1, l2 = np.linalg.norm(self.H[ha] - self.H[hb]), np.linalg.norm(self.H[hm] - self.H[ha])
        for i, t in enumerate(ts):
            k = suave(lim((t - t0) / dur)) * (1 - suave(lim((t - t1) / dur)))
            if k <= 0:
                continue
            a, codo, m = X[hb][i], X[ha][i], X[hm][i]
            obj = m * (1 - k) + self._del_mundo(f(t)) * k
            v = obj - a
            d = min(np.linalg.norm(v), (l1 + l2) * 0.998)
            v = v / np.linalg.norm(v)
            obj = a + v * d
            polo = codo - a - v * np.dot(codo - a, v)
            if np.linalg.norm(polo) < 1e-3:
                polo = np.array([0.0, 0.4, -1.0]) - v * np.dot([0.0, 0.4, -1.0], v)
            polo /= np.linalg.norm(polo)
            x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
            nuevo = a + v * x + polo * math.sqrt(max(0.0, l1 * l1 - x * x))
            g1 = qentre(codo - a, nuevo - a)
            W[hb][i] = qm(g1, W[hb][i])
            g2 = qentre(qv(g1, m - codo), obj - nuevo)
            W[ha][i] = qm(qm(g2, g1), W[ha][i])
            gm = qm(g2, g1)
            if giro is not None:
                q = giro(t) if callable(giro) else giro
                q = q if isinstance(q, np.ndarray) else np.array(tuple(q))
                meta = qm(q, self.R[hm])
                nueva = qmez(W[hm][i][None], meta[None], np.array([k]))[0]
                gm = qm(nueva, qi(W[hm][i]))
            for b in self.orden:
                if b == hm or self._cuelga(b, hm):
                    W[b][i] = qm(gm, W[b][i])
        for b in self.orden:
            pa = self.P[b]
            if not self.de.get(b) and self._cuelga(b, hb) and not self._cuelga(b, hm):
                W[b] = qm(W[pa], np.broadcast_to(qm(qi(self.R[pa]), self.R[b]), W[pa].shape))

    # Pelo y telas sueltas con inercia (el método de los modelos VRM).
    rigidez, freno, peso_pelo = 0.9, 0.42, 0.10

    def _colgar(self, W, base, ts):
        raices = self.info.get('colgantes') or []
        if not raices:
            return
        hijos = {}
        for b in self.orden:
            hijos.setdefault(self.P[b], []).append(b)
        cadenas = []

        def baja(b):
            cadenas.append(b)
            for h in hijos.get(b, []):
                baja(h)
        for r in raices:
            if r in self.R:
                baja(r)
        puntas = {}
        for b in cadenas:
            h = hijos.get(b)
            v = (self.H[h[0]] - self.H[b]) if h else np.array(tuple(self.arm.data.bones[b].tail_local)) - self.H[b]
            puntas[b] = v if np.linalg.norm(v) > 1e-4 else np.array([0, 0, -0.05])
        X = self._cinematica(W, base)
        dt = 1.0 / self.ctx.fps
        antes, ahora = {}, {}
        for i in range(len(ts)):
            if i and ts[i] == ts[i - 1]:
                for b in cadenas:
                    W[b][i] = W[b][i - 1]
                continue
            pos = {}
            for b in cadenas:
                pa = self.P[b]
                Wp = W[pa][i]
                ppa = pos.get(pa, X[pa][i])
                cab = ppa + qv(Wp, qv(qi(self.R[pa]), self.H[b] - self.H[pa]))
                pos[b] = cab
                libre = qm(Wp, qm(qi(self.R[pa]), self.R[b]))
                eje = qv(qi(self.R[b]), puntas[b])
                largo = np.linalg.norm(eje)
                meta = cab + qv(libre, eje)
                if b not in ahora:
                    ahora[b] = antes[b] = meta
                s = ahora[b] + (ahora[b] - antes[b]) * (1 - self.freno) + (meta - ahora[b]) * min(1.0, self.rigidez * dt * 14) + np.array([0, 0, -self.peso_pelo * dt * dt * 9.8 * 4])
                v = s - cab
                s = cab + v / np.linalg.norm(v) * largo
                antes[b], ahora[b] = ahora[b], s
                W[b][i] = qm(qentre(meta - cab, s - cab), libre)

    # ---- cara ----
    GESTOS = {
        'neutra': {},
        'sonrisa': {'AK_44_MouthSmileLeft': 0.75, 'AK_45_MouthSmileRight': 0.75, 'AK_07_CheekSquintLeft': 0.5, 'AK_08_CheekSquintRight': 0.5, 'AK_19_EyeSquintLeft': 0.25, 'AK_20_EyeSquintRight': 0.25, 'AK_03_BrowInnerUp': 0.15},
        'sorpresa': {'AK_03_BrowInnerUp': 0.9, 'AK_04_BrowOuterUpLeft': 0.8, 'AK_05_BrowOuterUpRight': 0.8, 'AK_21_EyeWideLeft': 0.7, 'AK_22_EyeWideRight': 0.7, 'AK_25_JawOpen': 0.25},
        'preocupa': {'AK_03_BrowInnerUp': 0.9, 'AK_30_MouthFrownLeft': 0.55, 'AK_31_MouthFrownRight': 0.55, 'AK_36_MouthPressLeft': 0.3, 'AK_37_MouthPressRight': 0.3},
        'enojo': {'AK_01_BrowDownLeft': 0.85, 'AK_02_BrowDownRight': 0.85, 'AK_19_EyeSquintLeft': 0.4, 'AK_20_EyeSquintRight': 0.4, 'AK_36_MouthPressLeft': 0.5, 'AK_37_MouthPressRight': 0.5},
        'alegria': {'AK_44_MouthSmileLeft': 1.0, 'AK_45_MouthSmileRight': 1.0, 'AK_07_CheekSquintLeft': 0.8, 'AK_08_CheekSquintRight': 0.8, 'AK_19_EyeSquintLeft': 0.45, 'AK_20_EyeSquintRight': 0.45, 'AK_25_JawOpen': 0.12, 'AK_03_BrowInnerUp': 0.3, 'AA_VI_12_I': 0.45},
        'duda': {'AK_04_BrowOuterUpLeft': 0.85, 'AK_02_BrowDownRight': 0.5, 'AK_31_MouthFrownRight': 0.3, 'AK_36_MouthPressLeft': 0.4},
    }
    PARPADO = ('AK_09_EyeBlinkLeft', 'AK_10_EyeBlinkRight')

    def abre_ojos(self, k=0.6):
        """En los estilos dibujados un ojo entrecerrado se lee cerrado: las sonrisas van sin apretar los párpados."""
        if self.grupos is None:
            ancho = ('AK_21_EyeWideLeft', 'AK_22_EyeWideRight')
            self.GESTOS = {g: {**{n: v for n, v in f.items() if 'EyeSquint' not in n}, **{n: max(k, f.get(n, 0)) for n in ancho}} for g, f in self.GESTOS.items()}

    EXPRESION = 1.45
    BOCA = {v: {f'AA_VI_{n}_{v}': k} for v, n, k in (('PP', '01', 0.9), ('FF', '02', 0.8), ('SS', '07', 0.7), ('aa', '10', 0.72), ('E', '11', 0.72), ('I', '12', 0.72), ('O', '13', 0.68), ('U', '14', 0.8))}

    GESTOS_VRM = {'neutra': {'ojo-abierto': 0.3}, 'sonrisa': {'Fun': 1.0, 'ojo-abierto': 0.4}, 'alegria': {'risa': 0.9, 'ceja-alegre': 0.8, 'ojo-abierto': 1.0}, 'sorpresa': {'Surprised': 0.9}, 'preocupa': {'Sorrow': 0.9}, 'enojo': {'Angry': 0.9}, 'duda': {'Angry': 0.35, 'Sorrow': 0.35}}
    # Los gestos armados del modelo cierran los ojos al reírse: para mirar a cámara contento van sólo la boca y las cejas.
    # El orden de las formas cambia entre el cuerpo de varón y el de mujer: se reconocen por el número del parpadeo.
    PIEZAS_VRM = {10: {'ceja-alegre': [(9, 1.0)], 'ojo-abierto': [(18, 1.0)], 'risa': [(26, 1.0)]},
                  12: {'ceja-alegre': [(7, 1.0)], 'ojo-abierto': [(19, 1.0)], 'risa': [(26, 1.0)]}}
    CALLA = {'AK_25_JawOpen': 1.0, 'AA_VI_12_I': 1.0, 'AK_44_MouthSmileLeft': 0.35, 'AK_45_MouthSmileRight': 0.35, 'A': 0.95, 'E': 0.95, 'risa': 0.9, 'Fun': 0.4, 'Surprised': 0.6}
    BOCA_VRM = {'PP': {}, 'FF': {'I': 0.35}, 'SS': {'I': 0.45}, 'aa': {'A': 0.85}, 'E': {'E': 0.8}, 'I': {'I': 0.8}, 'O': {'O': 0.85}, 'U': {'U': 0.85}}

    def _parpadeo(self, t):
        r = 0.0
        x = (t + self.fase) % 7.3
        for m in (0.9, 3.4, 3.72, 6.1):
            d = x - m
            # El primer cuadro es la portada: ahí no se parpadea.
            if t - d < 1.3:
                continue
            r = max(r, 1 - abs(d) / 0.07 if d < 0 else 1 - d / 0.13)
        return suave(lim(r))

    def _gesticular(self, ts):
        ks = [(o, o.data.shape_keys) for o in self.mallas if o.data.shape_keys]
        V = {}
        # Al hablar manda la palabra: la boca del gesto se retira y quedan los ojos, las cejas y la sonrisa de fondo.
        habla = np.zeros(len(ts))
        for j, (t0, v) in enumerate(self.boca):
            if v is not None:
                t1 = self.boca[j + 1][0] if j + 1 < len(self.boca) else t0 + 0.1
                habla = np.maximum(habla, np.array([suave(lim((t - t0 + 0.16) / 0.14)) * (1 - suave(lim((t - t1 - 0.04) / 0.18))) for t in ts]))

        def suma(nombre, v):
            V[nombre] = V.get(nombre, 0) + v
        orden = sorted(self.gestos, key=lambda g: g[0])
        for i, (t0, g, f, dur) in enumerate(orden):
            sube = np.array([suave(lim((t - t0) / dur)) for t in ts])
            if i + 1 < len(orden):
                t1, d1 = orden[i + 1][0], orden[i + 1][3]
                sube = sube * np.array([1 - suave(lim((t - t1) / d1)) for t in ts])
            for k, v in ({g: 1.0} if g[0] == '#' else self.GESTOS[g]).items():
                suma(k, sube * v * f * (1 - habla * self.CALLA.get(k, 0.0)))
        b = np.array([self._parpadeo(t) for t in ts])
        for k in self.PARPADO:
            V[k] = np.maximum(V.get(k, 0), b)
        if self.boca:
            formas = {}
            for j, (t0, v) in enumerate(self.boca):
                t1 = self.boca[j + 1][0] if j + 1 < len(self.boca) else t0 + 0.1
                if v is None:
                    continue
                # Cada forma entra un poco antes que su sonido y se pisa con la siguiente: la boca nunca va a saltos.
                a, z = t0 - 0.05, t1 + 0.03
                k = np.array([suave(lim((t - a) / 0.07)) * (1 - suave(lim((t - z + 0.05) / 0.08))) for t in ts])
                for s, p in self.BOCA[v].items():
                    formas[s] = np.maximum(formas.get(s, 0), k * p)
            for s, k in formas.items():
                suma(s, k)
        if self.grupos is None:
            self._mirada_ojos(suma)
        else:
            # Un ojo que sonríe ya está casi cerrado: el parpadeo encima lo hunde en la cara.
            V['Blink'] = V['Blink'] * (1 - np.clip(V.get('Joy', 0), 0, 1))
            sk = next(k for _, k in ks if len(k.key_blocks) > 20)
            G, V = V, {}
            piezas = self.PIEZAS_VRM[self.grupos['Blink'][0][0]]
            for g, v in G.items():
                for idx, peso in piezas.get(g) or ([(int(g[1:]), 1.0)] if g[0] == '#' else self.grupos.get(g, [])):
                    n = sk.key_blocks[idx + 1].name
                    V[n] = V.get(n, 0) + v * peso
        for o, sk in ks:
            for nombre, v in V.items():
                if nombre in sk.key_blocks:
                    tope = 1.0
                    if self.grupos is None and nombre.startswith('AK_') and 'Eye' not in nombre:
                        # Las formas de estos cuerpos son tímidas: a tamaño de celular una sonrisa al cien por cien ni se nota.
                        tope, v = 2.0, v * self.EXPRESION
                        sk.key_blocks[nombre].slider_max = tope
                    self.ctx._curva(sk, f'key_blocks["{nombre}"].value', 0, np.clip(v, 0, tope))

    def _mirada_ojos(self, suma):
        y, p = np.degrees(self.ojos[:, 0]) / 30, np.degrees(self.ojos[:, 1]) / 22
        for k, v in (('AK_15_EyeLookOutLeft', y), ('AK_14_EyeLookInRight', y), ('AK_13_EyeLookInLeft', -y), ('AK_16_EyeLookOutRight', -y), ('AK_17_EyeLookUpLeft', p), ('AK_18_EyeLookUpRight', p), ('AK_11_EyeLookDownLeft', -p), ('AK_12_EyeLookDownRight', -p)):
            suma(k, np.clip(v, 0, 1))

    # ---- objetos encima ----
    def lleva(self, obj, hueso, loc=(0, 0, 0), rot=(0, 0, 0)):
        """Cuelga un objeto de un hueso; `loc` y `rot` son los que tendría con el cuerpo en reposo, en metros del cuerpo."""
        b = self.arm.data.bones[self.huesos.get(hueso, hueso)]
        m = Euler(rot).to_matrix().to_4x4()
        m.translation = Vector(loc)
        obj.parent = self.arm
        obj.parent_type = 'BONE'
        obj.parent_bone = b.name
        obj.matrix_parent_inverse = Matrix()
        obj.matrix_basis = (b.matrix_local @ Matrix.Translation(Vector((0, b.length, 0)))).inverted() @ m
        return obj

    def sostiene(self, obj, lado='d', palma=0.112, alto=0.03, inclina=0.45, vuelco=0.0, corre=0.0):
        """Apoya un objeto parado (de pie en +Z, mirando a -Y, con el origen en su centro) en la palma. Medidas en metros del cuerpo."""
        self._reposo()
        h = lambda k: Vector(self.H[self.huesos[f'{k}_{lado}']])
        mu = h('mano')
        a = (h('d20') - mu).normalized()
        s = (h('d10') - h('d40'))
        s = (s - a * s.dot(a)).normalized()
        n = s.cross(a) if lado == 'd' else a.cross(s)
        arriba = (a + s * inclina).normalized()
        if vuelco:
            arriba = Quaternion(arriba.cross(n), -vuelco) @ arriba
        n = (n - arriba * n.dot(arriba)).normalized()
        y = -n
        self.agarres[lado] = (Matrix((y.cross(arriba), y, arriba)).transposed().to_quaternion(), a * palma + n * alto + s * corre, obj)
        self._prender(lado)
        return obj

    def _prender(self, lado):
        q, corre, obj = self.agarres[lado]
        hu = self.arm.data.bones[self.huesos[f'mano_{lado}']]
        obj.parent = self.arm
        obj.parent_type = 'BONE'
        obj.parent_bone = hu.name
        obj.matrix_parent_inverse = Matrix()
        m = Matrix.Translation(Vector(self.H[hu.name]) + corre) @ q.to_matrix().to_4x4()
        obj.matrix_basis = (hu.matrix_local @ Matrix.Translation(Vector((0, hu.length, 0)))).inverted() @ m

    def _piel(self, lado):
        """Puntos de la mano y la manga en reposo (cada vértice y el medio de cada arista) y cuánto los mueve cada hueso."""
        ks = [f'ante_{lado}', f'mano_{lado}'] + [f'd{f}{j}_{lado}' for f in range(5) for j in range(3)]
        ante, col = self.huesos[ks[0]], {}
        for b in self.orden:
            if b == ante or self._cuelga(b, ante):
                k = self.de.get(b)
                col[b] = ks.index(k) if k in ks else col[self.P[b]]
        V, K = [], []
        for o in self.mallas:
            g = {x.index: col[x.name] for x in o.vertex_groups if x.name in col}
            w = np.zeros((len(o.data.vertices), len(ks)))
            for v in o.data.vertices if g else ():
                for x in v.groups:
                    if x.group in g:
                        w[v.index, g[x.group]] += x.weight
            si = w.sum(1) > 0.5
            if not si.any():
                continue
            v = np.empty(len(w) * 3, np.float32)
            o.data.vertices.foreach_get('co', v)
            m = np.array(o.matrix_basis)
            v = v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
            e = np.empty(len(o.data.edges) * 2, np.int32)
            o.data.edges.foreach_get('vertices', e)
            e = e.reshape(-1, 2)
            e = e[si[e].all(1)]
            V += [v[si], v[e].mean(1)]
            K += [w[si], w[e].mean(1)]
        V, K = np.concatenate(V), np.concatenate(K)
        return V, K / K.sum(1, keepdims=True), ks

    def acomoda(self, lado, w, h, ventanas=None, borde=0.008):
        """Un teléfono de `w` por `h` apoyado de verdad: se adelanta hasta dejar atrás la palma y la manga, y cada dedo se cierra
        hasta tocarlo. Se mide sobre la piel de cada cuerpo: la misma pose, en otra mano, atraviesa la pantalla."""
        V, K, ks = self._piel(lado)
        gira = lambda q, v: qv(np.broadcast_to(q, (len(v), 4)), v)
        de = [K[:, 2 + f * 3:5 + f * 3].sum(1) for f in range(5)]
        fijo = np.max(de, 0) < 0.3
        hm = self.huesos[f'mano_{lado}']
        clip, seg, cs = self.punos[lado]
        q = clip.en(np.array([seg]))[0][0]
        palma, uno = qi(q[clip.nombres[f'mano_{lado}']]), np.array([1.0, 0, 0, 0])
        atras, frente = w * 0.0525, w * 0.0615

        def ajuste(k):
            v = self._direccion(k)
            return qentre(v, self.ref.dirs[self.ref.nombres[k]]) if v is not None else uno

        def dedo(f, c):
            si = de[f] >= 0.3
            r = K[si, 1:2] * (V[si] - self.H[hm])
            hs = [f'd{f}{j}_{lado}' for j in range(3)]
            p = self.H[self.huesos[hs[0]]] - self.H[hm]
            for j, k in enumerate(hs):
                g = qm(qi(ajuste(f'mano_{lado}')), qm(qmez(uno, qm(palma, q[clip.nombres[k]]), c), ajuste(hs[min(j, 1)])))
                r = r + K[si, 2 + f * 3 + j][:, None] * (p + gira(g, V[si] - self.H[self.huesos[k]]))
                if j < 2:
                    p = p + qv(g, self.H[self.huesos[hs[j + 1]]] - self.H[self.huesos[k]])
            return r / (K[si, 1] + de[f][si])[:, None]

        def local(p, corre):
            return (p - np.array(corre)) @ ejes

        def tapa(l, m=0.0):
            return (np.abs(l[:, 0]) < w / 2 + m) & (np.abs(l[:, 2]) < h / 2 + m)

        def choca(l):
            d = tapa(l) & (l[:, 1] < atras)
            return bool((d & ((l[:, 1] > -frente) | (tapa(l, -borde)))).any())

        for _ in range(2):
            ts, W, X, _b = self.resolver(medir=True)
            giro, corre, obj = self.agarres[lado]
            ejes = np.array(giro.to_matrix())
            cuando = [i for i, t in enumerate(ts) if ventanas is None or any(a <= t < b for a, b in ventanas)][::5]
            sobra = -9.0
            for i in cuando:
                p = 0
                for j, k in enumerate(ks):
                    b = self.huesos[k]
                    p = p + K[fijo, j][:, None] * (X[b][i] + gira(qm(W[b][i], qi(self.R[b])), V[fijo] - self.H[b]))
                l = local(gira(qi(qm(W[hm][i], qi(self.R[hm]))), p - X[hm][i]), corre)
                l = l[tapa(l, 0.002)]
                sobra = max(sobra, atras + 0.001 - l[:, 1].min()) if len(l) else sobra
            for f in range(1, 5):
                l = local(dedo(f, 0.0), corre)
                l = l[tapa(l, 0.002)]
                sobra = max(sobra, atras + 0.001 - l[:, 1].min()) if len(l) else sobra
            corre = corre - Vector(ejes[:, 1]) * sobra
            self.agarres[lado] = (giro, corre, obj)
            cierre = [0.0] * 5
            for f in range(1, 5):
                for c in np.arange(0.03, 0.8, 0.03):
                    if choca(local(dedo(f, c), corre)):
                        break
                    cierre[f] = float(c)
            sirven = []
            for c in np.arange(-0.4, 1.01, 0.05):
                l = local(dedo(0, c), corre)
                if not choca(l):
                    sirven.append((float(np.linalg.norm(np.maximum(np.abs(l) - np.array([w / 2, frente, h / 2]), 0), axis=1).min()), float(c)))
            cierre[0] = min(sirven)[1] if sirven else -0.4
            self.punos[lado] = (clip, seg, cierre)
        self._prender(lado)
        if hasattr(self, '_manos_previas'):
            del self._manos_previas
        return sobra, cierre, len(sirven)

    def contorno_cabeza(self):
        """Los puntos que pueden ser lo más alto de la persona, con pelo y gorro, desde el hueso de la cabeza y en reposo."""
        if not hasattr(self, '_arriba'):
            h = self.H[self.huesos['cabeza']]
            vs = []
            for o in self.mallas:
                v = np.empty(len(o.data.vertices) * 3, np.float32)
                o.data.vertices.foreach_get('co', v)
                m = np.array(o.matrix_basis)
                v = v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
                vs.append(v[(v[:, 2] > h[2] + 0.06) & (np.hypot(v[:, 0] - h[0], v[:, 1] - h[1]) < 0.34)])
            v = np.concatenate(vs)
            a = np.arange(16) / 16 * 2 * math.pi
            d = np.concatenate([np.stack([np.cos(a) * math.cos(e), np.sin(a) * math.cos(e), np.full(16, math.sin(e))], 1) for e in (0.5, 0.9, 1.25)] + [np.array([[0, 0, 1.0]])])
            self._arriba = v[np.unique((v @ d.T).argmax(0))] - h
        return self._arriba

    def punto(self, hueso, t, corre=(0, 0, 0)):
        """Dónde está un hueso en el momento t, en el mundo. Sirve después de `hornear`."""
        i = min(self.ctx.n - 1, max(0, int(round(t * self.ctx.fps))))
        b = self.huesos.get(hueso, hueso)
        v = self.X[b][i] + qv(qm(self.W[b][i], qi(self.R[b])), np.array(corre, float))
        return tuple(self._al_mundo(v))
