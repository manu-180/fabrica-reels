import numpy as np

from .. import acabados as A
from .. import color as C
from .. import materiales as M
from .anime import Mundo as Anime
from .escenario import Escenario

"""Manga: tinta negra, tramas grises y papel. El único color de la página es el de la marca."""


class Mundo(Anime):
    cada, camara_a_saltos = 2, True
    ancho, alto, salida = 1080, 1920, 'recorte'
    vista = dict(vista='Standard', contraste='None', movimiento=0.0, muestras=14, rebotes=0, dibujo=True)
    post = {}
    TAPA = -0.022
    PAPEL = np.array([0.935, 0.965, 0.975], np.float32)
    SOMBRA = (0.42, 0.42, 0.42)
    LINEA = (0.0, 0.0, 0.0)

    def ambiente(self):
        d = self.ctx.conf.get('ambiente', {})
        M.fondo_liso(self.ctx, (1, 1, 1), 1.0)
        s = d.get('lado', 1)
        x, y, z = self.SOL
        self.sol((-x * s, -y, z), 3.14159, 0.0)
        self.titulo = dict(borde=((0.98, 0.97, 0.945), 0.0105))
        self._fondo = None

    def tintas(self):
        return [(C.lineal('#0B0A0C'), 1.0), (C.legible(self.ac, (0.9, 0.9, 0.88), 2.9), 1.0)]

    def fondo_manga(self, cual, w):
        """Un fondo de fotocopia: la foto llevada a línea, dos tramas y blanco, como lo hacen en los estudios de manga."""
        import cv2
        a = self.foto2d(cual)
        a = cv2.resize(a, None, fx=1.5, fy=1.5, interpolation=cv2.INTER_CUBIC)
        l = A.lum(A.kuwahara(a, 5))
        lo, hi = np.percentile(l, (3, 92))
        l = np.clip((l - lo) / (hi - lo), 0, 1)
        li = A.trazo(A.lum(a), 1.3, 20, 0.62, 10)
        dens = np.select([l > 0.62, l > 0.40, l > 0.20], [0.0, 0.16, 0.42], 0.80).astype(np.float32)
        h, w_ = l.shape
        m = np.maximum(A.tramado(np.clip(dens, 0, 0.7), A.puntos(h, w_, w_ / 210, 0.785), w_ / 210), (dens > 0.7) * 1.0)
        m = np.maximum(m, 1 - li)
        return np.repeat((1 - m)[..., None], 3, 2).astype(np.float32)

    def acabado(self, q, k, t):
        h, w = q['alfa'].shape
        e = self.estacion(t)
        d = self.ctx.conf.get('ambiente', {})
        u, v = self.cara_en(t)
        modo = e.get('fondo', 'foco')
        f = np.ones((h, w, 3), np.float32)
        if modo == 'lugar':
            if self._fondo is None:
                self._fondo = self.fondo_manga(d.get('fondo', 'dib-calle'), w)
            f = self.telon2d(self._fondo, t, w, h, 6.0, 1.5, d.get('metros', 5.2))
            f = 1 - (1 - f) * 0.62
        elif modo == 'negro':
            f = f * 0.045
            m = A.foco(h, w, u * w, v * h, k // 2, 120, 0.34, 0.60, 0.016)
            f = f + m[..., None] * 0.93
        else:
            m = A.foco(h, w, u * w, v * h, k // 2, 170, 0.40, 0.74, 0.013)
            f = f * (1 - m[..., None] * 0.95)
        fig, al = A.manga(q['img'], q['alfa'], k, ojos=q.get('ojos'), boca=self.zona(t, h, w, [(0, -0.085, -0.014)], 0.042, 0.032))
        halo = A.silueta(al, w * 0.0085)
        f = A.mezcla(f, np.ones(3, np.float32) * (0.0 if modo == 'negro' else 1.0), halo * (1.0 if modo != 'negro' else 0.0))
        r = A.mezcla(f, np.repeat(fig[..., None], 3, 2), al)
        g = np.exp(-max(0.0, t - e['t0']) / 0.09) if e['i'] else 0.0
        r = r + (1 - r) * g * 0.9
        fibra = A.nube(h, w, 3.0, 31, 2)
        return np.clip(r * self.PAPEL * (0.975 + 0.035 * fibra)[..., None] + 0.030, 0, 1)
