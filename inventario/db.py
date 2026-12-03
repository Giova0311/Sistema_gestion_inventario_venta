import sqlite3

from flask import current_app, g


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db():
    connection = get_db()
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS productos (
                id INTEGER PRIMARY KEY,
                codigo TEXT NOT NULL UNIQUE,
                nombre TEXT NOT NULL,
                precio_centavos INTEGER NOT NULL CHECK (precio_centavos >= 0)
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS entradas_inventario (
                id INTEGER PRIMARY KEY,
                producto_id INTEGER NOT NULL REFERENCES productos(id),
                cantidad INTEGER NOT NULL CHECK (cantidad > 0)
            )
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS entradas_por_producto
            ON entradas_inventario (producto_id)
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS ventas (
                id INTEGER PRIMARY KEY,
                producto_id INTEGER NOT NULL REFERENCES productos(id),
                cantidad INTEGER NOT NULL CHECK (cantidad > 0),
                precio_unitario_centavos INTEGER NOT NULL CHECK (precio_unitario_centavos >= 0),
                registrada_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                eliminada_en TEXT
            )
        """)
        columnas_ventas = connection.execute("PRAGMA table_info(ventas)").fetchall()
        if all(columna["name"] != "eliminada_en" for columna in columnas_ventas):
            connection.execute("ALTER TABLE ventas ADD COLUMN eliminada_en TEXT")
            connection.execute("DROP VIEW IF EXISTS stock_productos")
        connection.execute("""
            CREATE INDEX IF NOT EXISTS ventas_por_producto ON ventas (producto_id)
        """)
        connection.execute("""
            CREATE VIEW IF NOT EXISTS stock_productos AS
            SELECT p.id, p.codigo, p.nombre, p.precio_centavos,
                COALESCE((SELECT SUM(e.cantidad) FROM entradas_inventario AS e
                          WHERE e.producto_id = p.id), 0)
                - COALESCE((SELECT SUM(v.cantidad) FROM ventas AS v
                            WHERE v.producto_id = p.id AND v.eliminada_en IS NULL), 0) AS unidades
            FROM productos AS p
        """)
