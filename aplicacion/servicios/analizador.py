import sqlglot
from sqlglot import exp

from aplicacion.servicios.arbol_sintactico import construir_arbol


def analizar_consulta(consulta: str, dialecto: str) -> dict:
    """Realiza un análisis estructural preliminar de una consulta SQL."""

    sentencias = [
        sentencia for sentencia in sqlglot.parse(consulta, read=dialecto) if sentencia is not None
    ]

    if len(sentencias) != 1:
        raise ValueError("Introduce una única consulta SQL.")

    arbol = sentencias[0]

    if not isinstance(arbol, exp.Select):
        raise ValueError("Esta versión únicamente admite consultas SELECT simples.")

    tablas = [
        {
            "nombre": tabla.name,
            "esquema": tabla.db,
            "alias": tabla.alias,
        }
        for tabla in arbol.find_all(exp.Table)
    ]

    columnas = [
        {
            "expresion": columna.sql(dialect=dialecto),
            "alias": columna.alias,
        }
        for columna in arbol.expressions
    ]

    uniones = list(arbol.find_all(exp.Join))
    subconsultas = list(arbol.find_all(exp.Subquery))

    return {
        "tipo": "SELECT",
        "dialecto": dialecto,
        "tablas": tablas,
        "columnas": columnas,
        "metricas": {
            "tablas": len(tablas),
            "columnas": len(columnas),
            "uniones": len(uniones),
            "subconsultas": len(subconsultas),
        },
        "consulta_formateada": arbol.sql(
            dialect=dialecto,
            pretty=True,
        ),
        "ast": construir_arbol(arbol),
    }
