# ADR 0021 — Flujo de Google Classroom por semana

**Estado:** Aceptado e implementado.

## Contexto

El sistema ya sigue a Moodle: consulta, sincroniza a NotebookLM y produce apuntes en un Doc privado. Google Classroom publica material en dos tipos de «Trabajo en clase» (`courseWork` y `courseWorkMaterials`, con la clave singular `courseWorkMaterial` en la API) y anuncios aparte. Los títulos de las publicaciones de clase declaran la semana como `SXX` (`Práctica IS1-26 S07`, `Guía rápida IS1-26 S12`). Se necesita el mismo flujo, pero: un cuaderno NotebookLM por clase con fuentes puestas a mano, y el análisis de documentos agrupado por semana, reuniendo los adjuntos de todas las publicaciones de esa semana.

## Decisión

1. **Cliente de solo lectura** `scripts/classroom_client.py` con la autorización local `auth/classroom-jgapazap.json` (la misma de la skill `google-classroom`, con `drive.readonly`). Lee cursos activos y publicaciones `courseWork` + `courseWorkMaterials` en estado publicado; ignora `announcements`.
2. **Semana**: primera coincidencia de `(?<![A-Za-z0-9])S(\d{2})(?!\d)` en el título, sensible a mayúsculas. Así `IS1-s26 S10` solo reconoce `S10` y `S14-16` vale `S14`. Las publicaciones sin `SXX` se omiten y se reportan.
3. **Agrupación**: todos los archivos de las publicaciones de la misma semana y curso forman una sola entrada; se deduplican por ID de Drive conservando el orden. Es el equivalente a una entrada de Moodle con varios adjuntos.
4. **Cuadernos** `scripts/classroom_notebooks.py`: crea un cuaderno NotebookLM con el nombre exacto de cada curso activo si no existe (reutiliza el único existente; falla ante duplicados). **No sube fuentes**: se añaden manualmente.
5. **Paquetes** `scripts/classroom_semanas.py`: usa `study_prepare.prepare` para producir un paquete por semana (originales, manifiesto, `01-texto.md`, prompts). Los adjuntos de Google se exportan: Documento → `.docx`, Presentación → `.pptx`, Hoja de cálculo → `.xlsx`, Dibujo → `.pdf`; carpetas y formularios se omiten. El manifiesto añade `entry_key = classroom:<courseId>:<SXX>` y un bloque `classroom`. El título por defecto es `<curso> — <SXX>`.
6. **Publicador**: `publicador_unico.py` usa `entry_key` como clave del registro si el manifiesto lo trae; si no, `module_id` (compatibilidad con Moodle). Para guías de Classroom con tablas nativas, `scripts/study_classroom_docs.py` reutiliza el parser y las guardas de ACL/`requiredRevisionId` del publicador único, exigiendo tablas en texto limpio (sin `**` ni acentos graves). Acepta cualquier `--doc-id` de la carpeta del curso sin fijar `TITULO_DOC`/`TAB_ID` por defecto; `--titulo-doc` y `--tab-id` permiten fijarlos de forma explícita (y `--tab-id` es obligatorio si el Doc tiene varias pestañas).
7. **Extracción local** de `.docx` y `.pptx` en `study_prepare.py` con la biblioteca estándar (XML de Word y PowerPoint), sin dependencias nuevas. El audio (`.mp3`) se conserva como original y se marca `no_extraido`.
8. **Prompts de estudio**: `01-extraer.md`, `02-explicar.md` y `03-revisar.md` incluyen esquema JSON explícito, eliminan la contradicción sobre `**negrita**`, prohíben `**` y acentos graves dentro de celdas de tabla y unifican la regla de analogías.

## Alternativas

- Un flujo separado que copiara el publicador: duplicaría el punto más frágil (ADR 0020).
- Convertir cada publicación en una entrada: rompería el requisito de analizar la semana en conjunto.
- Subir automáticamente los archivos al cuaderno: el usuario pidió añadirlos él mismo.

## Consecuencias

- El análisis A/B, el cotejo y la publicación son los mismos de Moodle; cambia solo la fuente de los paquetes.
- No hay tarea programada ni llamadas a modelos en la preparación.
- Limitaciones asumidas: solo la primera `SXX` del título; anuncios excluidos; hojas de cálculo sin extractor local quedan como `needs_attention`; los audios no se transcriben.
