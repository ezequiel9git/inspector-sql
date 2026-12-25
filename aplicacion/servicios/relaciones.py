"""Grafo de referencias entre fuentes de cada ámbito SQL, sin catálogo externo."""

from itertools import combinations

from sqlglot import exp
from sqlglot.optimizer.normalize_identifiers import normalize_identifiers
from sqlglot.optimizer.scope import Scope, traverse_scope

from aplicacion.internacionalizacion import traducir
from aplicacion.servicios.consultas import interpretar_consulta

MAX_BLOQUES = 80
MAX_FUENTES = 40
MAX_VINCULOS = 100
MAX_COLUMNAS = 80
MAX_FRAGMENTO = 800


def _local(nodo):
    """Recorre una expresión sin entrar en otros bloques SELECT."""
    return nodo.walk(
        prune=lambda actual: actual is not nodo and isinstance(actual, (exp.Query, exp.CTE))
    )


def _predicados(nodo):
    """Separa condiciones booleanas para no relacionar filtros independientes."""
    if isinstance(nodo, exp.Paren):
        yield from _predicados(nodo.this)
    elif isinstance(nodo, (exp.And, exp.Or)):
        yield from _predicados(nodo.this)
        yield from _predicados(nodo.expression)
    elif isinstance(nodo, exp.Not):
        yield from _predicados(nodo.this)
    else:
        yield nodo


def _etiqueta_bloque(ambito, original):
    nodo = original(ambito.expression)
    padre = nodo.parent
    if isinstance(padre, exp.CTE):
        return f"CTE: {padre.alias_or_name}"
    if isinstance(padre, exp.Subquery) and padre.alias:
        return traducir("Subconsulta: {alias}", alias=padre.alias)
    return traducir(
        {
            "ROOT": "Consulta principal",
            "CTE": "CTE",
            "DERIVED_TABLE": "Fuente derivada",
            "SUBQUERY": "Subconsulta",
            "SET_OPERATION": "Rama de operación de conjunto",
            "UDTF": "Fuente tabular",
        }.get(ambito.scope_type.name, "Bloque de consulta")
    )


def _construir_bloque(ambito, numero, ids, original, dialecto):
    bloque = {
        "id": numero,
        "nombre": _etiqueta_bloque(ambito, original),
        "fuentes": [],
        "aristas": [],
        "sin_resolver": [],
        "columnas_no_asignadas": 0,
        "truncado": False,
    }
    fuentes = {}
    referencias = {}
    fragmentos = {}
    pares = {}
    contador = 0

    def fragmento(nodo):
        clave = id(nodo)
        if clave not in fragmentos:
            texto = original(nodo).sql(dialect=dialecto)
            if len(texto) > MAX_FRAGMENTO:
                bloque["truncado"] = True
                texto = texto[:MAX_FRAGMENTO] + "…"
            fragmentos[clave] = texto
        return fragmentos[clave]

    def pendiente(tipo, condicion, motivo):
        if len(bloque["sin_resolver"]) >= MAX_VINCULOS:
            bloque["truncado"] = True
        else:
            bloque["sin_resolver"].append(
                {"tipo": traducir(tipo), "condicion": condicion, "motivo": traducir(motivo)}
            )

    def conectar(a, b, tipo, clausula, condicion, nota="", sintactico=False):
        nonlocal contador
        if a == b:
            return
        if contador >= MAX_VINCULOS:
            bloque["truncado"] = True
            return
        par = tuple(sorted((fuentes[a]["id"], fuentes[b]["id"])))
        arista = pares.get(par)
        if arista is None:
            arista = {
                "id": f"b{numero}-v{len(pares) + 1}",
                "origen": fuentes[a]["id"],
                "destino": fuentes[b]["id"],
                "vinculos": [],
            }
            pares[par] = arista
        vinculo = {
            "tipo": traducir(tipo),
            "clausula": clausula,
            "condicion": condicion,
            "nota": traducir(nota),
            "sintactico": sintactico,
        }
        if vinculo not in arista["vinculos"]:
            arista["vinculos"].append(vinculo)
            contador += 1

    for alias, (referencia, fuente) in ambito.selected_sources.items():
        if len(fuentes) >= MAX_FUENTES:
            bloque["truncado"] = True
            break
        ref = original(referencia)
        contenedor = ref.parent if isinstance(ref.parent, exp.Subquery) else ref
        visible = contenedor.alias_or_name or alias
        destino = None
        if isinstance(fuente, exp.Table) and isinstance(fuente.this, exp.Identifier):
            tipo = "tabla"
            nombre = ".".join(p.sql(dialect=dialecto) for p in original(fuente).parts)
        elif isinstance(fuente, Scope):
            tipo = "cte" if fuente.is_cte else "derivada"
            nombre = ref.name if isinstance(ref, exp.Table) else visible
            destino = ids.get(id(fuente.expression))
        else:
            tipo = "otra"
            nombre = fragmento(ref)
        referencias[alias] = referencia
        fuentes[alias] = {
            "id": f"b{numero}-n{len(fuentes) + 1}",
            "nombre": nombre,
            "alias": visible,
            "tipo": tipo,
            "bloque_destino": destino,
            "columnas": [],
        }

    def alias_local(columna):
        # No se intenta resolver una columna sin calificar ni una referencia exterior.
        alias = columna.table
        if alias not in fuentes:
            return None
        if columna.db or columna.catalog:
            ref = referencias[alias]
            # Una referencia que califica esquema o catálogo debe coincidir con
            # la fuente física declarada, sin asumir un esquema predeterminado.
            if not isinstance(ref, exp.Table) or ref.alias or fuentes[alias]["tipo"] != "tabla":
                return None
            if columna.db and columna.db != ref.db:
                return None
            if columna.catalog and columna.catalog != ref.catalog:
                return None
        return alias

    for columna in (n for n in _local(ambito.expression) if isinstance(n, exp.Column)):
        alias = alias_local(columna)
        # Solo listamos las referencias escritas en este bloque.
        padre = columna.find_ancestor(exp.Query)
        if padre is not ambito.expression:
            continue
        if alias is None:
            bloque["columnas_no_asignadas"] += 1
        else:
            nombre = original(columna).this.sql(dialect=dialecto)
            columnas = fuentes[alias]["columnas"]
            if nombre not in columnas:
                if len(columnas) >= MAX_COLUMNAS:
                    bloque["truncado"] = True
                else:
                    columnas.append(nombre)

    def analizar_predicado(predicado):
        columnas = [n for n in _local(predicado) if isinstance(n, exp.Column)]
        aliases = list(dict.fromkeys(alias_local(c) for c in columnas))
        incompleto = None in aliases
        return [a for a in aliases if a is not None], incompleto, columnas

    where = ambito.expression.args.get("where")
    pares_where = set()
    if where is not None:
        for predicado in _predicados(where.this):
            aliases, incompleto, columnas = analizar_predicado(predicado)
            tipo = "WHERE (+)" if any(c.args.get("join_mark") for c in columnas) else "WHERE"
            if len(aliases) > 1 and not incompleto:
                for a, b in combinations(aliases, 2):
                    conectar(
                        a,
                        b,
                        tipo,
                        "WHERE",
                        fragmento(where.this),
                        "Predicado compartido; se muestra el WHERE completo, no una clave foránea.",
                    )
                    pares_where.add(frozenset((a, b)))
            elif len(columnas) > 1 and incompleto:
                pendiente(
                    tipo,
                    fragmento(predicado),
                    "Hay referencias sin calificar o ajenas a este bloque.",
                )

    # El orden sintáctico impide asociar USING o CROSS JOIN a una fuente arbitraria.
    anterior = []
    desde = ambito.expression.args.get("from_")
    if desde is not None and desde.this.alias_or_name in fuentes:
        anterior.append(desde.this.alias_or_name)

    for union in ambito.expression.args.get("joins") or []:
        derecha = union.this.alias_or_name
        partes = [p for p in (union.method, union.side, union.kind) if p]
        on = union.args.get("on")
        using = union.args.get("using") or []
        tipo = (
            " ".join(partes) + " JOIN"
            if partes
            else ("INNER JOIN" if on is not None or using else "JOIN sin ON")
        )
        condicion = (
            fragmento(on)
            if on is not None
            else ("USING (" + ", ".join(fragmento(c) for c in using) + ")" if using else "")
        )
        if derecha not in fuentes:
            pendiente(tipo, condicion, "No se pudo identificar la fuente derecha en este bloque.")
            continue
        if on is not None:
            vinculadas = set()
            incompleto = False
            for predicado in _predicados(on):
                aliases, falta, _ = analizar_predicado(predicado)
                incompleto |= falta
                if derecha in aliases and not falta:
                    for izquierda in anterior:
                        if izquierda in aliases:
                            conectar(
                                izquierda,
                                derecha,
                                tipo,
                                "ON",
                                condicion,
                                "Condición ON completa, conservando su lógica.",
                            )
                            vinculadas.add(izquierda)
            if not vinculadas or incompleto:
                pendiente(
                    tipo,
                    condicion,
                    "La condición no permite asignar todas sus referencias a un par de fuentes.",
                )
        elif using or union.method == "NATURAL":
            if len(anterior) == 1:
                conectar(
                    anterior[0],
                    derecha,
                    tipo,
                    "USING" if using else "NATURAL",
                    condicion,
                    "La unión es explícita; las columnas compartidas no se verifican.",
                    sintactico=True,
                )
            else:
                pendiente(
                    tipo,
                    condicion,
                    "El lado izquierdo contiene varias fuentes o no pudo identificarse.",
                )
        elif partes or not any(frozenset((a, derecha)) in pares_where for a in anterior):
            if len(anterior) == 1:
                conectar(
                    anterior[0],
                    derecha,
                    tipo,
                    "FROM / JOIN",
                    "",
                    "Enlace sintáctico sin condición explícita de unión.",
                    sintactico=True,
                )
            else:
                pendiente(tipo, "", "No hay una condición que identifique una fuente izquierda.")
        anterior.append(derecha)

    bloque["fuentes"] = list(fuentes.values())
    bloque["aristas"] = list(pares.values())
    return bloque


def construir_relaciones(consulta: str, dialecto: str) -> dict:
    arbol = interpretar_consulta(consulta, dialecto)
    copia = arbol.copy()
    originales = dict(zip((id(n) for n in copia.walk()), arbol.walk(), strict=True))
    orden = {id(n): i for i, n in enumerate(copia.walk())}
    # Oracle y PostgreSQL tienen reglas convencionales de plegado de identificadores.
    # En los demás dialectos no suponemos una determinada configuración de colación.
    if dialecto in {"oracle", "postgres"}:
        normalize_identifiers(copia, dialect=dialecto)
    ambitos = sorted(traverse_scope(copia), key=lambda a: orden[id(a.expression)])
    visibles = ambitos[:MAX_BLOQUES]
    ids = {id(a.expression): i for i, a in enumerate(visibles, 1)}
    bloques = [
        _construir_bloque(
            a, ids[id(a.expression)], ids, lambda n: originales.get(id(n), n), dialecto
        )
        for a in visibles
    ]
    return {
        "bloques": bloques,
        "total_bloques": len(ambitos),
        "truncado": len(ambitos) > len(visibles) or any(b["truncado"] for b in bloques),
    }
