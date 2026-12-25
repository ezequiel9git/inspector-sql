import pytest

from aplicacion import crear_aplicacion


@pytest.fixture
def cliente():
    """Proporciona un cliente HTTP de pruebas."""

    aplicacion = crear_aplicacion()

    aplicacion.config.update(TESTING=True)

    with aplicacion.test_client() as cliente_pruebas:
        yield cliente_pruebas


def test_pagina_principal(cliente):

    respuesta = cliente.get("/")

    assert respuesta.status_code == 200
    assert b"Inspector SQL" in respuesta.data


def test_estado_servidor(cliente):

    respuesta = cliente.get("/api/estado")

    assert respuesta.status_code == 200
    assert respuesta.get_json()["correcto"] is True


def test_analizar_consulta_valida(cliente):

    respuesta = cliente.post(
        "/api/analizar",
        json={
            "consulta": "SELECT nombre FROM empleados",
            "dialecto": "oracle",
        },
    )

    datos = respuesta.get_json()

    assert respuesta.status_code == 200
    assert datos["correcto"] is True
    assert datos["resultado"]["metricas"]["tablas"] == 1
    assert datos["resultado"]["metricas"]["columnas"] == 1
    assert datos["resultado"]["tablas"][0]["nombre"] == "empleados"


def test_rechazar_consulta_vacia(cliente):

    respuesta = cliente.post(
        "/api/analizar",
        json={
            "consulta": "",
            "dialecto": "oracle",
        },
    )

    assert respuesta.status_code == 400
    assert respuesta.get_json()["correcto"] is False


def test_rechazar_dialecto_desconocido(cliente):

    respuesta = cliente.post(
        "/api/analizar",
        json={
            "consulta": "SELECT nombre FROM empleados",
            "dialecto": "desconocido",
        },
    )

    assert respuesta.status_code == 400


def test_rechazar_sentencia_no_select(cliente):

    respuesta = cliente.post(
        "/api/analizar",
        json={
            "consulta": "DELETE FROM empleados",
            "dialecto": "oracle",
        },
    )

    assert respuesta.status_code == 400


def test_rechazar_sql_incorrecto(cliente):

    respuesta = cliente.post(
        "/api/analizar",
        json={
            "consulta": "SELECT nombre FROM (",
            "dialecto": "oracle",
        },
    )

    assert respuesta.status_code == 400


def test_rechazar_varias_sentencias(cliente):

    respuesta = cliente.post(
        "/api/analizar",
        json={
            "consulta": ("SELECT nombre FROM empleados; SELECT nombre FROM departamentos;"),
            "dialecto": "oracle",
        },
    )

    assert respuesta.status_code == 400


def test_rechazar_peticion_sin_json(cliente):

    respuesta = cliente.post(
        "/api/analizar",
        data="SELECT nombre FROM empleados",
    )

    assert respuesta.status_code == 400


def test_rechazar_consulta_demasiado_larga(cliente):

    respuesta = cliente.post(
        "/api/analizar",
        json={
            "consulta": "A" * 50_001,
            "dialecto": "oracle",
        },
    )

    assert respuesta.status_code == 400


def test_error_sintactico_incluye_posicion():
    with crear_aplicacion().test_client() as cliente:
        respuesta = cliente.post(
            "/api/analizar",
            json={"consulta": "\nSELECT nombre\nFROM )", "dialecto": "oracle"},
        )

    assert respuesta.status_code == 400
    assert respuesta.get_json()["ubicacion"] == {"linea": 3, "columna": 6, "longitud": 1}


def test_error_no_sintactico_no_inventa_posicion():
    with crear_aplicacion().test_client() as cliente:
        respuesta = cliente.post(
            "/api/analizar",
            json={"consulta": "DELETE FROM empleados", "dialecto": "oracle"},
        )

    assert respuesta.status_code == 400
    assert respuesta.get_json().get("ubicacion") is None


def test_analizar_comentario_despues_del_punto_y_coma(cliente):
    respuesta = cliente.post(
        "/api/analizar",
        json={"consulta": "SELECT nombre FROM empleados; -- comentario final"},
    )
    assert respuesta.status_code == 200
    assert respuesta.get_json()["correcto"] is True
