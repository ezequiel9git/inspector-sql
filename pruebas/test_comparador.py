import pytest

from aplicacion import crear_aplicacion
from aplicacion.servicios import comparador
from aplicacion.servicios.comparador import comparar_consultas


@pytest.fixture
def cliente():
    with crear_aplicacion().test_client() as cliente_pruebas:
        yield cliente_pruebas


def cambios(resultado):
    return [
        cambio
        for categoria in resultado["estructura"]["categorias"]
        for cambio in categoria["cambios"]
    ]


def test_identicas():
    resultado = comparar_consultas("SELECT a FROM t", "SELECT a FROM t", "oracle")
    assert resultado["clasificacion"] == "identicas"
    assert resultado["estructura"]["mismo_ast"] is True
    assert resultado["textual"]["iguales"] == 1
    assert cambios(resultado) == []


@pytest.mark.parametrize("dialecto", ["oracle", "postgres", "mysql", "tsql", "sqlite"])
def test_formato_distinto_mismo_ast(dialecto):
    resultado = comparar_consultas("select a,b from t;", "SELECT\n a, b\nFROM t", dialecto)
    assert resultado["clasificacion"] == "mismo_ast"
    assert resultado["estructura"]["mismo_ast"] is True
    assert resultado["textual"]["agregadas"] == 2


def test_comentarios_sin_cambio_ast():
    resultado = comparar_consultas("SELECT a FROM t;", "SELECT a FROM t; -- nota", "oracle")
    assert resultado["clasificacion"] == "mismo_ast"
    assert resultado["textual"]["modificadas"] == 1


@pytest.mark.parametrize("dialecto", ["oracle", "postgres"])
def test_identificadores_sin_comillas_normalizados(dialecto):
    resultado = comparar_consultas("select a from t", "SELECT A FROM T", dialecto)
    assert resultado["clasificacion"] == "mismo_ast"


def test_identificadores_entre_comillas_no_se_normalizan():
    resultado = comparar_consultas('SELECT "a" FROM t', 'SELECT "A" FROM t', "oracle")
    assert resultado["clasificacion"] == "estructura_distinta"


def test_mysql_no_suponemos_sistema_de_archivos():
    resultado = comparar_consultas("SELECT a FROM t", "SELECT a FROM T", "mysql")
    assert resultado["clasificacion"] == "estructura_distinta"
    assert cambios(resultado)[0]["clausula"] == "FROM"


@pytest.mark.parametrize(
    ("a", "b", "clausula"),
    [
        ("SELECT a FROM t", "SELECT a,b FROM t", "SELECT"),
        ("SELECT a,b FROM t", "SELECT b,a FROM t", "SELECT"),
        ("SELECT a FROM t", "SELECT a FROM u", "FROM"),
        ("SELECT a FROM t", "SELECT a FROM t WHERE a > 1", "WHERE"),
        ("SELECT a FROM t WHERE a > 1", "SELECT a FROM t WHERE a > 2", "WHERE"),
        ("SELECT a FROM t WHERE a = :P_ANNO", "SELECT a FROM t WHERE a = :P_ANNO2", "WHERE"),
        ("SELECT a FROM t WHERE a = 'S'", "SELECT a FROM t WHERE a = 's'", "WHERE"),
        ("SELECT a FROM t", "SELECT DISTINCT a FROM t", "DISTINCT"),
        ("SELECT a FROM t GROUP BY a", "SELECT a FROM t GROUP BY b", "GROUP BY"),
        ("SELECT a FROM t", "SELECT a FROM t ORDER BY a DESC", "ORDER BY"),
        (
            "SELECT a FROM t LEFT JOIN u ON t.id=u.id",
            "SELECT a FROM t INNER JOIN u ON t.id=u.id",
            "JOIN",
        ),
        ("SELECT a FROM t", "SELECT /*+ INDEX(t IX_T) */ a FROM t", "HINT"),
        (
            "SELECT a FROM t UNION SELECT a FROM u",
            "SELECT a FROM t UNION ALL SELECT a FROM u",
            "DISTINCT / ALL",
        ),
    ],
)
def test_clausulas_modificadas(a, b, clausula):
    resultado = comparar_consultas(a, b, "oracle")
    assert resultado["clasificacion"] == "estructura_distinta"
    assert clausula in [cambio["clausula"] for cambio in cambios(resultado)]


def test_cte_y_subconsulta():
    a = "WITH c AS (SELECT a FROM t) SELECT a FROM c WHERE a IN (SELECT a FROM u)"
    b = "WITH c AS (SELECT a FROM t WHERE a>1) SELECT a FROM c WHERE a IN (SELECT a FROM v)"
    resultado = comparar_consultas(a, b, "oracle")
    assert resultado["estructura"]["bloques_a"] == 3
    assert resultado["estructura"]["bloques_b"] == 3
    assert {c["bloque"] for c in cambios(resultado)} >= {1, 2, 3}
    assert "WITH" in {c["clausula"] for c in cambios(resultado)}


def test_lineas_diferentes():
    a = "SELECT a,\n b\nFROM t\nWHERE a=1"
    b = "SELECT a,\n b, c\nFROM t\nWHERE a=2\nORDER BY a"
    textual = comparar_consultas(a, b, "oracle")["textual"]
    assert textual["modificadas"] == 2
    assert textual["agregadas"] == 1
    assert textual["eliminadas"] == 0
    assert textual["iguales"] == 2
    assert [fila["tipo"] for fila in textual["filas"]] == [
        "igual",
        "modificada",
        "igual",
        "modificada",
        "agregada",
    ]
    ultima = textual["filas"][-1]
    assert ultima["numero_a"] is None
    assert ultima["numero_b"] == 5


def test_invertir_entradas():
    resultado = comparar_consultas("SELECT a\nFROM t\nWHERE a=1", "SELECT a\nFROM t", "oracle")
    assert resultado["textual"]["eliminadas"] == 1
    assert cambios(resultado)[0]["tipo"] == "eliminada"
    assert cambios(resultado)[0]["despues"] == ""


def test_limite_textual_sin_perder_estructura(monkeypatch):
    monkeypatch.setattr(comparador, "MAX_LINEAS", 2)
    resultado = comparar_consultas("SELECT\n a\nFROM t", "SELECT a FROM u", "oracle")
    assert not resultado["textual"]["disponible"]
    assert resultado["clasificacion"] == "estructura_distinta"
    assert "motivo" in resultado["textual"]


def test_priorizar_filas_modificadas(monkeypatch):
    monkeypatch.setattr(comparador, "MAX_FILAS", 2)
    resultado = comparar_consultas(
        "SELECT a\nFROM t\nWHERE a=1", "SELECT a\nFROM t\nWHERE a=2", "oracle"
    )
    assert resultado["textual"]["truncado"]
    assert resultado["textual"]["modificadas"] == 1
    assert resultado["textual"]["filas"][-1]["texto_b"] == "WHERE a=2"


def test_limitar_vista_estructural(monkeypatch):
    monkeypatch.setattr(comparador, "MAX_CAMBIOS", 1)
    resultado = comparar_consultas("SELECT a FROM t", "SELECT b FROM u WHERE b>1", "oracle")
    assert resultado["estructura"]["truncado"]
    assert resultado["estructura"]["total_cambios"] == 3
    assert len(cambios(resultado)) == 1


def test_api_comparar(cliente):
    respuesta = cliente.post(
        "/api/comparar", json={"consulta_a": "SELECT 1", "consulta_b": "SELECT 2"}
    )
    assert respuesta.status_code == 200
    assert respuesta.json["resultado"]["clasificacion"] == "estructura_distinta"


@pytest.mark.parametrize(
    ("datos", "lado"),
    [
        ({"consulta_a": "", "consulta_b": "SELECT 1"}, "a"),
        ({"consulta_a": "SELECT 1", "consulta_b": []}, "b"),
        ({"consulta_a": "SELECT 1", "consulta_b": "a" * 50_001}, "b"),
        ({"consulta_a": "DELETE FROM t", "consulta_b": "SELECT 1"}, "a"),
        ({"consulta_a": "SELECT 1", "consulta_b": "SELECT 1; SELECT 2"}, "b"),
    ],
)
def test_api_rechaza_entrada(cliente, datos, lado):
    respuesta = cliente.post("/api/comparar", json=datos)
    assert respuesta.status_code == 400
    assert not respuesta.json["correcto"]
    assert respuesta.json["consulta"] == lado


@pytest.mark.parametrize("lado", ["a", "b"])
def test_api_error_localizado(cliente, lado):
    datos = {"consulta_a": "SELECT 1", "consulta_b": "SELECT 2"}
    datos[f"consulta_{lado}"] = "\nSELECT nombre\nFROM )"
    respuesta = cliente.post("/api/comparar", json=datos)
    assert respuesta.status_code == 400
    assert respuesta.json["consulta"] == lado
    assert respuesta.json["ubicacion"] == {"linea": 3, "columna": 6, "longitud": 1}


def test_api_dialecto_desconocido(cliente):
    respuesta = cliente.post(
        "/api/comparar",
        json={"consulta_a": "SELECT 1", "consulta_b": "SELECT 2", "dialecto": "inventado"},
    )
    assert respuesta.status_code == 400


def test_api_sin_json(cliente):
    assert cliente.post("/api/comparar", data="SELECT 1").status_code == 400


def test_alinear_linea_modificada_junto_a_insercion():
    a = "SELECT a FROM t\nORDER BY t.nombre;"
    b = "SELECT a FROM t\nWHERE t.salario > 2000\nORDER BY t.salario DESC;"
    textual = comparar_consultas(a, b, "oracle")["textual"]
    assert textual["filas"][-2]["tipo"] == "agregada"
    assert textual["filas"][-1]["texto_a"].startswith("ORDER BY")
    assert textual["filas"][-1]["texto_b"].startswith("ORDER BY")
