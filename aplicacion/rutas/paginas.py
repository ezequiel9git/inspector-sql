from flask import Blueprint, current_app, render_template

rutas_paginas = Blueprint("paginas", __name__)


@rutas_paginas.get("/")
def inicio():
    """Muestra la página principal de Inspector SQL."""

    return render_template(
        "analizador.html",
        version=current_app.config["VERSION"],
    )
