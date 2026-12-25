// @ts-check
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { carpetaDe, deCine, nombreDe } from './bajar.mjs'

/** @param {string} clave @param {string} dia @returns {any} */
const pieza = (clave, dia) => ({ clave, hook: 1, estilo: 'pixel', video_url: `https://x/${clave}.mp4`, hecha_at: `${dia}T05:00:00.000Z` })
/** @param {string} clave @param {string} fecha @param {string} layout */
const creativo = (clave, fecha, layout) => ({ clave, fecha, variantes: [{ hook: 0, firma: { layout }, video_url: `https://x/${clave}.mp4` }] })

test('deCine: lo que espera y lo que ya salió, una vez cada uno; ni otros formatos ni lo que el Blob ya borró', () => {
  const stock = /** @type {any} */ ({ piezas: [pieza('a', '2026-12-26'), pieza('b', '2026-12-26')] })
  const estado = { creativos: { 1: creativo('b', '2026-12-27', 'cine-pixel'), 2: creativo('c', '2026-12-20', 'cine-comic'), 3: creativo('d', '2026-12-27', 'centrado'), 4: creativo('e', '2026-11-20', 'cine-noir') } }
  assert.deepEqual(deCine({ stock, estado, hoy: '2026-12-27' }).map((r) => [r.clave, r.estilo, r.dia]), [['a', 'pixel', '2026-12-26'], ['b', 'pixel', '2026-12-26'], ['c', 'comic', '2026-12-20']])
  assert.deepEqual(deCine({ stock: /** @type {any} */ ({ piezas: [] }), estado: {}, hoy: '2026-12-27' }), [])
})

test('nombreDe: un nombre que Windows acepta, con el gancho o con la clave', () => {
  const r = { clave: '002-mitos-boca-a-boca', hook: 0, estilo: 'pixel', url: '', dia: '2026-12-26' }
  assert.equal(nombreDe(r, '¿Un sueldo por año: "sí" o no?'), '2026-12-26 Pixel 16 bits - Un sueldo por año sí o no.mp4')
  assert.equal(nombreDe(r, null), '2026-12-26 Pixel 16 bits - mitos boca a boca.mp4')
})

test('cada marca tiene su carpeta', () => {
  assert.deepEqual(['APEX', 'Assistify', 'calcular.ar'].map(carpetaDe), ['APEX', 'Assistify', 'Calcular'])
})
