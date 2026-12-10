#Mini backend (adaptador) entre la interfaz y el backend general.

#No tiene base de datos, no guarda archivos y no implementa autenticación propia:
#cada operación se traduce a una acción cifrada del backend general mediante
#ClienteBackend (reto/HMAC + sesión AES-GCM).

import base64
import re
import os
import secrets
from functools import wraps
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, Response, jsonify, render_template, request, session, url_for

from servicios.backend_service import BackendService

BASE = Path(__file__).resolve().parent
load_dotenv(BASE / ".env")

MAX_FOTO = 2 * 1024 * 1024

app = Flask(__name__, static_folder="static", template_folder="templates")
app.secret_key = os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "false").lower() == "true",
                  TEMPLATES_AUTO_RELOAD=True,
                  MAX_CONTENT_LENGTH=3 * 1024 * 1024)  # Foto de 2 MB + formulario.

servicio = BackendService()
SESIONES = {}  # En un despliegue con varios procesos usar un almacén compartido protegido.

# Los procesos de login (login_procesos.py) usan el mismo servicio y almacén de sesiones.
app.extensions["servicio_backend"] = servicio
app.extensions["sesiones_personas"] = SESIONES

ROLES_ADMIN = ("master", "administrador")
TODOS = ("master", "administrador", "usuario")
SESION_VENCIDA = ("Sesión inválida o vencida.", "Sesión vencida.", "Petición cifrada inválida.")


# Sesión y utilidades

def token_actual():
    return SESIONES.get(session.get("sid"))


def requiere(*roles):
    def decorador(vista):
        @wraps(vista)
        def interna(*args, **kwargs):
            if not token_actual():
                return jsonify({"detail": "Inicia sesión para continuar."}), 401
            if session.get("rol") not in roles:
                return jsonify({"detail": "No tienes permiso para esta operación."}), 403
            return vista(*args, **kwargs)
        return interna
    return decorador


class ErrorBackend(Exception):
    def __init__(self, detalle, estado=400):
        super().__init__(detalle)
        self.detalle, self.estado = detalle, estado


def cerrar_sesion_local():
    SESIONES.pop(session.get("sid"), None)
    session.clear()


def revisar(ok, resultado, mensaje="El backend rechazó la operación."):
    if ok:
        return resultado
    texto = resultado if isinstance(resultado, str) else mensaje
    if texto in SESION_VENCIDA:
        cerrar_sesion_local()
        raise ErrorBackend("Tu sesión terminó. Inicia sesión de nuevo.", 401)
    raise ErrorBackend(texto)


def llamar(accion, datos=None):
    """Ejecuta una acción cifrada con la sesión actual y devuelve su resultado."""
    return revisar(*servicio.comunicar(token_actual(), accion, datos))


def datos_json():
    datos = request.get_json(silent=True)
    return datos if isinstance(datos, dict) else {}


def separar_nombre(nombre_completo):
    partes = (nombre_completo or "").split()
    if len(partes) < 2:
        raise ErrorBackend("Escribe nombre y apellido.")
    # Primera palabra = nombre; el resto = apellidos (p. ej. "Ana López Pérez").
    return partes[0], " ".join(partes[1:])


def url_foto(version):
    return url_for("imagen_perfil", v=version) if version else None


def cuenta_vista(cuenta, tipo):
    """Convierte la representación pública del backend al formato de las tablas."""
    return {
        "id": f"{tipo}-{cuenta.get('id_pub')}",
        "id_pub": cuenta.get("id_pub"),
        "rol": "master" if cuenta.get("es_master") else tipo,
        "nombre_completo": " ".join(x for x in (cuenta.get("nombre"), cuenta.get("apellido")) if x),
        "usuario": cuenta.get("usuario") or "—",
        "correo": cuenta.get("correo") or "—",
        "estado": "activo" if cuenta.get("activo") else "inactivo",
        "fecha_registro": cuenta.get("fecha_registro"),
    }


def dispositivo_vista(disp):
    return {
        "id": disp.get("id_pub"),
        "identificador": disp.get("nombre") or "—",
        "zona": disp.get("tipo_disp") or "—",
        "descripcion": f"ID público {disp.get('id_pub')}",
        "estado": "activo" if disp.get("activo") else "inactivo",
    }


def actualizar_cuenta_sesion(**cambios):
    cuenta = session.get("cuenta") or {}
    cuenta.update(cambios)
    session["cuenta"] = cuenta


@app.context_processor
def datos_plantillas():
    # Las plantillas (sidebar, base) usan cuenta_sesion para nombre, rol y foto.
    cuenta = session.get("cuenta") if token_actual() else None
    if cuenta:
        cuenta = {**cuenta, "foto_url": url_foto(cuenta.get("foto"))}
    return {"cuenta_sesion": cuenta}


@app.after_request
def no_cache(resp):
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.errorhandler(ErrorBackend)
def manejar_error_backend(error):
    return jsonify({"detail": error.detalle}), error.estado


@app.errorhandler(413)
def demasiado_grande(error):
    return jsonify({"detail": "La imagen no debe pasar de 2 MB."}), 413


@app.errorhandler(404)
def no_encontrado(error):
    # Las rutas /api/ inexistentes responden JSON para que el JS muestre un mensaje claro.
    if request.path.startswith("/api/"):
        return jsonify({"detail": "Esta función no existe en el mini backend."}), 404
    return error


# Login, cambio de contraseña provisional y salida

@app.get("/")
def inicio():
    return render_template("index.html")


# El login de personas vive en login_procesos.py como procesos separados por entidad:
#   POST /api/login/identificar     -> qué entidad corresponde al alias
#   POST /api/usuarios/login/        -> proceso de login de usuario
#   POST /api/administradores/login/ -> proceso de login de administrador
#   POST /api/master/login/          -> petición de login máster (sobre la sesión de administrador)


@app.post("/api/cambiar-contrasena")
@requiere(*TODOS)
def cambiar_contrasena():
    # Cambio de la contraseña provisional en el primer acceso (acción cifrada contrasena_inicial).
    nueva = datos_json().get("contrasena_nueva")
    if not isinstance(nueva, str) or not 12 <= len(nueva) <= 128:
        raise ErrorBackend("La contraseña nueva debe tener entre 12 y 128 caracteres.")
    llamar("contrasena_inicial", {"contrasena_nueva": nueva})
    # El JS pide volver a iniciar sesión: se cierra la sesión actual.
    servicio.comunicar(token_actual(), "salir")
    cerrar_sesion_local()
    return jsonify({"estado": "exito", "mensaje": "Contraseña actualizada."})


@app.post("/api/salir")
def salir():
    token = token_actual()
    if token:
        servicio.comunicar(token, "salir")
    cerrar_sesion_local()
    return jsonify({"estado": "exito"})


# Cuentas (usuarios y administradores)

@app.get("/api/cuentas")
@requiere(*ROLES_ADMIN)
def listar_cuentas():
    rol = request.args.get("rol", "usuario")
    if rol == "usuario":
        return jsonify([cuenta_vista(c, "usuario") for c in llamar("usuarios")])
    if rol == "administrador":
        if session.get("rol") != "master":
            raise ErrorBackend("Solo el administrador master puede ver administradores.", 403)
        return jsonify([cuenta_vista(c, "administrador") for c in llamar("administradores", {"limite": 100})])
    raise ErrorBackend("Tipo de cuenta inválido.")


@app.post("/api/cuentas")
@requiere(*ROLES_ADMIN)
def registrar_cuenta():
    datos = datos_json()
    rol = datos.get("rol")
    if rol not in ("usuario", "administrador"):
        raise ErrorBackend("Tipo de cuenta inválido.")
    if rol == "administrador" and session.get("rol") != "master":
        raise ErrorBackend("Solo el administrador master puede registrar administradores.", 403)
    nombre, apellido = separar_nombre(datos.get("nombre_completo"))
    registro = {"nombre": nombre, "apellido": apellido, "correo": (datos.get("correo") or "").strip(),
                "usuario": (datos.get("usuario") or "").strip(), "contrasena": datos.get("contrasena") or ""}
    # El backend exige el nombre de usuario (RegistroPersona).
    if not re.fullmatch(r"[A-Za-z0-9._-]{3,30}", registro["usuario"]):
        raise ErrorBackend("El nombre de usuario debe tener de 3 a 30 caracteres: letras, números, punto, guion o guion bajo.")
    if len(nombre) > 30 or len(apellido) > 50:
        raise ErrorBackend("El nombre admite máximo 30 caracteres y los apellidos 50.")
    if not 12 <= len(registro["contrasena"]) <= 128:
        raise ErrorBackend("La contraseña provisional debe tener entre 12 y 128 caracteres.")
    # El backend crea la cuenta con esta contraseña provisional, la vincula, la deja activa
    # e intenta avisar por correo (correo_enviado).
    resultado = llamar("registrar_administrador" if rol == "administrador" else "registrar_usuario", registro)
    nueva = cuenta_vista(resultado, rol)
    nueva["correo_enviado"] = bool(resultado.get("correo_enviado"))
    return jsonify(nueva), 201


@app.patch("/api/cuentas/<identificador>/estado")
@requiere(*ROLES_ADMIN)
def cambiar_estado_cuenta(identificador):
    tipo, _, id_pub = identificador.partition("-")
    if tipo not in ("usuario", "administrador") or not id_pub.isdigit():
        raise ErrorBackend("Cuenta inválida.")
    if tipo == "administrador" and session.get("rol") != "master":
        raise ErrorBackend("Solo el administrador master puede cambiar el estado de administradores.", 403)
    activo = datos_json().get("estado") == "activo"
    accion = "estado_administrador" if tipo == "administrador" else "estado_usuario"
    resultado = llamar(accion, {"id_pub": int(id_pub), "activo": activo})
    return jsonify({"id": identificador, "estado": "activo" if resultado.get("activo") else "inactivo"})


# Dispositivos

@app.get("/api/dispositivos")
@requiere(*ROLES_ADMIN)
def listar_dispositivos():
    if session.get("rol") == "master":
        lista = llamar("dispositivos")
    else:
        lista = llamar("dispositivos_por_admin", {"id_pub_administrador": session.get("id_pub")})
    return jsonify([dispositivo_vista(d) for d in lista])


@app.post("/api/dispositivos")
@requiere(*ROLES_ADMIN)
def registrar_dispositivo():
    datos = datos_json()
    registro = {"nombre": (datos.get("identificador") or "").strip(), "tipo_disp": (datos.get("zona") or "").strip()}
    if not registro["nombre"] or not registro["tipo_disp"]:
        raise ErrorBackend("Escribe el nombre y el tipo del dispositivo.")
    if len(registro["nombre"]) > 30 or len(registro["tipo_disp"]) > 30:
        raise ErrorBackend("Nombre y tipo admiten máximo 30 caracteres.")
    # Asignación opcional al registrar: "usuario-<id_pub>" o "administrador-<id_pub>".
    destino = leer_destino_asignacion(datos.get("asignar_a"))
    if destino and destino[0] == "usuario":
        # El backend la guarda en el mismo registro (campo id_pub_usuario).
        registro["id_pub_usuario"] = destino[1]
    nuevo = dispositivo_vista(llamar("registrar_dispositivo", registro))
    if destino and destino[0] == "administrador":
        # Para administradores se registra y después se asigna (POST /api/dispositivos/{id_pub}/asignar).
        ok, resultado = servicio.comunicar(token_actual(), "asignar_dispositivo",
                                           {"id_pub": nuevo["id"], "tipo_cuenta": "administrador",
                                            "id_pub_cuenta": destino[1], "activo": True})
        nuevo["asignacion"] = {"tipo_cuenta": "administrador", "id_pub_cuenta": destino[1]} if ok else None
        if not ok:
            nuevo["aviso"] = f"El dispositivo se registró, pero no se pudo asignar: {resultado}"
    elif destino:
        nuevo["asignacion"] = {"tipo_cuenta": "usuario", "id_pub_cuenta": destino[1]}
    return jsonify(nuevo), 201


def leer_destino_asignacion(valor):
    """'usuario-77' -> ('usuario', 77); vacío -> None. Solo el máster asigna a administradores."""
    if valor in (None, ""):
        return None
    tipo, _, id_pub = str(valor).partition("-")
    if tipo not in ("usuario", "administrador") or not id_pub.isdigit() or not 1 <= int(id_pub) <= 4294967295:
        raise ErrorBackend("La cuenta elegida no es válida.")
    if tipo == "administrador" and session.get("rol") != "master":
        raise ErrorBackend("Solo el administrador master puede asignar dispositivos a administradores.", 403)
    return tipo, int(id_pub)


@app.get("/api/cuentas-asignables")
@requiere(*ROLES_ADMIN)
def cuentas_asignables():
    # Usuarios activos (/api/usuarios/listar_usuarios) y, para el máster, administradores activos
    # que no son máster (/api/administradores/listar_administradores).
    usuarios = [cuenta_vista(c, "usuario") for c in llamar("usuarios") if c.get("activo")]
    administradores = []
    if session.get("rol") == "master":
        administradores = [cuenta_vista(c, "administrador") for c in llamar("administradores", {"limite": 100})
                           if c.get("activo") and not c.get("es_master")]
    return jsonify({"usuarios": usuarios, "administradores": administradores})


@app.post("/api/dispositivos/<int:id_pub>/asignar")
@requiere(*ROLES_ADMIN)
def asignar_dispositivo(id_pub):
    # Consume POST /api/dispositivos/{id_pub}/asignar (acción cifrada asignar_dispositivo).
    datos = datos_json()
    destino = leer_destino_asignacion(datos.get("asignar_a"))
    if not destino:
        raise ErrorBackend("Elige a quién asignar el dispositivo.")
    activo = datos.get("activo", True)
    if not isinstance(activo, bool):
        raise ErrorBackend("El valor de 'activo' no es válido.")
    resultado = llamar("asignar_dispositivo", {"id_pub": id_pub, "tipo_cuenta": destino[0],
                                               "id_pub_cuenta": destino[1], "activo": activo})
    return jsonify(resultado)


@app.get("/api/dispositivos/<int:id_pub>/asignaciones")
@requiere(*ROLES_ADMIN)
def asignaciones_dispositivo(id_pub):
    # Consume POST /api/dispositivos/{id_pub}/asignaciones (acción cifrada asignaciones_dispositivo).
    resultado = llamar("asignaciones_dispositivo", {"id_pub": id_pub})
    for tipo in ("usuarios", "administradores"):
        for cuenta in resultado.get(tipo, []):
            cuenta["nombre_completo"] = " ".join(x for x in (cuenta.get("nombre"), cuenta.get("apellido")) if x)
    return jsonify(resultado)


@app.patch("/api/dispositivos/<int:id_pub>/estado")
@requiere(*ROLES_ADMIN)
def cambiar_estado_dispositivo(id_pub):
    activo = datos_json().get("estado") == "activo"
    resultado = llamar("estado_dispositivo", {"id_pub": id_pub, "activo": activo})
    return jsonify({"id": id_pub, "estado": "activo" if resultado.get("activo") else "inactivo"})


@app.patch("/api/dispositivos/<int:id_pub>")
@requiere(*ROLES_ADMIN)
def actualizar_dispositivo(id_pub):
    # Consume PATCH /api/dispositivos/{id_pub} (acción cifrada actualizar_dispositivo).
    # Solo cambia nombre y tipo; la identidad y la llave del dispositivo no se tocan.
    datos = datos_json()
    cambio = {"id_pub": id_pub}
    for campo, origen in (("nombre", "identificador"), ("tipo_disp", "zona")):
        valor = (datos.get(origen) or "").strip()
        if valor:
            if len(valor) > 30:
                raise ErrorBackend("Nombre y tipo admiten máximo 30 caracteres.")
            cambio[campo] = valor
    if len(cambio) == 1:
        raise ErrorBackend("Escribe el nombre o el tipo del dispositivo.")
    return jsonify(dispositivo_vista(llamar("actualizar_dispositivo", cambio)))


# Aplicaciones (alta hecha por el máster)

@app.post("/api/aplicaciones")
@requiere("master")
def registrar_aplicacion():
    # Consume POST /api/aplicaciones/registro/ (acción cifrada registrar_aplicacion).
    # El backend vuelve a comprobar que la sesión sea del máster y guarda la llave de la aplicación
    # en su almacén privado_aplicaciones_iot2.
    datos = datos_json()
    nombre = (datos.get("nombre") or "").strip()
    tipo_app = datos.get("tipo_app")
    origen = (datos.get("origen_cors") or "").strip() or None
    if not 1 <= len(nombre) <= 50:
        raise ErrorBackend("El nombre de la aplicación debe tener entre 1 y 50 caracteres.")
    if tipo_app not in ("admin", "users"):
        raise ErrorBackend("Elige el tipo de aplicación (admin o users).")
    if origen is not None and (len(origen) > 150 or not origen.startswith(("http://", "https://"))):
        raise ErrorBackend("El origen CORS debe empezar con http:// o https:// (máximo 150 caracteres).")
    resultado = llamar("registrar_aplicacion", {"nombre": nombre, "tipo_app": tipo_app, "origen_cors": origen})
    return jsonify({
        "id": resultado.get("id_pub"),
        "nombre": resultado.get("nombre"),
        "tipo_app": resultado.get("tipo_app"),
        "origen_cors": resultado.get("origen_cors") or "—",
        "estado": "activo" if resultado.get("activo") else "inactivo",
    }), 201


# Perfil

def perfil_vista():
    rol = session.get("rol")
    perfil = llamar("perfil_administrador" if rol in ROLES_ADMIN else "perfil")
    vista = cuenta_vista(perfil, "administrador" if rol in ROLES_ADMIN else "usuario")
    vista.update(rol=rol, foto_url=url_foto(perfil.get("foto")), nombre=perfil.get("nombre"),
                 apellido=perfil.get("apellido"), correo=perfil.get("correo"))
    actualizar_cuenta_sesion(foto=perfil.get("foto"))
    return vista


@app.get("/api/perfil")
@requiere(*TODOS)
def consultar_perfil():
    return jsonify(perfil_vista())


@app.patch("/api/perfil")
@requiere(*TODOS)
def actualizar_perfil():
    datos = datos_json()
    if session.get("rol") in ROLES_ADMIN:
        actual = perfil_vista()
        cambio = {"usuario": (datos.get("usuario") or "").strip(), "nombre": actual["nombre"],
                  "apellido": actual["apellido"], "correo": actual["correo"],
                  "contrasena_actual": datos.get("contrasena_actual") or ""}
        llamar("actualizar_perfil", cambio)
    else:
        cambio = {"usuario": (datos.get("usuario") or "").strip(),
                  "contrasena_actual": datos.get("contrasena_actual") or ""}
        llamar("actualizar_perfil_usuario", cambio)
    nuevo = perfil_vista()
    actualizar_cuenta_sesion(usuario=nuevo["usuario"], nombre_completo=nuevo["nombre_completo"])
    return jsonify(nuevo)


@app.post("/api/perfil/contrasena")
@requiere(*TODOS)
def cambiar_contrasena_perfil():
    datos = datos_json()
    nueva = datos.get("contrasena_nueva") or ""
    if not 12 <= len(nueva) <= 128:
        raise ErrorBackend("La contraseña nueva debe tener entre 12 y 128 caracteres.")
    llamar("cambiar_contrasena", {"contrasena_actual": datos.get("contrasena_actual") or "",
                                  "contrasena_nueva": nueva})
    return jsonify({"estado": "exito"})


#foto de perfil
# La foto se guarda en el servidor del backend general. El mini backend solo la reenvía.

@app.post("/api/perfil/foto")
@requiere(*TODOS)
def subir_foto():
    archivo = request.files.get("foto")
    if archivo is None:
        raise ErrorBackend("Selecciona una imagen.")
    contenido = archivo.read(MAX_FOTO + 1)
    if len(contenido) > MAX_FOTO:
        raise ErrorBackend("La imagen no debe pasar de 2 MB.", 413)
    resultado = revisar(*servicio.subir_foto(token_actual(), contenido))
    actualizar_cuenta_sesion(foto=resultado.get("foto"))
    return jsonify({"foto_url": url_foto(resultado.get("foto"))})


@app.delete("/api/perfil/foto")
@requiere(*TODOS)
def eliminar_foto():
    llamar("eliminar_foto")
    actualizar_cuenta_sesion(foto=None)
    return jsonify({"foto_url": None})


@app.get("/perfil/foto")
@requiere(*TODOS)
def imagen_perfil():
    foto = llamar("obtener_foto")
    if not foto:
        return Response(status=404)
    return Response(base64.b64decode(foto["contenido"]), mimetype=foto["tipo"])


# Resumen general (datos reales desde el backend cifrado)

def _comunicar_seguro(accion, datos=None):
    ok, resultado = servicio.comunicar(token_actual(), accion, datos)
    if ok:
        return resultado
    if isinstance(resultado, str) and resultado in SESION_VENCIDA:
        cerrar_sesion_local()
        raise ErrorBackend("Tu sesión terminó. Inicia sesión de nuevo.", 401)
    return None


def _evaluar_alertas_reales(dispositivos, lecturas):
    alertas = []
    vistos = set()

    for lec in lecturas:
        id_pub = lec.get("id_pub_dispositivo")
        nombre = lec.get("nombre") or f"Dispositivo {id_pub}"
        tipo = lec.get("tipo_disp") or "Sensor"
        payload = lec.get("payload") if isinstance(lec.get("payload"), dict) else {}

        for clave, valor in payload.items():
            clave_l = str(clave).lower()
            if isinstance(valor, bool):
                if valor and clave_l in ("alerta", "alarma", "falla", "critico", "emergencia"):
                    alertas.append({
                        "titulo": f"Alerta activa ({clave})",
                        "detalle": f"{nombre} · {tipo}",
                        "nivel": "Alta",
                        "clase": "danger",
                    })
                continue
            if not isinstance(valor, (int, float)):
                continue
            if clave_l in ("temperatura", "temp"):
                if valor > 35:
                    alertas.append({
                        "titulo": "Temperatura elevada",
                        "detalle": f"{nombre} · {valor:g} °C",
                        "nivel": "Alta",
                        "clase": "danger",
                    })
                elif valor < 5:
                    alertas.append({
                        "titulo": "Temperatura baja",
                        "detalle": f"{nombre} · {valor:g} °C",
                        "nivel": "Media",
                        "clase": "warning",
                    })
            elif clave_l in ("humedad", "humidity"):
                if valor < 25:
                    alertas.append({
                        "titulo": "Humedad baja",
                        "detalle": f"{nombre} · {valor:g} %",
                        "nivel": "Media",
                        "clase": "warning",
                    })
                elif valor > 85:
                    alertas.append({
                        "titulo": "Humedad elevada",
                        "detalle": f"{nombre} · {valor:g} %",
                        "nivel": "Media",
                        "clase": "warning",
                    })
            elif clave_l in ("bateria", "battery") and valor < 20:
                alertas.append({
                    "titulo": "Batería baja",
                    "detalle": f"{nombre} · {valor:g} %",
                    "nivel": "Alta",
                    "clase": "danger",
                })

    for disp in dispositivos:
        id_pub = disp.get("id_pub") or disp.get("id_pub_dispositivo")
        if id_pub in vistos:
            continue
        vistos.add(id_pub)
        if not disp.get("activo"):
            nombre = disp.get("nombre") or f"Dispositivo {id_pub}"
            alertas.append({
                "titulo": "Dispositivo inactivo",
                "detalle": f"{nombre} · ID {id_pub}",
                "nivel": "Alta",
                "clase": "danger",
            })

    return alertas


def resumen_general_vista():
    rol = session.get("rol")
    consumo = _comunicar_seguro("consumo_info_disp", {"solo_ultimo": True, "limite": 100})
    lecturas = consumo.get("datos", []) if isinstance(consumo, dict) else []

    if rol == "master":
        dispositivos = _comunicar_seguro("dispositivos") or []
        usuarios = _comunicar_seguro("usuarios") or []
        admins = _comunicar_seguro("administradores", {"limite": 100}) or []
        cuentas_titulo = "Cuentas registradas"
        cuentas_total = len(usuarios) + len(admins)
        cuentas_subtitulo = f"{len(usuarios)} usuarios · {len(admins)} administradores"
        disp_subtitulo = "Total en el sistema"
    elif rol == "administrador":
        dispositivos = _comunicar_seguro("dispositivos_por_admin", {"id_pub_administrador": session.get("id_pub")}) or []
        ids_propios = {d.get("id_pub") for d in dispositivos}
        lecturas = [l for l in lecturas if l.get("id_pub_dispositivo") in ids_propios]
        usuarios = _comunicar_seguro("usuarios") or []
        cuentas_titulo = "Cuentas registradas"
        cuentas_total = len(usuarios)
        cuentas_subtitulo = "Usuarios registrados"
        disp_subtitulo = "Dispositivos administrados"
    else:
        dispositivos = [
            {
                "id_pub": l.get("id_pub_dispositivo"),
                "nombre": l.get("nombre"),
                "tipo_disp": l.get("tipo_disp"),
                "activo": l.get("activo"),
            }
            for l in lecturas
        ]
        cuentas_titulo = "Lecturas recientes"
        cuentas_total = len(lecturas)
        cuentas_subtitulo = "Sensores con datos en MongoDB"
        disp_subtitulo = "Dispositivos asignados con lectura"

    total_disp = len(dispositivos)
    activos = sum(1 for d in dispositivos if d.get("activo"))
    inactivos = total_disp - activos
    porcentaje = round((activos * 100) / total_disp) if total_disp > 0 else 0
    alertas = _evaluar_alertas_reales(dispositivos, lecturas)

    return {
        "total_dispositivos": f"{total_disp:02d}",
        "dispositivos_activos": f"{activos:02d}",
        "dispositivos_inactivos": f"{inactivos:02d}",
        "porcentaje_activos": porcentaje,
        "disp_subtitulo": disp_subtitulo,
        "alertas_total": f"{len(alertas):02d}",
        "alertas_lista": alertas[:5],
        "cuentas_titulo": cuentas_titulo,
        "cuentas_total": f"{cuentas_total:02d}",
        "cuentas_subtitulo": cuentas_subtitulo,
    }


@app.get("/api/mis-dispositivos")
@requiere("usuario")
def mis_dispositivos():
    # Consume POST /api/usuarios/dispositivos/ (acción cifrada dispositivos_usuario):
    # los dispositivos asignados al usuario, tengan o no lecturas.
    return jsonify([{"id": d.get("id_pub_dispositivo"), "nombre": d.get("nombre") or "—",
                     "tipo": d.get("tipo_disp") or "—",
                     "estado": "activo" if d.get("activo") else "inactivo"}
                    for d in llamar("mis_dispositivos")])


@app.get("/api/resumen-general")
@requiere(*TODOS)
def api_resumen_general():
    return jsonify(resumen_general_vista())


# Páginas

@app.get("/master")
@requiere("master")
def panel_maestro():
    return render_template("vistaResumenGeneral/master.html", resumen=resumen_general_vista())


@app.get("/master/administradores")
@requiere("master")
def gestion_administradores():
    return render_template("vistaRegistros/registrosAdministradores.html")


@app.get("/master/usuarios")
@requiere("master")
def gestion_usuarios():
    return render_template("vistaRegistros/registrosUsuarios.html")


@app.get("/master/dispositivos")
@requiere("master")
def gestion_dispositivos():
    return render_template("vistaRegistros/registrosDispositivos.html")


@app.get("/master/aplicaciones")
@requiere("master")
def gestion_aplicaciones():
    return render_template("vistaRegistros/registrosAplicaciones.html")


@app.get("/admin")
@requiere("administrador")
def panel_administrador():
    return render_template("vistaResumenGeneral/admin.html", resumen=resumen_general_vista())


@app.get("/admin/usuarios")
@requiere("administrador")
def administracion_usuarios():
    return render_template("vistaRegistros/registrosUsuarios.html")


@app.get("/admin/dispositivos")
@requiere("administrador")
def administracion_dispositivos():
    return render_template("vistaRegistros/registrosDispositivos.html")


@app.get("/usuario")
@requiere("usuario")
def panel_usuario():
    return render_template("vistaResumenGeneral/usuario.html", resumen=resumen_general_vista())


@app.get("/usuario/dispositivos")
@requiere("usuario")
def vista_mis_dispositivos():
    # Solo la tabla de dispositivos asignados (datos: GET /api/mis-dispositivos).
    return render_template("vistaDispositivos/misDispositivos.html")


@app.get("/perfil")
@requiere(*TODOS)
def perfil():
    return render_template("vistaPerfil/perfil.html")


from login_procesos import crear_blueprint_personas  # noqa: E402
from procesos_mediciones import crear_blueprint_mediciones  # noqa: E402
from procesos_dispositivo import crear_blueprint_dispositivo  # noqa: E402

app.register_blueprint(crear_blueprint_personas())
app.register_blueprint(crear_blueprint_mediciones())
app.register_blueprint(crear_blueprint_dispositivo())


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("FLASK_PORT", "5000")), debug=False)
