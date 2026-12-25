from html.parser import HTMLParser

from aplicacion import crear_aplicacion


class LectorHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.elementos = []

    def handle_starttag(self, tag, attrs):
        self.elementos.append((tag, dict(attrs)))


def obtener_elementos():
    with crear_aplicacion().test_client() as cliente:
        respuesta = cliente.get("/")
    assert respuesta.status_code == 200
    lector = LectorHTML()
    lector.feed(respuesta.get_data(as_text=True))
    return lector.elementos


def test_identificadores_html_unicos():
    elementos = obtener_elementos()
    identificadores = [attrs["id"] for _, attrs in elementos if "id" in attrs]
    assert len(identificadores) == len(set(identificadores))


def test_pestanas_controlan_paneles():
    elementos = obtener_elementos()
    tabs = [attrs for _, attrs in elementos if attrs.get("role") == "tab"]
    paneles = {attrs["id"]: attrs for _, attrs in elementos if attrs.get("role") == "tabpanel"}

    assert len(tabs) == 5
    assert len(paneles) == 5

    for tab in tabs:
        panel = paneles[tab["aria-controls"]]
        assert panel["aria-labelledby"] == tab["id"]
        assert ("hidden" in panel) == (tab["aria-selected"] == "false")

    assert sum(tab["aria-selected"] == "true" for tab in tabs) == 1


def test_recursos_frontend_disponibles():
    rutas = [
        "/static/css/estilos.css",
        "/static/js/interfaz.js",
        "/static/js/analizador.js",
        "/static/js/detalle_analisis.js",
        "/static/js/arbol_sintactico.js",
    ]

    with crear_aplicacion().test_client() as cliente:
        for ruta in rutas:
            respuesta = cliente.get(ruta)
            assert respuesta.status_code == 200
            assert respuesta.data


def test_editor_avanzado_con_alternativa_nativa():
    elementos = obtener_elementos()
    por_id = {attrs["id"]: (tag, attrs) for tag, attrs in elementos if "id" in attrs}
    assert por_id["consulta"][0] == "textarea"
    assert "hidden" not in por_id["consulta"][1]
    assert "hidden" in por_id["editor-codemirror"][1]

    scripts = [attrs["src"] for tag, attrs in elementos if tag == "script" and "src" in attrs]
    assert scripts.index("/static/vendor/editor-sql.js") < scripts.index("/static/js/analizador.js")
    assert all(ruta.startswith("/static/") for ruta in scripts)


def test_recursos_editor_locales():
    with crear_aplicacion().test_client() as cliente:
        editor = cliente.get("/static/vendor/editor-sql.js")
        licencias = cliente.get("/static/vendor/LICENCIAS-editor.txt")

    assert editor.status_code == 200
    assert b"InspectorEditor" in editor.data
    assert licencias.status_code == 200
    assert b"@codemirror/lang-sql" in licencias.data


def test_pagina_formateador_y_navegacion():
    with crear_aplicacion().test_client() as cliente:
        respuesta = cliente.get("/formateador")
        principal = cliente.get("/")
    assert respuesta.status_code == 200

    lector = LectorHTML()
    lector.feed(respuesta.get_data(as_text=True))
    elementos = lector.elementos
    identificadores = [attrs["id"] for _, attrs in elementos if "id" in attrs]
    assert len(identificadores) == len(set(identificadores))
    activos = [attrs for _, attrs in elementos if attrs.get("aria-current") == "page"]
    assert len(activos) == 1
    assert activos[0]["href"] == "/formateador"
    assert b'href="/formateador"' in principal.data


def test_formateador_recursos_y_salida_solo_lectura():
    with crear_aplicacion().test_client() as cliente:
        respuesta = cliente.get("/formateador")
        for ruta in ("editor_compartido", "formateador"):
            assert cliente.get(f"/static/js/{ruta}.js").status_code == 200
    lector = LectorHTML()
    lector.feed(respuesta.get_data(as_text=True))
    por_id = {attrs["id"]: (tag, attrs) for tag, attrs in lector.elementos if "id" in attrs}
    assert por_id["consulta"][0] == "textarea"
    assert por_id["consulta-formateada"][0] == "textarea"
    assert "readonly" in por_id["consulta-formateada"][1]
    assert "disabled" in por_id["btn-copiar"][1]
    assert "disabled" in por_id["btn-descargar"][1]
    scripts = [
        attrs["src"] for tag, attrs in lector.elementos if tag == "script" and "src" in attrs
    ]
    assert scripts.index("/static/vendor/editor-sql.js") < scripts.index(
        "/static/js/editor_compartido.js"
    )
    assert scripts.index("/static/js/editor_compartido.js") < scripts.index(
        "/static/js/formateador.js"
    )


def test_pagina_comparador_y_editores():
    with crear_aplicacion().test_client() as cliente:
        respuesta = cliente.get("/comparador")
        assert respuesta.status_code == 200
        assert cliente.get("/static/js/comparador.js").status_code == 200
    lector = LectorHTML()
    lector.feed(respuesta.get_data(as_text=True))
    elementos = lector.elementos
    ids = [attrs["id"] for _, attrs in elementos if "id" in attrs]
    assert len(ids) == len(set(ids))
    por_id = {attrs["id"]: (tag, attrs) for tag, attrs in elementos if "id" in attrs}
    for lado in ("a", "b"):
        assert por_id[f"consulta-{lado}"][0] == "textarea"
        assert "hidden" in por_id[f"editor-{lado}"][1]
    activos = [attrs for _, attrs in elementos if attrs.get("aria-current") == "page"]
    assert len(activos) == 1
    assert activos[0]["href"] == "/comparador"
    scripts = [attrs["src"] for tag, attrs in elementos if tag == "script" and "src" in attrs]
    assert scripts.index("/static/js/editor_compartido.js") < scripts.index(
        "/static/js/comparador.js"
    )


def test_pagina_advertencias_y_filtros():
    with crear_aplicacion().test_client() as cliente:
        respuesta = cliente.get("/advertencias")
        assert respuesta.status_code == 200
        assert cliente.get("/static/js/advertencias.js").status_code == 200
    lector = LectorHTML()
    lector.feed(respuesta.get_data(as_text=True))
    elementos = lector.elementos
    ids = [attrs["id"] for _, attrs in elementos if "id" in attrs]
    assert len(ids) == len(set(ids))
    por_id = {attrs["id"]: (tag, attrs) for tag, attrs in elementos if "id" in attrs}
    assert por_id["consulta"][0] == "textarea"
    assert "hidden" in por_id["editor-codemirror"][1]
    assert "hidden" in por_id["resultados-advertencias"][1]
    activos = [attrs for _, attrs in elementos if attrs.get("aria-current") == "page"]
    assert len(activos) == 1
    assert activos[0]["href"] == "/advertencias"
    filtros = [attrs for tag, attrs in elementos if tag == "button" and "data-nivel" in attrs]
    assert {f["data-nivel"] for f in filtros} == {"todos", "alta", "media", "informativa"}
    assert sum(f["aria-pressed"] == "true" for f in filtros) == 1
