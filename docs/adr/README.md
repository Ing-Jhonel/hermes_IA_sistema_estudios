# Registros de decisiones de arquitectura (ADR)

- [0001 — Mantener el proyecto separado de Hermes](0001-proyecto-separado-de-hermes.md) — Implementado.
- [0002 — Reutilizar el adaptador existente de Moodle](0002-reutilizar-adaptador-moodle.md) — Sustituido por el ADR 0008.
- [0003 — Delegar la consulta y el reporte a Python](0003-consulta-determinista-desde-chat.md) — Implementado.
- [0004 — Filtrar con datos de Moodle, no con los títulos](0004-filtros-y-estados-de-moodle.md) — Implementado.
- [0005 — Mantener el formato editable en JSON](0005-formato-editable-del-reporte.md) — Implementado.
- [0006 — Evaluar una caché local con actualización manual](0006-evaluar-cache-local.md) — Propuesto; no implementado.
- [0007 — Sincronizar archivos publicados con NotebookLM](0007-sincronizacion-moodle-notebooklm.md) — Implementado para formatos compatibles.
- [0008 — Independencia del workspace anterior](0008-independencia-del-workspace-anterior.md) — Implementado y verificado.

- [0009 — Importar el contenido útil de ZIP y RAR](0009-importar-comprimidos.md) — Implementado y verificado.

- [0010 — Análisis de materiales en piloto manual](0010-analisis-piloto.md) — Piloto sin activación automática.

- [0011 — Preparación híbrida local por entrada de estudio](0011-preparacion-hibrida-local.md) — Preparación manual implementada; sin automatizar A/B.
- [0012 — Publicación con figuras privadas bajo demanda](0012-publicacion-apps-script.md) — Componentes locales verificados; despliegue y publicación pendientes.

- [0013 — Cliente local para el ejecutable restringido](0013-cliente-apps-script.md) — Implementado y probado offline; validación remota pendiente.

- [0014 — Apuntes para lectura y repaso](0014-apuntes-lectura-y-repaso.md) — Criterio editorial para los nuevos análisis.

- [0015 — Secuencias didácticas y fuentes separadas](0015-secuencias-didacticas-y-fuentes.md) — Criterio editorial para nuevos análisis.

- [0016 — Lectura guiada de mecanismos y código](0016-lectura-guiada-de-mecanismos.md) — Criterio editorial.

- [0017 — Carpetas de Moodle en el publicador local](0017-publicacion-carpetas-moodle.md) — Implementado y verificado offline; sin despliegue.

- [0018 — Código visible junto a la explicación](0018-codigo-visible-en-practicas.md) — Criterio editorial y reemplazo con formato.

- [0019 — Cotejar prerrequisitos antes de publicar](0019-cotejo-de-prerrequisitos.md) — Detectar y definir conceptos indispensables en el punto de uso.

- [0020 — Consumo de tokens: publicador único, registro y guardas](0020-consumo-de-tokens-publicador-unico.md) — Implementado: publicador consolidado, registro por hash, guarda de 4 KB y skill partida.

- [0021 — Flujo de Google Classroom por semana](0021-flujo-classroom-por-semana.md) — Implementado: cuadernos por curso y paquetes por semana SXX.

## Cómo registrar un cambio

Crea un archivo numerado `NNNN-titulo.md` antes de implementar un cambio importante y enlázalo aquí. No inventes fechas históricas: si se documenta después, indícalo. Usa un registro nuevo para reemplazar una decisión y enlaza ambos documentos. No incluyas credenciales ni datos personales.

## Plantilla

```markdown
# ADR NNNN — Título

**Estado:** Propuesto | Aceptado | Aceptado e implementado | Rechazado | Sustituido por ADR NNNN

## Contexto
Problema, restricciones y evidencia disponible.

## Decisión
Qué se elige y por qué. Si aún no se decide, usa «Propuesta».

## Alternativas
Qué otras opciones se consideraron.

## Consecuencias
Beneficios, costes, riesgos y verificación cuando corresponda.
```
