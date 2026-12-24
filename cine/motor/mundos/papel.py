import math
import os

import numpy as np

from .. import acabados as A
from .. import color as C
from .. import materiales as M
from .. import pieles as Q
from .escenario import Escenario

"""Papel recortado: cada color es una lámina, cada sombra es de verdad y el fondo es un túnel de capas que se corre con la cámara."""


class Mundo(Escenario):
    cada, camara_a_saltos = 2, True
    ancho, alto, salida = 1080, 1920, 'capas'
    vista = dict(vista='Standard', contraste='None', movimiento=0.0, muestras=10, rebotes=1)
    post = dict(resplandor=0.0, vineta=0.12)
    TAPA = -0.004
    COLORES = 9

    def ambiente(self):
        d = self.ctx.conf.get('ambiente', {})
        s = d.get('lado', 1)
        M.fondo_liso(self.ctx, (0.9, 0.93, 1.0), 0.30)
        self.sol((-1.6 * s, -1.5, 1.8), 3.0, 1.5)
        o = A.bgr(self.ac)
        self.hondo = [A.bgr(C.fundir(self.ac, (1.0, 0.93, 0.80), k, 1.05)) for k in (0.92, 0.70, 0.46, 0.22, 0.0)]
        self.hondo += [A.bgr(C.fundir(self.ac, C.lineal('#101426'), k, 1.1)) for k in (0.30, 0.55, 0.76)]
        del o

    def vestir(self, p, a):
        Q.realista(p, self.ctx, sss=0.0)
        p.laminas = self.laminas(p, a)

    def laminas(self, p, a):
        """Los colores de papel de cada persona salen de sus texturas: son los mismos en todos los cuadros y en todas las máquinas."""
        import cv2
        xs = []
        for n in ('body', 'head'):
            im = cv2.imread(os.path.join(p.dir, n + '_color.jpg')).astype(np.float32) / 255
            im = cv2.resize(im, (384, 384), interpolation=cv2.INTER_AREA)
            im = A.kuwahara(im, 5)
            xs.append(im.reshape(-1, 1, 3))
        x = np.concatenate(xs)
        x = x[x.sum(-1)[:, 0] > 0.04][:, None]
        cen = A.paleta_de(x, self.COLORES)
        ver = cen.copy()
        ver[:, 0] = 100 * (ver[:, 0] / 100) ** 0.66
        ver[:, 1:] *= 1.40
        for de, a_ in a.get('cambia', []):
            # Una prenda pasa al color de la marca buscando la lámina más parecida al color que traía.
            q = cv2.cvtColor(A.bgr(C.lineal(de))[None, None].astype(np.float32), cv2.COLOR_BGR2LAB)[0, 0]
            i = int(((cen - q) ** 2).sum(1).argmin())
            ver[i] = cv2.cvtColor(A.bgr(self.ac if a_ == 'acento' else C.lineal(a_))[None, None].astype(np.float32), cv2.COLOR_BGR2LAB)[0, 0]
        cols = np.clip(cv2.cvtColor(ver[None].astype(np.float32), cv2.COLOR_LAB2BGR)[0], 0, 1)
        return cen, cols

    def fondo(self, t, h, w, fibra):
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        r = np.ones((h, w, 3), np.float32) * self.hondo[0] * (0.96 + 0.06 * fibra)[..., None]
        n = len(self.hondo)
        self._frente = None
        for i in range(1, n):
            # Las capas de afuera están más cerca: se corren más cuando la cámara se mueve.
            u, v, e = self.ancla(t, 5.4 - i * 0.62, 1.56)
            m = e * w
            a = np.arctan2(y - v * h, x - u * w)
            d = np.hypot(x - u * w, (y - v * h) * 0.74) / m
            g = A.azar(i, 5)
            rad = 0.62 + 0.235 * i
            onda = sum(am * np.sin(j * a + f) for j, am, f in zip((2, 3, 5, 7, 11), (0.10, 0.09, 0.055, 0.035, 0.018), g.uniform(0, 6.28, 5)))
            c = np.clip((d - rad * (1 + onda)) * m * 0.8 + 0.5, 0, 1).astype(np.float32)
            if i == n - 1:
                self._frente = c
                break
            r = A.pegar(r, c, self.hondo[i], fibra, 1.5, 0.40)
        return r

    def figura(self, q, r, fibra, lam):
        import cv2
        cen, cols = lam
        al = q['alfa']
        h, w = al.shape
        e = w / 1080
        s = A.borroso(A.luz_de(q), 5 * e)
        c = A.kuwahara(A.srgb(q['color']), max(3, int(6 * e)))
        lab = cv2.cvtColor(np.clip(c, 0, 1), cv2.COLOR_BGR2LAB)
        d = ((lab[:, :, None, :] - cen[None, None]) ** 2 * np.array([0.7, 1.5, 1.5], np.float32)).sum(-1)
        d = cv2.GaussianBlur(d, (0, 0), 5 * e)
        i = d.argmin(-1)
        cuerpo = A.recortar(al > 0.5, 3.5 * e)
        borde = A.recortar(cv2.dilate((al > 0.5).astype(np.uint8), np.ones((3, 3), np.uint8), iterations=int(7 * e)), 4 * e)
        r = A.pegar(r, borde, (0.93, 0.965, 0.98), fibra, 2.4, 0.46)
        r = A.pegar(r, cuerpo, cols[lum_orden(cols)[0]] * 0.55, fibra, 0.5, 0.25)
        areas = [((i == j) & (al > 0.5)).sum() for j in range(len(cen))]
        for j in np.argsort(areas)[::-1]:
            if areas[j] < 260 * e * e:
                continue
            m = A.recortar(((i == j) & (al > 0.5)), 3.0 * e) * cuerpo
            som = A.recortar((s > 0.52) & (i == j) & (al > 0.5), 4.2 * e) * m
            osc = cols[j] * np.array([0.80, 0.66, 0.72], np.float32)
            r = A.pegar(r, m, osc, fibra, 0.55, 0.34)
            r = A.pegar(r, som, cols[j], fibra, 0.42, 0.28)
        # Ojos, cejas y boca: tiritas finas de papel oscuro.
        tz = 1 - A.trazo(A.lum(A.srgb(q['color'])) * 0.8 + 0.2, 1.7 * e, 15, 0.50, 8)
        tz = A.recortar((tz > 0.42) & (np.abs(q['mat'] - 2) < 1.6), 1.1 * e) * cuerpo
        return A.pegar(r, tz, (0.13, 0.10, 0.12), fibra, 0.2, 0.15)

    def acabado(self, q, k, t):
        h, w = q['alfa'].shape
        fibra = A.nube(h, w, 2.8 * w / 1080, 11, 2) * 0.55 + A.nube(h, w, 14 * w / 1080, 12, 3) * 0.45
        r = self.fondo(t, h, w, fibra)
        r = self.figura(q, r, fibra, self.gente[0].laminas)
        s = A.pantallas(q)
        if s is not None:
            r = A.mezcla(r, s[0], s[1])
        if self._frente is not None:
            r = A.pegar(r, self._frente, self.hondo[-1], fibra, 2.6, 0.5)
        return r


def lum_orden(cols):
    return np.argsort([float(A.lum(c[None, None])[0, 0]) for c in cols])
