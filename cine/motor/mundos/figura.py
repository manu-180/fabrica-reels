import math

from .. import color as C
from .. import formas as F
from .. import letras as L
from .. import materiales as M
from .. import pieles as Q
from .escenario import Escenario

"""Figura de colección: el personaje de anime en PVC, sobre su base con nombre, fotografiado como producto."""


class Mundo(Escenario):
    vista = dict(vista='Khronos PBR Neutral', contraste='None', movimiento=0.35, muestras=20, rebotes=4)
    post = dict(resplandor=0.10, umbral=0.80, vineta=0.16, grano=0.008)
    PISO = 0.075
    HONDO = 0.55

    def ambiente(self):
        c = self.ctx
        d = c.conf.get('ambiente', {})
        s = d.get('lado', 1)
        self.fondo_c = C.lineal(d['pared']) if d.get('pared') else C.fundir(self.ac, (1, 1, 1), d.get('claro', 0.55), 1.05)
        M.fondo_liso(c, (0.92, 0.95, 1.0), 0.42)
        pared = M.simple(c, 'ciclorama', self.fondo_c, rug=0.9)
        # Piso y pared son una sola curva: sin esquina no hay horizonte y el ojo va a la figura.
        n, r, y0 = 16, 1.6, 2.6
        perfil = [(-9.0, 0.0)] + [(y0 - r + r * math.sin(a), r - r * math.cos(a)) for a in (i / n * math.pi / 2 for i in range(n + 1))] + [(y0, 9.0)]
        vs = [(x, y, z) for y, z in perfil for x in (-9, 9)]
        cs = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(perfil) - 1)]
        c.objeto('ciclorama', F.malla('ciclorama', vs, cs, True), pared)
        M.lampara(c, 'AREA', (-2.2 * s, -2.0, 3.0), (0, 0, 1.2), watts=135, tam=1.7, color=(1.0, 0.96, 0.90))
        M.lampara(c, 'AREA', (2.3 * s, -1.2, 1.7), (0, 0, 1.2), watts=30, tam=1.6, color=(0.88, 0.93, 1.0))
        M.lampara(c, 'AREA', (1.5 * s, 1.6, 2.6), (0, 0, 1.4), watts=95, tam=0.9)
        self.peana()

    def peana(self):
        c = self.ctx
        d = c.conf.get('ambiente', {})
        g = self.g_base = c.vacio('peana')
        h = self.PISO
        neg = M.simple(c, 'peana', C.lineal('#17181D'), rug=0.22, capa=0.8, capa_rug=0.05)
        borde = M.simple(c, 'filete', self.ac, rug=0.3, capa=0.5)
        c.objeto('disco', F.cilindro(0.44, h, 0.012, 96), neg, g)
        c.objeto('filete', F.torno([(0.4405, h * 0.42), (0.4445, h * 0.44), (0.4445, h * 0.60), (0.4405, h * 0.62)], 96, 0), borde, g)
        if d.get('nombre'):
            plac = c.vacio('placa', g)
            b = L.bloque(c, d['nombre'], 0.44, 0.055, M.simple(c, 'placa-letra', C.lineal('#F6F3EC'), rug=0.4), None, padre=plac, mayus=True, extr_abs=0.004, bisel=0.0, seg=1, ratio=9, aire=0.1, max_lineas=1)
            b.raiz.location = (0, -0.452, h * 0.5 - b.alto / 2)
        v = d.get('gira')
        if v:
            c.mover(g, rot=lambda t: (0, 0, math.radians(v[0] + (v[1] - v[0]) * t / c.duracion)))

    def vestir(self, p, a):
        t = {k: (self.ac if v == 'acento' else C.lineal(v)) for k, v in a.get('tintes', {}).items()}
        Q.figura(p, self.ctx, t)

    def tintas(self):
        osc = C.luminancia(self.fondo_c) > 0.30
        return [(C.lineal('#16171B') if osc else C.lineal('#FFFFFF'), 1.0), (C.legible(self.ac, self.fondo_c, 2.9), 1.0)]
