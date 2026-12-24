import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

from . import formas as F
from . import letras as L
from .tiempo import suave

"""Los objetos de escena. Cada uno se arma con piezas que tienen un rol (cuerpo, metal, detalle…); el mundo decide de qué
están hechas. Todos miran a -Y, con el origen en el piso y al centro. Escala: un muñeco mide 2."""

PI = math.pi
PARADO = (PI / 2, 0, 0)
DE_COSTADO = (PI / 2, 0, PI / 2)


class Cosa:
    def __init__(self, w, nombre, padre=None):
        self.w, self.ctx = w, w.ctx
        self.raiz = w.ctx.vacio(nombre, padre)
        self.p = {}
        self.ancho = self.alto = 1.0

    def pon(self, malla, rol, loc=None, rot=None, esc=None, en=None, n=None):
        o = self.w.pieza(malla, rol, en or self.raiz, loc, rot, esc)
        if n:
            self.p[n] = o
        return o

    def grupo(self, n, loc=None, en=None, rot=None):
        g = self.ctx.vacio(n, en or self.raiz)
        if loc:
            g.location = loc
        if rot:
            g.rotation_euler = rot
        self.p[n] = g
        return g


def palabra(w, s, tam, rol, padre, loc=(0, 0, 0), fuente='titulo', extr=0.02, bisel=0.004, ancla='m', rot=PARADO):
    """Un renglón en una sola pieza. `tam` es el alto de la mayúscula."""
    tp = L.tipo(w.ctx, fuente)
    k = ('palabra', s, round(extr / tam, 3), round(bisel / tam, 3))
    if k not in tp.mallas:
        e = extr / tam * tp.alto_h
        b = bisel / tam * tp.alto_h
        m = tp._cruda(s, max(0.0, e - b), b, 2)
        xs = [v.co.x for v in m.vertices] or [0]
        m['x0'], m['x1'] = min(xs), max(xs)
        tp.mallas[k] = m
    m = tp.mallas[k]
    esc = tam / tp.alto_h
    x = loc[0] - ((m['x0'] + m['x1']) / 2 if ancla == 'm' else m['x0'] if ancla == 'l' else m['x1']) * esc
    return w.pieza(m, rol, padre, (x, loc[1], loc[2]), rot, esc)


def parrafo(w, s, ancho, alto, rol, padre, loc=(0, 0, 0), fuente='cuerpo', extr=0.012, inter=1.62, tope=None, ancla='m'):
    """Texto parejo en varios renglones, centrado en `loc`, al mayor tamaño que entra en la caja."""
    tp = L.tipo(w.ctx, fuente)
    ps, mejor = s.split(), None
    for masc in range(1 << (len(ps) - 1)):
        ls, a = [], 0
        for i in range(len(ps)):
            if i == len(ps) - 1 or masc >> i & 1:
                ls.append(' '.join(ps[a:i + 1]))
                a = i + 1
        an = max(tp.medir(q)[1] for q in ls) / tp.alto_h
        t = min(ancho / an, alto / (1 + inter * (len(ls) - 1)))
        if mejor is None or t > mejor[0] * 1.02 or (t > mejor[0] * 0.98 and an < mejor[2]):
            mejor = (t, ls, an)
    t, ls, _ = mejor
    t = min(t, tope or t)
    z = loc[2] + t * (inter * (len(ls) - 1)) / 2 - t / 2
    out = []
    for q in ls:
        x = loc[0] if ancla == 'm' else loc[0] - ancho / 2
        out.append(palabra(w, q, t, rol, padre, (x, loc[1], z), fuente, extr, min(0.004, extr * 0.4), ancla))
        z -= t * inter
    return out


# ---- pantallas ----
def telefono(w, laminas, alto=2.9, padre=None):
    c = Cosa(w, 'telefono', padre)
    W, H = alto * 0.486, alto
    r = W * 0.155
    g = c.grupo('eje', (0, 0, H / 2))
    c.pon(F.placa(F.rect_redondo(W, H, r, 12), W * 0.105, W * 0.022, 4), 'metal', rot=PARADO, en=g)
    c.pon(F.placa(F.rect_redondo(W * 0.965, H * 0.983, r * 0.92, 12), W * 0.02, W * 0.008, 3), 'negro', (0, -W * 0.048, 0), PARADO, en=g)
    c.p['pantalla'] = w.pantalla(W * 0.915, H * 0.959, r * 0.76, laminas, g, (0, -W * 0.0595, 0))
    c.pon(F.placa(F.rect_redondo(W * 0.24, W * 0.066, W * 0.033, 8), W * 0.004, 0.0005, 1), 'negro', (0, -W * 0.0615, H * 0.4555), PARADO, en=g)
    for z, h in ((H * 0.20, H * 0.075), (H * 0.10, H * 0.075)):
        c.pon(F.caja(W * 0.02, W * 0.035, h, W * 0.008), 'metal', (-W * 0.502, 0, z), en=g)
    c.pon(F.caja(W * 0.02, W * 0.035, H * 0.11, W * 0.008), 'metal', (W * 0.502, 0, H * 0.12), en=g)
    c.pon(F.placa(F.rect_redondo(W * 0.40, W * 0.40, W * 0.10, 8), W * 0.03, W * 0.01), 'metal', (W * 0.24, W * 0.06, H * 0.36), PARADO, en=g)
    for x, z in ((0.15, 0.40), (0.33, 0.40), (0.15, 0.32)):
        c.pon(F.cilindro(W * 0.075, W * 0.04, W * 0.012, 32), 'negro', (W * x, W * 0.07, H * z), (-PI / 2, 0, 0), en=g)
    c.ancho, c.alto = W, H
    return c


def notebook(w, laminas, ancho=3.2, padre=None):
    c = Cosa(w, 'notebook', padre)
    W, D = ancho, ancho * 0.68
    c.pon(F.placa(F.rect_redondo(W, D, W * 0.045, 8), W * 0.030, W * 0.008, 3), 'metal', (0, -D / 2, W * 0.016))
    teclas = []
    t = F.caja(W * 0.058, W * 0.052, W * 0.010, W * 0.006, 2)
    for i in range(5):
        for j in range(13):
            teclas.append((t, Matrix.Translation((W * (-0.402 + j * 0.067), -D * 0.14 - i * W * 0.062, W * 0.028))))
    c.pon(F.unir(teclas), 'negro')
    c.pon(F.placa(F.rect_redondo(W * 0.32, W * 0.19, W * 0.015), W * 0.004, 0.001, 1), 'plomo', (0, -D * 0.79, W * 0.0325))
    g = c.grupo('tapa', (0, 0, W * 0.034))
    H = W * 0.645
    c.pon(F.placa(F.rect_redondo(W, H, W * 0.045, 8), W * 0.022, W * 0.008, 3), 'metal', (0, 0, H / 2), PARADO, en=g)
    c.pon(F.placa(F.rect_redondo(W * 0.975, H * 0.965, W * 0.036, 8), W * 0.004, 0.0015, 1), 'negro', (0, -W * 0.0115, H / 2), PARADO, en=g)
    c.p['pantalla'] = w.pantalla(W * 0.935, H * 0.90, W * 0.012, laminas, g, (0, -W * 0.0145, H * 0.505))
    c.ancho, c.alto = W, H
    return c


def ventana(w, laminas, ancho=3.0, alto=2.3, padre=None):
    c = Cosa(w, 'ventana', padre)
    g = c.grupo('eje', (0, 0, alto / 2))
    c.pon(F.placa(F.rect_redondo(ancho, alto, 0.13, 10), 0.10, 0.02), 'blanco', rot=PARADO, en=g)
    for i, rol in enumerate(('rojo', 'oro', 'exito')):
        c.pon(F.esfera(0.052, 3), rol, (-ancho / 2 + 0.18 + i * 0.155, -0.055, alto / 2 - 0.16), en=g)
    c.p['pantalla'] = w.pantalla(ancho - 0.10, alto - 0.40, 0.07, laminas, g, (0, -0.053, -0.135))
    c.ancho, c.alto = ancho, alto
    return c


# ---- negocio ----
def local(w, nombre='Tu negocio', padre=None, ancho=3.3):
    """Un local a la calle: toldo rayado, vidriera con luz, puerta y cartelito colgante que se da vuelta."""
    c = Cosa(w, 'local', padre)
    W, H, D = ancho, 2.55, 1.3
    fr = -D / 2
    c.pon(F.caja(W, D, H, 0.05), 'base', (0, 0, 0.0))
    c.pon(F.caja(W + 0.10, D + 0.10, 0.20, 0.04), 'detalle')
    c.pon(F.caja(W + 0.18, D + 0.18, 0.16, 0.05), 'detalle', (0, 0, H))
    vw, vh, vx = W * 0.50, 1.16, -W * 0.185
    c.p['luz'] = w.farol(F.plano(vw, vh, 0.03), 'vidriera', c.raiz, (vx, fr - 0.006, 0.42 + vh / 2))
    marco = [F.rect_redondo(vw + 0.16, vh + 0.16, 0.06), F.rect_redondo(vw, vh, 0.03)]
    c.pon(F.placa(marco, 0.16, 0.018), 'detalle', (vx, fr - 0.05, 0.42 + vh / 2), PARADO)
    c.pon(F.caja(vw + 0.24, 0.24, 0.07, 0.02), 'madera', (vx, fr - 0.10, 0.315))
    vaso = _torneado([(0.0, 0), (0.10, 0), (0.15, 0.10), (0.14, 0.24), (0.07, 0.34), (0.08, 0.40)])
    for x, rol, e in ((-0.52, 'acento', 1.0), (-0.10, 'blanco', 1.35), (0.40, 'acento', 0.8)):
        c.pon(vaso, rol, (vx + x * vw * 0.62, fr - 0.055, 0.42), esc=(e, e * 0.32, e))
    px, pw, ph = W * 0.30, W * 0.255, 1.66
    c.p['luz2'] = w.farol(F.plano(pw * 0.72, ph * 0.62, 0.02), 'puerta', c.raiz, (px, fr - 0.022, ph * 0.60))
    c.pon(F.placa([F.rect_redondo(pw, ph, 0.03), F.rect_redondo(pw * 0.72, ph * 0.62, 0.02, centro=(0, ph * 0.10))], 0.07, 0.012), 'acento', (px, fr - 0.02, ph / 2), PARADO)
    c.pon(F.placa([F.rect_redondo(pw + 0.13, ph + 0.13, 0.04), F.rect_redondo(pw + 0.005, ph + 0.005, 0.02)], 0.13, 0.015), 'detalle', (px, fr - 0.03, ph / 2 + 0.03), PARADO)
    c.pon(F.caja(0.035, 0.06, 0.34, 0.015), 'oro', (px - pw * 0.40, fr - 0.085, ph * 0.40))
    c.pon(F.caja(pw + 0.3, 0.42, 0.075, 0.025), 'plomo', (px, fr - 0.24, 0))
    n = 8
    a = W * 1.04 / n
    perfil = [(0, 0.0), (-0.30, -0.055), (-0.58, -0.20), (-0.66, -0.29)]
    lona = perfil + [(-0.668, -0.44), (-0.640, -0.44), (-0.632, -0.30), (-0.56, -0.235), (-0.29, -0.095), (0, -0.05)]
    for i in range(n):
        x = -W * 0.52 + a * (i + 0.5)
        rol = 'acento' if i % 2 == 0 else 'blanco'
        c.pon(F.placa(lona, a * 0.995, 0.010, 2), rol, (x, fr - 0.01, 2.22), DE_COSTADO)
        c.pon(F.placa([(a * 0.4975 * math.cos(q), a * 0.42 * math.sin(q)) for q in np.linspace(PI, 2 * PI, 14)], 0.028, 0.008, 2), rol, (x, fr - 0.664, 2.22 - 0.435), PARADO)
    c.pon(F.placa(F.rect_redondo(W * 0.80, 0.52, 0.09), 0.11, 0.02), 'detalle', (0, fr - 0.06, H + 0.36), PARADO)
    parrafo(w, nombre, W * 0.70, 0.26, 'blanco', c.raiz, (0, fr - 0.12, H + 0.36), 'titulo', 0.02)
    g = c.grupo('cartel', (px, fr - 0.13, ph * 0.60))
    from . import pantallas as P
    ac = w.ctx.conf['paleta']['acento']
    c.pon(F.placa(F.rect_redondo(0.62, 0.27, 0.05), 0.035, 0.01), 'blanco', rot=PARADO, en=g)
    w.impreso(0.58, 0.23, 0.035, P.rotulo(w.ctx, P.t(w.ctx, 'abierto'), ac, P.encima(ac), 580, 230), g, (0, -0.0185, 0))
    w.impreso(0.58, 0.23, 0.035, P.rotulo(w.ctx, P.t(w.ctx, 'cerrado'), '#FFFFFF', '#17181C', 580, 230), g, (0, 0.0185, 0), (0, 0, PI))
    c.ancho, c.alto = W + 0.2, H + 0.62
    c.frente = fr
    return c


def _torneado(p, n=40, pasos=18):
    from .tiempo import pchip
    zs = [z for _, z in p]
    if any(b <= a for a, b in zip(zs, zs[1:])):
        zs = [z + i * 1e-4 for i, z in enumerate(zs)]
    f = pchip(zs, [r for r, _ in p])
    pts = [(0, zs[0])] + [(max(0.004, f(z)), z) for z in np.linspace(zs[0], zs[-1], pasos)] + [(0, zs[-1] - 0.02)]
    return F.torno(pts, n, 50)


def mostrador(w, ancho=2.0, padre=None):
    c = Cosa(w, 'mostrador', padre)
    c.pon(F.caja(ancho, 0.55, 0.62, 0.04), 'acento')
    c.pon(F.caja(ancho + 0.12, 0.68, 0.07, 0.025), 'madera', (0, 0, 0.62))
    n = int(ancho / 0.22)
    for i in range(n):
        c.pon(F.caja(0.10, 0.03, 0.50, 0.012, 2), 'acento', (-ancho / 2 + ancho * (i + 0.5) / n, -0.285, 0.05))
    c.ancho, c.alto = ancho, 0.69
    return c


def silla(w, rol='acento', padre=None):
    c = Cosa(w, 'silla', padre)
    c.pon(F.caja(0.60, 0.54, 0.075, 0.035), rol, (0, 0, 0.27))
    esp = F.placa(F.rect_redondo(0.58, 0.40, 0.12, 8), 0.055, 0.02)
    c.pon(esp, rol, (0, 0.275, 0.76), (PI / 2 - 0.14, 0, 0))
    for x in (-1, 1):
        c.pon(F.tubo([(x * 0.23, -0.20, 0.28), (x * 0.265, -0.245, 0.0)], 0.024, suave=False), 'madera')
        c.pon(F.tubo([(x * 0.23, 0.31, 0.72), (x * 0.23, 0.235, 0.30), (x * 0.265, 0.27, 0.0)], 0.024, suave=False), 'madera')
    c.ancho, c.alto = 0.6, 0.95
    return c


# ---- papeles y tiempo ----
def calendario(w, titulo, dias=31, primero=2, ancho=2.6, padre=None):
    """Almanaque de pared con una ficha por día: `p['d1']`… se mueven solas."""
    c = Cosa(w, 'calendario', padre)
    W = ancho
    a = W * 0.915 / 7
    filas = math.ceil((primero + dias) / 7)
    H = W * 0.27 + a * filas + W * 0.06
    c.pon(F.placa(F.rect_redondo(W, H, W * 0.05, 8), W * 0.055, W * 0.014), 'base', (0, 0, H / 2), PARADO)
    c.pon(F.placa(F.rect_redondo(W, W * 0.225, W * 0.05, 8), W * 0.075, W * 0.014), 'acento', (0, -0.006, H - W * 0.1125), PARADO)
    parrafo(w, titulo, W * 0.74, W * 0.092, 'sobreacento', c.raiz, (0, -W * 0.040, H - W * 0.120), 'titulo', 0.014)
    for x in (-0.36, 0.36):
        c.pon(F.tubo([(0, 0.05 * math.cos(q) * W * 0.6, 0.05 * math.sin(q) * W) for q in np.linspace(0, 2 * PI, 16, endpoint=False)], W * 0.011, True, 4), 'metal', (x * W, 0, H + W * 0.005))
    ficha = F.placa(F.rect_redondo(a * 0.86, a * 0.86, a * 0.20, 6), a * 0.18, a * 0.04, 2)
    z0 = H - W * 0.27 - a / 2
    for d in range(1, dias + 1):
        i = primero + d - 1
        x, z = (i % 7 - 3) * a, z0 - (i // 7) * a
        g = c.grupo(f'd{d}', (x, -W * 0.036, z))
        c.pon(ficha, 'blanco', rot=PARADO, en=g, n=f'f{d}')
        c.p[f'n{d}'] = palabra(w, str(d), a * 0.30, 'detalle', g, (0, -a * 0.092, -a * 0.15), 'cuerpo', 0.006, 0.001)
    c.ancho, c.alto, c.celda = W, H, a
    return c


def reloj(w, r=0.95, padre=None):
    c = Cosa(w, 'reloj', padre)
    g = c.grupo('eje', (0, 0, r * 1.12))
    c.pon(F.torno([(0, -0.16), (r * 0.93, -0.16), (r, -0.10), (r * 1.02, 0.02), (r, 0.13), (r * 0.92, 0.16), (r * 0.88, 0.10), (0, 0.10)], 80, 35), 'acento', rot=PARADO, en=g)
    c.pon(F.cilindro(r * 0.90, 0.03, 0.005, 80), 'blanco', (0, -0.085, 0), PARADO, en=g)
    for i in range(12):
        q = i * PI / 6
        l = 0.15 if i % 3 == 0 else 0.08
        c.pon(F.caja(r * (0.055 if i % 3 == 0 else 0.035), 0.018, r * l, r * 0.012), 'detalle', (r * 0.76 * math.sin(q), -0.122, r * 0.76 * math.cos(q)), (0, q, 0), en=g)
    for n, largo, an in (('hora', 0.46, 0.085), ('minuto', 0.70, 0.055)):
        h = c.grupo(n, (0, -0.140 if n == 'hora' else -0.162, 0), g)
        c.pon(F.caja(r * an, 0.018, r * largo, r * an * 0.45), 'detalle' if n == 'hora' else 'acento', (0, 0, -r * 0.10), en=h)
    c.pon(F.cilindro(r * 0.075, 0.05, 0.01, 32), 'detalle', (0, -0.145, 0), PARADO, en=g)
    for x in (-1, 1):
        c.pon(F.tubo([(x * r * 0.50, 0, r * 0.30), (x * r * 0.74, 0, 0.0)], r * 0.06, suave=False), 'detalle')
        c.pon(_torneado([(r * 0.30, 0), (r * 0.29, r * 0.08), (r * 0.20, r * 0.19), (0.02, r * 0.24)]), 'metal', (x * r * 0.52, 0, r * 2.05), (0, x * 0.52, 0), n=f'timbre{x}')
    c.ancho, c.alto = r * 2.05, r * 2.35
    return c


def papel_curvo(w, ruta, ancho, alto, padre=None, comba=0.10, zigzag=True):
    """Tira impresa apenas combada, con borde picado abajo."""
    nx, ny = 4, 40
    verts, caras, uvs = [], [], []
    for j in range(ny + 1):
        v = j / ny
        for i in range(nx + 1):
            u = i / nx
            y = -comba * math.sin(v * PI * 1.15 + 0.3) + comba * 0.4 * (u - 0.5) ** 2
            verts.append(((u - 0.5) * ancho, y, v * alto))
            uvs.append((u, v))
    for j in range(ny):
        for i in range(nx):
            q = j * (nx + 1) + i
            caras.append((q, q + 1, q + nx + 2, q + nx + 1))
    m = bpy.data.meshes.new('papel')
    m.from_pydata(verts, [], caras)
    uv = m.uv_layers.new(name='uv')
    for l in m.loops:
        uv.data[l.index].uv = uvs[l.vertex_index]
    F.terminar(m)
    c = Cosa(w, 'recibo', padre)
    c.p['hoja'] = w.impreso_malla(m, ruta, c.raiz)
    if zigzag:
        n = 14
        a = ancho / n
        pts = [(-ancho / 2, 0.004)]
        for i in range(n):
            pts += [(-ancho / 2 + a * (i + 0.5), -a * 0.55), (-ancho / 2 + a * (i + 1), 0.004)]
        d = F.placa(pts, 0.004, 0.0004, 1)
        c.pon(d, 'papel', (0, -comba * math.sin(0.3) + 0.006, 0), PARADO)
    c.ancho, c.alto = ancho, alto
    return c


def pila_papeles(w, n=16, padre=None, ancho=0.95):
    c = Cosa(w, 'papeles', padre)
    r, z = w.ctx.rnd, 0.0
    hoja = F.caja(ancho, ancho * 0.74, 0.05, 0.012, 2)
    tapa = F.caja(ancho * 1.04, ancho * 0.80, 0.085, 0.02, 2)
    for i in range(n):
        g = c.grupo(f'h{i}', (0, 0, z))
        cuad = i % 5 == 2
        c.pon(tapa if cuad else hoja, ('acento' if i % 10 == 2 else 'ropa3') if cuad else 'papel', (r.uniform(-0.05, 0.05), r.uniform(-0.04, 0.04), 0), (0, 0, r.uniform(-0.22, 0.22)), en=g)
        z += 0.085 if cuad else 0.052
    c.ancho, c.alto, c.n = ancho, z, n
    return c


def sobre(w, ancho=1.5, padre=None, sello=True):
    c = Cosa(w, 'sobre', padre)
    W, H = ancho, ancho * 0.66
    g = c.grupo('eje', (0, 0, H / 2))
    c.pon(F.placa(F.rect_redondo(W, H, 0.05), 0.07, 0.015), 'papel', rot=PARADO, en=g)
    for x in (-1, 1):
        c.pon(F.tubo([(x * W * 0.47, 0, -H * 0.44), (0, 0, H * 0.02)], 0.008, suave=False), 'plomo', (0, -0.037, 0), en=g)
    t = c.grupo('solapa', (0, -0.036, H * 0.485), g)
    c.pon(F.placa([(-W * 0.48, 0), (W * 0.48, 0), (0.05, -H * 0.60), (-0.05, -H * 0.60)], 0.022, 0.008), 'blanco', rot=PARADO, en=t)
    if sello:
        c.pon(F.cilindro(W * 0.095, 0.045, 0.014, 40), 'acento', (0, -0.01, -H * 0.55), PARADO, en=t)
    c.ancho, c.alto = W, H
    return c


# ---- plata y cuentas ----
def moneda(w, r=0.30, simbolo='$', padre=None):
    c = Cosa(w, 'moneda', padre)
    g = c.grupo('eje')
    h = r * 0.26
    c.pon(F.torno([(0, -h * 0.36), (r * 0.80, -h * 0.36), (r * 0.84, -h * 0.5), (r * 0.96, -h * 0.5), (r, -h * 0.38), (r, h * 0.38), (r * 0.96, h * 0.5), (r * 0.84, h * 0.5), (r * 0.80, h * 0.36), (0, h * 0.36)], 64, 35), 'oro', rot=PARADO, en=g)
    for s in (0, PI):
        if simbolo:
            palabra(w, simbolo, r * 0.82, 'oro', c.ctx.vacio('s', g), (0, -h * 0.36, -r * 0.41), 'titulo', h * 0.27, h * 0.09).parent.rotation_euler = (0, 0, s)
    c.ancho = c.alto = 2 * r
    return c


def pila_monedas(w, n=8, r=0.30, padre=None):
    c = Cosa(w, 'pila', padre)
    h = r * 0.26
    m = F.torno([(0, 0), (r * 0.96, 0), (r, h * 0.12), (r, h * 0.88), (r * 0.96, h), (r * 0.84, h), (r * 0.80, h * 0.86), (0, h * 0.86)], 56, 35)
    q = c.ctx.rnd
    for i in range(n):
        g = c.grupo(f'm{i}', (q.uniform(-0.02, 0.02), q.uniform(-0.02, 0.02), i * h * 1.02))
        c.pon(m, 'oro', en=g)
    c.ancho, c.alto, c.n, c.paso = 2 * r, n * h * 1.02, n, h * 1.02
    return c


def calculadora(w, visor, alto=2.5, padre=None):
    c = Cosa(w, 'calculadora', padre)
    H, W = alto, alto * 0.68
    g = c.grupo('eje', (0, 0, H / 2))
    c.pon(F.placa(F.rect_redondo(W, H, W * 0.13, 10), W * 0.17, W * 0.045, 5), 'cuerpo', rot=PARADO, en=g)
    c.pon(F.placa(F.rect_redondo(W * 0.84, H * 0.215, W * 0.06, 8), W * 0.03, W * 0.01), 'negro', (0, -W * 0.080, H * 0.345), PARADO, en=g)
    c.p['pantalla'] = w.pantalla(W * 0.78, H * 0.175, W * 0.04, visor, g, (0, -W * 0.0965, H * 0.345))
    a = W * 0.205
    t = F.placa(F.rect_redondo(a * 0.86, a * 0.86, a * 0.26, 6), W * 0.085, W * 0.022, 3)
    alta = F.placa(F.rect_redondo(a * 0.86, a * 1.86, a * 0.26, 6), W * 0.085, W * 0.022, 3)
    rotulos = ['7', '8', '9', '÷', '4', '5', '6', '×', '1', '2', '3', '+', '0', '%', '=', None]
    for i, s in enumerate(rotulos):
        if s is None:
            continue
        x, z = (i % 4 - 1.5) * a, H * 0.155 - (i // 4) * a
        k = c.grupo(f't{s}', (x, -W * 0.105, z), g)
        op = i % 4 == 3
        rol = 'detalle' if op else 'acento2' if s == '=' else 'blanco'
        if s == '+':
            c.pon(alta, 'detalle', (0, 0, -a / 2), PARADO, en=k)
            palabra(w, s, a * 0.36, 'blanco', k, (0, -W * 0.045, -a * 0.68), 'cuerpo', 0.008, 0.001)
            continue
        c.pon(t, rol, rot=PARADO, en=k)
        palabra(w, s, a * 0.36, 'blanco' if op else 'sobreacento' if s == '=' else 'detalle', k, (0, -W * 0.045, -a * 0.18), 'cuerpo', 0.008, 0.001)
    c.ancho, c.alto = W, H
    return c


def barra(w, alto, ancho=0.62, rol='acento', padre=None):
    c = Cosa(w, 'barra', padre)
    g = c.grupo('eje')
    c.pon(F.caja(ancho, ancho * 0.9, alto, 0.06), rol, en=g)
    c.ancho, c.alto = ancho, alto
    return c


def torta(w, fraccion, r=1.0, padre=None, alto=0.42):
    """Torta de porcentajes acostada: `p['parte']` es la porción que se separa."""
    c = Cosa(w, 'torta', padre)

    def sector(a0, a1, rr):
        n = max(3, int(64 * abs(a1 - a0) / (2 * PI)))
        return [(0.0, 0.0)] + [(rr * math.cos(a), rr * math.sin(a)) for a in np.linspace(a0, a1, n + 1)]
    ap = 2 * PI * fraccion
    m = -PI / 2
    c.pon(F.placa(sector(m + ap / 2 + 0.012, m + 2 * PI - ap / 2 - 0.012, r), alto, 0.035, 4), 'base', (0, 0, alto / 2))
    g = c.grupo('parte')
    c.pon(F.placa(sector(m - ap / 2 + 0.012, m + ap / 2 - 0.012, r), alto * 1.12, 0.035, 4), 'acento', (0, 0, alto * 0.56), en=g)
    c.ancho, c.alto = 2 * r, alto
    return c


def balanza(w, padre=None, ancho=2.6):
    c = Cosa(w, 'balanza', padre)
    c.pon(_torneado([(0.52, 0), (0.50, 0.07), (0.16, 0.14), (0.075, 0.25), (0.06, 1.5), (0.055, 1.86)]), 'metal')
    c.pon(F.esfera(0.12, 4), 'acento', (0, 0, 1.95))
    g = c.grupo('brazo', (0, 0, 1.80))
    a = ancho / 2 - 0.42
    c.pon(F.tubo([(-a, 0, 0.0), (-a * 0.5, 0, 0.09), (0, 0, 0.03), (a * 0.5, 0, 0.09), (a, 0, 0.0)], 0.045), 'metal', en=g)
    for s, n in ((-1, 'izq'), (1, 'der')):
        h = c.grupo(n, (s * a, 0, 0), g)
        for q in (0, 1, 2):
            f = q * 2 * PI / 3 + 0.5
            c.pon(F.tubo([(0, 0, 0), (0.38 * math.cos(f), 0.38 * math.sin(f), -0.85)], 0.010, suave=False), 'metal', en=h)
        c.pon(_torneado([(0.10, -0.98), (0.30, -0.95), (0.43, -0.86), (0.44, -0.84)]), 'acento' if s > 0 else 'plomo', en=h)
    c.ancho, c.alto = ancho, 2.05
    return c


# ---- avisos y mensajes ----
def burbuja(w, texto=None, lado='izq', rol='blanco', rol_texto='detalle', ancho=1.7, padre=None, alto=None):
    c = Cosa(w, 'burbuja', padre)
    W = ancho
    H = alto or (W * 0.42 if texto is None else W * (0.40 if len(texto) < 16 else 0.52))
    s = -1 if lado == 'izq' else 1
    g = c.grupo('eje', (0, 0, H / 2 + W * 0.07))
    r = min(H * 0.42, W * 0.17)
    c.pon(F.placa(F.rect_redondo(W, H, r, 10), W * 0.085, W * 0.028, 4), rol, rot=PARADO, en=g)
    c.pon(F.placa([(s * W * 0.40, -H * 0.18), (s * W * 0.16, -H * 0.46), (s * W * 0.43, -H * 0.5 - W * 0.085)], W * 0.075, W * 0.022, 3), rol, rot=PARADO, en=g)
    if texto is None:
        for i in range(3):
            c.pon(F.esfera(W * 0.052, 3), rol_texto, ((i - 1) * W * 0.19, -W * 0.05, 0), en=g, n=f'p{i}')
    else:
        parrafo(w, texto, W * 0.80, H * 0.56, rol_texto, g, (0, -W * 0.045, 0), 'cuerpo', W * 0.008, tope=W * 0.105)
    c.ancho, c.alto = W, H + W * 0.07
    return c


def campana(w, r=0.75, padre=None):
    c = Cosa(w, 'campana', padre)
    g = c.grupo('eje', (0, 0, r * 2.05))
    perfil = [(0.98, -1.62), (1.02, -1.56), (0.92, -1.44), (0.74, -1.18), (0.66, -0.80), (0.60, -0.45), (0.44, -0.16), (0.20, -0.02), (0.05, 0.0)]
    c.pon(F.torno([(0, -1.50 * r), (0.90 * r, -1.55 * r)] + [(a * r, z * r) for a, z in perfil] + [(0, 0)], 64, 40), 'oro', en=g)
    c.pon(F.esfera(r * 0.21, 4), 'detalle', (0, 0, -1.68 * r), en=g, n='badajo')
    c.pon(F.tubo([(r * 0.14 * math.cos(q), 0, r * 0.10 + r * 0.14 * math.sin(q)) for q in np.linspace(0, 2 * PI, 18, endpoint=False)], r * 0.045, True, 4), 'oro', en=g)
    c.ancho, c.alto = 2 * r, r * 2.3
    return c


def megafono(w, padre=None, largo=1.7):
    c = Cosa(w, 'megafono', padre)
    g = c.grupo('eje', (0, 0, 0.8))
    L_ = largo
    c.pon(F.torno([(0, 0), (0.15 * L_, 0), (0.17 * L_, 0.05 * L_), (0.17 * L_, 0.24 * L_), (0.19 * L_, 0.26 * L_), (0.25 * L_, 0.55 * L_), (0.42 * L_, 0.96 * L_), (0.44 * L_, 0.99 * L_), (0.42 * L_, 1.0 * L_), (0.24 * L_, 0.60 * L_), (0, 0.52 * L_)], 64, 38), 'cuerpo', rot=(0, PI / 2, 0), en=g, loc=(-L_ / 2, 0, 0))
    c.pon(F.torno([(0.418 * L_, 0.955 * L_), (0.455 * L_, 0.965 * L_), (0.46 * L_, 1.0 * L_), (0.43 * L_, 1.012 * L_)], 64, 60), 'blanco', rot=(0, PI / 2, 0), en=g, loc=(-L_ / 2, 0, 0))
    c.pon(F.caja(0.13 * L_, 0.13 * L_, 0.34 * L_, 0.04), 'detalle', (-0.30 * L_, 0, -0.44 * L_), (0, 0.18, 0), en=g)
    c.ancho, c.alto = L_, 0.8 + 0.46 * L_
    return c


def microfono(w, padre=None):
    c = Cosa(w, 'microfono', padre)
    c.pon(_torneado([(0.42, 0), (0.40, 0.06), (0.10, 0.11), (0.05, 0.2), (0.05, 0.75)]), 'metal')
    g = c.grupo('eje', (0, 0, 0.78))
    c.pon(F.tubo([(0.50 * math.cos(q), 0, 0.50 + 0.50 * math.sin(q)) for q in np.linspace(PI, 2 * PI, 12)] , 0.045), 'metal', en=g)
    pts = [(0.0, 0.18), (0.20, 0.20), (0.34, 0.32), (0.36, 0.50), (0.36, 0.86)]
    c.pon(_torneado([(0.05, 0.14), (0.24, 0.20), (0.35, 0.36), (0.36, 0.58), (0.36, 0.72)]), 'cuerpo', en=g)
    cab = F.esfera(0.36, 4)
    c.pon(cab, 'plomo', (0, 0, 0.98), esc=(1, 1, 1.0), en=g)
    for z in (0.80, 0.98, 1.14):
        r = math.sqrt(max(0.01, 0.36 ** 2 - (z - 0.98) ** 2)) + 0.006
        c.pon(F.tubo([(r * math.cos(q), r * math.sin(q), z) for q in np.linspace(0, 2 * PI, 28, endpoint=False)], 0.016, True, 4), 'metal', en=g)
    c.ancho, c.alto = 1.0, 2.15
    return c


# ---- símbolos ----
def tilde(w, r=0.7, padre=None, bien=True, disco=True):
    c = Cosa(w, 'tilde' if bien else 'cruz', padre)
    g = c.grupo('eje', (0, 0, r))
    if disco:
        c.pon(F.cilindro(r, r * 0.30, r * 0.07, 72), 'exito' if bien else 'rojo', (0, r * 0.15, 0), PARADO, en=g)
    k, y = r, -r * 0.20
    if bien:
        c.pon(F.tubo([(-0.40 * k, y, 0.00), (-0.10 * k, y, -0.30 * k), (0.44 * k, y, 0.32 * k)], 0.105 * k, suave=False), 'blanco', en=g)
        c.pon(F.esfera(0.105 * k, 3), 'blanco', (-0.10 * k, y, -0.30 * k), en=g)
    else:
        for s in (-1, 1):
            c.pon(F.tubo([(-0.32 * k, y, s * 0.32 * k), (0.32 * k, y, -s * 0.32 * k)], 0.105 * k, suave=False), 'blanco', en=g)
    c.ancho = c.alto = 2 * r
    return c


def candado(w, ancho=1.25, padre=None):
    c = Cosa(w, 'candado', padre)
    W, H = ancho, ancho * 0.92
    a = c.grupo('arco', (0, 0, H * 0.90))
    r = W * 0.29
    c.pon(F.tubo([(-r, 0, -W * 0.18), (-r, 0, W * 0.20)] + [(r * math.cos(q), 0, W * 0.24 + r * math.sin(q)) for q in np.linspace(PI, 0, 14)] + [(r, 0, W * 0.20), (r, 0, -W * 0.18)], W * 0.078, suave=False, seg=8), 'metal', en=a)
    c.pon(F.caja(W, W * 0.42, H, W * 0.13, 6), 'cuerpo')
    c.pon(F.cilindro(W * 0.115, 0.05, 0.01, 40), 'detalle', (0, -W * 0.205, H * 0.55), PARADO)
    c.pon(F.placa([(-W * 0.045, 0.02), (W * 0.045, 0.02), (W * 0.075, -W * 0.24), (-W * 0.075, -W * 0.24)], 0.05, 0.01), 'detalle', (0, -W * 0.2055, H * 0.55), PARADO)
    c.ancho, c.alto = W, H + W * 0.7
    return c


def llave(w, largo=1.6, padre=None):
    c = Cosa(w, 'llave', padre)
    g = c.grupo('eje', (0, 0, 0.45))
    k = largo
    c.pon(F.placa([F.circulo(0.21 * k, 48), F.circulo(0.11 * k, 40)], 0.10 * k, 0.03 * k, 4), 'oro', (-0.30 * k, 0, 0), PARADO, en=g)
    c.pon(F.caja(0.60 * k, 0.085 * k, 0.085 * k, 0.03 * k, base=False), 'oro', (0.18 * k, 0, 0), en=g)
    for x, h in ((0.34, 0.15), (0.45, 0.20)):
        c.pon(F.caja(0.07 * k, 0.075 * k, h * k, 0.015 * k), 'oro', (x * k, 0, -h * k), en=g)
    c.ancho, c.alto = k, 0.9
    return c


def lupa(w, r=0.62, padre=None):
    c = Cosa(w, 'lupa', padre)
    g = c.grupo('eje', (0, 0, r * 2.3))
    c.pon(F.tubo([(r * math.cos(q), 0, r * math.sin(q)) for q in np.linspace(0, 2 * PI, 40, endpoint=False)], r * 0.115, True, 8), 'metal', en=g)
    c.pon(F.cilindro(r * 0.96, 0.03, 0.012, 64), 'vidrio', (0, 0.015, 0), PARADO, en=g)
    d = Vector((0.62, 0, -0.78)).normalized()
    c.pon(F.tubo([tuple(d * r * 1.08), tuple(d * r * 1.35)], r * 0.10, suave=False), 'metal', en=g)
    c.pon(F.tubo([tuple(d * r * 1.32), tuple(d * r * 1.42), tuple(d * r * 2.35), tuple(d * r * 2.45)], r * 0.17, seg=8), 'cuerpo', en=g)
    c.ancho, c.alto = r * 2.6, r * 3.4
    return c


def pin(w, alto=1.7, padre=None):
    c = Cosa(w, 'pin', padre)
    k = alto
    c.pon(F.cilindro(0.30 * k, 0.03, 0.01, 48), 'detalle')
    g = c.grupo('eje', (0, 0, 0.03))
    c.pon(_torneado([(0.004, 0.0), (0.09 * k, 0.16 * k), (0.24 * k, 0.42 * k), (0.31 * k, 0.66 * k), (0.25 * k, 0.88 * k), (0.12 * k, 0.975 * k), (0.02, 0.995 * k)], 56, 36), 'cuerpo', en=g)
    c.pon(F.cilindro(0.135 * k, 0.05, 0.015, 48), 'blanco', (0, -0.275 * k, 0.665 * k), PARADO, en=g)
    c.ancho, c.alto = 0.62 * k, k
    return c


def flecha(w, largo=1.5, rol='acento', padre=None):
    """Flecha gruesa que apunta a +X."""
    c = Cosa(w, 'flecha', padre)
    g = c.grupo('eje', (0, 0, largo * 0.3))
    k = largo
    c.pon(F.placa([(-0.5 * k, 0.11 * k), (-0.5 * k, -0.11 * k), (0.06 * k, -0.11 * k), (0.06 * k, -0.28 * k), (0.5 * k, 0), (0.06 * k, 0.28 * k), (0.06 * k, 0.11 * k)], 0.20 * k, 0.045 * k, 4), rol, rot=PARADO, en=g)
    c.ancho, c.alto = k, 0.6 * k
    return c


# ---- compras y viajes ----
def bolsa(w, rol='acento', alto=1.15, padre=None, simbolo=None):
    c = Cosa(w, 'bolsa', padre)
    H, W, D = alto, alto * 0.80, alto * 0.42
    v = [(-W * 0.46, -D / 2, 0), (W * 0.46, -D / 2, 0), (W * 0.46, D / 2, 0), (-W * 0.46, D / 2, 0), (-W / 2, -D / 2, H), (W / 2, -D / 2, H), (W / 2, D / 2, H), (-W / 2, D / 2, H)]
    m = F.malla('bolsa', v, [(3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], False)
    o = c.pon(m, rol)
    for mod, kv in (('SOLIDIFY', dict(thickness=0.03)), ('BEVEL', dict(width=0.022, segments=3))):
        x = o.modifiers.new(mod, mod)
        for a, b in kv.items():
            setattr(x, a, b)
    for y in (-1, 1):
        c.pon(F.tubo([(-W * 0.20, 0, H - 0.05), (-W * 0.19, 0, H + 0.17), (0, 0, H + 0.30), (W * 0.19, 0, H + 0.17), (W * 0.20, 0, H - 0.05)], 0.022), 'detalle', (0, y * D * 0.42, 0))
    if simbolo:
        palabra(w, simbolo, H * 0.30, 'blanco', c.raiz, (0, -D / 2 - 0.02, H * 0.34), 'titulo', 0.02, 0.005)
    c.ancho, c.alto = W, H + 0.3
    return c


def caja_envio(w, lado=0.9, padre=None):
    c = Cosa(w, 'caja', padre)
    k = lado
    c.pon(F.caja(k, k * 0.82, k * 0.70, 0.03), 'carton')
    c.pon(F.caja(k * 0.17, k * 0.835, k * 0.712, 0.028), 'papel', (0, 0, -0.004))
    c.pon(F.caja(k * 0.36, 0.012, k * 0.22, 0.004, 2), 'blanco', (k * 0.26, -k * 0.415, k * 0.12))
    c.ancho, c.alto = k, k * 0.7
    return c


def valija(w, padre=None, alto=1.25):
    c = Cosa(w, 'valija', padre)
    H, W, D = alto, alto * 0.72, alto * 0.34
    c.pon(F.caja(W, D, H, 0.11, 5), 'cuerpo', (0, 0, 0.09))
    for x in np.linspace(-0.30, 0.30, 5):
        c.pon(F.caja(0.045, D + 0.02, H * 0.80, 0.02, 2), 'cuerpo', (x * W, 0, 0.09 + H * 0.10))
    for x in (-1, 1):
        c.pon(F.cilindro(0.075, 0.06, 0.015, 24), 'detalle', (x * W * 0.34 - 0.03, 0, 0.075), (0, PI / 2, 0))
        c.pon(F.tubo([(x * W * 0.20, 0.0, H), (x * W * 0.20, 0.0, H + 0.62)], 0.022, suave=False), 'metal')
    c.pon(F.caja(W * 0.52, 0.09, 0.075, 0.03), 'detalle', (0, 0, H + 0.60))
    c.ancho, c.alto = W, H + 0.68
    return c


def sombrilla(w, padre=None, alto=2.7, r=1.35):
    c = Cosa(w, 'sombrilla', padre)
    c.pon(F.tubo([(0, 0, 0), (0, 0, alto)], 0.035, suave=False), 'blanco')
    c.pon(_torneado([(0.32, 0), (0.30, 0.06), (0.05, 0.12)]), 'plomo')
    n, m = 8, 8
    for i in range(n):
        verts, caras = [], []
        for j in range(m + 1):
            q = j / m
            rr, z = r * math.sin(q * 1.18) / math.sin(1.18), alto - 0.62 * r * (1 - math.cos(q * 1.18)) / (1 - math.cos(1.18))
            for h in range(7):
                a = 2 * PI * (i + h / 6) / n
                baja = 0.045 * r * q * q * math.sin(PI * h / 6)
                verts.append((rr * math.cos(a), rr * math.sin(a), z + baja))
        for j in range(m):
            for h in range(6):
                k = j * 7 + h
                caras.append((k, k + 7, k + 8, k + 1))
        o = c.pon(F.malla('gajo', verts, caras, True, 60), 'acento' if i % 2 == 0 else 'blanco')
        x = o.modifiers.new('s', 'SOLIDIFY')
        x.thickness = 0.03
    c.pon(F.esfera(0.06, 3), 'acento', (0, 0, alto + 0.03))
    c.ancho, c.alto = 2 * r, alto
    return c


def reposera(w, padre=None):
    c = Cosa(w, 'reposera', padre)
    for i in range(6):
        c.pon(F.caja(0.78, 0.17, 0.05, 0.02, 3), 'acento' if i % 2 == 0 else 'blanco', (0, -0.55 + i * 0.19, 0.30))
    for i in range(5):
        q = 0.98
        c.pon(F.caja(0.78, 0.17, 0.05, 0.02, 3), 'acento' if i % 2 == 0 else 'blanco', (0, 0.58 + i * 0.185 * math.cos(q), 0.38 + i * 0.185 * math.sin(q)), (q, 0, 0))
    for x in (-1, 1):
        c.pon(F.tubo([(x * 0.41, -0.62, 0.29), (x * 0.41, 0.52, 0.29), (x * 0.41, 1.06, 1.08)], 0.030, suave=False), 'madera')
        for y in (-0.45, 0.42):
            c.pon(F.tubo([(x * 0.41, y, 0.29), (x * 0.41, y, 0.0)], 0.028, suave=False), 'madera')
    c.ancho, c.alto = 0.9, 1.15
    return c


# ---- taller ----
def jarron(w, rol='barro', alto=0.8, padre=None, forma=0):
    c = Cosa(w, 'jarron', padre)
    k = alto
    p = [[(0.20, 0), (0.24, 0.04), (0.40, 0.34), (0.36, 0.62), (0.17, 0.82), (0.16, 0.92), (0.22, 1.0)], [(0.22, 0), (0.30, 0.10), (0.33, 0.40), (0.30, 0.72), (0.31, 0.98), (0.33, 1.0)], [(0.16, 0), (0.20, 0.05), (0.46, 0.45), (0.44, 0.60), (0.24, 0.78), (0.26, 1.0)]][forma % 3]
    c.pon(_torneado([(r * k, z * k) for r, z in p], 56, 34), rol)
    c.ancho, c.alto = 0.85 * k, k
    return c


def torno_alfarero(w, padre=None):
    c = Cosa(w, 'torno', padre)
    c.pon(F.cilindro(0.52, 0.42, 0.05, 56), 'base')
    c.pon(F.cilindro(0.30, 0.08, 0.02, 48), 'detalle', (0, 0, 0.42))
    g = c.grupo('giro', (0, 0, 0.50))
    c.pon(F.cilindro(0.42, 0.045, 0.015, 56), 'metal', en=g)
    j = _torneado([(0.17, 0), (0.22, 0.03), (0.33, 0.24), (0.29, 0.44), (0.16, 0.58), (0.19, 0.68)], 56, 34)
    for v in j.vertices:
        a = math.atan2(v.co.y, v.co.x)
        v.co.x *= 1 + 0.018 * math.sin(a * 2 + v.co.z * 9)
    j.update()
    c.pon(j, 'barro', (0, 0, 0.045), en=g)
    c.ancho, c.alto = 1.05, 1.25
    return c


def atril(w, padre=None, alto=1.9):
    c = Cosa(w, 'atril', padre)
    H = alto
    for x in (-1, 1):
        c.pon(F.tubo([(x * 0.46, -0.08, 0), (x * 0.05, 0.05, H)], 0.032, suave=False), 'madera')
    c.pon(F.tubo([(0, 0.55, 0), (0, 0.06, H * 0.96)], 0.030, suave=False), 'madera')
    c.pon(F.caja(0.95, 0.12, 0.05, 0.015), 'madera', (0, -0.06, H * 0.34))
    c.pon(F.placa(F.rect_redondo(0.95, 0.78, 0.02), 0.05, 0.01), 'blanco', (0, -0.045, H * 0.62), (PI / 2 - 0.07, 0, 0), n='tela')
    for x, z, r, rol in ((-0.18, 0.08, 0.17, 'acento'), (0.16, -0.06, 0.20, 'ropa4'), (0.10, 0.20, 0.10, 'ropa3')):
        c.pon(F.cilindro(r, 0.012, 0.004, 40), rol, (x, -0.072 + z * 0.07, H * 0.62 + z), (PI / 2 - 0.07, 0, 0))
    c.ancho, c.alto = 1.0, H
    return c


# ---- decorado ----
def planta(w, alto=1.4, padre=None, maceta='acento', hojas=9, tipo='costilla'):
    c = Cosa(w, 'planta', padre)
    k = alto
    r = 0.24 * k
    c.pon(F.torno([(0, 0), (r * 0.72, 0), (r * 0.76, 0.02), (r, 0.30 * k), (r * 1.06, 0.30 * k), (r * 1.06, 0.36 * k), (r * 0.94, 0.36 * k), (r * 0.90, 0.31 * k), (0, 0.31 * k)], 48, 35), maceta)
    c.pon(F.cilindro(r * 0.9, 0.02, 0.005, 40), 'tierra', (0, 0, 0.31 * k))
    q = c.ctx.rnd
    for i in range(hojas):
        a = i * 2.399 + q.uniform(-0.2, 0.2)
        sube = 0.60 + 0.34 * q.random() + (0.12 if i < 3 else 0)
        abre = (0.16 + 0.30 * (i / hojas)) * k
        L_ = sube * k * 0.72
        n = 12
        verts, caras = [], []
        for j in range(n + 1):
            u = j / n
            an = 0.105 * k * math.sin(PI * min(1, u * 1.02) ** 0.72) * (1 if tipo == 'costilla' else 0.45)
            y = abre * (u ** 1.7) * 1.3
            z = L_ * math.sin(u * 1.35) / math.sin(1.35) * (1 - 0.10 * u ** 4)
            for s in (-1, 0, 1):
                verts.append((s * an, y + abs(s) * an * 0.10, z - abs(s) * an * 0.28))
        for j in range(n):
            for s in range(2):
                b = j * 3 + s
                caras.append((b, b + 1, b + 4, b + 3))
        o = c.pon(F.malla('hoja', verts, caras), 'verde', (0, 0, 0.31 * k), (0, 0, a))
        x = o.modifiers.new('s', 'SOLIDIFY')
        x.thickness = 0.012 * k
    c.ancho, c.alto = 0.9 * k, 1.05 * k
    return c


def lampara_pie(w, alto=2.5, padre=None):
    c = Cosa(w, 'lampara', padre)
    c.pon(F.cilindro(0.26, 0.05, 0.02, 48), 'detalle')
    c.pon(F.tubo([(0, 0, 0.03), (0, 0, alto - 0.3)], 0.022, suave=False), 'detalle')
    c.pon(F.torno([(0.20, 0.46), (0.215, 0.46), (0.36, 0.0), (0.345, 0.0)], 56, 60), 'papel', (0, 0, alto - 0.42))
    c.pon(F.esfera(0.10, 3), 'luzcalida', (0, 0, alto - 0.24))
    c.ancho, c.alto = 0.72, alto
    return c


def nube(w, ancho=1.6, padre=None, semilla=0):
    c = Cosa(w, 'nube', padre)
    import random
    q = random.Random(semilla)
    k = ancho
    for x, z, r in ((-0.33, 0.13, 0.15), (-0.13, 0.21, 0.22), (0.13, 0.19, 0.20), (0.34, 0.12, 0.14), (0.0, 0.10, 0.16)):
        c.pon(F.esfera(1.0, 4), 'nube', (x * k, q.uniform(-0.03, 0.03) * k, z * k), esc=(r * k, r * k * 0.8, r * k))
    c.ancho, c.alto = k, 0.45 * k
    return c


def cuadro(w, ancho=0.9, alto=1.1, padre=None, ruta=None, rol='acento'):
    c = Cosa(w, 'cuadro', padre)
    c.pon(F.placa([F.rect_redondo(ancho, alto, 0.02), F.rect_redondo(ancho - 0.12, alto - 0.12, 0.01)], 0.07, 0.012), 'madera', (0, 0, alto / 2), PARADO)
    if ruta:
        w.impreso(ancho - 0.10, alto - 0.10, 0.0, ruta, c.raiz, (0, 0.005, alto / 2))
    else:
        c.pon(F.placa(F.rect_redondo(ancho - 0.1, alto - 0.1, 0.01), 0.02, 0.002, 1), 'blanco', (0, 0.01, alto / 2), PARADO)
        c.pon(F.cilindro(ancho * 0.25, 0.015, 0.004, 48), rol, (0, -0.002, alto * 0.56), PARADO)
    c.ancho, c.alto = ancho, alto
    return c


def avion(w, largo=0.9, padre=None):
    """Avión de papel que apunta a +X."""
    c = Cosa(w, 'avion', padre)
    g = c.grupo('eje')
    k = largo
    v = [(0.5 * k, 0, 0), (-0.45 * k, 0.36 * k, 0.05 * k), (-0.42 * k, 0.05 * k, 0), (-0.42 * k, -0.05 * k, 0), (-0.45 * k, -0.36 * k, 0.05 * k), (-0.36 * k, 0, -0.17 * k)]
    o = c.pon(F.malla('avion', v, [(0, 1, 2), (0, 2, 5), (0, 5, 3), (0, 3, 4)], False), 'blanco', en=g)
    x = o.modifiers.new('s', 'SOLIDIFY')
    x.thickness = 0.012 * k
    c.ancho, c.alto = k, 0.3 * k
    return c


def puerta(w, padre=None, ancho=1.25, alto=2.35):
    c = Cosa(w, 'puerta', padre)
    W, H = ancho, alto
    c.pon(F.placa([[(-W / 2 - 0.13, 0), (W / 2 + 0.13, 0), (W / 2 + 0.13, H + 0.13), (-W / 2 - 0.13, H + 0.13)], [(-W / 2, 0.012), (W / 2, 0.012), (W / 2, H), (-W / 2, H)]], 0.24, 0.02), 'blanco', rot=PARADO)
    c.p['luz'] = w.farol(F.plano(W, H, 0), 'umbral', c.raiz, (0, 0.10, H / 2))
    g = c.grupo('hoja', (-W / 2 + 0.01, -0.03, 0))
    c.pon(F.placa(F.rect_redondo(W - 0.03, H - 0.03, 0.02), 0.075, 0.012), 'acento', (W / 2, 0, H / 2), PARADO, en=g)
    for z in (0.27, 0.72):
        c.pon(F.placa([F.rect_redondo(W * 0.66, H * 0.34, 0.03), F.rect_redondo(W * 0.58, H * 0.305, 0.02)], 0.10, 0.015), 'acento', (W / 2, 0, H * z), PARADO, en=g)
    c.pon(F.esfera(0.062, 4), 'oro', (W * 0.88, -0.10, H * 0.47), en=g)
    c.ancho, c.alto = W + 0.26, H + 0.13
    return c


def cohete(w, alto=2.0, padre=None):
    c = Cosa(w, 'cohete', padre)
    k = alto
    g = c.grupo('eje')
    c.pon(_torneado([(0.13 * k, 0.10 * k), (0.19 * k, 0.24 * k), (0.21 * k, 0.45 * k), (0.17 * k, 0.70 * k), (0.08 * k, 0.90 * k), (0.01, 1.0 * k)], 56, 40), 'blanco', en=g)
    c.pon(_torneado([(0.172 * k, 0.70 * k), (0.12 * k, 0.83 * k), (0.06 * k, 0.94 * k), (0.012, 1.012 * k)], 56, 24), 'cuerpo', en=g)
    c.pon(F.torno([(0.10 * k, 0.03 * k), (0.14 * k, 0.03 * k), (0.135 * k, 0.12 * k), (0.10 * k, 0.12 * k)], 48, 40), 'detalle', en=g)
    c.pon(F.cilindro(0.085 * k, 0.05 * k, 0.012 * k, 48), 'metal', (0, -0.18 * k, 0.55 * k), PARADO, en=g)
    c.pon(F.cilindro(0.062 * k, 0.05 * k, 0.012 * k, 48), 'ropa3', (0, -0.186 * k, 0.55 * k), PARADO, en=g)
    aleta = F.placa([(0, 0), (0.17 * k, -0.17 * k), (0.17 * k, -0.02 * k), (0, 0.22 * k)], 0.05 * k, 0.018 * k, 3)
    for i in range(3):
        a = PI / 2 + i * 2 * PI / 3 + PI / 6
        o = c.pon(aleta, 'cuerpo', en=g)
        o.matrix_local = Matrix.Rotation(a, 4, 'Z') @ Matrix.Translation((0.17 * k, 0, 0.20 * k)) @ Matrix.Rotation(PI / 2, 4, 'X')
    c.ancho, c.alto = 0.75 * k, k
    return c
