import json, math, os, sys, time, platform
import bpy

SALIDA = sys.argv[1]
MOTORES = sys.argv[2].split(',')
os.makedirs(SALIDA, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
esc = bpy.context.scene

def material(nombre, color, metal=0.0, rug=0.4, trans=0.0, capa=0.0):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rug
    b.inputs['Transmission Weight'].default_value = trans
    b.inputs['Coat Weight'].default_value = capa
    return m

def luz(loc, rot, tam, watts, color):
    d = bpy.data.lights.new('luz', 'AREA')
    d.shape = 'RECTANGLE'; d.size = tam[0]; d.size_y = tam[1]; d.energy = watts; d.color = color
    o = bpy.data.objects.new('luz', d); o.location = loc; o.rotation_euler = rot
    esc.collection.objects.link(o)

bpy.ops.mesh.primitive_plane_add(size=60)
bpy.context.object.data.materials.append(material('piso', (0.03, 0.035, 0.05), rug=0.35))
mats = [material('m', (0.9, 0.55, 0.2), metal=1, rug=0.22), material('v', (0.9, 0.95, 1), rug=0.05, trans=1), material('p', (0.05, 0.2, 0.7), rug=0.3, capa=1), material('b', (0.85, 0.85, 0.82), rug=0.6)]
for i in range(24):
    a = i * 2.399
    r = 0.55 * math.sqrt(i)
    bpy.ops.mesh.primitive_cube_add(size=0.7, location=(r * math.cos(a), r * math.sin(a), 0.36 + 0.12 * (i % 5)))
    o = bpy.context.object
    o.rotation_euler = (0, 0, a)
    bev = o.modifiers.new('b', 'BEVEL'); bev.width = 0.07; bev.segments = 5
    o.data.materials.append(mats[i % 4])
    o.keyframe_insert('rotation_euler', frame=1)
    o.rotation_euler = (0.4, 0, a + 1)
    o.keyframe_insert('rotation_euler', frame=30)
luz((4, -3, 6), (0.6, 0.5, 0), (3, 3), 700, (1, 0.93, 0.85))
luz((-5, -1, 3), (0.2, -1.1, 0), (1, 5), 420, (0.5, 0.7, 1))
luz((0, 6, 4), (-1.0, 0, 0), (5, 1), 500, (1, 0.6, 0.4))
mundo = bpy.data.worlds.new('mundo'); esc.world = mundo
mundo.use_nodes = True
mundo.node_tree.nodes['Background'].inputs[0].default_value = (0.01, 0.012, 0.02, 1)
cam = bpy.data.cameras.new('cam'); co = bpy.data.objects.new('cam', cam); esc.collection.objects.link(co)
co.location = (0, -9.5, 4.2); co.rotation_euler = (math.radians(70), 0, 0)
cam.lens = 50; cam.dof.use_dof = True; cam.dof.focus_distance = 9; cam.dof.aperture_fstop = 1.8
esc.camera = co
esc.render.use_motion_blur = True
esc.render.use_persistent_data = True
esc.view_settings.view_transform = 'AgX'
esc.render.image_settings.file_format = 'JPEG'
esc.render.image_settings.quality = 92

def gpu_cycles():
    try:
        pref = bpy.context.preferences.addons['cycles'].preferences
        out = []
        for tipo in ('METAL', 'OPTIX', 'CUDA', 'ONEAPI', 'HIP'):
            try:
                pref.compute_device_type = tipo
            except TypeError:
                continue
            pref.get_devices()
            for d in pref.devices:
                d.use = d.type == tipo
                out.append(f'{tipo}:{d.type}:{d.name}')
            if any(d.type == tipo for d in pref.devices):
                return tipo, out
        return None, out
    except Exception as e:
        return None, [repr(e)]

res = {'plataforma': platform.platform(), 'cpu': os.cpu_count(), 'pruebas': []}
def correr(nombre, w, h, cuadros=(10, 11, 12)):
    esc.render.resolution_x = w; esc.render.resolution_y = h; esc.render.resolution_percentage = 100
    t = []
    for f in cuadros:
        esc.frame_set(f)
        esc.render.filepath = os.path.join(SALIDA, f'{nombre}-{f}.jpg')
        a = time.time(); bpy.ops.render.render(write_still=True); t.append(round(time.time() - a, 2))
    res['pruebas'].append({'nombre': nombre, 'segundos': t})
    print('BANCO', nombre, t, flush=True)

for m in MOTORES:
    try:
        if m == 'eevee':
            esc.render.engine = 'BLENDER_EEVEE'
            esc.eevee.taa_render_samples = 32
            for k, v in (('use_raytracing', True), ('use_shadows', True)):
                if hasattr(esc.eevee, k): setattr(esc.eevee, k, v)
            correr('eevee-1080-32', 1080, 1920)
            correr('eevee-720-32', 720, 1280)
        elif m == 'cpu':
            esc.render.engine = 'CYCLES'; esc.cycles.device = 'CPU'
            esc.cycles.use_denoising = True; esc.cycles.denoiser = 'OPENIMAGEDENOISE'
            esc.cycles.use_adaptive_sampling = True
            for nombre, w, h, spp, umbral, rebotes, rapido in (
                ('cpu-720-16-b4', 720, 1280, 16, 0.1, 4, False),
                ('cpu-720-16-b4-gi', 720, 1280, 16, 0.1, 4, True),
                ('cpu-1080-12-b4', 1080, 1920, 12, 0.1, 4, False),
                ('cpu-540-32-b4', 540, 960, 32, 0.05, 4, False),
            ):
                esc.cycles.samples = spp; esc.cycles.adaptive_threshold = umbral; esc.cycles.max_bounces = rebotes
                esc.cycles.use_fast_gi = rapido; esc.cycles.ao_bounces_render = 1
                correr(nombre, w, h, (10, 11))
        elif m == 'gpu':
            tipo, lista = gpu_cycles(); res['gpus'] = lista
            print('BANCO gpus', tipo, lista, flush=True)
            if tipo:
                esc.render.engine = 'CYCLES'; esc.cycles.device = 'GPU'
                esc.cycles.use_denoising = True; esc.cycles.samples = 64; esc.cycles.max_bounces = 6
                correr('gpu-1080-64', 1080, 1920)
                correr('gpu-720-64', 720, 1280)
    except Exception as e:
        res['pruebas'].append({'nombre': m, 'error': repr(e)}); print('BANCO', m, 'ERROR', repr(e), flush=True)
json.dump(res, open(os.path.join(SALIDA, 'banco.json'), 'w'), indent=1)
print(json.dumps(res))
