import math
import os

import cv2
import numpy as np

from .. import acabados as A
from .. import color as C
from .. import formas as F
from .. import materiales as M
from .. import pieles as Q
from .escenario import Escenario

"""Consola de 32 bits: pocas caras, texturas diminutas, niebla corta, color de 15 bits con trama y un menú que hace la pregunta."""

FUENTES = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'fuentes')
VT = os.path.join(FUENTES, 'vt323.ttf')
PRESS = os.path.join(FUENTES, 'press-start-2p.ttf')
W, H, N = 270, 480, 4


class Mundo(Escenario):
    cada, camara_a_saltos = 2, True
    ancho, alto, salida, acaba_chico = 540, 960, 'foto', True
    vista = dict(vista='Standard', contraste='None', movimiento=0.0, muestras=16, rebotes=1)
    post = {}
    AIRE = 0.34

    def ambiente(self):
        c = self.ctx
        d = c.conf.get('ambiente', {})
        s = d.get('lado', 1)
        n = self.niebla = C.lineal(d.get('niebla', '#16233F'))
        M.fondo_liso(c, n, 1.0)
        M.lampara(c, 'SUN', (-1.6 * s, -2.2, 3.4), (0, 0, 1.2), watts=3.3, color=(1.0, 0.93, 0.82), angulo=0.4)
        M.lampara(c, 'AREA', (1.6 * s, 1.1, 2.0), (0, 0, 1.4), watts=46, color=C.fundir(self.ac, (1, 1, 1), 0.25), tam=0.4)
        self.calle(d)

    def con_niebla(self, nombre, ruta, rep=1.0, claro=1.0):
        """Textura chica sin suavizar que se pierde en la niebla con la distancia, como se hacía para esconder el horizonte."""
        m = M.Mat(self.ctx, nombre)
        t = m.n('TexImage', interpolation='Closest', extension='REPEAT')
        t.image = M.imagen(ruta)
        m.une(m.n('TexCoord').outputs['UV'], t.inputs[0])
        s = m.cuerpo(t.outputs[0], rug=1.0, espec=0.0)
        k = m.sube('MULTIPLY', m.sube('SUBTRACT', m.n('CameraData').outputs['View Z Depth'], 3.2), 0.085, tope=True)
        x = m.n('MixShader')
        m.une(k, x.inputs[0])
        m.une(s, x.inputs[1])
        m.une(m.emisor(self.niebla, 1.0), x.inputs[2])
        return m.cerrar(x.outputs[0])

    def textura(self, nombre, a):
        import bpy
        ruta = os.path.join(bpy.app.tempdir, f"{self.ctx.conf['clave']}-{nombre}.png")
        cv2.imwrite(ruta, (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
        return self.con_niebla(nombre, ruta)

    def calle(self, d):
        """Una cuadra de noche: vereda, asfalto y dos filas de locales con vidriera."""
        c = self.ctx
        g = np.random.default_rng(5)
        ru = lambda h, w, k: 1 + k * g.choice([-1.0, -0.4, 0.0, 0.4, 1.0], (h, w, 1))
        bald = np.ones((32, 32, 3)) * np.array([0.40, 0.36, 0.36]) * ru(32, 32, 0.10)
        bald[::16] *= 0.62
        bald[:, ::16] *= 0.62
        self.piso(self.textura('vereda', bald), 12, 16)
        colores = [(0.32, 0.36, 0.62), (0.30, 0.52, 0.44), (0.52, 0.36, 0.34), (0.26, 0.42, 0.66), (0.46, 0.30, 0.46)]
        for lado in (-1, 1):
            for i in range(5):
                t = np.ones((96, 64, 3)) * np.array(colores[(i + (lado > 0) * 2) % 5]) * ru(96, 64, 0.09)
                t[::8] *= 0.80
                luz = np.array([0.45, 0.80, 1.0]) if (i + (lado > 0)) % 2 == 0 else np.array([0.22, 0.20, 0.22])
                t[52:88, 6:40] = luz * ru(36, 34, 0.06)
                t[52:88, 22:24] *= 0.35
                t[52:54, 6:40] *= 0.4
                t[54:96, 46:58] = np.array([0.16, 0.20, 0.30]) * ru(42, 12, 0.08)
                t[42:50, 3:61] = np.array([0.20, 0.30, 0.92]) * (0.55 + 0.45 * (np.arange(58) // 6 % 2))[None, :, None]
                for q in (10, 36):
                    t[12:30, q:q + 14] = np.array([0.34, 0.62, 0.88]) * ru(18, 14, 0.05) if (i + q) % 3 else np.array([0.20, 0.14, 0.12])
                mat = self.textura(f'frente{lado}{i}', t)
                x, y = lado * 2.35, 0.6 + i * 2.7
                me = F.malla('frente', [(0, -1.35, 0), (0, 1.35, 0), (0, 1.35, 4.0), (0, -1.35, 4.0)], [(0, 1, 2, 3) if lado < 0 else (3, 2, 1, 0)], False)
                uv = me.uv_layers.new(name='UVMap')
                for j, u in enumerate(((0, 0), (1, 0), (1, 1), (0, 1)) if lado < 0 else ((0, 1), (1, 1), (1, 0), (0, 0))):
                    uv.data[j].uv = u
                c.objeto('frente', me, mat, None, (x, y, 0))
        far = self.textura('farol', np.ones((8, 8, 3)) * np.array([0.30, 0.26, 0.22]))
        # Los faroles de adelante caerían justo atrás del título.
        for i in range(4):
            for lado in (-1, 1):
                y = 8.0 + i * 3.0
                c.objeto('poste', F.torno([(0.05, 0.0), (0.04, 2.2), (0.0, 2.2)], 5, 1), far, None, (lado * 1.55, y, 0))
                c.objeto('foco', F.esfera(0.14, 1), M.luz(c, 'foco', (1.0, 0.78, 0.45), 1.0), None, (lado * 1.55, y, 2.28))

    def piso(self, mat, w, h):
        me = F.malla('piso', [(-w / 2, -3, 0), (w / 2, -3, 0), (w / 2, h, 0), (-w / 2, h, 0)], [(0, 1, 2, 3)], False)
        uv = me.uv_layers.new(name='UVMap')
        for j, u in enumerate(((0, 0), (w, 0), (w, h + 3), (0, h + 3))):
            uv.data[j].uv = u
        self.ctx.objeto('piso', me, mat)

    def vestir(self, p, a):
        Q.consola(p, self.ctx, a.get('poligonos', 1500), a.get('px', 128))

    CORTE = None

    def titular(self, e):
        for u, _ in e.get('cursor', [])[1:]:
            self.ctx.sonido(u, 'menu', 0.5)
        self.ctx.medidas.append({'t': round(e['t0'] + 0.9, 2), 'que': e['texto'], 'uv': [0.06, 0.12, 0.94, 0.32]})
        for i, _ in enumerate(e.get('opciones', [])):
            self.ctx.sonido(e['t0'] + 0.5 + i * 0.12, 'menu', 0.3)
        if e.get('elige') is not None:
            self.ctx.sonido(e['elige'], 'elige', 0.6)

    # ---- pantalla del juego ----
    def ventana(self, a, x, y, w, h):
        """Panel translúcido con filo doble."""
        z = a[y:y + h, x:x + w]
        g = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
        z[:] = z * 0.22 + (np.array([0.52, 0.20, 0.10], np.float32) * (1 - g) + np.array([0.22, 0.07, 0.05], np.float32) * g) * 0.78
        cla, med = np.array([0.94, 0.92, 0.90], np.float32), np.array([0.55, 0.46, 0.42], np.float32)
        for k, col in ((0, med), (1, cla), (2, med)):
            a[y + k, x + 2 - min(k, 2):x + w - 2 + min(k, 2)] = col
            a[y + h - 1 - k, x + 2 - min(k, 2):x + w - 2 + min(k, 2)] = col
            a[y + 2 - min(k, 2):y + h - 2 + min(k, 2), x + k] = col
            a[y + 2 - min(k, 2):y + h - 2 + min(k, 2), x + w - 1 - k] = col

    def acabado(self, q, k, t):
        a = cv2.resize(q['img'], (W, H), interpolation=cv2.INTER_AREA)
        e = self.estacion(t)
        self.tablero(a, e, t)
        # Quince bits: treinta y dos tonos por canal, repartidos con la grilla.
        b = np.tile(A.BAYER, (H // 4 + 1, W // 4 + 1))[:H, :W, None]
        a = np.clip(np.round(a * 31 + b * 0.95) / 31, 0, 1)
        a = A.agrandar(a, N)
        # Un televisor de la época: renglones suaves y un poco de sangrado hacia el costado.
        y = np.arange(H * N, dtype=np.float32)
        ren = 1 - 0.13 * (0.5 - 0.5 * np.cos(2 * math.pi * y / N))[:, None, None]
        s = a.copy()
        s[:, 2:] = a[:, 2:] * 0.72 + a[:, :-2] * 0.28
        br = cv2.GaussianBlur(np.clip(s - 0.55, 0, 1), (0, 0), 9)
        return np.clip(s * ren * 1.05 + br * 0.30, 0, 1)

    def tablero(self, a, e, t):
        cla, osc = np.array([1, 1, 1], np.float32), np.array([0.16, 0.05, 0.05], np.float32)
        x = t - e['t0']
        ac = A.bgr(self.ac)
        tam = e.get('tam', 24)
        if e.get('texto'):
            r, al = A.letras_pixel(e['texto'], PRESS, tam, W - 26, cla, osc, osc, 1.30)
            if e.get('destacar'):
                r2, _ = A.letras_pixel(e['texto'], PRESS, tam, W - 26, ac, osc, osc, 1.30)
                m = A.palabra_pixel(e['texto'], e['destacar'], PRESS, tam, W - 26, 1.30)
                r = np.where(m[..., None] > 0, r2, r)
            baja = 0 if e['i'] == 0 or x > 0.24 else int(round((1 - x / 0.24) ** 2 * -40))
            A.estampar(a, r, al, (W - al.shape[1]) // 2, 58 + baja)
        ops = e.get('opciones')
        if not ops:
            return
        h = 22 * len(ops) + 18
        x0, y0, w = 16, 366 - h, W - 32
        ab = min(1.0, max(0.0, (x - 0.30) / 0.16))
        if ab <= 0:
            return
        hh = max(8, int(h * ab))
        self.ventana(a, x0, y0 + (h - hh) // 2, w, hh)
        if ab < 1:
            return
        elige = e.get('elige')
        pasos = e.get('cursor', [[0, 0]])
        cur = [i for u, i in pasos if t >= u][-1] if any(t >= u for u, _ in pasos) else pasos[0][1]
        for i, o in enumerate(ops):
            firme = elige is not None and t >= elige and i == cur
            if firme and int((t - elige) * 12) % 2 == 0 and t < elige + 0.5:
                continue
            col = ac if firme else cla if i == cur else np.array([0.72, 0.66, 0.62], np.float32)
            r, al = A.letras_pixel(o, VT, 24, w - 40, col, osc, None, 1.0, False)
            A.estampar(a, r, al, x0 + 30, y0 + 5 + i * 22)
            if i == cur:
                dx = 0 if firme else int(t * 4) % 2
                for j in range(5):
                    a[y0 + 13 + i * 22 + j, x0 + 14 + dx:x0 + 14 + dx + 2 * j + 1] = ac
                    a[y0 + 22 + i * 22 - j, x0 + 14 + dx:x0 + 14 + dx + 2 * j + 1] = ac
