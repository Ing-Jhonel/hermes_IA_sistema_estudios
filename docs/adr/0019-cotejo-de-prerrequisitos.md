# ADR 0019 — Cotejar prerrequisitos antes de publicar

**Estado:** Adoptado como control editorial. No cambia el contrato JSON ni el publicador.

El documento debe poder estudiarse sin buscar por separado las siglas, estándares o conceptos de los que depende. Explicar funciones que pertenecen a un estándar no equivale a definir ese estándar: en PRÁCTICA 03 se explicaban funciones de hilos sin explicar POSIX.

- Extracción: identifica términos indispensables aunque el original los dé por sabidos; marca su primera aparición, también en objetivo, títulos, tablas, figuras o código. Inclúyelos en el tema que los necesita, sin inventar temas ni campos del JSON.
- Redacción: define cada prerrequisito antes de su primer uso explicativo. Si aparece en el objetivo, explícalo ahí brevemente o inmediatamente debajo, antes de desarrollar el primer tema. Para siglas y estándares, no basta expandir las letras: indica qué son y por qué importan aquí. Si es un complemento, no lo atribuyas al original.
- Revisión: recorre el documento como un lector nuevo y contrasta cada primera aparición con su definición. Corrige ausencias o explicaciones circulares en B; si algo indispensable no puede aclararse, regístralo en `unresolved` y no publiques como completo. Comprueba en la versión publicada que las definiciones sigan visibles y a tiempo.

Un glosario final no sustituye la explicación en el punto de uso. No definas vocabulario corriente ni conviertas esta comprobación en un catálogo de símbolos. Las ediciones retroactivas requieren un pedido aparte.
