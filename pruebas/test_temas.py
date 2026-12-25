import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

from aplicacion import crear_aplicacion

RUTAS = ("/", "/formateador", "/comparador", "/advertencias", "/relaciones", "/jasperreports")
RAIZ = Path(__file__).resolve().parents[1]


class Lector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.elementos = []

    def handle_starttag(self, tag, attrs):
        self.elementos.append((tag, dict(attrs)))


@pytest.mark.parametrize("ruta", RUTAS)
def test_control_tema_compartido(ruta):
    with crear_aplicacion().test_client() as cliente:
        respuesta = cliente.get(ruta)
    assert respuesta.status_code == 200
    lector = Lector()
    lector.feed(respuesta.get_data(as_text=True))
    ids = {a["id"]: (tag, a) for tag, a in lector.elementos if "id" in a}
    assert ids["selector-tema"][0] == "select"
    assert any(tag == "label" and a.get("for") == "selector-tema" for tag, a in lector.elementos)
    assert {
        a.get("value")
        for tag, a in lector.elementos
        if tag == "option" and a.get("value") in {"claro", "oscuro", "automatico"}
    } == {"claro", "oscuro", "automatico"}
    # El tema se resuelve en el head antes de las hojas de estilo.
    recursos = [
        a.get("src") or a.get("href") for tag, a in lector.elementos if tag in {"link", "script"}
    ]
    assert recursos.index("/static/js/temas.js") < recursos.index("/static/css/temas.css")
    assert recursos.index("/static/css/temas.css") < recursos.index("/static/css/estilos.css")


def test_recursos_tema_locales():
    with crear_aplicacion().test_client() as cliente:
        for ruta in ("/static/css/temas.css", "/static/js/temas.js"):
            respuesta = cliente.get(ruta)
            assert respuesta.status_code == 200
            assert respuesta.data


def _paletas():
    css = (RAIZ / "aplicacion/static/css/temas.css").read_text(encoding="utf-8")
    return [
        dict(re.findall(r"--([\w-]+):\s*([^;]+);", bloque))
        for bloque in css.split("}")
        if "--fondo:" in bloque
    ]


def _luminancia(color):
    componentes = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    lineales = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in componentes]
    return sum(v * peso for v, peso in zip(lineales, (0.2126, 0.7152, 0.0722), strict=True))


def _contraste(a, b):
    inferior, superior = sorted((_luminancia(a), _luminancia(b)))
    return (superior + 0.05) / (inferior + 0.05)


def test_todos_los_roles_de_color_estan_disponibles():
    oscuro, claro = _paletas()
    componentes = (RAIZ / "aplicacion/static/css/estilos.css").read_text(encoding="utf-8")
    editor = (RAIZ / "herramientas/editor-sql/editor.mjs").read_text(encoding="utf-8")
    roles = set(re.findall(r"var\(--([\w-]+)\)", componentes + editor))
    assert roles <= oscuro.keys()
    compartidos = {"radio", "fuente", "mono"}
    assert oscuro.keys() - compartidos == claro.keys()
    assert oscuro["fondo"] != claro["fondo"]


@pytest.mark.parametrize("indice", (0, 1), ids=("oscuro", "claro"))
def test_contraste_roles_principales(indice):
    paleta = _paletas()[indice]
    pares = [
        ("texto", "superficie"),
        ("texto", "editor"),
        ("texto-secundario", "superficie"),
        ("texto-secundario", "superficie-secundaria"),
        ("texto-secundario", "editor"),
        ("primario", "superficie"),
        ("acento", "editor"),
        ("sobre-primario", "primario-intenso"),
        ("sobre-primario", "primario-hover"),
        ("seleccion-texto", "seleccion-fondo"),
        ("exito-texto", "exito-fondo"),
        ("acento", "exito-fondo"),
        ("error", "error-fondo"),
        ("aviso", "aviso-fondo"),
        ("info", "info-fondo"),
        ("codigo", "editor"),
        ("codigo-secundario", "editor"),
        ("codigo-secundario", "grafo-etiqueta"),
        ("codigo-secundario", "grafo-etiqueta-activa"),
        ("tabla-texto", "superficie"),
        ("cm-corchete-texto", "cm-corchete-fondo"),
    ]
    pares += [
        (f"cm-{rol}", "editor")
        for rol in (
            "palabra",
            "identificador",
            "cadena",
            "numero",
            "funcion",
            "comentario",
            "operador",
            "tipo",
        )
    ]
    for texto, fondo in pares:
        assert _contraste(paleta[texto], paleta[fondo]) >= 4.5, (texto, fondo)
