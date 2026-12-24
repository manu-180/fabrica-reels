import math

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

from . import formas as F
from .tiempo import atras, lim, pchip, resorte, ruido, suave, tramo

"""Muñeco de cabeza grande y brazos de goma. Mide 2 unidades, mira a -Y y tiene el origen entre los pies.

Se anima con claves `(t, {canal: valor}, duración)`: cada clave mueve sólo los canales que nombra, con resorte, y cada
parte del cuerpo llega un poco antes o después que las otras (la cabeza guía, las manos arrastran)."""

PIELES = ['#F2C7A5', '#E3A87F', '#C68455', '#8E5635', '#F6D3BB']
PELOS = ['#2B1D16', '#4A2C1B', '#8A5A2E', '#1A1718', '#B98A4E', '#6E6A6A']

REPOSO = {
    'x': 0.0, 'y': 0.0, 'z': 0.0, 'giro': 0.0, 'baja': 0.0, 'incl': 0.0, 'lado': 0.0, 'torce': 0.0,
    'cy': 0.0, 'cp': 0.0, 'cr': 0.0,
    # Manos: desde el hombro, hacia afuera (+), hacia adelante (+), hacia arriba (+).
    'mia': 0.10, 'mif': 0.05, 'mis': -0.50, 'mda': 0.10, 'mdf': 0.05, 'mds': -0.50,
    'pia': 0.0, 'pif': 0.0, 'pis': 0.0, 'pda': 0.0, 'pdf': 0.0, 'pds': 0.0,
    'ceja': 0.0, 'cejr': 0.0, 'ox': 0.0, 'oz': 0.0, 'aplasta': 0.0,
}
RETRASO = {'cy': -0.05, 'cp': -0.05, 'cr': -0.02, 'ox': -0.09, 'oz': -0.09, 'mia': 0.05, 'mif': 0.05, 'mis': 0.05, 'mda': 0.05, 'mdf': 0.05, 'mds': 0.05, 'ceja': -0.06, 'cejr': -0.06}

GESTOS = {
    'firme': {},
    'saluda': {'mda': 0.34, 'mdf': 0.12, 'mds': 0.38, 'cr': -7, 'lado': -3, 'ceja': 0.6},
    'festeja': {'mia': 0.26, 'mif': 0.02, 'mis': 0.50, 'mda': 0.26, 'mdf': 0.02, 'mds': 0.50, 'cp': -12, 'ceja': 1.0},
    'celular': {'mda': -0.10, 'mdf': 0.34, 'mds': -0.10, 'mia': 0.06, 'mif': 0.10, 'mis': -0.48, 'cp': 14, 'cy': 6, 'oz': -0.5},
    'dos-manos': {'mda': -0.13, 'mdf': 0.36, 'mds': -0.14, 'mia': -0.13, 'mif': 0.36, 'mis': -0.14, 'cp': 12, 'oz': -0.4},
    'agarra-cabeza': {'mia': 0.16, 'mif': 0.10, 'mis': 0.42, 'mda': 0.16, 'mdf': 0.10, 'mds': 0.42, 'cp': 8, 'cr': 4, 'ceja': 0.9, 'cejr': 1.0},
    'encoge': {'mia': 0.38, 'mif': 0.20, 'mis': -0.12, 'mda': 0.38, 'mdf': 0.20, 'mds': -0.12, 'cr': 9, 'ceja': 1.0, 'cejr': 0.4},
    'senala-der': {'mda': 0.52, 'mdf': 0.10, 'mds': 0.10, 'cy': -26, 'torce': -8, 'ceja': 0.5},
    'senala-izq': {'mia': 0.52, 'mif': 0.10, 'mis': 0.10, 'cy': 26, 'torce': 8, 'ceja': 0.5},
    'senala-arriba': {'mda': 0.16, 'mdf': 0.10, 'mds': 0.54, 'cp': -16, 'cy': -8, 'ceja': 0.8},
    'piensa': {'mda': -0.10, 'mdf': 0.22, 'mds': 0.18, 'mia': -0.14, 'mif': 0.28, 'mis': -0.22, 'cr': 8, 'cp': -4, 'cy': -10, 'ox': -0.6, 'oz': 0.6, 'ceja': 0.5},
    'jarras': {'mia': 0.05, 'mif': 0.08, 'mis': -0.40, 'mda': 0.05, 'mdf': 0.08, 'mds': -0.40, 'cp': -4},
    'triste': {'incl': 9, 'cp': 20, 'mia': 0.03, 'mif': 0.16, 'mis': -0.52, 'mda': 0.03, 'mdf': 0.16, 'mds': -0.52, 'cejr': 1.0, 'baja': 0.03},
    'empuja': {'incl': 20, 'mia': -0.02, 'mif': 0.50, 'mis': 0.02, 'mda': -0.02, 'mdf': 0.50, 'mds': 0.02, 'pif': -0.22, 'pdf': 0.10, 'cp': -6, 'cejr': -0.8},
    'sentado': {'baja': 0.17, 'pif': 0.32, 'pdf': 0.32, 'mia': 0.02, 'mif': 0.30, 'mis': -0.42, 'mda': 0.02, 'mdf': 0.30, 'mds': -0.42},
    'sorpresa': {'mia': 0.30, 'mif': 0.24, 'mis': 0.06, 'mda': 0.30, 'mdf': 0.24, 'mds': 0.06, 'incl': -8, 'cp': -8, 'ceja': 1.3},
}


def _torso_r(z):
    return _TORSO(z)


_TORSO = pchip([0.0, 0.05, 0.15, 0.28, 0.42, 0.54, 0.62, 0.66], [0.215, 0.268, 0.300, 0.292, 0.258, 0.212, 0.142, 0.0])


def _revolucion(perfil, aplana=0.84, n=48):
    m = F.torno(perfil, n, 60)
    for v in m.vertices:
        v.co.y *= aplana
    m.update()
    return m


def _pelo(R, frente, costado, nuca, grueso, surcos=0, hondo=0.0, bultos=(), sub=5, corte=0.10):
    """Casquete de pelo esculpido: una esfera que se hunde en la cabeza por debajo de la línea del pelo."""
    m = F.esfera(1.0, sub)
    for v in m.vertices:
        d = v.co.normalized()
        az = math.atan2(d.x, -d.y)
        a = abs(az) / math.pi
        h = frente + (costado - frente) * suave(lim(a / 0.42)) if a < 0.42 else costado + (nuca - costado) * suave(lim((a - 0.42) / 0.5))
        k = suave(lim((d.z - h) / corte + 0.5))
        r = 0.90 + (0.10 + grueso) * k
        if surcos:
            r += hondo * k * (0.5 + 0.5 * math.sin(az * surcos + d.z * 5.0)) * (1 - max(0, d.z) ** 6)
        for (bx, by, bz), fuerza, ancho in bultos:
            b = Vector((bx, by, bz)).normalized()
            r += fuerza * math.exp(-((d - b).length / ancho) ** 2) * (0.35 + 0.65 * k)
        v.co = d * r * R
    m.update()
    return m


class Muneco:
    def __init__(self, mundo, padre=None, pelo='corto', piel=0, tono_pelo=0, ropa='ropa', extras=(), alto=2.0, nombre='m'):
        self.w, self.ctx = mundo, mundo.ctx
        c = self.ctx
        self.k = alto / 2.0
        self.claves, self.bocas, self.camino = [], [(-9.0, 'sonrisa')], []
        self.fase = c.rnd.uniform(0, 9)
        self.raiz = c.vacio(nombre, padre)
        self.cuerpo = c.vacio(nombre + '-c', self.raiz)
        p = mundo.pieza
        rp, rh = f'piel{piel % len(PIELES)}', f'pelo{tono_pelo % len(PELOS)}'
        self.rp, self.ropa = rp, ropa
        # Torso y cabeza cuelgan de vacíos que se hornean; lo demás es rígido adentro de cada uno.
        self.torso = c.vacio(nombre + '-t', self.cuerpo)
        zs = np.linspace(0, 0.66, 26)
        p(_revolucion([(0, -0.004)] + [(_torso_r(z), z) for z in zs]), ropa, self.torso)
        pant = [(0, -0.06), (0.17, -0.055), (0.245, -0.02)] + [(_torso_r(z) + 0.012, z) for z in np.linspace(0.04, 0.12, 5)] + [(_torso_r(0.12) - 0.01, 0.128)]
        p(_revolucion(pant), 'pantalon', self.torso)
        self.cabeza = c.vacio(nombre + '-k', self.cuerpo)
        R = 0.40
        self.R = R
        cab = F.esfera(1.0, 5)
        for v in cab.vertices:
            x, y, z = v.co
            # Cachetes: la mitad de abajo es un poco más ancha que la frente.
            e = 1.0 + 0.045 * math.exp(-((z + 0.32) / 0.42) ** 2)
            v.co = (x * R * 1.0 * e, y * R * 0.95 * e, z * R * 0.965)
        cab.update()
        p(cab, rp, self.cabeza)
        oreja = F.esfera(1.0, 3)
        for s in (-1, 1):
            p(oreja, rp, self.cabeza, loc=(s * 0.392, 0.01, -0.03), esc=(0.045, 0.062, 0.078))
        p(F.esfera(1.0, 3), rp, self.cabeza, loc=(0, -0.392, -0.045), esc=(0.040, 0.036, 0.034))
        self.ojos, self.chispas = [], []
        ojo, chispa = F.esfera(1.0, 4), F.esfera(1.0, 2)
        for s in (-1, 1):
            g = c.vacio('ojo', self.cabeza)
            p(ojo, 'ojo', g, esc=(0.040, 0.018, 0.060))
            self.chispas.append(p(chispa, 'chispa', g, loc=(0.012, -0.0165, 0.022), esc=(0.0125, 0.006, 0.0145)))
            self.ojos.append((g, s))
        self.cejas = []
        cj = F.tubo([(-0.055, 0, -0.008), (-0.02, 0, 0.008), (0.02, 0, 0.010), (0.055, 0, -0.004)], 0.0125, radios=[0.6, 1, 1, 0.6])
        for s in (-1, 1):
            g = c.vacio('ceja', self.cabeza)
            p(cj, rh, g, esc=(s, 1, 1))
            self.cejas.append((g, s))
        self.boca = {}
        for n, pts, r in (('sonrisa', [(-0.062, 0, 0.018), (-0.034, 0, -0.012), (0.034, 0, -0.012), (0.062, 0, 0.018)], 0.0095),
                          ('recta', [(-0.04, 0, 0), (-0.015, 0, 0.001), (0.015, 0, 0.001), (0.04, 0, 0)], 0.0095),
                          ('triste', [(-0.05, 0, -0.018), (-0.024, 0, 0.010), (0.024, 0, 0.010), (0.05, 0, -0.018)], 0.0095)):
            self.boca[n] = p(F.tubo(pts, r), 'boca', self.cabeza, loc=self._cara(0, -0.155), rot=(math.radians(-14), 0, 0))
        self.boca['abierta'] = p(F.esfera(1.0, 4), 'boca', self.cabeza, loc=self._cara(0, -0.165, 0.004), esc=(0.052, 0.020, 0.056))
        self.boca['risa'] = p(self._risa(), 'boca', self.cabeza, loc=self._cara(0, -0.145, 0.002), rot=(math.radians(-14), 0, 0))
        self._peinar(pelo, rh)
        for e in extras:
            self._extra(e, rh)
        self.brazos, self.piernas = [], []
        for s in (-1, 1):
            cu = self._goma('brazo', [1.0, 0.80], 0.072)
            self.brazos.append((self._linea(cu, ropa), s))
            cu = self._goma('pierna', [1.08, 0.92], 0.086)
            self.piernas.append((self._linea(cu, 'pantalon'), s))
        self.manos, self.pies = [], []
        for s in (-1, 1):
            g = c.vacio('mano', self.cuerpo)
            m = F.esfera(1.0, 4)
            p(m, rp, g, loc=(0, 0, -0.055), esc=(0.074, 0.062, 0.084))
            p(F.esfera(1.0, 3), rp, g, loc=(-s * 0.050, -0.030, -0.040), rot=(0, s * 0.5, 0), esc=(0.026, 0.028, 0.046))
            self.manos.append((g, s))
            g = c.vacio('pie', self.cuerpo)
            z = F.esfera(1.0, 4)
            for v in z.vertices:
                if v.co.z < 0:
                    v.co.z *= 0.45
            z.update()
            p(z, 'zapato', g, loc=(0, -0.055, 0.040), esc=(0.092, 0.150, 0.088))
            p(F.placa([(0.086 * math.cos(a), 0.146 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 40, endpoint=False)], 0.034, 0.012), 'suela', g, loc=(0, -0.055, 0.017))
            self.pies.append((g, s))
        self.mano_i, self.mano_d = self.manos[0][0], self.manos[1][0]
        for o in (self.raiz,):
            o.scale = (self.k,) * 3

    # ---- construcción ----
    def _cara(self, x, z, fuera=0.0):
        """Punto sobre la cara a esa altura."""
        k = max(0.0, 1 - (x / (self.R * 1.03)) ** 2 - (z / (self.R * 0.965)) ** 2)
        return (x, -(self.R * 0.965 * math.sqrt(k) + fuera), z)

    def _risa(self):
        pts = [(0.075 * math.cos(a), 0.062 * math.sin(a)) for a in np.linspace(math.pi, 2 * math.pi, 18)]
        m = F.placa(pts, 0.022, 0.009)
        for v in m.vertices:
            v.co = (v.co.x, v.co.z, v.co.y)
        m.flip_normals()
        m.update()
        return m

    def _goma(self, nombre, radios, r):
        cu = bpy.data.curves.new(nombre, 'CURVE')
        cu.dimensions = '3D'
        cu.bevel_depth = r
        cu.bevel_resolution = 5
        cu.resolution_u = 14
        cu.use_fill_caps = True
        s = cu.splines.new('BEZIER')
        s.bezier_points.add(1)
        for b, k in zip(s.bezier_points, radios):
            b.handle_left_type = b.handle_right_type = 'FREE'
            b.radius = k
        return cu

    def _linea(self, cu, rol):
        cu.materials.append(self.w.mat(rol))
        o = bpy.data.objects.new(cu.name, cu)
        self.ctx.col.objects.link(o)
        o.parent = self.cuerpo
        return o

    def _peinar(self, pelo, rol):
        p, R = self.w.pieza, self.R
        if pelo == 'corto':
            p(_pelo(R, 0.43, 0.10, -0.28, 0.080, 15, 0.022, [((0.40, -0.80, 0.62), 0.20, 0.36), ((-0.15, -0.86, 0.60), 0.13, 0.30)], corte=0.08), rol, self.cabeza)
        elif pelo == 'rodete':
            p(_pelo(R, 0.50, 0.02, -0.34, 0.055, 22, 0.012), rol, self.cabeza)
            p(F.esfera(1.0, 4), rol, self.cabeza, loc=(0, 0.13, 0.475), esc=(0.155, 0.150, 0.130))
        elif pelo == 'melena':
            p(_pelo(R, 0.54, -0.72, -0.78, 0.115, 19, 0.018, [((0.95, -0.15, -0.55), 0.16, 0.5), ((-0.95, -0.15, -0.55), 0.16, 0.5), ((0.45, -0.75, 0.65), 0.10, 0.35)], corte=0.08), rol, self.cabeza)
        elif pelo == 'rulos':
            p(_pelo(R, 0.50, 0.0, -0.36, 0.05), rol, self.cabeza)
            bola, n, g = F.esfera(1.0, 3), 90, math.pi * (3 - math.sqrt(5))
            r = self.ctx.rnd
            for i in range(n):
                z = 1 - 2 * (i + 0.5) / n
                q = math.sqrt(1 - z * z)
                d = Vector((q * math.cos(g * i), q * math.sin(g * i), z))
                a = abs(math.atan2(d.x, -d.y)) / math.pi
                if d.z > 0.52 - 0.62 * suave(lim(a / 0.45)) - 0.30 * suave(lim((a - 0.45) / 0.5)):
                    p(bola, rol, self.cabeza, loc=tuple(d * R * 1.06), esc=r.uniform(0.078, 0.108))
        elif pelo == 'gorra':
            p(_pelo(R, 0.10, 0.02, -0.34, 0.03, 16, 0.012), rol, self.cabeza)
            p(_pelo(R * 1.03, 0.47, 0.42, 0.24, 0.075, corte=0.05), 'acento', self.cabeza)
            v = F.placa([(0.30 * math.cos(a), -0.30 - 0.19 * math.sin(a) ** 0.8) for a in np.linspace(0.02, math.pi - 0.02, 30)] + [(-0.30, -0.24), (0, -0.33), (0.30, -0.24)], 0.034, 0.014)
            p(v, 'acento', self.cabeza, loc=(0, -0.035, 0.232), rot=(math.radians(-5), 0, 0))
        elif pelo == 'pelado':
            p(_pelo(R, 2.0, 0.02, -0.30, 0.045, 16, 0.012), rol, self.cabeza)

    def _extra(self, e, rh):
        p, R = self.w.pieza, self.R
        if e == 'delantal':
            verts, caras, na, nz = [], [], 22, 20
            for j in range(nz + 1):
                z = 0.03 + 0.47 * j / nz
                ang = math.radians(74 if z < 0.30 else 74 - 40 * suave(lim((z - 0.30) / 0.08)))
                for i in range(na + 1):
                    a = -ang + 2 * ang * i / na
                    r = _torso_r(z) + 0.020
                    verts.append((r * math.sin(a), -r * 0.84 * math.cos(a), z))
            for j in range(nz):
                for i in range(na):
                    q = j * (na + 1) + i
                    caras.append((q, q + 1, q + na + 2, q + na + 1))
            m = F.malla('delantal', verts, caras, True, 40)
            o = p(m, 'delantal', self.torso)
            s = o.modifiers.new('s', 'SOLIDIFY')
            s.thickness = 0.016
            s.offset = 1
            for x in (-1, 1):
                p(F.tubo([(x * 0.085, -0.205, 0.49), (x * 0.11, -0.15, 0.57), (x * 0.10, -0.05, 0.625)], 0.012), 'delantal', self.torso)
            p(F.placa(F.rect_redondo(0.20, 0.12, 0.025), 0.014, 0.005), 'delantal', self.torso, loc=(0, -0.284, 0.17), rot=(math.radians(88), 0, 0))
        elif e == 'lentes':
            for s in (-1, 1):
                p(F.tubo([(0.088 * math.cos(a), 0, 0.082 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 24, endpoint=False)], 0.0105, True, 4), 'detalle', self.cabeza, loc=(s * 0.128, -0.400, 0.02), rot=(0, 0, s * 0.30))
                p(F.tubo([(s * 0.212, -0.372, 0.03), (s * 0.34, -0.25, 0.035), (s * 0.405, -0.02, 0.03)], 0.0085, False, 4), 'detalle', self.cabeza)
            p(F.tubo([(-0.045, -0.412, 0.03), (0, -0.425, 0.04), (0.045, -0.412, 0.03)], 0.009, False, 4), 'detalle', self.cabeza)
        elif e == 'barba':
            # Barba recortada: bordea la mandíbula y deja la boca y los cachetes a la vista.
            linea = pchip([0.0, 0.07, 0.13, 0.20, 0.30, 0.42, 0.50], [-0.60, -0.57, -0.42, -0.30, -0.16, 0.10, 0.22])
            m = F.esfera(1.0, 5)
            for v in m.vertices:
                d = v.co.normalized()
                az = abs(math.atan2(d.x, -d.y)) / math.pi
                k = suave(lim((linea(min(az, 0.5)) - d.z) / 0.07 + 0.5)) * (1 - suave(lim((az - 0.44) / 0.07)) * (1 if d.z > -0.75 else 0))
                r = 0.90 + 0.150 * k + 0.008 * k * math.sin(az * 70 + d.z * 14)
                v.co = (d.x * r * R * 1.02, d.y * r * R * 0.965, d.z * r * R * 0.98)
            m.update()
            p(m, rh, self.cabeza)
            for q in (-1, 1):
                pts = [(q * x, self._cara(x, z)[1] - 0.004, z) for x, z in ((0.004, -0.098), (0.040, -0.094), (0.078, -0.112), (0.102, -0.136))]
                p(F.tubo(pts, 0.021, radios=[1.0, 1.1, 0.85, 0.30]), rh, self.cabeza)
        elif e == 'bufanda':
            p(F.torno([(0.13, -0.045), (0.205, -0.05), (0.245, -0.01), (0.235, 0.045), (0.17, 0.065), (0.12, 0.05)], 40, 70), 'acento', self.torso, loc=(0, 0, 0.605))
            p(F.caja(0.11, 0.045, 0.30, 0.02), 'acento', self.torso, loc=(0.10, -0.225, 0.30), rot=(math.radians(-7), 0, math.radians(10)))
        elif e == 'capa':
            n, filas = 72, 16
            verts, caras = [], []
            for j in range(filas + 1):
                q = j / filas
                z = 0.64 - 1.02 * q
                r = 0.155 + 0.30 * suave(q) + 0.05 * q
                for i in range(n):
                    a = 2 * math.pi * i / n
                    pl = 1 + 0.085 * q * math.sin(a * 9 + 1.3) + 0.04 * q * math.sin(a * 4)
                    verts.append((r * pl * math.sin(a), r * pl * 0.92 * math.cos(a), z))
            for j in range(filas):
                for i in range(n):
                    k = (i + 1) % n
                    caras.append((j * n + i, j * n + k, (j + 1) * n + k, (j + 1) * n + i))
            m = F.malla('capa', verts, caras, True, 70)
            o = p(m, 'ropa', self.torso)
            s = o.modifiers.new('s', 'SOLIDIFY')
            s.thickness = 0.02

    # ---- actuación ----
    def pose(self, t, gesto=None, dur=0.42, **canales):
        """Desde `t` va a un gesto (y/o canales sueltos). Un gesto vuelve a reposo todo lo que no nombra, salvo la posición."""
        d = dict(canales)
        if gesto is not None:
            base = {k: v for k, v in REPOSO.items() if k not in ('x', 'y', 'z', 'giro')}
            base.update(GESTOS[gesto])
            base.update(d)
            d = base
        self.claves.append((t, d, dur))
        return self

    def boca_en(self, t, cual):
        self.bocas.append((t, cual))
        return self

    def en(self, x=0.0, y=0.0, z=0.0, giro=0.0):
        self.claves.insert(0, (-99.0, {'x': x, 'y': y, 'z': z, 'giro': giro}, 0.01))
        return self

    def camina(self, t0, t1, desde, hasta, llega=None, paso=0.62):
        """Camina en línea recta mirando hacia donde va; `llega` es el giro con el que queda."""
        dx, dy = hasta[0] - desde[0], hasta[1] - desde[1]
        rumbo = math.degrees(math.atan2(dx, -dy))
        self.camino.append((t0, t1, desde, hasta, rumbo, paso))
        self.claves.append((t0 - 0.12, {'giro': rumbo}, 0.22))
        if llega is not None:
            self.claves.append((t1 - 0.10, {'giro': llega}, 0.34))
        return self

    def salta(self, t0, alto=0.55, dur=0.52):
        self.saltos = getattr(self, 'saltos', []) + [(t0, alto, dur)]
        return self

    def _canal(self, nombre, t):
        v = REPOSO[nombre]
        t = t - RETRASO.get(nombre, 0.0)
        for t0, d, dur in self._orden:
            if nombre not in d or t <= t0:
                continue
            k = 1.0 if t0 <= -90 else resorte(t - t0, 0.95 / max(0.12, dur), 0.62)
            v += (d[nombre] - v) * k
        return v

    def estado(self, t):
        e = {k: self._canal(k, t) for k in REPOSO}
        anda = 0.0
        for t0, t1, a, b, _, paso in self.camino:
            if t < t0:
                continue
            k = lim((t - t0) / (t1 - t0))
            q = k + 0.0
            # Arranque y frenada cortos: el tramo del medio va a velocidad pareja.
            m = min(0.22, 0.25 / max(0.3, t1 - t0))
            q = (k * k / (2 * m) if k < m else (k - m / 2) if k < 1 - m else 1 - m - (1 - k) ** 2 / (2 * m)) / (1 - m)
            for eje, j in (('x', 0), ('y', 1)):
                v = a[j] + (b[j] - a[j]) * q
                for tk, d, dur in self._orden:
                    if eje in d and tk >= t1 - 1e-6 and t > tk:
                        v += (d[eje] - v) * resorte(t - tk, 0.95 / max(0.12, dur), 0.9)
                e[eje] = v
            if t0 <= t <= t1 + 0.18:
                largo = math.hypot(b[0] - a[0], b[1] - a[1]) / self.k
                n = max(1, round(largo / paso))
                anda = suave(lim((t - t0) / 0.14)) * (1 - suave(lim((t - t1 + 0.02) / 0.18)))
                e['fase'] = math.pi * n * q
        e['anda'] = anda
        if anda > 0:
            f = e['fase']
            for i, (pf, ps) in enumerate((('pif', 'pis'), ('pdf', 'pds'))):
                g = f + (math.pi if i else 0)
                e[pf] += anda * 0.25 * math.cos(g)
                e[ps] += anda * 0.15 * max(0.0, -math.sin(g)) ** 1.2
            e['baja'] += anda * (0.030 * (0.5 + 0.5 * math.cos(2 * f)) + 0.01)
            e['mif'] += -anda * 0.26 * math.cos(f)
            e['mdf'] += anda * 0.26 * math.cos(f)
            e['mis'] += anda * 0.05 * abs(math.cos(f))
            e['mds'] += anda * 0.05 * abs(math.cos(f))
            e['lado'] += anda * 3.5 * math.sin(f)
            e['torce'] += anda * 7 * math.cos(f)
            e['incl'] += anda * 5
            e['cr'] -= anda * 2.5 * math.sin(f)
        for t0, alto, dur in getattr(self, 'saltos', []):
            junta, vuela = 0.16, dur
            if t0 - junta <= t < t0:
                k = suave(tramo(t, t0 - junta, t0 - 0.03))
                e['baja'] += 0.14 * k
                e['aplasta'] += 0.10 * k
            elif t0 <= t < t0 + vuela:
                k = (t - t0) / vuela
                h = 4 * alto * k * (1 - k)
                e['z'] += h * self.k
                e['aplasta'] -= 0.10 * (1 - 2 * k) ** 2
                for ps in ('pis', 'pds'):
                    e[ps] += 0.10 * math.sin(math.pi * k)
            elif t0 + vuela <= t < t0 + vuela + 0.5:
                s = t - t0 - vuela
                g = math.exp(-s * 9) * math.cos(s * 17)
                e['baja'] += 0.13 * g
                e['aplasta'] += 0.09 * g
        r = math.sin(t * 2.1 + self.fase)
        e['resp'] = 0.010 * r
        e['cp'] += 1.0 * ruido(t * 0.7, self.fase) * (1 - anda)
        e['cy'] += 1.6 * ruido(t * 0.5, self.fase + 4) * (1 - anda)
        return e

    def _parpadeo(self, t):
        x = (t + self.fase * 0.37) % 2.9
        return 1 - 0.92 * math.exp(-((x - 0.12) / 0.045) ** 2)

    def hornear(self):
        c = self.ctx
        self._orden = sorted(self.claves, key=lambda k: k[0])
        listos = {t: self._resolver(t) for t in dict.fromkeys(c.de_a)}
        cuadros = [listos[t] for t in c.de_a]

        def de(nombre):
            return lambda t: listos[t][nombre]
        for o, n in ((self.raiz, 'raiz'), (self.cuerpo, 'cuerpo'), (self.torso, 'torso'), (self.cabeza, 'cabeza')):
            c.pose(o, de(n))
        for j, (o, s) in enumerate(self.manos):
            c.pose(o, de(f'mano{j}'))
        for j, (o, s) in enumerate(self.pies):
            c.pose(o, de(f'pie{j}'))
        for j, (o, s) in enumerate(self.ojos):
            c.pose(o, de(f'ojo{j}'))
            c.mover(self.chispas[j], visible=lambda t: self._parpadeo(t) > 0.55)
        for j, (o, s) in enumerate(self.cejas):
            c.pose(o, de(f'ceja{j}'))
        for grupo, n in ((self.brazos, 'brazo'), (self.piernas, 'pierna')):
            for j, (o, s) in enumerate(grupo):
                pts = [q[f'{n}{j}'] for q in cuadros]
                b = o.data.splines[0].bezier_points
                for q, (co, hl, hr) in enumerate(((0, 1, 2), (3, 4, 5))):
                    for ruta, idx in (('co', co), ('handle_left', hl), ('handle_right', hr)):
                        for e in range(3):
                            c._curva(o.data, f'splines[0].bezier_points[{q}].{ruta}', e, [v[idx][e] for v in pts])
        bocas = sorted(self.bocas)
        for n, o in self.boca.items():
            def ve(t, n=n):
                cual = bocas[0][1]
                for t0, b in bocas:
                    if t >= t0:
                        cual = b
                return cual == n
            c.mover(o, visible=ve)
        return self

    def _brazo(self, H, M, largo, polo):
        v = M - H
        d = v.length
        if d > largo * 0.995:
            M = H + v * (largo * 0.995 / d)
            v = M - H
            d = v.length
        medio = (H + M) / 2
        eje = v / max(1e-6, d)
        polo = (polo - eje * polo.dot(eje))
        polo = polo / max(1e-6, polo.length)
        codo = medio + polo * math.sqrt(max(0.0, (largo / 2) ** 2 - (d / 2) ** 2))
        h1, h2 = H + (codo - H) * 0.78, M + (codo - M) * 0.78
        return M, codo, (H, H + (H - h1) * 0.3, h1, M, h2, M + (M - h2) * 0.3)

    def _resolver(self, t):
        e = self.estado(t)
        r = {}
        rad = math.radians
        r['raiz'] = (Vector((e['x'], e['y'], e['z'])), Euler((0, 0, rad(e['giro']))).to_quaternion(), self.k)
        a = e['aplasta']
        r['cuerpo'] = (Vector((0, 0, 0)), Quaternion(), (1 + a * 0.55, 1 + a * 0.55, 1 - a))
        cad = Vector((0, 0, 0.56 - e['baja']))
        # Inclinarse hacia adelante es hacia -Y.
        qt = Euler((rad(e['incl']), rad(e['lado']), rad(e['torce']))).to_quaternion()
        r['torso'] = (cad, qt, (1 + e['resp'], 1 + e['resp'] * 1.4, 1.0))
        cuello = cad + qt @ Vector((0, 0, 0.63))
        qc = Euler((rad(e['incl'] * 0.35), rad(e['lado'] * 0.4), rad(e['torce'] * 0.3))).to_quaternion() @ Euler((rad(e['cp']), rad(e['cr']), rad(e['cy']))).to_quaternion()
        r['cabeza'] = (cuello + qc @ Vector((0, -0.015, 0.345)), qc)
        for j, (lado, pa, pf, ps, ba, bf, bs) in enumerate(((-1, 'pia', 'pif', 'pis', 'mia', 'mif', 'mis'), (1, 'pda', 'pdf', 'pds', 'mda', 'mdf', 'mds'))):
            h = cad + qt @ Vector((lado * 0.205, 0.0, 0.525))
            m = h + qt @ Vector((lado * e[ba], -e[bf], e[bs]))
            m, codo, pts = self._brazo(h, m, 0.60, qt @ Vector((lado * 0.75, 0.55, -0.45)))
            r[f'brazo{j}'] = [tuple(p) for p in pts]
            v = (m - pts[4]).normalized()
            # La mano sigue la línea del antebrazo; su -Z local apunta hacia los dedos.
            frente = qt @ Vector((0, -1, 0))
            y = -(frente - v * frente.dot(v))
            if y.length < 1e-3:
                y = qt @ Vector((0, 0, 1))
            y.normalize()
            x = y.cross(-v).normalized()
            r[f'mano{j}'] = Matrix.Translation(m) @ Matrix((x, y, -v)).transposed().to_4x4()
            c0 = cad + qt @ Vector((lado * 0.125, 0, 0.02))
            pie = Vector((lado * (0.135 + e[pa]), -e[pf], e[ps]))
            tob = pie + Vector((0, 0.02, 0.10))
            tob, rod, pts = self._brazo(c0, tob, 0.50, Vector((lado * 0.12, -1, 0.1)))
            r[f'pierna{j}'] = [tuple(p) for p in pts]
            punta = rad(-34 * min(1.0, e[ps] / 0.15)) if e['anda'] > 0 else rad(24 * min(1.0, max(0.0, e[ps]) / 0.15))
            r[f'pie{j}'] = (tob - Vector((0, 0.02, 0.10)), Euler((punta, 0, rad(lado * 9))).to_quaternion())
        ab = self._parpadeo(t)
        for j, (_, s) in enumerate(self.ojos):
            x, z = s * 0.128 + e['ox'] * 0.030, 0.022 + e['oz'] * 0.026
            r[f'ojo{j}'] = (Vector(self._cara(x, z, 0.002)), Euler((rad(-z * 90), 0, rad(x * 118))).to_quaternion(), (1, 1, ab))
        for j, (_, s) in enumerate(self.cejas):
            x, z = s * 0.132, 0.128 + e['ceja'] * 0.032
            r[f'ceja{j}'] = (Vector(self._cara(x, z, 0.012)), Euler((rad(-26), rad(s * 17 * e['cejr']), rad(x * 118))).to_quaternion())
        return r
