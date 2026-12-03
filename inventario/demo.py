import click
from flask.cli import with_appcontext

from .db import get_db


# Código, nombre, precio en centavos, unidades de entrada y unidades vendidas.
PRODUCTOS_DEMO = (
    ("DEMO-001", "Cuaderno cuadriculado", 1250, 10, 3),
    ("DEMO-002", "Marcador azul", 450, 20, 5),
    ("DEMO-003", "Carpeta de archivo", 850, 8, 0),
)


@click.command("cargar-demo")
@with_appcontext
def cargar_demo():
    """Carga productos, entradas y ventas de ejemplo en una base demo vacía."""
    connection = get_db()
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        if connection.execute("SELECT 1 FROM productos LIMIT 1").fetchone():
            click.echo("La base de demostración ya contiene productos. Se conservaron sus datos.")
            return

        for codigo, nombre, precio, entrada, vendidos in PRODUCTOS_DEMO:
            producto_id = connection.execute("""
                INSERT INTO productos (codigo, nombre, precio_centavos) VALUES (?, ?, ?)
            """, (codigo, nombre, precio)).lastrowid
            connection.execute("""
                INSERT INTO entradas_inventario (producto_id, cantidad) VALUES (?, ?)
            """, (producto_id, entrada))
            if vendidos:
                connection.execute("""
                    INSERT INTO ventas (producto_id, cantidad, precio_unitario_centavos)
                    VALUES (?, ?, ?)
                """, (producto_id, vendidos, precio))

    click.echo("Datos de demostración cargados.")
