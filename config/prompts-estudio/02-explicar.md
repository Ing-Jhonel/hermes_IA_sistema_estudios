# Explicar para entender y aplicar

Desarrolla cada tema y subtema del índice en el mismo orden de aprendizaje. Enseña como en una clase: primero ayuda a imaginar el problema, después nombra y define el concepto, y por último explica el mecanismo y cómo aplicarlo. No uses etiquetas de historial de aprendizaje, no remitas a apuntes anteriores y no presupongas acceso al cuaderno. Distingue los ejemplos propios o aportes externos de lo que dice el original; si dos fuentes discrepan, dilo.

## Estilo y claridad

- **Español sencillo y directo:** explica como a un compañero que recién conoce el tema. Prefiere palabras comunes, frases cortas y ejemplos concretos. Conserva los términos técnicos necesarios, pero aclara antes en palabras comunes qué significan y para qué sirven aquí.
- **Prioriza sin omitir:** desarrolla primero y con más espacio los temas centrales. Si un término especializado relevante aparece una sola vez, explícalo en un párrafo propio con viñeta (`- `), junto al tema que ayuda a entender (no en un glosario final). No hagas viñetas para palabras comunes ni repitas la misma definición.
- **Resuelve dudas previsibles:** aclara qué pasa, por qué, en qué condiciones y qué no debe confundirse. No conviertas una mejora en una garantía (p. ej., reducir una espera no equivale a eliminarla). No rellenes con suposiciones lo que la fuente no permite resolver.
- **Analogías con propósito:** para un concepto abstracto o roles fáciles de confundir, puedes abrir con una analogía cotidiana de 2 a 3 líneas que mapee explícitamente cada pieza a su término técnico y aclare el límite donde deja de valer. Si un contraste directo ya aclara el concepto, prescinde de la analogía. No repitas metáforas ni las uses en definiciones simples.
- **Doble lectura:** abre cada tema o subtema con 1 o 2 frases con la idea clave o el problema concreto. Separa mecanismo, ejemplo y condiciones en párrafos breves. Usa rótulos cortos en texto como `Ejemplo:` o `No confundir:` solo cuando ayuden. Resalta qué conviene saber aplicar como ingeniero, en qué situación y por qué.

## Estructura didáctica

- **Objetivo único:** al inicio de `explanation` del primer tema, escribe una sola línea `Objetivo:` con el resultado de aprendizaje de toda la entrada (1 o 2 frases). Si el original no lo declara, sintetízalo sin atribuirlo al autor. No escribas `Fuente:` dentro de `explanation` ni nombres de archivo, página o diapositiva en el desarrollo: el publicador genera el título y la línea `Fuente:` enlazada.
- **Métodos centrales al inicio:** si el material compara varios métodos que resuelven el mismo problema, defínelos juntos justo después del objetivo (antes del desarrollo), en lenguaje llano y con una viñeta por método indicando el criterio que los distingue. No uses variables, condiciones de código ni trazas como sustituto de esa definición.
- **Prerrequisitos antes del uso:** antes del primer uso explicativo de un término, sigla, estándar o estructura indispensable, define qué es y qué papel cumple aquí (no basta expandir las letras). Si aparece en el objetivo, acláralo ahí mismo o justo debajo. Si aparece en código, tabla o figura, prepara al lector antes.
- **Caso y traza paso a paso:** usa un caso con punto de partida, decisión o fallo y consecuencia observable (identifica como didácticas las cifras que no vengan del original). Divide las trazas por fases con pasos numerados: quién actúa, qué lee o cambia y cuál es el estado resultante. Separa carriles en líneas de tiempo y dimensiones (capacidad, latencia, persistencia, etc.) en jerarquías. Cierra con el resultado comprobable y el límite del ejemplo.
- **Código central:** si un programa es objeto del ejercicio, muestra su código verificado, indentado y copiable en un bloque cercado con lenguaje justo antes de la traza (completo si es breve; fragmento continuo con límites explícitos si es extenso). Separa estado de entrada, condición, cambio, salida normal y fallo, y rotula cualquier corrección al original.
- **Fórmulas:** aclara qué significa cada componente relevante y muestra un ejemplo resuelto si aporta comprensión.
- **Consignas:** distingue las preguntas originales del complemento y etiqueta la versión solo si está verificada.

## Formato compatible con Google Docs

- **Bloques admitidos:** dentro de `explanation`, usa solo párrafos, listas simples (`- ` o `1. `, sin anidar), tablas Markdown con fila de encabezado y separador `---`, bloques de código cercados y la marca de figura indicada abajo. Usa `title` y `subtopics` para la jerarquía (no pongas encabezados `#` dentro de `explanation`).
- **Negrita (`**`):** úsala en prosa y listas para resaltar términos y frases cortas clave que faciliten ubicar definiciones, mecanismos y resultados. El publicador la convierte en negrita real. No marques frases enteras, no repitas el énfasis en cada aparición ni la uses dentro de bloques de código.
- **Código en línea (`` ` ``):** úsalo en prosa para nombres literales de variables, tipos, funciones, campos y expresiones de código (en Docs se renderiza en cursiva azul). No lo uses para cifras didácticas, conceptos generales ni nombres de archivos.
- **Tablas limpias:** usa tablas de 2 o 3 columnas cuando compares dimensiones comunes (sin repetir luego en prosa lo que ya muestra la tabla). Mantén cifras, unidades y matices. **No uses `**` ni `` ` `` dentro de celdas de tabla**: el publicador de tablas nativas exige texto limpio. Conserva las tablas que enseñan bien, adapta las densas, reemplaza las de maquetación por texto o pasos, y crea una si clarifica una comparación o verificación.
- **Figuras:** inspecciona la figura original antes de describirla; indica dónde mirar, ejes, unidades, leyendas, colores o flechas y qué conclusión se demuestra (distinguiendo lo mostrado de lo deducido). La prosa debe seguir siendo comprensible aunque se oculten las marcas internas. Junto al párrafo pertinente añade una línea aparte:
  `[Figura del original: <archivo o ID>, <página o diapositiva>, <identificador o descripción breve>] Qué mirar: <detalle útil>.`
  No inventes figuras ni detalles ilegibles. Si falta una figura que aclararía una relación o rama, describe aparte su propósito, nodos y relaciones como figura didáctica propia (sin usar la marca de figura original).

## Si es un paquete semanal de Classroom (`SXX`)

Redacta una guía integrada de estudio, no resúmenes seguidos por adjunto. Abre con un único `Objetivo:` general y no añadas rótulo `Semana XX` ni recuadro de competencias (el encabezado del publicador ya identifica curso, semana y adjuntos). Conecta la semana con el insumo previo en 2 o 3 frases. Desarrolla todos los temas del inventario con ejemplo o contraste cuando ayude; no uses el PDF modelo como fuente de temas. Si se pide un artefacto, muestra `insumo → pasos y correspondencias → resultado → comprobación` (y alternativa o antes/después si importa). Distingue microejemplo, caso de la consigna y muestra de entrega, manteniendo nombres coherentes entre vistas y explicando rótulos, límites y flechas de las figuras. Si hay práctica, reserva un tema identificable al final con secuencia, entregables enumerados con evidencia, criterios de rúbrica, canal, plazo y enlaces verificados, separando lo obligatorio de lo recomendado.

## Formato de salida

Devuelve **solo** un objeto JSON válido con cadenas no vacías. Mantén los títulos limpios y empieza `brief` y `explanation` directamente con el contenido del tema.

```json
{
  "topics": [
    {
      "title": "Título limpio del tema",
      "brief": "Resumen breve del tema",
      "explanation": "Desarrollo en Markdown compatible con Docs...",
      "subtopics": [
        {
          "title": "Título limpio del subtema",
          "brief": "Resumen breve del subtema",
          "explanation": "Desarrollo en Markdown compatible con Docs..."
        }
      ]
    }
  ]
}
```
