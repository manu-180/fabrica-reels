from .. import color as C
from .. import formas as F
from .. import materiales as M
from ..personaje import PELOS, PIELES, Muneco
from ..tiempo import suave5, tramo


class Base:
    """Un mundo: la piel (materiales y formas), el decorado, la luz y la cámara. La utilería y el muñeco son de todos."""

    fps = 24
    vista = dict(vista='Khronos PBR Neutral', contraste='None', movimiento=0.5)
    post = dict(resplandor=0.10, umbral=0.8, vineta=0.12)

    # rol → (color, acabado)
    ROLES = {
        'cuerpo': ('acento', 'plastico'), 'sobreacento': ('sobreacento', 'satinado'), 'acento2': ('acento', 'plastico'), 'acento': ('acento', 'plastico'), 'base': ('superficie', 'satinado'), 'detalle': ('tinta', 'satinado'),
        'metal': ('#C9CCD2', 'metal'), 'negro': ('#0B0C0F', 'plastico'), 'blanco': ('#F4F2EE', 'satinado'), 'oro': ('#F0B62E', 'oro'),
        'papel': ('#F7F3EA', 'papel'), 'carton': ('#C9995F', 'papel'), 'barro': ('#B9623B', 'mate'), 'nube': ('#FFFFFF', 'mate'), 'plomo': ('#8A8F99', 'satinado'), 'madera': ('#B9804A', 'madera'), 'verde': ('#3F8F5A', 'satinado'), 'tierra': ('#5B3B2A', 'mate'), 'rojo': ('#E0483C', 'plastico'), 'exito': ('#2FA866', 'plastico'),
        'ropa': ('acento', 'tela'), 'ropa2': ('#E9E2D6', 'tela'), 'ropa3': ('#3C5A8A', 'tela'), 'ropa4': ('#D98B3A', 'tela'), 'pantalon': ('#2C3446', 'tela'), 'delantal': ('#F4F2EE', 'tela'), 'zapato': ('#23252B', 'plastico'), 'suela': ('#F4F2EE', 'mate'),
        'ojo': ('#0C0B0D', 'brillante'), 'chispa': ('#FFFFFF', 'emisor'), 'boca': ('#5A1F22', 'satinado'), 'vidrio': ('#FFFFFF', 'vidrio'), 'luzcalida': ('#FFC27A', 'emisor'),
        **{f'piel{i}': (c, 'piel') for i, c in enumerate(PIELES)}, **{f'pelo{i}': (c, 'pelo') for i, c in enumerate(PELOS)},
    }
    ACABADOS = {
        'plastico': dict(rug=0.34, capa=0.35, capa_rug=0.10), 'satinado': dict(rug=0.46, capa=0.10, capa_rug=0.25), 'mate': dict(rug=0.85), 'brillante': dict(rug=0.06, capa=1.0, capa_rug=0.03),
        'metal': dict(rug=0.26, metal=1.0), 'oro': dict(rug=0.24, metal=1.0), 'papel': dict(rug=0.85), 'madera': dict(rug=0.55), 'tela': dict(rug=0.78, pelusa=0.35), 'piel': dict(rug=0.50, sss=0.22, sss_escala=0.06), 'pelo': dict(rug=0.42, capa=0.12, capa_rug=0.3),
    }

    def __init__(self, ctx):
        self.ctx = ctx
        ctx.mundo = self
        self._m = {}
        self.munecos = []

        p = ctx.pal
        cs = sorted((p['fondo'], p['superficie'], p['tinta']), key=C.luminancia)
        self.oscuro, self.claro, self.ac = cs[0], cs[-1], p['acento']
        self.pal = {'acento': self.ac, 'superficie': self.claro, 'tinta': self.oscuro}

    def color(self, rol):
        c = self.ROLES[rol][0]
        if c == 'sobreacento':
            return C.lineal('#FFFFFF') if C.contraste(self.pal['acento'], (1, 1, 1)) >= 2.9 else C.lineal('#15161A')
        return C.lineal(c) if c.startswith('#') else self.pal[c]

    def mat(self, rol):
        c = self.color(rol)
        k = (rol, *(round(x, 4) for x in c))
        if k not in self._m:
            self._m[k] = self.crear(rol, c, self.ROLES[rol][1])
        return self._m[k]

    # ---- elenco ----
    PROTAS = {
        'negocio': [dict(pelo='corto', piel=0, tono_pelo=1, extras=('delantal', 'barba')), dict(pelo='rodete', piel=2, tono_pelo=0, extras=('delantal',)), dict(pelo='rulos', piel=1, tono_pelo=1, extras=('delantal',)),
                    dict(pelo='gorra', piel=3, tono_pelo=3, extras=('delantal',)), dict(pelo='melena', piel=4, tono_pelo=2, extras=('delantal', 'lentes')), dict(pelo='pelado', piel=1, tono_pelo=0, extras=('delantal', 'barba'))],
        'docente': [dict(pelo='rodete', piel=0, tono_pelo=1, extras=('delantal', 'lentes')), dict(pelo='rulos', piel=2, tono_pelo=0, extras=('delantal',)), dict(pelo='melena', piel=1, tono_pelo=0, extras=('delantal', 'bufanda')),
                    dict(pelo='corto', piel=3, tono_pelo=3, extras=('delantal', 'barba')), dict(pelo='melena', piel=4, tono_pelo=4, extras=('delantal',))],
        'empleado': [dict(pelo='corto', piel=0, tono_pelo=1, extras=('lentes',)), dict(pelo='melena', piel=1, tono_pelo=0), dict(pelo='rulos', piel=3, tono_pelo=3), dict(pelo='gorra', piel=1, tono_pelo=0, extras=('barba',)),
                     dict(pelo='rodete', piel=4, tono_pelo=2, extras=('bufanda',)), dict(pelo='pelado', piel=2, tono_pelo=0, extras=('barba', 'lentes'))],
    }
    OTROS = [dict(pelo='melena', piel=1, tono_pelo=2, ropa='ropa2'), dict(pelo='corto', piel=2, tono_pelo=0, ropa='ropa3'), dict(pelo='rulos', piel=3, tono_pelo=3, ropa='ropa4'), dict(pelo='rodete', piel=0, tono_pelo=4, ropa='ropa3'),
             dict(pelo='gorra', piel=4, tono_pelo=1, ropa='ropa2'), dict(pelo='pelado', piel=1, tono_pelo=1, ropa='ropa4', extras=('barba',))]

    def elegir(self):
        lista = self.PROTAS[self.ctx.conf.get('protagonista', 'negocio')]
        i = int(self.ctx.conf.get('elenco', self.ctx.rnd.randrange(60)))
        self._prota = lista[i % len(lista)]
        # Nadie del reparto se parece al protagonista: ni el mismo pelo ni la misma piel.
        o = [x for x in self.OTROS if x['pelo'] != self._prota['pelo'] and x['piel'] != self._prota['piel']]
        k = i % len(o)
        self._otros = o[k:] + o[:k]

    def prota(self, g, x=0.0, y=0.0, giro=0.0, alto=1.7):
        return Muneco(self, g, alto=alto, nombre='prota', **self._prota).en(x, y, 0, giro)

    def figurante(self, g, i, x=0.0, y=0.0, giro=0.0, alto=1.6):
        return Muneco(self, g, alto=alto, nombre='otro', **self._otros[i % len(self._otros)]).en(x, y, 0, giro)

    def crear(self, rol, color, acabado):
        if acabado == 'emisor':
            return M.luz(self.ctx, rol, color, 2.0)
        if acabado == 'vidrio':
            return M.vidrio(self.ctx, rol)
        return M.simple(self.ctx, rol, color, **self.ACABADOS[acabado])

    def forma(self, malla, rol):
        return malla

    brillo_pantalla = 1.0

    def pantalla(self, w, h, r, rutas, padre, loc=None, rot=None):
        """Una pantalla encendida. Devuelve el objeto; `pasar` cambia de lámina."""
        o = self.ctx.objeto('pantalla', F.plano(w, h, r), M.pantalla(self.ctx, 'pantalla', rutas, self.brillo_pantalla), padre, loc, rot)
        return o

    def impreso(self, w, h, r, ruta, padre, loc=None, rot=None):
        return self.ctx.objeto('impreso', F.plano(w, h, r), M.estampa(self.ctx, 'impreso', ruta, 0.55), padre, loc, rot)

    def impreso_malla(self, malla, ruta, padre):
        return self.ctx.objeto('impreso', malla, M.estampa(self.ctx, 'impreso', ruta, 0.7), padre)

    calor = C.lineal('#FFC98A')

    def farol(self, malla, nombre, padre, loc=None, rot=None, fuerza=2.2):
        """Un plano que ilumina de verdad (vidriera, umbral). Su material es propio: `encender` lo prende y apaga."""
        return self.ctx.objeto(nombre, malla, M.luz(self.ctx, nombre, self.calor, fuerza), padre, loc, rot)

    def encender(self, farol, f):
        """`f(t)` es la fuerza de la luz en cada momento."""
        self.ctx.entrada(farol.active_material, 'luz', 'Strength', f)

    def pasar(self, pantalla, i, t0, dur=0.34):
        """La lámina `i` empuja a la anterior desde `t0`; con dur=0 cambia de golpe."""
        arbol = pantalla.active_material.node_tree
        f = (lambda t: 1.0 if t >= t0 else 0.0) if dur <= 0 else (lambda t: suave5(tramo(t, t0, t0 + dur)))
        self.ctx.valor(arbol, f'nodes["k{i}"].outputs[0].default_value', f)

    def pieza(self, malla, rol, padre=None, loc=None, rot=None, esc=None, nombre=None):
        return self.ctx.objeto(nombre or rol, self.forma(malla, rol), self.mat(rol), padre, loc, rot, esc)
