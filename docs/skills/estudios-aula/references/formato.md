# Formato del Google Doc de apuntes

Fuente única: `config/docs-formato.json`. Si el diseño debe cambiar, se edita ese JSON, no el código ni el documento a mano.

## Página y texto

- Horizontal, dos columnas, separación 24 pt, márgenes 42 pt.
- Fuente Arial en todo el documento.
- Interlineado 1,15 y **6 pt después de cada párrafo**, sin líneas vacías.
- Títulos de análisis: 20 pt, negro, negrita, `HEADING_1` (entran al índice lateral).
- Temas: 15 pt, `#FF0000`, negrita, `HEADING_2` (entran al índice).
- Subtemas: 12 pt, `#0000FF`, negrita, sin entrar al índice.
- Cuerpo: 10 pt, negro.
- Línea `Fuente:`: 12 pt, negro, subrayada, cada nombre enlazado a su adjunto.

## Componentes de cada entrada

1. Divisoria horizontal antes del título (no antes del primero del documento).
2. Título literal de Moodle (no el nombre del adjunto, sin prefijos ni numeración).
3. Una sola línea `Fuente:` con todos los adjuntos separados por coma.
4. Divisoria bajo la fuente.
5. `Objetivo:` en negrita, una sola vez, antes del primer tema.
6. Desarrollo con temas, subtemas, listas y tablas.

## Listas

- Viñetas nativas para grupos sin orden (servicios, características, comparaciones).
- Numeración nativa para procedimientos y trazas.
- Cada elemento lleva `spaceBelow` de 6 pt y `spacingMode: NEVER_COLLAPSE`; el modo de colapso puede ocultar la separación aunque el valor sea correcto.
- No se recortan listas para acomodar al publicador ni se usan viñetas en código, encabezados ni párrafos vacíos.

## Código

- Solo código fuente real, nunca pseudocódigo con apariencia de programa.
- Programa completo, copiable e indentado **antes** de su traza; si es extenso, un fragmento continuo delimitado.
- Apariencia: Roboto Mono 9 pt, fondo `#F1F3F4`, texto `#202124`; comentarios `#5F6368`, cadenas `#137333`, directivas `#9334A8`, palabras clave `#174EA6`, números `#B06000`, llamadas `#185ABC`.
- 6 pt de espacio antes de la primera línea y después de la última; ninguna línea interna se separa.
- No se reescribe el código para resaltarlo ni se aplica cursiva azul dentro del bloque.

## Menciones de código en la prosa

- Variables, funciones, tipos, campos y expresiones literales van entre acentos graves en el Markdown de trabajo.
- En el documento se ven en **cursiva** y con el mismo azul del subtema (`codigo_en_linea`), conservando la negrita si la tenían.
- No se aplican a cifras de ejemplo, conceptos generales, nombres de archivo, encabezados ni enlaces.

## Palabras clave

- Negritas reales en términos y frases breves de la prosa y de las listas.
- Nunca párrafos completos, todas las repeticiones ni texto dentro de bloques de código.
- `**…**` es transporte: no debe verse en el documento.

## Tablas y divisorias

- Tablas nativas, Arial 9 pt, interlineado sencillo, relleno 5 pt.
- Cabecera en negrita con fondo `#DBE8F7`; fila alterna `#F2F7FC`; divisorias `#A6A6A6` de 0,75 pt.
- Divisorias de análisis en gris `#A6A6A6`, 0,75 pt, con 6 pt de separación del título.

## Guía semanal de Classroom: patrón del PDF modelo del usuario

- Conserva la apertura aprobada en Google Docs: título del curso con `— SXX` (por ejemplo, `Diseño de Sistemas (2026) — S01`), una sola línea `Fuente:` con cada adjunto enlazado, divisoria debajo y un único `Objetivo:` antes del primer tema. No agregues el recuadro naranja, un rótulo separado `Semana XX` ni un bloque de competencias delante del objetivo. Si las competencias declaradas aportan al estudio, intégralas en el objetivo o en el desarrollo sin duplicarlo.
- En dos columnas, usa temas rojos, subtemas azules y rótulos negros en negrita para pasos o niveles inferiores; párrafos breves, viñetas con frase clave y numeración para secuencias. Mantén los estilos base del destino según `config/docs-formato.json`; el PDF no autoriza cambiar la página global ni las entradas anteriores.
- Agrupa por lo que el estudiante necesita entender y hacer, no por adjunto. Para una semana de transición, distingue qué se exige de cómo se diseña, explica la base conceptual y los contrastes del temario, y luego convierte criterios en una secuencia aplicable. Una comparación con dimensiones comunes va en tabla nativa: por ejemplo, análisis frente a diseño, alto frente a bajo nivel, o prioridades y acción. Evita duplicarla en prosa; limita el ancho de las celdas para que se lean en una columna.
- Incluye un ejemplo integrado cuando ayude: requisito medible → impacto o riesgo → decisión candidata → comprobación. Distingue hechos, hipótesis, ejemplos añadidos y fuentes no disponibles. No conviertas una decisión plausible en garantía ni una regla local en estándar universal. Conserva cronograma, criterios y rúbrica verificados en estructuras fáciles de consultar. No copies del PDF cifras ni afirmaciones como si fueran evidencia de la asignatura.
- Separa el laboratorio con divisoria y título. Enumera artefactos, desglosa la evidencia de cada uno, destaca canal y plazo exacto (con su punto de partida) y reúne enlaces verificados con nombres descriptivos en un bloque de entrega. Distingue materiales de consulta de destinos de entrega; ante una fuente discrepante, muestra la diferencia en vez de fusionarla. No repitas las URL crudas del modelo.
- Antes de publicar, prueba que las tablas y los enlaces requeridos se renderizan como elementos de Docs y no como texto plano. Si la vía solo soporta prosa, no conviertas tablas esenciales en listas por conveniencia: corrige o usa una vía reutilizable verificada; si no la hay, deja el análisis local y declara el bloqueo. Después, relee el Doc y revisa un PDF exportado o vista equivalente: orden entre columnas, contraste, tablas con cabeceras legibles, rótulos unidos a su primera explicación y enlaces clicables. No copies del PDF encabezados huérfanos ni marcas Markdown visibles.

## Desarrollo aplicado: enseñar con artefactos y dar continuidad

**Modelo para todo el análisis, no solo para el cierre:** sigue el enfoque didáctico del PDF modelo de Jhonel desde la primera explicación hasta la entrega. Ordena los temas según lo que el estudiante necesita entender y hacer a continuación. Explica lo nuevo en lenguaje directo y alterna la prosa con ejemplos resueltos, contrastes, tablas, diagramas anotados y errores frecuentes, según lo que ayude en ese punto; no relegues la aplicación al final ni acumules bloques de definiciones. Conserva la cobertura del material original, el encabezado aprobado y la separación entre teoría, consigna y muestra. Usa el PDF como modelo de enseñanza y organización, no como fuente del temario ni plantilla rígida de secciones.

1. Abre el desarrollo con un puente breve: **qué insumo ya existe → para qué sirve esta semana → qué artefacto se producirá**. No reexpliques la semana anterior; menciona solo aquello que se reutiliza y no inventes que el estudiante ya lo hizo. No cambies el encabezado aprobado.
2. En cada tema central, combina **idea técnica → distinción o error frecuente → decisión práctica**. Pon definición y alcance antes del primer uso. Para cada concepto nuevo, explica qué significa, cómo funciona o se reconoce, y por qué importa en esa semana; usa un ejemplo o contraste cuando aclara el mecanismo. Agrupa conceptos afines sin despachar ninguno con una línea de glosario. Usa sintaxis anotada, una leyenda o un cuadro «qué sí / qué no» cuando enseñen cómo leer o dibujar el artefacto. Explica el significado de cajas, fronteras, flechas, roles o niveles al lado de la figura, con nombres y dirección coherentes. Un resumen de bolsillo es opcional y debe servir para decidir, no repetir la prosa.
3. Cuando la semana pida diseñar o transformar algo, incluye un **caso trabajado**: insumo legible, correspondencia explícita de sus elementos, pasos y resultado visible. Para arquitectura, reutiliza un caso coherente si permite seguir la misma identidad entre vistas. Si cambias de dominio, rotula el cambio: caso de la consigna, ejemplo didáctico o trabajo de referencia. No cambies nombres, identificadores ni responsabilidades dentro de un mismo caso sin explicar por qué. Cuando el tema sea C4, abre con el mapa de L1–L4: explica qué pregunta responde cada nivel y muéstralo con un diagrama propio del mismo sistema; después resalta y desarrolla los niveles que exige la semana. Aunque un concepto transversal no sea un entregable, dale un subtema visible si las fuentes lo mencionan y ayuda a entender una decisión; distingue, por ejemplo, deuda técnica, costo aceptado y contexto de decisión no documentado. Si la práctica pide varios artefactos, cierra con una misma muestra de entrega legible que permita seguir los identificadores del insumo hasta las vistas, decisiones y comprobaciones; una serie de ejemplos aislados o diagramas sin su registro de decisiones no la reemplaza. Usa el caso de las fuentes cuando esté disponible y sea apropiado; si no, construye uno representativo y rotúlalo.
4. Distingue **microejemplo en la teoría** y **muestra de artefacto al cerrar la práctica**. El primero aísla una idea; la segunda enseña qué aspecto tiene una entrega y por qué pasa la revisión. Si aporta, muestra dos vistas del mismo sistema o el antes/después de una decisión, con la rama de fallo relevante, no una colección decorativa de capturas. Para un ADR muestra contexto concreto, decisión, consecuencias y qué verificar; para una secuencia, distingue escenario normal, alternativa y refactorización. Incluye clases o componentes solo cuando son parte del objetivo y rotula la frontera de cada modelo.
5. Al final del análisis, dedica un bloque a cada práctica. Usa como encabezado el **nombre original del archivo**, tal como aparece en el aula, no un título inventado ni la extensión añadida por una exportación. Debajo, resume en lenguaje directo qué se debe hacer; enumera los entregables si hay varios e indica los formatos, el plazo y el canal solo cuando estén verificados. En el bloque final pasa directamente del título a un párrafo breve de qué hacer, luego a la lista de entregables y al plazo. No interpongas la preparación, el cronograma, la rúbrica ni el ejemplo de entrega, ni los pongas después del plazo: desarrolla o resume esos puntos antes del bloque final. Si la práctica distingue preparación, trabajo en clase y entrega, mantenlos separados. Distingue también **ejemplos / trabajo propio** y **enlaces** de la consigna. Retén de la consigna los mínimos, variantes, formatos, condiciones, cronograma útil y rúbrica; no asciendas una preparación a entrega obligatoria. Rotula los enlaces según su función (origen, plantilla, ejemplo o envío) y no afirmes que un documento enlazado está presente, completo o revisado si solo se vio el vínculo o el rótulo.
6. Distingue material del aula, fuente citada pero no consultada, aclaración, y ejemplo añadido. No conviertas lenguaje del modelo editorial en evidencia: marca divergencias entre la regla local de evaluación y una convención general; calibra cifras ilustrativas, promesas de calidad y afirmaciones absolutas. Conserva las condiciones de la consigna, sin copiar sus erratas en silencio ni presentarlas como reglas universales.

## Selección y creación de recursos didácticos

- Antes de redactar, abre los originales y distingue las tablas de datos o comparación de las celdas usadas solo para portada, recuadros o campos de formulario. Inspecciona las figuras reales además de su pie y relaciona cada recurso candidato con una pregunta de estudio. Si no ayuda a responderla mejor que el texto o duplica otro recurso, no lo insertes; conserva cualquier información sustantiva en el formato más claro.
- **Conserva** un recurso claro, fiel y legible. **Adapta** uno útil pero denso o ancho: reorganiza, acorta, divide o explica junto al punto de uso sin perder criterios, datos, unidades, condiciones ni excepciones. **Sustituye** el formato si estorba: tabla para contrastes con criterios comunes, lista numerada para secuencias, checklist para comprobaciones, diagrama para relaciones o decisiones con ramas. Preserva intactos los archivos del aula; edita solo la guía.
- **Crea** un recurso didáctico real cuando falte y facilite el estudio, no como decoración. Una tabla nueva puede cruzar ejemplos con criterios; un diagrama puede mostrar una transición o un camino de fallo que se pierde en prosa. Distingue lo adaptado o creado de la evidencia original cuando pueda confundirse. No inventes datos, reglas ni pasos oficiales. Usa tablas y listas nativas; genera el archivo local de la figura nueva, revísalo visualmente y usa la vía privada del publicador. Coloca cada figura donde se explique, legible a tamaño final y sin depender solo del color; añade una frase que indique qué mirar o una descripción equivalente. Si una comparación o traza no cabe en una columna, divide por decisión/flujo o usa un bloque de ancho completo solo si el diseño autorizado lo admite; no reduzcas la letra hasta volverla ilegible. Une rótulo, figura y lectura; no dejes un título sin el gráfico que anuncia. Un marcador o enlace sin revisar no cuenta como figura entregada.
- Ejemplos de criterio: conserva las dimensiones útiles de una tabla AS/DS; compacta una matriz MoSCoW de cinco columnas si no cabe y conserva su impacto y criterio arquitectónico; transforma campos de una ficha en pasos accionables sin copiar las líneas en blanco. Mantén todos los niveles de una rúbrica aunque dividas la tabla. Si un diagrama de auditoría añade valor, distingue el retorno para corregir del paso a diseño; no dupliques el mismo flujo en texto, tabla e imagen.
- B comprueba que cada recurso elegido haga una tarea concreta más fácil y preserve el sentido. Verifica en el resultado final cabeceras, celdas, cifras, orden de pasos, etiquetas, flechas y tamaño de lectura. No sustituyas un recurso necesario por texto plano solo porque la vía elegida no lo admite.

## Presupuesto de imágenes

- En los análisis de Jhonel que se publiquen en Google Docs, crea e inserta diagramas técnicos renderizados localmente (PNG a partir de código, SVG, Mermaid o PlantUML) cuando el subtema se entienda mejor como mapa, flujo o conjunto de relaciones. Prioriza tablas nativas para comparar datos; no hagas una imagen decorativa ni una por cada subtema. No uses un generador de imágenes por IA sin autorización expresa. Añade imágenes nuevas solo si muestran algo que se entiende mejor visualmente; no impongas una cuota.
- Si Jhonel solicita imágenes generativas para una entrega concreta, usa ChatGPT Imágenes, nunca Gemini. Dirige la preparación con `gpt-6.2-sol` en `low`; no afirmes que ese es el motor que dibuja. Aplícalas solo a los subtemas que ganen con un esquema, flujo o relación visual. En el generador usa casos sintéticos y consignas visuales mínimas; no envíes adjuntos del aula. Verifica nodos, flechas, texto y legibilidad en el formato final. Verifica por separado la obtención del archivo y su inserción en el documento de destino: adjuntar una imagen en el chat o comprobar que el publicador admite texto y tablas no demuestra que pueda insertar figuras privadas. Conserva el borrador cotejado si la publicación queda pendiente, para reanudar sin volver a analizar.
- Para ahorrar tokens, no reenvíes el documento entero ni los bytes de las figuras al modelo para comprobar un detalle. Valida localmente lo verificable y pide revisión visual solo de las figuras o recortes que lo requieran, sin omitir evidencia relevante. Respeta el máximo indicado por el usuario; si solicita medir el impacto, compara el uso registrado de dos ejecuciones equivalentes, no el tamaño de los archivos ni el total histórico de la sesión.

## Comparar contra un PDF modelo

- Delimita por rótulo y orden de lectura, no por página completa: el último ejemplo de una semana puede compartir página con la siguiente en otra columna. Inspecciona ambas columnas, tablas e imágenes; la extracción de texto puede saltar celdas o dejar un encabezado aparentemente sin su figura. Registra página y columna, confronta originales y distingue qué se conservó, amplió, creó o no aparece en el tramo. Usa ese cotejo para aprender decisiones editoriales, no para adoptar sin revisar las afirmaciones, los enlaces ni el encabezado del PDF.

- El PDF de Jhonel orienta **solo la estructura y el diseño**: jerarquía, orden de lectura, ubicación de ejemplos y uso de recursos visuales. No lo uses como fuente de contenido, temario ni lista de cobertura, ni siquiera al rehacer la misma semana. Decide qué incluir y cuánto desarrollar según el pedido vigente, los materiales originales y la utilidad para estudiar. Si un ejemplo o complemento aporta valor, desarróllalo a partir del material analizado o de una fuente pertinente y verificada, no porque aparezca en el modelo. Coteja contenido contra los originales y el alcance pedido; coteja únicamente presentación contra el modelo.

## Verificación de formato

Al releer, se comprueba en este orden: texto exacto del párrafo, nivel de encabezado, viñeta o numeración esperada, negritas, cursiva azul de las menciones, color y tamaño efectivos, espaciado posterior, y que el resto del documento y sus permisos no hayan cambiado.
