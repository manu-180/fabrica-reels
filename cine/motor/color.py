import numpy as np
def lineal(hexa):
    h = hexa.lstrip('#')
    r = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        r.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(r)


def rgb8(hexa):
    h = hexa.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def luminancia(c):
    if isinstance(c, str):
        c = lineal(c)
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def mezclar(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def por(c, k):
    return tuple(max(0.0, x * k) for x in c)


def saturar(c, k):
    l = luminancia(c)
    return tuple(max(0.0, l + (x - l) * k) for x in c)


def contraste(a, b):
    la, lb = luminancia(a), luminancia(b)
    if la < lb:
        la, lb = lb, la
    return (la + 0.05) / (lb + 0.05)


def legible(c, fondo, minimo=3.0):
    """El mismo color, aclarado u oscurecido lo justo para que se lea sobre ese fondo."""
    claro = luminancia(fondo) < 0.32
    for i in range(24):
        if contraste(c, fondo) >= minimo:
            return c
        c = fundir(c, (1, 1, 1), 0.10, 1.06) if claro else por(c, 0.86)
    return c


_A = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]])
_B = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]])


def fundir(a, b, k, viveza=1.0):
    """Mezcla en OKLab: un naranja con crema da durazno, no rosa. `viveza` empuja el color sin tocar la luz."""
    f = lambda c: _B @ np.cbrt(_A @ np.maximum(np.array(c[:3], float), 0))
    m = f(a) * (1 - k) + f(b) * k
    m[1:] *= viveza
    return tuple(float(x) for x in np.clip(np.linalg.inv(_A) @ (np.linalg.inv(_B) @ m) ** 3, 0, 1))
