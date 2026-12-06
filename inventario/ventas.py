import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from flask import Blueprint, abort, redirect, render_template, request, url_for

from .db import get_db


bp = Blueprint("ventas", __name__, url_prefix="/ventas")
MAX_MOTIVO = 300


@bp.app_template_filter("fecha_bogota")
def fecha_bogota(fecha):
    instante = datetime.fromisoformat(fecha).replace(tzinfo=timezone.utc)
    return instante.astimezone(ZoneInfo("America/Bogota")).strftime("%d/%m/%Y %H:%M:%S")


def mostrar_ventas(formulario, error=None, status=200):
    connection = get_db()
    productos = connection.execute("""
        SELECT id, codigo, nombre, unidades FROM stock_productos ORDER BY codigo
    """).fetchall()
    ventas = connection.execute("""
        SELECT v.id, p.codigo, p.nombre, v.cantidad, v.precio_unitario_centavos,
               v.eliminada_en, v.motivo_anulacion
        FROM ventas AS v JOIN productos AS p ON p.id = v.producto_id
        ORDER BY v.id DESC
    """).fetchall()
    return render_template(
        "ventas.html",
        productos=productos,
        ventas=ventas,
        formulario=formulario,
        error=error,
        registrada=status == 200 and request.args.get("registrada") == "1",
        anulada=status == 200 and request.args.get("anulada") == "1",
    ), status


@bp.route("/", methods=["GET", "POST"])
def listado():
    if request.method == "GET":
        return mostrar_ventas({})

    formulario = {
        campo: request.form.get(campo, "").strip()
        for campo in ("producto", "cantidad")
    }
    producto = formulario["producto"]
    cantidad = formulario["cantidad"]
    if not re.fullmatch(r"[1-9][0-9]{0,18}", producto) or int(producto) > 2**63 - 1:
        return mostrar_ventas(formulario, "Selecciona un producto válido.", 400)
    if not re.fullmatch(r"[0-9]{1,9}", cantidad) or int(cantidad) == 0:
        return mostrar_ventas(
            formulario, "Ingresa una cantidad entera entre 1 y 999 999 999.", 400
        )

    connection = get_db()
    # Una sola escritura condicional comprueba el stock y fija el precio vigente.
    with connection:
        result = connection.execute("""
            INSERT INTO ventas (producto_id, cantidad, precio_unitario_centavos)
            SELECT id, :cantidad, precio_centavos FROM stock_productos
            WHERE id = :producto AND unidades >= :cantidad
        """, {"cantidad": int(cantidad), "producto": int(producto)})
    if result.rowcount == 0:
        if connection.execute("SELECT 1 FROM productos WHERE id = ?", (int(producto),)).fetchone() is None:
            return mostrar_ventas(formulario, "Selecciona un producto válido.", 400)
        return mostrar_ventas(formulario, "No hay existencias suficientes para esta venta.", 409)
    return redirect(url_for("ventas.listado", registrada=1), code=303)


@bp.route("/<int(min=1,max=9223372036854775807):venta_id>/eliminar", methods=["GET", "POST"])
@bp.route("/<int(min=1,max=9223372036854775807):venta_id>/anular", methods=["GET", "POST"])
def anular(venta_id):
    connection = get_db()
    venta = connection.execute("""
        SELECT v.id, p.codigo, p.nombre, v.cantidad, v.eliminada_en
        FROM ventas AS v JOIN productos AS p ON p.id = v.producto_id
        WHERE v.id = ?
    """, (venta_id,)).fetchone()
    if venta is None:
        abort(404)
    if venta["eliminada_en"] is not None:
        abort(409, "La venta ya está anulada.")

    if request.method == "GET":
        return render_template("anular_venta.html", venta=venta, max_motivo=MAX_MOTIVO)

    motivo = request.form.get("motivo", "").strip()
    if not 1 <= len(motivo) <= MAX_MOTIVO:
        return render_template(
            "anular_venta.html", venta=venta, max_motivo=MAX_MOTIVO, motivo=motivo,
            error=f"Ingresa un motivo de entre 1 y {MAX_MOTIVO} caracteres.",
        ), 400

    with connection:
        result = connection.execute("""
            UPDATE ventas SET eliminada_en = CURRENT_TIMESTAMP, motivo_anulacion = ?
            WHERE id = ? AND eliminada_en IS NULL
        """, (motivo, venta_id))
    if result.rowcount == 0:
        abort(409, "La venta ya está anulada.")
    return redirect(url_for("ventas.listado", anulada=1, _anchor="historial"), code=303)
