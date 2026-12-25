"use strict";

// Navegación lateral.
const estructura = document.getElementById("estructura");
const botonMenu = document.getElementById("btn-menu");

botonMenu.addEventListener("click", () => {
    const contraida = estructura.classList.toggle("menu-contraido");
    const etiqueta = contraida ? t("Expandir navegación") : t("Contraer navegación");
    botonMenu.setAttribute("aria-expanded", String(!contraida));
    botonMenu.setAttribute("aria-label", etiqueta);
    botonMenu.title = etiqueta;
});

// Patrón accesible de pestañas: solo la activa participa en la tabulación.
const pestanas = Array.from(document.querySelectorAll('[role="tab"]'));

function activarPestana(pestana, enfocar = false) {
    for (const elemento of pestanas) {
        const activa = elemento === pestana;
        elemento.setAttribute("aria-selected", String(activa));
        elemento.tabIndex = activa ? 0 : -1;
        document.getElementById(elemento.getAttribute("aria-controls")).hidden = !activa;
    }
    if (enfocar) pestana.focus();
}

for (const pestana of pestanas) {
    pestana.addEventListener("click", () => activarPestana(pestana));
    pestana.addEventListener("keydown", (evento) => {
        let indice = pestanas.indexOf(pestana);

        switch (evento.key) {
            case "ArrowRight":
                indice = (indice + 1) % pestanas.length;
                break;
            case "ArrowLeft":
                indice = (indice - 1 + pestanas.length) % pestanas.length;
                break;
            case "Home":
                indice = 0;
                break;
            case "End":
                indice = pestanas.length - 1;
                break;
            default:
                return;
        }

        evento.preventDefault();
        activarPestana(pestanas[indice], true);
    });
}
