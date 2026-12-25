from .. import color as C
from .. import materiales as M
from .. import pieles as Q
from .escenario import Escenario

"""Cine: una persona de carne y hueso en un local de verdad, con luz de ventana y el fondo fuera de foco."""


class Mundo(Escenario):
    vista = dict(vista='AgX', contraste='AgX - Medium High Contrast', movimiento=0.4, muestras=24)
    post = dict(resplandor=0.13, umbral=0.78, vineta=0.24, grano=0.018, tonos=((-0.010, 0.002, 0.016), (0.014, 0.004, -0.014)))

    titulo = dict(sombra=0.40, tope=0.30)
    reflejo_pantalla = 0.02

    LUCES = {
        'tarde': dict(ambiente=0.85, clave=((-1.6, -1.5, 2.4), 48, (1.0, 0.90, 0.78), 1.1), contra=((1.5, 1.2, 2.3), 62, (1.0, 0.88, 0.74), 0.7)),
        'dia': dict(ambiente=1.0, clave=((1.7, -1.6, 2.3), 34, (0.94, 0.97, 1.0), 1.4), contra=((-1.4, 1.3, 2.4), 46, (1.0, 0.96, 0.90), 0.8)),
        'noche': dict(pantalla=0.62, ambiente=0.10, tinte=(0.55, 0.72, 1.25), clave=((-1.5, -1.6, 1.95), 24, (0.66, 0.78, 1.0), 0.9), contra=((1.5, 1.3, 2.2), 44, (1.0, 0.62, 0.30), 0.5)),
    }

    def ambiente(self):
        c = self.ctx
        d = c.conf.get('ambiente', {})
        cual, l = d.get('fondo', 'loft'), self.LUCES[d.get('luz', 'tarde')]
        self.luz_foto(d.get('ilumina', cual), l['ambiente'], l.get('tinte', (1, 1, 1)))
        self.fondo_foto(cual, 9.0, d.get('z', 1.45), d.get('agranda', 0.62), d.get('fuerza', 1.0 if d.get('luz') != 'noche' else 0.16), d.get('x', 0.0), l.get('tinte'), apaga=d.get('apaga', 0.72))
        self.brillo_pantalla = l.get('pantalla', 0.8)
        s = d.get('lado', 1)
        for k in ('clave', 'contra'):
            (x, y, z), w, col, tam = l[k]
            M.lampara(c, 'AREA', (x * s, y, z), (0, 0, 1.45), watts=w * d.get(k, 1.0), color=col, tam=tam)

    def tintas(self):
        return [(C.lineal('#FFFFFF'), 1.0), (C.legible(self.ac, (0.02, 0.02, 0.02), 5.5), 1.0)]

    def vestir(self, p, a):
        Q.realista(p, self.ctx)
