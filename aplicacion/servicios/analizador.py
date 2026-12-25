from aplicacion.servicios.arbol_sintactico import construir_arbol
from aplicacion.servicios.consultas import interpretar_consulta
from aplicacion.servicios.estructura import analizar_estructura


def analizar_consulta(consulta: str, dialecto: str) -> dict:
    """Realiza el análisis estructural de una consulta de selección."""

    arbol = interpretar_consulta(consulta, dialecto)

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
