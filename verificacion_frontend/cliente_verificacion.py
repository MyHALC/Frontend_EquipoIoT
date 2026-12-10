"""Cliente Python ligero para el frontend Flask (`Frontend_EquipoIoT`)."""
import base64
import hashlib
import hmac
import json
import secrets
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def generar_sal(tamano_bytes: int = 16) -> str:
    return secrets.token_urlsafe(tamano_bytes)


def normalizar_operacion(metodo: str, ruta: str | None = None) -> str:
    if ruta is None:
        metodo_limpio, ruta_limpia = metodo.strip().split(None, 1)
    else:
        metodo_limpio, ruta_limpia = metodo.strip(), ruta.strip()

    ruta_norm = ruta_limpia.split("?", 1)[0].strip()
    if len(ruta_norm) > 1:
        ruta_norm = ruta_norm.rstrip("/")
    return f"{metodo_limpio.upper()} {ruta_norm}"


def cifrar_payload_aes_gcm(llave_32: bytes, payload: dict[str, Any]) -> str:
    iv = secrets.token_bytes(12)
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), default=str).encode("utf-8")
    ct = AESGCM(llave_32).encrypt(iv, raw, None)
    iv_b64 = base64.urlsafe_b64encode(iv).decode("ascii").rstrip("=")
    ct_b64 = base64.urlsafe_b64encode(ct).decode("ascii").rstrip("=")
    return f"s1.{iv_b64}.{ct_b64}"


def calcular_codigo_hmac_app(
    llave_ses_app_32: bytes,
    id_ses_app: str,
    tipo_app: str,
    operacion: str,
    id_c: int | str,
    pl_c: str,
    sal: str,
) -> str:
    op_norm = normalizar_operacion(operacion)
    mensaje = (
        f"v2|{id_ses_app.strip().lower()}|{tipo_app.strip().lower()}|"
        f"{op_norm}|{str(id_c).strip().lower()}|{pl_c.strip()}|{sal.strip()}"
    ).encode("utf-8")
    return hmac.new(llave_ses_app_32, mensaje, hashlib.sha256).hexdigest()


def construir_cabeceras_app(
    id_ses_app: str,
    origen_app: str,
    incluir_json: bool = True,
) -> dict[str, str]:
    origen_limpio = origen_app.strip().rstrip("/").lower()
    cabeceras = {
        "X-App-Session-Id": id_ses_app.strip().lower(),
        "X-App-Origin": origen_limpio,
        "Origin": origen_limpio,
    }
    if incluir_json:
        cabeceras["Content-Type"] = "application/json"
    return cabeceras


def construir_paquete_verificado(
    llave_ses_app_32: bytes,
    id_ses_app: str,
    tipo_app: str,
    origen_app: str,
    metodo: str,
    ruta: str,
    id_c: int | str,
    payload: dict[str, Any] | None = None,
    pl_c: str | None = None,
    sal: str | None = None,
) -> tuple[dict[str, Any], dict[str, str]]:
    sal_final = sal or generar_sal()
    operacion = normalizar_operacion(metodo, ruta)
    pl_final = pl_c if pl_c is not None else cifrar_payload_aes_gcm(llave_ses_app_32, payload or {})
    codigo = calcular_codigo_hmac_app(
        llave_ses_app_32, id_ses_app, tipo_app, operacion, id_c, pl_final, sal_final
    )
    body: dict[str, Any] = {
        "Id_c": id_c,
        "PL_c": pl_final,
        "sal": sal_final,
        "codigo": codigo,
        "operacion": operacion,
        "tipo_app_esperado": tipo_app.strip().lower(),
    }
    return body, construir_cabeceras_app(id_ses_app, origen_app)
