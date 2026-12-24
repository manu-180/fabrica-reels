import math


def lim(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def tramo(t, a, b):
    if b <= a:
        return 1.0 if t >= b else 0.0
    return lim((t - a) / (b - a))


def mezcla(a, b, k):
    if isinstance(a, (tuple, list)):
        return tuple(x + (y - x) * k for x, y in zip(a, b))
    return a + (b - a) * k


def suave(x):
    return x * x * (3 - 2 * x)


def suave5(x):
    return x * x * x * (x * (x * 6 - 15) + 10)


def sale(x, p=3):
    return 1 - (1 - x) ** p


def entra(x, p=3):
    return x ** p


def expo(x):
    return 1.0 if x >= 1 else 1 - 2 ** (-10 * x)


def atras(x, s=1.5):
    y = x - 1
    return 1 + (s + 1) * y ** 3 + s * y * y


def resorte(t, hz=2.4, amort=0.5):
    """Respuesta a un escalón: arranca en 0, se pasa un poco y se asienta en 1. `t` en segundos."""
    if t <= 0:
        return 0.0
    w = 2 * math.pi * hz
    wd = w * math.sqrt(1 - amort * amort)
    return 1 - math.exp(-amort * w * t) * (math.cos(wd * t) + amort * w / wd * math.sin(wd * t))


def caida(t, altura, g=26.0, rebote=0.22):
    """Altura de algo que cae desde `altura` en t=0 y rebota una vez. Devuelve la altura sobre el piso."""
    if t <= 0:
        return altura
    tc = math.sqrt(2 * altura / g)
    if t < tc:
        return altura - 0.5 * g * t * t
    v = g * tc * rebote
    s = t - tc
    h = v * s - 0.5 * g * s * s
    return h if h > 0 else 0.0


def tiempo_de_caida(altura, g=26.0):
    return math.sqrt(2 * altura / g)


def pchip(ts, xs):
    """Interpolador cúbico monótono: pasa por las poses sin pasarse de largo. Devuelve f(t)."""
    n = len(ts)
    if n == 1:
        return lambda t: xs[0]
    h = [max(1e-6, ts[i + 1] - ts[i]) for i in range(n - 1)]
    d = [(xs[i + 1] - xs[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0:
            m[i] = 0.0
        else:
            a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (a + b) / (a / d[i - 1] + b / d[i])

    def f(t):
        if t <= ts[0]:
            return xs[0] + m[0] * (t - ts[0])
        if t >= ts[-1]:
            return xs[-1] + m[-1] * (t - ts[-1])
        i = 0
        while t > ts[i + 1]:
            i += 1
        s = (t - ts[i]) / h[i]
        a = 2 * s ** 3 - 3 * s ** 2 + 1
        b = s ** 3 - 2 * s ** 2 + s
        c = -2 * s ** 3 + 3 * s ** 2
        e = s ** 3 - s ** 2
        return a * xs[i] + b * h[i] * m[i] + c * xs[i + 1] + e * h[i] * m[i + 1]

    return f


def pchip_v(ts, vs):
    fs = [pchip(ts, [v[k] for v in vs]) for k in range(len(vs[0]))]
    return lambda t: tuple(f(t) for f in fs)


def ruido(t, semilla=0.0):
    """Vaivén suave en [-1, 1], sin período corto: para la cámara en mano y el polvo."""
    s = semilla * 12.9898
    return (math.sin(t * 1.31 + s) + math.sin(t * 2.17 + s * 1.7) * 0.6 + math.sin(t * 0.53 + s * 2.3) * 0.9) / 2.5
