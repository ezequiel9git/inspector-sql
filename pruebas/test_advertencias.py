import pytest

from aplicacion import crear_aplicacion
from aplicacion.servicios import advertencias
from aplicacion.servicios.advertencias import inspeccionar_consulta


@pytest.fixture
def cliente():
    with crear_aplicacion().test_client() as cliente_pruebas:
        yield cliente_pruebas


def codigos(sql, dialecto="oracle"):
    return [h["codigo"] for h in inspeccionar_consulta(sql, dialecto)["hallazgos"]]


def hallazgo(sql, codigo, dialecto="oracle"):
    return next(
        h for h in inspeccionar_consulta(sql, dialecto)["hallazgos"] if h["codigo"] == codigo
    )


@pytest.mark.parametrize(
    ("sql", "codigo"),
    [
        ("SELECT * FROM t", "SQL001"),
        ("SELECT t.* FROM t", "SQL001"),
        ("SELECT t.id FROM t CROSS JOIN u", "SQL002"),
        ("SELECT t.id FROM t LEFT JOIN u", "SQL002"),
        ("SELECT t.id FROM t JOIN u WHERE t.id=u.id", "SQL002"),
        ("SELECT t.id FROM t, u", "SQL003"),
        ("SELECT t.id FROM t, u WHERE t.id=u.id(+)", "SQL003"),
        ("SELECT t.id FROM t JOIN u ON 1=1", "SQL004"),
        ("SELECT id FROM t WHERE UPPER(nombre)='A'", "SQL005"),
        ("SELECT id FROM t WHERE TRUNC(fecha)=TRUNC(:P_FECHA)", "SQL005"),
        ("SELECT t.id FROM t JOIN u ON LOWER(t.nombre)=u.nombre", "SQL005"),
        ("SELECT id FROM t WHERE id NOT IN (SELECT id FROM u)", "SQL006"),
        ("SELECT id FROM t WHERE id NOT IN (:P_ID, 2)", "SQL006"),
        ("SELECT id FROM t WHERE id NOT IN (1, NULL)", "SQL007"),
        ("SELECT id FROM t WHERE nombre NOT IN ('')", "SQL007"),
        ("SELECT id FROM t WHERE bloque=NULL", "SQL008"),
        ("SELECT id FROM t WHERE NULL<>bloque", "SQL008"),
        ("SELECT id FROM t WHERE nombre=''", "SQL008"),
        ("SELECT DISTINCT id FROM t", "SQL009"),
        ("SELECT id FROM t WHERE id=2 AND id=2", "SQL010"),
        ("SELECT id FROM t WHERE id=2 OR (id=2 OR id=3)", "SQL010"),
        ("SELECT id FROM t WHERE nombre LIKE '%ANA'", "SQL011"),
        ("SELECT id FROM t WHERE nombre LIKE '_ANA'", "SQL011"),
        ("SELECT id FROM t FETCH FIRST 5 ROWS ONLY", "SQL012"),
        ("SELECT id FROM t WHERE 1=1", "SQL013"),
        ("SELECT t.id FROM t LEFT JOIN u ON t.id=u.id WHERE u.activo='S'", "SQL014"),
    ],
)
def test_reglas_positivas(sql, codigo):
    assert codigo in codigos(sql)


@pytest.mark.parametrize(
    ("sql", "ausente", "dialecto"),
    [
        ("SELECT COUNT(*) FROM t", "SQL001", "oracle"),
        ("SELECT a FROM t WHERE EXISTS (SELECT * FROM u WHERE u.id=t.id)", "SQL001", "oracle"),
        ("SELECT id FROM t WHERE mensaje='SELECT * FROM t'", "SQL001", "oracle"),
        ("SELECT id FROM t -- SELECT *", "SQL001", "oracle"),
        ("SELECT t.id FROM t JOIN u ON t.id=u.id", "SQL002", "oracle"),
        ("SELECT t.id FROM t JOIN u USING (id)", "SQL003", "oracle"),
        ("SELECT t.id FROM t NATURAL LEFT JOIN u", "SQL003", "oracle"),
        ("SELECT t.id FROM t CROSS APPLY fn(t.id) f", "SQL002", "tsql"),
        ("SELECT t.id FROM t LEFT JOIN LATERAL (SELECT a FROM u) f ON TRUE", "SQL004", "postgres"),
        ("SELECT UPPER(nombre) FROM t", "SQL005", "oracle"),
        ("SELECT id FROM t WHERE fecha >= TRUNC(:P_FECHA)", "SQL005", "oracle"),
        ("SELECT id FROM t WHERE id NOT IN (1, 2, -3)", "SQL006", "oracle"),
        ("SELECT id FROM t WHERE id IN (1, NULL)", "SQL007", "oracle"),
        ("SELECT id FROM t WHERE id IS NULL", "SQL008", "oracle"),
        ("SELECT id FROM t WHERE id IS NOT NULL", "SQL008", "oracle"),
        ("SELECT id FROM t WHERE nombre=''", "SQL008", "postgres"),
        ("SELECT id FROM t WHERE id=1 AND (id=2 OR id=1)", "SQL010", "oracle"),
        ("SELECT id FROM t WHERE nombre LIKE 'ANA%'", "SQL011", "oracle"),
        ("SELECT id FROM t WHERE nombre LIKE '%%' ESCAPE '!'", "SQL011", "postgres"),
        ("SELECT id FROM t ORDER BY id FETCH FIRST 5 ROWS ONLY", "SQL012", "oracle"),
        ("SELECT id FROM t WHERE EXISTS (SELECT id FROM u LIMIT 1)", "SQL012", "postgres"),
        ("SELECT id FROM t WHERE activo=TRUE", "SQL013", "postgres"),
        ("SELECT t.id FROM t LEFT JOIN u ON t.id=u.id WHERE u.id IS NULL", "SQL014", "oracle"),
        ("SELECT t.id FROM t LEFT JOIN u ON t.id=u.id WHERE u.id=1 OR t.id=2", "SQL014", "oracle"),
        ("SELECT t.id FROM t LEFT JOIN u ON t.id=u.id AND u.activo='S'", "SQL014", "oracle"),
    ],
)
def test_evitar_falsos_positivos(sql, ausente, dialecto):
    assert ausente not in codigos(sql, dialecto)


@pytest.mark.parametrize(
    ("dialecto", "sql"),
    [
        ("oracle", "SELECT id FROM t FETCH FIRST 10 ROWS ONLY"),
        ("postgres", "SELECT id FROM t LIMIT 10"),
        ("mysql", "SELECT id FROM t LIMIT 10"),
        ("tsql", "SELECT TOP 10 id FROM t"),
        ("sqlite", "SELECT id FROM t LIMIT 10"),
    ],
)
def test_dialectos_limite_sin_orden(dialecto, sql):
    assert "SQL012" in codigos(sql, dialecto)


def test_severidad_uniones():
    assert hallazgo("SELECT t.id FROM t, u", "SQL003")["nivel"] == "alta"
    assert hallazgo("SELECT t.id FROM t, u WHERE t.id=u.id", "SQL003")["nivel"] == "media"


def test_cte_y_subquery_no_se_duplican():
    sql = "WITH c AS (SELECT * FROM t) SELECT id FROM c WHERE id IN (SELECT id FROM u WHERE z=NULL)"
    revision = inspeccionar_consulta(sql, "oracle")
    assert revision["bloques"] == 3
    assert revision["bloques_revisados"] == 3
    assert codigos(sql).count("SQL001") == 1
    assert codigos(sql).count("SQL008") == 1
    assert {h["bloque"] for h in revision["hallazgos"]} == {2, 3}


def test_operacion_conjunto_paginada():
    assert "SQL012" in codigos("SELECT id FROM t UNION ALL SELECT id FROM u LIMIT 10", "postgres")
    assert "SQL012" not in codigos(
        "SELECT id FROM t UNION ALL SELECT id FROM u ORDER BY id LIMIT 10", "postgres"
    )


def test_referencia_real():
    sql = "\nSELECT\n    t.*\nFROM t"
    resultado = hallazgo(sql, "SQL001")
    assert resultado["ubicacion"] == {"linea": 3, "columna": 5}
    assert resultado["fragmento"] == "t.*"


def test_repetida_una_sola_vez():
    sql = "SELECT id FROM t WHERE id=1 AND id=1 AND id=1"
    assert codigos(sql).count("SQL010") == 1


def test_sin_hallazgos():
    resultado = inspeccionar_consulta("SELECT id, nombre FROM empleados WHERE activo='S'", "oracle")
    assert resultado["total"] == 0
    assert resultado["hallazgos"] == []
    assert resultado["totales"] == {"alta": 0, "media": 0, "informativa": 0}
    assert resultado["reglas"] == 14


def test_orden_y_conteos():
    sql = "SELECT DISTINCT * FROM t WHERE UPPER(a) LIKE '%x' AND b=NULL"
    resultado = inspeccionar_consulta(sql, "oracle")
    assert resultado["total"] == 5
    assert resultado["totales"] == {"alta": 1, "media": 2, "informativa": 2}
    assert [h["nivel"] for h in resultado["hallazgos"]] == [
        "alta",
        "media",
        "media",
        "informativa",
        "informativa",
    ]
    assert all(h["explicacion"] and h["recomendacion"] for h in resultado["hallazgos"])


def test_limite_hallazgos_prioriza_alta(monkeypatch):
    monkeypatch.setattr(advertencias, "MAX_HALLAZGOS", 1)
    resultado = inspeccionar_consulta("SELECT * FROM t WHERE a=NULL", "oracle")
    assert resultado["truncado"]
    assert resultado["total"] == 2
    assert len(resultado["hallazgos"]) == 1
    assert resultado["hallazgos"][0]["nivel"] == "alta"


def test_limite_bloques(monkeypatch):
    monkeypatch.setattr(advertencias, "MAX_BLOQUES", 1)
    resultado = inspeccionar_consulta("WITH c AS (SELECT * FROM t) SELECT id FROM c", "oracle")
    assert resultado["truncado"]
    assert resultado["bloques"] == 2
    assert resultado["bloques_revisados"] == 1
    assert resultado["total"] == 0


def test_api_advertencias(cliente):
    respuesta = cliente.post("/api/advertencias", json={"consulta": "SELECT * FROM t WHERE a=NULL"})
    assert respuesta.status_code == 200
    assert respuesta.json["correcto"]
    assert respuesta.json["resultado"]["total"] == 2


@pytest.mark.parametrize(
    "datos",
    [
        {"consulta": ""},
        {"consulta": []},
        {"consulta": "a" * 50_001},
        {"consulta": "DELETE FROM t"},
        {"consulta": "SELECT 1; SELECT 2"},
        {"consulta": "SELECT 1", "dialecto": "inventado"},
    ],
)
def test_api_rechaza_entrada(cliente, datos):
    respuesta = cliente.post("/api/advertencias", json=datos)
    assert respuesta.status_code == 400
    assert not respuesta.json["correcto"]


def test_api_error_localizado(cliente):
    respuesta = cliente.post("/api/advertencias", json={"consulta": "\nSELECT nombre\nFROM )"})
    assert respuesta.status_code == 400
    assert respuesta.json["ubicacion"] == {"linea": 3, "columna": 6, "longitud": 1}


def test_api_sin_json(cliente):
    assert cliente.post("/api/advertencias", data="SELECT 1").status_code == 400
