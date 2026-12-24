from .. import acabados as A
from .realista import Mundo as Realista

"""Óleo en movimiento: la toma de cine repintada a pincel, un cuadro nuevo cada dos."""


class Mundo(Realista):
    cada, camara_a_saltos = 2, True
    vista = dict(vista='AgX', contraste='AgX - Medium High Contrast', movimiento=0.0, muestras=14)
    post = dict(resplandor=0.08, umbral=0.82, vineta=0.20, grano=0.010, tonos=((-0.012, 0.004, 0.022), (0.018, 0.006, -0.018)))
    titulo = dict(sombra=0.35)

    def tintas(self):
        from .. import color as C
        return [(C.lineal('#FFF6E4'), 1.0), (C.legible(self.ac, (0.02, 0.02, 0.02), 4.5), 1.0)]

    def acabado(self, q, k, t):
        import cv2
        import numpy as np
        a = q['img']
        lab = cv2.cvtColor(np.clip(a, 0, 1), cv2.COLOR_BGR2LAB)
        lab[..., 1:] *= 1.30
        lab[..., 0] = 100 * np.clip(lab[..., 0] / 100, 0, 1) ** 0.90
        return A.oleo(np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR), 0, 1), k % 6, self.ctx.conf.get('pincel', 1.0))
