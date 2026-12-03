document.querySelectorAll("[data-precio-cop]").forEach((campo) => {
    campo.addEventListener("input", (evento) => {
        if (evento.isComposing) return;

        const valor = campo.value;
        // Deja que Flask valide pegados ambiguos, sin cambiar su importe.
        if (evento.inputType === "insertFromPaste" && valor.includes(".")) return;

        const limpio = valor.replaceAll(".", "");
        if (!/^\d+(?:,\d*)?$/.test(limpio)) return;

        const [entero, decimales] = limpio.split(",");
        const pesos = entero.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
        const formateado = decimales === undefined ? pesos : `${pesos},${decimales}`;
        if (formateado === valor) return;

        let caracteres = valor.slice(0, campo.selectionStart).replaceAll(".", "").length;
        let cursor = 0;
        while (caracteres > 0 && cursor < formateado.length) {
            if (formateado[cursor] !== ".") caracteres--;
            cursor++;
        }
        campo.value = formateado;
        campo.setSelectionRange(cursor, cursor);
    });
});
