import math

import numpy as np

from .. import color as C
from .. import formas as F
from .. import letras as L
from .. import materiales as M
from ..base import poses
from ..tiempo import atras, mezcla, ruido, sale, suave, tramo

"""Desierto con palabras talladas como monolitos. La cámara las sobrevuela y cae en la siguiente."""

FPS = 24
PASO = 96.0
VISTA = dict(vista='AgX', contraste='AgX - Medium High Contrast', movimiento=0.5)
POST = dict(resplandor=0.26, umbral=0.7, vineta=0.24)


def duna(X, Y, semilla):
    """Médanos con lomo suave de un lado y filo del otro, en varias escalas."""
    r = np.random.RandomState(semilla)
    Z = np.zeros_like(X)
    for lx, ly, amp in ((92, 150, 7.5), (47, 83, 3.4), (23, 38, 1.1)):
        f1, f2, f3 = r.uniform(0, 6.28, 3)
        u = X / lx + 0.34 * np.sin(Y / ly * 6.28 + f1) + 0.13 * np.sin(Y / ly * 6.28 * 2.3 + f2) + f3
        d = u - np.floor(u)
        lomo = np.where(d < 0.72, 0.5 - 0.5 * np.cos(np.pi * d / 0.72), 0.5 + 0.5 * np.cos(np.pi * (d - 0.72) / 0.28))
        Z += amp * lomo * (0.62 + 0.38 * np.sin(Y / ly * 6.28 * 0.7 + f2))
    return Z


class Mundo:
    fps, vista, post = FPS, VISTA, POST

    def __init__(self, ctx):
        self.ctx = ctx
        p = ctx.pal
        osc = ctx.oscura
        ac = p['acento']
        if osc:
            tono = C.saturar(C.mezclar(p['superficie'], (0.010, 0.030, 0.062), 0.45), 1.5)
            self.horizonte = C.por(C.mezclar(tono, (0.02, 0.09, 0.16), 0.4), 3.0)
            self.cenit = C.por(tono, 0.28)
            self.arena = C.mezclar(C.por(tono, 5.0), (0.16, 0.15, 0.17), 0.55)
            self.disco = C.mezclar((0.95, 0.94, 0.88), p['tinta'], 0.4)
            self.piedra, self.fuerte = C.por(p['tinta'], 0.80), C.saturar(ac, 1.15)
        else:
            self.horizonte = C.mezclar(p['fondo'], (1.0, 0.86, 0.70), 0.5)
            self.cenit = C.mezclar(C.mezclar(p['fondo'], ac, 0.42), (0.55, 0.62, 0.70), 0.35)
            self.arena = C.mezclar(C.por(p['fondo'], 0.72), (0.62, 0.42, 0.28), 0.45)
            self.disco = (1.0, 0.95, 0.86)
            self.piedra, self.fuerte = C.mezclar(p['tinta'], (0.05, 0.045, 0.04), 0.4), ac
        self.lado = 1 if ctx.rnd.random() < 0.5 else -1
        self.semilla = ctx.rnd.randrange(1, 10000)
        alt = math.radians(13)
        self.sol = (math.sin(math.radians(4)) * math.cos(alt), math.cos(math.radians(4)) * math.cos(alt), math.sin(alt))

    def armar(self):
        c = self.ctx
        c.niebla = dict(color=self.horizonte, desde=26.0, largo=150.0 if c.oscura else 120.0, tope=0.97, sol=self.sol, brillo=C.mezclar(self.horizonte, self.disco, 0.6), exp=10.0)
        M.cielo(c, self.cenit, self.horizonte, sol=self.sol, halo=C.mezclar(self.disco, self.fuerte, 0.12), fuerza_halo=0.30 if c.oscura else 0.42,
                disco=dict(radio=10.0, borde=0.02, color=C.por(self.disco, 1.05 if c.oscura else 1.5)), altura=0.5, fuerza=1.0 if c.oscura else 0.9, estrellas=1.4 if c.oscura else 0.0)
        s = self.lado
        # La clave entra rasante desde adelante y al costado: la cara de las letras queda leíble y la sombra se estira.
        M.lampara(c, 'SUN', (0, 0, 10), (s * 9.0, 3.9, 6.6), watts=5.4 if c.oscura else 5.2, color=(0.80, 0.90, 1.0) if c.oscura else (1.0, 0.84, 0.64), angulo=1.0)
        self.m_piedra = M.piedra(c, 'piedra', self.piedra, grano=1.0, contraste=0.30, fuerza=0.55)
        self.m_fuerte = M.piedra(c, 'fuerte', self.fuerte, grano=1.0, contraste=0.18, rug=0.7, fuerza=0.4)
        self.m_arena = M.arena(c, 'arena', self.arena)
        es = c.conf['estaciones']
        largo = PASO * len(es) + 260
        piso = F.rejilla(-150, 150, -70, largo, 300, int(largo / 0.9), lambda X, Y: self.altura(X, Y))
        c.objeto('arena', piso, self.m_arena)
        for i, e in enumerate(es):
            self.estacion(i, e)
        self.polvo()
        c.camara(self.camara(es), fstop=None)

    def altura(self, X, Y):
        Z = duna(X, Y, self.semilla)
        # Pista despejada donde se paran las letras y por donde pasa la cámara; los médanos crecen a los costados.
        k = np.clip((np.abs(X) - 10) / 34, 0, 1)
        k = k * k * (3 - 2 * k)
        lejos = np.clip((np.abs(X) - 46) / 90, 0, 1)
        return Z * (0.012 + 0.988 * k) * (1 + 1.1 * lejos) - 0.02

    def estacion(self, i, e):
        c = self.ctx
        y = i * PASO
        b = L.bloque(c, e['texto'], 13.6, 13.0, self.m_piedra, self.m_fuerte, mayus=True, extr_abs=0.95, bisel=0.016, ratio=2.1, aire=0.16, destacar=e.get('destacar'))
        b.raiz.location = (0, y, -0.12)
        e['alto'], e['ancho'] = b.alto, b.ancho
        entra = e['t0'] - 0.55
        for l in b.letras:
            c.mover(l.o, visible=lambda t, a=entra, z=e['t1'] + 0.5: a <= t <= z)

    def polvo(self):
        c = self.ctx
        m = M.Mat(c, 'mota')
        mota = m.cerrar(m.emisor(C.mezclar(self.disco, self.arena, 0.4), 0.7), niebla=False)
        bola = F.esfera(1.0, 1)
        r = c.rnd
        for k in range(70):
            i = k % max(1, len(c.conf['estaciones']))
            x, y, z = r.uniform(-8, 8), i * PASO - r.uniform(5, 26), r.uniform(0.3, 9)
            v, f, t0 = r.uniform(0.8, 2.4), r.uniform(0, 9), r.uniform(0.010, 0.032)
            o = c.objeto('mota', bola, mota, esc=t0)
            c.mover(o, loc=lambda t, x=x, y=y, z=z, v=v, f=f: (x + self.lado * -v * t + 0.3 * ruido(t, f), y, z + 0.35 * ruido(t * 0.8, f + 3)))

    def camara(self, es):
        s = self.lado
        ps = []
        for i, e in enumerate(es):
            y, h = i * PASO, e['alto']
            d = self.ctx.lejos(35, e['ancho'] / 0.80, h / 0.50)
            mira = (0, y, h * 0.46)
            a = dict(pos=(s * 3.4, y - d, 1.5), mira=mira, lente=35, giro=0.0)
            z = dict(pos=(s * 1.4, y - d * 0.86, 1.9), mira=(0, y, h * 0.48), lente=35, giro=0.0)
            if i == 0:
                ps.append((e['t0'] - 0.02, dict(pos=(s * 7.5, y - d * 0.62, 0.7), mira=(s * 0.8, y, h * 0.50), lente=33, giro=-3.5 * s)))
                ps.append((e['t0'] + 0.75, a))
            else:
                ps.append((e['t0'] + 0.34, a))
            ps.append((e['t1'] - 0.30, z))
            if i < len(es) - 1:
                ps.append((e['t1'] + 0.02, dict(pos=(0, y + 6, h + 6.5), mira=(0, y + PASO * 0.72, 3.0), lente=30, giro=2.5 * s)))
        return poses(ps)
