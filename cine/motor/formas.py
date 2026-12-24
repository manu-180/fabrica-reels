import math

import bmesh
import bpy
import numpy as np

"""Geometría de la utilería. Todo sale con normales suaves y aristas biseladas: el bisel es lo que agarra la luz."""


def malla(nombre, verts, caras, suave=True, agudo=None):
    m = bpy.data.meshes.new(nombre)
    m.from_pydata([tuple(v) for v in verts], [], [tuple(c) for c in caras])
    m.validate()
    terminar(m, suave, agudo)
    return m


def terminar(m, suave=True, agudo=None):
    if suave:
        m.shade_smooth()
        if agudo is not None:
            m.set_sharp_from_angle(angle=math.radians(agudo))
    m.update()
    return m


def _de_curva(c, agudo=40):
    o = bpy.data.objects.new('tmp', c)
    bpy.context.scene.collection.objects.link(o)
    dg = bpy.context.evaluated_depsgraph_get()
    m = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    bpy.data.objects.remove(o)
    bpy.data.curves.remove(c)
    m.materials.clear()
    return terminar(m, True, agudo)


def caja(dx, dy, dz, r=0.04, seg=4, base=True):
    """Caja redondeada con la cara de abajo en z=0 (o centrada si base=False)."""
    r = min(r, dx / 2 - 1e-4, dy / 2 - 1e-4, dz / 2 - 1e-4)
    hx, hy, hz = dx / 2 - r, dy / 2 - r, dz / 2 - r
    ejes = []
    for h in (hx, hy, hz):
        ejes.append([-h - r * math.cos(a) for a in np.linspace(0, math.pi / 2, seg + 1)] + [h + r * math.sin(a) for a in np.linspace(0, math.pi / 2, seg + 1)])
    verts, indice, caras = [], {}, []

    def punto(p):
        q = [max(-h, min(h, x)) for x, h in zip(p, (hx, hy, hz))]
        d = [a - b for a, b in zip(p, q)]
        largo = math.sqrt(sum(x * x for x in d)) or 1.0
        v = tuple(b + r * x / largo for b, x in zip(q, d))
        k = tuple(round(x, 6) for x in v)
        if k not in indice:
            indice[k] = len(verts)
            verts.append(v)
        return indice[k]

    n = len(ejes[0])
    lado = (hx + r, hy + r, hz + r)
    for eje in range(3):
        u, w = (eje + 1) % 3, (eje + 2) % 3
        for s in (-1, 1):
            g = [[None] * n for _ in range(n)]
            for i in range(n):
                for j in range(n):
                    p = [0, 0, 0]
                    p[eje] = s * lado[eje]
                    p[u], p[w] = ejes[u][i], ejes[w][j]
                    g[i][j] = punto(p)
            for i in range(n - 1):
                for j in range(n - 1):
                    c = [g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1]]
                    if s < 0:
                        c.reverse()
                    c = [x for k, x in enumerate(c) if x != c[k - 1]]
                    if len(c) >= 3:
                        caras.append(c)
    if base:
        verts = [(x, y, z + dz / 2) for x, y, z in verts]
    return malla('caja', verts, caras)


def rect_redondo(w, h, r, n=8, centro=(0, 0)):
    r = min(r, w / 2 - 1e-4, h / 2 - 1e-4)
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((centro[0] + cx + r * math.cos(a), centro[1] + cy + r * math.sin(a)))
    return pts


def circulo(r, n=64, centro=(0, 0)):
    return [(centro[0] + r * math.cos(2 * math.pi * k / n), centro[1] + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def placa(contornos, espesor, bisel=0.01, seg=3, agudo=40):
    """Losa del contorno 2D (XY) con espesor en Z, centrada en z=0. Con varios contornos, los de adentro son agujeros."""
    if contornos and isinstance(contornos[0][0], (int, float)):
        contornos = [contornos]
    c = bpy.data.curves.new('placa', 'CURVE')
    c.dimensions = '2D'
    c.fill_mode = 'BOTH'
    bisel = min(bisel, espesor / 2 - 1e-5)
    c.extrude = espesor / 2 - bisel
    c.bevel_depth = bisel
    c.bevel_resolution = seg
    c.offset = -bisel
    for pts in contornos:
        s = c.splines.new('POLY')
        s.points.add(len(pts) - 1)
        for p, (x, y) in zip(s.points, pts):
            p.co = (x, y, 0, 1)
        s.use_cyclic_u = True
    return _de_curva(c, agudo)


def tubo(puntos, radio, cerrado=False, seg=6, suave=True, radios=None):
    c = bpy.data.curves.new('tubo', 'CURVE')
    c.dimensions = '3D'
    c.bevel_depth = radio
    c.bevel_resolution = seg
    c.use_fill_caps = True
    s = c.splines.new('NURBS' if suave else 'POLY')
    s.points.add(len(puntos) - 1)
    for k, (p, v) in enumerate(zip(s.points, puntos)):
        p.co = (*v, 1)
        if radios:
            p.radius = radios[k]
    if suave:
        s.order_u = min(4, len(puntos))
        s.use_endpoint_u = not cerrado
        s.resolution_u = 8
    s.use_cyclic_u = cerrado
    return _de_curva(c, 50)


def torno(perfil, n=64, agudo=38):
    """Sólido de revolución alrededor de Z a partir de [(radio, z)] de abajo hacia arriba."""
    verts, caras = [], []
    anillos = []
    for r, z in perfil:
        if r < 1e-6:
            anillos.append([len(verts)])
            verts.append((0, 0, z))
        else:
            anillos.append(list(range(len(verts), len(verts) + n)))
            verts += [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), z) for k in range(n)]
    for a, b in zip(anillos, anillos[1:]):
        for k in range(n):
            j = (k + 1) % n
            if len(a) == 1 and len(b) == 1:
                continue
            if len(a) == 1:
                caras.append((a[0], b[j], b[k])[::-1])
            elif len(b) == 1:
                caras.append((a[k], a[j], b[0]))
            else:
                caras.append((a[k], a[j], b[j], b[k]))
    return malla('torno', verts, caras, True, agudo)


def cilindro(r, h, bisel=0.02, n=64, seg=3):
    b = min(bisel, r * 0.49, h * 0.49)
    p = [(0, 0), (r - b, 0)]
    p += [(r - b + b * math.sin(a), b - b * math.cos(a)) for a in np.linspace(0, math.pi / 2, seg + 1)[1:]]
    p += [(r - b + b * math.cos(a), h - b + b * math.sin(a)) for a in np.linspace(0, math.pi / 2, seg + 1)]
    p += [(0, h)]
    return torno(p, n)


def esfera(r=1.0, sub=4):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    m = bpy.data.meshes.new('esfera')
    bm.to_mesh(m)
    bm.free()
    return terminar(m)


def plano(w, h, r=0.0, n=8):
    """Plano en XZ mirando a -Y, con UV de 0 a 1. Para pantallas."""
    pts = rect_redondo(w, h, r, n) if r > 0 else [(w / 2, h / 2), (-w / 2, h / 2), (-w / 2, -h / 2), (w / 2, -h / 2)]
    m = bpy.data.meshes.new('plano')
    m.from_pydata([(x, 0, y) for x, y in pts], [], [tuple(reversed(range(len(pts))))])
    m.update()
    if m.polygons[0].normal.y > 0:
        m.flip_normals()
    uv = m.uv_layers.new(name='uv')
    for l in m.loops:
        x, _, z = m.vertices[l.vertex_index].co
        uv.data[l.index].uv = (x / w + 0.5, z / h + 0.5)
    return m


def rejilla(x0, x1, y0, y1, nx, ny, fz):
    """Terreno: `fz(X, Y)` recibe matrices de numpy y devuelve alturas."""
    X, Y = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(y0, y1, ny))
    Z = fz(X, Y)
    v = np.stack([X, Y, Z], -1).reshape(-1, 3)
    i = np.arange((ny - 1) * nx).reshape(ny - 1, nx)[:, :-1].reshape(-1)
    c = np.stack([i, i + 1, i + nx + 1, i + nx], -1)
    m = bpy.data.meshes.new('rejilla')
    m.vertices.add(len(v))
    m.vertices.foreach_set('co', v.reshape(-1))
    m.loops.add(c.size)
    m.loops.foreach_set('vertex_index', c.reshape(-1))
    m.polygons.add(len(c))
    m.polygons.foreach_set('loop_start', np.arange(0, c.size, 4))
    m.update(calc_edges=True)
    return terminar(m)


def unir(mallas_y_mats):
    """Une mallas ya colocadas [(malla, Matrix)] en una sola (mismo material)."""
    bm = bmesh.new()
    for m, mtx in mallas_y_mats:
        t = m.copy()
        t.transform(mtx)
        bm.from_mesh(t)
        bpy.data.meshes.remove(t)
    m = bpy.data.meshes.new('unida')
    bm.to_mesh(m)
    bm.free()
    return m
