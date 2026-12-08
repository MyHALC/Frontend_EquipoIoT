"""Esquemas de entrada y salida del monitoreo y las mediciones (navegador <-> mini backend).

    Proceso                     Endpoint de Flask                          Entrada                Salida
    --------------------------  -----------------------------------------  ---------------------  ---------------------
    Monitoreo (última lectura)  GET  /api/monitoreo                         (sin cuerpo)           SALIDA_MONITOREO
    Historial                   POST /api/mediciones/<id_pub>/historial     ENTRADA_HISTORIAL      SALIDA_HISTORIAL
    Resumen                     POST /api/mediciones/<id_pub>/resumen       ENTRADA_RESUMEN        SALIDA_RESUMEN
    Alertas                     POST /api/mediciones/<id_pub>/alertas       ENTRADA_ALERTAS        SALIDA_ALERTAS
    Consumo                     POST /api/mediciones/<id_pub>/consumo       ENTRADA_CONSUMO        SALIDA_CONSUMO
    (cualquier error)                                                                              {"detail": "..."}

El <id_pub> del dispositivo va en la ruta; Flask lo manda al backend como id_cliente.
Las salidas son las del backend tal cual (MedicionesController y ConsumoDispController):
el mini backend no calcula nada, solo valida la entrada y consume el endpoint.

Fechas: texto ISO 8601 CON zona horaria (por ejemplo 2026-12-08T10:00:00Z o
2026-12-08T10:00:00-06:00), porque el backend las exige "aware".
"""
from datetime import datetime

JSON_SCHEMA = "https://json-schema.org/draft/2020-12/schema"

FECHA = {"type": "string", "format": "date-time", "description": "ISO 8601 con zona horaria."}
CAMPO = {"type": "string", "minLength": 1, "maxLength": 50,
         "description": "Nombre de un valor numérico dentro de payload, por ejemplo temperatura."}
NUMERO = {"type": "number"}

_PERIODO = {
    "desde": FECHA,
    "hasta": FECHA,
    "limite": {"type": "integer", "minimum": 1, "maximum": 1000},
}

# --------------------------------------------------------------------------------- Entradas

ENTRADA_HISTORIAL = {
    "$schema": JSON_SCHEMA, "title": "EntradaHistorial", "type": "object",
    "properties": {**_PERIODO, "desplazamiento": {"type": "integer", "minimum": 0}},
    "additionalProperties": False,
}

ENTRADA_RESUMEN = {
    "$schema": JSON_SCHEMA, "title": "EntradaResumen", "type": "object", "required": ["campo"],
    "properties": {**_PERIODO, "campo": CAMPO},
    "additionalProperties": False,
}

ENTRADA_ALERTAS = {
    "$schema": JSON_SCHEMA, "title": "EntradaAlertas", "type": "object", "required": ["campo"],
    "properties": {**_PERIODO, "campo": CAMPO, "minimo": NUMERO, "maximo": NUMERO},
    "anyOf": [{"required": ["minimo"]}, {"required": ["maximo"]}],
    "additionalProperties": False,
    "description": "Al menos un límite; si vienen los dos, minimo <= maximo.",
}

ENTRADA_CONSUMO = {
    "$schema": JSON_SCHEMA, "title": "EntradaConsumo", "type": "object",
    "properties": {**_PERIODO, "campo": {**CAMPO, "default": "consumo_kwh"},
                   "modo": {"enum": ["intervalos", "contador"], "default": "intervalos"},
                   "factor": {"type": "number", "minimum": 0}},
    "additionalProperties": False,
    "description": "intervalos suma las energías; contador resta la primera lectura a la última.",
}

# ---------------------------------------------------------------------------------- Salidas

_LECTURA = {
    "type": "object",
    "properties": {"id": {"type": "string"}, "id_cliente": {"type": "integer"},
                   "fecha_generacion": FECHA, "fecha_recepcion": FECHA, "payload": {"type": "object"}},
}

SALIDA_MONITOREO = {
    "$schema": JSON_SCHEMA, "title": "SalidaMonitoreo", "type": "object",
    "properties": {
        "rol": {"enum": ["administrador", "usuario"]},
        "total": {"type": "integer"},
        "datos": {"type": "array", "items": {"type": "object", "properties": {
            "id_registro": {"type": "string"}, "id_pub_dispositivo": {"type": "integer"},
            "nombre": {"type": "string"}, "tipo_disp": {"type": "string"}, "activo": {"type": "boolean"},
            "fecha_generacion": FECHA, "fecha_recepcion": FECHA, "payload": {"type": "object"}}}},
    },
    "description": "La última lectura de cada dispositivo que la cuenta puede ver.",
}

SALIDA_HISTORIAL = {
    "$schema": JSON_SCHEMA, "title": "SalidaHistorial", "type": "object",
    "properties": {"id_cliente": {"type": "integer"}, "total": {"type": "integer"},
                   "desplazamiento": {"type": "integer"}, "hay_mas": {"type": "boolean"},
                   "datos": {"type": "array", "items": _LECTURA}},
}

SALIDA_RESUMEN = {
    "$schema": JSON_SCHEMA, "title": "SalidaResumen", "type": "object",
    "properties": {"id_cliente": {"type": "integer"}, "campo": {"type": "string"},
                   "total_lecturas": {"type": "integer"}, "valores_validos": {"type": "integer"},
                   "lecturas_sin_valor_numerico": {"type": "integer"},
                   "minimo": {"type": ["number", "null"]}, "maximo": {"type": ["number", "null"]},
                   "promedio": {"type": ["number", "null"]}, "ultimo": {"type": ["number", "null"]}},
}

SALIDA_ALERTAS = {
    "$schema": JSON_SCHEMA, "title": "SalidaAlertas", "type": "object",
    "properties": {"id_cliente": {"type": "integer"}, "campo": {"type": "string"},
                   "minimo": {"type": ["number", "null"]}, "maximo": {"type": ["number", "null"]},
                   "total_alertas": {"type": "integer"},
                   "datos": {"type": "array", "items": {"type": "object", "properties": {
                       "id": {"type": "string"}, "fecha_generacion": FECHA, "valor": NUMERO,
                       "tipo": {"enum": ["bajo_minimo", "sobre_maximo"]}}}}},
}

SALIDA_CONSUMO = {
    "$schema": JSON_SCHEMA, "title": "SalidaConsumo", "type": "object",
    "properties": {"id_cliente": {"type": "integer"}, "campo": {"type": "string"},
                   "modo": {"enum": ["intervalos", "contador"]}, "total_lecturas": {"type": "integer"},
                   "valores_validos": {"type": "integer"}, "lecturas_sin_valor_numerico": {"type": "integer"},
                   "consumo_kwh": NUMERO, "factor": {"type": ["number", "null"]},
                   "valor_calculado": {"type": ["number", "null"]}},
}

# Cada consulta: su esquema de entrada y la acción cifrada del backend que consume.
CONSULTAS = {
    "historial": (ENTRADA_HISTORIAL, "historial_lecturas"),
    "resumen": (ENTRADA_RESUMEN, "resumen_lecturas"),
    "alertas": (ENTRADA_ALERTAS, "alertas_lecturas"),
    "consumo": (ENTRADA_CONSUMO, "consumo_lecturas"),
}


class EntradaInvalida(ValueError):
    """Los datos enviados por el navegador no cumplen el esquema de entrada."""


def _fecha(valor, nombre):
    if not isinstance(valor, str):
        raise EntradaInvalida(f"La fecha '{nombre}' debe ser texto ISO 8601.")
    try:
        fecha = datetime.fromisoformat(valor.replace("Z", "+00:00"))
    except ValueError:
        raise EntradaInvalida(f"La fecha '{nombre}' no es válida.") from None
    if fecha.tzinfo is None:
        raise EntradaInvalida(f"La fecha '{nombre}' debe incluir la zona horaria.")
    return fecha


def _numero(valor, nombre):
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or valor != valor \
            or valor in (float("inf"), float("-inf")):
        raise EntradaInvalida(f"'{nombre}' debe ser un número.")
    return valor


def _entero(valor, nombre, minimo, maximo=None):
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < minimo \
            or (maximo is not None and valor > maximo):
        rango = f"entre {minimo} y {maximo}" if maximo is not None else f"mayor o igual a {minimo}"
        raise EntradaInvalida(f"'{nombre}' debe ser un entero {rango}.")
    return valor


def validar_consulta(consulta, id_pub, datos):
    """Aplica el esquema de la consulta y arma los datos que viajan cifrados al backend.

    Devuelve (accion_backend, datos_backend). Los valores vacíos ("" o null) se omiten.
    """
    if consulta not in CONSULTAS:
        raise EntradaInvalida("Consulta desconocida.")
    if not isinstance(id_pub, int) or not 1 <= id_pub <= 4294967295:
        raise EntradaInvalida("El ID del dispositivo no es válido.")
    if datos is None:
        datos = {}
    if not isinstance(datos, dict):
        raise EntradaInvalida("Se esperaba un objeto JSON.")
    esquema, accion = CONSULTAS[consulta]
    datos = {k: v for k, v in datos.items() if v not in ("", None)}
    if set(datos) - set(esquema["properties"]):
        raise EntradaInvalida("La consulta trae campos no permitidos.")

    salida = {"id_cliente": id_pub}
    desde = _fecha(datos["desde"], "desde") if "desde" in datos else None
    hasta = _fecha(datos["hasta"], "hasta") if "hasta" in datos else None
    if desde and hasta and desde >= hasta:
        raise EntradaInvalida("La fecha 'desde' debe ser anterior a 'hasta'.")
    for nombre in ("desde", "hasta"):
        if nombre in datos:
            salida[nombre] = datos[nombre]
    if "limite" in datos:
        salida["limite"] = _entero(datos["limite"], "limite", 1, 1000)
    if "desplazamiento" in datos:
        salida["desplazamiento"] = _entero(datos["desplazamiento"], "desplazamiento", 0)

    if "campo" in esquema["properties"]:
        if "campo" in datos:
            campo = datos["campo"]
            if not isinstance(campo, str) or not 1 <= len(campo.strip()) <= 50:
                raise EntradaInvalida("'campo' debe tener entre 1 y 50 caracteres.")
            salida["campo"] = campo.strip()
        elif "campo" in esquema.get("required", []):
            raise EntradaInvalida("Indica el campo a consultar (por ejemplo temperatura).")

    if consulta == "alertas":
        for limite in ("minimo", "maximo"):
            if limite in datos:
                salida[limite] = _numero(datos[limite], limite)
        if "minimo" not in salida and "maximo" not in salida:
            raise EntradaInvalida("Indica al menos un límite (mínimo o máximo).")
        if "minimo" in salida and "maximo" in salida and salida["minimo"] > salida["maximo"]:
            raise EntradaInvalida("El mínimo no puede superar al máximo.")

    if consulta == "consumo":
        if "modo" in datos:
            if datos["modo"] not in ("intervalos", "contador"):
                raise EntradaInvalida("'modo' debe ser intervalos o contador.")
            salida["modo"] = datos["modo"]
        if "factor" in datos:
            factor = _numero(datos["factor"], "factor")
            if factor < 0:
                raise EntradaInvalida("'factor' no puede ser negativo.")
            salida["factor"] = factor

    return accion, salida
