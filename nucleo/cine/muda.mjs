// @ts-check
import { planDeFrases } from '../voz/texto.mjs'

/** Lo que duraría un texto dicho, palabra por palabra y con las pausas de la cuenta: sirve para ver un reel sin pagar la voz. @param {{ hook: string, cuerpo: string | null, pausas: import('../voz/texto.mjs').Pausas }} p */
export function vozMuda(p) {
  let t = 0.05
  /** @type {{ texto: string, inicio_s: number, fin_s: number }[]} */
  const palabras = []
  for (const f of planDeFrases(p)) {
    for (const w of f.texto.split(' ')) {
      // Una cifra se dice con varias palabras.
      const d = Math.max(0.14, (w.replace(/\d/g, 'cuatro').length + 1) / 16.5)
      palabras.push({ texto: w, inicio_s: t, fin_s: t + d - 0.03 })
      t += d
    }
    t += f.pausa
  }
  return { duracion_s: t, palabras }
}
