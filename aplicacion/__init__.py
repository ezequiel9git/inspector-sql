from flask import Flask

from aplicacion.configuracion import Configuracion


def crear_aplicacion():
    """Crea y configura una instancia de Inspector SQL."""

    aplicacion = Flask(__name__)

    aplicacion.config.from_object(Configuracion)

    from aplicacion.rutas.api import rutas_api
    from aplicacion.rutas.paginas import rutas_paginas

    aplicacion.register_blueprint(rutas_paginas)
    aplicacion.register_blueprint(rutas_api, url_prefix="/api")

    return aplicacion
