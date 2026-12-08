"""Procesos de login del frontend (mini backend Flask), separados por entidad.

El navegador ve UN solo formulario, pero por dentro cada entidad tiene su propio proceso
y su propio endpoint. login.js los encadena así:

    0. Login de APLICACIÓN       GET  /aplicacion/login  (pantalla)  +  POST /aplicacion/login
       Antes de la primera vista. Consume del backend general:
         GET  /api/autenticacion/configuracion/
         POST /api/aplicaciones/reto/          (modo reto)
         POST /api/aplicaciones/login/         (con codigo_verificacion)
         POST /api/sesiones/actual             (acción sesion_actual)

    1. IDENTIFICAR entidad        POST /api/login/identificar
       Decide si el alias es de usuario o de administrador (almacén local). Sin backend.

    2. Login de USUARIO           POST /api/usuarios/login/
         GET  /api/autenticacion/configuracion/
         POST /api/usuarios/reto/  ->  POST /api/usuarios/login/
         POST /api/usuarios/perfil/             (acción perfil, viaja como perfil_usuario)

    3. Login de ADMINISTRADOR     POST /api/administradores/login/
         GET  /api/autenticacion/configuracion/
         POST /api/administradores/reto/  ->  POST /api/administradores/login/
         POST /api/administradores/perfil      (acción perfil_administrador)

    4. Petición de login MÁSTER   POST /api/master/login/
       Sobre la sesión de administrador del paso 3 (sin volver a pedir contraseña):
         POST /api/administradores/perfil  ->  es_master

Las rutas del backend están en cliente_backend/cliente_iot/endpoints.py.
El mini backend no decide permisos: valida formatos, consume endpoints y guarda la sesión.
El backend general vuelve a comprobar el rol en cada petición cifrada.
"""
import logging
import os
import secrets
import threading
import time
from urllib.parse import urlsplit

from cryptography.exceptions import InvalidTag
from flask import Blueprint, current_app, jsonify, render_template, request, session

from cliente_backend.cliente_iot.almacen_llaves import AlmacenLlaves
from esquemas_login import (EntradaInvalida, salida_login_administrador, salida_login_aplicacion,
                            salida_login_master, salida_login_usuario, validar_entrada_identificar,
                            validar_entrada_login_persona, validar_entrada_peticion_master)

CREDENCIALES_INCORRECTAS = "Usuario o contraseña incorrectos."
SESION_VENCIDA = ("Sesión inválida o vencida.", "Sesión vencida.", "Petición cifrada inválida.")


def error(detalle, codigo):
    return jsonify({"detail": detalle}), codigo


def destino_seguro(valor, defecto="/"):
    """Solo permite redirigir a rutas locales (evita redirecciones abiertas)."""
    if not isinstance(valor, str) or not valor.startswith("/") or valor.startswith("//"):
        return defecto
    partes = urlsplit(valor)
    if partes.scheme or partes.netloc or valor.startswith("/aplicacion/login"):
        return defecto
    return valor


# =============================================================================================
# 0. LOGIN DE APLICACIÓN
# =============================================================================================

DESCRIPCION_ENDPOINT = {
    "/api/autenticacion/configuracion/": "Consultar la configuración de autenticación del backend",
    "/api/aplicaciones/reto/": "Pedir un reto de un solo uso para la aplicación",
    "/api/aplicaciones/login/": "Enviar el login cifrado de la aplicación",
    "/api/sesiones/actual": "Probar el canal cifrado con la acción sesion_actual",
    "/api/comunicacion/": "Petición cifrada por el canal general",
}


def sesion_aplicacion_actual():
    """La SesionAplicacion registrada por app_aplicacion.py en app.extensions."""
    return current_app.extensions["sesion_aplicacion"]


def ejecutar_login_aplicacion():
    """Hace un login nuevo de la aplicación y registra cada paso para mostrarlo.

    No cambia cómo SesionAplicacion habla con el backend: mientras dura el login se
    envuelve su método _http para anotar qué endpoint se llamó y con qué resultado.
    Los pasos nunca incluyen llaves, códigos ni cuerpos de las peticiones.
    Devuelve (ok, salida_o_detalle, pasos).
    """
    sesion = sesion_aplicacion_actual()
    pasos = []

    def anotar(paso, tipo, ok, **extra):
        pasos.append({"orden": len(pasos) + 1, "paso": paso, "tipo": tipo, "ok": bool(ok), **extra})

    with sesion._lock:
        try:
            sesion._identidad()
            anotar("Cargar la identidad local de la aplicación (APLICACION_ID y su llave)", "local", True)
        except ValueError as falla:
            anotar("Cargar la identidad local de la aplicación (APLICACION_ID y su llave)", "local", False)
            return False, str(falla), pasos

        http_original = sesion._http

        def http_anotado(ruta, datos=None, metodo="POST"):
            if ruta == "/api/aplicaciones/login/":
                anotar("Generar un codigo_verificacion nuevo y cifrar el login con la llave de la aplicación",
                       "local", True)
            estado, cuerpo = http_original(ruta, datos, metodo)
            anotar(DESCRIPCION_ENDPOINT.get(ruta, ruta), "http", estado == 200,
                   metodo="GET" if datos is None else metodo, endpoint=ruta, estado_http=estado)
            return estado, cuerpo

        sesion._http = http_anotado
        try:
            ok, detalle = sesion.iniciar()
            canal_ok = False
            if ok:
                anotar("Descifrar la entrega de sesión y guardar la sesión de la aplicación", "local", True)
                canal_ok, _ = sesion.comunicar("sesion_actual")
        finally:
            del sesion._http  # vuelve al método original de la clase

    if not ok:
        return False, detalle, pasos
    sesion.iniciada = True
    vigilar_sesion_aplicacion(sesion)  # renovación y detección de revocación
    return True, salida_login_aplicacion(sesion.estado(), canal_ok, pasos), pasos


# ---------------------------------------------------------------------------------------------
# Vigilancia de la sesión de aplicación
#
# Regla del proyecto: "el frontend debe intentar obtener una nueva sesión en cuanto la actual
# termine". La sesión termina de dos formas:
#   a) Vence (240 min): se renueva antes de vencer, con un login nuevo.
#   b) El backend la invalida antes de tiempo (revocación, se cierra su sesión vigente):
#      el backend no avisa al frontend, así que cada VERIFICAR_CADA segundos se consume
#      POST /api/sesiones/actual (acción sesion_actual). Si responde 401,
#      SesionAplicacion.comunicar() hace un login nuevo de inmediato.
#   Si además se deshabilitó la identidad de la aplicación, el login nuevo falla: la
#   aplicación queda sin sesión (vistas bloqueadas) y se reintenta en cada ciclo hasta que
#   el backend la vuelva a aceptar.
# Todo se hace consumiendo endpoints; el frontend no decide nada por su cuenta.
# ---------------------------------------------------------------------------------------------

VERIFICAR_CADA = max(5, int(os.getenv("APLICACION_VERIFICAR_SEGUNDOS", "30")))
registro_aplicacion = logging.getLogger("sesion_aplicacion")


def _id_sesion(sesion):
    """Identificador de la sesión actual (solo para comparar; nunca se muestra)."""
    return (getattr(sesion, "_sesion", None) or {}).get("id_sesion")


def anotar_evento(sesion, texto):
    """Guarda los últimos eventos para /api/aplicacion/estado y los escribe en la terminal."""
    eventos = getattr(sesion, "eventos", None)
    if eventos is None:
        eventos = sesion.eventos = []
    eventos.append({"hora": time.strftime("%H:%M:%S"), "evento": texto})
    del eventos[:-10]
    registro_aplicacion.warning("[aplicación] %s", texto)
    return texto


def revisar_sesion_aplicacion(sesion):
    """Un ciclo de vigilancia. Devuelve el evento ocurrido o None si todo sigue igual."""
    if sesion.vigente():
        antes = _id_sesion(sesion)
        ok, detalle = sesion.comunicar("sesion_actual")  # 401 -> login nuevo automático
        despues = _id_sesion(sesion)
        if ok and despues != antes:
            sesion.renovaciones = getattr(sesion, "renovaciones", 0) + 1
            return anotar_evento(sesion, "El backend invalidó la sesión: se obtuvo una sesión nueva.")
        if not ok and despues is None:
            return anotar_evento(sesion, f"El backend invalidó la sesión y no aceptó un login nuevo: {detalle}")
        if not ok:
            return anotar_evento(sesion, f"No se pudo verificar la sesión: {detalle}")
        return None
    # Sin sesión, o a menos de un minuto de vencer: login nuevo.
    ok, detalle = sesion.asegurar()
    if ok:
        sesion.renovaciones = getattr(sesion, "renovaciones", 0) + 1
        return anotar_evento(sesion, "Sesión de aplicación renovada con un login nuevo.")
    return anotar_evento(sesion, f"Sin sesión de aplicación, se reintentará en {VERIFICAR_CADA} s: {detalle}")


def vigilar_sesion_aplicacion(sesion):
    """Inicia (una sola vez) el hilo que revisa la sesión cada VERIFICAR_CADA segundos."""
    hilo = getattr(sesion, "_hilo_vigilancia", None)
    if hilo and hilo.is_alive():
        return

    def ciclo():
        while True:
            time.sleep(VERIFICAR_CADA)
            try:
                revisar_sesion_aplicacion(sesion)
            except Exception as falla:  # el hilo nunca debe morir
                anotar_evento(sesion, f"Error al revisar la sesión: {falla}")

    sesion._hilo_vigilancia = threading.Thread(target=ciclo, name="vigilancia-aplicacion", daemon=True)
    sesion._hilo_vigilancia.start()


def crear_blueprint_aplicacion():
    bp = Blueprint("login_aplicacion", __name__)

    @bp.get("/aplicacion/login")
    def vista():
        # Pantalla que muestra el proceso; el login real lo hace el POST desde su JS.
        return render_template("aplicacion_login.html",
                               siguiente=destino_seguro(request.args.get("siguiente")))

    @bp.post("/aplicacion/login")
    def proceso():
        ok, resultado, pasos = ejecutar_login_aplicacion()
        if not ok:
            llego_al_backend = any(p["tipo"] == "http" for p in pasos)
            prefijo = "El backend no aceptó la aplicación" if llego_al_backend else "No se pudo preparar la aplicación"
            return jsonify({"detail": f"{prefijo}: {resultado}", "pasos": pasos}), 503
        return jsonify(resultado)

    return bp


# =============================================================================================
# 1 a 4. LOGIN DE PERSONAS
# =============================================================================================

def servicio_backend():
    return current_app.extensions["servicio_backend"]


def sesiones_personas():
    return current_app.extensions["sesiones_personas"]


def identidad_vinculada(entidad, alias):
    """True si el almacén local tiene una identidad de esa entidad para el alias."""
    try:
        return bool(AlmacenLlaves(entidad).cargar(alias))
    except (ValueError, OSError, KeyError, InvalidTag):
        return False


def guardar_sesion(token, perfil, rol, alias):
    """Guarda el token del backend en el servidor y solo un sid en la cookie del navegador."""
    sid = secrets.token_urlsafe(32)
    sesiones_personas()[sid] = token
    nombre = " ".join(x for x in (perfil.get("nombre"), perfil.get("apellido")) if x)
    session.clear()
    session.update(sid=sid, rol=rol, id_pub=perfil.get("id_pub"),
                   cuenta={"rol": rol, "nombre_completo": nombre or alias, "usuario": perfil.get("usuario"),
                           "correo": perfil.get("correo"), "foto": perfil.get("foto")})


def proceso_login_persona(entidad, accion_perfil, construir_salida):
    """Proceso común de usuario y administrador; cada endpoint lo llama con su entidad.

    1. Valida la entrada (ENTRADA_LOGIN_PERSONA).
    2. Comprueba que el alias tenga identidad vinculada de ESA entidad.
    3. Login con reto/HMAC en /api/<entidad>s/reto/ y /login/ (ClienteBackend).
    4. Pide el perfil por el canal cifrado.
    5. Guarda la sesión y responde con la salida de esa entidad.
    """
    try:
        alias, contrasena = validar_entrada_login_persona(request.get_json(silent=True))
    except EntradaInvalida as falla:
        return error(str(falla), 400)

    if not identidad_vinculada(entidad, alias):
        current_app.logger.warning("Login de %s: sin identidad local vinculada para el alias.", entidad)
        return error(CREDENCIALES_INCORRECTAS, 401)

    servicio = servicio_backend()
    ok, token = servicio.cliente.iniciar(entidad, alias, contrasena)
    if not ok:
        return error(token, 401)

    ok, perfil = servicio.comunicar(token, accion_perfil)
    if not ok or not isinstance(perfil, dict):
        servicio.comunicar(token, "salir")  # no dejar abierta la sesión del backend
        return error("El backend no devolvió el perfil de la cuenta.", 502)

    rol = "usuario" if entidad == "usuario" else "administrador"
    guardar_sesion(token, perfil, rol, alias)
    return jsonify(construir_salida(perfil))


def crear_blueprint_personas():
    bp = Blueprint("login_personas", __name__)

    # ---------------------------------------------------------------- 1. Identificar entidad
    @bp.post("/api/login/identificar")
    def identificar():
        try:
            alias = validar_entrada_identificar(request.get_json(silent=True))
        except EntradaInvalida as falla:
            return error(str(falla), 400)
        for entidad in ("administrador", "usuario"):
            if identidad_vinculada(entidad, alias):
                return jsonify({"entidad": entidad})
        current_app.logger.warning("Identificar: el alias no tiene identidad local vinculada.")
        return error(CREDENCIALES_INCORRECTAS, 401)

    # ---------------------------------------------------------------- 2. Login de usuario
    @bp.post("/api/usuarios/login/")
    def login_usuario():
        return proceso_login_persona("usuario", "perfil", salida_login_usuario)

    # ---------------------------------------------------------------- 3. Login de administrador
    @bp.post("/api/administradores/login/")
    def login_administrador():
        return proceso_login_persona("administrador", "perfil_administrador", salida_login_administrador)

    # ---------------------------------------------------------------- 4. Petición de login máster
    @bp.post("/api/master/login/")
    def login_master():
        try:
            validar_entrada_peticion_master(request.get_json(silent=True))
        except EntradaInvalida as falla:
            return error(str(falla), 400)

        token = sesiones_personas().get(session.get("sid"))
        if not token or session.get("rol") not in ("administrador", "master"):
            return error("Primero inicia sesión como administrador.", 401)

        servicio = servicio_backend()
        ok, perfil = servicio.comunicar(token, "perfil_administrador")
        if not ok or not isinstance(perfil, dict):
            if perfil in SESION_VENCIDA:
                sesiones_personas().pop(session.get("sid"), None)
                session.clear()
                return error("Tu sesión terminó. Inicia sesión de nuevo.", 401)
            return error("El backend no devolvió el perfil del administrador.", 502)

        if not perfil.get("es_master"):
            # La sesión de administrador sigue válida; solo se niega la elevación a máster.
            return error("Esta cuenta no es el administrador máster.", 403)

        session["rol"] = "master"
        cuenta = session.get("cuenta") or {}
        cuenta["rol"] = "master"
        session["cuenta"] = cuenta
        return jsonify(salida_login_master(perfil))

    return bp
