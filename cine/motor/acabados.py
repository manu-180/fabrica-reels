import math
import re

import cv2
import numpy as np

"""Revelados de autor: convierten la toma en óleo, historieta, grafito, papel recortado o cartucho de consola.

Trabajan en BGR de 0 a 1 y al tamaño final. `k` es el número de dibujo: todo el azar sale de ahí, así un cuadro que se
renderiza dos veces da exactamente lo mismo aunque lo hagan dos máquinas distintas."""

LUMA = np.array([0.0722, 0.7152, 0.2126], np.float32)


# ---- cuentas ----
def lum(a):
    return a[..., :3] @ LUMA


def paso(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def srgb(x):
    x = np.maximum(x, 0)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055).astype(np.float32)


def bgr(c):
    """Un color del motor (lineal, RGB) como se ve en pantalla y en el orden de OpenCV."""
    return srgb(np.array(c[:3], np.float32))[::-1].copy()


def azar(k, *extra):
    return np.random.default_rng([int(k) & 0xffff, *[abs(int(e)) for e in extra]])


def borroso(a, s):
    return cv2.GaussianBlur(a, (0, 0), s) if s > 0.05 else a


def nube(h, w, escala, k=0, octavas=3):
    """Ruido suave de 0 a 1 con manchas de unos `escala` píxeles."""
    r, p, tot = np.zeros((h, w), np.float32), 1.0, 0.0
    for o in range(octavas):
        e = max(2.0, escala / 2 ** o)
        g = azar(k, 71, o).random((int(h / e) + 4, int(w / e) + 4), np.float32)
        r += p * cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)
        tot += p
        p *= 0.5
    r /= tot
    a, b = np.percentile(r[::7, ::7], (2, 98))
    return np.clip((r - a) / (b - a), 0, 1)


def mezcla(a, b, m):
    return a + (b - a) * (m[..., None] if m.ndim == 2 else m)


def multiplicar(a, col, m):
    return a * (1 - m[..., None] * (1 - np.asarray(col, np.float32)))


# ---- pinceles ----
_KW = {}


def _sectores(r, n=8):
    if (r, n) not in _KW:
        y, x = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
        d2 = x * x + y * y
        ang = np.arctan2(y, x)
        g = np.exp(-d2 / (2 * (r / 2.1) ** 2)) * (d2 <= r * r + 0.5)
        ks = []
        for s in range(n):
            dif = np.abs((ang - s * 2 * math.pi / n + math.pi) % (2 * math.pi) - math.pi)
            q = g * np.clip(1.35 - dif / (math.pi / n * 1.6), 0, 1)
            q[r, r] = g[r, r]
            ks.append((q / q.sum()).astype(np.float32))
        _KW[(r, n)] = ks
    return _KW[(r, n)]


def kuwahara(a, r=6, q=8.0):
    """Cada punto toma el color del sector más parejo a su alrededor: aplana texturas y deja los bordes filosos."""
    a = a.astype(np.float32)
    a2 = a * a
    num, den = np.zeros_like(a), np.zeros(a.shape[:2] + (1,), np.float32)
    for ke in _sectores(int(r)):
        m = cv2.filter2D(a, -1, ke, borderType=cv2.BORDER_REFLECT)
        v = np.maximum(cv2.filter2D(a2, -1, ke, borderType=cv2.BORDER_REFLECT) - m * m, 0)
        v = v.sum(axis=2, keepdims=True) if v.ndim == 3 else v[..., None]
        p = 1.0 / (1.0 + (np.sqrt(v) * 255) ** (q / 2))
        num += m * p if a.ndim == 3 else (m[..., None] * p)[..., 0]
        den += p
    return num / (den if a.ndim == 3 else den[..., 0])


def flujo(l, s):
    """Hacia dónde corre la forma en cada punto (la tangente de los bordes) y qué tan marcada está."""
    gx, gy = cv2.Scharr(l, cv2.CV_32F, 1, 0), cv2.Scharr(l, cv2.CV_32F, 0, 1)
    e, f, g = (borroso(x, s) for x in (gx * gx, gx * gy, gy * gy))
    ang = 0.5 * np.arctan2(2 * f, e - g) + math.pi / 2
    return np.cos(ang).astype(np.float32), np.sin(ang).astype(np.float32), np.sqrt((e - g) ** 2 + 4 * f * f) / (e + g + 1e-6)


def peinar(tex, tx, ty, largo, pasos=8):
    """Arrastra una textura a lo largo del flujo: de ruido a cerdas de pincel, o de puntitos a trazo."""
    h, w = tex.shape[:2]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    acc, d = tex.copy(), largo / pasos
    for s in (1.0, -1.0):
        px, py, dx, dy = x, y, tx * s, ty * s
        for _ in range(pasos):
            px, py = px + dx * d, py + dy * d
            acc = acc + cv2.remap(tex, px, py, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            nx, ny = cv2.remap(tx, px, py, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT), cv2.remap(ty, px, py, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            sg = np.where(nx * dx + ny * dy < 0, -1.0, 1.0).astype(np.float32)
            dx, dy = nx * sg, ny * sg
    return acc / (2 * pasos + 1)


def trazo(l, s=1.0, p=16.0, eps=0.60, fi=9.0):
    """Líneas de tinta por diferencia de desenfoques. 1 es papel, 0 es tinta."""
    d = (1 + p) * borroso(l, s) - p * borroso(l, s * 1.6)
    return np.where(d >= eps, 1.0, np.clip(1 + np.tanh(fi * (d - eps)), 0, 1)).astype(np.float32)


# ---- tramas ----
def puntos(h, w, lado, ang=0.7):
    """Trama de imprenta: `densidad > puntos` dibuja puntos cuya superficie es esa densidad."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    c, s = math.cos(ang), math.sin(ang)
    u, v = (x * c + y * s) / lado, (-x * s + y * c) / lado
    d = np.sqrt((u - np.round(u)) ** 2 + (v - np.round(v)) ** 2)
    return np.where(d < 0.5, math.pi * d * d, 0.7854 + (d - 0.5) / 0.2072 * 0.2146).astype(np.float32)


def tramado(dens, mapa, lado):
    # La pendiente del borde sale del tamaño del punto: con una fija los puntos chicos quedan serruchados.
    return np.clip((dens - mapa) * lado * 0.62 + 0.5, 0, 1) * (dens > 0.012)


def rayado(h, w, ang, lado, k=0, irregular=0.6):
    """Rayitas de lápiz a mano, de 0 a 1 y parejas en histograma, para comparar contra un tono."""
    r = int(math.hypot(h, w)) + 8
    g = azar(k, 5, int(ang * 100)).random((int(r / lado * 1.6), int(r / (lado * 16))), np.float32)
    g = cv2.resize(g, (r, r), interpolation=cv2.INTER_CUBIC)
    y = (np.arange(r, dtype=np.float32) / lado)[:, None]
    onda = 0.5 + 0.5 * np.sin(2 * math.pi * (y + 0.35 * g))
    g = onda * (1 - irregular) + g * irregular
    m = cv2.getRotationMatrix2D((r / 2, r / 2), math.degrees(ang), 1.0)
    m[0, 2] += w / 2 - r / 2
    m[1, 2] += h / 2 - r / 2
    g = cv2.warpAffine(g, m, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    q = np.quantile(g[::5, ::5], np.linspace(0, 1, 33))
    return np.interp(g, q, np.linspace(0, 1, 33)).astype(np.float32)


def rayos(h, w, cx, cy, n=26, k=0, filo=0.5):
    """Rayos que salen de un punto: 1 en un gajo, 0 en el siguiente. Los anchos varían un poco."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    a = np.arctan2(y - cy, x - cx) / (2 * math.pi) + 0.5
    d = np.hypot(x - cx, y - cy)
    r = azar(k, 9).uniform(0.7, 1.3, n * 2)
    b = np.concatenate([[0], np.cumsum(r) / r.sum()])
    i = np.clip(np.searchsorted(b, a, side='right') - 1, 0, 2 * n - 1)
    borde = np.minimum(a - b[i], b[i + 1] - a) * 2 * math.pi * d
    s = np.where(i % 2 == 0, 1.0, -1.0)
    return np.clip(0.5 + s * np.clip(borde, 0, 1) * filo, 0, 1).astype(np.float32), d


# ---- capas del render ----
def normales_cam(n, rot):
    """Normales del mundo pasadas a la cámara. `rot` es el cuaternión (w, x, y, z) de la cámara."""
    w, x, y, z = rot
    m = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)], [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]], np.float32)
    return n @ m


def lineas(q, grosor=1.6, textura=0.55, pliegue=0.55, k=0):
    """Tinta sobre la figura: corte de profundidad, pliegues de la forma y dibujo de la textura (ojos, boca, barba)."""
    n, z, al = q['normal'], q['z'], q['alfa']
    h, w = al.shape
    e = np.zeros((h, w), np.float32)
    for c in range(3):
        e += np.abs(cv2.Scharr(n[..., c], cv2.CV_32F, 1, 0)) + np.abs(cv2.Scharr(n[..., c], cv2.CV_32F, 0, 1))
    e = paso(borroso(e / 32, 0.6), pliegue * 0.42, pliegue)
    zz = np.where(al > 0.5, z, 60.0)
    dz = np.maximum(np.abs(cv2.Scharr(zz, cv2.CV_32F, 1, 0)), np.abs(cv2.Scharr(zz, cv2.CV_32F, 0, 1))) / 32
    e = np.maximum(e, paso(dz, 0.012, 0.035))
    if grosor > 1:
        r = int(round(grosor))
        e = cv2.dilate(e, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r - 1, 2 * r - 1)))
        e = borroso(e, 0.7)
    if textura > 0:
        t = 1 - trazo(lum(srgb(q['color'])) * 0.8 + 0.2, w / 900, 14, 0.5, 8)
        e = np.maximum(e, np.clip(t * textura * 1.8, 0, 1) * (al > 0.6))
    return np.clip(e, 0, 1)


def luz_de(q, blanco=None):
    """Sólo la luz, sin el color de cada cosa: 1 es lo más iluminado de la toma."""
    s = lum(q['rgb']) / (lum(q['color']) + 0.035)
    s = s * (q['alfa'] > 0.02)
    lleno = q['alfa'] > 0.9
    # Una pantalla prendida no es luz que recibe nadie: contada como lo más claro, deja a oscuras a quien la sostiene.
    sin = lleno & (q['mat'] < 6.5)
    lleno = sin if sin.sum() > lleno.sum() / 2 else lleno
    b = blanco or max(1e-3, float(np.percentile(s[lleno][::11], 96))) if lleno.any() else 1.0
    s = np.clip(s / b, 0, 1.6).astype(np.float32)
    if q.get('mirada') is not None:
        # Bajo la ceja la luz real no llega y el ojo se vuelve una mancha: quien dibuja siempre lo deja claro.
        s = s + np.maximum(0, 0.96 - s) * q['mirada']
    return s


def pantallas(q):
    """Las pantallas encendidas se copian tal cual: no tienen color propio, son luz."""
    m = (q['mat'] > 6.5).astype(np.float32)
    if m.sum() < 9:
        return None
    return srgb(q['rgb']), borroso(m, 0.8) * q['alfa']


def local(q, r, viveza=1.35, gama=0.82):
    """El color propio de cada cosa, aplanado a manchas de pincel."""
    crudo = srgb(q['color'])
    a = kuwahara(kuwahara(crudo, r), max(2, r - 2))
    if q.get('mirada') is not None:
        a = mezcla(a, np.clip(crudo, 0, 1), q['mirada'])
    lab = cv2.cvtColor(np.clip(a, 0, 1), cv2.COLOR_BGR2LAB)
    lab[..., 0] = 100 * (lab[..., 0] / 100) ** gama
    lab[..., 1:] *= viveza
    return np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR), 0, 1)


def temblar(a, k, fuerza, escala):
    """Pulso de mano: corre los bordes apenas y distinto en cada dibujo."""
    h, w = a.shape[:2]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    mx, my = (z + (nube(h, w, escala, k * 2 + i, 2) - 0.5) * 2 * fuerza for z, i in ((x, 1), (y, 2)))
    return cv2.remap(a.astype(np.float32), mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


# ---- estilos ----
_CERDAS = {}


def _cerdas(r, angulos=30, formas=5):
    """Huellas de pincel ya giradas: máscara y altura del empaste. Se arman una vez por tamaño."""
    if r in _CERDAS:
        return _CERDAS[r]
    g, todas = azar(7, int(r * 10)), []
    an = max(3, int(round(2 * r)))
    for f in range(formas):
        la = max(4, int(round(2 * r * (1.5, 2.1, 2.7, 3.3, 1.8)[f])))
        y = np.linspace(-1, 1, an, dtype=np.float32)[:, None]
        x = np.linspace(0, 1, la, dtype=np.float32)[None]
        n = max(3, int(an * 0.62))
        pelo = cv2.resize(g.random((n, 1), np.float32), (1, an), interpolation=cv2.INTER_CUBIC)
        pelo2 = cv2.resize(g.random((n, 3), np.float32), (la, an), interpolation=cv2.INTER_CUBIC)
        pelo = np.clip(pelo * 0.65 + pelo2 * 0.35, 0, 1)
        # El pincel apoya redondo y se levanta seco: las cerdas sueltan en momentos distintos.
        ini = 0.10 * (1 - np.sqrt(np.clip(1 - y * y, 0, 1))) + 0.02
        fin = 1.0 - 0.10 * y * y - 0.26 * pelo
        e = 1.6 / an
        al = np.clip((1 - np.abs(y)) / (2 * e), 0, 1) * np.clip((x - ini) * la * 0.5, 0, 1) * np.clip((fin - x) * la * 0.30, 0, 1)
        al = al * np.clip(0.55 + pelo * 0.9, 0, 1)
        alto = 0.30 + 0.55 * pelo + 0.40 * np.exp(-((np.abs(y) - 0.80) / 0.13) ** 2) + 0.25 * np.exp(-((x - 0.90) / 0.08) ** 2)
        d = int(math.ceil(math.hypot(an, la))) + 2
        for i in range(angulos):
            m = cv2.getRotationMatrix2D((la / 2, an / 2), -180.0 * i / angulos, 1.0)
            m[0, 2] += d / 2 - la / 2
            m[1, 2] += d / 2 - an / 2
            q = cv2.warpAffine(al.astype(np.float32), m, (d, d), flags=cv2.INTER_LINEAR)
            h = cv2.warpAffine((alto * np.ones_like(al)).astype(np.float32), m, (d, d), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            ys, xs = np.where(q > 0.02)
            y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
            todas.append((q[y0:y1, x0:x1, None].copy(), h[y0:y1, x0:x1, None].copy(), x0 - d / 2, y0 - d / 2))
    _CERDAS[r] = (todas, angulos, formas)
    return _CERDAS[r]


def pintar(a, k=0, pincel=1.0, capas=(0.021, 0.0115, 0.0062, 0.0034), umbral=(0.0, 0.030, 0.036, 0.042), tela=None, zona=None, fino=None, ancla=(0, 0), relieve=1.0, ancho=None):
    """Óleo de verdad: miles de pinceladas de gruesas a finas, cada una con su color, su dirección y su empaste.

    `tela` es lo ya pintado abajo y `zona` dónde se pinta. `ancla` engancha la grilla de pinceladas a la figura: así, si
    se mueve, las pinceladas van con ella y no se queda la pintura pegada al vidrio."""
    h, w = a.shape[:2]
    W = ancho or w
    g = azar(k, 3)
    lienzo = (np.ones_like(a) * a.reshape(-1, 3).mean(0) if tela is None else tela).astype(np.float32).copy()
    capa = np.zeros((h, w, 1), np.float32)
    l = lum(a)
    campo = nube(h // 8, w // 8, w / 26, 91, 2)
    for c, (rr, u) in enumerate(zip(capas, umbral)):
        r = max(1.6, W * rr * pincel)
        ref = borroso(a, r * 0.42)
        tx, ty, f = flujo(borroso(l, max(0.8, r * 0.16)), max(2.0, r * 0.85))
        paso_ = r * (1.02 if c == 0 else 0.98)
        nx, ny = int(w / paso_) + 3, int(h / paso_) + 3
        ox, oy = ancla[0] % paso_, ancla[1] % paso_
        ix, iy = np.meshgrid(np.arange(-1, nx - 1), np.arange(-1, ny - 1))
        # El desvío de cada pincelada depende de su lugar en la grilla anclada, no del cuadro.
        bx, by = ix - int(ancla[0] // paso_), iy - int(ancla[1] // paso_)
        t = (np.sin(bx * 127.1 + by * 311.7 + c * 17.3 + (k % 3) * 0.0) * 43758.5453) % 1.0
        t2 = (np.sin(bx * 269.5 + by * 183.3 + c * 9.1) * 28001.8384) % 1.0
        t3 = (np.sin(bx * 419.2 + by * 371.9 + c * 5.7) * 17231.1312) % 1.0
        px = (ix + 0.5 + (t - 0.5) * 0.9) * paso_ + ox
        py = (iy + 0.5 + (t2 - 0.5) * 0.9) * paso_ + oy
        ok = (px >= 0) & (px < w) & (py >= 0) & (py < h)
        px, py, t, t2, t3 = (v[ok] for v in (px, py, t, t2, t3))
        xi, yi = px.astype(int), py.astype(int)
        if zona is not None:
            q = zona[yi, xi] > 0.5
            px, py, t, t2, t3, xi, yi = (v[q] for v in (px, py, t, t2, t3, xi, yi))
        if c:
            dif = borroso(np.abs(lienzo - ref).sum(2) / 3, r * 0.5)
            lim = np.full(len(xi), u, np.float32)
            if fino is not None:
                lim = lim * (1 - 0.75 * fino[yi, xi])
            q = dif[yi, xi] > lim
            px, py, t, t2, t3, xi, yi = (v[q] for v in (px, py, t, t2, t3, xi, yi))
        cols = ref[yi, xi]
        cols = np.clip(cols * (1 + (t3 - 0.5) * 0.10)[:, None] + ((t - 0.5) * 0.018)[:, None] * np.array([-1, 0.2, 1], np.float32), 0, 1).astype(np.float32)
        ang = np.arctan2(ty[yi, xi], tx[yi, xi])
        suelto = (campo[np.clip(yi // 8, 0, campo.shape[0] - 1), np.clip(xi // 8, 0, campo.shape[1] - 1)] - 0.5) * 2.4 + 0.6
        fuerza = np.clip((f[yi, xi] - 0.12) / 0.30, 0, 1)
        d = ((suelto - ang + math.pi / 2) % math.pi) - math.pi / 2
        ang = ang + d * (1 - fuerza) + (t2 - 0.5) * 0.34
        todas, na, nf = _cerdas(round(r, 1))
        ia = np.round((ang % math.pi) / math.pi * na).astype(int) % na
        fo = np.where(fuerza > 0.5, (t3 * 4).astype(int), np.where(t3 > 0.5, 0, 4))
        orden = np.argsort((np.sin(xi * 12.9898 + yi * 78.233) * 43758.5453) % 1.0)
        for i in orden:
            al, al2, dx, dy = todas[fo[i] * na + ia[i]]
            x0, y0 = int(px[i] + dx), int(py[i] + dy)
            hh, ww = al.shape[:2]
            a0, b0, a1, b1 = max(0, -y0), max(0, -x0), min(hh, h - y0), min(ww, w - x0)
            if a1 <= a0 or b1 <= b0:
                continue
            m = al[a0:a1, b0:b1]
            s = (slice(y0 + a0, y0 + a1), slice(x0 + b0, x0 + b1))
            z = lienzo[s]
            z += (cols[i] - z) * m
            y = capa[s]
            y += (al2[a0:a1, b0:b1] * (1.0 - 0.17 * c) - y) * m
    b = capa[..., 0]
    e = w / 1080 if ancho is None else W / 1080
    b = borroso(b, 0.55 * e)
    gx, gy = cv2.Sobel(b, cv2.CV_32F, 1, 0, ksize=3) / 8, cv2.Sobel(b, cv2.CV_32F, 0, 1, ksize=3) / 8
    luz = np.clip((gx * 0.55 + gy * 0.83) * 2.6 * e * relieve, -0.30, 0.30)
    ll = lum(lienzo)
    r = lienzo * (1 + np.minimum(luz, 0) * 0.85)[..., None] + (np.maximum(luz, 0) * 0.30 * (0.30 + ll))[..., None]
    if zona is not None and tela is not None:
        m = borroso(zona.astype(np.float32), 1.0)[..., None]
        r = tela * (1 - m) + r * m
    return np.clip(r, 0, 1)


def papel_dibujo(h, w, color=(0.90, 0.935, 0.955), grano=0.05, k=0):
    f = nube(h, w, 3.0, 11, 2) * 0.6 + nube(h, w, 9.0, 12, 2) * 0.4
    m = nube(h, w, w * 0.5, 13, 3)
    p = np.ones((h, w, 3), np.float32) * np.array(color, np.float32)
    return p * (1 - grano * (1 - f)[..., None]) * (1 - 0.05 * (1 - m)[..., None]), f


def grafito(q, k, acento=None, tono=(0.23, 0.19, 0.18), papel=(0.90, 0.935, 0.955), mascara_acento=None, avance=1.0):
    """Dibujo a lápiz: rayado en tres direcciones según la sombra, línea con pulso y color sólo donde manda la marca."""
    al = q['alfa']
    h, w = al.shape
    base, fibra = papel_dibujo(h, w, papel)
    s = luz_de(q)
    c = local(q, max(3, int(w * 0.004)), 1.0, 1.0)
    osc = np.clip(1.06 - (0.30 + 0.70 * lum(c)) * (0.22 + 0.80 * paso(borroso(s, 1.2), 0.04, 0.95)) * 1.28, 0, 1) * al
    lado = w / 190
    cap = np.zeros((h, w), np.float32)
    for i, (ang, dd, u) in enumerate(((-0.80, 1.0, 0.10), (-0.42, 1.15, 0.34), (0.62, 1.05, 0.58), (-1.25, 0.9, 0.76))):
        t = rayado(h, w, ang, lado * dd, k * 7 + i)
        x = np.clip((osc - u) / 0.42, 0, 1) * 0.92
        cap = 1 - (1 - cap) * (1 - paso(x - t, -0.10, 0.22) * (0.50 + 0.12 * i))
    li = temblar(lineas(q, 1.7 * w / 1080 + 0.6, 0.8, 0.62), k, w * 0.0016, w * 0.05)
    seg = temblar(lineas(q, 1.0, 0.0, 0.8), k + 50, w * 0.0042, w * 0.09)
    cap = 1 - (1 - cap) * (1 - np.clip(li, 0, 1) * 0.92) * (1 - np.clip(seg, 0, 1) * 0.30)
    # El grafito agarra en la cresta del papel: por eso el negro nunca es negro del todo.
    cap = np.clip(cap * (0.70 + 0.62 * fibra) - 0.03, 0, 0.96)
    r = base
    if acento is not None and mascara_acento is not None:
        t = rayado(h, w, -0.66, lado * 1.25, k * 7 + 31)
        d = np.clip(1.12 - 0.62 * s, 0.25, 1) * mascara_acento * al
        m = paso(d - t * 0.62, -0.06, 0.24) * (0.80 + 0.35 * fibra)
        r = mezcla(r, np.asarray(acento, np.float32), np.clip(m, 0, 0.93))
    return np.clip(r * (1 - cap[..., None] * (1 - np.array(tono, np.float32))), 0, 1)


def historieta(q, k, sombra=(0.50, 0.30, 0.36), lado=None, viveza=1.55, tinta=(0.075, 0.045, 0.055)):
    """Historieta impresa: color plano, medios tonos con trama y negros de pincel. Devuelve figura y alfa."""
    al = q['alfa']
    h, w = al.shape
    lado = lado or w / 118
    s = borroso(luz_de(q), w * 0.0012)
    c = local(q, max(3, int(w * 0.0058)), viveza, 0.74)
    os_ = c * np.array(sombra, np.float32) * 0.9 + np.array(sombra, np.float32) * 0.06
    tr = puntos(h, w, lado, 0.66)
    d = 1 - paso(s, 0.20, 0.66)
    m = tramado(np.clip(d * 1.12 - 0.02, 0, 1), tr, lado)
    r = mezcla(c, os_, m)
    luz = paso(s, 1.02, 1.12) * 0.55
    r = mezcla(r, np.ones(3, np.float32), luz * (lum(c) > 0.16))
    negro = paso(1 - s, 0.88, 0.95) * (lum(c) < 0.62)
    li = lineas(q, 2.6 * w / 1080, 0.75, 0.52)
    mi = q.get('mirada')
    if mi is not None:
        # Un ojo real mide tres rayitas de tinta: se redibuja con el blanco, el iris y la línea de las pestañas bien separados.
        o = np.clip(srgb(q['color']), 0, 1)
        l, sat = lum(o), (o.max(-1) - o.min(-1)) / (o.max(-1) + 1e-3)
        sin = paso(0.34 - sat, 0.0, 0.08)
        r = mezcla(r, np.array((0.97, 0.985, 0.985), np.float32), mi * sin * paso(l, 0.50, 0.60))
        iris = mi * np.maximum(paso(0.36 - l, 0.0, 0.08), sin * paso(0.50 - l, 0.0, 0.06))
        li, negro = np.maximum(li * (1 - 0.85 * mi), iris), negro * (1 - mi)
    r = mezcla(r, np.array(tinta, np.float32), np.clip(np.maximum(li, negro), 0, 1))
    return r, al


def silueta(al, px):
    r = max(1, int(round(px)))
    return borroso(cv2.dilate(al, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))), 0.8)


def corrida(a, dx, dy):
    m = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(a, m, (a.shape[1], a.shape[0]), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def imprenta(a, k, corre=1.6, grano=0.035):
    """Impresión barata: tintas corridas un pelo y papel que se trasluce."""
    h, w = a.shape[:2]
    e = w / 1080
    b = a.copy()
    b[..., 2] = corrida(a[..., 2], corre * e, -corre * 0.5 * e)
    b[..., 0] = corrida(a[..., 0], -corre * 0.8 * e, corre * 0.4 * e)
    f = nube(h, w, 2.6 * e, 21, 2) * 0.6 + nube(h, w, 60 * e, 22, 3) * 0.4
    b = b * (1 - grano * 1.4 * f[..., None]) + 0.05 * (1 - b) * f[..., None]
    return np.clip(b * np.array([0.955, 0.985, 1.0], np.float32), 0, 1)


def manga(a, al, k, lado=None, tinta=0.055, ojos=None, boca=None):
    """Blanco, negro y tramas grises. Sale del dibujo animado ya entintado."""
    h, w = al.shape
    lado = lado or w / 150
    l = lum(a)
    if ojos is not None:
        # El iris claro se perdería en el papel: los ojos van con más contraste que todo lo demás.
        l = l * (1 - ojos) + paso(l, 0.42, 0.86) * ojos
    os_ = np.clip(1 - l, 0, 1)
    d = np.select([os_ < 0.20, os_ < 0.40, os_ < 0.60, os_ < 0.80], [0.0, 0.14, 0.34, 0.60], 1.0).astype(np.float32)
    d = borroso(d, 0.9)
    m = tramado(np.clip(d, 0, 0.72), puntos(h, w, lado, 0.785), lado)
    m = np.maximum(m, paso(d, 0.78, 0.95))
    if ojos is not None:
        m = m * (1 - ojos) + np.clip(os_ * 1.05, 0, 1) * ojos
    # Líneas finas y pupilas: el negro del dibujo manda sobre la trama.
    m = np.maximum(m, paso(os_, 0.80, 0.90))
    if boca is not None:
        # La boca abierta se entinta maciza y los dientes quedan en papel: con trama parece un parche.
        roja = paso(borroso(a[..., 2] - a[..., 1], 0.8), 0.15, 0.24) * boca
        m = np.maximum(m * (1 - roja), roja)
    return 1 - m * (1 - tinta), al


def foco(h, w, cx, cy, k, cantidad=150, dentro=0.42, fuera=0.72, ancho=0.010):
    """Líneas de concentración del manga: trazos que apuntan a la cara desde los bordes."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    dx, dy = (x - cx) / w, (y - cy) / w
    a = np.arctan2(dy, dx) / (2 * math.pi) + 0.5
    d = np.sqrt(dx * dx + (dy * 0.62) ** 2)
    g = azar(k, 33)
    c = (np.arange(cantidad) + g.uniform(0, 1, cantidad)) / cantidad
    an = g.uniform(0.25, 1.0, cantidad) * ancho
    ini = g.uniform(dentro, fuera, cantidad)
    i = np.clip((a * cantidad).astype(int), 0, cantidad - 1)
    m = np.zeros((h, w), np.float32)
    for o in (-1, 0, 1):
        j = (i + o) % cantidad
        s = np.abs((a - c[j] + 0.5) % 1.0 - 0.5) * 2 * math.pi * d
        gro = an[j] * np.clip((d - ini[j]) / 0.55, 0, 1) ** 0.8
        m = np.maximum(m, np.clip((gro - s) * w * 0.5 + 0.5, 0, 1) * (gro > 0.0004))
    return m


def recortar(m, s):
    """De una máscara dentada a un recorte de tijera: contorno liso y filoso."""
    m = borroso(m.astype(np.float32), s)
    return np.clip((m - 0.5) * s * 1.7 + 0.5, 0, 1)


def pegar(base, m, color, fibra, alto=1.0, sombra=0.42):
    """Pone una lámina de papel sobre lo que hay, con su sombra y el canto claro."""
    h, w = m.shape
    e = w / 1080
    s1 = corrida(borroso(m, 9 * e * alto), 5 * e * alto, 11 * e * alto)
    s2 = corrida(borroso(m, 2.2 * e), 1.0 * e, 2.6 * e)
    base = base * (1 - np.clip(sombra * s1 + 0.20 * s2, 0, 0.75) * (1 - m))[..., None]
    c = np.asarray(color, np.float32) * (0.955 + 0.075 * fibra)[..., None]
    canto = np.clip(m - corrida(m, 1.4 * e, 1.8 * e), 0, 1)
    c = c + canto[..., None] * 0.20
    return np.clip(mezcla(base, np.clip(c, 0, 1), m), 0, 1)


BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) / 16 - 0.47


def paleta_de(a, n, k=3):
    """Los `n` colores que mejor cuentan una imagen, en LAB."""
    x = cv2.cvtColor(np.clip(a, 0, 1).astype(np.float32), cv2.COLOR_BGR2LAB).reshape(-1, 3)
    x = x[azar(k, 41).permutation(len(x))[:20000]]
    cv2.setRNGSeed(7)
    _, _, c = cv2.kmeans(x, n, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.3), 3, cv2.KMEANS_PP_CENTERS)
    return c


def a_paleta(a, pal, tramado_=0.0):
    """Cada píxel al color más cercano de la paleta; `tramado_` reparte el error con la grilla de Bayer."""
    h, w = a.shape[:2]
    lab = cv2.cvtColor(np.clip(a, 0, 1).astype(np.float32), cv2.COLOR_BGR2LAB)
    if tramado_:
        lab[..., 0] += np.tile(BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w] * tramado_
    d = ((lab[:, :, None, :] - pal[None, None]) ** 2 * np.array([1.0, 1.3, 1.3], np.float32)).sum(-1)
    i = d.argmin(-1)
    return np.clip(cv2.cvtColor(pal[i].astype(np.float32), cv2.COLOR_LAB2BGR), 0, 1), i


def agrandar(a, n):
    return np.repeat(np.repeat(a, n, 0), n, 1)


def acuarela(q, k, viveza=1.45):
    """Aguada: color que se junta en los bordes, manchas de agua y una sola sombra. Es para multiplicar sobre el papel."""
    h, w = q['alfa'].shape
    c = local(q, max(3, int(w * 0.0062)), viveza, 0.62)
    s = borroso(luz_de(q), w * 0.0035)
    c = c ** (0.70 + 0.75 * (1 - paso(s, 0.12, 0.72)))[..., None]
    b = borroso(c, w * 0.006)
    c = c - 0.55 * np.clip(b - c, 0, 1) - 0.25 * np.abs(b - c)
    m = nube(h, w, w * 0.16, 61, 4)
    return np.clip(1 - (1 - c) * (0.74 + 0.36 * m)[..., None], 0, 1)


def pincelada(h, w, cx, cy, ancho, alto, k=0, filo=0.24):
    """La forma de una mancha hecha con pincel ancho: bordes secos a los costados y chorreados arriba y abajo."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    c, s = math.cos(-0.075), math.sin(-0.075)
    x, y = cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c
    n = (nube(h, w, w * 0.05, k + 5, 4) - 0.5)
    seco = cv2.resize(azar(k, 77).random((h // 9, max(2, w // 60)), np.float32), (w, h), interpolation=cv2.INTER_CUBIC) - 0.5
    dx = np.abs(x - cx) / (ancho / 2) - 1 + n * 0.10 + seco * filo * 0.5
    dy = np.abs(y - cy) / (alto / 2) - 1 + n * 0.16
    return np.clip(-np.maximum(dx * ancho, dy * alto) * 0.05, 0, 1)


def _renglones(txt, f, ancho_max):
    filas, fila = [], ''
    # El número y su signo no se separan nunca.
    for p in re.sub(r'(\d) %', '\\1~%', txt).split():
        p = p.replace('~', ' ')
        x = (fila + ' ' + p).strip()
        if f.getlength(x) > ancho_max and fila:
            filas.append(fila)
            fila = p
        else:
            fila = x
    return filas + [fila]


def palabra_pixel(txt, cual, ruta, tam, ancho_max, interlinea=1.35):
    """La máscara de los renglones donde cae la palabra fuerte, para pintarla de otro color."""
    from PIL import ImageFont
    f = ImageFont.truetype(ruta, tam)
    filas = _renglones(txt, f, ancho_max)
    pa = int(round(tam * interlinea))
    m = np.zeros((pa * len(filas) + 6, ancho_max + 4), np.float32)
    for i, l in enumerate(filas):
        j = l.lower().find(cual.lower())
        if j >= 0:
            x0 = 2 + int((ancho_max - f.getlength(l)) / 2) + int(f.getlength(l[:j]))
            m[i * pa:i * pa + pa + 2, max(0, x0 - 1):x0 + int(f.getlength(l[j:j + len(cual)])) + 1] = 1
    return m


def letras_pixel(txt, ruta, tam, ancho_max, color=(1, 1, 1), sombra=None, borde=None, interlinea=1.35, centrado=True, hasta=None):
    """Texto dibujado sobre la grilla de píxeles, sin suavizar. Devuelve BGR y máscara; `hasta` corta para escribir de a poco."""
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(ruta, tam)
    filas = _renglones(txt, f, ancho_max)
    paso_ = int(round(tam * interlinea))
    im = Image.new('L', (ancho_max + 4, paso_ * len(filas) + 6), 0)
    d = ImageDraw.Draw(im)
    d.fontmode = '1'
    n = 0
    for i, l in enumerate(filas):
        x = 2 + (int((ancho_max - f.getlength(l)) / 2) if centrado else 0)
        ver = l if hasta is None else l[:max(0, hasta - n)]
        n += len(l) + 1
        d.text((x, 2 + i * paso_), ver, fill=255, font=f)
    m = (np.array(im) > 127).astype(np.float32)
    r = np.zeros(m.shape + (3,), np.float32)
    al = m.copy()
    if borde is not None:
        b = cv2.dilate(m, np.ones((3, 3), np.uint8))
        r = mezcla(r, np.asarray(borde, np.float32), b)
        al = np.maximum(al, b)
    if sombra is not None:
        s = corrida(al, 1, 1) * (1 - al)
        r = mezcla(r, np.asarray(sombra, np.float32), s)
        al = np.maximum(al, s)
    return mezcla(r, np.asarray(color, np.float32), m), al


def estampar(a, r, al, x, y):
    """Pega un dibujo chico sobre la grilla, recortado a lo que entra."""
    h, w = a.shape[:2]
    x, y = int(x), int(y)
    x0, y0, x1, y1 = max(0, x), max(0, y), min(w, x + al.shape[1]), min(h, y + al.shape[0])
    if x1 <= x0 or y1 <= y0:
        return a
    s = (slice(y0 - y, y1 - y), slice(x0 - x, x1 - x))
    a[y0:y1, x0:x1] = mezcla(a[y0:y1, x0:x1], r[s], al[s])
    return a
