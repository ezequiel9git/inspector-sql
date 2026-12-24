"use strict";


function crearEtiquetaNodo(nodo) {

    const etiqueta = document.createElement("span");

    etiqueta.className = "etiqueta-nodo";

    const tipo = document.createElement("span");

    tipo.className = "tipo-nodo";
    tipo.textContent = nodo.tipo;

    etiqueta.appendChild(tipo);

    if (nodo.valor) {

        const valor = document.createElement("span");

        valor.className = "valor-nodo";
        valor.textContent = nodo.valor;

        etiqueta.appendChild(valor);
    }

    if (nodo.argumento) {

        const argumento = document.createElement("span");

        argumento.className = "argumento-nodo";
        argumento.textContent = nodo.argumento;

        etiqueta.appendChild(argumento);
    }

    return etiqueta;
}


function crearNodoAST(nodo, profundidad = 0) {

    const elemento = document.createElement("li");

    elemento.className = "nodo-ast";

    if (nodo.hijos.length === 0) {

        const hoja = document.createElement("div");

        hoja.className = "hoja-ast";

        hoja.appendChild(
            crearEtiquetaNodo(nodo)
        );

        elemento.appendChild(hoja);

        return elemento;
    }

    const detalles = document.createElement("details");

    detalles.open = profundidad < 2;

    const resumen = document.createElement("summary");

    resumen.appendChild(
        crearEtiquetaNodo(nodo)
    );

    detalles.appendChild(resumen);

    const listaHijos = document.createElement("ul");

    listaHijos.className = "ramas-ast";

    for (const hijo of nodo.hijos) {

        listaHijos.appendChild(
            crearNodoAST(
                hijo,
                profundidad + 1
            )
        );
    }

    detalles.appendChild(listaHijos);

    elemento.appendChild(detalles);

    return elemento;
}


function mostrarAST(ast) {

    const contenedor = document.getElementById(
        "contenedor-ast"
    );

    contenedor.replaceChildren();

    document.getElementById(
        "ast-total-nodos"
    ).textContent = ast.metricas.nodos;

    document.getElementById(
        "ast-profundidad"
    ).textContent = ast.metricas.profundidad;

    document.getElementById(
        "ast-aviso"
    ).hidden = !ast.truncado;

    const listaRaiz = document.createElement("ul");

    listaRaiz.className = "raiz-ast";

    listaRaiz.appendChild(
        crearNodoAST(ast.raiz)
    );

    contenedor.appendChild(listaRaiz);
}


function cambiarExpansionAST(expandir) {

    const nodos = document.querySelectorAll(
        "#contenedor-ast details"
    );

    for (const nodo of nodos) {

        nodo.open = expandir;
    }
}


document.getElementById(
    "btn-expandir-ast"
).addEventListener("click", () => {

    cambiarExpansionAST(true);
});


document.getElementById(
    "btn-contraer-ast"
).addEventListener("click", () => {

    cambiarExpansionAST(false);
});
