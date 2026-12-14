# ADR 0017 — Carpetas de Moodle en el publicador local

**Estado:** Implementado y verificado offline. No autoriza escrituras remotas.

## Contexto

El contrato del ADR 0012 solo admitía recursos con un adjunto. Una carpeta visible en Moodle es una sola entrada, aunque reúna una guía y otros archivos. No se debe convertir en un recurso ficticio ni perder sus figuras privadas.

## Decisión

Extender el contrato v1 de forma aditiva: `entryUrl` distingue un recurso de una carpeta; el manifiesto local de carpeta declara `attachments` ordenados con unidades por adjunto. Se validan los originales, enlaces de `mod_folder` del mismo contexto, cobertura por par adjunto–unidad y PNG privados. El renderizador conserva el modo legado para recursos; una carpeta agrega una sola sección, una línea `Fuente:` con un enlace por nombre, niveles de encabezado e imágenes en contexto sin pies añadidos. No se cambian el destino, selección, huellas ni protocolo de relectura.

## Consecuencias

Se admiten adjuntos planos de la misma carpeta. El manifiesto de publicación sigue separado del de preparación híbrida. No se modifican el cliente remoto, las autorizaciones, el despliegue ni los documentos existentes. El despliegue anterior no se vuelve compatible por ejecutar las pruebas locales.
