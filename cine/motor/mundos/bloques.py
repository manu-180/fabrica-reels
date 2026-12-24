import math
import os
import random

import bpy
import cv2
import numpy as np
from mathutils import Vector

from .. import color as C
from .. import formas as F
from .. import materiales as M
from ..gente import silabeo
from .escenario import Escenario

"""Mundo de cubos: personaje de cajas con piel de píxeles, playa de bloques y nubes cuadradas. El esqueleto es el mismo de siempre."""


class Mundo(Escenario):
    vista = dict(vista='Khronos PBR Neutral', contraste='None', movimiento=0.35, muestras=16, rebotes=4)
    post = dict(resplandor=0.12, umbral=0.82, vineta=0.12)
    HONDO = 0.9
    AIRE = 0.36
    SOMBRERO, TAPA = 0.19, -0.024
    CUBO = 0.5
    titulo = dict(sombra=0.18)

    def ambiente(self):
        c = self.ctx
        d = c.conf.get('ambiente', {})
        s = d.get('lado', 1)
        self.rnd = random.Random(c.conf['clave'])
        self.gen = np.random.default_rng(7)
        M.cielo(c, C.lineal(d.get('cenit', '#2F7BE0')), C.lineal(d.get('horizonte', '#BFE4FF')), altura=0.6, fuerza=0.95, suelo=C.lineal('#BFE4FF'))
        M.lampara(c, 'SUN', (-3.4 * s, -4, 6), (0, 0, 0.6), watts=3.6, color=(1.0, 0.92, 0.78), angulo=0.6)
        getattr(self, 'lugar_' + d.get('lugar', 'playa'))()
        for i in range(6):
            self.nube(i)

    # ---- texturas ----
    def pixeles(self, nombre, a):
        """Guarda una textura mínima (RGB sRGB 0-255) y devuelve su material sin suavizar."""
        ruta = os.path.join(bpy.app.tempdir, f"{self.ctx.conf['clave']}-{nombre}.png")
        cv2.imwrite(ruta, np.clip(a[..., ::-1], 0, 255).astype(np.uint8))
        m = M.Mat(self.ctx, nombre)
        t = m.n('TexImage', interpolation='Closest', extension='REPEAT')
        t.image = M.imagen(ruta)
        m.une(m.n('TexCoord').outputs['UV'], t.inputs[0])
        return m.cerrar(m.cuerpo(t.outputs[0], rug=0.85, espec=0.2))

    def jaspe(self, hexa, n=16, m=16, fuerza=0.10):
        b = np.array(C.rgb8(hexa), np.float32)
        r = self.gen.choice([-1.0, -0.45, 0.0, 0.0, 0.45, 0.9], (n, m, 1))
        return b * (1 + fuerza * r)

    # ---- cubos ----
    def cubo(self, dx, dy, dz, mats, px=None, centro=(0, 0, 0)):
        """Caja con una textura por cara. `mats` va por lado: frente, atrás, izquierda, derecha, arriba, abajo; o uno solo."""
        x, y, z = dx / 2, dy / 2, dz / 2
        cx, cy, cz = centro
        v = [(cx + a * x, cy + b * y, cz + e * z) for e in (-1, 1) for b in (-1, 1) for a in (-1, 1)]
        caras = [(0, 1, 5, 4), (3, 2, 6, 7), (2, 0, 4, 6), (1, 3, 7, 5), (4, 5, 7, 6), (2, 3, 1, 0)]
        me = F.malla('cubo', v, caras, False)
        uv = me.uv_layers.new(name='UVMap')
        dims = ((dx, dz), (dx, dz), (dy, dz), (dy, dz), (dx, dy), (dx, dy))
        for i, f in enumerate(me.polygons):
            u, w = (1, 1) if px is None else (dims[i][0] / px, dims[i][1] / px)
            for j, q in zip(f.loop_indices, ((0, 0), (u, 0), (u, w), (0, w))):
                uv.data[j].uv = q
        ms = mats if isinstance(mats, (list, tuple)) else [mats] * 6
        for m in dict.fromkeys(ms):
            me.materials.append(m)
        ix = {m: i for i, m in enumerate(dict.fromkeys(ms))}
        for i, f in enumerate(me.polygons):
            f.material_index = ix[ms[i]]
        return me

    def terreno(self, alturas, mats, lado):
        """Un campo de columnas en una sola malla. `alturas[(i, j)] = (z, material)`."""
        vs, cs, ms, uvs = [], [], [], []
        for (i, j), (z, k) in alturas.items():
            x, y = i * lado, j * lado
            h = lado * 0.5
            base = len(vs)
            z0 = min([alturas.get((i + a, j + b), (z, 0))[0] for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))] + [z]) - lado * 0.02
            z0 = min(z0, z - 0.01)
            vs += [(x + a * h, y + b * h, e) for e in (z0, z) for b in (-1, 1) for a in (-1, 1)]
            n = (z - z0) / lado
            for q, (w, ht) in (((4, 5, 7, 6), (1, 1)), ((0, 1, 5, 4), (1, n)), ((3, 2, 6, 7), (1, n)), ((2, 0, 4, 6), (1, n)), ((1, 3, 7, 5), (1, n))):
                cs.append(tuple(base + o for o in q))
                ms.append(k)
                uvs += [(0, 0), (w, 0), (w, ht), (0, ht)]
        me = F.malla('terreno', vs, cs, False)
        uv = me.uv_layers.new(name='UVMap')
        for i, q in enumerate(uvs):
            uv.data[i].uv = q
        for m in mats:
            me.materials.append(m)
        for f, k in zip(me.polygons, ms):
            f.material_index = k
        return self.ctx.objeto('terreno', me)

    # ---- lugares ----
    def lugar_playa(self):
        c, L = self.ctx, self.CUBO
        arena, agua, espuma = self.pixeles('arena', self.jaspe('#EFD9A0')), self.pixeles('agua', self.jaspe('#2F9FE0', fuerza=0.13)), self.pixeles('espuma', self.jaspe('#DDF3FA', fuerza=0.05))
        al = {}
        for i in range(-16, 17):
            for j in range(-5, 40):
                orilla = 7 + int(round(1.2 * math.sin(i * 0.5)))
                if j < orilla:
                    z = 0.0 if abs(i) < 5 or self.rnd.random() < 0.85 else L * 0.5
                    al[(i, j)] = (z, 0)
                else:
                    al[(i, j)] = (-L * 0.32, 2 if j == orilla else 1)
        self.terreno(al, [arena, agua, espuma], L)
        self.palmera(-1.75, 1.7, 1.0)
        self.palmera(2.5, 3.2, 1.25)
        self.sombrilla(1.45, 1.3)

    def lugar_pradera(self):
        L = self.CUBO
        pasto, tierra = self.pixeles('pasto', self.jaspe('#69B34C')), self.pixeles('tierra', self.jaspe('#9A6B45'))
        al = {}
        for i in range(-16, 17):
            for j in range(-5, 34):
                z = L * round(max(0, 1.6 * math.sin(i * 0.31 + 1.0) * math.cos(j * 0.23) + (j - 6) * 0.10)) if j > 3 or abs(i) > 4 else 0.0
                al[(i, j)] = (z, 0)
        self.terreno(al, [pasto, tierra], L)

    def palmera(self, x, y, k):
        c = self.ctx
        g = c.vacio('palmera')
        g.location = (x, y, 0)
        tronco, hoja = self.pixeles('tronco', self.jaspe('#A9774A', fuerza=0.16)), self.pixeles('hoja', self.jaspe('#3FA34D', fuerza=0.18))
        b = 0.22
        for i in range(9):
            c.objeto('tronco', self.cubo(b, b, b * 1.02, tronco), None, g, (0.018 * i * i * 0.22, 0, b * (i + 0.5)))
        top = Vector((0.018 * 64 * 0.22, 0, b * 9.2))
        copa = c.vacio('copa', g)
        copa.location = top
        for a in range(4):
            r = c.vacio('rama', copa)
            r.rotation_euler = (0, 0, a * math.pi / 2)
            for i, (d, z) in enumerate(((0.5, 0.12), (1.5, 0.12), (2.4, -0.10), (3.1, -0.46), (3.45, -0.84))):
                c.objeto('hoja', self.cubo(b * 1.08, b * (2.2, 2.0, 1.7, 1.3, 1.0)[i], b * 0.8, hoja), None, r, (d * b, 0, z * b * 2))
        for a, q in ((0.6, 0.0), (2.4, 0.0)):
            c.objeto('coco', self.cubo(0.15, 0.15, 0.15, self.pixeles('coco', self.jaspe('#5B3A22'))), None, copa, (0.17 * math.cos(a), 0.17 * math.sin(a), -0.10))
        f = self.rnd.uniform(0, 6)
        c.mover(copa, rot=lambda t: (0.030 * math.sin(1.5 * t + f), 0.035 * math.sin(1.1 * t + f), 0))
        g.scale = (k,) * 3

    def sombrilla(self, x, y):
        c = self.ctx
        g = c.vacio('sombrilla')
        g.location = (x, y, 0)
        g.rotation_euler = (0.0, 0.14, 0.4)
        bl, ac = self.pixeles('lona', self.jaspe('#F6F1E6', fuerza=0.04)), self.pixeles('lona2', self.jaspe(self.hexa(self.ac), fuerza=0.06))
        c.objeto('palo', self.cubo(0.07, 0.07, 1.75, self.pixeles('palo', self.jaspe('#D9C7A5'))), None, g, (0, 0, 0.875))
        b = 0.24
        for i in range(-3, 4):
            for j in range(-3, 4):
                d = max(abs(i), abs(j))
                if abs(i) + abs(j) > 5:
                    continue
                c.objeto('lona', self.cubo(b, b, b * 0.5, ac if (i + 30) % 2 else bl), None, g, (i * b, j * b, 1.86 - (0.13 * (d - 1) if d > 1 else 0)))

    def nube(self, i):
        c, r = self.ctx, self.rnd
        bl = self.pixeles('nube', np.full((4, 4, 3), 250.0))
        g = c.vacio('nube')
        for j in range(5):
            # Cada cubo un poco más grande que el anterior: dos caras en el mismo plano se tapan la luz y salen negras.
            c.objeto('nube', self.cubo(1.6 + 0.021 * j, 1.3 + 0.027 * j, 0.5 + 0.034 * j, bl), None, g, (r.randint(-2, 2) * 0.8, r.randint(-1, 1) * 0.7, r.choice((0, 0, 0.45))))
        x, y, z = (-7.5, 6.0, -2.0, 10.0, -12.0, 2.5)[i], (15, 18, 24, 26, 28, 32)[i], (5.8, 7.6, 9.4, 5.2, 10.2, 12.8)[i]
        v = r.uniform(0.10, 0.2)
        c.mover(g, loc=lambda t: (x + v * t, y, z))

    @staticmethod
    def hexa(c):
        f = lambda x: int(round(255 * (12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055)))
        return '#%02X%02X%02X' % tuple(max(0, min(255, f(x))) for x in c)

    # ---- personaje ----
    PIEL, PELO = '#C98A5E', '#3A2618'

    def cara(self, gesto, a):
        """Ocho por ocho: con dos píxeles por ojo y tres de boca alcanza para todos los gestos."""
        p, h = np.array(C.rgb8(a.get('piel', self.PIEL)), np.float32), np.array(C.rgb8(a.get('pelo', self.PELO)), np.float32)
        im = np.ones((8, 8, 3), np.float32) * p
        im *= 1 + 0.035 * self.gen.choice([-1.0, 0.0, 0.0, 1.0], (8, 8, 1))
        im[0:2] = h * (1 + 0.10 * self.gen.choice([-1.0, 0.0, 1.0], (2, 8, 1)))
        im[2, 0] = im[2, 7] = h
        bl, ne = np.array([250, 250, 250.0]), np.array(C.rgb8(a.get('ojos', '#2B3A67')), np.float32)
        boca = np.array([120, 52, 44.0])
        y = 4
        if gesto == 'cerrados':
            im[y, 1:3] = im[y, 5:7] = p * 0.62
        else:
            im[y, 1], im[y, 2] = bl, ne
            im[y, 5], im[y, 6] = ne, bl
        if gesto == 'sorpresa':
            im[y - 1, 1], im[y - 1, 2], im[y - 1, 5], im[y - 1, 6] = bl, ne, ne, bl
            im[6:8, 3:5] = boca
        elif gesto == 'alegria':
            im[6, 2:6] = np.array([255, 252, 245.0])
            im[6, 2] = im[6, 5] = boca
            im[7, 3:5] = boca
        elif gesto == 'preocupa':
            im[3, 2] = im[3, 5] = h
            im[6, 3:5] = boca
            im[7, 2] = im[7, 5] = boca * 1.2
        elif gesto == 'sonrisa':
            im[6, 2:6] = boca
            im[5, 2] = im[5, 5] = p * 0.92
        else:
            im[6, 3:5] = boca
        if a.get('barba'):
            im[5:8, 0] = im[5:8, 7] = h
            im[7, 1:7] = h
            im[5, 2:6] = np.where(np.arange(4)[:, None] % 3 == 0, h, im[5, 2:6])
        if gesto == 'habla':
            im[6, 2:6] = boca
            im[7, 3:5] = boca * 0.72
        return im

    def armar(self):
        if self.ctx.conf['personas'][0].get('paja'):
            self.SOMBRERO = 0.33
        super().armar()

    def floreada(self, hexa, n=12):
        """Camisa de vacaciones: flores de cinco píxeles y hojas sobre la tela."""
        im = self.jaspe(hexa, n, n, 0.05)
        cre, ama, hoja = np.array([255, 246, 226.0]), np.array([255, 196, 72.0]), np.array(C.rgb8(hexa), np.float32) * 0.62
        for x, y in ((2, 2), (8, 4), (4, 8), (10, 10)):
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                im[(y + dy) % n, (x + dx) % n] = cre
            im[y % n, x % n] = ama
            im[(y + 1) % n, (x + 1) % n] = im[(y - 1) % n, (x - 1) % n] = hoja
        return im

    def vestir(self, p, a):
        """El cuerpo de carne se esconde y sobre los mismos huesos van las cajas."""
        c = self.ctx
        for o in p.mallas:
            bpy.data.objects.remove(o, do_unlink=True)
        p.mallas = []
        H = lambda n: Vector(p.arm.data.bones[p.huesos[n]].head_local)
        esc = 1.0
        piel = self.pixeles('piel', self.jaspe(a.get('piel', self.PIEL), 8, 8, 0.05))
        pelo = self.pixeles('pelo', self.jaspe(a.get('pelo', self.PELO), 8, 8, 0.12))
        tela = self.hexa(self.ac) if a.get('remera', 'acento') == 'acento' else a['remera']
        rem = self.floreada(tela) if a.get('flores') else self.jaspe(tela, 12, 12, 0.07)
        remera = self.pixeles('remera', rem)
        pant = self.pixeles('pantalon', self.jaspe(a.get('pantalon', '#3B4A78'), 12, 12, 0.08))
        zap = self.pixeles('zapatilla', self.jaspe('#F2EEE6', 8, 8, 0.05))

        def caja(hueso, dims, mats, centro, nombre):
            o = c.objeto(nombre, self.cubo(*dims, mats))
            p.lleva(o, hueso, tuple(centro))
            return o
        cad, cab = H('cadera'), H('cabeza')
        an, pr = 0.46 * esc, 0.24 * esc
        cue = H('cuello')
        pecho = 'col2'
        medio = cad.z + (cue.z - cad.z) * 0.42
        caja('cadera', (an, pr, medio - cad.z + 0.10), pant, (0, cad.y, (medio + cad.z - 0.10) / 2), 'cintura')
        caja(pecho, (an * 1.02, pr * 1.04, cue.z - medio + 0.03), remera, (0, cad.y, (cue.z + medio) / 2), 'torso')
        lado = 0.42
        gestos = ['neutra', 'cerrados', 'alegria', 'sorpresa', 'preocupa', 'sonrisa', 'habla']
        self.lam = {}
        cz = cab.z + lado * 0.5 - 0.02
        for g in gestos:
            frente = self.pixeles('cara-' + g, self.cara(g, a))
            self.lam[g] = caja('cabeza', (lado, lado, lado), [frente, pelo, pelo, pelo, pelo, piel], (0, cab.y - 0.02, cz), 'cabeza-' + g)
        tope = cz + lado * (0.57 if a.get('gorra') else 0.5)
        p._arriba = np.array([(x * lado / 2, cab.y - 0.02 + y * lado / 2, tope) for x in (-1, 1) for y in (-1, 1)]) - np.array(tuple(cab))
        if a.get('paja'):
            paja, cinta = self.pixeles('paja', self.jaspe('#E9C878', 12, 12, 0.10)), self.pixeles('cinta', self.jaspe(self.hexa(self.ac), 8, 8, 0.05))
            y0, z0 = cab.y - 0.02, cz + lado * 0.36
            caja('cabeza', (lado * 1.58, lado * 1.58, lado * 0.09), paja, (0, y0, z0 + lado * 0.045), 'ala')
            caja('cabeza', (lado * 1.10, lado * 1.10, lado * 0.13), cinta, (0, y0, z0 + lado * 0.150), 'cinta')
            caja('cabeza', (lado * 1.06, lado * 1.06, lado * 0.42), paja, (0, y0, z0 + lado * 0.295), 'copa')
            p._arriba = np.array([(x * lado * 0.53, y0 + y * lado * 0.53, z0 + lado * 0.505) for x in (-1, 1) for y in (-1, 1)] + [(x * lado * 0.79, y0 + y * lado * 0.79, z0 + lado * 0.09) for x in (-1, 1) for y in (-1, 1)]) - np.array(tuple(cab))
        if a.get('gorra'):
            caja('cabeza', (lado * 1.06, lado * 1.06, lado * 0.22), remera, (0, cab.y - 0.02, cz + lado * 0.45), 'gorra')
            caja('cabeza', (lado * 0.9, lado * 0.42, lado * 0.07), remera, (0, cab.y - 0.02 - lado * 0.72, cz + lado * 0.36), 'visera')
        for s in ('i', 'd'):
            hb, co, mu = H(f'brazo_{s}'), H(f'ante_{s}'), H(f'mano_{s}')
            caja_ = 0.155
            self.miembro(p, f'brazo_{s}', hb, co, caja_, remera, -0.02, 0.03)
            self.miembro(p, f'ante_{s}', co, mu, caja_ * 0.97, piel, 0.0, 0.10)
            ca, ro, to = H(f'muslo_{s}'), H(f'pant_{s}'), H(f'pie_{s}')
            # Un cubo en cada articulación: sin él, al doblarse queda un hueco entre las dos cajas.
            caja(f'ante_{s}', (caja_ * 0.985,) * 3, remera, co, 'codo')
            pierna = piel if a.get('corto') else pant
            caja(f'pant_{s}', (0.200,) * 3, pierna, ro, 'rodilla')
            self.miembro(p, f'muslo_{s}', ca, ro, 0.205, pant, 0.0, 0.02)
            self.miembro(p, f'pant_{s}', ro, to, 0.196 if a.get('corto') else 0.200, pierna, 0.0, 0.02)
            caja(f'pie_{s}', (0.21, 0.31, 0.11), zap, (to.x, to.y - 0.05, max(0.055, to.z - 0.03)), 'zapatilla')
        self.a_ = a
        self.programar(a)

    def miembro(self, p, hueso, a, b, g, mat, ini, fin):
        d = b - a
        l = d.length + fin - ini
        u = d.normalized()
        o = self.ctx.objeto(hueso, self.cubo(g, g, l, mat))
        q = Vector((0, 0, -1)).rotation_difference(u)
        cen = a + u * (ini + l / 2)
        p.lleva(o, hueso, tuple(cen), tuple(q.to_euler()))

    def programar(self, a):
        """La cara cambia de golpe, como en los juegos: una lámina por gesto y parpadeos cada tanto."""
        c = self.ctx
        caras = sorted((x[0], x[1]) for x in a.get('caras', [])) or [(-1, 'neutra')]
        eq = {'duda': 'preocupa', 'enojo': 'preocupa'}
        r = random.Random(3)
        pest, t = [], 0.9
        while t < c.duracion:
            pest.append(t)
            t += r.uniform(1.6, 3.2)

        boca = silabeo(c.conf.get('palabras', [])) if a.get('habla') else []

        def cual(t):
            g = [n for u, n in caras if t >= u - 1e-6]
            g = eq.get(g[-1], g[-1]) if g else 'neutra'
            v = [x for u, x in boca if t >= u]
            if v and v[-1] in ('aa', 'E', 'O'):
                return 'habla'
            if g != 'alegria' and any(u <= t < u + 0.10 for u in pest):
                return 'cerrados'
            return g
        for n, o in self.lam.items():
            c.mover(o, visible=lambda t, n=n: cual(t) == n)

    def tintas(self):
        return [(C.lineal('#FFFFFF'), 1.0), (C.lineal(self.ctx.conf.get('ambiente', {}).get('fuerte', '#FFE65C')), 1.0)]
