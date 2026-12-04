# Mapa de funcionalidades del Frontend

## Conservado visualmente
- Login y cambio de contraseña provisional.
- Dashboard master, administrador y usuario.
- Gestión de administradores, usuarios y dispositivos.
- Perfil y formularios existentes.
- CSS, plantillas y JavaScript de presentación.

## Debe quedar habilitado cuando la integración esté conectada
- Autenticación de usuario y administrador por reto/HMAC.
- Consulta de perfil con acción cifrada `perfil` o `perfil_administrador`.
- Listado de usuarios con acción cifrada `usuarios`.
- Listado de administradores con acción cifrada `administradores`.
- Registro de administrador con acción cifrada `registrar_administrador`.
- Cambio de estado de administrador con acción cifrada `estado_administrador`.
- Listado y registro de dispositivos solo después de acordar el mapeo de campos.

## Debe permanecer deshabilitado hasta que Backend implemente y publique
- Cambiar estado de usuario (`estado_usuario`).
- Cambiar estado de dispositivo (`estado_dispositivo`).
- Subir/eliminar foto de perfil.
- Actualizar perfil de usuario.

## Nota sobre botones dinámicos

Los botones de estado se generan desde `cuentas.js` y `dispositivos.js`. Para que el atributo
`disabled` sea efectivo y consistente, el equipo de frontend debe asignarles una clase/atributo
semántico al renderizarlos (por ejemplo `data-capacidad="estado_usuario"`). Después se puede
habilitar automáticamente al recibir la capacidad desde configuración del backend.
No se debe depender únicamente de ocultar botones ni de una alerta JavaScript como control
de seguridad: el backend siempre valida permisos.
