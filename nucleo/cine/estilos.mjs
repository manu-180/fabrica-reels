// @ts-check

/**
 * Los estilos de los reels de cine: qué mundo los dibuja (`cine/motor/mundos/`), quién actúa, dónde y con qué colores.
 * `segundos` es lo que tarda un dibujo en un runner de GitHub y `cada`, cuántos cuadros dura: de ahí sale en cuántas máquinas
 * se reparte un reel. `s` es el lado del que entra la primera toma, que tiene que ser el mismo de la luz.
 * `camara.altos` son los metros de cuadro con que abre cada clase de toma; `entra`, cuánto se acerca por segundo; `gira`, los grados
 * por segundo que la rodea, y `abre`, desde qué ángulo.
 * @typedef {'gancho' | 'gesto' | 'angulo' | 'cara' | 'telefono' | 'inserto' | 'cierre'} Clase
 * @typedef {{ altos: Partial<Record<Clase, number>>, entra: number, gira: number, abre: number, picado?: number, aire?: number }} Camara
 * @typedef {{ marca: string, guion: any, tomas: { t: number, fin: number, tono: string, titulo: string | null, mito?: boolean }[], giro: number, una: <T>(l: T[]) => T }} Plan
 * @typedef {{ n: number, nombre: string, mundo: string, camara: Camara, segundos: number, cada: number, rotulos: 'limpio' | 'contorno' | 'papel' | 'pixel',
 *   musica: string, habla: boolean, s: 1 | -1, inclina?: number, telefono: null | { dedos: any[], agarre: any, luz?: number, lejos: number, ladeo: number, fstop?: number },
 *   elenco: { m: any[], f: any[] }, paletas: Record<string, string[]>, letra?: { tams: number[], ancho: number, y0: number, alto: number }, ambiente: (p: Plan) => any, toma?: (k: number, p: Plan) => any, quieta?: boolean }} Estilo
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

/** @type {Record<string, Estilo>} */
export const ESTILOS = {
  realista: {
    n: 3, nombre: 'Realista', mundo: 'realista', camara: PERSONA, segundos: 13, cada: 1, rotulos: 'limpio', musica: 'realista', habla: true, s: -1,
    telefono: { dedos: dedos(0.3), agarre: { alto: 0.04 }, luz: 1.3, lejos: 0.42, ladeo: -6, fstop: 4 },
    elenco: { m: [{ ...BARBA, giro: -14, x: 0.02 }, { ...SACO, giro: -12 }], f: [{ ...DOCENTE, giro: -12 }] },
    paletas: { 'apex-stack': ['crema', 'bosque'], assistify: ['papel'], 'calcular-ar': ['menta'] },
    ambiente: () => ({ fondo: 'bar', luz: 'noche', lado: -1, agranda: 0.8, fuerza: 0.34, clave: 2.1, contra: 1.15 }),
  },
  anime: {
    n: 4, nombre: 'Anime', mundo: 'anime', camara: PERSONA, segundos: 15, cada: 2, rotulos: 'contorno', musica: 'anime', habla: true, s: 1, inclina: 4,
    telefono: { dedos: dedos(0.02, 0.12), agarre: { alto: 0.032 }, lejos: 0.4, ladeo: -7 },
    elenco: { m: [{ ...BUZO, giro: 12 }, { ...CHALECO, giro: 10 }], f: [{ ...VICTORIA, giro: 10 }] },
    paletas: { 'apex-stack': ['crema', 'tinta'], assistify: ['papel', 'teal'], 'calcular-ar': ['papel', 'menta'] },
    ambiente: (p) => ({ fondo: pintado(p), agranda: 0.6, lado: 1, rafagas: p.tomas.filter((s) => s.t === p.giro).map((s) => [s.t, s.fin]) }),
  },
  comic: {
    n: 5, nombre: 'Cómic', mundo: 'comic', camara: PERSONA, segundos: 11, cada: 2, rotulos: 'contorno', musica: 'comic', habla: true, s: 1, inclina: 3,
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
    elenco: { m: [{ ...BUZO, tintes: undefined, giro: 8 }], f: [{ ...VICTORIA, giro: 8 }] },
    paletas: { 'apex-stack': ['crema', 'bosque'], assistify: ['teal'], 'calcular-ar': ['selva', 'menta'] },
    ambiente: () => ({ lado: 1 }),
  },
  pixel: {
    n: 11, nombre: 'Pixel 16 bits', mundo: 'pixel', camara: { ...PERSONA, altos: { gancho: 1.95, gesto: 1.85, angulo: 1.75, cara: 1.55, cierre: 1.9 }, abre: 8 }, letra: { tams: [16, 8], ancho: 162, y0: 42, alto: 320 }, segundos: 2.4, cada: 2, rotulos: 'pixel', musica: 'pixel', habla: true, s: 1,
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
    n: 13, nombre: 'Bloques', mundo: 'bloques', camara: { altos: { gancho: 2.85, gesto: 2.5, angulo: 2.3, cara: 1.95, cierre: 2.5 }, entra: 0.032, gira: 2.6, abre: 18, picado: 4, aire: 0.37 }, segundos: 14, cada: 1, rotulos: 'limpio', musica: 'bloques', habla: true, s: 1,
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
    n: 16, nombre: 'Consola retro', mundo: 'retro', camara: { ...PERSONA, altos: { gancho: 2.3, gesto: 2.1, angulo: 1.9, cara: 1.65, cierre: 2.1 }, abre: 11 }, letra: { tams: [24, 16, 8], ancho: 244, y0: 58, alto: 480 }, segundos: 6, cada: 2, rotulos: 'pixel', musica: 'retro', habla: false, s: 1,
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

/**
 * Movimientos capturados que se pueden usar: [clip, desde, hasta] en segundos. Están medidos: afuera de estos tramos las manos
 * pasan por arriba de la cabeza y tapan el título, o quedan colgando fuera del cuadro.
 * @type {Record<'m' | 'f', Record<string, [string, number, number][]>>}
 */
export const GESTOS = {
  m: {
    explica: [['m_gestic_talk_excited_01', 1.5, 8], ['m_gestic_talk_excited_01', 15, 23], ['m_gestic_talk_excited_01', 10.5, 15], ['m_gestic_talk_relaxed_01', 20.5, 26.5], ['m_gestic_talk_relaxed_01', 5, 9]],
    senala: [['m_gestic_presentation_left_01', 11, 16], ['m_gestic_presentation_right_01', 4, 9], ['m_gestic_presentation_right_01', 16, 20.5], ['m_gestic_presentation_left_01', 1.5, 5.5]],
    piensa: [['m_gestic_thoughtful_01', 1, 6], ['m_gestic_thoughtful_01', 5, 11.5]],
    quieto: [['m_gestic_talk_neutral_01', 0, 6], ['m_gestic_talk_neutral_01', 5, 12]],
    festeja: [['m_cheer_01', 1, 9.5], ['m_claphands_01', 0, 4.5], ['m_cheer_01', 11.5, 16.5]],
    duda: [['m_gestic_shrug_01', 0.2, 2.6]],
  },
  f: {
    explica: [['f_gestic_talk_excited_01', 0, 6], ['f_gestic_talk_excited_01', 6, 12], ['f_gestic_talk_excited_01', 12, 18], ['f_gestic_talk_excited_01', 18, 29], ['f_gestic_talk_relaxed_01', 10, 16.5]],
    senala: [['f_gestic_presentation_right_01', 5.5, 13], ['f_gestic_presentation_left_01', 7, 15.5]],
    piensa: [['f_gestic_thoughtful_01', 1.5, 7.5]],
    quieto: [['f_gestic_talk_neutral_01', 4.5, 11]],
    festeja: [['f_claphands_01', 0.5, 8], ['f_claphands_01', 8, 15]],
    duda: [['f_gestic_shrug_01', 0.2, 2.6]],
  },
}
