"""Catálogo de los endpoints del BACKEND GENERAL (FastAPI) que consume el frontend.

Es el único lugar donde están escritas las rutas del backend. ClienteBackend (personas) y
SesionAplicacion (aplicación) consultan este catálogo antes de cada petición, y cada llamada
queda escrita en la terminal de Flask:

    → backend POST /api/administradores/perfil [perfil_administrador] 200

Estructura del backend (index.py registra cada router con el prefijo /api/<grupo>):

    /api/autenticacion/configuracion/      configuración del login (sin cifrar)
    /api/<grupo>/reto/                     reto de un solo uso (sin cifrar)
    /api/<grupo>/login/                    login cifrado con la llave de la identidad
    /api/<grupo>/<operación>               operación cifrada con la llave de sesión;
                                           la acción va fija en la ruta
    /api/comunicacion/                     canal cifrado general: cualquier acción

Las rutas por grupo y la ruta general reciben el MISMO paquete cifrado
({id_sesion, pl_c, iv}). La diferencia es que en una ruta por grupo el backend exige
que la acción cifrada sea la de esa ruta ("La acción no corresponde al endpoint.").

Regla del frontend: si el backend tiene un endpoint propio para la acción, se usa ese;
si no lo tiene (todavía), se usa /api/comunicacion/. Cuando el backend agregue una ruta
nueva, basta con agregar una línea en ENDPOINTS_ACCION (o en ENDPOINTS_USUARIO).

Rutas propias del USUARIO (/api/usuarios/perfil/..., /api/usuarios/dispositivos/...): el
backend las publicó con nombres de acción propios (perfil_usuario, contrasena_usuario...)
que traduce a sus acciones de siempre. Por eso esas entradas llevan, además de la ruta,
el nombre con el que viaja la acción dentro del paquete cifrado. Llevan "/" final: sin ella
FastAPI responde con una redirección.
"""

CONFIGURACION = "/api/autenticacion/configuracion/"
CANAL_GENERAL = "/api/comunicacion/"

# ------------------------------------------------------------------------------- Login por entidad
ENDPOINTS_LOGIN = {
    "usuario": {"reto": "/api/usuarios/reto/", "login": "/api/usuarios/login/"},
    "administrador": {"reto": "/api/administradores/reto/", "login": "/api/administradores/login/"},
    "aplicacion": {"reto": "/api/aplicaciones/reto/", "login": "/api/aplicaciones/login/"},
    "dispositivo": {"reto": "/api/dispositivos/reto/", "login": "/api/dispositivos/autenticar/"},
}

# --------------------------------------------------------------- Operaciones cifradas con ruta propia
# acción: (método, ruta, tipos de sesión que la usan por esta ruta; None = cualquiera)
# Las acciones de "la propia cuenta" (perfil, contraseña) solo tienen ruta propia para
# administradores; un usuario las sigue enviando por el canal general.
ENDPOINTS_ACCION = {
    # /api/sesiones
    "sesion_actual": ("POST", "/api/sesiones/actual", None),
    "salir": ("POST", "/api/sesiones/cerrar", None),
    # /api/administradores
    "perfil_administrador": ("POST", "/api/administradores/perfil", {"administrador"}),
    "actualizar_perfil": ("PATCH", "/api/administradores/perfil", {"administrador"}),
    "contrasena_inicial": ("POST", "/api/administradores/cambiar-contrasena", {"administrador"}),
    "cambiar_contrasena": ("POST", "/api/administradores/perfil/contrasena", {"administrador"}),
    "administradores": ("POST", "/api/administradores/listar_administradores", None),
    "administrador_por_correo": ("POST", "/api/administradores/por-correo", None),
    "registrar_administrador": ("POST", "/api/administradores/registro/", None),
    "estado_administrador": ("PATCH", "/api/administradores/master/administradores/{id_pub}/activo", None),
    # /api/usuarios
    "usuario_por_correo": ("POST", "/api/usuarios/por-correo", None),
    "usuarios": ("POST", "/api/usuarios/listar_usuarios", None),
    "registrar_usuario": ("POST", "/api/usuarios/alta/", None),
    "estado_usuario": ("PATCH", "/api/usuarios/{id_pub}/activo", None),
    # /api/aplicaciones
    "registrar_aplicacion": ("POST", "/api/aplicaciones/registro/", None),
    # /api/dispositivos
    "registrar_dispositivo": ("POST", "/api/dispositivos/registro/", None),
    "dispositivo_por_id": ("POST", "/api/dispositivos/por-id", None),
    "dispositivos_por_admin": ("POST", "/api/dispositivos/por-administrador", None),
    # /api/instalacion
    "consultar_instalacion": ("POST", "/api/instalacion/", None),
    "actualizar_instalacion": ("PATCH", "/api/instalacion/", None),
    "actualizar_dispositivo": ("PATCH", "/api/dispositivos/{id_pub}", None),
    "estado_dispositivo": ("PATCH", "/api/dispositivos/{id_pub}/activo", None),
    # /api/registros-iot
    "registrar_lectura": ("POST", "/api/registros-iot/", None),
    "ultima_lectura": ("POST", "/api/registros-iot/ultimo", None),
    "historial_lecturas": ("POST", "/api/registros-iot/historial", None),
    "resumen_lecturas": ("POST", "/api/registros-iot/resumen", None),
    "alertas_lecturas": ("POST", "/api/registros-iot/alertas", None),
    "consumo_lecturas": ("POST", "/api/registros-iot/consumo", None),
}

# ------------------------------------------------- Operaciones con ruta propia SOLO para usuarios
# acción que usa el frontend: (método, ruta, acción que viaja en el paquete cifrado)
ENDPOINTS_USUARIO = {
    "perfil": ("POST", "/api/usuarios/perfil/", "perfil_usuario"),
    "actualizar_perfil_usuario": ("PATCH", "/api/usuarios/perfil/", "actualizar_perfil_usuario"),
    "cambiar_contrasena": ("POST", "/api/usuarios/perfil/contrasena/", "contrasena_usuario"),
    "eliminar_foto": ("DELETE", "/api/usuarios/perfil/foto/", "borrar_foto_usuario"),
    "sesion_actual": ("POST", "/api/usuarios/perfil/sesion/", "sesion_usuario"),
    "salir": ("POST", "/api/usuarios/perfil/sesion/cerrar/", "cerrar_sesion_usuario"),
    "consumo_info_disp": ("POST", "/api/usuarios/dispositivos/monitoreo/", "monitorear_dispositivos_usuario"),
}
# La foto del usuario va por PUT /api/usuarios/perfil/foto/ (acción cambiar_foto_usuario) con la
# imagen en Base64 dentro del JSON: la envía BackendService.subir_foto, no comunicar().
FOTO_USUARIO = ("PUT", "/api/usuarios/perfil/foto/", "cambiar_foto_usuario")
FOTO_GENERAL = ("POST", "/api/perfil/foto", "subir_foto")

# Acciones que el frontend usa y que el backend solo ofrece por el canal general.
# (Informativo: sirve para saber qué falta cuando el backend agregue rutas nuevas.)
SOLO_CANAL_GENERAL = (
    "dispositivos",               # listado completo (máster); el GET /api/dispositivos/ no va cifrado
    "obtener_foto",
    "consumo_info_disp",          # monitoreo de un administrador (el de usuario tiene ruta propia)
    "contrasena_inicial",         # contraseña provisional de un usuario
)


def destino(accion, tipo, datos=None):
    """(método, ruta, acción que viaja cifrada) para una acción de una sesión de `tipo`."""
    if tipo == "usuario" and accion in ENDPOINTS_USUARIO:
        return ENDPOINTS_USUARIO[accion]
    metodo, ruta = ruta_para(accion, tipo, datos)
    return metodo, ruta, accion


def ruta_para(accion, tipo, datos=None):
    """Devuelve (método, ruta) del backend para una acción cifrada de una sesión de `tipo`."""
    if tipo == "usuario" and accion in ENDPOINTS_USUARIO:
        return ENDPOINTS_USUARIO[accion][:2]
    entrada = ENDPOINTS_ACCION.get(accion)
    if entrada is None:
        return "POST", CANAL_GENERAL
    metodo, ruta, tipos = entrada
    if tipos is not None and tipo not in tipos:
        return "POST", CANAL_GENERAL
    if "{id_pub}" in ruta:
        id_pub = (datos or {}).get("id_pub")
        if not isinstance(id_pub, int) or isinstance(id_pub, bool):
            # Sin id_pub válido no se puede formar la ruta: el canal general lo rechazará
            # con su propio mensaje de validación.
            return "POST", CANAL_GENERAL
        ruta = ruta.format(id_pub=id_pub)
    return metodo, ruta
