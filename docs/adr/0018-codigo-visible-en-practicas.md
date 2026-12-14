# ADR 0018 — Código visible junto a la explicación

**Estado:** Aceptado como criterio editorial y procedimiento de publicación.

## Comparación
En PRACTICA 02, los apuntes publicados cubrían PID, `fork` y `waitpid`, distinguían salidas hipotéticas y acotaban la garantía de orden al éxito de las llamadas. Sin embargo, explicaban por separado las ramas de tres programas que el lector no podía ver. El Markdown aprobado reúne cada programa completo y su traza en el mismo subtema, separa preguntas y respuestas, y distingue la cabecera agregada de lo que trae el PDF. Esa estructura es más útil para seguir y copiar el código. El ejemplo editorial no reemplaza al original como evidencia: no se generaliza la shell como padre universal, no se confunde ISO C con POSIX y no se garantiza un orden cuando fallan las esperas.

## Decisión
Inventariar el código que sea objeto del ejercicio; reproducir cada programa breve completo como texto copiable antes de su traza, con indentación y nombre. Para código largo, incluir un fragmento continuo suficiente y delimitarlo. Marcar diferencias respecto del original, no corregirlo en silencio, y separar simulación teórica de ejecución real. El revisor coteja también los bloques de código, no solo su descripción.

Para reemplazar un Markdown aprobado en Docs, convertir encabezados, listas y tablas a estructuras nativas; proyectar los bloques cercados como párrafos de código con sangría intacta y sin cercas visibles mediante Docs REST cuando no hay imágenes nuevas. Conserva el contrato JSON de análisis y no presupone compatibilidad del empaquetador de Apps Script con bloques cercados. Si hay figuras privadas, verifica de antemano una vía que preserve ambas estructuras. El título de Moodle, su ancla y la fuente enlazada permanecen.

## Alternativas y verificación
Resumir el programa en prosa o capturarlo como imagen no satisface el objetivo de seguirlo y copiarlo. No es necesario cambiar el despliegue general para un reemplazo por REST. Verificar los bloques línea por línea, tablas nativas, encabezados, diseño, permisos y contenido fuera de la sección. No implica reescribir otros apuntes.
