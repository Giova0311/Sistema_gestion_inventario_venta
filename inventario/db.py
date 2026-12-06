import sqlite3

from flask import current_app, g

UMBRAL_STOCK_PREDETERMINADO = 5


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        if current_app.config.get("DATABASE_SOLO_LECTURA"):
            g.db.execute("PRAGMA query_only = ON")
    return g.db


def close_db(error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db():
    connection = get_db()
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(f"""
            CREATE TABLE IF NOT EXISTS productos (
                id INTEGER PRIMARY KEY,
                codigo TEXT NOT NULL UNIQUE,
                nombre TEXT NOT NULL,
                precio_centavos INTEGER NOT NULL CHECK (precio_centavos >= 0),
                umbral_stock INTEGER NOT NULL DEFAULT {UMBRAL_STOCK_PREDETERMINADO}
                    CHECK (umbral_stock >= 0)
            )
        """)
        columnas_productos = connection.execute("PRAGMA table_info(productos)").fetchall()
        if all(columna["name"] != "umbral_stock" for columna in columnas_productos):
            connection.execute(f"""
                ALTER TABLE productos ADD COLUMN umbral_stock INTEGER NOT NULL
                DEFAULT {UMBRAL_STOCK_PREDETERMINADO} CHECK (umbral_stock >= 0)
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
                eliminada_en TEXT,
                motivo_anulacion TEXT
            )
        """)
        columnas_ventas = connection.execute("PRAGMA table_info(ventas)").fetchall()
        if all(columna["name"] != "eliminada_en" for columna in columnas_ventas):
            connection.execute("ALTER TABLE ventas ADD COLUMN eliminada_en TEXT")
            connection.execute("DROP VIEW IF EXISTS stock_productos")
        if all(columna["name"] != "motivo_anulacion" for columna in columnas_ventas):
            connection.execute("ALTER TABLE ventas ADD COLUMN motivo_anulacion TEXT")
        connection.execute("""
            CREATE INDEX IF NOT EXISTS ventas_por_producto ON ventas (producto_id)
        """)
        if connection.execute("""
            SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'ajustes_inventario'
        """).fetchone() is None:
            connection.execute("DROP VIEW IF EXISTS stock_productos")
            connection.execute("""
                CREATE TABLE ajustes_inventario (
                    id INTEGER PRIMARY KEY,
                    producto_id INTEGER NOT NULL REFERENCES productos(id),
                    diferencia INTEGER NOT NULL CHECK (diferencia != 0),
                    registrado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            connection.execute("""
                CREATE INDEX ajustes_por_producto ON ajustes_inventario (producto_id)
            """)
        connection.execute("""
            CREATE VIEW IF NOT EXISTS stock_productos AS
            SELECT p.id, p.codigo, p.nombre, p.precio_centavos,
                COALESCE((SELECT SUM(e.cantidad) FROM entradas_inventario AS e
                          WHERE e.producto_id = p.id), 0)
                - COALESCE((SELECT SUM(v.cantidad) FROM ventas AS v
                            WHERE v.producto_id = p.id AND v.eliminada_en IS NULL), 0)
                + COALESCE((SELECT SUM(a.diferencia) FROM ajustes_inventario AS a
                            WHERE a.producto_id = p.id), 0) AS unidades
            FROM productos AS p
        """)
