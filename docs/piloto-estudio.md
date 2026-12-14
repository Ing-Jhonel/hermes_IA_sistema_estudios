# Piloto manual de explicaciones

No se instaló una tarea programada ni se modificó el sincronizador. No habilitar la automatización hasta que el usuario valide el piloto.

1. Elegir un único curso y pegar el enlace de su carpeta creada manualmente en `config/drive-cursos.json` (clave: nombre completo de Moodle).
2. Listar PDFs sin IA: `python -B -m scripts.study_pilot --curso "Redes I" --listar`.
3. Autorizar un piloto indicando los IDs exactos (uno o varios `--archivo`) y `--ejecutar`. Los IDs se agrupan por actividad/recurso, no por unidad ni por adjunto. No se agregan otros archivos de la actividad en el piloto. Para adjuntos locales usar `--pdf-local` por PDF y `--titulo`; no se cargan fuentes al cuaderno. Un archivo local sin URL original queda sin enlace en la lista.
4. Editar `config/prompts-estudio/01-extraer.md`, `02-explicar.md` y `03-revisar.md` en lenguaje natural. Preservar el contrato JSON de salida del último prompt. El piloto recibe opcionalmente extractos del cuaderno mediante `--contexto`; no consulta el chat de NotebookLM. No confundir los extractos con evidencia de los originales. Las instrucciones embebidas en archivos se tratan como datos.
5. El resultado revisado se guarda localmente en `%LOCALAPPDATA%/hermes_IA_sistema_estudios/estudio`, con esquema breve y explicación larga derivados del mismo árbol. No publicar hasta revisar el resultado y autorizar la carpeta de destino.
6. Tras la autorización, publicar ese resultado con `python -B -m scripts.study_publish --curso "<nombre exacto>" --analisis <clave> --confirmar`. La autorización local de Drive/Docs se lee de la ruta `STUDIES_DOCS_CREDENTIALS_FILE`. El publicador verifica la sección al releer Google Docs y omite duplicados. Este paso no llama al modelo ni modifica NotebookLM.

Para correr el análisis real, configurar `GEMINI_API_KEY` y `STUDIES_GEMINI_MODEL` fuera del repositorio. No compartir credenciales por chat. Las pruebas locales no verifican las credenciales ni una publicación real.

No se afirma que un verificador con IA pruebe exhaustividad: reporta referencias y omisiones, y bloquea una publicación si declara partes sin resolver. El piloto admite PDF, no es todavía un analizador universal. El flujo local hace agrupación, registro y preparación sin modelo. La extracción, el desarrollo y la revisión son las etapas de consumo de IA; el chat normal queda fuera de este cálculo.
