// @ts-check
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { test } from 'node:test'
import { cuentaAr, estadoCon } from '../__fixtures__/ayuda.mjs'
import { gitEn } from '../correr.mjs'
import { ESTILOS } from './estilos.mjs'
import { guardarStock, noLeToca, noche } from './noche.mjs'

const HOY = '2026-12-26'
const LIVIANOS = ['anime', 'comic', 'lapiz', 'papel', 'oleo']
/** @param {number} n @param {any} [x] */
const guiones = (n, x = {}) => Array.from({ length: n }, (_, k) => ({ archivo: `${k}.json`, problemas: [], guion: { clave: `g${String(k).padStart(2, '0')}`, formato: 'explicador', categoria: `c${k}`, hooks: ['a', 'b', 'c'], voz: 'x', ...x } }))
/** @param {string} id @param {any} [cine] @param {any} [x] @returns {any} */
const cola = (id, cine = {}, x = {}) => ({ cuenta: { ...cuentaAr(), id, cine: { por_dia: 2, estilos: LIVIANOS, voces: { m: 'vm', f: 'vf' }, ...cine } }, estado: estadoCon(id, []), stock: { version: 1, cuenta: id, actualizado: null, piezas: [] }, guiones: guiones(12), ...x })
/** @param {ReturnType<typeof noche>} n */
const todos = (n) => { const r = []; for (let p = n.proximo(); p; p = n.proximo()) r.push(p); return r }
/** @param {string} clave @param {string} estilo */
const pieza = (clave, estilo) => ({ clave, hook: 0, estilo, sexo: 'm', paleta: 'x', musica: 'x', video_url: `https://x/${clave}.mp4`, duracion_s: 24, caracteres: 1, hecha_at: '2026-12-25T05:00:00.000Z' })

test('noche: completa dos días por cuenta, sin repetir guion ni estilo seguido, y alterna quién habla', () => {
  const ps = todos(noche({ colas: [cola('a'), cola('b')], hoy: HOY }))
  assert.equal(ps.length, 8)
  for (const id of ['a', 'b']) {
    const suyos = ps.filter((p) => p.cuenta === id)
    assert.equal(new Set(suyos.map((p) => p.guion)).size, 4)
    assert.equal(new Set(suyos.map((p) => p.estilo)).size, 4)
    assert.ok(suyos.some((p) => p.sexo === 'm') && suyos.some((p) => ESTILOS[p.estilo].elenco.f.length === 0 || p.sexo === 'f'))
  }
  assert.equal(new Set(ps.map((p) => p.id)).size, 8)
})

test('noche: primero la cuenta con menos días cubiertos, y lo que ya está en espera cuenta y no se repite', () => {
  const llena = cola('llena', {}, { stock: { version: 1, cuenta: 'llena', actualizado: null, piezas: [pieza('g00', 'anime'), pieza('g01', 'comic'), pieza('g02', 'lapiz')] } })
  const ps = todos(noche({ colas: [llena, cola('vacia')], hoy: HOY }))
  assert.equal(ps[0].cuenta, 'vacia')
  const suyo = ps.filter((p) => p.cuenta === 'llena')
  assert.equal(suyo.length, 1)
  assert.ok(!['g00', 'g01', 'g02'].includes(suyo[0].guion))
  assert.ok(['papel', 'oleo'].includes(suyo[0].estilo), 'el que hace más que no usa')
})

test('noche: el guion que no se pudo preparar no vuelve y su lugar queda para otro', () => {
  const n = noche({ colas: [cola('a', { por_dia: 1 })], hoy: HOY })
  const malo = /** @type {any} */ (n.proximo())
  n.descartar(malo)
  const resto = todos(n)
  assert.equal(resto.length, 2)
  assert.ok(resto.every((p) => p.guion !== malo.guion && p.id !== malo.id))
})

test('noche: entra en el tiempo, con un solo estilo pesado', () => {
  const ps = todos(noche({ colas: [cola('a', { por_dia: 3, estilos: ['marmol', 'figura', 'lapiz'] })], hoy: HOY }))
  assert.equal(ps.filter((p) => ['marmol', 'figura'].includes(p.estilo)).length, 1)
  assert.equal(todos(noche({ colas: [cola('a')], hoy: HOY, tope_s: 3600 })).length, 1)
})

test('noche: un gancho que en letra de consola sale chico va en otro estilo', () => {
  const largo = guiones(4, { hooks: ['La indemnización correspondiente por antigüedad, explicada'] })
  const ps = todos(noche({ colas: [cola('a', { por_dia: 1, estilos: ['pixel', 'lapiz'] }, { guiones: largo })], hoy: HOY }))
  assert.deepEqual(ps.map((p) => p.estilo), ['lapiz', 'lapiz'])
})

test('noche: sin guiones avisa y sigue con las otras; a pedido, ese guion y ese estilo', () => {
  const n = noche({ colas: [cola('seca', {}, { guiones: [] }), cola('b', { por_dia: 1 })], hoy: HOY })
  assert.equal(todos(n).length, 2)
  assert.match(n.notas.join(), /seca: no quedan guiones/)
  const p = todos(noche({ colas: [cola('a')], hoy: HOY, guion: 'g05', estilo: 'pixel', cuantos: 1 }))
  assert.deepEqual(p.map((x) => [x.guion, x.estilo]), [['g05', 'pixel']])
})

test('noLeToca: apagada o en pausa no gasta voz, salvo que se pida a mano para juntar stock', () => {
  const c = cola('apex-stack').cuenta
  assert.match(String(noLeToca(c, {}, false)), /FABRICA_ACTIVA_APEX_STACK=1/)
  assert.equal(noLeToca(c, { FABRICA_ACTIVA_APEX_STACK: '1' }, false), null)
  assert.equal(noLeToca(c, { FABRICA_ACTIVA_APEX_STACK: '1', FABRICA_PAUSADA_APEX_STACK: '1' }, false), 'pausada')
  assert.equal(noLeToca(c, {}, true), null)
  assert.equal(noLeToca({ ...c, cine: { ...c.cine, por_dia: 0 } }, {}, true), 'no usa cine')
})

test('guardarStock: suma sobre lo último de la rama aunque otro haya pusheado en el medio', async () => {
  const base = mkdtempSync(join(tmpdir(), 'cine-'))
  const g = (/** @type {string} */ dir, /** @type {string[]} */ ...a) => execFileSync('git', ['-C', dir, '-c', 'user.name=t', '-c', 'user.email=t@t', ...a], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] })
  execFileSync('git', ['init', '-q', '--bare', '-b', 'main', join(base, 'remoto')])
  const abrir = (/** @type {string} */ n) => { execFileSync('git', ['clone', '-q', join(base, 'remoto'), join(base, n)], { stdio: 'ignore' }); return join(base, n) }
  const uno = abrir('uno')
  mkdirSync(join(uno, 'cuentas', 'c'), { recursive: true })
  writeFileSync(join(uno, 'cuentas', 'c', 'estado.json'), JSON.stringify(estadoCon('c', [])))
  g(uno, 'add', '.')
  g(uno, 'commit', '-qm', 'estado')
  g(uno, 'push', '-q', 'origin', 'HEAD:refs/heads/estado')
  const dos = abrir('dos')
  let empujones = 0
  const real = gitEn(dos)
  const git = (/** @type {string[]} */ args) => {
    if (args[0] === 'push' && empujones++ === 0) {
      writeFileSync(join(uno, 'otro.txt'), 'x')
      g(uno, 'add', '.')
      g(uno, 'commit', '-qm', 'otro')
      g(uno, 'push', '-q', 'origin', 'HEAD:refs/heads/estado')
    }
    return real(args)
  }
  const s = await guardarStock({ dir: dos, cuenta: 'c', nuevas: [/** @type {any} */ (pieza('g1', 'anime'))], ahora: new Date('2026-12-25T06:00:00Z'), git, espera: async () => {} })
  assert.equal(s.piezas.length, 1)
  assert.equal(empujones, 2)
  g(uno, 'fetch', '-q')
  assert.equal(JSON.parse(g(uno, 'show', 'origin/estado:cuentas/c/cine.json')).piezas[0].clave, 'g1')
  assert.equal(g(uno, 'show', 'origin/estado:otro.txt'), 'x')
  assert.ok(readFileSync(join(dos, 'cuentas', 'c', 'cine.json'), 'utf8').endsWith('\n'))
})
