# Publicador de Sistemas Operativos (ADR 0012)

Estado: empaquetador, renderizador y cliente Python ejercitados **offline**. No se ejecutaron contra Google Docs en estas pruebas. No se cambiaron permisos, alcances OAuth ni disparadores; el publicador REST previo permanece independiente.

## Cliente Python (ADR 0013)

El cliente solo llama a los tres puntos de entrada de `Remote.gs`, en el despliegue **API ejecutable** versionado (`devMode: false`). La [referencia de `scripts.run`](https://developers.google.com/apps-script/api/reference/rest/v1/scripts/run) especifica `POST /v1/scripts/{deploymentId}:run`: use el ID del despliegue, no el ID del proyecto de script ni una URL de web app. La [guía oficial](https://developers.google.com/apps-script/api/how-tos/execute) exige el mismo proyecto estándar de Cloud para el script y el cliente OAuth. El tope local de 16 MiB se aplica al paquete sin envoltura, no al cuerpo HTTP. La referencia y la [tabla de cuotas](https://developers.google.com/apps-script/guides/services/quotas) no confirman si `scripts.run` acepta el paquete de Tema03 (8 867 346 bytes más la envoltura JSON); no se probó ese envío.

Solo para una ejecución posteriormente autorizada, configure estas variables con valores previamente verificados:

- `STUDIES_APPS_SCRIPT_DEPLOYMENT_ID`: ID exacto del ejecutable restringido.
- `STUDIES_APPS_SCRIPT_EXPECTED_SUB`: identificador OIDC (`sub`) de la cuenta permitida, conocido mediante una fuente independiente. No tome el `sub` del mismo token para aprobarlo sin cotejo.
- `STUDIES_APPS_SCRIPT_CREDENTIALS_FILE`: ruta a un JSON dedicado y privado, fuera de OneDrive y Git, distinto de `STUDIES_DOCS_CREDENTIALS_FILE`. Lee `token` (token de acceso vigente), `scopes` (lista de alcances ya concedidos, con `openid` y `https://www.googleapis.com/auth/documents`) y `expiry` (ISO 8601 con zona). El cliente no concede alcances, no inicia consentimiento, no refresca tokens ni escribe credenciales. Si falta autorización efectiva, se detiene.

`python -B -m scripts.study_remote` (o `inspect`) comprueba el `sub` con Google y lee solo la huella del destino. Para preparar una aprobación, use un JSON `{ "sha256": "<SHA-256 del paquete exacto>", "entryIds": [370843], "before": <objeto de inspección aprobado> }`. Los módulos deben aparecer en el mismo orden que en el paquete. La simulación comprueba integridad, versión, curso, destino y selección; la validación completa de bloques sigue en el renderizador. No lee credenciales ni llama a Google:

```bash
python -B -m scripts.study_remote publish --package "$paquete" --approval "$aprobacion"
```

Solo `publish --apply --journal "$registro"` (junto con `--package` y `--approval`) habilita un intento real. Use un registro nuevo en un directorio privado que ya exista. Compruebe carpeta, permisos y ausencia de ediciones concurrentes antes de aplicar. El cliente coteja la huella de nuevo, crea exclusivamente el registro de intento (solo aprobación, sin contenido), envía el paquete exacto y pide una relectura independiente. El registro de intento se conserva incluso si la ejecución devuelve `verified`. Si devuelve código 3, o el proceso se interrumpe después de crear el registro, no repita el anexo ni use otro registro para el mismo intento. Conserve el registro y revise la operación antes de decidir. La relectura `verifyStudyRemote` puede modificar el recibo remoto; `inspect` no la ejecuta.

## Fixture local

Desde la raíz del proyecto (Bash en Windows):

```bash
pilot="$LOCALAPPDATA/hermes_IA_sistema_estudios/estudio/pilotos/sistemas-operativos/hasta-tema03"
python -B -m scripts.study_package --entrada "370843=$pilot/tema03" --salida "$pilot/tema03-payload-offline.json"
STUDY_TEMA03_FIXTURE="$pilot/tema03-payload-offline.json" python -B -m unittest discover -s tests -q
STUDY_TEMA03_FIXTURE="$pilot/tema03-payload-offline.json" node --test tests/test_study_renderer.cjs
```

El primer comando no sobrescribe una salida existente. Use otro archivo para regenerar y comparar SHA-256. No copie el paquete, sus bytes de imagen ni los originales a OneDrive, Git, logs o espacios públicos. Base64 no cifra el contenido. Para lotes, indique `--entrada ID=DIRECTORIO` por entrada en orden. `--aceptar-limites ID` solo tras verificar personalmente que los puntos sin resolver son límites de la fuente, no omisiones; se incluyen como avisos visibles. El empaquetador verifica los hashes declarados y la cobertura de miembros, pero no repite el cotejo pedagógico.

El fixture privado incluye solo el módulo `370843` (Tema03): 4 temas, 15 subtemas, 29 párrafos explicativos, 5 tablas y 13 figuras PNG originales en contexto. Sus 8 867 346 bytes tienen SHA-256 `4fdee42fefb521a5ffeff70c2f101dc42d1d4ef2e9617cff8c6ef2e6ceebd5b3`. La prueba usa dobles de DocumentApp y verifica que los bytes embebidos llegan al renderizador; no verifica su transformación por Google ni la presentación en el documento real.

## Carpetas de Moodle (ADR 0017)

Para una carpeta, `entry_url` debe ser `https://aula.unjbg.edu.pe/mod/folder/view.php?id=<ID>`; sustituya los campos legados `attachment` y `members` por `attachments`, en orden Moodle. Cada adjunto declara `name`, `url`, `bytes`, `sha256`, `units` (lista no vacía de ubicaciones únicas, por ejemplo `página 1` o `msx88/README.TXT`) y opcionalmente `figures` (`name`, `location` dentro de `units`, `bytes`, `sha256`). Guarde los originales en `original/<name>` y las figuras PNG con nombres inequívocos en `original/miembros/<figures[].name>`. Los enlaces planos canónicos tienen forma `/pluginfile.php/<contexto>/mod_folder/content/<versión>/<nombre codificado>` y comparten contexto y versión. El curso, módulo y título deben seguir siendo exactos.

La cobertura en la copia de publicación de `revisado.json` debe enumerar cada par `{file, location}` exactamente una vez y asignarle `topics` revisados. Los miembros solo inventariados pueden figurar como ubicaciones sin extraer sus binarios. Al adaptar una preparación híbrida, coteje los IDs y miembros con su manifiesto y contraste las páginas con el PDF; no altere la revisión conservada ni use el manifiesto híbrido directamente. Integre en la prosa revisada cualquier aporte necesario del pie: el renderizador local conserva la imagen y su descripción alternativa pero no imprime el pie. La carpeta ocupa una sola sección con una línea `Fuente:`; cada nombre se enlaza por separado. Los recursos legados no cambian.

Este contrato solo se ha verificado offline; no implica que el despliegue existente acepte carpetas.

## Contrato del renderizador (para futura ejecución autorizada)

Use `Renderer.gs` con **solo uno** de los adaptadores. `Bound.gs` usa `@OnlyCurrentDoc` y la pestaña activa de la interfaz vinculada; no sirve para `scripts.run`. `Remote.gs` abre únicamente el ID fijo y resuelve `t.0` por ID, no por pestaña activa. La ejecución remota requeriría una autorización independiente para `documents`, identidad y permisos efectivos comprobados, despliegue API ejecutable restringido y un proyecto estándar de Cloud compartido con el cliente. No se asume que un token existente lo cubra. No implemente un web app público ni use ambos proyectos contra el documento a la vez.

- `inspectStudyBound` / `inspectStudyRemote`: devuelve `{documentId, tabId, children, sha256}`. Solo lee; no devuelve contenido.
- `appendStudyBound` / `appendStudyRemote`: recibe el JSON UTF-8 como **texto exacto** (incluido su salto final) y `{sha256, entryIds, before}` aprobados explícitamente. `before` es el resultado de la inspección; el SHA-256 superior es el del paquete. El adaptador vinculado es un punto de entrada para una futura UI o invocación desde código del editor, no una UI ni una función sin parámetros.
- `verifyStudyBound` / `verifyStudyRemote`: vuelve a abrir el mismo destino en otra invocación con los mismos argumentos. Contrasta la huella del prefijo y la del anexo, sus enlaces y los marcadores por entrada. `saved_pending_readback` no significa publicación verificada. Si el anexo difiere o queda pendiente, no repita ni borre el registro automáticamente; revise el documento, la pestaña y el estado antes de decidir. El bloqueo serializa solo un proyecto; no cubre ediciones humanas ni hace transaccional el anexo. Antes de una eventual prueba real, compruebe carpeta y permisos por separado y coordine que nadie edite el destino durante la operación.

Se añade al cuerpo, sin aplicar un nuevo estilo global. DocumentApp inserta separadores horizontales nativos; aquí se respeta su presencia y espaciado, no se controla su color o grosor. No se reconfiguran orientación, márgenes, columnas ni línea entre columnas: se conserva el diseño existente y se usa la configuración de columnas para dimensionar figuras. El formato exacto en Docs y una posible normalización al guardar (estilos, tablas o blobs) quedan por verificar en una ejecución autorizada; una diferencia de huella bloquea el reintento. El formato de explicación admite párrafos, listas simples, tablas de barras y el marcador de figura revisado; no es un conversor Markdown general.
