from flask import Blueprint, current_app, jsonify, request
from sqlglot.errors import ParseError, SqlglotError

from aplicacion.servicios.analizador import analizar_consulta

rutas_api = Blueprint("api", __name__)


@rutas_api.get("/estado")
def estado():
    """Comprueba la disponibilidad del servidor."""

    return jsonify(
        {
            "correcto": True,
            "aplicacion": "Inspector SQL",
            "version": current_app.config["VERSION"],
        }
    )


@rutas_api.post("/analizar")
def analizar():
    """Recibe una consulta SQL y devuelve su análisis."""

    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        return jsonify(
            {
                "correcto": False,
                "error": "La petición debe contener un objeto JSON.",
            }
        ), 400

    consulta = datos.get("consulta")

    dialecto = datos.get(
        "dialecto",
        current_app.config["DIALECTO_PREDETERMINADO"],
    )

    if not isinstance(consulta, str) or not consulta.strip():
        return jsonify(
            {
                "correcto": False,
                "error": "Introduce una consulta SQL.",
            }
        ), 400

    if len(consulta) > current_app.config["LONGITUD_MAXIMA_CONSULTA"]:
        return jsonify(
            {
                "correcto": False,
                "error": "La consulta supera la longitud máxima permitida.",
            }
        ), 400

    if dialecto not in current_app.config["DIALECTOS_ADMITIDOS"]:
        return jsonify(
            {
                "correcto": False,
                "error": "El dialecto seleccionado no está admitido.",
            }
        ), 400

    try:
        resultado = analizar_consulta(consulta, dialecto)

        return jsonify(
            {
                "correcto": True,
                "resultado": resultado,
            }
        )

    except ValueError as error:
        return jsonify(
            {
                "correcto": False,
                "error": str(error),
            }
        ), 400

    except ParseError as error:
        # SQLGlot devuelve la posición de fin del token que provocó el error.
        datos_error = error.errors[0] if error.errors else {}
        linea = datos_error.get("line")
        columna = datos_error.get("col")
        token = datos_error.get("highlight") or ""

        ubicacion = None
        if isinstance(linea, int) and isinstance(columna, int) and linea > 0 and columna > 0:
            ubicacion = {
                "linea": linea,
                "columna": columna,
                "longitud": max(1, len(token)) if "\n" not in token else 1,
            }

        return jsonify(
            {
                "correcto": False,
                "error": (
                    "No se ha podido interpretar la consulta. "
                    "Comprueba su sintaxis y el dialecto seleccionado."
                ),
                "ubicacion": ubicacion,
            }
        ), 400

    except SqlglotError:
        return jsonify(
            {
                "correcto": False,
                "error": (
                    "No se ha podido interpretar la consulta. "
                    "Comprueba su sintaxis y el dialecto seleccionado."
                ),
            }
        ), 400
