# Reglas del proyecto

`hermes_IA_sistema_estudios` y `hermes_workspace` son proyectos independientes. No leas, importes, copies ni modifiques archivos del workspace anterior para implementar o ejecutar el sistema nuevo.

Antes de implementar un cambio importante en arquitectura, integraciones, almacenamiento, privacidad, costes, rendimiento o comportamiento del usuario, registra un ADR en `docs/adr/` y enlázalo en su índice. Si aún no hay decisión, márcalo como `Propuesto`; no describas una propuesta como implementada. Si una decisión sustituye a otra, crea un ADR nuevo y enlaza ambos. Las correcciones menores no necesitan ADR propio.

En el mismo cambio que altere la arquitectura o añada una integración, actualiza las vistas afectadas en `docs/c4/generar.py`, regenera `docs/c4/arquitectura-c4.html` con `python -B docs/c4/generar.py` y comprueba que se abra. Mantén las propuestas fuera de las vistas del sistema implementado. Si cambia un flujo, actualiza también su diagrama por función en `docs/flujos/generar.py` y regenera la vista SVG; conserva el estilo de los diagramas originales del usuario.
