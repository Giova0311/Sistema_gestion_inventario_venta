from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import click
from flask.cli import with_appcontext

from .dashboard import ZONA_BOGOTA
from .db import get_db

# Código, nombre, precio en centavos, umbral y existencias al terminar la carga.
PRODUCTOS_DEMO = (
    ("DEMO-H01", "Cuaderno cuadriculado", 650000, 10, 32),
    ("DEMO-H02", "Marcador azul", 280000, 8, 4),
    ("DEMO-H03", "Carpeta de archivo", 420000, 5, 0),
    ("DEMO-H04", "Resma de papel carta", 1950000, 5, 5),
    ("DEMO-H05", "Notas adhesivas", 390000, 6, 18),
)
DIAS_HISTORIAL = 42
CARGA_HISTORIAL = "ventas-seis-semanas"


@click.command("cargar-demo")
@with_appcontext
def cargar_demo():
    """Agrega seis semanas de ventas ficticias a la base de demostración."""
    if cargar_datos_demo():
        click.echo("Historial ficticio cargado en la base de demostración.")
    else:
        click.echo("El historial ficticio ya fue cargado. Se conservaron sus datos.")


def cargar_datos_demo():
    zona = ZoneInfo(ZONA_BOGOTA)
    ahora = datetime.now(zona)
    hoy = ahora.date()
    connection = get_db()
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("CREATE TABLE IF NOT EXISTS cargas_demo (nombre TEXT PRIMARY KEY)")
        marca = connection.execute(
            "INSERT INTO cargas_demo (nombre) VALUES (?) ON CONFLICT (nombre) DO NOTHING",
            (CARGA_HISTORIAL,),
        )
        if marca.rowcount == 0:
            return False

        for indice, (codigo, nombre, precio, umbral, saldo) in enumerate(PRODUCTOS_DEMO):
            resultado = connection.execute("""
                INSERT INTO productos (codigo, nombre, precio_centavos, umbral_stock)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (codigo) DO NOTHING
            """, (codigo, nombre, precio, umbral))
            if resultado.rowcount == 0:
                raise click.ClickException(f"El código reservado {codigo} ya está en uso. No se cargaron datos.")
            producto_id = resultado.lastrowid
            movimientos = []
            for dias_atras in range(DIAS_HISTORIAL, 0, -1):
                dia = hoy - timedelta(days=dias_atras)
                if dia.weekday() == 6 or (dias_atras + indice) % 4 == 0:
                    continue
                unidades = 1 + (dias_atras * (indice + 1) + dia.weekday()) % 5
                fecha = datetime.combine(dia, time(9 + indice), tzinfo=zona)
                movimientos.append((unidades, fecha))
            if indice in (0, 1):
                movimientos.append((indice + 1, ahora))

            entrada = saldo + sum(unidades for unidades, _ in movimientos)
            connection.execute("""
                INSERT INTO entradas_inventario (producto_id, cantidad) VALUES (?, ?)
            """, (producto_id, entrada))
            connection.executemany("""
                INSERT INTO ventas (producto_id, cantidad, precio_unitario_centavos, registrada_en)
                VALUES (?, ?, ?, ?)
            """, [
                (producto_id, unidades, precio,
                 fecha.astimezone(timezone.utc).isoformat(" ", timespec="seconds").removesuffix("+00:00"))
                for unidades, fecha in movimientos
            ])

    return True
