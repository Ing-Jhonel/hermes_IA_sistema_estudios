# ADR 0013 — Cliente local para el ejecutable restringido

**Estado:** Implementado y probado offline; ejecución real pendiente. Complementa el [ADR 0012](0012-publicacion-apps-script.md).

La inspección usa el despliegue API ejecutable versionado, confirma la identidad del token y devuelve solo la huella del destino fijo. El cliente no inicia consentimiento, no solicita alcances ni reutiliza las credenciales `drive.file` del publicador REST. Requiere una credencial OAuth separada, ya autorizada, y no persiste tokens ni paquetes.

La publicación valida localmente los bytes, los módulos ordenados y la huella previa aprobados. Solo un `--apply` explícito permite intentar un anexo; se coteja primero una inspección nueva y se registra el intento en un directorio privado antes de enviar el anexo. Una respuesta de guardado no basta: se exige relectura independiente mediante el verificador. Verificar puede actualizar el registro de Apps Script, por lo que nunca se llama desde la inspección ni la simulación. Una respuesta inesperada, un error o un timeout tras iniciar el intento se tratan como inciertos; no se reenvían automáticamente.

Las pruebas se ejecutan con transporte simulado. No habilitan despliegues, permisos, disparadores ni publicación real.
