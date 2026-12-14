# ADR 0015 — Secuencias didácticas y fuentes separadas

**Estado:** Aceptado para nuevos análisis. Complementa al ADR 0014.

## Contexto
El PDF corregido de COMPONENTES DE UN SO desarrolla la traza con un mapa inicial y pasos LOAD, ADD y STORE; separa las señales de cada carril de E/S y explica por separado capacidad, latencia y persistencia. El Google Doc concentra varios cambios en un párrafo y agrupa imágenes consecutivas. El PDF corregido sirve como modelo editorial, no reemplaza al original: no se trasladan afirmaciones sobre simultaneidad, continuación del mismo proceso, velocidades exponenciales o políticas universales de intercambio que no se desprenden de la evidencia.

## Decisión
- Extraer el estado inicial, los cambios, el resultado y los límites de cada secuencia. Separar qué dispara el paso de qué cambia después.
- Enseñar mediante pasos comprobables: identifica el actor y el valor o estado que mueve; agrupa por fases y ubica cada figura junto al paso que explica. No se usan montones de imágenes sin texto orientador ni tablas con párrafos largos.
- Integrar el aporte de las figuras al desarrollo. Publicar el título literal de Moodle y una línea `Fuente: <archivo enlazado>` inmediatamente debajo, sin sufijo «en Moodle», sin pies añadidos ni referencias de archivo/página en el cuerpo. La evidencia detallada y las guías de figuras se conservan en los artefactos internos compatibles con el empaquetador.
- Revisar de manera independiente el contenido y reproducir la traza; no convertir una observación de un caso en regla general. Si la fuente es una consigna, distingue sus puntos del complemento verificado y no presupongas la versión.

## Alcance
Criterio editorial y de presentación. No migra secciones publicadas ni cambia el contrato de los JSON o el formato de página global.
