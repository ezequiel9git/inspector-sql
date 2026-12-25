from html.parser import HTMLParser

import pytest

from aplicacion import crear_aplicacion
from aplicacion.servicios.jasperreports import inspeccionar_jasperreports

DIALECTOS = ("oracle", "postgres", "mysql", "tsql", "sqlite")


def inspeccionar(sql, dialecto="oracle"):
    return inspeccionar_jasperreports(sql, dialecto)


def codigos(resultado):
    return {d["codigo"] for d in resultado["diagnosticos"]}


def test_parametros_repetidos_y_ubicaciones():
    r = inspeccionar("SELECT id FROM t\nWHERE id=$P{ID}\nOR padre=$P{ID}")
    assert r["estado"] == "interpretado"
    assert r["parametros"] == [{"nombre": "ID", "usos": 2, "tipos": ["$P"], "lineas": [2, 3]}]
    assert r["apariciones"][0]["ubicacion"] == {"linea": 2, "columna": 10}
    assert r["metricas"]["valor"] == 2
    assert r["sql_referencia"] == "SELECT id FROM t\nWHERE id=:ISQL_JR_1\nOR padre=:ISQL_JR_2"
    assert len(r["referencias"]) == 2


@pytest.mark.parametrize("dialecto", DIALECTOS)
def test_dialectos(dialecto):
    r = inspeccionar("SELECT t.id FROM t WHERE t.id=$P{ID}", dialecto)
    assert r["estado"] == "interpretado"
    assert r["estructura"]["tablas"][0]["nombre"] == "t"


def test_conserva_parametro_sql_preexistente():
    r = inspeccionar("SELECT * FROM t WHERE id=:ISQL_JR_1 AND x=$P{X}")
    assert r["estado"] == "interpretado"
    assert ":ISQL_JR_1" in r["sql_referencia"]
    assert r["referencias"][0]["marcador"] != ":ISQL_JR_1"


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM t ORDER BY $P!{ORDEN}",
        "SELECT * FROM $P!{TABLA}",
        "$P!{CONSULTA}",
        "SELECT * FROM t WHERE id=$P{ID} $P!{FILTRO}",
    ],
)
def test_dinamico_no_inventa_sql(sql):
    r = inspeccionar(sql)
    assert r["estado"] == "bloqueado"
    assert r["sql_referencia"] is None
    assert r["estructura"] is None
    assert r["metricas"]["dinamicos"] == 1
    assert "SQL_DINAMICO" in codigos(r)


@pytest.mark.parametrize(
    ("funcion", "operador"),
    [
        ("IN", " IN ("),
        ("NOTIN", " NOT IN ("),
        ("EQUAL", " = "),
        ("NOTEQUAL", " <> "),
        ("LESS", " < "),
        ("LESS]", " <= "),
        ("GREATER", " > "),
        ("[GREATER", " >= "),
    ],
)
def test_funciones_x(funcion, operador):
    r = inspeccionar("SELECT * FROM t WHERE $X{" + funcion + ", t.id, IDS}")
    assert r["estado"] == "orientativo"
    assert operador in r["sql_referencia"]
    assert r["parametros"][0]["nombre"] == "IDS"
    assert "CONDICION_VARIABLE" in codigos(r)


@pytest.mark.parametrize(
    ("funcion", "inferior", "superior"),
    [
        ("BETWEEN", " > ", " < "),
        ("[BETWEEN", " >= ", " < "),
        ("BETWEEN]", " > ", " <= "),
        ("[BETWEEN]", " >= ", " <= "),
    ],
)
def test_rangos(funcion, inferior, superior):
    r = inspeccionar("SELECT * FROM t WHERE $X{" + funcion + ", fecha, INICIO, FIN}")
    assert r["estado"] == "orientativo"
    assert inferior in r["sql_referencia"] and superior in r["sql_referencia"]
    assert [p["nombre"] for p in r["parametros"]] == ["INICIO", "FIN"]


@pytest.mark.parametrize("separador", [",", ";", "|"])
def test_separadores_funciones(separador):
    r = inspeccionar(
        "SELECT * FROM t WHERE $X{" + separador.join(["IN", "t.id", "IDS", "false"]) + "}"
    )
    assert r["estado"] == "orientativo"
    assert r["parametros"][0]["nombre"] == "IDS"


@pytest.mark.parametrize(
    ("macro", "codigo"),
    [
        ("$X{PERSONALIZADA, t.id, ID}", "FUNCION_NO_ADMITIDA"),
        ("$X{IN, t.id}", "ARGUMENTOS_INVALIDOS"),
        ("$X{IN, t.id, }", "NOMBRE_INVALIDO"),
        ("$X{IN, t.id, ID, otra}", "ARGUMENTO_NO_ADMITIDO"),
        ("$X{EQUAL, UPPER(t.nombre), ID}", "COLUMNA_NO_ADMITIDA"),
        ("$P{}", "NOMBRE_INVALIDO"),
        ("$P{ID", "MARCA_INCOMPLETA"),
    ],
)
def test_expresiones_no_admitidas(macro, codigo):
    r = inspeccionar("SELECT * FROM t WHERE " + macro)
    assert r["estado"] == "bloqueado"
    assert r["sql_referencia"] is None
    assert codigo in codigos(r)


@pytest.mark.parametrize(
    ("sql", "dialecto", "contexto"),
    [
        ("SELECT '$P{ID}' FROM t", "oracle", "literal_identificador"),
        ('SELECT "$P{ID}" FROM t', "oracle", "literal_identificador"),
        ("SELECT q'[texto $P{ID}]' FROM t", "oracle", "literal_identificador"),
        ("SELECT 1 FROM t -- $P{ID}", "oracle", "comentario"),
        ("SELECT /* $P{ID} */ 1 FROM t", "oracle", "comentario"),
        ("SELECT $$texto $P{ID}$$", "postgres", "literal_identificador"),
        ("SELECT 1 # $P{ID}", "mysql", "comentario"),
        ("SELECT campo$P{ID} FROM t", "oracle", "adyacente"),
    ],
)
def test_contextos_no_interpretados(sql, dialecto, contexto):
    r = inspeccionar(sql, dialecto)
    assert r["estado"] == "bloqueado"
    assert r["apariciones"][0]["contexto"] == contexto
    assert "CONTEXTO_DUDOSO" in codigos(r)


def test_columna_delimitada():
    r = inspeccionar('SELECT * FROM t WHERE $X{IN,"t"."id",IDS}')
    assert r["estado"] == "orientativo"
    assert '"t"."id"' in r["sql_referencia"]


def test_parametro_utilizado_en_dos_tipos():
    r = inspeccionar("SELECT * FROM t WHERE id=$P{ID} AND $X{EQUAL,t.id,ID}")
    assert r["parametros"][0]["tipos"] == ["$P", "$X"]
    assert r["parametros"][0]["usos"] == 2


def test_incompleto_no_oculta_siguiente_marca():
    r = inspeccionar("SELECT $P{ROTO, $P{VALIDO} FROM t")
    assert r["metricas"]["apariciones"] == 2
    assert r["parametros"][0]["nombre"] == "VALIDO"
    assert r["estado"] == "bloqueado"


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM $P{TABLA}",
        "SELECT id AS $P{ALIAS} FROM t",
        "SELECT CAST(id AS $P{TIPO}) FROM t",
    ],
)
def test_parametro_valor_no_es_identificador(sql):
    r = inspeccionar(sql)
    assert r["estado"] == "error"
    assert r["estructura"] is None
    assert r["sql_referencia"] is None


@pytest.mark.parametrize("sql", ["DELETE FROM t", "SELECT 1; SELECT 2", "SELECT * FROM ("])
def test_sql_no_interpretable(sql):
    r = inspeccionar(sql)
    assert r["estado"] == "error"
    assert "SQL_NO_INTERPRETADO" in codigos(r)


def test_consulta_ordinaria():
    r = inspeccionar("SELECT 1", "sqlite")
    assert r["estado"] == "interpretado"
    assert r["metricas"]["parametros"] == 0
    assert r["sql_referencia"] == "SELECT 1"


def test_limite_expresiones():
    with pytest.raises(ValueError, match="500"):
        inspeccionar("SELECT " + ", ".join(["$P{ID}"] * 501))


def test_api_respuesta_estructura():
    with crear_aplicacion().test_client() as c:
        r = c.post("/api/jasperreports", json={"consulta": "SELECT * FROM t WHERE id=$P{ID}"})
    assert r.status_code == 200
    assert r.json["correcto"]
    assert r.json["resultado"]["estado"] == "interpretado"


def test_api_dinamico_devuelve_inventario():
    with crear_aplicacion().test_client() as c:
        r = c.post("/api/jasperreports", json={"consulta": "SELECT * FROM $P!{TABLA}"})
    assert r.status_code == 200
    assert r.json["resultado"]["parametros"][0]["nombre"] == "TABLA"
    assert r.json["resultado"]["estructura"] is None


@pytest.mark.parametrize(
    "datos",
    [
        {"consulta": ""},
        {"consulta": "SELECT 1", "dialecto": "inventado"},
        {"consulta": "x" * 50_001},
        {"consulta": 17},
    ],
)
def test_api_rechaza_entrada(datos):
    with crear_aplicacion().test_client() as c:
        r = c.post("/api/jasperreports", json=datos)
    assert r.status_code == 400
    assert not r.json["correcto"]


def test_pagina_y_recursos():
    class Lector(HTMLParser):
        def __init__(self):
            super().__init__()
            self.atributos = []

        def handle_starttag(self, tag, attrs):
            self.atributos.append(dict(attrs))

    with crear_aplicacion().test_client() as c:
        r = c.get("/jasperreports")
        assert c.get("/static/js/jasperreports.js").status_code == 200
    assert r.status_code == 200
    lector = Lector()
    lector.feed(r.get_data(as_text=True))
    ids = [a["id"] for a in lector.atributos if "id" in a]
    assert len(ids) == len(set(ids))
    assert [a["href"] for a in lector.atributos if a.get("aria-current") == "page"] == [
        "/jasperreports"
    ]
    assert len([a for a in lector.atributos if a.get("role") == "tab"]) == 4
    for a in lector.atributos:
        if a.get("role") == "tab":
            assert a["aria-controls"] in ids


def test_ejemplo_de_pagina_jasper_es_interpretable():
    """El ejemplo integrado debe poder inspeccionarse sin un catálogo externo."""

    class LectorConsulta(HTMLParser):
        def __init__(self):
            super().__init__()
            self.leyendo = False
            self.consulta = ""

        def handle_starttag(self, tag, attrs):
            if tag == "textarea" and dict(attrs).get("id") == "consulta":
                self.leyendo = True

        def handle_endtag(self, tag):
            if tag == "textarea":
                self.leyendo = False

        def handle_data(self, datos):
            if self.leyendo:
                self.consulta += datos

    with crear_aplicacion().test_client() as cliente:
        pagina = cliente.get("/jasperreports")
        lector = LectorConsulta()
        lector.feed(pagina.get_data(as_text=True))
        respuesta = cliente.post(
            "/api/jasperreports", json={"consulta": lector.consulta, "dialecto": "oracle"}
        )

    assert respuesta.status_code == 200
    resultado = respuesta.json["resultado"]
    assert resultado["estado"] == "orientativo"
    assert {parametro["nombre"] for parametro in resultado["parametros"]} == {
        "FECHA_DESDE",
        "ID_CLIENTE",
        "ESTADOS",
    }
    assert {tabla["nombre"] for tabla in resultado["estructura"]["tablas"]} == {
        "clientes",
        "pedidos",
    }
