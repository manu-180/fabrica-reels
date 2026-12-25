// @ts-check
import { ESTILOS } from './estilos.mjs'

const FPS = 24
// Diez minutos de dibujo por máquina: menos paga de más el arranque de Blender, más hace esperar a la más lenta.
const META_S = 600

/**
 * En cuántas máquinas se dibuja un reel y qué cuadros le tocan a cada una. Los tramos arrancan en cuadro par: los estilos que
 * dibujan de a dos repetirían o perderían uno en la costura.
 * @param {{ duracion: number, estilo: string, tope?: number }} p @returns {string[]}
 */
export function repartir({ duracion, estilo, tope = 14 }) {
  const e = /** @type {import('./estilos.mjs').Estilo} */ (ESTILOS[estilo])
  const n = Math.ceil(duracion * FPS - 1e-6)
  const maquinas = Math.max(1, Math.min(tope, Math.ceil(((n / e.cada) * e.segundos) / META_S)))
  const por = Math.ceil(n / maquinas / 2) * 2
  return Array.from({ length: Math.ceil(n / por) }, (_, k) => `${k * por}-${Math.min(n, (k + 1) * por) - 1}`)
}
