from flask import Blueprint, current_app, jsonify, request
from sqlglot.errors import ParseError, SqlglotError

from aplicacion.internacionalizacion import traducir
from aplicacion.servicios.advertencias import inspeccionar_consulta
from aplicacion.servicios.analizador import analizar_consulta
from aplicacion.servicios.comparador import ErrorConsulta, comparar_consultas
from aplicacion.servicios.formateador import formatear_consulta
from aplicacion.servicios.jasperreports import inspeccionar_jasperreports
from aplicacion.servicios.relaciones import construir_relaciones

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


def _recibir_datos():
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        raise ValueError("La petición debe contener un objeto JSON.")
    dialecto = datos.get("dialecto", current_app.config["DIALECTO_PREDETERMINADO"])
    if dialecto not in current_app.config["DIALECTOS_ADMITIDOS"]:
        raise ValueError("El dialecto seleccionado no está admitido.")
    return datos, dialecto


def _validar_consulta(consulta):
    if not isinstance(consulta, str) or not consulta.strip():
        raise ValueError("Introduce una consulta SQL.")

    # Igual que maxlength del navegador y el editor: unidades UTF-16.
    try:
        longitud = len(consulta.encode("utf-16-le")) // 2
    except UnicodeEncodeError as error:
        raise ValueError("La consulta contiene caracteres Unicode no válidos.") from error

    if longitud > current_app.config["LONGITUD_MAXIMA_CONSULTA"]:
        raise ValueError("La consulta supera la longitud máxima permitida.")


def _recibir_consulta():
    datos, dialecto = _recibir_datos()
    consulta = datos.get("consulta")
    _validar_consulta(consulta)
    return datos, consulta, dialecto


def _error_sintactico(error, **extra):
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
        {"correcto": False, "error": traducir(ERROR_SINTAXIS), "ubicacion": ubicacion, **extra}
    ), 400


def _error_simple(mensaje, **extra):
    return jsonify({"correcto": False, "error": traducir(mensaje), **extra}), 400


@rutas_api.post("/analizar")
def analizar():
    """Recibe una consulta SQL y devuelve su análisis."""
    try:
        _, consulta, dialecto = _recibir_consulta()
        resultado = analizar_consulta(consulta, dialecto)
        # Solo etiquetas de presentación: no se traducen nombres, alias ni SQL.
        for grupo, campo in (
            ("fuentes", "tipo"),
            ("uniones", "tipo"),
            ("columnas", "referencia_exterior"),
            ("funciones", "tipo"),
            ("parametros", "tipo"),
        ):
            for registro in resultado["detalle"][grupo]:
                registro[campo] = traducir(registro[campo])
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


@rutas_api.post("/comparar")
def comparar():
    """Compara dos consultas SELECT del mismo dialecto."""
    try:
        datos, dialecto = _recibir_datos()
        for lado in ("a", "b"):
            try:
                _validar_consulta(datos.get(f"consulta_{lado}"))
            except ValueError as error:
                return _error_simple(str(error), consulta=lado)
        resultado = comparar_consultas(datos["consulta_a"], datos["consulta_b"], dialecto)
        return jsonify({"correcto": True, "resultado": resultado})
    except ErrorConsulta as error:
        causa = error.causa
        if isinstance(causa, ParseError):
            return _error_sintactico(causa, consulta=error.consulta)
        if isinstance(causa, SqlglotError):
            return _error_simple(ERROR_SINTAXIS, consulta=error.consulta)
        if isinstance(causa, RecursionError):
            return _error_simple("La consulta es demasiado compleja.", consulta=error.consulta)
        return _error_simple(str(causa), consulta=error.consulta)
    except ValueError as error:
        return _error_simple(str(error))
    except SqlglotError:
        return _error_simple("No se pudo completar la comparación estructural.")
    except RecursionError:
        return _error_simple("Las consultas son demasiado complejas para compararlas.")


@rutas_api.post("/advertencias")
def advertencias():
    """Revisa una consulta con las reglas de análisis estático."""
    try:
        _, consulta, dialecto = _recibir_consulta()
        resultado = inspeccionar_consulta(consulta, dialecto)
        return jsonify({"correcto": True, "resultado": resultado})
    except ValueError as error:
        return _error_simple(str(error))
    except ParseError as error:
        return _error_sintactico(error)
    except SqlglotError:
        return _error_simple(ERROR_SINTAXIS)
    except RecursionError:
        return _error_simple("La consulta es demasiado compleja para revisar sus advertencias.")


@rutas_api.post("/relaciones")
def relaciones():
    """Construye el grafo de fuentes y relaciones de una consulta."""
    try:
        _, consulta, dialecto = _recibir_consulta()
        resultado = construir_relaciones(consulta, dialecto)
        return jsonify({"correcto": True, "resultado": resultado})
    except ValueError as error:
        return _error_simple(str(error))
    except ParseError as error:
        return _error_sintactico(error)
    except SqlglotError:
        return _error_simple("No se pudieron identificar las relaciones de la consulta.")
    except RecursionError:
        return _error_simple("La consulta es demasiado compleja para representar sus relaciones.")


@rutas_api.post("/jasperreports")
def jasperreports():
    """Identifica expresiones JasperReports y su estructura SQL representable."""
    try:
        _, consulta, dialecto = _recibir_consulta()
        resultado = inspeccionar_jasperreports(consulta, dialecto)
        return jsonify({"correcto": True, "resultado": resultado})
    except ValueError as error:
        return _error_simple(str(error))
    except SqlglotError:
        return _error_simple("No se pudo inspeccionar la consulta JasperReports.")
    except RecursionError:
        return _error_simple("La consulta es demasiado compleja para inspeccionarla.")
