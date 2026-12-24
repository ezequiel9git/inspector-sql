import sqlglot

from aplicacion import crear_aplicacion
from aplicacion.servicios.arbol_sintactico import construir_arbol


def test_identificar_nodo_raiz():

    arbol = sqlglot.parse_one(
        "SELECT nombre FROM empleados",
        read="oracle",
    )

    resultado = construir_arbol(arbol)

    assert resultado["raiz"]["tipo"] == "Select"


def test_identificar_nodos_hijos():

    arbol = sqlglot.parse_one(
        "SELECT nombre FROM empleados",
        read="oracle",
    )

    resultado = construir_arbol(arbol)

    tipos = {hijo["tipo"] for hijo in resultado["raiz"]["hijos"]}

    assert "Column" in tipos
    assert "From" in tipos


def test_contabilizar_nodos():

    arbol = sqlglot.parse_one(
        "SELECT nombre FROM empleados",
        read="oracle",
    )

    resultado = construir_arbol(arbol)

    assert resultado["metricas"]["nodos"] == len(list(arbol.walk()))


def test_calcular_profundidad():

    arbol = sqlglot.parse_one(
        "SELECT nombre FROM empleados",
        read="oracle",
    )

    resultado = construir_arbol(arbol)

    assert resultado["metricas"]["profundidad"] == 3


def test_arbol_no_truncado():

    arbol = sqlglot.parse_one(
        "SELECT nombre FROM empleados",
        read="oracle",
    )

    resultado = construir_arbol(arbol)

    assert resultado["truncado"] is False


def test_identificar_arbol_truncado(monkeypatch):

    monkeypatch.setattr(
        "aplicacion.servicios.arbol_sintactico.LIMITE_NODOS_VISUALIZACION",
        2,
    )

    arbol = sqlglot.parse_one(
        "SELECT nombre FROM empleados",
        read="oracle",
    )

    resultado = construir_arbol(arbol)

    assert resultado["truncado"] is True
    assert resultado["metricas"]["nodos"] == 2


def test_limitar_profundidad(monkeypatch):

    monkeypatch.setattr(
        "aplicacion.servicios.arbol_sintactico.LIMITE_PROFUNDIDAD_VISUALIZACION",
        1,
    )

    arbol = sqlglot.parse_one(
        "SELECT nombre FROM empleados",
        read="oracle",
    )

    resultado = construir_arbol(arbol)

    assert resultado["truncado"] is True
    assert resultado["metricas"]["profundidad"] == 1


def test_api_devuelve_arbol_sintactico():

    aplicacion = crear_aplicacion()

    aplicacion.config.update(TESTING=True)

    with aplicacion.test_client() as cliente:
        respuesta = cliente.post(
            "/api/analizar",
            json={
                "consulta": "SELECT nombre FROM empleados",
                "dialecto": "oracle",
            },
        )

        assert respuesta.status_code == 200

        datos = respuesta.get_json()

        ast = datos["resultado"]["ast"]

        assert ast["raiz"]["tipo"] == "Select"
        assert ast["metricas"]["nodos"] > 0
