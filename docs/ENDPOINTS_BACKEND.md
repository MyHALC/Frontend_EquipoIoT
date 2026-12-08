# Cómo consume el frontend los endpoints del backend

## 1. Dos capas de endpoints (y por qué algunos se llaman igual)

En el ecosistema hay **dos servidores**, cada uno con sus propios endpoints:

| Capa | Servidor | Quién lo llama | Ejemplo |
|---|---|---|---|
| **Frontend** (mini backend) | Flask, `127.0.0.1:5000` | El navegador (`fetch` en los `.js`) | `POST http://127.0.0.1:5000/api/administradores/login/` |
| **Backend general** | FastAPI, `127.0.0.1:8000` (`BACKEND_URL`) | Flask, con `cliente_iot` | `POST http://127.0.0.1:8000/api/administradores/login/` |

Algunos endpoints de Flask se llaman **igual** que los del backend a propósito (por ejemplo,
`/api/administradores/login/` y `/api/usuarios/login/`), para que se vea qué endpoint del
backend consume cada uno. Pero **son distintos**: el de Flask recibe usuario y contraseña en
JSON normal, y el del backend recibe un paquete cifrado `{id_cliente, pl_c, iv}` que solo
sabe armar `cliente_iot`. **El navegador nunca habla con el backend directamente.**

## 2. La cadena completa, con archivos y funciones

Ejemplo: login de administrador desde el formulario.

```
NAVEGADOR  static/js/login.js  procesoDeLogin()
   │  fetch POST /api/administradores/login/   {usuario, contrasena}
   ▼
FLASK      login_procesos.py   login_administrador()  ->  proceso_login_persona("administrador", ...)
   │  1. validar_entrada_login_persona()                (esquemas_login.py)
   │  2. identidad_vinculada("administrador", alias)    (almacén local)
   │  3. servicio.cliente.iniciar("administrador", alias, contrasena)
   ▼
CLIENTE    cliente_backend/cliente_iot/cliente.py   ClienteBackend.iniciar()
   │  rutas = ENDPOINTS_LOGIN["administrador"]           (endpoints.py)
   │  peticion(CONFIGURACION)          →  GET  /api/autenticacion/configuracion/
   │  peticion(rutas["reto"],  ...)    →  POST /api/administradores/reto/
   │  Protocolo.login(...)             →  cifra {contrasena, reto} con la llave del administrador
   │  peticion(rutas["login"], ...)    →  POST /api/administradores/login/
   ▼
BACKEND    routes/administradores_routes.py  reto() y login()  ->  AutenticacionController
   │  responde la entrega de sesión cifrada
   ▼
FLASK      4. servicio.comunicar(token, "perfil_administrador")
   ▼
CLIENTE    ClienteBackend.comunicar()
   │  metodo, ruta = ruta_para("perfil_administrador", "administrador")   (endpoints.py)
   │  Protocolo.construir_peticion(...)  →  cifra {accion, datos, contador} con la llave de sesión
   │  peticion(ruta, paquete, metodo)    →  POST /api/administradores/perfil
   ▼
BACKEND    routes/administradores_routes.py  consultar_perfil()
           -> SesionesController.procesar_peticion(..., "perfil_administrador")
   ▼
FLASK      5. guardar_sesion()  y responde SalidaLoginAdministrador al navegador
```

`ClienteBackend.peticion()` es la **única función** que hace la petición HTTP al backend
(`urlopen`). Todas las demás preparan qué endpoint llamar y qué mandar.

## 3. Cómo se ve en la terminal

Cada llamada al backend queda escrita en la terminal de Flask (`python app_aplicacion.py`).
Las líneas de Werkzeug son las peticiones del **navegador → Flask**; las que empiezan con
`→ backend` son las de **Flask → backend**:

```
127.0.0.1 - - "POST /api/login/identificar HTTP/1.1" 200 -
→ backend GET /api/autenticacion/configuracion/ [configuracion] 200
→ backend POST /api/administradores/reto/ [reto] 200
→ backend POST /api/administradores/login/ [login] 200
→ backend POST /api/administradores/perfil [perfil_administrador] 200
127.0.0.1 - - "POST /api/administradores/login/ HTTP/1.1" 200 -
→ backend POST /api/administradores/perfil [perfil_administrador] 200
127.0.0.1 - - "POST /api/master/login/ HTTP/1.1" 200 -
```

## 4. Estructura de los endpoints del backend

`index.py` del backend registra cada router con el prefijo `/api/<grupo>`:

| Tipo de endpoint | Forma | Cuerpo |
|---|---|---|
| Configuración | `GET /api/autenticacion/configuracion/` | ninguno |
| Reto | `POST /api/<grupo>/reto/` | `{id_cliente}` |
| Login | `POST /api/<grupo>/login/` | `{id_cliente, pl_c, iv}` cifrado con la llave de la identidad |
| Operación del grupo | `POST`/`PATCH /api/<grupo>/<operación>` | `{id_sesion, pl_c, iv}` cifrado con la llave de sesión; la acción va fija en la ruta |
| Canal general | `POST /api/comunicacion/` | el mismo paquete; cualquier acción |

Las operaciones de grupo y el canal general reciben **el mismo paquete cifrado**. En una
operación de grupo, el backend además exige que la acción cifrada sea la de esa ruta
(si no, responde `"La acción no corresponde al endpoint."`).

**Regla del frontend:** si el backend tiene un endpoint propio para la acción, se usa ese; si
no lo tiene todavía, se usa `/api/comunicacion/`. La decisión está en un solo lugar:
`ruta_para()` en `cliente_backend/cliente_iot/endpoints.py`.

## 5. Mapa completo: endpoint de Flask → endpoint del backend

| Endpoint de Flask (lo llama el navegador) | Acción | Endpoint del backend que se consume |
|---|---|---|
| `POST /aplicacion/login` | login de aplicación | `GET /api/autenticacion/configuracion/`, `POST /api/aplicaciones/reto/`, `POST /api/aplicaciones/login/` |
| (vigilancia y login de aplicación) | `sesion_actual` | `POST /api/sesiones/actual` |
| `POST /api/usuarios/login/` | login de usuario | `GET /api/autenticacion/configuracion/`, `POST /api/usuarios/reto/`, `POST /api/usuarios/login/` |
| | `perfil` | `POST /api/usuarios/perfil/` (viaja como `perfil_usuario`) |
| `POST /api/administradores/login/` | login de administrador | `GET /api/autenticacion/configuracion/`, `POST /api/administradores/reto/`, `POST /api/administradores/login/` |
| | `perfil_administrador` | `POST /api/administradores/perfil` |
| `POST /api/master/login/` | `perfil_administrador` | `POST /api/administradores/perfil` |
| `POST /api/cambiar-contrasena` | `contrasena_inicial` | administrador: `POST /api/administradores/cambiar-contrasena`; usuario: `POST /api/comunicacion/` |
| `POST /api/salir` | `salir` | administrador: `POST /api/sesiones/cerrar`; usuario: `POST /api/usuarios/perfil/sesion/cerrar/` (`cerrar_sesion_usuario`) |
| `GET /api/cuentas?rol=administrador` | `administradores` | `POST /api/administradores/listar_administradores` |
| `GET /api/cuentas?rol=usuario` | `usuarios` | `POST /api/usuarios/listar_usuarios` |
| `POST /api/cuentas` (administrador) | `registrar_administrador` | `POST /api/administradores/registro/` |
| `POST /api/cuentas` (usuario) | `registrar_usuario` | `POST /api/usuarios/alta/` |
| `PATCH /api/cuentas/administrador-<id>/estado` | `estado_administrador` | `PATCH /api/administradores/master/administradores/<id>/activo` |
| `PATCH /api/cuentas/usuario-<id>/estado` | `estado_usuario` | `PATCH /api/usuarios/{id}/activo` |
| `GET /api/dispositivos` (máster) | `dispositivos` | `POST /api/comunicacion/` |
| `GET /api/dispositivos` (administrador) | `dispositivos_por_admin` | `POST /api/dispositivos/por-administrador` |
| `POST /api/dispositivos` | `registrar_dispositivo` | `POST /api/dispositivos/registro/` |
| `PATCH /api/dispositivos/<id>/estado` | `estado_dispositivo` | `PATCH /api/dispositivos/{id}/activo` |
| `PATCH /api/dispositivos/<id>` | `actualizar_dispositivo` | `PATCH /api/dispositivos/{id}` |
| `GET /api/perfil` | `perfil_administrador` / `perfil` | `POST /api/administradores/perfil` / `POST /api/usuarios/perfil/` (`perfil_usuario`) |
| `PATCH /api/perfil` | `actualizar_perfil` / `actualizar_perfil_usuario` | `PATCH /api/administradores/perfil` / `PATCH /api/usuarios/perfil/` |
| `POST /api/perfil/contrasena` | `cambiar_contrasena` | administrador: `POST /api/administradores/perfil/contrasena`; usuario: `POST /api/usuarios/perfil/contrasena/` (`contrasena_usuario`) |
| `POST /api/perfil/foto` | `subir_foto` | administrador: `POST /api/perfil/foto` (imagen binaria + `X-Peticion`); usuario: `PUT /api/usuarios/perfil/foto/` (`cambiar_foto_usuario`, imagen en Base64) |
| `DELETE /api/perfil/foto` | `eliminar_foto` | administrador: `POST /api/comunicacion/`; usuario: `DELETE /api/usuarios/perfil/foto/` (`borrar_foto_usuario`) |
| `GET /perfil/foto` | `obtener_foto` | `POST /api/comunicacion/` |
| `GET /api/monitoreo` | `consumo_info_disp` | usuario: `POST /api/usuarios/dispositivos/monitoreo/` (`monitorear_dispositivos_usuario`); administrador: `POST /api/comunicacion/` |
| `POST /api/mediciones/<id>/historial` | `historial_lecturas` | `POST /api/registros-iot/historial` |
| `POST /api/mediciones/<id>/resumen` | `resumen_lecturas` | `POST /api/registros-iot/resumen` |
| `POST /api/mediciones/<id>/alertas` | `alertas_lecturas` | `POST /api/registros-iot/alertas` |
| `POST /api/mediciones/<id>/consumo` | `consumo_lecturas` | `POST /api/registros-iot/consumo` |

Las filas con `/api/comunicacion/` son acciones para las que el backend **todavía no tiene
ruta propia** (la lista está en `SOLO_CANAL_GENERAL`).

**Rutas propias del usuario.** El backend publicó `/api/usuarios/perfil/...` y
`/api/usuarios/dispositivos/monitoreo/` con nombres de acción propios (`perfil_usuario`,
`contrasena_usuario`, `cambiar_foto_usuario`, `borrar_foto_usuario`, `sesion_usuario`,
`cerrar_sesion_usuario`, `monitorear_dispositivos_usuario`) que él traduce a sus acciones de
siempre, y que solo acepta de una sesión de tipo usuario. Por eso `ENDPOINTS_USUARIO` guarda,
además de la ruta, el nombre con que viaja la acción, y `destino()` lo aplica solo cuando la
sesión es de un usuario. Estas rutas terminan en `/`: sin ella FastAPI responde con una
redirección.

**Rutas del backend que el frontend no usa, a propósito.** `GET /api/dispositivos/`,
`GET /api/dispositivos/por-id` y `GET /api/dispositivos/por-administrador` reciben el
`id_sesion` en la cookie `iot_sid` y responden **sin cifrar**. Las mismas consultas existen
cifradas (`POST /api/dispositivos/por-id`, `POST /api/dispositivos/por-administrador` y la
acción `dispositivos`), y el frontend usa esas para que nada salga del canal cifrado.

## 6. Cómo consumir un endpoint nuevo

**Caso A. El backend agrega una ruta propia para una acción que ya se usa.**
Ejemplo: así se integraron `POST /api/usuarios/alta/` (acción `registrar_usuario`),
`POST /api/usuarios/listar_usuarios` (`usuarios`) y `PATCH /api/usuarios/{id_pub}/activo`
(`estado_usuario`). Solo se agregó una línea por ruta en `ENDPOINTS_ACCION` de `endpoints.py`:

```python
"registrar_usuario": ("POST", "/api/usuarios/alta/", None),
```

`POST /api/usuarios/registro/` **no** se usa: recibe los datos sin cifrar y sin sesión.

No cambia nada más: `ClienteBackend.comunicar()` empieza a usar la ruta nueva y la terminal
lo muestra.

**Caso B. El backend agrega una operación nueva.**

1. **Lee el contrato en el backend:** la ruta en `routes/<grupo>_routes.py`, la acción que
   pasa a `procesar_peticion(...)`, sus `datos` (schema Pydantic en `schemas/`), qué roles la
   permiten (`controllers/sesiones_controller.py`) y su `resultado`.
2. **Agrégala al catálogo** (`endpoints.py`): `"mi_accion": ("POST", "/api/<grupo>/<operación>", None)`.
3. **Escribe su esquema** de entrada y salida (como en `esquemas_login.py`).
4. **Crea la ruta en Flask** que la consuma, con el mismo patrón que `app.py`:
   ```python
   @app.post("/api/<grupo>/<operacion>")
   @requiere(*ROLES_ADMIN)
   def mi_operacion():
       datos = datos_json()                    # validar con su esquema
       return jsonify(llamar("mi_accion", datos))
   ```
5. **Llámala desde el JS**: `await enviarSolicitud("/api/<grupo>/<operacion>", datos)`.
6. **Agrega una prueba** en `pruebas/`.

**Caso C. El backend agrega un login para otra entidad.** Se agrega su grupo en
`ENDPOINTS_LOGIN` y un proceso en `login_procesos.py` igual a los de usuario y administrador.
