import io
import math
import unicodedata

import bpy
import uharfbuzz as hb
from fontTools.ttLib import TTFont

from . import formas as F

"""Tipografía en volumen: cada letra es un objeto con el origen abajo al centro, así cada una puede caer, girar o saltar."""

CONECTORES = {'de', 'del', 'el', 'la', 'los', 'las', 'un', 'una', 'y', 'o', 'que', 'tu', 'su', 'en', 'a', 'al', 'con', 'sin', 'por', 'para', 'no', 'se', 'te', 'es', 'si',
              'the', 'a', 'an', 'of', 'to', 'in', 'on', 'your', 'and', 'or', 'is', 'for', 'with', 'it', 'you'}


class Tipo:
    """Una fuente de la marca con sus medidas (avances y kerning reales) en unidades de Blender a tamaño 1."""

    def __init__(self, ctx, rol):
        self.ctx, self.rol = ctx, rol
        self.vf = ctx.fuente(rol)
        f = TTFont(ctx.conf['fuentes'][rol])
        f.flavor = None
        b = io.BytesIO()
        f.save(b)
        self.cara = hb.Face(b.getvalue())
        self.hb = hb.Font(self.cara)
        self.mapa = f.getBestCmap()
        self.mallas = {}
        h = self._cruda('H', 0, 0, 0)
        zs = [v.co.y for v in h.vertices]
        ext = self.hb.get_glyph_extents(self.hb.get_nominal_glyph(ord('H')))
        self.k = (max(zs) - min(zs)) / abs(ext.height)
        self.alto_h = abs(ext.height) * self.k

    def _cruda(self, ch, extr, bisel, seg):
        c = bpy.data.curves.new('letra', 'FONT')
        c.font = self.vf
        c.body = ch
        c.size = 1
        c.extrude = extr
        c.bevel_depth = bisel
        c.bevel_resolution = seg
        c.offset = -bisel * 0.6
        c.resolution_u = 10
        return F._de_curva(c, 32)

    def malla(self, ch, extr, bisel, seg=3):
        k = (ch, round(extr, 4), round(bisel, 4), seg)
        if k not in self.mallas:
            m = self._cruda(ch, max(0.0, extr - bisel), bisel, seg)
            xs = [v.co.x for v in m.vertices]
            cx = (min(xs) + max(xs)) / 2 if xs else 0.0
            for v in m.vertices:
                v.co.x -= cx
            m['cx'] = cx
            m['ancho'] = (max(xs) - min(xs)) if xs else 0.0
            self.mallas[k] = m
        return self.mallas[k]

    def medir(self, texto, tracking=0.0):
        """[(carácter, x del origen)], ancho total. A tamaño 1."""
        b = hb.Buffer()
        b.add_str(texto)
        b.guess_segment_properties()
        hb.shape(self.hb, b, {'kern': True, 'liga': False, 'clig': False})
        x, out = 0.0, []
        for info, pos in zip(b.glyph_infos, b.glyph_positions):
            out.append((texto[info.cluster], x + pos.x_offset * self.k))
            x += pos.x_advance * self.k + tracking
        return out, max(0.0, x - tracking)

    def tiene(self, ch):
        return ord(ch) in self.mapa


def tipo(ctx, rol='titulo'):
    d = ctx.__dict__.setdefault('_tipos', {})
    if rol not in d:
        d[rol] = Tipo(ctx, rol)
    return d[rol]


def normal(p):
    return ''.join(c for c in unicodedata.normalize('NFD', p.lower()) if c.isalnum())


def con_tilde(s):
    return any(c in 'ÁÉÍÓÚÑÜ' for c in s)


def partir(ctx, texto, ancho, alto, rol='titulo', ratio=1.9, aire=0.2, tracking=-0.01, max_lineas=5):
    """El corte de líneas que más llena la caja: cada línea va al ancho completo, con un tope de desproporción."""
    tp = tipo(ctx, rol)
    ps = texto.split()
    n = len(ps)
    anchos = {}

    def w(a, b):
        if (a, b) not in anchos:
            anchos[(a, b)] = max(1e-3, tp.medir(' '.join(ps[a:b]), tracking)[1])
        return anchos[(a, b)]

    mejor = None
    for masc in range(1 << (n - 1)):
        cortes = [0] + [i + 1 for i in range(n - 1) if masc >> i & 1] + [n]
        lineas = list(zip(cortes, cortes[1:]))
        if len(lineas) > max_lineas:
            continue
        ws = [w(a, b) for a, b in lineas]
        tam = [ancho / x for x in ws]
        chico = min(tam)
        tam = [min(x, chico * ratio) for x in tam]
        h = sum(x * tp.alto_h for x in tam) + aire * tp.alto_h * sum(tam[1:])
        h += sum(0.2 * tp.alto_h * tam[k] for k, (a, b) in enumerate(lineas) if k and con_tilde(' '.join(ps[a:b])))
        k = min(1.0, alto / h)
        tam = [x * k for x in tam]
        area = sum(x * y * tp.alto_h * y for x, y in zip(ws, tam))
        for a, b in lineas[:-1]:
            if normal(ps[b - 1]) in CONECTORES:
                area *= 0.86
            if ps[b] == '%':
                area *= 0.2
        for a, b in lineas:
            if len(''.join(ps[a:b])) <= 2:
                area *= 0.7
        # Una letra mínima ilegible pesa más que un bloque lleno.
        area *= min(1.0, (min(tam) / max(tam)) * 1.6)
        if mejor is None or area > mejor[0]:
            mejor = (area, lineas, tam)
    _, lineas, tam = mejor
    return [(' '.join(ps[a:b]), t) for (a, b), t in zip(lineas, tam)]


def destacadas(texto, pedida=None):
    """Qué palabras van en color: las pedidas (una o varias seguidas) o la más larga con contenido (la última si empatan)."""
    ps = [normal(p) for p in texto.split()]
    q = [normal(p) for p in (pedida or '').split()]
    for i in range(len(ps) - len(q) + 1 if q else 0):
        if ps[i:i + len(q)] == q:
            return set(range(i, i + len(q)))
    con = [i for i, p in enumerate(ps) if p not in CONECTORES and len(p) >= 3]
    if not con or len(ps) < 2:
        return set()
    m = max(len(ps[i]) for i in con)
    return {[i for i in con if len(ps[i]) >= m - 1][-1]}


class Letra:
    __slots__ = ('o', 'x', 'z', 'tam', 'linea', 'i', 'palabra', 'acento', 'ancho', 'ch')


class Bloque:
    """Título parado, mirando a -Y, con el pie en z=0 y centrado en x=0. `letras` en orden de lectura."""

    def __init__(self):
        self.letras, self.lineas = [], []
        self.ancho = self.alto = 0.0
        self.raiz = None


def bloque(ctx, texto, ancho, alto, mat, mat_acento=None, rol='titulo', mayus=False, extr=0.16, bisel=0.012, seg=3, ratio=1.9, aire=0.2,
           tracking=-0.01, destacar=None, alinear='centro', padre=None, max_lineas=5, extr_abs=None):
    """`extr` es el medio espesor relativo al tamaño de la letra; `extr_abs` lo fija igual para todas las líneas."""
    if mayus:
        texto = texto.upper()
    tp = tipo(ctx, rol)
    b = Bloque()
    b.raiz = ctx.vacio('titulo', padre)
    lineas = partir(ctx, texto, ancho, alto, rol, ratio, aire, tracking, max_lineas)
    fuertes = destacadas(texto, destacar) if mat_acento is not None else set()
    z, filas, van = 0.0, [], 0
    for k in range(len(lineas) - 1, -1, -1):
        s, tam = lineas[k]
        filas.append((k, s, tam, z))
        arriba = tam * tp.alto_h * (1.0 + (0.2 if con_tilde(s) or not mayus else 0.0))
        z += arriba + aire * tp.alto_h * tam
    b.alto = max(f[3] + f[2] * tp.alto_h for f in filas)
    for k, s, tam, z in sorted(filas):
        pos, w = tp.medir(s, tracking)
        w *= tam
        b.ancho = max(b.ancho, w)
        x0 = -w / 2 if alinear == 'centro' else -ancho / 2
        b.lineas.append({'texto': s, 'tam': tam, 'z': z, 'ancho': w})
        p = s.split(' ')
        # El signo pegado a la palabra fuerte no es parte de ella: una coma en color parece un error.
        nucleo = [[j for j, ch in enumerate(q) if ch.isalnum() or ch == '%'] or [0] for q in p]
        palabra, desde = 0, 0
        for j, (ch, x) in enumerate(pos):
            if ch == ' ':
                palabra, desde = palabra + 1, j + 1
                continue
            e = (extr_abs / tam) if extr_abs else extr
            m = tp.malla(ch, e, min(bisel, e * 0.9), seg)
            es = van + palabra in fuertes and nucleo[palabra][0] <= j - desde <= nucleo[palabra][-1]
            o = ctx.objeto(f'l{k}-{j}', m, None, b.raiz)
            if len(m.materials) == 0:
                m.materials.append(None)
            o.material_slots[0].link = 'OBJECT'
            o.material_slots[0].material = mat_acento if es else mat
            o.rotation_euler = (math.pi / 2, 0, 0)
            o.scale = (tam,) * 3
            l = Letra()
            l.o, l.tam, l.linea, l.palabra, l.acento, l.ch = o, tam, k, palabra, es, ch
            l.x, l.z, l.ancho = x0 + (x + m['cx']) * tam, z, m['ancho'] * tam
            l.i = len(b.letras)
            o.location = (l.x, 0, l.z)
            b.letras.append(l)
        van += len(p)
    return b
