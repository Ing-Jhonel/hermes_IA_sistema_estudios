# ADR 0010 — Análisis de materiales en piloto manual

**Estado:** Aceptado para piloto local; sin activación automática.

Cada entrada de Moodle (recurso o actividad, no la unidad docente completa) es una sección de apuntes. Sus adjuntos se revisan juntos. El piloto exige un solo curso y una selección explícita de PDFs; no incorpora otros archivos automáticamente. Los pedidos manuales no modifican NotebookLM.

Tres prompts en texto editable: inventario temático basado en los originales, desarrollo, revisión correctiva independiente. El contexto del curso es complementario y nunca acredita cobertura del original. Un único árbol revisado produce el índice breve local y las explicaciones largas; un control determinista exige evidencias para todos los archivos seleccionados. Este control no demuestra exhaustividad semántica. Archivos ilegibles o límites superados bloquean, no se resumen por conjetura.

Un Google Doc por carpeta configurada, con estilos deterministas y revisión de escritura. No crear carpetas ni publicar sin autorización. La configuración no contiene credenciales. No enganchar al sincronizador horario durante el piloto.
