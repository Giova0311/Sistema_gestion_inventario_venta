import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const raiz = fileURLToPath(new URL("../../", import.meta.url));

test("registrar y anular una venta actualiza ingresos, ranking y stock", { timeout: 90000 }, async (t) => {
    const carpeta = await mkdtemp(join(tmpdir(), "inventario-e2e-"));
    t.after(() => rm(carpeta, { recursive: true, force: true }));
    const servidor = spawn(process.env.INVENTARIO_PYTHON || "python", [
        "-u", "tests/servidor_e2e.py", join(carpeta, "ventas.sqlite3"),
    ], {
        cwd: raiz,
        env: { ...process.env, PYTHONPATH: raiz },
        stdio: ["ignore", "pipe", "inherit"],
    });
    const terminado = once(servidor, "exit");
    const salida = createInterface({ input: servidor.stdout });
    let navegador;
    try {
        const puerto = await Promise.race([
            once(salida, "line", { signal: t.signal }).then(([linea]) => Number(linea)),
            terminado.then(([codigo]) => { throw new Error(`Flask terminó con código ${codigo}`); }),
        ]);
        assert.ok(Number.isInteger(puerto) && puerto > 0, "Flask debe anunciar su puerto");
        navegador = await chromium.launch({ channel: process.env.INVENTARIO_NAVEGADOR || undefined });
        const pagina = await navegador.newPage({ baseURL: `http://127.0.0.1:${puerto}` });
        await pagina.route("https://cdn.jsdelivr.net/**", (ruta) => ruta.abort());

        async function preparar(ruta, form) {
            const respuesta = await pagina.request.post(ruta, { form, maxRedirects: 0 });
            assert.equal(respuesta.status(), 303, ruta);
        }

        await preparar("/productos/", { codigo: "A", nombre: "Cuaderno", precio: "1250" });
        await preparar("/productos/", { codigo: "B", nombre: "Marcador", precio: "1000" });
        await preparar("/inventario/", { producto: 1, cantidad: 4 });
        await preparar("/inventario/", { producto: 2, cantidad: 10 });
        await preparar("/ventas/", { producto: 2, cantidad: 1 });

        const menu = pagina.getByRole("navigation", { name: "Navegación principal" });
        const ingresos = pagina.getByRole("region", { name: "Totales del período" }).locator("dd").first();
        const ranking = pagina.getByRole("region", { name: "Gráfica de productos más vendidos" });
        const reposicion = pagina.getByRole("region", { name: "Reposición de inventario" });
        const cuaderno = reposicion.getByRole("row", { name: /Cuaderno/ });

        async function comprobarDashboard(importe, productos, stock) {
            await menu.getByRole("link", { name: "Dashboard" }).click();
            await pagina.getByLabel("Período", { exact: true }).selectOption("7d");
            await ingresos.filter({ hasText: importe }).waitFor();
            await ranking.locator("li").last().waitFor();
            assert.deepEqual(await ranking.locator(".barra-etiqueta span:first-child").allTextContents(), productos);
            await cuaderno.getByRole("cell", { name: String(stock), exact: true }).waitFor();
        }

        await pagina.goto("/ventas/");
        await comprobarDashboard("1.000,00", ["Marcador"], 4);

        await menu.getByRole("link", { name: "Ventas", exact: true }).click();
        await pagina.getByLabel("Producto", { exact: true }).selectOption("1");
        await pagina.getByLabel("Cantidad", { exact: true }).fill("3");
        await pagina.getByRole("button", { name: "Registrar venta" }).click();
        await pagina.getByText("Venta registrada.", { exact: true }).waitFor();
        await comprobarDashboard("4.750,00", ["Cuaderno", "Marcador"], 1);

        await menu.getByRole("link", { name: "Ventas", exact: true }).click();
        const fila = pagina.getByRole("row", { name: /Cuaderno/ });
        await fila.getByRole("link", { name: /Anular/ }).click();
        await pagina.getByLabel("Motivo de anulación").fill("Pedido duplicado");
        await pagina.getByRole("button", { name: "Anular venta" }).click();
        await fila.getByText("Anulada", { exact: true }).waitFor();
        await fila.getByText("Motivo: Pedido duplicado", { exact: true }).waitFor();
        await comprobarDashboard("1.000,00", ["Marcador"], 4);
    } finally {
        salida.close();
        try {
            if (navegador) await navegador.close();
        } finally {
            if (servidor.exitCode === null) servidor.kill();
            await terminado.catch(() => {});
        }
    }
});
