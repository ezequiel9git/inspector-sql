"""Reglas de revisión estática: no ejecutan ni optimizan consultas."""

from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass

from sqlglot import exp
from sqlglot.errors import SqlglotError

from aplicacion.internacionalizacion import traducir
from aplicacion.servicios.consultas import interpretar_consulta

MAX_BLOQUES = 150
MAX_HALLAZGOS = 150
MAX_FRAGMENTO = 500
NIVELES = {"alta": 0, "media": 1, "informativa": 2}
CONSULTAS = (exp.Select, exp.SetOperation)
COMPARACIONES = (exp.EQ, exp.NEQ, exp.GT, exp.GTE, exp.LT, exp.LTE)
PREDICADOS = (*COMPARACIONES, exp.Like, exp.ILike, exp.In, exp.Between, exp.Is)


@dataclass(frozen=True)
class Regla:
    titulo: str
    nivel: str
    categoria: str
    explicacion: str
    recomendacion: str


REGLAS = {
    "SQL001": Regla(
        "Proyección con SELECT *",
        "informativa",
        "Mantenibilidad",
        "El comodín solicita todas las columnas disponibles. El contrato de salida puede cambiar si cambia la fuente.",
        "Si solo necesitas algunas columnas, enuméralas explícitamente. COUNT(*) y EXISTS tienen un propósito diferente.",
    ),
    "SQL002": Regla(
        "Unión cartesiana o sin ON / USING",
        "alta",
        "Relaciones",
        "El parser representa esta unión como CROSS JOIN, o se trata de una unión explícita sin condición. "
        "Puede multiplicar las filas; una condición posterior en WHERE podría restringirlas.",
        "Comprueba si se busca un producto cartesiano. Si no, verifica las claves y los predicados de relación, sin añadir un ON arbitrario.",
    ),
    "SQL003": Regla(
        "Unión implícita sin ON / USING",
        "media",
        "Relaciones",
        "Esta fuente no tiene una condición de unión explícita en el AST. Puede corresponder a la sintaxis con comas, "
        "incluidas relaciones definidas en WHERE o la sintaxis antigua de Oracle.",
        "Revisa que las fuentes estén relacionadas correctamente. No cambies una unión antigua (+) sin comprobar su semántica.",
    ),
    "SQL004": Regla(
        "Condición de unión siempre verdadera",
        "alta",
        "Relaciones",
        "La condición ON es una constante verdadera reconocida. No restringe la combinación de las fuentes.",
        "Comprueba si es intencional. Revisa las condiciones y la cardinalidad esperada antes de modificar la unión.",
    ),
    "SQL005": Regla(
        "Función sobre columna en un filtro",
        "media",
        "Rendimiento",
        "Un predicado aplica una función a una expresión que contiene una columna. Esto puede dificultar el uso "
        "de determinados índices ordinarios; también pueden existir índices funcionales u otras optimizaciones.",
        "Revisa el plan de ejecución, los tipos y los índices. Una reescritura por rangos o un índice funcional puede ser apropiado, "
        "pero solo si conserva el resultado.",
    ),
    "SQL006": Regla(
        "NOT IN con valores potencialmente nulos",
        "media",
        "Lógica",
        "NOT IN puede producir UNKNOWN cuando su lista o subconsulta contiene NULL y no hay una coincidencia. "
        "Sin conocer la nulabilidad no es posible asegurar el comportamiento.",
        "Comprueba si los valores de la derecha pueden ser NULL. Valora un filtro explícito o NOT EXISTS, "
        "teniendo en cuenta también los NULL de la izquierda y la semántica buscada.",
    ),
    "SQL007": Regla(
        "NOT IN contiene NULL explícito",
        "alta",
        "Lógica",
        "La lista contiene NULL (incluida una cadena vacía en Oracle). Una fila sin coincidencia no obtiene TRUE "
        "al evaluar NOT IN con ese NULL.",
        "Revisa la intención del filtro y el tratamiento de los valores nulos. No elimines el NULL ni cambies a NOT EXISTS automáticamente.",
    ),
    "SQL008": Regla(
        "Comparación con NULL",
        "alta",
        "Lógica",
        "Una comparación ordinaria con NULL (o una cadena vacía en Oracle) normalmente produce UNKNOWN, "
        "no una comprobación de nulabilidad.",
        "Si la intención es comprobar si el valor es nulo, utiliza IS NULL o IS NOT NULL según corresponda.",
    ),
    "SQL009": Regla(
        "Revisión de DISTINCT",
        "informativa",
        "Rendimiento",
        "DISTINCT o DISTINCT ON limitan duplicados según las expresiones indicadas. Pueden ser necesarios, pero también ocultar una multiplicación "
        "de filas y requerir trabajo adicional.",
        "Confirma que la eliminación de duplicados es intencional. Revisa las uniones y el plan de ejecución; no suprimas DISTINCT sin verificar.",
    ),
    "SQL010": Regla(
        "Condición repetida",
        "informativa",
        "Mantenibilidad",
        "Se ha localizado una expresión sintácticamente repetida dentro del mismo grupo AND u OR.",
        "Comprueba si es redundante. Valora su eliminación solo después de comprobar el resultado, "
        "especialmente si contiene funciones no deterministas.",
    ),
    "SQL011": Regla(
        "LIKE con comodín inicial",
        "media",
        "Rendimiento",
        "El patrón literal empieza por % o _. Una búsqueda por prefijo con un índice ordinario puede resultar menos útil.",
        "Si la búsqueda necesita ese comodín, consérvalo. Revisa el plan de ejecución, las opciones de indexación y el volumen de datos.",
    ),
    "SQL012": Regla(
        "Límite o desplazamiento sin ORDER BY",
        "media",
        "Lógica",
        "El bloque limita o desplaza filas sin un ORDER BY propio. El SQL no especifica un orden que garantice qué filas ocupan esas posiciones.",
        "Si necesitas una selección o paginación reproducible, usa un ORDER BY que determine el orden, incluyendo criterios de desempate.",
    ),
    "SQL013": Regla(
        "Condición constante verdadera",
        "informativa",
        "Mantenibilidad",
        "Se ha localizado una condición reconocida como verdadera (por ejemplo, 1 = 1). Puede ser una base intencional para construir SQL dinámico.",
        "Comprueba si es necesaria; no es por sí sola un problema de rendimiento.",
    ),
    "SQL014": Regla(
        "Filtro en el lado derecho de LEFT JOIN",
        "media",
        "Lógica",
        "Una condición conjuntiva de WHERE compara directamente una columna de la fuente derecha. "
        "Puede descartar las filas extendidas con NULL que la unión exterior pretendía conservar.",
        "Comprueba si deben mantenerse las filas sin coincidencia. Mover el filtro al ON o cambiar el tipo de JOIN cambia potencialmente el resultado.",
    ),
}


def _local(nodo):
    """Recorre una cláusula sin examinar los SELECT de sus subconsultas."""
    if nodo is None:
        return
    for actual in nodo.walk(prune=lambda x: isinstance(x, CONSULTAS)):
        if not isinstance(actual, CONSULTAS):
            yield actual


def _sin_parentesis(nodo):
    while isinstance(nodo, exp.Paren):
        nodo = nodo.this
    return nodo


def _terminos(nodo, tipo):
    pendientes = [nodo]
    while pendientes:
        actual = _sin_parentesis(pendientes.pop())
        if isinstance(actual, tipo):
            pendientes.extend((actual.expression, actual.this))
        else:
            yield actual


def _verdadero(nodo):
    nodo = _sin_parentesis(nodo)
    if isinstance(nodo, exp.Boolean):
        return nodo.this is True
    if isinstance(nodo, exp.EQ):
        a, b = _sin_parentesis(nodo.this), _sin_parentesis(nodo.expression)
        return (
            isinstance(a, exp.Literal)
            and a.is_int
            and isinstance(b, exp.Literal)
            and b.is_int
            and a.this == b.this
        )
    return False


def _nulo(nodo, dialecto):
    nodo = _sin_parentesis(nodo)
    return isinstance(nodo, exp.Null) or (
        dialecto == "oracle"
        and isinstance(nodo, exp.Literal)
        and nodo.is_string
        and nodo.this == ""
    )


def _literal_no_nulo(nodo, dialecto):
    nodo = _sin_parentesis(nodo)
    if isinstance(nodo, exp.Neg):
        nodo = nodo.this
    return isinstance(nodo, (exp.Literal, exp.Boolean)) and not _nulo(nodo, dialecto)


def _columna_directa(nodo):
    nodo = _sin_parentesis(nodo)
    return nodo if isinstance(nodo, exp.Column) else None


def _referencia(nodo, saltos, longitud):
    """Usa exclusivamente posiciones declaradas por el parser, sin inferirlas."""
    posiciones = []
    for parte in _local(nodo):
        inicio = parte.meta.get("start")
        if isinstance(inicio, int) and 0 <= inicio < longitud:
            posiciones.append(inicio)
    if not posiciones:
        return None
    inicio = min(posiciones)
    indice = bisect_right(saltos, inicio)
    principio_linea = saltos[indice - 1] + 1 if indice else 0
    return {"linea": indice + 1, "columna": inicio - principio_linea + 1}


def _fragmento(nodo, dialecto):
    try:
        texto = nodo.sql(dialect=dialecto, comments=False)
    except SqlglotError:
        texto = type(nodo).__name__
    return texto if len(texto) <= MAX_FRAGMENTO else texto[:MAX_FRAGMENTO] + "…"


def _revisar_uniones(bloque, registrar):
    tiene_where = bloque.args.get("where") is not None
    for join in bloque.args.get("joins") or []:
        destino = join.this
        # APPLY y fuentes laterales pueden usar ON TRUE o carecer de condición legítimamente.
        if isinstance(destino, (exp.Lateral, exp.Unnest)):
            continue
        on = join.args.get("on")
        if on is not None and _verdadero(on):
            registrar("SQL004", "JOIN", on, ancla=destino)
        elif on is None and not join.args.get("using") and join.method != "NATURAL":
            explicito = join.kind or join.side or join.method
            codigo = "SQL002" if explicito else "SQL003"
            # Si hay WHERE, no afirmamos que exista un producto cartesiano efectivo.
            nivel = "media" if tiene_where else "alta"
            registrar(codigo, "JOIN", join, nivel=nivel)


def _revisar_left_join(bloque, registrar):
    where = bloque.args.get("where")
    if where is None:
        return
    aliases = {
        join.this.alias_or_name
        for join in bloque.args.get("joins") or []
        if join.side == "LEFT" and join.this.alias_or_name
    }
    if not aliases:
        return
    for termino in _terminos(where.this, exp.And):
        if not isinstance(termino, (*COMPARACIONES, exp.Like, exp.ILike, exp.In, exp.Between)):
            continue
        operandos = [termino.this]
        if isinstance(termino, COMPARACIONES):
            operandos.append(termino.expression)
        if any(
            columna is not None and columna.table in aliases
            for columna in map(_columna_directa, operandos)
        ):
            registrar("SQL014", "WHERE", termino)


def _revisar_predicados(raiz, clausula, dialecto, registrar):
    funciones = set()
    for nodo in _local(raiz):
        if isinstance(nodo, COMPARACIONES) and (
            _nulo(nodo.this, dialecto) or _nulo(nodo.expression, dialecto)
        ):
            registrar("SQL008", clausula, nodo)
        if isinstance(nodo, exp.Not):
            dentro = _sin_parentesis(nodo.this)
            if isinstance(dentro, exp.In):
                valores = dentro.expressions
                if any(_nulo(valor, dialecto) for valor in valores):
                    registrar("SQL007", clausula, nodo)
                elif (
                    dentro.args.get("query") is not None
                    or not valores
                    or any(not _literal_no_nulo(valor, dialecto) for valor in valores)
                ):
                    registrar("SQL006", clausula, nodo)

        if isinstance(nodo, (exp.Like, exp.ILike)) and not isinstance(nodo.parent, exp.Escape):
            patron = nodo.expression
            if (
                isinstance(patron, exp.Literal)
                and patron.is_string
                and patron.this.startswith(("%", "_"))
            ):
                registrar("SQL011", clausula, nodo)

        # Solo funciones en operandos de predicados WHERE / ON, no en proyecciones.
        if clausula in {"WHERE", "JOIN ON"} and isinstance(nodo, PREDICADOS):
            for argumento in ("this", "expression", "low", "high"):
                operando = _sin_parentesis(nodo.args.get(argumento))
                if (
                    isinstance(operando, exp.Func)
                    and not isinstance(operando, (exp.AggFunc, exp.Exists))
                    and id(operando) not in funciones
                    and any(isinstance(parte, exp.Column) for parte in _local(operando))
                ):
                    funciones.add(id(operando))
                    registrar("SQL005", clausula, operando)

        if isinstance(nodo, (exp.And, exp.Or)):
            padre = nodo.parent
            while isinstance(padre, exp.Paren):
                padre = padre.parent
            if not isinstance(padre, type(nodo)):
                vistos = set()
                repetidos = set()
                for termino in _terminos(nodo, type(nodo)):
                    if termino in vistos and termino not in repetidos:
                        registrar("SQL010", clausula, termino)
                        repetidos.add(termino)
                    vistos.add(termino)
        if clausula != "JOIN ON" and _verdadero(nodo):
            padre = nodo.parent
            while isinstance(padre, exp.Paren):
                padre = padre.parent
            if nodo is _sin_parentesis(raiz) or isinstance(padre, (exp.And, exp.Or)):
                registrar("SQL013", clausula, nodo)


def inspeccionar_consulta(consulta: str, dialecto: str) -> dict:
    """Evalúa reglas acotadas por bloque, con severidad orientativa."""
    arbol = interpretar_consulta(consulta, dialecto)
    bloques = [nodo for nodo in arbol.walk() if isinstance(nodo, CONSULTAS)]
    registros = []
    saltos = [i for i, caracter in enumerate(consulta) if caracter == "\n"]

    for numero, bloque in enumerate(bloques[:MAX_BLOQUES], 1):

        def registrar(codigo, clausula, nodo, *, nivel=None, ancla=None, numero=numero):
            registros.append((nivel or REGLAS[codigo].nivel, numero, codigo, clausula, nodo, ancla))

        if isinstance(bloque, exp.Select):
            # EXISTS comprueba existencia y no devuelve la lista de columnas al consumidor.
            if not isinstance(bloque.parent, exp.Exists):
                for proyeccion in bloque.expressions:
                    if isinstance(proyeccion, exp.Star) or (
                        isinstance(proyeccion, exp.Column) and isinstance(proyeccion.this, exp.Star)
                    ):
                        registrar("SQL001", "SELECT", proyeccion)
            distinct = bloque.args.get("distinct")
            if isinstance(distinct, exp.Distinct):
                registrar(
                    "SQL009",
                    "SELECT",
                    distinct,
                    ancla=bloque.expressions[0] if bloque.expressions else None,
                )
            _revisar_uniones(bloque, registrar)
            _revisar_left_join(bloque, registrar)
            for argumento, clausula in (
                ("where", "WHERE"),
                ("having", "HAVING"),
                ("qualify", "QUALIFY"),
            ):
                filtro = bloque.args.get(argumento)
                if filtro is not None:
                    _revisar_predicados(filtro.this, clausula, dialecto, registrar)
            for join in bloque.args.get("joins") or []:
                if join.args.get("on") is not None:
                    _revisar_predicados(join.args["on"], "JOIN ON", dialecto, registrar)

        limite = bloque.args.get("limit")
        desplazamiento = bloque.args.get("offset")
        if (
            (limite is not None or desplazamiento is not None)
            and bloque.args.get("order") is None
            and not isinstance(bloque.parent, exp.Exists)
        ):
            registrar(
                "SQL012",
                "LIMIT / FETCH / TOP / OFFSET",
                limite if limite is not None else desplazamiento,
            )

    registros.sort(key=lambda r: (NIVELES[r[0]], r[1], r[2]))
    conteos = Counter(r[0] for r in registros)
    hallazgos = []
    for nivel, numero, codigo, clausula, nodo, ancla in registros[:MAX_HALLAZGOS]:
        regla = REGLAS[codigo]
        hallazgos.append(
            {
                "codigo": codigo,
                "titulo": traducir(regla.titulo),
                "nivel": nivel,
                "categoria": traducir(regla.categoria),
                "explicacion": traducir(regla.explicacion),
                "recomendacion": traducir(regla.recomendacion),
                "bloque": numero,
                "clausula": clausula,
                "fragmento": _fragmento(nodo, dialecto),
                "ubicacion": _referencia(nodo, saltos, len(consulta))
                or _referencia(ancla, saltos, len(consulta)),
            }
        )
    return {
        "hallazgos": hallazgos,
        "totales": {nivel: conteos[nivel] for nivel in NIVELES},
        "total": len(registros),
        "reglas": len(REGLAS),
        "bloques": len(bloques),
        "bloques_revisados": min(len(bloques), MAX_BLOQUES),
        "truncado": len(bloques) > MAX_BLOQUES or len(registros) > MAX_HALLAZGOS,
    }
