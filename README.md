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

Consulta `docs/CONTRATO_BACKEND.md` y `docs/MAPA_FUNCIONALIDADES.md`. Flask no debe
conectarse directamente a MariaDB, Redis o MongoDB ni duplicar la autorización del
servidor. El documento `REQUERIMIENTOS_BACKEND_PENDIENTES_HISTORICO.md` es referencia
histórica, no el contrato actual.
