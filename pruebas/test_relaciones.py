from html.parser import HTMLParser

import pytest

from aplicacion import crear_aplicacion
from aplicacion.servicios.relaciones import MAX_FUENTES, construir_relaciones


def principal(sql, dialecto="oracle"):
    return construir_relaciones(sql, dialecto)["bloques"][0]


def pares(bloque):
    nombres = {f["id"]: f["alias"] for f in bloque["fuentes"]}
    return {frozenset((nombres[a["origen"]], nombres[a["destino"]])) for a in bloque["aristas"]}


def test_join_explicito():
    b = principal("SELECT a.nombre, b.id FROM empleados a LEFT JOIN centros b ON a.id_centro=b.id")
    assert pares(b) == {frozenset(("a", "b"))}
    assert b["aristas"][0]["vinculos"][0]["tipo"] == "LEFT JOIN"
    assert b["fuentes"][0]["columnas"] == ["nombre", "id_centro"]
    assert not b["sin_resolver"]


def test_autounion():
    b = principal("SELECT e.id FROM empleados e JOIN empleados j ON e.jefe=j.id")
    assert len(b["fuentes"]) == 2
    assert {f["nombre"] for f in b["fuentes"]} == {"empleados"}
    assert pares(b) == {frozenset(("e", "j"))}


def test_uniones_con_distintas_fuentes():
    b = principal("SELECT * FROM a JOIN b ON a.id=b.id JOIN c ON b.id=c.id")
    assert pares(b) == {frozenset(("a", "b")), frozenset(("b", "c"))}


def test_cte_y_derivada():
    r = construir_relaciones(
        "WITH a AS (SELECT id FROM foo) SELECT * FROM a JOIN (SELECT id FROM bar) b ON a.id=b.id",
        "oracle",
    )
    b = r["bloques"][0]
    assert [f["tipo"] for f in b["fuentes"]] == ["cte", "derivada"]
    por_id = {s["id"]: s for s in r["bloques"]}
    assert por_id[b["fuentes"][0]["bloque_destino"]]["fuentes"][0]["nombre"] == "foo"
    assert por_id[b["fuentes"][1]["bloque_destino"]]["fuentes"][0]["nombre"] == "bar"


def test_correlacion_no_inventa_fuente_local():
    r = construir_relaciones(
        "SELECT * FROM a WHERE EXISTS (SELECT 1 FROM b WHERE b.id=a.id)", "oracle"
    )
    assert len(r["bloques"]) == 2
    assert not any(b["aristas"] for b in r["bloques"])
    assert r["bloques"][1]["sin_resolver"]


def test_where_oracle_legacy():
    b = principal("SELECT e.id FROM empleados e, centros c WHERE e.id_centro=c.id(+)")
    assert len(b["aristas"]) == 1
    assert b["aristas"][0]["vinculos"][0]["tipo"] == "WHERE (+)"


def test_sin_calificar():
    b = principal("SELECT id FROM a JOIN b ON id=clave")
    assert not b["aristas"]
    assert b["sin_resolver"]
    assert b["columnas_no_asignadas"] == 3


def test_using():
    b = principal("SELECT * FROM a JOIN b USING (id)")
    assert b["aristas"][0]["vinculos"][0]["condicion"] == "USING (id)"
    assert b["aristas"][0]["vinculos"][0]["sintactico"]


def test_using_despues_de_union():
    b = principal("SELECT * FROM a JOIN b ON a.id=b.id JOIN c USING (id)")
    assert pares(b) == {frozenset(("a", "b"))}
    assert b["sin_resolver"][0]["condicion"] == "USING (id)"


@pytest.mark.parametrize("tipo", ["NATURAL", "CROSS"])
def test_enlaces_sintacticos(tipo):
    b = principal(f"SELECT * FROM a {tipo} JOIN b")
    assert b["aristas"][0]["vinculos"][0]["sintactico"]


@pytest.mark.parametrize(
    "condicion", ["1=1", "a.id=1 OR b.id=2", "a.id=1 AND b.id=2", "NOT (a.id=1 AND b.id=2)"]
)
def test_on_sin_par_identificable(condicion):
    b = principal(f"SELECT * FROM a JOIN b ON {condicion}")
    assert not b["aristas"]
    assert b["sin_resolver"]


def test_multiples_vinculos_mismo_par():
    b = principal("SELECT * FROM a JOIN b ON a.id=b.id WHERE a.fecha > b.fecha")
    assert len(b["aristas"]) == 1
    assert len(b["aristas"][0]["vinculos"]) == 2


def test_tablas_calificadas_y_alias():
    b = principal('SELECT "a".id FROM esquema1.t "a" JOIN esquema2.t b ON "a".id=B.id')
    assert [f["nombre"] for f in b["fuentes"]] == ["esquema1.t", "esquema2.t"]
    assert pares(b) == {frozenset(("a", "b"))}


@pytest.mark.parametrize("dialecto", ["oracle", "postgres", "mysql", "tsql", "sqlite"])
def test_dialectos(dialecto):
    assert pares(principal("SELECT a.id FROM t a JOIN u b ON a.id=b.id", dialecto)) == {
        frozenset(("a", "b"))
    }


def test_union_all():
    r = construir_relaciones("SELECT * FROM a UNION ALL SELECT * FROM b", "oracle")
    assert len(r["bloques"]) == 3
    assert [b["fuentes"][0]["nombre"] for b in r["bloques"][1:]] == ["a", "b"]


def test_sin_fuentes():
    b = principal("SELECT 1", "sqlite")
    assert not b["fuentes"]
    assert not b["aristas"]


def test_limite_fuentes():
    b = principal(
        "SELECT * FROM t0 " + " ".join(f"CROSS JOIN t{i}" for i in range(1, MAX_FUENTES + 5))
    )
    assert len(b["fuentes"]) == MAX_FUENTES
    assert b["truncado"]
    ids = {f["id"] for f in b["fuentes"]}
    assert all(a["origen"] in ids and a["destino"] in ids for a in b["aristas"])


@pytest.mark.parametrize("sql", ["", "DELETE FROM t", "SELECT 1; SELECT 2", "SELECT * FROM ("])
def test_api_rechaza_consulta(sql):
    with crear_aplicacion().test_client() as cliente:
        respuesta = cliente.post("/api/relaciones", json={"consulta": sql})
    assert respuesta.status_code == 400
    assert not respuesta.json["correcto"]


def test_api_relaciones():
    with crear_aplicacion().test_client() as cliente:
        respuesta = cliente.post(
            "/api/relaciones", json={"consulta": "SELECT * FROM a JOIN b ON a.id=b.id"}
        )
    assert respuesta.status_code == 200
    assert respuesta.json["correcto"]
    assert len(respuesta.json["resultado"]["bloques"][0]["aristas"]) == 1


def test_pagina_relaciones():
    class Lector(HTMLParser):
        def __init__(self):
            super().__init__()
            self.atributos = []

        def handle_starttag(self, tag, attrs):
            self.atributos.append(dict(attrs))

    with crear_aplicacion().test_client() as cliente:
        respuesta = cliente.get("/relaciones")
        assert respuesta.status_code == 200
        assert cliente.get("/static/js/relaciones.js").status_code == 200
    lector = Lector()
    lector.feed(respuesta.get_data(as_text=True))
    ids = [a["id"] for a in lector.atributos if "id" in a]
    assert len(ids) == len(set(ids))
    assert [a["href"] for a in lector.atributos if a.get("aria-current") == "page"] == [
        "/relaciones"
    ]
    assert {"visor-grafo", "elemento-grafo", "bloque-grafo", "consulta"} <= set(ids)


def test_where_preserva_negacion():
    b = principal("SELECT * FROM a,b WHERE NOT (a.id=b.id) OR a.nombre='Ana'")
    v = b["aristas"][0]["vinculos"][0]
    assert "NOT" in v["condicion"]
    assert " OR " in v["condicion"]


def test_esquema_de_la_referencia_debe_coincidir():
    coherente = principal("SELECT * FROM s1.a JOIN s2.b ON s1.a.id=s2.b.id")
    assert len(coherente["aristas"]) == 1
    incoherente = principal("SELECT * FROM s1.a JOIN s2.b ON s3.a.id=s2.b.id")
    assert not incoherente["aristas"]
    assert incoherente["sin_resolver"]


def test_estrella_calificada():
    b = principal("SELECT a.* FROM a")
    assert b["fuentes"][0]["columnas"] == ["*"]


def test_cross_join_con_where_conserva_ambos_vinculos():
    b = principal("SELECT * FROM a CROSS JOIN b WHERE a.id=b.id")
    assert {v["tipo"] for v in b["aristas"][0]["vinculos"]} == {"CROSS JOIN", "WHERE"}
