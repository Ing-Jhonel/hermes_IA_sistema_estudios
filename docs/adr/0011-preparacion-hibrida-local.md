# ADR 0011 — Preparación híbrida local por entrada de estudio

**Estado:** Aceptado e implementado para la preparación manual local (`scripts.study_prepare`). El análisis por A/B sigue siendo una entrega manual, no una integración.

## Contexto

El [ADR 0010](0010-analisis-piloto.md) describe un piloto de análisis de PDFs. La transcripción masiva por el redactor no separa el coste de extracción del de explicación ni deja un inventario verificable de páginas y originales.

## Decisión

Añadir una preparación independiente y manual, por una sola actividad/recurso de Moodle (curso y ID) o por un conjunto local explícito que represente una sola entrada. Moodle se usa únicamente en lectura. Preparar en un directorio de trabajo local nuevo fuera de OneDrive por defecto; no invocar un modelo, sincronizar fuentes, publicar ni programar ejecuciones.

Conservar los originales, su procedencia y los nombres/rutas y orden de los miembros; inventariar y limitar los comprimidos antes de extraer miembros admitidos a destinos inventados. Usar capa de texto de PDF cuando exista; usar OCR local para imágenes originales y páginas sin capa aprovechable. Marcar extracción escasa, fallida o incompatible, sin declarar completitud. Conservar texto técnico como datos sin ejecutarlo. Guardar un manifiesto, Markdown de extracción, plantilla visual separada y una copia de los tres prompts.

El paso manual siguiente es A (índice y desarrollo), quien elabora fichas desde el original, distingue observación de interpretación y puede consultar de forma puntual el cuaderno inequívoco del curso para figuras difíciles, cotejando con el original. B recibe borrador, extracción y originales en un contexto distinto, nunca el cuaderno; revisa visuales informativos y pasajes dudosos en el original. La preparación no automatiza estos roles ni autoriza publicar.

## Alternativas y consecuencias

No convertir las imágenes originales de un comprimido a PDF para después rasterizarlas; no delegar la transcripción al cuaderno. Los artefactos locales permiten auditar procedencia y extracción, no medir comprensión. Las dependencias de lectura y OCR deben estar disponibles localmente; no se instalan automáticamente. La preparación no reemplaza el piloto del ADR 0010 ni el sincronizador.
