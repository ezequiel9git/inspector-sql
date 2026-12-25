import json
import re
from html.parser import HTMLParser
from pathlib import Path
from string import Formatter

import pytest

from aplicacion import crear_aplicacion
from aplicacion.internacionalizacion import traducir
from aplicacion.servicios.advertencias import REGLAS

RAIZ = Path(__file__).resolve().parents[1]
RUTAS = (
    ("/", "SQL Analyzer", "Analizador SQL"),
    ("/formateador", "SQL Formatter", "Formateador SQL"),
    ("/comparador", "SQL Comparator", "Comparador SQL"),
    ("/advertencias", "SQL Warnings", "Advertencias SQL"),
    ("/relaciones", "SQL Relationships", "Relaciones SQL"),
    ("/jasperreports", "JasperReports", "JasperReports"),
)
API_EN = {"X-Inspector-Idioma": "en"}


class Lector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.consultas = []
        self.en_textarea = False
        self.idioma = None

    def handle_starttag(self, tag, attrs):
        if tag == "html":
            self.idioma = dict(attrs)["lang"]
        if tag == "textarea":
            self.en_textarea = True
            self.consultas.append("")

    def handle_endtag(self, tag):
        if tag == "textarea":
            self.en_textarea = False

    def handle_data(self, datos):
        if self.en_textarea:
            self.consultas[-1] += datos


@pytest.fixture
def cliente():
    with crear_aplicacion().test_client() as cliente:
        yield cliente


@pytest.mark.parametrize(("ruta", "ingles", "espanol"), RUTAS)
def test_paginas_bilingues_sin_traducir_sql(cliente, ruta, ingles, espanol):
    respuestas = [cliente.get(f"{ruta}?idioma={idioma}") for idioma in ("es", "en")]
    lectores = []
    for respuesta, idioma, titulo in zip(respuestas, ("es", "en"), (espanol, ingles), strict=True):
        assert respuesta.status_code == 200
        assert respuesta.headers["Content-Language"] == idioma
        html = respuesta.get_data(as_text=True)
        assert f"<h1>{titulo}</h1>" in html
        assert 'id="selector-idioma"' in html
        lector = Lector()
        lector.feed(html)
        assert lector.idioma == idioma
        lectores.append(lector)
    assert lectores[0].consultas == lectores[1].consultas


def test_preferencia_persiste_y_navegacion(cliente):
    respuesta = cliente.get("/?idioma=en")
    cookie = respuesta.headers["Set-Cookie"]
    assert "inspector_sql_idioma=en" in cookie
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie
    assert b'href="/formateador?idioma=en"' in respuesta.data
    assert cliente.get("/formateador").headers["Content-Language"] == "en"
    assert cliente.get("/?idioma=es").headers["Content-Language"] == "es"
    assert cliente.get("/formateador").headers["Content-Language"] == "es"


def test_idioma_no_admitido(cliente):
    respuesta = cliente.get("/?idioma=desconocido")
    assert respuesta.headers["Content-Language"] == "es"
    assert "Set-Cookie" not in respuesta.headers
    assert (
        cliente.post("/api/analizar", json={}, headers={"X-Inspector-Idioma": "fr"}).json["error"]
        == "Introduce una consulta SQL."
    )


@pytest.mark.parametrize(
    "ruta", ("analizar", "comparar", "formatear", "advertencias", "relaciones", "jasperreports")
)
def test_api_errores_en_ambos_idiomas(cliente, ruta):
    cliente.get("/?idioma=en")
    es = cliente.post(f"/api/{ruta}", json={})
    en = cliente.post(f"/api/{ruta}", json={}, headers=API_EN)
    assert es.status_code == en.status_code == 400
    assert es.json["error"] == "Introduce una consulta SQL."
    assert en.json["error"] == "Enter a SQL query."
    assert en.headers["Content-Language"] == "en"
    assert es.headers["Content-Language"] == "es"


def test_posicion_error_no_cambia(cliente):
    datos = {"consulta": "SELECT * FROM (", "dialecto": "oracle"}
    es = cliente.post("/api/analizar", json=datos).json
    en = cliente.post("/api/analizar", json=datos, headers=API_EN).json
    assert es["ubicacion"] == en["ubicacion"]
    assert "Check its syntax" in en["error"]


def test_resultado_analisis_traduce_tipos_no_identificadores(cliente):
    datos = {"consulta": """SELECT COUNT("Tabla"."Pendiente") AS "Externa" FROM "Tabla" """}
    es = cliente.post("/api/analizar", json=datos).json["resultado"]
    en = cliente.post("/api/analizar", json=datos, headers=API_EN).json["resultado"]
    for clave in ("tablas", "columnas", "metricas", "ast", "consulta_formateada"):
        assert es[clave] == en[clave]
    assert es["detalle"]["fuentes"][0]["tipo"] == "Externa"
    assert en["detalle"]["fuentes"][0]["tipo"] == "External"
    assert en["detalle"]["funciones"][0]["tipo"] == "Aggregation"
    assert en["columnas"][0]["alias"] == "Externa"


def test_advertencias_traducidas_y_reglas_estables(cliente):
    datos = {"consulta": 'SELECT * FROM "Tabla" WHERE id = NULL'}
    es = cliente.post("/api/advertencias", json=datos).json["resultado"]
    en = cliente.post("/api/advertencias", json=datos, headers=API_EN).json["resultado"]
    assert es["totales"] == en["totales"]
    for a, b in zip(es["hallazgos"], en["hallazgos"], strict=True):
        for clave in ("codigo", "nivel", "clausula", "fragmento", "ubicacion"):
            assert a[clave] == b[clave]
        for clave in ("titulo", "explicacion", "recomendacion", "categoria"):
            assert a[clave] != b[clave]


def test_catalogo_cubre_todas_las_reglas():
    with crear_aplicacion().test_request_context("/", headers=API_EN):
        from flask import g

        g.idioma = "en"
        for regla in REGLAS.values():
            for campo in ("titulo", "explicacion", "recomendacion", "categoria"):
                original = getattr(regla, campo)
                assert traducir(original) != original


def test_comparador_preserva_texto_y_traduce_categorias(cliente):
    datos = {
        "consulta_a": "SELECT 'Pendiente' AS a FROM t",
        "consulta_b": "SELECT 'Analizada' AS a FROM t",
    }
    es = cliente.post("/api/comparar", json=datos).json["resultado"]
    en = cliente.post("/api/comparar", json=datos, headers=API_EN).json["resultado"]
    assert es["textual"] == en["textual"]
    assert es["clasificacion"] == en["clasificacion"]
    categoria = en["estructura"]["categorias"][0]
    assert categoria["nombre"] == "Projections"
    assert "Pendiente" in categoria["cambios"][0]["antes"]


def test_relaciones_traducen_descripciones_no_nombres(cliente):
    datos = {"consulta": 'SELECT a.id FROM "Tabla" a JOIN "Fuentes" b ON a.id = b.id'}
    es = cliente.post("/api/relaciones", json=datos).json["resultado"]["bloques"][0]
    en = cliente.post("/api/relaciones", json=datos, headers=API_EN).json["resultado"]["bloques"][0]
    assert es["fuentes"] == en["fuentes"]
    assert en["nombre"] == "Main query"
    assert en["aristas"][0]["vinculos"][0]["nota"] == "Full ON condition, preserving its logic."
    assert (
        es["aristas"][0]["vinculos"][0]["condicion"] == en["aristas"][0]["vinculos"][0]["condicion"]
    )


def test_jasper_traduce_diagnosticos_no_parametros(cliente):
    datos = {"consulta": "SELECT * FROM t WHERE id = $P{Pendiente} $P!{SQL_DINAMICO}"}
    es = cliente.post("/api/jasperreports", json=datos).json["resultado"]
    en = cliente.post("/api/jasperreports", json=datos, headers=API_EN).json["resultado"]
    assert es["parametros"] == en["parametros"]
    assert es["apariciones"] == en["apariciones"]
    assert en["estado"] == "bloqueado"
    assert en["diagnosticos"][0]["mensaje"].startswith("The parameter inserts SQL text.")


def test_formateador_conserva_sql(cliente):
    datos = {"consulta": "select 'Pendiente' from t"}
    es = cliente.post("/api/formatear", json=datos).json
    en = cliente.post("/api/formatear", json=datos, headers=API_EN).json
    assert es == en


def test_catalogo_placeholders_y_recursos(cliente):
    catalogo = json.loads((RAIZ / "aplicacion/idiomas/en.json").read_text(encoding="utf-8"))
    for original, traduccion in catalogo.items():
        assert traduccion
        campos_es = {campo for _, campo, _, _ in Formatter().parse(original) if campo}
        campos_en = {campo for _, campo, _, _ in Formatter().parse(traduccion) if campo}
        assert campos_es == campos_en, original
    # Todos los mensajes literales enviados a t() desde Jinja o JS tienen traducción.
    archivos = list((RAIZ / "aplicacion/templates").glob("*.html"))
    archivos += list((RAIZ / "aplicacion/static/js").glob("*.js"))
    for archivo in archivos:
        for literal in re.findall(r'\bt\("([^"\n]+)"', archivo.read_text(encoding="utf-8")):
            assert literal in catalogo, (archivo.name, literal)
    assert cliente.get("/static/js/idiomas.js").status_code == 200
