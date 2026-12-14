# ADR 0012 — Publicación con figuras privadas bajo demanda

**Estado:** Cola local, empaquetador y renderizador implementados y probados offline. Ejecución remota y publicación de Tema03 pendientes.

La cola (`scripts/study_queue.py`) delimita la selección y valida los checkpoints; todavía no lanza los roles ni publica. `scripts/study_package.py` y `scripts/apps_script/` preparan y renderizan el anexo. La prueba local de Tema03 ejercitó 13 figuras y 5 tablas. No se han configurado disparadores.

## Decisión

La PC prepara y analiza únicamente los módulos de Sistemas Operativos seleccionados explícitamente. El redactor A puede consultar el cuaderno exacto del curso como complemento; B coteja el borrador con los originales y no usa NotebookLM. Se conserva el estado por módulo y etapa. No se instala un disparador periódico ni se programa el procesamiento de otros cursos.

El publicador prepara un paquete de bloques revisados y datos de imagen. Apps Script añade los bloques al final del documento y pestaña autorizados, con el formato de `config/docs-formato.json`. No publica las imágenes como URLs, no cambia permisos y no reemplaza el cuerpo existente. El formato y el orden se cotejan por API después de escribir.

## Controles

Clave estable por entrada de Moodle, comprobación de duplicados y registro de operaciones parciales. Verificar documento, pestaña, permisos, prefijo y cobertura antes de escribir. Si el resultado es incierto, releer antes de reintentar. El bloqueo del script solo serializa sus ejecuciones: no protege contra ediciones concurrentes desde el navegador.

La ejecución desde Python mediante la API exige un despliegue como ejecutable, un proyecto estándar de Cloud compartido entre el script y el cliente, y consentimiento para los permisos efectivos. El editor vinculado sirve para la prueba puntual; no prueba ejecución remota ni autoriza ampliar OAuth. No se desplegará una aplicación pública.

## Validación

Probar el empaquetado local, la exclusión de módulos no seleccionados y la reanudación por etapa. No marcar la publicación remota como operativa hasta comprobar el anexo completo y la conservación de los apuntes anteriores en el destino autorizado.
