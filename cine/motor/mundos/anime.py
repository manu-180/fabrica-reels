import math

import bpy

from .. import color as C
from .. import formas as F
from .. import materiales as M
from .. import pieles as Q
from ..tiempo import tramo
from .escenario import Escenario

"""Anime: color plano con una sola sombra, contorno de tinta y fondos pintados. Los dibujos cambian de a dos cuadros y la
cámara va pareja, como en la animación japonesa. No hay luz rebotada: por eso se renderiza en segundos y sin ruido."""


class Mundo(Escenario):
    cada = 2
    vista = dict(vista='Standard', contraste='None', movimiento=0.0, muestras=20, rebotes=0, dibujo=True)
    post = dict(resplandor=0.16, umbral=0.84, vineta=0.10)
    titulo = dict(borde=((0.05, 0.035, 0.05), 0.0085))
    TAPA = 0.006
    SOL = (1.5, 2.3, 1.5)
    SOMBRA = (0.60, 0.55, 0.80)
    LINEA = (0.030, 0.016, 0.022)

    def ambiente(self):
        c = self.ctx
        d = c.conf.get('ambiente', {})
        M.fondo_liso(c, (0.5, 0.7, 0.9), 1.0)
        self.telon = self.fondo_foto(d.get('fondo', 'calle'), 9.0, d.get('z', 1.45), d.get('agranda', 0.62), d.get('fuerza', 1.0), d.get('x', 0.0), d.get('tinte'))
        s = d.get('lado', 1)
        x, y, z = self.SOL
        M.lampara(c, 'SUN', (0, 0, 5), (-x * s, y, 5 - z * 1.0), watts=math.pi, angulo=0.0)
        M.lampara(c, 'SUN', (0, 0, 5), (x * s * 1.3, -2.0, 5 - 0.9), watts=math.pi * 0.8, angulo=0.0)
        for r in d.get('rafagas', []):
            self.rafaga(*r)

    def tintas(self):
        return [(C.lineal('#FFFFFF'), 1.0), (C.legible(self.ac, (0.05, 0.035, 0.05), 4.2), 1.0)]

    def rafaga(self, t0, t1, color=None):
        """Líneas de velocidad detrás del personaje: el recurso clásico para el golpe de efecto."""
        c = self.ctx
        m = M.Mat(c, 'rafaga')
        co = m.n('TexCoord').outputs['Object']
        s = m.n('SeparateXYZ')
        m.une(co, s.inputs[0])
        ang = m.sube('ARCTAN2', s.outputs[2], s.outputs[0])
        r = m.sube('SQRT', m.sube('ADD', m.sube('MULTIPLY', s.outputs[0], s.outputs[0]), m.sube('MULTIPLY', s.outputs[2], s.outputs[2])))
        v = m.n('CombineXYZ')
        m.une(m.sube('MULTIPLY', ang, 9.0), v.inputs[0])
        w = m.n('Value', 'paso')
        m.une(w.outputs[0], v.inputs[1])
        n = m.n('TexNoise', noise_dimensions='2D')
        n.inputs['Scale'].default_value = 3.4
        n.inputs['Detail'].default_value = 3.0
        n.inputs['Roughness'].default_value = 0.72
        m.une(v.outputs[0], n.inputs['Vector'])
        # Cuanto más lejos del centro, más ancho el rayo: así apunta a la cara y no la tapa.
        k = m.sube('GREATER_THAN', m.sube('ADD', n.outputs[0], m.sube('MULTIPLY', m.sube('SUBTRACT', r, 1.6), 0.085)), 0.56)
        ac = color or self.ac
        col = m.mix(k, C.fundir(ac, (1, 1, 1), 0.80), ac)
        o = c.objeto('rafaga', F.plano(9, 14), m.cerrar(m.emisor(col, 1.0)), None, (0, 6.0, 1.55))
        o.visible_shadow = False
        c.valor(m.m.node_tree, 'nodes["paso"].outputs[0].default_value', lambda t: math.floor(t * 12) * 3.7)
        c.mover(o, visible=lambda t: t0 <= t < t1)
        return o

    def vestir(self, p, a):
        t = {k: (self.ac if v == 'acento' else C.lineal(v)) for k, v in a.get('tintes', {}).items()}
        Q.anime(p, self.ctx, t, linea=self.LINEA, sombra=self.SOMBRA, grosor=a.get('linea', 0.0020))

    def crear(self, rol, color, acabado):
        if acabado in ('emisor', 'vidrio'):
            return super().crear(rol, color, acabado)
        m = M.Mat(self.ctx, rol)
        return m.cerrar(Q.dibujo(self.ctx, m, color, C.por(color, 0.62), None))
