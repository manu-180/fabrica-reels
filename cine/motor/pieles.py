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


def contorno(ctx, o, color, grosor=0.0022, mat=None):
    """Línea de tinta: una cáscara apenas más grande que sólo se ve por atrás del cuerpo."""
    if mat is None:
        m = M.Mat(ctx, 'linea')
        lp = m.n('LightPath')
        ver = m.sube('MULTIPLY', lp.outputs['Is Camera Ray'], m.sube('SUBTRACT', 1.0, m.n('NewGeometry').outputs['Backfacing']))
        x = m.n('MixShader')
        m.une(ver, x.inputs[0])
        m.une(m.n('BsdfTransparent').outputs[0], x.inputs[1])
        m.une(m.emisor(color, 1.0), x.inputs[2])
        mat = m.cerrar(x.outputs[0])
    o.data.materials.append(mat)
    s = o.modifiers.new('contorno', 'SOLIDIFY')
    s.thickness = grosor
    s.offset = 1.0
    s.use_flip_normals = True
    s.use_rim = False
    s.material_offset = len(o.data.materials) + 5
    return mat, s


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
                hechos[nombre] = m.cerrar(r)
            o.data.materials[i] = hechos[nombre]
        for f in o.data.polygons:
            f.use_smooth = True
        if cara:
            # El contorno de la cara va aparte: pestañas y cejas con cáscara se vuelven manchones.
            g = o.vertex_groups.new(name='con_linea')
            vale = {v for f in o.data.polygons if 'Face_00_SKIN' in (o.data.materials[f.material_index].name) for v in f.vertices}
            g.add(list(vale), 1.0, 'REPLACE')
        tinta, s = contorno(ctx, o, linea, grosor * (0.8 if cara else 1.0), tinta)
        if cara:
            s.vertex_group = 'con_linea'
    return hechos
