"""Entrada SQL común a las herramientas que trabajan con consultas."""

import sqlglot
from sqlglot import exp


def interpretar_consulta(consulta: str, dialecto: str) -> exp.Expression:
    """Interpreta una sola consulta de selección; no ejecuta ninguna sentencia."""
    # Los comentarios posteriores al punto y coma pueden ser nodos Semicolon.
    sentencias = [
        sentencia
        for sentencia in sqlglot.parse(consulta, read=dialecto)
        if sentencia is not None and not isinstance(sentencia, exp.Semicolon)
    ]
    if len(sentencias) != 1:
        raise ValueError("Introduce una única consulta SQL.")
    if not isinstance(sentencias[0], (exp.Select, exp.SetOperation)):
        raise ValueError("Esta versión únicamente admite consultas SELECT.")
    # Un SELECT puede contener escritura en una CTE o una cláusula INTO.
    if any(isinstance(nodo, (exp.DML, exp.DDL, exp.Into)) for nodo in sentencias[0].walk()):
        raise ValueError("Esta versión únicamente admite consultas SELECT.")
    return sentencias[0]
