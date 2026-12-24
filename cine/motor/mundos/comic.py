import math

import numpy as np

from .. import acabados as A
from .. import color as C
from .. import materiales as M
from .. import pieles as Q
from .escenario import Escenario

"""Historieta impresa: tinta a pincel, sombras con trama de puntos, colores plenos y la figura que se sale de la viñeta."""

TINTA = (0.075, 0.045, 0.055)


class Mundo(Escenario):
    cada, camara_a_saltos = 2, True
    ancho, alto, salida = 1080, 1920, 'capas'
    vista = dict(vista='Standard', contraste='None', movimiento=0.0, muestras=10, rebotes=1)
    post = {}
    TAPA = -0.028
    titulo = dict(borde=((0.055, 0.045, 0.075), 0.0095), dura=((0.055, 0.045, 0.075), 0.011, 0.014))

    def ambiente(self):
        d = self.ctx.conf.get('ambiente', {})
        s = d.get('lado', 1)
        M.fondo_liso(self.ctx, (0.55, 0.6, 0.8), 0.32)
        self.sol((-1.5 * s, -1.9, 1.5), 3.0)
        self.sol((1.9 * s, 1.1, 0.7), 2.2)
        self.fondos = [A.bgr(C.lineal(x)) if x != 'acento' else A.bgr(self.ac) for x in d.get('colores', ['acento', '#FFD23F'])]

    def tintas(self):
        d = self.ctx.conf.get('ambiente', {})
        return [(C.lineal('#FFFFFF'), 1.0), (C.lineal(d.get('fuerte', '#FFE14A')), 1.0)]

    def vestir(self, p, a):
        Q.realista(p, self.ctx, sss=0.0)
        p.abre_ojos()

    def acabado(self, q, k, t):
        h, w = q['alfa'].shape
        e = self.estacion(t)
        base = self.fondos[e['i'] % len(self.fondos)]
        u, v = self.cara_en(t)
        q['mirada'] = self.mirada(t, h, w)
        ry, d = A.rayos(h, w, u * w, v * h, 17, e['i'])
        claro = np.clip(base * 0.62 + 0.40, 0, 1)
        f = A.mezcla(np.ones((h, w, 3), np.float32) * base, claro, ry)
        lado = w / 46
        dens = np.clip((d / w - 0.50) * 0.85, 0, 0.62)
        f = A.mezcla(f, base * np.array([0.62, 0.50, 0.62], np.float32), A.tramado(dens, A.puntos(h, w, lado, 0.35), lado))
        # Al entrar cada viñeta hay un golpe de luz detrás de la figura.
        g = np.exp(-max(0.0, t - e['t0']) / 0.10) if e['i'] else 0.0
        f = f + (1 - f) * g * 0.85
        m, y, x = w * 0.034, *np.mgrid[0:h, 0:w].astype(np.float32)
        dentro = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y))
        marco = np.clip(dentro - m + 0.5, 0, 1)
        linea = np.clip(dentro - m + w * 0.0062, 0, 1) * (1 - np.clip(dentro - m - w * 0.0010, 0, 1))
        f = A.mezcla(np.ones_like(f) * np.array([0.93, 0.965, 0.98], np.float32), f, marco)
        f = A.mezcla(f, np.array(TINTA, np.float32), linea)
        fig, al = A.historieta(q, k, tinta=TINTA)
        s = A.pantallas(q)
        if s is not None:
            fig = A.mezcla(fig, s[0], s[1])
        cont = A.silueta(al, w * 0.0052)
        som = A.corrida(A.silueta(al, w * 0.004), w * 0.020 * -1, w * 0.012) * marco
        f = f * (1 - 0.34 * som[..., None])
        f = A.mezcla(f, np.array(TINTA, np.float32), cont)
        f = A.mezcla(f, fig, al)
        return A.imprenta(f, k)
