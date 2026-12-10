"""Parte de Karen (front): el front se autentica como APLICACIÓN registrada y conserva esa sesión.

Archivo nuevo: no cambia cliente.py, protocolo.py ni almacen_llaves.py; solo los reutiliza.

Flujo (el mismo que verifica el backend en verificador_aplicaciones.verificar):
  1. Lee la identidad de la aplicación (id_pub + llave) del almacén local de aplicaciones.
  2. Pide /api/autenticacion/configuracion/ y, si el modo es reto, /api/aplicaciones/reto/.
  3. Genera un codigo_verificacion NUEVO y lo mete dentro del login cifrado (y firmado en modo HMAC).
  4. POST /api/aplicaciones/login/ -> el backend llama a verificar(id_aplicacion, codigo_verificacion);
     si es válido entrega una sesión de 4 horas cifrada con la llave de la aplicación.
  5. Las peticiones van cifradas con la llave de sesión a /api/comunicacion/ (las abre el módulo de Luis).
  6. Reintegración: si la sesión está por vencer o el backend responde 401, vuelve a iniciar sesión
     con un código nuevo (el backend lo verifica otra vez).

Configuración (.env del front):
  APLICACION_ID   id_pub de la aplicación que registró el máster.
  IOT_CLIENTE_DIR (opcional) carpeta del almacén; la identidad se busca en IOT_CLIENTE_DIR/aplicacion.
                  Sin ella se usa <front>/privado_aplicaciones_iot2 (copia de la carpeta del backend).
"""
import hashlib
import hashlib
import logging
import hmac
import json
import os
import secrets
import threading
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from .endpoints import CONFIGURACION, ENDPOINTS_LOGIN, ruta_para
from .almacen_llaves import AlmacenLlaves
from .cifrado import decodificar
from .protocolo import Protocolo

TIPO = 'aplicacion'
# Debe coincidir con seguridad/codigo_aplicacion.py del backend.
VERSION_CODIGO = 'IoT-Hogar/codigo-aplicacion/v2'


def generar_codigo(llave, id_aplicacion, ahora=None):
    """codigo_verificacion = "<emitido>.<firma>"; solo depende de la llave y la hora (el backend lo acepta 60 s)."""
    info = Protocolo.json([VERSION_CODIGO, Protocolo.servidor, int(id_aplicacion)])
    llave_codigo = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=info).derive(llave)
    emitido = int(time.time() if ahora is None else ahora)
    mensaje = Protocolo.json([int(id_aplicacion), emitido])
    return f'{emitido}.{hmac.digest(llave_codigo, mensaje, hashlib.sha256).hex()}'
registro = logging.getLogger('consumo_backend')
# Debe coincidir con seguridad/codigo_aplicacion.py del backend.
VERSION_CODIGO = 'IoT-Hogar/codigo-aplicacion/v1'


def generar_codigo(llave, id_aplicacion, ahora=None):
    """codigo_verificacion = "<emitido>.<nonce>.<firma>"; uno nuevo en cada login (el backend acepta cada nonce una vez)."""
    info = Protocolo.json([VERSION_CODIGO, Protocolo.servidor, int(id_aplicacion)])
    llave_codigo = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=info).derive(llave)
    emitido = int(time.time() if ahora is None else ahora)
    nonce = secrets.token_hex(16)
    mensaje = Protocolo.json([int(id_aplicacion), emitido, nonce])
    return f'{emitido}.{nonce}.{hmac.digest(llave_codigo, mensaje, hashlib.sha256).hex()}'


class ProtocoloAplicacion(Protocolo):
    """El protocolo del equipo con el tipo 'aplicacion' y su codigo_verificacion en el login."""
    tipos = Protocolo.tipos | {TIPO}

    @classmethod
    def login_aplicacion(cls, identidad, config, codigo_verificacion, reto=None):
        if config.get('servidor') != cls.servidor or config.get('version') != 3 or config.get('metodo') not in ('reto', 'hmac'):
            raise ValueError('Configuración de autenticación incompatible.')
        publico = identidad['id_cliente']
        llave = decodificar(identidad['llave'])
        modo = config['metodo']
        # Igual que Protocolo.login, pero sin contraseña y con el código dentro del contenido cifrado.
        datos = {'proposito': 'login', 'servidor': cls.servidor, 'id_cliente': publico, 'tipo': TIPO,
                 'metodo': modo, 'codigo_verificacion': codigo_verificacion}
        if modo == 'reto':
            if (not reto or reto['id_cliente'] != publico or reto['tipo'] != TIPO or
                    reto['servidor'] != cls.servidor or reto['expira'] <= time.time()):
                raise ValueError('El reto no corresponde a esta identidad.')
            datos['reto'] = reto
        else:
            datos.update(nonce=secrets.token_hex(32), emitida=int(time.time()), epoca=config['epoca'])
            datos['firma'] = cls.firma(llave, TIPO, datos)
        return cls.paquete(datos, llave, id_cliente=publico)


class AlmacenAplicacion(AlmacenLlaves):
    """Almacén local de la identidad de la aplicación (mismo formato que el del backend)."""

    def __init__(self):
        self.tipo = TIPO
        base = os.getenv('IOT_CLIENTE_DIR')
        raiz = Path(__file__).resolve().parents[2]
        self.carpeta = Path(base) / TIPO if base else raiz / 'privado_aplicaciones_iot2'


class SesionAplicacion:
    """Sesión del front como aplicación: inicia, se renueva sola y manda peticiones cifradas.

    Todos los métodos públicos devuelven (ok, resultado) como ClienteBackend.
    """
    MARGEN = 60          # renueva un minuto antes de que venza la sesión
    REINTENTO = 30       # segundos entre intentos si el backend no responde

    def __init__(self, id_aplicacion=None, direccion=None):
        self.id_aplicacion = str(id_aplicacion if id_aplicacion is not None else os.getenv('APLICACION_ID', '')).strip()
        self.direccion = (direccion or os.getenv('BACKEND_URL', 'http://127.0.0.1:8000')).rstrip('/')
        self.timeout = float(os.getenv('BACKEND_TIMEOUT', '20'))
        self._lock = threading.RLock()
        self._sesion = None
        self._hilo = None
        self.ultimo_error = None

    # --- HTTP ------------------------------------------------------------------------------------
    def _http(self, ruta, datos=None):
        """Devuelve (estado_http, cuerpo); conserva el código para distinguir el 401."""
        cuerpo = Protocolo.json(datos) if datos is not None else None
        req = Request(self.direccion + ruta, data=cuerpo, headers={'Content-Type': 'application/json'})
        try:
            with urlopen(req, timeout=self.timeout) as respuesta:
                return respuesta.status, json.load(respuesta)
        except HTTPError as error:
    # HTTP
    def _http(self, ruta, datos=None, metodo='POST'):
        """Devuelve (estado_http, cuerpo); conserva el código para distinguir el 401."""
        cuerpo = Protocolo.json(datos) if datos is not None else None
        metodo = metodo if cuerpo is not None else 'GET'
        req = Request(self.direccion + ruta, data=cuerpo, method=metodo,
                      headers={'Content-Type': 'application/json'})
        try:
            with urlopen(req, timeout=self.timeout) as respuesta:
                registro.info('→ backend %s %s [aplicación] %s', metodo, ruta, respuesta.status)
                return respuesta.status, json.load(respuesta)
        except HTTPError as error:
            registro.info('→ backend %s %s [aplicación] %s', metodo, ruta, error.code)
            try:
                detalle = json.load(error).get('detail')
            except (ValueError, AttributeError):
                detalle = None
            return error.code, detalle if isinstance(detalle, str) else 'El backend rechazó la solicitud.'

    # --- Sesión ----------------------------------------------------------------------------------
    # Sesión
    def _identidad(self):
        if not self.id_aplicacion:
            raise ValueError('Falta APLICACION_ID (id_pub de la aplicación registrada).')
        identidad = AlmacenAplicacion().cargar(self.id_aplicacion)
        if not identidad:
            raise ValueError('La identidad de esta aplicación no está en el almacén local.')
        return identidad

    def iniciar(self):
        """Login como aplicación con un codigo_verificacion nuevo. Sin código válido no hay sesión."""
        with self._lock:
            self._sesion = None
            try:
                identidad = self._identidad()
                estado, config = self._http('/api/autenticacion/configuracion/')
                estado, config = self._http(CONFIGURACION)
                if estado != 200:
                    return self._fallo(config)
                reto = None
                if config['metodo'] == 'reto':
                    estado, reto = self._http('/api/aplicaciones/reto/', {'id_cliente': identidad['id_cliente']})
                    estado, reto = self._http(ENDPOINTS_LOGIN[TIPO]['reto'], {'id_cliente': identidad['id_cliente']})
                    if estado != 200:
                        return self._fallo(reto)
                codigo = generar_codigo(decodificar(identidad['llave']), identidad['id_cliente'])
                paquete = ProtocoloAplicacion.login_aplicacion(identidad, config, codigo, reto)
                estado, respuesta = self._http('/api/aplicaciones/login/', paquete)
                estado, respuesta = self._http(ENDPOINTS_LOGIN[TIPO]['login'], paquete)
                if estado != 200:
                    return self._fallo(respuesta)
                self._sesion = ProtocoloAplicacion.descifrar_sesion(respuesta, identidad, TIPO)
                self.ultimo_error = None
                return True, self.estado()
            except (URLError, TimeoutError):
                return self._fallo('No se pudo comunicar con el backend.')
            except (ValueError, OSError, KeyError, TypeError, InvalidTag) as error:
                return self._fallo(str(error) or 'No se pudo preparar el login de la aplicación.')

    def _fallo(self, detalle):
        self._sesion = None
        self.ultimo_error = detalle
        return False, detalle

    def vigente(self):
        with self._lock:
            return self._sesion is not None and self._sesion['expira'] - self.MARGEN > time.time()

    def asegurar(self):
        """Reintegra si no hay sesión o está por vencer."""
        with self._lock:
            if self.vigente():
                return True, self.estado()
            return self.iniciar()

    def comunicar(self, accion, datos=None, _reintentar=True):
        """Petición cifrada con la sesión de la aplicación (POST /api/comunicacion/)."""
        with self._lock:
            ok, detalle = self.asegurar()
            if not ok:
                return False, detalle
            try:
                paquete, contador = ProtocoloAplicacion.construir_peticion(self._sesion, accion, datos)
                estado, respuesta = self._http('/api/comunicacion/', paquete)
                # Endpoint propio de la acción (p. ej. sesion_actual -> /api/sesiones/actual).
                metodo, ruta = ruta_para(accion, TIPO, datos)
                estado, respuesta = self._http(ruta, paquete, metodo)
                if estado == 401 and _reintentar:
                    # El backend cerró o venció la sesión: se reintegra (código nuevo) y repite una vez.
                    ok, detalle = self.iniciar()
                    return self.comunicar(accion, datos, False) if ok else (False, detalle)
                if estado != 200:
                    return False, respuesta
                salida = ProtocoloAplicacion.descifrar_respuesta(respuesta, self._sesion, contador)
                return salida['ok'], salida['resultado']
            except (URLError, TimeoutError):
                return False, 'No se pudo comunicar con el backend.'
            except (ValueError, KeyError, TypeError, InvalidTag):
                return False, 'Respuesta inválida del backend.'

    def estado(self):
        """Datos para mostrar/diagnosticar; nunca incluye llaves."""
        with self._lock:
            if self._sesion is None:
                return {'activa': False, 'id_aplicacion': self.id_aplicacion or None, 'error': self.ultimo_error}
            return {'activa': self.vigente(), 'id_aplicacion': self._sesion['id_cliente'],
                    'expira_en': max(0, int(self._sesion['expira'] - time.time()))}

    def mantener(self):
        """Hilo de fondo que renueva la sesión antes de que venzan las 4 horas."""
        if self._hilo and self._hilo.is_alive():
            return

        def ciclo():
            while True:
                ok, _ = self.asegurar()
                with self._lock:
                    espera = self._sesion['expira'] - self.MARGEN - time.time() if ok and self._sesion else self.REINTENTO
                time.sleep(max(self.REINTENTO, espera))

        self._hilo = threading.Thread(target=ciclo, name='sesion-aplicacion', daemon=True)
        self._hilo.start()
