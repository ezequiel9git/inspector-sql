from flask import Blueprint, current_app, render_template

rutas_paginas = Blueprint("paginas", __name__)


@rutas_paginas.get("/")
def inicio():
    """Muestra la página principal de Inspector SQL."""

    return render_template(
        "analizador.html",
        version=current_app.config["VERSION"],
    )


@rutas_paginas.get("/formateador")
def formateador():
    """Muestra el espacio de trabajo del formateador SQL."""
    return render_template(
        "formateador.html",
        version=current_app.config["VERSION"],
    )


@rutas_paginas.get("/comparador")
def comparador():
    return render_template("comparador.html", version=current_app.config["VERSION"])


@rutas_paginas.get("/advertencias")
def advertencias():
    return render_template("advertencias.html", version=current_app.config["VERSION"])


@rutas_paginas.get("/relaciones")
def relaciones():
    return render_template("relaciones.html", version=current_app.config["VERSION"])


@rutas_paginas.get("/jasperreports")
def jasperreports():
    return render_template("jasperreports.html", version=current_app.config["VERSION"])
