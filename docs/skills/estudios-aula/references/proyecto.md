# Operación del proyecto

Auditoría de exposición, publicación del código en GitHub, economía de tokens y gobierno de cambios (ADR y diagramas).

## Auditoría de exposición
Cuando pregunte si hay datos expuestos en la carpeta del sistema, sigue [auditoría de exposición](references/auditoria-exposicion.md) y ejecuta `python -B scripts/auditoria-exposicion.py <raíz>`: primero el contenido, después los permisos reales de Drive y Docs, y por último los almacenes locales de credenciales. Distingue secreto encontrado de permiso que amplía el alcance, y enumera las cuentas con escritura aunque el documento no sea público.

## Publicar el proyecto en GitHub
Sube código, ADRs, diagramas y prompts; `config/drive-cursos.json`, `.env` y cualquier credencial quedan fuera. El `.gitignore` excluye todo `config/*.json`, así que blanquea solo los formatos imprescindibles (`!config/aula-formato.json`, `!config/docs-formato.json`) o el sistema llega incompleto. Antes del primer commit busca credenciales solo en lo rastreado (`git grep` con los patrones de [auditoría de exposición](references/auditoria-exposicion.md)), no en el árbol entero. El repo es público por decisión del usuario: el correo institucional del commit queda visible, así que adviértelo antes de crear el remoto y ofrécele un correo neutro. Tras empujar, verifica con la API que `contents/config/drive-cursos.json` devuelve 404 y que existe la rama `main`. El `.git` dentro de OneDrive puede sincronizarse a medias: pausa la sincronización en commits grandes.

## Cambios del proyecto
El usuario exige que `hermes_IA_sistema_estudios` sea independiente de `hermes_workspace`: no leas, importes, copies ni modifiques archivos del proyecto anterior para implementar o ejecutar el nuevo.

Antes de implementar un cambio importante, crea un ADR numerado en `docs/adr/` del proyecto y enlázalo en su índice. Distingue las propuestas de las decisiones implementadas. Con cada cambio de arquitectura o nueva integración, actualiza las vistas afectadas en `docs/c4/generar.py`, regenera `docs/c4/arquitectura-c4.html` con `python -B docs/c4/generar.py` y comprueba que se abra. Dibuja lo implementado y separa las propuestas. Si cambia un flujo, mantén también `docs/flujos/generar.py`: un diagrama por función, fondo blanco, cuadros por rol y flechas negras etiquetadas según los originales del usuario. Regenera sus SVG con `python -B docs/flujos/generar.py`. No uses estos pasos para consultas normales al aula.

En `docs/c4/generar.py` las flechas son listas de puntos para `<polyline>` (`x,y x,y …`): un comando `Q`/`H`/`V` de path se dibuja mal; en `docs/flujos/generar.py` los trazos sí son `<path d>` y admiten `M/V/H/Q`. Las etiquetas se dibujan antes que los cuadros, así que una etiqueta larga queda tapada: acórtala o muévela al espacio libre. Título de 22 px y subtítulo de 19 px deben caber en el ancho del cuadro (≈13 px y ≈10 px por carácter). Tras regenerar, abre el SVG o el HTML y revisa la vista.

### Economía de tokens
- Un archivo publicado cuesta ~25–30 k tokens y deja 6–8 k en el historial, que se reenvía en cada turno. Publica una entrada por sesión y separa los reportes de aula.
- Nunca vuelques el cuerpo del Doc (≈4,5 MB, ~2.533 párrafos): verifica dentro del script e imprime solo un recibo con ancla, conteos, estilos y ACL. Si un resultado supera 4 KB, escríbelo a archivo y devuelve la ruta.
- Lleva un registro de publicaciones (entrada → ancla, SHA-256 del Markdown, conteos): si coincide, responde «ya vigente» sin releer el Doc.
- Lee PNG solo si la capa de texto falló o si la página tiene figura o tabla citada; máximo 8 por entrada y mosaico 2×2 para fotogramas. Sin tope, un tema de 40 páginas gasta 50–60 k solo en visión.
- Delega A y B con salida de tres líneas; los diffs van al log, nunca al stdout.
- Reportes medidos: solo pendientes de los cuatro cursos ≈1,5 k ida y vuelta; todas las tareas ≈3,7 k; solo materiales ≈4,2 k; vista `todo` ≈7 k. Son baratos frente a un análisis; el riesgo es repetirlos dentro del mismo hilo.
- No recargues este SKILL.md completo para consultar una regla: son ~58 KB y quedan en contexto para cada llamada posterior. Lee con `read_file` el rango que necesitas. Releerlo en cada subtarea concentró el 57 % del gasto de un chat largo; la mayor parte de la solución es no volver a cargarlo.
- Para atribuir el gasto, agrupa `messages` de la sesión por `tool_name` sumando `length(content)+length(tool_calls)+length(reasoning)`; el mayor consumidor suele ser releer skills, no las consultas al aula. Si pide un gráfico circular, no hay matplotlib instalado: dibújalo con PIL y escribe el porcentaje dentro de cada porción, nunca el ángulo.
- Si pregunta por el gasto, no lo estimes de memoria: mide `input_tokens`, `cache_read_tokens`, `api_call_count` y `estimated_cost_usd` de la sesión en `state.db` con la referencia `token-accounting` de la skill `hermes-agent`, y di que la cifra es una estimación local, no la factura.
