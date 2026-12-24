import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

"""Pasa personajes y movimientos de uso libre a archivos chicos que el motor abre en un segundo.

    python compactar.py realista <carpeta del FBX y las TGA> <salida>
    python compactar.py anime <archivo.vrm> <salida>
    python compactar.py movs <carpeta de FBX> <carpeta de salida>

Personas realistas y movimientos: Microsoft Rocketbox (MIT). Anime: modelos de muestra de VRoid (CC0)."""

HUESOS = {
    'cadera': 'Bip01 Pelvis', 'col0': 'Bip01 Spine', 'col1': 'Bip01 Spine1', 'col2': 'Bip01 Spine2', 'cuello': 'Bip01 Neck', 'cabeza': 'Bip01 Head',
    **{f'{n}_{s}': f'Bip01 {S} {b}' for s, S in (('i', 'L'), ('d', 'R')) for n, b in (('clav', 'Clavicle'), ('brazo', 'UpperArm'), ('ante', 'Forearm'), ('mano', 'Hand'), ('muslo', 'Thigh'), ('pant', 'Calf'), ('pie', 'Foot'), ('punta', 'Toe0'))},
    **{f'd{f}{k}_{s}': f'Bip01 {S} Finger{f}{k if k else ""}' for s, S in (('i', 'L'), ('d', 'R')) for f in range(5) for k in range(3)},
}
VRM = {
    'cadera': 'hips', 'col0': 'spine', 'col1': 'chest', 'col2': 'upperChest', 'cuello': 'neck', 'cabeza': 'head',
    **{f'{n}_{s}': S + b for s, S in (('i', 'left'), ('d', 'right')) for n, b in (('clav', 'Shoulder'), ('brazo', 'UpperArm'), ('ante', 'LowerArm'), ('mano', 'Hand'), ('muslo', 'UpperLeg'), ('pant', 'LowerLeg'), ('pie', 'Foot'), ('punta', 'Toes'))},
    **{f'd{f}{k}_{s}': S + d + p for s, S in (('i', 'left'), ('d', 'right')) for f, d in enumerate(('Thumb', 'Index', 'Middle', 'Ring', 'Little')) for k, p in enumerate(('Proximal', 'Intermediate', 'Distal'))},
}
CLAVES = ['AK_09_EyeBlinkLeft', 'AK_10_EyeBlinkRight', 'AK_03_BrowInnerUp', 'AK_01_BrowDownLeft', 'AK_02_BrowDownRight', 'AK_04_BrowOuterUpLeft', 'AK_05_BrowOuterUpRight', 'AK_19_EyeSquintLeft', 'AK_20_EyeSquintRight', 'AK_21_EyeWideLeft', 'AK_22_EyeWideRight',
          'AK_44_MouthSmileLeft', 'AK_45_MouthSmileRight', 'AK_30_MouthFrownLeft', 'AK_31_MouthFrownRight', 'AK_25_JawOpen', 'AK_07_CheekSquintLeft', 'AK_08_CheekSquintRight', 'AK_36_MouthPressLeft', 'AK_37_MouthPressRight',
          'AK_11_EyeLookDownLeft', 'AK_12_EyeLookDownRight', 'AK_13_EyeLookInLeft', 'AK_14_EyeLookInRight', 'AK_15_EyeLookOutLeft', 'AK_16_EyeLookOutRight', 'AK_17_EyeLookUpLeft', 'AK_18_EyeLookUpRight',
          'AA_VI_01_PP', 'AA_VI_02_FF', 'AA_VI_07_SS', 'AA_VI_10_aa', 'AA_VI_11_E', 'AA_VI_12_I', 'AA_VI_13_O', 'AA_VI_14_U']


def limpiar():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def aplanar(objs, giro=0.0):
    """Deja todo con escala 1, sin rotación y mirando a -Y."""
    raices = [o for o in objs if o.parent is None]
    for r in raices:
        r.matrix_world = Matrix.Rotation(giro, 4, 'Z') @ r.matrix_world
    bpy.context.view_layer.update()
    mundos = {o: o.matrix_world.copy() for o in objs}
    for o in objs:
        if o.type in ('MESH', 'ARMATURE'):
            o.parent = None
    for o in objs:
        if o.type in ('MESH', 'ARMATURE'):
            o.matrix_world = Matrix()
            o.matrix_basis = Matrix()
            if o.type == 'MESH' and o.data.shape_keys:
                for k in o.data.shape_keys.key_blocks:
                    n = len(k.data)
                    co = np.empty(n * 3, np.float32)
                    k.data.foreach_get('co', co)
                    m = np.array(mundos[o])
                    v = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
                    k.data.foreach_set('co', v.astype(np.float32).ravel())
                base = o.data.shape_keys.key_blocks[0]
                co = np.empty(len(o.data.vertices) * 3, np.float32)
                base.data.foreach_get('co', co)
                o.data.vertices.foreach_set('co', co)
                o.data.update()
            else:
                o.data.transform(mundos[o])


def guardar(objs, salida):
    d = {o.data for o in objs} | set(objs)
    salida = os.path.abspath(salida)
    bpy.data.libraries.write(salida, d, compress=True, fake_user=True)
    print(os.path.basename(salida), round(os.path.getsize(salida) / 1e6, 2), 'MB')


def realista(carpeta, salida):
    from PIL import Image
    limpiar()
    n = os.path.basename(os.path.normpath(carpeta))
    bpy.ops.wm.fbx_import(filepath=os.path.join(carpeta, n + '_facial.fbx'))
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    mallas = [o for o in bpy.data.objects if o.type == 'MESH']
    arm.animation_data_clear()
    for b in arm.pose.bones:
        b.matrix_basis = Matrix()
    bpy.context.view_layer.update()
    aplanar([arm] + mallas)
    os.makedirs(salida, exist_ok=True)
    for f in os.listdir(carpeta):
        if not f.endswith('.tga') or 'wrinkle' in f:
            continue
        im = Image.open(os.path.join(carpeta, f))
        base = f[:-4].split('_', 1)[1]
        if 'opacity' in f:
            im.convert('RGBA').save(os.path.join(salida, base + '.webp'), quality=93, alpha_quality=95, exact=True)
            continue
        if 'specular' in f:
            im = im.resize((1024, 1024), Image.LANCZOS)
        im.convert('RGB').save(os.path.join(salida, base + '.jpg'), quality=92)
    for o in mallas:
        ks = o.data.shape_keys
        for k in list(ks.key_blocks)[1:]:
            if k.name not in CLAVES:
                o.shape_key_remove(k)
        for m in o.data.materials:
            m.name = m.name.split('_', 1)[1]
        o.name = 'cuerpo'
        for md in o.modifiers:
            md.object = arm
    arm.name = 'esqueleto'
    guardar([arm] + mallas, os.path.join(salida, 'persona.blend'))
    alto = max(v.co.z for o in mallas for v in o.data.vertices)
    json.dump({'huesos': {k: v for k, v in HUESOS.items() if v in arm.data.bones}, 'alto': alto, 'mats': [m.name for o in mallas for m in o.data.materials], 'origen': 'Microsoft Rocketbox (MIT) ' + n}, open(os.path.join(salida, 'persona.json'), 'w'))
    print(n, 'alto', round(alto, 3), [len(o.data.vertices) for o in mallas])


def anime(vrm, salida):
    import io
    import struct

    from PIL import Image
    limpiar()
    b = open(vrm, 'rb').read()
    n = struct.unpack('<I', b[12:16])[0]
    j = json.loads(b[20:20 + n])
    meta = j['extensions']['VRM']['meta']
    assert meta['licenseName'] == 'CC0' and meta['commercialUssageName'] == 'Allow', meta
    bin_ = b[20 + n + 8:]
    bpy.ops.import_scene.gltf(filepath=vrm)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    mallas = [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers)]
    arm.animation_data_clear()
    aplanar([arm] + mallas, math.pi)
    os.makedirs(salida, exist_ok=True)
    mats = {}
    vm = {m['name']: m for m in j['extensions']['VRM']['materialProperties']}
    usadas = set()
    for m in j['materials']:
        p = vm[m['name']]
        t = p['textureProperties'].get('_MainTex')
        img = j['textures'][t]['source'] if t is not None else None
        mats[m['name']] = {'img': img, 'color': p['vectorProperties']['_Color'], 'sombra': p['vectorProperties']['_ShadeColor'], 'modo': p['floatProperties'].get('_BlendMode', 0), 'linea': p['floatProperties'].get('_OutlineWidthMode', 0), 'cara2': p['floatProperties'].get('_CullMode', 2) == 0}
        usadas.add(img)
    for i in usadas - {None}:
        im = j['images'][i]
        v = j['bufferViews'][im['bufferView']]
        a = v.get('byteOffset', 0)
        Image.open(io.BytesIO(bin_[a:a + v['byteLength']])).save(os.path.join(salida, f'img{i}.webp'), quality=93, alpha_quality=95, exact=True)
    huesos = {h['bone']: j['nodes'][h['node']]['name'] for h in j['extensions']['VRM']['humanoid']['humanBones']}
    grupos = {g['name']: [[b['index'], b['weight'] / 100] for b in g['binds']] for g in j['extensions']['VRM']['blendShapeMaster']['blendShapeGroups']}
    pelo = [j['nodes'][k]['name'] for g in j['extensions']['VRM'].get('secondaryAnimation', {}).get('boneGroups', []) for k in g['bones']]
    for o in mallas:
        for md in o.modifiers:
            if md.type == 'ARMATURE':
                md.object = arm
    for im in list(bpy.data.images):
        bpy.data.images.remove(im)
    for b in arm.pose.bones:
        b.custom_shape = None
    arm.name = 'esqueleto'
    guardar([arm] + mallas, os.path.join(salida, 'persona.blend'))
    alto = max(v.co.z for o in mallas for v in o.data.vertices)
    json.dump({'huesos': {k: huesos[v] for k, v in VRM.items() if v in huesos}, 'ojos': [huesos.get('leftEye'), huesos.get('rightEye')], 'alto': alto, 'mats': mats, 'gestos': grupos, 'colgantes': pelo, 'mallas': [o.name for o in mallas],
               'origen': f"{meta['title']} (VRoid, CC0)"}, open(os.path.join(salida, 'persona.json'), 'w'))
    print(os.path.basename(vrm), 'alto', round(alto, 3), len(pelo), 'colgantes', [m.name for o in mallas for m in o.data.materials][:4])


def mov(fbx, salida):
    limpiar()
    bpy.ops.wm.fbx_import(filepath=fbx)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    e = bpy.context.scene
    a, b = (int(round(x)) for x in bpy.data.actions[0].frame_range)
    for ac in bpy.data.actions[1:]:
        a, b = min(a, int(round(ac.frame_range[0]))), max(b, int(round(ac.frame_range[1])))
    nombres = [k for k, v in HUESOS.items() if v in arm.data.bones]
    mw = arm.matrix_world.copy()
    rw = mw.to_quaternion()
    base = {k: (rw @ arm.data.bones[HUESOS[k]].matrix_local.to_quaternion()) for k in nombres}
    dirs = {k: (mw.to_3x3() @ (arm.data.bones[HUESOS[k]].tail_local - arm.data.bones[HUESOS[k]].head_local)).normalized() for k in nombres}
    # La dirección útil de un hueso es hacia su hijo: en Biped la cola no siempre apunta ahí.
    hijo = {'cadera': 'col0', 'col0': 'col1', 'col1': 'col2', 'col2': 'cuello', 'cuello': 'cabeza'}
    for s in 'id':
        hijo.update({f'clav_{s}': f'brazo_{s}', f'brazo_{s}': f'ante_{s}', f'ante_{s}': f'mano_{s}', f'mano_{s}': f'd20_{s}', f'muslo_{s}': f'pant_{s}', f'pant_{s}': f'pie_{s}', f'pie_{s}': f'punta_{s}'})
        for f in range(5):
            hijo.update({f'd{f}0_{s}': f'd{f}1_{s}', f'd{f}1_{s}': f'd{f}2_{s}'})
    cab = {k: mw @ arm.data.bones[HUESOS[k]].head_local for k in nombres}
    for k in nombres:
        if k in hijo and hijo[k] in cab and (cab[hijo[k]] - cab[k]).length > 1e-4:
            dirs[k] = (cab[hijo[k]] - cab[k]).normalized()
    alto_cad = cab['cadera'].z
    q = np.zeros((b - a + 1, len(nombres), 4), np.float32)
    p = np.zeros((b - a + 1, 3), np.float32)
    for i, f in enumerate(range(a, b + 1)):
        e.frame_set(f)
        for h, k in enumerate(nombres):
            m = (arm.matrix_world @ arm.pose.bones[HUESOS[k]].matrix)
            d = m.to_quaternion() @ base[k].inverted()
            q[i, h] = (d.w, d.x, d.y, d.z)
        c = arm.matrix_world @ arm.pose.bones[HUESOS['cadera']].head
        p[i] = np.array(c) / alto_cad
    np.savez_compressed(salida, q=q.astype(np.float16), p=p.astype(np.float32), fps=e.render.fps, nombres=np.array(nombres), dirs=np.array([tuple(dirs[k]) for k in nombres], np.float32))
    print(os.path.basename(salida), q.shape, 'fps', e.render.fps, round(os.path.getsize(salida) / 1e3), 'KB', 'cadera', np.round(p[0], 3), np.round(p[-1], 3))


def movs(carpeta, salida):
    for f in sorted(os.listdir(carpeta)):
        d = os.path.join(salida, f.replace(' ', '_')[:-4] + '.npz')
        if f.endswith('.fbx') and not os.path.exists(d):
            mov(os.path.join(carpeta, f), d)


if __name__ == '__main__':
    modo, *a = sys.argv[1:]
    {'realista': realista, 'anime': anime, 'mov': mov, 'movs': movs}[modo](*a)
