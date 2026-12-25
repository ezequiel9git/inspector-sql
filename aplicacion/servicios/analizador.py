import sqlglot
from sqlglot import exp

from aplicacion.servicios.arbol_sintactico import construir_arbol
from aplicacion.servicios.estructura import analizar_estructura


def analizar_consulta(consulta: str, dialecto: str) -> dict:
    """Realiza el análisis estructural de una consulta de selección."""

    sentencias = [
        sentencia
        for sentencia in sqlglot.parse(consulta, read=dialecto)
        if sentencia is not None and not isinstance(sentencia, exp.Semicolon)
    ]

    if len(sentencias) != 1:
        raise ValueError("Introduce una única consulta SQL.")

    arbol = sentencias[0]

    if not isinstance(arbol, (exp.Select, exp.SetOperation)):
        raise ValueError("Esta versión únicamente admite consultas SELECT.")

    estructura = analizar_estructura(arbol, dialecto)

    columnas = [
        {
            "expresion": columna.sql(dialect=dialecto),
            "alias": columna.alias,
        }
        for columna in arbol.selects
    ]

    return {
        "tipo": type(arbol).__name__.upper(),
        "dialecto": dialecto,
        "tablas": estructura["tablas"],
        "columnas": columnas,
        "metricas": {
            **estructura["metricas"],
            "columnas": len(columnas),
        },
        "consulta_formateada": arbol.sql(
            dialect=dialecto,
            pretty=True,
        ),
        "ast": construir_arbol(arbol),
        "detalle": estructura,
    }
