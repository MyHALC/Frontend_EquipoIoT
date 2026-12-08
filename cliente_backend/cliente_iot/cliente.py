import json
import logging
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from cryptography.exceptions import InvalidTag
from .almacen_llaves import AlmacenLlaves
from .endpoints import CONFIGURACION, ENDPOINTS_LOGIN, destino
from .protocolo import Protocolo

# Cada endpoint del backend que se consume queda escrito en la terminal de Flask.
registro = logging.getLogger('consumo_backend')


class ClienteBackend:
    """Consume los endpoints del backend general. Las rutas salen de endpoints.py."""

    def __init__(self, direccion=None):
        self.direccion = (direccion or os.getenv('BACKEND_URL', 'http://127.0.0.1:8000')).rstrip('/')
        # Margen para el envío del correo de bienvenida y la descarga de fotos.
        self.timeout = float(os.getenv('BACKEND_TIMEOUT', '20'))

    def peticion(self, ruta, datos=None, metodo='POST', etiqueta=None):
        """Consume un endpoint del backend: GET sin cuerpo, o POST/PATCH con cuerpo JSON."""
        cuerpo = Protocolo.json(datos) if datos is not None else None
        metodo = metodo if cuerpo is not None else 'GET'
        req = Request(self.direccion + ruta, data=cuerpo, method=metodo,
                      headers={'Content-Type': 'application/json'})
        nota = f' [{etiqueta}]' if etiqueta else ''
        try:
            with urlopen(req, timeout=self.timeout) as respuesta:
                registro.info('→ backend %s %s%s %s', metodo, ruta, nota, respuesta.status)
                return True, json.load(respuesta)
        except HTTPError as error:
            registro.info('→ backend %s %s%s %s', metodo, ruta, nota, error.code)
            try:
                detalle = json.load(error).get('detail')
                return False, detalle if isinstance(detalle, str) else 'Revisa los datos enviados.'
            except (ValueError, AttributeError):
                return False, 'El backend no aceptó la solicitud.'
        except (URLError, TimeoutError, ValueError):
            registro.info('→ backend %s %s%s sin respuesta', metodo, ruta, nota)
            return False, 'No se pudo comunicar con el backend.'

    def iniciar(self, tipo, alias, contrasena=None):
        try:
            identidad = AlmacenLlaves(tipo).cargar(alias)
            if not identidad:
                return False, 'Esta identidad no está vinculada a este cliente.'
            ok, config = self.peticion(CONFIGURACION, etiqueta='configuracion')
            if not ok:
                return False, config
            rutas = ENDPOINTS_LOGIN[tipo]          # p. ej. /api/administradores/reto/ y /login/
            reto = None
            if config['metodo'] == 'reto':
                ok, reto = self.peticion(rutas['reto'], {'id_cliente': identidad['id_cliente']}, etiqueta='reto')
                if not ok:
                    return False, reto
            paquete = Protocolo.login(identidad, tipo, config, contrasena, reto)
            ok, respuesta = self.peticion(rutas['login'], paquete, etiqueta='login')
            if not ok:
                return False, respuesta
            # Verifica la entrega recibida tras aprobarse la autenticación.
            Protocolo.descifrar_sesion(respuesta, identidad, tipo)
            # Devuelve la entrega cifrada para que el cliente la conserve.
            return True, {'inicio': respuesta, 'alias': alias, 'tipo': tipo}
        except (ValueError, OSError, KeyError, TypeError, InvalidTag):
            return False, 'No se pudo preparar la autenticación. Revisa la vinculación y la llave local.'

    def comunicar(self, token, accion, datos=None):
        try:
            # Reutiliza el almacén del cliente para abrir sus datos de sesión.
            identidad = AlmacenLlaves(token['tipo']).cargar(token['alias'])
            # Recupera ID, llave y vencimiento desde la entrega guardada.
            sesion = Protocolo.descifrar_sesion(token['inicio'], identidad, token['tipo'])
            # Endpoint propio de la acción si el backend lo tiene; si no, /api/comunicacion/.
            # En las rutas propias del usuario la acción viaja con el nombre que exige la ruta.
            metodo, ruta, accion_enviada = destino(accion, token['tipo'], datos)
            # Prepara la petición cifrada y conserva el contador para comprobar la respuesta.
            paquete, contador = Protocolo.construir_peticion(sesion, accion_enviada, datos)
            # Envía el paquete al endpoint correspondiente.
            ok, respuesta = self.peticion(ruta, paquete, metodo, etiqueta=accion_enviada)
            if not ok:
                return False, respuesta
            # Descifra el resultado y lo vincula con el mensaje enviado.
            salida = Protocolo.descifrar_respuesta(respuesta, sesion, contador)
            # Entrega al resto de la aplicación el resultado ya validado.
            if salida['ok'] and accion in ('actualizar_perfil', 'actualizar_perfil_usuario'):
                token['alias'] = salida['resultado']['correo']
            return salida['ok'], salida['resultado']
        except (ValueError, OSError, KeyError, TypeError, InvalidTag):
            return False, 'Sesión inválida o vencida.'
