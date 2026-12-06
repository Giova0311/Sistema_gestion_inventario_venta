import React, { useEffect, useId, useRef, useState } from "react";
import { createRoot } from "react-dom/client";

const pesos = new Intl.NumberFormat("es-CO", {
    style: "currency",
    currency: "COP",
    currencyDisplay: "code",
    minimumFractionDigits: 2,
});
const enteros = new Intl.NumberFormat("es-CO");
const fechaCorta = new Intl.DateTimeFormat("es-CO", {
    day: "numeric", month: "short", timeZone: "UTC",
});
const nombreMes = new Intl.DateTimeFormat("es-CO", { month: "long", timeZone: "UTC" });
const fechaMes = new Intl.DateTimeFormat("es-CO", { month: "long", year: "numeric", timeZone: "UTC" });
const meses = Array.from({ length: 12 }, (_, indice) => nombreMes.format(new Date(Date.UTC(2000, indice))));

function formatearCentavos(valor) {
    const centavos = BigInt(valor);
    const fraccion = (centavos % 100n).toString().padStart(2, "0");
    return pesos.formatToParts(centavos / 100n)
        .map(({ type, value }) => type === "fraction" ? fraccion : value)
        .join("");
}

function formatearFecha(fecha) {
    return fechaCorta.format(new Date(fecha));
}

function Barras({ filas, nombre, formato }) {
    const maximo = filas.reduce((mayor, fila) => fila.valor > mayor ? fila.valor : mayor, 0n);
    return (
        <div className="grafica" role="region" aria-label={nombre} tabIndex={0}>
            <ul className="barras">
                {filas.map(({ id, etiqueta, valor, estimado }) => (
                    <li key={id} className={estimado ? "barra-estimada" : undefined}>
                        <div className="barra-etiqueta"><span>{etiqueta}</span><span>{formato(valor)}</span></div>
                        <div className="barra-fondo" aria-hidden="true">
                            <span style={{ width: maximo ? Number(valor * 10000n / maximo) / 100 + "%" : "0%" }} />
                        </div>
                    </li>
                ))}
            </ul>
        </div>
    );
}

function VentasDiarias({ dias }) {
    const filas = dias.map(({ fecha, ingresos_centavos }) => ({
        id: fecha, etiqueta: formatearFecha(fecha), valor: BigInt(ingresos_centavos),
    }));
    return (
        <section className="panel">
            <h2>Ingresos diarios en COP</h2>
            <Barras filas={filas} nombre="Gráfica de ingresos diarios" formato={formatearCentavos} />
            <details className="valores-grafica">
                <summary className="btn-accion btn-secundario">Ver valores diarios</summary>
                <table className="table">
                    <thead><tr><th scope="col">Fecha</th><th scope="col">Ingresos en COP</th></tr></thead>
                    <tbody>
                        {filas.map(({ id, etiqueta, valor }) => (
                            <tr key={id}><th scope="row">{etiqueta}</th><td>{formatearCentavos(valor)}</td></tr>
                        ))}
                    </tbody>
                </table>
            </details>
        </section>
    );
}

function RankingProductos({ productos, orden, cambiarOrden }) {
    const porIngresos = orden === "ingresos_centavos";
    const filas = productos.map((producto) => ({
        ...producto, etiqueta: producto.nombre, valor: BigInt(producto[orden]),
    })).sort((a, b) => {
        if (a.valor === b.valor) return 0;
        return a.valor > b.valor ? -1 : 1;
    }).slice(0, 5);
    return (
        <section className="panel">
            <h2>Top 5 de productos</h2>
            <div className="filtro-periodo">
                <label className="form-label" htmlFor="orden-ranking">Ordenar por</label>
                <select className="form-select" id="orden-ranking" value={orden}
                    onChange={(evento) => cambiarOrden(evento.target.value)}>
                    <option value="unidades">Unidades vendidas</option>
                    <option value="ingresos_centavos">Ingresos en COP</option>
                </select>
            </div>
            {filas.length ? (
                <>
                    <Barras filas={filas} nombre="Gráfica de productos más vendidos"
                        formato={porIngresos ? formatearCentavos : (valor) => enteros.format(valor)} />
                    <details className="valores-grafica">
                        <summary className="btn-accion btn-secundario">Ver valores del top 5</summary>
                        <table className="table">
                            <thead><tr><th scope="col">Producto</th><th scope="col">Unidades</th><th scope="col">Ingresos en COP</th></tr></thead>
                            <tbody>
                                {filas.map(({ id, nombre, unidades, ingresos_centavos }) => (
                                    <tr key={id}>
                                        <th scope="row">{nombre}</th>
                                        <td>{enteros.format(BigInt(unidades))}</td>
                                        <td>{formatearCentavos(ingresos_centavos)}</td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </details>
                </>
            ) : <p>Aún no hay productos vendidos en este período.</p>}
        </section>
    );
}

function UnidadesVendidas({ total, productos }) {
    const [cursor, setCursor] = useState(false);
    const [fijado, setFijado] = useState(false);
    const abierto = cursor || fijado;
    const id = useId();

    useEffect(() => {
        if (!abierto) return;
        function cerrar(evento) {
            if (evento.key === "Escape") {
                setCursor(false);
                setFijado(false);
            }
        }
        document.addEventListener("keydown", cerrar);
        return () => document.removeEventListener("keydown", cerrar);
    }, [abierto]);

    return (
        <div className="unidades-vendidas"
            onPointerEnter={(evento) => {
                if (evento.pointerType === "mouse") setCursor(true);
            }}
            onPointerLeave={() => setCursor(false)}>
            <dt>Unidades vendidas</dt>
            <dd>
                <span>{enteros.format(BigInt(total))}</span>
                {productos.length > 0 && (
                    <>
                        <button type="button" className="btn-accion btn-secundario boton-desglose"
                            aria-controls={id} aria-expanded={abierto}
                            onClick={() => {
                                setFijado(!fijado);
                                if (fijado) setCursor(false);
                            }}>
                            {fijado ? "Ocultar desglose" : "Ver desglose"}
                        </button>
                        <ul className="desglose-unidades" id={id} hidden={!abierto}>
                            {productos.map(({ id, nombre, unidades }) => (
                                <li key={id}><span>{nombre}</span> <strong>{enteros.format(BigInt(unidades))}</strong></li>
                            ))}
                        </ul>
                    </>
                )}
            </dd>
        </div>
    );
}

function useConsulta(url) {
    const [datos, setDatos] = useState(null);
    const [error, setError] = useState(false);

    useEffect(() => {
        const solicitud = new AbortController();
        fetch(url, { signal: solicitud.signal })
            .then((respuesta) => {
                if (!respuesta.ok) throw new Error("No se pudieron consultar los datos");
                return respuesta.json();
            })
            .then((resultado) => {
                if (!solicitud.signal.aborted) setDatos(resultado);
            })
            .catch(() => {
                if (!solicitud.signal.aborted) setError(true);
            });
        return () => solicitud.abort();
    }, [url]);

    return { datos, error };
}

function urlDelPeriodo(api, periodo, mes) {
    const url = new URL(api, document.baseURI);
    url.searchParams.set("periodo", periodo);
    if (periodo === "mes") url.searchParams.set("mes", mes);
    return url.href;
}

function Indicadores({ api, periodo, mes, orden, cambiarOrden }) {
    const { datos, error } = useConsulta(urlDelPeriodo(api, periodo, mes));

    if (error) {
        return <p role="alert">No se pudieron consultar los indicadores. Recarga la página para reintentar.</p>;
    }
    if (!datos) return <p role="status">Consultando las ventas…</p>;

    return (
        <>
            <section className="panel" aria-label="Totales del período">
                <dl className="indicadores">
                    <div><dt>Ingresos</dt><dd>{formatearCentavos(datos.total_centavos)}</dd></div>
                    <div><dt>Ventas</dt><dd>{enteros.format(BigInt(datos.cantidad_ventas))}</dd></div>
                    <UnidadesVendidas total={datos.unidades_vendidas} productos={datos.unidades_por_producto} />
                    <div><dt>Ticket promedio</dt><dd>{formatearCentavos(datos.ticket_promedio_centavos)}</dd></div>
                </dl>
                {!datos.hay_ventas && <p>Aún no hay ventas activas en este período.</p>}
            </section>
            <div className="graficas-dashboard">
                <VentasDiarias dias={datos.ingresos_diarios} />
                <RankingProductos productos={datos.unidades_por_producto} orden={orden} cambiarOrden={cambiarOrden} />
            </div>
        </>
    );
}

function Pronostico({ api }) {
    const { datos, error } = useConsulta(api);
    return (
        <section className="panel" aria-labelledby="titulo-pronostico">
            <h2 id="titulo-pronostico">Pronóstico de ventas a 7 días</h2>
            {error && <p role="alert">No se pudo consultar el pronóstico.</p>}
            {!datos && !error && <p role="status">Calculando el pronóstico…</p>}
            {datos?.disponible === false && (
                <p>Aún no hay historial suficiente. Se necesitan al menos {datos.dias_minimos} días de historial cerrado.</p>
            )}
            {datos?.disponible && (
                <>
                    <p>Estimación desde hoy, basada en el promedio de los últimos 7 días cerrados.</p>
                    <p>Error absoluto promedio: <strong>{formatearCentavos(datos.error_promedio_centavos)}</strong> por día,
                        en {datos.dias_evaluados} días evaluados.</p>
                    <Barras nombre="Ingresos reales y estimados" formato={formatearCentavos} filas={[
                        ...datos.reales.map(({ fecha, ingresos_centavos }) => ({
                            id: fecha, etiqueta: `${formatearFecha(fecha)} · Real`, valor: BigInt(ingresos_centavos),
                        })),
                        ...datos.estimados.map(({ fecha, ingresos_centavos }) => ({
                            id: fecha, etiqueta: `${formatearFecha(fecha)} · Estimado`,
                            valor: BigInt(ingresos_centavos), estimado: true,
                        })),
                    ]} />
                </>
            )}
        </section>
    );
}

function Reposicion({ api }) {
    const { datos, error } = useConsulta(api);
    return (
        <section className="panel panel-reposicion" aria-labelledby="titulo-reposicion">
            <h2 id="titulo-reposicion">Reposición de inventario</h2>
            <p>Existencias actuales</p>
            {error && <p role="alert">No se pudo consultar el inventario. Recarga la página para reintentar.</p>}
            {!datos && !error && <p role="status">Consultando las existencias…</p>}
            {datos?.productos.length === 0 && <p>No hay productos agotados ni con stock bajo.</p>}
            {datos?.productos.length > 0 && (
                <div className="tabla">
                    <table className="table">
                        <thead>
                            <tr>
                                <th scope="col">Producto</th>
                                <th scope="col" className="numero">Disponible</th>
                                <th scope="col" className="numero">Umbral</th>
                                <th scope="col">Estado</th>
                            </tr>
                        </thead>
                        <tbody>
                            {datos.productos.map(({ codigo, nombre, unidades, umbral_stock, estado }) => (
                                <tr key={codigo}>
                                    <th scope="row">{nombre}<small>{codigo}</small></th>
                                    <td className="numero">{enteros.format(BigInt(unidades))}</td>
                                    <td className="numero">{enteros.format(umbral_stock)}</td>
                                    <td><span className={`estado-stock estado-stock-${estado}`}>
                                        {estado === "agotado" ? "Agotado" : "Stock bajo"}
                                    </span></td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}
        </section>
    );
}

function SelectorMes({ mes, mesActual, setMes }) {
    const detalle = useRef(null);
    const resumen = useRef(null);
    const formulario = useRef(null);
    const [ano, numeroMes] = mes.split("-");

    useEffect(() => {
        function cerrarFuera(evento) {
            const selector = detalle.current;
            if (selector.open && !selector.contains(evento.target)) selector.open = false;
        }
        document.addEventListener("pointerdown", cerrarFuera);
        return () => document.removeEventListener("pointerdown", cerrarFuera);
    }, []);

    function cerrar() {
        detalle.current.open = false;
        resumen.current.focus();
    }

    function elegir(valor) {
        setMes(valor);
        cerrar();
    }

    return (
        <div className="filtro-periodo filtro-mes">
            <span className="form-label" id="etiqueta-mes">Mes</span>
            <details className="selector-mes" ref={detalle}
                onToggle={(evento) => {
                    if (!evento.currentTarget.open) return;
                    const menu = formulario.current;
                    menu.reset();
                    menu.scrollTop = 0;
                    if (window.matchMedia("(max-width: 575px)").matches) {
                        menu.scrollIntoView({ block: "nearest", inline: "nearest" });
                    }
                }}
                onBlur={(evento) => {
                    if (evento.relatedTarget && !evento.currentTarget.contains(evento.relatedTarget)) {
                        evento.currentTarget.open = false;
                    }
                }}
                onKeyDown={(evento) => {
                    if (evento.key === "Escape" && detalle.current.open) {
                        evento.preventDefault();
                        cerrar();
                    }
                }}>
                <summary className="form-select" ref={resumen} aria-labelledby="etiqueta-mes mes-seleccionado">
                    <span id="mes-seleccionado">{fechaMes.format(new Date(`${mes}-01`))}</span>
                </summary>
                <form className="panel opciones-mes" ref={formulario} onSubmit={(evento) => {
                    evento.preventDefault();
                    const datos = new FormData(evento.currentTarget);
                    const anoElegido = String(Number(datos.get("ano"))).padStart(4, "0");
                    elegir(`${anoElegido}-${datos.get("mes")}`);
                }}>
                    <label>
                        <span className="form-label">Mes del año</span>
                        <select className="form-select" name="mes" defaultValue={numeroMes}>
                            {meses.map((nombre, indice) => (
                                <option key={nombre} value={String(indice + 1).padStart(2, "0")}>{nombre}</option>
                            ))}
                        </select>
                    </label>
                    <label>
                        <span className="form-label">Año</span>
                        <input className="form-control" type="number" name="ano" min="1" max="9999"
                            step="1" defaultValue={Number(ano)} required />
                    </label>
                    <div className="acciones-formulario acciones-mes">
                        <button className="btn-accion btn-secundario" type="button" onClick={() => elegir(mesActual)}>
                            Este mes
                        </button>
                        <button type="submit" className="btn-accion">Aplicar</button>
                    </div>
                </form>
            </details>
        </div>
    );
}

function Dashboard({ api, exportacion, pronostico, reposicion, mesActual }) {
    const [periodo, setPeriodo] = useState("hoy");
    const [mes, setMes] = useState(mesActual);
    const [orden, cambiarOrden] = useState("unidades");
    const porMes = periodo === "mes";
    const mesValido = /^\d{4}-(0[1-9]|1[0-2])$/.test(mes) && mes >= "0001-01" && mes < "9999-12";
    return (
        <section aria-labelledby="titulo-indicadores">
            <div className="panel">
                <h2 id="titulo-indicadores">Indicadores de ventas</h2>
                <div className="filtros-indicadores">
                    <div className="filtro-periodo">
                        <label className="form-label" htmlFor="periodo">Período</label>
                        <select className="form-select" id="periodo" value={periodo}
                            onChange={(evento) => setPeriodo(evento.target.value)}>
                            <option value="hoy">Hoy</option>
                            <option value="7d">Últimos 7 días</option>
                            <option value="30d">Últimos 30 días</option>
                            <option value="mes">Por mes</option>
                        </select>
                    </div>
                    {porMes && (
                        <SelectorMes mes={mes} mesActual={mesActual} setMes={setMes} />
                    )}
                    {(!porMes || mesValido) && (
                        <a className="btn-accion" href={urlDelPeriodo(exportacion, periodo, mes)}>
                            Descargar CSV
                        </a>
                    )}
                </div>
            </div>
            {porMes && !mesValido ? (
                <p role="status">Elige un mes válido para consultar las ventas.</p>
            ) : (
                <Indicadores key={porMes ? mes : periodo} api={api} periodo={periodo} mes={mes}
                    orden={orden} cambiarOrden={cambiarOrden} />
            )}
            <Pronostico api={pronostico} />
            <Reposicion api={reposicion} />
        </section>
    );
}

const contenedor = document.getElementById("dashboard");
createRoot(contenedor).render(
    <Dashboard api={contenedor.dataset.api} exportacion={contenedor.dataset.exportacion}
        pronostico={contenedor.dataset.pronostico}
        reposicion={contenedor.dataset.reposicion}
        mesActual={contenedor.dataset.mesActual} />
);
