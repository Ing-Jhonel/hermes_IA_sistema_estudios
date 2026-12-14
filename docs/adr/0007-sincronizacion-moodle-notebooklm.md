# ADR 0007 — Sincronizar archivos publicados con NotebookLM

**Estado:** Aceptado e implementado para formatos compatibles. El ADR 0008 elimina la lectura del inventario anterior; el resto de la sincronización sigue vigente.

**Verificación:** 92 fuentes activas en cuatro cuadernos, de 99 archivos publicados. Quedaron fuera 2 ZIP y 5 RAR; dos cursos sin archivos no generaron cuaderno. Una ejecución iniciada mediante la tarea `Hermes Estudios - Moodle a NotebookLM` terminó con código 0 y no creó duplicados.

## Contexto
Cada archivo publicado por el profesorado debe llegar al cuaderno con el nombre exacto de su curso. Deben importarse tanto los archivos existentes como las futuras publicaciones sin gastar tokens del modelo en cada revisión.

## Decisión
Usar las conexiones autenticadas de Moodle y NotebookLM ya configuradas. Inventariar cursos matriculados visibles, archivos de recursos y carpetas y adjuntos públicos de tareas, sin leer entregas de alumnos ni seguir enlaces externos. Usar un cuaderno privado por curso y reutilizar un cuaderno propio con nombre exacto si es inequívoco. No crear cuadernos para cursos sin un archivo preparado para subir. Comprobar las fuentes remotas antes de registrar éxito y aprovechar los IDs verificables del registro anterior. No borrar fuentes automáticamente. Identificar versiones por URL de Moodle, curso y metadatos de revisión, y conservar una referencia remota estable para reanudar sin duplicar.

Los archivos se descargan temporalmente fuera de OneDrive. Los formatos sin representación segura o compatible se registran; conservar la conversión existente de hojas de cálculo a texto y representar código fuente como Markdown sin ejecutarlo. El estado y registro de ejecución son locales. Una tarea de Windows ejecuta Python una vez por hora mientras pueda correr en la sesión del usuario, sin Hermes ni Gemini. Solapamiento bloqueado; no insistir si un servicio limita las peticiones.

## Alternativas
Subir manualmente; usar un watcher de archivos locales como único disparador (no detecta publicaciones nuevas de Moodle); programar un agente de chat (añade llamadas de IA innecesarias).

## Consecuencias
Las publicaciones futuras no aparecen instantáneamente y la sincronización depende de Windows y las sesiones existentes. Si hay títulos ambiguos, fallos o formatos incompatibles, se informan sin sustituir o borrar material existente.
