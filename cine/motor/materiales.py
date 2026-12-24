import bpy

from . import color as C


class Mat:
    """Armador de materiales. Si el mundo define `ctx.niebla`, todos se pierden en la bruma con la distancia."""

    def __init__(self, ctx, nombre):
        self.ctx = ctx
        self.m = bpy.data.materials.new(nombre)
        if self.m.node_tree is None:
            self.m.use_nodes = True
        self.t = self.m.node_tree
        self.t.nodes.clear()

    def n(self, tipo, nombre=None, **props):
        x = self.t.nodes.new('ShaderNode' + tipo)
        if nombre:
            x.name = nombre
        for k, v in props.items():
            setattr(x, k, v)
        return x

    def une(self, a, b):
        self.t.links.new(a, b)

    def sube(self, op, a, b=None, tope=False):
        """Un nodo de cuentas; `a` y `b` son enchufes o números."""
        x = self.n('Math', operation=op, use_clamp=tope)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                x.inputs[i].default_value = v
            else:
                self.une(v, x.inputs[i])
        return x.outputs[0]

    def mix(self, fac, a, b, modo='MIX'):
        x = self.n('Mix', data_type='RGBA', blend_type=modo)
        for enchufe, v in ((x.inputs[0], fac), (x.inputs[6], a), (x.inputs[7], b)):
            if isinstance(v, (int, float)):
                enchufe.default_value = v
            elif isinstance(v, (tuple, list)):
                enchufe.default_value = (*v[:3], 1)
            else:
                self.une(v, enchufe)
        return x.outputs[2]

    def rampa(self, fac, paradas):
        x = self.n('ValToRGB')
        cr = x.color_ramp
        while len(cr.elements) < len(paradas):
            cr.elements.new(0.5)
        for e, (p, c) in zip(cr.elements, paradas):
            e.position = p
            e.color = (*c, 1) if not isinstance(c, (int, float)) else (c, c, c, 1)
        self.une(fac, x.inputs[0])
        return x.outputs[0]

    def coord(self, cual='Object', escala=1.0, azar=False):
        """Coordenadas de textura. `azar` corre la textura en cada objeto para que no se repita el dibujo."""
        tc = self.n('TexCoord').outputs[cual]
        mp = self.n('Mapping')
        mp.inputs['Scale'].default_value = (escala,) * 3 if isinstance(escala, (int, float)) else escala
        self.une(tc, mp.inputs['Vector'])
        if azar:
            r = self.n('ObjectInfo').outputs['Random']
            c = self.n('CombineXYZ')
            for i, f in enumerate((37.0, 91.0, 53.0)):
                self.une(self.sube('MULTIPLY', r, f), c.inputs[i])
            self.une(c.outputs[0], mp.inputs['Location'])
        return mp.outputs[0]

    def ruido(self, vec, escala=5.0, detalle=4.0, rug=0.5, dist=0.0, w=None, nombre=None):
        x = self.n('TexNoise', nombre, noise_dimensions='4D' if w is not None else '3D')
        x.inputs['Scale'].default_value = escala
        x.inputs['Detail'].default_value = detalle
        x.inputs['Roughness'].default_value = rug
        x.inputs['Distortion'].default_value = dist
        if w is not None:
            x.inputs['W'].default_value = w
        self.une(vec, x.inputs['Vector'])
        return x.outputs[0]

    def relieve(self, altura, fuerza=0.3, dist=0.05, previa=None):
        x = self.n('Bump')
        x.inputs['Strength'].default_value = fuerza
        x.inputs['Distance'].default_value = dist
        self.une(altura, x.inputs['Height'])
        if previa is not None:
            self.une(previa, x.inputs['Normal'])
        return x.outputs[0]

    def cuerpo(self, color, rug=0.5, metal=0.0, capa=0.0, capa_rug=0.06, trans=0.0, ior=1.45, sss=0.0, pelusa=0.0, normal=None, emis=None, fuerza=0.0, espec=0.5, sss_escala=0.05, nombre='cuerpo'):
        b = self.n('BsdfPrincipled', nombre)
        for k, v in (('Base Color', color), ('Roughness', rug), ('Metallic', metal), ('Coat Weight', capa), ('Coat Roughness', capa_rug), ('Transmission Weight', trans), ('IOR', ior),
                     ('Subsurface Weight', sss), ('Subsurface Scale', sss_escala), ('Sheen Weight', pelusa), ('Specular IOR Level', espec), ('Emission Strength', fuerza)):
            e = b.inputs[k]
            if isinstance(v, (int, float)):
                e.default_value = v
            elif isinstance(v, (tuple, list)):
                e.default_value = (*v[:3], 1)
            else:
                self.une(v, e)
        if emis is not None:
            if isinstance(emis, (tuple, list)):
                b.inputs['Emission Color'].default_value = (*emis[:3], 1)
            else:
                self.une(emis, b.inputs['Emission Color'])
        if normal is not None:
            self.une(normal, b.inputs['Normal'])
        return b.outputs[0]

    def emisor(self, color, fuerza=1.0, nombre='luz'):
        e = self.n('Emission', nombre)
        if isinstance(color, (tuple, list)):
            e.inputs[0].default_value = (*color[:3], 1)
        else:
            self.une(color, e.inputs[0])
        if isinstance(fuerza, (int, float)):
            e.inputs[1].default_value = fuerza
        else:
            self.une(fuerza, e.inputs[1])
        return e.outputs[0]

    def cerrar(self, sombra, niebla=True):
        nb = getattr(self.ctx, 'niebla', None)
        if nb and niebla:
            d = self.n('CameraData').outputs['View Distance']
            x = self.sube('DIVIDE', self.sube('MAXIMUM', self.sube('SUBTRACT', d, nb['desde']), 0.0), -nb['largo'])
            f = self.sube('SUBTRACT', 1.0, self.sube('EXPONENT', x))
            f = self.sube('MULTIPLY', f, nb.get('tope', 1.0))
            f = self.sube('MULTIPLY', f, self.n('LightPath').outputs['Is Camera Ray'])
            col = nb['color']
            if nb.get('sol'):
                inc = self.n('NewGeometry').outputs['Incoming']
                p = self.n('VectorMath', operation='DOT_PRODUCT')
                self.une(inc, p.inputs[0])
                p.inputs[1].default_value = tuple(-v for v in nb['sol'])
                g = self.sube('POWER', self.sube('MAXIMUM', p.outputs['Value'], 0.0), nb.get('exp', 6.0))
                col = self.mix(g, nb['color'], nb['brillo'])
            e = self.emisor(col, 1.0, 'niebla')
            s = self.n('MixShader')
            self.une(f, s.inputs[0])
            self.une(sombra, s.inputs[1])
            self.une(e, s.inputs[2])
            sombra = s.outputs[0]
        o = self.n('OutputMaterial')
        self.une(sombra, o.inputs['Surface'])
        return self.m


def simple(ctx, nombre, color, **k):
    clave = (nombre, tuple(round(x, 4) for x in color), tuple(sorted(k.items())))
    if clave not in ctx._mats:
        m = Mat(ctx, nombre)
        ctx._mats[clave] = m.cerrar(m.cuerpo(color, **k))
    return ctx._mats[clave]


def piedra(ctx, nombre, color, grano=1.0, contraste=0.35, rug=0.85, fuerza=0.45):
    """Piedra tallada: manchas grandes, poros finos y vetas. `grano` escala el dibujo al tamaño del objeto."""
    m = Mat(ctx, nombre)
    v = m.coord('Object', grano, azar=True)
    manchas = m.ruido(v, 1.3, 6, 0.55, 0.4)
    poros = m.ruido(v, 16, 8, 0.72)
    capas = m.n('TexWave', wave_type='BANDS', bands_direction='Y')
    capas.inputs['Scale'].default_value = 0.55
    capas.inputs['Distortion'].default_value = 5.0
    capas.inputs['Detail'].default_value = 5.0
    m.une(v, capas.inputs['Vector'])
    base = m.mix(m.rampa(manchas, [(0.3, 0.0), (0.72, 1.0)]), C.por(color, 1 - contraste), C.por(color, 1 + contraste * 0.55))
    base = m.mix(m.sube('MULTIPLY', capas.outputs[1], 0.16), base, C.por(color, 0.55))
    n = m.relieve(manchas, fuerza * 0.6, 0.18)
    n = m.relieve(poros, fuerza, 0.035, n)
    return m.cerrar(m.cuerpo(base, rug=rug, normal=n, espec=0.3))


def arena(ctx, nombre, color, escala=1.0):
    m = Mat(ctx, nombre)
    v = m.coord('Object', escala)
    grande = m.ruido(v, 0.045, 3, 0.5)
    ondas = m.n('TexWave', wave_type='BANDS', bands_direction='Y', wave_profile='SIN')
    ondas.inputs['Scale'].default_value = 1.05
    ondas.inputs['Distortion'].default_value = 11.0
    ondas.inputs['Detail'].default_value = 3.0
    ondas.inputs['Detail Scale'].default_value = 0.16
    ondas.inputs['Detail Roughness'].default_value = 0.6
    m.une(v, ondas.inputs['Vector'])
    # Las ondas del viento aparecen y se borran por zonas: parejas en todo el piso parecen una chapa.
    zona = m.rampa(m.ruido(v, 0.11, 3, 0.55), [(0.40, 0.12), (0.62, 1.0)])
    fino = m.ruido(v, 45, 2, 0.6)
    base = m.mix(m.rampa(grande, [(0.3, 0.0), (0.7, 1.0)]), C.por(color, 0.74), C.por(color, 1.15))
    n = m.relieve(m.sube('MULTIPLY', ondas.outputs[1], zona), 0.5, 0.075)
    n = m.relieve(fino, 0.14, 0.02, n)
    return m.cerrar(m.cuerpo(base, rug=0.95, normal=n, espec=0.15))


def arcilla(ctx, nombre, color, escala=1.0, brillo=0.42, hierve=True):
    """Plastilina: huellas de dedos, bollos suaves y un brillo graso. El dibujo cambia por cuadro, como en stop motion."""
    m = Mat(ctx, nombre)
    v = m.coord('Object', escala, azar=True)
    bollos = m.ruido(v, 2.6, 2, 0.5, w=0.0, nombre='bollos')
    huella = m.n('TexWave', 'huella', wave_type='RINGS', rings_direction='SPHERICAL')
    huella.inputs['Scale'].default_value = 9.0
    huella.inputs['Distortion'].default_value = 3.2
    huella.inputs['Detail'].default_value = 1.0
    huella.inputs['Detail Scale'].default_value = 1.2
    m.une(v, huella.inputs['Vector'])
    zona = m.rampa(m.ruido(v, 3.4, 1, 0.5, w=0.0, nombre='zona'), [(0.52, 0.0), (0.62, 1.0)])
    dedos = m.sube('MULTIPLY', huella.outputs[1], zona)
    fino = m.ruido(v, 26, 3, 0.6)
    n = m.relieve(bollos, 0.5, 0.10)
    n = m.relieve(dedos, 0.16, 0.014, n)
    n = m.relieve(fino, 0.10, 0.012, n)
    base = m.mix(m.rampa(bollos, [(0.25, 0.0), (0.8, 1.0)]), C.por(color, 0.86), C.por(color, 1.08))
    mat = m.cerrar(m.cuerpo(base, rug=brillo, normal=n, espec=0.42, pelusa=0.12))
    if hierve and ctx is not None:
        paso = {}

        def w(t):
            k = int(round(t * ctx.fps)) // 2
            return paso.setdefault(k, k * 0.035)
        for nodo in ('bollos', 'zona'):
            ctx.entrada(mat, nodo, 'W', w)
    return mat


def madera(ctx, nombre, color, escala=1.0, rug=0.5, capa=0.15):
    m = Mat(ctx, nombre)
    v = m.coord('Object', (escala, escala * 0.12, escala), azar=True)
    vetas = m.ruido(v, 7, 6, 0.6, 1.4)
    fina = m.ruido(v, 40, 4, 0.7, 0.2)
    base = m.mix(m.rampa(vetas, [(0.35, 0.0), (0.65, 1.0)]), C.por(color, 0.62), C.por(color, 1.12))
    n = m.relieve(fina, 0.12, 0.01)
    return m.cerrar(m.cuerpo(base, rug=rug, normal=n, capa=capa, capa_rug=0.3))


def papel(ctx, nombre, color, escala=1.0, rug=0.9):
    m = Mat(ctx, nombre)
    v = m.coord('Object', escala, azar=True)
    fibra = m.ruido(v, 90, 6, 0.75, 0.6)
    onda = m.ruido(v, 3, 2, 0.5)
    base = m.mix(m.rampa(fibra, [(0.3, 0.0), (0.7, 1.0)]), C.por(color, 0.94), C.por(color, 1.04))
    n = m.relieve(fibra, 0.16, 0.006)
    n = m.relieve(onda, 0.1, 0.05, n)
    return m.cerrar(m.cuerpo(base, rug=rug, normal=n, espec=0.2, pelusa=0.15))


def vidrio(ctx, nombre='vidrio', color=(1, 1, 1), rug=0.0):
    """Vidrio fino que no refracta: deja ver detrás y sólo refleja. No necesita muestras extra."""
    if nombre in ctx._mats:
        return ctx._mats[nombre]
    m = Mat(ctx, nombre)
    f = m.n('Fresnel')
    f.inputs['IOR'].default_value = 1.45
    t = m.n('BsdfTransparent')
    t.inputs[0].default_value = (*color, 1)
    g = m.n('BsdfAnisotropic') if hasattr(bpy.types, 'ShaderNodeBsdfAnisotropic') else m.n('BsdfGlossy')
    g.inputs['Roughness'].default_value = rug
    s = m.n('MixShader')
    m.une(f.outputs[0], s.inputs[0])
    m.une(t.outputs[0], s.inputs[1])
    m.une(g.outputs[0], s.inputs[2])
    ctx._mats[nombre] = m.cerrar(s.outputs[0], niebla=False)
    return ctx._mats[nombre]


def luz(ctx, nombre, color, fuerza=4.0):
    m = Mat(ctx, nombre)
    return m.cerrar(m.emisor(color, fuerza))


def imagen(ruta):
    im = bpy.data.images.load(ruta, check_existing=True)
    im.colorspace_settings.name = 'sRGB'
    return im


def pantalla(ctx, nombre, rutas, brillo=1.0, reflejo=0.6, encendida=True):
    """Pantalla con varias láminas. La lámina i entra empujando desde abajo cuando el valor `k{i}` va de 0 a 1."""
    m = Mat(ctx, nombre)
    uv = m.n('TexCoord').outputs['UV']
    sep = m.n('SeparateXYZ')
    m.une(uv, sep.inputs[0])
    col = None
    for i, r in enumerate(rutas):
        tx = m.n('TexImage', f'lam{i}', extension='EXTEND', interpolation='Linear')
        tx.image = imagen(r)
        if col is None:
            m.une(uv, tx.inputs[0])
            col = tx.outputs[0]
            continue
        k = m.n('Value', f'k{i}')
        k.outputs[0].default_value = 0.0
        c = m.n('CombineXYZ')
        m.une(sep.outputs[0], c.inputs[0])
        m.une(m.sube('ADD', m.sube('SUBTRACT', sep.outputs[1], k.outputs[0]), 1.0), c.inputs[1])
        m.une(c.outputs[0], tx.inputs[0])
        col = m.mix(m.sube('LESS_THAN', sep.outputs[1], k.outputs[0]), col, tx.outputs[0])
    if encendida:
        s = m.cuerpo((0.004, 0.004, 0.005), rug=0.08, espec=reflejo, emis=col, fuerza=brillo, nombre='panel')
    else:
        s = m.cuerpo(col, rug=0.55, espec=0.3, nombre='panel')
    mat = m.cerrar(s)
    mat.pass_index = 9
    return mat


def estampa(ctx, nombre, ruta, rug=0.6, capa=0.0):
    """Lámina impresa (no emite): carteles, tarjetas, hojas."""
    m = Mat(ctx, nombre)
    tx = m.n('TexImage', 'lamina', extension='EXTEND')
    tx.image = imagen(ruta)
    m.une(m.n('TexCoord').outputs['UV'], tx.inputs[0])
    return m.cerrar(m.cuerpo(tx.outputs[0], rug=rug, capa=capa))


def cielo(ctx, cenit, horizonte, sol=None, halo=(1, 0.8, 0.6), fuerza_halo=0.6, disco=None, suelo=None, altura=0.45, fuerza=1.0, estrellas=0.0):
    """Cielo por gradiente con halo alrededor del sol. El disco se ve en cámara pero no ilumina: eso lo hace la lámpara."""
    w = bpy.data.worlds.new('cielo')
    if w.node_tree is None:
        w.use_nodes = True
    ctx.esc.world = w
    m = Mat.__new__(Mat)
    m.ctx, m.m, m.t = ctx, w, w.node_tree
    m.t.nodes.clear()
    dir_ = m.n('TexCoord').outputs['Generated']
    sep = m.n('SeparateXYZ')
    m.une(dir_, sep.inputs[0])
    z = sep.outputs['Z']
    col = m.rampa(m.sube('ADD', m.sube('MULTIPLY', z, 0.5), 0.5), [(0.0, suelo or C.por(horizonte, 0.5)), (0.497, horizonte), (0.5 + altura * 0.16, C.mezclar(horizonte, cenit, 0.45)), (0.5 + altura * 0.5, cenit)])
    camara = m.n('LightPath').outputs['Is Camera Ray']
    if sol is not None:
        p = m.n('VectorMath', operation='DOT_PRODUCT')
        m.une(dir_, p.inputs[0])
        p.inputs[1].default_value = sol
        d = m.sube('MAXIMUM', p.outputs['Value'], 0.0)
        for e, k in ((5.0, 0.35), (40.0, 0.5), (400.0, 0.6)):
            col = m.mix(1.0, col, m.mix(m.sube('MULTIPLY', m.sube('POWER', d, e), k * fuerza_halo), (0, 0, 0), halo), 'ADD')
        if disco:
            import math
            c = math.cos(math.radians(disco['radio']))
            borde = m.sube('DIVIDE', m.sube('SUBTRACT', p.outputs['Value'], c), (1 - c) * disco.get('borde', 0.03), tope=True)
            col = m.mix(m.sube('MULTIPLY', borde, camara), col, disco['color'])
    if estrellas:
        v = m.n('TexVoronoi', feature='F1')
        v.inputs['Scale'].default_value = 130
        m.une(dir_, v.inputs['Vector'])
        e = m.sube('LESS_THAN', v.outputs['Distance'], 0.045)
        titila = m.ruido(dir_, 60, 2, 0.5)
        arriba = m.sube('MULTIPLY', m.sube('SUBTRACT', z, 0.05), 3.0, tope=True)
        k = m.sube('MULTIPLY', m.sube('MULTIPLY', m.sube('MULTIPLY', e, titila), arriba), m.sube('MULTIPLY', camara, estrellas))
        col = m.mix(1.0, col, m.mix(k, (0, 0, 0), (1, 1, 1)), 'ADD')
    b = m.n('Background', 'fondo')
    m.une(col, b.inputs[0])
    b.inputs[1].default_value = fuerza
    o = m.n('OutputWorld')
    m.une(b.outputs[0], o.inputs['Surface'])
    return w


def fondo_liso(ctx, color, fuerza=1.0):
    w = bpy.data.worlds.new('fondo')
    if w.node_tree is None:
        w.use_nodes = True
    ctx.esc.world = w
    n = next(x for x in w.node_tree.nodes if x.type == 'BACKGROUND')
    n.inputs[0].default_value = (*color, 1)
    n.inputs[1].default_value = fuerza
    return w


def lampara(ctx, tipo, loc=(0, 0, 0), hacia=None, watts=100.0, color=(1, 1, 1), tam=1.0, tam_y=None, angulo=0.5, padre=None, nombre='luz', camara=False):
    from mathutils import Vector
    d = bpy.data.lights.new(nombre, tipo)
    d.energy = watts
    d.color = color
    if tipo == 'AREA':
        d.shape = 'RECTANGLE' if tam_y else 'DISK'
        d.size = tam
        if tam_y:
            d.size_y = tam_y
    elif tipo == 'SUN':
        import math
        d.angle = math.radians(angulo)
    elif tipo == 'SPOT':
        import math
        d.spot_size = math.radians(angulo)
        d.spot_blend = 0.6
        d.shadow_soft_size = tam
    else:
        d.shadow_soft_size = tam
    o = bpy.data.objects.new(nombre, d)
    ctx.col.objects.link(o)
    if padre is not None:
        o.parent = padre
    o.location = loc
    if hacia is not None:
        o.rotation_euler = (Vector(hacia) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    o.visible_camera = camara
    return o
