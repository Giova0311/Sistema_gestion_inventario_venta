import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from inventario import create_app


class ReposicionTest(TestCase):
    def setUp(self):
        carpeta = TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.config = {"TESTING": True, "DATABASE": str(Path(carpeta.name) / "inventario.sqlite3")}

    def test_orden_y_actualizacion_desde_formularios(self):
        cliente = create_app(self.config).test_client()
        url = "/api/dashboard/reposicion"
        self.assertEqual(cliente.get(url).json, {"productos": []})
        for codigo, umbral, saldo in (("A", 5, 6), ("B", 3, 3), ("C", 10, 1), ("D", 0, 0)):
            self.assertEqual(cliente.post("/productos/", data={
                "codigo": codigo, "nombre": codigo, "precio": "1000", "umbral_stock": umbral,
            }).status_code, 303)
            if saldo:
                self.assertEqual(cliente.post("/inventario/", data={
                    "producto": ord(codigo) - ord("A") + 1, "cantidad": saldo,
                }).status_code, 303)

        def alertas():
            respuesta = cliente.get(url)
            self.assertTrue(respuesta.cache_control.no_store)
            return [(p["codigo"], p["unidades"], p["umbral_stock"], p["estado"])
                    for p in respuesta.json["productos"]]

        inicial = [("D", "0", 0, "agotado"), ("C", "1", 10, "bajo"), ("B", "3", 3, "bajo")]
        self.assertEqual(alertas(), inicial)
        self.assertEqual(cliente.post("/productos/1/umbral", data={"umbral_stock": "-1"}).status_code, 400)
        self.assertEqual(alertas(), inicial)
        self.assertEqual(cliente.post("/productos/1/umbral", data={"umbral_stock": "6"}).status_code, 303)
        self.assertEqual(alertas(), [*inicial, ("A", "6", 6, "bajo")])

        self.assertEqual(cliente.post("/ventas/", data={"producto": 3, "cantidad": 1}).status_code, 303)
        self.assertEqual(alertas()[0], ("C", "0", 10, "agotado"))
        self.assertEqual(cliente.post("/ventas/1/anular", data={"motivo": "Pedido cancelado"}).status_code, 303)
        self.assertEqual(alertas(), [*inicial, ("A", "6", 6, "bajo")])

    def test_migracion_conserva_producto_y_existencias(self):
        with sqlite3.connect(self.config["DATABASE"]) as conexion:
            conexion.executescript("""
                CREATE TABLE productos (
                    id INTEGER PRIMARY KEY, codigo TEXT NOT NULL UNIQUE,
                    nombre TEXT NOT NULL, precio_centavos INTEGER NOT NULL
                );
                CREATE TABLE entradas_inventario (
                    id INTEGER PRIMARY KEY, producto_id INTEGER NOT NULL REFERENCES productos(id),
                    cantidad INTEGER NOT NULL
                );
                INSERT INTO productos VALUES (7, 'P-7', 'Producto anterior', 1250);
                INSERT INTO entradas_inventario VALUES (1, 7, 4);
                CREATE VIEW stock_productos AS
                SELECT p.*, (SELECT SUM(cantidad) FROM entradas_inventario WHERE producto_id = p.id)
                    AS unidades FROM productos AS p;
            """)
        conexion.close()

        cliente = create_app(self.config).test_client()
        self.assertEqual(cliente.get("/api/dashboard/reposicion").json["productos"], [{
            "codigo": "P-7", "nombre": "Producto anterior", "unidades": "4",
            "umbral_stock": 5, "estado": "bajo",
        }])
        self.assertIn("12,50", cliente.get("/productos/").get_data(as_text=True))
        self.assertEqual(cliente.post("/productos/7/umbral", data={"umbral_stock": "3"}).status_code, 303)
        self.assertEqual(cliente.post("/inventario/7/unidades", data={
            "cantidad": "6", "unidades_anteriores": "4",
        }).status_code, 303)
        reiniciado = create_app(self.config).test_client()
        self.assertEqual(reiniciado.get("/api/dashboard/reposicion").json, {"productos": []})
        self.assertIn('<td class="numero">6</td>', reiniciado.get("/inventario/").get_data(as_text=True))

    def test_editar_unidades_conserva_entradas_y_ventas_y_rechaza_saldo_desactualizado(self):
        cliente = create_app(self.config).test_client()
        cliente.post("/productos/", data={"codigo": "A", "nombre": "A", "precio": "1000"})
        cliente.post("/inventario/", data={"producto": 1, "cantidad": 30})
        cliente.post("/ventas/", data={"producto": 1, "cantidad": 5})
        url = "/inventario/1/unidades"
        self.assertIn('name="unidades_anteriores" value="25"', cliente.get(url).get_data(as_text=True))

        def ajustar(cantidad, anteriores):
            return cliente.post(url, data={"cantidad": cantidad, "unidades_anteriores": anteriores})

        self.assertEqual(ajustar("-1", "25").status_code, 400)
        self.assertEqual(ajustar("3", "30").status_code, 409)
        self.assertEqual(ajustar("3", "25").status_code, 303)
        self.assertEqual(ajustar("3", "25").status_code, 303)
        alerta = cliente.get("/api/dashboard/reposicion").json["productos"][0]
        self.assertEqual((alerta["unidades"], alerta["estado"]), ("3", "bajo"))
        self.assertEqual(cliente.get("/api/dashboard/total").json["total_centavos"], "500000")
        self.assertEqual(cliente.post("/ventas/", data={"producto": 1, "cantidad": 4}).status_code, 409)
        self.assertEqual(ajustar("0", "3").status_code, 303)
        self.assertEqual(cliente.get("/api/dashboard/reposicion").json["productos"][0]["estado"], "agotado")
        self.assertEqual(ajustar("8", "0").status_code, 303)
        self.assertEqual(cliente.get("/api/dashboard/reposicion").json["productos"], [])
        with sqlite3.connect(self.config["DATABASE"]) as conexion:
            self.assertEqual(conexion.execute("SELECT cantidad FROM entradas_inventario").fetchall(), [(30,)])
            self.assertEqual(conexion.execute("SELECT cantidad FROM ventas").fetchall(), [(5,)])
            self.assertEqual(
                conexion.execute("SELECT diferencia FROM ajustes_inventario ORDER BY id").fetchall(),
                [(-22,), (-3,), (8,)],
            )
        conexion.close()
