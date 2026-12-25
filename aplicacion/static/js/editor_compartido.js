"use strict";

// Adaptador compartido. El textarea sigue funcionando si falla el bundle local.
function crearEditorSQL(textarea, montaje, dialecto, accion) {
    try {
        if (window.InspectorEditor) {
            const editor = window.InspectorEditor.crear(textarea, montaje, dialecto, accion);
            const contenido = montaje.querySelector(".cm-content");
            if (textarea.getAttribute("aria-label")) {
                contenido.setAttribute("aria-label", textarea.getAttribute("aria-label"));
            }
            if (textarea.readOnly) {
                editor.establecerSoloLectura(true);
                contenido.removeAttribute("aria-describedby");
            }
            return editor;
        }
    } catch (error) {
        console.warn(t("No se pudo inicializar el editor avanzado."), error);
        montaje.replaceChildren();
        montaje.hidden = true;
        textarea.hidden = false;
    }

    return {
        establecerTexto(texto) { textarea.value = texto; },
        establecerDialecto() {},
        establecerSoloLectura(valor) { textarea.readOnly = valor; },
        enfocar() { textarea.focus(); },
        limpiarDiagnostico() {},
        mostrarDiagnostico() {}
    };
}
