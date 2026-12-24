import math
import os
import sys

import bpy
import cv2
import numpy as np

"""De un ambiente HDR libre (Poly Haven, CC0) a los dos archivos que usa el motor: la luz (chica, 360) y el fondo
(una toma con el desenfoque del lente ya hecho, así el render no gasta muestras en él).

    python fondo.py <hdr 4k> <hdr 1k> <salida sin extensión> <columna 0-1 que queda al frente> [desenfoque px] [ancho en grados]"""


def guardar(im, ruta, calidad=60):
    h, w = im.shape[:2]
    b = bpy.data.images.new('x', w, h, alpha=False, float_buffer=True)
    b.colorspace_settings.name = 'Linear Rec.709'
    a = np.ones((h, w, 4), np.float32)
    a[..., :3] = im[::-1, :, ::-1]
    b.pixels.foreach_set(a.ravel())
    s = bpy.context.scene.render.image_settings
    s.file_format = 'OPEN_EXR'
    s.color_mode = 'RGB'
    s.color_depth = '16'
    s.exr_codec = 'DWAA'
    s.quality = calidad
    bpy.context.scene.view_settings.view_transform = 'Raw'
    b.save_render(ruta, scene=bpy.context.scene)
    print(ruta, round(os.path.getsize(ruta) / 1e3), 'KB', im.shape)


def fondo(hdr, col, blur, fov, ancho=1100):
    im = cv2.imread(hdr, cv2.IMREAD_UNCHANGED).astype(np.float32)
    H, W = im.shape[:2]
    alto = int(ancho * 1.45)
    t = math.tan(math.radians(fov / 2))
    x = (np.arange(ancho) + 0.5) / ancho * 2 - 1
    y = (np.arange(alto) + 0.5) / alto * 2 - 1
    X, Y = np.meshgrid(x * t, -y * t * alto / ancho)
    fi = (0.5 - col) * 2 * math.pi
    r = fi - math.pi / 2
    dx, dy, dz = X * math.cos(r) - 1.0 * math.sin(r), X * math.sin(r) + 1.0 * math.cos(r), Y
    u = (0.5 - np.arctan2(dy, dx) / (2 * math.pi)) % 1.0
    v = np.arccos(dz / np.sqrt(dx * dx + dy * dy + dz * dz)) / math.pi
    im = np.concatenate([im, im[:, :8]], 1)
    p = cv2.remap(im, (u * W - 0.5).astype(np.float32), (v * H - 0.5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    if blur > 0:
        k = int(blur) * 2 + 1
        yy, xx = np.mgrid[-blur:blur + 1, -blur:blur + 1]
        d = np.sqrt(xx * xx + yy * yy)
        disco = np.clip(blur + 0.5 - d, 0, 1) * (0.82 + 0.18 * (d / blur) ** 3)
        disco = (disco / disco.sum()).astype(np.float32)
        p = cv2.filter2D(np.minimum(p, 28.0), -1, disco, borderType=cv2.BORDER_REPLICATE)
    return p, math.degrees(r)


if __name__ == '__main__':
    hdr4, hdr1, sal, col = sys.argv[1:5]
    blur = int(sys.argv[5]) if len(sys.argv) > 5 else 14
    fov = float(sys.argv[6]) if len(sys.argv) > 6 else 62.0
    p, giro = fondo(hdr4, float(col), blur, fov)
    os.makedirs(os.path.dirname(os.path.abspath(sal)), exist_ok=True)
    guardar(p, os.path.abspath(sal + '_fondo.exr'))
    l = cv2.resize(cv2.imread(hdr1, cv2.IMREAD_UNCHANGED).astype(np.float32), (512, 256), interpolation=cv2.INTER_AREA)
    guardar(l, os.path.abspath(sal + '_luz.exr'))
    import json
    json.dump({'giro': giro, 'fov': fov, 'media': [float(x) for x in l.mean((0, 1))[::-1]], 'origen': 'Poly Haven (CC0) ' + os.path.basename(hdr4)}, open(sal + '.json', 'w'))
    q = np.clip(p / max(1e-6, np.percentile(p, 88)) * 0.8, 0, 1) ** (1 / 2.2)
    cv2.imwrite(sal + '_ver.jpg', cv2.resize((q * 255).astype(np.uint8), None, fx=0.4, fy=0.4))
