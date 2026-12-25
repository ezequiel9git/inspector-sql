from flask import Flask

from aplicacion.configuracion import Configuracion
from aplicacion.internacionalizacion import configurar_idiomas


def crear_aplicacion():
    """Crea y configura una instancia de Inspector SQL."""

    aplicacion = Flask(__name__)

    aplicacion.config.from_object(Configuracion)
    configurar_idiomas(aplicacion)

    from aplicacion.rutas.api import rutas_api
    from aplicacion.rutas.paginas import rutas_paginas

    aplicacion.register_blueprint(rutas_paginas)
    aplicacion.register_blueprint(rutas_api, url_prefix="/api")

    return aplicacion
