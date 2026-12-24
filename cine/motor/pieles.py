import math
import os

import bpy
import numpy as np
from mathutils import Vector

from . import color as C
from . import materiales as M

"""Las pieles de una persona con esqueleto: el mismo cuerpo se ve de carne, dibujado o en tinta según el material."""


def dato(ruta):
    im = bpy.data.images.load(ruta, check_existing=True)
    im.colorspace_settings.name = 'Non-Color'
    return im


def textura(m, ruta, color=True, interp='Linear', nombre=None):
    t = m.n('TexImage', nombre, interpolation=interp, extension='REPEAT')
    t.image = M.imagen(ruta) if color else dato(ruta)
    return t


def separar_ojos(p):
    """Los ojos vienen pintados en la misma textura que la cara: con material propio pueden tener brillo de ojo mojado."""
    for o in p.mallas:
        ids = {g.index for g in o.vertex_groups if g.name.endswith('REye') or g.name.endswith('LEye')}
        if not ids:
            continue
        suyo = np.zeros(len(o.data.vertices), bool)
        for v in o.data.vertices:
            suyo[v.index] = any(g.group in ids and g.weight > 0.5 for g in v.groups)
        o.data.materials.append(None)
        n = len(o.data.materials) - 1
        for f in o.data.polygons:
            if all(suyo[i] for i in f.vertices):
                f.material_index = n
        return o, n
    return None, None


def realista(p, ctx, tinte=None, sss=0.20):
    """Piel con luz adentro, tela mate, pelo con brillo y ojos mojados."""
    d = p.dir
    hechos = {}

    def base(cual, **k):
        m = M.Mat(ctx, cual)
        col = textura(m, os.path.join(d, cual + '_color.jpg')).outputs[0]
        esp = textura(m, os.path.join(d, cual + '_specular.jpg'), False).outputs[0]
        nm = m.n('NormalMap')
        nm.inputs['Strength'].default_value = k.get('relieve', 1.0)
        m.une(textura(m, os.path.join(d, cual + '_normal.jpg'), False).outputs[0], nm.inputs['Color'])
        h = m.n('SeparateColor', mode='HSV')
        m.une(col, h.inputs[0])
        # Lo que tiene tono de carne deja pasar luz; el resto es tela.
        piel = m.sube('MULTIPLY', m.sube('LESS_THAN', m.sube('ABSOLUTE', m.sube('SUBTRACT', h.outputs[0], 0.055)), 0.05), m.sube('GREATER_THAN', h.outputs[1], 0.22))
        rug = m.sube('SUBTRACT', k.get('rug', 0.66), m.sube('MULTIPLY', esp, 0.55), tope=True)
        s = m.cuerpo(col, rug=rug, normal=nm.outputs[0], espec=k.get('espec', 0.42), sss=m.sube('MULTIPLY', piel, sss), sss_escala=0.011, pelusa=0.0)
        return m, s
    for cual in ('body', 'head'):
        m, s = base(cual, rug=0.70 if cual == 'body' else 0.60)
        hechos[cual] = m.cerrar(s)
    if os.path.exists(os.path.join(d, 'opacity_color.webp')):
        m = M.Mat(ctx, 'opacity')
        t = textura(m, os.path.join(d, 'opacity_color.webp'))
        b = m.cuerpo(t.outputs[0], rug=0.42, espec=0.45)
        tr = m.n('BsdfTransparent')
        x = m.n('MixShader')
        m.une(t.outputs[1], x.inputs[0])
        m.une(tr.outputs[0], x.inputs[1])
        m.une(b, x.inputs[2])
        hechos['opacity'] = m.cerrar(x.outputs[0])
    m = M.Mat(ctx, 'ojo')
    col = textura(m, os.path.join(d, 'head_color.jpg')).outputs[0]
    hechos['ojo'] = m.cerrar(m.cuerpo(m.mix(1.0, col, (0.92, 0.92, 0.92), 'MULTIPLY'), rug=0.28, espec=0.5, capa=1.0, capa_rug=0.015))
    for x, i in (('body', 1), ('head', 2), ('opacity', 3), ('ojo', 4)):
        if x in hechos:
            hechos[x].pass_index = i
    o, n = separar_ojos(p)
    if o is not None:
        o.data.materials[n] = hechos['ojo']
    for o in p.mallas:
        for i, m in enumerate(o.data.materials):
            c = (m.name if m else 'ojo').split('.')[0]
            if c in hechos:
                o.data.materials[i] = hechos[c]
        for f in o.data.polygons:
            f.use_smooth = True
    return hechos


def alisar_normales(o, centro, k=0.85):
    """La cara dibujada no tiene sombras de volumen: sus normales pasan a ser las de una esfera."""
    me = o.data
    n = len(me.vertices)
    no, co = np.empty(n * 3, np.float32), np.empty(n * 3, np.float32)
    me.vertices.foreach_get('normal', no)
    me.vertices.foreach_get('co', co)
    no, co = no.reshape(-1, 3), co.reshape(-1, 3)
    e = co - np.array(centro)
    e /= np.maximum(1e-6, np.linalg.norm(e, axis=1, keepdims=True))
    v = no * (1 - k) + e * k
    v /= np.maximum(1e-6, np.linalg.norm(v, axis=1, keepdims=True))
    me.normals_split_custom_set_from_vertices([tuple(x) for x in v])


def lado_de_afuera(p, o):
    """1 en los vértices que llevan contorno. La ropa viene con caras dobles (una para cada lado): si la de adentro también
    lo lleva, la tinta tapa la manga entera."""
    me = o.data
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    r = np.round(co, 5)
    grupos = {}
    for f in me.polygons:
        grupos.setdefault(tuple(sorted(tuple(r[i]) for i in f.vertices)), []).append(f)
    seg = []
    ad = p.arm.data.bones
    for a, b in (('cadera', 'col2'), ('col2', 'cabeza'), *((f'{x}_{l}', f'{y}_{l}') for l in 'id' for x, y in (('brazo', 'ante'), ('ante', 'mano'), ('muslo', 'pant'), ('pant', 'pie')))):
        seg.append((np.array(ad[p.huesos[a]].head_local), np.array(ad[p.huesos[b]].head_local)))
    vale = np.ones(n, np.float32)
    afuera = set()
    for fs in grupos.values():
        if len(fs) < 2:
            continue
        for f in fs:
            c = np.array(f.center)
            mejor = min((c - (a + (b - a) * np.clip(np.dot(c - a, b - a) / np.dot(b - a, b - a), 0, 1)) for a, b in seg), key=lambda v: float(v @ v))
            if float(mejor @ np.array(f.normal)) < 0:
                vale[list(f.vertices)] = 0
            else:
                afuera.update(f.vertices)
    vale[list(afuera)] = 1
    return vale


def contorno(ctx, o, color, vale, grosor=0.0022, mat=None):
    """Línea de tinta: una cáscara apenas más grande que sólo se ve por atrás del cuerpo, y sólo donde `vale` es 1."""
    if mat is None:
        m = M.Mat(ctx, 'linea')
        lp = m.n('LightPath')
        ver = m.sube('MULTIPLY', lp.outputs['Is Camera Ray'], m.sube('SUBTRACT', 1.0, m.n('NewGeometry').outputs['Backfacing']))
        ver = m.sube('MULTIPLY', ver, m.sube('GREATER_THAN', m.n('Attribute', attribute_name='con_linea').outputs['Fac'], 0.5))
        x = m.n('MixShader')
        m.une(ver, x.inputs[0])
        m.une(m.n('BsdfTransparent').outputs[0], x.inputs[1])
        m.une(m.emisor(color, 1.0), x.inputs[2])
        mat = m.cerrar(solo_ojos(m, x.outputs[0], True))
    at = o.data.attributes.new('con_linea', 'FLOAT', 'POINT')
    at.data.foreach_set('value', vale)
    o.data.materials.append(mat)
    s = o.modifiers.new('contorno', 'SOLIDIFY')
    s.thickness = grosor
    s.offset = 1.0
    s.use_flip_normals = True
    s.use_rim = False
    s.material_offset = len(o.data.materials) + 5
    return mat, s


def solo_ojos(m, r, pasa):
    """Llave para la segunda pasada: con el valor en 1 el pelo desaparece (`pasa`) y la piel recorta, y quedan sólo los ojos."""
    k = m.n('Value', 'solo_ojos')
    k.outputs[0].default_value = 0.0
    x = m.n('MixShader')
    m.une(k.outputs[0], x.inputs[0])
    m.une(r, x.inputs[1])
    m.une(m.n('BsdfTransparent' if pasa else 'Holdout').outputs[0], x.inputs[2])
    return x.outputs[0]


# Con el sol en 1 y el borde duro, el Toon de Cycles devuelve color * TOON: se divide para que la zona iluminada salga tal cual.
def dibujo(ctx, m, luz, sombra, sol, alfa=None, corte=0.0, suave=0.02, brillo=None):
    """Dos tonos: `sombra` siempre y la diferencia hasta `luz` donde pega el sol (con sombras arrojadas de verdad)."""
    dif = m.mix(1.0, luz, sombra, 'SUBTRACT')
    t = m.n('BsdfToon', component='DIFFUSE')
    t.inputs['Size'].default_value = 0.5 * math.pi * (1 - corte) / (math.pi / 2)
    t.inputs['Smooth'].default_value = suave
    m.une(dif, t.inputs['Color'])
    s = m.n('AddShader')
    m.une(m.emisor(sombra, 1.0), s.inputs[0])
    m.une(t.outputs[0], s.inputs[1])
    r = s.outputs[0]
    if alfa is not None:
        x = m.n('MixShader')
        m.une(alfa, x.inputs[0])
        m.une(m.n('BsdfTransparent').outputs[0], x.inputs[1])
        m.une(r, x.inputs[2])
        r = x.outputs[0]
    return r


def anime(p, ctx, tintes=None, linea=(0.035, 0.018, 0.022), sombra=(0.62, 0.56, 0.78), grosor=0.0020, tono=None):
    """Dibujo animado: color plano, una sola sombra teñida y contorno de tinta. `tintes` recolorea por parte: TOPS, BOTTOMS, SHOES, HAIR, IRIS."""
    d, tintes = p.dir, {k.upper(): v for k, v in (tintes or {}).items()}
    hechos = {}
    tinta = None
    for o in p.mallas:
        cara = o.name.startswith('Face')
        if cara:
            ad = p.arm.data.bones[p.huesos['cabeza']]
            alisar_normales(o, tuple(ad.head_local + (ad.tail_local - ad.head_local) * 0.0 + Vector((0, 0.03, 0.07))), 0.9)
        for i, m0 in enumerate(o.data.materials):
            nombre = m0.name.split('.')[0]
            if nombre not in hechos:
                q = p.info['mats'][nombre]
                m = M.Mat(ctx, nombre)
                t = textura(m, os.path.join(d, f"img{q['img']}.webp"))
                col = m.mix(1.0, t.outputs[0], q['color'][:3], 'MULTIPLY')
                parte = next((k for k in tintes if k in nombre.upper()), None)
                if parte:
                    col = tintes[parte](m, col) if callable(tintes[parte]) else m.mix(1.0, col, tintes[parte], 'MULTIPLY')
                if tono:
                    col = tono(m, col, nombre)
                piel = 'SKIN' in nombre or 'Mouth' in nombre
                som = m.mix(1.0, col, (0.93, 0.66, 0.66) if piel else sombra, 'MULTIPLY')
                alfa = t.outputs[1] if q['modo'] else None
                if 'EYE' in nombre or 'Brow' in nombre or 'Eyelash' in nombre or 'Eyeline' in nombre:
                    r = m.emisor(col, 1.0)
                    if alfa is not None:
                        x = m.n('MixShader')
                        m.une(alfa, x.inputs[0])
                        m.une(m.n('BsdfTransparent').outputs[0], x.inputs[1])
                        m.une(r, x.inputs[2])
                        r = x.outputs[0]
                else:
                    r = dibujo(ctx, m, col, som, None, alfa)
                    r = solo_ojos(m, r, 'HAIR' in nombre.upper())
                hechos[nombre] = m.cerrar(r)
            o.data.materials[i] = hechos[nombre]
        for f in o.data.polygons:
            f.use_smooth = True
        if cara:
            # El contorno de la cara va sólo en la piel: pestañas y cejas con cáscara se vuelven manchones.
            vale = np.zeros(len(o.data.vertices), np.float32)
            vale[list({v for f in o.data.polygons if 'Face_00_SKIN' in (o.data.materials[f.material_index].name) for v in f.vertices})] = 1
        else:
            vale = lado_de_afuera(p, o)
        tinta, s = contorno(ctx, o, linea, vale, grosor * (0.8 if cara else 1.0), tinta)
    return hechos


# ---- cuerpos simplificados ----
def simplificar(p, ctx, caras):
    """Baja la malla a unas pocas caras conservando el esqueleto. Los gestos de la cara se pierden: a esta escala no se leen."""
    import cv2
    total = sum(len(o.data.polygons) for o in p.mallas)
    for o in p.mallas:
        if o.data.shape_keys:
            o.shape_key_clear()
        d = o.modifiers.new('menos', 'DECIMATE')
        d.ratio = min(1.0, caras / total)
        arm = next(m for m in o.modifiers if m.type == 'ARMATURE')
        arm.show_viewport = arm.show_render = False
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        o.modifiers.remove(d)
        o.data = me
        arm.show_viewport = arm.show_render = True


def colores_por_cara(p, texturas, tono=None):
    """Un color por cara, el promedio de lo que cubre en la textura. `texturas` va de nombre de material a imagen BGR 0-1."""
    for o in p.mallas:
        me = o.data
        uv = me.uv_layers.active
        if uv is None:
            continue
        cap = me.color_attributes.new(name='cara', type='FLOAT_COLOR', domain='CORNER')
        noms = [(m.name.split('.')[0] if m else '') for m in me.materials]
        vals = np.zeros((len(me.loops), 4), np.float32)
        vals[:, 3] = 1
        for f in me.polygons:
            im = texturas.get(noms[f.material_index])
            if im is None:
                im = next(iter(texturas.values()))
            h, w = im.shape[:2]
            c = np.mean([uv.data[i].uv for i in f.loop_indices], axis=0)
            x, y = int((c[0] % 1) * (w - 1)), int((1 - c[1] % 1) * (h - 1))
            col = im[y, x][::-1]
            vals[list(f.loop_indices), :3] = tono(col) if tono else col
        cap.data.foreach_set('color', vals.ravel())
        for f in me.polygons:
            f.use_smooth = False


def facetado(p, ctx, caras=2600, viveza=1.45, cambia=()):
    """Figura de caras planas, como tallada: un color por cara y nada de textura."""
    import cv2

    from . import acabados as A
    simplificar(p, ctx, caras)
    ims = {}
    for n in ('body', 'head', 'opacity'):
        r = os.path.join(p.dir, n + ('_color.webp' if n == 'opacity' else '_color.jpg'))
        if not os.path.exists(r):
            continue
        im = cv2.imread(r).astype(np.float32) / 255
        im = cv2.GaussianBlur(cv2.resize(im, (512, 512), interpolation=cv2.INTER_AREA), (0, 0), 3.0)
        lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB)
        lab[..., 0] = 100 * (lab[..., 0] / 100) ** 0.74
        lab[..., 1:] *= viveza
        for de, a in cambia:
            q = cv2.cvtColor(A.bgr(C.lineal(de))[None, None], cv2.COLOR_BGR2LAB)[0, 0]
            z = cv2.cvtColor(A.bgr(a)[None, None], cv2.COLOR_BGR2LAB)[0, 0]
            k = np.exp(-(((lab - q) * np.array([0.35, 1.0, 1.0])) ** 2).sum(-1) / (2 * 16.0 ** 2))[..., None]
            lab = lab * (1 - k) + (z + np.array([1, 0, 0]) * (lab[..., :1] - q[0]) * 0.7) * k
        b = np.clip(cv2.cvtColor(lab.astype(np.float32), cv2.COLOR_LAB2BGR), 0, 1)
        ims[n] = np.where(b <= 0.04045, b / 12.92, ((b + 0.055) / 1.055) ** 2.4)
    colores_por_cara(p, ims)
    m = M.Mat(ctx, 'faceta')
    a = m.n('Attribute', attribute_name='cara')
    mat = m.cerrar(m.cuerpo(a.outputs['Color'], rug=0.62, espec=0.28))
    for o in p.mallas:
        for i in range(len(o.data.materials)):
            o.data.materials[i] = mat
    return mat


def consola(p, ctx, caras=1500, px=128, colores=26):
    """Modelo de consola de los noventa: pocas caras, textura diminuta sin suavizar y luz calculada por cara."""
    import cv2

    from . import acabados as A
    simplificar(p, ctx, caras)
    d = bpy.app.tempdir
    hechos = {}
    for n in ('body', 'head', 'opacity'):
        r = os.path.join(p.dir, n + ('_color.webp' if n == 'opacity' else '_color.jpg'))
        if not os.path.exists(r):
            continue
        im = cv2.imread(r, cv2.IMREAD_UNCHANGED).astype(np.float32) / 255
        t = px * (2 if n == 'head' else 1)
        im = cv2.resize(im, (t, t), interpolation=cv2.INTER_AREA)
        c = im[..., :3]
        lab = cv2.cvtColor(c, cv2.COLOR_BGR2LAB)
        lab[..., 0] = 100 * (lab[..., 0] / 100) ** 0.80
        lab[..., 1:] *= 1.35
        c = np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR), 0, 1)
        c, _ = A.a_paleta(c, A.paleta_de(c, colores), 5.0)
        if im.shape[2] > 3:
            c = np.dstack([c, (im[..., 3] > 0.45).astype(np.float32)])
        ruta = os.path.join(d, f'{os.path.basename(p.dir)}_{n}_{px}.png')
        cv2.imwrite(ruta, (c * 255 + 0.5).astype(np.uint8))
        m = M.Mat(ctx, n)
        tx = textura(m, ruta, interp='Closest')
        s = m.cuerpo(tx.outputs[0], rug=0.95, espec=0.0)
        if im.shape[2] > 3:
            x = m.n('MixShader')
            m.une(tx.outputs[1], x.inputs[0])
            m.une(m.n('BsdfTransparent').outputs[0], x.inputs[1])
            m.une(s, x.inputs[2])
            s = x.outputs[0]
        hechos[n] = m.cerrar(s)
    for o in p.mallas:
        for i, m in enumerate(o.data.materials):
            c = (m.name if m else 'head').split('.')[0]
            o.data.materials[i] = hechos.get(c, hechos['head'])
        for f in o.data.polygons:
            f.use_smooth = False
    return hechos


def sin_mechones(p):
    """Saca las láminas de pelo que caen al costado de la cara y las pestañas: en piedra parecen rajaduras. Las de arriba quedan."""
    import bmesh
    ojo = next(b for b in p.arm.data.bones if b.name == 'Bip01 LEye').head_local.z
    for o in p.mallas:
        ix = {i for i, m in enumerate(o.data.materials) if m and m.name.split('.')[0] == 'opacity'}
        if not ix:
            continue
        b = bmesh.new()
        b.from_mesh(o.data)
        fuera = [f for f in b.faces if f.material_index in ix and (o.matrix_basis @ f.calc_center_median()).z < ojo + 0.035]
        bmesh.ops.delete(b, geom=fuera, context='FACES')
        b.to_mesh(o.data)
        b.free()


def marmol(p, ctx, color=(0.86, 0.84, 0.80), veta=(0.30, 0.29, 0.30), escala=1.0):
    """Estatua: todo el cuerpo en la misma piedra, con vetas que lo cruzan entero y luz que entra apenas."""
    d = p.dir
    sin_mechones(p)
    hechos = {}
    for cual in ('body', 'head', 'opacity'):
        ruta = os.path.join(d, cual + '_normal.jpg')
        m = M.Mat(ctx, 'marmol-' + cual)
        v = m.coord('Object', escala)
        gr = m.ruido(v, 1.7, 4, 0.60, 1.5)
        fina = m.ruido(v, 5.2, 4, 0.66, 2.4)
        a = m.sube('POWER', m.sube('SUBTRACT', 1.0, m.sube('ABSOLUTE', m.sube('MULTIPLY', m.sube('SUBTRACT', gr, 0.5), 5.0)), tope=True), 7.0)
        b = m.sube('POWER', m.sube('SUBTRACT', 1.0, m.sube('ABSOLUTE', m.sube('MULTIPLY', m.sube('SUBTRACT', fina, 0.5), 7.0)), tope=True), 9.0)
        k = m.sube('ADD', m.sube('MULTIPLY', a, 0.62), m.sube('MULTIPLY', b, 0.26), tope=True)
        nub = m.rampa(m.ruido(v, 0.9, 2, 0.5), [(0.35, 0.0), (0.7, 1.0)])
        col = m.mix(k, m.mix(nub, color, C.por(color, 0.86)), veta)
        nm = None
        if os.path.exists(ruta):
            x = m.n('NormalMap')
            x.inputs['Strength'].default_value = 0.9
            m.une(textura(m, ruta, False).outputs[0], x.inputs['Color'])
            nm = x.outputs[0]
        # En los pliegues se junta polvo: sin esa mugre el mármol parece plástico.
        oc = m.n('AmbientOcclusion', samples=2, only_local=True)
        oc.inputs['Distance'].default_value = 0.05
        col = m.mix(m.sube('POWER', oc.outputs['AO'], 1.6), C.por(color, 0.34), col)
        s = m.cuerpo(col, rug=0.30, normal=nm, espec=0.5)
        if cual == 'opacity' and os.path.exists(os.path.join(d, 'opacity_color.webp')):
            t = textura(m, os.path.join(d, 'opacity_color.webp'))
            x = m.n('MixShader')
            m.une(m.sube('GREATER_THAN', t.outputs[1], 0.4), x.inputs[0])
            m.une(m.n('BsdfTransparent').outputs[0], x.inputs[1])
            m.une(s, x.inputs[2])
            s = x.outputs[0]
        hechos[cual] = m.cerrar(s)
    for o in p.mallas:
        for i, m in enumerate(o.data.materials):
            c = (m.name if m else 'head').split('.')[0]
            o.data.materials[i] = hechos.get(c, hechos['head'])
        for f in o.data.polygons:
            f.use_smooth = True
    return hechos


def lisa(p, ctx, tintes=None):
    """El personaje de anime con su color y nada más: la luz y el material los pone el revelado. Cada parte lleva su número:
    1 cuerpo, 2 cara, 3 pelo, 4 ojos, cejas y boca, 5 ropa."""
    d, tintes = p.dir, {k.upper(): v for k, v in (tintes or {}).items()}
    hechos = {}
    for o in p.mallas:
        for i, m0 in enumerate(o.data.materials):
            nombre = m0.name.split('.')[0]
            if nombre not in hechos:
                q, up = p.info['mats'][nombre], nombre.upper()
                m = M.Mat(ctx, nombre)
                t = textura(m, os.path.join(d, f"img{q['img']}.webp"))
                col = m.mix(1.0, t.outputs[0], q['color'][:3], 'MULTIPLY')
                parte = next((k for k in tintes if k in up), None)
                if parte:
                    col = m.mix(1.0, col, tintes[parte], 'MULTIPLY')
                s = m.cuerpo(col, rug=1.0, espec=0.0)
                if q['modo']:
                    x = m.n('MixShader')
                    m.une(t.outputs[1], x.inputs[0])
                    m.une(m.n('BsdfTransparent').outputs[0], x.inputs[1])
                    m.une(s, x.inputs[2])
                    s = x.outputs[0]
                hechos[nombre] = m.cerrar(s)
                hechos[nombre].pass_index = 4 if any(k in up for k in ('EYE', 'BROW', 'MOUTH')) else 3 if 'HAIR' in up else (2 if 'FACE' in up else 1) if 'SKIN' in up else 5
            o.data.materials[i] = hechos[nombre]
        for f in o.data.polygons:
            f.use_smooth = True
        if o.name.startswith('Face'):
            alisar_normales(o, tuple(p.arm.data.bones[p.huesos['cabeza']].head_local + Vector((0, 0.03, 0.07))), 0.88)
    return hechos


def figura(p, ctx, tintes=None, viveza=1.0):
    """Figura de colección: el personaje de anime en PVC pintado, con luz de estudio de verdad."""
    d, tintes = p.dir, {k.upper(): v for k, v in (tintes or {}).items()}
    hechos = {}
    for o in p.mallas:
        cara = o.name.startswith('Face')
        for i, m0 in enumerate(o.data.materials):
            nombre = m0.name.split('.')[0]
            if nombre not in hechos:
                q = p.info['mats'][nombre]
                m = M.Mat(ctx, nombre)
                t = textura(m, os.path.join(d, f"img{q['img']}.webp"))
                col = m.mix(1.0, t.outputs[0], q['color'][:3], 'MULTIPLY')
                parte = next((k for k in tintes if k in nombre.upper()), None)
                if parte:
                    col = m.mix(1.0, col, tintes[parte], 'MULTIPLY')
                up = nombre.upper()
                piel, pelo = 'SKIN' in up, 'HAIR' in up
                ojo = 'EYE' in up and 'BROW' not in up
                s = m.cuerpo(col, rug=0.42 if piel else 0.30 if pelo else 0.46, espec=0.45, sss=0.16 if piel else 0.0, sss_escala=0.02, capa=0.9 if ojo else 0.22 if pelo else 0.05, capa_rug=0.03 if ojo else 0.18)
                if q['modo']:
                    x = m.n('MixShader')
                    m.une(t.outputs[1], x.inputs[0])
                    m.une(m.n('BsdfTransparent').outputs[0], x.inputs[1])
                    m.une(s, x.inputs[2])
                    s = x.outputs[0]
                hechos[nombre] = m.cerrar(s)
            o.data.materials[i] = hechos[nombre]
        for f in o.data.polygons:
            f.use_smooth = True
        if cara:
            ad = p.arm.data.bones[p.huesos['cabeza']]
            alisar_normales(o, tuple(ad.head_local + Vector((0, 0.03, 0.07))), 0.35)
    return hechos
