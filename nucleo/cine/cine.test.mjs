// @ts-check
import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import { compasesDe, enCifras, fuerte, rotulo, sirveParaCine } from './compases.mjs'
import { dirigir, entraEn } from './dirigir.mjs'
import { ESTILOS, GESTOS, cuerpoDe, sexosDe } from './estilos.mjs'
import { vozMuda } from './muda.mjs'

const RAIZ = new URL('../../', import.meta.url).pathname.replace(/^\/(\w:)/, '$1')
const leer = (/** @type {string} */ r) => JSON.parse(readFileSync(join(RAIZ, r), 'utf8'))
const CUENTAS = ['apex-stack', 'assistify', 'calcular-ar']
const cuenta = (/** @type {string} */ c) => leer(`cuentas/${c}/cuenta.json`)
const guiones = (/** @type {string} */ c) => readdirSync(join(RAIZ, 'cuentas', c, 'guiones')).filter((f) => f.endsWith('.json')).map((f) => leer(`cuentas/${c}/guiones/${f}`))

/** @param {any} c @param {any} g @param {string} estilo @param {number} [h] @param {'m' | 'f'} [sexo] @param {number} [persona] */
const pieza = (c, g, estilo, h = 0, sexo = 'm', persona = undefined) =>
  dirigir({ cuenta: c, guion: g, hook: g.hooks[h], estilo, sexo, persona, voz: vozMuda({ hook: g.hooks[h], cuerpo: g.voz, pausas: c.voz.pausas }), cta: vozMuda({ hook: c.cierre.texto_voz, cuerpo: null, pausas: c.voz.pausas }) })

test('rotulo: entra entero, o su primera oración, o no va', () => {
  assert.equal(rotulo('más de la mitad.'), 'Más de la mitad')
  assert.equal(rotulo('Si fue tardía, el crédito no vuelve. Y eso lo ve todo el mundo en la aplicación'), 'Si fue tardía, el crédito no vuelve')
  assert.equal(rotulo('Una sola oración larguísima que no se puede achicar sin cambiarle el sentido a lo que dice'), null)
  assert.equal(rotulo(''), null)
})

test('fuerte: la cifra con su unidad gana; si no hay, la última palabra con peso', () => {
  assert.equal(fuerte('Probala 15 días gratis'), '15 días')
  assert.equal(fuerte('Descuentos de ley: 17 %'), '17 %')
  assert.equal(fuerte('PAMI (Ley 19.032) 3 %'), '3 %')
  assert.equal(fuerte('Más de la mitad se va'), 'mitad')
  assert.equal(fuerte('¿Cuánto tarda en abrir tu página?'), 'página')
  assert.equal(fuerte('Tarda más de tres segundos'), 'tres segundos')
})

test('enCifras: lo que se lee en pantalla va en números, sin tocar lo que no es una cantidad', () => {
  assert.equal(enCifras('Tarda más de tres segundos'), 'Tarda más de 3 segundos')
  assert.equal(enCifras('Tu sueldo dividido veinticinco'), 'Tu sueldo dividido 25')
  assert.equal(enCifras('Tres mitos del aguinaldo'), 'Tres mitos del aguinaldo')
  assert.equal(enCifras('Lo firman los dos'), 'Lo firman los dos')
  assert.equal(enCifras('Once por ciento de jubilación'), '11 % de jubilación')
  assert.equal(enCifras('Siete años y 14 días'), '7 años y 14 días')
  assert.equal(enCifras('Son treinta y cinco días'), 'Son 35 días')
  assert.equal(enCifras('Once it loads in three seconds', 'en-US'), 'Once it loads in 3 seconds')
  assert.equal(fuerte(enCifras('Tarda más de tres segundos')), '3 segundos')
})

test('todo estilo tiene elenco, y cada cuerpo sus movimientos', () => {
  for (const [id, e] of Object.entries(ESTILOS)) {
    assert.ok(sexosDe(id).length > 0, id)
    for (const s of sexosDe(id)) for (const p of e.elenco[s]) for (const que of ['explica', 'festeja', 'quieto', 'duda']) assert.ok((GESTOS[cuerpoDe(p.quien, s)][que] ?? []).length > 0, `${id} ${p.quien} ${que}`)
  }
})

test('entraEn: la letra de consola nunca corta una palabra', () => {
  const l = /** @type {any} */ (ESTILOS.pixel).letra
  assert.deepEqual([entraEn('Tu recibo', l).tam, entraEn('Tu recibo', l).letra], [16, undefined])
  assert.deepEqual([entraEn('¿Tu rubro no necesita página web?', l).tam, entraEn('¿Tu rubro no necesita página web?', l).letra], [16, 'silkscreen'])
  assert.deepEqual([entraEn('Indemnización completa', l).tam, entraEn('Indemnización completa', l).minima], [8, true])
  assert.ok(entraEn('Por qué tu sueldo de vacaciones rinde más', l).abajo > entraEn('Tu recibo', l).abajo)
})

test('una cuenta sin teléfono se dice renglón por renglón; con teléfono es una sola toma', () => {
  const c = cuenta('calcular-ar')
  const g = guiones('calcular-ar').find((x) => x.clave === '100-descuentos-de-ley-iguales')
  const v = vozMuda({ hook: g.hooks[0], cuerpo: g.voz, pausas: c.voz.pausas })
  const ps = v.palabras.map((p) => ({ texto: p.texto, inicio: p.inicio_s, fin: p.fin_s }))
  const sin = compasesDe(g, ps, { conTelefono: false, info: true })
  const con = compasesDe(g, ps, { conTelefono: true, info: true })
  assert.ok(sin.length > con.length)
  assert.ok(con.some((x) => x.pantallas?.some(([, p]) => p[0] === 'cuenta')))
})

test('la tarjeta que la voz cuenta con otras palabras va con la oración que quedó libre', () => {
  const g = { formato: 'mito', contenido: { tarjetas: [{ mito: 'No se puede', realidad: 'Se ajusta una clase puntual' }, { mito: 'Tiene tope', realidad: 'No tiene' }] } }
  const v = vozMuda({ hook: '', cuerpo: 'No se puede tocar una sola. Tampoco es cierto y listo. Tiene tope la espera. No, nada de eso.', pausas: cuenta('assistify').voz.pausas })
  const cs = compasesDe(g, v.palabras.map((p) => ({ texto: p.texto, inicio: p.inicio_s, fin: p.fin_s })))
  assert.deepEqual(cs.map((c) => v.palabras[c.i]?.texto), ['No', 'Tampoco', 'Tiene', 'No,'])
})

test('una comparación muestra el lado que la voz está contando', () => {
  const lados = (/** @type {string} */ voz, /** @type {boolean} */ info) => {
    const g = { formato: 'explicador', contenido: { bloques: [
      { frase: 'Tu alumno espera', visual: { tipo: 'texto', texto: 'Tu alumno espera' } },
      { frase: 'La lista avisa', visual: { tipo: 'comparacion', izq: { titulo: 'Antes', items: ['Mensaje por mensaje', 'Agenda en papel'] }, der: { titulo: 'Ahora', items: ['Aviso automático', 'Lugar confirmado'] } } },
    ] } }
    const v = vozMuda({ hook: '', cuerpo: voz, pausas: cuenta('assistify').voz.pausas })
    const cs = compasesDe(g, v.palabras.map((p) => ({ texto: p.texto, inicio: p.inicio_s, fin: p.fin_s })), { info })
    return cs.filter((c) => c.lado).map((c) => c.titulo)
  }
  const [antes, ahora] = /** @type {string[]} */ (lados('Tu alumno espera un lugar. La lista avisa y nadie más se entera de nada de lo que pasa ese día.', false))
  assert.ok(antes?.startsWith('Antes') && ahora?.startsWith('Ahora'), 'si la voz no nombra a ninguno, primero el malo y después el bueno')
  assert.deepEqual(lados('Tu alumno espera un lugar. La lista avisa sola, con un aviso automático y el lugar confirmado en el momento.', false), [ahora])
  assert.deepEqual(lados('Tu alumno espera un lugar. La lista avisa y se terminó eso de andar mensaje por mensaje con cada uno.', false), [antes])
  assert.deepEqual(lados('Tu alumno espera un lugar. La lista avisa mejor que ir mensaje por mensaje, con un aviso automático en el momento.', false), [antes, ahora])
  assert.deepEqual(lados('Tu alumno espera un lugar. La lista avisa con un aviso automático en el momento, y no mensaje por mensaje.', false), [ahora])
  assert.deepEqual(lados('Tu alumno espera un lugar. La lista avisa con un aviso automático en el momento, y no mensaje por mensaje.', true), [ahora, antes])
})

test('quién actúa se puede elegir, y dando la vuelta aparecen todos', () => {
  const c = cuenta('apex-stack')
  const g = guiones('apex-stack').find((x) => sirveParaCine(x))
  const elenco = /** @type {any} */ (ESTILOS.realista).elenco.m
  assert.ok(elenco.length > 1)
  assert.deepEqual(elenco.map((/** @type {any} */ _, /** @type {number} */ k) => pieza(c, g, 'realista', 0, 'm', k).personas[0].quien), elenco.map((/** @type {any} */ x) => x.quien))
  assert.equal(pieza(c, g, 'realista', 0, 'm', elenco.length).personas[0].quien, elenco[0].quien)
})

test('un chat no va al cine', () => {
  assert.equal(sirveParaCine({ formato: 'chat', voz: null }), false)
  assert.equal(sirveParaCine({ formato: 'mito', voz: 'hola' }), true)
})

for (const id of CUENTAS) {
  test(`${id}: todo guion con voz sale bien dirigido en todos los estilos`, () => {
    const c = cuenta(id)
    for (const [estilo, e] of Object.entries(ESTILOS)) {
      for (const [q, g] of guiones(id).filter(sirveParaCine).entries()) {
        const elencos = sexosDe(estilo)
        for (const sexo of /** @type {('m' | 'f')[]} */ ([elencos[q % elencos.length]])) {
          const p = pieza(c, g, estilo, 0, sexo)
          const que = `${g.clave} ${estilo} ${sexo}`
          const es = p.estaciones
          assert.ok(p.duracion > 10 && p.duracion < 42, `${que}: dura ${p.duracion}`)
          assert.ok(!/NaN|null,null|undefined/.test(JSON.stringify(p)), `${que}: hay un número roto`)
          assert.equal(es[0].t0, 0)
          assert.equal(es.at(-1).t1, p.duracion)
          es.forEach((/** @type {any} */ x, /** @type {number} */ k) => {
            assert.ok(x.t1 - x.t0 >= 1.1, `${que}: la toma ${k} dura ${x.t1 - x.t0}`)
            assert.ok(Math.abs(x.t0 * 12 - Math.round(x.t0 * 12)) < 0.01, `${que}: corta en cuadro impar (${x.t0})`)
            if (k) assert.equal(x.t0, es[k - 1].t1)
            if (e.letra && x.texto) assert.ok(entraEn(x.texto, e.letra).cabe && entraEn(x.texto, e.letra).tam === x.tam, `${que}: no entra "${x.texto}"`)
          })
          const ts = p.planos.map((/** @type {any} */ x) => x.t)
          assert.ok(ts.every((/** @type {number} */ t, /** @type {number} */ k) => k === 0 || t >= ts[k - 1]), `${que}: planos desordenados`)
          for (const x of p.planos.filter((/** @type {any} */ y) => y.corte)) assert.ok(es.some((/** @type {any} */ y) => y.t0 === x.t), `${que}: un corte fuera de una estación`)
          const [a] = p.personas
          const suyos = GESTOS[cuerpoDe(a.quien, sexo)]
          for (const [, clip] of a.hace) assert.ok(e.quieta || Object.values(suyos).flat().some(([k]) => k === clip), `${que}: gesto ajeno ${clip}`)
          if (!e.quieta) for (const n of [0, a.hace.findIndex((/** @type {any} */ h) => h[0] >= es.at(-1).t0 - 0.05)]) assert.ok(suyos.explica?.some(([k, d]) => k === a.hace[n][1] && d === a.hace[n][2]), `${que}: la portada y el cierre van de frente y con las manos en el aire`)
          if (a.objeto) {
            assert.equal(a.objeto.pantallas.length, a.objeto.cambia.length + 1)
            assert.ok(a.objeto.cambia.every((/** @type {number} */ t, /** @type {number} */ k) => k === 0 || t >= a.objeto.cambia[k - 1]), `${que}: pantallas desordenadas`)
            assert.equal(a.muestra?.length ?? 0, a.objeto.ventanas?.length ?? 0)
            assert.ok((a.objeto.ventanas?.length ?? 0) + (a.objeto.solo?.length ?? 0) > 0, `${que}: un teléfono que no se ve nunca`)
            for (const s of a.objeto.solo ?? []) assert.ok(es.some((/** @type {any} */ x) => x.t0 === s.de && x.t1 === s.hasta), `${que}: el teléfono solo no coincide con su toma`)
          }
          for (const s of p.subtitulos.grupos) assert.ok(s.fin > s.inicio && s.fin <= p.duracion)
        }
      }
    }
  })
}

test('la misma semilla da la misma película', () => {
  const c = cuenta('assistify')
  const g = guiones('assistify').find((x) => x.clave.startsWith('030'))
  assert.deepEqual(pieza(c, g, 'oleo'), pieza(c, g, 'oleo'))
})
