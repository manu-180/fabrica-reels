// @ts-check
import { appendFileSync, existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { leerBancoCuenta, leerGuiones } from '../banco.mjs'
import { dirEstadoPorDefecto, gitEn, guionesDisponibles, leerArchivoEstado, rutaRelEstado } from '../correr.mjs'
import { cargarCuenta, listarCuentas, variableActiva, variablePausa } from '../cuenta.mjs'
import { elegirGuion } from '../elegir.mjs'
import { diaAR, azar, mezclar, sumarDias } from '../tiempo.mjs'
import { sirveParaCine } from './compases.mjs'
import { entraEn } from './dirigir.mjs'
import { ESTILOS, sexosDe } from './estilos.mjs'
import { costo, repartir } from './repartir.mjs'
import { leerArchivoStock, libres, rutaRelCine, sumar } from './stock.mjs'

/*
  Qué reels de cine se dibujan esta noche (docs/CINE.md) y cómo entran al stock:

    node nucleo/cine/noche.mjs elegir <carpeta>              elige, graba la voz y deja una carpeta por reel lista para dibujar
    node nucleo/cine/noche.mjs subir <mp4> <carpeta> <ficha>  sube el video ya revisado y completa su ficha
    node nucleo/cine/noche.mjs registrar <carpeta>            suma las fichas a cuentas/<id>/cine.json de la rama `estado`

  Se dibuja lo que falta para dos días: si una noche GitHub no corre o algo falla, el día siguiente igual tiene reels.
*/

const DIAS_ADELANTE = 2
// 20 h de máquina, repartidas entre 14, son menos de dos horas de reloj: termina antes de que la fábrica produzca a las 5:05.
const TOPE_S = 20 * 3600
// Mármol y figura llevan de 4 a 7 h cada uno: más de uno por noche deja a otra cuenta sin nada.
const PESADO_S = 3 * 3600
const LARGO_TIPICO_S = 26
const FALLAS_MAX = 6
const VUELTAS = 8

/**
 * @typedef {import('../cuenta.mjs').Cuenta} Cuenta
 * @typedef {import('../estado.mjs').EstadoV2} EstadoV2
 * @typedef {{ cuenta: Cuenta, estado: EstadoV2, stock: import('./stock.mjs').Stock, guiones: import('../banco.mjs').GuionLeido[], ideas?: Map<string, any> }} Cola
 * @typedef {{ id: string, cuenta: string, guion: string, hook: number, estilo: string, sexo: 'm' | 'f', persona: number }} Pedido
 */

/**
 * De a un pedido por vez, porque preparar uno puede fallar: el guion que no sirve se descarta y su lugar queda para otro.
 * Primero la cuenta que tiene menos días cubiertos, y para cada una el estilo que hace más que no usa.
 * @param {{ colas: Cola[], hoy: string, cuantos?: number | null, estilo?: string | null, guion?: string | null, tope_s?: number }} p
 */
export function noche({ colas, hoy, cuantos = null, estilo = null, guion = null, tope_s = TOPE_S }) {
  const turnos = colas.map((c, orden) => {
    const suyas = libres({ stock: c.stock, estado: c.estado, hoy })
    const porDia = /** @type {any} */ (c.cuenta).cine.por_dia
    const salieron = Object.values(c.estado.creativos)
      .filter((x) => x.producido_at && x.variantes?.[0]?.firma?.layout?.startsWith('cine-'))
      .sort((a, b) => a.fecha.localeCompare(b.fecha) || a.slot - b.slot)
      .map((x) => /** @type {any} */ (x.variantes[0]).firma.layout.slice(5))
    return {
      ...c, orden, porDia, hay: suyas.length, faltan: cuantos ?? Math.max(0, porDia * DIAS_ADELANTE - suyas.length), agotada: false,
      estilos: [...salieron, ...suyas.map((p) => p.estilo)], afuera: new Set([...suyas.map((p) => p.clave), ...Object.values(c.estado.creativos).filter((x) => x.fecha >= hoy).map((x) => x.clave)]),
      estado: { ...c.estado, creativos: { ...c.estado.creativos } }, n: 0,
    }
  })
  const rnd = azar(`cine:${hoy}`)
  /** @type {Map<string, { cola: typeof turnos[number], pesa: number }>} */
  const dados = new Map()
  /** @type {string[]} */
  const notas = []
  const gastado = () => [...dados.values()].reduce((s, d) => s + d.pesa, 0)

  /** @param {typeof turnos[number]} t @param {string} gancho */
  const estiloPara = (t, gancho) => {
    if (estilo) return estilo
    const deOtras = new Set([...dados.values()].map((d) => d.cola.estilos.at(-1)))
    const hayPesado = [...dados.values()].some((d) => d.pesa > PESADO_S)
    const entra = (/** @type {string} */ e) => {
      const c = costo({ duracion: LARGO_TIPICO_S, estilo: e })
      return gastado() + c <= tope_s && !(hayPesado && c > PESADO_S)
    }
    // El gancho es la portada: en letra de consola, sólo si entra grande.
    const seLee = (/** @type {string} */ e) => { const l = ESTILOS[e]?.letra; return !l || !entraEn(gancho, l).minima }
    const cine = /** @type {any} */ (t.cuenta).cine
    const orden = mezclar(/** @type {string[]} */ (cine.estilos), rnd).sort((a, b) => t.estilos.lastIndexOf(a) - t.estilos.lastIndexOf(b))
    return orden.find((e) => entra(e) && seLee(e) && !deOtras.has(e)) ?? orden.find((e) => entra(e) && seLee(e)) ?? orden.find(entra) ?? null
  }

  return {
    notas,
    /** @returns {Pedido | null} */
    proximo() {
      for (;;) {
        const t = turnos.filter((x) => x.faltan > 0 && !x.agotada).sort((a, b) => a.hay / a.porDia - b.hay / b.porDia || a.orden - b.orden)[0]
        if (!t) return null
        const id = t.cuenta.id
        const r = guion
          ? { elegido: t.afuera.has(guion) ? null : (t.guiones.find((g) => g.guion.clave === guion) ?? null), ronda: 0 }
          : elegirGuion({ guiones: t.guiones, estado: t.estado, hoy, slot: 100 + t.n, excluir: t.afuera, ideas: t.ideas, semilla: `cine:${id}` })
        const hook = r.elegido ? r.ronda % r.elegido.guion.hooks.length : 0
        const e = r.elegido ? estiloPara(t, r.elegido.guion.hooks[hook]) : null
        if (!r.elegido || !e) {
          t.agotada = true
          notas.push(`${id}: ${r.elegido ? 'no entra otro reel en el tiempo de esta noche' : 'no quedan guiones para cine'}, faltan ${t.faltan}`)
          continue
        }
        const g = r.elegido.guion
        const voces = sexosDe(e).filter((s) => /** @type {any} */ (t.cuenta).cine.voces[s])
        /** @type {Pedido} */
        const pedido = { id: `${id}-${++t.n}`, cuenta: id, guion: g.clave, hook, estilo: e, sexo: /** @type {'m' | 'f'} */ (voces[t.estilos.length % voces.length]), persona: Math.floor(t.estilos.length / 2) }
        dados.set(pedido.id, { cola: t, pesa: costo({ duracion: LARGO_TIPICO_S, estilo: e }) })
        t.afuera.add(g.clave)
        t.estilos.push(e)
        t.faltan--
        t.hay++
        // Cuenta como hecho para que el próximo guion no repita su categoría ni su formato.
        t.estado.creativos[pedido.id] = /** @type {any} */ ({ id: pedido.id, clave: g.clave, fecha: hoy, slot: 99 + t.n, producido_at: `${hoy}T00:00:00.000Z`, categoria: g.categoria, formato: g.formato, tema: g.tema ?? null, variantes: [] })
        return pedido
      }
    },
    /** @param {Pedido} pedido */
    descartar(pedido) {
      const d = dados.get(pedido.id)
      if (!d) return
      dados.delete(pedido.id)
      delete d.cola.estado.creativos[pedido.id]
      d.cola.estilos.splice(d.cola.estilos.lastIndexOf(pedido.estilo), 1)
      d.cola.faltan++
      d.cola.hay--
    },
  }
}

/** Por qué una cuenta no dibuja esta noche; null si le toca. @param {Cuenta} cuenta @param {Record<string, string | undefined>} env @param {boolean} pedida */
export function noLeToca(cuenta, env, pedida) {
  const cine = /** @type {any} */ (cuenta).cine
  if (!cine || !(cine.por_dia > 0)) return 'no usa cine'
  if (!cuenta.activa) return 'la cuenta no está activa'
  // Pedida a mano se dibuja aunque esté apagada: así se junta stock antes de prenderla.
  if (pedida) return null
  if (env.FABRICA_PAUSADA === '1' || env[variablePausa(cuenta.id)] === '1') return 'pausada'
  if (env[variableActiva(cuenta.id)] !== '1') return `apagada: falta ${variableActiva(cuenta.id)}=1`
  return null
}

/** @param {string} raiz @param {string} salida */
async function elegir(raiz, salida) {
  const env = process.env
  const { preparar } = await import('./preparar.mjs')
  const { SinPresupuesto, blobVercel } = await import('../voz/index.mjs')
  const { leerSuscripcion } = await import('../voz/eleven.mjs')
  const dir = dirEstadoPorDefecto(raiz)
  const pedida = env.CUENTA?.trim() || null
  // Lo que se dibuja de noche sale desde el día siguiente: la fábrica lo agenda a las 17:05.
  const hoy = sumarDias(diaAR(new Date()))
  /** @type {Cola[]} */
  const colas = []
  for (const id of pedida ? [pedida] : listarCuentas(raiz)) {
    const cuenta = cargarCuenta(id, raiz)
    const no = noLeToca(cuenta, env, pedida !== null)
    if (no) {
      console.log(`${id}: ${no}`)
      continue
    }
    const estado = leerArchivoEstado(join(dir, rutaRelEstado(id)), id)
    const banco = leerBancoCuenta(cuenta, raiz)
    const sirven = new Set((await guionesDisponibles({ cuenta, estado, raiz, hoy })).disponibles)
    const guiones = leerGuiones(banco.dirGuiones, { cuenta, ...banco }).filter((g) => sirven.has(g.guion?.clave) && sirveParaCine(g.guion))
    colas.push({ cuenta, estado, stock: leerArchivoStock(dir, id), guiones, ideas: banco.ideas })
  }
  mkdirSync(salida, { recursive: true })
  const n = noche({ colas, hoy, cuantos: Number(env.CUANTOS) || null, estilo: env.ESTILO?.trim() || null, guion: env.GUION?.trim() || null })
  const s = env.ELEVENLABS_API_KEY ? await leerSuscripcion({ clave: env.ELEVENLABS_API_KEY, fetch }) : null
  if (s) console.log(`::notice::[cine] voz: quedan ${s.quedan} de ${s.limite} caracteres, renueva ${s.reinicia_at?.slice(0, 10) ?? '?'}`)
  let quedan = s?.quedan ?? null
  const blob = await blobVercel()
  /** @type {{ id: string, n: string, cuadros: string }[]} */
  const tramos = []
  /** @type {{ id: string, cuenta: string, estilo: string, guion: string, tramos: number }[]} */
  const reels = []
  for (let fallas = 0, p = n.proximo(); p; p = n.proximo()) {
    try {
      const guion = colas.find((c) => c.cuenta.id === p?.cuenta)?.guiones.find((g) => g.guion.clave === p?.guion)?.guion
      const r = await preparar({ pedido: p, raiz, salida, blob, guion, quedan })
      if (quedan !== null) quedan -= r.caracteres
      writeFileSync(join(salida, p.id, 'ficha.json'), JSON.stringify({ cuenta: p.cuenta, pieza: { clave: p.guion, hook: p.hook, estilo: p.estilo, sexo: r.sexo, paleta: r.pieza.paleta, musica: r.pieza.musica, caracteres: r.caracteres } }))
      r.tramos.forEach((cuadros, k) => tramos.push({ id: p.id, n: String(k).padStart(2, '0'), cuadros }))
      reels.push({ id: p.id, cuenta: p.cuenta, estilo: p.estilo, guion: p.guion, tramos: r.tramos.length })
      console.log(`::notice::[cine] ${p.id}: ${ESTILOS[p.estilo]?.nombre}, ${p.guion}, ${r.pieza.duracion.toFixed(1)} s, ${r.tramos.length} máquinas, ${r.caracteres} caracteres de voz`)
    } catch (e) {
      const m = String(/** @type {Error} */ (e).message).split('\n')[0]
      console.log(`::warning::[cine] ${p.id} (${p.guion}, ${p.estilo}): ${m}`)
      n.descartar(p)
      // Sin caracteres de voz ningún otro va a salir: mañana, o cuando renueve, se completa.
      if (e instanceof SinPresupuesto || ++fallas >= FALLAS_MAX) break
    }
  }
  for (const m of n.notas) console.log(`::notice::[cine] ${m}`)
  if (env.GITHUB_OUTPUT) appendFileSync(env.GITHUB_OUTPUT, `tramos=${JSON.stringify(tramos)}\nreels=${JSON.stringify(reels)}\nhay=${reels.length > 0}\n`)
  console.log(`${reels.length} reels, ${tramos.length} máquinas`)
}

/** @param {string} mp4 @param {string} obra @param {string} destino */
async function subir(mp4, obra, destino) {
  const { subirVideo } = await import('../producir.mjs')
  const ficha = JSON.parse(readFileSync(join(obra, 'ficha.json'), 'utf8'))
  const { duracion } = JSON.parse(readFileSync(join(obra, 'pieza.json'), 'utf8'))
  const video_url = await subirVideo({ ruta: `videos/${ficha.cuenta}/cine/${ficha.pieza.clave}-${ficha.pieza.estilo}.mp4`, archivo: mp4, env: process.env })
  mkdirSync(dirname(destino), { recursive: true })
  writeFileSync(destino, JSON.stringify({ cuenta: ficha.cuenta, pieza: { ...ficha.pieza, video_url, duracion_s: duracion, hecha_at: new Date().toISOString() } }))
  console.log(`::notice::[cine] ${ficha.cuenta}: ${ficha.pieza.clave} en ${ficha.pieza.estilo}, listo`)
}

/**
 * Suma las piezas a la rama `estado`. Si alguien pusheó en el medio se vuelve a leer y se reintenta; nunca force push.
 * @param {{ dir: string, cuenta: string, nuevas: import('./stock.mjs').Pieza[], ahora?: Date, git?: (args: string[]) => string, espera?: (ms: number) => Promise<unknown> }} p
 */
export async function guardarStock({ dir, cuenta, nuevas, ahora = new Date(), git = gitEn(dir), espera = (ms) => new Promise((r) => setTimeout(r, ms)) }) {
  const rel = rutaRelCine(cuenta)
  /** @type {unknown} */
  let ultimo = null
  for (let k = 0; k < VUELTAS; k++) {
    if (k > 0) await espera(1000 * 2 ** (k - 1))
    try {
      git(['fetch', '-q', 'origin', 'estado'])
      git(['checkout', '-q', '-f', '--detach', 'origin/estado'])
      const stock = sumar({ stock: leerArchivoStock(dir, cuenta), nuevas, estado: leerArchivoEstado(join(dir, rutaRelEstado(cuenta)), cuenta), ahora })
      mkdirSync(dirname(join(dir, rel)), { recursive: true })
      writeFileSync(join(dir, rel), `${JSON.stringify(stock, null, 1)}\n`)
      git(['add', rel])
      git(['commit', '-q', '-m', `cine ${cuenta}: ${nuevas.length} reels nuevos, ${stock.piezas.length} en espera`])
      git(['push', '-q', 'origin', 'HEAD:refs/heads/estado'])
      return stock
    } catch (e) {
      ultimo = e
    }
  }
  throw new Error(`no se pudo guardar el stock de ${cuenta}: ${String(/** @type {Error} */ (ultimo)?.message ?? ultimo).split('\n')[0]}`)
}

/** @param {string} raiz @param {string} fichas */
async function registrar(raiz, fichas) {
  /** @type {Record<string, import('./stock.mjs').Pieza[]>} */
  const por = {}
  for (const f of existsSync(fichas) ? readdirSync(fichas, { recursive: true }).map(String).filter((x) => x.endsWith('.json')).sort() : []) {
    const d = JSON.parse(readFileSync(join(fichas, f), 'utf8'))
    ;(por[d.cuenta] ??= []).push(d.pieza)
  }
  for (const [cuenta, nuevas] of Object.entries(por)) {
    const s = await guardarStock({ dir: dirEstadoPorDefecto(raiz), cuenta, nuevas })
    console.log(`::notice::[cine] ${cuenta}: ${nuevas.length} nuevos, ${s.piezas.length} en espera`)
  }
}

if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) {
  const raiz = resolve(process.env.FABRICA_RAIZ ?? join(dirname(fileURLToPath(import.meta.url)), '..', '..'))
  const [, , que, a = '', b = '', c = ''] = process.argv
  if (que === 'elegir' && a) await elegir(raiz, a)
  else if (que === 'subir' && c) await subir(a, b, c)
  else if (que === 'registrar' && a) await registrar(raiz, a)
  else {
    console.error('uso: noche.mjs elegir <carpeta> | subir <mp4> <carpeta de la obra> <ficha> | registrar <carpeta de fichas>')
    process.exit(2)
  }
}
