"""Adaptador del mini backend hacia el backend general.

No contiene SQL, modelos de negocio ni autenticación propia. Reutiliza el cliente
de protocolo entregado con el backend general.
"""
import hashlib
import json
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from cryptography.exceptions import InvalidTag

from cliente_backend.cliente_iot.cliente import ClienteBackend
from cliente_backend.cliente_iot.almacen_llaves import AlmacenLlaves
from cliente_backend.cliente_iot.protocolo import Protocolo


class BackendService:
    def __init__(self):
        self.cliente = ClienteBackend()
        self._lock = Lock()

    def tipo_identidad_local(self, alias):
        """Detecta una identidad previamente vinculada en el almacén local."""
        for tipo in ("administrador", "usuario"):
            if AlmacenLlaves(tipo).cargar(alias):
                return tipo
        return None

    def iniciar_sesion(self, alias, contrasena):
        tipo = self.tipo_identidad_local(alias)
        if not tipo:
            return False, "No existe una identidad local vinculada para este alias."
        ok, token = self.cliente.iniciar(tipo, alias, contrasena)
        if not ok:
            return False, token
        accion = "perfil_administrador" if tipo == "administrador" else "perfil"
        ok, perfil = self.cliente.comunicar(token, accion)
        if not ok:
            return False, perfil
        rol = "master" if tipo == "administrador" and perfil.get("es_master") else tipo
        return True, {"token": token, "perfil": perfil, "rol": rol}

    def comunicar(self, token, accion, datos=None):
        # El backend rechaza contadores atrasados; se serializan las peticiones cifradas
        # para que dos llamadas simultáneas no lleguen en desorden.
        with self._lock:
            return self.cliente.comunicar(token, accion, datos)

    def subir_foto(self, token, contenido):
        """Envía la foto al backend: POST /api/perfil/foto.

        La imagen va en el cuerpo (binario) y en el encabezado X-Peticion va una petición
        cifrada normal con la acción 'subir_foto' y el SHA-256 de la imagen, de modo que el
        backend solo la acepta si viene de esta sesión y no fue alterada.
        """
        with self._lock:
            try:
                identidad = AlmacenLlaves(token['tipo']).cargar(token['alias'])
                sesion = Protocolo.descifrar_sesion(token['inicio'], identidad, token['tipo'])
                datos = {'sha256': hashlib.sha256(contenido).hexdigest(), 'tamano': len(contenido)}
                paquete, contador = Protocolo.construir_peticion(sesion, 'subir_foto', datos)
                req = Request(self.cliente.direccion + '/api/perfil/foto', data=contenido, method='POST',
                              headers={'Content-Type': 'application/octet-stream',
                                       'X-Peticion': json.dumps(paquete, separators=(',', ':'))})
                try:
                    with urlopen(req, timeout=self.cliente.timeout) as respuesta:
                        cuerpo = json.load(respuesta)
                except HTTPError as error:
                    try:
                        detalle = json.load(error).get('detail')
                    except (ValueError, AttributeError):
                        detalle = None
                    return False, detalle if isinstance(detalle, str) else 'El backend no aceptó la imagen.'
                salida = Protocolo.descifrar_respuesta(cuerpo, sesion, contador)
                return salida['ok'], salida['resultado']
            except (URLError, TimeoutError):
                return False, 'No se pudo comunicar con el backend.'
            except (ValueError, OSError, KeyError, TypeError, InvalidTag):
                return False, 'Sesión inválida o vencida.'
