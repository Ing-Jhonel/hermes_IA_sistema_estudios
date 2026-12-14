# ADR 0006 — Evaluar una caché local con actualización manual

**Estado:** Propuesto; no aprobado ni implementado.

## Contexto
Una medición de la consulta completa devolvió 53 tareas en 28,77 segundos, sin contar el envío al chat. Las consultas repetidas podrían leer datos guardados para evitar esa espera.

## Propuesta
Guardar la última consulta válida localmente, fuera de OneDrive, y mostrar la hora de su última actualización. Permitir «actualiza desde Moodle» para verificar una entrega reciente o un plazo. Empezar sin temporizador; la primera consulta sin datos guardados tendría que ir a Moodle. Antes de implementar, definir cómo dar soporte a filtros y qué hacer con resultados parciales sin sustituir un resultado completo por uno incompleto.

## Alternativas
- Mantener únicamente la consulta en vivo: más fresca, pero con la espera de Moodle.
- Programar una actualización periódica: datos más recientes sin acción manual, a cambio de peticiones aunque no se use el chat. No asumir un límite seguro de la API de la UNJBG.

## Consecuencias previstas
La lectura local sería más rápida, pero podría mostrar datos desactualizados. La actualización manual no añade tráfico automático, y generar o guardar los datos en Python no requiere un modelo de IA. No se cambió el flujo actual.
