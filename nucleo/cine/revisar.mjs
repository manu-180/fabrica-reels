// @ts-check
import { readFileSync } from 'node:fs'
import { medirAudio, revisarAudio, revisarSalida, sondear } from '../render/medios.mjs'

/** El mismo control que pasan todos los reels de la fábrica antes de publicarse: `node nucleo/cine/revisar.mjs <mp4> <pieza.json>`. */
const [, , mp4 = '', pieza = ''] = process.argv
const s = await sondear(mp4, process.env)
const a = await medirAudio(mp4, process.env)
const p = JSON.parse(readFileSync(pieza, 'utf8'))
const males = [...revisarSalida(s, { duracion_s: p.duracion }), ...revisarAudio(a)]
console.log(`${s.duracion.toFixed(2)} s, ${(s.bytes / 1048576).toFixed(1)} MB, ${a.lufs} LUFS, pico ${a.pico} dBTP`)
if (males.length) {
  console.error(males.join('\n'))
  process.exit(1)
}
