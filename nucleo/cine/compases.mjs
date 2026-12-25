// @ts-check
import { buscarFrase, normalizar, tokens } from '../../formatos/_comun/tiempos.mjs'

/**
 * De un guion de cualquier formato con voz a una sola lista de ideas: qué se dice, qué se lee en pantalla, qué muestra el
 * teléfono y con qué ánimo. El director no sabe de formatos.
 * @typedef {import('../../formatos/_comun/tiempos.mjs').Palabra} Palabra
 * @typedef {'pregunta' | 'problema' | 'dato' | 'solucion' | 'cierre'} Tono
 * @typedef {[number, any[]]} Pantalla  a los cuántos segundos de la toma aparece, y qué función de `cine/motor/pantallas.py` la dibuja
 * @typedef {{ frase: string, titulo: string | null, tono: Tono, pantallas?: Pantalla[] | null, filas?: { concepto: string, valor: string }[],
 *   mito?: boolean, mitad?: boolean, lado?: string[] }} Idea
 * @typedef {Idea & { t: number, i: number, j: number, literal: boolean }} Compas
 * @typedef {{ info: boolean, conTelefono: boolean }} Modo  info: la marca explica reglas y no dolores
 */

const LARGO_TITULO = 46
const LARGO_FRASE = 60

/** Un título sin el punto final; si no entra, su primera oración, y si tampoco, nada: esa toma va con subtítulos. @param {unknown} texto @param {number} [max] */
export function rotulo(texto, max = LARGO_TITULO) {
  const t = String(texto ?? '').trim().replace(/[.,;:…]+$/u, '')
  if (!t) return null
  const cap = t.charAt(0).toLocaleUpperCase('es') + t.slice(1)
  if (cap.length <= max) return cap
  const primera = (cap.split(/(?<=[.;:])\s+/u)[0] ?? '').replace(/[.,;:…]+$/u, '')
  return primera.length <= max && primera.split(' ').length >= 3 ? primera : null
}

/** @type {Record<string, number>} */
const NUMEROS = {
  dos: 2, tres: 3, cuatro: 4, cinco: 5, seis: 6, siete: 7, ocho: 8, nueve: 9, diez: 10, once: 11, doce: 12, trece: 13, catorce: 14, quince: 15, dieciséis: 16, diecisiete: 17, dieciocho: 18, diecinueve: 19,
  veinte: 20, veintiún: 21, veintiuno: 21, veintidós: 22, veintitrés: 23, veinticuatro: 24, veinticinco: 25, veintiséis: 26, veintisiete: 27, veintiocho: 28, veintinueve: 29, treinta: 30, cuarenta: 40, cincuenta: 50, sesenta: 60, setenta: 70, ochenta: 80, noventa: 90, cien: 100,
}
/** @type {Record<string, number>} */
const NUMBERS = { two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11, twelve: 12, fifteen: 15, twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, ninety: 90 }
const UNIDADES = /^(?:días?|horas?|semanas?|mes(?:es)?|años?|segundos?|minutos?|cuotas?|veces|por ciento|days?|hours?|weeks?|months?|years?|seconds?|minutes?|times|percent)(?!\p{L})/iu

/**
 * En pantalla un número se lee de un vistazo si está en cifras. Los chicos sueltos quedan en letras: "los dos" no es "los 2".
 * @param {string} titulo @param {string} [idioma]
 */
export function enCifras(titulo, idioma = 'es-AR') {
  const tabla = idioma.startsWith('en') ? NUMBERS : NUMEROS
  const s = titulo
    .replace(/(?<!\p{L})(treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa) y (un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve)(?!\p{L})/giu, (_, d, u) => String((NUMEROS[d.toLowerCase()] ?? 0) + (NUMEROS[u.toLowerCase()] ?? 1)))
    .replace(/\p{L}+/gu, (w, /** @type {number} */ k, /** @type {string} */ todo) => {
      const n = tabla[w.toLowerCase()]
      return n === undefined || !Object.hasOwn(tabla, w.toLowerCase()) || (n < 10 && !UNIDADES.test(todo.slice(k + w.length).trimStart())) ? w : String(n)
    })
  return s.replace(/(\d) (?:por ciento|percent)(?!\p{L})/giu, idioma.startsWith('en') ? '$1%' : '$1 %')
}

const DEBILES = new Set(
  'y e o u ni que de del a al en con por para sin sobre tu tus su sus mi mis el la los las lo un una unos unas es son se te me nos le les como cada mas muy ya no si cuando donde este esta estos estas ese esa eso esto hay fue ser esta estan the a an of to in on and or your you is are it for with'.split(' '),
)

/** La palabra que se pinta: una cifra con su unidad, y si no hay, la última con peso, donde cae el acento de la frase. @param {string} titulo */
export function fuerte(titulo) {
  // Con dos números manda el que trae unidad: en "PAMI (Ley 19.032) 3 %" el dato no es la ley.
  const cifras = [...titulo.matchAll(/\d[\d.,/]*(?:\s?%|\s(?:días?|horas?|mes(?:es)?|años?|segundos?|minutos?|cuotas?|days?|hours?|seconds?))?/gu)]
  const cifra = cifras.find(([x]) => /[%\p{L}]/u.test(x)) ?? cifras[0] ?? titulo.match(/(?<!\p{L})(?:dos|tres|cuatro|cinco|seis|diez|quince|veinte|treinta|two|three|five|ten|fifteen) (?:días?|horas?|meses|años|segundos|minutos|cuotas|days|hours|seconds)/iu)
  if (cifra) return cifra[0].replace(/[.,]$/, '').trim()
  const ps = titulo.split(/\s+/).map((p) => p.replace(/^[¿¡"“(]+|[?!.,;:"”)…]+$/gu, '')).filter(Boolean)
  return ps.filter((p) => p.length >= 4 && !DEBILES.has(normalizar(p))).at(-1) ?? ps.at(-1) ?? titulo
}

const PROPIOS = /^(?:Instagram|Google|WhatsApp|Facebook|TikTok|Assistify|Mercado|Excel|Calcular|Apex|Internet|[\p{Lu}\p{N}]{2,}|I\b)/u
/** @param {{ titulo: string, items: string[] }} lado */
const conItem = ({ titulo, items }) => {
  const x = items[0] ?? ''
  return rotulo(x ? `${titulo}: ${PROPIOS.test(x) ? x : x.charAt(0).toLocaleLowerCase('es') + x.slice(1)}` : titulo) ?? rotulo(titulo)
}

// Con la raíz alcanza: la tarjeta dice "consulta directa" y la voz, "consultas".
const raices = (/** @type {string} */ texto) => tokens(texto).filter((w) => w.length >= 4 && !DEBILES.has(w)).map((w) => w.slice(0, 5))

/**
 * Qué lado de una comparación está contando la voz y desde qué palabra se pasa al otro. Mostrar "Antes" mientras se dice lo bueno
 * confunde más que no mostrarlo: si la voz nombra uno solo, va ése. Si no nombra a ninguno, primero el malo y a la mitad el bueno. Del
 * bueno no se vuelve al malo, salvo donde los dos lados son reglas y no un antes y un después (`info`).
 * @param {Idea} mal @param {Idea} bien @param {Palabra[]} palabras @param {number} desde @param {number} hasta @param {boolean} info
 * @returns {{ primero: Idea, luego: Idea | null, en: number }}
 */
function lados(mal, bien, palabras, desde, hasta, info) {
  const nombra = (/** @type {Idea} */ x, /** @type {Idea} */ otro) =>
    palabras.findIndex((p, q) => q >= desde && q < hasta && raices(p.texto).some((w) => x.lado?.includes(w) && !otro.lado?.includes(w)))
  const m = nombra(mal, bien)
  const b = nombra(bien, mal)
  if (b < 0) return { primero: mal, luego: m < 0 ? bien : null, en: -1 }
  if (m < 0 || (b < m && !info)) return { primero: bien, luego: null, en: -1 }
  let en = Math.max(m, b)
  while (en - 1 > Math.min(m, b) && !/[.,;:?!…]$/u.test(palabras[en - 1]?.texto ?? '')) en--
  return m < b ? { primero: mal, luego: bien, en } : { primero: bien, luego: mal, en }
}

/** @param {{ titulo: string, items: string[] }} lado @param {boolean} bien @returns {Pantalla[]} */
const deLado = ({ titulo, items }, bien) => items.map((_, n) => [n * 0.5, ['lado', titulo, items, bien, n + 1]])

/** @param {any} b un bloque del explicador @param {Tono} tono @param {Modo} modo @returns {Idea[]} */
function deBloque({ frase, visual: v }, tono, { conTelefono }) {
  const base = { frase, titulo: rotulo(frase), tono }
  switch (v?.tipo) {
    case 'titulo':
      return [{ ...base, titulo: rotulo(v.texto) }]
    case 'navegador':
      return v.estado === 'lento'
        ? [{ ...base, tono: 'problema', pantallas: [[0, ['web_lenta', v.url, 0.08]], [0.5, ['web_lenta', v.url, 0.2]], [1.25, ['web_lenta', v.url, 0.24]]] }]
        : [{ ...base, tono: 'solucion', pantallas: [[0, ['web_lenta', v.url, 0.7]], [0.4, ['web_lista', v.url]]] }]
    case 'busqueda': {
      const i = typeof v.destacado === 'number' ? v.destacado : Math.max(0, v.resultados.indexOf(v.destacado))
      return [{ ...base, pantallas: [[0, ['buscador', v.consulta, v.resultados, i, true]], [0.6, ['buscador', v.consulta, v.resultados, i]]] }]
    }
    case 'celular-vs-compu':
      return [{ ...base, titulo: rotulo(v.celular) ?? base.titulo, pantallas: [[0, [tono === 'problema' ? 'web_vieja' : 'web_lista', 'tunegocio.com']]] }]
    case 'comparacion':
      return [
        { ...base, titulo: conTelefono ? rotulo(v.izq.titulo) : conItem(v.izq), tono: 'problema', pantallas: deLado(v.izq, false), lado: raices([v.izq.titulo, ...v.izq.items].join(' ')) },
        { ...base, titulo: conTelefono ? rotulo(v.der.titulo) : conItem(v.der), tono: 'solucion', pantallas: deLado(v.der, true), mitad: true, lado: raices([v.der.titulo, ...v.der.items].join(' ')) },
      ]
    case 'cuenta': {
      const filas = v.filas.map((/** @type {any} */ f) => [f.concepto, f.valor])
      const total = v.total ? [v.total.concepto, v.total.valor] : null
      return [{
        ...base,
        titulo: conTelefono && v.total ? rotulo(`${v.total.concepto}: ${v.total.valor}`) ?? base.titulo : base.titulo,
        tono: 'dato',
        filas: v.filas,
        pantallas: [...filas, ...(total ? [total] : [])].map((_, n) => /** @type {Pantalla} */ ([n * 0.6, ['cuenta', filas, total, Math.min(n + 1, filas.length), n >= filas.length]])),
      }]
    }
    case 'codigo':
      return [{ ...base, pantallas: v.lineas.map((/** @type {string} */ _, /** @type {number} */ n) => [n * 0.4, ['codigo', v.lineas, n + 1]]) }]
    default:
      return [base]
  }
}

/** @type {Record<string, (c: any, modo: Modo) => Idea[]>} */
const FORMATOS = {
  explicador: (c, modo) => {
    const n = c.bloques.length
    return c.bloques.flatMap((/** @type {any} */ b, /** @type {number} */ k) => deBloque(b, k === n - 1 ? 'solucion' : modo.info || k >= n / 2 ? 'dato' : 'problema', modo))
  },
  mito: (c) =>
    c.tarjetas.flatMap((/** @type {any} */ x) => [
      { frase: x.mito, titulo: rotulo(x.mito, LARGO_FRASE), tono: 'problema', mito: true },
      { frase: x.realidad, titulo: rotulo(x.realidad, LARGO_FRASE), tono: 'solucion' },
    ]),
  'lista-de-errores': (c) =>
    c.errores.flatMap((/** @type {any} */ x) => [
      { frase: x.error, titulo: rotulo(x.error, LARGO_FRASE), tono: 'problema' },
      { frase: x.arreglo, titulo: rotulo(x.arreglo, LARGO_FRASE), tono: 'solucion' },
    ]),
  pregunta: (c) => [
    { frase: c.pregunta, titulo: rotulo(c.pregunta, LARGO_FRASE), tono: 'pregunta' },
    { frase: c.respuesta, titulo: rotulo(c.respuesta, LARGO_FRASE), tono: 'solucion' },
    ...c.claves.map((/** @type {string} */ x) => ({ frase: x, titulo: rotulo(x, LARGO_FRASE), tono: 'dato' })),
  ],
  comparador: (c) => [
    ...c.a.puntos.flatMap((/** @type {string} */ x, /** @type {number} */ k) => [
      { frase: x, titulo: rotulo(x, LARGO_FRASE), tono: 'problema' },
      ...(c.b.puntos[k] ? [{ frase: c.b.puntos[k], titulo: rotulo(c.b.puntos[k], LARGO_FRASE), tono: 'solucion' }] : []),
    ]),
    { frase: c.veredicto, titulo: rotulo(c.veredicto, LARGO_FRASE), tono: 'solucion' },
  ],
  'cuenta-regresiva': (c) => c.pasos.map((/** @type {any} */ x, /** @type {number} */ k) => ({ frase: x.que, titulo: rotulo(x.que, LARGO_FRASE), tono: k === c.pasos.length - 1 ? 'solucion' : 'dato' })),
  'antes-despues': (c) => [
    ...c.antes.defectos.map((/** @type {string} */ x) => ({ frase: x, titulo: rotulo(x), tono: 'problema' })),
    { frase: c.despues.titular, titulo: rotulo(c.despues.titular), tono: 'solucion', pantallas: c.despues.pantallas ? null : [[0, ['web_lista', 'tunegocio.com', c.negocio.nombre, c.despues.boton]]] },
    ...c.despues.secciones.map((/** @type {string} */ x) => ({ frase: x, titulo: rotulo(x), tono: 'solucion' })),
  ],
}

/** Un chat no tiene voz: ese formato sigue en el motor de siempre. @param {any} guion */
export const sirveParaCine = (guion) => typeof guion?.voz === 'string' && Object.hasOwn(FORMATOS, guion?.formato)

const sinSignos = (/** @type {string} */ s) => s.replace(/[¿?¡!]/g, '')

/**
 * Cuándo nombra la voz cada renglón de una cuenta, en orden; null si alguno no se dice o dos caen pegados.
 * @param {{ concepto: string }[]} filas @param {Palabra[]} palabras @param {number} i @param {number} hasta @returns {{ t: number, i: number }[] | null}
 */
function momentos(filas, palabras, i, hasta) {
  /** @type {{ t: number, i: number }[]} */
  const r = []
  for (const f of filas) {
    const clave = tokens(f.concepto).find((w) => w.length >= 4 && !DEBILES.has(w))
    const k = palabras.findIndex((p, q) => q >= i && p.inicio < hasta && normalizar(p.texto) === clave)
    const p = palabras[k]
    if (!clave || !p || (r.length && p.inicio - /** @type {{ t: number }} */ (r.at(-1)).t < 1)) return null
    r.push({ t: p.inicio, i: k })
    i = k + 1
  }
  return r
}

/** @param {Compas} c @param {number} hasta @param {Palabra[]} palabras @param {boolean} conTelefono @returns {Compas[]} */
function porFila(c, hasta, palabras, conTelefono) {
  const r = c.filas ? momentos(c.filas, palabras, c.i, hasta) : null
  if (!r || !c.filas) return [c]
  if (conTelefono) {
    const ultimo = /** @type {{ t: number }} */ (r.at(-1)).t
    return [{ ...c, pantallas: (c.pantallas ?? []).map(([, p], n) => [n === 0 ? 0 : Math.max(0.3, (r[n]?.t ?? ultimo + 0.9) - 0.1 - c.t), p]) }]
  }
  // Sin teléfono, una cuenta se cuenta con títulos: un renglón cada vez que la voz lo nombra.
  if (!c.filas.every((f) => /\d/.test(f.valor))) return [c]
  return c.filas.map((f, k) => ({ ...c, titulo: rotulo(`${f.concepto} ${f.valor}`), t: k === 0 ? c.t : /** @type {{ t: number }} */ (r[k]).t, i: /** @type {{ i: number }} */ (r[k]).i, j: /** @type {{ i: number }} */ (r[k]).i, literal: false }))
}

/**
 * Dónde se dice cada frase. La que no está tal cual (la tarjeta dice una cosa y la voz la cuenta con otras palabras) va con la
 * oración que quedó libre en su lugar: guion y pantalla están escritos en el mismo orden.
 * @param {string[]} frases @param {Palabra[]} palabras @param {number} desde @returns {({ i: number, j: number } | null)[]}
 */
function ubicar(frases, palabras, desde) {
  let i = desde
  const r = frases.map((f) => {
    const m = buscarFrase(palabras, f, { desde_i: i })
    if (m) i = m.i + 1
    return m && { i: m.i, j: m.j }
  })
  const arranques = palabras.flatMap((_, k) => (k >= desde && (k === desde || /[.!?…:]$/u.test(palabras[k - 1]?.texto ?? '')) ? [k] : []))
  for (let k = 0; k < r.length; k++) {
    if (r[k]) continue
    const antes = r[k - 1]?.j ?? desde - 1
    const luego = r.slice(k + 1).find(Boolean)?.i ?? palabras.length
    const libre = arranques.find((a) => a > antes && a < luego)
    if (libre === undefined) continue
    const sig = arranques.find((a) => a > libre) ?? palabras.length
    r[k] = { i: libre, j: sig - 1 }
  }
  return r
}

/**
 * Las ideas en el momento en que se dicen. Sólo entran las que la voz dice: una idea sin su frase no tiene dónde ir.
 * @param {any} guion @param {Palabra[]} palabras @param {{ desde_i?: number, fin?: number } & Partial<Modo>} [op] @returns {Compas[]}
 */
export function compasesDe(guion, palabras, { desde_i = 0, info = false, conTelefono = true, fin = palabras.at(-1)?.fin ?? 0 } = {}) {
  const ideas = /** @type {Idea[]} */ (FORMATOS[guion.formato]?.(guion.contenido, { info, conTelefono }) ?? [])
  const enteras = ideas.filter((x) => !x.mitad)
  const dichas = ubicar(enteras.map((x) => sinSignos(x.frase)), palabras, desde_i)
  /** @type {Compas[]} */
  const cs = []
  enteras.forEach((x, k) => {
    const m = dichas[k]
    if (!m) return
    const suyas = palabras.slice(m.i, m.j + 1).map((p) => normalizar(p.texto)).filter(Boolean)
    const otra = ideas[ideas.indexOf(x) + 1]
    const { primero, luego, en } = otra?.mitad ? lados(x, otra, palabras, m.i, dichas.slice(k + 1).find(Boolean)?.i ?? palabras.length, info) : { primero: x, luego: null, en: -1 }
    cs.push({ ...primero, t: /** @type {Palabra} */ (palabras[m.i]).inicio, i: m.i, j: m.j, literal: primero.titulo !== null && tokens(primero.titulo).join(' ') === suyas.join(' ') })
    if (luego) cs.push({ ...luego, t: palabras[en]?.inicio ?? NaN, i: -1, j: -1, literal: false })
  })
  cs.forEach((c, k) => {
    if (!Number.isNaN(c.t)) return
    const a = /** @type {Compas} */ (cs[k - 1])
    const b = cs.slice(k + 1).find((x) => !Number.isNaN(x.t))?.t ?? fin
    c.t = a.t + (b - a.t) * 0.5
  })
  return cs.flatMap((c, k) => porFila(c, cs[k + 1]?.t ?? fin, palabras, conTelefono))
}
