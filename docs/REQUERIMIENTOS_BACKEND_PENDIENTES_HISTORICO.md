# Documento histórico — requerimientos pendientes del backend

> Documento del frontend independiente anterior. Se conserva como referencia; no describe el estado integrado actual. Consulta `CONTRATO_BACKEND.md` y `MAPA_FUNCIONALIDADES.md` para el contrato vigente.

# Solicitud de operaciones pendientes para Backend General

## Objetivo

Mantener la apariencia y los formularios actuales del Frontend, sin implementar lógica de
negocio en Flask. Se solicita ampliar el backend general únicamente cuando el equipo lo
apruebe, conservando el mecanismo de sesión, el protocolo cifrado, la validación de permisos,
la auditoría y las convenciones de rutas existentes.

**No se solicita cambiar** las rutas existentes, el reto/HMAC, AES-GCM, la derivación de
llaves, los contadores anti-reenvío, la estructura de identidad ni las bases de datos.

## Contrato común requerido

Cada operación nueva debe viajar por el canal cifrado existente (`POST /api/comunicacion/`)
como una `accion` nueva, con sus datos dentro del paquete cifrado. El backend debe:

1. Validar sesión, vigencia, identidad y contador mediante `SesionesController`.
2. Validar rol y autorización en el controlador correspondiente.
3. Validar entrada mediante un esquema Pydantic específico (`extra='forbid'`).
4. Ejecutar la operación en el controlador/repositorio del backend general.
5. Auditar la operación.
6. Responder mediante el cifrado de respuesta ya existente.
7. Documentar el nombre exacto de la acción, esquema de entrada, salida y errores.

No crear endpoints Flask que escriban en bases de datos ni aceptar que el navegador envíe
una bandera de rol como autorización.

## Operaciones solicitadas

### 1. Cambiar estado de usuario

- Acción propuesta: `estado_usuario`.
- Roles: administrador y master, respetando la política de alcance que defina el backend.
- Entrada propuesta:
  ```json
  {"id_pub": 123, "activo": false}
  ```
- Salida propuesta:
  ```json
  {"id_pub": 123, "activo": false}
  ```
- Reglas: validar que el usuario exista; impedir cambios no autorizados; invalidar sesiones/
  confianza del usuario cuando se desactive; no permitir que el usuario se desactive a sí mismo
  si esa regla forma parte de la política del sistema.
- Entrega solicitada: nombre final de la acción, esquema y permisos.

### 2. Cambiar estado de dispositivo

- Acción propuesta: `estado_dispositivo`.
- Roles: administrador autorizado y master, limitando al administrador a sus dispositivos.
- Entrada propuesta:
  ```json
  {"id_pub": 456, "activo": false}
  ```
- Salida propuesta:
  ```json
  {"id_pub": 456, "activo": false}
  ```
- Reglas: verificar relación dispositivo-administrador; registrar auditoría; invalidar la identidad
  del dispositivo si la política de seguridad lo requiere.

### 3. Perfil de usuario (actualización)

- Acción propuesta: `actualizar_perfil_usuario`.
- Rol: usuario autenticado.
- Entrada propuesta:
  ```json
  {
    "nombre": "Nombre",
    "apellido": "Apellido",
    "usuario": "alias",
    "correo": "persona@ejemplo.mx"
  }
  ```
- Salida: perfil público actualizado.
- Reglas: validar unicidad de alias/correo, actualizar aliases vinculados sin perder identidad,
  y mantener la política de confianza y auditoría.

### 4. Fotografía de perfil

- Acción propuesta: `actualizar_foto_perfil` y `eliminar_foto_perfil` (o una única acción
  documentada si el backend prefiere).
- Rol: usuario/administrador autenticado, limitado al perfil propio.
- Entrada: contenido codificado dentro del canal cifrado, tipo MIME y nombre lógico; establecer
  límite de tamaño, formatos permitidos y validación real del archivo.
- Salida: referencia segura de la foto o confirmación de eliminación.
- Reglas: no aceptar rutas arbitrarias ni nombres de archivo proporcionados como ruta; auditar.

### 5. Aclaración de datos y registro de dispositivos

El formulario visual actual solicita identificador, zona y descripción, mientras que el esquema
del backend general `RegistroDispositivo` solicita `id_pub_administrador`, `nombre` y `tipo_disp`.
Solicitamos definir formalmente la correspondencia o ampliar el esquema para contemplar zona y
descripción. No mapear campos por semejanza de nombre sin acuerdo del equipo.

### 6. Listados y estado

Para las operaciones existentes `usuarios`, `administradores` y `dispositivos`, documentar
los campos exactos devueltos (incluyendo ID público, nombre, alias, correo, activo y fecha)
para que el mini backend adapte las tablas sin inventar campos como `zona`, `descripcion` o
`estado` cuando el servidor no los devuelve.

## Criterios de aceptación para cada acción

- Prueba positiva con rol autorizado.
- Prueba negativa con rol no autorizado (403 cifrado o error definido por el protocolo).
- Prueba con ID inexistente.
- Prueba con datos inválidos.
- Prueba de sesión vencida.
- Verificación de auditoría.
- Confirmación de que la respuesta se descifra correctamente con el cliente oficial.
- Actualización de documentación OpenAPI/protocolo y ejemplos de solicitud/respuesta.

## Qué debe entregar Backend al mini backend

Por cada operación implementada:
1. Nombre exacto de `accion`.
2. Rol(es) autorizados y alcance.
3. Esquema JSON de `datos`.
4. JSON de `resultado`.
5. Errores y códigos esperados.
6. Prueba de integración con el cliente `ClienteBackend.comunicar(token, accion, datos)`.
