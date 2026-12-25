"use strict";

const porId = id => document.getElementById(id);
const consulta = porId("consulta");
const dialecto = porId("dialecto");
const botonGenerar = porId("btn-generar");
const botonEjemplo = porId("btn-ejemplo");
const botonLimpiar = porId("btn-limpiar");
const mensaje = porId("mensaje");
const resultados = porId("resultados-relaciones");
const ejemplo = consulta.defaultValue;
const editor = crearEditorSQL(consulta, porId("editor-codemirror"), dialecto.value, generarDiagrama);
let datosGrafo = null;
let bloqueActual = null;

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
    datosGrafo = null;
    bloqueActual = null;
    resultados.hidden = true;
    porId("nodos-grafo").replaceChildren();
    porId("aristas-grafo").replaceChildren();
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

function invalidarDiagrama() {
    actualizarEstadisticas();
    limpiarMensaje();
    actualizarEstado("pendiente", t("Pendiente"));
    mostrarVacio(t("Diagrama pendiente"), t("Pulsa Generar diagrama para actualizar las relaciones."));
}

function carga(activa) {
    for (const control of [botonGenerar, botonEjemplo, botonLimpiar, dialecto]) control.disabled = activa;
    editor.establecerSoloLectura(activa);
    porId("texto-btn-generar").textContent = activa ? t("Generando…") : t("Generar diagrama");
}

function elemento(etiqueta, clase, texto) {
    const nodo = document.createElement(etiqueta);
    if (clase) nodo.className = clase;
    if (texto !== undefined) nodo.textContent = texto;
    return nodo;
}

const visor = porId("visor-grafo");
const mundo = porId("mundo-grafo");
const svg = porId("aristas-grafo");
const selectorBloque = porId("bloque-grafo");
const selectorElemento = porId("elemento-grafo");
const detalle = porId("detalle-grafo");
const posiciones = new Map();
const tarjetas = new Map();
const nombresTipo = {tabla: t("Tabla"), cte: "CTE", derivada: t("Derivada"), otra: t("Otra fuente")};
const ANCHO = 188, ALTO = 106;
let desplazamiento = {x: 0, y: 0}, escala = 1, arrastre = null;
let seleccionado = "";

function transformar() {
    mundo.style.transform = `translate(${desplazamiento.x}px, ${desplazamiento.y}px) scale(${escala})`;
    porId("zoom-valor").textContent = Math.round(escala * 100) + "%";
}

function ajustar() {
    if (!posiciones.size || !visor.clientWidth || !visor.clientHeight) return;
    const puntos = [...posiciones.values()];
    const x = Math.min(...puntos.map(p => p.x)), y = Math.min(...puntos.map(p => p.y));
    const ancho = Math.max(...puntos.map(p => p.x)) - x + ANCHO;
    const alto = Math.max(...puntos.map(p => p.y)) - y + ALTO;
    escala = Math.min(1.15, Math.max(.18, Math.min((visor.clientWidth - 32) / ancho, (visor.clientHeight - 32) / alto)));
    desplazamiento = {x: (visor.clientWidth - ancho * escala) / 2 - x * escala,
                      y: (visor.clientHeight - alto * escala) / 2 - y * escala};
    transformar();
}

function zoom(factor) {
    const nueva = Math.max(.18, Math.min(2.5, escala * factor));
    const x = visor.clientWidth / 2, y = visor.clientHeight / 2;
    desplazamiento.x = x - (x - desplazamiento.x) * nueva / escala;
    desplazamiento.y = y - (y - desplazamiento.y) * nueva / escala;
    escala = nueva;
    transformar();
}

function nodoSVG(nombre, atributos) {
    const nodo = document.createElementNS("http://www.w3.org/2000/svg", nombre);
    for (const [clave, valor] of Object.entries(atributos)) nodo.setAttribute(clave, valor);
    return nodo;
}

// Punto de intersección con el borde de la tarjeta, no con su centro.
function extremo(a, b) {
    const dx = b.x - a.x, dy = b.y - a.y;
    // Un desplazamiento cero en un eje no limita el recorrido.
    const f = Math.min(dx ? ANCHO / (2 * Math.abs(dx)) : Infinity, dy ? ALTO / (2 * Math.abs(dy)) : Infinity);
    return {x: a.x + ANCHO / 2 + dx * (Number.isFinite(f) ? f : 0),
            y: a.y + ALTO / 2 + dy * (Number.isFinite(f) ? f : 0)};
}

function etiquetaArista(arista) {
    return arista.vinculos.length === 1 ? arista.vinculos[0].tipo : t("{n} vínculos", {n: arista.vinculos.length});
}

function dibujarAristas() {
    svg.replaceChildren();
    for (const arista of bloqueActual.aristas) {
        const a = posiciones.get(arista.origen), b = posiciones.get(arista.destino);
        if (!a || !b) continue;
        const p = extremo(a, b), q = extremo(b, a);
        const grupo = nodoSVG("g", {class: "vinculo-grafo" + (seleccionado === arista.id ? " seleccionado" : "")});
        const d = `M ${p.x} ${p.y} L ${q.x} ${q.y}`;
        grupo.append(nodoSVG("path", {d, class: "arista-area"}),
                     nodoSVG("path", {d, class: "arista-linea" + (arista.vinculos.every(v => v.sintactico) ? " discontinua" : "")}));
        const etiqueta = etiquetaArista(arista);
        const x = (p.x + q.x) / 2, y = (p.y + q.y) / 2;
        const ancho = Math.max(54, etiqueta.length * 7.1 + 14);
        grupo.append(nodoSVG("rect", {x: x - ancho / 2, y: y - 10, width: ancho, height: 20, rx: 5, class: "arista-etiqueta"}));
        const texto = nodoSVG("text", {x, y: y + 4, "text-anchor": "middle"});
        texto.textContent = etiqueta;
        grupo.append(texto);
        const titulo = nodoSVG("title", {});
        titulo.textContent = arista.vinculos.map(v => v.condicion || v.tipo).join("\n");
        grupo.append(titulo);
        grupo.addEventListener("click", () => seleccionar(arista.id));
        svg.append(grupo);
    }
}

function colocar(id, x, y) {
    posiciones.set(id, {x, y});
    const tarjeta = tarjetas.get(id);
    tarjeta.style.left = x + "px";
    tarjeta.style.top = y + "px";
}

function ordenar() {
    if (!bloqueActual) return;
    const n = bloqueActual.fuentes.length;
    const cols = n <= 2 ? Math.max(n, 1) : n === 3 && visor.clientWidth >= 710 ? 3 : n <= 6 ? 2 : 3;
    bloqueActual.fuentes.forEach((f, i) => colocar(f.id, (i % cols) * 274, Math.floor(i / cols) * 178));
    dibujarAristas();
    ajustar();
}

function fuentePorId(id) { return bloqueActual.fuentes.find(f => f.id === id); }

function seleccionar(id) {
    seleccionado = id;
    selectorElemento.value = id;
    for (const [identificador, tarjeta] of tarjetas) tarjeta.setAttribute("aria-pressed", String(id === identificador));
    dibujarAristas();
    detalle.replaceChildren();
    const fuente = fuentePorId(id);
    if (fuente) {
        detalle.append(elemento("strong", "grafo-titulo-detalle", fuente.nombre),
            elemento("p", "", `${nombresTipo[fuente.tipo]} · Alias: ${fuente.alias}`),
            elemento("p", "", t("Columnas calificadas en este bloque: ") + (fuente.columnas.join(", ") || t("ninguna identificada"))));
        if (fuente.bloque_destino !== null) {
            const boton = elemento("button", "boton secundario", t("Abrir bloque de la fuente"));
            boton.type = "button";
            boton.addEventListener("click", () => cambiarBloque(fuente.bloque_destino));
            detalle.append(boton);
        }
        return;
    }
    const arista = bloqueActual.aristas.find(v => v.id === id);
    if (arista) {
        detalle.append(elemento("strong", "grafo-titulo-detalle", fuentePorId(arista.origen).alias + " — " + fuentePorId(arista.destino).alias));
        for (const v of arista.vinculos) {
            detalle.append(elemento("p", "", v.tipo + " · " + v.clausula),
                elemento("pre", "fragmento-advertencia", v.condicion || t("Sin condición explícita")),
                elemento("p", "", v.nota));
        }
    } else {
        detalle.append(elemento("p", "", t("Selecciona un elemento del diagrama para ver el detalle.")));
    }
}

function cambiarBloque(id) {
    bloqueActual = datosGrafo.bloques.find(b => b.id === Number(id));
    if (!bloqueActual) return;
    selectorBloque.value = String(id);
    posiciones.clear();
    tarjetas.clear();
    seleccionado = "";
    porId("nodos-grafo").replaceChildren();
    selectorElemento.replaceChildren(new Option(t("Selecciona un elemento"), ""));
    const grupoFuentes = elemento("optgroup");
    grupoFuentes.label = t("Fuentes");
    for (const fuente of bloqueActual.fuentes) {
        const tarjeta = elemento("button", `nodo-grafo nodo-${fuente.tipo}`);
        tarjeta.type = "button";
        tarjeta.dataset.id = fuente.id;
        tarjeta.title = fuente.nombre + " · " + fuente.alias;
        tarjeta.setAttribute("aria-label", `${nombresTipo[fuente.tipo]} ${fuente.nombre}, alias ${fuente.alias}`);
        tarjeta.append(elemento("span", "nodo-grafo-tipo", nombresTipo[fuente.tipo]),
            elemento("strong", "nodo-grafo-nombre", fuente.nombre),
            elemento("span", "nodo-grafo-alias", "Alias: " + fuente.alias),
            elemento("span", "nodo-grafo-columnas", fuente.columnas.slice(0, 3).join(", ") + (fuente.columnas.length > 3 ? "…" : "") || t("Sin columnas calificadas")));
        tarjeta.addEventListener("click", () => seleccionar(fuente.id));
        porId("nodos-grafo").append(tarjeta);
        tarjetas.set(fuente.id, tarjeta);
        grupoFuentes.append(new Option(`${fuente.alias} · ${fuente.nombre}`, fuente.id));
    }
    selectorElemento.append(grupoFuentes);
    const grupoVinculos = elemento("optgroup");
    grupoVinculos.label = t("Vínculos");
    for (const arista of bloqueActual.aristas) grupoVinculos.append(new Option(
        `${fuentePorId(arista.origen).alias} — ${fuentePorId(arista.destino).alias} · ${etiquetaArista(arista)}`, arista.id));
    if (bloqueActual.aristas.length) selectorElemento.append(grupoVinculos);
    porId("metricas-grafo").textContent = t("{fuentes} fuentes · {pares} pares vinculados · {refs} refs. sin asignar", {fuentes: bloqueActual.fuentes.length, pares: bloqueActual.aristas.length, refs: bloqueActual.columnas_no_asignadas});
    porId("grafo-sin-fuentes").hidden = !!bloqueActual.fuentes.length;
    const pendientes = bloqueActual.sin_resolver;
    porId("sin-resolver-grafo").hidden = !pendientes.length;
    porId("sin-resolver-grafo").open = false;
    porId("titulo-pendientes").textContent = t("Condiciones sin resolver ({n})", {n: pendientes.length});
    const lista = porId("lista-pendientes");
    lista.replaceChildren();
    for (const p of pendientes) {
        lista.append(elemento("strong", "", p.tipo),
            elemento("pre", "fragmento-advertencia", p.condicion || t("Sin condición explícita")),
            elemento("p", "", p.motivo));
    }
    porId("limite-grafo").hidden = !datosGrafo.truncado;
    ordenar();
    seleccionar("");
    visor.scrollTop = 0;
    visor.scrollLeft = 0;
}

function mostrarResultado(datos) {
    datosGrafo = datos;
    selectorBloque.replaceChildren();
    for (const b of datos.bloques) selectorBloque.append(new Option(`${b.id} · ${b.nombre}`, b.id));
    porId("estado-vacio").hidden = true;
    resultados.hidden = false;
    if (datos.bloques.length) cambiarBloque(datos.bloques[0].id);
    actualizarEstado("correcto", datos.truncado ? t("Diagrama limitado") : t("Generado"));
}

selectorBloque.addEventListener("change", () => cambiarBloque(selectorBloque.value));
selectorElemento.addEventListener("change", () => seleccionar(selectorElemento.value));
porId("zoom-mas").addEventListener("click", () => zoom(1.2));
porId("zoom-menos").addEventListener("click", () => zoom(1 / 1.2));
porId("ajustar-grafo").addEventListener("click", ajustar);
porId("reiniciar-grafo").addEventListener("click", ordenar);
window.matchMedia("(max-width: 720px)").addEventListener("change", () => {
    if (bloqueActual) ordenar();
});

visor.addEventListener("pointerdown", e => {
    if (e.button !== 0 || !bloqueActual || e.target.closest(".vinculo-grafo")) return;
    const tarjeta = e.target.closest(".nodo-grafo");
    const id = tarjeta?.dataset.id;
    const inicio = id ? posiciones.get(id) : desplazamiento;
    arrastre = {id, x: e.clientX, y: e.clientY, inicio: {...inicio}, puntero: e.pointerId, movido: false};
    // Capturar solo tras iniciar el movimiento, para conservar el clic de la tarjeta.
});
visor.addEventListener("pointermove", e => {
    if (!arrastre || e.pointerId !== arrastre.puntero) return;
    const dx = e.clientX - arrastre.x, dy = e.clientY - arrastre.y;
    if (!arrastre.movido && Math.hypot(dx, dy) < 4) return;
    if (!arrastre.movido) {
        visor.setPointerCapture(e.pointerId);
        arrastre.movido = true;
        visor.classList.add("arrastrando");
    }
    if (arrastre.id) {
        colocar(arrastre.id, arrastre.inicio.x + dx / escala, arrastre.inicio.y + dy / escala);
        dibujarAristas();
    } else {
        desplazamiento = {x: arrastre.inicio.x + dx, y: arrastre.inicio.y + dy};
        transformar();
    }
});
function finArrastre(e) {
    if (arrastre?.puntero !== e.pointerId) return;
    if (arrastre.movido && arrastre.id) seleccionar(arrastre.id);
    arrastre = null;
    visor.classList.remove("arrastrando");
}
window.addEventListener("pointerup", finArrastre);
window.addEventListener("pointercancel", finArrastre);
visor.addEventListener("keydown", e => {
    if (e.target !== visor) return;
    const movimientos = {ArrowLeft: [40,0], ArrowRight: [-40,0], ArrowUp: [0,40], ArrowDown: [0,-40]};
    if (!movimientos[e.key]) return;
    e.preventDefault();
    desplazamiento.x += movimientos[e.key][0];
    desplazamiento.y += movimientos[e.key][1];
    transformar();
});

async function generarDiagrama() {
    if (botonGenerar.disabled) return;
    limpiarMensaje();
    if (!consulta.value.trim()) {
        mostrarVacio(t("Falta una consulta"), t("Introduce SQL en el editor."));
        actualizarEstado("error", t("Entrada incompleta"));
        mostrarError(t("Introduce una consulta SQL."));
        editor.enfocar();
        return;
    }
    carga(true);
    actualizarEstado("cargando", t("Generando…"));
    mostrarVacio(t("Generando diagrama"), t("Identificando las fuentes y sus relaciones…"));
    try {
        const respuesta = await peticionSQL("/api/relaciones", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ consulta: consulta.value, dialecto: dialecto.value })
        });
        if (!respuesta.headers.get("content-type")?.includes("application/json")) {
            throw new Error(errorHTTP(respuesta.status));
        }
        const datos = await respuesta.json();
        if (!respuesta.ok || !datos.correcto) {
            const error = new Error(datos.error || t("No se pudo generar el diagrama."));
            error.ubicacion = datos.ubicacion;
            throw error;
        }
        mostrarResultado(datos.resultado);
    } catch (error) {
        actualizarEstado("error", t("Error de análisis"));
        mostrarVacio(t("No se pudo generar"), t("Revisa el mensaje del editor y vuelve a intentarlo."));
        mostrarError(error.message, error.ubicacion);
    } finally {
        carga(false);
    }
}

consulta.addEventListener("input", invalidarDiagrama);
consulta.addEventListener("editor-limite", () => mostrarError(t("La consulta no puede superar los 50.000 caracteres.")));
consulta.addEventListener("keydown", evento => {
    if ((evento.ctrlKey || evento.metaKey) && evento.key === "Enter") {
        evento.preventDefault();
        generarDiagrama();
    }
});
dialecto.addEventListener("change", () => {
    editor.establecerDialecto(dialecto.value);
    invalidarDiagrama();
});
botonGenerar.addEventListener("click", generarDiagrama);
botonEjemplo.addEventListener("click", () => {
    editor.establecerTexto(ejemplo);
    dialecto.value = "oracle";
    editor.establecerDialecto(dialecto.value);
    invalidarDiagrama();
    editor.enfocar();
});
botonLimpiar.addEventListener("click", () => {
    editor.establecerTexto("");
    invalidarDiagrama();
    editor.enfocar();
});
actualizarEstadisticas();
