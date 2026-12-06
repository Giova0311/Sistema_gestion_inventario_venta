import re

from flask import Blueprint, abort, redirect, render_template, request, url_for

from .db import get_db


bp = Blueprint("existencias", __name__, url_prefix="/inventario")
MAX_UNIDADES = 999_999_999


def mostrar_inventario(formulario, error=None, status=200):
    productos = get_db().execute("""
        SELECT id, codigo, nombre, unidades FROM stock_productos ORDER BY codigo
    """).fetchall()
    return render_template(
        "existencias.html",
        productos=productos,
        formulario=formulario,
        error=error,
        registrada=status == 200 and request.args.get("registrada") == "1",
        ajustada=status == 200 and request.args.get("ajustada") == "1",
    ), status


@bp.route("/", methods=["GET", "POST"])
def listado():
    if request.method == "GET":
        return mostrar_inventario({})

    formulario = {
        campo: request.form.get(campo, "").strip()
        for campo in ("producto", "cantidad")
    }
    producto = formulario["producto"]
    cantidad = formulario["cantidad"]
    if not re.fullmatch(r"[1-9][0-9]{0,18}", producto) or int(producto) > 2**63 - 1:
        return mostrar_inventario(formulario, "Selecciona un producto válido.", 400)
    if not re.fullmatch(r"[0-9]{1,9}", cantidad) or int(cantidad) == 0:
        return mostrar_inventario(
            formulario, "Ingresa una cantidad entera entre 1 y 999 999 999.", 400
        )

    connection = get_db()
    with connection:
        result = connection.execute("""
            INSERT INTO entradas_inventario (producto_id, cantidad)
            SELECT id, ? FROM productos WHERE id = ?
        """, (int(cantidad), int(producto)))
    if result.rowcount == 0:
        return mostrar_inventario(formulario, "Selecciona un producto válido.", 400)
    return redirect(url_for("existencias.listado", registrada=1), code=303)


@bp.route("/<int(min=1,max=9223372036854775807):producto_id>/unidades", methods=["GET", "POST"])
def editar_unidades(producto_id):
    connection = get_db()
    with connection:
        if request.method == "POST":
            connection.execute("BEGIN IMMEDIATE")
        producto = connection.execute("""
            SELECT id, codigo, nombre, unidades FROM stock_productos WHERE id = ?
        """, (producto_id,)).fetchone()
        if producto is None:
            abort(404)
        actuales = producto["unidades"]
        if request.method == "GET":
            return render_template(
                "editar_unidades.html", producto=producto, cantidad=actuales, max_unidades=MAX_UNIDADES
            )

        cantidad = request.form.get("cantidad", "").strip()
        anteriores = request.form.get("unidades_anteriores", "")
        if not re.fullmatch(r"[0-9]{1,9}", cantidad):
            error = "Ingresa una cantidad entera entre 0 y 999 999 999."
            status = 400
        elif int(cantidad) != actuales and anteriores != str(actuales):
            error = "Las existencias cambiaron. Revisa el saldo actual antes de confirmar el ajuste."
            status = 409
        else:
            diferencia = int(cantidad) - actuales
            if diferencia:
                connection.execute("""
                    INSERT INTO ajustes_inventario (producto_id, diferencia) VALUES (?, ?)
                """, (producto_id, diferencia))
            return redirect(url_for("existencias.listado", ajustada=1, _anchor="existencias"), code=303)

        return render_template(
            "editar_unidades.html", producto=producto, cantidad=cantidad,
            max_unidades=MAX_UNIDADES, error=error,
        ), status
