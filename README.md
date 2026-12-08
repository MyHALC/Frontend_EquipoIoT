# ProyectoIoT — Frontend

Interfaz Flask desacoplada del backend FastAPI. Este repositorio contiene la interfaz,
sus adaptadores y el cliente del protocolo.

## Estructura
- `app.py`: interfaz Flask para desarrollo local.
- `app_aplicacion.py`: arranque autenticado con la identidad de aplicación.
- `cliente_backend/cliente_iot/`: cliente, protocolo, cifrado y almacén local.
- `servicios/`: adaptador hacia el backend.
- `templates/`, `static/`: interfaz web.
- `docs/`: mapa de funcionalidades y contrato de integración.

## Instalación
1. Crea y activa un entorno virtual.
2. Instala `python -m pip install -r requirements.txt`.
3. Copia `.env.example` a `.env`.
4. Configura `BACKEND_URL`, `BACKEND_TIMEOUT`, `FLASK_SECRET_KEY`, `APLICACION_ID`
   y, cuando corresponda, `IOT_CLIENTE_DIR`.
5. Asegura que los almacenes privados de identidades estén disponibles localmente.
   Nunca incluyas `privado*/`, llaves ni `.env` en Git.

## Ejecución
Con el backend activo y la identidad de aplicación registrada/vinculada:
`python app_aplicacion.py`

Para desarrollo local sin la autenticación previa de la identidad de aplicación:
`python app.py`

Interfaz local predeterminada: `http://127.0.0.1:5000`.

## Procesos de login
La persona ve un solo formulario, pero cada entidad tiene su propio proceso y endpoint
(`login_procesos.py`, esquemas en `esquemas_login.py`):

| # | Proceso | Endpoint de Flask |
|---|---|---|
| 0 | Login de aplicación (pantalla visible antes de la primera vista) | `GET`/`POST /aplicacion/login` |
| 1 | Identificar entidad del alias | `POST /api/login/identificar` |
| 2 | Login de usuario | `POST /api/usuarios/login/` |
| 3 | Login de administrador | `POST /api/administradores/login/` |
| 4 | Petición de login máster (sobre la sesión de administrador) | `POST /api/master/login/` |

Diagramas, flujos y esquemas de entrada/salida: `docs/LOGIN_PROCESOS.md` y `docs/diagramas/`.
Endpoints del backend que se consumen (catálogo en `cliente_backend/cliente_iot/endpoints.py`):
`docs/ENDPOINTS_BACKEND.md`.
## Monitoreo y mediciones
Vista `/monitoreo` (los tres roles; en el menú: Monitoreo y Alertas). `procesos_mediciones.py`,
esquemas en `esquemas_mediciones.py`:

| Endpoint de Flask | Endpoint del backend que consume |
|---|---|
| `GET /api/monitoreo` | usuario: `POST /api/usuarios/dispositivos/monitoreo/`; administrador: `POST /api/comunicacion/` (`consumo_info_disp`) |
| `POST /api/mediciones/<id>/historial` | `POST /api/registros-iot/historial` |
| `POST /api/mediciones/<id>/resumen` | `POST /api/registros-iot/resumen` |
| `POST /api/mediciones/<id>/alertas` | `POST /api/registros-iot/alertas` |
| `POST /api/mediciones/<id>/consumo` | `POST /api/registros-iot/consumo` |
| `PATCH /api/dispositivos/<id>` (editar nombre y tipo) | `PATCH /api/dispositivos/{id}` |

Pruebas (49): `python -m unittest discover -s pruebas -t . -v`.

Consulta `docs/CONTRATO_BACKEND.md` y `docs/MAPA_FUNCIONALIDADES.md`. Flask no debe
conectarse directamente a MariaDB, Redis o MongoDB ni duplicar la autorización del
servidor. El documento `REQUERIMIENTOS_BACKEND_PENDIENTES_HISTORICO.md` es referencia
histórica, no el contrato actual.
