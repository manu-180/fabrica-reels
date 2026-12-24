import math

from .. import color as C
from .. import formas as F
from .. import letras as L
from .. import materiales as M
from .. import pieles as Q
from .escenario import Escenario

"""Museo: la persona es una estatua de mármol sobre un pedestal con su chapa. La cámara y la luz se mueven; ella, casi nada."""


class Mundo(Escenario):
    vista = dict(vista='AgX', contraste='AgX - Medium High Contrast', movimiento=0.4, muestras=22, rebotes=3)
    post = dict(resplandor=0.14, umbral=0.78, vineta=0.30, grano=0.012, tonos=((-0.006, 0.000, 0.012), (0.014, 0.006, -0.010)))
    titulo = dict(sombra=0.30)
    PISO = 0.62
    HONDO = 0.55

    def ambiente(self):
        c = self.ctx
        d = c.conf.get('ambiente', {})
        s = d.get('lado', 1)
        muro = C.lineal(d['pared']) if d.get('pared') else C.por(C.fundir(self.ac, (0.02, 0.02, 0.03), 0.55), 0.55)
        M.fondo_liso(c, (0.6, 0.7, 1.0), 0.06)
        m = M.Mat(c, 'muro')
        v = m.coord('Object', 1.0)
        man = m.ruido(v, 0.8, 5, 0.6, 0.5)
        col = m.mix(m.rampa(man, [(0.3, 0.0), (0.72, 1.0)]), C.por(muro, 0.72), C.por(muro, 1.18))
        pared = m.cerrar(m.cuerpo(col, rug=0.86, normal=m.relieve(m.ruido(v, 14, 6, 0.7), 0.22, 0.02), espec=0.2))
        c.objeto('muro', F.plano(16, 11), pared, None, (0, 2.3, 4.0))
        # Molduras: dan escala de sala y cortan la luz rasante.
        mold = M.simple(c, 'moldura', C.por(muro, 1.25), rug=0.6)
        for x in (-2.35, 2.35):
            for z0, z1 in ((0.9, 4.4),):
                for (dx, w) in ((-0.95, 0.05), (0.95, 0.05)):
                    c.objeto('moldura', F.caja(w, 0.035, z1 - z0, 0.012), mold, None, (x + dx, 2.29, z0))
                for z in (z0, z1):
                    c.objeto('moldura', F.caja(1.95, 0.035, 0.05, 0.012), mold, None, (x, 2.29, z))
        piso = M.simple(c, 'piso', C.por(muro, 0.50), rug=0.22, capa=0.4, capa_rug=0.12)
        c.objeto('piso', F.plano(16, 14), piso, None, (0, -2.5, 0), (-math.pi / 2, 0, 0))
        self.pedestal(d)
        w = d.get('watts', 420)
        k = M.lampara(c, 'SPOT', (-2.0 * s, -2.3, 4.3), (0, 0, 1.9), watts=w, color=(1.0, 0.90, 0.76), tam=0.10, angulo=44)
        M.lampara(c, 'AREA', (1.9 * s, 1.5, 3.4), (0, 0, 1.9), watts=52, color=(0.72, 0.84, 1.0), tam=0.6)
        if d.get('prende'):
            t0 = d['prende']
            c.valor(k.data, 'energy', lambda t: w * (0.10 + 0.90 * min(1.0, max(0.0, (t - t0) / 0.10))))

    def pedestal(self, d):
        c = self.ctx
        h = self.PISO
        p = M.piedra(c, 'pedestal', (0.58, 0.55, 0.50), 1.1, 0.16, 0.6, 0.16)
        c.objeto('dado', F.caja(0.74, 0.74, h - 0.16, 0.012), p, None, (0, 0, 0.08))
        c.objeto('zocalo', F.caja(0.88, 0.88, 0.09, 0.014), p, None, (0, 0, 0))
        c.objeto('capitel', F.caja(0.86, 0.86, 0.085, 0.018), p, None, (0, 0, h - 0.085))
        if d.get('chapa'):
            br = M.simple(c, 'bronce', C.lineal('#C79A4B'), rug=0.28, metal=1.0)
            g = c.vacio('chapa')
            g.location = (0, -0.372, 0.27)
            c.objeto('chapa', F.caja(0.50, 0.012, 0.15, 0.004), br, g, (0, 0, 0))
            b = L.bloque(c, d['chapa'], 0.44, 0.11, M.simple(c, 'grabado', (0.03, 0.022, 0.012), rug=0.5), None, padre=g, mayus=True, extr_abs=0.002, bisel=0.0, seg=1, ratio=4, aire=0.32, max_lineas=2)
            b.raiz.location = (0, -0.0075, (0.15 - b.alto) / 2)

    def vestir(self, p, a):
        Q.marmol(p, self.ctx, C.lineal(a.get('piedra', '#EDE8DD')))

    def tintas(self):
        return [(C.lineal('#F7F1E4'), 1.0), (C.legible(self.ac, (0.02, 0.02, 0.02), 5.0), 1.0)]
