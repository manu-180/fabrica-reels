import math
import random

from .. import color as C
from .. import formas as F
from .. import materiales as M
from .. import pieles as Q
from ..tiempo import lim, resorte, sale, tramo
from .escenario import Escenario

"""Maqueta de pocas caras: una isla que flota, árboles facetados y un personaje tallado a planos. Todo lo que aparece, se arma."""


class Mundo(Escenario):
    vista = dict(vista='Khronos PBR Neutral', contraste='None', movimiento=0.35, muestras=16, rebotes=4)
    post = dict(resplandor=0.10, umbral=0.84, vineta=0.10)
    HONDO = 0.9
    AIRE = 0.36
    TAPA = -0.034

    def ambiente(self):
        c = self.ctx
        d = c.conf.get('ambiente', {})
        s = d.get('lado', 1)
        alto = C.lineal(d.get('cenit', '#3E7FD6'))
        bajo = C.lineal(d.get('horizonte', '#FFD9B0'))
        M.cielo(c, alto, bajo, altura=0.55, fuerza=0.85, suelo=bajo)
        M.lampara(c, 'SUN', (-3 * s, -4, 6), (0, 0, 0.6), watts=3.4, color=(1.0, 0.90, 0.74), angulo=2.0)
        self.rnd = random.Random(c.conf['clave'])
        self.isla()
        for i, (x, y, k) in enumerate(d.get('arboles', [(-1.05, 0.9, 1.0), (1.35, 1.25, 1.25), (-1.75, 0.2, 0.7), (1.7, 0.1, 0.62)])):
            self.arbol(x, y, k, i)
        for i in range(5):
            self.nube(i)
        if d.get('arma'):
            self.pagina(d['arma'])
        if d.get('claro'):
            self.titulo = dict(sombra=0.0)

    def plano(self, nombre, color, **k):
        return M.simple(self.ctx, nombre, color, rug=k.pop('rug', 0.75), **k)

    def isla(self):
        c, r = self.ctx, self.rnd
        anillos = [(2.55, 0.0), (2.62, -0.10), (2.35, -0.42), (1.70, -0.95), (1.05, -1.55), (0.42, -2.15)]
        n = 13
        vs, cs = [(0, 0, 0.0)], []
        for j, (rad, z) in enumerate(anillos):
            for i in range(n):
                a = 2 * math.pi * (i + 0.5 * (j % 2)) / n
                k = rad * r.uniform(0.92, 1.08)
                vs.append((k * math.cos(a), k * math.sin(a), z + (r.uniform(-0.09, 0.09) if j > 1 else 0)))
        for i in range(n):
            cs.append((0, 1 + i, 1 + (i + 1) % n))
        pasto = c.objeto('pasto', F.malla('pasto', vs[:1 + n], cs, False), self.plano('pasto', C.lineal('#7DB64A')))
        cs2 = []
        for j in range(len(anillos) - 1):
            for i in range(n):
                a, b = 1 + j * n + i, 1 + j * n + (i + 1) % n
                a2, b2 = a + n, b + n
                if j % 2 == 0:
                    cs2 += [(a, a2, b), (b, a2, b2)]
                else:
                    cs2 += [(a, a2, b2), (a, b2, b)]
        cs2.append(tuple(1 + (len(anillos) - 1) * n + i for i in range(n))[::-1])
        cs2 = [tuple(reversed(q)) for q in cs2]
        tierra = F.malla('tierra', vs, cs2, False)
        tierra.materials.append(self.plano('borde', C.lineal('#5E9A3A')))
        tierra.materials.append(self.plano('tierra', C.lineal('#A8714A')))
        tierra.materials.append(self.plano('piedra', C.lineal('#7E6A66')))
        for f in tierra.polygons:
            z = sum(tierra.vertices[i].co.z for i in f.vertices) / len(f.vertices)
            f.material_index = 0 if z > -0.08 else 1 if z > -0.72 else 2
        c.objeto('tierra', tierra)
        for i in range(16):
            a, d = r.uniform(0, 6.28), r.uniform(0.9, 2.3)
            x, y = d * math.cos(a), d * math.sin(a)
            if abs(x) < 0.45 and y < 0.4:
                continue
            m = F.esfera(r.uniform(0.05, 0.13), 1)
            for v in m.vertices:
                v.co.z *= 0.6
            for f in m.polygons:
                f.use_smooth = False
            c.objeto('piedrita', m, self.plano('piedra', C.lineal('#9A8F8C')), None, (x, y, 0.02), (0, 0, r.uniform(0, 6)))
        del pasto

    def arbol(self, x, y, k, i):
        c, r = self.ctx, self.rnd
        g = c.vacio('arbol')
        g.location = (x, y, 0)
        tronco = F.torno([(0.0, 0.0), (0.085, 0.0), (0.055, 0.5), (0.0, 0.5)], 6, 1)
        c.objeto('tronco', tronco, self.plano('tronco', C.lineal('#8A5A3C')), g)
        for j, (rad, z, h) in enumerate(((0.52, 0.38, 0.72), (0.42, 0.78, 0.62), (0.29, 1.14, 0.56))):
            m = F.torno([(rad * 0.55, z + 0.05), (rad, z), (0.0, z + h)], 7, 1)
            for v in m.vertices:
                v.co.x *= r.uniform(0.93, 1.07)
                v.co.y *= r.uniform(0.93, 1.07)
            for f in m.polygons:
                f.use_smooth = False
            c.objeto('copa', m, self.plano(f'copa{j}', C.lineal(('#2E7D5B', '#3C9466', '#4FAE74')[j])), g, None, (0, 0, r.uniform(0, 1)))
        a = r.uniform(0, 6)
        c.mover(g, rot=lambda t: (0.012 * math.sin(1.7 * t + a), 0.016 * math.sin(1.3 * t + a * 2), a), esc=k)

    def nube(self, i):
        c, r = self.ctx, self.rnd
        g = c.vacio('nube')
        for j in range(4):
            m = F.esfera(r.uniform(0.28, 0.5), 1)
            for f in m.polygons:
                f.use_smooth = False
            c.objeto('nube', m, self.plano('nube', (0.95, 0.96, 1.0), rug=1.0), g, ((j - 1.5) * 0.42, r.uniform(-0.1, 0.1), r.uniform(-0.05, 0.12)))
        x, y, z = (-3.4, 2.9, -2.2, 3.6, 0.4)[i], (4.5, 5.5, 7.0, 3.6, 8.0)[i], (2.6, 3.3, 4.1, 0.3, 1.7)[i]
        v = r.uniform(0.05, 0.10)
        c.mover(g, loc=lambda t: (x + v * t, y, z))

    def estorbos(self, t):
        t0 = self.ctx.conf.get('ambiente', {}).get('arma')
        return super().estorbos(t) + ([(-0.81, 0.83, 1.88), (0.81, 0.83, 1.88)] if t0 else [])

    def pagina(self, t0):
        """La página se levanta con bloques que llegan volando y encajan: encabezado, foto, textos y botón."""
        c = self.ctx
        g = c.vacio('pagina')
        g.location = (0.0, 0.95, 0.12)
        g.rotation_euler = (0, 0, 0)
        ac = self.ac
        W = 1.62
        bl = C.lineal('#FBF8F2')
        gris = C.lineal('#D9D4CB')
        piezas = [((0, 0, 0), (W, 0.12, 0.10), C.lineal('#2B2D3A')), ((0, 0, 0.12), (W, 0.08, 1.62), bl),
                  ((0, -0.07, 1.56), (W, 0.10, 0.18), C.lineal('#2B2D3A')), ((-0.66, -0.13, 1.60), (0.09, 0.05, 0.09), ac), ((-0.52, -0.13, 1.60), (0.09, 0.05, 0.09), C.lineal('#F6C24A')),
                  ((0, -0.08, 1.02), (1.42, 0.07, 0.46), C.fundir(ac, (1, 1, 1), 0.35)), ((-0.34, -0.12, 1.02), (0.40, 0.06, 0.26), C.fundir(ac, (1, 1, 1), 0.65)), ((0.32, -0.12, 1.02), (0.52, 0.06, 0.36), ac),
                  ((-0.48, -0.08, 0.60), (0.44, 0.07, 0.32), gris), ((0.0, -0.08, 0.60), (0.44, 0.07, 0.32), gris), ((0.48, -0.08, 0.60), (0.44, 0.07, 0.32), gris),
                  ((-0.30, -0.08, 0.44), (0.80, 0.05, 0.06), C.lineal('#8C8791')), ((0.40, -0.09, 0.26), (0.58, 0.09, 0.16), ac), ((-0.40, -0.08, 0.32), (0.60, 0.05, 0.05), C.lineal('#8C8791'))]
        r = self.rnd
        for i, (pos, dim, col) in enumerate(piezas):
            o = c.objeto('pieza', F.caja(*dim, 0.012, 1), self.plano(f'pieza{i}', col, rug=0.55), g)
            t = t0 + i * 0.085
            dx, dy, dz = r.uniform(-1.4, 1.4), r.uniform(-1.6, -0.4), r.uniform(1.6, 2.6)
            gi = r.uniform(-2.2, 2.2)

            def loc(u, t=t, p=pos, dx=dx, dy=dy, dz=dz):
                k = sale(lim((u - t) / 0.42), 3)
                q = 1 - k
                return (p[0] + dx * q, p[1] + dy * q * k * 1.6, p[2] + dz * q)
            c.mover(o, loc=loc, rot=lambda u, t=t, gi=gi: (gi * (1 - sale(lim((u - t) / 0.42), 3)), 0, gi * 0.6 * (1 - sale(lim((u - t) / 0.42), 3))), visible=lambda u, t=t: u >= t)
            if i % 3 == 0:
                c.sonido(t + 0.36, 'encaja', 0.35)
        fin = t0 + len(piezas) * 0.085 + 0.36
        c.mover(g, esc=lambda t: (1, 1, 1 + 0.045 * (resorte(t - fin, 2.6, 0.32) - 1) if t >= fin else 1.0))

    def vestir(self, p, a):
        cambia = [(x, self.ac if y == 'acento' else C.lineal(y)) for x, y in a.get('cambia', [])]
        Q.facetado(p, self.ctx, a.get('facetas', 2400), a.get('viveza', 1.45), cambia)

    def tintas(self):
        osc = C.lineal('#1D2440')
        return [(C.lineal('#FFFFFF'), 1.0), (C.legible(C.lineal(self.ctx.conf.get('ambiente', {}).get('fuerte', '#FFE27A')), C.lineal('#3E7FD6'), 2.6), 1.0)] if not self.ctx.conf.get('ambiente', {}).get('claro') else [(osc, 1.0), (C.legible(self.ac, C.lineal('#FFE9D2'), 3.0), 1.0)]

    titulo = dict(sombra=0.16)
