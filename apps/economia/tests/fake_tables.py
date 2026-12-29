"""O lugar de onde as tabelas do governo descem (TABELAS_URL), de mentira: with FakeTables() as site; site.tables = {nome: a tabela}, e a que falta responde 404."""
import http.server
import json
import os
import threading

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "shared", "tables")


def every_name():
    """As tabelas que o app baixa: as que vêm com ele."""
    folder = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "tables")
    return sorted(file.removesuffix(".json") for file in os.listdir(folder) if file.endswith(".json"))


def bundled(name):
    """Uma cópia da tabela que vem com o app, para mudar no teste."""
    with open(os.path.join(FOLDER, f"{name}.json"), encoding="utf-8") as f:
        return json.load(f)


class FakeTables:
    def __enter__(self):
        self.tables, self.asked = {}, []
        site = self

        class Answer(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                site.asked.append(self.path)
                table = site.tables.get(self.path.strip("/").removesuffix(".json"))
                self.send_response(200 if table else 404)
                self.end_headers()
                self.wfile.write(json.dumps(table).encode() if table else b"")

            def log_message(self, *a):
                pass
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Answer)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        return self

    def __exit__(self, *a):
        self.server.shutdown()
        self.server.server_close()
