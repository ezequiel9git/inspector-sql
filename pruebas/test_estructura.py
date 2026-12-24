import pytest

from aplicacion import crear_aplicacion
from aplicacion.servicios.analizador import analizar_consulta


def analizar(consulta, dialecto="oracle"):
    return analizar_consulta(consulta, dialecto)


def test_cte_no_es_tabla_externa():

    r = analizar("WITH activos AS (SELECT id FROM empleados) SELECT id FROM ACTIVOS")

    assert r["metricas"]["tablas"] == 1
    assert r["metricas"]["ctes"] == 1
    assert r["metricas"]["bloques_select"] == 2

    assert any(f["tipo"] == "CTE" for f in r["detalle"]["fuentes"])


def test_tabla_repetida_y_esquemas_distintos():

    r = analizar("SELECT a.id FROM rrhh.empleados a JOIN RRHH.EMPLEADOS b ON a.id=b.id")

    assert r["metricas"]["tablas"] == 2
    assert r["metricas"]["tablas_unicas"] == 1

    r = analizar("SELECT a.id FROM rrhh.empleados a JOIN ventas.empleados b ON a.id=b.id")

    assert r["metricas"]["tablas_unicas"] == 2


def test_identificadores_entre_comillas():

    r = analizar('SELECT a.id FROM "Empleados" a JOIN empleados b ON a.id=b.id')

    assert r["metricas"]["tablas_unicas"] == 2


def test_union_left_y_using():

    r = analizar("SELECT a.id FROM a LEFT JOIN b ON a.id=b.id JOIN c USING(id)")

    uniones = r["detalle"]["uniones"]

    assert uniones[0]["tipo"] == "LEFT JOIN"
    assert uniones[0]["condicion"] == "a.id = b.id"
    assert uniones[1]["condicion"] == "USING (id)"


def test_referencias_por_clausula():

    r = analizar("SELECT nombre FROM empleados WHERE activo='S' ORDER BY nombre")

    assert {c["clausula"] for c in r["detalle"]["columnas"]} == {
        "SELECT",
        "WHERE",
        "ORDER BY",
    }

    assert r["metricas"]["referencias_columnas"] == 3


def test_agregaciones_y_parametros():

    r = analizar(
        "SELECT NVL(AVG(salario), 0) FROM empleados "
        "WHERE alta >= :P_FECHA OR baja >= :P_FECHA "
        "HAVING COUNT(*) > 2"
    )

    assert r["metricas"]["funciones_agregacion"] == 2
    assert r["metricas"]["parametros"] == 2

    assert {p["nombre"] for p in r["detalle"]["parametros"]} == {"P_FECHA"}


def test_subconsulta_exists_y_referencia_exterior():

    r = analizar(
        "SELECT e.id FROM empleados e WHERE EXISTS "
        "(SELECT 1 FROM proyectos p "
        "WHERE p.id_empleado=e.id)"
    )

    assert r["metricas"]["subconsultas"] == 1

    assert any(c["referencia_exterior"] == "Posible" for c in r["detalle"]["columnas"])


def test_fuente_derivada():

    r = analizar("SELECT a.id FROM (SELECT id FROM empleados) a")

    assert r["metricas"]["tablas"] == 1
    assert r["metricas"]["subconsultas"] == 1

    assert any(f["tipo"] == "Derivada" for f in r["detalle"]["fuentes"])


def test_union_all():

    r = analizar("SELECT id FROM a UNION ALL SELECT id FROM b")

    assert r["tipo"] == "UNION"
    assert r["metricas"]["tablas"] == 2
    assert r["metricas"]["bloques_select"] == 2
    assert r["metricas"]["operaciones_conjunto"] == 1


@pytest.mark.parametrize(
    "dialecto",
    ["oracle", "postgres", "mysql", "tsql", "sqlite"],
)
def test_dialectos(dialecto):

    r = analizar(
        "SELECT id FROM empleados",
        dialecto,
    )

    assert r["metricas"]["tablas"] == 1


def test_api_devuelve_detalle():

    with crear_aplicacion().test_client() as cliente:
        respuesta = cliente.post(
            "/api/analizar",
            json={
                "consulta": "SELECT COUNT(*) FROM empleados",
                "dialecto": "oracle",
            },
        )

    assert respuesta.status_code == 200

    assert respuesta.get_json()["resultado"]["detalle"]["funciones"][0]["nombre"] == "COUNT"
