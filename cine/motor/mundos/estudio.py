import math

import numpy as np

from .. import color as C
from .. import formas as F
from .. import materiales as M
from .. import utileria as U
from .. import vinetas as V
from ..base import poses
from ..tiempo import resorte, suave5, tramo
from .comun import Base

"""Casa de muñecas: un cuarto por escena, cada uno de un color de la marca, y la cámara que cruza las paredes."""

LENTE, CUADRO = 55, 6.0
PASO, PARED = 5.0, 1.65


class Mundo(Base):
    fps = 24
    ancho, alto = 1080, 1920
    vista = dict(vista='Khronos PBR Neutral', contraste='None', movimiento=0.5, muestras=14)
    post = dict(resplandor=0.08, umbral=0.82, vineta=0.16)

    def __init__(self, ctx):
        super().__init__(ctx)
        self.d0 = ctx.lejos(LENTE, 0, CUADRO)
        self.zc = 2.30
        self.piso_en = 0.71
        self.arriba = CUADRO * self.piso_en
        self.elegir()

    def esquema(self, cual):
        A, O, K = self.ac, self.oscuro, self.claro
        if cual == 'acento':
            t = K if C.contraste(A, K) >= C.contraste(A, O) else O
            otro = O if t is K else K
            return dict(pared=A, titulo=t, fuerte=otro if C.contraste(otro, A) >= 2.4 else t, acento=O)
        if cual == 'claro':
            return dict(pared=C.por(K, 0.92), titulo=O, fuerte=C.legible(A, K, 3.0), acento=A)
        if cual == 'oscuro':
            p = C.fundir(O, A, 0.13, 1.1)
            return dict(pared=p, titulo=K, fuerte=C.legible(A, p, 3.4), acento=A)
        p = C.fundir(K, A, 0.34, 1.25)
        t = O if C.contraste(O, p) > C.contraste(K, p) else K
        return dict(pared=p, titulo=t, fuerte=C.legible(A, p, 2.6), acento=O if C.contraste(A, p) < 1.7 else A)

    def armar(self):
        c = self.ctx
        es = c.conf['estaciones']
        M.fondo_liso(c, C.mezclar((0.80, 0.86, 0.95), self.claro, 0.4), 0.50)
        r = c.rnd
        orden = [['acento', 'claro', 'oscuro', 'tinte'], ['oscuro', 'acento', 'claro', 'tinte'], ['tinte', 'oscuro', 'acento', 'claro']][r.randrange(3)]
        s = r.choice((-1, 1))
        self.lado_sol = s
        M.lampara(c, 'SUN', (0, 0, 9), (s * 3.4, 6.2, 0.0), watts=4.4, color=(1.0, 0.93, 0.84), angulo=2.6)
        for i, e in enumerate(es):
            e['i'] = i
            e['lado'] = 1 if i % 2 == 0 else -1
            if 'solo' not in c.conf or i in c.conf['solo']:
                self.cuarto(i, e, self.esquema(orden[i % 4]))
        c.camara(self.camara(es))

    def cuarto(self, i, e, q):
        c = self.ctx
        self.pal = {'acento': q['acento'], 'superficie': self.claro, 'tinta': self.oscuro}
        g = c.vacio(f'cuarto{i}')
        g.location = self.lugar(i)
        mp = M.simple(c, f'pared{i}', q['pared'], rug=0.72)
        ms = M.simple(c, f'piso{i}', C.por(C.saturar(q['pared'], 1.05), 0.80), rug=0.38, capa=0.22, capa_rug=0.18)
        mz = M.simple(c, f'zocalo{i}', C.por(q['pared'], 1.12 if C.luminancia(q['pared']) < 0.5 else 0.94), rug=0.5)
        W = PASO
        c.objeto('pared', F.caja(W, 0.3, 7.6, 0.01, 1), mp, g, (0, PARED + 0.15, 0))
        c.objeto('piso', F.caja(W, 9.6, 0.3, 0.01, 1), ms, g, (0, PARED + 0.3 - 4.8, -0.3))
        c.objeto('zocalo', F.caja(W, 0.07, 0.20, 0.02, 2), mz, g, (0, PARED - 0.035, 0))
        tab = M.simple(c, 'tabique', C.por(self.claro, 0.95), rug=0.6)
        if i == 0:
            c.objeto('tabique', F.caja(0.34, 3.4, 7.6, 0.03, 2), tab, g, (-W / 2, PARED - 1.7, 0))
        c.objeto('tabique', F.caja(0.34, 3.4, 7.6, 0.03, 2), tab, g, (W / 2, PARED - 1.7, 0))
        self.adorno(i, g, mz, e)
        self.luces(g, i, e, q)
        self.decorado(i, g, e, q)
        grupo = c.vacio(f'escena{i}', g)
        techo = V.REG[e.get('escena', 'titular')](self, grupo, e, e.get('datos') or {})
        self.titulo(e, g, q, techo)
        c.ventana(g, e['t0'] - 0.75 if i else -1, e['t1'] + 0.75)

    def luces(self, g, i, e, q):
        """Sol que entra por una ventana que no se ve, más un contraluz para despegar al personaje de la pared."""
        c, s = self.ctx, self.lado_sol
        sol = np.array([s * 3.4, 6.2, -9.0]) / np.linalg.norm([3.4, 6.2, 9.0])
        # Las chapas de todos los cuartos viven en un mismo plano, lado a lado: si se pisan, el cuarto vecino apaga este sol.
        plano = -5.6
        k = (PARED - plano) / sol[1]
        cx, cz = -s * 0.25 - sol[0] * k, 2.55 - sol[2] * k
        W, H, x0 = 3.5, 4.6, i * PASO
        der = PASO * (0.5 if i < len(c.conf['estaciones']) - 1 else 4)
        izq = PASO * (0.5 if i else 4)
        neg = self.mat('negro')
        chapa = [[(cx - izq, 24), (cx - izq, -3), (cx + der, -3), (cx + der, 24)], [(cx + a, cz + b) for a, b in F.rect_redondo(W, H, 0.05)]]
        piezas = [(F.placa(chapa, 0.05, 0.0), 0, 0), (F.caja(0.10, 0.05, H, 0.0, 0, False), cx, cz), (F.caja(W, 0.05, 0.10, 0.0, 0, False), cx, cz + 0.75), (F.caja(W, 0.05, 0.10, 0.0, 0, False), cx, cz - 0.75)]
        for j, (m, x, z) in enumerate(piezas):
            o = c.objeto('gobo', m, neg, None, (x0 + x, plano, z), None if j else (math.pi / 2, 0, 0))
            o.visible_camera = o.visible_glossy = o.visible_diffuse = False
        M.lampara(c, 'AREA', (-s * 2.2, 1.25, 4.9), (0.0, -0.6, 1.0), watts=95, color=(1.0, 0.95, 0.90), tam=1.1, padre=g)
        M.lampara(c, 'AREA', (0.0, -5.2, 5.4), (0.0, 0.6, 1.2), watts=175, color=(0.93, 0.96, 1.0), tam=5.0, padre=g)

    def decorado(self, i, g, e, q):
        """Lo que asoma por los bordes: da mundo sin pelear con la escena. Nunca en el centro."""
        r = self.ctx.rnd
        s = -1 if i % 2 else 1
        cual = (['planta', 'lampara', 'cuadros', 'planta2'] * 3)[(i + self._semilla_adorno()) % 4]
        if cual.startswith('planta'):
            p = U.planta(self, 1.75 if cual == 'planta' else 1.25, g, 'blanco' if q['acento'] is not self.ac or cual == 'planta2' else 'acento')
            p.raiz.location = (s * 1.98, PARED - 0.55, 0)
            p.raiz.rotation_euler = (0, 0, r.uniform(0, 6))
        elif cual == 'lampara':
            p = U.lampara_pie(self, 3.0, g)
            p.raiz.location = (s * 1.98, PARED - 0.50, 0)
        else:
            for k, (x, z, t) in enumerate(((2.05, 1.55, 0.62), (2.10, 0.88, 0.46))):
                p = U.cuadro(self, t, t * 1.2, g)
                p.raiz.location = (s * x, PARED - 0.03, z)

    def adorno(self, i, g, mat, e):
        """Relieve de la pared, siempre atrás del título y casi del mismo tono: da profundidad sin competir."""
        c, r = self.ctx, self.ctx.rnd
        k = (i + self._semilla_adorno()) % 4
        y = PARED - 0.03
        if k == 0:
            c.objeto('disco', F.cilindro(1.75, 0.07, 0.02, 96), mat, g, (e['lado'] * 0.35, y, 1.75), (math.pi / 2, 0, 0))
        elif k == 1:
            n = 23
            for j in range(n):
                c.objeto('liston', F.caja(0.075, 0.06, 7.2, 0.02, 2) if j == 0 else c.col.objects['liston'].data, mat, g, (-PASO / 2 + PASO * (j + 0.5) / n, y, 0.2))
        elif k == 2:
            a = [(1.55 * math.cos(q), 2.3 + 1.55 * math.sin(q)) for q in np.linspace(0, math.pi, 40)] + [(-1.55, 0), (1.55, 0)]
            c.objeto('arco', F.placa(a, 0.07, 0.02), mat, g, (0, y, 0), (math.pi / 2, 0, 0))
        else:
            for z in (0.95,):
                c.objeto('moldura', F.caja(PASO, 0.06, 0.07, 0.02, 2), mat, g, (0, y, z))
            for x in (-1.62, 0, 1.62):
                p = [F.rect_redondo(1.42, 2.7, 0.03), F.rect_redondo(1.30, 2.58, 0.02)]
                c.objeto('panel', F.placa(p, 0.06, 0.012), mat, g, (x, y, 2.62), (math.pi / 2, 0, 0))

    def _semilla_adorno(self):
        if not hasattr(self, '_sa'):
            self._sa = self.ctx.rnd.randrange(4)
        return self._sa

    def titulo(self, e, g, q, techo):
        c = self.ctx
        mt = M.simple(c, 'letra', q['titulo'], rug=0.42, capa=0.2)
        mf = M.simple(c, 'fuerte', q['fuerte'], rug=0.42, capa=0.2)
        self.poner_titulo(e, g, mt, mf, techo, self.pose(), PARED - 0.20)

    def pose(self, corre=0.0, cerca=1.0, baja=0.0):
        """La cámara del cuarto: `corre` a los costados, `cerca` en veces la distancia."""
        return dict(pos=(corre, -self.d0 * cerca, self.zc - baja), mira=(corre * 0.16, 0, self.arriba - CUADRO / 2), lente=LENTE, giro=0)

    def lugar(self, i):
        return (i * PASO, 0.0, 0.0)

    def ir(self, i, pose):
        x, y, z = self.lugar(i)
        f = lambda p: (p[0] + x, p[1] + y, p[2] + z)
        return {**pose, 'pos': f(pose['pos']), 'mira': f(pose['mira'])}

    def camara(self, es):
        ps = []
        for i, e in enumerate(es):
            if i == 0:
                ps.append((-0.05, self.ir(i, dict(pos=(-1.55, -self.d0 * 0.80, 1.55), mira=(-0.10, 0, 1.52), lente=LENTE, giro=-2.4))))
                ps.append((min(1.05, e['t1'] - 0.5), self.ir(i, self.pose(-0.12, 1.02))))
            else:
                ps.append((e['t0'] + 0.30, self.ir(i, self.pose(-0.20, 1.03))))
            ps.append((e['t1'] - (0.24 if i < len(es) - 1 else 0.02), self.ir(i, self.pose(0.18, 0.955, 0.10))))
            if i < len(es) - 1:
                self.ctx.sonido(e['t1'] - 0.12, 'paso', 0.5)
        return poses(ps)
