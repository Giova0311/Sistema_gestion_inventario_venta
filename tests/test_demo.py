from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zoneinfo import ZoneInfo

from inventario import create_app
from inventario.db import get_db


class DemoTest(TestCase):
    def setUp(self):
        carpeta = TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.raiz = Path(carpeta.name)
        self.demo = create_app({"DATABASE": str(self.raiz / "demo.sqlite3")}, demostracion=True)
        self.instante = datetime(2026, 12, 6, 23, 10, tzinfo=ZoneInfo("America/Bogota"))

    def cargar(self):
        with patch("inventario.demo.datetime", wraps=datetime) as reloj:
            reloj.now.side_effect = self.instante.astimezone
            return self.demo.test_cli_runner().invoke(args=["cargar-demo"])

    def test_historial_demo_en_base_nueva_y_separada(self):
        normal = create_app({"DATABASE": str(self.raiz / "normal.sqlite3")})
        self.assertNotIn("cargar-demo", normal.cli.commands)
        resultado = self.cargar()
        self.assertEqual(resultado.exit_code, 0, resultado.output)
        with self.demo.app_context():
            db = get_db()
            resumen = db.execute("SELECT COUNT(*), MIN(registrada_en), MAX(registrada_en) FROM ventas").fetchone()
            self.assertGreater(resumen[0], 42)
            # Las seis semanas empiezan el domingo, que se deja sin ventas.
            self.assertEqual(resumen[1][:10], (self.instante.date() - timedelta(days=41)).isoformat())
            self.assertEqual(resumen[2], "2026-12-07 04:10:00")
            self.assertEqual(db.execute("SELECT COUNT(*) FROM productos").fetchone()[0], 5)

        cliente = self.demo.test_client()
        with patch("inventario.dashboard.datetime", wraps=datetime) as reloj:
            reloj.now.side_effect = self.instante.astimezone
            datos = cliente.get("/api/dashboard/indicadores?periodo=30d").json
        self.assertGreater(int(datos["total_centavos"]), 0)
        self.assertEqual(len(datos["unidades_por_producto"]), 5)
        self.assertTrue(any(dia["ingresos_centavos"] == "0" for dia in datos["ingresos_diarios"]))
        existencias = cliente.get("/api/dashboard/reposicion").json["productos"]
        self.assertEqual([(p["estado"], p["unidades"]) for p in existencias], [
            ("agotado", "0"), ("bajo", "4"), ("bajo", "5"),
        ])
        self.assertIn("Datos ficticios", cliente.get("/dashboard/").get_data(as_text=True))
        normal_cliente = normal.test_client()
        self.assertNotIn("Datos ficticios", normal_cliente.get("/dashboard/").get_data(as_text=True))
        self.assertEqual(normal_cliente.get("/api/dashboard/total").json["total_centavos"], "0")

    def test_carga_sobre_demo_anterior_es_repetible(self):
        with self.demo.app_context():
            db = get_db()
            with db:
                db.execute("""
                    INSERT INTO productos (codigo, nombre, precio_centavos)
                    VALUES ('DEMO-001', 'Demo anterior', 1250)
                """)
                db.execute("INSERT INTO entradas_inventario (producto_id, cantidad) VALUES (1, 10)")
                db.execute("""
                    INSERT INTO ventas (producto_id, cantidad, precio_unitario_centavos)
                    VALUES (1, 3, 1250)
                """)
        resultado = self.cargar()
        self.assertEqual(resultado.exit_code, 0, resultado.output)
        cliente = self.demo.test_client()
        antes = cliente.get("/api/dashboard/total").json
        repetido = self.cargar()
        self.assertEqual(repetido.exit_code, 0, repetido.output)
        self.assertIn("ya fue cargado", repetido.output)
        self.assertEqual(cliente.get("/api/dashboard/total").json, antes)
        with self.demo.app_context():
            db = get_db()
            self.assertEqual(db.execute("SELECT COUNT(*) FROM productos").fetchone()[0], 6)
            self.assertEqual(db.execute("SELECT unidades FROM stock_productos WHERE id = 1").fetchone()[0], 7)
