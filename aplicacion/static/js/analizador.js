"use strict";

const consulta = document.getElementById("consulta");
const dialecto = document.getElementById("dialecto");
const botonAnalizar = document.getElementById("btn-analizar");
const botonEjemplo = document.getElementById("btn-ejemplo");
const botonLimpiar = document.getElementById("btn-limpiar");
const resultados = document.getElementById("resultados");
const mensaje = document.getElementById("mensaje");
const estadoVacio = document.getElementById("estado-vacio");
const consultaEjemplo = consulta.defaultValue;

function actualizarEstado(estado, texto) {
    document.getElementById("estado-analisis").dataset.estado = estado;
    document.getElementById("texto-estado").textContent = texto;
    document.getElementById("panel-resultados")
        .setAttribute("aria-busy", String(estado === "cargando"));
}

function mostrarEstadoVacio(titulo, texto) {
    resultados.hidden = true;
    estadoVacio.hidden = false;
    document.getElementById("titulo-vacio").textContent = titulo;
    document.getElementById("texto-vacio").textContent = texto;
}

function mostrarMensaje(texto, esError = false) {
    mensaje.textContent = texto;
    mensaje.classList.toggle("error", esError);
    mensaje.hidden = false;
}

function ocultarMensaje() {
    mensaje.hidden = true;
    mensaje.textContent = "";
}

function actualizarEstadisticas() {
    const lineas = consulta.value.split("\n").length;
    const caracteres = consulta.value.length;
    document.getElementById("editor-estadisticas").textContent =
        `${lineas} ${lineas === 1 ? "línea" : "líneas"} · ${caracteres} caracteres`;
}

// Cuando el SQL cambia, el resultado anterior deja de ser válido.
function invalidarResultados() {
    actualizarEstadisticas();
    ocultarMensaje();
    actualizarEstado("pendiente", "Pendiente");
    mostrarEstadoVacio(
        "Consulta pendiente de análisis",
        "Pulsa Analizar consulta para obtener los resultados actualizados."
    );
    document.getElementById("consulta-formateada").textContent = "";
    document.getElementById("estado-copia").textContent = "";
}

function actualizarMetricas(metricas) {
    document.getElementById("total-tablas").textContent = metricas.tablas;
    document.getElementById("total-columnas").textContent = metricas.columnas;
    document.getElementById("total-uniones").textContent = metricas.uniones;
    document.getElementById("total-subconsultas").textContent = metricas.subconsultas;
}

function rellenarTabla(identificador, registros, propiedades) {
    const cuerpoTabla = document.getElementById(identificador);
    cuerpoTabla.replaceChildren();

    if (!registros.length) {
        const celda = cuerpoTabla.insertRow().insertCell();
        celda.colSpan = propiedades.length;
        celda.textContent = "No se han identificado elementos.";
        return;
    }

    for (const registro of registros) {
        const fila = cuerpoTabla.insertRow();
        for (const propiedad of propiedades) {
            const valor = registro[propiedad];
            fila.insertCell().textContent = valor === "" || valor == null ? "—" : valor;
        }
    }
}

function mostrarResultados(resultado) {
    actualizarMetricas(resultado.metricas);

    rellenarTabla("lista-tablas", resultado.tablas, ["nombre", "esquema", "alias"]);
    rellenarTabla("lista-columnas", resultado.columnas, ["expresion", "alias"]);

    document.getElementById("tipo-consulta").textContent = resultado.tipo;
    document.getElementById("dialecto-resultado").textContent =
        dialecto.selectedOptions[0].textContent;
    document.getElementById("consulta-formateada").textContent = resultado.consulta_formateada;

    mostrarDetalle(resultado);
    mostrarAST(resultado.ast);
    document.getElementById("estado-copia").textContent = "";

    activarPestana(document.getElementById("tab-resumen"));
    estadoVacio.hidden = true;
    resultados.hidden = false;
    actualizarEstado("correcto", "Analizada");
}

function establecerEstadoCarga(cargando) {
    botonAnalizar.disabled = cargando;
    botonEjemplo.disabled = cargando;
    botonLimpiar.disabled = cargando;
    consulta.readOnly = cargando;
    dialecto.disabled = cargando;
    document.getElementById("texto-btn-analizar").textContent =
        cargando ? "Analizando…" : "Analizar consulta";
}

async function analizarConsulta() {
    if (botonAnalizar.disabled) return;

    ocultarMensaje();
    const textoConsulta = consulta.value.trim();

    if (!textoConsulta) {
        actualizarEstado("pendiente", "Pendiente");
        mostrarEstadoVacio("No hay consulta", "Escribe o pega una consulta SELECT en el editor.");
        mostrarMensaje("Introduce una consulta SQL antes de analizar.", true);
        consulta.focus();
        return;
    }

    establecerEstadoCarga(true);
    actualizarEstado("cargando", "Analizando…");
    mostrarEstadoVacio("Analizando consulta", "Procesando su estructura SQL…");

    try {
        const respuesta = await fetch("/api/analizar", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ consulta: textoConsulta, dialecto: dialecto.value })
        });

        if (!respuesta.headers.get("content-type")?.includes("application/json")) {
            throw new Error(`El servidor devolvió un error HTTP ${respuesta.status}.`);
        }

        const datos = await respuesta.json();
        if (!respuesta.ok || !datos.correcto) {
            throw new Error(datos.error || "No se pudo analizar la consulta.");
        }

        mostrarResultados(datos.resultado);
    } catch (error) {
        actualizarEstado("error", "Error de análisis");
        mostrarEstadoVacio("No se pudo analizar", "Revisa el mensaje de error del editor y vuelve a intentarlo.");
        mostrarMensaje(error.message, true);
    } finally {
        establecerEstadoCarga(false);
    }
}

botonAnalizar.addEventListener("click", analizarConsulta);
consulta.addEventListener("input", invalidarResultados);
dialecto.addEventListener("change", invalidarResultados);

botonEjemplo.addEventListener("click", () => {
    consulta.value = consultaEjemplo;
    dialecto.value = "oracle";
    invalidarResultados();
    consulta.focus();
});

botonLimpiar.addEventListener("click", () => {
    consulta.value = "";
    invalidarResultados();
    consulta.focus();
});

consulta.addEventListener("keydown", (evento) => {
    if ((evento.ctrlKey || evento.metaKey) && evento.key === "Enter") {
        evento.preventDefault();
        analizarConsulta();
    }
});

document.getElementById("btn-copiar-sql").addEventListener("click", async () => {
    const estado = document.getElementById("estado-copia");
    const sql = document.getElementById("consulta-formateada").textContent;
    try {
        await navigator.clipboard.writeText(sql);
        estado.textContent = "Consulta copiada al portapapeles.";
    } catch {
        estado.textContent = "No se pudo copiar. Selecciona el texto y usa Ctrl+C.";
    }
});

actualizarEstadisticas();
