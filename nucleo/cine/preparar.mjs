// @ts-check
import { appendFileSync, copyFileSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { blobVercel, locutar } from '../voz/index.mjs'
import { dirigir } from './dirigir.mjs'
import { ESTILOS, sexosDe } from './estilos.mjs'
import { vozMuda } from './muda.mjs'
import { repartir } from './repartir.mjs'

/**
 * De un pedido a la carpeta que se manda a dibujar: `pieza.json`, la voz y el cierre dichos por la misma persona.
 * @typedef {{ id: string, cuenta: string, guion: string, hook?: number, estilo: string, sexo?: 'm' | 'f', paleta?: string, persona?: number, ambiente?: any, mudo?: boolean, fotos?: boolean }} Pedido
 */

/** @param {string} raiz @param {string} cuenta @param {string} clave */
function leerGuion(raiz, cuenta, clave) {
  const dir = join(raiz, 'cuentas', cuenta, 'guiones')
  const f = readdirSync(dir).find((x) => x === `${clave}.json`) ?? readdirSync(dir).find((x) => x.startsWith(clave) && x.endsWith('.json'))
  if (!f) throw new Error(`${cuenta}: no hay guion ${clave}`)
  return JSON.parse(readFileSync(join(dir, f), 'utf8'))
}

/**
 * @param {{ pedido: Pedido, raiz: string, salida: string, blob: any, env?: Record<string, string | undefined>, quedan?: number | null, guion?: any, log?: (m: string) => void }} p
 * @returns {Promise<{ pieza: any, tramos: string[], caracteres: number, sexo: 'm' | 'f' }>}
 */
export async function preparar({ pedido, raiz, salida, blob, env = process.env, quedan, guion, log = console.log }) {
  const cuenta = JSON.parse(readFileSync(join(raiz, 'cuentas', pedido.cuenta, 'cuenta.json'), 'utf8'))
  const g = guion ?? leerGuion(raiz, pedido.cuenta, pedido.guion)
  const hook = g.hooks[pedido.hook ?? 0]
  const elencos = sexosDe(pedido.estilo).filter((s) => cuenta.cine.voces[s])
  const sexo = pedido.sexo && elencos.includes(pedido.sexo) ? pedido.sexo : elencos[0]
  if (!sexo) throw new Error(`${pedido.cuenta}: ${pedido.estilo} no tiene elenco con voz`)
  const dir = join(salida, pedido.id)
  mkdirSync(dir, { recursive: true })
  let voz
  let cta
  let caracteres = 0
  if (pedido.mudo) {
    voz = vozMuda({ hook, cuerpo: g.voz, pausas: cuenta.voz.pausas })
    cta = vozMuda({ hook: cuenta.cierre.texto_voz, cuerpo: null, pausas: cuenta.voz.pausas })
  } else {
    // Sin respaldo: la voz de reserva es una sola, y no puede hablar por un personaje que no se le parece.
    const suya = { ...cuenta, voz: { ...cuenta.voz, proveedor: 'elevenlabs', voice_id: cuenta.cine.voces[sexo], respaldo: null } }
    const a = await locutar({ cuenta: suya, hook, cuerpo: g.voz, env, blob, log, quedan })
    const b = await locutar({ cuenta: suya, hook: cuenta.cierre.texto_voz, cuerpo: null, env, blob, log, quedan })
    copyFileSync(a.wav, join(dir, 'voz.wav'))
    copyFileSync(b.wav, join(dir, 'cta.wav'))
    caracteres = a.caracteres_pagados + b.caracteres_pagados
    voz = a
    cta = b
  }
  const pieza = dirigir({ cuenta, guion: g, hook, estilo: pedido.estilo, sexo, persona: pedido.persona, paleta: pedido.paleta, voz, cta })
  if (pedido.mudo) delete pieza.voces
  if (pedido.ambiente) pieza.ambiente = { ...pieza.ambiente, ...pedido.ambiente }
  writeFileSync(join(dir, 'pieza.json'), JSON.stringify(pieza, null, 1))
  return { pieza, tramos: repartir({ duracion: pieza.duracion, estilo: pedido.estilo }), caracteres, sexo }
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const [, , lista = '', salida = ''] = process.argv
  /** @type {Pedido[]} */
  const pedidos = JSON.parse(readFileSync(lista, 'utf8'))
  const raiz = process.env.FABRICA_RAIZ ?? process.cwd()
  const blob = pedidos.every((p) => p.mudo) ? null : await blobVercel()
  const tramos = []
  const reels = []
  for (const pedido of pedidos) {
    const r = await preparar({ pedido, raiz, salida, blob })
    const segundos = r.pieza.estaciones.map((/** @type {any} */ e, /** @type {number} */ k) => (k === 0 ? 0.6 : e.t0 + Math.min(1.3, (e.t1 - e.t0) * 0.6)).toFixed(2))
    if (pedido.fotos) tramos.push({ id: pedido.id, n: '00', fotos: segundos.join(',') })
    else r.tramos.forEach((cuadros, k) => tramos.push({ id: pedido.id, n: String(k).padStart(2, '0'), cuadros }))
    if (!pedido.fotos) reels.push({ id: pedido.id })
    console.log(`${pedido.id}: ${ESTILOS[pedido.estilo]?.nombre}, ${r.pieza.duracion.toFixed(1)} s, ${r.pieza.estaciones.length} tomas, ${pedido.fotos ? 'fotos' : `${r.tramos.length} máquinas`}, ${r.caracteres} caracteres de voz`)
    for (const [k, e] of r.pieza.estaciones.entries()) console.log(`   ${e.t0.toFixed(2).padStart(6)} ${(e.t1 - e.t0).toFixed(1)} s  ${e.texto ?? '-'}${r.pieza.planos[k * 2]?.lente === 70 ? '  [teléfono]' : ''}`)
  }
  if (process.env.GITHUB_OUTPUT) appendFileSync(process.env.GITHUB_OUTPUT, `tramos=${JSON.stringify(tramos)}\nreels=${JSON.stringify(reels)}\n`)
}
