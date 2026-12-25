// @ts-check
import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import { compasesDe, fuerte, rotulo, sirveParaCine } from './compases.mjs'
import { dirigir, entraEn } from './dirigir.mjs'
import { ESTILOS, GESTOS } from './estilos.mjs'
import { vozMuda } from './muda.mjs'

const RAIZ = new URL('../../', import.meta.url).pathname.replace(/^\/(\w:)/, '$1')
const leer = (/** @type {string} */ r) => JSON.parse(readFileSync(join(RAIZ, r), 'utf8'))
const CUENTAS = ['apex-stack', 'assistify', 'calcular-ar']
const cuenta = (/** @type {string} */ c) => leer(`cuentas/${c}/cuenta.json`)
const guiones = (/** @type {string} */ c) => readdirSync(join(RAIZ, 'cuentas', c, 'guiones')).filter((f) => f.endsWith('.json')).map((f) => leer(`cuentas/${c}/guiones/${f}`))

/** @param {any} c @param {any} g @param {string} estilo @param {number} [h] @param {'m' | 'f'} [sexo] */
const pieza = (c, g, estilo, h = 0, sexo = 'm') =>
  dirigir({ cuenta: c, guion: g, hook: g.hooks[h], estilo, sexo, voz: vozMuda({ hook: g.hooks[h], cuerpo: g.voz, pausas: c.voz.pausas }), cta: vozMuda({ hook: c.cierre.texto_voz, cuerpo: null, pausas: c.voz.pausas }) })

test('rotulo: entra entero, o su primera oración, o no va', () => {
  assert.equal(rotulo('más de la mitad.'), 'Más de la mitad')
  assert.equal(rotulo('Si fue tardía, el crédito no vuelve. Y eso lo ve todo el mundo en la aplicación'), 'Si fue tardía, el crédito no vuelve')
  assert.equal(rotulo('Una sola oración larguísima que no se puede achicar sin cambiarle el sentido a lo que dice'), null)
  assert.equal(rotulo(''), null)
})

test('fuerte: la cifra con su unidad gana; si no hay, la última palabra con peso', () => {
  assert.equal(fuerte('Probala 15 días gratis'), '15 días')
  assert.equal(fuerte('Descuentos de ley: 17 %'), '17 %')
  assert.equal(fuerte('Más de la mitad se va'), 'mitad')
  assert.equal(fuerte('¿Cuánto tarda en abrir tu página?'), 'página')
  assert.equal(fuerte('Tarda más de tres segundos'), 'tres segundos')
})

test('entraEn: la letra de consola nunca corta una palabra', () => {
  const l = { tams: [16, 8], ancho: 162, y0: 42, alto: 320 }
  assert.equal(entraEn('Tu recibo', l).tam, 16)
  assert.equal(entraEn('Indemnización completa', l).tam, 8)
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

test('un chat no va al cine', () => {
  assert.equal(sirveParaCine({ formato: 'chat', voz: null }), false)
  assert.equal(sirveParaCine({ formato: 'mito', voz: 'hola' }), true)
})

for (const id of CUENTAS) {
  test(`${id}: todo guion con voz sale bien dirigido en todos los estilos`, () => {
    const c = cuenta(id)
    for (const [estilo, e] of Object.entries(ESTILOS)) {
      for (const [q, g] of guiones(id).filter(sirveParaCine).entries()) {
        for (const sexo of /** @type {('m' | 'f')[]} */ ([q % 2 ? 'm' : 'f'])) {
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
            if (e.letra && x.texto) assert.ok(x.texto.split(' ').every((/** @type {string} */ w) => w.length * x.tam <= /** @type {any} */ (e.letra).ancho), `${que}: no entra "${x.texto}"`)
          })
          const ts = p.planos.map((/** @type {any} */ x) => x.t)
          assert.ok(ts.every((/** @type {number} */ t, /** @type {number} */ k) => k === 0 || t >= ts[k - 1]), `${que}: planos desordenados`)
          for (const x of p.planos.filter((/** @type {any} */ y) => y.corte)) assert.ok(es.some((/** @type {any} */ y) => y.t0 === x.t), `${que}: un corte fuera de una estación`)
          const [a] = p.personas
          for (const [, clip] of a.hace) assert.ok(e.quieta || Object.values(GESTOS[sexo]).flat().some(([k]) => k === clip), `${que}: gesto ajeno ${clip}`)
          if (a.objeto) {
            assert.equal(a.objeto.pantallas.length, a.objeto.cambia.length + 1)
            assert.ok(a.objeto.cambia.every((/** @type {number} */ t, /** @type {number} */ k) => k === 0 || t >= a.objeto.cambia[k - 1]), `${que}: pantallas desordenadas`)
            assert.equal(a.muestra.length, a.objeto.ventanas.length)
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
