import pytest

from aplicacion import crear_aplicacion
from aplicacion.configuracion import Configuracion


@pytest.mark.parametrize(
    "ruta", ("/", "/formateador", "/comparador", "/advertencias", "/relaciones", "/jasperreports")
)
def test_version_de_pagina_coincide_con_api(ruta):
    """Una sola fuente de versión para toda la aplicación."""
    with crear_aplicacion().test_client() as cliente:
        estado = cliente.get("/api/estado")
        pagina = cliente.get(ruta)

    assert estado.status_code == pagina.status_code == 200
    assert estado.json["version"] == Configuracion.VERSION
    assert f"v{Configuracion.VERSION}</span>" in pagina.get_data(as_text=True)
