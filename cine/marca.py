import json
import os

"""Los colores, las letras y el logo de cada marca, sacados de `cuentas/`. No importa Blender: lo usa también la junta final."""

CUENTAS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cuentas')
FUENTES = {
    'apex-stack': ('bricolage-grotesque-latin-800-normal', 'geist-sans-latin-600-normal', 'geist-mono-latin-500-normal'),
    'assistify': ('oxanium-latin-800-normal', 'inter-latin-400-normal', 'geist-mono-latin-500-normal'),
    'calcular-ar': ('geist-sans-latin-800-normal', 'geist-sans-latin-600-normal', 'geist-mono-latin-500-normal'),
}
FUENTES['apex-webssites'] = FUENTES['apex-stack']


def de_marca(conf):
    """Una pieza puede nombrar su marca y su paleta en vez de traer los colores y las fuentes escritos."""
    d = os.path.join(CUENTAS, conf['marca'], 'marca')
    ps = json.load(open(os.path.join(d, 'paletas.json'), encoding='utf8'))
    ps = ps.get('paletas', ps) if isinstance(ps, dict) else ps
    nombre = conf.get('paleta')
    if isinstance(nombre, str):
        conf['paleta'] = {**(ps[nombre] if isinstance(ps, dict) else next(p for p in ps if p.get('id', p.get('clave')) == nombre)), 'clave': nombre}
    conf.setdefault('fuentes', {k: os.path.join(d, 'fuentes', f + '.woff2') for k, f in zip(('titulo', 'cuerpo', 'mono'), FUENTES[conf['marca']])})
    conf.setdefault('logo', os.path.join(d, 'logo.png'))
    return conf
