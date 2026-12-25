import json
import math
import os

import bpy
import numpy as np
from mathutils import Quaternion, Vector

from .. import color as C
from .. import formas as F
from .. import letras as L
from .. import materiales as M
from .. import pantallas as P
from .. import utileria as U
from ..base import poses
from ..gente import AQUI as PERSONAJES
from ..gente import Persona
from ..tiempo import lim, resorte, sale, suave5, tramo
from .comun import Base

"""Personas con esqueleto en plano de cine. La pieza dice quién actúa, qué hace y desde dónde se lo mira; el estilo
decide de qué están hechos, dónde están y cómo cae la luz."""

FONDOS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'fondos')


class Escenario(Base):
    fps = 24
    vista = dict(vista='AgX', contraste='AgX - Medium High Contrast', movimiento=0.45)
    post = dict(resplandor=0.10, umbral=0.8, vineta=0.18)
    LENTE = 50
    # Cuánto más atrás del personaje está el título, y cuánto se deja tapar por la cabeza: en negativo es el aire que le queda.
    HONDO, TAPA = 0.42, -0.014
    # Lo que la cabeza suma por arriba del cuerpo (sombrero, pelo parado, cubo) y la altura de lo que pisa.
    SOMBRERO, PISO = 0.0, 0.0
    AIRE = 0.300
    CORTE = 'corte'

    def armar(self):
        c = self.ctx
        self.es = es = c.conf['estaciones']
        for i, e in enumerate(es):
            e['i'], e['lado'] = i, 1 if i % 2 == 0 else -1
        self.letras_aparte = []
        self.planos = sorted(c.conf['planos'], key=lambda p: p['t'])
        self.solos = [s for a in c.conf['personas'] for s in (a.get('objeto') or {}).get('solo', [])]
        a = c.conf['personas'][0]
        self.GORRO = 0.05 if a.get('sombrero') else 0.0
        if a.get('sombrero'):
            self.SOMBRERO = 0.05
        alto = a.get('alto') or json.load(open(os.path.join(PERSONAJES, a['quien'], 'persona.json'), encoding='utf8'))['alto']
        self.coronilla = alto + a.get('z', 0.0) + self.PISO + self.SOMBRERO
        self.f_camara, cortes = self.trazar()
        if self.CORTE:
            for t in cortes:
                # El golpe del efecto cae 17 centésimas después de que arranca el soplido.
                c.sonido(t - 0.17, self.CORTE, c.conf.get('sonido', {}).get('corte', 0.5))
        self.ambiente()
        self.gente = [self.actor(k, a) for k, a in enumerate(c.conf['personas'])]
        for e in es:
            if e.get('texto'):
                self.titular(e)
        c.camara(self.f_camara, fstop=self.abertura(), cortes=cortes)
        self.final()

    def final(self):
        pass

    def abertura(self):
        """El diafragma de cada plano, si alguno lo pide: sólo el teléfono de cerca va con el fondo fuera de foco."""
        ps = [p for p in self.planos if p.get('fstop')]
        if not ps:
            return self.ctx.conf.get('fstop')
        return lambda t: next((p['fstop'] for p in reversed(ps) if t >= p['t'] - 1e-6), ps[0]['fstop'])

    # ---- cámara ----
    def toma(self, p):
        """De un plano escrito para personas (alto del cuadro en metros, centro y vuelta) a una pose de cámara."""
        l = p.get('lente', self.LENTE)
        d = p['alto'] * l / 36.0
        x, y = p.get('x', 0.0), p.get('y', 0.0)
        # Sin altura escrita, el plano se acomoda solo: la cabeza queda siempre a la misma distancia del borde de arriba.
        # `cae` apunta a un lugar del cuerpo por cuánto está debajo de la coronilla.
        z = p['z'] if 'z' in p else self.coronilla + p['cae'] if 'cae' in p else self.coronilla + p['alto'] * (p.get('aire', self.AIRE) - 0.5)
        a, b = math.radians(p.get('vuelta', 0.0)), math.radians(p.get('picado', 0.0))
        pos = (x + math.sin(a) * d * math.cos(b), y - math.cos(a) * d * math.cos(b), z + math.sin(b) * d)
        return dict(pos=pos, mira=(x, y, z), lente=l, giro=p.get('giro', 0.0))

    def trazar(self):
        tramos, cortes = [[]], []
        for p in self.planos:
            if p.get('corte'):
                cortes.append(p['t'])
                tramos.append([])
            tramos[-1].append((p['t'], self.toma(p)))
        fs = [(t[0][0], poses(t)) for t in tramos]

        def f(t):
            g = fs[0][1]
            for t0, h in fs:
                if t >= t0 - 1e-6:
                    g = h
            return g(t)
        return f, cortes

    # ---- elenco ----
    def actor(self, k, a):
        p = Persona(self, a['quien'], nombre=f'persona{k}', alto=a.get('alto'))
        p.en(a.get('x', 0.0), a.get('y', 0.0), a.get('giro', 0.0), a.get('z', 0.0) + self.PISO)
        self.vestir(p, a)
        for h in a.get('hace', []):
            p.hace(h[0], h[1], *h[2:])
        for m in a.get('mira', []):
            q = m[1]
            if q == 'camara':
                q = lambda t: self.f_camara(t)['pos']
            elif q == 'mano':
                q = None if 'objeto' not in a else self._mira_objeto(p, a)
            p.mira(m[0], q, *m[2:])
        for g in a.get('caras', []):
            p.cara(*g)
        if a.get('habla'):
            p.habla(self.ctx.conf.get('palabras', []))
        if a.get('dedos'):
            for lado, q in a['dedos'].items():
                p.cierra(lado, *q, ventanas=(a.get('objeto') or {}).get('ventanas'))
        if a.get('objeto'):
            self.objeto_en_mano(p, a)
        for m in a.get('muestra', []):
            u, v = m['en']
            # El punto se da en el cuadro (0 a 1): lo que importa es dónde lo ve el espectador, no los metros.
            def lugar(t, u=u, v=v, d=m.get('lejos', 0.42)):
                q = self.f_camara(t)
                o, r = self.rayo(q, u, v)
                cab = Vector((a.get('x', 0.0), a.get('y', 0.0), 1.4))
                eje = (Vector(q['mira']) - Vector(q['pos'])).normalized()
                k = ((cab - o).dot(eje) - d) / r.dot(eje)
                return o + r * k
            p.muestra(m['de'], m.get('hasta', 99), lugar, lambda t: self.f_camara(t)['pos'], m.get('mano', 'd'), m.get('dur', 0.42), m.get('ladeo', 0.0))
        for m in a.get('manos', []):
            p.mano(m['lado'], tuple(m['a']), m.get('de', -9), m.get('hasta', 99), m.get('dur', 0.35))
        o = a.get('objeto') or {}
        if a.get('muestra') and o.get('ventanas'):
            self.hacer_lugar(p, o['ventanas'])
        if p.agarres and a.get('dedos'):
            p.acomoda(o.get('mano', 'd'), o.get('alto', 0.158) * 0.486, o.get('alto', 0.158), o.get('ventanas'))
        p.hornear()
        return p

    def hacer_lugar(self, p, ventanas, u=0.57):
        """Mientras muestra algo, la cabeza va del otro lado del cuadro: hay gestos que hamacan el cuerpo y la dejaban atrás."""
        ts, _, X, _ = p.resolver(medir=True)
        for de, hasta in ventanas:
            corre = []
            for i in [i for i, t in enumerate(ts) if de <= t < hasta][::4]:
                q = self.f_camara(float(ts[i]))
                o, v = Vector(q['pos']), Vector(p._al_mundo(X[p.huesos['cabeza']][i]))
                eje = (Vector(q['mira']) - o).normalized()
                ancho = (v - o).dot(eje) * 36.0 / q['lente'] * self.ctx.ancho / self.ctx.alto
                corre.append(np.array(eje.cross(Vector((0, 0, 1))).normalized()) * (u - self.donde(q, v)[0]) * ancho)
            if corre:
                p.corridas.append((de, hasta, p._del_mundo(np.mean(corre, 0)) - p._del_mundo(np.zeros(3))))

    def _mira_objeto(self, p, a):
        lado = a['objeto'].get('mano', 'd')

        def f(t):
            i = min(self.ctx.n - 1, max(0, int(round(t * self.ctx.fps))))
            return self._mano_previa(p, lado)[i]
        return f

    def _mano_previa(self, p, lado):
        """Dónde va a estar la mano según el movimiento, para poder mirarla antes de hornear."""
        if not hasattr(p, '_manos_previas'):
            p._manos_previas = {}
        if lado not in p._manos_previas:
            q = Persona.__new__(Persona)
            q.__dict__.update({k: v for k, v in p.__dict__.items() if k != '_manos_previas'})
            q.miradas = []
            q.resolver(medir=True)
            b = q.huesos[f'mano_{lado}']
            p._manos_previas[lado] = [tuple(q._al_mundo(v)) for v in q.X[b]]
        return p._manos_previas[lado]

    def vestir(self, p, a):
        raise NotImplementedError

    def en_solo(self, t):
        return any(s['de'] - 1e-4 <= t < s['hasta'] - 1e-4 for s in self.solos)

    def telefono(self, o, lams, nombre):
        eje = self.ctx.vacio(nombre)
        tel = U.telefono(self, lams, 2.9, eje)
        esc = o.get('alto', 0.158) / 2.9
        tel.raiz.scale = (esc,) * 3
        tel.raiz.location = (0, 0, -o.get('alto', 0.158) / 2)
        for i, t in enumerate(o.get('cambia', [])):
            self.pasar(tel.p['pantalla'], i + 1, t, o.get('dur', 0.3))
        return eje, tel

    SOLO = (0.0, 0.0, 1.45)

    def telefono_solo(self, p, o, lams):
        """Plano de producto: la persona sale de escena y el teléfono queda parado solo, de frente a la cámara. En la mano, a
        este tamaño, los dedos y la ropa tapan lo que hay que leer."""
        c, ss = self.ctx, sorted(o['solo'], key=lambda s: s['de'])
        eje, _ = self.telefono(o, lams, 'solo')

        def pose(t):
            s = next((s for s in reversed(ss) if t >= s['de'] - 0.06), ss[0])
            # En el corte ya viene girando: arrancar quieto después de un corte se siente como un tropiezo.
            return s, 1 - sale(lim((t - s['de'] + 0.12) / 0.75), 4)

        def lugar(t):
            _, k = pose(t)
            return self.SOLO[0], self.SOLO[1], self.SOLO[2] - 0.022 * k

        def giro(t):
            s, k = pose(t)
            return math.radians(-6.0), math.radians(s.get('ladeo', 0.0)), math.radians(s['giro'] + s.get('desde', -40.0) * k)
        c.mover(eje, loc=lugar, rot=giro)
        c.mover(eje, visible=self.en_solo)
        c.mover(p.raiz, visible=lambda t: not self.en_solo(t))

    def objeto_en_mano(self, p, a):
        o = a['objeto']
        if o['que'] == 'telefono':
            lams = [self.lamina(x) for x in o['pantallas']]
            if o.get('solo'):
                self.telefono_solo(p, o, lams)
                if not o.get('ventanas'):
                    return
            eje, tel = self.telefono(o, lams, 'en-mano')
            p.sostiene(eje, o.get('mano', 'd'), **o.get('agarre', {}))
            if o.get('luz'):
                # Va diez centímetros adelante y de espaldas a la pantalla: pegada al vidrio lo blanquea y quema los dedos.
                l = M.lampara(self.ctx, 'AREA', (0, -0.10, 0), None, watts=o['luz'], color=o.get('tono_luz', (0.78, 0.88, 1.0)), tam=0.07, tam_y=0.14, padre=eje)
                l.rotation_euler = (math.radians(-90), 0, 0)
            if o.get('ventanas'):
                self.ctx.mover(eje, visible=lambda t: any(a - 1e-4 <= t < b - 1e-4 for a, b in o['ventanas']))
            p.telefono = tel

    def lamina(self, x):
        k, *a = x if isinstance(x, list) else [x]
        return getattr(P, k)(self.ctx, *a)

    # ---- título ----
    def letras_de(self, e):
        """Material del título y el de la palabra fuerte. El alfa sale de cada letra: así entran y salen de a una."""
        c = self.ctx
        if not hasattr(self, '_ml'):
            self._ml = [self._mat_letra(f'letra{i}', *q) for i, q in enumerate(self.tintas())]
        return self._ml

    def tintas(self):
        return [(C.lineal('#FFFFFF'), 1.0), (C.legible(self.ac, (0.02, 0.02, 0.02), 4.0), 1.0)]

    def _mat_letra(self, nombre, color, fuerza):
        m = M.Mat(self.ctx, nombre)
        x = m.n('MixShader')
        m.une(m.n('ObjectInfo').outputs['Alpha'], x.inputs[0])
        m.une(m.n('BsdfTransparent').outputs[0], x.inputs[1])
        m.une(m.emisor(color, fuerza), x.inputs[2])
        return m.cerrar(x.outputs[0], niebla=False)

    def estorbos(self, t):
        """Lo que el título no puede pisar en ese momento: el contorno de arriba de cada cabeza, como esté inclinada."""
        return [(x, y, z + self.GORRO) for p in self.gente for x, y, z in (p.punto('cabeza', t, c) for c in p.contorno_cabeza())]

    TIPO = dict(mayus=False, extr_abs=0.004, bisel=0.0, seg=1, ratio=1.75, aire=0.26, max_lineas=4)

    def titular(self, e):
        c = self.ctx
        t = min(e['t1'] - 0.2, e['t0'] + 0.75 * (e['t1'] - e['t0']))
        pose = self.f_camara(t)
        a = Vector(pose['pos'])
        q = (Vector(pose['mira']) - a).to_track_quat('-Z', 'Y')
        if pose.get('giro'):
            q = q @ Quaternion((0, 0, 1), math.radians(pose['giro']))
        D = (Vector(pose['mira']) - a).length + e.get('hondo', self.HONDO)
        alto = D * 36.0 / pose['lente']
        O, ex, ey, n = a + q @ Vector((0, 0, -D)), q @ Vector((1, 0, 0)), q @ Vector((0, 1, 0)), q @ Vector((0, 0, 1))

        def cae(o, r):
            """Dónde toca el plano del cartel un rayo de la cámara, en metros desde su centro."""
            p = Vector(o) + Vector(r) * ((O - Vector(o)).dot(n) / Vector(r).dot(n)) - O
            return p.dot(ex), p.dot(ey)
        # El cartel está quieto y la cámara no: el hueco tiene que quedar libre durante toda la estación, no sólo al final.
        xs, ys, pisos = [], [], []
        for s in np.linspace(0.0 if e['i'] == 0 else e['t0'] + 0.35, e['t1'] - 0.12, 9):
            ps = self.f_camara(float(s))
            xs.append((cae(*self.rayo(ps, self.LADO, 0.25))[0], cae(*self.rayo(ps, 1 - self.LADO, 0.25))[0]))
            ys.append(cae(*self.rayo(ps, 0.5, e.get('caja', (self.ARRIBA, None))[0]))[1])
            for x in self.estorbos(float(s)):
                if -0.05 < self.donde(ps, x)[0] < 1.05:
                    pisos.append(cae(ps['pos'], Vector(x) - Vector(ps['pos']))[1])
        x0, x1, arriba = max(x for x, _ in xs), min(x for _, x in xs), min(ys)
        v1 = e.get('caja', (0, None))[1]
        abajo = (0.5 - v1) * alto if v1 else (max(pisos) if pisos else -0.25 * alto) - e.get('tapa', self.TAPA) * alto
        w, h = x1 - x0, max(arriba - abajo, 0.07 * alto)
        g = c.vacio('cartel')
        g.rotation_mode = 'QUATERNION'
        g.location = O + ex * ((x0 + x1) / 2) + ey * abajo
        g.rotation_quaternion = q @ Quaternion((1, 0, 0), -math.pi / 2)
        ml, mf = self.letras_de(e)
        op = {**self.TIPO, **e.get('tipo', {})}
        for k in ('extr_abs', 'bisel'):
            op[k] = op[k] * alto / 1.4
        b = L.bloque(c, e['texto'], w, h, ml, mf, destacar=e.get('destacar'), padre=g, **op)
        sube = (h - b.alto) * e.get('sube', 0.5)
        b.raiz.location = (0, 0, sube)
        self.letras_aparte += [l.o for l in b.letras]
        e['bloque'] = b
        self.entrar(b, e)
        c.ventana(g, e['t0'] - 0.3 if e['i'] else -1, e['t1'] + 0.25)
        cx, ancho = (x0 + x1) / 2, alto * c.ancho / c.alto
        c.medidas.append({'t': round(t, 2), 'que': e['texto'], 'uv': [round(v, 4) for v in (0.5 + (cx - b.ancho / 2) / ancho, 0.5 - (abajo + sube + b.alto) / alto, 0.5 + (cx + b.ancho / 2) / ancho, 0.5 - (abajo + sube) / alto)],
                          'letra': round(min(l.tam for l in b.letras) / alto, 4)})
        return b

    def entrar(self, b, e):
        """Cada letra sube a su lugar y aparece; al irse, el renglón entero se va para arriba de un tirón."""
        c, n = self.ctx, len(b.letras)
        t0 = e['t0'] + e.get('demora', 0.0)
        paso = min(0.022, 0.42 / max(1, n))
        fin = e['t1'] if e['i'] < len(self.es) - 1 else 1e9
        for l in b.letras:
            # El primer cuadro es la portada: ahí el título ya está entero.
            t = t0 + l.i * paso if e['i'] else -0.90 + l.i * paso * 0.4

            def pose(u, t=t, l=l):
                k = sale(lim((u - t) / 0.42), 4)
                s = tramo(u, fin - 0.15, fin + 0.02) ** 2
                return (l.x, 0, l.z - 0.55 * l.tam * (1 - k) + 0.5 * l.tam * s)

            def alfa(u, t=t):
                return lim((u - t) / 0.16) * (1 - tramo(u, fin - 0.13, fin))
            c.mover(l.o, loc=pose)
            c.valor(l.o, 'color', alfa, 3)
        if e['i']:
            c.sonido(t0, 'letras', 0.3)

    # ---- fondos dibujados después del render ----
    def ancla(self, t, hondo=4.0, z=1.45):
        """Dónde cae y a qué tamaño (píxeles por metro, en fracción del ancho) un punto que está `hondo` metros detrás."""
        p = self.f_camara(t)
        a, b = self.donde(p, (0, hondo, z)), self.donde(p, (1, hondo, z))
        return a[0], a[1], math.hypot(b[0] - a[0], (b[1] - a[1]) * self.ctx.alto / self.ctx.ancho)

    def cara_en(self, t, i=0):
        if self.en_solo(t):
            return self.donde(self.f_camara(t), self.SOLO)
        p = self.gente[i]
        return self.donde(self.f_camara(t), p.punto('cabeza', t, (0, 0, 0.10)))

    def zona(self, t, h, w, puntos, rx, ry, i=0, hueso='cabeza'):
        """Una mancha suave sobre un lugar del cuerpo, del tamaño que tiene en el cuadro. `rx` y `ry` van en metros."""
        p, pose = self.gente[i], self.f_camara(t)
        eje = (Vector(pose['mira']) - Vector(pose['pos'])).normalized()
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        m = np.zeros((h, w), np.float32)
        for q in puntos:
            c = p.punto(q[1], t, q[0]) if isinstance(q[1], str) else p.punto(hueso, t, q)
            u, v = self.donde(pose, c)
            e = pose['lente'] / 36.0 * h / max(0.05, (Vector(c) - Vector(pose['pos'])).dot(eje))
            m = np.maximum(m, np.exp(-((((x - u * w) / (rx * e)) ** 2 + ((y - v * h) / (ry * e)) ** 2) ** 2)))
        return m

    def mirada(self, t, h, w, i=0):
        """Los dos ojos de una persona realista. En los de anime no hace falta: ya vienen dibujados."""
        if self.gente[i].grupos is not None or self.en_solo(t):
            return None
        return self.zona(t, h, w, [((0, 0, 0), 'Bip01 LEye'), ((0, 0, 0), 'Bip01 REye')], 0.021, 0.0105, i)

    def estacion(self, t):
        return next((e for e in reversed(self.es) if t >= e['t0'] - 1e-6), self.es[0])

    def telon2d(self, im, t, w, h, hondo=6.0, z=1.45, metros=6.5):
        """Una imagen puesta `hondo` metros atrás, con el corrimiento que le toca por la cámara."""
        import cv2
        u, v, e = self.ancla(t, hondo, z)
        k = e * w * metros / im.shape[1]
        m = np.float32([[k, 0, u * w - k * im.shape[1] / 2], [0, k, v * h - k * im.shape[0] / 2]])
        return cv2.warpAffine(im, m, (w, h), flags=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)

    def foto2d(self, cual):
        import cv2
        r = os.path.join(FONDOS, cual + '_fondo.jpg')
        return cv2.imread(r).astype(np.float32) / 255

    # ---- ambientes ----
    def sol(self, de, watts=3.0, angulo=0.02, color=(1, 1, 1), hacia=(0, 0, 1.4)):
        x, y, z = de
        return M.lampara(self.ctx, 'SUN', (hacia[0] + x, hacia[1] + y, hacia[2] + z), hacia, watts=watts, color=color, angulo=angulo)

    def fondo_foto(self, cual, lejos=9.0, z=1.45, agranda=1.0, fuerza=1.0, x=0.0, tinte=None, sigue=0.72, apaga=0.0):
        """La toma del ambiente, ya desenfocada, en un telón lejano. No ilumina: de eso se encarga `luz_foto`.
        `apaga` oscurece la franja del título: una lamparita prendida detrás se come la letra blanca."""
        c = self.ctx
        f = json.load(open(os.path.join(FONDOS, cual + '.json')))
        t = math.tan(math.radians(f['fov'] / 2)) * lejos * agranda
        ruta = os.path.join(FONDOS, cual + '_fondo.exr')
        exr = os.path.exists(ruta)
        m = M.Mat(c, 'telon')
        tx = m.n('TexImage', extension='EXTEND')
        tx.image = bpy.data.images.load(ruta if exr else os.path.join(FONDOS, cual + '_fondo.jpg'))
        tx.image.colorspace_settings.name = 'Linear Rec.709' if exr else 'sRGB'
        m.une(m.n('TexCoord').outputs['UV'], tx.inputs[0])
        col = tx.outputs[0]
        if tinte:
            col = m.mix(1.0, col, tinte, 'MULTIPLY')
        if apaga:
            v = m.n('SeparateXYZ')
            m.une(m.n('TexCoord').outputs['Window'], v.inputs[0])
            r = m.n('MapRange', interpolation_type='SMOOTHSTEP')
            for i, q in enumerate((0.50, 0.74, 1.0, 1.0 - apaga)):
                r.inputs[i + 1].default_value = q
            m.une(v.outputs[1], r.inputs[0])
            fuerza = m.sube('MULTIPLY', r.outputs[0], fuerza)
        h = 2 * t * tx.image.size[1] / tx.image.size[0]
        me = F.malla('telon', [(-t, 0, -h / 2), (t, 0, -h / 2), (t, 0, h / 2), (-t, 0, h / 2)], [(0, 1, 2, 3)], False)
        uv = me.uv_layers.new(name='UVMap')
        for i, q in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
            uv.data[i].uv = q
        o = c.objeto('telon', me, m.cerrar(m.emisor(col, fuerza)), None, (x, lejos, z))
        o.visible_diffuse = o.visible_glossy = o.visible_shadow = o.visible_transmission = False
        # El telón acompaña parte de la vuelta de la cámara: fijo, un giro de quince grados ya muestra dónde se termina.
        eje = c.vacio('eje-telon')
        o.parent = eje

        def vuelta(t):
            p = self.f_camara(t)
            return math.atan2(p['pos'][0] - p['mira'][0], p['mira'][1] - p['pos'][1])
        c.mover(eje, rot=lambda t: (0, 0, sigue * vuelta(t)))
        return o

    def luz_foto(self, cual, fuerza=1.0, tinte=(1, 1, 1), gira=0.0):
        c = self.ctx
        f = json.load(open(os.path.join(FONDOS, cual + '.json')))
        w = bpy.data.worlds.new('ambiente')
        if w.node_tree is None:
            w.use_nodes = True
        c.esc.world = w
        t = w.node_tree
        bg = next(n for n in t.nodes if n.type == 'BACKGROUND')
        e = t.nodes.new('ShaderNodeTexEnvironment')
        e.image = bpy.data.images.load(os.path.join(FONDOS, cual + '_luz.exr'))
        e.image.colorspace_settings.name = 'Linear Rec.709'
        mp = t.nodes.new('ShaderNodeMapping')
        mp.inputs['Rotation'].default_value = (0, 0, math.radians(f['giro'] + gira))
        t.links.new(t.nodes.new('ShaderNodeTexCoord').outputs['Generated'], mp.inputs[0])
        t.links.new(mp.outputs[0], e.inputs[0])
        x = t.nodes.new('ShaderNodeMix')
        x.data_type, x.blend_type = 'RGBA', 'MULTIPLY'
        x.inputs[0].default_value = 1.0
        x.inputs[7].default_value = (*tinte, 1)
        t.links.new(e.outputs[0], x.inputs[6])
        t.links.new(x.outputs[2], bg.inputs[0])
        bg.inputs[1].default_value = fuerza
        return w
