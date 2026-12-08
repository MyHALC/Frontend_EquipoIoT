"""Arranca el front autenticado como APLICACIÓN (Karen) sin modificar app.py.

    python app_aplicacion.py      (en lugar de: python app.py)

1. Inicia sesión como la aplicación APLICACION_ID con un codigo_verificacion nuevo.
   Si el backend no lo verifica, el front no arranca.
2. Mantiene esa sesión (4 horas) y la renueva sola antes de que venza.
3. Agrega GET /api/aplicacion/estado para revisar si la sesión de aplicación está activa.
Todo lo demás es el mismo app.py del equipo.
"""
import os

from flask import jsonify, request

from app import app
from cliente_backend.cliente_iot.aplicacion import SesionAplicacion

sesion_aplicacion = SesionAplicacion()


@app.get('/api/aplicacion/estado')
def estado_aplicacion():
    return jsonify(sesion_aplicacion.estado())


@app.before_request
def exigir_sesion_aplicacion():
    if request.endpoint == 'estado_aplicacion':
        return None
    ok, detalle = sesion_aplicacion.asegurar()
    if not ok:
        return jsonify({'detail': f'La aplicación perdió su sesión: {detalle}'}), 503


def iniciar_aplicacion():
    ok, detalle = sesion_aplicacion.iniciar()
    if not ok:
        raise SystemExit(f'El backend no aceptó esta aplicación: {detalle}')
    sesion_aplicacion.mantener()
    return detalle


if __name__ == '__main__':
    estado = iniciar_aplicacion()
    print(f"Sesión de aplicación {estado['id_aplicacion']} activa por {estado['expira_en'] // 60} minutos.")
    app.run(host='127.0.0.1', port=int(os.getenv('FLASK_PORT', '5000')), debug=False)
