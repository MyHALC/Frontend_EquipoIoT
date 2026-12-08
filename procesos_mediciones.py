"""Monitoreo y mediciones de los dispositivos (mini backend Flask).

Solo consume endpoints del backend general; los cálculos (mínimo, promedio, alertas,
consumo) los hace el backend. Rutas del backend en cliente_backend/cliente_iot/endpoints.py.

    Vista                               GET  /monitoreo                  (los tres roles)

    Monitoreo: última lectura           GET  /api/monitoreo
        usuario        -> POST /api/usuarios/dispositivos/monitoreo/   (monitorear_dispositivos_usuario)
        administrador  -> POST /api/comunicacion/                      (consumo_info_disp)

    Mediciones de un dispositivo        POST /api/mediciones/<id_pub>/<consulta>
        historial      -> POST /api/registros-iot/historial            (historial_lecturas)
        resumen        -> POST /api/registros-iot/resumen              (resumen_lecturas)
        alertas        -> POST /api/registros-iot/alertas              (alertas_lecturas)
        consumo        -> POST /api/registros-iot/consumo              (consumo_lecturas)

Permisos (los decide el backend): un usuario solo ve los dispositivos que tiene asignados;
un administrador, en las mediciones, solo los dispositivos que él registró.
"""
from functools import wraps

from flask import Blueprint, current_app, jsonify, render_template, request, session

from esquemas_mediciones import EntradaInvalida, validar_consulta

TODOS = ("master", "administrador", "usuario")
SESION_VENCIDA = ("Sesión inválida o vencida.", "Sesión vencida.", "Petición cifrada inválida.")


def error(detalle, codigo):
    return jsonify({"detail": detalle}), codigo


def token_actual():
    return current_app.extensions["sesiones_personas"].get(session.get("sid"))


def requiere_sesion(*roles):
    """Mismo filtro que @requiere de app.py: sesión de persona y rol permitido."""
    def decorador(vista):
        @wraps(vista)
        def interna(*args, **kwargs):
            if not token_actual():
                return error("Inicia sesión para continuar.", 401)
            if session.get("rol") not in roles:
                return error("No tienes permiso para esta operación.", 403)
            return vista(*args, **kwargs)
        return interna
    return decorador


def consumir(accion, datos):
    """Consume la acción cifrada con la sesión actual. Devuelve (resultado, None) o (None, respuesta_error)."""
    ok, resultado = current_app.extensions["servicio_backend"].comunicar(token_actual(), accion, datos)
    if ok:
        return resultado, None
    texto = resultado if isinstance(resultado, str) else "El backend rechazó la consulta."
    if texto in SESION_VENCIDA:
        current_app.extensions["sesiones_personas"].pop(session.get("sid"), None)
        session.clear()
        return None, error("Tu sesión terminó. Inicia sesión de nuevo.", 401)
    return None, error(texto, 400)


def crear_blueprint_mediciones():
    bp = Blueprint("mediciones", __name__)

    @bp.get("/monitoreo")
    @requiere_sesion(*TODOS)
    def vista_monitoreo():
        return render_template("vistaMonitoreo/monitoreo.html")

    @bp.get("/api/monitoreo")
    @requiere_sesion(*TODOS)
    def monitoreo():
        # La última lectura de cada dispositivo que la cuenta puede ver.
        resultado, falla = consumir("consumo_info_disp", {"solo_ultimo": True, "limite": 100})
        return falla or jsonify(resultado)

    @bp.post("/api/mediciones/<int:id_pub>/<consulta>")
    @requiere_sesion(*TODOS)
    def mediciones(id_pub, consulta):
        try:
            accion, datos = validar_consulta(consulta, id_pub, request.get_json(silent=True))
        except EntradaInvalida as falla:
            return error(str(falla), 400)
        resultado, falla = consumir(accion, datos)
        return falla or jsonify(resultado)

    return bp
