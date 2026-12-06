from pathlib import Path

from flask import Flask, redirect, url_for

from . import dashboard, db, demo, existencias, productos, ventas


def create_app(test_config=None, *, demostracion=False):
    app = Flask(__name__)
    archivo = "demo.sqlite3" if demostracion else "inventario.sqlite3"
    app.config.from_mapping(DATABASE=str(Path(app.instance_path) / archivo), DEMOSTRACION=demostracion)
    if test_config is not None:
        app.config.update(test_config)

    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    app.teardown_appcontext(db.close_db)
    with app.app_context():
        db.init_db()

    app.register_blueprint(productos.bp)
    app.register_blueprint(existencias.bp)
    app.register_blueprint(ventas.bp)
    app.register_blueprint(dashboard.bp)
    app.add_template_filter(productos.formatear_precio, "precio_cop")
    if demostracion:
        app.cli.add_command(demo.cargar_demo)

    @app.get("/")
    def inicio():
        return redirect(url_for("productos.listado"))

    return app
