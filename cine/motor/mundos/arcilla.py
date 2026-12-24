import math

import numpy as np

from .. import color as C
from .. import formas as F
from .. import materiales as M
from .. import utileria as U
from .. import vinetas as V
from ..tiempo import ruido, tramo
from .estudio import CUADRO, LENTE, PARED, Mundo as Estudio

"""Plastilina cuadro a cuadro: una estantería de madera con un escenario por estante y la cámara que baja de uno a otro.
Los muñecos y objetos cambian de a dos cuadros; la cámara va pareja, como en los estudios de stop motion."""

ALTO, TABLA, FONDO = 5.15, 0.34, -3.05


class Mundo(Estudio):
    fps = 24
    cada = 2
    vista = dict(vista='Khronos PBR Neutral', contraste='None', movimiento=0.45, muestras=14)
    post = dict(resplandor=0.06, umbral=0.85, vineta=0.24)

    def lugar(self, i):
        return (0.0, 0.0, -i * ALTO)

    def crear(self, rol, color, acabado):
        if acabado in ('emisor', 'vidrio') or rol == 'ojo':
            return super().crear(rol, color, acabado)
        return M.arcilla(self.ctx, rol, color, 1.0, 0.36 if acabado in ('plastico', 'brillante', 'oro', 'metal') else 0.48)

    def forma(self, malla, rol):
        """Nada sale derecho de una mano: cada pieza queda apenas torcida y con los cantos blandos."""
        if rol in ('ojo', 'chispa') or malla.get('a_mano'):
            return malla
        n = len(malla.vertices)
        co = np.empty(n * 3, dtype=np.float32)
        malla.vertices.foreach_get('co', co)
        v = co.reshape(-1, 3)
        lado = float(np.ptp(v, axis=0).max())
        s = self.ctx.rnd.uniform(0, 50)
        k = 5.0 / max(0.25, lado)
        amp = min(0.020, lado * 0.022)
        for eje in range(3):
            a, b = v[:, (eje + 1) % 3], v[:, (eje + 2) % 3]
            v[:, eje] += amp * (np.sin(a * k + s + eje * 2.1) * 0.6 + np.sin(b * k * 1.7 + s * 1.3 + eje) * 0.4)
        malla.vertices.foreach_set('co', v.ravel())
        malla.update()
        malla['a_mano'] = 1
        return malla

    def armar(self):
        c = self.ctx
        es = c.conf['estaciones']
        M.fondo_liso(c, C.mezclar((0.85, 0.80, 0.75), self.claro, 0.4), 0.26)
        orden = [['tinte', 'oscuro', 'acento', 'claro'], ['acento', 'tinte', 'oscuro', 'claro'], ['oscuro', 'tinte', 'claro', 'acento']][c.rnd.randrange(3)]
        self.lado_sol = c.rnd.choice((-1, 1))
        self.m_madera = M.madera(c, 'estante', C.lineal('#8A5A35'), 0.55, 0.45, 0.25)
        for i, e in enumerate(es):
            e['i'] = i
            e['lado'] = 1 if i % 2 == 0 else -1
            if 'solo' not in c.conf or i in c.conf['solo']:
                self.estante(i, e, self.esquema(orden[i % 4]))
        c.camara(self.camara(es))

    def estante(self, i, e, q):
        c = self.ctx
        self.pal = {'acento': q['acento'], 'superficie': self.claro, 'tinta': self.oscuro}
        g = c.vacio(f'estante{i}')
        g.location = self.lugar(i)
        w = 6.4
        hondo = PARED + 0.35 - FONDO
        yc = (PARED + 0.35 + FONDO) / 2
        c.objeto('tabla', F.caja(w, hondo, TABLA, 0.05, 3), self.m_madera, g, (0, yc, -TABLA - 0.10))
        if i == 0:
            c.objeto('tabla', F.caja(w, hondo, TABLA, 0.05, 3), self.m_madera, g, (0, yc, ALTO - TABLA - 0.10))
        mp = M.arcilla(c, f'pared{i}', q['pared'], 0.42, 0.62, False)
        ms = M.arcilla(c, f'piso{i}', C.por(C.saturar(q['pared'], 1.06), 0.74), 0.55, 0.55, False)
        c.objeto('pared', self.masa(w, ALTO - TABLA, 0.075, 0.5), mp, g, (0, PARED + 0.12, (ALTO - TABLA) / 2 - 0.06), (math.pi / 2, 0, 0))
        c.objeto('piso', self.masa(w - 0.10, hondo - 0.40, 0.034, 0.8, True), ms, g, (0, yc + 0.10, 0))
        self.paisaje(i, g, q)
        self.decorado(i, g, e, q)
        self.lampara_de_estudio(i, g)
        grupo = c.vacio(f'escena{i}', g)
        techo = V.REG[e.get('escena', 'titular')](self, grupo, e, e.get('datos') or {})
        mt = M.arcilla(c, 'letra', q['titulo'], 1.0, 0.42)
        mf = M.arcilla(c, 'fuerte', q['fuerte'], 1.0, 0.42)
        self.poner_titulo(e, g, mt, mf, techo, self.pose(), PARED - 0.16, extr_abs=0.115, bisel=0.052, tracking=0.012)
        c.ventana(g, e['t0'] - 0.75 if i else -1, e['t1'] + 0.75)

    def masa(self, w, h, amp, escala, borde=False):
        """Plancha de plastilina estirada con los dedos: bollos anchos y el canto redondo."""
        nx, ny = 70, 54
        s = self.ctx.rnd.uniform(0, 90)
        X, Y = np.meshgrid(np.linspace(-w / 2, w / 2, nx + 1), np.linspace(-h / 2, h / 2, ny + 1))
        Z = np.zeros_like(X)
        for k in range(5):
            f = escala * (1.0 + k * 0.85)
            a = s + k * 1.9
            Z += np.sin((X * math.cos(a) + Y * math.sin(a)) * f * 2.0 + a * 3 + 1.3 * np.sin((Y * math.cos(a) - X * math.sin(a)) * f * 1.4 + a)) / (1 + k * 0.7)
        Z = Z / np.abs(Z).max() * amp - amp
        if borde:
            d = np.minimum(np.minimum(X + w / 2, w / 2 - X), np.minimum(Y + h / 2, h / 2 - Y))
            Z -= 0.10 * np.clip(1 - d / 0.16, 0, 1) ** 2
            Y = Y + 0.05 * np.sin(X * 3.1 + s) * np.clip(1 - (Y + h / 2) / 0.5, 0, 1)
        verts = np.stack([X, Y, Z], -1).reshape(-1, 3)
        caras = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)]
        return F.malla('masa', [tuple(v) for v in verts], caras, True, 70)

    def paisaje(self, i, g, q):
        """Lomas pegadas al fondo y un sol o una luna: siempre del tono de la pared, para que el título mande."""
        c, r = self.ctx, self.ctx.rnd
        claro = C.luminancia(q['pared']) > 0.4
        for j, (y, h, k) in enumerate(((PARED - 0.06, 1.55, 0.90), (PARED - 0.20, 1.05, 0.80))):
            f = r.uniform(0, 6)
            n = 46
            pts = [(-3.2 + 6.4 * a / n, h * (0.72 + 0.28 * math.sin(a / n * 6.4 * (0.9 + 0.35 * j) + f)) + 0.10 * math.sin(a / n * 17 + f)) for a in range(n + 1)] + [(3.2, -0.1), (-3.2, -0.1)]
            m = M.arcilla(c, f'loma{i}{j}', C.por(q['pared'], k if claro else 2 - k + 0.05), 0.6, 0.55, False)
            c.objeto('loma', F.placa(pts, 0.14, 0.05, 4), m, g, (0, y, 0), (math.pi / 2, 0, 0))
        s = -1 if i % 2 == 0 else 1
        astro = M.arcilla(c, f'astro{i}', C.por(q['pared'], 1.10 if claro else 1.7), 0.7, 0.5, False)
        c.objeto('astro', F.cilindro(0.95, 0.10, 0.045, 64), astro, g, (s * 1.15, PARED - 0.02, 3.6), (math.pi / 2, 0, 0))

    def lampara_de_estudio(self, i, g):
        c, s = self.ctx, self.lado_sol
        M.lampara(c, 'AREA', (s * 2.3, -2.4, 4.0), (-s * 0.15, 0.7, 1.5), watts=205, color=(1.0, 0.86, 0.68), tam=0.75, padre=g)
        M.lampara(c, 'AREA', (-s * 2.6, 0.9, 3.7), (0.0, -0.5, 1.0), watts=60, color=(1.0, 0.92, 0.82), tam=0.7, padre=g)
        M.lampara(c, 'AREA', (-s * 1.2, -5.6, 3.2), (0.0, 0.6, 1.6), watts=120, color=(0.80, 0.88, 1.0), tam=3.4, padre=g)

    def decorado(self, i, g, e, q):
        r = self.ctx.rnd
        s = 1 if e['lado'] > 0 else -1
        p = U.planta(self, 1.30, g, 'blanco' if i % 2 else 'barro', 7)
        p.raiz.location = (s * 1.78, PARED - 0.75, 0)
        for x, y, t in ((-1.62, -1.30, 0.13), (-1.42, -1.55, 0.08), (1.55, -1.45, 0.11), (1.72, -1.15, 0.07)):
            b = F.esfera(1.0, 4)
            self.pieza(b, r.choice(('blanco', 'acento', 'barro')), g, (x, y, t * 0.45), (0, 0, r.uniform(0, 3)), (t * 1.3, t, t * 0.8))
