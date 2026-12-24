import math

import numpy as np

from .. import acabados as A
from .. import color as C
from .. import formas as F
from .. import materiales as M
from .. import pieles as Q
from .escenario import Escenario

"""Policial en blanco y negro: persiana, sombrero, humo y lluvia. Lo único con color es lo que hay que mirar."""


class Mundo(Escenario):
    vista = dict(vista='AgX', contraste='AgX - High Contrast', movimiento=0.4, muestras=20, rebotes=2)
    post = dict(resplandor=0.24, umbral=0.62, vineta=0.42, grano=0.034)
    titulo = dict(sombra=0.45)
    HONDO, TAPA = 0.42, -0.004

    def ambiente(self):
        c = self.ctx
        d = c.conf.get('ambiente', {})
        s = self.s = d.get('lado', 1)
        M.fondo_liso(c, (1, 1, 1), 0.012)
        m = M.Mat(c, 'revoque')
        v = m.coord('Object', 1.0)
        man = m.ruido(v, 1.1, 5, 0.6, 0.6)
        col = m.mix(m.rampa(man, [(0.3, 0.0), (0.72, 1.0)]), (0.16, 0.16, 0.16), (0.30, 0.30, 0.30))
        pared = m.cerrar(m.cuerpo(col, rug=0.82, normal=m.relieve(m.ruido(v, 9, 6, 0.7), 0.35, 0.02), espec=0.25))
        o = c.objeto('pared', F.plano(14, 9), pared, None, (0, 1.55, 2.2))
        o.visible_glossy = False
        foco, meta = np.array((-3.3 * s, -2.5, 3.0)), np.array((0.12 * s, 0.35, 1.42))
        M.lampara(c, 'SPOT', tuple(foco), tuple(meta), watts=d.get('clave', 950), tam=0.018, angulo=46)
        # La persiana está de verdad entre el farol y la persona: las rayas doblan sobre la cara y siguen en la pared.
        dir_ = (meta - foco) / np.linalg.norm(meta - foco)
        cen = foco + dir_ * 1.05
        neg = M.simple(c, 'tablilla', (0.02, 0.02, 0.02), rug=0.8)
        g = c.vacio('persiana')
        g.location = tuple(cen)
        g.rotation_euler = (0, 0, math.atan2(dir_[1], dir_[0]) - math.pi / 2)
        inc = math.asin(-dir_[2])
        self.tablas = []
        for i in range(-13, 14):
            t = c.objeto('tablilla', F.caja(2.4, 0.034, 0.0016, 0.0004, 1), neg, g, (0, 0, i * 0.040))
            t.visible_camera = False
            self.tablas.append(t)
        abre = d.get('abre', [[0, 0.30], [99, 0.30]])
        f = lambda t: math.radians(90) - inc - math.radians(90) * (np.interp(t, [x[0] for x in abre], [x[1] for x in abre]))
        for x in self.tablas:
            c.mover(x, rot=lambda t: (f(t), 0, 0))
        M.lampara(c, 'AREA', (1.5 * s, 1.2, 2.5), (0, 0, 1.5), watts=d.get('contra', 30), tam=0.35)
        # Bajo el ala del sombrero no llega nada: este rebote chico es lo que deja leer los ojos.
        M.lampara(c, 'AREA', (-0.7 * s, -1.7, 1.15), (0, 0, 1.62), watts=d.get('relleno', 7), tam=0.5)

    def tintas(self):
        return [(C.lineal('#F4F1EA'), 1.0), (C.legible(self.ac, (0.01, 0.01, 0.01), 4.6), 1.0)]

    def vestir(self, p, a):
        Q.realista(p, self.ctx, sss=0.08)
        if a.get('sombrero'):
            self.sombrero(p)

    def sombrero(self, p):
        """Un fedora: copa hundida adelante, cinta y ala que cae sobre los ojos."""
        c = self.ctx
        copa = F.torno([(0.098, -0.002), (0.140, -0.003), (0.178, -0.004), (0.186, 0.000), (0.178, 0.004), (0.140, 0.005), (0.1070, 0.006), (0.103, 0.055), (0.095, 0.098), (0.078, 0.118), (0.045, 0.126), (0.0, 0.128)], 64, 0)
        for v in copa.vertices:
            x, y, z = v.co
            r = math.hypot(x, y)
            y *= 1.20
            if z > 0.05:
                k = min(1.0, (z - 0.05) / 0.07)
                x *= 1 - 0.30 * k * max(0.0, -y / 0.12)
                z -= 0.026 * k * math.exp(-(x / 0.030) ** 2)
            if r > 0.112:
                k = (r - 0.112) / 0.07
                z += 0.030 * k * (abs(x) / r) ** 2 - 0.016 * k * max(0.0, -y / r)
            v.co = (x, y, z)
        fie = M.simple(c, 'fieltro', (0.055, 0.055, 0.058), rug=0.9, pelusa=0.5)
        g = c.vacio('sombrero')
        o = c.objeto('copa', copa, fie, g)
        o.modifiers.new('s', 'SUBSURF').render_levels = 1
        cinta = F.torno([(0.1086, 0.007), (0.1064, 0.038), (0.1030, 0.039)], 64, 0)
        for v in cinta.vertices:
            v.co.y *= 1.20
        c.objeto('cinta', cinta, M.simple(c, 'cinta', (0.012, 0.012, 0.013), rug=0.35), g)
        h = p.arm.data.bones[p.huesos['cabeza']].head_local
        alto = p.info['alto']
        p.lleva(g, 'cabeza', (h.x, h.y - 0.022, alto - 0.088), (math.radians(-7), 0, 0))

    def acabado(self, q, k, t):
        a = q['img']
        h, w = a.shape[:2]
        l = A.lum(a)
        l = np.clip(l * 1.10, 0, 1)
        l = l * 0.35 + A.paso(l, 0.04, 0.86) * 0.65
        # Humo: dos capas quietas, más grandes que el cuadro, que se cruzan a distinta velocidad.
        T = self.ctx.duracion
        if not hasattr(self, '_humo'):
            self._humo = [A.nube(int(h + v * T * w * 0.6) + 2, int(w + v * T * w) + 2, w * e, s, 4) for v, e, s in ((0.030, 0.55, 3), (0.046, 0.34, 8))]
        capas = []
        for (v, sx), hu in zip(((0.030, 1), (0.046, -1)), self._humo):
            x0 = int((t if sx > 0 else T - t) * v * w)
            y0 = int(t * v * w * 0.6)
            capas.append(hu[y0:y0 + h, x0:x0 + w])
        humo = capas[0] * capas[1]
        y = np.linspace(0, 1, h, dtype=np.float32)[:, None]
        l = 1 - (1 - l) * (1 - 0.20 * humo * (0.35 + 0.65 * y))
        r = np.dstack([l * 1.035, l * 1.0, l * 0.985])
        return np.clip(r, 0, 1)
