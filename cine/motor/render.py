import math
import os
import time

import bpy
import numpy as np
from PIL import Image, ImageFilter

CALIDADES = {
    'borrador': dict(escala=0.34, muestras=6),
    'boceto': dict(escala=0.5, muestras=10),
    'final': dict(escala=1.0, muestras=20),
}


def configurar(ctx, calidad='final', vista='AgX', contraste='AgX - Medium High Contrast', exposicion=0.0, movimiento=0.5, rebotes=4, muestras=None):
    e, c = ctx.esc, ctx.esc.cycles
    q = CALIDADES[calidad]
    e.render.engine = 'CYCLES'
    c.device = 'CPU'
    c.samples = max(4, int((muestras or CALIDADES['final']['muestras']) * q['muestras'] / CALIDADES['final']['muestras']))
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.06
    c.adaptive_min_samples = 0
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    # El prefiltro exacto cuesta 15 s por cuadro a 720p en 4 núcleos (medido 2026-12-23): más que trazar los rayos.
    c.denoising_prefilter = 'FAST'
    c.denoising_quality = 'BALANCED'
    c.max_bounces = rebotes
    c.diffuse_bounces = min(3, rebotes)
    c.glossy_bounces = min(3, rebotes)
    c.transmission_bounces = 4
    c.transparent_max_bounces = 12
    c.volume_bounces = 0
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect = 6.0
    c.sample_clamp_direct = 0.0
    c.blur_glossy = 0.6
    c.seed = 7
    e.render.use_persistent_data = True
    e.render.threads_mode = 'AUTO'
    e.render.resolution_x = int(round(ctx.ancho * q['escala'] / 2)) * 2
    e.render.resolution_y = int(round(ctx.alto * q['escala'] / 2)) * 2
    e.render.resolution_percentage = 100
    e.render.fps = int(ctx.fps)
    e.render.use_motion_blur = movimiento > 0
    e.render.motion_blur_shutter = movimiento or 0.5
    e.render.film_transparent = False
    c.film_exposure = 1.0
    v = e.view_settings
    v.view_transform = vista
    try:
        v.look = contraste
    except TypeError:
        v.look = 'None'
    v.exposure = exposicion
    s = e.render.image_settings
    s.file_format = 'PNG'
    s.color_mode = 'RGB'
    s.color_depth = '16'
    s.compression = 10
    e.frame_start, e.frame_end = 0, ctx.n - 1


def revelar(ruta, salida, resplandor=0.22, umbral=0.72, vineta=0.22, calidez=0.0):
    """Lo que hace el lente: resplandor suave de las luces altas y caída de luz en los bordes."""
    import cv2
    im = cv2.imread(ruta, cv2.IMREAD_UNCHANGED)
    a = im.astype(np.float32) / (65535.0 if im.dtype == np.uint16 else 255.0)
    h, w = a.shape[:2]
    if resplandor > 0:
        altas = np.clip((a.max(axis=2, keepdims=True) - umbral) / (1 - umbral), 0, 1) * a
        chica = cv2.resize(altas, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
        g = cv2.GaussianBlur(chica, (0, 0), w / 4 * 0.012) * 0.5 + cv2.GaussianBlur(chica, (0, 0), w / 4 * 0.045) * 0.35 + cv2.GaussianBlur(chica, (0, 0), w / 4 * 0.13) * 0.3
        g = cv2.resize(g, (w, h), interpolation=cv2.INTER_LINEAR) * resplandor * 2
        a = 1 - (1 - a) * (1 - np.clip(g, 0, 1))
    if vineta > 0:
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        r2 = ((x / w - 0.5) / 0.72) ** 2 + ((y / h - 0.5) / 0.72) ** 2
        a *= (1 - vineta * np.clip(r2, 0, 1.4) ** 1.4)[..., None]
    a = np.clip(a, 0, 1)
    cv2.imwrite(salida, (a * 65535 + 0.5).astype(np.uint16), [cv2.IMWRITE_PNG_COMPRESSION, 1])


def hoja(rutas, salida, columnas=5, ancho=360):
    """Tira de contactos para mirar una toma entera de un vistazo."""
    import cv2
    ims = [cv2.imread(r) for r in rutas]
    alto = int(round(ims[0].shape[0] * ancho / ims[0].shape[1]))
    ims = [cv2.resize(i, (ancho, alto), interpolation=cv2.INTER_AREA) for i in ims]
    c = min(columnas, len(ims))
    while len(ims) % c:
        ims.append(np.zeros_like(ims[0]))
    filas = [np.hstack(ims[i:i + c]) for i in range(0, len(ims), c)]
    cv2.imwrite(salida, np.vstack(filas), [cv2.IMWRITE_JPEG_QUALITY, 88])


def cuadros(ctx, lista, dir_, post=None, log=print):
    os.makedirs(dir_, exist_ok=True)
    t0 = time.time()
    hechos = []
    for k in lista:
        a = time.time()
        ctx.esc.frame_set(k)
        crudo = os.path.join(dir_, f'_c{k:05d}.png')
        fin = os.path.join(dir_, f'c{k:05d}.png')
        ctx.esc.render.filepath = crudo
        bpy.ops.render.render(write_still=True)
        if post is not None:
            revelar(crudo, fin, **post)
            os.remove(crudo)
        else:
            os.replace(crudo, fin)
        hechos.append(fin)
        log(f'cuadro {k} de {ctx.n}: {time.time() - a:.1f} s')
    log(f'{len(lista)} cuadros en {time.time() - t0:.0f} s')
    return hechos
