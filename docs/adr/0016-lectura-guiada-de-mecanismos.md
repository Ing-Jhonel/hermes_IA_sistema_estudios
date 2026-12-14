# ADR 0016 — Lectura guiada de mecanismos y código

**Estado:** Aceptado. Complementa 0014 y 0015; no cambia el contrato JSON ni el diseño de Docs.

## Evidencia
Comparación de las seis páginas de `LEER HOY LUNES 21 SEPTIEMBRE (1).pdf` con su sección leída en vivo. El PDF explica primero los términos que su lector no conoce (xv6, núcleo, RISC-V), después ofrece un mapa de estructuras (tabla de procesos y CPUs, bloqueo, tabla de páginas, trapframe y contexto), descompone cada función en acciones verificables y reúne al final la creación, ejecución, espera y liberación. La versión de Docs cubre los cuatro puntos y distingue lista de ejecución, bloqueos y errores, pero presenta varios términos justo cuando ya los está usando y agrupa demasiadas operaciones en pocos pasos. El PDF mejora la lectura del código; no es autoridad técnica. Su flecha directa SLEEPING → RUNNING contradice su propia explicación; la etiqueta «cola de listos» no demuestra una cola explícita; «copia todo» no sustituye verificar qué páginas copia el auxiliar. No se copian «None», repeticiones ni garantías de exhaustividad.

## Decisión
- Antes del mecanismo, presenta solo los prerrequisitos que el lector necesita para entenderlo: para cada término nuevo, qué es, dónde encaja y con qué no confundirlo. Conecta sus nombres técnicos con la función, sin glosario enciclopédico.
- Al explicar una rutina, muestra estado de entrada, actor, condición, acción sobre datos/estado, resultado y rama de fallo o espera cuando exista. Incluye un fragmento mínimo verificado o pseudocódigo claramente marcado solo si aporta; evita bloques no admitidos. Cierra con un caso integrado y sus salidas alternativas; separa estados de estructuras de planificación.
- B comprueba transiciones, condiciones, retornos, recursos y su propietario: sigue el código en la revisión exacta, privilegia la asignación sobre comentarios o rótulos y no extrapola una implementación concreta al modelo general. La lectura guía la presentación, no sustituye el original de Moodle ni autoriza arrastrar sus afirmaciones a otra entrada.
- Si el usuario pide comparar y después aplicar, cierra y registra primero las lecciones, actualiza y congela los tres prompts y solo entonces abre el material objetivo para redactar. Un reemplazo autorizado modifica solo la sección inequívoca y se verifica sin duplicar la entrada.
