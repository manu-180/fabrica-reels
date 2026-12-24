import json
import math
import os
import sys

import cv2
import numpy as np

"""De una foto 360 libre (Poly Haven, CC0) a un fondo dibujado de anime: pincel de Kuwahara, sombras azules y luz caliente.

    python pintar.py <jpg 360> <salida sin extensión> <columna 0-1 al frente> [grados de ancho] [pincel px] [altura -1..1]"""


def kuwahara(im, r=6, q=8.0, sectores=8):
    """Kuwahara de sectores suaves: cada punto toma el color del sector más parejo a su alrededor. Deja manchas de pincel."""
    a = im.astype(np.float32)
    y, x = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
    d2 = x * x + y * y
    ang = np.arctan2(y, x)
    gauss = np.exp(-d2 / (2 * (r / 2.2) ** 2)) * (d2 <= r * r + 0.5)
    num, den = np.zeros_like(a), np.zeros(a.shape[:2] + (1,), np.float32)
    a2 = a * a
    for s in range(sectores):
        c = s * 2 * math.pi / sectores
        dif = np.abs((ang - c + math.pi) % (2 * math.pi) - math.pi)
        k = gauss * np.clip(1.35 - dif / (math.pi / sectores * 1.6), 0, 1)
        k[r, r] = gauss[r, r]
        k = (k / k.sum()).astype(np.float32)
        m = cv2.filter2D(a, -1, k, borderType=cv2.BORDER_REFLECT)
        v = np.maximum(cv2.filter2D(a2, -1, k, borderType=cv2.BORDER_REFLECT) - m * m, 0).sum(axis=2, keepdims=True)
        w = 1.0 / (1.0 + (np.sqrt(v) * 255) ** (q / 2))
        num += m * w
        den += w
    return num / den


def tomar(im, col, fov, ancho, alto, altura):
    H, W = im.shape[:2]
    t = math.tan(math.radians(fov / 2))
    x = (np.arange(ancho) + 0.5) / ancho * 2 - 1
    y = (np.arange(alto) + 0.5) / alto * 2 - 1
    X, Y = np.meshgrid(x * t, -y * t * alto / ancho + altura)
    r = (0.5 - col) * 2 * math.pi - math.pi / 2
    dx, dy, dz = X * math.cos(r) - math.sin(r), X * math.sin(r) + math.cos(r), Y
    u = (0.5 - np.arctan2(dy, dx) / (2 * math.pi)) % 1.0
    v = np.arccos(dz / np.sqrt(dx * dx + dy * dy + dz * dz)) / math.pi
    im = np.concatenate([im, im[:, :8]], 1)
    return cv2.remap(im, (u * W - 0.5).astype(np.float32), (v * H - 0.5).astype(np.float32), cv2.INTER_AREA if False else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def anime(p, pincel=6, sat=1.45, luz=1.10):
    a = p.astype(np.float32) / 255
    a = cv2.bilateralFilter(a, 7, 0.10, 5)
    a = kuwahara(a, pincel)
    a = kuwahara(a, max(3, pincel - 2), 10)
    h = cv2.cvtColor(np.clip(a, 0, 1), cv2.COLOR_BGR2LAB)
    L = h[..., 0] / 100
    h[..., 1:] *= sat
    h[..., 0] = np.clip((L ** 0.88) * luz, 0, 1) * 100
    # Sombras hacia el azul violeta, luces hacia el durazno: el código de color del cine de animación japonés.
    s = np.clip(1 - L * 1.7, 0, 1)
    k = np.clip(L * 1.6 - 0.6, 0, 1)
    h[..., 2] += -15 * s + 7 * k
    h[..., 1] += 5 * s + 2 * k
    a = np.clip(cv2.cvtColor(h, cv2.COLOR_LAB2BGR), 0, 1)
    b = cv2.GaussianBlur(np.clip(a - 0.72, 0, 1) * 2.2, (0, 0), p.shape[1] * 0.02)
    return np.clip(1 - (1 - a) * (1 - b * 0.5), 0, 1)


if __name__ == '__main__':
    src, sal, col = sys.argv[1], sys.argv[2], float(sys.argv[3])
    fov = float(sys.argv[4]) if len(sys.argv) > 4 else 60.0
    pin = int(sys.argv[5]) if len(sys.argv) > 5 else 6
    alt = float(sys.argv[6]) if len(sys.argv) > 6 else 0.12
    im = cv2.imread(src)
    w, h = 1080, 1560
    p = anime(tomar(im, col, fov, w, h, alt), pin)
    cv2.imwrite(sal + '_fondo.jpg', (p * 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 90])
    json.dump({'giro': 0, 'fov': fov, 'origen': 'Poly Haven (CC0) ' + os.path.basename(src)}, open(sal + '.json', 'w'))
    print(sal, im.shape, os.path.getsize(sal + '_fondo.jpg') // 1000, 'KB')
