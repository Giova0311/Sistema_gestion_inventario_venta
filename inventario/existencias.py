import re

from flask import Blueprint, redirect, render_template, request, url_for

from .db import get_db


bp = Blueprint("existencias", __name__, url_prefix="/inventario")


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
