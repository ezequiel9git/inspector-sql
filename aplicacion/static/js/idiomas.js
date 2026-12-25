"use strict";

// Catálogo compartido con Jinja y el backend; no contiene consultas.
const catalogoIdioma = JSON.parse(document.getElementById("catalogo-idioma").textContent);
function t(texto, parametros = {}) {
    const mensaje = Object.hasOwn(catalogoIdioma, texto) ? catalogoIdioma[texto] : texto;
    return mensaje.replace(/\{(\w+)\}/g, (completo, clave) =>
        Object.hasOwn(parametros, clave) ? String(parametros[clave]) : completo);
}

function estadisticasSQL(lineas, caracteres) {
    return t(lineas === 1 ? "{n} línea" : "{n} líneas", {n: lineas})
        + " · " + t(caracteres === 1 ? "{n} carácter" : "{n} caracteres", {n: caracteres});
}

function mensajeUbicado(mensaje, ubicacion) {
    return ubicacion ? t("{mensaje} Línea {linea}, columna {columna}.", {
        mensaje, linea: ubicacion.linea, columna: ubicacion.columna
    }) : mensaje;
}

function errorHTTP(estado) {
    return t("El servidor devolvió un error HTTP {estado}.", {estado});
}

// Se envía el idioma de la página, no la cookie de otra pestaña.
function peticionSQL(url, opciones) {
    return fetch(url, {
        ...opciones,
        headers: {...opciones.headers, "X-Inspector-Idioma": document.documentElement.lang}
    }).catch(() => {
        throw new Error(t("No se pudo contactar con el servidor."));
    });
}

const selectorIdioma = document.getElementById("selector-idioma");
selectorIdioma.addEventListener("change", () => {
    const idioma = document.documentElement.lang;
    const destino = selectorIdioma.value;
    if (destino === idioma) return;
    const ediciones = [...document.querySelectorAll("textarea:not([readonly])")]
        .some(campo => campo.value !== campo.defaultValue);
    const estado = document.getElementById("estado-analisis");
    if ((ediciones || estado?.dataset.estado !== "pendiente") &&
        !window.confirm(t("Cambiar de idioma recarga esta página. Se perderán las consultas editadas y los resultados actuales. ¿Continuar?"))) {
        selectorIdioma.value = idioma;
        return;
    }
    const url = new URL(window.location.href);
    url.searchParams.set("idioma", destino);
    window.location.assign(url);
});
