import math

from mathutils import Quaternion, Vector

from .. import color as C
from .. import formas as F
from .. import letras as L
from .. import materiales as M
from ..personaje import PELOS, PIELES, Muneco
from ..tiempo import caida, resorte, suave5, tramo


class Base:
    """Un mundo: la piel (materiales y formas), el decorado, la luz y la cámara. La utilería y el muñeco son de todos."""

    fps = 24
    cada = 1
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

    # ---- encuadre ----
    def rayo(self, pose, u, v):
        """Origen y dirección del rayo que pasa por (u, v) del cuadro; 0,0 es arriba a la izquierda."""
        a = Vector(pose['pos'])
        q = (Vector(pose['mira']) - a).to_track_quat('-Z', 'Y')
        if pose.get('giro'):
            q = q @ Quaternion((0, 0, 1), math.radians(pose['giro']))
        alto = 36.0 / pose['lente']
        return a, q @ Vector(((u - 0.5) * alto * self.ctx.ancho / self.ctx.alto, (0.5 - v) * alto, -1.0))

    def en_plano(self, pose, u, v, y):
        a, d = self.rayo(pose, u, v)
        return a + d * ((y - a.y) / d.y)

    def en_piso(self, pose, u, v, z=0.0):
        a, d = self.rayo(pose, u, v)
        return a + d * ((z - a.z) / d.z)

    def donde(self, pose, punto):
        """(u, v) donde se ve un punto."""
        a = Vector(pose['pos'])
        q = (Vector(pose['mira']) - a).to_track_quat('-Z', 'Y')
        if pose.get('giro'):
            q = q @ Quaternion((0, 0, 1), math.radians(pose['giro']))
        p = q.inverted() @ (Vector(punto) - a)
        alto = -p.z * 36.0 / pose['lente']
        return float(0.5 + p.x / (alto * self.ctx.ancho / self.ctx.alto)), float(0.5 - p.y / alto)

    ARRIBA, LADO = 0.115, 0.058

    def poner_titulo(self, e, g, mat, fuerte, techo, pose, prof, entra='salta', frente=0.3, margen=0.020, **k):
        """Título en el plano y=prof, en el hueco que deja la acción: de la zona segura de arriba al techo de la escena."""
        c = self.ctx
        abajo = self.donde(pose, (0, frente, techo))[1] - margen
        a = [self.en_plano(pose, u, v, prof) for u, v in ((self.LADO, self.ARRIBA), (1 - self.LADO, self.ARRIBA), (self.LADO, abajo), (1 - self.LADO, abajo))]
        x0, x1 = max(a[0].x, a[2].x), min(a[1].x, a[3].x)
        z1, z0 = min(a[0].z, a[1].z), max(a[2].z, a[3].z)
        op = dict(mayus=False, extr_abs=0.085, bisel=0.016, ratio=1.75, aire=0.30, max_lineas=4)
        op.update(k)
        b = L.bloque(c, e['texto'], x1 - x0, z1 - z0, mat, fuerte, destacar=e.get('destacar'), padre=g, **op)
        z = z0 + (z1 - z0 - b.alto) * 0.42
        b.raiz.location = ((x0 + x1) / 2, prof, z)
        self.animar_titulo(b, e, entra)
        e['titulo'] = b
        o = g.location
        c.medidas.append({'t': round(e['t0'] + 0.9, 2), 'que': e['texto'], 'esquinas': [(o.x + (x0 + x1) / 2 + sx * b.ancho / 2, o.y + prof, o.z + z + sz * b.alto) for sx in (-1, 1) for sz in (0, 1)]})
        return b

    def animar_titulo(self, b, e, como):
        c = self.ctx
        t0, n = e['t0'] - 0.16, len(b.letras)
        paso = min(0.026, 0.55 / max(1, n))
        for l in b.letras:
            t = t0 + l.i * paso if e['i'] else -0.42 + l.i * paso * 0.55
            if e['i'] == 0 and l.acento:
                t += 0.30
            x, z, s = l.x, l.z, l.tam
            if como == 'salta':
                c.mover(l.o, loc=lambda u, t=t, x=x, z=z: (x, 0.30 * (1 - resorte(u - t, 2.3, 0.6)), z), esc=lambda u, t=t, s=s: s * max(1e-3, resorte(u - t, 2.3, 0.52)))
            elif como == 'cae':
                alto, g = 2.6, 46.0
                c.mover(l.o, loc=lambda u, t=t, x=x, z=z: (x, 0, z + caida(u - t, alto, g, 0.14)), visible=lambda u, t=t: u >= t)
            elif como == 'sube':
                c.mover(l.o, loc=lambda u, t=t, x=x, z=z: (x, 0, z - 1.5 * (1 - resorte(u - t, 1.7, 0.72))), visible=lambda u, t=t: u >= t)
        if e['i']:
            c.sonido(t0 + 0.12, 'letras', 0.35)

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

    brillo_pantalla, reflejo_pantalla = 1.0, 0.6

    def pantalla(self, w, h, r, rutas, padre, loc=None, rot=None):
        """Una pantalla encendida. Devuelve el objeto; `pasar` cambia de lámina."""
        o = self.ctx.objeto('pantalla', F.plano(w, h, r), M.pantalla(self.ctx, 'pantalla', rutas, self.brillo_pantalla, self.reflejo_pantalla), padre, loc, rot)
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
