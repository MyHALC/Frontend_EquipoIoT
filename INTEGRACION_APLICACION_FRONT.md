# Front como aplicación (Karen)

Solo hay archivos nuevos. No se cambió `app.py`, `cliente.py`, `protocolo.py`, `almacen_llaves.py` ni `backend_service.py`.

- `cliente_backend/cliente_iot/aplicacion.py`
  - `SesionAplicacion` inicia sesión como aplicación en `/api/aplicaciones/reto/` y `/api/aplicaciones/login/`, con un `codigo_verificacion` nuevo cada vez.
  - Guarda la sesión de 4 horas y la renueva antes de que venza.
  - Si el backend responde 401, se reintegra con un código nuevo.
  - `comunicar(accion, datos)` manda peticiones cifradas a `/api/comunicacion/`, que abre el módulo de Luis.
- `app_aplicacion.py` arranca el mismo `app.py`, pero primero autentica al front como aplicación. Si el backend no verifica el código, el front no arranca. También agrega `GET /api/aplicacion/estado`.

## Cómo usarlo
1. El máster registra la aplicación en el backend (acción `registrar_aplicacion`). Eso devuelve su `id_pub`.
2. Copia la carpeta del backend `privado_aplicaciones_iot2/` a la raíz del front. También se puede usar `IOT_CLIENTE_DIR`; en ese caso la identidad va en `IOT_CLIENTE_DIR/aplicacion`.
3. En el `.env` del front, pon `APLICACION_ID=<id_pub de la aplicación>`.
4. Arranca el front con `python app_aplicacion.py` en lugar de `python app.py`.

Requiere el backend con la parte de aplicaciones (verificador_aplicaciones.py).
