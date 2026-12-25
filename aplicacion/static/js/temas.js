"use strict";

// Se ejecuta en el <head>, antes de cargar las hojas de estilo.
(() => {
    const raiz = document.documentElement;
    const clave = "inspector-sql.tema";
    const opciones = new Set(["claro", "oscuro", "automatico"]);
    const sistema = typeof window.matchMedia === "function"
        ? window.matchMedia("(prefers-color-scheme: light)")
        : null;

    function validar(valor) {
        return opciones.has(valor) ? valor : "automatico";
    }

    function recuperar() {
        try {
            return validar(window.localStorage.getItem(clave));
        } catch {
            // Modo privado, bloqueo de almacenamiento, etc.
            return "automatico";
        }
    }

    let preferencia = recuperar();
    let selector;

    function aplicar() {
        const efectivo = preferencia === "automatico"
            ? (sistema?.matches ? "claro" : "oscuro")
            : preferencia;
        const anterior = raiz.dataset.tema;
        raiz.dataset.tema = efectivo;
        if (selector) selector.value = preferencia;
        if (anterior !== efectivo) {
            document.dispatchEvent(new CustomEvent("inspector:tema", {
                detail: { tema: efectivo }
            }));
        }
    }

    aplicar();

    function cambioSistema() {
        if (preferencia === "automatico") aplicar();
    }

    if (sistema?.addEventListener) sistema.addEventListener("change", cambioSistema);
    else if (sistema?.addListener) sistema.addListener(cambioSistema);

    // Si hay otras pestañas abiertas del mismo origen, se mantienen sincronizadas.
    window.addEventListener("storage", evento => {
        if (evento.key === clave || evento.key === null) {
            preferencia = recuperar();
            aplicar();
        }
    });

    document.addEventListener("DOMContentLoaded", () => {
        selector = document.getElementById("selector-tema");
        if (!selector) return;
        selector.value = preferencia;
        selector.addEventListener("change", () => {
            preferencia = validar(selector.value);
            try {
                window.localStorage.setItem(clave, preferencia);
            } catch {
                // El cambio sigue siendo funcional durante la sesión.
            }
            aplicar();
        });
        document.getElementById("control-tema").hidden = false;
    });
})();
