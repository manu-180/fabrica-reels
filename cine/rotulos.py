import os
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

"""Los subtítulos y la firma del cierre, dibujados sobre el video ya renderizado. Van aparte del mundo 3D porque tienen
que leerse igual de bien en todos los estilos y caer en el cuadro exacto de cada palabra."""

AQUI = os.path.dirname(os.path.abspath(__file__))
ANCHO = 1080
# La franja del cuadro que puede llevar rótulos. Termina en 1592: más abajo tapan los botones y el texto de Instagram.
Y0, ALTO = 1040, 552
# El centro del primer renglón del subtítulo, que no se mueve aunque haya dos, y el de la firma del cierre.
SUBTITULO, FIRMA, FIRMA_PIXEL = 1452, 1278, 1260
PIXEL = 5

ASPECTOS = {
    'limpio': dict(tam=66, mancha=0.62),
    'contorno': dict(tam=68, trazo=10),
    'papel': dict(tam=60, ficha='#FFFBF2', tinta='#1B1916', radio=16),
    'pixel': dict(tam=8, caja=True),
}


def rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def luminancia(c):
    v = [x / 255 for x in c[:3]]
    v = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]


def contraste(a, b):
    x, y = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def legible(c, fondo, minimo):
    """El mismo tono, aclarado u oscurecido hasta que se lea sobre ese fondo."""
    hacia = (255, 255, 255) if luminancia(fondo) < 0.35 else (0, 0, 0)
    for k in np.linspace(0, 1, 41):
        r = tuple(int(round(a + (b - a) * k)) for a, b in zip(c, hacia))
        if contraste(r, fondo) >= minimo:
            return r
    return hacia


def fuente(ruta, tam):
    if ruta.endswith('.woff2'):
        d = os.path.join(tempfile.gettempdir(), 'cine-fuentes')
        os.makedirs(d, exist_ok=True)
        ttf = os.path.join(d, os.path.basename(ruta)[:-6] + '.ttf')
        if not os.path.exists(ttf):
            from fontTools.ttLib import TTFont
            f = TTFont(ruta)
            f.flavor = None
            f.save(ttf + f'.{os.getpid()}')
            os.replace(ttf + f'.{os.getpid()}', ttf)
        ruta = ttf
    return ImageFont.truetype(ruta, tam)


def suave(k):
    k = min(1.0, max(0.0, k))
    return 1 - (1 - k) ** 4


class Rotulos:
    def __init__(self, pieza, fps):
        self.p, self.fps = pieza, fps
        s = pieza.get('subtitulos', {})
        self.acento = rgb(s.get('fuerte') or pieza['paleta']['acento'])
        self.grupos = s.get('grupos', [])
        self.op = ASPECTOS[s.get('aspecto', 'limpio')]
        self.px = bool(self.op.get('caja'))
        self.fs = pieza['fuentes']
        self.f = ImageFont.truetype(os.path.join(AQUI, 'fuentes', 'press-start-2p.ttf'), 8) if self.px else fuente(self.fs['titulo'], self.op['tam'])
        self._cache = {}
        self.firma = self.armar_firma(pieza['cierre']) if pieza.get('cierre') else None

    # ---- subtítulos ----
    def renglones(self, palabras):
        """Un renglón si entra; si no, dos parejos."""
        esp = self.f.getlength(' ') * (1.0 if self.px else 1.12)
        w = [self.f.getlength(x) for x in palabras]
        tope = (ANCHO // PIXEL - 34) if self.px else 900
        total = sum(w) + esp * (len(w) - 1)
        if total <= tope or len(w) < 2:
            return [list(range(len(w)))], w, esp
        mejor = min(range(1, len(w)), key=lambda i: max(sum(w[:i]) + esp * (i - 1), sum(w[i:]) + esp * (len(w) - i - 1)))
        return [list(range(mejor)), list(range(mejor, len(w)))], w, esp

    def grupo(self, i, activa):
        if (i, activa) in self._cache:
            return self._cache[i, activa]
        ps = [x['texto'] for x in self.grupos[i]['palabras']]
        im = self.en_pixel(ps, activa) if self.px else self.en_letras(ps, activa)
        self._cache = {k: v for k, v in self._cache.items() if k[0] >= i}
        self._cache[i, activa] = im
        return im

    def en_letras(self, ps, activa):
        op, f = self.op, self.f
        rs, w, esp = self.renglones(ps)
        paso, m = op['tam'] * 1.16, 60
        anchos = [sum(w[k] for k in r) + esp * (len(r) - 1) for r in rs]
        W, H = int(max(anchos)) + 2 * m, int(paso * len(rs)) + 2 * m
        im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        tinta = rgb(op['tinta']) if 'tinta' in op else (255, 255, 255)
        fondo = rgb(op['ficha']) if 'ficha' in op else (18, 18, 20)
        fuerte = legible(self.acento, fondo, 3.4 if 'ficha' in op else 8.5)
        sitios = []
        for j, r in enumerate(rs):
            x = (W - anchos[j]) / 2
            for k in r:
                sitios.append((k, x, m + j * paso + paso / 2))
                x += w[k] + esp
        if 'ficha' in op:
            s = Image.new('L', im.size, 0)
            q = [m - 34, m - 14, W - m + 34, H - m + 14]
            ImageDraw.Draw(s).rounded_rectangle([q[0], q[1] + 7, q[2], q[3] + 7], op['radio'], fill=150)
            im.paste((0, 0, 0, 255), (0, 0), s.filter(ImageFilter.GaussianBlur(9)))
            ImageDraw.Draw(im).rounded_rectangle(q, op['radio'], fill=fondo + (255,))
        else:
            s = Image.new('L', im.size, 0)
            d = ImageDraw.Draw(s)
            for k, x, y in sitios:
                d.text((x, y), ps[k], font=f, fill=255, anchor='lm', stroke_width=op.get('trazo', 0) + (5 if 'mancha' in op else 0))
            if 'mancha' in op:
                a = np.asarray(s.filter(ImageFilter.GaussianBlur(20)), np.float32) * 1.25 * op['mancha'] + np.asarray(s.filter(ImageFilter.GaussianBlur(4)), np.float32) * 0.45
                im.putalpha(Image.fromarray(np.clip(a, 0, 225).astype(np.uint8)))
        d = ImageDraw.Draw(im)
        t = op.get('trazo', 0)
        for pasada in ((True, False) if t else (False,)):
            for k, x, y in sitios:
                c = fuerte if k == activa else tinta
                if pasada:
                    d.text((x, y), ps[k], font=f, fill=(12, 12, 14, 255), anchor='lm', stroke_width=t, stroke_fill=(12, 12, 14, 255))
                else:
                    d.text((x, y), ps[k], font=f, fill=c + (255,), anchor='lm')
        return im

    def en_pixel(self, ps, activa):
        """La caja de diálogo del cartucho: se dibuja chica y se agranda sin suavizar."""
        rs, w, esp = self.renglones(ps)
        W = int(max(sum(w[k] for k in r) + esp * (len(r) - 1) for r in rs)) + 26
        H = 12 * len(rs) + 18
        im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.fontmode = '1'
        d.rectangle([1, 1, W - 2, H - 2], fill=(20, 26, 64, 255), outline=(248, 248, 248, 255))
        d.rectangle([0, 0, W - 1, H - 1], outline=(8, 10, 24, 255))
        d.rectangle([3, 3, W - 4, H - 4], outline=(92, 108, 196, 255))
        fuerte = legible(self.acento, (20, 26, 64), 7.0)
        for j, r in enumerate(rs):
            x = (W - (sum(w[k] for k in r) + esp * (len(r) - 1))) / 2
            for k in r:
                d.text((round(x), 10 + j * 12), ps[k], font=self.f, fill=(fuerte if k == activa else (248, 248, 248)) + (255,))
                x += w[k] + esp
        return im.resize((W * PIXEL, H * PIXEL), Image.NEAREST)

    # ---- firma ----
    def logo(self, lado):
        im = Image.open(self.p['logo']).convert('RGBA')
        if im.getpixel((0, 0))[3] > 200:
            m = Image.new('L', (im.width * 2, im.height * 2), 0)
            ImageDraw.Draw(m).rounded_rectangle([0, 0, m.width - 1, m.height - 1], round(m.width * 0.23), fill=255)
            im.putalpha(m.resize(im.size, Image.LANCZOS))
        k = lado / max(im.size)
        return im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)

    def firma_pixel(self, c):
        """La ficha del cartucho: el logo llevado a la grilla y el nombre en la letra del juego."""
        L = 26
        logo = np.asarray(self.logo(L)).copy()
        logo[..., 3] = np.where(logo[..., 3] > 120, 255, 0)
        ft = ImageFont.truetype(os.path.join(AQUI, 'fuentes', 'press-start-2p.ttf'), 16 if len(c['titulo']) <= 7 else 8)
        w = int(max(ft.getlength(c['titulo']), self.f.getlength(c.get('bajada', ''))))
        W, H = 10 + L + 8 + w + 10, L + 18
        im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.fontmode = '1'
        d.rectangle([0, 0, W - 1, H - 1], fill=(248, 248, 248, 255), outline=(8, 10, 24, 255))
        d.rectangle([2, 2, W - 3, H - 3], outline=(92, 108, 196, 255))
        im.alpha_composite(Image.fromarray(logo), (9, 9))
        d = ImageDraw.Draw(im)
        d.fontmode = '1'
        x = 9 + L + 8
        d.text((x, 9 if ft.size == 16 else 11), c['titulo'], font=ft, fill=(16, 18, 40, 255))
        d.text((x, 28 if ft.size == 16 else 26), c.get('bajada', ''), font=self.f, fill=(92, 96, 128, 255))
        return im.resize((W * PIXEL, H * PIXEL), Image.NEAREST)

    def armar_firma(self, c):
        if self.px:
            return self.firma_pixel(c)
        L, m = 118, 46
        logo = self.logo(L)
        ft, fb = fuente(self.fs['titulo'], 58), fuente(self.fs['cuerpo'], 36)
        w = max(ft.getlength(c['titulo']), fb.getlength(c.get('bajada', '')))
        W, H = int(32 + L + 28 + w + 44), L + 48
        im = Image.new('RGBA', (W + 2 * m, H + 2 * m), (0, 0, 0, 0))
        s = Image.new('L', im.size, 0)
        ImageDraw.Draw(s).rounded_rectangle([m, m + 14, m + W, m + 14 + H], 40, fill=120)
        im.putalpha(s.filter(ImageFilter.GaussianBlur(18)))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([m, m, m + W, m + H], 40, fill=(255, 255, 255, 255))
        im.alpha_composite(logo, (m + 24 + (L - logo.width) // 2, m + 24 + (L - logo.height) // 2))
        d = ImageDraw.Draw(im)
        x = m + 24 + L + 28
        if c.get('bajada'):
            d.text((x, m + H / 2 - 24), c['titulo'], font=ft, fill=(23, 24, 28, 255), anchor='lm')
            d.text((x, m + H / 2 + 34), c['bajada'], font=fb, fill=(96, 98, 108, 255), anchor='lm')
        else:
            d.text((x, m + H / 2), c['titulo'], font=ft, fill=(23, 24, 28, 255), anchor='lm')
        return im

    # ---- cuadros ----
    def cuadro(self, n):
        """La franja de rótulos de un cuadro, o None si no hay nada que mostrar."""
        t = (n + 0.5) / self.fps
        capa = None
        c = self.p.get('cierre')
        if c and t >= c['t0']:
            k = suave((t - c['t0']) / 0.42)
            im = self.firma
            if k < 1 and not self.px:
                e = 0.90 + 0.10 * k
                im = im.resize((round(im.width * e), round(im.height * e)), Image.BICUBIC)
                im.putalpha(im.getchannel('A').point(lambda v: int(v * min(1.0, k * 1.4))))
            capa = Image.new('RGBA', (ANCHO, ALTO), (0, 0, 0, 0))
            capa.alpha_composite(im, ((ANCHO - im.width) // 2, max(0, int((FIRMA_PIXEL if self.px else FIRMA) - Y0 - im.height / 2 + 34 * (1 - k)))))
        for i, g in enumerate(self.grupos):
            if g['inicio'] <= t < g['fin']:
                activa = max((k for k, x in enumerate(g['palabras']) if x['inicio'] <= t + 0.02), default=0)
                im = self.grupo(i, activa)
                k = suave((t - g['inicio'] + 0.5 / self.fps) / 0.16)
                if k < 1 and not self.px:
                    im = im.copy()
                    im.putalpha(im.getchannel('A').point(lambda v: int(v * k)))
                capa = capa or Image.new('RGBA', (ANCHO, ALTO), (0, 0, 0, 0))
                primero = 30 * PIXEL if self.px else self.op['tam'] * 1.16 + 120
                capa.alpha_composite(im, ((ANCHO - im.width) // 2, int(SUBTITULO - Y0 - primero / 2 + (0 if self.px else 12 * (1 - k)))))
                break
        return capa

    def __bool__(self):
        return bool(self.grupos or self.firma)

    def escribir(self, salida, n):
        """Todos los cuadros en crudo (RGBA), listos para una entrada `rawvideo` de ffmpeg."""
        vacio = bytes(ANCHO * ALTO * 4)
        for i in range(n):
            c = self.cuadro(i)
            salida.write(vacio if c is None else c.tobytes())

