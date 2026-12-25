"""Inspección estática de consultas JasperReports; no ejecuta ni expande valores reales."""

import re
from bisect import bisect_right
from collections import Counter

import sqlglot
from sqlglot import Dialect, exp
from sqlglot.errors import SqlglotError

from aplicacion.internacionalizacion import traducir
from aplicacion.servicios.analizador import analizar_consulta
from aplicacion.servicios.consultas import interpretar_consulta

_MARCA = re.compile(r"\$P!\{|\$P\{|\$X\{")
_MAX_MARCAS = 500
_COMPARACIONES = {
    "EQUAL": "=",
    "NOTEQUAL": "<>",
    "LESS": "<",
    "LESS]": "<=",
    "GREATER": ">",
    "[GREATER": ">=",
}
_RANGOS = {"BETWEEN", "[BETWEEN", "BETWEEN]", "[BETWEEN]"}
_LISTAS = {"IN", "NOTIN"}
# Una columna sencilla, eventualmente calificada o delimitada. No se admiten
# expresiones SQL arbitrarias como argumento de columna de una función $X.
_IDENTIFICADOR = r'(?:[^\W\d][\w$#]*|"(?:[^"]|"")+"|`(?:[^`]|``)+`|\[(?:[^\]]|\]\])+\])'
_COLUMNA = re.compile(rf"{_IDENTIFICADOR}(?:\s*\.\s*{_IDENTIFICADOR}){{0,3}}\Z")


def _ubicacion(sql, indice):
    return {"linea": sql.count("\n", 0, indice) + 1, "columna": indice - sql.rfind("\n", 0, indice)}


def _marcas(sql):
    coincidencias = list(_MARCA.finditer(sql))
    if len(coincidencias) > _MAX_MARCAS:
        raise ValueError(
            traducir(
                "Se admiten hasta {maximo} expresiones JasperReports por consulta.",
                maximo=_MAX_MARCAS,
            )
        )
    resultado = []
    for i, marca in enumerate(coincidencias):
        limite = coincidencias[i + 1].start() if i + 1 < len(coincidencias) else len(sql)
        cierre = sql.find("}", marca.end(), limite)
        fin = cierre + 1 if cierre >= 0 else limite
        resultado.append(
            {
                "inicio": marca.start(),
                "fin": fin,
                "tipo": marca.group()[:-1],
                "texto": sql[marca.start() : fin],
                "contenido": sql[marca.end() : cierre if cierre >= 0 else fin],
                "cerrada": cierre >= 0,
                "ubicacion": _ubicacion(sql, marca.start()),
                "contexto": "sql",
                "parametros": [],
                "funcion": None,
                "representacion": None,
            }
        )
    return resultado


def _clasificar_contextos(sql, marcas, dialecto):
    """Usa el tokenizador del dialecto sobre una copia de igual longitud.

    Las marcas son texto en JasperReports, incluso si su posición SQL es dudosa.
    No se descartan: se informa de literales, comentarios y tokens adyacentes.
    """
    if not marcas:
        return
    partes = []
    fin = 0
    for marca in marcas:
        partes.append(sql[fin : marca["inicio"]])
        partes.append("".join(c if c in "\r\n" else "x" for c in marca["texto"]))
        fin = marca["fin"]
    partes.append(sql[fin:])
    try:
        tokens = Dialect.get_or_raise(dialecto).tokenize("".join(partes))
    except SqlglotError:
        for marca in marcas:
            marca["contexto"] = "indeterminado"
        return
    inicios = [t.start for t in tokens]
    for marca in marcas:
        indice = bisect_right(inicios, marca["inicio"]) - 1
        token = tokens[indice] if indice >= 0 else None
        if not token or token.end < marca["inicio"]:
            marca["contexto"] = "comentario"
        elif token.token_type.name.endswith("STRING") or token.token_type.name == "IDENTIFIER":
            marca["contexto"] = "literal_identificador"
        elif token.token_type.name in {"HINT", "COMMENT"}:
            marca["contexto"] = "comentario"
        elif token.start != marca["inicio"] or token.end >= marca["fin"]:
            marca["contexto"] = "adyacente"


def _nombre_valido(nombre):
    # No se comprueba la declaración JRXML; se conserva el nombre literal.
    return bool(nombre and nombre.strip() == nombre and not re.search(r"[{}\r\n]", nombre))


def _argumentos(contenido):
    separador = re.search(r"[,;|]", contenido)
    if separador is None:
        return [contenido.strip()]
    return [parte.strip() for parte in contenido.split(separador.group())]


def _columna_admitida(columna, dialecto):
    if not _COLUMNA.fullmatch(columna):
        return False
    try:
        arboles = sqlglot.parse(columna, read=dialecto)
    except SqlglotError:
        return False
    return (
        len(arboles) == 1
        and isinstance(arboles[0], exp.Column)
        and isinstance(arboles[0].this, exp.Identifier)
    )


def _interpretar_marca(marca, dialecto, reservar, diagnostico):
    """Registra parámetros y genera solo una representación simbólica de la marca."""
    if not marca["cerrada"] or "{" in marca["contenido"]:
        diagnostico("MARCA_INCOMPLETA", "error", "Expresión sin cierre válido.", marca)
        return
    contenido = marca["contenido"]
    if marca["tipo"] in {"$P", "$P!"}:
        # No se recorta: $P{ P } no equivale necesariamente a $P{P}.
        if not _nombre_valido(contenido):
            diagnostico("NOMBRE_INVALIDO", "error", "Revisa el nombre del parámetro.", marca)
            return
        marca["parametros"] = [contenido]
        if marca["tipo"] == "$P!":
            diagnostico(
                "SQL_DINAMICO",
                "aviso",
                "El parámetro inserta texto SQL. Sin conocerlo no se puede determinar la estructura final.",
                marca,
            )
        elif marca["contexto"] == "sql":
            marca["representacion"] = reservar(contenido)
        return

    argumentos = _argumentos(contenido)
    funcion = argumentos[0]
    marca["funcion"] = funcion
    conocidos = _COMPARACIONES.keys() | _RANGOS | _LISTAS
    if funcion not in conocidos:
        diagnostico(
            "FUNCION_NO_ADMITIDA", "aviso", "Función $X no reconocida por Inspector SQL.", marca
        )
        return
    esperados = {4} if funcion in _RANGOS else {3, 4} if funcion in _LISTAS else {3}
    if len(argumentos) not in esperados:
        diagnostico("ARGUMENTOS_INVALIDOS", "error", "Cantidad de argumentos $X incorrecta.", marca)
        return
    columna = argumentos[1]
    parametros = argumentos[2:4] if funcion in _RANGOS else argumentos[2:3]
    marca["parametros"] = [p for p in parametros if _nombre_valido(p)]
    if len(marca["parametros"]) != len(parametros):
        diagnostico("NOMBRE_INVALIDO", "error", "Revisa los nombres de los parámetros $X.", marca)
        return
    if (
        funcion in _LISTAS
        and len(argumentos) == 4
        and argumentos[3].lower() not in {"true", "false"}
    ):
        diagnostico(
            "ARGUMENTO_NO_ADMITIDO",
            "aviso",
            "El último argumento debe ser true o false para esta representación.",
            marca,
        )
        return
    if not _columna_admitida(columna, dialecto):
        diagnostico(
            "COLUMNA_NO_ADMITIDA",
            "aviso",
            "La representación admite columnas simples o calificadas, no expresiones SQL arbitrarias.",
            marca,
        )
        return
    diagnostico(
        "CONDICION_VARIABLE",
        "info",
        "La condición de JasperReports puede cambiar según los valores nulos, listas vacías o límites. La representación es solo orientativa.",
        marca,
    )
    if marca["contexto"] != "sql":
        return
    if funcion in _LISTAS:
        operador = "IN" if funcion == "IN" else "NOT IN"
        marca["representacion"] = f"({columna} {operador} ({reservar(parametros[0])}))"
    elif funcion in _RANGOS:
        inferior = ">=" if funcion.startswith("[") else ">"
        superior = "<=" if funcion.endswith("]") else "<"
        marca["representacion"] = (
            f"({columna} {inferior} {reservar(parametros[0])} AND "
            f"{columna} {superior} {reservar(parametros[1])})"
        )
    else:
        marca["representacion"] = f"({columna} {_COMPARACIONES[funcion]} {reservar(parametros[0])})"


def _marcadores_en_valores(arbol, nombres):
    """No presentar identificadores, fuentes ni tipos ficticios como estructura SQL."""
    ocurrencias = Counter()
    for nodo in arbol.find_all(exp.Placeholder):
        if nodo.name not in nombres:
            continue
        ocurrencias[nodo.name] += 1
        actual = nodo
        while actual.parent is not None:
            padre = actual.parent
            if isinstance(
                padre, (exp.Table, exp.Column, exp.TableAlias, exp.Identifier, exp.DataType)
            ):
                return False
            if isinstance(padre, exp.Alias) and actual.arg_key == "alias":
                return False
            if isinstance(padre, exp.Query):
                break
            actual = padre
    return ocurrencias == Counter({n: 1 for n in nombres})


def inspeccionar_jasperreports(consulta: str, dialecto: str) -> dict:
    marcas = _marcas(consulta)
    _clasificar_contextos(consulta, marcas, dialecto)
    diagnosticos = []
    referencias = []
    prefijo = "ISQL_JR_"
    # Evitar colisiones con parámetros SQL escritos por el usuario.
    minusculas = consulta.lower()
    sufijo = 0
    while prefijo.lower() in minusculas:
        sufijo += 1
        prefijo = f"ISQL_JR_{sufijo}_"

    def reservar(parametro):
        nombre = f"{prefijo}{len(referencias) + 1}"
        referencias.append({"marcador": ":" + nombre, "parametro": parametro})
        return ":" + nombre

    def diagnostico(codigo, nivel, mensaje, marca=None):
        diagnosticos.append(
            {
                "codigo": codigo,
                "nivel": nivel,
                "mensaje": traducir(mensaje),
                "ubicacion": marca["ubicacion"] if marca else None,
            }
        )

    inventario = {}
    for marca in marcas:
        if marca["contexto"] != "sql":
            diagnostico(
                "CONTEXTO_DUDOSO",
                "aviso",
                "La expresión aparece en un literal, comentario, token adyacente o contexto indeterminado. No se interpreta automáticamente.",
                marca,
            )
        _interpretar_marca(marca, dialecto, reservar, diagnostico)
        for nombre in marca["parametros"]:
            entrada = inventario.setdefault(
                nombre, {"nombre": nombre, "usos": 0, "tipos": [], "lineas": []}
            )
            entrada["usos"] += 1
            if marca["tipo"] not in entrada["tipos"]:
                entrada["tipos"].append(marca["tipo"])
            linea = marca["ubicacion"]["linea"]
            if linea not in entrada["lineas"]:
                entrada["lineas"].append(linea)

    conteo = Counter(m["tipo"] for m in marcas)
    salida = {
        "estado": "bloqueado",
        "parametros": list(inventario.values()),
        "apariciones": [
            {k: v for k, v in m.items() if k not in {"inicio", "fin", "cerrada", "contenido"}}
            for m in marcas
        ],
        "metricas": {
            "parametros": len(inventario),
            "apariciones": len(marcas),
            "valor": conteo["$P"],
            "dinamicos": conteo["$P!"],
            "condiciones": conteo["$X"],
        },
        "diagnosticos": diagnosticos,
        "sql_referencia": None,
        "referencias": [],
        "estructura": None,
    }
    # Un fragmento dinámico o no reconocido puede cambiar incluso las tablas y
    # la sentencia completa. Conservamos el inventario, sin inventar una consulta.
    if any(m["representacion"] is None for m in marcas):
        return salida

    partes = []
    fin = 0
    for marca in marcas:
        partes.extend((consulta[fin : marca["inicio"]], marca["representacion"]))
        fin = marca["fin"]
    partes.append(consulta[fin:])
    sql = "".join(partes)
    try:
        arbol = interpretar_consulta(sql, dialecto)
        if not _marcadores_en_valores(arbol, {r["marcador"][1:] for r in referencias}):
            diagnostico(
                "POSICION_NO_ADMITIDA",
                "error",
                "Un parámetro de valor ocupa una posición estructural o no pudo identificarse como valor.",
            )
            salida["estado"] = "error"
            return salida
        analisis = analizar_consulta(sql, dialecto)
    except (ValueError, SqlglotError, RecursionError):
        diagnostico(
            "SQL_NO_INTERPRETADO",
            "error",
            "El SQL de referencia no pudo interpretarse como una única consulta SELECT. Revisa la sintaxis y el dialecto.",
        )
        salida["estado"] = "error"
        return salida
    salida.update(
        estado="orientativo" if conteo["$X"] else "interpretado",
        sql_referencia=sql,
        referencias=referencias,
        estructura={
            "tipo": analisis["tipo"],
            "tablas": analisis["tablas"],
            "columnas": analisis["columnas"],
            "metricas": analisis["metricas"],
        },
    )
    return salida
