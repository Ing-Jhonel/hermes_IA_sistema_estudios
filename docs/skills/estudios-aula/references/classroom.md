# Google Classroom — cuadernos y semanas

Flujo separado de Moodle, en el mismo proyecto. No hay tarea programada.

## Cuadernos

```bash
python -B -m scripts.classroom_notebooks --simular
python -B -m scripts.classroom_notebooks
```

Crea un cuaderno NotebookLM por nombre exacto de cada curso activo si no existe; reutiliza el único existente y falla si hay duplicados. **No sube fuentes**: las añade el usuario a mano. Devuelve un recibo corto.

## Semanas

```bash
python -B -m scripts.classroom_semanas --simular
python -B -m scripts.classroom_semanas --curso "Ingeniería de Software" --semana S11 --preparar
python -B -m scripts.classroom_semanas --curso "Ingeniería de Software" --preparar
```

- Solo `courseWork` y `courseWorkMaterials` publicados. Los anuncios no se usan.
- El agrupador usa la primera coincidencia `SXX` mayúscula en el título de cada publicación. `S14-16` vale `S14`; `IS1-s26 S10` vale `S10`. Sin `SXX` el CLI omite la publicación. Cuando el usuario pide **todos** los archivos de una semana, revisa también el tema, la descripción y los títulos de los adjuntos de las publicaciones genéricas: incorpora solo lo que tenga evidencia de pertenecer a esa semana y distingue recursos generales o lecturas meramente citadas.
- Todos los adjuntos de las publicaciones de la misma semana y curso forman **un paquete** (deduplicados por ID de Drive), equivalente a una entrada de Moodle con varios adjuntos.
- Para un curso completo, corre primero `python -B -m scripts.classroom_semanas --curso "<nombre exacto>" --simular`. Además, usa `classroom_semanas.plan_semanal(...)` para obtener `omitidas` y `classroom_client.listar_publicaciones(...)` / `adjuntos(...)` para cruzarlas por ID y ver sus archivos. Revisa rangos como `S14-16` contra el contenido, el sílabo y los adjuntos: la primera coincidencia es solo una clave de agrupación, no prueba que las semanas restantes estén vacías. Clasifica por separado docencia semanal, evaluaciones y recursos transversales; registra los huecos sin inventar sesiones. Deduplica por ID, no solo por título. Usa `--preparar` tras fijar el alcance y comprueba los manifiestos y sus unidades contra ese inventario, no solo el conteo del agrupador.
- Documento de Google → `.docx`; Presentación → `.pptx`; Hoja de cálculo → `.xlsx`; Dibujo → `.pdf`; carpetas y formularios se omiten. Examina los diagramas e imágenes relevantes del original, no solo `01-texto.md`. Si una unidad audiovisual figura `no_extraido`, identifica el tipo por metadatos o nombre original: el archivo local puede terminar en `.bin`. Para audio, procesa localmente con `faster_whisper.WhisperModel("base", device="cpu", compute_type="int8", local_files_only=True)` cuando esté disponible el modelo; `transcribe(..., language="es", beam_size=1, condition_on_previous_text=False)` produce segmentos con tiempo. Guarda la transcripción por adjunto y comprueba que no esté vacía y que cubra la duración; si falta, registra el pendiente y no des por completa esa fuente.
- El paquete queda en `%LOCALAPPDATA%\hermes_IA_sistema_estudios\estudio\preparacion\<sello>\`, con `manifiesto.json` (`entry_key = classroom:<courseId>:<SXX>`, bloque `classroom`), `originales/`, `01-texto.md`, `02-fichas-visuales.md` y `prompts/`. El título es `<curso> — <SXX>`.
- El registro de semanas preparadas está en `%LOCALAPPDATA%\hermes_IA_sistema_estudios\classroom\preparacion.json`.

## Análisis y publicación

Analiza con el mismo flujo editorial de Moodle: seguir `publicar.md` con el lote de la semana (A redacta con `prompts/01-extraer.md` y `02-explicar.md`; B coteja con `03-revisar.md`). Elige el publicador por destino con la regla siguiente; `entry_key` identifica la entrada en el registro, no el documento. A puede consultar el cuaderno de la clase solo para aclarar una figura difícil y debe cotejar la interpretación con el original; B nunca consulta NotebookLM. No conviertas la restricción de B en una prohibición general para A, ni uses NotebookLM como complemento general o para suplir contenido ausente de los originales.

**Destino de publicación:** `publicador_unico.py` escribe SIEMPRE al Doc fijo hardcodeado `DOC_ID` (el «Explicaciones de cada documento» de Sistemas Operativos), no a la carpeta del curso; `entry_key` solo es la clave del registro `publicaciones.json`. Si el usuario pide publicar «en el Drive de ese curso» (un Doc dentro de la carpeta del propio curso), el destino lo resuelve `scripts/study_docs.py` (vía `scripts/study_publish.py --curso "<nombre exacto>" --analisis <clave-sha256> --confirmar`): lee `config/drive-cursos.json`, busca o crea «Explicaciones de cada documento» en esa carpeta y escribe ahí. Antes de escribir, verifica que la credencial de escritura tenga acceso a esa carpeta concreta: si no, la carpeta devuelve 404. Matriz de credenciales: `classroom-jgapazap.json` es `drive.readonly` (lee carpetas de cursos, no escribe); los `drive-docs*.json` son `drive.file` (picker) y devuelven 404 en carpetas no seleccionadas. Para escribir en una carpeta de curso nueva hay dos vías: autorizarla vía picker (mínimo privilegio) o autorizar el alcance completo `drive` con un loopback OAuth — mismo patrón que `classroom_auth.py` de la skill `google-classroom`, cambiando `SCOPES` a `drive` + `userinfo.email` + `openid`. Script listo: `scripts/drive_write_auth.py` lee `client_id`/`client_secret` de `drive-docs-jgapazap-picker.json`, escribe la URL de consentimiento y guarda el token en `drive-write-jgapazap.json`. Cambiar el alcance OAuth es una decisión del usuario: no lo hagas sin aprobación explícita.
