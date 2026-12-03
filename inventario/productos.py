import re
from decimal import Decimal

from flask import Blueprint, abort, redirect, render_template, request, url_for

from .db import get_db


bp = Blueprint("productos", __name__, url_prefix="/productos")
ERROR_PRECIO = "Ingresa un precio válido en pesos, por ejemplo 1.000 o 1.000,50."


def convertir_precio(precio):
    if re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{3}){1,3}(?:,[0-9]{1,2})?", precio):
        precio = precio.replace(".", "")
    if not re.fullmatch(r"[0-9]{1,12}(?:[.,][0-9]{1,2})?", precio):
        return None
    return int(Decimal(precio.replace(",", ".")) * 100)


def formatear_precio(precio_centavos):
    entero, centavos = divmod(precio_centavos, 100)
    pesos = f"{entero:,}".replace(",", ".")
    return f"{pesos},{centavos:02d}" if centavos else pesos


def render_listado(formulario, error=None, status=200):
    busqueda = request.args.get("q", request.args.get("nombre", "")).strip()
    productos = get_db().execute("""
        SELECT id, codigo, nombre, precio_centavos FROM productos ORDER BY id DESC
    """).fetchall()
    if busqueda:
        termino = busqueda.casefold()
        productos = [
            producto for producto in productos
            if termino in producto["nombre"].casefold() or termino in producto["codigo"].casefold()
        ]
    return render_template(
        "productos.html",
        productos=productos,
        busqueda=busqueda,
        formulario=formulario,
        error=error,
        creado=request.args.get("creado") == "1" and status == 200,
        precio_actualizado=request.args.get("precio_actualizado") == "1" and status == 200,
    ), status


@bp.route("/", methods=["GET", "POST"])
def listado():
    if request.method == "GET":
        return render_listado({})

    formulario = {
        campo: request.form.get(campo, "").strip()
        for campo in ("codigo", "nombre", "precio")
    }
    codigo = formulario["codigo"].upper()
    nombre = formulario["nombre"]
    precio = formulario["precio"]
    if not codigo or len(codigo) > 40:
        return render_listado(formulario, "Ingresa un código de hasta 40 caracteres.", 400)
    if not nombre or len(nombre) > 120:
        return render_listado(formulario, "Ingresa un nombre de hasta 120 caracteres.", 400)
    precio_centavos = convertir_precio(precio)
    if precio_centavos is None:
        return render_listado(formulario, ERROR_PRECIO, 400)

    connection = get_db()
    with connection:
        result = connection.execute("""
            INSERT INTO productos (codigo, nombre, precio_centavos) VALUES (?, ?, ?)
            ON CONFLICT (codigo) DO NOTHING
        """, (codigo, nombre, precio_centavos))
    if result.rowcount == 0:
        return render_listado(formulario, "Ya existe un producto con ese código.", 409)
    return redirect(url_for("productos.listado", creado=1), code=303)


@bp.route("/<int(min=1,max=9223372036854775807):producto_id>/precio", methods=["GET", "POST"])
def editar_precio(producto_id):
    connection = get_db()
    producto = connection.execute("""
        SELECT id, codigo, nombre, precio_centavos FROM productos WHERE id = ?
    """, (producto_id,)).fetchone()
    if producto is None:
        abort(404)

    if request.method == "GET":
        return render_template(
            "editar_precio.html", producto=producto, precio=formatear_precio(producto["precio_centavos"])
        )

    precio = request.form.get("precio", "").strip()
    precio_centavos = convertir_precio(precio)
    if precio_centavos is None:
        return render_template(
            "editar_precio.html", producto=producto, precio=precio, error=ERROR_PRECIO
        ), 400

    with connection:
        result = connection.execute(
            "UPDATE productos SET precio_centavos = ? WHERE id = ?",
            (precio_centavos, producto_id),
        )
    if result.rowcount == 0:
        abort(404)
    return redirect(url_for("productos.listado", precio_actualizado=1), code=303)
