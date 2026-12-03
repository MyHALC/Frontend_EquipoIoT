# ProyectoIoT_Frontend

Interfaz original (HTML/CSS/JS) y mini backend Python/Flask. Flask es un adaptador:
no tiene base de datos, no contiene SQL y no implementa autenticación propia.

## Arquitectura

Navegador (HTML/CSS/JS) -> Flask (mini backend) -> cliente seguro -> FastAPI general.
FastAPI conserva sus rutas, controladores, reto/HMAC, protocolo cifrado y conexiones
a MariaDB, Redis y MongoDB.

El cliente `cliente_backend/cliente_iot/` procede sin cambios del cliente de comunicación
incluido en el ZIP del backend general. Se usa para autenticar, cifrar solicitudes y
descifrar/verificar respuestas.

## Requisito previo crítico: identidad local vinculada

El `ClienteBackend` no crea identidades a partir de un usuario y contraseña. Antes del login,
debe existir en el almacén local del mini backend una identidad vinculada del tipo
`usuario` o `administrador` (ID público y llave de identidad), creada mediante el proceso
de vinculación/despliegue aprobado por el equipo del backend.

No copiar llaves privadas/maestras por correo, repositorio o ZIP. El mecanismo de entrega
segura de la identidad del cliente debe acordarse con el responsable del backend. Sin esa
vinculación, el login devolverá que no existe una identidad local.

## Instalación

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Configura `BACKEND_URL`, `FLASK_SECRET_KEY` y, si aplica, `IOT_CLIENTE_DIR`.
El almacén local debe tener permisos restringidos y estar fuera de Git.

## Ejecución

Primero inicia el backend general en el puerto 8000. Después:

```powershell
python app.py
```

Abre `http://127.0.0.1:5000`.

## Qué hace el mini backend

- Conserva las rutas de navegación Flask para mostrar las plantillas.
- Recibe el formulario de login y utiliza `ClienteBackend.iniciar()`.
- El cliente consulta la configuración de autenticación del servidor, solicita el reto
  cuando el modo configurado es `reto`, construye la prueba HMAC cuando corresponde,
  y valida/descifra la entrega de sesión.
- Mantiene el token de comunicación del lado servidor en memoria y guarda en la cookie
  únicamente un identificador de sesión firmado.
- Las operaciones posteriores deben pasar por `ClienteBackend.comunicar()`, que construye
  la petición cifrada y verifica/descifra la respuesta.

## Estado de integración

El login del adaptador requiere una identidad previamente vinculada en el almacén local.
Las pantallas y estilos se conservaron; no todas las llamadas del JavaScript original están
conectadas todavía. Las capacidades sin endpoint equivalente no deben simularse ni enviarse.

| Función | Estado según el backend general incluido |
|---|---|
| Login usuario / administrador mediante reto-HMAC | Existe; requiere identidad local vinculada |
| Perfil de usuario / administrador | Acción cifrada existente |
| Listar usuarios | Acción cifrada `usuarios` |
| Listar administradores | Acción cifrada `administradores` |
| Registrar administrador | Acción cifrada `registrar_administrador` |
| Cambiar estado de administrador | Acción cifrada `estado_administrador` |
| Registrar dispositivo | Acción cifrada `registrar_dispositivo`; requiere adaptar campos al esquema |
| Listar dispositivos | Acción cifrada `dispositivos` |
| Cambiar estado de usuario | No existe acción equivalente localizada |
| Cambiar estado de dispositivo | No existe acción equivalente localizada |
| Foto de perfil | No existe acción equivalente localizada |
| Actualizar perfil de usuario | No existe acción equivalente localizada |
| Actualizar perfil administrador | Acción cifrada `actualizar_perfil` |

La interfaz debe conservar los controles de las operaciones pendientes, pero deshabilitarlos.
No se debe enviar una petición ficticia ni crear una ruta Flask que cambie datos localmente.

## Contrato que debe solicitarse al equipo Backend

Consultar `docs/REQUERIMIENTOS_BACKEND_PENDIENTES.md`. La solicitud pide acciones nuevas
dentro del protocolo cifrado existente, no endpoints alternativos ni cambios al reto/HMAC.

## Limitación técnica actual

El mapa de sesiones `SESIONES` del ejemplo vive en memoria del proceso Flask: al reiniciar
Flask se cierran las sesiones y no debe ejecutarse con varios workers. Antes de producción,
el equipo debe definir un almacén de sesión compartido y protegido, sin guardar llaves en
el navegador. La interfaz es para integración local/entorno académico.

## Archivos retirados de la versión anterior

Se retiraron del paquete Frontend los módulos `api.py`, `db.py`, `seguridad.py`, `crear_master.py`,
`bd/`, `docker-compose.yml` y el árbol `src/` que provenía de otra rama. Esos archivos
implementaban una segunda base de datos o una segunda versión incompleta del backend y no
pertenecen al mini backend adaptador.
