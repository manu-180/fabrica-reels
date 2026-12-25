import cv2
import numpy as np

from .. import acabados as A
from .. import color as C
from .. import materiales as M
from .. import pieles as Q
from .escenario import Escenario

"""Óleo en movimiento: el fondo es un cuadro ya terminado y la figura se repinta entera, pincelada por pincelada, en cada dibujo."""


class Mundo(Escenario):
    cada, camara_a_saltos = 2, True
    salida = 'recorte'
    vista = dict(vista='AgX', contraste='AgX - High Contrast', movimiento=0.0, muestras=16, rebotes=2)
    post = dict(resplandor=0.10, umbral=0.80, vineta=0.34, tonos=((-0.012, 0.004, 0.022), (0.018, 0.006, -0.018)))
    titulo = dict(sombra=0.30)
    LUCES = {
        'tarde': dict(ambiente=0.24, clave=((-1.8, -1.1, 2.3), 74, (1.0, 0.76, 0.48), 0.7), contra=((1.6, 1.2, 2.0), 62, (0.45, 0.68, 1.0), 0.6)),
        'noche': dict(ambiente=0.16, clave=((-1.6, -1.4, 1.9), 34, (1.0, 0.66, 0.36), 0.7), contra=((1.6, 1.2, 2.1), 78, (0.40, 0.62, 1.0), 0.6)),
    }

    def ambiente(self):
        d = self.ctx.conf.get('ambiente', {})
        l = self.LUCES[d.get('luz', 'tarde')]
        self.luz_foto(d.get('ilumina', 'taller'), l['ambiente'])
        s = d.get('lado', 1)
        for k in ('clave', 'contra'):
            (x, y, z), w, col, tam = l[k]
            M.lampara(self.ctx, 'AREA', (x * s, y, z), (0, 0, 1.45), watts=w * d.get(k, 1.0), color=col, tam=tam)
        self._cuadro = None

    def tintas(self):
        return [(C.lineal('#FFF6E4'), 1.0), (C.legible(self.ac, (0.02, 0.02, 0.02), 5.0), 1.0)]

    def vestir(self, p, a):
        Q.realista(p, self.ctx)

    def viveza(self, a, k=1.25, luz=1.0):
        lab = cv2.cvtColor(np.clip(a, 0, 1).astype(np.float32), cv2.COLOR_BGR2LAB)
        lab[..., 1:] *= k
        lab[..., 0] = 100 * np.clip(lab[..., 0] / 100, 0, 1) ** luz
        return np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR), 0, 1)

    def telon(self, w):
        d = self.ctx.conf.get('ambiente', {})
        a = self.foto2d(d.get('fondo', 'dib-atelier'))
        k = w * 1.9 / a.shape[1]
        a = cv2.resize(a, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
        a = self.viveza(a, 1.15, d.get('hunde', 2.3))
        return A.pintar(a, 5, d.get('pincel', 1.0) * 1.15, capas=(0.026, 0.015, 0.0085), umbral=(0.0, 0.035, 0.045), ancho=w)

    def acabado(self, q, k, t):
        h, w = q['alfa'].shape
        d = self.ctx.conf.get('ambiente', {})
        if self._cuadro is None:
            self._cuadro = self.telon(w)
        f = self.telon2d(self._cuadro, t, w, h, 6.0, d.get('z', 1.45), d.get('metros', 6.0))
        # Arriba, donde va el título, el cuadro se apaga como en un claroscuro.
        s = np.clip((0.50 * h - np.arange(h, dtype=np.float32)) / (0.24 * h), 0, 1)
        f = f * (1 - d.get('apaga', 0.80) * (s * s * (3 - 2 * s)))[:, None, None]
        al = q['alfa']
        fig = self.viveza(q['img'], 1.22, 0.92)
        a = A.mezcla(f, fig, al)
        e = w / 1080
        zona = cv2.dilate((al > 0.35).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(13 * e) | 1,) * 2)) > 0
        u, v = self.cara_en(t)
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        r = self.ancla(t, 0.0, 1.5)[2] * w * 0.15
        fino = 0.55 * np.exp(-(((x - u * w) / r) ** 2 + ((y - v * h) / (r * 1.2)) ** 2) * 0.9)
        return A.pintar(a, k, d.get('pincel', 1.0) * 1.12, tela=f, zona=zona, fino=fino, ancla=(u * w, v * h))
