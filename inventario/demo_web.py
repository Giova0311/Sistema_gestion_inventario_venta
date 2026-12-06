import os
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import abort, request
from werkzeug.exceptions import MethodNotAllowed

from . import create_app
from .demo import cargar_datos_demo

PAGINAS_DE_EDICION = {
    "existencias.editar_unidades",
    "productos.editar",
    "productos.editar_precio",
    "productos.editar_umbral",
    "ventas.anular",
}
METODOS_DE_CONSULTA = ("GET", "HEAD", "OPTIONS")


def crear_demo_web(carpeta):
    app = create_app({
        "DATABASE": str(Path(carpeta) / "demo-publica.sqlite3"),
        "DEMO_PUBLICA": True,
    }, demostracion=True)
    with app.app_context():
        cargar_datos_demo()
    app.config["DATABASE_SOLO_LECTURA"] = True

    @app.before_request
    def proteger_datos_demo():
        if request.method not in METODOS_DE_CONSULTA:
            raise MethodNotAllowed(valid_methods=METODOS_DE_CONSULTA)
        if request.endpoint in PAGINAS_DE_EDICION:
            abort(404)

    return app


if __name__ == "__main__":
    from waitress import serve

    with TemporaryDirectory(prefix="inventario-demo-") as carpeta:
        serve(
            crear_demo_web(carpeta),
            host=os.environ.get("HOST", "127.0.0.1"),
            port=int(os.environ.get("PORT", "8080")),
        )
