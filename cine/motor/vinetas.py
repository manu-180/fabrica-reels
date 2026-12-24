import math

import numpy as np
from mathutils import Euler, Vector

from . import formas as F
from . import letras as L
from . import pantallas as P
from . import utileria as U
from .tiempo import atras, caida, lim, mezcla, resorte, ruido, sale, suave, suave5, tiempo_de_caida, tramo

"""Las actuaciones. Cada viñeta arma objetos y muñecos en un escenario de 3 de ancho por 2.4 de alto (origen en el piso,
al centro, mirando a -Y) y los hace actuar entre `e['t0']` y `e['t1']`. Devuelve el alto que ocupa: el título va arriba."""

REG = {}
PI = math.pi
rad = math.radians


def vineta(nombre):
    def d(f):
        REG[nombre] = f
        return f
    return d


class Acto:
    def __init__(self, e):
        self.t0, self.t1 = e['t0'], e['t1']
        d = self.t1 - self.t0
        self.a = self.t0 + 0.25
        self.m = self.t0 + max(0.85, 0.40 * d)
        self.f = max(self.m + 0.35, min(self.t1 - 0.75, self.t0 + 0.66 * d))


def entra(w, o, t, modo='crece', dist=1.4, hz=1.9, am=0.62, sonido=None):
    """Entrada con resorte desde donde se la mande; el lugar final es el que ya tiene."""
    b, s = Vector(o.location), Vector(o.scale)
    if modo == 'crece':
        w.ctx.mover(o, esc=lambda q: tuple(s * max(1e-3, resorte(q - t, hz, am))))
    else:
        v = {'abajo': (0, 0, -1), 'arriba': (0, 0, 1), 'izq': (-1, 0, 0), 'der': (1, 0, 0), 'fondo': (0, 1, 0), 'frente': (0, -1, 0)}[modo]
        v = Vector(v) * dist
        w.ctx.mover(o, loc=lambda q: tuple(b + v * (1 - resorte(q - t, hz, am))), visible=lambda q: q >= t - 0.01)
    if sonido:
        w.ctx.sonido(t + 0.08, sonido)


def cae(w, o, t, altura=3.0, g=30.0, rebote=0.20, giro=0.0, sonido='golpe', vol=0.6):
    """Cae y toca el piso en `t`."""
    b = Vector(o.location)
    t0 = t - tiempo_de_caida(altura, g)
    r0 = tuple(o.rotation_euler)
    w.ctx.mover(o, loc=lambda q: (b.x, b.y, b.z + caida(q - t0, altura, g, rebote)), visible=lambda q: q >= t0,
                rot=(lambda q: (r0[0], r0[1] + giro * (1 - tramo(q, t0, t)) , r0[2])) if giro else None)
    w.ctx.sonido(t, sonido, vol)


def gira(w, o, f):
    w.ctx.mover(o, rot=f)


ANIMO = {
    'feliz': ('festeja', 'risa'), 'triste': ('triste', 'triste'), 'sorpresa': ('sorpresa', 'abierta'), 'piensa': ('piensa', 'recta'), 'desborde': ('agarra-cabeza', 'abierta'),
    'orgullo': ('jarras', 'sonrisa'), 'duda': ('encoge', 'recta'), 'saluda': ('saluda', 'risa'),
}


def actua(m, t, animo, **k):
    g, b = ANIMO[animo]
    m.pose(t, g, **k).boca_en(t + 0.05, b)
    if animo == 'feliz':
        m.salta(t + 0.02, 0.34, 0.44)
    return m


# ---- pantallas ----
def _spinner(w, c, padre, loc, r):
    g = c.grupo('spin', loc, padre)
    n = 22
    c.pon(F.tubo([(r * math.cos(a), 0, r * math.sin(a)) for a in np.linspace(0, 1.45 * PI, n)], r * 0.17, radios=[0.35 + 0.65 * i / (n - 1) for i in range(n)]), 'acento', en=g)
    return g


@vineta('celular')
def celular(w, g, e, d):
    c, a = w.ctx, Acto(e)
    s = e['lado']
    alto, hundido = 3.35, 0.92
    cual = d.get('pantalla', 'web-lista')
    dom, tit = d.get('dominio') or P.t(c, 'negocio').lower().replace(' ', '') + '.com', d.get('nombre')
    lams, cortes = [], []
    if cual == 'web-lenta':
        lams = [P.web_lenta(c, dom, 0.16), P.web_lenta(c, dom, 0.31)]
        cortes = [(a.m, 0)]
    elif cual == 'web-lista':
        lams = [P.web_lenta(c, dom, 0.6), P.web_lista(c, dom, tit)]
        cortes = [(a.a + 0.32, 0.30)]
    elif cual == 'web-vieja':
        lams = [P.web_vieja(c, dom, tit)]
    elif cual == 'buscador':
        q, r, k = d.get('consulta', ''), d.get('resultados') or [], d.get('destacado', 0)
        lams = [P.buscador(c, q, r, k, True), P.buscador(c, q, r, k)]
        cortes = [(a.a + 0.38, 0.32)]
    elif cual == 'chat':
        ms = d['mensajes']
        lams = [P.chat(c, ms, tit, i) for i in range(1, len(ms) + 1)]
        paso = (a.f - a.a) / max(1, len(ms) - 1)
        cortes = [(a.a + 0.1 + paso * i, 0) for i in range(1, len(ms))]
    elif cual == 'avisos':
        ms = d['mensajes']
        lams = [P.avisos(c, ms, d.get('hora', '21:47'), i) for i in range(0, len(ms) + 1)]
        paso = (a.f - a.a) / max(1, len(ms))
        cortes = [(a.a + 0.05 + paso * i, 0) for i in range(len(ms))]
    elif cual == 'agenda':
        fs = d['filas']
        k = d.get('marcada', 0)
        lams = [P.agenda(c, fs, d.get('titulo')), P.agenda(c, fs, d.get('titulo'), k)]
        cortes = [(a.m, 0)]
    t = U.telefono(w, lams, alto, g)
    t.raiz.location = (-s * 0.42, 0.25, -hundido)
    t.raiz.rotation_euler = (0, 0, rad(-s * 13))
    entra(w, t.raiz, a.t0 - 0.12, 'abajo', 2.6, 1.7, 0.66)
    for i, (q, dur) in enumerate(cortes):
        w.pasar(t.p['pantalla'], i + 1, q, dur)
        c.sonido(q + 0.05, 'pop' if cual in ('chat', 'avisos') else 'toque' if dur == 0 else 'desliza', 0.5)
    if cual in ('avisos', 'chat'):
        ts = [q for q, _ in cortes]
        def tiembla(q):
            k = sum(math.exp(-(q - x) * 9) for x in ts if q >= x)
            return (0, rad(1.7 * k * math.sin(q * 62)), 0)
        gira(w, t.p['eje'], tiembla)
    if cual == 'web-lenta':
        sp = _spinner(w, t, t.p['eje'], (0, -0.24, 0.42), 0.21)
        gira(w, sp, lambda q: (0, q * 5.2, 0))
    animo = d.get('animo') or {'web-lenta': 'triste', 'web-lista': 'feliz', 'web-vieja': 'desborde', 'buscador': 'piensa', 'chat': 'desborde', 'avisos': 'desborde', 'agenda': 'feliz'}[cual]
    m = w.prota(g, s * 0.98, -0.42, -s * 34, 1.72)
    m.pose(a.t0 - 0.2, 'piensa' if cual in ('web-lenta', 'buscador') else 'firme', cy=-s * 20)
    if cual == 'web-lenta':
        actua(m, a.m + 0.1, 'triste')
        if d.get('se_va', True) and a.t1 - a.f > 0.5:
            m.camina(a.f, a.t1 + 0.5, (s * 0.98, -0.42), (s * 3.1, -0.55))
            c.sonido(a.f, 'pasos', 0.4)
    else:
        actua(m, (a.a + 0.75) if cual == 'web-lista' else a.m, animo, cy=-s * 12)
    m.hornear()
    return alto - hundido


@vineta('compu')
def compu(w, g, e, d):
    c, a, s = w.ctx, Acto(e), e['lado']
    dom = d.get('dominio') or P.t(c, 'negocio').lower().replace(' ', '') + '.com'
    lams = [P.web_compu(c, dom, d.get('nombre'), False), P.web_compu(c, dom, d.get('nombre'), True)]
    n = U.notebook(w, lams, 2.55, g)
    n.raiz.location = (-s * 0.12, 0.75, 0)
    n.raiz.rotation_euler = (0, 0, rad(-s * 10))
    entra(w, n.raiz, a.t0 - 0.15, 'arriba', 1.2, 1.6, 0.7, 'golpe')
    gira(w, n.p['tapa'], lambda q: (rad(90 - 104 * resorte(q - a.t0 - 0.02, 1.4, 0.72)), 0, 0))
    lista = d.get('estado', 'rapido') != 'lento'
    if lista:
        w.pasar(n.p['pantalla'], 1, a.a + 0.40, 0.30)
        c.sonido(a.a + 0.45, 'desliza', 0.5)
    m = w.prota(g, s * 1.02, -0.72, -s * 25, 1.55)
    m.pose(a.t0 - 0.2, 'firme')
    actua(m, a.m, d.get('animo') or ('orgullo' if lista else 'triste'))
    m.hornear()
    return 1.85


# ---- el negocio ----
@vineta('local')
def negocio(w, g, e, d):
    c, a, s = w.ctx, Acto(e), 1
    l = U.local(w, d.get('nombre') or P.t(c, 'negocio'), g, 2.75)
    l.raiz.location = (-0.12, 0.70, 0)
    l.raiz.rotation_euler = (0, 0, rad(9))
    l.raiz.scale = (0.80,) * 3
    entra(w, l.raiz, a.t0 - 0.2, 'crece', hz=1.6, am=0.6)
    est = d.get('estado', 'abierto')
    abre = est in ('abierto', 'abre')
    t = a.a + 0.25 if est in ('abre', 'cierra') else -9
    k = (lambda q: suave(tramo(q, t, t + 0.25))) if abre else (lambda q: 1 - suave(tramo(q, t, t + 0.25)))
    for n, x in (('luz', 2.4), ('luz2', 1.7)):
        w.encender(l.p[n], lambda q, x=x: 0.05 + x * k(q))
    gira(w, l.p['cartel'], lambda q: (0, 0, PI * (1 - resorte(q - t, 1.6, 0.5)) if abre else PI * resorte(q - t, 1.6, 0.5)))
    if t > 0:
        c.sonido(t, 'campanita', 0.5)
    cli = d.get('cliente')
    due = w.prota(g, 1.10, -0.55, -14, 1.5)
    due.pose(a.t0 - 0.2, 'firme')
    if cli == 'se-va':
        x = w.figurante(g, 0, -0.25, -0.75, 0, 1.45)
        x.pose(a.t0 - 0.2, 'encoge').boca_en(0, 'recta')
        x.camina(a.m - 0.1, a.t1 + 0.4, (-0.25, -0.75), (-2.6, -1.05))
        c.sonido(a.m, 'pasos', 0.4)
        x.hornear()
        actua(due, a.m + 0.35, 'triste', cy=30)
    elif cli == 'entra':
        for i in range(2):
            x = w.figurante(g, i, 0, 0, 0, 1.42)
            q = a.t0 - 0.1 + i * 0.55
            x.camina(q, q + 1.35, (-2.4, -1.0 - 0.2 * i), (-0.55 + 0.62 * i, -0.45 - 0.16 * i), 150)
            x.boca_en(0, 'sonrisa')
            x.hornear()
        actua(due, a.m, 'feliz')
    else:
        actua(due, a.m, d.get('animo') or ('orgullo' if abre else 'triste'))
    due.hornear()
    return 2.62


@vineta('fila')
def fila(w, g, e, d):
    """Lista de espera: el primero pasa por la puerta y los demás avanzan un lugar."""
    c, a, s = w.ctx, Acto(e), 1
    p = U.puerta(w, g, 1.12, 2.10)
    p.raiz.location = (0.98, 0.85, 0)
    p.raiz.rotation_euler = (0, 0, rad(-16))
    entra(w, p.raiz, a.t0 - 0.2, 'crece')
    gira(w, p.p['hoja'], lambda q: (0, 0, -rad(108) * resorte(q - a.a - 0.05, 1.3, 0.7)))
    w.encender(p.p['luz'], lambda q: 2.6 * suave(tramo(q, a.a, a.a + 0.4)))
    c.sonido(a.a, 'puerta', 0.5)
    puestos = [(0.70, -0.12), (0.02, -0.34), (-0.66, -0.56), (-1.34, -0.78)]
    n = 4
    for i in range(n):
        m = (w.prota if i == 1 else lambda *z: w.figurante(z[0], i, *z[1:]))(g, puestos[i][0], puestos[i][1], 62, 1.52)
        m.pose(a.t0 - 0.2, 'firme')
        if i == 0:
            m.camina(a.m, a.m + 0.95, puestos[0], (1.19, 1.58))
            m.boca_en(a.a, 'risa')
        else:
            q = a.m + 0.18 + 0.12 * i
            m.camina(q, q + 0.62, puestos[i], puestos[i - 1], 18 if i == 1 else 55)
            if i == 1:
                actua(m, q + 0.75, 'feliz')
        m.hornear()
    c.sonido(a.m, 'pasos', 0.45)
    return 2.28


@vineta('silla')
def sillas(w, g, e, d):
    """Tres lugares: uno se libera, o alguien lo ocupa."""
    c, a = w.ctx, Acto(e)
    modo = d.get('modo', 'se-ocupa')
    k = 1.28
    xs = (-1.02, 0.0, 1.02)
    for i, x in enumerate(xs):
        q = U.silla(w, 'acento' if i == 1 else 'base', g)
        q.raiz.location = (x, 0.25, 0)
        q.raiz.scale = (k,) * 3
        cae(w, q.raiz, a.t0 + 0.02 + i * 0.09, 1.6, vol=0.35)
    alto = 1.55
    y0 = 0.25 + 0.10
    for i, x in ((0, xs[0]), (2, xs[2])):
        m = w.figurante(g, i, x, y0, 0, alto)
        m.pose(-50, 'sentado', z=0.105).pose(a.m + 0.2 + i * 0.05, cy=(-24 if i == 0 else 24)).boca_en(a.f, 'risa')
        m.hornear()
    m = w.prota(g, 0, 0, 0, alto)
    if modo == 'se-libera':
        m.en(xs[1], y0, 0, 0).pose(-50, 'sentado', z=0.105).boca_en(0, 'recta')
        q = a.a + 0.25
        m.pose(q, 'firme', 0.3, z=0.0, y=-0.32)
        m.camina(q + 0.35, a.t1 + 0.4, (xs[1], -0.32), (2.9, -0.95))
        c.sonido(q + 0.35, 'pasos', 0.4)
        f = U.flecha(w, 0.85, 'acento', g)
        f.raiz.location = (0, -0.05, 1.86)
        f.raiz.rotation_euler = (0, PI / 2, 0)
        z0 = 1.86
        c.mover(f.raiz, loc=lambda t: (-0.25, -0.05, z0 + 0.10 * abs(math.sin((t - a.f) * 5.2)) * math.exp(-(max(0, t - a.f)) * 0.9)), esc=lambda t: max(1e-3, resorte(t - a.f + 0.05, 2.2, 0.55)))
        c.sonido(a.f, 'aviso', 0.5)
    else:
        q = a.t0 + 0.1
        ll = a.m + 0.05
        m.camina(q, ll, (2.6, -0.85), (xs[1], -0.34), 0)
        m.pose(ll + 0.12, 'sentado', 0.34, z=0.105, y=y0).boca_en(ll + 0.2, 'risa')
        c.sonido(q, 'pasos', 0.4)
        c.sonido(ll + 0.25, 'golpe', 0.35)
        m.pose(max(ll + 0.7, a.f), mia=0.30, mis=0.46, mda=0.30, mds=0.46, mif=0.05, mdf=0.05)
    m.hornear()
    return 2.62 if modo == 'se-libera' else 1.80


# ---- tiempo ----
@vineta('almanaque')
def almanaque(w, g, e, d):
    c, a, s = w.ctx, Acto(e), e['lado']
    dias = int(d.get('dias', 30))
    k = U.calendario(w, d.get('mes', 'Marzo'), dias, int(d.get('primero', 2)), 2.32, g)
    k.raiz.location = (-s * 0.22, 0.75, 0.02)
    k.raiz.rotation_euler = (rad(-5), 0, rad(-s * 9))
    entra(w, k.raiz, a.t0 - 0.2, 'arriba', 2.6, 1.6, 0.68, 'golpe')
    modo = d.get('modo', 'marca')
    marc = [int(x) for x in d.get('marcados', [])] or ([dias] if modo == 'marca' else [])
    ficha = F.placa(F.rect_redondo(k.celda * 0.86, k.celda * 0.86, k.celda * 0.20, 6), k.celda * 0.19, k.celda * 0.04, 2)

    def pinta(x, t, dura=False, salto=1.0):
        q = k.p[f'd{x}']
        o = k.pon(ficha, 'acento', (0, -0.004, 0), U.PARADO, en=q)
        nn = U.palabra(w, str(x), k.celda * 0.32, 'sobreacento', q, (0, -k.celda * 0.112, -k.celda * 0.16), 'cuerpo', 0.008, 0.001)
        b = Vector(q.location)
        for z in (o, nn):
            c.mover(z, visible=lambda t_, t=t: t_ >= t)
        c.mover(k.p[f'n{x}'], visible=lambda t_, t=t: t_ < t)
        c.mover(q, loc=lambda t_, b=b, t=t: (b.x, b.y - (0.16 * salto * (resorte(t_ - t, 2.4, 0.45)) if dura else 0.20 * math.sin(PI * tramo(t_, t - 0.06, t + 0.22))), b.z),
                esc=(lambda t_, t=t: 1 + (0.42 * salto) * resorte(t_ - t, 2.4, 0.45)) if dura else None)
    if modo == 'marca':
        muchos = len(marc) > 4
        desde, paso = (a.a + 0.10, (a.f - a.a - 0.10) / (len(marc) - 1)) if muchos else (a.m, 0.22)
        for i, x in enumerate(marc):
            pinta(x, desde + i * paso, True, 1.0 if len(marc) < 3 else 0.5)
            c.sonido(desde + i * paso, 'pop', 0.35 if muchos else 0.6)
    else:
        libres = marc
        orden = [x for x in range(1, dias + 1) if x not in libres]
        paso = (a.f - a.a) / max(1, len(orden)) * 0.9
        for i, x in enumerate(orden):
            pinta(x, -9 if modo == 'libera' else a.a + 0.05 + i * paso)
            if modo != 'libera' and i % 3 == 0:
                c.sonido(a.a + 0.05 + i * paso, 'tic', 0.35)
        for x in libres:
            q = k.p[f'd{x}']
            b = Vector(q.location)
            t = a.m
            if modo == 'libera':
                o = k.pon(ficha, 'acento', (0, -0.004, 0), U.PARADO, en=q)
                c.mover(o, visible=lambda t_, t=t: t_ < t)
            c.mover(q, loc=lambda t_, b=b, t=t: (b.x, b.y - 0.20 * resorte(t_ - t, 2.2, 0.45), b.z), esc=lambda t_, t=t: 1 + 0.42 * resorte(t_ - t, 2.2, 0.45))
            c.sonido(t, 'aviso', 0.5)
    m = w.prota(g, s * 1.10, -0.55, -s * 22, 1.6)
    m.pose(a.t0 - 0.2, 'firme')
    if modo == 'marca' and d.get('animo') is None and len(marc) <= 4:
        m.pose(a.m - 0.05, 'senala-izq' if s > 0 else 'senala-der', cy=s * 24).boca_en(a.m, 'sonrisa')
    else:
        actua(m, a.f if modo == 'llena' or len(marc) > 4 else a.m + 0.2, d.get('animo') or 'feliz')
    m.hornear()
    return k.alto + 0.10


@vineta('reloj')
def reloj(w, g, e, d):
    c, a, s = w.ctx, Acto(e), e['lado']
    modo = d.get('modo', 'corre')
    r = U.reloj(w, 0.98, g)
    r.raiz.location = (-s * 0.34, 0.40, 0)
    entra(w, r.raiz, a.t0 - 0.15, 'crece', hz=1.7, am=0.55)
    v = {'corre': 7.0, 'espera': 0.9, 'suena': 3.0}[modo]
    x0 = -0.9
    fr = a.f if modo == 'suena' else a.t1 + 9
    gm = lambda q: (0, x0 + v * (min(q, fr) - a.t0), 0)
    gira(w, r.p['minuto'], gm)
    gira(w, r.p['hora'], lambda q: (0, 2.2 + (gm(q)[1] - x0) / 12, 0))
    if modo == 'suena':
        c.mover(r.p['eje'], rot=lambda q: (0, rad(5) * math.sin(q * 60) if q >= fr else 0, 0))
        c.sonido(fr, 'alarma', 0.5)
    for i in range(int((a.t1 - a.t0) * 4)):
        c.sonido(a.t0 + 0.25 * i, 'tic', 0.30)
    m = w.prota(g, s * 1.02, -0.42, 0, 1.6)
    if modo == 'corre':
        m.camina(a.t0 - 0.3, a.t1 + 0.6, (-1.5, -0.72), (1.9, -0.80), paso=0.86)
        m.pose(a.t0 - 0.3, incl=13, cejr=0.8).boca_en(0, 'abierta')
        c.sonido(a.t0, 'pasos', 0.45)
    elif modo == 'espera':
        m.pose(a.t0 - 0.2, 'piensa', cy=s * 18).boca_en(0, 'recta')
        m.pose(a.m, 'encoge')
    else:
        m.pose(a.t0 - 0.2, 'firme')
        actua(m, fr, 'sorpresa')
    m.hornear()
    return 2.36


# ---- mensajes, papeles ----
@vineta('mensajes')
def mensajes(w, g, e, d):
    """Le llueven mensajes encima hasta taparlo."""
    c, a = w.ctx, Acto(e)
    ts = d.get('mensajes') or ['Hola?', 'Tenés lugar?', 'A qué hora?']
    m = w.prota(g, 0, 0.10, 0, 1.75)
    m.pose(a.t0 - 0.2, 'sorpresa').boca_en(0, 'abierta')
    m.pose(a.a + 0.45, 'agarra-cabeza').boca_en(a.a + 0.4, 'abierta')
    m.hornear()
    sitios = [(-0.92, 0.42, 0.0, -9, 1.30), (0.95, 0.46, 0.0, 10, 1.30), (-0.62, -0.52, 0.0, 6, 1.22), (0.72, -0.56, 0.0, -7, 1.22), (-1.02, 0.30, 0.62, 5, 1.16), (1.05, 0.34, 0.62, -8, 1.16), (-0.98, 0.42, 1.18, -10, 1.08), (1.02, 0.46, 1.18, 7, 1.08), (-0.70, 0.62, 1.70, 6, 1.0), (0.74, 0.62, 1.70, -5, 1.0)]
    n = min(len(sitios), 10 if a.t1 - a.t0 > 2.6 else 8)
    paso = max(0.09, (a.f - a.t0 - 0.05) / n)
    for i, (x, y, z, gr, an) in enumerate(sitios[:n]):
        txt = ts[i % len(ts)] if i < len(ts) * 2 else None
        rol = 'acento' if i % 3 == 1 else 'blanco'
        b = U.burbuja(w, txt, 'izq' if x < 0 else 'der', rol, 'sobreacento' if rol == 'acento' else 'detalle', an, g)
        b.raiz.location = (x, y, z)
        b.raiz.rotation_euler = (0, rad(gr), rad(-x * 9))
        cae(w, b.raiz, a.t0 + 0.10 + i * paso, 3.0, 34, 0.16, rad(-gr * 2), 'pop', 0.5)
    return 2.30


@vineta('papeles')
def papeles(w, g, e, d):
    c, a, s = w.ctx, Acto(e), e['lado']
    n = 30
    ps = []
    for x, y, q, k in ((-s * 0.50, 0.30, n, 1.15), (s * 1.10, 0.55, 17, 1.05)):
        p = U.pila_papeles(w, q, g, 0.95)
        p.raiz.location = (x, y, 0)
        p.raiz.scale = (k,) * 3
        ps.append(p)
        for i in range(q):
            h = p.p[f'h{i}']
            t = a.t0 - 0.25 + (a.f - a.t0) * (i / q) ** 1.15
            b = Vector(h.location)
            f = i / q
            vaiven = lambda t_, f=f: 0.17 * f * f * math.sin(t_ * 3.0 + 0.6) * tramo(t_, a.a, a.m)
            c.mover(h, loc=lambda t_, b=b, t=t, v=vaiven: (b.x + v(t_), b.y, b.z + 0.9 * (1 - suave(tramo(t_, t - 0.16, t)))), visible=lambda t_, t=t: t_ >= t - 0.16)
            if i % 4 == 0:
                c.sonido(t, 'papel', 0.35)
    m = w.prota(g, s * 0.38, -0.52, s * 8, 1.6)
    m.pose(a.t0 - 0.2, 'sorpresa', cy=s * 18)
    actua(m, a.m, d.get('animo') or 'desborde')
    m.hornear()
    return min(2.42, ps[0].alto * 1.15 + 0.1)


@vineta('carta')
def carta(w, g, e, d):
    c, a, s = w.ctx, Acto(e), e['lado']
    k = U.sobre(w, 2.05, g)
    b = Vector((-s * 0.30, 0.25, 0.42))
    k.raiz.location = tuple(b)
    k.raiz.rotation_euler = (0, 0, rad(-s * 8))
    c.mover(k.raiz, loc=lambda q: tuple(b + Vector((s * 0.7, 0.0, 3.3)) * (1 - resorte(q - a.t0 + 0.15, 1.25, 0.72))), rot=lambda q: (0, rad(-s * 24) * (1 - resorte(q - a.t0 + 0.15, 1.1, 0.42)), rad(-s * 8)))
    c.sonido(a.t0, 'desliza', 0.5)
    h = Vector(k.p['solapa'].location)
    c.mover(k.p['solapa'], loc=lambda q: (h.x, h.y + 0.078 * tramo(q, a.m - 0.2, a.m - 0.05), h.z), rot=lambda q: (rad(-174) * resorte(q - a.m + 0.25, 1.5, 0.85), 0, 0))
    hoja = U.Cosa(w, 'hoja', k.p['eje'])
    hoja.pon(F.placa(F.rect_redondo(1.78, 1.18, 0.03), 0.022, 0.006), 'blanco', rot=U.PARADO)
    U.parrafo(w, d.get('texto') or 'Tenés novedades', 1.50, 0.62, 'detalle', hoja.raiz, (0, -0.018, 0.16), 'titulo', 0.012, tope=0.24)
    c.mover(hoja.raiz, loc=lambda q: (0, 0.010, 0.86 * resorte(q - a.m, 1.5, 0.66)), visible=lambda q: q >= a.m)
    c.sonido(a.m, 'papel', 0.5)
    m = w.prota(g, s * 1.08, -0.45, -s * 28, 1.6)
    m.pose(a.t0 - 0.2, 'firme', cy=-s * 16)
    actua(m, a.m + 0.25, d.get('animo') or 'sorpresa')
    m.hornear()
    return 2.42


@vineta('aviso')
def aviso(w, g, e, d):
    """Suena la campana y salta el recordatorio."""
    c, a, s = w.ctx, Acto(e), e['lado']
    k = U.campana(w, 0.66, g)
    k.raiz.location = (-s * 0.72, 0.35, 0.28)
    entra(w, k.raiz, a.t0 - 0.2, 'crece')
    t = a.a + 0.12
    gira(w, k.p['eje'], lambda q: (0, rad(30) * math.sin((q - t) * 13) * math.exp(-(q - t) * 1.6) if q >= t else 0, 0))
    c.sonido(t, 'campanita', 0.7)
    b = U.burbuja(w, d.get('texto') or 'Mañana tenés turno', 'izq' if s > 0 else 'der', 'blanco', 'detalle', 1.75, g, 0.82)
    b.raiz.location = (s * 0.42, 0.10, 1.42)
    entra(w, b.raiz, a.m - 0.1, 'crece', hz=2.1, am=0.5, sonido='pop')
    m = w.prota(g, s * 0.72, -0.45, -s * 10, 1.42)
    m.pose(a.t0 - 0.2, 'celular')
    actua(m, a.m + 0.25, d.get('animo') or 'feliz')
    m.hornear()
    return 2.36


@vineta('compartir')
def compartir(w, g, e, d):
    """Un aviso que le llega a todos: avión de papel que pasa por encima de cada uno."""
    c, a = w.ctx, Acto(e)
    m = w.prota(g, -1.12, -0.35, 40, 1.6)
    m.pose(a.t0 - 0.2, 'firme', mda=0.10, mdf=-0.2, mds=0.35)
    lanza = a.a + 0.12
    m.pose(lanza, 'senala-der', 0.25, mdf=0.42).boca_en(lanza, 'risa')
    m.hornear()
    dest = [(0.10, 0.30), (0.78, 0.0), (1.36, 0.42)]
    v = U.avion(w, 0.95, g)
    dur = max(1.0, a.f - lanza + 0.25)

    def vuelo(q):
        k = tramo(q, lanza, lanza + dur)
        return (-0.72 + 3.3 * k, -0.30 + 0.25 * k, 1.55 + 0.62 * math.sin(k * PI * 1.15) + 0.10 * math.sin(k * 9))
    c.mover(v.raiz, loc=vuelo, rot=lambda q: (rad(38 + 14 * math.sin(q * 5)), -math.atan2(vuelo(q + 0.02)[2] - vuelo(q - 0.02)[2], 0.12) if lanza < q < lanza + dur else 0, 0), visible=lambda q: q <= lanza + dur)
    c.sonido(lanza, 'vuelo', 0.6)
    bola = F.esfera(1.0, 3)
    for j in range(15):
        t = lanza + dur * (j + 0.5) / 15
        o = w.pieza(bola, 'blanco', g, vuelo(t - 0.10))
        c.mover(o, esc=lambda q, t=t: max(1e-3, 0.036 * min(resorte(q - t, 2.6, 0.6), 1 - tramo(q, t + 0.55, t + 0.95))), visible=lambda q, t=t: t <= q < t + 0.95)
    for i, (x, y) in enumerate(dest):
        p = w.figurante(g, i, x, y, -22, 1.46)
        t = lanza + dur * (x + 0.72) / 3.3
        p.pose(a.t0 - 0.2, 'firme')
        actua(p, t, 'feliz' if i != 1 else 'saluda')
        c.sonido(t, 'pop', 0.4)
        p.hornear()
    return 2.30


@vineta('voz')
def voz(w, g, e, d):
    c, a, s = w.ctx, Acto(e), e['lado']
    k = U.microfono(w, g)
    k.raiz.location = (-s * 0.62, 0.20, 0)
    entra(w, k.raiz, a.t0 - 0.15, 'crece')
    for j in range(3):
        r = 0.62 + j * 0.24
        for lado in (-1, 1):
            o = k.pon(F.tubo([(lado * r * math.cos(q), 0, r * math.sin(q)) for q in np.linspace(-0.62, 0.62, 12)], 0.035), 'acento', (0, 0, 1.76))
            c.mover(o, visible=lambda t, j=j: t > a.a and (int((t - a.a) * 7) - j) % 4 != 3)
    b = U.burbuja(w, d.get('texto') or 'Cancelame la del martes', 'der' if s > 0 else 'izq', 'blanco', 'detalle', 1.55, g, 0.78)
    b.raiz.location = (s * 0.62, -0.05, 1.52)
    entra(w, b.raiz, a.a + 0.15, 'crece', hz=2.1, am=0.5, sonido='pop')
    m = w.prota(g, s * 0.78, -0.35, -s * 26, 1.48)
    m.pose(a.t0 - 0.2, 'encoge').boca_en(a.a, 'abierta').boca_en(a.a + 0.25, 'recta').boca_en(a.a + 0.45, 'abierta').boca_en(a.a + 0.7, 'recta')
    actua(m, a.f, d.get('animo') or 'orgullo')
    m.hornear()
    return 2.40


# ---- cuentas ----
def _ladrillo(w, g, ancho, alto, rol, izq, der, rol_txt, y=0.0, prof=0.34):
    q = U.Cosa(w, 'ladrillo', g)
    q.pon(F.caja(ancho, prof, alto, min(0.09, alto * 0.2), 4), rol)
    yf = -prof / 2 - 0.008
    vt = alto * 0.40
    anv = L.tipo(w.ctx, 'titulo').medir(der)[1] / L.tipo(w.ctx, 'titulo').alto_h * vt if der else 0
    if der:
        U.palabra(w, der, vt, rol_txt, q.raiz, (ancho / 2 - 0.14, yf, alto * 0.30), 'titulo', 0.022, 0.005, 'd')
    if izq:
        libre = ancho - 0.36 - anv
        U.parrafo(w, izq, libre, alto * 0.62, rol_txt, q.raiz, (-ancho / 2 + 0.14 + libre / 2, yf, alto * 0.50), 'cuerpo', 0.014, tope=alto * 0.27, ancla='l')
    q.ancho, q.alto = ancho, alto
    return q


@vineta('cuenta')
def cuenta(w, g, e, d):
    """La cuenta, un ladrillo por renglón, y el resultado que cae abajo de todo."""
    c, a, s = w.ctx, Acto(e), e['lado']
    filas, total = d['filas'], d['total']
    n = len(filas)
    h, ht = min(0.50, 1.55 / n), 0.66
    W = 2.72
    z = ht + 0.05 + (n - 1) * (h + 0.05)
    fin = min(a.f, a.t0 + 0.5 + 0.55 * n + 0.45)
    paso = (fin - a.t0 - 0.45) / n
    for i, f in enumerate(filas):
        q = _ladrillo(w, g, W, h, 'blanco' if i % 2 == 0 else 'base', f['concepto'], f['valor'], 'detalle')
        q.raiz.location = (0, 0.45, z)
        t = a.t0 - 0.05 + i * paso
        entra(w, q.raiz, t, 'der', 3.4, 1.8, 0.74)
        c.sonido(t + 0.16, 'golpe', 0.45)
        z -= h + 0.05
    q = _ladrillo(w, g, W + 0.20, ht, 'acento', total['concepto'], total['valor'], 'sobreacento', prof=0.44)
    q.raiz.location = (0, 0.42, 0)
    c.mover(q.raiz, loc=lambda t: (0, 0.42 - 3.0 * (1 - suave5(tramo(t, fin - 0.22, fin))), 0.9 * (1 - tramo(t, fin - 0.22, fin)) ** 2), esc=lambda t: 1 + 0.05 * math.exp(-max(0, t - fin) * 9) * math.cos(max(0, t - fin) * 26), visible=lambda t: t >= fin - 0.22)
    c.sonido(fin, 'impacto', 0.7)
    return ht + n * (h + 0.05) + 0.05


@vineta('recibo')
def recibo(w, g, e, d):
    c, a, s = w.ctx, Acto(e), e['lado']
    fs = [(f['concepto'], f['valor']) for f in d['filas']]
    tot = d.get('total')
    H = 2.42
    r = U.papel_curvo(w, P.recibo(c, fs, (tot['concepto'], tot['valor']) if tot else None, d.get('titulo'), h=1300), 1.52, H, g)
    b = Vector((-s * 0.45, 0.35, 0.02))
    r.raiz.location = tuple(b)
    r.raiz.rotation_euler = (0, 0, rad(-s * 12))
    entra(w, r.raiz, a.t0 - 0.2, 'arriba', 3.0, 1.35, 0.78)
    c.sonido(a.t0, 'papel', 0.6)
    k = d.get('marca')
    if k is not None:
        alto = min(230, (1300 - 290 - (330 if tot else 60)) / max(1, len(fs))) / 1300 * H
        z = H - 290 / 1300 * H - alto * (k + 0.44)
        o = U.Cosa(w, 'marca', r.raiz)
        o.pon(F.placa([F.rect_redondo(1.50, alto * 0.98, 0.09), F.rect_redondo(1.40, alto * 0.98 - 0.10, 0.05)], 0.06, 0.02), 'rojo', rot=U.PARADO)
        o.raiz.location = (0, -0.16, z)
        entra(w, o.raiz, a.m, 'crece', hz=2.3, am=0.5, sonido='pop')
    m = w.prota(g, s * 0.98, -0.40, -s * 30, 1.62)
    m.pose(a.t0 - 0.2, 'piensa', cy=-s * 14).boca_en(0, 'recta')
    actua(m, a.m + 0.15, d.get('animo') or 'sorpresa')
    m.hornear()
    return H + 0.04


@vineta('calculadora')
def calculadora(w, g, e, d):
    c, a, s = w.ctx, Acto(e), e['lado']
    val = str(d.get('valor', '17 %'))
    vis = [P.rotulo(c, '0', '#10131A', '#FFFFFF', 780, 240), P.rotulo(c, val, '#10131A', '#FFFFFF' if P.C.contraste(c.conf['paleta']['acento'], '#10131A') < 3 else c.conf['paleta']['acento'], 780, 240)]
    k = U.calculadora(w, vis, 2.42, g)
    k.raiz.location = (-s * 0.36, 0.30, 0)
    k.raiz.rotation_euler = (rad(-6), 0, rad(-s * 14))
    entra(w, k.raiz, a.t0 - 0.2, 'crece', hz=1.7, am=0.58)
    ts = ['7', '×', '4', '%', '=']
    fin = a.m + 0.1
    for i, x in enumerate(ts):
        t = a.a + 0.05 + (fin - a.a - 0.05) * i / (len(ts) - 1)
        q = k.p[f't{x}']
        b = Vector(q.location)
        c.mover(q, loc=lambda t_, b=b, t=t: (b.x, b.y + 0.075 * math.sin(PI * tramo(t_, t - 0.07, t + 0.12)), b.z))
        c.sonido(t, 'tecla', 0.55)
    w.pasar(k.p['pantalla'], 1, fin + 0.04, 0)
    c.sonido(fin + 0.06, 'aviso', 0.5)
    m = w.prota(g, s * 1.05, -0.42, -s * 26, 1.55)
    m.pose(a.t0 - 0.2, 'senala-izq' if s > 0 else 'senala-der', cy=s * 20)
    actua(m, fin + 0.15, d.get('animo') or 'sorpresa')
    m.hornear()
    return 2.44


@vineta('torta')
def torta(w, g, e, d):
    """Un porcentaje como porción que se separa."""
    c, a, s = w.ctx, Acto(e), e['lado']
    p = float(d.get('porcentaje', 17))
    k = U.torta(w, max(0.03, min(0.97, p / 100)), 1.16, g, 0.40)
    q = c.vacio('inclina', g)
    q.location = (0, 0.55, 0.92)
    k.raiz.parent = q
    k.raiz.location = (0, 0, -0.2)
    q.rotation_euler = (rad(52), 0, 0)
    entra(w, q, a.t0 - 0.2, 'crece', hz=1.6, am=0.6)
    c.mover(k.raiz, rot=lambda t: (0, 0, rad(-120) * (1 - resorte(t - a.t0 + 0.2, 0.9, 0.85))))
    c.mover(k.p['parte'], loc=lambda t: (0, -0.42 * resorte(t - a.m, 2.0, 0.5), 0.10 * resorte(t - a.m, 2.0, 0.5)))
    c.sonido(a.m, 'pop', 0.7)
    txt = d.get('texto') or f'{p:g} %'
    o = U.palabra(w, txt, 0.50, 'detalle', g, (0, -0.95, 0.04), 'titulo', 0.10, 0.02)
    entra(w, o, a.m + 0.08, 'crece', hz=2.1, am=0.5)
    m = w.prota(g, s * 1.22, -0.35, -s * 24, 1.35)
    m.pose(a.t0 - 0.2, 'firme')
    actua(m, a.m + 0.2, d.get('animo') or 'sorpresa')
    m.hornear()
    return 2.10


@vineta('monedas')
def monedas(w, g, e, d):
    c, a, s = w.ctx, Acto(e), e['lado']
    modo = d.get('modo', 'suben')
    sim = d.get('simbolo', '$')
    if modo == 'vuelve':
        k = U.moneda(w, 0.62, sim, g)
        y, z = -0.35, 0.62
        x0, x1 = -s * 2.9, -s * 0.52
        t = a.a + 0.05
        T = a.m + 0.25 - t
        pos = lambda q: x0 + (x1 - x0) * sale(tramo(q, t, t + T), 2)
        c.mover(k.raiz, loc=lambda q: (pos(q), y, z), rot=lambda q: (0, (pos(q) - x1) / 0.62, 0))
        c.sonido(t, 'moneda-rueda', 0.6)
        c.sonido(t + T, 'moneda', 0.8)
        m = w.prota(g, s * 0.62, -0.10, -s * 38, 1.70)
        m.pose(a.t0 - 0.2, 'firme', cy=-s * 22)
        m.pose(a.a + 0.2, 'sorpresa')
        actua(m, t + T + 0.02, 'feliz')
        m.hornear()
        return 2.0
    ns = (5, 9, 14) if modo == 'suben' else (14, 9, 5)
    if s < 0:
        ns = ns[::-1]
    for j, n in enumerate(ns):
        p = U.pila_monedas(w, n, 0.40, g)
        p.raiz.location = (-1.02 + j * 0.90 if s > 0 else 1.02 - (2 - j) * 0.90, 0.35, 0)
        orden = j if s > 0 else 2 - j
        for i in range(n):
            h = p.p[f'm{i}']
            t = a.t0 + 0.02 + orden * 0.34 + i * 0.045
            b = Vector(h.location)
            t0 = t - 0.26
            c.mover(h, loc=lambda q, b=b, t0=t0: (b.x, b.y, b.z + caida(q - t0, 1.4, 41, 0.05)), visible=lambda q, t0=t0: q >= t0)
            if i % 3 == 0:
                c.sonido(t, 'moneda', 0.30)
    m = w.prota(g, s * 0.86, -0.60, -s * 16, 1.42)
    m.pose(a.t0 - 0.2, 'firme')
    actua(m, a.f - 0.1, d.get('animo') or ('feliz' if modo == 'suben' else 'triste'))
    m.hornear()
    return 1.85


@vineta('balanza')
def balanza(w, g, e, d):
    c, a = w.ctx, Acto(e)
    k = U.balanza(w, g, 2.75)
    k.raiz.location = (0, 0.35, 0.0)
    entra(w, k.raiz, a.t0 - 0.2, 'crece')
    gana = -1 if d.get('gana', 'der') == 'izq' else 1
    f = lambda q: rad(13) * gana * resorte(q - a.m, 0.85, 0.32)
    gira(w, k.p['brazo'], lambda q: (0, f(q), 0))
    for n, lado in (('izq', -1), ('der', 1)):
        gira(w, k.p[n], lambda q: (0, -f(q), 0))
        txt = (d.get(n) or '').strip()
        q = U.Cosa(w, 'pesa', k.p[n])
        q.pon(F.caja(0.86, 0.42, 0.50, 0.08), 'acento' if lado == gana else 'blanco', (0, 0, -0.93))
        if txt:
            U.parrafo(w, txt, 0.76, 0.27, 'sobreacento' if lado == gana else 'detalle', q.raiz, (0, -0.218, -0.61), 'cuerpo', 0.01, tope=0.14)
        b = Vector(q.raiz.location)
        t = a.a + (0.05 if lado != gana else 0.05) + (0.0 if lado != gana else max(0.2, a.m - a.a - 0.1))
        c.mover(q.raiz, loc=lambda z, b=b, t=t: (b.x, b.y, b.z + 1.7 * (1 - suave(tramo(z, t - 0.2, t)))), visible=lambda z, t=t: z >= t - 0.2)
        c.sonido(t, 'golpe', 0.5)
    m = w.prota(g, 0.0, -0.72, 0, 1.25)
    m.pose(a.t0 - 0.2, 'piensa')
    m.pose(a.m + 0.1, 'senala-der' if gana > 0 else 'senala-izq').boca_en(a.m + 0.1, 'risa')
    m.hornear()
    return 2.10


@vineta('tope')
def tope(w, g, e, d):
    """Algo que crece y choca contra un límite."""
    c, a, s = w.ctx, Acto(e), e['lado']
    H = 1.75
    x = -s * 0.42
    b = U.barra(w, H, 0.86, 'acento', g)
    b.raiz.location = (x, 0.35, 0)
    t = a.m
    c.mover(b.p['eje'], esc=lambda q: (1, 1, max(0.02, (0.16 + 0.84 * suave(tramo(q, a.t0 - 0.1, t)) ** 1.3) - 0.05 * math.exp(-max(0, q - t) * 7) * math.sin(max(0, q - t) * 30) * (1 if q > t else 0))))
    l = U.Cosa(w, 'limite', g)
    l.pon(F.caja(2.45, 0.30, 0.17, 0.05), 'detalle', (0, 0.35, H + 0.02))
    for q in (-1, 1):
        l.pon(F.cilindro(0.065, H + 0.05, 0.02, 32), 'metal', (q * 1.12, 0.35, 0))
    U.parrafo(w, d.get('texto') or 'Tope 20 %', 2.1, 0.34, 'detalle', l.raiz, (0, 0.30, H + 0.44), 'titulo', 0.05, tope=0.34)
    entra(w, l.raiz, a.t0 - 0.2, 'arriba', 2.2, 1.6, 0.7)
    c.sonido(t, 'impacto', 0.7)
    m = w.prota(g, s * 0.66, -0.35, -s * 16, 1.42)
    m.pose(a.t0 - 0.2, 'sorpresa', cy=-s * 16)
    actua(m, t + 0.12, d.get('animo') or 'orgullo')
    m.hornear()
    return 2.42


# ---- elegir ----
@vineta('comparacion')
def comparacion(w, g, e, d):
    """Dos fichas: la mala se cae de espaldas, la buena da un paso al frente."""
    c, a = w.ctx, Acto(e)
    W, H = 1.44, 1.76
    fin = min(a.t1 - 0.6, a.f + 0.1)
    for lado, k, bien in ((-1, 'izq', False), (1, 'der', True)):
        q = U.Cosa(w, 'ficha', g)
        q.pon(F.placa(F.rect_redondo(W, H, 0.09), 0.10, 0.025), 'blanco', (0, 0, H / 2), U.PARADO)
        w.impreso(W - 0.05, H - 0.05, 0.07, P.ficha(c, d[k]['titulo'], d[k]['items'], bien, h=1100), q.raiz, (0, -0.0515, H / 2))
        t = a.t0 - 0.15 if lado < 0 else a.t0 + 0.12
        b = Vector((lado * 0.765, 0.35, 0.0))
        q.raiz.location = tuple(b)
        if bien:
            c.mover(q.raiz, loc=lambda z, b=b, t=t: (b.x * (1 - 0.22 * suave(tramo(z, fin, fin + 0.35))), b.y - 0.62 * resorte(z - fin, 1.6, 0.6), b.z - 2.4 * (1 - resorte(z - t, 1.7, 0.68))),
                    esc=lambda z: 1 + 0.10 * resorte(z - fin, 1.6, 0.55), rot=lambda z: (0, 0, rad(-7)))
        else:
            c.mover(q.raiz, loc=lambda z, b=b, t=t: (b.x, b.y, b.z - 2.4 * (1 - resorte(z - t, 1.7, 0.68)) + 0.05), rot=lambda z: (-rad(88) * min(1.0, tramo(z, fin - 0.05, fin + 0.33) ** 2.2 + 0.05 * math.sin(PI * tramo(z, fin + 0.33, fin + 0.55))), 0, rad(7)))
        c.sonido(t + 0.12, 'desliza', 0.4)
    c.sonido(fin + 0.33, 'golpe', 0.7)
    m = w.prota(g, -2.6, -0.62, 0, 1.40)
    m.camina(fin + 0.02, fin + 0.55, (-2.6, -0.62), (-0.86, -0.62), 24)
    actua(m, fin + 0.56, 'feliz')
    m.hornear()
    return H + 0.12


@vineta('busqueda')
def busqueda(w, g, e, d):
    """La lupa recorre los negocios y se queda con uno; le cae el pin."""
    c, a, s = w.ctx, Acto(e), 1
    xs = (-1.05, 0.0, 1.05)
    k = int(d.get('destacado', 2)) % 3
    for i, x in enumerate(xs):
        q = U.Cosa(w, 'casita', g)
        q.raiz.location = (x, 0.55 if i != k else 0.45, 0)
        rol = 'acento' if i == k else 'base'
        q.pon(F.caja(0.80, 0.62, 0.80, 0.05), rol)
        q.pon(F.placa([(-0.50, 0), (0.50, 0), (0, 0.44)], 0.76, 0.04), 'detalle' if i != k else 'blanco', (0, 0, 0.79), U.PARADO)
        q.pon(F.placa(F.rect_redondo(0.22, 0.42, 0.03), 0.05, 0.01), 'blanco' if i == k else 'plomo', (0.16, -0.315, 0.23), U.PARADO)
        q.pon(F.placa(F.rect_redondo(0.24, 0.22, 0.03), 0.05, 0.01), 'blanco' if i == k else 'plomo', (-0.17, -0.315, 0.50), U.PARADO)
        entra(w, q.raiz, a.t0 - 0.2 + i * 0.06, 'abajo', 1.3, 1.7, 0.66)
    lu = U.lupa(w, 0.46, g)
    fin = a.m + 0.15
    ruta = [xs[0], xs[1 if k != 1 else 2], xs[k]]

    def donde(q):
        u = tramo(q, a.t0 - 0.1, fin) * 2
        i = min(1, int(u))
        return ruta[i] + (ruta[i + 1] - ruta[i]) * suave5(lim(u - i))
    c.mover(lu.raiz, loc=lambda q: (donde(q) - 0.0, -0.45, -0.52 + 0.10 * math.sin(q * 3)), esc=lambda q: 1 + 0.12 * resorte(q - fin, 2, 0.5))
    c.sonido(a.t0, 'desliza', 0.4)
    pi = U.pin(w, 0.95, g)
    pi.raiz.location = (xs[k], 0.45, 1.24)
    cae(w, pi.raiz, fin + 0.22, 2.2, 34, 0.18, 0, 'pop', 0.7)
    m = w.prota(g, xs[k] + (0.62 if k < 2 else -0.62), -0.75, 0, 1.12)
    m.pose(a.t0 - 0.2, 'firme')
    actua(m, fin + 0.30, d.get('animo') or 'feliz')
    m.hornear()
    return 2.22


@vineta('candado')
def candado(w, g, e, d):
    c, a, s = w.ctx, Acto(e), e['lado']
    k = U.candado(w, 1.36, g)
    k.raiz.location = (-s * 0.40, 0.25, 0)
    entra(w, k.raiz, a.t0 - 0.2, 'crece')
    z = Vector(k.p['arco'].location)
    c.mover(k.p['arco'], loc=lambda q: (z.x, z.y, z.z + 0.30 * (1 - tramo(q, a.m - 0.07, a.m)) + 0.02 * math.sin(max(0, q - a.m) * 40) * math.exp(-max(0, q - a.m) * 14)))
    c.sonido(a.m, 'candado', 0.8)
    c.mover(k.raiz, rot=lambda q: (0, 0, rad(-s * 14)), esc=lambda q: max(1e-3, resorte(q - a.t0 + 0.2, 1.9, 0.62)) * (1 + 0.06 * math.exp(-max(0, q - a.m) * 9) * (1 if q > a.m else 0)))
    m = w.prota(g, s * 0.92, -0.42, -s * 16, 1.66)
    m.pose(a.t0 - 0.2, 'firme')
    actua(m, a.m + 0.15, d.get('animo') or 'orgullo')
    m.hornear()
    return 2.22


@vineta('cartel')
def cartel(w, g, e, d):
    """Un cartel que cae del cielo y se clava: para un dominio, una fecha, un nombre."""
    c, a, s = w.ctx, Acto(e), e['lado']
    q = U.Cosa(w, 'cartel', g)
    W, H = 2.75, 0.92
    q.pon(F.caja(0.15, 0.15, 1.95, 0.03), 'madera', (-0.62, 0.06, -0.12))
    q.pon(F.caja(0.15, 0.15, 1.95, 0.03), 'madera', (0.62, 0.06, -0.12))
    q.pon(F.placa(F.rect_redondo(W, H, 0.12), 0.16, 0.035), 'acento', (0, -0.05, 1.60), U.PARADO)
    U.parrafo(w, d.get('texto') or P.t(c, 'negocio'), W - 0.34, H * 0.62, 'sobreacento', q.raiz, (0, -0.145, 1.60), 'titulo', 0.05, tope=0.46)
    q.raiz.location = (0, 0.35, 0)
    t = a.t0 + 0.16
    b = Vector(q.raiz.location)
    c.mover(q.raiz, loc=lambda z: (b.x, b.y, b.z + caida(z - t + tiempo_de_caida(4, 60), 4, 60, 0.0)), rot=lambda z: (0, rad(3.4) * math.sin(max(0, z - t) * 24) * math.exp(-max(0, z - t) * 5.5), 0))
    c.sonido(t, 'impacto', 0.8)
    m = w.prota(g, s * 0.0, -0.55, 0, 1.38)
    m.pose(a.t0 - 0.2, 'sorpresa')
    actua(m, a.m, d.get('animo') or 'orgullo')
    m.hornear()
    return 2.12


# ---- momentos ----
@vineta('taller')
def taller(w, g, e, d):
    """La clase: el torno que gira, el atril, los alumnos."""
    c, a, s = w.ctx, Acto(e), 1
    k = U.torno_alfarero(w, g)
    k.raiz.location = (-0.42, -0.25, 0)
    entra(w, k.raiz, a.t0 - 0.2, 'crece')
    k.p['giro'].scale = (0.80, 0.80, 0.74)
    gira(w, k.p['giro'], lambda q: (0, 0, q * 7.5))
    c.sonido(a.t0, 'torno', 0.35)
    m = w.prota(g, -0.42, 0.50, 0, 1.62)
    m.pose(a.t0 - 0.3, 'dos-manos', mda=-0.02, mia=-0.02, mds=-0.26, mis=-0.26, incl=8, cp=16)
    m.pose(a.m, 'saluda', mia=-0.02, mif=0.36, mis=-0.26).boca_en(a.m, 'risa')
    m.hornear()
    t = U.atril(w, g, 1.55)
    t.raiz.location = (0.98, 0.35, 0)
    t.raiz.rotation_euler = (0, 0, rad(-22))
    entra(w, t.raiz, a.t0 - 0.1, 'crece')
    p = w.figurante(g, 1, 0.72, -0.62, 152, 1.38)
    p.pose(a.t0 - 0.2, 'senala-der', mdf=0.34, mda=0.12)
    p.pose(a.m + 0.1, mds=0.24).pose(a.m + 0.4, mds=0.02).pose(a.f, mds=0.2)
    p.hornear()
    for i, (x, f) in enumerate(((-1.42, 0), (-1.18, 2))):
        j = U.jarron(w, 'barro' if i == 0 else 'blanco', 0.44 + 0.10 * i, g, f)
        j.raiz.location = (x, 0.55 - 0.42 * i, 0)
        entra(w, j.raiz, a.t0 + 0.05 + 0.08 * i, 'crece')
    return 2.0


@vineta('venta')
def venta(w, g, e, d):
    c, a, s = w.ctx, Acto(e), e['lado']
    k = U.mostrador(w, 1.95, g)
    k.raiz.location = (-s * 0.25, 0.05, 0)
    entra(w, k.raiz, a.t0 - 0.2, 'abajo', 1.2, 1.7, 0.7)
    m = w.prota(g, -s * 0.25, 0.62, 0, 1.70)
    m.pose(a.t0 - 0.2, 'firme')
    b = U.bolsa(w, 'acento', 0.62, g)
    b.raiz.location = (-s * 0.62, 0.0, 0.69)
    cae(w, b.raiz, a.a + 0.15, 1.8, 30, 0.2, 0, 'golpe', 0.5)
    q = U.caja_envio(w, 0.62, g)
    q.raiz.location = (s * 0.22, 0.02, 0.69)
    cae(w, q.raiz, a.a + 0.38, 1.8, 30, 0.2, 0, 'golpe', 0.5)
    n = 6
    for i in range(n):
        z = U.moneda(w, 0.15, '$', g)
        t = a.m + 0.05 * i
        an = -0.9 + 1.8 * i / (n - 1)
        c.mover(z.raiz, loc=lambda u, t=t, an=an: (-s * 0.25 + an * 1.25 * tramo(u, t, t + 0.85), -0.2, 0.95 + 3.9 * max(0, u - t) - 4.6 * max(0, u - t) ** 2), rot=lambda u, i=i: (u * 6 + i, 0, u * 9), visible=lambda u, t=t: t <= u and 0.95 + 3.9 * (u - t) - 4.6 * (u - t) ** 2 > 0.0)
    c.sonido(a.m, 'caja-registradora', 0.7)
    actua(m, a.m + 0.05, 'feliz')
    m.hornear()
    x = w.figurante(g, 0, s * 1.22, -0.50, -s * 55, 1.42)
    x.pose(a.t0 - 0.2, 'firme')
    actua(x, a.m + 0.25, 'saluda')
    x.hornear()
    return 2.20


@vineta('viaje')
def viaje(w, g, e, d):
    c, a, s = w.ctx, Acto(e), 1
    k = U.sombrilla(w, g, 2.30, 1.16)
    k.raiz.location = (-0.45, 0.72, 0)
    k.raiz.rotation_euler = (0, rad(9), 0)
    entra(w, k.raiz, a.t0 - 0.2, 'crece', hz=1.5, am=0.58, sonido='pop')
    r = U.reposera(w, g)
    r.raiz.location = (-0.35, 0.05, 0)
    r.raiz.rotation_euler = (0, 0, rad(38))
    r.raiz.scale = (1.12,) * 3
    v = U.valija(w, g, 0.86)
    v.raiz.location = (1.12, -0.05, 0)
    v.raiz.rotation_euler = (0, 0, rad(-24))
    entra(w, v.raiz, a.t0 - 0.1, 'der', 2.2, 1.5, 0.72, 'desliza')
    m = w.prota(g, 0, 0, 0, 1.5)
    x0, y0 = -0.50, 0.23
    ll = a.a + 0.65
    m.camina(a.t0 - 0.3, ll, (2.2, -0.95), (0.22, -0.72), 38)
    m.pose(ll + 0.10, 'sentado', 0.34, z=0.10, x=x0 + 0.05, y=y0 - 0.05, incl=-24, cp=10, mia=0.22, mif=-0.05, mis=0.34, mda=0.22, mdf=-0.05, mds=0.34).boca_en(ll + 0.2, 'risa')
    c.sonido(a.t0, 'mar', 0.5)
    m.hornear()
    return 2.32


@vineta('puerta')
def puerta(w, g, e, d):
    c, a, s = w.ctx, Acto(e), 1
    p = U.puerta(w, g, 1.36, 2.24)
    p.raiz.location = (0.10, 0.62, 0)
    entra(w, p.raiz, a.t0 - 0.2, 'crece')
    gira(w, p.p['hoja'], lambda q: (0, 0, -rad(112) * resorte(q - a.a - 0.12, 0.9, 0.78)))
    w.encender(p.p['luz'], lambda q: 5.0 * suave(tramo(q, a.a + 0.05, a.a + 0.6)))
    c.sonido(a.a, 'puerta', 0.7)
    m = w.prota(g, 0.40, -0.95, 180 - 10, 1.62)
    m.pose(a.t0 - 0.2, 'firme')
    m.pose(a.a + 0.2, 'sorpresa')
    m.camina(a.f - 0.25, a.t1 + 0.4, (0.40, -0.95), (0.10, 1.25))
    m.hornear()
    return 2.42


@vineta('despegue')
def despegue(w, g, e, d):
    c, a, s = w.ctx, Acto(e), e['lado']
    k = U.cohete(w, 1.95, g)
    t = a.m
    x = -s * 0.35
    z = lambda q: 0.25 + (0.0 if q < t else 3.4 * (q - t) ** 2.0)
    c.mover(k.raiz, loc=lambda q: (x + 0.018 * math.sin(q * 71) * tramo(q, a.a, t), 0.35, z(q) * 1.0), esc=lambda q: max(1e-3, resorte(q - a.t0 + 0.2, 1.8, 0.6)))
    ll = k.grupo('llama')
    f1 = k.pon(U._torneado([(0.01, -0.62), (0.10, -0.38), (0.15, -0.12), (0.12, 0.04)], 40, 14), 'luzcalida', en=ll)
    c.mover(ll, esc=lambda q: (1, 1, max(1e-3, (0.8 + 0.25 * math.sin(q * 57) + 0.9 * tramo(q, t, t + 0.4)) * tramo(q, t - 0.35, t - 0.1))))
    r = c.rnd
    bola = F.esfera(1.0, 3)
    for i in range(18):
        an, v, q0, tam = r.uniform(0, 2 * PI), r.uniform(0.5, 1.5), t - 0.32 + i * 0.045, r.uniform(0.16, 0.34)
        o = k.w.pieza(bola, 'nube', g)
        c.mover(o, loc=lambda q, an=an, v=v, q0=q0: (x + math.cos(an) * v * sale(tramo(q, q0, q0 + 1.3)), 0.35 + math.sin(an) * v * 0.7 * sale(tramo(q, q0, q0 + 1.3)), 0.10 + 0.32 * tramo(q, q0, q0 + 1.3)),
                esc=lambda q, q0=q0, tam=tam: max(1e-3, tam * sale(tramo(q, q0, q0 + 0.35)) * (1 - tramo(q, q0 + 0.45, q0 + 1.15))), visible=lambda q, q0=q0: q >= q0)
    c.sonido(t - 0.3, 'cohete', 0.7)
    m = w.prota(g, s * 0.95, -0.50, -s * 24, 1.52)
    m.pose(a.t0 - 0.2, 'firme')
    m.pose(t, 'sorpresa', cp=-24, cy=-s * 12).boca_en(t, 'abierta')
    actua(m, t + 0.55, 'feliz', cp=-24)
    m.hornear()
    return 2.28


@vineta('titular')
def titular(w, g, e, d):
    """Sólo el título y el protagonista: el que manda es el texto."""
    a, s = Acto(e), e['lado']
    m = w.prota(g, s * 0.78, -0.45, -s * 12, 1.66)
    an = d.get('animo') or 'piensa'
    m.pose(a.t0 - 0.4, 'firme')
    actua(m, a.t0 + (0.10 if e['i'] == 0 else 0.45), an)
    if a.t1 - a.t0 > 2.4:
        m.pose(a.f, 'senala-arriba')
    m.hornear()
    return 1.74
