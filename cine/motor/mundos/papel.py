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
    COLORES = 9

    def ambiente(self):
        d = self.ctx.conf.get('ambiente', {})
        s = d.get('lado', 1)
        M.fondo_liso(self.ctx, (0.9, 0.93, 1.0), 0.30)
        # Casi de frente y baja: con el sol alto el flequillo le hace sombra a toda la cara y la poca luz que queda parece un parche.
        self.sol((-0.85 * s, -2.2, 0.95), 3.0, 1.5)
        # El hueco del medio es lo más oscuro: la figura y el título se despegan solos.
        noche = C.lineal('#0B1D26')
        self.hondo = [A.bgr(C.fundir(self.ac, noche, k, 1.05)) for k in (0.80, 0.62, 0.42, 0.20, 0.0)]
        self.hondo += [A.bgr(C.fundir(self.ac, (1.0, 0.94, 0.83), k, 1.05)) for k in (0.34, 0.62, 0.86)]

    def tintas(self):
        return [(C.lineal('#FFF9EE'), 1.0), (C.lineal('#FFC94F'), 1.0)]

    def vestir(self, p, a):
        if p.grupos is None:
            Q.realista(p, self.ctx, sss=0.0)
        else:
            Q.lisa(p, self.ctx, {k: self.tinte(v) for k, v in a.get('tintes', {}).items()})
        p.laminas = self.laminas(p, a)

    def tinte(self, v):
        return self.ac if v == 'acento' else C.lineal(v)

    def texturas(self, p, a):
        """Los colores propios de la persona, en BGR de 0 a 1 y sin los huecos de la textura."""
        import cv2
        if p.grupos is None:
            for n in ('body', 'head'):
                im = cv2.imread(os.path.join(p.dir, n + '_color.jpg')).astype(np.float32) / 255
                yield A.kuwahara(cv2.resize(im, (384, 384), interpolation=cv2.INTER_AREA), 5).reshape(-1, 1, 3)
            return
        ts = {k.upper(): self.tinte(v) for k, v in a.get('tintes', {}).items()}
        for nombre, q in sorted(p.info['mats'].items()):
            up = nombre.upper()
            if any(k in up for k in ('EYE', 'BROW', 'MOUTH')):
                continue
            im = cv2.imread(os.path.join(p.dir, f"img{q['img']}.webp"), cv2.IMREAD_UNCHANGED).astype(np.float32) / 255
            im = cv2.resize(im, (224, 224), interpolation=cv2.INTER_AREA)
            c = im[..., :3]
            f = np.array(q['color'][:3], np.float32)[::-1]
            parte = next((k for k in ts if k in up), None)
            if parte:
                f = f * np.array(ts[parte][:3], np.float32)[::-1]
            c = A.srgb(np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4) * f)
            yield c[im[..., 3] > 0.6].reshape(-1, 1, 3) if im.shape[2] > 3 else c.reshape(-1, 1, 3)

    def laminas(self, p, a):
        """Los colores de papel de cada persona salen de sus texturas: son los mismos en todos los cuadros y en todas las máquinas."""
        import cv2
        x = np.concatenate(list(self.texturas(p, a)))
        x = x[x.sum(-1)[:, 0] > 0.04]
        cen = self.juntar(A.paleta_de(x, self.COLORES + (0 if p.grupos is None else 4)), cv2.cvtColor(x.reshape(-1, 1, 3), cv2.COLOR_BGR2LAB)[:, 0])
        ver = cen.copy()
        if p.grupos is None:
            ver[:, 0] = 100 * (ver[:, 0] / 100) ** 0.66
            ver[:, 1:] *= 1.40
        else:
            ver[:, 1:] *= 1.15
        for de, a_ in a.get('cambia', []):
            # Una prenda pasa al color de la marca buscando la lámina más parecida al color que traía.
            q = cv2.cvtColor(A.bgr(C.lineal(de))[None, None].astype(np.float32), cv2.COLOR_BGR2LAB)[0, 0]
            i = int(((cen - q) ** 2).sum(1).argmin())
            ver[i] = cv2.cvtColor(A.bgr(self.ac if a_ == 'acento' else C.lineal(a_))[None, None].astype(np.float32), cv2.COLOR_BGR2LAB)[0, 0]
        cols = np.clip(cv2.cvtColor(ver[None].astype(np.float32), cv2.COLOR_LAB2BGR)[0], 0, 1)
        return cen, cols

    @staticmethod
    def juntar(cen, x):
        """Dos tonos de la misma piel no son dos papeles: se juntan los colores que sólo cambian en la luz."""
        x = x[:: max(1, len(x) // 20000)]
        n = np.bincount(((x[:, None] - cen[None]) ** 2).sum(-1).argmin(1), minlength=len(cen)).astype(np.float32) + 1
        cen = [c for c in cen]
        n = list(n)
        while len(cen) > 4:
            d = [(math.hypot((a[0] - b[0]) * 0.42, a[1] - b[1], a[2] - b[2]), i, j) for i, a in enumerate(cen) for j, b in enumerate(cen) if i < j]
            m, i, j = min(d)
            if m > 9.5:
                break
            cen[i] = (cen[i] * n[i] + cen[j] * n[j]) / (n[i] + n[j])
            n[i] += n[j]
            del cen[j], n[j]
        return np.array(cen, np.float32)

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

    def figura(self, q, r, fibra, p):
        import cv2
        cen, cols = p.laminas
        dibujo = p.grupos is not None
        al = q['alfa']
        h, w = al.shape
        e = w / 1080
        s = A.borroso(A.luz_de(q), 13 * e)
        # El tejido de la ropa no existe en papel: cada prenda se aplana antes de elegirle la lámina. La cara, menos.
        cara = np.abs(q['mat'] - 2) < 0.6
        c0 = np.clip(A.srgb(q['color']), 0, 1)
        if dibujo:
            # Los ojos vienen dibujados: se sacan antes de elegir láminas y se pegan enteros al final.
            ojos, crudo = np.abs(q['mat'] - 4) < 0.5, c0.copy()
            pi = c0[cara & (al > 0.9)]
            if len(pi):
                c0 = np.where(cv2.dilate(ojos.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=max(1, int(2 * e)))[..., None] > 0, np.median(pi, 0), c0)
        ch = cv2.resize(c0, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
        ch = A.kuwahara(A.kuwahara(ch, 6), 5)
        c = np.where(cara[..., None], A.kuwahara(c0, max(3, int(6 * e))), cv2.resize(ch, (w, h), interpolation=cv2.INTER_LINEAR))
        lab = cv2.cvtColor(np.clip(c, 0, 1).astype(np.float32), cv2.COLOR_BGR2LAB)
        d = ((lab[:, :, None, :] - cen[None, None]) ** 2 * np.array([0.7, 1.5, 1.5], np.float32)).sum(-1)
        n = np.where(cara[..., None], cv2.GaussianBlur(d, (0, 0), 5 * e), cv2.GaussianBlur(d, (0, 0), 11 * e))
        i = n.reshape(h, w, -1).argmin(-1)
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
            osc = cols[j] * np.array([0.84, 0.78, 0.80], np.float32)
            r = A.pegar(r, m, osc, fibra, 0.55, 0.34)
            r = A.pegar(r, som, cols[j], fibra, 0.42, 0.28)
        if dibujo:
            return A.mezcla(r, crudo * (0.965 + 0.05 * fibra)[..., None], A.borroso(ojos.astype(np.float32), 0.8 * e) * cuerpo)
        # Ojos, cejas y boca: tiritas finas de papel oscuro.
        tz = 1 - A.trazo(A.lum(A.srgb(q['color'])) * 0.8 + 0.2, 1.7 * e, 15, 0.50, 8)
        tz = A.recortar((tz > 0.42) & (np.abs(q['mat'] - 2) < 1.6), 1.1 * e) * cuerpo
        return A.pegar(r, tz, (0.13, 0.10, 0.12), fibra, 0.2, 0.15)

    def acabado(self, q, k, t):
        h, w = q['alfa'].shape
        fibra = A.nube(h, w, 2.8 * w / 1080, 11, 2) * 0.55 + A.nube(h, w, 14 * w / 1080, 12, 3) * 0.45
        r = self.fondo(t, h, w, fibra)
        r = self.figura(q, r, fibra, self.gente[0])
        s = A.pantallas(q)
        if s is not None:
            r = A.mezcla(r, s[0], s[1])
        if self._frente is not None:
            r = A.pegar(r, self._frente, self.hondo[-1], fibra, 2.6, 0.5)
        return r


def lum_orden(cols):
    return np.argsort([float(A.lum(c[None, None])[0, 0]) for c in cols])
