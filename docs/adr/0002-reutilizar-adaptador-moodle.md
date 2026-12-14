# ADR 0002 — Reutilizar el adaptador existente de Moodle

**Estado:** Sustituido por el [ADR 0008](0008-independencia-del-workspace-anterior.md). Este registro describe la decisión histórica, no la arquitectura vigente.

## Contexto
Moodle UNJBG ya funciona con una integración autenticada. La primera etapa del proyecto necesita leer tareas y materiales desde el chat, no enviar entregas ni descargar archivos.

## Decisión
Reutilizar el adaptador de `../hermes_workspace/mcp_servers/moodle_mcp.py` y sus credenciales existentes. El script nuevo importa el adaptador localmente; no crea otro MCP ni modifica el registro del MCP `unjbg`. Los comandos anteriores siguen disponibles.

## Alternativa descartada
Duplicar la conexión, guardar otra copia de las credenciales o sustituir el MCP que ya funciona.

## Consecuencias
Se evita repetir la autenticación y se conserva la compatibilidad. El proyecto todavía depende de la ruta, las dependencias de Python y algunas funciones internas del adaptador anterior. Si cambia ese adaptador, se deben repetir las pruebas de integración.
