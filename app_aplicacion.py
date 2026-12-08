"""Arranca el front autenticado como APLICACIÓN registrada.

    python app_aplicacion.py      (en lugar de: python app.py)

Flujo:
1. Antes de la primera vista, el navegador pasa por la pantalla /aplicacion/login, que
   muestra cómo el mini backend inicia sesión como la aplicación APLICACION_ID (reto +
   codigo_verificacion nuevo). Si el backend no la acepta, no se muestra ninguna vista
   ni se atiende la API.
2. La sesión de aplicación (240 min por defecto) se vigila cada APLICACION_VERIFICAR_SEGUNDOS
   (30 s por defecto): se renueva antes de vencer y, si el backend la invalida antes de
   tiempo, se obtiene una nueva en cuanto se detecta (ver vigilar_sesion_aplicacion).
3. Los logins de personas (usuario, administrador, petición máster) están en
   login_procesos.py y los registra app.py.
4. GET /api/aplicacion/estado muestra si la sesión de aplicación está activa, cuántas veces
   se renovó y los últimos eventos.
"""
import logging
import os

from flask import jsonify, redirect, request, url_for

from app import app
from cliente_backend.cliente_iot.aplicacion import AlmacenAplicacion, SesionAplicacion
from login_procesos import crear_blueprint_aplicacion

sesion_aplicacion = SesionAplicacion()
sesion_aplicacion.iniciada = False  # True después del primer login correcto en /aplicacion/login
app.extensions['sesion_aplicacion'] = sesion_aplicacion
app.register_blueprint(crear_blueprint_aplicacion())

# Rutas que se atienden aunque la aplicación aún no tenga sesión.
SIN_SESION_APLICACION = {
    'static',
    'estado_aplicacion',
    'login_aplicacion.vista',
    'login_aplicacion.proceso',
}


@app.get('/api/aplicacion/estado')
def estado_aplicacion():
    sesion_aplicacion = app.extensions['sesion_aplicacion']
    estado = sesion_aplicacion.estado()
    estado['renovaciones'] = getattr(sesion_aplicacion, 'renovaciones', 0)
    estado['eventos'] = list(getattr(sesion_aplicacion, 'eventos', []))
    return jsonify(estado)


@app.before_request
def exigir_sesion_aplicacion():
    sesion_aplicacion = app.extensions['sesion_aplicacion']
    if request.endpoint is None or request.endpoint in SIN_SESION_APLICACION:
        return None
    if sesion_aplicacion.vigente():
        return None
    # Ya hubo un login de aplicación y la sesión venció: se renueva sin intervención.
    if sesion_aplicacion.iniciada:
        ok, detalle = sesion_aplicacion.asegurar()
        if ok:
            return None
    else:
        detalle = 'La aplicación todavía no inicia sesión en el backend.'
    # Primera vista (o renovación fallida): pasar por la pantalla de login de aplicación.
    if request.method == 'GET' and not request.path.startswith('/api/'):
        return redirect(url_for('login_aplicacion.vista', siguiente=request.path))
    return jsonify({'detail': f'La aplicación no tiene sesión: {detalle}'}), 503


def revisar_configuracion():
    """Avisa al arrancar si falta APLICACION_ID o la identidad local de la aplicación."""
    try:
        sesion_aplicacion._identidad()
        return None
    except ValueError as error:
        carpeta = AlmacenAplicacion().carpeta
        return f'{error} (se buscó en {carpeta})'


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(message)s', datefmt='%H:%M:%S')
    aviso = revisar_configuracion()
    if aviso:
        print(f'AVISO: {aviso}')
    puerto = int(os.getenv('FLASK_PORT', '5000'))
    print(f'Abre http://127.0.0.1:{puerto}/ : antes de la primera vista se mostrará el login de '
          f'aplicación en /aplicacion/login.')
    app.run(host='127.0.0.1', port=puerto, debug=False)
