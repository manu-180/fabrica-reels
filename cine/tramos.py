import json
import math
import os
import sys

"""Reparte piezas en tramos de cuadros para renderizarlos en máquinas distintas. Escribe las dos matrices del workflow."""

AQUI = os.path.dirname(os.path.abspath(__file__))
FPS = 24


def repartir(pedido):
    tramos = []
    for p in pedido:
        d = json.load(open(os.path.join(AQUI, p['escena'] + '.json'), encoding='utf8'))
        n = math.ceil(d['duracion'] * FPS - 1e-6)
        # Los estilos dibujados repiten cada dibujo dos cuadros: un corte en cuadro impar lo renderizaría dos veces.
        c = [int(round(n * i / p['tramos'] / 2)) * 2 for i in range(p['tramos'])] + [n]
        for i, (a, b) in enumerate(zip(c, c[1:])):
            tramos.append({'id': p['id'], 'escena': p['escena'], 'i': f'{i:02d}', 'a': a, 'b': b - 1, 'fps': FPS, 'fotos': ' '.join(str(k) for k in p.get('fotos', []) if a <= k < b)})
    return tramos


if __name__ == '__main__':
    ps = json.load(open(sys.argv[1], encoding='utf8'))
    print('tramos=' + json.dumps(repartir(ps)))
    print('piezas=' + json.dumps([{'id': p['id'], 'escena': p['escena']} for p in ps]))
