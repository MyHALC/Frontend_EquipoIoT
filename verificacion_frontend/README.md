# Aportación de Raúl (Frontend): Armado y Firma de Peticiones

Cliente ligero para el repositorio **`Frontend_EquipoIoT`** (rama `Frontend_Raul`), diseñado para comunicarse con el Módulo de Verificación Frontend del backend (`ProyectoIoT`).

---

## 1. Archivos incluidos

- **`verificacion_frontend.js`**: para el navegador (`static/js/`), usando Web Crypto API sin dependencias externas.
- **`cliente_verificacion.py`**: para el servidor Flask (`app.py` / `api.py`) en Python.

---

## 2. Cómo funciona

El frontend prepara cada petición hacia FastAPI en dos modalidades:

1. **Rutas estándar (`GET`, `POST`, `PATCH`, `DELETE`):** envía `X-App-Session-Id`, `X-App-Origin` y `credentials: "include"` (cookie `iot_sid`).
2. **Rutas con paquete cifrado + HMAC `v2` + anti-replay:**
   - Genera una `sal` aleatoria nueva en cada petición.
   - Cifra el JSON en formato `s1.<iv>.<ct>` (AES-256-GCM).
   - Calcula `HMAC-SHA256` sobre `v2|<ID_ses_app>|<tipo_app>|<operacion>|<Id_c>|<PL_c>|<sal>`.

---

## 3. Cómo conectarlo en el Frontend

> Configurar las URLs definitivas solo en el `.env` local de cada servidor (**nunca subir `.env` a Git**).

### Opción A — Desde Navegador (`verificacion_frontend.js`)

Incluir `verificacion_frontend.js` en `templates/componentes/base.html` antes de `api.js` y `login.js`:

```javascript
const FASTAPI_URL = window.BACKEND_API_URL; // Cargada desde el entorno

// 1) Peticiones GET / POST / PATCH / DELETE a routers de FastAPI
const datos = await VerificacionFrontend.enviarPeticionVerificada(
  FASTAPI_URL,
  `/api/administradores/master/administradores/${idPub}/activo`,
  {
    metodo: "PATCH",
    cuerpo: { activo: false },
    idSesApp: sessionStorage.getItem("id_ses_app"),
    origenApp: window.location.origin,
  }
);

// 2) Paquete cifrado s1.<iv>.<ct> + firma HMAC v2 + sal única
const { body } = await VerificacionFrontend.construirPaqueteVerificado({
  llaveApp: llaveSesAppHex,
  idSesApp: sessionStorage.getItem("id_ses_app"),
  tipoApp: "admin",
  metodo: "POST",
  ruta: "/api/verificacion-frontend/verificar",
  idC: idPub,
  payload: { accion: "actualizar" },
  origenApp: window.location.origin,
});
```

### Opción B — Desde Flask (`cliente_verificacion.py`)

```python
import os
from verificacion_frontend.cliente_verificacion import (
    construir_cabeceras_app,
    construir_paquete_verificado,
)

# 1) Solo cabeceras para rutas GET/PATCH/DELETE
headers = construir_cabeceras_app(
    id_ses_app=id_ses_app,
    origen_app=os.getenv("APP_ORIGIN", ""),
)

# 2) Paquete cifrado + firma HMAC v2
body, headers = construir_paquete_verificado(
    llave_ses_app_32=key_app_bytes,
    id_ses_app=id_ses_app,
    tipo_app=os.getenv("APP_TIPO", "users"),
    origen_app=os.getenv("APP_ORIGIN", ""),
    metodo="POST",
    ruta="/api/verificacion-frontend/verificar",
    id_c=id_cliente,
    payload={"accion": "consultar"},
)
```
