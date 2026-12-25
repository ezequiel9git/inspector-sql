"use strict";

const porId = id => document.getElementById(id);
const dialecto = porId("dialecto");
const botonComparar = porId("btn-comparar");
const botonIntercambiar = porId("btn-intercambiar");
const botonEjemplo = porId("btn-ejemplo");
const botonLimpiar = porId("btn-limpiar");
const soloCambios = porId("solo-cambios");
const resultados = porId("resultados-comparador");
const entradas = {};
let resultadoActual = null;

for (const lado of ["a", "b"]) {
    const textarea = porId(`consulta-${lado}`);
    entradas[lado] = {
        textarea,
        ejemplo: textarea.defaultValue,
        editor: crearEditorSQL(textarea, porId(`editor-${lado}`), dialecto.value, compararConsultas)
    };
    textarea.addEventListener("input", invalidarComparacion);
    textarea.addEventListener("editor-limite", () => mostrarError(t("La consulta no puede superar los 50.000 caracteres."), lado));
    textarea.addEventListener("keydown", evento => {
        if ((evento.ctrlKey || evento.metaKey) && evento.key === "Enter") {
            evento.preventDefault();
            compararConsultas();
        }
    });
}

function actualizarEstadisticas() {
    for (const [lado, entrada] of Object.entries(entradas)) {
        const texto = entrada.textarea.value;
        const lineas = texto.split("\n").length;
        porId(`estadisticas-${lado}`).textContent = estadisticasSQL(lineas, Array.from(texto).length);
    }
}

function cambiarEstado(estado, texto) {
    porId("estado-analisis").dataset.estado = estado;
    porId("texto-estado").textContent = texto;
    porId("panel-comparacion").setAttribute("aria-busy", String(estado === "cargando"));
}

function limpiarErrores() {
    for (const lado of ["a", "b"]) {
        porId(`mensaje-${lado}`).hidden = true;
        porId(`mensaje-${lado}`).textContent = "";
        entradas[lado].editor.limpiarDiagnostico();
    }
    porId("mensaje-comparador").hidden = true;
    porId("mensaje-comparador").textContent = "";
}

function mostrarError(texto, lado, ubicacion) {
    const id = lado === "a" || lado === "b" ? `mensaje-${lado}` : "mensaje-comparador";
    const mensaje = porId(id);
    mensaje.textContent = mensajeUbicado(texto, ubicacion);
    mensaje.hidden = false;
    if (entradas[lado]) entradas[lado].editor.mostrarDiagnostico(ubicacion, mensaje.textContent);
}

function mostrarVacio(titulo, texto) {
    resultadoActual = null;
    resultados.hidden = true;
    porId("comparacion-vacia").hidden = false;
    porId("titulo-vacio").textContent = titulo;
    porId("texto-vacio").textContent = texto;
    porId("filas-diferencias").replaceChildren();
    porId("cambios-estructura").replaceChildren();
}

function invalidarComparacion() {
    actualizarEstadisticas();
    limpiarErrores();
    cambiarEstado("pendiente", t("Pendiente"));
    mostrarVacio(t("Comparación pendiente"), t("Pulsa Comparar consultas para actualizar los resultados."));
}

function carga(activa) {
    for (const control of [botonComparar, botonIntercambiar, botonEjemplo, botonLimpiar, dialecto]) {
        control.disabled = activa;
    }
    for (const entrada of Object.values(entradas)) entrada.editor.establecerSoloLectura(activa);
    porId("texto-btn-comparar").textContent = activa ? t("Comparando…") : t("Comparar consultas");
}

function elemento(etiqueta, clase, texto) {
    const nodo = document.createElement(etiqueta);
    if (clase) nodo.className = clase;
    if (texto !== undefined) nodo.textContent = texto;
    return nodo;
}

function renderizarEstructura(estructura) {
    const contenedor = porId("cambios-estructura");
    contenedor.replaceChildren();
    const aviso = porId("aviso-estructura");
    aviso.hidden = !estructura.truncado && (estructura.mismo_ast || estructura.total_cambios > 0);
    aviso.textContent = estructura.truncado
        ? t("La vista estructural se ha limitado por tamaño. Hay diferencias que pueden no aparecer.")
        : t("El AST ha cambiado, pero no se ha localizado el cambio en las cláusulas mostradas. Revisa las diferencias de texto.");

    if (estructura.mismo_ast) {
        contenedor.append(elemento("p", "sin-diferencias", t("No se han detectado cambios en la estructura sintáctica.")));
        return;
    }
    const nombres = { agregada: t("Añadida"), eliminada: t("Eliminada"), modificada: t("Modificada") };
    for (const categoria of estructura.categorias) {
        const grupo = elemento("details", "grupo-cambios");
        grupo.open = true;
        const resumen = elemento("summary", "resumen-grupo");
        resumen.append(elemento("strong", "", categoria.nombre), elemento("span", "contador-cambios", String(categoria.cambios.length)));
        grupo.append(resumen);
        for (const cambio of categoria.cambios) {
            const fila = elemento("div", "cambio-clausula");
            const cabecera = elemento("div", "cabecera-cambio");
            cabecera.append(
                elemento("h4", "", t("{clausula} · Bloque {bloque}", {clausula: cambio.clausula, bloque: cambio.bloque})),
                elemento("span", `tipo-cambio tipo-${cambio.tipo}`, nombres[cambio.tipo])
            );
            const valores = elemento("div", "valores-cambio");
            for (const [clase, etiqueta, valor] of [["valor-a", t("A · Original"), cambio.antes], ["valor-b", t("B · Revisada"), cambio.despues]]) {
                const lado = elemento("div", `valor-cambio ${clase}`);
                lado.append(elemento("span", "", etiqueta), elemento("pre", "", valor || "—"));
                valores.append(lado);
            }
            fila.append(cabecera, valores);
            grupo.append(fila);
        }
        contenedor.append(grupo);
    }
}

function renderizarTexto() {
    if (!resultadoActual) return;
    const textual = resultadoActual.textual;
    const cuerpo = porId("filas-diferencias");
    const aviso = porId("aviso-texto");
    const contenedor = porId("contenedor-diferencias");
    cuerpo.replaceChildren();
    aviso.hidden = true;
    contenedor.hidden = !textual.disponible;
    soloCambios.disabled = !textual.disponible;
    if (!textual.disponible) {
        aviso.textContent = textual.motivo;
        aviso.hidden = false;
        return;
    }

    const filas = textual.filas.filter(fila => !soloCambios.checked || fila.tipo !== "igual");
    if (textual.truncado || !filas.length) {
        aviso.hidden = false;
        aviso.textContent = textual.truncado
            ? t("Vista limitada a 2.000 filas; los contadores corresponden a la comparación completa.")
            : t("No hay diferencias textuales. Desmarca Solo cambios para ver las líneas iguales.");
    }
    const fragmento = document.createDocumentFragment();
    const signos = { igual: "", agregada: "+", eliminada: "−", modificada: "~" };
    for (const fila of filas) {
        const tr = elemento("tr", `diff-${fila.tipo}`);
        tr.append(
            elemento("td", "numero-linea", fila.numero_a ?? ""),
            elemento("td", "texto-linea linea-a", fila.texto_a),
            elemento("td", "signo-diff", signos[fila.tipo]),
            elemento("td", "numero-linea", fila.numero_b ?? ""),
            elemento("td", "texto-linea linea-b", fila.texto_b)
        );
        fragmento.append(tr);
    }
    cuerpo.append(fragmento);
}

function mostrarResultado(datos) {
    resultadoActual = datos;
    const textos = {
        identicas: [t("Consultas idénticas"), t("El texto y la estructura sintáctica coinciden exactamente.")],
        mismo_ast: [t("Misma estructura sintáctica"), t("El texto difiere, pero el AST comparado coincide. Puede incluir diferencias de formato, comentarios o nombres normalizados.")],
        estructura_distinta: [t("Cambios en la estructura"), t("Se han detectado diferencias en el árbol sintáctico. Consulta las cláusulas afectadas.")]
    };
    porId("clasificacion").dataset.resultado = datos.clasificacion;
    porId("clasificacion-titulo").textContent = textos[datos.clasificacion][0];
    porId("clasificacion-detalle").textContent = textos[datos.clasificacion][1];
    const estructura = datos.estructura;
    porId("estadisticas-bloques").textContent = t("Bloques: {a} → {b}", {a: estructura.bloques_a, b: estructura.bloques_b});
    porId("total-cambios").textContent = `(${estructura.total_cambios}${estructura.truncado ? "+" : ""})`;
    porId("metricas-textuales").hidden = !datos.textual.disponible;
    for (const clave of ["agregadas", "eliminadas", "modificadas", "iguales"]) {
        porId(`lineas-${clave}`).textContent = datos.textual[clave] ?? "—";
    }
    renderizarEstructura(estructura);
    renderizarTexto();
    porId("comparacion-vacia").hidden = true;
    resultados.hidden = false;
    activarPestana(porId("tab-estructura"));
    cambiarEstado("correcto", t("Comparadas"));
}

async function compararConsultas() {
    if (botonComparar.disabled) return;
    limpiarErrores();
    for (const [lado, entrada] of Object.entries(entradas)) {
        if (!entrada.textarea.value.trim()) {
            mostrarVacio(t("Falta una consulta"), t("Introduce SQL en los dos editores."));
            cambiarEstado("error", t("Entrada incompleta"));
            mostrarError(t("Introduce una consulta SQL."), lado);
            entrada.editor.enfocar();
            return;
        }
    }

    carga(true);
    cambiarEstado("cargando", t("Comparando…"));
    mostrarVacio(t("Comparando consultas"), t("Analizando las diferencias textuales y sintácticas…"));
    try {
        const respuesta = await peticionSQL("/api/comparar", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                consulta_a: entradas.a.textarea.value,
                consulta_b: entradas.b.textarea.value,
                dialecto: dialecto.value
            })
        });
        if (!respuesta.headers.get("content-type")?.includes("application/json")) {
            throw new Error(errorHTTP(respuesta.status));
        }
        const datos = await respuesta.json();
        if (!respuesta.ok || !datos.correcto) {
            const error = new Error(datos.error || t("No se pudieron comparar las consultas."));
            error.consulta = datos.consulta;
            error.ubicacion = datos.ubicacion;
            throw error;
        }
        mostrarResultado(datos.resultado);
    } catch (error) {
        cambiarEstado("error", t("Error de comparación"));
        mostrarVacio(t("No se pudo comparar"), t("Revisa los mensajes de los editores."));
        mostrarError(error.message, error.consulta, error.ubicacion);
    } finally {
        carga(false);
    }
}

dialecto.addEventListener("change", () => {
    for (const entrada of Object.values(entradas)) entrada.editor.establecerDialecto(dialecto.value);
    invalidarComparacion();
});
botonComparar.addEventListener("click", compararConsultas);
botonIntercambiar.addEventListener("click", () => {
    const textoA = entradas.a.textarea.value;
    const textoB = entradas.b.textarea.value;
    entradas.a.editor.establecerTexto(textoB);
    entradas.b.editor.establecerTexto(textoA);
    invalidarComparacion();
});
botonEjemplo.addEventListener("click", () => {
    dialecto.value = "oracle";
    for (const entrada of Object.values(entradas)) {
        entrada.editor.establecerTexto(entrada.ejemplo);
        entrada.editor.establecerDialecto(dialecto.value);
    }
    invalidarComparacion();
});
botonLimpiar.addEventListener("click", () => {
    for (const entrada of Object.values(entradas)) entrada.editor.establecerTexto("");
    invalidarComparacion();
    entradas.a.editor.enfocar();
});
soloCambios.addEventListener("change", renderizarTexto);
actualizarEstadisticas();
