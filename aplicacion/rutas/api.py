from flask import Blueprint, current_app, jsonify, request
from sqlglot.errors import ParseError, SqlglotError

from aplicacion.servicios.analizador import analizar_consulta
from aplicacion.servicios.formateador import formatear_consulta

rutas_api = Blueprint("api", __name__)

ERROR_SINTAXIS = (
    "No se ha podido interpretar la consulta. Comprueba su sintaxis y el dialecto seleccionado."
)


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


def _recibir_consulta():
    """Valida la entrada común a las herramientas que reciben una consulta."""
    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        raise ValueError("La petición debe contener un objeto JSON.")

    consulta = datos.get("consulta")
    dialecto = datos.get("dialecto", current_app.config["DIALECTO_PREDETERMINADO"])

    if not isinstance(consulta, str) or not consulta.strip():
        raise ValueError("Introduce una consulta SQL.")

    if len(consulta) > current_app.config["LONGITUD_MAXIMA_CONSULTA"]:
        raise ValueError("La consulta supera la longitud máxima permitida.")

    if dialecto not in current_app.config["DIALECTOS_ADMITIDOS"]:
        raise ValueError("El dialecto seleccionado no está admitido.")

    return datos, consulta, dialecto


def _error_sintactico(error):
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

    return jsonify({"correcto": False, "error": ERROR_SINTAXIS, "ubicacion": ubicacion}), 400


def _error_simple(mensaje):
    return jsonify({"correcto": False, "error": mensaje}), 400


@rutas_api.post("/analizar")
def analizar():
    """Recibe una consulta SQL y devuelve su análisis."""
    try:
        _, consulta, dialecto = _recibir_consulta()
        resultado = analizar_consulta(consulta, dialecto)
        return jsonify({"correcto": True, "resultado": resultado})
    except ValueError as error:
        return _error_simple(str(error))
    except ParseError as error:
        return _error_sintactico(error)
    except SqlglotError:
        return _error_simple(ERROR_SINTAXIS)
    except RecursionError:
        return _error_simple("La consulta es demasiado compleja para analizarla.")


@rutas_api.post("/formatear")
def formatear():
    """Formatea una única consulta SELECT en el dialecto elegido, sin ejecutarla."""
    try:
        datos, consulta, dialecto = _recibir_consulta()
        opciones = datos.get("opciones", {})
        if not isinstance(opciones, dict):
            raise ValueError("Las opciones de formato deben contener un objeto JSON.")
        if opciones.keys() - {"indentacion", "palabras", "columnas"}:
            raise ValueError("Se ha recibido una opción de formato desconocida.")

        resultado = formatear_consulta(
            consulta,
            dialecto,
            indentacion=opciones.get("indentacion", 4),
            palabras=opciones.get("palabras", "mayusculas"),
            columnas=opciones.get("columnas", True),
        )
        return jsonify({"correcto": True, "resultado": resultado})
    except ValueError as error:
        return _error_simple(str(error))
    except ParseError as error:
        return _error_sintactico(error)
    except SqlglotError:
        return _error_simple(ERROR_SINTAXIS)
    except RecursionError:
        return _error_simple("La consulta es demasiado compleja para formatearla.")
