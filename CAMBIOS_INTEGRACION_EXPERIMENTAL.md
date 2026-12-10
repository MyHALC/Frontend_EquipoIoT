# Cambios del frontend para el backend `ProyectoIoT-Experimental`

El backend no se modificó. El frontend solo consume sus endpoints; todo lo anterior se conserva.

## Reparaciones

| Archivo | Problema | Arreglo |
| --- | --- | --- |
| `app_aplicacion.py` | Tenía una versión vieja mezclada con la nueva y no compilaba (`return` fuera de función). | Queda la versión nueva: login de aplicación con la pantalla de pasos (`/aplicacion/login`), vigilancia y renovación de la sesión. |
| `cliente_backend/cliente_iot/aplicacion.py` | Líneas viejas y nuevas intercaladas (`IndentationError`) y dos versiones del código de verificación. | Queda la versión v2 (`emitido.firma`), la misma que valida `seguridad/codigo_aplicacion.py` del backend, y las rutas salen de `endpoints.py`. |
| `cliente_backend/cliente_iot/endpoints.py` | `dispositivos_por_admin` y `dispositivo_por_id` apuntaban a `/api/dispositivos/por-administrador` y `/por-id`, que no existen (el administrador veía vacía su lista). | Esas acciones van por `/api/comunicacion/`, que sí las acepta. |

## Funciones nuevas

| Punto evaluado | Pantalla | Endpoint del backend que se consume |
| --- | --- | --- |
| Asignar dispositivo a usuario | Registro de dispositivos → "Asignar a usuario (opcional)" | `POST /api/dispositivos/registro/` con `id_pub_usuario` |
| Alta de aplicaciones (máster) | Barra lateral → Aplicaciones (`/master/aplicaciones`) | `POST /api/aplicaciones/registro/` |
| Login de dispositivo | `/dispositivo` (enlace en el login de personas) | `/api/dispositivos/reto/` y `/api/dispositivos/autenticar/` |
| Reporte de datos del dispositivo | `/dispositivo` → Enviar reporte | `POST /api/dispositivos/lecturas/` |

Archivos nuevos: `procesos_dispositivo.py`, `esquemas_dispositivo.py`, `templates/dispositivo.html`,
`static/js/dispositivo.js`, `templates/vistaRegistros/registrosAplicaciones.html`, `static/js/aplicaciones.js`.

Notas:
- El backend solo permite asignar un dispositivo **al registrarlo**; no tiene un endpoint para reasignarlo.
- El backend no tiene un endpoint para listar aplicaciones; la pantalla muestra las que se registran en la sesión.
- La sesión del dispositivo usa su propia cookie (`iot_dispositivo`), así no se mezcla con la de una persona.

## Proyectos separados: carpeta de llaves compartida

El frontend y el backend son proyectos separados. El frontend (mini backend Flask) consume los
endpoints del backend por HTTP. Lo único que comparten es la **carpeta de llaves**: el backend
guarda ahí la llave de cada cuenta, dispositivo y aplicación que registra, y el frontend la lee
para iniciar sesión. Se indica con la misma ruta en el `.env` de los dos:

```
IOT_CLIENTE_DIR=C:\IoT\llaves
```

Dentro quedan `administrador/`, `usuario/`, `dispositivo/` y `aplicacion/`. No subirla a Git.

## Prueba completa (la de la diapositiva 3)

1. Backend (en su carpeta): `cd src` → `python index.py`.
2. Frontend (en su carpeta): `python app_aplicacion.py` → abrir `http://127.0.0.1:5000`.
3. **Aplicación:** se ve la pantalla con los pasos de su autenticación y continúa sola.
4. **Máster:** Usuarios → registrar a Ana. (Aplicaciones → se puede registrar una aplicación.)
5. **Administrador/máster:** Dispositivos → Registrar dispositivo → elegir a Ana en "Asignar a usuario".
   El mensaje muestra el **ID público** del dispositivo.
6. **Dispositivo:** cerrar sesión → "Iniciar sesión como dispositivo" → escribir ese ID → Enviar lectura.
7. **Usuario:** Ana inicia sesión → Monitoreo: ve solo su dispositivo con la lectura.
