import math
import os

import bpy

from .. import color as C
from .. import formas as F
from .. import materiales as M
from .. import pieles as Q
from ..render import leer
from ..tiempo import tramo
from .escenario import Escenario

"""Anime: color plano con una sola sombra, contorno de tinta y fondos pintados. Los dibujos cambian de a dos cuadros y la
cámara va pareja, como en la animación japonesa. No hay luz rebotada: por eso se renderiza en segundos y sin ruido."""


class Mundo(Escenario):
    cada = 2
    vista = dict(vista='Standard', contraste='None', movimiento=0.0, muestras=20, rebotes=0, dibujo=True)
    post = dict(resplandor=0.16, umbral=0.84, vineta=0.10)
    titulo = dict(borde=((0.05, 0.035, 0.05), 0.0085))
    TAPA = -0.018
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

    # ---- los ojos por encima del flequillo ----
    OJOS = 0.88

    def segunda(self, k, dir_):
        """Un segundo render, sólo de la franja de los ojos y sin el pelo: en el dibujo japonés la mirada nunca se tapa."""
        c, p = self.ctx, self.gente[0]
        e, r = c.esc, c.esc.render
        t = c.tiempos[k]
        if self.en_solo(t):
            return None
        pose = self.f_camara(t)
        u, v = self.donde(pose, p.punto('cabeza', t, (0, -0.07, 0.075)))
        m = abs(self.donde(pose, p.punto('cabeza', t, (0, -0.07, 0.175)))[1] - v)
        if not (-0.1 < u < 1.1 and -0.1 < v < 1.1):
            return None
        b = (max(0.0, u - m * 1.9), min(1.0, u + m * 1.9), max(0.0, 1 - v - m * 0.95), min(1.0, 1 - v + m * 0.95))
        if b[1] - b[0] < 0.02 or b[3] - b[2] < 0.01:
            return None
        if not hasattr(self, '_llaves'):
            ms = {s.material for o in p.mallas for s in o.material_slots if s.material} | {x for o in p.mallas for x in o.data.materials if x}
            self._llaves = [n for x in ms for n in x.node_tree.nodes if n.name == 'solo_ojos']
            suyas = set(p.mallas)
            self._ajenas = [o for o in e.objects if o.type == 'MESH' and o not in suyas]
        antes = (r.film_transparent, r.image_settings.color_mode, r.filepath, [o.is_holdout for o in self._ajenas])
        for n in self._llaves:
            n.outputs[0].default_value = 1.0
        for o in self._ajenas:
            o.is_holdout = True
        r.use_border, r.use_crop_to_border = True, False
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = b
        r.film_transparent, r.image_settings.color_mode = True, 'RGBA'
        # Son muchos mechones uno atrás del otro: con el tope de siempre, el rayo se corta y el pelo sale negro.
        saltos, e.cycles.transparent_max_bounces = e.cycles.transparent_max_bounces, 256
        ruta = os.path.join(dir_, f'_o{k:05d}.png')
        r.filepath = ruta
        bpy.ops.render.render(write_still=True)
        im = leer(ruta)
        os.remove(ruta)
        r.use_border = False
        for n in self._llaves:
            n.outputs[0].default_value = 0.0
        for o, x in zip(self._ajenas, antes[3]):
            o.is_holdout = x
        r.film_transparent, r.image_settings.color_mode, r.filepath = antes[:3]
        e.cycles.transparent_max_bounces = saltos
        return im

    def vestir(self, p, a):
        t = {k: (self.ac if v == 'acento' else C.lineal(v)) for k, v in a.get('tintes', {}).items()}
        Q.anime(p, self.ctx, t, linea=self.LINEA, sombra=self.SOMBRA, grosor=a.get('linea', 0.0020))

    def crear(self, rol, color, acabado):
        if acabado in ('emisor', 'vidrio'):
            return super().crear(rol, color, acabado)
        m = M.Mat(self.ctx, rol)
        return m.cerrar(Q.dibujo(self.ctx, m, color, C.por(color, 0.62), None))
