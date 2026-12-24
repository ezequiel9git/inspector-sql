import { basicSetup, EditorView } from "codemirror";
import { sql, PLSQL, PostgreSQL, MySQL, MSSQL, SQLite, StandardSQL } from "@codemirror/lang-sql";
import { Compartment, EditorState, Prec, Transaction } from "@codemirror/state";
import { keymap, placeholder } from "@codemirror/view";
import { indentWithTab } from "@codemirror/commands";
import { HighlightStyle, indentUnit, syntaxHighlighting } from "@codemirror/language";
import { tags } from "@lezer/highlight";
import { lintGutter, setDiagnostics } from "@codemirror/lint";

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

const tema = EditorView.theme({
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
    ".cm-activeLine": { backgroundColor: "#25304880" },
    ".cm-activeLineGutter": { backgroundColor: "#253048", color: "var(--primario)" },
    ".cm-selectionBackground, &.cm-focused .cm-selectionBackground": {
        backgroundColor: "#57539c77"
    },
    ".cm-cursor, .cm-dropCursor": { borderLeftColor: "var(--primario)" },
    ".cm-matchingBracket": { backgroundColor: "#365f59", color: "#b5fbe3" },
    ".cm-nonmatchingBracket": { backgroundColor: "#794252", color: "#ffafb5" },
    ".cm-tooltip": {
        color: "var(--texto)",
        backgroundColor: "var(--superficie-secundaria)",
        border: "1px solid var(--borde)",
        borderRadius: "6px",
        boxShadow: "0 4px 20px #00000055"
    },
    ".cm-tooltip-autocomplete > ul > li[aria-selected]": {
        color: "var(--texto)",
        backgroundColor: "#383265"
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
    ".cm-diagnostic": { fontFamily: "var(--fuente)", fontSize: "12px" },
    "@media (max-width: 560px)": {
        ".cm-scroller": { fontSize: "12px" }
    }
}, { dark: true });

const colores = HighlightStyle.define([
    { tag: [tags.keyword, tags.definitionKeyword, tags.controlKeyword], color: "#b5a7ff", fontWeight: "600" },
    { tag: [tags.name, tags.variableName, tags.propertyName], color: "#d1dcef" },
    { tag: [tags.string, tags.special(tags.string)], color: "#b3e39d" },
    { tag: [tags.number, tags.bool, tags.null], color: "#ffc28a" },
    { tag: [tags.function(tags.variableName), tags.standard(tags.name)], color: "#87c9ff" },
    { tag: [tags.comment, tags.lineComment, tags.blockComment], color: "#8998af", fontStyle: "italic" },
    { tag: [tags.operator, tags.punctuation, tags.separator], color: "#9bb6d5" },
    { tag: tags.typeName, color: "#63dbb6" }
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
                placeholder("Escribe o pega una consulta SELECT…"),
                compartimentoLenguaje.of(lenguaje(dialecto)),
                compartimentoLectura.of(opcionesLectura(false)),
                tema,
                syntaxHighlighting(colores),
                lintGutter(),
                filtroLongitud,
                EditorView.contentAttributes.of({
                    "aria-label": "Consulta SQL",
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
