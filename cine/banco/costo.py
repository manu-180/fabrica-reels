import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import bpy
import render
from motor import render as R
from PIL import Image

D = sys.argv[1]
os.makedirs(D, exist_ok=True)
ctx, m = render.armar('cine/banco/escenas/todas0.json', [8.5])
e = ctx.esc
c = e.cycles
R.configurar(ctx, 'final', **m.vista)


def uno(n, **k):
    c.samples = k.get('s', 8)
    c.use_light_tree = k.get('arbol', True)
    c.use_fast_gi = k.get('gi', False)
    if k.get('gi'):
        c.fast_gi_method = 'REPLACE'
        c.ao_bounces_render = 2
        e.world.light_settings.distance = 4.0
    c.use_denoising = k.get('den', True)
    e.render.use_motion_blur = k.get('mov', True)
    e.render.resolution_x, e.render.resolution_y = k.get('r', (540, 960))
    ts = []
    for f in range(204, 204 + k.get('n', 3)):
        e.frame_set(f)
        e.render.filepath = f'{D}/{n}-{f}.png'
        t = time.time()
        bpy.ops.render.render(write_still=True)
        ts.append(round(time.time() - t, 2))
    print('COSTO', n, ts, flush=True)


uno('calienta', s=1, n=1)
for n, k in (('540s1', dict(s=1)), ('540s1sinden', dict(s=1, den=False)), ('540s8', dict()), ('540s8sinmov', dict(mov=False)), ('540s8sinarbol', dict(arbol=False)), ('540s8gi', dict(gi=True)),
             ('540s8gisinarbolsinmov', dict(gi=True, arbol=False, mov=False)), ('720s8', dict(r=(720, 1280))), ('720s8gisinarbolsinmov', dict(gi=True, arbol=False, mov=False, r=(720, 1280))), ('540s5', dict(s=5)), ('720s5', dict(s=5, r=(720, 1280)))):
    uno(n, **k)
fs = [f for f in ('540s8-204', '540s8sinarbol-204', '540s8gisinarbolsinmov-204', '540s5-204')]
im = [Image.open(f'{D}/{f}.png').convert('RGB') for f in fs]
h = Image.new('RGB', (540 * len(im), 960))
for j, i in enumerate(im):
    h.paste(i, (540 * j, 0))
h.save(D + '/costo.jpg', quality=93)
