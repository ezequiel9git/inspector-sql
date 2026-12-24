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
