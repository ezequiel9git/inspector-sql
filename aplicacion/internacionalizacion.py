"""Traducciones de presentación; no forman parte del motor SQL."""

import json
from pathlib import Path

from flask import g, has_request_context, request

IDIOMAS = ("es", "en")
PREDETERMINADO = "es"
COOKIE = "inspector_sql_idioma"
CABECERA = "X-Inspector-Idioma"

_CATALOGO_EN = json.loads(
    (Path(__file__).parent / "idiomas" / "en.json").read_text(encoding="utf-8")
)


def idioma_valido(valor):
    return valor if valor in IDIOMAS else PREDETERMINADO


def idioma_actual():
    return getattr(g, "idioma", PREDETERMINADO) if has_request_context() else PREDETERMINADO


def traducir(texto, **parametros):
    """Traduce únicamente mensajes conocidos; los argumentos no se traducen."""
    mensaje = _CATALOGO_EN.get(texto, texto) if idioma_actual() == "en" else texto
    return mensaje.format(**parametros) if parametros else mensaje


def es_peticion_api():
    """Incluye rutas inexistentes y métodos no permitidos de la API."""
    return request.path == "/api" or request.path.startswith("/api/")


def configurar_idiomas(aplicacion):
    @aplicacion.before_request
    def seleccionar_idioma():
        # La API mantiene español por defecto; cada pestaña solicita su idioma.
        if es_peticion_api():
            g.idioma = idioma_valido(request.headers.get(CABECERA))
        else:
            g.idioma = idioma_valido(request.args.get("idioma", request.cookies.get(COOKIE)))

    @aplicacion.after_request
    def preferencia_idioma(respuesta):
        if request.blueprint == "paginas":
            respuesta.headers["Content-Language"] = idioma_actual()
            respuesta.vary.add("Cookie")
            if request.args.get("idioma") in IDIOMAS:
                respuesta.set_cookie(
                    COOKIE,
                    idioma_actual(),
                    max_age=365 * 24 * 60 * 60,
                    httponly=True,
                    samesite="Lax",
                    secure=request.is_secure,
                )
        elif es_peticion_api():
            respuesta.headers["Content-Language"] = idioma_actual()
            respuesta.vary.add(CABECERA)
        return respuesta

    @aplicacion.context_processor
    def contexto_idioma():
        idioma = idioma_actual()
        # Conserva el idioma en los enlaces incluso si las cookies están bloqueadas.
        explicito = request.args.get("idioma") in IDIOMAS or request.cookies.get(COOKIE) in IDIOMAS
        return {
            "t": traducir,
            "idioma": idioma,
            "idioma_enlace": idioma if explicito else None,
            "catalogo": _CATALOGO_EN if idioma == "en" else {},
        }
