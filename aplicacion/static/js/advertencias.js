"use strict";

const porId = id => document.getElementById(id);
const consulta = porId("consulta");
const dialecto = porId("dialecto");
const botonRevisar = porId("btn-revisar");
const botonEjemplo = porId("btn-ejemplo");
const botonLimpiar = porId("btn-limpiar");
const mensaje = porId("mensaje");
const resultados = porId("resultados-advertencias");
const lista = porId("lista-advertencias");
const filtros = [...document.querySelectorAll(".filtro-advertencia")];
const ejemplo = consulta.defaultValue;
const editor = crearEditorSQL(consulta, porId("editor-codemirror"), dialecto.value, revisarConsulta);
let revisionActual = null;
let filtroActivo = "todos";

function actualizarEstadisticas() {
    const lineas = consulta.value.split("\n").length;
    porId("editor-estadisticas").textContent = estadisticasSQL(lineas, Array.from(consulta.value).length);
}

function actualizarEstado(estado, texto) {
    porId("estado-analisis").dataset.estado = estado;
    porId("texto-estado").textContent = texto;
    porId("panel-resultados").setAttribute("aria-busy", String(estado === "cargando"));
}

function mostrarVacio(titulo, texto) {
    revisionActual = null;
    resultados.hidden = true;
    lista.replaceChildren();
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
    mensaje.textContent = mensajeUbicado(texto, ubicacion);
    mensaje.hidden = false;
    editor.mostrarDiagnostico(ubicacion, mensaje.textContent);
}

function invalidarRevision() {
    actualizarEstadisticas();
    limpiarMensaje();
    actualizarEstado("pendiente", t("Pendiente"));
    mostrarVacio(t("Revisión pendiente"), t("Pulsa Revisar consulta para obtener los hallazgos actualizados."));
}

function carga(activa) {
    for (const control of [botonRevisar, botonEjemplo, botonLimpiar, dialecto]) control.disabled = activa;
    editor.establecerSoloLectura(activa);
    porId("texto-btn-revisar").textContent = activa ? t("Revisando…") : t("Revisar consulta");
}

function elemento(etiqueta, clase, texto) {
    const nodo = document.createElement(etiqueta);
    if (clase) nodo.className = clase;
    if (texto !== undefined) nodo.textContent = texto;
    return nodo;
}

function tarjeta(hallazgo, abierta) {
    const nombres = { alta: t("Alta"), media: t("Media"), informativa: t("Informativa") };
    const detalle = elemento("details", `tarjeta-advertencia advertencia-${hallazgo.nivel}`);
    detalle.open = abierta;
    const resumen = elemento("summary", "cabecera-advertencia");
    const identificador = elemento("div", "identificador-advertencia");
    identificador.append(
        elemento("span", "codigo-regla", `${hallazgo.codigo} · ${hallazgo.categoria}`),
        elemento("strong", "titulo-advertencia", hallazgo.titulo),
        elemento("span", "referencia-advertencia",
            t("Bloque {bloque} · {clausula}", {bloque: hallazgo.bloque, clausula: hallazgo.clausula}) + (hallazgo.ubicacion ? t(" · Ref. línea {linea}", {linea: hallazgo.ubicacion.linea}) : ""))
    );
    resumen.append(identificador, elemento("span", `nivel-advertencia nivel-${hallazgo.nivel}`, nombres[hallazgo.nivel]));
    detalle.append(resumen);

    const contenido = elemento("div", "contenido-advertencia");
    contenido.append(
        elemento("span", "etiqueta-fragmento", t("Fragmento interpretado")),
        elemento("pre", "fragmento-advertencia", hallazgo.fragmento),
        elemento("p", "explicacion-advertencia", hallazgo.explicacion)
    );
    const recomendacion = elemento("div", "recomendacion-advertencia");
    recomendacion.append(elemento("strong", "", t("Recomendación")), elemento("p", "", hallazgo.recomendacion));
    contenido.append(recomendacion);
    detalle.append(contenido);
    return detalle;
}

function renderizarHallazgos() {
    if (!revisionActual) return;
    const hallazgos = revisionActual.hallazgos.filter(h => filtroActivo === "todos" || h.nivel === filtroActivo);
    for (const filtro of filtros) {
        filtro.setAttribute("aria-pressed", String(filtro.dataset.nivel === filtroActivo));
    }
    const total = filtroActivo === "todos" ? revisionActual.total : revisionActual.totales[filtroActivo];
    porId("resumen-filtro").textContent = hallazgos.length === total
        ? t(total === 1 ? "{n} hallazgo" : "{n} hallazgos", {n: total})
        : t("{n} de {total} hallazgos", {n: hallazgos.length, total});
    lista.replaceChildren();
    lista.scrollTop = 0;
    if (!hallazgos.length) {
        const completo = revisionActual.total === 0 && !revisionActual.truncado;
        const texto = completo
            ? t("No se han detectado hallazgos con las reglas disponibles. Esto no garantiza que la consulta sea óptima.")
            : t("No hay hallazgos visibles para este filtro.");
        lista.append(elemento("p", "sin-diferencias", texto));
        return;
    }
    const fragmento = document.createDocumentFragment();
    hallazgos.forEach((hallazgo, indice) => fragmento.append(tarjeta(hallazgo, indice === 0)));
    lista.append(fragmento);
}

function mostrarResultado(datos) {
    revisionActual = datos;
    filtroActivo = "todos";
    porId("total-todos").textContent = datos.total;
    for (const nivel of ["alta", "media", "informativa"]) porId(`total-${nivel}`).textContent = datos.totales[nivel];
    porId("resumen-reglas").textContent = t("{reglas} reglas · {revisados}/{bloques} bloques", {reglas: datos.reglas, revisados: datos.bloques_revisados, bloques: datos.bloques});
    porId("aviso-limite").hidden = !datos.truncado;
    porId("estado-vacio").hidden = true;
    resultados.hidden = false;
    renderizarHallazgos();
    actualizarEstado("correcto", datos.truncado ? t("Revisión limitada") : t("Revisada"));
}

async function revisarConsulta() {
    if (botonRevisar.disabled) return;
    limpiarMensaje();
    if (!consulta.value.trim()) {
        mostrarVacio(t("Falta una consulta"), t("Introduce SQL en el editor."));
        actualizarEstado("error", t("Entrada incompleta"));
        mostrarError(t("Introduce una consulta SQL."));
        editor.enfocar();
        return;
    }
    carga(true);
    actualizarEstado("cargando", t("Revisando…"));
    mostrarVacio(t("Revisando consulta"), t("Evaluando las reglas de análisis estático…"));
    try {
        const respuesta = await peticionSQL("/api/advertencias", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ consulta: consulta.value, dialecto: dialecto.value })
        });
        if (!respuesta.headers.get("content-type")?.includes("application/json")) {
            throw new Error(errorHTTP(respuesta.status));
        }
        const datos = await respuesta.json();
        if (!respuesta.ok || !datos.correcto) {
            const error = new Error(datos.error || t("No se pudo revisar la consulta."));
            error.ubicacion = datos.ubicacion;
            throw error;
        }
        mostrarResultado(datos.resultado);
    } catch (error) {
        actualizarEstado("error", t("Error de revisión"));
        mostrarVacio(t("No se pudo revisar"), t("Revisa el mensaje del editor y vuelve a intentarlo."));
        mostrarError(error.message, error.ubicacion);
    } finally {
        carga(false);
    }
}

consulta.addEventListener("input", invalidarRevision);
consulta.addEventListener("editor-limite", () => mostrarError(t("La consulta no puede superar los 50.000 caracteres.")));
consulta.addEventListener("keydown", evento => {
    if ((evento.ctrlKey || evento.metaKey) && evento.key === "Enter") {
        evento.preventDefault();
        revisarConsulta();
    }
});
dialecto.addEventListener("change", () => {
    editor.establecerDialecto(dialecto.value);
    invalidarRevision();
});
botonRevisar.addEventListener("click", revisarConsulta);
botonEjemplo.addEventListener("click", () => {
    editor.establecerTexto(ejemplo);
    dialecto.value = "oracle";
    editor.establecerDialecto(dialecto.value);
    invalidarRevision();
    editor.enfocar();
});
botonLimpiar.addEventListener("click", () => {
    editor.establecerTexto("");
    invalidarRevision();
    editor.enfocar();
});
for (const filtro of filtros) filtro.addEventListener("click", () => {
    filtroActivo = filtro.dataset.nivel;
    renderizarHallazgos();
});
actualizarEstadisticas();
