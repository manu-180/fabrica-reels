// @ts-check

/**
 * Los estilos de los reels de cine: qué mundo los dibuja (`cine/motor/mundos/`), quién actúa, dónde y con qué colores.
 * `segundos` es lo que tarda un dibujo en un runner de GitHub y `cada`, cuántos cuadros dura: de ahí sale en cuántas máquinas
 * se reparte un reel. `s` es el lado del que entra la primera toma, que tiene que ser el mismo de la luz.
 * `camara.altos` son los metros de cuadro con que abre cada clase de toma; `entra`, cuánto se acerca por segundo; `gira`, los grados
 * por segundo que la rodea, y `abre`, desde qué ángulo.
 * @typedef {'gancho' | 'gesto' | 'angulo' | 'cara' | 'telefono' | 'inserto' | 'cierre'} Clase
 * @typedef {{ altos: Partial<Record<Clase, number>>, entra: number, gira: number, abre: number, picado?: number, aire?: number }} Camara
 * @typedef {{ tam: number, letra?: string, mide?: (c: string) => number }} Tamano de una letra de consola; sin `mide` es de ancho fijo
 * @typedef {{ pasos: Tamano[], ancho: number, y0: number, alto: number }} Letra
 * @typedef {{ marca: string, guion: any, tomas: { t: number, fin: number, tono: string, titulo: string | null, mito?: boolean }[], giro: number, una: <T>(l: T[]) => T }} Plan
 * @typedef {{ n: number, nombre: string, mundo: string, camara: Camara, segundos: number, cada: number, rotulos: 'limpio' | 'contorno' | 'papel' | 'pixel',
 *   musica: string, fuerte?: string, habla: boolean, s: 1 | -1, inclina?: number, telefono: null | { dedos: any[], agarre: any, luz?: number, lejos: number, ladeo: number, fstop?: number },
 *   elenco: { m: any[], f: any[] }, paletas: Record<string, string[]>, letra?: Letra, ambiente: (p: Plan) => any, toma?: (k: number, p: Plan) => any, quieta?: boolean }} Estilo
 */

/** @type {Camara} */
const PERSONA = { altos: { gancho: 1.52, gesto: 1.44, angulo: 1.28, cara: 1.04, telefono: 1.12, cierre: 1.36 }, entra: 0.028, gira: 1.7, abre: 12 }

const PUNO = 'm_cell_phone_textmessage'
/** @param {number} cuanto @param {number} [pulgar] */
const dedos = (cuanto, pulgar) => [PUNO, 1.6, cuanto, ...(pulgar === undefined ? [] : [pulgar])]

const DOCENTE = { quien: 'realista/docente' }
const BARBA = { quien: 'realista/barba' }
const SACO = { quien: 'realista/saco' }
const BUZO = { quien: 'anime/buzo', tintes: { TOPS: 'acento' } }
const CHALECO = { quien: 'anime/chaleco' }
const VICTORIA = { quien: 'anime/victoria' }

/** @type {Record<string, string[]>} */
const PINTADOS = { 'apex-stack': ['dib-esquina', 'dib-calle', 'dib-mercado', 'dib-cafeteria'], 'apex-webssites': ['dib-esquina', 'dib-calle'], assistify: ['dib-atelier'], 'calcular-ar': ['dib-muelle', 'dib-calle', 'dib-cafeteria'] }
const pintado = (/** @type {Plan} */ p) => p.una(PINTADOS[p.marca] ?? ['dib-calle'])

/** Lugares de verdad para el realista, con la luz que les corresponde. @type {Record<string, any>} */
const LUGARES = {
  bar: { fondo: 'bar', luz: 'noche', agranda: 0.8, fuerza: 0.34, clave: 2.1, contra: 1.15 },
  loft: { fondo: 'loft', luz: 'tarde' },
  local: { fondo: 'lanas', luz: 'tarde' },
  taller: { fondo: 'taller', luz: 'tarde' },
  cafe: { fondo: 'cafe', luz: 'dia' },
  oficina: { fondo: 'oficina', luz: 'dia' },
  aula: { fondo: 'aula', luz: 'dia' },
}
/** @type {Record<string, string[]>} */
const DE_VERDAD = { 'apex-stack': ['bar', 'loft', 'local', 'taller', 'cafe'], assistify: ['aula', 'taller', 'local', 'loft'], 'calcular-ar': ['oficina', 'cafe', 'loft', 'taller'] }

// Tan gruesa como Press Start 2P y mucho más angosta: con ella un gancho de siete palabras entra grande en la portada.
const ANCHOS = new Map([[8, "IÍ ¡!.:'"], [10, ',;()'], [12, 'EFLTZÉ1-/"°=ºª'], [16, 'MNVWXYÑ+%']].flatMap(([w, cs]) => [...String(cs)].map((c) => /** @type {[string, number]} */ ([c, Number(w)]))))
/** @type {Tamano} */
const SILKSCREEN = { tam: 16, letra: 'silkscreen', mide: (c) => ANCHOS.get(c.toUpperCase()) ?? 14 }

/** @type {Record<string, Estilo>} */
export const ESTILOS = {
  realista: {
    n: 3, nombre: 'Realista', mundo: 'realista', camara: PERSONA, segundos: 13, cada: 1, rotulos: 'limpio', musica: 'realista', habla: true, s: -1,
    telefono: { dedos: dedos(0.3), agarre: { alto: 0.04 }, luz: 1.3, lejos: 0.42, ladeo: -6, fstop: 4 },
    elenco: { m: [{ ...BARBA, giro: -14, x: 0.02 }, { ...SACO, giro: -12 }], f: [{ ...DOCENTE, giro: -12 }] },
    paletas: { 'apex-stack': ['crema', 'bosque'], assistify: ['papel'], 'calcular-ar': ['menta'] },
    ambiente: (p) => ({ lado: -1, ...LUGARES[p.una(DE_VERDAD[p.marca] ?? ['loft'])] }),
  },
  anime: {
    n: 4, nombre: 'Anime', mundo: 'anime', camara: PERSONA, segundos: 15, cada: 2, rotulos: 'contorno', musica: 'anime', habla: true, s: 1, inclina: 4,
    telefono: { dedos: dedos(0.02, 0.12), agarre: { alto: 0.032 }, lejos: 0.4, ladeo: -7 },
    elenco: { m: [{ ...BUZO, giro: 12 }, { ...CHALECO, giro: 10 }], f: [{ ...VICTORIA, giro: 10 }] },
    paletas: { 'apex-stack': ['crema', 'tinta'], assistify: ['papel', 'teal'], 'calcular-ar': ['papel', 'menta'] },
    ambiente: (p) => ({ fondo: pintado(p), agranda: 0.6, lado: 1, rafagas: p.tomas.filter((s) => s.t === p.giro).map((s) => [s.t, s.fin]) }),
  },
  comic: {
    n: 5, nombre: 'Cómic', mundo: 'comic', camara: PERSONA, segundos: 11, cada: 2, rotulos: 'contorno', musica: 'comic', fuerte: '#FFE14A', habla: true, s: 1, inclina: 3,
    telefono: { dedos: dedos(0.3), agarre: { alto: 0.05 }, lejos: 0.42, ladeo: -6 },
    elenco: { m: [{ ...BARBA, giro: 10 }, { ...SACO, giro: 10 }], f: [{ ...DOCENTE, giro: 10 }] },
    paletas: { 'apex-stack': ['crema'], assistify: ['papel'], 'calcular-ar': ['papel'] },
    ambiente: () => ({ lado: 1, colores: ['#2FB7C9', '#F2542D', '#2A9D6F', '#7A4BD0'], fuerte: '#FFE14A' }),
  },
  manga: {
    n: 6, nombre: 'Manga', mundo: 'manga', camara: PERSONA, segundos: 21, cada: 2, rotulos: 'contorno', musica: 'manga', habla: true, s: 1, inclina: 5,
    telefono: null,
    elenco: { m: [{ ...CHALECO, giro: 6 }, { ...BUZO, giro: 8 }], f: [{ ...VICTORIA, giro: 8 }] },
    paletas: { 'apex-stack': ['crema'], assistify: ['papel'], 'calcular-ar': ['papel'] },
    ambiente: (p) => ({ fondo: pintado(p), lado: 1, metros: 5.4 }),
    toma: (k) => ({ fondo: k % 2 === 0 ? 'lugar' : 'foco' }),
  },
  noir: {
    n: 7, nombre: 'Policial', mundo: 'noir', camara: PERSONA, segundos: 21, cada: 1, rotulos: 'limpio', musica: 'noir', habla: true, s: -1,
    telefono: null,
    elenco: { m: [{ ...SACO, giro: -20, sombrero: true }], f: [{ ...DOCENTE, giro: -16 }] },
    paletas: { 'apex-stack': ['noche', 'bosque'], assistify: ['teal'], 'calcular-ar': ['selva', 'noche'] },
    ambiente: () => ({ lado: 1, clave: 950, abre: [[0, 0.12], [0.9, 0.34], [99, 0.34]] }),
  },
  oleo: {
    n: 8, nombre: 'Óleo', mundo: 'oleo', camara: PERSONA, segundos: 12, cada: 2, rotulos: 'limpio', musica: 'oleo', habla: true, s: 1,
    telefono: null,
    elenco: { m: [{ ...BARBA, giro: 12 }, { ...SACO, giro: 12 }], f: [{ ...DOCENTE, giro: 14 }] },
    paletas: { 'apex-stack': ['bosque', 'crema'], assistify: ['papel'], 'calcular-ar': ['papel'] },
    ambiente: (p) => ({ fondo: pintado(p), ilumina: 'taller', luz: 'tarde', lado: 1, agranda: 0.72, z: 1.5 }),
  },
  lapiz: {
    n: 9, nombre: 'Lápiz', mundo: 'lapiz', camara: PERSONA, segundos: 8, cada: 2, rotulos: 'papel', musica: 'lapiz', habla: true, s: 1,
    telefono: { dedos: dedos(0.3), agarre: { alto: 0.06 }, lejos: 0.42, ladeo: -6 },
    elenco: { m: [{ ...SACO, giro: 10 }, { ...BARBA, giro: 10 }], f: [{ ...DOCENTE, giro: 10 }] },
    paletas: { 'apex-stack': ['crema', 'arcilla'], assistify: ['papel'], 'calcular-ar': ['papel', 'menta'] },
    ambiente: () => ({ lado: 1 }),
    toma: (k, p) => (p.tomas[k]?.t === p.giro ? { color: true } : {}),
  },
  papel: {
    n: 10, nombre: 'Papel recortado', mundo: 'papel', camara: PERSONA, segundos: 9, cada: 2, rotulos: 'papel', musica: 'papel', habla: true, s: 1,
    telefono: { dedos: dedos(0.02, 0.12), agarre: { alto: 0.032 }, lejos: 0.4, ladeo: -6 },
    // El vestido de la única mujer dibujada se deshace en láminas grises: este estilo va con varón.
    elenco: { m: [{ ...BUZO, tintes: undefined, giro: 8 }], f: [] },
    paletas: { 'apex-stack': ['crema', 'bosque'], assistify: ['teal'], 'calcular-ar': ['selva', 'menta'] },
    ambiente: () => ({ lado: 1 }),
  },
  pixel: {
    n: 11, nombre: 'Pixel 16 bits', mundo: 'pixel', camara: { ...PERSONA, altos: { gancho: 1.95, gesto: 1.85, angulo: 1.75, cara: 1.55, cierre: 1.9 }, abre: 8 }, letra: { pasos: [{ tam: 16 }, SILKSCREEN, { tam: 8 }], ancho: 162, y0: 42, alto: 320 }, segundos: 2.4, cada: 2, rotulos: 'pixel', musica: 'pixel', habla: true, s: 1,
    telefono: null,
    elenco: { m: [{ ...BARBA, giro: 8 }, { ...SACO, giro: 8 }], f: [{ ...DOCENTE, giro: 8 }] },
    paletas: { 'apex-stack': ['noche', 'tinta'], assistify: ['teal', 'noche'], 'calcular-ar': ['selva', 'noche'] },
    ambiente: (p) => ({ fondo: pintado(p), lado: 1 }),
    toma: (k, p) => ({ vida: Math.max(1, 3 - p.tomas.slice(0, k + 1).filter((s) => s.tono === 'problema').length + p.tomas.slice(0, k + 1).filter((s) => s.tono === 'solucion').length) }),
  },
  lowpoly: {
    n: 12, nombre: 'Maqueta', mundo: 'lowpoly', camara: { altos: { gancho: 3.25, gesto: 2.9, angulo: 2.65, cara: 2.35, cierre: 2.8 }, entra: 0.032, gira: 2.8, abre: 22, picado: 6, aire: 0.43 }, segundos: 12, cada: 1, rotulos: 'limpio', musica: 'lowpoly', habla: true, s: 1,
    telefono: null,
    elenco: { m: [{ ...BARBA, giro: 8, x: -0.02, y: -0.15, cambia: [['#A02020', 'acento']] }, { ...SACO, giro: 8, y: -0.15 }], f: [{ ...DOCENTE, giro: 8, y: -0.15 }] },
    paletas: { 'apex-stack': ['crema', 'tinta'], assistify: ['papel'], 'calcular-ar': ['menta'] },
    ambiente: (p) => ({ lado: 1, claro: true, ...(p.marca.startsWith('apex') ? { arma: p.giro } : {}) }),
  },
  bloques: {
    n: 13, nombre: 'Bloques', mundo: 'bloques', camara: { altos: { gancho: 2.85, gesto: 2.5, angulo: 2.3, cara: 1.95, cierre: 2.5 }, entra: 0.032, gira: 2.6, abre: 18, picado: 4, aire: 0.37 }, segundos: 14, cada: 1, rotulos: 'limpio', musica: 'bloques', fuerte: '#FFE65C', habla: true, s: 1,
    telefono: null,
    elenco: {
      m: [{ ...BARBA, giro: 8, piel: '#DBA47C', pelo: '#2B1C15', ojos: '#3A2416', flores: true, corto: true, paja: true, pantalon: '#E4CFA2' }],
      f: [{ ...DOCENTE, giro: 8, piel: '#E2B08A', pelo: '#5A3522', ojos: '#2F4A2B', pantalon: '#3B4A78' }],
    },
    paletas: { 'apex-stack': ['crema', 'tinta'], assistify: ['papel', 'teal'], 'calcular-ar': ['menta', 'papel'] },
    ambiente: (p) => ({ lado: 1, lugar: /vacacion/.test(`${p.guion.tema} ${p.guion.clave}`) ? 'playa' : 'pradera' }),
  },
  figura: {
    n: 14, nombre: 'Figura de colección', mundo: 'figura', camara: { altos: { gancho: 2.75, gesto: 2.2, angulo: 2.0, cara: 1.5, cierre: 2.15 }, entra: 0.035, gira: 2.4, abre: 15, aire: 0.28 }, segundos: 26, cada: 1, rotulos: 'limpio', musica: 'figura', habla: true, s: 1,
    telefono: null,
    elenco: { m: [{ ...BUZO, giro: 10 }], f: [{ ...VICTORIA, giro: 10 }] },
    paletas: { 'apex-stack': ['crema'], assistify: ['papel'], 'calcular-ar': ['menta'] },
    ambiente: (p) => ({
      lado: 1, pared: '#F2B98F', caja: 'acento', gira: [-10, 8],
      nombre: p.una(/** @type {Record<string, string[]>} */ ({ assistify: ['La profe de danza', 'La profe de yoga', 'La profe de cerámica'], 'calcular-ar': ['La que saca la cuenta'] })[p.marca] ?? ['Edición con página propia']),
      accesorios: [
        { que: 'telefono', pantallas: [p.marca === 'assistify' ? ['agenda', [['16 h', 'Julia', 'ocupado'], ['18 h', 'Martín', 'ocupado'], ['20 h', 'Sofía', 'ocupado']], 'Jueves', 1] : ['web_lista', 'tunegocio.com']], x: -0.52, z: 0.62, alto: 0.36, w: 0.3, h: 0.46, giro: 14 },
        { que: 'campana', arg: [], x: 0.52, z: 0.62, alto: 0.28, w: 0.36, h: 0.4, giro: -10 },
      ],
    }),
  },
  marmol: {
    n: 15, nombre: 'Mármol', mundo: 'marmol', camara: { altos: { gancho: 3.2, gesto: 2.55, angulo: 2.25, cara: 1.5, cierre: 2.3 }, entra: 0.035, gira: 2.6, abre: 22, aire: 0.28 }, segundos: 42, cada: 1, rotulos: 'limpio', musica: 'marmol', habla: false, s: -1, quieta: true,
    telefono: null,
    elenco: { m: [{ ...SACO, giro: -14 }, { ...BARBA, giro: -14 }], f: [{ ...DOCENTE, giro: -14 }] },
    paletas: { 'apex-stack': ['noche', 'bosque'], assistify: ['teal', 'noche'], 'calcular-ar': ['selva', 'noche'] },
    ambiente: (p) => ({ lado: 1, chapa: p.marca === 'calcular-ar' ? 'Derecho laboral argentino' : 'Obra original', prende: 0.35 }),
  },
  retro: {
    n: 16, nombre: 'Consola retro', mundo: 'retro', camara: { ...PERSONA, altos: { gancho: 2.3, gesto: 2.1, angulo: 1.9, cara: 1.65, cierre: 2.1 }, abre: 11 }, letra: { pasos: [{ tam: 24 }, { tam: 16 }, { tam: 8 }], ancho: 244, y0: 58, alto: 480 }, segundos: 6, cada: 2, rotulos: 'pixel', musica: 'retro', habla: false, s: 1,
    telefono: null,
    elenco: { m: [{ ...SACO, giro: 8 }, { ...BARBA, giro: 8 }], f: [{ ...DOCENTE, giro: 8 }] },
    paletas: { 'apex-stack': ['noche', 'tinta'], assistify: ['teal', 'noche'], 'calcular-ar': ['selva', 'noche'] },
    ambiente: () => ({ lado: 1 }),
    toma: (k, p) => {
      const s = p.tomas[k]
      if (!s?.mito || s.fin - s.t < 1.9) return {}
      const x = Math.round((s.t + Math.min(1.5, (s.fin - s.t) * 0.5)) * 12) / 12
      return { opciones: ['Verdad', 'Mito'], cursor: [[s.t, 0], [x, 1]], elige: Math.round((x + 0.45) * 12) / 12 }
    },
  },
}

/** Los elencos que tiene un estilo. @param {string} estilo @returns {('m' | 'f')[]} */
export const sexosDe = (estilo) => /** @type {('m' | 'f')[]} */ (['m', 'f']).filter((s) => (ESTILOS[estilo]?.elenco[s] ?? []).length > 0)

/** Los dibujados tienen la cabeza más grande y los brazos más cortos: el mismo movimiento les tapa la cara. @param {string} quien @param {'m' | 'f'} sexo @returns {keyof typeof GESTOS} */
export const cuerpoDe = (quien, sexo) => (quien.startsWith('anime/') ? (sexo === 'm' ? 'mv' : 'fv') : sexo)

/**
 * Movimientos capturados que se pueden usar con cada cuerpo: [clip, desde, hasta] en segundos. Están medidos: arrancan con las
 * manos ya en el aire, y afuera de estos tramos una mano tapa la cara o el título, o el torso queda de costado.
 * @type {Record<'m' | 'f' | 'mv' | 'fv', Record<string, [string, number, number][]>>}
 */
export const GESTOS = {
  m: {
    explica: [['m_gestic_talk_excited_01', 1.75, 9.75], ['m_gestic_talk_relaxed_01', 5.75, 10], ['m_gestic_talk_excited_01', 5.75, 13.75], ['m_gestic_talk_relaxed_01', 22.25, 28.25], ['m_gestic_talk_excited_01', 10, 18], ['m_gestic_talk_excited_01', 15, 23], ['m_gestic_talk_excited_01', 19, 25.25]],
    senala: [['m_gestic_presentation_left_01', 3.75, 6.25], ['m_gestic_presentation_right_01', 3.25, 11.25], ['m_gestic_presentation_left_01', 8.75, 16.75], ['m_gestic_presentation_right_01', 7.75, 14], ['m_gestic_presentation_left_01', 12.75, 20.75], ['m_gestic_presentation_right_01', 10.75, 12.75], ['m_gestic_presentation_left_01', 16.75, 22.25], ['m_gestic_presentation_right_01', 17.5, 20.25]],
    piensa: [],
    festeja: [['m_cheer_01', 1.75, 4], ['m_claphands_01', 0.25, 6], ['m_cheer_01', 4.5, 11.75], ['m_claphands_01', 3, 5.5], ['m_cheer_01', 8.25, 11.75], ['m_cheer_01', 14, 17], ['m_cheer_01', 18.75, 21.25]],
    quieto: [['m_gestic_talk_neutral_01', 0, 8], ['m_gestic_talk_relaxed_01', 0, 6], ['m_gestic_talk_neutral_01', 4, 12], ['m_gestic_talk_relaxed_01', 8.25, 16.25], ['m_gestic_talk_neutral_01', 8, 16], ['m_gestic_talk_relaxed_01', 16.5, 22.25], ['m_gestic_talk_neutral_01', 12, 20], ['m_gestic_talk_relaxed_01', 25, 32.5], ['m_gestic_talk_neutral_01', 16, 24], ['m_gestic_talk_neutral_01', 20, 28]],
    duda: [['m_gestic_shrug_01', 0.2, 1.9]],
  },
  f: {
    explica: [['f_gestic_talk_excited_01', 3, 11], ['f_gestic_talk_relaxed_01', 1.75, 3.75], ['f_gestic_talk_excited_01', 7, 11.25], ['f_gestic_talk_relaxed_01', 7.25, 15.25], ['f_gestic_talk_excited_01', 12.5, 20.5], ['f_gestic_talk_relaxed_01', 11.25, 17.5], ['f_gestic_talk_excited_01', 16.5, 24.5], ['f_gestic_talk_relaxed_01', 22.75, 26.25], ['f_gestic_talk_excited_01', 20.5, 28.5], ['f_gestic_talk_excited_01', 24.5, 28.75]],
    senala: [['f_gestic_presentation_left_01', 7.5, 15.5], ['f_gestic_presentation_right_01', 5.75, 10.75], ['f_gestic_presentation_left_01', 11.5, 16], ['f_gestic_presentation_right_01', 8.25, 10.75]],
    piensa: [],
    festeja: [['f_cheer_01', 1, 3], ['f_claphands_01', 1.5, 3.5], ['f_cheer_01', 7, 10], ['f_claphands_01', 4.5, 6.5], ['f_claphands_01', 6.75, 10.25]],
    quieto: [['f_gestic_talk_neutral_01', 0, 8], ['f_gestic_talk_relaxed_01', 0, 8], ['f_gestic_talk_neutral_01', 4, 12], ['f_gestic_talk_relaxed_01', 4, 12], ['f_gestic_talk_neutral_01', 8, 16], ['f_gestic_talk_relaxed_01', 8, 13.25], ['f_gestic_talk_neutral_01', 12, 20], ['f_gestic_talk_relaxed_01', 14.75, 22.75], ['f_gestic_talk_neutral_01', 16, 24], ['f_gestic_talk_relaxed_01', 18.75, 24.5]],
    duda: [['f_gestic_shrug_01', 0.2, 1.9]],
  },
  mv: {
    explica: [['m_gestic_talk_excited_01', 1.75, 4.5], ['m_gestic_talk_relaxed_01', 7, 9.25], ['m_gestic_talk_excited_01', 6, 14], ['m_gestic_talk_relaxed_01', 24.75, 26.75], ['m_gestic_talk_excited_01', 10.25, 17.75], ['m_gestic_talk_excited_01', 15, 17.75]],
    senala: [['m_gestic_presentation_left_01', 8.25, 11], ['m_gestic_presentation_right_01', 1.75, 9.75], ['m_gestic_presentation_left_01', 13.75, 20.5], ['m_gestic_presentation_right_01', 5.75, 12.5], ['m_gestic_presentation_left_01', 17, 19.25], ['m_gestic_presentation_right_01', 9, 13.5], ['m_gestic_presentation_right_01', 15.75, 23.25], ['m_gestic_presentation_right_01', 20, 24]],
    piensa: [],
    festeja: [['m_cheer_01', 1.75, 3.75], ['m_claphands_01', 1.75, 3.75], ['m_cheer_01', 18.75, 21.25]],
    quieto: [['m_gestic_talk_neutral_01', 0, 8], ['m_gestic_talk_relaxed_01', 0, 6], ['m_gestic_talk_neutral_01', 4, 12], ['m_gestic_talk_relaxed_01', 8.25, 16.25], ['m_gestic_talk_neutral_01', 8, 16], ['m_gestic_talk_relaxed_01', 16.5, 22.25], ['m_gestic_talk_neutral_01', 12, 20], ['m_gestic_talk_relaxed_01', 25.25, 32.5], ['m_gestic_talk_neutral_01', 16, 24], ['m_gestic_talk_neutral_01', 20, 28]],
    duda: [['m_gestic_shrug_01', 0.2, 1.9]],
  },
  fv: {
    explica: [['f_gestic_talk_excited_01', 12.5, 19.5], ['f_gestic_talk_relaxed_01', 11.5, 17.5], ['f_gestic_talk_excited_01', 16, 18], ['f_gestic_talk_relaxed_01', 23, 26], ['f_gestic_talk_excited_01', 22.5, 29.25], ['f_gestic_talk_excited_01', 25.75, 28]],
    senala: [['f_gestic_presentation_left_01', 7.75, 15.25], ['f_gestic_presentation_right_01', 6, 11], ['f_gestic_presentation_left_01', 11.5, 15.5], ['f_gestic_presentation_right_01', 8.5, 11]],
    piensa: [],
    festeja: [['f_cheer_01', 1, 3], ['f_claphands_01', 8, 10], ['f_cheer_01', 7, 10]],
    quieto: [['f_gestic_talk_neutral_01', 0, 8], ['f_gestic_talk_relaxed_01', 0, 8], ['f_gestic_talk_neutral_01', 4, 12], ['f_gestic_talk_relaxed_01', 4, 12], ['f_gestic_talk_neutral_01', 8, 16], ['f_gestic_talk_relaxed_01', 8, 13.5], ['f_gestic_talk_neutral_01', 12, 20], ['f_gestic_talk_relaxed_01', 14.5, 22.5], ['f_gestic_talk_neutral_01', 16, 24], ['f_gestic_talk_relaxed_01', 18.5, 24.5]],
    duda: [['f_gestic_shrug_01', 0.2, 1.9]],
  },
}
