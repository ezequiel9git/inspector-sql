"use strict";

const consulta = document.getElementById("consulta");
const salida = document.getElementById("consulta-formateada");
const dialecto = document.getElementById("dialecto");
const indentacion = document.getElementById("indentacion");
const palabras = document.getElementById("palabras");
const columnas = document.getElementById("columnas");
const botonFormatear = document.getElementById("btn-formatear");
const botonEjemplo = document.getElementById("btn-ejemplo");
const botonLimpiar = document.getElementById("btn-limpiar");
const botonCopiar = document.getElementById("btn-copiar");
const botonDescargar = document.getElementById("btn-descargar");
const resultado = document.getElementById("resultado-formato");
const estadoVacio = document.getElementById("estado-vacio");
const mensaje = document.getElementById("mensaje");
const estadoCopia = document.getElementById("estado-copia");
const ejemplo = consulta.defaultValue;
const editor = crearEditorSQL(consulta, document.getElementById("editor-codemirror"), dialecto.value, formatearConsulta);
let editorResultado = null;

function actualizarEstado(estado, texto) {
    document.getElementById("estado-analisis").dataset.estado = estado;
    document.getElementById("texto-estado").textContent = texto;
    document.getElementById("panel-resultados").setAttribute("aria-busy", String(estado === "cargando"));
}

function mostrarEstadoVacio(titulo, texto) {
    resultado.hidden = true;
    estadoVacio.hidden = false;
    document.getElementById("titulo-vacio").textContent = titulo;
    document.getElementById("texto-vacio").textContent = texto;
    botonCopiar.disabled = true;
    botonDescargar.disabled = true;
    estadoCopia.textContent = "";
    if (editorResultado) editorResultado.establecerTexto("");
}

function mostrarMensaje(texto, error = false) {
    mensaje.textContent = texto;
    mensaje.classList.toggle("error", error);
    mensaje.hidden = false;
}

function limpiarMensaje() {
    mensaje.hidden = true;
    mensaje.textContent = "";
    editor.limpiarDiagnostico();
}

function estadisticas(texto) {
    const lineas = texto.split("\n").length;
    return `${lineas} ${lineas === 1 ? "línea" : "líneas"} · ${Array.from(texto).length} caracteres`;
}

function invalidarResultado() {
    document.getElementById("editor-estadisticas").textContent = estadisticas(consulta.value);
    limpiarMensaje();
    actualizarEstado("pendiente", "Pendiente");
    mostrarEstadoVacio("Consulta pendiente de formato", "Pulsa Formatear consulta para actualizar el resultado.");
}

function cambiarDialectos() {
    editor.establecerDialecto(dialecto.value);
    if (editorResultado) editorResultado.establecerDialecto(dialecto.value);
    invalidarResultado();
}

function carga(activa) {
    for (const control of [botonFormatear, botonEjemplo, botonLimpiar, dialecto, indentacion, palabras, columnas]) {
        control.disabled = activa;
    }
    editor.establecerSoloLectura(activa);
    document.getElementById("texto-btn-formatear").textContent = activa ? "Formateando…" : "Formatear consulta";
}

function mostrarResultado(datos) {
    estadoVacio.hidden = true;
    resultado.hidden = false;

    // Montar el visor solo cuando es visible; conserva la alternativa nativa.
    if (!editorResultado) {
        salida.value = datos.consulta_formateada;
        editorResultado = crearEditorSQL(salida, document.getElementById("editor-resultado"), dialecto.value, formatearConsulta);
    }
    editorResultado.establecerTexto(datos.consulta_formateada);

    document.getElementById("resultado-estadisticas").textContent = estadisticas(datos.consulta_formateada);
    document.getElementById("cambio-lineas").textContent = `${datos.lineas_original} → ${datos.lineas_resultado} líneas`;
    document.getElementById("verificacion-formato").textContent = datos.cambios ? "Estructura verificada" : "Sin cambios necesarios";
    botonCopiar.disabled = false;
    botonDescargar.disabled = false;
    actualizarEstado("correcto", datos.cambios ? "Formateada" : "Sin cambios");
}

async function formatearConsulta() {
    if (botonFormatear.disabled) return;
    limpiarMensaje();

    if (!consulta.value.trim()) {
        invalidarResultado();
        mostrarMensaje("Introduce una consulta SQL antes de formatear.", true);
        editor.enfocar();
        return;
    }

    carga(true);
    actualizarEstado("cargando", "Formateando…");
    mostrarEstadoVacio("Formateando consulta", "Comprobando los tokens y la estructura SQL…");

    try {
        const respuesta = await fetch("/api/formatear", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                consulta: consulta.value,
                dialecto: dialecto.value,
                opciones: {
                    indentacion: Number(indentacion.value),
                    palabras: palabras.value,
                    columnas: columnas.value === "true"
                }
            })
        });
        if (!respuesta.headers.get("content-type")?.includes("application/json")) {
            throw new Error(`El servidor devolvió un error HTTP ${respuesta.status}.`);
        }
        const datos = await respuesta.json();
        if (!respuesta.ok || !datos.correcto) {
            const error = new Error(datos.error || "No se pudo formatear la consulta.");
            error.ubicacion = datos.ubicacion;
            throw error;
        }
        mostrarResultado(datos.resultado);
    } catch (error) {
        actualizarEstado("error", "Error de formato");
        mostrarEstadoVacio("No se pudo formatear", "Revisa la consulta y el mensaje del editor.");
        const ubicacion = error.ubicacion;
        const texto = ubicacion ? `${error.message} Línea ${ubicacion.linea}, columna ${ubicacion.columna}.` : error.message;
        mostrarMensaje(texto, true);
        editor.mostrarDiagnostico(ubicacion, texto);
    } finally {
        carga(false);
    }
}

consulta.addEventListener("input", invalidarResultado);
consulta.addEventListener("editor-limite", () => mostrarMensaje("La consulta no puede superar los 50.000 caracteres.", true));
consulta.addEventListener("keydown", evento => {
    if ((evento.ctrlKey || evento.metaKey) && evento.key === "Enter") {
        evento.preventDefault();
        formatearConsulta();
    }
});
dialecto.addEventListener("change", cambiarDialectos);
for (const opcion of [indentacion, palabras, columnas]) opcion.addEventListener("change", invalidarResultado);
botonFormatear.addEventListener("click", formatearConsulta);
botonEjemplo.addEventListener("click", () => {
    editor.establecerTexto(ejemplo);
    dialecto.value = "oracle";
    cambiarDialectos();
    editor.enfocar();
});
botonLimpiar.addEventListener("click", () => {
    editor.establecerTexto("");
    invalidarResultado();
    editor.enfocar();
});

botonCopiar.addEventListener("click", async () => {
    try {
        await navigator.clipboard.writeText(salida.value);
        estadoCopia.textContent = "SQL copiado al portapapeles.";
    } catch {
        estadoCopia.textContent = "Selecciona el resultado y pulsa Ctrl+C.";
        editorResultado?.enfocar();
    }
});

botonDescargar.addEventListener("click", () => {
    const archivo = new Blob([salida.value], { type: "text/plain;charset=utf-8" });
    const enlace = document.createElement("a");
    const url = URL.createObjectURL(archivo);
    enlace.href = url;
    enlace.download = "consulta-formateada.sql";
    document.body.append(enlace);
    enlace.click();
    enlace.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    estadoCopia.textContent = "Archivo SQL preparado.";
});

document.getElementById("editor-estadisticas").textContent = estadisticas(consulta.value);
