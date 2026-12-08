# Contrato del backend integrado

Las operaciones descritas aquí ya están conectadas en esta versión. Los datos de negocio
se envían por el canal cifrado existente; no se agregaron escrituras de base de datos en
Flask.

| Acción | Entrada cifrada (`datos`) | Acceso |
|---|---|---|
| `estado_usuario` | `{"id_pub": int, "activo": bool}` | Administrador |
| `estado_dispositivo` | `{"id_pub": int, "activo": bool}` | Administrador dueño o máster |
| `actualizar_perfil_usuario` | `{"usuario": str, "contrasena_actual": str}` | Usuario autenticado |
| `actualizar_perfil` | Alias, nombre, apellido, correo y contraseña actual | Administrador autenticado |
| `eliminar_foto` / `obtener_foto` | Objeto vacío | Usuario o administrador |
| `subir_foto` | Hash SHA-256 y tamaño; el binario se transporta por `/api/perfil/foto` | Usuario o administrador |
| `registrar_aplicacion` | `{"nombre": str, "tipo_app": "admin"|"users", "origen_cors"?: str}` | Administrador máster |

Las entradas se validan con modelos estrictos del backend. Los listados y las respuestas
devuelven los campos enumerados en `MAPA_FUNCIONALIDADES.md`. Los permisos se comprueban
en cada petición, no se confía en el rol enviado por el navegador.

## Identidad de la aplicación web

`python -m herramientas.aplicaciones` registra la aplicación usando la sesión autorizada
del administrador máster. La ruta equivalente cifrada es
`POST /api/aplicaciones/registro/`. El login usa `/api/aplicaciones/reto/` y
`/api/aplicaciones/login/`, con un código HMAC de un solo uso; las sesiones duran
240 minutos por defecto.

La identidad de aplicación autentica el frontend al iniciar y se renueva mientras Flask
está en ejecución. Las sesiones de usuarios y administradores siguen siendo independientes.
