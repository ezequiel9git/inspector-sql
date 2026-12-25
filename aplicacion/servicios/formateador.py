"""Formateo conservador: trabaja sobre el texto, no sobre SQL regenerado."""

import re
from dataclasses import dataclass

import sqlglot
from sqlglot import Dialect, exp

# Solo cambiamos la caja de palabras reservadas inequívocas del tokenizador.
PALABRAS = frozenset(
    """
    SELECT WITH RECURSIVE DISTINCT ALL FROM WHERE GROUP_BY HAVING ORDER_BY
    LIMIT OFFSET FETCH FIRST NEXT ROW ROWS ONLY UNION INTERSECT EXCEPT MINUS
    JOIN LEFT RIGHT FULL INNER OUTER CROSS NATURAL LATERAL ON USING ALIAS
    AND OR NOT IN IS NULL TRUE FALSE BETWEEN LIKE ILIKE EXISTS ASC DESC
    NULLS FIRST LAST CASE WHEN THEN ELSE END OVER PARTITION_BY WINDOW
    TOP QUALIFY CONNECT_BY START_WITH PRIOR WITHIN_GROUP FOR
    """.split()
)
CLAUSULAS = frozenset(
    """
    FROM WHERE GROUP_BY HAVING ORDER_BY LIMIT OFFSET FETCH QUALIFY WINDOW
    CONNECT_BY START_WITH UNION INTERSECT EXCEPT MINUS
    """.split()
)
UNIONES = frozenset("JOIN LEFT RIGHT FULL INNER OUTER CROSS NATURAL".split())
LISTAS = frozenset("SELECT GROUP_BY ORDER_BY WITH FROM".split())
FILTROS = frozenset("WHERE HAVING ON QUALIFY".split())
OPERADORES = frozenset("EQ NEQ GT GTE LT LTE PLUS STAR SLASH MOD DPIPE".split())


@dataclass
class Bloque:
    """Contexto de un SELECT, o de un paréntesis que no contiene una consulta."""

    nivel: int
    consulta: bool
    clausula: str = ""
    entre: bool = False


def _nombre(token):
    return token.token_type.name


def _caja(token, literal, palabras):
    if (
        _nombre(token) in PALABRAS
        and palabras != "original"
        and re.fullmatch(r"[a-zA-Z]+(?:\s+[a-zA-Z]+)*", literal)
        and literal.upper().split() == token.text.upper().split()
    ):
        return literal.upper() if palabras == "mayusculas" else literal.lower()
    return literal


def _saltos_y_espacios(tokens, sql, indentacion, palabras, columnas):
    """Genera texto sin mover ningún token ni modificar los huecos con comentarios."""
    partes = []
    bloques = [Bloque(0, True)]
    fin = 0

    for indice, token in enumerate(tokens):
        actual = _nombre(token)
        anterior = _nombre(tokens[indice - 1]) if indice else ""
        siguiente = _nombre(tokens[indice + 1]) if indice + 1 < len(tokens) else ""
        bloque = bloques[-1]
        nivel = bloque.nivel
        salto = False
        espacio = None

        if actual == "R_PAREN" and len(bloques) > 1:
            cerrado = bloques.pop()
            bloque = bloques[-1]
            nivel = cerrado.nivel - 1 if cerrado.consulta else bloque.nivel
            salto = cerrado.consulta
            espacio = ""

        elif bloque.consulta:
            if actual in {"SELECT", "WITH"}:
                # Cada bloque SELECT comienza en una línea propia.
                salto = indice > 0
                bloque.clausula = actual
            elif actual in CLAUSULAS:
                salto = True
                bloque.clausula = actual
                bloque.entre = False
            elif actual in UNIONES:
                salto = anterior not in UNIONES
                bloque.clausula = "JOIN"
            elif actual == "ON":
                salto = True
                nivel += 1
                bloque.clausula = "ON"
                bloque.entre = False
            elif actual == "AND" and bloque.entre:
                bloque.entre = False
            elif actual in {"AND", "OR"} and bloque.clausula in FILTROS:
                salto = True
                nivel += 1
            elif anterior == "COMMA" and bloque.clausula in LISTAS:
                salto = bloque.clausula == "WITH" or columnas
                nivel += int(bloque.clausula != "WITH")
                espacio = " "
            elif anterior in {"GROUP_BY", "ORDER_BY"} and columnas:
                salto = True
                nivel += 1
            elif bloque.clausula == "SELECT" and columnas:
                # Mantener DISTINCT / ALL / los hints junto a SELECT.
                if anterior in {"SELECT", "DISTINCT", "ALL", "HINT"} and actual not in {
                    "DISTINCT",
                    "ALL",
                    "HINT",
                    "TOP",
                }:
                    salto = True
                    nivel += 1

            if actual == "BETWEEN":
                bloque.entre = True

        # No se separan ni se unen operadores o delimitadores especiales.
        # Los espacios originales ambiguos se conservan; las comas y comparaciones,
        # en cambio, admiten un espaciado explícito.
        if espacio is None:
            if anterior == "COMMA":
                espacio = " "
            elif actual == "L_PAREN" and anterior in {"ALIAS", "IN", "EXISTS", "OVER", "USING"}:
                espacio = " "
            elif actual in OPERADORES or anterior in OPERADORES:
                # '*' como proyección, multiplicación o comodín de una tabla.
                if actual == "STAR" and anterior in {"DOT", "L_PAREN"}:
                    espacio = ""
                elif anterior == "STAR" and actual in {"R_PAREN", "COMMA", "DOT", "SEMICOLON"}:
                    espacio = ""
                else:
                    espacio = " "
            elif actual in {"COMMA", "SEMICOLON", "R_PAREN"}:
                espacio = ""

        hueco = sql[fin : token.start]
        if hueco.strip():
            # Incluye comentarios ordinarios y comentarios de línea (incluido su salto).
            separador = hueco
        elif indice == 0:
            separador = ""
        elif salto:
            separador = "\n" + " " * (indentacion * min(max(nivel, 0), 24))
        elif espacio is not None:
            separador = espacio
        elif "\n" in hueco or "\r" in hueco:
            # Algunos dialectos admiten literales adyacentes separados por un salto.
            # No eliminamos saltos preexistentes en separadores no clasificados.
            separador = hueco
        else:
            separador = " " if hueco else ""

        literal = sql[token.start : token.end + 1]
        partes.extend((separador, _caja(token, literal, palabras)))
        fin = token.end + 1

        if actual == "L_PAREN":
            es_consulta = siguiente in {"SELECT", "WITH"}
            nivel_padre = bloque.nivel + int(
                bloque.consulta and bloque.clausula == "SELECT" and columnas
            )
            bloques.append(Bloque(nivel_padre + int(es_consulta), es_consulta))

    resto = sql[fin:]
    if resto.strip():
        partes.append(resto)
    return "".join(partes)


def _firma_tokens(tokens, sql, palabras):
    """Conserva las grafías originales, incluyendo literales, hints y comentarios."""
    firma = []
    fin = 0
    for token in tokens:
        hueco = sql[fin : token.start]
        firma.append(
            (
                _nombre(token),
                _caja(token, sql[token.start : token.end + 1], palabras),
                hueco if hueco.strip() else "",
            )
        )
        fin = token.end + 1
    resto = sql[fin:]
    return firma, resto if resto.strip() else ""


def _consulta_unica(sql, dialecto):
    # SQLGlot representa los comentarios posteriores al punto y coma como
    # nodos Semicolon independientes; no son sentencias ejecutables.
    sentencias = [
        s
        for s in sqlglot.parse(sql, read=dialecto)
        if s is not None and not isinstance(s, exp.Semicolon)
    ]
    if len(sentencias) != 1:
        raise ValueError("Introduce una única consulta SQL.")
    if not isinstance(sentencias[0], (exp.Select, exp.SetOperation)):
        raise ValueError("Esta versión únicamente admite consultas SELECT.")
    return sentencias[0]


def formatear_consulta(
    consulta: str,
    dialecto: str,
    indentacion: int = 4,
    palabras: str = "mayusculas",
    columnas: bool = True,
) -> dict:
    """Formatea una consulta SELECT y comprueba su equivalencia léxica y sintáctica."""
    if type(indentacion) is not int or indentacion not in (2, 4, 8):
        raise ValueError("La indentación debe ser de 2, 4 u 8 espacios.")
    if palabras not in ("mayusculas", "minusculas", "original"):
        raise ValueError("La opción de palabras reservadas no es válida.")
    if type(columnas) is not bool:
        raise ValueError("La opción de listas debe ser un valor booleano.")

    arbol_original = _consulta_unica(consulta, dialecto)
    tokenizador = Dialect.get_or_raise(dialecto)
    tokens = tokenizador.tokenize(consulta)
    resultado = _saltos_y_espacios(tokens, consulta, indentacion, palabras, columnas)
    # No devolver resultados que excedan la capacidad del editor de salida.
    if len(resultado.encode("utf-16-le")) // 2 > 250_000:
        raise ValueError("El resultado es demasiado largo. Reduce la consulta o la indentación.")

    try:
        tokens_resultado = tokenizador.tokenize(resultado)
        arbol_resultado = _consulta_unica(resultado, dialecto)
    except sqlglot.errors.SqlglotError as error:
        raise ValueError("No se pudo verificar un formato seguro para esta consulta.") from error

    if (
        _firma_tokens(tokens, consulta, palabras)
        != _firma_tokens(tokens_resultado, resultado, palabras)
        or arbol_original != arbol_resultado
    ):
        raise ValueError("No se pudo verificar un formato seguro para esta consulta.")

    return {
        "consulta_formateada": resultado,
        "cambios": resultado != consulta,
        "lineas_original": consulta.count("\n") + 1,
        "lineas_resultado": resultado.count("\n") + 1,
        "caracteres_original": len(consulta),
        "caracteres_resultado": len(resultado),
    }
