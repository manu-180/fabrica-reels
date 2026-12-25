// @ts-check
import { gruposDeVoz } from '../../formatos/_comun/subtitulos.mjs'
import { palabrasDe, palabrasDelHook, tokens } from '../../formatos/_comun/tiempos.mjs'
import { azar } from '../tiempo.mjs'
import { compasesDe, enCifras, fuerte } from './compases.mjs'
import { ESTILOS, GESTOS, cuerpoDe } from './estilos.mjs'

/**
 * El director: con el guion, la voz ya grabada y el estilo arma la pieza completa que entiende `cine/render.py`. La misma
 * semilla da siempre la misma película, en cualquier máquina: cada tramo se renderiza en una distinta.
 * @typedef {import('./estilos.mjs').Clase} Clase
 * @typedef {import('./compases.mjs').Tono} Tono
 * @typedef {import('./compases.mjs').Pantalla} Pantalla
 * @typedef {import('./compases.mjs').Palabra} Palabra
 * @typedef {{ t: number, fin: number, tono: Tono, titulo: string | null, literal: boolean, i: number, j: number, pantallas: Pantalla[] | null, mito: boolean,
 *   clase: Clase, corta: boolean }} Toma
 * @typedef {{ duracion_s: number, palabras: { texto: string, inicio_s: number, fin_s: number }[] }} Voz
 */

const ENTRA = 0.25
// Cada toma corta un poco antes de la frase: el ojo llega primero y el oído confirma.
const ANTES = 0.18
const CORTA = 1.25
const LARGA = 4.6
const CORTE_A_CTA = 0.55
const COLA = 0.9

/** De a dos cuadros: hay estilos que dibujan uno sí y uno no, y un corte en cuadro impar mezcla la cámara nueva con la pose vieja. @param {number} t */
const paso = (t) => r(Math.round(t * 12) / 12)
/** @param {number} x */
const r = (x) => Math.round(x * 10000) / 10000
// Lo que cambia en un corte tiene que estar listo en su primer cuadro y no antes: se pide un cuadro antes y dura menos de uno.
const YA = { antes: 0.04, dura: 0.035 }

const IMAGENES = new Set(['web_lenta', 'web_lista', 'web_vieja', 'avisos'])

/** @type {Record<Tono, Clase[]>} */
const CLASES = { pregunta: ['cara', 'angulo', 'gesto'], problema: ['angulo', 'cara', 'gesto'], dato: ['gesto', 'angulo', 'cara'], solucion: ['gesto', 'cara', 'angulo'], cierre: ['gesto'] }
/** @type {Record<Tono, string[]>} */
const ACCIONES = { pregunta: ['duda', 'piensa'], problema: ['piensa', 'explica', 'duda'], dato: ['senala', 'explica'], solucion: ['explica', 'senala'], cierre: ['explica'] }
/** @type {Record<Tono, [string, number]>} */
const CARAS = { pregunta: ['duda', 0.8], problema: ['preocupa', 0.5], dato: ['sonrisa', 0.35], solucion: ['sonrisa', 0.85], cierre: ['sonrisa', 0.9] }

/**
 * `persona`: cuál del elenco actúa; sin eso la elige la semilla.
 * @param {{ cuenta: any, guion: any, hook: string, estilo: string, sexo: 'm' | 'f', persona?: number, paleta?: string, voz: Voz, cta: Voz, semilla?: string }} p
 * @returns {any}
 */
export function dirigir({ cuenta, guion, hook, estilo, sexo, persona: cual, paleta, voz, cta, semilla = `${guion.clave}|${estilo}|${hook}` }) {
  const e = ESTILOS[estilo]
  if (!e) throw new Error(`no hay estilo de cine "${estilo}"`)
  const rnd = azar(semilla)
  const una = /** @type {<T>(l: T[]) => T} */ ((l) => /** @type {any} */ (l[Math.floor(rnd() * l.length)]))
  const info = cuenta.cine?.explica === true

  const dichas = correr(voz.palabras, ENTRA)
  const n = palabrasDelHook(dichas, hook)
  if (n === 0 || n >= dichas.length) throw new Error(`${guion.clave}: la voz no arranca con el hook`)
  const finVoz = /** @type {Palabra} */ (dichas.at(-1)).fin

  const compases = compasesDe(guion, dichas, { desde_i: n, info, conTelefono: e.telefono !== null, fin: finVoz })
  const delHook = new Set(tokens(hook))
  for (const c of compases) {
    if (!c.titulo) continue
    const repetido = tokens(c.titulo).every((w) => delHook.has(w))
    c.titulo = enCifras(c.titulo, cuenta.idioma)
    // Un título que ya se leyó en el hook, o que en letra de consola sólo entra en el tamaño más chico, no va: lo dicen los subtítulos.
    if (repetido || (e.letra && entraEn(c.titulo, e.letra).minima)) Object.assign(c, { titulo: null, literal: false })
  }
  const tomas = tomasDe({ hook, titulo: enCifras(hook.trim().replace(/[.…]+$/u, ''), cuenta.idioma), dichas, n, compases, info })
  const minimo = paso(finVoz + CORTE_A_CTA - ANTES)
  darTiempo(tomas, minimo)
  const cierre = paso(Math.max(minimo, /** @type {Toma} */ (tomas.at(-1)).t + Math.min(lectura(/** @type {Toma} */ (tomas.at(-1))), minimo - /** @type {Toma} */ (tomas.at(-1)).t + 0.6)))
  partirLargas(tomas, dichas, cierre)
  const entraCta = r(cierre + ANTES)
  const delCta = correr(cta.palabras, entraCta)
  const duracion = paso(/** @type {Palabra} */ (delCta.at(-1)).fin + COLA)
  tomas.push({ t: cierre, fin: duracion, tono: 'cierre', titulo: cuenta.cine.cierre.titulo, literal: true, i: -1, j: -1, pantallas: null, mito: false, clase: 'cierre', corta: true })
  tomas.forEach((s, k) => { s.fin = tomas[k + 1]?.t ?? duracion })
  clasificar(tomas, e)

  const solucion = tomas.find((s) => s.tono === 'solucion' && s.titulo) ?? tomas.at(-2) ?? /** @type {Toma} */ (tomas[0])
  /** @type {import('./estilos.mjs').Plan} */
  const plan = { marca: cuenta.id, guion, tomas, giro: solucion.t, una }
  const letras = tomas.map((s) => (e.letra && s.titulo ? entraEn(s.titulo, e.letra) : null))
  const planos = camara(tomas, e, letras)
  const elenco = e.elenco[sexo]
  const elegida = cual === undefined ? una(elenco) : elenco[cual % elenco.length]
  if (!elegida) throw new Error(`${e.nombre} no tiene elenco "${sexo}"`)
  const persona = actuar({ tomas, e, giro: solucion, persona: elegida, gestos: /** @type {any} */ (GESTOS[cuerpoDe(elegida.quien, sexo)]), planos, una })

  const ultima = tomas.length - 1
  const estaciones = tomas.map((s, k) => ({
    t0: s.t,
    t1: s.fin,
    ...(s.titulo ? { texto: s.titulo, destacar: k === ultima ? cuenta.cine.cierre.destacar : fuerte(s.titulo) } : {}),
    ...(s.clase === 'inserto' ? { caja: [0.1, 0.222], hondo: 0 } : {}),
    ...(letras[k] ? { tam: letras[k].tam, ...(letras[k].letra ? { letra: letras[k].letra } : {}) } : {}),
    ...(e.toma?.(k, plan) ?? {}),
  }))

  const leidas = tomas.flatMap((s, k) => dichas.flatMap((p, q) => ((s.literal && s.titulo && q >= s.i && q <= s.j) || (estaciones[k]?.opciones && p.inicio >= s.t && p.inicio < s.fin) ? [q] : [])))
  const leidasCta = palabrasDelHook(delCta, cuenta.cine.cierre.titulo)
  const grupos = [
    ...gruposDeVoz(dichas, { hook, hasta: cierre, excluir: leidas }).grupos.filter((g) => !g.hook),
    ...gruposDeVoz(delCta, { hasta: duracion - 0.3, excluir: Array.from({ length: leidasCta }, (_, k) => k) }).grupos,
  ]

  return {
    clave: `${guion.clave}-${estilo}`,
    mundo: e.mundo,
    marca: cuenta.id,
    paleta: paleta ?? una(e.paletas[cuenta.id] ?? [guion.paleta]),
    musica: e.musica,
    idioma: cuenta.idioma,
    duracion,
    ambiente: e.ambiente(plan),
    personas: [persona],
    planos,
    estaciones,
    voces: [{ archivo: 'voz.wav', entra: ENTRA }, { archivo: 'cta.wav', entra: entraCta }],
    palabras: [...dichas, ...delCta].map((p) => ({ texto: p.texto, inicio_s: r(p.inicio), fin_s: r(p.fin) })),
    subtitulos: { aspecto: e.rotulos, ...(e.fuerte ? { fuerte: e.fuerte } : {}), grupos: grupos.map((g) => ({ inicio: g.inicio, fin: g.fin, palabras: g.palabras.map((p) => ({ texto: p.texto, inicio: p.inicio })) })) },
    cierre: { t0: r(entraCta + 0.35), titulo: cuenta.cine.cierre.firma, bajada: cuenta.cine.cierre.bajada },
    sonido: { corte: 0.32 },
    efectos: efectosDe(tomas, estilo, solucion, entraCta),
  }
}

/** @param {Voz['palabras']} palabras @param {number} cuanto @returns {Palabra[]} */
const correr = (palabras, cuanto) => palabrasDe(palabras).map((p) => ({ texto: p.texto, inicio: p.inicio + cuanto, fin: p.fin + cuanto }))

/** @param {{ hook: string, titulo: string, dichas: Palabra[], n: number, compases: import('./compases.mjs').Compas[], info: boolean }} p @returns {Toma[]} */
function tomasDe({ hook, titulo, dichas, n, compases, info }) {
  /** @param {number} t @param {Partial<Toma>} x @returns {Toma} */
  const toma = (t, x) => ({ t: paso(t), fin: 0, tono: 'dato', titulo: null, literal: false, i: -1, j: -1, pantallas: null, mito: false, clase: 'gesto', corta: true, ...x })
  const arranca = /** @type {Palabra} */ (dichas[n]).inicio - ANTES
  const tomas = [toma(0, { tono: hook.trim().endsWith('?') ? 'pregunta' : info ? 'dato' : 'problema', titulo, literal: true, i: 0, j: n - 1, clase: 'gancho' })]
  if (!compases.length || /** @type {{ t: number }} */ (compases[0]).t - ANTES - arranca > CORTA) tomas.push(toma(arranca, { tono: compases[0]?.tono ?? 'dato' }))
  for (const c of compases) {
    const t = tomas.length === 1 ? arranca : c.t - ANTES
    const previa = /** @type {Toma} */ (tomas.at(-1))
    const x = { tono: c.tono, titulo: c.titulo, literal: c.literal, i: c.i, j: c.j, pantallas: c.pantallas ?? null, mito: c.mito === true }
    // Dos ideas pegadas no entran: queda la que tiene algo para leer.
    if (t - previa.t >= CORTA) tomas.push(toma(t, x))
    else if (tomas.length > 1 && !previa.titulo && !previa.pantallas) Object.assign(previa, x)
  }
  return tomas
}

/** Lo que hace falta para leer una toma sin apurarse. @param {Toma} s */
const lectura = (s) => Math.max(s.titulo || s.pantallas ? 1.7 : CORTA, (s.titulo?.length ?? 0) / 17, s.pantallas ? (s.pantallas.at(-1)?.[0] ?? 0) + 1.4 : 0)

/** A la que no llega a leerse se la adelanta, con el tiempo que le sobra a la anterior. @param {Toma[]} tomas @param {number} cierre */
function darTiempo(tomas, cierre) {
  for (let k = tomas.length - 1; k > 0; k--) {
    const s = /** @type {Toma} */ (tomas[k])
    const previa = /** @type {Toma} */ (tomas[k - 1])
    const falta = lectura(s) - ((tomas[k + 1]?.t ?? cierre) - s.t)
    const sobra = s.t - previa.t - lectura(previa)
    if (falta > 0.05 && sobra > 0.05) s.t = paso(s.t - Math.min(falta, sobra, 1.6))
  }
}

/** Una toma que se queda quieta demasiado tiempo se parte donde la voz respira, y sigue desde otro lado. @param {Toma[]} tomas @param {Palabra[]} dichas @param {number} cierre */
function partirLargas(tomas, dichas, cierre) {
  for (let k = 0; k < tomas.length; k++) {
    const s = /** @type {Toma} */ (tomas[k])
    const fin = tomas[k + 1]?.t ?? cierre
    if (fin - s.t <= LARGA) continue
    const medio = (s.t + fin) / 2
    // Una cuenta larga se sigue leyendo en el teléfono, pero desde el otro costado: el corte cae cuando aparece un renglón.
    const renglon = (s.pantallas ?? []).filter(([d]) => d >= 1.9 && s.t + d <= fin - 1.9).sort((a, b) => Math.abs(s.t + a[0] - medio) - Math.abs(s.t + b[0] - medio))[0]
    if (renglon && fin - s.t > 5.4) {
      const t = paso(s.t + renglon[0])
      const todas = /** @type {Pantalla[]} */ (s.pantallas)
      s.pantallas = todas.filter(([d]) => d < renglon[0])
      tomas.splice(k + 1, 0, { ...s, t, titulo: null, literal: false, i: -1, j: -1, pantallas: todas.filter(([d]) => d >= renglon[0]).map(([d, p]) => [r(Math.max(0, s.t + d - t)), p]) })
      continue
    }
    const desde = s.t + Math.max(1.9, (s.pantallas?.at(-1)?.[0] ?? -9) + 1.2)
    let mejor = null
    let nota = Infinity
    dichas.forEach((p, q) => {
      const t = p.inicio - ANTES
      const antes = dichas[q - 1]
      if (!antes || t < desde || t > fin - 1.6) return
      const x = Math.abs(t - medio) - (/[.,;:?!…]$/u.test(antes.texto) || p.inicio - antes.fin > 0.2 ? 1.2 : 0)
      if (x < nota) { nota = x; mejor = t }
    })
    if (mejor !== null) tomas.splice(k + 1, 0, { ...s, t: paso(mejor), titulo: null, literal: false, i: -1, j: -1, pantallas: null, mito: false })
  }
}

/** Qué encuadre le toca a cada toma y si se llega cortando o sin cortar. @param {Toma[]} tomas @param {import('./estilos.mjs').Estilo} e */
function clasificar(tomas, e) {
  const a = e.camara.altos
  tomas.forEach((s, k) => {
    const previa = tomas[k - 1]
    if (!previa || s.clase === 'cierre') return
    if (s.pantallas && e.telefono) {
      s.clase = s.pantallas.every(([, [f]]) => IMAGENES.has(f)) ? 'telefono' : 'inserto'
      return
    }
    const usada = previa.clase === 'gancho' ? 'gesto' : previa.clase
    s.clase = /** @type {Clase} */ ((s.titulo ? CLASES[s.tono] : /** @type {Clase[]} */ (['cara', 'angulo', 'gesto'])).find((c) => c !== usada))
    // Sin cortar sólo se avanza: la cámara que retrocede después de venir entrando se lee como un error.
    s.corta = !(previa.corta && !['telefono', 'inserto'].includes(previa.clase) && (a[s.clase] ?? 9) < (a[previa.clase] ?? 0) * 0.94)
  })
}

/**
 * Letra de consola: se sabe de antemano cuánto mide, cuántos renglones ocupa y dónde tiene que quedar la cabeza. `minima` es que no entró en ninguna de las grandes.
 * @param {string} texto @param {import('./estilos.mjs').Letra} l @returns {{ tam: number, letra?: string, abajo: number, cabe: boolean, minima: boolean }}
 */
export function entraEn(texto, { pasos, ancho, y0, alto }) {
  const ps = texto.split(/\s+/)
  /** @type {{ tam: number, letra?: string, abajo: number, cabe: boolean, minima: boolean }} */
  let ultimo = { tam: 8, abajo: 0, cabe: false, minima: true }
  for (const [k, { tam, letra, mide }] of pasos.entries()) {
    const largo = (/** @type {string} */ s) => [...s].reduce((w, c) => w + (mide ? mide(c) : tam), 0)
    let filas = 1
    let x = 0
    for (const p of ps) {
      const w = largo(p)
      if (x > 0 && x + largo(' ') + w > ancho) { filas++; x = w } else x += (x > 0 ? largo(' ') : 0) + w
    }
    ultimo = { tam, ...(letra ? { letra } : {}), abajo: (y0 + filas * Math.round(tam * 1.3) + tam * 0.5) / alto, cabe: ps.every((p) => largo(p) <= ancho), minima: k === pasos.length - 1 }
    if (filas <= 4 && ultimo.cabe) break
  }
  return ultimo
}

/** @param {Toma[]} tomas @param {import('./estilos.mjs').Estilo} e @param {({ abajo: number } | null)[]} letras */
function camara(tomas, e, letras) {
  const { altos, entra, gira, abre, picado = 0, aire } = e.camara
  /** @type {any[]} */
  const planos = []
  let antes = { alto: 0, v: 0 }
  let turno = 0
  let mano = 0
  tomas.forEach((s, k) => {
    const dur = s.fin - s.t
    const sigueSinCorte = tomas[k + 1]?.corta === false
    const conTelefono = s.clase === 'telefono' || s.clase === 'inserto'
    const sube = letras[k] ? Math.min(0.47, Math.max(aire ?? 0.34, /** @type {{ abajo: number }} */ (letras[k]).abajo + 0.02)) : undefined
    const enCuadro = sube ?? (s.titulo ? aire : aire ? aire - 0.05 : 0.2)
    // Siempre se gira para el mismo lado: cambiar de sentido entre dos tomas rebota.
    let v = 0
    if (!s.corta) v = antes.v - 5 * e.s
    else if (s.clase === 'inserto') v = (mano++ % 2 === 0 ? 6 : -8) * e.s
    else if (conTelefono) v = -3.5 * e.s
    else v = (turno++ % 2 === 0 ? (s.clase === 'cierre' ? 0.7 : 1) * abre : -3) * e.s
    const v1 = v - gira * Math.min(dur, 5) * e.s
    const alto = s.clase === 'inserto' ? (s.titulo ? 0.372 : 0.318) : /** @type {number} */ (altos[s.clase] ?? altos.gesto)
    const alto1 = alto * (1 - Math.min(0.12, entra * dur * (s.clase === 'inserto' ? 0.7 : 1)))
    const tumba = e.inclina && s.corta && k > 0 && s.clase !== 'cierre' && s.clase !== 'inserto' ? Math.sign(v1) * e.inclina : 0
    /** @param {number} t @param {number} a @param {number} vuelta */
    const plano = (t, a, vuelta) => ({
      t: r(t), alto: r(a), vuelta: r(vuelta), giro: tumba, picado: s.clase === 'inserto' ? 4 : picado,
      ...(s.clase === 'inserto' ? { lente: 70, z: r(1.45 - (s.titulo ? 0.015 : 0.055) * a) } : enCuadro === undefined ? {} : { aire: r(enCuadro) }),
      ...(e.telefono?.fstop ? { fstop: s.clase === 'inserto' ? e.telefono.fstop : 40 } : {}),
    })
    planos.push({ ...plano(s.corta ? s.t : s.t + 0.32, alto, v), ...(s.corta && k > 0 ? { corte: true } : {}) })
    planos.push(plano(sigueSinCorte ? s.fin - 0.26 : s.fin, alto1, v1))
    antes = { alto: alto1, v: v1 }
  })
  return planos
}

/**
 * Qué hace la persona en cada toma. En un corte el cuerpo ya está en la pose nueva desde el primer cuadro; si la cámara sigue, llega de a poco.
 * @param {{ tomas: Toma[], e: import('./estilos.mjs').Estilo, giro: Toma, persona: any, gestos: Record<string, [string, number, number][]>, planos: any[], una: <T>(l: T[]) => T }} p
 */
function actuar({ tomas, e, giro, persona, gestos, planos, una }) {
  /** @type {Record<string, any>} */
  const p = { ...persona, hace: [], mira: [], caras: [] }
  if (e.habla) p.habla = true
  if (e.quieta) return { ...p, hace: [[0, 'm_gestic_thoughtful_01', 5, 0]] }
  /** @type {Record<string, number>} */
  const usados = {}
  /** Afuera de su tramo un movimiento tapa la cara: si la toma dura más, se encadena con otro. @param {string} que @param {number} t @param {number} mezcla @param {number} fin */
  const hacer = (que, t, mezcla, fin) => {
    const l = /** @type {[string, number, number][]} */ (gestos[que])
    usados[que] ??= Math.floor(una([0, 1, 2, 3]))
    /** @type {[string, number, number]} */
    let w = /** @type {any} */ (l[usados[que] % l.length])
    for (let k = 0; k < l.length; k++) {
      const x = /** @type {[string, number, number]} */ (l[usados[que]++ % l.length])
      if (x[2] - x[1] > w[2] - w[1]) w = x
      if (x[2] - x[1] >= fin - t) { w = x; break }
    }
    p.hace.push([r(t), w[0], w[1], 1, mezcla])
    const queda = t + w[2] - w[1]
    if (queda < fin - 0.2) hacer(que === 'duda' ? 'explica' : que, queda - 0.25, 0.4, fin)
  }
  /** @type {Record<string, number>} */
  const vueltas = {}
  const pantallas = /** @type {any[][]} */ ([])
  const cambia = /** @type {number[]} */ ([])
  const ventanas = /** @type {[number, number][]} */ ([])
  const solo = /** @type {any[]} */ ([])
  const muestra = /** @type {any[]} */ ([])

  tomas.forEach((s, k) => {
    const dur = s.fin - s.t
    const [t, mezcla] = k === 0 ? [0, 0] : s.corta ? [s.t - YA.antes, YA.dura] : [s.t, 0.5]
    const conTelefono = s.clase === 'telefono' || s.clase === 'inserto'
    const lista = ACCIONES[s.tono].filter((x) => gestos[x]?.length)
    // La portada arranca con las manos ya en el aire: un gesto que empieza desde los brazos caídos no frena a nadie.
    const accion = conTelefono ? 'quieto' : k === 0 ? 'explica' : s === giro && k > 1 ? 'festeja' : /** @type {string} */ (lista[(vueltas[s.tono] = (vueltas[s.tono] ?? -1) + 1) % lista.length])
    hacer(accion, t, mezcla, s.fin)

    // Una portada con cara de preocupado no frena a nadie: la pregunta entra con las cejas arriba.
    const [gesto, fuerza] = s === giro ? /** @type {[string, number]} */ (['alegria', 0.9]) : k === 0 && s.tono === 'pregunta' ? /** @type {[string, number]} */ (['sorpresa', 0.6]) : CARAS[s.tono]
    p.caras.push([r(k === 0 ? -1 : t), gesto, fuerza, k === 0 ? 0.1 : s.corta ? YA.dura : 0.35])
    if (s.clase === 'telefono') {
      p.mira.push([r(t), 'mano', 0.85, YA.dura], [r(s.t + Math.min(0.9, dur * 0.4)), 'camara', 1, 0.4])
    } else if ((s.tono === 'problema' || s.tono === 'pregunta') && k > 0 && !conTelefono && dur > 2) {
      p.mira.push([r(t), [r(-0.8 * e.s), -1.2, 1.15], 0.6, s.corta ? YA.dura : 0.35], [r(s.t + 0.75), 'camara', 1, 0.4])
    } else p.mira.push([r(k === 0 ? -1 : t), 'camara', 0.95, k === 0 ? 0.1 : s.corta ? YA.dura : 0.35])

    if (conTelefono && e.telefono) {
      for (const [d, x] of s.pantallas ?? []) {
        if (pantallas.length) cambia.push(paso(s.t + d))
        pantallas.push(x)
      }
      if (s.clase === 'inserto') {
        // Queda de frente a la mitad de la toma: la cámara lo rodea y el teléfono se deja ver de un lado y del otro.
        solo.push({ de: s.t, hasta: s.fin, giro: r((planos[k * 2].vuelta + planos[k * 2 + 1].vuelta) / 2), desde: -40 * e.s, ladeo: -2.5 * e.s })
      } else {
        ventanas.push([s.t, s.fin])
        muestra.push({ de: r(s.t - YA.antes), hasta: r(s.fin - YA.antes), dur: YA.dura, lejos: e.telefono.lejos, ladeo: e.telefono.ladeo, en: [0.26, 0.61] })
      }
    }
  })
  if (e.telefono && pantallas.length) {
    p.objeto = { que: 'telefono', pantallas, cambia, dur: 0, ...(ventanas.length ? { ventanas, agarre: e.telefono.agarre, ...(e.telefono.luz ? { luz: e.telefono.luz } : {}) } : {}), ...(solo.length ? { solo } : {}) }
    if (ventanas.length) Object.assign(p, { dedos: { d: e.telefono.dedos }, muestra })
  }
  return p
}

/** @param {Toma[]} tomas @param {string} estilo @param {Toma} giro @param {number} entraCta */
function efectosDe(tomas, estilo, giro, entraCta) {
  const juego = estilo === 'pixel' || estilo === 'retro'
  /** @type {{ t: number, sfx: string, vol: number }[]} */
  const xs = []
  for (const s of tomas) {
    if (s.clase === 'telefono' || s.clase === 'inserto') {
      for (const [d, [f]] of s.pantallas ?? []) xs.push({ t: r(s.t + d), sfx: f === 'web_lista' ? 'aviso' : d === 0 ? 'aparece' : f === 'codigo' ? 'tecla' : f === 'web_lenta' ? 'tic' : 'pop', vol: d === 0 ? 0.3 : 0.34 })
    }
    if (juego && s.tono === 'problema' && s.t > 0) xs.push({ t: s.t, sfx: 'golpe', vol: 0.32 })
    if (estilo === 'lapiz' && s.titulo && s.t > 0) xs.push({ t: s.t, sfx: 'lapiz', vol: 0.4 })
  }
  if (estilo === 'marmol') xs.push({ t: 0.35, sfx: 'interruptor', vol: 0.55 })
  xs.push({ t: giro.t, sfx: juego ? 'nivel' : 'campanita', vol: juego ? 0.45 : 0.24 }, { t: r(entraCta + 0.35), sfx: 'pop', vol: 0.4 })
  return xs
}
