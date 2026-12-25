"use strict";

function mostrarDetalle(resultado) {

    const resumen = document.getElementById("detalle-metricas");

    const contenedor = document.getElementById("detalle-tablas");

    const fuentes = document.getElementById("detalle-fuentes");

    resumen.replaceChildren();
    contenedor.replaceChildren();
    fuentes.replaceChildren();

    const indicadores = [
        [t("Fuentes externas únicas"), "tablas_unicas"],
        [t("Bloques SELECT"), "bloques_select"],
        ["CTE", "ctes"],
        [t("Referencias a columnas"), "referencias_columnas"],
        [t("Agregaciones (apariciones)"), "funciones_agregacion"],
        [t("Parámetros (apariciones)"), "parametros"],
        [t("Operaciones de conjunto"), "operaciones_conjunto"]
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

        [t("Fuentes por ámbito"), "fuentes", {
            ambito: t("Ámbito"),
            tipo: t("Tipo"),
            nombre: t("Fuente"),
            alias: t("Alias / nombre")
        }],

        [t("Uniones"), "uniones", {
            ambito: t("Ámbito"),
            tipo: t("Tipo"),
            destino: t("Destino"),
            condicion: t("Condición")
        }],

        [t("Referencias a columnas"), "columnas", {
            ambito: t("Ámbito"),
            clausula: t("Cláusula"),
            expresion: t("Expresión"),
            calificador: t("Calificador"),
            ambito_origen: t("Ámbito del calificador"),
            referencia_exterior: t("Referencia exterior")
        }],

        [t("Funciones y expresiones"), "funciones", {
            ambito: t("Ámbito"),
            clausula: t("Cláusula"),
            nombre: t("Nombre AST"),
            tipo: t("Tipo"),
            expresion: "SQL"
        }],

        [t("Parámetros"), "parametros", {
            ambito: t("Ámbito"),
            clausula: t("Cláusula"),
            expresion: t("Expresión"),
            tipo: t("Tipo")
        }],

        [t("Cláusulas"), "clausulas", {
            ambito: t("Ámbito"),
            clausula: t("Cláusula"),
            sql: "SQL"
        }],

        ["CTE", "ctes", {
            nombre: t("Nombre"),
            sql: t("Consulta")
        }],

        [t("Ámbitos"), "ambitos", {
            ambito: t("Ámbito"),
            tipo: t("Tipo AST")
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
                t("No se han identificado elementos.");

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
