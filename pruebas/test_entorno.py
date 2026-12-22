import sqlglot
from sqlglot import exp


def test_analizar_consulta_oracle():
    consulta = """
        SELECT nombre, apellidos
        FROM empleados
        WHERE activo = 'S'
    """

    arbol = sqlglot.parse_one(
        consulta,
        read="oracle",
    )

    assert isinstance(arbol, exp.Select)


def test_identificar_tablas():
    consulta = """
        SELECT e.nombre, d.denominacion
        FROM empleados e
        JOIN departamentos d
            ON e.id_departamento = d.id_departamento
    """

    arbol = sqlglot.parse_one(
        consulta,
        read="oracle",
    )

    tablas = {tabla.name for tabla in arbol.find_all(exp.Table)}

    assert tablas == {
        "empleados",
        "departamentos",
    }


def test_identificar_columnas_seleccionadas():
    consulta = """
        SELECT nombre, apellidos
        FROM empleados
    """

    arbol = sqlglot.parse_one(
        consulta,
        read="oracle",
    )

    columnas = [expresion.name for expresion in arbol.expressions]

    assert columnas == [
        "nombre",
        "apellidos",
    ]
