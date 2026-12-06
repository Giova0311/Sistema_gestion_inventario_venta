import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase

from inventario.db import get_db
from inventario.demo_web import crear_demo_web


class DemoWebTest(TestCase):
    def setUp(self):
        carpeta = TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.app = crear_demo_web(carpeta.name)

    def test_demo_publica_muestra_datos_ficticios_sin_formularios_de_edicion(self):
        cliente = self.app.test_client()
        for ruta in ("/dashboard/", "/productos/", "/inventario/", "/ventas/"):
            with self.subTest(ruta=ruta):
                respuesta = cliente.get(ruta)
                self.assertEqual(respuesta.status_code, 200)
                html = respuesta.get_data(as_text=True)
                self.assertIn("Datos ficticios · Solo consulta", html)
                self.assertNotIn('method="post"', html)
        self.assertIn("Cuaderno cuadriculado", cliente.get("/productos/?q=cuaderno").get_data(as_text=True))
        self.assertTrue(cliente.get("/api/dashboard/indicadores?periodo=30d").json["hay_ventas"])
        self.assertTrue(cliente.get("/api/dashboard/pronostico").json["disponible"])
        self.assertEqual(cliente.get("/api/dashboard/ventas.csv").mimetype, "text/csv")
        self.assertEqual(cliente.get("/productos/1/editar").status_code, 404)

    def test_los_visitantes_no_pueden_cambiar_los_datos(self):
        primero = self.app.test_client()
        segundo = self.app.test_client()
        antes = segundo.get("/api/dashboard/indicadores?periodo=30d").json
        reposicion = segundo.get("/api/dashboard/reposicion").json
        for ruta in (
            "/productos/", "/productos/1/editar", "/productos/1/precio", "/productos/1/umbral",
            "/inventario/", "/inventario/1/unidades", "/ventas/", "/ventas/1/anular", "/ventas/1/eliminar",
        ):
            with self.subTest(ruta=ruta):
                self.assertEqual(primero.post(ruta, data={"producto": "1", "cantidad": "1"}).status_code, 405)
        with self.app.app_context(), self.assertRaises(sqlite3.OperationalError):
            get_db().execute("UPDATE productos SET nombre = 'No permitido'")
        self.assertEqual(segundo.get("/api/dashboard/indicadores?periodo=30d").json, antes)
        self.assertEqual(segundo.get("/api/dashboard/reposicion").json, reposicion)
