from flask import Flask

from aplicacion.configuracion import Configuracion
from aplicacion.internacionalizacion import configurar_idiomas
from aplicacion.seguridad import configurar_respuestas


def crear_aplicacion():
    """Crea y configura una instancia de Inspector SQL."""

    aplicacion = Flask(__name__)

    aplicacion.config.from_object(Configuracion)
    configurar_idiomas(aplicacion)
    configurar_respuestas(aplicacion)

    from aplicacion.rutas.api import rutas_api
    from aplicacion.rutas.paginas import rutas_paginas

    aplicacion.register_blueprint(rutas_paginas)
    aplicacion.register_blueprint(rutas_api, url_prefix="/api")

    return aplicacion
