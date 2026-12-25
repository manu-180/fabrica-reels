import argparse
import importlib
import json
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)

import bpy  # noqa: E402

from marca import de_marca  # noqa: E402
from motor import render as R  # noqa: E402
from motor.base import Ctx  # noqa: E402


def lista_de(txt, n):
    if not txt:
        return list(range(n))
    out = []
    for p in txt.split(','):
        if p.startswith('/'):
            out += list(range(0, n, int(p[1:])))
        elif '-' in p:
            a, b = p.split('-')
            out += list(range(int(a), min(n, int(b) + 1)))
        else:
            out.append(int(p))
    return sorted({k for k in out if 0 <= k < n})


def armar(ruta, segundos=None):
    conf = json.load(open(ruta, encoding='utf8'))
    if segundos:
        conf['solo'] = [i for i, e in enumerate(conf['estaciones']) if any(e['t0'] - 0.3 <= s <= e['t1'] + 0.3 for s in segundos)]
    base = os.path.dirname(os.path.abspath(ruta))
    if 'marca' in conf:
        de_marca(conf)
    for k, v in conf['fuentes'].items():
        conf['fuentes'][k] = v if os.path.isabs(v) else os.path.normpath(os.path.join(base, v))
    conf['_base'] = base
    mod = importlib.import_module(f"motor.mundos.{conf['mundo']}")
    ctx = Ctx(conf, mod.Mundo.fps, getattr(mod.Mundo, 'ancho', 720), getattr(mod.Mundo, 'alto', 1280), cada=mod.Mundo.cada)
    ctx.camara_a_saltos = getattr(mod.Mundo, 'camara_a_saltos', False)
    m = mod.Mundo(ctx)
    m.armar()
    ctx.hornear()
    return ctx, m


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('escena')
    ap.add_argument('salida')
    ap.add_argument('--cuadros', default='')
    ap.add_argument('--segundos', default='')
    ap.add_argument('--calidad', default='final', choices=list(R.CALIDADES))
    ap.add_argument('--muestras', type=int, default=None)
    ap.add_argument('--hoja', default='')
    ap.add_argument('--crudos', action='store_true')
    ap.add_argument('--columnas', type=int, default=5)
    a = ap.parse_args()
    t0 = time.time()
    ctx, m = armar(a.escena, [float(s) for s in a.segundos.split(',')] if a.segundos else None)
    print(f'escena armada en {time.time() - t0:.1f} s: {len(bpy.data.objects)} objetos, {ctx.n} cuadros a {ctx.fps} fps', flush=True)
    R.configurar(ctx, a.calidad, **{**m.vista, **({'muestras': a.muestras} if a.muestras else {})})
    lista = lista_de(a.cuadros, ctx.n)
    if a.segundos:
        lista = sorted({min(ctx.n - 1, int(round(float(s) * ctx.fps))) for s in a.segundos.split(',')})
    os.makedirs(a.salida, exist_ok=True)
    json.dump({'fps': ctx.fps, 'cuadros': ctx.n, 'eventos': ctx.eventos, 'medidas': ctx.medidas}, open(os.path.join(a.salida, 'informe.json'), 'w', encoding='utf8'), ensure_ascii=False)
    hechos = R.cuadros(ctx, lista, a.salida, m, log=lambda s: print(s, flush=True), crudos=a.crudos)
    if a.hoja:
        R.hoja(hechos, a.hoja, a.columnas)
