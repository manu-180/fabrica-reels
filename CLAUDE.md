# fabrica-reels

Fábrica de reels de Instagram para @apex.stack, @apex.webssites, @calcular.ar y @assistify_app.
Antes de tocar nada: `docs/decisiones/fabrica.md` (el diseño) y `docs/CONTRATO.md` (las firmas).

- Repo público a propósito: Actions no cobra minutos. Nunca un secreto, un lead ni un dato de un
  cliente en el repo; los secretos van en GitHub Secrets.
- El estado y los guiones automáticos viven en la rama huérfana `estado`. Nada de los workflows
  commitea a `main`.
- Nunca video de gente generado con IA: todo es motion graphics con HyperFrames o animación 3D hecha con Blender.
  Antes de tocar `cine/` o `nucleo/cine/`: `docs/CINE.md`.
- Toda cifra de un guion sale de `cuentas/<id>/hechos.json` (o de las ideas con su `archivo:línea`);
  el revisor estricto descarta el resto.
- Tests: `node --test "nucleo/**/*.test.mjs" "formatos/**/*.test.mjs"`.

- **Todo lo que se publica lleva `is_ai_generated: true`** (2026-12-09): voz y fotos hechas con IA; desde el 2026-12-02 Instagram deja de recomendar lo que no viene etiquetado y puede frenar la cuenta entera. Un publicador nuevo también la manda.
