# ADR 0003 — Delegar la consulta y el reporte a Python

**Estado:** Aceptado e implementado (registro retrospectivo).

## Contexto
El chat necesita aceptar pedidos en lenguaje natural sin gastar tokens en combinar, filtrar y formatear datos del aula.

## Decisión
La skill `estudios-aula` traduce el pedido a argumentos y ejecuta `scripts/aula.py` una vez. Python consulta Moodle, aplica filtros y compone el reporte. La vista conjunta obtiene los datos necesarios sin unir dos reportes, y la vista de materiales no consulta estados de entrega.

## Alternativa descartada
Entregar datos brutos al modelo para que reconstruya el listado, o invocar por separado tareas y materiales para producir la vista conjunta.

## Consecuencias
La consulta no necesita Gemini ni procesamiento de datos por IA. El chat sí consume tokens para interpretar el pedido y devolver el texto. Una ejecución del script puede hacer varias peticiones a Moodle; el reporte completo no es instantáneo.
