import argparse
import json
import math
import os
import re
import subprocess
import tempfile
import wave

import numpy as np

"""La banda de sonido de una pieza: voz en su lugar, música que se agacha cuando alguien habla y efectos sintetizados
acá mismo, cada uno en el cuadro exacto en que pasa lo que se ve. Sin bibliotecas de terceros no hay licencias que cuidar."""

SR = 48000
AQUI = os.path.dirname(os.path.abspath(__file__))


def _t(s):
    return np.arange(int(s * SR)) / SR


def _env(n, sube=0.003, cae=6.0):
    t = np.arange(n) / SR
    return np.clip(t / max(sube, 1e-4), 0, 1) * np.exp(-cae * t)


def _banda(x, a, b, suave=0.35):
    """Pasabanda por FFT con bordes blandos (en octavas)."""
    X = np.fft.rfft(x)
    f = np.maximum(np.fft.rfftfreq(len(x), 1 / SR), 1.0)
    k = 1 / (1 + (a / f) ** (2 / suave)) / (1 + (f / b) ** (2 / suave))
    return np.fft.irfft(X * k, len(x))


def _ruido(n, k=0):
    return np.random.default_rng(1000 + k).standard_normal(n)


def _modos(s, partes, golpe=0.0, k=0):
    """Cuerpo que suena al golpearlo: una suma de modos que se apagan cada uno a su tiempo. `partes`: [(Hz, fuerza, caída)]."""
    t = _t(s)
    x = sum(a * np.sin(2 * math.pi * f * t + 0.3 * i) * np.exp(-c * t) for i, (f, a, c) in enumerate(partes))
    if golpe:
        x = x + golpe * _banda(_ruido(len(t), k), 900, 7000) * np.exp(-220 * t)
    return x * np.clip(t / 0.0012, 0, 1)


def _barrido(s, f0, f1, cae, curva=1.0):
    t = _t(s)
    f = f0 + (f1 - f0) * (t / s) ** curva
    return np.sin(2 * math.pi * np.cumsum(f) / SR) * _env(len(t), 0.002, cae)


def _soplido(s, fs, pico=0.5, k=0):
    """Aire que pasa: ruido cuyo color viaja por las frecuencias de `fs`."""
    n = int(s * SR)
    tramos, base = [], _ruido(n, k)
    m = len(fs)
    for i, f in enumerate(fs):
        c = (i + 0.5) / m
        v = np.exp(-(((np.arange(n) / n - c) * m) ** 2) * 0.9)
        tramos.append(_banda(base, f * 0.62, f * 1.6) * v)
    x = np.arange(n) / n
    e = np.where(x < pico, (x / pico) ** 2, ((1 - x) / (1 - pico)) ** 1.6)
    y = sum(tramos) * e
    return y / (np.abs(y).max() + 1e-9)


def _cuadrada(s, f, cae=8.0, ancho=0.25):
    t = _t(s)
    return np.where((t * f) % 1 < ancho, 1.0, -1.0) * _env(len(t), 0.001, cae)


def _sumar(*xs):
    n = max(int(d * SR) + len(x) for d, x in xs)
    r = np.zeros(n)
    for d, x in xs:
        i = int(d * SR)
        r[i:i + len(x)] += x
    return r


EFECTOS = {
    'letras': lambda k: _soplido(0.34, (700, 1500, 3200, 5200), 0.38, k) * 0.55,
    'aparece': lambda k: _soplido(0.42, (400, 900, 2200), 0.5, k) * 0.6,
    'desliza': lambda k: _soplido(0.32, (900, 2000, 3600), 0.42, k) * 0.6,
    'vuelo': lambda k: _soplido(0.9, (240, 420, 900, 1700, 2600), 0.6, k),
    'cohete': lambda k: _soplido(1.6, (120, 200, 420, 900), 0.7, k),
    'corte': lambda k: _sumar((0, _soplido(0.22, (1200, 3000), 0.75, k) * 0.7), (0.17, _barrido(0.30, 130, 46, 11) * 0.9)),
    'pop': lambda k: _barrido(0.11, 320 + 40 * (k % 4), 760 + 60 * (k % 4), 26, 0.6),
    'encaja': lambda k: _modos(0.16, [(620 + 47 * (k % 5), 1.0, 46), (1490 + 80 * (k % 5), 0.5, 70), (2620, 0.25, 95)], 0.5, k),
    'paso': lambda k: _modos(0.14, [(150, 1.0, 40), (330, 0.4, 60)], 0.35, k),
    'pasos': lambda k: _sumar(*[(i * 0.29, _modos(0.14, [(150 + 12 * (i % 2), 1.0, 40), (330, 0.4, 60)], 0.35, k + i) * (0.8 + 0.2 * (i % 2))) for i in range(4)]),
    'tecla': lambda k: _modos(0.06, [(2300 + 130 * (k % 6), 0.7, 130), (4200, 0.35, 170)], 0.8, k),
    'tic': lambda k: _modos(0.07, [(2900, 0.8, 120), (5200, 0.3, 160)], 0.5, k),
    'lapiz': lambda k: _banda(_ruido(int(0.42 * SR), k), 2200, 7600) * np.abs(np.sin(2 * math.pi * 7.5 * _t(0.42))) ** 0.6 * np.sin(math.pi * _t(0.42) / 0.42) * 0.35,
    'papel': lambda k: _banda(_ruido(int(0.30 * SR), k), 1500, 9000) * (0.35 + 0.65 * np.repeat(np.random.default_rng(k).random(30), int(0.01 * SR))[:int(0.30 * SR)]) * _env(int(0.30 * SR), 0.02, 9) * 1.2,
    'golpe': lambda k: _sumar((0, _barrido(0.32, 118, 44, 12, 0.5)), (0, _banda(_ruido(int(0.12 * SR), k), 200, 2400) * _env(int(0.12 * SR), 0.001, 46) * 0.7)),
    'impacto': lambda k: _sumar((0, _barrido(0.9, 84, 30, 4.6, 0.45) * 1.2), (0, _banda(_ruido(int(0.5 * SR), k), 60, 900) * _env(int(0.5 * SR), 0.002, 12) * 0.9)),
    'piedra': lambda k: _sumar((0, _barrido(0.8, 70, 34, 5.0, 0.5) * 1.1), (0.01, _banda(_ruido(int(0.7 * SR), k), 140, 1300) * _env(int(0.7 * SR), 0.01, 7) * 0.7)),
    'interruptor': lambda k: _sumar((0, _modos(0.05, [(1900, 0.8, 150), (3300, 0.5, 190)], 1.0, k)), (0.055, _modos(0.12, [(420, 1.0, 50), (1180, 0.4, 80)], 0.8, k + 1)), (0.07, _modos(1.1, [(118, 0.30, 3.2), (236, 0.16, 3.6)]))),
    'campanita': lambda k: _modos(1.1, [(1567.98, 1.0, 5.0), (3135.96, 0.45, 7.5), (4703.9, 0.18, 11), (6271.9, 0.08, 15)]),
    'aviso': lambda k: _sumar((0, _modos(0.6, [(1318.5, 1.0, 8), (2637, 0.3, 12)])), (0.10, _modos(0.8, [(1760, 1.0, 7), (3520, 0.3, 11)]))),
    'avisos': lambda k: _sumar(*[(i * 0.13, _modos(0.5, [(1318.5 * (1 + 0.06 * i), 1.0, 9), (2637, 0.25, 12)])) for i in range(4)]),
    'logro': lambda k: _sumar(*[(i * 0.075, _modos(0.9, [(f, 1.0, 5.5), (2 * f, 0.35, 8), (3 * f, 0.12, 11)])) for i, f in enumerate((783.99, 987.77, 1174.66, 1567.98))]),
    'moneda': lambda k: _sumar((0, _modos(0.12, [(1975.5, 1.0, 20), (3951, 0.4, 26)])), (0.07, _modos(0.75, [(2637, 1.0, 6.5), (5274, 0.35, 9)]))),
    'moneda-rueda': lambda k: _sumar(*[(0.09 * i * (1 - 0.03 * i), _modos(0.22, [(3100 + 60 * (i % 3), 0.6, 22), (5400, 0.3, 30)]) * (1 - 0.07 * i)) for i in range(12)]),
    'caja-registradora': lambda k: _sumar((0, _modos(0.10, [(700, 0.8, 60), (1800, 0.5, 80)], 0.9, k)), (0.09, _modos(1.0, [(2093, 1.0, 5.5), (4186, 0.5, 8), (6279, 0.2, 11)]))),
    'candado': lambda k: _sumar((0, _modos(0.08, [(1200, 0.8, 90), (2700, 0.5, 120)], 0.8, k)), (0.10, _modos(0.16, [(640, 1.0, 50), (1900, 0.6, 80)], 0.9, k + 1))),
    'puerta': lambda k: _sumar((0, _soplido(0.5, (300, 700, 1500), 0.6, k) * 0.5), (0.34, _modos(0.25, [(110, 1.0, 22), (260, 0.5, 34)], 0.4, k))),
    'torno': lambda k: _banda(_ruido(int(0.9 * SR), k), 160, 620) * (0.7 + 0.3 * np.sin(2 * math.pi * 8 * _t(0.9))) * np.sin(math.pi * _t(0.9) / 0.9) * 0.6,
    'mar': lambda k: _banda(_ruido(int(3.4 * SR), k), 180, 2600) * np.sin(math.pi * _t(3.4) / 3.4) ** 2 * 0.30,
    'alarma': lambda k: _sumar(*[(i * 0.16, _cuadrada(0.09, 1480 if i % 2 else 1180, 9, 0.5) * 0.4) for i in range(6)]),
    'menu': lambda k: _cuadrada(0.05, 880, 30, 0.25) * 0.45,
    'elige': lambda k: _sumar((0, _cuadrada(0.07, 988, 12, 0.25) * 0.5), (0.07, _cuadrada(0.34, 1319, 9, 0.25) * 0.5)),
    'tipea': lambda k: _cuadrada(0.022, 520 + 36 * (k % 5), 60, 0.5) * 0.34,
    'nivel': lambda k: _sumar(*[(i * 0.085, _cuadrada(0.30 if i == 5 else 0.09, f, 7, 0.25) * 0.42) for i, f in enumerate((523.25, 659.25, 783.99, 1046.5, 783.99, 1318.5))]),
    'trompeta': lambda k: _sumar(*[(i * 0.10, _modos(0.5, [(f, 1.0, 6), (2 * f, 0.7, 7), (3 * f, 0.5, 8), (4 * f, 0.3, 10)])) for i, f in enumerate((392.0, 523.25))]),
}


def leer(ruta):
    """Cualquier audio a estéreo de 48 kHz."""
    r = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', ruta, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).astype(np.float64)


def guardar(ruta, x):
    with wave.open(ruta, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())


def _rms(x):
    y = np.abs(x).max(axis=1) if x.ndim > 1 else np.abs(x)
    y = y[y > 0.02]
    return float(np.sqrt((y ** 2).mean())) if len(y) else 1.0


def _sala(x, s, cuanto):
    """Un poco del mismo cuarto para todo: sin esto cada efecto suena pegado con cinta."""
    if cuanto <= 0:
        return x
    n = int(s * SR)
    t = np.arange(n) / SR
    N = len(x) + n
    m = 1 << int(math.ceil(math.log2(N)))
    r = np.zeros((len(x), 2))
    seco = x.mean(axis=1)
    X = np.fft.rfft(seco, m)
    for c in range(2):
        h = _banda(np.random.default_rng(40 + c).standard_normal(n), 180, 6200) * np.exp(-6.9 * t / s)
        h /= np.sqrt((h ** 2).sum())
        r[:, c] = np.fft.irfft(X * np.fft.rfft(h, m), m)[:len(x)]
    return x + r * cuanto


def _ataques(x):
    """Cuánto golpe hay en cada centésima de segundo: lo que sube el espectro de un instante al siguiente."""
    m, n = SR // 100, 2048
    y = x.mean(axis=1).astype(np.float32)
    i = np.arange(0, len(y) - n, m)
    X = np.log1p(40 * np.abs(np.fft.rfft(y[i[:, None] + np.arange(n)] * np.hanning(n).astype(np.float32), axis=1)))
    f = np.maximum(0, np.diff(X, axis=0)).mean(axis=1)
    e = np.sqrt((y[i[:, None] + np.arange(n)] ** 2).mean(axis=1))
    return f / (np.percentile(f, 98) + 1e-9), e / (np.median(e) + 1e-9)


def entrada(x, dur, cambios):
    """Desde qué segundo del tema conviene arrancar para que sus golpes más fuertes caigan justo en los cambios de escena."""
    f, e = _ataques(x)
    # Un ataque se ve en el espectro cuando entra a la ventana: medio ancho antes de su centro.
    c = 0.028
    g = np.maximum(f, np.maximum(np.roll(f, 1), np.roll(f, -1)) * 0.8)
    mejor = (-1.0, 0.0)
    for s in np.arange(0.0, len(f) / 100 - dur - 0.3, 0.01):
        toca = lambda t: g[min(len(g) - 1, max(0, int(round((s + t - c) * 100))))]
        i = int(s * 100)
        lleno = e[i:i + int(dur * 100)]
        k = sum(toca(t) for t in cambios) / max(1, len(cambios)) + 0.35 * toca(0.0) + 0.5 * min(1.0, lleno.mean()) + 0.35 * min(1.0, lleno[:60].mean())
        if k > mejor[0]:
            mejor = (k, float(s))
    return mejor[1]


def banda(pieza, eventos, dur, base, musica=None):
    """La mezcla en estéreo. La voz viene en tomas enteras (`voces`: [{archivo, entra}]) o en frases sueltas de una grabación
    (`voz`: {archivo, frases: [[desde, hasta, cuando entra]]})."""
    n = int(dur * SR)
    son = {**{'musica_db': -15.0, 'sala': 0.5, 'reverb': 0.16, 'efectos_db': 0.0}, **pieza.get('sonido', {})}
    voz, hay = np.zeros((n, 2)), np.zeros(n)
    for v in pieza.get('voces', []):
        x = leer(os.path.join(base, v['archivo']))
        i = int(v['entra'] * SR)
        x = (x / _rms(x) * 0.17)[:max(0, n - i)]
        voz[i:i + len(x)] += x
    if pieza.get('voces'):
        for p in pieza['palabras']:
            hay[max(0, int((p['inicio_s'] - 0.16) * SR)):int((p['fin_s'] + 0.22) * SR)] = 1
    v = pieza.get('voz')
    if v:
        x = leer(os.path.join(base, v['archivo']))
        x = x / _rms(x) * 0.17
        for a, b, en in v['frases']:
            i0, i1 = int(max(0, a - 0.03) * SR), min(len(x), int((b + 0.10) * SR))
            t = x[i0:i1].copy()
            m = int(0.012 * SR)
            t[:m] *= np.linspace(0, 1, m)[:, None]
            t[-4 * m:] *= np.linspace(1, 0, 4 * m)[:, None]
            j = int((en - 0.03) * SR)
            j0 = max(0, j)
            t = t[j0 - j:][:n - j0]
            voz[j0:j0 + len(t)] += t
            hay[max(0, j0 - int(0.12 * SR)):j0 + len(t) + int(0.10 * SR)] = 1
    fx = np.zeros((n, 2))
    for k, e in enumerate(sorted(list(eventos) + pieza.get('efectos', []), key=lambda e: e['t'])):
        f = EFECTOS.get(e['sfx'])
        if f is None:
            raise KeyError(f"no hay efecto {e['sfx']!r}")
        x = np.nan_to_num(f(k)) * e.get('vol', 1.0) * 0.5 * 10 ** (son['efectos_db'] / 20)
        p = e.get('pan', ((k * 0.37) % 1 - 0.5) * 0.5)
        i = int(e['t'] * SR)
        x = x[max(0, -i):]
        i = max(0, i)
        x = x[:max(0, n - i)]
        fx[i:i + len(x), 0] += x * math.sqrt(0.5 * (1 - p)) * 1.2
        fx[i:i + len(x), 1] += x * math.sqrt(0.5 * (1 + p)) * 1.2
    fx = _sala(fx, son['sala'], son['reverb'])
    r = voz + fx
    if musica:
        x = leer(musica)
        desde = son.get('musica_desde')
        if desde is None:
            desde = entrada(x, dur, [e['t0'] for e in pieza.get('estaciones', []) if e.get('t0')] or [dur / 2])
        print(f'musica desde {desde:.2f} s')
        x = x[int(desde * SR):]
        while len(x) < n:
            x = np.concatenate([x, x])
        x = x[:n] / _rms(x[:n]) * 0.30 * 10 ** (son['musica_db'] / 20) * 2.2
        # La música se agacha con la voz y vuelve despacio; de golpe se nota la mano.
        m = int(0.09 * SR)
        baja = np.convolve(np.pad(hay, m, mode='edge'), np.hanning(2 * m + 1) / np.hanning(2 * m + 1).sum(), 'valid')[:n]
        g = 1 - 0.56 * baja
        g[:int(0.05 * SR)] *= np.linspace(0, 1, int(0.05 * SR))
        c = int(0.55 * SR)
        g[-c:] *= np.linspace(1, 0, c) ** 1.5
        r = r + x * g[:, None]
    return np.tanh(r * 1.05) / 1.05


TOPE_MB = 15


def medir(ruta):
    """Sonoridad integrada (LUFS) y pico verdadero (dBTP) de un archivo ya codificado."""
    e = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', ruta, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
    r = e[e.rindex('Summary:'):]
    return float(re.search(r'I:\s+(-?[\d.]+) LUFS', r).group(1)), float(re.search(r'Peak:\s+(-?[\d.]+|-inf) dBFS', r).group(1))


def normalizar(crudo, salida):
    """A -14 LUFS sin pasar el pico. El AAC levanta picos que en el original no estaban: se mide lo codificado y se baja de a poco."""
    med = subprocess.run(['ffmpeg', '-hide_banner', '-i', crudo, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
    j = json.loads(med[med.rindex('{'):med.rindex('}') + 1])
    for tp in (-2.2, -3.0, -4.0, -5.0):
        norma = f"loudnorm=I=-14:TP={tp}:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true"
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', crudo, '-af', norma, '-ar', '48000', '-ac', '2', '-c:a', 'aac', '-b:a', '120k', salida], check=True)
        lufs, pico = medir(salida)
        print(f'sonido: {lufs} LUFS, pico {pico} dBTP (techo {tp})')
        if pico <= -1.7:
            return
    raise RuntimeError(f'el pico no baja de {pico} dBTP')


def montar(videos, pieza, eventos, dur, base, salida, musica=None, crf=17, fps=24):
    d = tempfile.mkdtemp()
    crudo, lista, audio = (os.path.join(d, x) for x in ('a.wav', 'l.txt', 'a.m4a'))
    guardar(crudo, banda(pieza, eventos, dur, base, musica))
    normalizar(crudo, audio)
    with open(lista, 'w', encoding='utf8') as f:
        f.writelines(f"file '{os.path.abspath(v)}'\n" for v in videos)
    rot = None
    if pieza.get('subtitulos') or pieza.get('cierre'):
        import rotulos
        rot = rotulos.Rotulos(pieza, fps)
    orden = ['ffmpeg', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lista, '-i', audio]
    if rot:
        orden += ['-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{rotulos.ANCHO}x{rotulos.ALTO}', '-r', str(fps), '-i', '-',
                  '-filter_complex', f'[2:v]scale=out_color_matrix=bt709:out_range=tv,format=yuva420p[r];[0:v][r]overlay=0:{rotulos.Y0}:format=yuv420,format=yuv420p[v]', '-map', '[v]']
    else:
        orden += ['-map', '0:v']
    # Lo que entra en el tope de la fábrica, y no más de lo que Instagram conserva al recomprimir.
    techo = int(min(8000, TOPE_MB * 0.92 * 8000 * 1.024 / dur - 130))
    orden += ['-map', '1:a', '-c:v', 'libx264', '-preset', 'slow', '-crf', str(crf), '-maxrate', f'{techo}k', '-bufsize', f'{techo * 2}k', '-profile:v', 'high', '-level:v', '4.1', '-pix_fmt', 'yuv420p',
              '-g', str(fps * 2), '-flags', '+cgop', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-c:a', 'copy', '-movflags', '+faststart', '-t', f'{dur:.3f}', salida]
    p = subprocess.Popen(orden, stdin=subprocess.PIPE if rot else subprocess.DEVNULL)
    if rot:
        rot.escribir(p.stdin, int(round(dur * fps)))
        p.stdin.close()
    if p.wait():
        raise RuntimeError('ffmpeg no pudo juntar el video')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('pieza')
    ap.add_argument('salida')
    ap.add_argument('--videos', nargs='+', required=True)
    ap.add_argument('--informe', required=True)
    a = ap.parse_args()
    p = json.load(open(a.pieza, encoding='utf8'))
    if 'marca' in p:
        from marca import de_marca
        de_marca(p)
    inf = json.load(open(a.informe, encoding='utf8'))
    m = os.path.join(AQUI, 'musica', p.get('musica', p['mundo']) + '.m4a')
    montar(a.videos, p, inf['eventos'], inf['cuadros'] / inf['fps'], os.path.dirname(os.path.abspath(a.pieza)), a.salida, m if os.path.exists(m) else None)
