# Sistema de estudios — Aula Virtual UNJBG

`estudios-aula` es la skill instalada en Hermes para este chat. Traduce la consulta a una ejecución local de `scripts/aula.py`. No vuelve a pedir credenciales ni usa Gemini. Es solo lectura: no descarga archivos ni envía entregas.

## Ejemplos desde la raíz del proyecto

```bash
python3 -B scripts/aula.py --vista tareas
python3 -B scripts/aula.py --vista tareas --curso 'Redes I' --estado pendientes --fecha esta-semana
python3 -B scripts/aula.py --vista materiales --extension pdf
python3 -B scripts/aula.py --vista todo --curso 'Redes I'
```

Por defecto se consulta `2026-II`; `--periodo ''` elige todos. Las semanas van de lunes a domingo y las fechas son de Moodle en hora peruana, no inferidas del título. Un estado no disponible no se considera «pendiente». El filtro de extensión usa los nombres de archivo que Moodle devuelve como metadatos, no el título del recurso; no abre enlaces externos ni explora archivos comprimidos.

## Cambiar el formato

Edita `config/aula-formato.json` (UTF-8). Las vistas de materiales, tareas y general comparten la misma configuración. `curso` admite `{nombre}` o `{nombre_corto}`; `seccion` usa `{nombre}`; `portada` usa `{periodo}` (déjala vacía para ocultarla); y `linea` admite `{icono}`, `{titulo}` y `{url}`. `linea` y `linea_archivo` usan `[{titulo}]({url})` para enlazar el nombre sin mostrar la URL en Telegram. Las entradas sin enlace conservan su plantilla de texto. El script lee este archivo en cada consulta.

## Sincronización a NotebookLM

`python -B scripts/notebook_sync.py` sincroniza todos los cursos visibles. Añade `--simular` para verificar el inventario y las fuentes sin cargar archivos, o `--curso 'Redes I'` para limitar el alcance. Usa el Python del entorno de Hermes con las dependencias Google y `openpyxl` instaladas. No se consultan las entregas de estudiantes ni se abren URLs externas.

La tarea `Hermes Estudios - Moodle a NotebookLM` usa ese mismo script cada hora si la sesión de Windows está abierta y hay red. No llama a ningún modelo. Estado y último informe: `%LOCALAPPDATA%\hermes_IA_sistema_estudios\notebooklm`. Los ZIP y RAR se procesan en temporales: las imágenes se reúnen en un PDF por comprimido, los documentos compatibles se suben al cuaderno del curso y el código, SQL y Excel legibles se convierten a Markdown. No se ejecutan miembros ni se extraen comprimidos anidados. Los ejecutables, artefactos generados y configuraciones que podrían contener credenciales se omiten y se reportan. Para RAR se usa `rarfile` y UnRAR; para las imágenes, Pillow; para `.xls`, `xlrd`. Las fuentes registradas se verifican antes de omitir una carga.

## Google Classroom

`scripts/classroom_notebooks.py` crea un cuaderno NotebookLM por cada curso activo de Classroom con su nombre exacto; no sube fuentes (se añaden a mano). `--simular` informa sin crear.

```bash
python -B -m scripts.classroom_semanas --simular
python -B -m scripts.classroom_semanas --curso "Ingeniería de Software" --preparar
python -B -m scripts.classroom_semanas --curso "Ingeniería de Software" --semana S11 --preparar
```

Agrupa las publicaciones `courseWork` y `courseWorkMaterials` por la primera semana `SXX` del título (sensible a mayúsculas), reúne todos los adjuntos de la semana en un solo paquete (deduplicados por ID de Drive) y los deja listos para el mismo análisis A/B y `publicador_unico`. Los documentos de Google se exportan a `.docx`/`.pptx`/`.xlsx`/`.pdf`; los anuncios y las publicaciones sin `SXX` se omiten. El manifiesto añade `entry_key` (`classroom:<courseId>:<SXX>`) y el título es `<curso> — <SXX>`. Detalle: [ADR 0021](docs/adr/0021-flujo-classroom-por-semana.md).

## Preparación híbrida local de una entrada

```bash
python -B -m scripts.study_prepare --curso 'Redes I' --titulo 'Tema 01' --local 'Tema01.zip' --preparar
python -B -m scripts.study_prepare --curso 'Redes I' --modulo 123 --preparar
```

Repite `--local` para adjuntos de **la misma entrada**, o selecciona un solo módulo visible de Moodle por su ID (no el ID de un adjunto). `--salida` debe ser un directorio nuevo; por defecto queda en `%LOCALAPPDATA%/hermes_IA_sistema_estudios/estudio/preparacion/`. El paquete contiene `originales/`, `manifiesto.json`, `01-texto.md`, `02-fichas-visuales.md` y una copia de los tres prompts en `prompts/`. El manifiesto conserva nombre, enlace Moodle sin token cuando corresponde, SHA-256 de cada original copiado, posición de archivo y ruta por miembro, y estado/método por unidad o página. La salida no se sobrescribe. Un proceso interrumpido sin manifiesto no es un paquete listo.

Se extraen texto y código como datos, PNG y otras imágenes fijas con WinRT OCR, y capa de texto PDF con PyMuPDF (`fitz`); las páginas sin texto aprovechable se renderizan localmente para OCR. ZIP y RAR se inspeccionan antes de extraer miembros; RAR necesita `rarfile` y un descompresor compatible. No se instala nada automáticamente. Los formatos y dependencias no disponibles se registran como incidencias. Un código de salida `0` indica que se generó el paquete, **no** que todas las unidades sean legibles: revisa `needs_attention`, las incidencias y el material visual en los originales.

**Entrega manual:** A usa los originales, la extracción y los prompts 01–02 para preparar índice, fichas y borrador. Solo A puede consultar de forma puntual el cuaderno inequívoco del mismo curso para una figura difícil y cotejarla con el original. B recibe el borrador, los originales, la extracción, el manifiesto y el prompt 03 en otro contexto, sin cuaderno; las fichas de A sirven solo para localizar. B coteja en el original los visuales informativos y las unidades dudosas o ausentes, y el original prevalece. El CLI no ejecuta A o B, no publica y no programa ejecuciones. Consulta el [flujo híbrido](docs/flujos/05-preparacion-hibrida-local.svg).

## Publicar y podar

```bash
# Publicador único (ADR 0020): plan sin red, aplicación con verificación y registro
python -B -m scripts.publicador_unico --lote <carpeta> --plan
python -B -m scripts.publicador_unico --lote <carpeta> --apply
python -B -m scripts.publicador_unico --lote <carpeta> --vigente

# Poda de lotes ya publicados: primero informa, luego borra
python -B -m scripts.podar_lotes
python -B -m scripts.podar_lotes --apply
```

`--vigente` coteja el SHA-256 del Markdown revisado contra `publicaciones.json` y no abre Google Docs. La guarda de 4 KB de `scripts/local_state.py` vuelca a `logs/` cualquier salida mayor y devuelve un recibo.

## Decisiones de arquitectura

El traspaso técnico completo, pensado para que otra IA entienda el sistema, está en [docs/TRASPASO.md](docs/TRASPASO.md).

Abre [los diagramas C4](docs/c4/arquitectura-c4.html) en el navegador para ver el sistema actual. La fuente editable es `docs/c4/generar.py`; después de modificarla, ejecuta `python -B docs/c4/generar.py` desde la raíz. Actualiza las vistas afectadas junto con cada cambio de arquitectura.

También están los diagramas por función, con el estilo del diseño original: [consulta del aula](docs/flujos/01-consulta-aula.svg), [detección de archivos](docs/flujos/02-detectar-archivos.svg) y [preparación y subida](docs/flujos/03-preparar-y-subir.svg). Se editan en `docs/flujos/generar.py` y se regeneran con `python -B docs/flujos/generar.py`.

Consulta el [índice de ADR](docs/adr/README.md). Cada cambio importante debe tener su ADR antes de implementarse.

## Dependencias y pruebas

`aula.py` y `notebook_sync.py` usan clientes propios en `scripts/moodle_client.py` y `scripts/notebook_client.py`; no requieren archivos ni procesos del workspace anterior. Instala `requests`, `google-auth` y `openpyxl` en el intérprete que uses, o utiliza el entorno existente que ya los contiene. Moodle usa `UNJBG_TOKEN` del entorno o de la configuración local de Hermes. Para NotebookLM, `STUDIES_NOTEBOOK_OAUTH` permite señalar un archivo OAuth fuera del proyecto; si se omite, se usa el acceso ya configurado en Hermes. No guardes secretos en OneDrive ni en este proyecto.

`python -B -m unittest discover -s tests -v`
