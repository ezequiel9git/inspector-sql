import { basicSetup, EditorView } from "codemirror";
import { sql, PLSQL, PostgreSQL, MySQL, MSSQL, SQLite, StandardSQL } from "@codemirror/lang-sql";
import { Compartment, EditorState, Prec, Transaction } from "@codemirror/state";
import { keymap, placeholder } from "@codemirror/view";
import { indentWithTab } from "@codemirror/commands";
import { HighlightStyle, indentUnit, syntaxHighlighting } from "@codemirror/language";
import { tags } from "@lezer/highlight";
import { lintGutter, setDiagnostics } from "@codemirror/lint";

// Frases oficiales de CodeMirror: inglés nativo, español cuando procede.
const frasesEspanol = {
    "Find": "Buscar",
    "Replace": "Reemplazar",
    "next": "siguiente",
    "previous": "anterior",
    "all": "todos",
    "match case": "mayús./minús.",
    "regexp": "exp. regular",
    "by word": "palabra completa",
    "replace": "reemplazar",
    "replace all": "reemplazar todo",
    "close": "cerrar",
    "Go to line": "Ir a línea",
    "go": "ir",
    "replaced match on line $": "coincidencia reemplazada en línea $",
    "replaced $ matches": "$ coincidencias reemplazadas",
    "current match": "coincidencia actual",
    "on line": "en línea",
    "Completions": "Sugerencias",
    "Control character": "Carácter de control",
    "Diagnostics": "Diagnósticos",
    "No diagnostics": "Sin diagnósticos",
    "Folded lines": "Líneas plegadas",
    "Unfolded lines": "Líneas desplegadas",
    "to": "a",
    "folded code": "código plegado",
    "unfold": "desplegar",
    "Fold line": "Plegar línea",
    "Unfold line": "Desplegar línea",
    "Selection deleted": "Selección eliminada"
};

const dialectos = {
    oracle: PLSQL,
    postgres: PostgreSQL,
    mysql: MySQL,
    tsql: MSSQL,
    sqlite: SQLite
};

function lenguaje(dialecto) {
    return sql({ dialect: dialectos[dialecto] || StandardSQL, upperCaseKeywords: true });
}

const reglasTema = {
    "&": {
        height: "100%",
        color: "var(--texto)",
        backgroundColor: "var(--editor)"
    },
    "&.cm-focused": {
        outline: "none",
        boxShadow: "inset 0 0 0 1px var(--primario)"
    },
    ".cm-scroller": {
        fontFamily: "var(--mono)",
        fontSize: "13px",
        lineHeight: "1.82",
        overflow: "auto"
    },
    ".cm-content": { padding: "16px 0", caretColor: "var(--primario)" },
    ".cm-line": { padding: "0 12px" },
    ".cm-gutters": {
        backgroundColor: "var(--editor)",
        color: "var(--texto-secundario)",
        borderRight: "1px solid var(--borde)",
        fontSize: "11px"
    },
    ".cm-lineNumbers .cm-gutterElement": { padding: "0 10px 0 8px" },
    ".cm-activeLine": { backgroundColor: "var(--cm-linea-activa)" },
    ".cm-activeLineGutter": { backgroundColor: "var(--cm-margen-activo)", color: "var(--primario)" },
    ".cm-selectionBackground, &.cm-focused .cm-selectionBackground": {
        backgroundColor: "var(--cm-seleccion)"
    },
    ".cm-cursor, .cm-dropCursor": { borderLeftColor: "var(--primario)" },
    ".cm-matchingBracket": { backgroundColor: "var(--cm-corchete-fondo)", color: "var(--cm-corchete-texto)" },
    ".cm-nonmatchingBracket": { backgroundColor: "var(--error-borde)", color: "var(--error)" },
    ".cm-tooltip": {
        color: "var(--texto)",
        backgroundColor: "var(--superficie-secundaria)",
        border: "1px solid var(--borde)",
        borderRadius: "6px",
        boxShadow: "0 4px 20px var(--sombra-emergente)"
    },
    ".cm-tooltip-autocomplete > ul > li[aria-selected]": {
        color: "var(--texto)",
        backgroundColor: "var(--seleccion-fondo)"
    },
    ".cm-panels": {
        color: "var(--texto)",
        backgroundColor: "var(--superficie-secundaria)",
        borderColor: "var(--borde)"
    },
    ".cm-textfield, .cm-button": {
        color: "var(--texto)",
        background: "var(--editor)",
        borderColor: "var(--borde)"
    },
    ".cm-placeholder": { color: "var(--texto-secundario)" },
    ".cm-searchMatch": { backgroundColor: "var(--cm-busqueda-fondo)", color: "var(--texto)" },
    ".cm-searchMatch.cm-searchMatch-selected": { backgroundColor: "var(--cm-busqueda-activa)", color: "var(--texto)" },
    ".cm-selectionMatch": { backgroundColor: "var(--cm-seleccion)" },
    ".cm-content ::selection": { backgroundColor: "var(--cm-seleccion)" },
    ".cm-foldPlaceholder": {
        color: "var(--texto-secundario)",
        backgroundColor: "var(--superficie-secundaria)",
        borderColor: "var(--borde)"
    },
    ".cm-diagnostic-error": { borderLeftColor: "var(--error)" },
    ".cm-panel.cm-search label": { color: "var(--texto)" },
    ".cm-panel.cm-search button[name=close]": { color: "var(--texto)" },
    ".cm-diagnostic": { fontFamily: "var(--fuente)", fontSize: "12px" },
    "@media (max-width: 560px)": {
        ".cm-scroller": { fontSize: "12px" }
    }
};
const temas = {
    claro: EditorView.theme(reglasTema, { dark: false }),
    oscuro: EditorView.theme(reglasTema, { dark: true })
};

function temaActual() {
    return document.documentElement.dataset.tema === "claro" ? "claro" : "oscuro";
}

const colores = HighlightStyle.define([
    { tag: [tags.keyword, tags.definitionKeyword, tags.controlKeyword], color: "var(--cm-palabra)", fontWeight: "600" },
    { tag: [tags.name, tags.variableName, tags.propertyName], color: "var(--cm-identificador)" },
    { tag: [tags.string, tags.special(tags.string)], color: "var(--cm-cadena)" },
    { tag: [tags.number, tags.bool, tags.null], color: "var(--cm-numero)" },
    { tag: [tags.function(tags.variableName), tags.standard(tags.name)], color: "var(--cm-funcion)" },
    { tag: [tags.comment, tags.lineComment, tags.blockComment], color: "var(--cm-comentario)", fontStyle: "italic" },
    { tag: [tags.operator, tags.punctuation, tags.separator], color: "var(--cm-operador)" },
    { tag: tags.typeName, color: "var(--cm-tipo)" }
]);

// CodeMirror usa posiciones UTF-16. SQLGlot informa columnas en caracteres Unicode.
function posicionError(doc, ubicacion) {
    if (!ubicacion || !Number.isInteger(ubicacion.linea)
        || !Number.isInteger(ubicacion.columna) || ubicacion.linea < 1
        || ubicacion.linea > doc.lines || ubicacion.columna < 1) return null;

    const linea = doc.line(ubicacion.linea);
    const caracteres = Array.from(linea.text);
    const finCaracter = Math.min(ubicacion.columna, caracteres.length);
    const longitud = Math.max(1, ubicacion.longitud || 1);
    const comienzoCaracter = Math.max(0, finCaracter - longitud);
    const comienzo = linea.from + caracteres.slice(0, comienzoCaracter).join("").length;
    const fin = linea.from + caracteres.slice(0, finCaracter).join("").length;

    return { from: comienzo, to: Math.max(comienzo, fin) };
}

function crear(textarea, montaje, dialecto, analizar) {
    const compartimentoLenguaje = new Compartment();
    const compartimentoLectura = new Compartment();
    const compartimentoTema = new Compartment();
    let apariencia = temaActual();

    // La edición nunca supera el límite que el textarea ya aplicaba.
    const limite = textarea.maxLength;
    const filtroLongitud = EditorState.transactionFilter.of(transaccion => {
        if (limite < 0 || !transaccion.docChanged || transaccion.newDoc.length <= limite) {
            return transaccion;
        }

        // Las notificaciones se emiten fuera de la actualización de CodeMirror.
        queueMicrotask(() => textarea.dispatchEvent(new Event("editor-limite")));
        return [];
    });

    const opcionesLectura = soloLectura => [
        EditorState.readOnly.of(soloLectura),
        EditorView.editable.of(!soloLectura)
    ];

    montaje.hidden = false;
    let vista;
    try {
        vista = new EditorView({
            parent: montaje,
            doc: textarea.value,
            extensions: [
                basicSetup,
                Prec.high(keymap.of([
                    { key: "Mod-Enter", run: () => { analizar(); return true; } },
                    indentWithTab
                ])),
                indentUnit.of("    "),
                EditorState.tabSize.of(4),
                EditorState.phrases.of(document.documentElement.lang === "es" ? frasesEspanol : {}),
                placeholder(textarea.placeholder || (document.documentElement.lang === "en"
                    ? "Type or paste a SELECT query…" : "Escribe o pega una consulta SELECT…")),
                compartimentoLenguaje.of(lenguaje(dialecto)),
                compartimentoLectura.of(opcionesLectura(false)),
                compartimentoTema.of(temas[apariencia]),
                syntaxHighlighting(colores),
                lintGutter(),
                filtroLongitud,
                EditorView.contentAttributes.of({
                    "aria-label": textarea.getAttribute("aria-label") || (document.documentElement.lang === "en" ? "SQL query" : "Consulta SQL"),
                    "aria-describedby": "ayuda-editor",
                    spellcheck: "false",
                    autocapitalize: "off",
                    autocorrect: "off"
                }),
                EditorView.updateListener.of(actualizacion => {
                    if (actualizacion.docChanged) {
                        textarea.value = actualizacion.state.doc.toString();
                        queueMicrotask(() => textarea.dispatchEvent(new Event("input", { bubbles: true })));
                    }
                })
            ]
        });
    } catch (error) {
        montaje.replaceChildren();
        montaje.hidden = true;
        throw error;
    }

    // Cambia solo las extensiones visuales: no recrea la vista, el documento ni el historial.
    document.addEventListener("inspector:tema", () => {
        const nuevo = temaActual();
        if (nuevo === apariencia) return;
        apariencia = nuevo;
        vista.dispatch({ effects: compartimentoTema.reconfigure(temas[apariencia]) });
    });

    textarea.hidden = true;
    document.getElementById("ayuda-editor").hidden = false;

    return {
        establecerTexto(texto) {
            if (texto === vista.state.doc.toString()) return;
            vista.dispatch({
                changes: { from: 0, to: vista.state.doc.length, insert: texto },
                annotations: Transaction.userEvent.of("input")
            });
        },

        establecerDialecto(valor) {
            vista.dispatch({ effects: compartimentoLenguaje.reconfigure(lenguaje(valor)) });
        },

        establecerSoloLectura(valor) {
            textarea.readOnly = valor;
            vista.dispatch({ effects: compartimentoLectura.reconfigure(opcionesLectura(valor)) });
        },

        enfocar() { vista.focus(); },

        limpiarDiagnostico() {
            vista.dispatch(setDiagnostics(vista.state, []));
        },

        mostrarDiagnostico(ubicacion, mensaje) {
            const rango = posicionError(vista.state.doc, ubicacion);
            if (!rango) return;
            vista.dispatch(setDiagnostics(vista.state, [
                { ...rango, severity: "error", message: mensaje }
            ]));
            vista.dispatch({ effects: EditorView.scrollIntoView(rango.from, { y: "center" }) });
        }
    };
}

window.InspectorEditor = { crear };
