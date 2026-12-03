from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from inventario import create_app
from inventario.db import get_db


class VentasTest(TestCase):
    def setUp(self):
        carpeta = TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.app = create_app({
            "TESTING": True,
            "DATABASE": str(Path(carpeta.name) / "ventas.sqlite3"),
        })
        self.cliente = self.app.test_client()
        respuesta = self.cliente.post("/productos/", data={
            "codigo": "CUA-1", "nombre": "Cuaderno", "precio": "12,50",
        })
        self.assertEqual(respuesta.status_code, 303)
        with self.app.app_context():
            self.producto_id = get_db().execute(
                "SELECT id FROM productos WHERE codigo = ?", ("CUA-1",)
            ).fetchone()["id"]

    def agregar_entrada(self, cantidad):
        respuesta = self.cliente.post("/inventario/", data={
            "producto": self.producto_id, "cantidad": cantidad,
        })
        self.assertEqual(respuesta.status_code, 303)

    def vender(self, cantidad):
        return self.cliente.post("/ventas/", data={
            "producto": self.producto_id, "cantidad": cantidad,
        })

    def consultar_estado(self):
        with self.app.app_context():
            db = get_db()
            unidades = db.execute(
                "SELECT unidades FROM stock_productos WHERE id = ?", (self.producto_id,)
            ).fetchone()["unidades"]
            ventas = db.execute("""
                SELECT producto_id, cantidad, precio_unitario_centavos FROM ventas ORDER BY id
            """).fetchall()
        return unidades, [tuple(venta) for venta in ventas]

    def test_vender_tres_de_diez_registra_la_venta_y_deja_siete(self):
        self.agregar_entrada(10)

        respuesta = self.vender(3)

        self.assertEqual(respuesta.status_code, 303)
        self.assertEqual(self.consultar_estado(), (7, [(self.producto_id, 3, 1250)]))

    def test_vender_ocho_con_siete_se_rechaza_sin_guardar(self):
        self.agregar_entrada(7)

        respuesta = self.vender(8)

        self.assertEqual(respuesta.status_code, 409)
        self.assertIn("No hay existencias suficientes", respuesta.get_data(as_text=True))
        self.assertEqual(self.consultar_estado(), (7, []))

    def test_editar_precio_conserva_el_precio_y_el_total_historicos(self):
        self.agregar_entrada(10)
        self.assertEqual(self.vender(3).status_code, 303)

        respuesta = self.cliente.post(
            f"/productos/{self.producto_id}/precio", data={"precio": "18,00"}
        )

        self.assertEqual(respuesta.status_code, 303)
        historial = self.cliente.get("/ventas/").get_data(as_text=True)
        self.assertIn("<td>12,50</td>", historial)
        self.assertIn("<td>37,50</td>", historial)
        self.assertEqual(self.vender(1).status_code, 303)
        self.assertEqual(self.consultar_estado(), (
            6, [(self.producto_id, 3, 1250), (self.producto_id, 1, 1800)],
        ))

    def test_eliminar_venta_restaura_solo_sus_unidades(self):
        self.agregar_entrada(10)
        self.assertEqual(self.vender(3).status_code, 303)
        self.assertEqual(self.vender(2).status_code, 303)
        historial = self.cliente.get("/ventas/").get_data(as_text=True)
        self.assertIn('href="/ventas/1/eliminar"', historial)

        url = "/ventas/1/eliminar"
        confirmacion = self.cliente.get(url)
        self.assertEqual(confirmacion.status_code, 200)
        self.assertIn("Cancelar", confirmacion.get_data(as_text=True))
        self.assertEqual(self.consultar_estado()[0], 5)

        respuesta = self.cliente.post(url, follow_redirects=True)
        html = respuesta.get_data(as_text=True)
        self.assertEqual(respuesta.history[0].status_code, 303)
        self.assertIn("Venta eliminada", html)
        self.assertNotIn('href="/ventas/1/eliminar"', html)
        self.assertIn('href="/ventas/2/eliminar"', html)
        self.assertEqual(self.consultar_estado()[0], 8)
        self.assertEqual(self.cliente.post(url).status_code, 404)
        self.assertEqual(self.consultar_estado()[0], 8)
