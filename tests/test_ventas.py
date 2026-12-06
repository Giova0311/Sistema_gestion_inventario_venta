import csv
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase
from unittest.mock import patch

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

    def test_ventas_simultaneas_no_superan_el_stock(self):
        self.agregar_entrada(5)
        inicio = Barrier(2, timeout=5)

        def vender():
            cliente = self.app.test_client()
            inicio.wait()
            return cliente.post("/ventas/", data={"producto": self.producto_id, "cantidad": 4}).status_code

        with ThreadPoolExecutor(max_workers=2) as ejecutor:
            pendientes = [ejecutor.submit(vender) for _ in range(2)]
            self.assertEqual(sorted(venta.result(timeout=10) for venta in pendientes), [303, 409])
        self.assertEqual(self.consultar_estado(), (1, [(self.producto_id, 4, 1250)]))

    def test_productos_rechaza_codigos_duplicados_y_busca_por_coincidencia_parcial(self):
        duplicado = self.cliente.post("/productos/", data={
            "codigo": " cua-1 ", "nombre": "Duplicado", "precio": "900",
        })
        self.assertEqual(duplicado.status_code, 409)
        self.assertIn("Ya existe un producto con ese código.", duplicado.get_data(as_text=True))
        self.assertEqual(self.cliente.post("/productos/", data={
            "codigo": "MAR-9", "nombre": "Marcador", "precio": "500",
        }).status_code, 303)
        for termino in ("uader", "ua-"):
            with self.subTest(termino=termino):
                listado = self.cliente.get("/productos/", query_string={"q": termino}).get_data(as_text=True)
                self.assertIn("Cuaderno", listado)
                self.assertNotIn("Marcador", listado)
                self.assertNotIn("Duplicado", listado)
        vacio = self.cliente.get("/productos/?q=inexistente").get_data(as_text=True)
        self.assertIn("No se encontraron productos", vacio)

    def test_editar_producto_valida_codigo_y_conserva_stock_y_precio_historico(self):
        self.agregar_entrada(10)
        self.assertEqual(self.vender(3).status_code, 303)
        self.cliente.post("/productos/", data={"codigo": "OTRO", "nombre": "Otro", "precio": "50"})
        url = f"/productos/{self.producto_id}/editar"
        pagina = self.cliente.get(f"{url}?q=CUA").get_data(as_text=True)
        self.assertIn('href="/productos/?q=CUA#listado">Atrás', pagina)
        self.assertIn(f'action="{url}?q=CUA"', pagina)
        self.assertIn('value="CUA-1"', pagina)
        self.assertEqual(self.cliente.post(url, data={
            "codigo": "otro", "nombre": "Duplicado", "precio": "18",
        }).status_code, 409)
        self.assertEqual(self.cliente.post(url, data={
            "codigo": "NUEVO", "nombre": "", "precio": "18",
        }).status_code, 400)
        self.assertIn('value="CUA-1"', self.cliente.get(url).get_data(as_text=True))
        respuesta = self.cliente.post(url, data={"codigo": "cua-2", "nombre": "Libreta", "precio": "18"})
        self.assertEqual(respuesta.status_code, 303)
        listado = self.cliente.get("/productos/?q=cua-2").get_data(as_text=True)
        self.assertIn("CUA-2", listado)
        self.assertIn("Libreta", listado)
        self.assertEqual(self.vender(1).status_code, 303)
        self.assertEqual(self.consultar_estado(), (6, [
            (self.producto_id, 3, 1250), (self.producto_id, 1, 1800),
        ]))

    def test_pronostico_avisa_con_historial_insuficiente(self):
        respuesta = self.cliente.get("/api/dashboard/pronostico")
        self.assertEqual(respuesta.json, {"moneda": "COP", "disponible": False, "dias_minimos": 21})

    def test_pronostico_evalua_semanas_sin_usar_datos_posteriores_al_corte(self):
        hoy = date(2026, 2, 1)
        desde = hoy - timedelta(days=28)
        with self.app.app_context():
            db = get_db()
            with db:
                db.executemany("""
                    INSERT INTO ventas (producto_id, cantidad, precio_unitario_centavos, registrada_en, eliminada_en)
                    VALUES (?, 1, ?, ?, ?)
                """, [
                    (self.producto_id, (100, 200, 500, 900)[dia // 7],
                     f"{desde + timedelta(days=dia)} 12:00:00", None)
                    for dia in range(28)
                ] + [
                    (self.producto_id, 700, f"{desde} 13:00:00", f"{desde + timedelta(days=8)} 13:00:00"),
                    (self.producto_id, 999999, f"{hoy} 12:00:00", None),
                ])
        instante = datetime(2026, 2, 1, 16, tzinfo=timezone.utc)
        with patch("inventario.dashboard.datetime", wraps=datetime) as reloj:
            reloj.now.side_effect = instante.astimezone
            datos = self.cliente.get("/api/dashboard/pronostico").json
        self.assertTrue(datos["disponible"])
        self.assertEqual(datos["dias_evaluados"], 21)
        # Al estimar la segunda semana, la venta de 700 aún estaba activa.
        self.assertEqual(datos["error_promedio_centavos"], "233")
        self.assertEqual(datos["reales"][-1], {"fecha": "2026-01-31", "ingresos_centavos": "900"})
        self.assertEqual(datos["estimados"], [
            {"fecha": (hoy + timedelta(days=i)).isoformat(), "ingresos_centavos": "900"}
            for i in range(7)
        ])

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

    def test_anular_venta_conserva_el_historial_y_devuelve_solo_sus_unidades(self):
        self.agregar_entrada(10)
        self.assertEqual(self.vender(3).status_code, 303)
        self.assertEqual(self.vender(2).status_code, 303)
        historial = self.cliente.get("/ventas/").get_data(as_text=True)
        self.assertIn('href="/ventas/1/anular"', historial)

        url = "/ventas/1/anular"
        confirmacion = self.cliente.get(url)
        self.assertEqual(confirmacion.status_code, 200)
        self.assertIn("Cancelar", confirmacion.get_data(as_text=True))
        self.assertEqual(self.consultar_estado()[0], 5)

        for invalido in ("   ", "x" * 301):
            self.assertEqual(self.cliente.post(url, data={"motivo": invalido}).status_code, 400)
            self.assertEqual(self.consultar_estado()[0], 5)

        respuesta = self.cliente.post(url, data={"motivo": "  Pedido duplicado  "}, follow_redirects=True)
        html = respuesta.get_data(as_text=True)
        self.assertEqual(respuesta.history[0].status_code, 303)
        self.assertIn("Venta anulada", html)
        self.assertIn("<strong>Anulada</strong>", html)
        self.assertIn("Motivo: Pedido duplicado", html)
        self.assertRegex(html, r"<time datetime=\"[^\"]+Z\">\d{2}/\d{2}/\d{4}")
        self.assertNotIn('href="/ventas/1/anular"', html)
        self.assertIn('href="/ventas/2/anular"', html)
        self.assertIn("<td>37,50</td>", html)
        self.assertEqual(self.consultar_estado()[0], 8)
        self.assertEqual(self.cliente.post(url, data={"motivo": "Otro motivo"}).status_code, 409)
        self.assertEqual(self.consultar_estado()[0], 8)
        with self.app.app_context():
            fila = get_db().execute(
                "SELECT eliminada_en, motivo_anulacion FROM ventas WHERE id = 1"
            ).fetchone()
            self.assertIsNotNone(fila["eliminada_en"])
            self.assertEqual(fila["motivo_anulacion"], "Pedido duplicado")
        datos = self.cliente.get("/api/dashboard/indicadores?periodo=30d").json
        self.assertEqual(datos["total_centavos"], "2500")
        self.assertEqual(datos["unidades_por_producto"][0]["unidades"], "2")

    def test_migracion_muestra_ventas_eliminadas_antes_del_cambio(self):
        with TemporaryDirectory() as carpeta:
            archivo = str(Path(carpeta) / "anterior.sqlite3")
            conexion = sqlite3.connect(archivo)
            try:
                conexion.executescript("""
                    CREATE TABLE productos (
                        id INTEGER PRIMARY KEY, codigo TEXT NOT NULL UNIQUE,
                        nombre TEXT NOT NULL, precio_centavos INTEGER NOT NULL
                    );
                    CREATE TABLE ventas (
                        id INTEGER PRIMARY KEY, producto_id INTEGER NOT NULL REFERENCES productos(id),
                        cantidad INTEGER NOT NULL, precio_unitario_centavos INTEGER NOT NULL,
                        registrada_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, eliminada_en TEXT
                    );
                    INSERT INTO productos VALUES (1, 'A', 'Anterior', 999);
                    INSERT INTO ventas VALUES (1, 1, 3, 1250, '2026-01-01 01:00:00', '2026-01-02 03:00:00');
                """)
            finally:
                conexion.close()
            cliente = create_app({"TESTING": True, "DATABASE": archivo}).test_client()
            historial = cliente.get("/ventas/").get_data(as_text=True)
            self.assertIn("01/01/2026 22:00:00", historial)
            self.assertIn("Sin motivo registrado", historial)
            self.assertIn("<td>37,50</td>", historial)
            self.assertEqual(cliente.get("/api/dashboard/total").json["total_centavos"], "0")

    def test_dashboard_total_usa_precio_historico_y_excluye_ventas_eliminadas(self):
        url = "/api/dashboard/total"
        self.assertIn('href="/dashboard/"', self.cliente.get("/ventas/").get_data(as_text=True))
        self.assertEqual(self.cliente.get("/dashboard/").status_code, 200)
        self.assertEqual(self.cliente.get(url).json, {
            "moneda": "COP", "total_centavos": "0", "hay_ventas": False,
        })

        self.agregar_entrada(10)
        self.assertEqual(self.vender(3).status_code, 303)
        self.assertEqual(self.cliente.get(url).json, {
            "moneda": "COP", "total_centavos": "3750", "hay_ventas": True,
        })
        respuesta = self.cliente.post(
            f"/productos/{self.producto_id}/precio", data={"precio": "18,00"}
        )
        self.assertEqual(respuesta.status_code, 303)
        self.assertEqual(self.vender(1).status_code, 303)
        self.assertEqual(self.cliente.get(url).json["total_centavos"], "5550")

        self.assertEqual(self.cliente.post("/ventas/1/anular", data={"motivo": "Prueba"}).status_code, 303)
        self.assertEqual(self.cliente.get(url).json["total_centavos"], "1800")
        self.assertEqual(self.cliente.post("/ventas/2/anular", data={"motivo": "Prueba"}).status_code, 303)
        self.assertEqual(self.cliente.get(url).json, {
            "moneda": "COP", "total_centavos": "0", "hay_ventas": False,
        })

    def test_indicadores_cortan_periodos_a_medianoche_de_bogota(self):
        ventas = [
            (2, 50, "2026-01-31 05:00:00", None),
            (1, 101, "2026-02-01 04:59:59", None),
            (1, 200, "2026-01-31 04:59:59", None),
            (1, 300, "2026-01-25 05:00:00", None),
            (1, 400, "2026-01-25 04:59:59", None),
            (1, 500, "2026-01-02 05:00:00", None),
            (1, 600, "2026-01-02 04:59:59", None),
            (1, 700, "2026-02-01 05:00:00", None),
            (1, 800, "2026-01-31 06:00:00", "2026-01-31 07:00:00"),
        ]
        with self.app.app_context():
            db = get_db()
            with db:
                pantalon = db.execute("""
                    INSERT INTO productos (codigo, nombre, precio_centavos)
                    VALUES ('PAN-1', 'Pantalón', 900)
                """).lastrowid
                db.executemany("""
                    INSERT INTO ventas (
                        producto_id, cantidad, precio_unitario_centavos, registrada_en, eliminada_en
                    ) VALUES (?, ?, ?, ?, ?)
                """, [
                    (pantalon if indice in (2, 3, 4, 8) else self.producto_id, *venta)
                    for indice, venta in enumerate(ventas)
                ])

        instante = datetime(2026, 2, 1, 4, 59, 59, tzinfo=timezone.utc)
        resultados = [
            ("hoy", 1, 201, 2, 3, 101, [(3, 201)]),
            ("7d", 7, 701, 4, 5, 175, [(3, 201), (2, 500)]),
            ("30d", 30, 1601, 6, 7, 267, [(4, 701), (3, 900)]),
        ]
        ingresos_por_dia = {2: 500, 24: 400, 25: 300, 30: 200, 31: 201}
        with patch("inventario.dashboard.datetime", wraps=datetime) as reloj:
            reloj.now.side_effect = instante.astimezone
            for periodo, dias, ingresos, cantidad, unidades, ticket, desglose in resultados:
                with self.subTest(periodo=periodo):
                    respuesta = self.cliente.get(f"/api/dashboard/indicadores?periodo={periodo}")
                    self.assertEqual(respuesta.status_code, 200)
                    self.assertTrue(respuesta.cache_control.no_store)
                    self.assertEqual(respuesta.json, {
                        "moneda": "COP", "periodo": periodo, "hay_ventas": True,
                        "total_centavos": str(ingresos), "cantidad_ventas": str(cantidad),
                        "unidades_vendidas": str(unidades), "ticket_promedio_centavos": str(ticket),
                        "unidades_por_producto": [
                            {
                                "id": str(producto_id), "nombre": nombre,
                                "unidades": str(total), "ingresos_centavos": str(importe),
                            }
                            for (producto_id, nombre), (total, importe) in zip(
                                [(self.producto_id, "Cuaderno"), (pantalon, "Pantalón")], desglose
                            )
                        ],
                        "ingresos_diarios": [
                            {
                                "fecha": date(2026, 1, dia).isoformat(),
                                "ingresos_centavos": str(ingresos_por_dia.get(dia, 0)),
                            }
                            for dia in range(32 - dias, 32)
                        ],
                    })

    def test_indicadores_sin_ventas_y_periodo_invalido(self):
        url = "/api/dashboard/indicadores"
        instante = datetime(2026, 1, 31, 12, tzinfo=timezone.utc)
        with patch("inventario.dashboard.datetime", wraps=datetime) as reloj:
            reloj.now.side_effect = instante.astimezone
            datos = self.cliente.get(url).json
        self.assertEqual(datos, {
            "moneda": "COP", "periodo": "hoy", "hay_ventas": False,
            "total_centavos": "0", "cantidad_ventas": "0",
            "unidades_vendidas": "0", "unidades_por_producto": [], "ticket_promedio_centavos": "0",
            "ingresos_diarios": [{"fecha": "2026-01-31", "ingresos_centavos": "0"}],
        })
        self.assertEqual(self.cliente.get(f"{url}?periodo=8d").status_code, 400)

    def test_indicadores_por_mes_respetan_cambio_de_ano_y_febrero_bisiesto(self):
        ventas = [
            ("2024-01-01 04:59:59", 1, None),
            ("2024-01-01 05:00:00", 2, None),
            ("2024-02-01 04:59:59", 3, None),
            ("2024-02-01 05:00:00", 4, None),
            ("2024-02-29 15:00:00", 5, "2024-02-29 16:00:00"),
            ("2024-03-01 04:59:59", 6, None),
            ("2024-03-01 05:00:00", 7, None),
        ]
        with self.app.app_context():
            db = get_db()
            with db:
                db.executemany("""
                    INSERT INTO ventas (
                        producto_id, registrada_en, cantidad, eliminada_en, precio_unitario_centavos
                    ) VALUES (?, ?, ?, ?, 100)
                """, [(self.producto_id, *venta) for venta in ventas])

        url = "/api/dashboard/indicadores?periodo=mes"
        instante = datetime(2024, 3, 1, 4, 59, 59, tzinfo=timezone.utc)
        with patch("inventario.dashboard.datetime", wraps=datetime) as reloj:
            reloj.now.side_effect = instante.astimezone
            diciembre = self.cliente.get(f"{url}&mes=2023-12").json
            enero = self.cliente.get(f"{url}&mes=2024-01").json
            febrero = self.cliente.get(f"{url}&mes=2024-02").json
            self.assertEqual(self.cliente.get(url).json, febrero)
            for consulta in ("hoy", "7d", "30d", "mes&mes=2023-12", "mes&mes=2024-02", "mes&mes=2024-04"):
                with self.subTest(csv=consulta):
                    datos = self.cliente.get(f"/api/dashboard/indicadores?periodo={consulta}").json
                    respuesta = self.cliente.get(f"/api/dashboard/ventas.csv?periodo={consulta}")
                    self.assertEqual(respuesta.status_code, 200)
                    self.assertTrue(respuesta.cache_control.no_store)
                    filas = list(csv.DictReader(StringIO(respuesta.data.decode("utf-8-sig")), delimiter=";"))
                    self.assertEqual(len(filas), int(datos["cantidad_ventas"]))
                    self.assertEqual(sum(int(fila["Cantidad"]) for fila in filas), int(datos["unidades_vendidas"]))
                    total = sum(Decimal(fila["Importe (COP)"].replace(",", ".")) for fila in filas)
                    self.assertEqual(int(total * 100), int(datos["total_centavos"]))

        for datos, dias, unidades in ((diciembre, 31, 1), (enero, 31, 5), (febrero, 29, 10)):
            self.assertEqual(len(datos["ingresos_diarios"]), dias)
            self.assertEqual(datos["unidades_vendidas"], str(unidades))
            self.assertEqual(datos["total_centavos"], str(unidades * 100))
            self.assertEqual(datos["unidades_por_producto"][0]["ingresos_centavos"], str(unidades * 100))
        self.assertEqual(febrero["ingresos_diarios"][-1], {"fecha": "2024-02-29", "ingresos_centavos": "600"})
        for invalido in ("", "2024-2", "2024-13", "0000-01", "9999-12"):
            self.assertEqual(self.cliente.get(f"{url}&mes={invalido}").status_code, 400)
            self.assertEqual(self.cliente.get(f"/api/dashboard/ventas.csv?periodo=mes&mes={invalido}").status_code, 400)

    def test_csv_descargable_usa_precio_historico_y_escapa_texto_para_hojas_de_calculo(self):
        self.agregar_entrada(5)
        self.assertEqual(self.vender(3).status_code, 303)
        self.assertEqual(self.cliente.post(
            f"/productos/{self.producto_id}/precio", data={"precio": "99,95"},
        ).status_code, 303)
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute("UPDATE productos SET nombre = ? WHERE id = ?", ('=Nombre; "ñ"', self.producto_id))
                db.execute("UPDATE ventas SET registrada_en = '2026-02-01 04:59:59'")

        respuesta = self.cliente.get("/api/dashboard/ventas.csv?periodo=mes&mes=2026-01")
        self.assertEqual(respuesta.mimetype, "text/csv")
        self.assertIn("attachment; filename=ventas-2026-01-01-a-2026-01-31.csv", respuesta.headers["Content-Disposition"])
        self.assertTrue(respuesta.data.startswith(b"\xef\xbb\xbf"))
        filas = list(csv.reader(StringIO(respuesta.data.decode("utf-8-sig")), delimiter=";"))
        self.assertEqual(filas[1:], [[
            "2026-01-31 23:59:59-05:00", "CUA-1", "'=Nombre; \"ñ\"", "3", "12,50", "37,50",
        ]])
