import re
from decimal import Decimal

from flask import Blueprint, abort, redirect, render_template, request, url_for

from .db import UMBRAL_STOCK_PREDETERMINADO, get_db


bp = Blueprint("productos", __name__, url_prefix="/productos")
ERROR_PRECIO = "Ingresa un precio válido en pesos, por ejemplo 1.000 o 1.000,50."
ERROR_UMBRAL = "Ingresa un umbral entero entre 0 y 999 999 999."


def convertir_umbral(valor):
    if re.fullmatch(r"[0-9]{1,9}", valor):
        return int(valor)
    return None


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


def validar_producto(formulario):
    codigo = formulario["codigo"].upper()
    nombre = formulario["nombre"]
    if not codigo or len(codigo) > 40:
        raise ValueError("Ingresa un código de hasta 40 caracteres.")
    if not nombre or len(nombre) > 120:
        raise ValueError("Ingresa un nombre de hasta 120 caracteres.")
    precio_centavos = convertir_precio(formulario["precio"])
    if precio_centavos is None:
        raise ValueError(ERROR_PRECIO)
    return codigo, nombre, precio_centavos


def render_listado(formulario, error=None, status=200):
    busqueda = request.args.get("q", request.args.get("nombre", "")).strip()
    productos = get_db().execute("""
        SELECT id, codigo, nombre, precio_centavos, umbral_stock FROM productos ORDER BY id DESC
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
        producto_actualizado=request.args.get("producto_actualizado") == "1" and status == 200,
        umbral_actualizado=request.args.get("umbral_actualizado") == "1" and status == 200,
        umbral_predeterminado=UMBRAL_STOCK_PREDETERMINADO,
    ), status


@bp.route("/", methods=["GET", "POST"])
def listado():
    if request.method == "GET":
        return render_listado({})

    formulario = {
        campo: request.form.get(campo, "").strip()
        for campo in ("codigo", "nombre", "precio")
    }
    formulario["umbral_stock"] = request.form.get(
        "umbral_stock", str(UMBRAL_STOCK_PREDETERMINADO)
    ).strip()
    try:
        codigo, nombre, precio_centavos = validar_producto(formulario)
    except ValueError as error:
        return render_listado(formulario, str(error), 400)
    umbral_stock = convertir_umbral(formulario["umbral_stock"])
    if umbral_stock is None:
        return render_listado(formulario, ERROR_UMBRAL, 400)

    connection = get_db()
    with connection:
        result = connection.execute("""
            INSERT INTO productos (codigo, nombre, precio_centavos, umbral_stock) VALUES (?, ?, ?, ?)
            ON CONFLICT (codigo) DO NOTHING
        """, (codigo, nombre, precio_centavos, umbral_stock))
    if result.rowcount == 0:
        return render_listado(formulario, "Ya existe un producto con ese código.", 409)
    return redirect(url_for("productos.listado", creado=1), code=303)


@bp.route("/<int(min=1,max=9223372036854775807):producto_id>/precio", methods=["GET", "POST"],
          endpoint="editar_precio", defaults={"solo_precio": True})
@bp.route("/<int(min=1,max=9223372036854775807):producto_id>/editar", methods=["GET", "POST"])
def editar(producto_id, solo_precio=False):
    connection = get_db()
    producto = connection.execute("""
        SELECT id, codigo, nombre, precio_centavos FROM productos WHERE id = ?
    """, (producto_id,)).fetchone()
    if producto is None:
        abort(404)

    busqueda = request.args.get("q", "").strip() or None
    formulario = {
        "codigo": producto["codigo"],
        "nombre": producto["nombre"],
        "precio": formatear_precio(producto["precio_centavos"]),
    }

    def mostrar(error=None, status=200):
        return render_template(
            "editar_producto.html", producto=producto, formulario=formulario, busqueda=busqueda, error=error
        ), status

    if request.method == "GET":
        return mostrar()

    campos = ("precio",) if solo_precio else ("codigo", "nombre", "precio")
    formulario.update({campo: request.form.get(campo, "").strip() for campo in campos})
    try:
        codigo, nombre, precio_centavos = validar_producto(formulario)
    except ValueError as error:
        return mostrar(str(error), 400)

    with connection:
        if solo_precio:
            result = connection.execute(
                "UPDATE productos SET precio_centavos = ? WHERE id = ?", (precio_centavos, producto_id)
            )
        else:
            result = connection.execute("""
                UPDATE productos SET codigo = :codigo, nombre = :nombre, precio_centavos = :precio
                WHERE id = :id AND NOT EXISTS (
                    SELECT 1 FROM productos WHERE codigo = :codigo AND id != :id
                )
            """, {"codigo": codigo, "nombre": nombre, "precio": precio_centavos, "id": producto_id})
    if result.rowcount == 0:
        return mostrar("Ya existe un producto con ese código.", 409)
    return redirect(url_for("productos.listado", producto_actualizado=1, q=busqueda, _anchor="listado"), code=303)


@bp.route("/<int(min=1,max=9223372036854775807):producto_id>/umbral", methods=["GET", "POST"])
def editar_umbral(producto_id):
    connection = get_db()
    producto = connection.execute("""
        SELECT id, codigo, nombre, umbral_stock FROM productos WHERE id = ?
    """, (producto_id,)).fetchone()
    if producto is None:
        abort(404)

    if request.method == "GET":
        return render_template("editar_umbral.html", producto=producto, umbral=producto["umbral_stock"])

    umbral = request.form.get("umbral_stock", "").strip()
    umbral_stock = convertir_umbral(umbral)
    if umbral_stock is None:
        return render_template(
            "editar_umbral.html", producto=producto, umbral=umbral, error=ERROR_UMBRAL
        ), 400

    with connection:
        result = connection.execute(
            "UPDATE productos SET umbral_stock = ? WHERE id = ?", (umbral_stock, producto_id)
        )
    if result.rowcount == 0:
        abort(404)
    return redirect(url_for("productos.listado", umbral_actualizado=1, _anchor="listado"), code=303)
