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

## Verificación de formato

Al releer, se comprueba en este orden: texto exacto del párrafo, nivel de encabezado, viñeta o numeración esperada, negritas, cursiva azul de las menciones, color y tamaño efectivos, espaciado posterior, y que el resto del documento y sus permisos no hayan cambiado.
