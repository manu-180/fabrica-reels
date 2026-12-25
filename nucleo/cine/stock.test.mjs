// @ts-check
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { creativo, estadoCon, firma } from '../__fixtures__/ayuda.mjs'
import { firmaDe, layoutDe, leerStock, libres, sumar, tomar } from './stock.mjs'

const HOY = '2026-12-26'
/** @param {string} clave @param {Partial<import('./stock.mjs').Pieza>} [x] @returns {import('./stock.mjs').Pieza} */
const pieza = (clave, x = {}) => ({ clave, hook: 0, estilo: 'anime', sexo: 'm', paleta: 'crema', musica: 'anime', video_url: `https://x.public.blob.vercel-storage.com/videos/c/cine/${clave}.mp4`, duracion_s: 24, caracteres: 200, hecha_at: '2026-12-25T05:00:00.000Z', ...x })
/** @param {import('./stock.mjs').Pieza[]} piezas @returns {import('./stock.mjs').Stock} */
const stock = (...piezas) => ({ version: 1, cuenta: 'c', actualizado: null, piezas })
/** @param {string} clave @param {any} [x] */
const guion = (clave, x = {}) => ({ archivo: `${clave}.json`, problemas: [], guion: { clave, formato: 'explicador', categoria: clave, hooks: ['a', 'b', 'c'], ...x } })
/** @param {string} id @param {import('./stock.mjs').Pieza} p @param {number} [slot] */
const salio = (id, p, slot = 0) => {
  const c = creativo(id, [{ normal: {} }], { slot })
  Object.assign(/** @type {any} */ (c.variantes[0]), { video_url: p.video_url, firma: firma({ layout: layoutDe(p.estilo) }) })
  return c
}

test('leerStock: sin archivo arranca vacío; uno de otra cuenta o roto tira', () => {
  assert.deepEqual(leerStock('', 'c').piezas, [])
  assert.throws(() => leerStock('{"version":1,"cuenta":"otra","piezas":[]}', 'c'), /no se entiende/)
  assert.throws(() => leerStock('{', 'c'))
})

test('libres: afuera lo que ya salió y lo que vence antes de que el Blob lo borre, de la más vieja a la más nueva', () => {
  const [a, b, c, d] = [pieza('a'), pieza('b', { hecha_at: '2026-12-24T05:00:00.000Z' }), pieza('c'), pieza('d', { hecha_at: '2026-12-01T05:00:00.000Z' })]
  const estado = estadoCon('c', [salio('2026-12-25-c', c)])
  assert.deepEqual(libres({ stock: stock(a, b, c, d), estado, hoy: HOY }).map((p) => p.clave), ['b', 'a'])
})

test('tomar: no repite el estilo ni la categoría del anterior, respeta lo que ya salió ese día y la fecha del guion', () => {
  const a = pieza('a')
  const b = pieza('b', { estilo: 'oleo', hecha_at: '2026-12-25T06:00:00.000Z' })
  const antes = estadoCon('c', [salio('2026-12-25-z', pieza('z'), 2)])
  const guiones = [guion('a'), guion('b')]
  assert.equal(tomar({ stock: stock(a, b), estado: antes, guiones, hoy: HOY, slot: 0 })?.pieza.clave, 'b')
  assert.equal(tomar({ stock: stock(a, b), estado: antes, guiones, hoy: HOY, slot: 0, excluir: new Set(['b']) })?.pieza.clave, 'a', 'si no hay otra, repite estilo')
  assert.equal(tomar({ stock: stock(a, b), estado: estadoCon('c', []), guiones: [guion('a'), guion('b', { caduca: '2026-12-31' })], hoy: HOY, slot: 0 })?.pieza.clave, 'b', 'primero lo que tiene fecha')
  assert.equal(tomar({ stock: stock(a), estado: antes, guiones: [guion('a', { caduca: '2026-12-20' })], hoy: HOY, slot: 0 }), null)
  assert.equal(tomar({ stock: stock(a), estado: antes, guiones: [], hoy: HOY, slot: 0 }), null, 'un guion que se sacó del banco no sale')
  assert.equal(tomar({ stock: stock(a), estado: antes, guiones: [{ ...guion('a'), problemas: ['mal'] }], hoy: HOY, slot: 0 }), null)
})

test('tomar: un guion que salió hace poco con otro formato espera sus tres semanas; en un reintento vuelve el mismo', () => {
  const a = pieza('a')
  const estado = estadoCon('c', [creativo('2026-12-20-a', [{ normal: {} }])])
  assert.equal(tomar({ stock: stock(a), estado, guiones: [guion('a')], hoy: HOY, slot: 0 }), null)
  const r = tomar({ stock: stock(a), estado, guiones: [guion('a')], hoy: HOY, slot: 0, fijo: 'a' })
  assert.equal(r?.ronda, 1)
  assert.equal(tomar({ stock: stock(a), estado: estadoCon('c', []), guiones: [guion('a'), guion('b')], hoy: HOY, slot: 0, fijo: 'b' }), null)
})

test('sumar: entra lo nuevo una sola vez y sale lo que ya se usó', () => {
  const [a, b, c] = [pieza('a'), pieza('b'), pieza('c')]
  const s = sumar({ stock: stock(a, b), nuevas: [b, c], estado: estadoCon('c', [salio('2026-12-25-a', a)]), ahora: new Date('2026-12-26T06:00:00Z') })
  assert.deepEqual(s.piezas.map((p) => p.clave), ['b', 'c'])
  assert.equal(s.actualizado, '2026-12-26T06:00:00.000Z')
})

test('la firma de una pieza dice su estilo, su música y su gancho', () => {
  const f = firmaDe(pieza('a', { hook: 2 }), guion('a').guion)
  assert.deepEqual([f.layout, f.hook, f.musica, f.formato], ['cine-anime', 2, 'anime', 'explicador'])
})
