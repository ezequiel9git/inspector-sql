"use strict";

const porId = id => document.getElementById(id);
const consulta = porId("consulta");
const dialecto = porId("dialecto");
const botonInspeccionar = porId("btn-inspeccionar");
const botonEjemplo = porId("btn-ejemplo");
const botonLimpiar = porId("btn-limpiar");
const mensaje = porId("mensaje");
const resultados = porId("resultados-jasper");
const ejemplo = consulta.defaultValue;
const editor = crearEditorSQL(consulta, porId("editor-codemirror"), dialecto.value, inspeccionarConsulta);
let inspeccionActual = null;

function actualizarEstadisticas() {
    const lineas = consulta.value.split("\n").length;
    porId("editor-estadisticas").textContent = `${lineas} ${lineas === 1 ? "línea" : "líneas"} · ${Array.from(consulta.value).length} caracteres`;
}

function actualizarEstado(estado, texto) {
    porId("estado-analisis").dataset.estado = estado;
    porId("texto-estado").textContent = texto;
    porId("panel-resultados").setAttribute("aria-busy", String(estado === "cargando"));
}

function mostrarVacio(titulo, texto) {
    inspeccionActual = null;
    resultados.hidden = true;
    porId("estado-vacio").hidden = false;
    porId("titulo-vacio").textContent = titulo;
    porId("texto-vacio").textContent = texto;
}

function limpiarMensaje() {
    mensaje.hidden = true;
    mensaje.textContent = "";
    editor.limpiarDiagnostico();
}

function mostrarError(texto, ubicacion) {
    mensaje.textContent = ubicacion ? `${texto} Línea ${ubicacion.linea}, columna ${ubicacion.columna}.` : texto;
    mensaje.hidden = false;
    editor.mostrarDiagnostico(ubicacion, mensaje.textContent);
}

function invalidarInspeccion() {
    actualizarEstadisticas();
    limpiarMensaje();
    actualizarEstado("pendiente", "Pendiente");
    mostrarVacio("Inspección pendiente", "Pulsa Inspeccionar consulta para actualizar los parámetros.");
}

function carga(activa) {
    for (const control of [botonInspeccionar, botonEjemplo, botonLimpiar, dialecto]) control.disabled = activa;
    editor.establecerSoloLectura(activa);
    porId("texto-btn-inspeccionar").textContent = activa ? "Inspeccionando…" : "Inspeccionar consulta";
}

function elemento(etiqueta, clase, texto) {
    const nodo = document.createElement(etiqueta);
    if (clase) nodo.className = clase;
    if (texto !== undefined) nodo.textContent = texto;
    return nodo;
}

const filtro = porId("filtro-parametros");
const nombresContexto = {
    sql: "SQL",
    comentario: "Comentario o hint",
    literal_identificador: "Literal / identificador",
    adyacente: "Token adyacente",
    indeterminado: "Indeterminado"
};

function insignia(tipo) {
    const clases = {"$P": "valor", "$P!": "dinamico", "$X": "condicion"};
    return elemento("span", `jasper-insignia tipo-${clases[tipo] || "valor"}`, tipo);
}

function vacio(contenedor, texto) {
    contenedor.append(elemento("p", "sin-diferencias", texto));
}

function renderizarParametros() {
    if (!inspeccionActual) return;
    const lista = porId("jr-lista-parametros");
    lista.replaceChildren();
    const termino = filtro.value.trim().toLocaleLowerCase();
    const registros = inspeccionActual.parametros.filter(p => p.nombre.toLocaleLowerCase().includes(termino));
    porId("jr-resumen-parametros").textContent = `${registros.length} de ${inspeccionActual.parametros.length}`;
    for (const p of registros) {
        const tarjeta = elemento("div", "jasper-tarjeta");
        const cuerpo = elemento("div", "jasper-cuerpo");
        cuerpo.append(elemento("strong", "jasper-nombre", p.nombre),
            elemento("span", "jasper-meta", `${p.usos} ${p.usos === 1 ? "uso" : "usos"} · Líneas ${p.lineas.join(", ")}`));
        const tipos = elemento("div", "jasper-tipos");
        p.tipos.forEach(tipo => tipos.append(insignia(tipo)));
        tarjeta.append(cuerpo, tipos);
        lista.append(tarjeta);
    }
    if (!registros.length) vacio(lista, termino ? "No hay parámetros que coincidan." : "No se identificaron parámetros de informe.");
}

function renderizarApariciones(datos) {
    const lista = porId("jr-lista-apariciones");
    lista.replaceChildren();
    for (const a of datos.apariciones) {
        const tarjeta = elemento("article", "jasper-tarjeta jasper-detalle-aparicion");
        const fila = elemento("div", "jasper-cabecera-lista");
        fila.append(insignia(a.tipo), elemento("span", "jasper-meta",
            `Línea ${a.ubicacion.linea} · Columna ${a.ubicacion.columna} · ${nombresContexto[a.contexto] || a.contexto}`));
        tarjeta.append(fila, elemento("code", "jasper-expresion", a.texto));
        if (a.funcion) tarjeta.append(elemento("span", "jasper-meta", "Función: " + a.funcion));
        if (a.parametros.length) tarjeta.append(elemento("span", "jasper-meta", "Parámetros: " + a.parametros.join(", ")));
        lista.append(tarjeta);
    }
    if (!datos.apariciones.length) vacio(lista, "No hay expresiones JasperReports en la consulta.");
}

function renderizarDiagnostico(datos) {
    const lista = porId("jr-lista-diagnosticos");
    lista.replaceChildren();
    const nombresNivel = {error: "Error", aviso: "Aviso", info: "Información"};
    for (const d of datos.diagnosticos) {
        const tarjeta = elemento("article", `jasper-diagnostico diagnostico-${d.nivel}`);
        const fila = elemento("div", "jasper-cabecera-lista");
        fila.append(elemento("strong", "", nombresNivel[d.nivel] || d.nivel),
            elemento("span", "jasper-meta", d.ubicacion ? `Línea ${d.ubicacion.linea} · Columna ${d.ubicacion.columna}` : "SQL de referencia"));
        tarjeta.append(fila, elemento("p", "", d.mensaje));
        lista.append(tarjeta);
    }
    if (!datos.diagnosticos.length) vacio(lista, "No se detectaron limitaciones adicionales con estas reglas. No garantiza una ejecución válida.");
}

function renderizarReferencia(datos) {
    const disponible = datos.sql_referencia !== null && datos.estructura !== null;
    porId("jr-sin-referencia").hidden = disponible;
    porId("jr-con-referencia").hidden = !disponible;
    porId("jr-copiar").disabled = !disponible;
    porId("jr-estado-copia").textContent = "";
    porId("jr-sql").textContent = disponible ? datos.sql_referencia : "";
    const marcadores = porId("jr-lista-marcadores");
    const fuentes = porId("jr-lista-fuentes");
    marcadores.replaceChildren();
    fuentes.replaceChildren();
    if (!disponible) return;
    for (const r of datos.referencias) {
        const fila = elemento("div", "jasper-fila");
        fila.append(elemento("code", "", r.marcador), elemento("span", "", r.parametro));
        marcadores.append(fila);
    }
    if (!datos.referencias.length) vacio(marcadores, "No ha sido necesario generar marcadores.");
    for (const t of datos.estructura.tablas) {
        const fila = elemento("div", "jasper-fila");
        fila.append(elemento("code", "", [t.esquema, t.nombre].filter(Boolean).join(".")), elemento("span", "", t.alias || "—"));
        fuentes.append(fila);
    }
    if (!datos.estructura.tablas.length) vacio(fuentes, "No se identificaron fuentes externas.");
    const m = datos.estructura.metricas;
    porId("jr-metricas-sql").textContent = `${datos.estructura.tipo} · ${m.columnas} expresiones de salida · ${m.uniones} uniones · ${m.subconsultas} subconsultas`;
}

function mostrarResultado(datos) {
    inspeccionActual = datos;
    filtro.value = "";
    porId("jr-total").textContent = datos.metricas.parametros;
    porId("jr-valores").textContent = datos.metricas.valor;
    porId("jr-dinamicos").textContent = datos.metricas.dinamicos;
    porId("jr-condiciones").textContent = datos.metricas.condiciones;
    const estados = {
        interpretado: ["Estructura interpretable", "Los parámetros de valor se han sustituido por marcadores simbólicos. No se validan sus valores reales."],
        orientativo: ["Representación orientativa", "Las condiciones $X dependen de valores y configuración desconocidos. La estructura mostrada representa solo una posibilidad."],
        bloqueado: ["Solo inventario disponible", "Hay expresiones dinámicas, dudosas o no admitidas. No se ha inventado SQL ni una estructura final."],
        error: ["SQL de referencia no interpretable", "Los parámetros se conservan en el inventario. Revisa el diagnóstico y la consulta."]
    };
    const [titulo, explicacion] = estados[datos.estado];
    porId("jr-estado").dataset.resultado = datos.estado;
    porId("jr-estado-titulo").textContent = titulo;
    porId("jr-estado-texto").textContent = datos.estado === "interpretado" && !datos.metricas.apariciones
        ? "No se han detectado expresiones JasperReports. Se ha analizado la consulta SQL original."
        : explicacion;
    renderizarParametros();
    renderizarApariciones(datos);
    renderizarDiagnostico(datos);
    renderizarReferencia(datos);
    activarPestana(porId("tab-parametros"));
    porId("estado-vacio").hidden = true;
    resultados.hidden = false;
    actualizarEstado(datos.estado === "error" ? "error" : "correcto",
        datos.estado === "interpretado" ? "Inspeccionada" : datos.estado === "orientativo" ? "Orientativa" : datos.estado === "error" ? "SQL no interpretable" : "Inventario");
}

filtro.addEventListener("input", renderizarParametros);
porId("jr-copiar").addEventListener("click", async () => {
    if (inspeccionActual?.sql_referencia == null) return;
    try {
        await navigator.clipboard.writeText(inspeccionActual.sql_referencia);
        porId("jr-estado-copia").textContent = "Representación copiada al portapapeles.";
    } catch {
        porId("jr-estado-copia").textContent = "No se ha podido copiar. Selecciona el SQL y cópialo manualmente.";
    }
});

async function inspeccionarConsulta() {
    if (botonInspeccionar.disabled) return;
    limpiarMensaje();
    if (!consulta.value.trim()) {
        mostrarVacio("Falta una consulta", "Introduce SQL en el editor.");
        actualizarEstado("error", "Entrada incompleta");
        mostrarError("Introduce una consulta SQL.");
        editor.enfocar();
        return;
    }
    carga(true);
    actualizarEstado("cargando", "Inspeccionando…");
    mostrarVacio("Inspeccionando consulta", "Identificando expresiones JasperReports…");
    try {
        const respuesta = await fetch("/api/jasperreports", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ consulta: consulta.value, dialecto: dialecto.value })
        });
        if (!respuesta.headers.get("content-type")?.includes("application/json")) {
            throw new Error(`El servidor devolvió un error HTTP ${respuesta.status}.`);
        }
        const datos = await respuesta.json();
        if (!respuesta.ok || !datos.correcto) {
            const error = new Error(datos.error || "No se pudo inspeccionar la consulta.");
            error.ubicacion = datos.ubicacion;
            throw error;
        }
        mostrarResultado(datos.resultado);
    } catch (error) {
        actualizarEstado("error", "Error de inspección");
        mostrarVacio("No se pudo inspeccionar", "Revisa el mensaje del editor y vuelve a intentarlo.");
        mostrarError(error.message, error.ubicacion);
    } finally {
        carga(false);
    }
}

consulta.addEventListener("input", invalidarInspeccion);
consulta.addEventListener("editor-limite", () => mostrarError("La consulta no puede superar los 50.000 caracteres."));
consulta.addEventListener("keydown", evento => {
    if ((evento.ctrlKey || evento.metaKey) && evento.key === "Enter") {
        evento.preventDefault();
        inspeccionarConsulta();
    }
});
dialecto.addEventListener("change", () => {
    editor.establecerDialecto(dialecto.value);
    invalidarInspeccion();
});
botonInspeccionar.addEventListener("click", inspeccionarConsulta);
botonEjemplo.addEventListener("click", () => {
    editor.establecerTexto(ejemplo);
    dialecto.value = "oracle";
    editor.establecerDialecto(dialecto.value);
    invalidarInspeccion();
    editor.enfocar();
});
botonLimpiar.addEventListener("click", () => {
    editor.establecerTexto("");
    invalidarInspeccion();
    editor.enfocar();
});
actualizarEstadisticas();
