from sqlglot import exp

LIMITE_NODOS_VISUALIZACION = 1000
LIMITE_PROFUNDIDAD_VISUALIZACION = 40


def obtener_valor_nodo(nodo: exp.Expression) -> str:
    """Obtiene un valor descriptivo para determinados nodos."""

    if isinstance(nodo, exp.Identifier):
        return nodo.name

    if isinstance(nodo, exp.Literal):
        return nodo.sql()

    if isinstance(nodo, exp.Table):
        return nodo.name

    if isinstance(nodo, exp.Column):
        return nodo.sql()

    if isinstance(nodo, exp.Func):
        return nodo.sql_name()

    return ""


def construir_arbol(arbol: exp.Expression) -> dict:
    """Transforma un AST en una estructura serializable."""

    total_nodos = 0
    profundidad_maxima = 0
    truncado = False

    def convertir(
        nodo: exp.Expression,
        profundidad: int,
        argumento: str = "",
    ) -> dict:

        nonlocal total_nodos
        nonlocal profundidad_maxima
        nonlocal truncado

        total_nodos += 1

        profundidad_maxima = max(
            profundidad_maxima,
            profundidad,
        )

        hijos = []

        for nombre_argumento, valor in nodo.args.items():
            if isinstance(valor, exp.Expression):
                elementos = [valor]

            elif isinstance(valor, list):
                elementos = [elemento for elemento in valor if isinstance(elemento, exp.Expression)]

            else:
                continue

            for elemento in elementos:
                if (
                    total_nodos >= LIMITE_NODOS_VISUALIZACION
                    or profundidad >= LIMITE_PROFUNDIDAD_VISUALIZACION
                ):
                    truncado = True
                    break

                hijos.append(
                    convertir(
                        elemento,
                        profundidad + 1,
                        nombre_argumento,
                    )
                )

        return {
            "tipo": type(nodo).__name__,
            "argumento": argumento,
            "valor": obtener_valor_nodo(nodo),
            "hijos": hijos,
        }

    raiz = convertir(arbol, 0)

    return {
        "raiz": raiz,
        "metricas": {
            "nodos": total_nodos,
            "profundidad": profundidad_maxima,
        },
        "truncado": truncado,
    }
