import sys

from werkzeug.serving import make_server

from inventario import create_app

if __name__ == "__main__":
    app = create_app({"DATABASE": sys.argv[1]})
    with make_server("127.0.0.1", 0, app) as servidor:
        print(servidor.server_port, flush=True)
        servidor.serve_forever()
