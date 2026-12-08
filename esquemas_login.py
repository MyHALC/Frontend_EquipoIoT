"""Esquemas de entrada y salida de los procesos de login del mini backend (frontend).

Cada proceso tiene su propio par de esquemas (entrada / salida):

    Proceso                     Endpoint de Flask                Entrada                  Salida
    --------------------------  -------------------------------  -----------------------  ---------------------------
    0. Login de aplicación      POST /aplicacion/login           (sin cuerpo)             SALIDA_LOGIN_APLICACION
    1. Identificar entidad      POST /api/login/identificar      ENTRADA_IDENTIFICAR      SALIDA_IDENTIFICAR
    2. Login de usuario         POST /api/usuarios/login/        ENTRADA_LOGIN_PERSONA    SALIDA_LOGIN_USUARIO
    3. Login de administrador   POST /api/administradores/login/ ENTRADA_LOGIN_PERSONA    SALIDA_LOGIN_ADMINISTRADOR
    4. Petición de login máster POST /api/master/login/          ENTRADA_PETICION_MASTER  SALIDA_LOGIN_MASTER
    (cualquier error)                                                                     ESQUEMA_ERROR

Los esquemas están escritos como JSON Schema (draft 2020-12) para documentarlos y, junto a
cada uno, hay una función que los aplica en Flask sin dependencias externas.

Los esquemas del backend general (reto, paquete cifrado, entrega de sesión, acciones
cifradas) están en docs/LOGIN_PROCESOS.md.
"""

JSON_SCHEMA = "https://json-schema.org/draft/2020-12/schema"

ALIAS = {"type": "string", "minLength": 1, "maxLength": 254,
         "description": "Nombre de usuario o correo de la cuenta (sin espacios a los lados)."}
CONTRASENA = {"type": "string", "minLength": 1, "maxLength": 128}


# =============================================================================================
# 0. LOGIN DE APLICACIÓN
#    La entrada NO viene del navegador: APLICACION_ID y la llave de la aplicación se leen del
#    .env y del almacén local. El navegador solo ve la salida (sin llaves ni códigos).
# =============================================================================================

ESQUEMA_PASO = {
    "type": "object",
    "required": ["orden", "paso", "tipo", "ok"],
    "properties": {
        "orden": {"type": "integer", "minimum": 1},
        "paso": {"type": "string", "description": "Qué se hizo, en palabras."},
        "tipo": {"enum": ["local", "http"], "description": "local: dentro de Flask; http: llamada al backend."},
        "metodo": {"enum": ["GET", "POST"]},
        "endpoint": {"type": "string", "description": "Endpoint del backend general consumido."},
        "estado_http": {"type": "integer"},
        "ok": {"type": "boolean"},
    },
    "additionalProperties": False,
}

SALIDA_LOGIN_APLICACION = {
    "$schema": JSON_SCHEMA,
    "title": "SalidaLoginAplicacion",
    "type": "object",
    "required": ["estado", "aplicacion", "pasos"],
    "properties": {
        "estado": {"const": "exito"},
        "aplicacion": {
            "type": "object",
            "required": ["id_aplicacion", "activa", "expira_en", "canal_verificado"],
            "properties": {
                "id_aplicacion": {"type": "integer"},
                "activa": {"type": "boolean"},
                "expira_en": {"type": "integer", "description": "Segundos restantes de la sesión."},
                "canal_verificado": {"type": "boolean",
                                     "description": "true si la acción cifrada sesion_actual respondió."},
            },
        },
        "pasos": {"type": "array", "items": ESQUEMA_PASO},
    },
}

# Error del login de aplicación: también trae los pasos, para mostrar en cuál falló.
ERROR_LOGIN_APLICACION = {
    "$schema": JSON_SCHEMA,
    "title": "ErrorLoginAplicacion",
    "type": "object",
    "required": ["detail", "pasos"],
    "properties": {"detail": {"type": "string"}, "pasos": {"type": "array", "items": ESQUEMA_PASO}},
}


# =============================================================================================
# 1. IDENTIFICAR ENTIDAD
#    Decide qué proceso de login corresponde al alias, según la identidad vinculada en el
#    almacén local. No recibe contraseña y no llama al backend.
# =============================================================================================

ENTRADA_IDENTIFICAR = {
    "$schema": JSON_SCHEMA,
    "title": "EntradaIdentificar",
    "type": "object",
    "required": ["usuario"],
    "properties": {"usuario": ALIAS},
    "additionalProperties": False,
}

SALIDA_IDENTIFICAR = {
    "$schema": JSON_SCHEMA,
    "title": "SalidaIdentificar",
    "type": "object",
    "required": ["entidad"],
    "properties": {"entidad": {"enum": ["usuario", "administrador"]}},
    "additionalProperties": False,
}


# =============================================================================================
# 2 y 3. LOGIN DE USUARIO / LOGIN DE ADMINISTRADOR (misma entrada, salidas distintas)
# =============================================================================================

ENTRADA_LOGIN_PERSONA = {
    "$schema": JSON_SCHEMA,
    "title": "EntradaLoginPersona",
    "type": "object",
    "required": ["usuario", "contrasena"],
    "properties": {"usuario": ALIAS, "contrasena": CONTRASENA},
    "additionalProperties": False,
}


def _cuenta(rol):
    return {
        "type": "object",
        "required": ["id", "rol", "nombre_completo", "usuario", "correo", "requiere_cambio_contrasena"],
        "properties": {
            "id": {"type": "integer", "description": "id_pub de la cuenta."},
            "rol": {"const": rol},
            "nombre_completo": {"type": "string"},
            "usuario": {"type": ["string", "null"]},
            "correo": {"type": ["string", "null"]},
            "requiere_cambio_contrasena": {"type": "boolean"},
        },
    }


SALIDA_LOGIN_USUARIO = {
    "$schema": JSON_SCHEMA,
    "title": "SalidaLoginUsuario",
    "type": "object",
    "required": ["estado", "usuario", "requiere_cambio_contrasena", "redirigir"],
    "properties": {
        "estado": {"const": "exito"},
        "usuario": _cuenta("usuario"),
        "requiere_cambio_contrasena": {"type": "boolean"},
        "redirigir": {"const": "/usuario"},
    },
}

SALIDA_LOGIN_ADMINISTRADOR = {
    "$schema": JSON_SCHEMA,
    "title": "SalidaLoginAdministrador",
    "type": "object",
    "required": ["estado", "usuario", "requiere_cambio_contrasena", "es_master", "siguiente_paso", "redirigir"],
    "properties": {
        "estado": {"const": "exito"},
        "usuario": _cuenta("administrador"),
        "requiere_cambio_contrasena": {"type": "boolean"},
        "es_master": {"type": "boolean", "description": "Lo indica el perfil cifrado del backend."},
        "siguiente_paso": {"type": ["string", "null"],
                           "description": "\"/api/master/login/\" si la cuenta es máster; null si no."},
        "redirigir": {"const": "/admin"},
    },
}


# =============================================================================================
# 4. PETICIÓN DE LOGIN MÁSTER
#    Se hace sobre la sesión de administrador ya autenticada: no vuelve a pedir contraseña.
#    Flask pregunta al backend (perfil_administrador, cifrado) si la cuenta es máster.
# =============================================================================================

ENTRADA_PETICION_MASTER = {
    "$schema": JSON_SCHEMA,
    "title": "EntradaPeticionMaster",
    "description": "Objeto vacío. Requiere la cookie de sesión de un administrador autenticado.",
    "type": "object",
    "maxProperties": 0,
}

SALIDA_LOGIN_MASTER = {
    "$schema": JSON_SCHEMA,
    "title": "SalidaLoginMaster",
    "type": "object",
    "required": ["estado", "usuario", "redirigir"],
    "properties": {
        "estado": {"const": "exito"},
        "usuario": _cuenta("master"),
        "redirigir": {"const": "/master"},
    },
}


# =============================================================================================
# ERROR COMÚN
# =============================================================================================

ESQUEMA_ERROR = {
    "$schema": JSON_SCHEMA,
    "title": "Error",
    "type": "object",
    "required": ["detail"],
    "properties": {"detail": {"type": "string"}},
}


# =============================================================================================
# Funciones que aplican los esquemas
# =============================================================================================

class EntradaInvalida(ValueError):
    """Los datos enviados por el navegador no cumplen el esquema de entrada."""


def _objeto_con_campos(datos, permitidos):
    if not isinstance(datos, dict):
        raise EntradaInvalida("Se esperaba un objeto JSON.")
    if set(datos) - set(permitidos):
        raise EntradaInvalida("La petición trae campos no permitidos.")
    return datos


def _alias(datos):
    alias = datos.get("usuario")
    if not isinstance(alias, str) or not 1 <= len(alias.strip()) <= 254:
        raise EntradaInvalida("Escribe tu usuario o correo.")
    return alias.strip()


def validar_entrada_identificar(datos):
    """ENTRADA_IDENTIFICAR -> alias."""
    return _alias(_objeto_con_campos(datos, ENTRADA_IDENTIFICAR["properties"]))


def validar_entrada_login_persona(datos):
    """ENTRADA_LOGIN_PERSONA -> (alias, contrasena)."""
    datos = _objeto_con_campos(datos, ENTRADA_LOGIN_PERSONA["properties"])
    alias = _alias(datos)
    contrasena = datos.get("contrasena")
    if not isinstance(contrasena, str) or not 1 <= len(contrasena) <= 128:
        raise EntradaInvalida("Escribe tu contraseña (máximo 128 caracteres).")
    return alias, contrasena


def validar_entrada_peticion_master(datos):
    """ENTRADA_PETICION_MASTER: objeto vacío (o sin cuerpo)."""
    if datos is None:
        return
    if not isinstance(datos, dict) or datos:
        raise EntradaInvalida("La petición de login máster no lleva datos.")


def _cuenta_salida(perfil, rol):
    return {
        "id": perfil.get("id_pub"),
        "rol": rol,
        "nombre_completo": " ".join(x for x in (perfil.get("nombre"), perfil.get("apellido")) if x),
        "usuario": perfil.get("usuario"),
        "correo": perfil.get("correo"),
        "requiere_cambio_contrasena": not bool(perfil.get("contra_cambiada", 1)),
    }


def salida_login_usuario(perfil):
    cuenta = _cuenta_salida(perfil, "usuario")
    return {"estado": "exito", "usuario": cuenta,
            "requiere_cambio_contrasena": cuenta["requiere_cambio_contrasena"], "redirigir": "/usuario"}


def salida_login_administrador(perfil):
    cuenta = _cuenta_salida(perfil, "administrador")
    es_master = bool(perfil.get("es_master"))
    return {"estado": "exito", "usuario": cuenta,
            "requiere_cambio_contrasena": cuenta["requiere_cambio_contrasena"],
            "es_master": es_master, "siguiente_paso": "/api/master/login/" if es_master else None,
            "redirigir": "/admin"}


def salida_login_master(perfil):
    return {"estado": "exito", "usuario": _cuenta_salida(perfil, "master"), "redirigir": "/master"}


def salida_login_aplicacion(estado, canal_verificado, pasos):
    aplicacion = {"id_aplicacion": int(estado["id_aplicacion"]), "activa": bool(estado["activa"]),
                  "expira_en": int(estado["expira_en"]), "canal_verificado": bool(canal_verificado)}
    return {"estado": "exito", "aplicacion": aplicacion, "pasos": pasos}
