# ADR 0009 — Importar el contenido útil de ZIP y RAR

**Estado:** Implementado y verificado. Amplía el ADR 0007.

**Verificación:** 49 pruebas y revisión remota de los siete comprimidos existentes: 32 fuentes activas, cuatro pendientes por capacidad en Base de Datos II. El sincronizador conserva esos pendientes sin borrar fuentes ni crear cuadernos adicionales. `STUDIES_NOTEBOOK_SOURCE_LIMIT` permite ajustar el umbral configurado (50 por defecto).

## Decisión
Procesar archivos comprimidos de Moodle en temporales acotados, sin ejecutar miembros ni escribir rutas tomadas del archivo. Rechazar enlaces, rutas inseguras y archivos cifrados; no abrir contenedores anidados. Subir documentos admitidos al mismo cuaderno del curso; agrupar imágenes de cada comprimido en un PDF con páginas en orden natural; convertir código, SQL y hojas de cálculo legibles a Markdown con contenido y contexto técnico verificable, sin IA, macros ni consultas. Registrar incompatibles y fallos sin inventar contenido. Usar nombres estables derivados de versión y miembro para evitar duplicados y permitir reanudar; confirmar estado remoto antes de registrar fuente. No se borra ninguna fuente.

## Alternativas
Subir el comprimido como bloque (no aprovecha su contenido); usar IA para resumirlo (añade coste y puede distorsionar el material); extraer directamente al disco (riesgo innecesario).

## Consecuencias
Necesita un lector RAR y Pillow; la revisión periódica existente ejecuta el flujo. Archivos binarios no interpretables, cifrados o por encima de los límites no se importan y se detallan en el informe.
