# Cine: reels con personajes en 3D

Reels en los que actúa una persona, en 14 estilos que no se parecen entre sí: realista, anime, cómic,
manga, policial, óleo, lápiz, papel, pixel, maqueta, bloques, figura de colección, mármol y consola retro.
Los dibuja Blender de noche en las máquinas de GitHub y la fábrica los publica como a cualquier otro.

No hay video generado con IA ni gente filmada: son modelos 3D de uso libre, movimientos capturados y un
director (código) que saca del guion y de la voz las tomas, la cámara, los títulos, los gestos y la boca.
La voz es de ElevenLabs, así que igual sale con `is_ai_generated: true`.

## Cómo corre

| Hora de Buenos Aires | Qué pasa |
|---|---|
| 1:05 | `cine.yml`. `elegir` cuenta cuántos reels faltan para cubrir dos días, elige guion y estilo, graba las voces y arma las piezas. `tramo` las dibuja en hasta 14 máquinas a la vez. `junta` une, sonoriza, revisa y sube. `registrar` las anota en `cuentas/<id>/cine.json` de la rama `estado` |
| 17:05 y 19:05 | `fabrica.yml` produce el día siguiente: los primeros `cine.por_dia` creativos salen de ese stock |
| 8:17 a 23:47 | el tic de siempre los publica en los destinos de la cuenta |

- Si no hay stock, ese lugar sale con los formatos de siempre: el cine nunca deja un hueco.
- Si una máquina falla dos veces se cae ese reel y los demás salen igual.
- Si una noche GitHub no corre, queda stock para el día siguiente. A la tercera avisa `mantenimiento.yml`.
- Una pieza vence a los 14 días (`DIAS_STOCK`): a los 21 el video se borra del Blob.

## Operarlo

En `cine` de `cuentas/<id>/cuenta.json`:

| Campo | Qué es |
|---|---|
| `por_dia` | cuántos de los `creativos_por_dia` son de cine. `0` lo apaga en esa cuenta |
| `estilos` | los que puede usar. Sacar uno de la lista es no verlo más; no repite dos seguidos |
| `voces` | `{ m, f }`, la voz de ElevenLabs de cada elenco |
| `explica` | `true` si la marca explica reglas (calcular.ar): los títulos salen de los datos y no de un dolor |
| `cierre` | `{ titulo, destacar, firma, bajada }` de la última toma. Lo que se dice sigue siendo `cierre.texto_voz` |

A mano, desde Actions → Cine → Run workflow, o:

```
gh workflow run cine.yml -R manu-180/fabrica-reels -f cuenta=apex-stack -f cuantos=1 -f estilo=anime -f prueba=true
```

| Entrada | Qué hace |
|---|---|
| `cuenta` | sólo esa, aunque esté apagada: sirve para juntar stock antes de prenderla |
| `cuantos` | vacío = los que faltan para dos días |
| `estilo`, `guion` | fijan el estilo o la clave del guion |
| `prueba` | no entra al stock: el mp4 queda 7 días como artefacto `video-<id>` |

Para tenerlos en la computadora, `node nucleo/cine/bajar.mjs` los baja a
`Descargas/Creativos APEX/Reels completos/<marca>/`. Anota lo que bajó: uno que se borró no vuelve.

## Los estilos

Horas de máquina de un reel de 26 segundos. `m` y `f` son los personajes que pueden actuarlo.

| N.º | Clave | Estilo | m | f | Muestra el teléfono | Mueve la boca | Horas |
|---|---|---|---|---|---|---|---|
| 03 | `realista` | Realista | barba, saco | docente | sí | sí | 2,3 |
| 04 | `anime` | Anime | buzo, chaleco | victoria | sí | sí | 1,3 |
| 05 | `comic` | Cómic | barba, saco | docente | sí | sí | 1,0 |
| 06 | `manga` | Manga | chaleco, buzo | victoria | no | sí | 1,8 |
| 07 | `noir` | Policial | saco | docente | no | sí | 3,6 |
| 08 | `oleo` | Óleo | barba, saco | docente | no | sí | 1,0 |
| 09 | `lapiz` | Lápiz | saco, barba | docente | sí | sí | 0,7 |
| 10 | `papel` | Papel recortado | buzo | no | sí | sí | 0,8 |
| 11 | `pixel` | Pixel 16 bits | barba, saco | docente | no | sí | 0,2 |
| 12 | `lowpoly` | Maqueta | barba, saco | docente | no | sí | 2,1 |
| 13 | `bloques` | Bloques | barba | docente | no | sí | 2,4 |
| 14 | `figura` | Figura de colección | buzo | victoria | no | sí | 4,5 |
| 15 | `marmol` | Mármol | saco, barba | docente | no | no | 7,3 |
| 16 | `retro` | Consola retro | saco, barba | docente | no | no | 0,5 |

01 Vinilo (`estudio`) y 02 Plastilina (`arcilla`) están en el motor y tienen su muestra, pero cuentan con
viñetas de objetos y no con un personaje: el director no los arma solo, por eso no están en `ESTILOS`.

## De un guion a un reel

| Paso | Archivo | Qué decide |
|---|---|---|
| 1 | `nucleo/cine/compases.mjs` | de un guion de cualquier formato con voz, la lista de ideas: qué se lee, qué muestra el teléfono y con qué ánimo |
| 2 | `nucleo/cine/dirigir.mjs` | las tomas, la cámara, los gestos, las caras, los subtítulos y los efectos. Sale `pieza.json`. La misma semilla da siempre la misma película |
| 3 | `nucleo/cine/repartir.mjs` | en cuántas máquinas se dibuja: diez minutos de trabajo cada una |
| 4 | `cine/render.py` y `cine/motor/` | los cuadros. Cada estilo es un mundo en `cine/motor/mundos/` |
| 5 | `cine/sonido.py` y `cine/rotulos.py` | voz, música, efectos, subtítulos y tarjeta de cierre, a −14 LUFS |
| 6 | `nucleo/cine/revisar.mjs` | el mismo control de salida que pasan todos los reels |

Lo que el director no negocia: la cámara siempre avanza y siempre gira para el mismo lado; corta en
movimiento y un poco antes de la frase; un título que ya se leyó no vuelve; nada entra en más de 0,8 s.

## Probar en la computadora

```
python -m venv .venv
.venv\Scripts\python -m pip install -r cine/requisitos.txt
node nucleo/cine/preparar.mjs pedidos.json salida
.venv\Scripts\python cine/render.py salida/a1/pieza.json fotos --segundos 1.5,6 --calidad borrador --hoja hoja.jpg
```

`pedidos.json` es una lista de `{ "id": "a1", "cuenta": "apex-stack", "guion": "031", "estilo": "realista" }`.
Con `"mudo": true` calcula los tiempos sin gastar voz; con `"ambiente": { … }` pisa el lugar que eligió el
estilo. `cine/muestras/` tiene una pieza corta de cada estilo para mirar un cambio del motor.

## Sumar

- **Un estilo**: un mundo que herede de `Escenario` (`ambiente()` arma el lugar y la luz, `vestir()` el
  material de la persona), su entrada en `ESTILOS` (`nucleo/cine/estilos.mjs`), su música en
  `cine/musica/<clave>.m4a` y la clave en `cine.estilos` de cada cuenta. `cine.test.mjs` arma todos los
  guiones de todas las cuentas en cada estilo: si algo no entra, falla ahí y no de noche.
- **Un personaje**: `cine/herramientas/compactar.py` pasa un modelo de Rocketbox o un VRM a lo que abre el
  motor; después va al `elenco` del estilo.
- **Un lugar**: `fondo.py` con un HDR de Poly Haven, o `pintar.py` para uno dibujado. Los del realista se
  eligen en `LUGARES` y `DE_VERDAD`; los dibujados, en `PINTADOS`.

## Lo que cuesta

- **Voz**: unos 300 caracteres de ElevenLabs por reel. Seis por día son 54.000 al mes. Cada oración queda
  en caché: volver a dibujar el mismo guion no gasta nada. Sin caracteres no se dibuja y se avisa.
- **Dibujo**: sin cargo en un repo público, unas 13 horas de máquina por noche con seis reels y todos los
  estilos. Los [términos de GitHub](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features#actions)
  piden que Actions se use para producir, probar o publicar el proyecto del repo y sin una carga
  desproporcionada: es el motivo para no subir de volumen por subir. Si un día hay que sacarlo de ahí,
  alcanza con poner los mismos trabajos en un runner propio (`runs-on`). Lo que más baja la carga es
  sacar `marmol`, `figura` y `noir` de la lista.
- **Música**: US$0,96 una sola vez, una pista por estilo.

## Por qué así

- **Blender y no un modelo de video**: el personaje es el mismo en todas las tomas, el texto y los colores de
  marca salen exactos, se corrige un detalle sin volver a pagar, y nadie que no existe hace de cliente.
- **De noche y con stock**: dibujar lleva horas y publicar tiene horario. Separados, una noche mala no se nota.
- **El publicador no sabe de cine**: una pieza del stock entra por `firma.layout: 'cine-<estilo>'` con su video
  ya subido. Puntaje, captions, antispam y destinos son los de todos.
- **Las máquinas que dibujan no ven secretos**: sólo `elegir` y `junta` los reciben, en el paso que los usa, y
  sólo `registrar` puede escribir en el repo.

## Trampas ya pisadas

- Los estilos que dibujan un cuadro sí y uno no (`cada: 2`) cortan sólo en cuadro par: en uno impar se mezcla la
  cámara nueva con la pose vieja. Por eso `paso()` y los tramos que arrancan en par.
- El desenfoque de movimiento va con el obturador en `START`: centrado, el cuadro del corte mezcla dos tomas.
- Un movimiento capturado puede dejar el índice estirado y los otros dedos cerrados, y de espaldas se lee como un
  insulto. `_abrir_manos` en `gente.py` hace que los demás lo acompañen.
- La misma pose de la mano atraviesa el teléfono en un cuerpo y queda en el aire en otro. `acomoda` mide la piel y la
  manga de cada personaje, adelanta el teléfono hasta dejarlas atrás y cierra cada dedo hasta tocarlo. No hay agarre por
  estilo, y un personaje nuevo no necesita ajuste.
- En los estilos dibujados la luz se mide sobre la figura (`luz_de`). La pantalla del teléfono queda afuera de esa cuenta:
  adentro es lo más claro de la toma y la persona se va a negro.
- El AAC levanta picos que el original no tiene: se mide el archivo ya codificado y se baja de a poco.
- Press Start 2P sólo se ve nítida en múltiplos de 8. Si un título no entra en 16, va en Silkscreen, que es más
  angosta; si tampoco, el gancho se guarda para otro estilo.
- `upload-artifact` rechaza una ruta con `..`, y `runner.temp` sólo existe a nivel de paso.
- MusicGen no sirve para esto: sus pesos no permiten uso comercial.

## De dónde sale cada cosa

| Qué | Origen | Licencia |
|---|---|---|
| Personajes realistas y movimientos | [Microsoft Rocketbox](https://github.com/microsoft/Microsoft-Rocketbox) | MIT (`cine/personajes/LICENCIA-Rocketbox.md`) |
| Personajes de anime | [modelos de muestra de VRoid](https://github.com/madjin/vrm-samples): HairSample_Male, Sakurada Fumiriya, Victoria Rubin | CC0 |
| Lugares y luces | [Poly Haven](https://polyhaven.com) | CC0 |
| Letras de consola | Press Start 2P, Silkscreen, Pixelify Sans y VT323, de [Fontsource](https://fontsource.org) | OFL |
| Música | generada para esto con APIMart | propia |
