# ADR 0004 — Filtrar con datos de Moodle, no con los títulos

**Estado:** Aceptado e implementado (registro retrospectivo).

## Contexto
El usuario quiere combinar curso, periodo, estado de entrega, vencimiento y tipo de archivo sin interpretar el texto del reporte.

## Decisión
Aplicar los filtros a los datos antes de renderizar. Distinguir entregada, sin entregar y estado desconocido. Usar `duedate` para vencimientos, con semanas de lunes a domingo en hora de Perú. Filtrar extensiones desde los nombres de archivo comunicados por Moodle; no descargar archivos para clasificarlos. Una coincidencia ambigua de curso no se elige automáticamente.

## Alternativa descartada
Inferir plazos y formatos del título o tratar la ausencia de estado como una entrega pendiente.

## Consecuencias
El resultado no inventa fechas ni estados; una tarea sin vencimiento registrado no aparece en un filtro por fecha. Un recurso sin metadatos de archivo puede quedar fuera del filtro por extensión. Los filtros de fecha limitan qué estados de entrega se consultan.
