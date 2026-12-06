import csv
import re
from datetime import date, datetime, time, timedelta, timezone
from io import StringIO
from pathlib import Path
from zoneinfo import ZoneInfo

from flask import Blueprint, Response, current_app, jsonify, render_template, request

from .db import get_db


bp = Blueprint("dashboard", __name__)
PERIODOS = {"hoy": 1, "7d": 7, "30d": 30}
ZONA_BOGOTA = "America/Bogota"


@bp.get("/dashboard/")
def pagina():
    compilado = (Path(current_app.static_folder) / "dashboard" / "app.js").is_file()
    mes_actual = datetime.now(ZoneInfo(ZONA_BOGOTA)).strftime("%Y-%m")
    return render_template("dashboard.html", compilado=compilado, mes_actual=mes_actual)


def ventas_activas(inicio=None, fin=None, zona=None, *, activas_al=None):
    consulta = """
        SELECT p.id AS producto_id, p.codigo, p.nombre, v.cantidad,
               v.precio_unitario_centavos, v.registrada_en
        FROM ventas AS v JOIN productos AS p ON p.id = v.producto_id
        WHERE (v.eliminada_en IS NULL
    """
    parametros = ()
    if activas_al is not None:
        consulta += " OR v.eliminada_en > ?"
        parametros = (medianoche_utc(activas_al, zona),)
    consulta += ")"
    if inicio is not None:
        consulta += " AND v.registrada_en >= ? AND v.registrada_en < ?"
        parametros += (medianoche_utc(inicio, zona), medianoche_utc(fin, zona))
    return get_db().execute(consulta + " ORDER BY v.registrada_en, v.id", parametros)


def resumir_ventas(inicio=None, fin=None, zona=None, *, activas_al=None):
    ingresos_diarios = {}
    if inicio is not None:
        ingresos_diarios = {
            inicio + timedelta(days=i): 0 for i in range((fin - inicio).days)
        }

    # Los enteros de Python conservan la exactitud incluso para totales grandes.
    total_centavos = 0
    cantidad_ventas = 0
    unidades = 0
    productos = {}
    ventas = ventas_activas(inicio, fin, zona, activas_al=activas_al)
    for producto_id, _, nombre, cantidad, precio, registrada in ventas:
        importe = cantidad * precio
        total_centavos += importe
        cantidad_ventas += 1
        unidades += cantidad
        producto = productos.setdefault(
            producto_id, {"id": producto_id, "nombre": nombre, "unidades": 0, "ingresos_centavos": 0}
        )
        producto["unidades"] += cantidad
        producto["ingresos_centavos"] += importe
        if ingresos_diarios:
            dia = datetime.fromisoformat(registrada).replace(tzinfo=timezone.utc).astimezone(zona).date()
            ingresos_diarios[dia] += importe
    return total_centavos, cantidad_ventas, unidades, productos.values(), ingresos_diarios


def serie_diaria(diarios):
    return [{"fecha": dia.isoformat(), "ingresos_centavos": str(importe)}
            for dia, importe in diarios.items()]


@bp.get("/api/dashboard/pronostico")
def pronostico():
    zona = ZoneInfo(ZONA_BOGOTA)
    hoy = datetime.now(zona).date()
    semana = timedelta(days=7)
    conexion = get_db()
    with conexion:
        conexion.execute("BEGIN")
        primera = conexion.execute("SELECT MIN(registrada_en) FROM ventas").fetchone()[0]
        semanas_completas = 0
        if primera:
            inicio = datetime.fromisoformat(primera).replace(tzinfo=timezone.utc).astimezone(zona).date()
            semanas_completas = (hoy - inicio).days // 7
        if semanas_completas < 3:
            return respuesta_indicadores(disponible=False, dias_minimos=21)

        semanas_evaluadas = min(semanas_completas - 1, 4)
        _, _, _, _, reales = resumir_ventas(hoy - semana * semanas_evaluadas, hoy, zona)
        error_total = 0
        for semanas_atras in range(semanas_evaluadas, 0, -1):
            corte = hoy - semana * semanas_atras
            total, _, _, _, _ = resumir_ventas(corte - semana, corte, zona, activas_al=corte)
            estimacion = (total + 3) // 7
            error_total += sum(
                abs(reales[corte + timedelta(days=i)] - estimacion) for i in range(7)
            )

    dias_evaluados = semanas_evaluadas * 7
    ultima_semana = {dia: valor for dia, valor in reales.items() if dia >= hoy - semana}
    estimacion = (sum(ultima_semana.values()) + 3) // 7
    estimados = {hoy + timedelta(days=i): estimacion for i in range(7)}
    return respuesta_indicadores(
        disponible=True,
        reales=serie_diaria(ultima_semana),
        estimados=serie_diaria(estimados),
        error_promedio_centavos=str((error_total + dias_evaluados // 2) // dias_evaluados),
        dias_evaluados=dias_evaluados,
    )


def respuesta_indicadores(**datos):
    respuesta = jsonify(moneda="COP", **datos)
    respuesta.cache_control.no_store = True
    return respuesta


@bp.get("/api/dashboard/total")
def total():
    total_centavos, cantidad_ventas, _, _, _ = resumir_ventas()
    return respuesta_indicadores(
        total_centavos=str(total_centavos), hay_ventas=cantidad_ventas > 0
    )


def medianoche_utc(dia: date, zona: ZoneInfo):
    medianoche = datetime.combine(dia, time.min, tzinfo=zona)
    return medianoche.astimezone(timezone.utc).isoformat(" ", timespec="seconds").removesuffix("+00:00")


def periodo_seleccionado():
    periodo = request.args.get("periodo", "hoy")
    if periodo not in PERIODOS and periodo != "mes":
        raise ValueError("El período debe ser hoy, 7d, 30d o mes.")

    zona = ZoneInfo(ZONA_BOGOTA)
    hoy = datetime.now(zona).date()
    if periodo == "mes":
        mes = request.args.get("mes", hoy.strftime("%Y-%m"))
        try:
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}", mes):
                raise ValueError
            inicio = date.fromisoformat(f"{mes}-01")
            fin = date(inicio.year + (inicio.month == 12), inicio.month % 12 + 1, 1)
        except ValueError as error:
            raise ValueError("Selecciona un mes válido en formato AAAA-MM.") from error
    else:
        inicio = hoy - timedelta(days=PERIODOS[periodo] - 1)
        fin = hoy + timedelta(days=1)
    return periodo, inicio, fin, zona


@bp.get("/api/dashboard/indicadores")
def indicadores():
    try:
        periodo, inicio, fin, zona = periodo_seleccionado()
    except ValueError as error:
        return jsonify(error=str(error)), 400
    total_centavos, cantidad_ventas, unidades, productos, diarios = resumir_ventas(inicio, fin, zona)
    # Redondeo al centavo más cercano, con las mitades hacia arriba.
    ticket = (total_centavos + cantidad_ventas // 2) // cantidad_ventas if cantidad_ventas else 0
    return respuesta_indicadores(
        periodo=periodo,
        total_centavos=str(total_centavos),
        cantidad_ventas=str(cantidad_ventas),
        unidades_vendidas=str(unidades),
        unidades_por_producto=[
            {
                "id": str(producto["id"]),
                "nombre": producto["nombre"],
                "unidades": str(producto["unidades"]),
                "ingresos_centavos": str(producto["ingresos_centavos"]),
            }
            for producto in sorted(
                productos, key=lambda p: (-p["unidades"], p["nombre"].casefold(), p["id"])
            )
        ],
        ingresos_diarios=serie_diaria(diarios),
        ticket_promedio_centavos=str(ticket),
        hay_ventas=cantidad_ventas > 0,
    )


def importe_csv(centavos):
    pesos, fraccion = divmod(centavos, 100)
    return f"{pesos},{fraccion:02d}"


def texto_csv(valor):
    # Evita que una hoja de cálculo interprete campos de texto como fórmulas.
    if valor.startswith(("\t", "\r", "\n")) or valor.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + valor
    return valor


@bp.get("/api/dashboard/ventas.csv")
def exportar_ventas():
    try:
        _, inicio, fin, zona = periodo_seleccionado()
    except ValueError as error:
        return jsonify(error=str(error)), 400

    contenido = StringIO(newline="")
    escritor = csv.writer(contenido, delimiter=";")
    escritor.writerow((
        "Fecha y hora (Bogotá)", "Código", "Producto", "Cantidad", "Precio unitario (COP)", "Importe (COP)"
    ))
    for _, codigo, nombre, cantidad, precio, registrada in ventas_activas(inicio, fin, zona):
        fecha = datetime.fromisoformat(registrada).replace(tzinfo=timezone.utc).astimezone(zona)
        escritor.writerow((
            fecha.isoformat(" ", timespec="seconds"), texto_csv(codigo), texto_csv(nombre),
            cantidad, importe_csv(precio), importe_csv(cantidad * precio),
        ))

    nombre = f"ventas-{inicio.isoformat()}-a-{(fin - timedelta(days=1)).isoformat()}.csv"
    respuesta = Response(contenido.getvalue().encode("utf-8-sig"), content_type="text/csv; charset=utf-8")
    respuesta.headers.set("Content-Disposition", "attachment", filename=nombre)
    respuesta.cache_control.no_store = True
    return respuesta


@bp.get("/api/dashboard/reposicion")
def reposicion():
    filas = get_db().execute("""
        SELECT s.codigo, s.nombre, s.unidades, p.umbral_stock,
            CASE WHEN s.unidades <= 0 THEN 'agotado' ELSE 'bajo' END AS estado
        FROM stock_productos AS s
        JOIN productos AS p ON p.id = s.id
        WHERE s.unidades <= p.umbral_stock
        ORDER BY s.unidades, p.umbral_stock DESC, s.codigo
    """)
    respuesta = jsonify(productos=[
        {**dict(fila), "unidades": str(fila["unidades"])} for fila in filas
    ])
    respuesta.cache_control.no_store = True
    return respuesta
