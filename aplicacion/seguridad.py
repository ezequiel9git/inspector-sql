"""Cabeceras de protección y respuestas HTTP coherentes para la API local."""

from flask import current_app
from werkzeug.exceptions import HTTPException

from aplicacion.internacionalizacion import es_peticion_api, traducir

ERRORES_HTTP = {
    400: "La petición HTTP no es válida.",
    404: "La ruta solicitada no existe.",
    405: "El método HTTP no está permitido en esta ruta.",
    413: "La petición supera el tamaño máximo permitido.",
    500: "Se ha producido un error interno.",
}

# CodeMirror y el grafo requieren estilos dinámicos; los scripts son locales.
POLITICA_CONTENIDOS = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; connect-src 'self'; font-src 'self'; "
    "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
)


def configurar_respuestas(aplicacion):
    @aplicacion.after_request
    def proteger_respuesta(respuesta):
        respuesta.headers["Content-Security-Policy"] = POLITICA_CONTENIDOS
        respuesta.headers["X-Content-Type-Options"] = "nosniff"
        respuesta.headers["X-Frame-Options"] = "DENY"
        respuesta.headers["Referrer-Policy"] = "no-referrer"
        if es_peticion_api():
            respuesta.headers["Cache-Control"] = "no-store"
        return respuesta

    @aplicacion.errorhandler(HTTPException)
    def responder_error(error):
        # Mantener código HTTP y cabeceras originales (por ejemplo, Allow en 405).
        respuesta = error.get_response()
        if es_peticion_api():
            mensaje = ERRORES_HTTP.get(error.code, "La petición HTTP no es válida.")
            respuesta.set_data(
                current_app.json.dumps({"correcto": False, "error": traducir(mensaje)})
            )
            respuesta.mimetype = "application/json"
        return respuesta
