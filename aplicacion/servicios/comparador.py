"""Comparación textual y de cláusulas SQL, sin inferir equivalencia semántica."""

from difflib import SequenceMatcher
from itertools import zip_longest

from sqlglot import exp
from sqlglot.errors import SqlglotError
from sqlglot.optimizer.normalize_identifiers import normalize_identifiers

from aplicacion.internacionalizacion import traducir
from aplicacion.servicios.consultas import interpretar_consulta

MAX_LINEAS = 3000
MAX_FILAS = 2000
MAX_BLOQUES = 150
MAX_CAMBIOS = 200
MAX_VISTA = 1200

CATEGORIAS = (
    ("proyecciones", "Proyecciones", {"expressions": "SELECT", "distinct": "DISTINCT"}),
    ("fuentes", "Fuentes y uniones", {"from_": "FROM", "joins": "JOIN", "laterals": "LATERAL"}),
    ("filtros", "Filtros", {"where": "WHERE", "having": "HAVING", "qualify": "QUALIFY"}),
    ("agrupacion", "Agrupación", {"group": "GROUP BY"}),
    (
        "orden",
        "Orden y paginación",
        {"order": "ORDER BY", "limit": "LIMIT / FETCH", "offset": "OFFSET"},
    ),
    ("bloques", "CTE y operaciones de conjunto", {"with_": "WITH"}),
    ("otros", "Otras cláusulas", {"hint": "HINT", "connect": "CONNECT BY", "windows": "WINDOW"}),
)


class ErrorConsulta(ValueError):
    """Asocia un error de entrada o de análisis con uno de los dos editores."""

    def __init__(self, consulta, causa):
        super().__init__(str(causa))
        self.consulta = consulta
        self.causa = causa


def _alinear_reemplazo(lineas_a, lineas_b, inicio_a, fin_a, inicio_b, fin_b):
    """Empareja líneas similares de un bloque de reemplazo pequeño.

    En bloques grandes utiliza una alineación por posición.
    La similitud solo sirve para alinear texto, no para evaluar equivalencia SQL.
    """
    cantidad_a, cantidad_b = fin_a - inicio_a, fin_b - inicio_b
    if cantidad_a == cantidad_b or cantidad_a * cantidad_b > 900:
        return list(zip_longest(range(inicio_a, fin_a), range(inicio_b, fin_b)))

    # Recorremos una matriz acotada para maximizar la similitud manteniendo el orden.
    puntuaciones = [[0.0] * (cantidad_b + 1) for _ in range(cantidad_a + 1)]
    decisiones = {}
    for a in range(cantidad_a - 1, -1, -1):
        for b in range(cantidad_b - 1, -1, -1):
            similitud = SequenceMatcher(
                None,
                lineas_a[inicio_a + a].strip().casefold()[:300],
                lineas_b[inicio_b + b].strip().casefold()[:300],
            ).ratio()
            candidatos = [
                (puntuaciones[a + 1][b], "eliminar"),
                (puntuaciones[a][b + 1], "agregar"),
            ]
            if similitud >= 0.25:
                candidatos.append((puntuaciones[a + 1][b + 1] + similitud, "emparejar"))
            puntuaciones[a][b], decisiones[a, b] = max(candidatos)

    pares = []
    a = b = 0
    while a < cantidad_a or b < cantidad_b:
        accion = (
            "agregar" if a == cantidad_a else "eliminar" if b == cantidad_b else decisiones[a, b]
        )
        if accion == "emparejar":
            pares.append((inicio_a + a, inicio_b + b))
            a += 1
            b += 1
        elif accion == "eliminar":
            pares.append((inicio_a + a, None))
            a += 1
        else:
            pares.append((None, inicio_b + b))
            b += 1
    return pares


def _comparar_texto(consulta_a, consulta_b):
    lineas_a = consulta_a.split("\n")
    lineas_b = consulta_b.split("\n")
    base = {"lineas_a": len(lineas_a), "lineas_b": len(lineas_b)}
    if max(len(lineas_a), len(lineas_b)) > MAX_LINEAS:
        return {
            **base,
            "disponible": False,
            "motivo": traducir(
                "La vista textual admite hasta {maximo} líneas por consulta.", maximo=MAX_LINEAS
            ),
            "filas": [],
        }

    filas = []
    totales = dict(iguales=0, modificadas=0, agregadas=0, eliminadas=0)
    comparador = SequenceMatcher(None, lineas_a, lineas_b)
    for operacion, inicio_a, fin_a, inicio_b, fin_b in comparador.get_opcodes():
        pares = (
            _alinear_reemplazo(lineas_a, lineas_b, inicio_a, fin_a, inicio_b, fin_b)
            if operacion == "replace"
            else zip_longest(range(inicio_a, fin_a), range(inicio_b, fin_b))
        )
        for a, b in pares:
            if operacion == "equal":
                tipo = "igual"
                totales["iguales"] += 1
            elif a is None:
                tipo = "agregada"
                totales["agregadas"] += 1
            elif b is None:
                tipo = "eliminada"
                totales["eliminadas"] += 1
            else:
                tipo = "modificada"
                totales["modificadas"] += 1
            filas.append(
                {
                    "tipo": tipo,
                    "numero_a": None if a is None else a + 1,
                    "numero_b": None if b is None else b + 1,
                    "texto_a": "" if a is None else lineas_a[a],
                    "texto_b": "" if b is None else lineas_b[b],
                }
            )

    # Conservar primero las diferencias cuando hay muchas líneas sin cambios.
    truncado = len(filas) > MAX_FILAS
    if truncado:
        indices = [i for i, fila in enumerate(filas) if fila["tipo"] != "igual"]
        indices = indices[:MAX_FILAS]
        restantes = MAX_FILAS - len(indices)
        if restantes:
            indices.extend(
                [i for i, fila in enumerate(filas) if fila["tipo"] == "igual"][:restantes]
            )
        filas = [filas[i] for i in sorted(indices)]

    return {**base, **totales, "disponible": True, "filas": filas, "truncado": truncado}


def _normalizar(arbol, dialecto):
    # Oracle y PostgreSQL pliegan los identificadores sin comillas según su dialecto.
    # No suponemos la configuración de nombres o collation en los demás motores.
    copia = arbol.copy()
    if dialecto in {"oracle", "postgres"}:
        normalize_identifiers(copia, dialect=dialecto)
    return copia


def _vista(valor, dialecto):
    if valor is None:
        return ""
    if isinstance(valor, list):
        # Evitar generar textos enormes para previsualizaciones.
        partes = []
        longitud = 0
        for nodo in valor:
            texto = _vista(nodo, dialecto)
            partes.append(texto)
            longitud += len(texto) + 1
            if longitud > MAX_VISTA:
                partes.append("…")
                break
        texto = "\n".join(partes)
    elif isinstance(valor, exp.Expression):
        try:
            texto = valor.sql(dialect=dialecto, comments=False)
        except SqlglotError:
            texto = traducir("[{tipo}: vista SQL no disponible]", tipo=type(valor).__name__)
    elif isinstance(valor, bool):
        texto = traducir("Sí") if valor else "No"
    else:
        texto = str(valor)
    return texto if len(texto) <= MAX_VISTA else texto[:MAX_VISTA] + "…"


def _bloques(arbol):
    return [nodo for nodo in arbol.walk() if isinstance(nodo, (exp.Select, exp.SetOperation))]


def _comparar_estructura(arbol_a, arbol_b, dialecto):
    original_a, original_b = _bloques(arbol_a), _bloques(arbol_b)
    a, b = _normalizar(arbol_a, dialecto), _normalizar(arbol_b, dialecto)
    mismo_ast = a == b
    bloques_a, bloques_b = _bloques(a), _bloques(b)
    categorias = {
        clave: {"clave": clave, "nombre": traducir(nombre), "cambios": []}
        for clave, nombre, _ in CATEGORIAS
    }
    base = {"mismo_ast": mismo_ast, "bloques_a": len(bloques_a), "bloques_b": len(bloques_b)}
    if mismo_ast:
        return {**base, "categorias": [], "total_cambios": 0, "truncado": False}

    total = 0
    truncado = max(len(bloques_a), len(bloques_b)) > MAX_BLOQUES

    def registrar(categoria, etiqueta, numero, antes, despues):
        nonlocal total, truncado
        total += 1
        if total > MAX_CAMBIOS:
            truncado = True
            return
        categorias[categoria]["cambios"].append(
            {
                "bloque": numero,
                "clausula": traducir(etiqueta),
                "tipo": "agregada"
                if antes is None
                else "eliminada"
                if despues is None
                else "modificada",
                "antes": _vista(antes, dialecto),
                "despues": _vista(despues, dialecto),
            }
        )

    for indice, (izq, der) in enumerate(zip_longest(bloques_a, bloques_b), 1):
        if indice > MAX_BLOQUES:
            break
        original_izq = original_a[indice - 1] if indice <= len(original_a) else None
        original_der = original_b[indice - 1] if indice <= len(original_b) else None
        if izq is None or der is None or type(izq) is not type(der):
            registrar("bloques", "Bloque de consulta", indice, original_izq, original_der)
            continue

        etiquetas = {}
        for categoria, _, claves in CATEGORIAS:
            for clave, etiqueta in claves.items():
                etiquetas[clave] = (categoria, etiqueta)
        if isinstance(izq, exp.SetOperation):
            # Las ramas SELECT se examinan por separado. DISTINCT indica UNION vs UNION ALL.
            etiquetas["distinct"] = ("bloques", "DISTINCT / ALL")

        claves = sorted(set(izq.args) | set(der.args), key=lambda k: (k not in etiquetas, k))
        for clave in claves:
            if isinstance(izq, exp.SetOperation) and clave in {"this", "expression"}:
                continue
            if izq.args.get(clave) == der.args.get(clave):
                continue
            categoria, etiqueta = etiquetas.get(clave, ("otros", clave))
            registrar(
                categoria,
                etiqueta,
                indice,
                original_izq.args.get(clave),
                original_der.args.get(clave),
            )

    return {
        **base,
        "categorias": [categoria for categoria in categorias.values() if categoria["cambios"]],
        "total_cambios": total,
        "truncado": truncado,
    }


def comparar_consultas(consulta_a: str, consulta_b: str, dialecto: str) -> dict:
    arboles = []
    for lado, consulta in (("a", consulta_a), ("b", consulta_b)):
        try:
            arboles.append(interpretar_consulta(consulta, dialecto))
        except (ValueError, SqlglotError, RecursionError) as error:
            raise ErrorConsulta(lado, error) from error

    estructura = _comparar_estructura(*arboles, dialecto)
    clasificacion = (
        "identicas"
        if consulta_a == consulta_b
        else "mismo_ast"
        if estructura["mismo_ast"]
        else "estructura_distinta"
    )
    return {
        "clasificacion": clasificacion,
        "textual": _comparar_texto(consulta_a, consulta_b),
        "estructura": estructura,
    }
