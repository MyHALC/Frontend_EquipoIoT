#Esquemas de entrada y salida del proceso de DISPOSITIVO (navegador <-> mini backend).

#El navegador simula al dispositivo: indica su ID público y escribe la lectura.
#La llave del dispositivo nunca viaja al navegador: está en el almacén local privado_dispositivos_iot2, que crea el backend al registrar el dispositivo.
#Igual que en esquemas_login.py, cada esquema está en JSON Schema y junto a él hay una función que lo aplica en Flask sin dependencias externas.

from datetime import datetime, timezone

JSON_SCHEMA = "https://json-schema.org/draft/2020-12/schema"

ID_PUB = {"type": "integer", "minimum": 1, "maximum": 4294967295,
          "description": "ID público del dispositivo (el que muestra la tabla de dispositivos)."}

# LOGIN DE DISPOSITIVO

ENTRADA_LOGIN_DISPOSITIVO = {
    "$schema": JSON_SCHEMA, "title": "EntradaLoginDispositivo", "type": "object",
    "required": ["id_pub"],
    "properties": {"id_pub": ID_PUB},
    "additionalProperties": False,
}

SALIDA_LOGIN_DISPOSITIVO = {
    "$schema": JSON_SCHEMA, "title": "SalidaLoginDispositivo", "type": "object",
    "required": ["estado", "dispositivo", "pasos"],
    "properties": {
        "estado": {"const": "exito"},
        "dispositivo": {"type": "object", "properties": {
            "id_pub": ID_PUB, "expira_en": {"type": "integer"}, "canal_verificado": {"type": "boolean"}}},
        "pasos": {"type": "array", "description": "Mismos pasos que el login de aplicación (ESQUEMA_PASO)."},
    },
}

# REPORTE (LECTURA)

ENTRADA_LECTURA = {
    "$schema": JSON_SCHEMA, "title": "EntradaLectura", "type": "object",
    "required": ["payload"],
    "properties": {
        "payload": {
            "type": "object", "minProperties": 1, "maxProperties": 20,
            "propertyNames": {"minLength": 1, "maxLength": 50},
            "additionalProperties": {"type": ["number", "boolean", "string"]},
            "description": "Valores medidos, por ejemplo {\"temperatura\": 24.5, \"humedad\": 48}.",
        },
    },
    "additionalProperties": False,
    "description": "fecha_generacion la agrega el mini backend (hora actual con zona horaria).",
}

SALIDA_LECTURA = {
    "$schema": JSON_SCHEMA, "title": "SalidaLectura", "type": "object",
    "properties": {"id": {"type": "string"}, "id_cliente": {"type": "integer"},
                   "fecha_generacion": {"type": "string", "format": "date-time"},
                   "fecha_recepcion": {"type": "string", "format": "date-time"},
                   "payload": {"type": "object"}},
    "description": "Respuesta del backend tal cual (RegistrosIoTController.respuesta).",
}


class EntradaInvalida(ValueError):
    """Los datos enviados por el navegador no cumplen el esquema de entrada."""


def validar_entrada_login_dispositivo(datos):
    """Aplica ENTRADA_LOGIN_DISPOSITIVO y devuelve el id_pub como texto (alias del almacén)."""
    if not isinstance(datos, dict) or set(datos) != {"id_pub"}:
        raise EntradaInvalida("Escribe el ID público del dispositivo.")
    valor = datos["id_pub"]
    if isinstance(valor, str) and valor.strip().isdigit():
        valor = int(valor.strip())
    if isinstance(valor, bool) or not isinstance(valor, int) or not 1 <= valor <= 4294967295:
        raise EntradaInvalida("El ID público del dispositivo no es válido.")
    return str(valor)


def validar_entrada_lectura(datos):
    """Aplica ENTRADA_LECTURA y arma los datos que viajan cifrados al backend."""
    if not isinstance(datos, dict) or set(datos) != {"payload"}:
        raise EntradaInvalida("Se esperaba la lectura en 'payload'.")
    payload = datos["payload"]
    if not isinstance(payload, dict) or not 1 <= len(payload) <= 20:
        raise EntradaInvalida("La lectura debe tener entre 1 y 20 valores.")
    limpio = {}
    for clave, valor in payload.items():
        if not isinstance(clave, str) or not 1 <= len(clave.strip()) <= 50:
            raise EntradaInvalida("Cada nombre de valor debe tener entre 1 y 50 caracteres.")
        if isinstance(valor, float) and (valor != valor or valor in (float("inf"), float("-inf"))):
            raise EntradaInvalida(f"'{clave}' no es un número válido.")
        if not isinstance(valor, (int, float, bool, str)) or (isinstance(valor, str) and len(valor) > 100):
            raise EntradaInvalida(f"'{clave}' debe ser número, verdadero/falso o texto corto.")
        limpio[clave.strip()] = valor
    # El backend exige fecha con zona horaria; el id del dispositivo lo toma de la sesión.
    return {"fecha_generacion": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "payload": limpio}


def salida_login_dispositivo(id_pub, sesion, canal_ok, pasos):
    return {"estado": "exito",
            "dispositivo": {"id_pub": int(id_pub), "expira_en": sesion.get("expira_en", 0),
                            "canal_verificado": bool(canal_ok)},
            "pasos": pasos}
