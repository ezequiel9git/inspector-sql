"use strict";

function mostrarDetalle(resultado) {

    const resumen = document.getElementById("detalle-metricas");

    const contenedor = document.getElementById("detalle-tablas");

    const fuentes = document.getElementById("detalle-fuentes");

    resumen.replaceChildren();
    contenedor.replaceChildren();
    fuentes.replaceChildren();

    const indicadores = [
        ["Fuentes externas únicas", "tablas_unicas"],
        ["Bloques SELECT", "bloques_select"],
        ["CTE", "ctes"],
        ["Referencias a columnas", "referencias_columnas"],
        ["Agregaciones (apariciones)", "funciones_agregacion"],
        ["Parámetros (apariciones)", "parametros"],
        ["Operaciones de conjunto", "operaciones_conjunto"]
    ];

    for (const [titulo, clave] of indicadores) {

        const tarjeta = document.createElement("article");

        tarjeta.className = "dato-ast";

        const etiqueta = document.createElement("span");

        etiqueta.textContent = titulo;

        const valor = document.createElement("strong");

        valor.textContent = resultado.metricas[clave];

        tarjeta.append(etiqueta, valor);

        resumen.append(tarjeta);
    }

    const grupos = [

        ["Fuentes por ámbito", "fuentes", {
            ambito: "Ámbito",
            tipo: "Tipo",
            nombre: "Fuente",
            alias: "Alias / nombre"
        }],

        ["Uniones", "uniones", {
            ambito: "Ámbito",
            tipo: "Tipo",
            destino: "Destino",
            condicion: "Condición"
        }],

        ["Referencias a columnas", "columnas", {
            ambito: "Ámbito",
            clausula: "Cláusula",
            expresion: "Expresión",
            calificador: "Calificador",
            ambito_origen: "Ámbito del calificador",
            referencia_exterior: "Referencia exterior"
        }],

        ["Funciones y expresiones", "funciones", {
            ambito: "Ámbito",
            clausula: "Cláusula",
            nombre: "Nombre AST",
            tipo: "Tipo",
            expresion: "SQL"
        }],

        ["Parámetros", "parametros", {
            ambito: "Ámbito",
            clausula: "Cláusula",
            expresion: "Expresión",
            tipo: "Tipo"
        }],

        ["Cláusulas", "clausulas", {
            ambito: "Ámbito",
            clausula: "Cláusula",
            sql: "SQL"
        }],

        ["CTE", "ctes", {
            nombre: "Nombre",
            sql: "Consulta"
        }],

        ["Ámbitos", "ambitos", {
            ambito: "Ámbito",
            tipo: "Tipo AST"
        }]
    ];

    for (const [titulo, clave, cabeceras] of grupos) {

        const registros = resultado.detalle[clave];

        const panel = document.createElement("details");

        panel.className = "grupo-detalle";

        panel.open = clave === "fuentes";

        const summary = document.createElement("summary");

        summary.textContent = `${titulo} (${registros.length})`;

        panel.append(summary);

        if (!registros.length) {

            const vacio = document.createElement("p");

            vacio.textContent =
                "No se han identificado elementos.";

            panel.append(vacio);

        } else {

            const scroll = document.createElement("div");

            scroll.className = "contenedor-tabla";

            const tabla = document.createElement("table");

            tabla.setAttribute("aria-label", titulo);

            const filaCabecera = tabla
                .createTHead()
                .insertRow();

            for (const texto of Object.values(cabeceras)) {

                const th = document.createElement("th");

                th.scope = "col";

                th.textContent = texto;

                filaCabecera.append(th);
            }

            const cuerpo = tabla.createTBody();

            for (const registro of registros) {

                const fila = cuerpo.insertRow();

                for (const propiedad of Object.keys(cabeceras)) {

                    const valor = registro[propiedad];

                    fila.insertCell().textContent =
                        valor === "" || valor == null
                            ? "—"
                            : valor;
                }
            }

            scroll.append(tabla);

            panel.append(scroll);
        }

        const destino = clave === "fuentes" ? fuentes : contenedor;
        destino.append(panel);
    }
}
