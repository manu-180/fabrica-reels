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


def configurar(ctx, calidad='final', vista='AgX', contraste='AgX - Medium High Contrast', exposicion=0.0, movimiento=0.5, rebotes=4, muestras=None, dibujo=False):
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
    if dibujo:
        # Color plano y sombra dura: no hay ruido que limpiar, sólo bordes que suavizar.
        c.use_denoising = c.use_adaptive_sampling = False
        c.samples = max(8, c.samples)
        c.pixel_filter_type = 'BLACKMAN_HARRIS'
        c.filter_width = 1.3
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
    # Centrado, el primer cuadro de cada plano trae mezclado el anterior.
    e.render.motion_blur_position = 'START'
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


def leer(ruta):
    import cv2
    im = cv2.imread(ruta, cv2.IMREAD_UNCHANGED)
    return im.astype(np.float32) / (65535.0 if im.dtype == np.uint16 else 255.0)


def guardar(ruta, a):
    import cv2
    cv2.imwrite(ruta, (np.clip(a, 0, 1) * 65535 + 0.5).astype(np.uint16), [cv2.IMWRITE_PNG_COMPRESSION, 1])


def llevar(a, w, h):
    import cv2
    if a.shape[1] == w and a.shape[0] == h:
        return a
    return cv2.resize(a, (w, h), interpolation=cv2.INTER_CUBIC if w > a.shape[1] else cv2.INTER_AREA)


def revelar(a, resplandor=0.22, umbral=0.72, vineta=0.22, grano=0.0, tonos=None, cuadro=0):
    """Lo que hace el lente: resplandor suave de las luces altas y caída de luz en los bordes."""
    import cv2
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
        a = a * (1 - vineta * np.clip(r2, 0, 1.4) ** 1.4)[..., None]
    if tonos:
        # Sombras para un lado y luces para el otro (BGR): es lo que hace que parezca revelado y no capturado.
        l = a.mean(axis=2, keepdims=True)
        baja, alta = (np.array(x[::-1], np.float32) for x in tonos)
        a = a + baja * (1 - l) ** 2 * np.clip(l * 6, 0, 1) + alta * l
    if grano > 0:
        r = np.random.default_rng(cuadro)
        g = cv2.GaussianBlur(r.standard_normal((h, w), np.float32), (0, 0), 0.7 * max(1.0, w / 900)) * 1.9 * max(1.0, w / 900)
        l = a.mean(axis=2)
        a = a + (g * grano * (1.15 - l))[..., None]
    return np.clip(a, 0, 1)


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


FINAL = 1080


def _formato(ctx, cual):
    """`capas` guarda por separado luz, color propio, normales y distancia; `foto`, la imagen ya revelada por Blender."""
    s = ctx.esc.render.image_settings
    if hasattr(s, 'media_type'):
        s.media_type = 'MULTI_LAYER_IMAGE' if cual == 'capas' else 'IMAGE'
    s.file_format = 'OPEN_EXR_MULTILAYER' if cual == 'capas' else 'PNG'
    s.color_mode = 'RGBA' if cual in ('capas', 'recorte') else 'RGB'
    s.color_depth = '16'
    if cual == 'capas':
        s.exr_codec = 'ZIPS'
        # Sin intercalar, Blender 5 escribe cada capa en una parte distinta del archivo y se lee sólo la imagen final.
        s.use_exr_interleave = True
        v = ctx.esc.view_layers[0]
        v.use_pass_z = v.use_pass_normal = v.use_pass_diffuse_color = v.use_pass_material_index = True
    else:
        s.compression = 10
    ctx.esc.render.film_transparent = cual != 'foto'


def leer_capas(ruta):
    import OpenEXR
    with OpenEXR.File(ruta, separate_channels=True) as f:
        ch = {n.split('.', 1)[-1]: np.array(c.pixels, np.float32) for n, c in f.channels().items()}
    toma = lambda pre, ks: np.dstack([ch[next(n for n in ch if n.startswith(pre) and n.endswith('.' + k))] for k in ks])
    q = {'alfa': np.clip(toma('Combined', 'A')[..., 0], 0, 1), 'rgb': np.maximum(toma('Combined', 'BGR'), 0)}
    q['color'] = np.maximum(toma('Diffuse Color', 'BGR'), 0)
    q['normal'] = toma('Normal', 'XYZ')
    q['z'] = np.minimum(ch[next(n for n in ch if n.startswith('Depth'))], 200.0)
    q['mat'] = ch[next(n for n in ch if n.startswith('Material Index'))]
    return q


def al_tamano(q, w, h):
    """Lleva las capas al tamaño final con el color multiplicado por el alfa: si no, el borde de la figura se ensucia de negro."""
    import cv2
    r = {}
    for x, v in q.items():
        if not isinstance(v, np.ndarray) or v.ndim < 2:
            r[x] = v
        elif x == 'mat' and v.shape[1] != w:
            r[x] = cv2.resize(v, (w, h), interpolation=cv2.INTER_NEAREST)
        else:
            r[x] = llevar(v, w, h)
    r['alfa'] = np.clip(r['alfa'], 0, 1)
    d = np.maximum(r['alfa'], 0.04)[..., None]
    for x in ('img', 'rgb', 'color'):
        if x in r:
            r[x] = np.maximum(r[x], 0) / d
    return r


def _escena_de_letras(ctx, letras):
    """Los títulos van en una escena aparte, sin nada más adentro: salen nítidos a 1080, con el color exacto de la marca
    (el revelado de cine lo corre de lugar) y en una fracción de lo que cuesta volver a pasar por toda la toma."""
    if getattr(ctx, '_titulos', None):
        return ctx._titulos
    e, o_ = bpy.data.scenes.new('titulos'), ctx.esc
    for o in letras:
        e.collection.objects.link(o)
        ctx.col.objects.unlink(o)
    e.collection.objects.link(o_.camera)
    e.camera = o_.camera
    r, c = e.render, e.cycles
    r.engine = 'CYCLES'
    c.device, c.samples, c.max_bounces, c.transparent_max_bounces = 'CPU', 12, 0, 32
    c.use_adaptive_sampling = c.use_denoising = False
    c.pixel_filter_type, c.filter_width = 'BLACKMAN_HARRIS', 1.3
    c.film_exposure = 1.0
    k = FINAL / ctx.ancho
    r.resolution_x, r.resolution_y = (int(round(x * k / 2)) * 2 for x in (o_.render.resolution_x, o_.render.resolution_y))
    r.resolution_percentage = 100
    r.fps, r.use_motion_blur, r.motion_blur_shutter = o_.render.fps, o_.render.use_motion_blur, o_.render.motion_blur_shutter
    r.motion_blur_position = o_.render.motion_blur_position
    r.film_transparent = r.use_persistent_data = True
    e.frame_start, e.frame_end = o_.frame_start, o_.frame_end
    v = e.view_settings
    v.view_transform, v.look, v.exposure = 'Standard', 'None', 0.0
    f = r.image_settings
    f.file_format, f.color_mode, f.color_depth, f.compression = 'PNG', 'RGBA', '16', 10
    ctx._titulos = e
    return e


def encimar(a, b, sombra=0.0, borde=None, dura=None, tope=None):
    """Título sobre la toma ya revelada. `borde` es tinta alrededor de la letra; `dura`, una sombra maciza hacia un lado; `tope`,
    lo más claro que puede quedar el fondo detrás de la letra: una ventana se quema y se lleva el título."""
    import cv2
    h, w = b.shape[:2]
    al = b[..., 3:4]
    if tope and al.max() > 0:
        zona = np.clip(cv2.GaussianBlur(al[..., 0], (0, 0), w * 0.05) * 2.6, 0, 1)
        luz = cv2.GaussianBlur(a.max(-1).astype(np.float32), (0, 0), w * 0.03)
        a = a * (1 - zona * (1 - np.minimum(1, tope / np.maximum(luz, 1e-3))))[..., None]
    if sombra > 0:
        a = a * (1 - sombra * cv2.GaussianBlur(al[..., 0], (0, 0), w * 0.020)[..., None])
    t = al[..., 0]
    if borde:
        r = max(1, int(round(w * borde[1])))
        t = cv2.dilate(t, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
    if dura:
        col, dx, dy = dura
        s, n = t.copy(), max(2, int(w * max(abs(dx), abs(dy)) / 2))
        for i in range(1, n + 1):
            m = np.float32([[1, 0, w * dx * i / n], [0, 1, w * dy * i / n]])
            s = np.maximum(s, cv2.warpAffine(t, m, (w, h)))
        a = a + (np.array(col[::-1], np.float32) - a) * cv2.GaussianBlur(s, (0, 0), 0.7)[..., None]
    if borde:
        a = a + (np.array(borde[0][::-1], np.float32) - a) * cv2.GaussianBlur(t, (0, 0), 0.8)[..., None]
    return a * (1 - al) + b[..., :3] * al


def cuadros(ctx, lista, dir_, m, log=print, crudos=False):
    """Renderiza la lista, le da el acabado del mundo y le encima los títulos. Un dibujo que dura dos cuadros se hace una vez."""
    import shutil
    os.makedirs(dir_, exist_ok=True)
    t0 = time.time()
    e = ctx.esc
    letras = getattr(m, 'letras_aparte', None)
    salida = getattr(m, 'salida', 'foto')
    acabado = getattr(m, 'acabado', None)
    post = dict(m.post or {})
    grano = post.pop('grano', 0.0) if letras else 0.0
    titulo = dict(m.titulo) if isinstance(getattr(m, 'titulo', None), dict) else {}
    titulos = _escena_de_letras(ctx, letras) if letras else None
    igual = ctx.cada if getattr(ctx, 'camara_a_saltos', False) else 1
    fin = lambda k: os.path.join(dir_, f'c{k:05d}.png')
    base = sorted({k - k % igual for k in lista})
    _formato(ctx, salida)
    q_ = e.render.resolution_x / ctx.ancho
    fw, fh = int(round(FINAL * q_ / 2)) * 2, int(round(FINAL * ctx.alto / ctx.ancho * q_ / 2)) * 2
    for k in base:
        a = time.time()
        e.frame_set(k)
        crudo = os.path.join(dir_, f'_c{k:05d}.' + ('exr' if salida == 'capas' else 'png'))
        e.render.filepath = crudo
        bpy.ops.render.render(write_still=True)
        t1 = time.time()
        if salida == 'capas':
            q = leer_capas(crudo)
        else:
            im = leer(crudo)
            q = {'img': im[..., :3] * im[..., 3:4], 'alfa': im[..., 3]} if im.shape[2] > 3 else {'img': im, 'alfa': np.ones(im.shape[:2], np.float32)}
        if crudos:
            np.savez_compressed(os.path.join(dir_, f'q{k:05d}.npz'), rot=np.array(ctx._poses[k][1]), **{x: v.astype(np.float16) for x, v in q.items()})
        os.remove(crudo)
        im_ = q['alfa']
        ojos = m.segunda(k, dir_) if hasattr(m, 'segunda') else None
        if ojos is not None:
            z = ojos[..., 3:4] * getattr(m, 'OJOS', 0.9)
            q['img'] = q['img'] * (1 - z) + ojos[..., :3] * z
            q['ojos'] = ojos[..., 3] * q['alfa']
        if acabado:
            q['rot'] = ctx._poses[k][1]
            q = al_tamano(q, *((im_.shape[1], im_.shape[0]) if getattr(m, 'acaba_chico', False) else (fw, fh)))
            im = acabado(q, k // igual, ctx.tiempos[k])
        else:
            im = q['img']
        if post:
            im = revelar(im, cuadro=k, **post)
        guardar(fin(k), im)
        log(f'cuadro {k} de {ctx.n}: {t1 - a:.1f} s + {time.time() - t1:.1f} s')
    if letras or grano:
        for k in base:
            a = time.time()
            im = leer(fin(k))
            if letras:
                # Al renderizar otra escena, Blender le copia el cuadro de la activa: si no se mueven las dos, sale siempre el último cartel.
                e.frame_current = titulos.frame_current = k
                capa = os.path.join(dir_, f'_l{k:05d}.png')
                titulos.render.filepath = capa
                bpy.ops.render.render(write_still=True, scene=titulos.name)
                b = leer(capa)
                os.remove(capa)
                im = np.clip(llevar(im, b.shape[1], b.shape[0]), 0, 1)
                im = m.rotular(im, b, k // igual, ctx.tiempos[k]) if hasattr(m, 'rotular') else encimar(im, b, **titulo)
            if grano:
                im = revelar(im, 0, 1, 0, grano, None, k)
            guardar(fin(k), im)
            log(f'titulo {k}: {time.time() - a:.1f} s')
    for k in lista:
        if k % igual:
            shutil.copyfile(fin(k - k % igual), fin(k))
    log(f'{len(lista)} cuadros ({len(base)} distintos) en {time.time() - t0:.0f} s')
    return [fin(k) for k in lista]
