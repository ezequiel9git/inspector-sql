import pytest
import sqlglot

from aplicacion import crear_aplicacion
from aplicacion.servicios.formateador import formatear_consulta


@pytest.fixture
def cliente():
    with crear_aplicacion().test_client() as cliente_pruebas:
        yield cliente_pruebas


def test_formato_basico():
    resultado = formatear_consulta("select a,b from t where a=1 and b>2;", "oracle")
    assert resultado["consulta_formateada"] == (
        "SELECT\n    a,\n    b\nFROM t\nWHERE a = 1\n    AND b > 2;"
    )
    assert resultado["lineas_original"] == 1
    assert resultado["lineas_resultado"] == 6
    assert resultado["cambios"] is True


@pytest.mark.parametrize("indentacion", [2, 4, 8])
def test_indentacion(indentacion):
    resultado = formatear_consulta("select a,b from t;", "oracle", indentacion=indentacion)
    assert resultado["consulta_formateada"].splitlines()[1] == " " * indentacion + "a,"


@pytest.mark.parametrize(
    ("opcion", "esperado"),
    [
        ("mayusculas", "SELECT A, 'FROM', \"Mi Campo\" FROM MiTabla;"),
        ("minusculas", "select A, 'FROM', \"Mi Campo\" from MiTabla;"),
        ("original", "SeLeCt A, 'FROM', \"Mi Campo\" FrOm MiTabla;"),
    ],
)
def test_mayusculas_solo_palabras_reservadas(opcion, esperado):
    original = "SeLeCt A,'FROM',\"Mi Campo\" FrOm MiTabla;"
    texto = formatear_consulta(original, "oracle", palabras=opcion, columnas=False)[
        "consulta_formateada"
    ]
    assert texto.replace("\n", " ") == esperado


def test_listas_sin_saltos_adicionales():
    texto = formatear_consulta("select a,b from t order by a,b", "oracle", columnas=False)[
        "consulta_formateada"
    ]
    assert texto == "SELECT a, b\nFROM t\nORDER BY a, b"


def test_cte_subconsulta_union_e_idempotencia():
    original = (
        "with c as(select a,b from t) select a,(select max(x) from x) as z from c "
        "union all select a,b from t2;"
    )
    texto = formatear_consulta(original, "oracle")["consulta_formateada"]
    assert sqlglot.parse_one(original, read="oracle") == sqlglot.parse_one(texto, read="oracle")
    assert "WITH c AS (\n    SELECT\n        a," in texto
    assert "\nUNION ALL\nSELECT" in texto
    assert formatear_consulta(texto, "oracle")["cambios"] is False


def test_preservar_hints_comentarios_literales_parametros_y_union_oracle():
    original = (
        "-- encabezado\nselect /*+ INDEX(t IX_T) */ NVL(t.a,'O''Reilly'), :P_FECHA "
        "from t, x where t.id=x.id(+) /* no tocar */ and t.n between 1 and 2 "
        "-- comentario de línea\nand t.y='dos  espacios'; -- final"
    )
    texto = formatear_consulta(original, "oracle")["consulta_formateada"]
    for fragmento in (
        "-- encabezado",
        "/*+ INDEX(t IX_T) */",
        "NVL(t.a, 'O''Reilly')",
        ":P_FECHA",
        "x.id(+)",
        "/* no tocar */",
        "BETWEEN 1 AND 2",
        "-- comentario de línea\n",
        "'dos  espacios'",
        "; -- final",
    ):
        assert fragmento in texto
    assert sqlglot.parse_one(original, read="oracle") == sqlglot.parse_one(texto, read="oracle")


@pytest.mark.parametrize(
    ("dialecto", "original", "fragmento"),
    [
        ("oracle", "select NVL(a,0), :P_ANNO from t;", ":P_ANNO"),
        ("postgres", "select a::int, $$texto\nFROM$$ from t;", "$$texto\nFROM$$"),
        ("mysql", "select `Nombre` from t # comentario\nwhere a=1;", "`Nombre`"),
        ("tsql", "select top 10 [Nombre], @parametro from dbo.t;", "[Nombre],"),
        ("sqlite", "select 'a  b', a||b from t limit 5;", "'a  b'"),
    ],
)
def test_equivalencia_por_dialecto(dialecto, original, fragmento):
    texto = formatear_consulta(original, dialecto)["consulta_formateada"]
    assert fragmento in texto
    assert sqlglot.parse_one(original, read=dialecto) == sqlglot.parse_one(texto, read=dialecto)


def test_api_formatear_valido(cliente):
    respuesta = cliente.post(
        "/api/formatear",
        json={
            "consulta": "select a,b from t;",
            "dialecto": "oracle",
            "opciones": {"indentacion": 2, "palabras": "minusculas", "columnas": True},
        },
    )
    assert respuesta.status_code == 200
    datos = respuesta.get_json()
    assert datos["correcto"] is True
    assert datos["resultado"]["consulta_formateada"] == "select\n  a,\n  b\nfrom t;"


@pytest.mark.parametrize(
    "peticion",
    [
        {"consulta": ""},
        {"consulta": "SELECT 1", "dialecto": "desconocido"},
        {"consulta": "SELECT 1; SELECT 2;"},
        {"consulta": "DELETE FROM t"},
        {"consulta": "A" * 50_001},
        {"consulta": "SELECT a FROM t", "opciones": []},
        {"consulta": "SELECT a FROM t", "opciones": {"indentacion": True}},
        {"consulta": "SELECT a FROM t", "opciones": {"indentacion": 3}},
        {"consulta": "SELECT a FROM t", "opciones": {"palabras": "no-valido"}},
        {"consulta": "SELECT a FROM t", "opciones": {"columnas": "false"}},
        {"consulta": "SELECT a FROM t", "opciones": {"desconocida": True}},
    ],
)
def test_api_rechazar_peticion_invalida(cliente, peticion):
    respuesta = cliente.post("/api/formatear", json=peticion)
    assert respuesta.status_code == 400
    assert respuesta.get_json()["correcto"] is False


def test_api_error_localizado(cliente):
    respuesta = cliente.post(
        "/api/formatear",
        json={"consulta": "\nselect nombre\nfrom )", "dialecto": "oracle"},
    )
    assert respuesta.status_code == 400
    assert respuesta.get_json()["ubicacion"] == {"linea": 3, "columna": 6, "longitud": 1}


def test_rechazar_formato_no_equivalente(monkeypatch):
    # Simulamos un fallo del algoritmo, para comprobar que la defensa detecta
    # una modificación semántica y nunca retorna un SQL parcialmente reformulado.
    monkeypatch.setattr(
        "aplicacion.servicios.formateador._saltos_y_espacios",
        lambda *args: "SELECT b FROM t",
    )
    with pytest.raises(ValueError, match="formato seguro"):
        formatear_consulta("SELECT a FROM t", "oracle")
