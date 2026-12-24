"use strict";

const consulta = document.getElementById("consulta");
const dialecto = document.getElementById("dialecto");

const botonAnalizar = document.getElementById("btn-analizar");
const botonEjemplo = document.getElementById("btn-ejemplo");
const botonLimpiar = document.getElementById("btn-limpiar");

const resultados = document.getElementById("resultados");
const mensaje = document.getElementById("mensaje");

const consultaEjemplo = `SELECT
    e.nombre,
    e.apellidos,
    d.denominacion
FROM empleados e
INNER JOIN departamentos d
    ON e.id_departamento = d.id_departamento
WHERE e.activo = 'S';`;


function mostrarMensaje(texto, esError = false) {

    mensaje.textContent = texto;

    mensaje.classList.toggle("error", esError);

    mensaje.hidden = false;
}


function ocultarMensaje() {

    mensaje.hidden = true;
    mensaje.textContent = "";
}


function actualizarMetricas(metricas) {

    document.getElementById("total-tablas").textContent =
        metricas.tablas;

    document.getElementById("total-columnas").textContent =
        metricas.columnas;

    document.getElementById("total-uniones").textContent =
        metricas.uniones;

    document.getElementById("total-subconsultas").textContent =
        metricas.subconsultas;
}


function rellenarTabla(identificador, registros, propiedades) {

    const cuerpoTabla = document.getElementById(identificador);

    cuerpoTabla.replaceChildren();

    if (registros.length === 0) {

        const fila = document.createElement("tr");
        const celda = document.createElement("td");

        celda.colSpan = propiedades.length;
        celda.textContent = "No se han identificado elementos.";

        fila.appendChild(celda);
        cuerpoTabla.appendChild(fila);

        return;
    }

    for (const registro of registros) {

        const fila = document.createElement("tr");

        for (const propiedad of propiedades) {

            const celda = document.createElement("td");

            celda.textContent = registro[propiedad] || "—";

            fila.appendChild(celda);
        }

        cuerpoTabla.appendChild(fila);
    }
}


function mostrarResultados(resultado) {

    actualizarMetricas(resultado.metricas);

    rellenarTabla(
        "lista-tablas",
        resultado.tablas,
        ["nombre", "esquema", "alias"]
    );

    rellenarTabla(
        "lista-columnas",
        resultado.columnas,
        ["expresion", "alias"]
    );

    document.getElementById(
        "consulta-formateada"
    ).textContent = resultado.consulta_formateada;

    mostrarDetalle(resultado);

    mostrarAST(resultado.ast);

    resultados.hidden = false;
}


function establecerEstadoCarga(cargando) {

    botonAnalizar.disabled = cargando;
    botonEjemplo.disabled = cargando;
    botonLimpiar.disabled = cargando;

    consulta.readOnly = cargando;
    dialecto.disabled = cargando;

    botonAnalizar.textContent = cargando
        ? "Analizando..."
        : "Analizar consulta";
}


async function analizarConsulta() {

    if (botonAnalizar.disabled) {
        return;
    }

    ocultarMensaje();

    resultados.hidden = true;

    const textoConsulta = consulta.value.trim();

    if (!textoConsulta) {

        mostrarMensaje(
            "Introduce una consulta SQL antes de analizar.",
            true
        );

        consulta.focus();

        return;
    }

    establecerEstadoCarga(true);

    try {

        const respuesta = await fetch("/api/analizar", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({

                consulta: textoConsulta,
                dialecto: dialecto.value

            })
        });

        if (!respuesta.headers.get("content-type")
            ?.includes("application/json")) {

            throw new Error(
                `El servidor devolvió un error HTTP ${respuesta.status}.`
            );
        }

        const datos = await respuesta.json();

        if (!respuesta.ok || !datos.correcto) {

            throw new Error(
                datos.error || "No se pudo analizar la consulta."
            );
        }

        mostrarResultados(datos.resultado);

        mostrarMensaje(
            "Consulta analizada correctamente."
        );

    } catch (error) {

        mostrarMensaje(error.message, true);

    } finally {

        establecerEstadoCarga(false);
    }
}


botonAnalizar.addEventListener(
    "click",
    analizarConsulta
);


botonEjemplo.addEventListener("click", () => {

    consulta.value = consultaEjemplo;

    resultados.hidden = true;

    ocultarMensaje();

    consulta.focus();
});


botonLimpiar.addEventListener("click", () => {

    consulta.value = "";

    resultados.hidden = true;

    ocultarMensaje();

    consulta.focus();
});


consulta.addEventListener("keydown", (evento) => {

    if (
        (evento.ctrlKey || evento.metaKey)
        && evento.key === "Enter"
    ) {

        evento.preventDefault();

        analizarConsulta();
    }
});
