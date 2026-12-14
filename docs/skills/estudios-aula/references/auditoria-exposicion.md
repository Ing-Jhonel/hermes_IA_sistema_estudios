# Auditoría de exposición del proyecto

Responde a «¿hay datos expuestos en esta carpeta?» en tres capas, en este orden: contenido del repositorio, permisos reales en la nube y almacenes locales de credenciales. Distingue siempre **secreto encontrado** de **permiso que amplía el alcance**: lo segundo no aparece en el código.

## 1. Contenido del repositorio

Ejecuta el escáner incluido: `python -B scripts/auditoria-exposicion.py <raíz>`. Busca tokens de acceso de Google (`ya29.`), claves de API (`AIza`), `client_secret` y `refresh_token` con valor, bloques de clave privada, claves de AWS, `Bearer` largos, asignaciones de contraseña, `wstoken` de Moodle, correos, DNI de ocho dígitos, teléfonos peruanos y enlaces de Drive, Docs y Apps Script.

Interpreta antes de alarmar; en este proyecto ya aparecieron y **no** son secretos:

- `16000000` es un límite de píxeles en `Renderer.gs`; `17304750` es una marca de tiempo en los diagramas C4. Ninguno es un DNI.
- `drive.google.com@evil.org` es un caso de ataque en las pruebas, no un correo real.
- `offline-test` y `fixture` son credenciales falsas de pruebas.
- El enlace de `config/drive-cursos.json` es el ID de una carpeta privada: solo sirve a quien ya tiene acceso.

Un `.gitignore` que excluya `config/*.json`, `.env`, `*secret*`, `*token*`, `*.pem`, `*.key` y los lotes evita que el material sensible entre en el historial. Si no existe repositorio Git, dilo: no hay commits antiguos que revisar, pero tampoco historial para revertir.

## 2. Permisos reales en Drive y Docs

El código limpio no basta: un `writer` puede editar **y volver a compartir**. Consulta con la autorización que ya usa el publicador:

```python
GET https://www.googleapis.com/drive/v3/files/<ID>
    ?fields=name,owners(emailAddress),permissions(type,role,emailAddress),capabilities(canEdit,canShare)
```

Revisa la carpeta de `config/drive-cursos.json` y el Doc de apuntes. Informa: dueño, cada cuenta con su rol y si existe un permiso `type: anyone`. «No público» no significa «solo mío»: enumera las cuentas con escritura y advierte que pueden re-compartir. Propón bajar a `reader` cuando el usuario solo quería mostrar el material, y no cambies el permiso sin que lo pida.

## 3. Almacenes locales de credenciales

Fuera del proyecto, pero parte de la respuesta:

- `%LOCALAPPDATA%/hermes_IA_sistema_estudios/auth/*.json`: autorizaciones OAuth de Drive, Docs, Apps Script y administración de proyectos. Están fuera de OneDrive, que es lo correcto; recomienda restringir su ACL al usuario de Windows.
- `%LOCALAPPDATA%/hermes_IA_sistema_estudios/browser-docs-aislado`: perfil de Chrome con `Login Data` y `Network/Cookies`, es decir sesión de Google en disco. Si ya no se usa la vía del navegador, bórralo.
- El token de Moodle vive en `UNJBG_TOKEN` o en el `.env` de Hermes, nunca en el proyecto.
- OneDrive sincroniza la carpeta a la nube de Microsoft: sin secretos no hay fuga, pero conviene decirlo al usuario en vez de omitirlo.

## Cierre

Entrega: qué revisaste y cuántos archivos, el resultado literal (cero credenciales o la lista), las exposiciones que no son código, y las acciones concretas ordenadas por riesgo. Si no encontraste secretos, dilo primero y sin rodeos; no presentes la ausencia de hallazgos como garantía de seguridad total.
