# ADR 0005 — Mantener el formato editable en JSON

**Estado:** Aceptado e implementado (registro retrospectivo).

## Contexto
El usuario quiere conservar su presentación por curso y sección, con iconos y enlaces, y modificarla sin editar Python.

## Decisión
Leer `config/aula-formato.json` en cada ejecución. El archivo controla plantillas de encabezados y líneas, iconos, portada y mensajes. El formato inicial usa `Título (URL)` y no incluye comentarios del chat.

## Alternativa descartada
Fijar el formato en el código o pedirle al modelo que lo reproduzca desde ejemplos.

## Consecuencias
Los ajustes válidos se reflejan en la próxima consulta. Las plantillas deben usar los marcadores documentados en el README; un JSON inválido impide generar el reporte.
