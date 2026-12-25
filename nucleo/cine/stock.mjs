// @ts-check
import { existsSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { DIAS_ENTRE_RONDAS, creativoAnterior, entraHoy, guionesQuemados, historialGuion } from '../elegir.mjs'
import { diaAR, diasEntre } from '../tiempo.mjs'

/**
 * Los reels de cine ya dibujados que esperan su día: `cuentas/<id>/cine.json` en la rama `estado`. Lo escribe sólo `cine.yml`, de
 * noche; producir lo lee y toma una pieza por creativo. Cuál ya salió no se anota acá: se ve en el estado por la dirección de su
 * video, así no hay dos archivos que tengan que decir lo mismo.
 * @typedef {{ clave: string, hook: number, estilo: string, sexo: 'm' | 'f', paleta: string, musica: string, video_url: string, duracion_s: number, caracteres: number, hecha_at: string }} Pieza
 * @typedef {{ version: 1, cuenta: string, actualizado: string | null, piezas: Pieza[] }} Stock
 * @typedef {import('../estado.mjs').EstadoV2} EstadoV2
 * @typedef {import('../banco.mjs').GuionLeido} GuionLeido
 */

// El Blob borra los videos a los 21 días: una pieza vence antes, con margen para lo que tarda en publicarse.
export const DIAS_STOCK = 14

/** @param {string} id */
export const rutaRelCine = (id) => `cuentas/${id}/cine.json`
/** @param {string} estilo */
export const layoutDe = (estilo) => `cine-${estilo}`

/** @param {string} texto @param {string} cuenta @returns {Stock} */
export function leerStock(texto, cuenta) {
  if (!texto.trim()) return { version: 1, cuenta, actualizado: null, piezas: [] }
  const d = JSON.parse(texto)
  if (d?.version !== 1 || d.cuenta !== cuenta || !Array.isArray(d.piezas)) throw new Error(`el cine.json de ${cuenta} no se entiende`)
  return d
}

/** @param {string} dir la copia de la rama `estado` @param {string} id */
export const leerArchivoStock = (dir, id) => leerStock(existsSync(join(dir, rutaRelCine(id))) ? readFileSync(join(dir, rutaRelCine(id)), 'utf8') : '', id)

/** Las piezas que todavía no salieron ni vencieron, de la más vieja a la más nueva. @param {{ stock: Stock, estado: EstadoV2, hoy: string }} p @returns {Pieza[]} */
export function libres({ stock, estado, hoy }) {
  const salieron = new Set(Object.values(estado.creativos).flatMap((c) => (c.variantes ?? []).map((v) => v.video_url)))
  return stock.piezas.filter((p) => !salieron.has(p.video_url) && diasEntre(diaAR(p.hecha_at), hoy) <= DIAS_STOCK).sort((a, b) => a.hecha_at.localeCompare(b.hecha_at))
}

/**
 * La pieza que le toca a un creativo del día, con su guion y su ronda; null si no hay ninguna que sirva. Primero las que tienen fecha.
 * @param {{ stock: Stock, estado: EstadoV2, guiones: GuionLeido[], hoy: string, slot: number, excluir?: Set<string>, fijo?: string | null }} p
 * @returns {{ pieza: Pieza, guion: any, ronda: number } | null}
 */
export function tomar({ stock, estado, guiones, hoy, slot, excluir = new Set(), fijo = null }) {
  const quemados = guionesQuemados(estado)
  const sirven = libres({ stock, estado, hoy }).flatMap((pieza) => {
    const g = guiones.find((x) => x.guion?.clave === pieza.clave)
    if (!g || g.problemas.length || quemados.has(pieza.clave) || excluir.has(pieza.clave) || (fijo && fijo !== pieza.clave) || !entraHoy(g.guion, estado, hoy)) return []
    const h = historialGuion(estado, pieza.clave)
    const ultima = h.at(-1)
    if (!fijo && ultima && diasEntre(ultima.fecha, hoy) < DIAS_ENTRE_RONDAS) return []
    return [{ pieza, guion: g.guion, ronda: h.length }]
  })
  const conFecha = sirven.filter((x) => x.guion.ventana || x.guion.caduca)
  const orden = [...conFecha, ...sirven.filter((x) => !conFecha.includes(x))]
  const previo = creativoAnterior(estado, hoy, slot)
  const antes = previo?.variantes?.[0]?.firma?.layout
  const otroEstilo = orden.filter((x) => layoutDe(x.pieza.estilo) !== antes)
  return otroEstilo.find((x) => x.guion.categoria !== previo?.categoria) ?? otroEstilo[0] ?? orden[0] ?? null
}

/** @param {Pieza} p @param {any} guion @returns {import('../estado.mjs').Firma} */
export const firmaDe = (p, guion) => ({
  formato: guion.formato, layout: layoutDe(p.estilo), motivo: 'cine', paleta: p.paleta, hook: p.hook, musica: p.musica, cierre: 'cine', color: 'neutro', textura: 'nada',
  ffmpeg: { zoom: 1, encuadre: 'centro', velocidad: 1 },
})

/** El stock con lo de esta noche y sin lo que ya salió o venció. @param {{ stock: Stock, nuevas: Pieza[], estado: EstadoV2, ahora: Date }} p @returns {Stock} */
export function sumar({ stock, nuevas, estado, ahora }) {
  const todas = libres({ stock: { ...stock, piezas: [...stock.piezas, ...nuevas] }, estado, hoy: diaAR(ahora) })
  return { ...stock, actualizado: ahora.toISOString(), piezas: todas.filter((p, i) => todas.findIndex((x) => x.video_url === p.video_url) === i) }
}
