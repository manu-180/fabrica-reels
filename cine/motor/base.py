import math
import random

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from . import color as C
from .tiempo import pchip, pchip_v

LINEAL, CONSTANTE = 1, 0


class Ctx:
    # Con la cámara al mismo paso que el dibujo, dos cuadros seguidos son idénticos y se renderiza uno solo.
    camara_a_saltos = False

    """La escena en construcción: tiempos, paleta, azar propio del guion, animación y eventos de sonido."""

    def __init__(self, conf, fps, ancho=720, alto=1280, cada=1):
        self.conf = conf
        self.fps = fps
        self.ancho, self.alto = ancho, alto
        self.duracion = float(conf['duracion'])
        self.n = int(math.ceil(self.duracion * fps - 1e-6))
        # Los tiempos del guion vienen con cuatro decimales: 7.9167 es el cuadro 190, aunque 190 / 24 dé un pelo menos. Sin este
        # corrimiento la cámara y los objetos cortan en cuadros distintos.
        self.tiempos = [k / fps + 6e-5 for k in range(self.n)]
        self.saltos = set()
        # En stop motion lo que actúa cambia cada `cada` cuadros; la cámara sigue pareja.
        self.cada = cada
        self.de_a = [self.tiempos[k - k % cada] for k in range(self.n)]
        self.pal = {k: C.lineal(v) for k, v in conf['paleta'].items() if isinstance(v, str) and v.startswith('#')}
        self.oscura = C.luminancia(self.pal['fondo']) < 0.18
        self.rnd = random.Random(str(conf.get('semilla', conf.get('clave', 'x'))))
        self.eventos = []
        self.medidas = []
        self._curvas = {}
        self._ventanas = []
        self._fuentes = {}
        self._mats = {}
        self._mallas = {}
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.esc = bpy.context.scene
        self.col = self.esc.collection

    # ---- objetos ----
    def fuente(self, rol='titulo'):
        ruta = self.conf['fuentes'][rol]
        if ruta not in self._fuentes:
            self._fuentes[ruta] = bpy.data.fonts.load(ruta)
        return self._fuentes[ruta]

    def vacio(self, nombre='grupo', padre=None):
        o = bpy.data.objects.new(nombre, None)
        self.col.objects.link(o)
        if padre is not None:
            o.parent = padre
        return o

    def objeto(self, nombre, malla, mat=None, padre=None, loc=None, rot=None, esc=None):
        o = bpy.data.objects.new(nombre, malla)
        self.col.objects.link(o)
        if mat is not None:
            if o.type == 'MESH' and len(malla.materials) == 0:
                malla.materials.append(mat)
            else:
                o.material_slots[0].link = 'OBJECT'
                o.material_slots[0].material = mat
        if padre is not None:
            o.parent = padre
        if loc is not None:
            o.location = loc
        if rot is not None:
            o.rotation_euler = rot
        if esc is not None:
            o.scale = (esc,) * 3 if isinstance(esc, (int, float)) else esc
        return o

    # ---- animación ----
    def _curva(self, dato, ruta, indice, valores, interp=None):
        if interp is None:
            interp = LINEAL if self.cada == 1 else CONSTANTE
        v = np.asarray(valores, dtype=np.float64)
        self._curvas.setdefault(dato, {})[(ruta, indice)] = (v, interp)

    def mover(self, o, loc=None, rot=None, esc=None, visible=None):
        """Cada argumento es una función de t (s) o un valor fijo."""
        for ruta, f, n in (('location', loc, 3), ('rotation_euler', rot, 3), ('scale', esc, 3)):
            if f is None:
                continue
            if not callable(f):
                setattr(o, ruta, (f,) * 3 if isinstance(f, (int, float)) else f)
                continue
            vs = [f(t) for t in self.de_a]
            if isinstance(vs[0], (int, float)):
                vs = [(v, v, v) for v in vs]
            for i in range(n):
                self._curva(o, ruta, i, [v[i] for v in vs])
        if visible is not None:
            fuera = np.array([0.0 if visible(t) else 1.0 for t in self.tiempos])
            if o.type == 'EMPTY':
                self._ventanas.append((o, fuera))
            else:
                self._curva(o, 'hide_render', 0, fuera, CONSTANTE)

    def pose(self, o, f):
        """Hornea una transformación completa: `f(t)` → Matrix, o (loc, cuaternión[, escala])."""
        o.rotation_mode = 'QUATERNION'
        ls, qs, es, antes = [], [], [], None
        for t in self.de_a:
            r = f(t)
            if isinstance(r, Matrix):
                l, q, e = r.decompose()
            else:
                l, q = Vector(r[0]), r[1].copy()
                e = r[2] if len(r) > 2 else 1.0
                e = Vector((e,) * 3) if isinstance(e, (int, float)) else Vector(e)
            if antes is not None and antes.dot(q) < 0:
                q.negate()
            antes = q
            ls.append(tuple(l)), qs.append(tuple(q)), es.append(tuple(e))
        for i in range(3):
            self._curva(o, 'location', i, [v[i] for v in ls])
            self._curva(o, 'scale', i, [v[i] for v in es])
        for i in range(4):
            self._curva(o, 'rotation_quaternion', i, [v[i] for v in qs])

    def valor(self, dato, ruta, f, indice=0):
        self._curva(dato, ruta, indice, [f(t) for t in self.de_a])

    def entrada(self, mat, nodo, enchufe, f, indice=None):
        """Anima un enchufe de un nodo. `f` devuelve un número, o una tupla si `indice` es None y es color."""
        n = mat.node_tree.nodes[nodo]
        i = list(n.inputs).index(n.inputs[enchufe]) if isinstance(enchufe, str) else enchufe
        ruta = f'nodes["{nodo}"].inputs[{i}].default_value'
        vs = [f(t) for t in self.de_a]
        if isinstance(vs[0], (tuple, list)):
            for k in range(len(vs[0])):
                self._curva(mat.node_tree, ruta, k, [v[k] for v in vs])
        else:
            self._curva(mat.node_tree, ruta, indice or 0, vs)

    def ventana(self, raiz, a, b):
        """Todo lo que cuelga de `raiz` existe sólo entre a y b: lo que no se ve no gasta memoria ni tiempo."""
        self._ventanas.append((raiz, np.array([0.0 if a <= t <= b else 1.0 for t in self.tiempos])))

    def _aplicar_ventanas(self):
        for raiz, fuera in self._ventanas:
            for o in [raiz, *raiz.children_recursive]:
                if o.type == 'EMPTY':
                    continue
                c = self._curvas.setdefault(o, {})
                v = c.get(('hide_render', 0))
                c[('hide_render', 0)] = (np.maximum(v[0], fuera) if v is not None else fuera, CONSTANTE)

    def hornear(self):
        self._aplicar_ventanas()
        cuadros = np.arange(self.n, dtype=np.float64)
        # En un corte el cuadro anterior queda quieto: interpolado, el desenfoque de movimiento barre de un plano al otro.
        parejo = [CONSTANTE if k in self.saltos else LINEAL for k in range(self.n)]
        for dato, curvas in self._curvas.items():
            vivas = {k: c for k, c in curvas.items() if np.ptp(c[0]) > 1e-7}
            for (ruta, i), (v, _) in curvas.items():
                if (ruta, i) in vivas:
                    continue
                if ruta in ('location', 'rotation_euler', 'rotation_quaternion', 'scale'):
                    getattr(dato, ruta)[i] = v[0]
                elif ruta == 'hide_render':
                    dato.hide_render = bool(v[0] > 0.5)
                else:
                    vivas[(ruta, i)] = (v, LINEAL)
            if not vivas:
                continue
            accion = bpy.data.actions.new(dato.name[:50])
            ranura = accion.slots.new(id_type=dato.id_type, name=dato.name[:50])
            ad = dato.animation_data_create()
            ad.action = accion
            ad.action_slot = ranura
            bolsa = accion.layers.new('c').strips.new(type='KEYFRAME').channelbag(ranura, ensure=True)
            for (ruta, i), (v, interp) in vivas.items():
                fc = bolsa.fcurves.new(ruta, index=i)
                fc.keyframe_points.add(self.n)
                co = np.empty(self.n * 2)
                co[0::2], co[1::2] = cuadros, v
                fc.keyframe_points.foreach_set('co', co)
                fc.keyframe_points.foreach_set('interpolation', parejo if interp == LINEAL else [interp] * self.n)
                fc.update()

    def sonido(self, t, nombre, vol=1.0, **extra):
        if -0.5 <= t <= self.duracion:
            self.eventos.append({'t': round(float(t), 3), 'sfx': nombre, 'vol': vol, **extra})

    # ---- cámara ----
    def visible(self, lente, d):
        """Ancho y alto que se ven a la distancia d (el sensor de 36 mm es el lado largo, el alto)."""
        alto = d * 36.0 / lente
        return alto * self.ancho / self.alto, alto

    def lejos(self, lente, ancho, alto):
        """A qué distancia un cuadro de ese ancho y alto entra justo."""
        return max(ancho * self.alto / self.ancho, alto) * lente / 36.0

    def camara(self, f, fstop=None, cerca=0.05, lejos=4000, cortes=()):
        """`f(t)` → dict(pos, mira, lente, giro, foco). `giro` en grados; `foco` a una distancia (o a `mira`)."""
        cam = bpy.data.cameras.new('camara')
        o = bpy.data.objects.new('camara', cam)
        self.col.objects.link(o)
        self.esc.camera = o
        o.rotation_mode = 'QUATERNION'
        cam.clip_start, cam.clip_end = cerca, lejos
        pos, rot, lentes, focos = [], [], [], []
        antes = None
        for t in (self.de_a if self.camara_a_saltos else self.tiempos):
            p = f(t)
            a, b = Vector(p['pos']), Vector(p['mira'])
            q = (b - a).to_track_quat('-Z', 'Y')
            if p.get('giro'):
                q = q @ Quaternion((0, 0, 1), math.radians(p['giro']))
            if antes is not None and antes.dot(q) < 0:
                q.negate()
            antes = q
            pos.append(tuple(a))
            rot.append(tuple(q))
            lentes.append(p.get('lente', 35))
            focos.append(p.get('foco') or (b - a).length)
        self.saltos |= {int(math.ceil(t * self.fps - 0.01)) - 1 for t in cortes}
        for i in range(3):
            self._curva(o, 'location', i, [v[i] for v in pos], LINEAL)
        for i in range(4):
            self._curva(o, 'rotation_quaternion', i, [v[i] for v in rot], LINEAL)
        self._curva(cam, 'lens', 0, lentes, LINEAL)
        if fstop:
            cam.dof.use_dof = True
            if callable(fstop):
                self._curva(cam, 'dof.aperture_fstop', 0, [fstop(t) for t in self.tiempos], CONSTANTE)
            else:
                cam.dof.aperture_fstop = fstop
            cam.dof.aperture_blades = 0
            self._curva(cam, 'dof.focus_distance', 0, focos, LINEAL)
        self.cam = o
        self._poses = list(zip(pos, rot, lentes))
        return o

    def en_cuadro(self, k, punto):
        """Dónde cae un punto del mundo en el cuadro k, en fracciones del cuadro (0,0 arriba a la izquierda)."""
        pos, rot, lente = self._poses[min(k, self.n - 1)]
        v = Quaternion(rot).inverted() @ (Vector(punto) - Vector(pos))
        if v.z >= -1e-6:
            return None
        alto = -v.z * 36.0 / lente
        ancho = alto * self.ancho / self.alto
        return 0.5 + v.x / ancho, 0.5 - v.y / alto


def poses(lista):
    """Cámara que pasa por poses [(t, dict(pos, mira, lente, giro))] sin tirones."""
    ts = [t for t, _ in lista]
    fp = pchip_v(ts, [p['pos'] for _, p in lista])
    fm = pchip_v(ts, [p['mira'] for _, p in lista])
    fl = pchip(ts, [p.get('lente', 35) for _, p in lista])
    fg = pchip(ts, [p.get('giro', 0.0) for _, p in lista])
    return lambda t: {'pos': fp(t), 'mira': fm(t), 'lente': fl(t), 'giro': fg(t)}
