import math

import numpy as np

from .. import acabados as A
from .. import color as C
from .. import materiales as M
from .. import pieles as Q
from ..tiempo import suave5, tramo
from .escenario import Escenario

"""Cuaderno: la escena está dibujada a lápiz, con el pulso de quien la hizo, y se llena de acuarela cuando la idea se cumple."""


class Mundo(Escenario):
    cada, camara_a_saltos = 2, True
    ancho, alto, salida = 1080, 1920, 'capas'
    vista = dict(vista='Standard', contraste='None', movimiento=0.0, muestras=10, rebotes=1)
    post = {}
    PAPEL = (0.905, 0.945, 0.965)
    LAPIZ = (0.25, 0.20, 0.19)

    def ambiente(self):
        d = self.ctx.conf.get('ambiente', {})
        s = d.get('lado', 1)
        M.fondo_liso(self.ctx, (0.8, 0.85, 1.0), 0.30)
        self.sol((-1.5 * s, -1.7, 1.7), 3.0, 3.0)
        self.sol((1.8 * s, 0.9, 0.6), 0.9, 6.0)

    def tintas(self):
        return [(C.lineal('#2B2730'), 1.0), (C.legible(self.ac, C.lineal('#F3EEE4'), 3.0), 1.0)]

    def vestir(self, p, a):
        Q.realista(p, self.ctx, sss=0.0)
        p.abre_ojos()

    def rotular(self, a, b, k, t):
        # La letra también es grafito: el grano del papel la gasta.
        h, w = b.shape[:2]
        _, f = A.papel_dibujo(h, w)
        al = b[..., 3] * np.clip(0.80 + 0.40 * f, 0, 1)
        return A.mezcla(a, b[..., :3], al)

    def acabado(self, q, k, t):
        h, w = q['alfa'].shape
        al = q['alfa']
        kk = k // 2
        base, fibra = A.papel_dibujo(h, w, self.PAPEL)
        e = self.estacion(t)
        pinta = [x for x in self.es if x.get('color')]
        t0 = pinta[0]['t0'] if pinta else 1e9
        p = suave5(tramo(t, t0 - 0.05, t0 + 1.15))
        u, v = self.cara_en(t)
        q['mirada'] = self.mirada(t, h, w)
        # Líneas de encaje: el óvalo y los ejes que quedan debajo de todo dibujo hecho a mano.
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        r = q_r = w * self.ancla(t, 0.0)[2] * 0.150
        cx, cy = u * w, v * h
        ov = np.abs(np.sqrt(((x - cx) / 0.80) ** 2 + (y - cy) ** 2) - r * 1.12)
        guia = np.maximum(np.clip(1.4 - ov, 0, 1), np.clip(1.2 - np.abs(x - cx - (y - cy) * 0.03), 0, 1) * (np.abs(y - cy) < r * 2.1))
        guia = np.maximum(guia, np.clip(1.2 - np.abs(y - cy - (x - cx) * 0.05), 0, 1) * (np.abs(x - cx) < r * 1.9))
        if self.en_solo(t):
            # Un objeto se encaja con una caja, no con el óvalo de una cabeza.
            m = w * self.ancla(t, 0.0)[2] * 0.158
            dx, dy = np.abs(x - cx), np.abs(y - cy)
            guia = np.maximum(np.clip(1.3 - np.abs(dx - m * 0.262), 0, 1) * (dy < m * 0.62), np.clip(1.3 - np.abs(dy - m * 0.522), 0, 1) * (dx < m * 0.40))
            guia = np.maximum(guia, np.clip(1.0 - np.minimum(dx, dy), 0, 1) * (dy < m * 0.62) * (dx < m * 0.40))
        guia = A.temblar(guia, kk % 3, w * 0.002, w * 0.2)
        fondo = base * (1 - (guia * 0.26)[..., None] * (1 - np.array(self.LAPIZ, np.float32)))
        # Rayado suelto detrás de la figura, para que se despegue del papel.
        zona = np.clip(1 - np.hypot((x - cx * 0.86) / (w * 0.44), (y - cy - h * 0.13) / (h * 0.22)), 0, 1)
        t1 = A.rayado(h, w, -0.72, w / 120, kk % 4 + 90)
        fondo = fondo * (1 - (A.paso(zona * 0.9 - t1 * 0.72, 0.0, 0.25) * 0.30 * (1 - 0.9 * p) * (0.6 + 0.6 * fibra))[..., None] * (1 - np.array(self.LAPIZ, np.float32)))
        dib = A.grafito(q, kk, None, self.LAPIZ, self.PAPEL)
        s = A.pantallas(q)
        if p > 0:
            ac = A.bgr(self.ac)
            n = A.nube(h, w, w * 0.10, 17, 4)
            d = np.hypot(x - cx, y - cy - h * 0.05) / w
            m = A.paso(p * 1.75 - d - n * 0.30, 0.0, 0.035)
            filo = A.paso(p * 1.75 - d - n * 0.30, 0.0, 0.020) * (1 - A.paso(p * 1.75 - d - n * 0.30, 0.020, 0.075))
            man = A.pincelada(h, w, w * 0.5, h * 0.645, w * 0.86, h * 0.58, 3) * (0.72 + 0.28 * A.nube(h, w, w * 0.2, 19, 4))
            f2 = fondo * (1 - (man * m * 0.92)[..., None] * (1 - ac))
            fondo = f2 * (1 - (filo * man * 0.18)[..., None])
            ag = A.acuarela(q, k)
            col = self.PAPEL * ag
            # Con el color puesto el rayado se retira y queda la línea.
            suave = np.clip(1 - (1 - dib / np.array(self.PAPEL, np.float32)) * (1 - 0.72 * m[..., None]), 0, 1)
            li = A.temblar(A.lineas(q, 1.6 * w / 1080 + 0.5, 0.8, 0.62), kk, w * 0.0014, w * 0.05)
            pin = col * suave * (1 - (li * 0.55)[..., None] * (1 - np.array(self.LAPIZ, np.float32)))
            dib = A.mezcla(dib, pin * (1 - (filo * 0.20)[..., None]), m)
        r = A.mezcla(fondo, dib, al)
        if s is not None:
            r = A.mezcla(r, s[0] * (0.94 + 0.06 * fibra)[..., None], s[1])
        return np.clip(r, 0, 1)
