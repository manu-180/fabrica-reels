import hashlib
import io
import json
import math
import os
import re
import tempfile

from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import color as C

"""Las pantallas y los impresos que aparecen en escena, dibujados con la tipografía y los colores de la marca."""

SS = 2
_ttf = {}


def _fuente(ruta, tam):
    if ruta not in _ttf:
        f = TTFont(ruta)
        f.flavor = None
        b = io.BytesIO()
        f.save(b)
        _ttf[ruta] = b.getvalue()
    return ImageFont.truetype(io.BytesIO(_ttf[ruta]), tam)


def hexa(c):
    return '#%02X%02X%02X' % tuple(int(round(max(0, min(255, v)))) for v in c)


def mix(a, b, k):
    x, y = C.rgb8(a), C.rgb8(b)
    return hexa([p + (q - p) * k for p, q in zip(x, y)])


def encima(c):
    """Negro o blanco, el que se lee sobre ese color."""
    return '#FFFFFF' if C.contraste(c, '#FFFFFF') >= 2.9 or C.contraste(c, '#FFFFFF') > C.contraste(c, '#121212') else '#121417'


class Lienzo:
    def __init__(self, ctx, w, h, fondo='#FFFFFF'):
        self.ctx, self.w, self.h = ctx, w, h
        self.im = Image.new('RGBA', (w * SS, h * SS), fondo)
        self.d = ImageDraw.Draw(self.im)
        self._f = {}

    def f(self, rol, tam):
        k = (rol, round(tam, 1))
        if k not in self._f:
            fs = self.ctx.conf['fuentes']
            self._f[k] = _fuente(fs.get(rol) or fs['cuerpo'], int(round(tam * SS)))
        return self._f[k]

    def ancho(self, s, rol, tam):
        return self.f(rol, tam).getlength(s) / SS

    def caja(self, x, y, w, h, r=0, color='#000', borde=None, grosor=2):
        self.d.rounded_rectangle([x * SS, y * SS, (x + w) * SS, (y + h) * SS], r * SS, fill=color, outline=borde, width=int(grosor * SS) if borde else 1)

    def circulo(self, x, y, r, color, borde=None, grosor=2):
        self.d.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], fill=color, outline=borde, width=int(grosor * SS) if borde else 1)

    def linea(self, pts, color, grosor=4):
        p = [(x * SS, y * SS) for x, y in pts]
        self.d.line(p, fill=color, width=int(grosor * SS), joint='curve')
        r = grosor * SS / 2
        for x, y in (p[0], p[-1]):
            self.d.ellipse([x - r, y - r, x + r, y + r], fill=color)

    def sombra(self, x, y, w, h, r, fuerza=40, difumina=18, baja=8):
        s = Image.new('RGBA', self.im.size, (0, 0, 0, 0))
        ImageDraw.Draw(s).rounded_rectangle([x * SS, (y + baja) * SS, (x + w) * SS, (y + h + baja) * SS], r * SS, fill=(0, 0, 0, fuerza))
        self.im.alpha_composite(s.filter(ImageFilter.GaussianBlur(difumina * SS / 2)))
        self.d = ImageDraw.Draw(self.im)

    def partir(self, s, rol, tam, max_w):
        out, actual = [], ''
        for p in s.split():
            q = (actual + ' ' + p).strip()
            if actual and self.ancho(q, rol, tam) > max_w:
                out.append(actual)
                actual = p
            else:
                actual = q
        return out + ([actual] if actual else [])

    def texto(self, x, y, s, tam, color, rol='cuerpo', max_w=None, lineas=1, inter=1.16, ancla='l', piso=0.6):
        """Escribe desde arriba; si no entra en `lineas`, achica hasta `piso`. Devuelve la y de abajo."""
        t = tam
        ls = [s]
        if max_w:
            while True:
                ls = self.partir(s, rol, t, max_w)
                if (len(ls) <= lineas and max(self.ancho(q, rol, t) for q in ls) <= max_w) or t <= tam * piso:
                    break
                t *= 0.96
            ls = ls[:lineas]
        for q in ls:
            px = x if ancla == 'l' else x - self.ancho(q, rol, t) / (2 if ancla == 'm' else 1)
            self.d.text((px * SS, y * SS), q, font=self.f(rol, t), fill=color)
            y += t * inter
        return y

    def degradado(self, x, y, w, h, r, a, b, angulo=60):
        W, H = int(w * SS), int(h * SS)
        g = Image.new('L', (256, 256))
        ca, sa = math.cos(math.radians(angulo)), math.sin(math.radians(angulo))
        tope = abs(ca) + abs(sa)
        g.putdata([int(255 * max(0, min(1, ((i % 256) / 255 * ca + (i // 256) / 255 * sa) / tope))) for i in range(65536)])
        g = g.resize((W, H), Image.BILINEAR)
        capa = Image.composite(Image.new('RGBA', (W, H), b), Image.new('RGBA', (W, H), a), g)
        m = Image.new('L', (W, H), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, W, H], r * SS, fill=255)
        self.im.paste(capa, (int(x * SS), int(y * SS)), m)
        self.d = ImageDraw.Draw(self.im)

    def guardar(self, *clave):
        d = os.path.join(tempfile.gettempdir(), 'cine-pantallas')
        os.makedirs(d, exist_ok=True)
        n = hashlib.sha1((json.dumps(clave, ensure_ascii=False, sort_keys=True) + json.dumps(self.ctx.conf['paleta'], sort_keys=True)).encode()).hexdigest()[:16]
        ruta = os.path.join(d, n + '.png')
        self.im.convert('RGB').resize((self.w, self.h), Image.LANCZOS).save(ruta, compress_level=1)
        return ruta


CEL = (780, 1640)
TXT = {
    'es': {'buscar': 'Buscar', 'cargando': 'Cargando', 'mensaje': 'Mensaje', 'abierto': 'ABIERTO', 'cerrado': 'CERRADO', 'escribir': 'Escribinos', 'total': 'Total', 'dias': 'LMMJVSD', 'online': 'en línea', 'hoy': 'Hoy', 'ver': 'Ver más', 'nuevo': 'Mensaje nuevo', 'ahora': 'ahora', 'negocio': 'Tu negocio', 'libre': 'Libre', 'reservado': 'Reservado', 'cuenta': 'La cuenta'},
    'en': {'buscar': 'Search', 'cargando': 'Loading', 'mensaje': 'Message', 'abierto': 'OPEN', 'cerrado': 'CLOSED', 'escribir': 'Text us', 'total': 'Total', 'dias': 'MTWTFSS', 'online': 'online', 'hoy': 'Today', 'ver': 'See more', 'nuevo': 'New message', 'ahora': 'now', 'negocio': 'Your business', 'libre': 'Open', 'reservado': 'Booked', 'cuenta': 'The math'},
}


def t(ctx, k):
    return TXT['en' if str(ctx.conf.get('idioma', 'es')).startswith('en') else 'es'][k]


def _claros(ctx):
    p = ctx.conf['paleta']
    ac = p['acento']
    tinta = p['tinta'] if C.luminancia(p['tinta']) < 0.2 else p['fondo'] if C.luminancia(p['fondo']) < 0.2 else '#17181C'
    return dict(ac=ac, sobre=encima(ac), tinta=tinta, tenue=mix(tinta, '#FFFFFF', 0.45), linea=mix(tinta, '#FFFFFF', 0.88), suave=mix(tinta, '#FFFFFF', 0.94), papel='#FFFFFF')


def _barra_estado(l, k, hora='21:47'):
    l.texto(66, 34, hora, 34, k['tinta'], 'cuerpo')
    x = l.w - 66
    l.caja(x - 50, 42, 44, 22, 7, None, borde=k['tinta'], grosor=2.5)
    l.caja(x - 45, 47, 28, 12, 3, k['tinta'])
    for i in range(4):
        l.caja(x - 104 + i * 11, 62 - (i + 1) * 5, 7, (i + 1) * 5, 2, k['tinta'])


def _candadito(l, x, y, c, abierto=False):
    l.d.arc([(x - 8) * SS, (y - 17) * SS, (x + 8) * SS, (y + 3) * SS], 180, 360 if not abierto else 300, fill=c, width=int(4 * SS))
    l.caja(x - 12, y - 6, 24, 19, 5, c)


def _barra_url(l, k, y, dominio, avance=None, seguro=True):
    l.caja(40, y, l.w - 80, 78, 39, k['suave'])
    _candadito(l, 88, y + 39, k['tinta'] if seguro else '#E0483C', not seguro)
    l.texto(116, y + 19, dominio, 34, k['tinta'], 'cuerpo', max_w=l.w - 220)
    if avance is not None:
        l.caja(40, y + 94, l.w - 80, 7, 3.5, k['linea'])
        l.caja(40, y + 94, (l.w - 80) * avance, 7, 3.5, k['ac'])


def web_lenta(ctx, dominio='tunegocio.com', avance=0.28):
    k = _claros(ctx)
    l = Lienzo(ctx, *CEL)
    _barra_estado(l, k)
    _barra_url(l, k, 110, dominio, avance)
    g = k['linea']
    l.caja(40, 262, l.w - 80, 430, 30, k['suave'])
    for y, w in ((740, 0.86), (800, 0.62)):
        l.caja(40, y, (l.w - 80) * w, 38, 19, g)
    for y in (900, 1200):
        l.caja(40, y, 336, 260, 26, k['suave'])
        l.caja(404, y, 336, 260, 26, k['suave'])
    return l.guardar('web_lenta', dominio, avance)


def _foto(l, x, y, w, h, r, k, n):
    """Una foto de producto inventada: fondo suave, mesa y objetos simples."""
    a = mix(k['ac'], '#FFFFFF', 0.55 if n % 2 == 0 else 0.76)
    l.degradado(x, y, w, h, r, a, mix(k['ac'], '#FFFFFF', 0.2 if n % 2 == 0 else 0.5), 70)
    b, o = mix(k['tinta'], k['ac'], 0.25), mix(k['ac'], '#FFFFFF', 0.85)
    cx, m = x + w / 2, min(w, h)
    l.d.pieslice([(cx - m * 0.36) * SS, (y + h - m * 0.20) * SS, (cx + m * 0.36) * SS, (y + h - m * 0.02) * SS], 0, 360, fill=mix(k['tinta'], k['ac'], 0.6))
    if n % 3 == 0:
        l.caja(cx - m * 0.17, y + h - m * 0.58, m * 0.34, m * 0.47, m * 0.07, o)
        l.caja(cx - m * 0.08, y + h - m * 0.70, m * 0.16, m * 0.14, m * 0.03, b)
        l.caja(cx - m * 0.17, y + h - m * 0.42, m * 0.34, m * 0.13, 0, k['ac'])
    elif n % 3 == 1:
        l.circulo(cx, y + h - m * 0.34, m * 0.22, o)
        l.circulo(cx, y + h - m * 0.34, m * 0.12, k['ac'])
    else:
        l.caja(cx - m * 0.25, y + h - m * 0.33, m * 0.50, m * 0.22, m * 0.05, b)
        l.caja(cx - m * 0.19, y + h - m * 0.50, m * 0.38, m * 0.20, m * 0.05, o)


def web_lista(ctx, dominio='tunegocio.com', titulo=None, boton=None):
    k = _claros(ctx)
    titulo = titulo or t(ctx, 'negocio')
    l = Lienzo(ctx, *CEL)
    _barra_estado(l, k)
    _barra_url(l, k, 110, dominio)
    _foto(l, 40, 232, l.w - 80, 560, 36, k, 0)
    y = l.texto(44, 830, titulo, 88, k['tinta'], 'titulo', max_w=l.w - 88, lineas=2, inter=1.04)
    y = max(y + 24, 960)
    l.caja(40, y, 430, 104, 52, k['ac'])
    l.texto(255, y + 29, boton or t(ctx, 'escribir'), 40, k['sobre'], 'cuerpo', ancla='m')
    y += 152
    for i in (0, 1):
        x = 40 + i * 364
        _foto(l, x, y, 336, 260, 28, k, i + 1)
        l.caja(x, y + 284, 230, 24, 12, k['linea'])
        l.caja(x, y + 322, 150, 20, 10, k['suave'])
    return l.guardar('web_lista', dominio, titulo, boton)


def web_compu(ctx, dominio='tunegocio.com', titulo=None, lista=True, w=1360, h=842):
    k = _claros(ctx)
    titulo = titulo or t(ctx, 'negocio')
    l = Lienzo(ctx, w, h)
    l.caja(0, 0, w, 84, 0, k['suave'])
    for i in range(3):
        l.circulo(38 + i * 34, 42, 10, k['linea'])
    l.caja(190, 18, w - 380, 48, 24, '#FFFFFF')
    _candadito(l, 226, 44, k['tinta'])
    l.texto(250, 27, dominio, 25, k['tinta'], 'cuerpo')
    if not lista:
        l.caja(190, 74, (w - 380) * 0.35, 5, 2, k['ac'])
        l.caja(60, 150, 560, 60, 20, k['linea'])
        l.caja(60, 236, 420, 60, 20, k['linea'])
        l.caja(720, 130, w - 780, 420, 30, k['suave'])
        for i in range(3):
            l.caja(60 + i * 420, 610, 390, 190, 24, k['suave'])
    else:
        y = l.texto(60, 150, titulo, 96, k['tinta'], 'titulo', max_w=600, lineas=2, inter=1.02)
        for i, q in enumerate((520, 440)):
            l.caja(60, y + 30 + i * 36, q, 18, 9, k['linea'])
        l.caja(60, y + 122, 320, 88, 44, k['ac'])
        l.texto(220, y + 146, t(ctx, 'escribir'), 35, k['sobre'], 'cuerpo', ancla='m')
        _foto(l, 720, 130, w - 780, 420, 30, k, 0)
        for i in range(3):
            _foto(l, 60 + i * 420, 610, 390, 190, 24, k, i + 1)
    return l.guardar('web_compu', dominio, titulo, lista, w, h)


def web_vieja(ctx, dominio='tunegocio.com', titulo=None):
    """La página de 2009: angosta, con zoom, letra chica y azul de enlace."""
    k = _claros(ctx)
    l = Lienzo(ctx, *CEL, fondo='#E9E6DC')
    _barra_estado(l, k)
    _barra_url(l, k, 110, dominio, seguro=False)
    l.caja(40, 240, l.w - 80, 150, 0, '#2F4E86')
    l.texto(60, 278, (titulo or t(ctx, 'negocio')).upper(), 52, '#FFE94A', 'cuerpo', max_w=l.w - 120)
    for i in range(5):
        l.caja(40 + i * 140, 398, 134, 44, 0, '#C9C4B4')
        l.caja(56 + i * 140, 414, 96, 11, 0, '#2A45B8')
    for j in range(12):
        l.caja(40, 480 + j * 24, 330 + (j * 53) % 90, 9, 0, '#8D897C')
    l.caja(480, 480, 260, 280, 0, '#FFFFFF', borde='#A09B8B')
    l.linea([(540, 560), (680, 690)], '#C9C4B4', 6)
    l.linea([(680, 560), (540, 690)], '#C9C4B4', 6)
    for j in range(24):
        l.caja(40, 820 + j * 24, 560 + (j * 71) % 130, 9, 0, '#8D897C')
    return l.guardar('web_vieja', dominio, titulo)


def buscador(ctx, consulta, resultados, destacado=0, tapa=False):
    k = _claros(ctx)
    l = Lienzo(ctx, *CEL)
    _barra_estado(l, k)
    l.sombra(40, 120, l.w - 80, 108, 54, 34, 22, 6)
    l.caja(40, 120, l.w - 80, 108, 54, '#FFFFFF', borde=k['linea'], grosor=2)
    l.circulo(98, 170, 17, None, borde=k['tenue'], grosor=5)
    l.linea([(111, 183), (122, 194)], k['tenue'], 5)
    l.texto(146, 146, consulta, 42, k['tinta'], 'cuerpo', max_w=l.w - 226)
    if not tapa:
        y = 290
        for i, r in enumerate(resultados[:3]):
            es = i == destacado
            nombre, _, bajada = r.partition('|')
            h = 380 if es else 330
            if es:
                l.sombra(40, y, l.w - 80, h, 34, 46, 34, 14)
            l.caja(40, y, l.w - 80, h, 34, '#FFFFFF' if es else k['suave'], borde=k['ac'] if es else None, grosor=6)
            _foto(l, 74, y + 40, 170, 170, 26, k, i)
            q = l.texto(276, y + 44, nombre.strip(), 46 if es else 40, k['tinta'], 'cuerpo', max_w=l.w - 360, lineas=2)
            for s in range(5):
                _estrella(l, 292 + s * 38, q + 28, 16, '#F2B32C' if es or s < 3 else k['linea'])
            if bajada.strip():
                l.texto(76, y + 250, bajada.strip(), 34, k['tenue'], 'cuerpo', max_w=l.w - 160)
            else:
                l.caja(76, y + 252, 480, 20, 10, k['linea'])
            if es:
                l.caja(76, y + 306, 590 if bajada else 420, 20, 10, k['linea'])
            y += h + 34
    return l.guardar('buscador', consulta, resultados, destacado, tapa)


def _estrella(l, x, y, r, c):
    p = []
    for i in range(10):
        a, q = -math.pi / 2 + i * math.pi / 5, r if i % 2 == 0 else r * 0.45
        p.append(((x + q * math.cos(a)) * SS, (y + q * math.sin(a)) * SS))
    l.d.polygon(p, fill=c)


def chat(ctx, mensajes, nombre=None, cuantos=None):
    """`mensajes`: [(lado, texto)] con lado 'el' (izquierda) o 'vos' (derecha)."""
    k = _claros(ctx)
    n = len(mensajes) if cuantos is None else cuantos
    l = Lienzo(ctx, *CEL, fondo=mix(k['ac'], '#FFFFFF', 0.88))
    l.caja(0, 0, l.w, 236, 0, '#FFFFFF')
    _barra_estado(l, k)
    l.circulo(100, 166, 42, k['ac'])
    l.texto(100, 140, (nombre or t(ctx, 'negocio'))[0], 46, k['sobre'], 'cuerpo', ancla='m')
    l.texto(166, 124, nombre or t(ctx, 'negocio'), 40, k['tinta'], 'cuerpo', max_w=480)
    l.texto(166, 176, t(ctx, 'online'), 28, k['tenue'], 'cuerpo')
    y = 290
    for lado, s in mensajes[:n]:
        tam = 44
        ls = l.partir(s, 'cuerpo', tam, 500)
        w = max(l.ancho(q, 'cuerpo', tam) for q in ls) + 72
        h = len(ls) * tam * 1.22 + 50
        x = 40 if lado == 'el' else l.w - 40 - w
        c = '#FFFFFF' if lado == 'el' else k['ac']
        l.sombra(x, y, w, h, 34, 26, 14, 5)
        l.caja(x, y, w, h, 34, c)
        l.caja(x if lado == 'el' else x + w - 40, y + h - 40, 40, 40, 8, c)
        yy = y + 24
        for q in ls:
            l.texto(x + 36, yy, q, tam, k['tinta'] if lado == 'el' else k['sobre'], 'cuerpo')
            yy += tam * 1.22
        y += h + 26
    l.caja(40, l.h - 158, l.w - 200, 100, 50, '#FFFFFF')
    l.texto(84, l.h - 132, t(ctx, 'mensaje'), 38, k['tenue'], 'cuerpo')
    l.circulo(l.w - 90, l.h - 108, 50, k['ac'])
    l.d.polygon([((l.w - 106) * SS, (l.h - 132) * SS), ((l.w - 66) * SS, (l.h - 108) * SS), ((l.w - 106) * SS, (l.h - 84) * SS)], fill=k['sobre'])
    return l.guardar('chat', mensajes, nombre, n)


def avisos(ctx, textos, hora='21:47', cuantos=None):
    k = _claros(ctx)
    n = len(textos) if cuantos is None else cuantos
    l = Lienzo(ctx, *CEL)
    f = ctx.conf['paleta']
    osc = f['fondo'] if C.luminancia(f['fondo']) < 0.2 else k['tinta']
    l.degradado(0, 0, l.w, l.h, 0, mix(osc, k['ac'], 0.30), mix(osc, '#000000', 0.25), 80)
    l.texto(l.w / 2, 190, hora, 190, '#FFFFFF', 'titulo', ancla='m')
    y = 520
    for i, s in enumerate(textos[:n]):
        l.caja(36, y, l.w - 72, 172, 40, mix('#FFFFFF', osc, 0.06))
        l.caja(66, y + 36, 100, 100, 26, k['ac'])
        l.caja(92, y + 64, 48, 34, 14, k['sobre'])
        l.caja(94, y + 84, 18, 24, 4, k['sobre'])
        l.texto(196, y + 32, t(ctx, 'nuevo'), 36, k['tinta'], 'cuerpo', max_w=360)
        l.texto(l.w - 70, y + 36, t(ctx, 'ahora'), 28, k['tenue'], 'cuerpo', ancla='r')
        l.texto(196, y + 88, s, 36, k['tenue'], 'cuerpo', max_w=l.w - 290)
        y += 192
    return l.guardar('avisos', textos, hora, n)


def agenda(ctx, filas, titulo=None, marcada=None):
    """`filas`: [(hora, texto, estado)] con estado 'libre' | 'ocupado'."""
    k = _claros(ctx)
    l = Lienzo(ctx, *CEL)
    _barra_estado(l, k)
    l.texto(44, 122, titulo or t(ctx, 'hoy'), 84, k['tinta'], 'titulo', max_w=l.w - 88)
    for i, d in enumerate(t(ctx, 'dias')):
        x = 92 + i * 99
        if i == 2:
            l.circulo(x, 300, 46, k['ac'])
        l.texto(x, 276, d, 40, k['sobre'] if i == 2 else k['tenue'], 'cuerpo', ancla='m')
    y = 400
    for i, (hora, s, estado) in enumerate(filas[:6]):
        es, libre = i == marcada, estado == 'libre'
        l.texto(44, y + 54, hora, 38, k['tenue'], 'cuerpo')
        c = k['ac'] if es else '#FFFFFF' if libre else k['suave']
        if es:
            l.sombra(180, y, l.w - 220, 156, 34, 44, 30, 12)
        l.caja(180, y, l.w - 220, 156, 34, c, borde=mix(k['ac'], '#FFFFFF', 0.25) if libre and not es else None, grosor=5)
        l.texto(220, y + 50, s, 44, k['sobre'] if es else k['ac'] if libre and C.contraste(k['ac'], '#FFFFFF') > 2.4 else k['tinta'], 'cuerpo', max_w=l.w - 300)
        y += 184
    return l.guardar('agenda', filas, titulo, marcada)


def recibo(ctx, filas, total=None, titulo=None, marcadas=(), w=820, h=1500):
    """Un comprobante impreso. `filas`: [(concepto, valor)]."""
    k = _claros(ctx)
    l = Lienzo(ctx, w, h, fondo='#FBF8F1')
    l.caja(0, 0, w, 210, 0, k['ac'])
    l.texto(60, 62, titulo or t(ctx, 'total'), 80, k['sobre'], 'titulo', max_w=w - 120)
    y = 290
    alto = min(230, (h - 290 - (330 if total else 60)) / max(1, len(filas)))
    for i, (a, b) in enumerate(filas):
        if i in marcadas:
            l.caja(30, y - 12, w - 60, alto - 24, 26, mix(k['ac'], '#FFFFFF', 0.72))
        tv = 92
        while l.ancho(b, 'titulo', tv) > w * 0.42 and tv > 40:
            tv *= 0.95
        l.texto(60, y + (alto - 24) / 2 - 44, a, 58, k['tinta'], 'cuerpo', max_w=w - 150 - l.ancho(b, 'titulo', tv), lineas=2, piso=0.6)
        l.texto(w - 60, y + (alto - 24) / 2 - tv * 0.68, b, tv, k['tinta'], 'titulo', ancla='r')
        y += alto
        if i < len(filas) - 1:
            for q in range(30):
                l.caja(60 + q * (w - 120) / 30, y - 20, 12, 4, 2, k['linea'])
    if total:
        l.caja(40, h - 320, w - 80, 236, 34, k['tinta'])
        l.texto(80, h - 286, total[0], 50, mix(k['tinta'], '#FFFFFF', 0.8), 'cuerpo', max_w=w - 160)
        l.texto(80, h - 226, total[1], 118, k['ac'] if C.contraste(k['ac'], k['tinta']) > 3 else '#FFFFFF', 'titulo', max_w=w - 160)
    return l.guardar('recibo', filas, total, titulo, list(marcadas), w, h)


def rotulo(ctx, texto, fondo, color, w=900, h=300, rol='titulo', margen=0.08, lineas=1, borde=None):
    """Un cartel con texto centrado."""
    l = Lienzo(ctx, w, h, fondo=fondo)
    if borde:
        l.caja(h * 0.05, h * 0.05, w - h * 0.1, h * 0.9, h * 0.08, None, borde=borde, grosor=h * 0.02)
    tam, mw = h * 0.72 / lineas, w * (1 - 2 * margen)
    while True:
        ls = l.partir(texto, rol, tam, mw)
        if (len(ls) <= lineas and max(l.ancho(q, rol, tam) for q in ls) <= mw) or tam < 12:
            break
        tam *= 0.96
    alto = len(ls) * tam * 1.08
    y = (h - alto) / 2 - tam * 0.10
    for q in ls:
        l.texto(w / 2, y, q, tam, color, rol, ancla='m')
        y += tam * 1.08
    return l.guardar('rotulo', texto, fondo, color, w, h, rol, lineas, borde)


def ficha(ctx, titulo, items, bien, w=900, h=1100):
    """La tarjeta de un lado de la comparación."""
    k = _claros(ctx)
    c = k['ac'] if bien else mix(k['tinta'], '#FFFFFF', 0.55)
    l = Lienzo(ctx, w, h, fondo='#FFFFFF')
    l.caja(0, 0, w, 250, 0, c)
    l.texto(w / 2, 72, titulo, 92, encima(c), 'titulo', max_w=w - 90, ancla='m')
    y, alto = 300, (h - 330) / max(2, len(items))
    for it in items:
        cy = y + alto / 2
        l.circulo(104, cy, 48, mix(c, '#FFFFFF', 0.0 if bien else 0.0))
        if bien:
            l.linea([(82, cy + 2), (98, cy + 18), (128, cy - 16)], encima(c), 11)
        else:
            l.linea([(86, cy - 18), (122, cy + 18)], encima(c), 11)
            l.linea([(122, cy - 18), (86, cy + 18)], encima(c), 11)
        ls = l.partir(it, 'cuerpo', 66, w - 240)
        t0 = 66 if len(ls) <= 2 else 54
        n = min(2, len(l.partir(it, 'cuerpo', t0, w - 240)))
        l.texto(186, cy - n * t0 * 0.6, it, t0, k['tinta'], 'cuerpo', max_w=w - 230, lineas=2)
        y += alto
    return l.guardar('ficha', titulo, items, bien, w, h)


def _marca(l, x, y, r, c, bien, grosor):
    """El tilde o la cruz, dentro de un círculo ya dibujado."""
    if bien:
        l.linea([(x - r * 0.46, y + r * 0.04), (x - r * 0.13, y + r * 0.37), (x + r * 0.50, y - r * 0.35)], c, grosor)
    else:
        l.linea([(x - r * 0.36, y - r * 0.36), (x + r * 0.36, y + r * 0.36)], c, grosor)
        l.linea([(x + r * 0.36, y - r * 0.36), (x - r * 0.36, y + r * 0.36)], c, grosor)


def cuenta(ctx, filas, total=None, cuantas=99, con_total=True):
    """La cuenta en el teléfono, renglón por renglón. En el video la pantalla ocupa medio cuadro: por eso va todo enorme."""
    k = _claros(ctx)
    l = Lienzo(ctx, *CEL)
    _barra_estado(l, k)
    l.texto(48, 126, t(ctx, 'cuenta'), 104, k['tinta'], 'titulo', max_w=l.w - 96)
    y0, y1 = 300, 1150 if total else 1560
    alto = min(284, (y1 - y0) / max(1, len(filas)))
    for i, (a, b) in enumerate(filas[:cuantas]):
        y, h = y0 + i * alto, alto - 26
        ahora = i == cuantas - 1 and not con_total
        l.caja(32, y, l.w - 64, h, 36, mix(k['ac'], '#FFFFFF', 0.78) if ahora else k['suave'])
        if h >= 230:
            l.texto(72, y + 30, a, 54, mix(k['tinta'], '#FFFFFF', 0.25), 'cuerpo', max_w=l.w - 144)
            l.texto(72, y + 94, b, 122, k['tinta'], 'titulo', max_w=l.w - 144)
        else:
            tv = 100
            while l.ancho(b, 'titulo', tv) > l.w * 0.42 and tv > 40:
                tv *= 0.95
            n = min(2, len(l.partir(a, 'cuerpo', 52, l.w - 180 - l.ancho(b, 'titulo', tv))))
            l.texto(66, y + h / 2 - n * 31, a, 52, k['tinta'], 'cuerpo', max_w=l.w - 180 - l.ancho(b, 'titulo', tv), lineas=2)
            l.texto(l.w - 66, y + h / 2 - tv * 0.62, b, tv, k['tinta'], 'titulo', ancla='r')
    if total and con_total:
        l.sombra(32, 1176, l.w - 64, 384, 44, 58, 40, 16)
        l.caja(32, 1176, l.w - 64, 384, 44, k['ac'])
        l.texto(76, 1218, total[0], 58, k['sobre'], 'cuerpo', max_w=l.w - 152)
        l.texto(76, 1296, total[1], 196, k['sobre'], 'titulo', max_w=l.w - 152)
    return l.guardar('cuenta', filas, total, cuantas, con_total)


def lado(ctx, titulo, items, bien, cuantos=99):
    """Un lado de la comparación a pantalla completa: de qué se habla, si conviene, y las razones de a una."""
    k = _claros(ctx)
    c = k['ac'] if bien else mix(k['tinta'], '#FFFFFF', 0.38)
    l = Lienzo(ctx, *CEL)
    l.caja(0, 0, l.w, 640, 0, c)
    _barra_estado(l, {**k, 'tinta': encima(c)})
    l.circulo(l.w / 2, 278, 112, encima(c))
    _marca(l, l.w / 2, 278, 112, c, bien, 26)
    n = min(2, len(l.partir(titulo, 'titulo', 94, l.w - 90)))
    l.texto(l.w / 2, 430 if n > 1 else 454, titulo, 94 if n == 1 else 82, encima(c), 'titulo', max_w=l.w - 90, lineas=2, inter=1.0, ancla='m')
    alto = min(290, 900 / max(1, len(items)))
    for i, it in enumerate(items[:cuantos]):
        y, h = 690 + i * alto, alto - 30
        l.caja(32, y, l.w - 64, h, 38, mix(c, '#FFFFFF', 0.82) if i == cuantos - 1 else k['suave'])
        l.circulo(118, y + h / 2, 48, c)
        _marca(l, 118, y + h / 2, 48, encima(c), bien, 12)
        m = min(2, len(l.partir(it, 'cuerpo', 68, l.w - 276)))
        l.texto(200, y + h / 2 - m * 41, it, 68, k['tinta'], 'cuerpo', max_w=l.w - 276, lineas=2)
    return l.guardar('lado', titulo, items, bien, cuantos)


def codigo(ctx, lineas, cuantas=99):
    """El código de la página en un editor. Los renglones largos bajan: achicarlos los vuelve decoración."""
    k = _claros(ctx)
    fondo, claro = '#11141B', '#E7EAF1'
    ac = k['ac']
    while C.contraste(ac, fondo) < 5.0:
        ac = mix(ac, '#FFFFFF', 0.12)
    colores = {'etiqueta': ac, 'texto': '#F2C879', 'resto': claro}
    l = Lienzo(ctx, *CEL, fondo=fondo)
    _barra_estado(l, {**k, 'tinta': claro})
    l.caja(0, 110, l.w, 104, 0, '#1A1F2A')
    for i, c in enumerate(('#FF5F57', '#FEBC2E', '#28C840')):
        l.circulo(58 + i * 42, 162, 13, c)
    l.texto(l.w / 2 + 30, 140, 'index.html', 38, mix(claro, fondo, 0.35), 'mono', ancla='m')
    tam, x0 = 50, 104
    y, paso = 280, tam * 1.62
    for i, s in enumerate(lineas[:cuantas]):
        l.texto(66, y, str(i + 1), tam * 0.8, mix(claro, fondo, 0.65), 'mono', ancla='r')
        sangria = len(s) - len(s.lstrip())
        for j, r in enumerate(l.partir(s.strip(), 'mono', tam, l.w - x0 - 24 - (sangria > 0) * tam * 0.6)):
            x = x0 + (tam * 0.6 if sangria or j else 0)
            for trozo in re.findall(r'"[^"]*"?|</?[A-Za-z][\w-]*|/?>|[^"<>]+|<', r):
                que = 'texto' if trozo.startswith('"') else 'etiqueta' if trozo[0] in '<>/' else 'resto'
                l.texto(x, y, trozo, tam, colores[que], 'mono')
                x += l.ancho(trozo, 'mono', tam)
            y += paso
        y += tam * 0.42
    return l.guardar('codigo', lineas, cuantas)
