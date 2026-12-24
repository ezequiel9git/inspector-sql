from sqlglot import exp
from sqlglot.optimizer.normalize_identifiers import normalize_identifiers
from sqlglot.optimizer.scope import Scope, traverse_scope


CLAUSULAS = {
    "expressions": "SELECT",
    "from_": "FROM",
    "joins": "JOIN",
    "where": "WHERE",
    "group": "GROUP BY",
    "having": "HAVING",
    "order": "ORDER BY",
    "qualify": "QUALIFY",
    "distinct": "DISTINCT",
    "limit": "LIMIT / FETCH",
    "offset": "OFFSET",
    "connect": "CONNECT BY",
}

TIPOS_SUBCONSULTA = {"SUBQUERY", "DERIVED_TABLE"}


def analizar_estructura(arbol: exp.Expression, dialecto: str) -> dict:
    """Extrae información estructural sin modificar el AST original."""

    copia = arbol.copy()

    # Relacionamos cada nodo de la copia con su nodo original.
    originales = dict(
        zip(
            (id(nodo) for nodo in copia.walk()),
            arbol.walk(),
            strict=True,
        )
    )

    normalize_identifiers(copia, dialect=dialecto)

    ambitos = list(traverse_scope(copia))

    ids = {id(ambito.expression): numero for numero, ambito in enumerate(ambitos, 1)}

    por_numero = {ids[id(ambito.expression)]: ambito for ambito in ambitos}

    def original(nodo):
        return originales.get(id(nodo), nodo)

    def sql(nodo):
        return original(nodo).sql(dialect=dialecto)

    def ubicacion(nodo):

        actual = nodo
        en_union = False

        while actual.parent is not None:
            padre = actual.parent

            if isinstance(padre, exp.Join):
                en_union = True

            if isinstance(padre, (exp.Select, exp.SetOperation)):
                return {
                    "ambito": ids.get(id(padre)),
                    "clausula": (
                        "JOIN"
                        if en_union
                        else CLAUSULAS.get(
                            actual.arg_key,
                            actual.arg_key or "",
                        )
                    ),
                }

            actual = padre

        return {
            "ambito": None,
            "clausula": "",
        }

    fuentes = []
    tablas = []
    tablas_unicas = set()
    uniones = []
    clausulas = []
    bloques = []

    for ambito in ambitos:
        numero = ids[id(ambito.expression)]
        tipo_ambito = ambito.scope_type.name

        bloques.append(
            {
                "ambito": numero,
                "tipo": tipo_ambito,
            }
        )

        for alias, (referencia, fuente) in ambito.selected_sources.items():
            referencia_original = original(referencia)
            alias_visible = referencia_original.alias_or_name or alias

            if isinstance(fuente, exp.Table) and isinstance(fuente.this, exp.Identifier):
                tabla = original(fuente)

                tipo = "Externa"

                nombre = ".".join(parte.sql(dialect=dialecto) for parte in tabla.parts)

                tablas.append(
                    {
                        "nombre": tabla.name,
                        "esquema": tabla.db,
                        "catalogo": tabla.catalog,
                        "alias": tabla.alias,
                        "ambito": numero,
                    }
                )

                tablas_unicas.add(tuple(parte.name for parte in fuente.parts))

            elif isinstance(fuente, Scope):
                tipo = "CTE" if fuente.is_cte else "Derivada"

                nombre = (
                    referencia_original.name if isinstance(referencia, exp.Table) else alias_visible
                )

            else:
                tipo = "Otra fuente"
                nombre = sql(referencia)

            fuentes.append(
                {
                    "ambito": numero,
                    "tipo": tipo,
                    "nombre": nombre,
                    "alias": alias_visible,
                }
            )

        for clave, etiqueta in CLAUSULAS.items():
            nodo = ambito.expression.args.get(clave)

            if clave not in {"expressions", "joins"} and isinstance(nodo, exp.Expression):
                clausulas.append(
                    {
                        "ambito": numero,
                        "clausula": etiqueta,
                        "sql": sql(nodo),
                    }
                )

    for union in copia.find_all(exp.Join):
        partes = [parte for parte in (union.method, union.side, union.kind) if parte]

        condicion_on = union.args.get("on")

        columnas_using = union.args.get("using") or []

        if partes:
            tipo = " ".join(partes) + " JOIN"

        elif condicion_on is not None or columnas_using:
            tipo = "INNER JOIN"

        else:
            tipo = "Unión sin condición explícita"

        if condicion_on is not None:
            condicion = sql(condicion_on)

        elif columnas_using:
            condicion = "USING (" + ", ".join(sql(columna) for columna in columnas_using) + ")"

        else:
            condicion = ""

        uniones.append(
            {
                "ambito": ubicacion(union)["ambito"],
                "tipo": tipo,
                "destino": (original(union.this).alias_or_name or sql(union.this)),
                "condicion": condicion,
            }
        )

    referencias_columnas = []

    for columna in copia.find_all(exp.Column):
        lugar = ubicacion(columna)

        ambito_actual = por_numero.get(lugar["ambito"])

        origen = None

        # Buscamos calificadores explícitos en el ámbito actual
        # y en sus ámbitos superiores.
        while columna.table and ambito_actual is not None:
            if columna.table in ambito_actual.selected_sources:
                origen = ids[id(ambito_actual.expression)]

                break

            ambito_actual = ambito_actual.parent

        referencias_columnas.append(
            {
                "expresion": sql(columna),
                "calificador": original(columna).table,
                "ambito_origen": origen,
                "referencia_exterior": (
                    "Posible" if origen is not None and origen != lugar["ambito"] else ""
                ),
                **lugar,
            }
        )

    funciones = []

    for funcion in copia.find_all(exp.Func):
        # Algunos operadores y expresiones especiales
        # también heredan de Func.
        if isinstance(
            funcion,
            (exp.Binary, exp.Exists, exp.Case),
        ) or (isinstance(funcion, exp.If) and isinstance(funcion.parent, exp.Case)):
            continue

        funciones.append(
            {
                "nombre": (
                    funcion.name.upper()
                    if isinstance(funcion, exp.Anonymous)
                    else funcion.sql_name()
                ),
                "tipo": (
                    "Agregación" if isinstance(funcion, exp.AggFunc) else "Otra función/expresión"
                ),
                "expresion": sql(funcion),
                **ubicacion(funcion),
            }
        )

    parametros = [
        {
            "nombre": original(parametro).name,
            "expresion": sql(parametro),
            "tipo": (
                "Marcador" if isinstance(parametro, exp.Placeholder) else "Variable/parámetro"
            ),
            **ubicacion(parametro),
        }
        for parametro in copia.find_all(
            exp.Placeholder,
            exp.Parameter,
        )
    ]

    ctes = [
        {
            "nombre": cte.alias,
            "sql": cte.this.sql(dialect=dialecto),
        }
        for cte in arbol.find_all(exp.CTE)
    ]

    subconsultas = sum(ambito.scope_type.name in TIPOS_SUBCONSULTA for ambito in ambitos)

    return {
        "tablas": tablas,
        "metricas": {
            "tablas": len(tablas),
            "tablas_unicas": len(tablas_unicas),
            "uniones": len(uniones),
            "subconsultas": subconsultas,
            "bloques_select": sum(1 for _ in copia.find_all(exp.Select)),
            "ctes": len(ctes),
            "referencias_columnas": len(referencias_columnas),
            "funciones_agregacion": sum(f["tipo"] == "Agregación" for f in funciones),
            "parametros": len(parametros),
            "operaciones_conjunto": sum(1 for _ in copia.find_all(exp.SetOperation)),
        },
        "fuentes": fuentes,
        "uniones": uniones,
        "columnas": referencias_columnas,
        "funciones": funciones,
        "parametros": parametros,
        "clausulas": clausulas,
        "ctes": ctes,
        "ambitos": bloques,
    }
