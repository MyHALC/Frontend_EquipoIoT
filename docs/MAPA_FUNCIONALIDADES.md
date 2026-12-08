# Mapa de funcionalidades integrado

## Conectado al backend

- Login de usuarios y administradores mediante reto o HMAC.
- Cambio de contraseña provisional y contraseña de perfil.
- Consulta de perfil y edición del alias de administrador o usuario.
- Listado, alta y cambio de estado de cuentas con permisos del backend.
- Listado, alta y cambio de estado de dispositivos; el administrador solo opera sus
  propios dispositivos.
- Subida, consulta y eliminación de foto de perfil.
- La aplicación puede autenticarse como identidad registrada antes de iniciar Flask
  (`python app_aplicacion.py`).

Las operaciones de negocio usan el canal cifrado de `POST /api/comunicacion/`. Las fotos
se envían como binario a `/api/perfil/foto`; la acción cifrada incluye el hash y el backend
lo compara antes de guardar. Flask no escribe directamente en las bases de datos.

## Campos de dispositivos

El adaptador convierte el identificador de la interfaz a `nombre` y la zona a `tipo_disp`.
El backend no guarda una descripción independiente; la descripción mostrada en la tabla se
genera a partir del `id_pub`.

## Datos públicos usados por la interfaz

- Usuario: `id_pub`, `activo`, `nombre`, `apellido`, `usuario`, `correo`,
  `fecha_registro`, `contra_cambiada`.
- Administrador: los campos de usuario y `es_master`.
- Dispositivo: `id_pub`, `activo`, `nombre`, `tipo_disp`.
- Aplicación: `id_pub`, `activo`, `nombre`, `tipo_app`, `origen_cors`.

El backend sigue siendo responsable de validar roles y permisos; los valores de rol de la
cookie Flask solo controlan la navegación de la interfaz.
