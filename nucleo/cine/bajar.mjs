// @ts-check
import { execFileSync } from 'node:child_process'
import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from 'node:fs'
import { homedir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { rutaRelEstado } from '../correr.mjs'
import { cargarCuenta, listarCuentas } from '../cuenta.mjs'
import { diaAR, diasEntre } from '../tiempo.mjs'
import { ESTILOS } from './estilos.mjs'
import { leerStock, rutaRelCine } from './stock.mjs'

/*
  Baja a esta computadora los reels de cine que la fábrica ya dibujó, esperen o hayan salido (docs/CINE.md):

    node nucleo/cine/bajar.mjs [carpeta]     por defecto, Descargas/Creativos APEX/Reels completos

  Lo que bajó queda anotado en la carpeta: el que se borró o se movió no vuelve.
*/

const ANOTADOS = '.bajados.json'
// Al día 21 `limpiar.mjs` los borra del Blob.
const DIAS = 20

/** @typedef {{ clave: string, hook: number, estilo: string, url: string, dia: string }} Reel */

/** Lo que espera y lo que ya salió, cada video una vez. @param {{ stock: import('./stock.mjs').Stock, estado: any, hoy: string }} p @returns {Reel[]} */
export function deCine({ stock, estado, hoy }) {
  const esperan = stock.piezas.map((p) => ({ clave: p.clave, hook: p.hook, estilo: p.estilo, url: p.video_url, dia: diaAR(p.hecha_at) }))
  const salieron = Object.values(estado?.creativos ?? {}).flatMap((/** @type {any} */ c) => (c.variantes ?? [])
    .filter((/** @type {any} */ v) => v.video_url && v.firma?.layout?.startsWith('cine-'))
    .map((/** @type {any} */ v) => ({ clave: c.clave, hook: v.hook ?? 0, estilo: v.firma.layout.slice(5), url: v.video_url, dia: c.fecha })))
  const todos = [...esperan, ...salieron].filter((r) => diasEntre(r.dia, hoy) <= DIAS)
  return todos.filter((r, i) => todos.findIndex((x) => x.url === r.url) === i)
}

/** @param {Reel} r @param {string | null} gancho */
export function nombreDe(r, gancho) {
  const titulo = (gancho ?? r.clave.replace(/^\d+-/, '').replaceAll('-', ' ')).replace(/[<>:"/\\|?*¿¡]/g, '').replace(/\s+/g, ' ').trim().slice(0, 90).replace(/[. ]+$/, '')
  return `${r.dia} ${ESTILOS[r.estilo]?.nombre ?? r.estilo} - ${titulo}.mp4`
}

/** De "calcular.ar" queda "Calcular". @param {string} firma */
export const carpetaDe = (firma) => firma.charAt(0).toUpperCase() + firma.slice(1).split('.')[0]

/** @param {string} raiz @param {string} destino */
async function bajar(raiz, destino) {
  const git = (/** @type {string[]} */ ...args) => execFileSync('git', ['-C', raiz, ...args], { encoding: 'utf8', maxBuffer: 1 << 27, stdio: ['ignore', 'pipe', 'ignore'] })
  const deEstado = (/** @type {string} */ ruta) => { try { return git('show', `origin/estado:${ruta}`) } catch { return '' } }
  git('fetch', '-q', 'origin', 'estado')
  const registro = join(destino, ANOTADOS)
  /** @type {string[]} */
  const anotados = existsSync(registro) ? JSON.parse(readFileSync(registro, 'utf8')) : []
  let nuevos = 0
  let fallas = 0
  for (const id of listarCuentas(raiz)) {
    const cuenta = cargarCuenta(id, raiz)
    if (!cuenta.cine) continue
    const stock = leerStock(deEstado(rutaRelCine(id)), id)
    const estado = JSON.parse(deEstado(rutaRelEstado(id)) || '{}')
    for (const r of deCine({ stock, estado, hoy: diaAR(new Date()) }).filter((x) => !anotados.includes(x.url))) {
      const propio = join(raiz, 'cuentas', id, 'guiones', `${r.clave}.json`)
      const guion = JSON.parse((existsSync(propio) ? readFileSync(propio, 'utf8') : deEstado(`cuentas/${id}/guiones-auto/${r.clave}.json`)) || '{}')
      const archivo = join(destino, carpetaDe(cuenta.cine.cierre.firma), nombreDe(r, guion.hooks?.[r.hook] ?? null))
      try {
        const q = await fetch(r.url)
        if (!q.ok) throw new Error(`HTTP ${q.status}`)
        mkdirSync(dirname(archivo), { recursive: true })
        writeFileSync(`${archivo}.parcial`, Buffer.from(await q.arrayBuffer()))
        renameSync(`${archivo}.parcial`, archivo)
        anotados.push(r.url)
        writeFileSync(registro, `${JSON.stringify(anotados, null, 1)}\n`)
        nuevos++
        console.log(archivo)
      } catch (e) {
        fallas++
        console.error(`${r.clave}: ${/** @type {Error} */ (e).message}`)
      }
    }
  }
  console.log(`${nuevos} reels nuevos${fallas ? `, ${fallas} no bajaron` : ''}`)
  if (fallas) process.exitCode = 1
}

if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) {
  await bajar(resolve(join(dirname(fileURLToPath(import.meta.url)), '..', '..')), resolve(process.argv[2] ?? join(homedir(), 'Downloads', 'Creativos APEX', 'Reels completos')))
}
