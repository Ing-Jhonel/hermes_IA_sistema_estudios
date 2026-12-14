# ADR 0001 — Mantener el proyecto separado de Hermes

**Estado:** Aceptado e implementado (registro retrospectivo).

## Contexto
El sistema de estudios debe crecer sin mezclar su código con la instalación de Hermes ni reemplazar el trabajo previo de `hermes_workspace`.

## Decisión
Usar `Documentos/hermes_IA_sistema_estudios` como raíz del proyecto. Mantener en el perfil de Hermes la integración que el chat necesita, como la skill instalada, no el código del sistema. Dejar las credenciales fuera del proyecto sincronizado; la conexión actual sigue usando las que ya estaban configuradas.

## Alternativa descartada
Construir el sistema dentro de `AppData/Local/hermes` o sobre el workspace anterior.

## Consecuencias
Código y configuración de integración se mantienen separados. Si se mueve el proyecto, hay que actualizar la ruta que usa la skill; esta separación por sí sola no elimina dependencias con el workspace anterior.
