const conmutador = document.querySelector(".conmutador-menu");
const cabecera = conmutador.closest(".cabecera");
const pantallaCompacta = matchMedia("(max-width: 418px)");

function abrirMenu(abierto) {
  conmutador.setAttribute("aria-expanded", String(abierto));
  conmutador.setAttribute("aria-label", abierto ? "Cerrar menú" : "Abrir menú");
}

conmutador.addEventListener("click", () => {
  abrirMenu(conmutador.getAttribute("aria-expanded") === "false");
});
cabecera.addEventListener("keydown", (evento) => {
  if (
    evento.key === "Escape" &&
    conmutador.getAttribute("aria-expanded") === "true"
  ) {
    abrirMenu(false);
    conmutador.focus();
  }
});
pantallaCompacta.addEventListener("change", (evento) => {
  if (!evento.matches) abrirMenu(false);
});
conmutador.hidden = false;
