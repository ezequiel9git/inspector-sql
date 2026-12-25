import pytest

from aplicacion import crear_aplicacion
from aplicacion.servicios.consultas import interpretar_consulta


@pytest.fixture
def cliente():
    with crear_aplicacion().test_client() as cliente:
        yield cliente


@pytest.mark.parametrize(
    ("metodo", "ruta", "codigo"),
    (("get", "/api/inexistente", 404), ("get", "/api/analizar", 405)),
)
@pytest.mark.parametrize("idioma", ("es", "en"))
def test_errores_http_de_api(cliente, metodo, ruta, codigo, idioma):
    respuesta = getattr(cliente, metodo)(ruta, headers={"X-Inspector-Idioma": idioma})
    assert respuesta.status_code == codigo
    assert respuesta.is_json
    assert respuesta.json["correcto"] is False
    assert respuesta.headers["Content-Language"] == idioma
    assert respuesta.headers["Cache-Control"] == "no-store"
    if codigo == 405:
        assert "POST" in respuesta.headers["Allow"]
    mensajes = {
        (404, "es"): "La ruta solicitada no existe.",
        (404, "en"): "The requested route does not exist.",
        (405, "es"): "El método HTTP no está permitido en esta ruta.",
        (405, "en"): "The HTTP method is not allowed on this route.",
    }
    assert respuesta.json["error"] == mensajes[codigo, idioma]


@pytest.mark.parametrize("idioma", ("es", "en"))
def test_limite_del_cuerpo_en_json(cliente, idioma):
    cliente.application.config["MAX_CONTENT_LENGTH"] = 512
    respuesta = cliente.post(
        "/api/analizar",
        json={"consulta": "SELECT '" + "a" * 1000 + "'"},
        headers={"X-Inspector-Idioma": idioma},
    )
    assert respuesta.status_code == 413
    assert respuesta.json["correcto"] is False
    assert respuesta.headers["Content-Language"] == idioma
    esperado = {
        "es": "La petición supera el tamaño máximo permitido.",
        "en": "The request exceeds the maximum allowed size.",
    }
    assert respuesta.json["error"] == esperado[idioma]


@pytest.mark.parametrize("host", ("localhost:5000", "127.0.0.1:5000"))
def test_hosts_locales_admitidos(cliente, host):
    assert cliente.get("/api/estado", headers={"Host": host}).status_code == 200


def test_rechazar_host_externo(cliente):
    respuesta = cliente.get("/api/estado", headers={"Host": "ejemplo.test"})
    assert respuesta.status_code == 400
    assert respuesta.json["correcto"] is False


@pytest.mark.parametrize("ruta", ("/", "/api/estado", "/api/inexistente", "/static/js/temas.js"))
def test_cabeceras_de_proteccion(cliente, ruta):
    respuesta = cliente.get(ruta)
    assert respuesta.headers["X-Content-Type-Options"] == "nosniff"
    assert respuesta.headers["X-Frame-Options"] == "DENY"
    assert respuesta.headers["Referrer-Policy"] == "no-referrer"
    politica = respuesta.headers["Content-Security-Policy"]
    assert "script-src 'self'" in politica
    assert "frame-ancestors 'none'" in politica
    assert "unsafe-eval" not in politica
    if ruta.startswith("/api/"):
        assert respuesta.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize(
    "ruta", ("analizar", "formatear", "advertencias", "relaciones", "jasperreports")
)
def test_unicode_invalido_no_provoca_error_interno(cliente, ruta):
    respuesta = cliente.post(f"/api/{ruta}", json={"consulta": "SELECT '\ud800'"})
    assert respuesta.status_code == 400
    assert respuesta.json == {
        "correcto": False,
        "error": "La consulta contiene caracteres Unicode no válidos.",
    }


def test_comparador_identifica_consulta_unicode_invalida(cliente):
    respuesta = cliente.post(
        "/api/comparar",
        json={"consulta_a": "SELECT 1", "consulta_b": "SELECT '\ud800'"},
    )
    assert respuesta.status_code == 400
    assert respuesta.json["consulta"] == "b"


def test_unicode_valido_y_limite_coherente_con_editor(cliente):
    cliente.application.config["LONGITUD_MAXIMA_CONSULTA"] = 11
    assert cliente.post("/api/analizar", json={"consulta": "SELECT '😀'"}).status_code == 200
    respuesta = cliente.post("/api/analizar", json={"consulta": "SELECT '😀😀'"})
    assert respuesta.status_code == 400
    assert respuesta.json["error"] == "La consulta supera la longitud máxima permitida."


@pytest.mark.parametrize(
    ("sql", "dialecto"),
    (
        ("SELECT * INTO destino FROM origen", "tsql"),
        ("WITH borradas AS (DELETE FROM clientes RETURNING id) SELECT * FROM borradas", "postgres"),
        (
            "WITH cambios AS (UPDATE clientes SET id = 1 RETURNING id) SELECT * FROM cambios",
            "postgres",
        ),
    ),
)
def test_rechazar_escritura_en_consulta_select(cliente, sql, dialecto):
    with pytest.raises(ValueError, match="únicamente admite consultas SELECT"):
        interpretar_consulta(sql, dialecto)
    respuesta = cliente.post("/api/analizar", json={"consulta": sql, "dialecto": dialecto})
    assert respuesta.status_code == 400


@pytest.mark.parametrize("ruta", ("analizar", "formatear", "advertencias", "relaciones"))
def test_restriccion_select_compartida(cliente, ruta):
    respuesta = cliente.post(
        f"/api/{ruta}",
        json={"consulta": "SELECT * INTO copia FROM origen", "dialecto": "tsql"},
    )
    assert respuesta.status_code == 400


def test_consulta_select_con_cte_y_union_sigue_admitida(cliente):
    respuesta = cliente.post(
        "/api/analizar",
        json={"consulta": "WITH c AS (SELECT 1 AS id) SELECT id FROM c UNION ALL SELECT 2"},
    )
    assert respuesta.status_code == 200
