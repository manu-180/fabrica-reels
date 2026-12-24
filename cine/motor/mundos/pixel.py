import math
import os

import numpy as np

from .. import acabados as A
from .. import color as C
from .. import materiales as M
from .. import pieles as Q
from .escenario import Escenario

"""Cartucho de 16 bits: todo vive en una grilla de 180 por 320 con paleta corta, y el texto lo dice la caja de diálogo."""

FUENTES = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'fuentes')
PRESS = os.path.join(FUENTES, 'press-start-2p.ttf')
W, H, N = 180, 320, 6


class Mundo(Escenario):
    cada, camara_a_saltos = 2, True
    ancho, alto, salida, acaba_chico = 360, 640, 'capas', True
    vista = dict(vista='Standard', contraste='None', movimiento=0.0, muestras=20, rebotes=1)
    post = dict(resplandor=0.10, umbral=0.80, vineta=0.0)

    def ambiente(self):
        d = self.ctx.conf.get('ambiente', {})
        s = d.get('lado', 1)
        M.fondo_liso(self.ctx, (0.6, 0.7, 1.0), 0.42)
        self.sol((-1.5 * s, -1.6, 1.8), 3.0, 1.0)
        self.sol((1.9 * s, 1.0, 0.8), 1.6, 1.0)
        import cv2
        a = self.foto2d(d.get('fondo', 'dib-calle'))
        k = d.get('escala', 0.40)
        a = cv2.resize(a, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        lab = cv2.cvtColor(a, cv2.COLOR_BGR2LAB)
        lab[..., 1:] *= 1.25
        a = np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR), 0, 1)
        self.escenografia = A.a_paleta(a, A.paleta_de(a, 22), 7.0)[0] * d.get('brillo', 0.86)
        self.acento = A.bgr(self.ac)

    def titular(self, e):
        self.ctx.medidas.append({'t': round(e['t0'] + 0.9, 2), 'que': e['texto'], 'uv': [0.06, 0.12, 0.94, 0.34]})

    def vestir(self, p, a):
        Q.realista(p, self.ctx, sss=0.0)
        import cv2
        xs = []
        for n in ('body', 'head'):
            im = cv2.resize(cv2.imread(os.path.join(p.dir, n + '_color.jpg')).astype(np.float32) / 255, (256, 256), interpolation=cv2.INTER_AREA)
            xs.append(im.reshape(-1, 1, 3))
        x = np.concatenate(xs)
        x = x[x.sum(-1)[:, 0] > 0.04][:, None]
        cen = A.paleta_de(x, 11)
        cen[:, 0] = 100 * (cen[:, 0] / 100) ** 0.72
        cen[:, 1:] *= 1.5
        tonos = []
        for l, a_, b_ in cen:
            tonos += [(l * 0.42 + 2, a_ * 0.75 + 6, b_ * 0.6 - 14), (l * 0.70, a_ * 1.0 + 3, b_ * 0.9 - 6), (l, a_, b_), (min(98, l * 1.22 + 4), a_ * 0.85, b_ * 1.0 + 5)]
        p.tonos = np.array(tonos, np.float32)
        p.propios = cen

    def sprite(self, q, p):
        import cv2
        al = q['alfa'] > 0.5
        h, w = al.shape
        c = np.clip(A.srgb(q['color']), 0, 1).astype(np.float32)
        lab = cv2.cvtColor(c, cv2.COLOR_BGR2LAB)
        lab[..., 0] = 100 * (lab[..., 0] / 100) ** 0.72
        lab[..., 1:] *= 1.5
        i = (((lab[:, :, None] - p.propios[None, None]) ** 2) * np.array([1.0, 1.4, 1.4], np.float32)).sum(-1).argmin(-1)
        s = A.luz_de(q) + np.tile(A.BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w] * 0.10
        n = np.digitize(s, [0.26, 0.60, 1.02])
        r = np.clip(cv2.cvtColor(p.tonos[i * 4 + n][None].reshape(h, w, 3), cv2.COLOR_LAB2BGR), 0, 1)
        dent = cv2.erode(al.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        r = np.where((al & ~dent)[..., None], r * 0.35 + np.array([0.06, 0.02, 0.03]), r)
        fuera = (cv2.dilate(al.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3))) > 0) & ~al
        s2 = A.pantallas(q)
        if s2 is not None:
            r = np.where((s2[1] > 0.5)[..., None], s2[0], r)
        return r.astype(np.float32), al, fuera

    def caja(self, a, x, y, w, h):
        """Marco de ventana de juego de rol: borde claro, filo oscuro y relleno azul profundo."""
        osc, cla = np.array([0.20, 0.09, 0.07], np.float32), np.array([0.98, 0.96, 0.94], np.float32)
        a[y:y + h, x + 1:x + w - 1] = osc
        a[y + 1:y + h - 1, x:x + w] = osc
        a[y + 1:y + h - 1, x + 2:x + w - 2] = cla
        a[y + 2:y + h - 2, x + 1:x + w - 1] = cla
        a[y + 3:y + h - 3, x + 3:x + w - 3] = np.array([0.30, 0.14, 0.10], np.float32)
        g = np.linspace(0, 1, h - 6, dtype=np.float32)[:, None, None]
        a[y + 3:y + h - 3, x + 3:x + w - 3] += (1 - np.floor(g * 5) / 5) * np.array([0.14, 0.05, 0.03], np.float32)

    def acabado(self, q, k, t):
        import cv2
        ch = {}
        for x, v in q.items():
            if x == 'rot':
                continue
            ch[x] = cv2.resize(v, (W, H), interpolation=cv2.INTER_NEAREST if x == 'mat' else cv2.INTER_AREA) if v.shape[1] != W else v
        e = self.estacion(t)
        d = self.ctx.conf.get('ambiente', {})
        u, v, _ = self.ancla(t, 6.0, 1.45)
        im = self.escenografia
        ox = int(round(im.shape[1] / 2 - W * u + d.get('corre', 0)))
        oy = int(round(im.shape[0] / 2 - H * v + d.get('baja', 0)))
        ys, xs = np.clip(np.arange(H) + oy, 0, im.shape[0] - 1), np.clip(np.arange(W) + ox, 0, im.shape[1] - 1)
        a = im[ys][:, xs].copy()
        r, al, fuera = self.sprite(ch, self.gente[0])
        som = np.roll(al, (2, -3), (0, 1)) & ~al
        a[som] *= 0.72
        a[fuera] = np.array([0.10, 0.03, 0.05], np.float32)
        a[al] = r[al]
        self.tablero(a, e, k, t)
        return A.agrandar(np.clip(a, 0, 1), N)

    def tablero(self, a, e, k, t):
        c = self.ctx.conf
        n = c.get('nivel', 'NIVEL 1')
        cla, osc = np.array([1, 1, 1], np.float32), np.array([0.10, 0.03, 0.05], np.float32)
        r, al = A.letras_pixel(n, PRESS, 8, 100, cla, osc, osc, centrado=False)
        A.estampar(a, r, al, 9, 22)
        vida = e.get('vida', 3)
        for i in range(3):
            self.corazon(a, W - 18 - i * 13, 23, i >= 3 - vida)
        x = t - e['t0']
        tam = e.get('tam', 16)
        r, al = A.letras_pixel(e['texto'], PRESS, tam, W - 18, cla, osc, osc, 1.30)
        if e.get('destacar'):
            r2, al2 = A.letras_pixel(e['texto'], PRESS, tam, W - 18, self.acento, osc, osc, 1.30)
            m = self.palabra(e['texto'], e['destacar'], tam)
            r[:, :] = np.where(m[..., None] > 0, r2, r)
        baja = 0 if e['i'] == 0 or x > 0.22 else int(round((1 - x / 0.22) ** 2 * -26))
        A.estampar(a, r, al, (W - al.shape[1]) // 2, 42 + baja)
        if e.get('dice'):
            self.caja(a, 8, 226, W - 16, 48)
            hasta = int(max(0.0, x - 0.15) * 26)
            r, al = A.letras_pixel(e['dice'], PRESS, 8, W - 36, cla, None, None, 1.55, False, hasta)
            A.estampar(a, r, al, 15, 232)
            if hasta > len(e['dice']) and int(t * 3) % 2 == 0:
                for j in range(4):
                    a[264 + j, W - 22 + j:W - 15 - j] = cla

    def palabra(self, txt, cual, tam):
        """La máscara de los renglones donde cae la palabra fuerte."""
        from PIL import ImageFont
        f = ImageFont.truetype(PRESS, tam)
        ancho = W - 18
        filas, fila = [], ''
        for p in txt.split():
            x = (fila + ' ' + p).strip()
            if f.getlength(x) > ancho and fila:
                filas.append(fila)
                fila = p
            else:
                fila = x
        filas.append(fila)
        pa = int(round(tam * 1.30))
        m = np.zeros((pa * len(filas) + 6, ancho + 4), np.float32)
        for i, l in enumerate(filas):
            j = l.lower().find(cual.lower())
            if j >= 0:
                x0 = 2 + int((ancho - f.getlength(l)) / 2) + int(f.getlength(l[:j]))
                m[i * pa:i * pa + pa + 2, max(0, x0 - 1):x0 + int(f.getlength(l[j:j + len(cual)])) + 1] = 1
        return m

    CORAZON = ['.XX.XX.', 'XOXXXXX', 'XXXXXXX', '.XXXXX.', '..XXX..', '...X...']

    def corazon(self, a, x, y, lleno):
        osc = np.array([0.10, 0.03, 0.05], np.float32)
        col = np.array([0.28, 0.22, 0.95], np.float32) if lleno else np.array([0.42, 0.34, 0.34], np.float32)
        for j, f in enumerate(self.CORAZON):
            for i, c in enumerate(f):
                if c != '.':
                    a[y + j + 1, x + i + 1] = osc
        for j, f in enumerate(self.CORAZON):
            for i, c in enumerate(f):
                if c != '.':
                    a[y + j, x + i] = np.array([1, 1, 1], np.float32) if c == 'O' and lleno else col
