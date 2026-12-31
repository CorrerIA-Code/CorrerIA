"""O que os testes do InventarIA usam em comum: caminhos, a casa de teste e o servidor de verdade num processo à parte.

A casa de teste (tests/fixtures/home) é fictícia: 6 cômodos, 38 itens e 9 fotos ilustradas, as mesmas das imagens do README.
"""
from __future__ import annotations

import atexit
import contextlib
import io
import json
import os
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
APP = os.path.join(ROOT, "app")
WEB = os.path.join(APP, "web")
FIXTURE = os.path.join(HERE, "fixtures", "home")
SITE = os.path.join(HERE, "fixtures", "site")


def delete_folder(folder: str) -> None:
    """Apaga a pasta e tudo o que há nela; no Windows, um arquivo só de leitura ou ainda preso por um instante não impede."""
    def release_access(func, full_path, _error):
        with contextlib.suppress(OSError):
            os.chmod(full_path, 0o700)
            func(full_path)
    for _ in range(5):
        if sys.version_info >= (3, 12):
            shutil.rmtree(folder, onexc=release_access)
        else:  # pragma: no cover (o app usa o 3.12; aqui, o Python de quem roda)
            shutil.rmtree(folder, onerror=release_access)
        if not os.path.exists(folder):
            return
        time.sleep(0.2)


# Os testes não deixam lixo na pasta temporária: tudo o que o tempfile cria (as pastas de cada teste, a do servidor de cada
# AppServer, os perfis do Chromium do Playwright e o que os processos filhos criam) fica numa pasta só deste processo, que sai
# no fim, também quando um teste falha. OUTSIDE_TEMP: a pasta temporária de antes (a das capturas de quem roda um visual
# sem o run.sh).
OUTSIDE_TEMP = tempfile.gettempdir()
TEMP_ROOT = tempfile.mkdtemp(prefix="inventaria-testes-")
tempfile.tempdir = TEMP_ROOT
for _k in ("TMPDIR", "TEMP", "TMP"):
    os.environ[_k] = TEMP_ROOT
atexit.register(delete_folder, TEMP_ROOT)

if HERE not in sys.path:
    sys.path.insert(0, HERE)
from fake_ha import FakeHA, free_port  # noqa: E402,F401


def screen_source() -> str:
    """A tela como foi escrita (as partes da web/, sem os import), para o teste que lê o código: o app.js é montado, com outras aspas e outros nomes."""
    parts = []
    for folder, subfolders, files in os.walk(os.path.join(ROOT, "web")):
        subfolders[:] = sorted(p for p in subfolders if p != "vendor")
        for name in sorted(n for n in files if n.endswith(".js")):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                parts.append(re.sub(r"^import [^\n]*;\n|^export (?=const |let |function |async function )", "", f.read(), flags=re.M))
    return "".join(parts)


def fixture_data() -> dict:
    with open(os.path.join(FIXTURE, "inventario.json"), encoding="utf-8") as f:
        return json.load(f)


def fixture_photo(name="sala-1.jpg") -> bytes:
    with open(os.path.join(FIXTURE, "photos", name), "rb") as f:
        return f.read()


def write_file(path: str, data: bytes | str) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb" if isinstance(data, bytes) else "w", **({} if isinstance(data, bytes) else {"encoding": "utf-8"})) as f:
        f.write(data)
    return path


def jpeg(w=64, h=48) -> bytes:
    """Um JPEG pequeno de verdade (uma das fotos da casa de teste serve)."""
    return fixture_photo("cozinha-1.jpg")


def zip_bytes(files: dict[str, bytes | str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


def bank_of(folder: str):
    """O banco (inventaria.db) de uma pasta de dados, aberto pelo teste como o app abre."""
    if APP not in sys.path:
        sys.path.insert(0, APP)
    import server  # noqa: F401  carrega os módulos na ordem do app: um chama o outro
    import settings
    from data import store
    from shared import database
    return database.Database(folder, "inventaria", store.DOCS, store._overviews(), settings.VERSION, lambda *a: None)


def one_bad_item(root: str) -> list:
    """Um item do banco que não abre: a casa não abre, e as opções continuam. Devolve o que ficou na tabela dos itens."""
    with contextlib.closing(sqlite3.connect(os.path.join(root, "data", "inventaria.db"))) as c:
        with c:
            c.execute("UPDATE itens SET dados = '{' WHERE ordem = 3")
        return database_items(root)


def database_items(root: str) -> list:
    with contextlib.closing(sqlite3.connect(os.path.join(root, "data", "inventaria.db"))) as c:
        return c.execute("SELECT id, dados FROM itens ORDER BY ordem").fetchall()


def no_daily_copy(root: str):
    """Tira a cópia do dia do banco, que o app faz ao ligar e que salvaria os dados."""
    for n in os.listdir(os.path.join(root, "data")):
        if n.startswith("inventaria-copia.db"):
            os.unlink(os.path.join(root, "data", n))


# ---------------------------------------------------------------------------- servidor em processo à parte

TIMEZONE = "America/Sao_Paulo"  # o fuso do servidor dos testes (no GitHub, o TZ do tests/run.sh)


def tz_do_c(tz: str) -> str:
    """O fuso no jeito que o relógio do C lê. No Linux (e no Home Assistant), TZ=America/Sao_Paulo vale como é. No Windows, o C não conhece esse nome
    e conta em UTC: o servidor dos testes (o datetime.now, o usage_day e o now_iso do server.py) ficava 3 h adiante do teste e do Chromium e,
    depois das 21h, já estava no dia seguinte. Lá vai a diferença de agora para o UTC no formato do C (LOC3 é UTC-3; LOC-5:30, UTC+5:30); um TZ
    que não é nome de fuso fica como está."""
    if os.name != "nt":
        return tz
    try:
        off = datetime.now(ZoneInfo(tz)).utcoffset()
    except (KeyError, ValueError, OSError):
        return tz
    m = -round(off.total_seconds() / 60)
    h, mm = divmod(abs(m), 60)
    return f"LOC{'-' if m < 0 else ''}{h}" + (f":{mm:02d}" if mm else "")


class AppServer:
    """O server.py de verdade num processo, com uma pasta de dados nova.

    seed=True começa com a casa de teste; seed=False, vazio (a tela de boas-vindas).
    dev=True aceita qualquer endereço (como o modo dev); dev=False só aceita o do Supervisor (INV_ALLOW).
    """

    def __init__(self, env: dict | None = None, seed: bool = True, dev: bool = True, mock_ai: bool = False, ha: FakeHA | None = None,
                 port: int | None = None, root: str | None = None):
        self.root = root or tempfile.mkdtemp(prefix="inventaria-")
        for d in ("data", "share", "media", "empty-seed"):
            os.makedirs(os.path.join(self.root, d), exist_ok=True)
        self.port = port or free_port()
        self.base = f"http://127.0.0.1:{self.port}/"
        e = dict(os.environ)
        for k in ("SUPERVISOR_TOKEN", "HASSIO_TOKEN", "INV_AI_MOCK", "INV_DEV", "INV_ALLOW", "INV_HA_API", "INV_HA_WS", "INV_MOCK_SEARCH", "INV_WEB_ALLOW_LOCAL"):
            e.pop(k, None)
        e.setdefault("INV_HOJE", "2026-11-04")  # as novidades de exemplo são de 2026: os testes não envelhecem
        e.setdefault("TABELAS_URL", "http://127.0.0.1:9/tables")  # a tabela dos limites fica na que vem com o módulo
        e.setdefault("INV_BACKUP_ESPERA", "86400")  # O Criar backup sozinho não aparece no meio de um teste
        e.update({
            "INV_PORT": str(self.port), "INV_DATA": self.path("data"), "INV_SHARE": self.path("share"), "INV_MEDIA": self.path("media"),
            "INV_SEED": FIXTURE if seed else self.path("empty-seed"), "INV_WEB": WEB, "PYTHONUNBUFFERED": "1", "TZ": e.get("TZ") or TIMEZONE,
        })
        if dev:
            e["INV_DEV"] = "1"
        if mock_ai:
            e["INV_AI_MOCK"] = "1"
        if ha:
            e.update(ha.env())
        e.update(env or {})
        # self.tz: o fuso em que o servidor conta o dia (o dia de hoje dos testes: self.hoje); no Windows, no jeito do C
        self.tz = e["TZ"]
        e["TZ"] = tz_do_c(self.tz)
        self.env = e
        self.log = open(self.path("server.log"), "w")
        # no Windows, num grupo de processos próprio: o stop manda o CTRL_BREAK, que o servidor recebe como sinal (o terminate lá não roda o atexit
        # nem o SIGTERM, e a cobertura do servidor se perdia)
        group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {}
        # numa medida de cobertura, o servidor liga por dentro do medidor: sem isso, o que ele roda neste processo não contava
        meter = [os.path.join(APP, "..", "..", "..", "tools", "coverage.py"), "--child"] if e.get("COVERAGE_CHILD") else []
        self.proc = subprocess.Popen([sys.executable, *meter, os.path.join(APP, "server.py")], env=e, stdout=self.log, stderr=subprocess.STDOUT, **group)
        self.wait()

    def path(self, *p) -> str:
        return os.path.join(self.root, *p)

    def today(self, before: float = 0) -> str:
        """O dia de hoje no relógio do servidor (o usage_day e o datetime.now do server.py contam no fuso do TZ dele); antes: segundos antes de
        agora."""
        return datetime.fromtimestamp(time.time() - before, ZoneInfo(self.tz)).strftime("%Y-%m-%d")

    def connection(self, timeout=15.0) -> dict:
        """O share/inventario/integracao.json. O servidor já responde quando ele sai, noutra linha do programa: espera o arquivo."""
        file, end = self.path("share", "integracao.json"), time.time() + timeout
        while not os.path.exists(file) and time.time() < end:
            time.sleep(0.05)
        with open(file, encoding="utf-8") as f:
            return json.load(f)

    def wait(self, timeout=15.0):
        end = time.time() + timeout
        while time.time() < end:
            if self.proc.poll() is not None:
                raise RuntimeError("o servidor parou:\n" + Path(self.path("server.log")).read_text()[-3000:])
            try:
                with urllib.request.urlopen(self.base + "api/health", timeout=1) as r:
                    if r.status in (200, 403):
                        return
            except urllib.error.HTTPError as err:
                if err.code == 403:
                    return
            except OSError:
                pass  # a porta ainda não abriu: tenta de novo
            time.sleep(0.1)
        raise RuntimeError("o servidor não respondeu")

    def request(self, method: str, path: str, body=None, raw: bytes | None = None, headers: dict | None = None, timeout=30):
        """(status, cabeçalhos, resposta): a resposta vem em JSON quando é JSON, senão em bytes."""
        h = dict(headers or {})
        data = raw
        if body is not None:
            data = json.dumps(body).encode()
            h.setdefault("Content-Type", "application/json")
        req = urllib.request.Request(self.base + path.lstrip("/"), data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                status, hdrs, out = r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as err:
            status, hdrs, out = err.code, dict(err.headers), err.read()
        if "json" in (hdrs.get("Content-Type") or ""):
            out = json.loads(out or b"null")
        return status, hdrs, out

    def get(self, path, **kw):
        return self.request("GET", path, **kw)

    def post(self, path, body=None, **kw):
        return self.request("POST", path, body if body is not None or "raw" in kw else {}, **kw)

    def put(self, path, body=None, **kw):
        return self.request("PUT", path, body if body is not None else {}, **kw)

    def delete(self, path, **kw):
        return self.request("DELETE", path, **kw)

    def ok(self, method, path, body=None, expect=(200, 201, 202), **kw):
        st, _, out = self.request(method, path, body, **kw)
        if st not in expect:
            raise AssertionError(f"{method} {path}: {st} {out}")
        return out

    def data(self) -> dict:
        return self.ok("GET", "api/data")

    def stored(self) -> dict:
        return self.kept("inventario")

    def kept(self, doc: str) -> dict:
        """Um documento do banco do app (os nomes estão no DOCS do server.py); FileNotFoundError: ele não guardou."""
        return bank_of(self.path("data")).read(doc)

    def stash(self, doc: str, d: dict) -> None:
        bank_of(self.path("data")).write(doc, d)

    def logtext(self) -> str:
        self.log.flush()
        with open(self.path("server.log"), encoding="utf-8", errors="replace") as f:
            return f.read()

    def stop(self, clean=True):
        if self.proc.poll() is None and os.name == "nt":
            with contextlib.suppress(OSError, subprocess.TimeoutExpired):
                os.kill(self.proc.pid, signal.CTRL_BREAK_EVENT)
                self.proc.wait(5)
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.log.close()
        if clean:
            delete_folder(self.root)


# ---------------------------------------------------------------------------- site de lojas de mentira (fotos da internet)

class FakeSite:
    """Serve tests/fixtures/site numa porta livre: páginas de produto com og:image, JSON-LD, redirecionamento e gzip."""

    def __init__(self):
        import gzip
        import threading
        from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

        class H(SimpleHTTPRequestHandler):
            def __init__(self, *a, **k):
                super().__init__(*a, directory=SITE, **k)

            def log_message(self, *a):
                pass

            def do_GET(self):
                if self.path == "/produto-c.html":
                    self.send_response(302)
                    self.send_header("Location", "/product-c2.html")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return None
                if self.path == "/product-d.html":
                    with open(os.path.join(SITE, "product-d.html"), "rb") as f:
                        body = gzip.compress(f.read())
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Encoding", "gzip")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return None
                return super().do_GET()

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}/"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def search_answer(site: FakeSite, product=True, extra_pages=True) -> dict:
    """A resposta que uma IA com busca na web daria para a cafeteira do site de mentira."""
    pages = [{"url": site.base + "product-a.html", "titulo": "Loja A"}, {"url": site.base + "product-b.html"}]
    if extra_pages:
        pages += [{"url": site.base + "produto-c.html"}, {"url": site.base + "product-d.html"}, {"url": site.base + "small.html"},
                  {"url": site.base + "no_photo.html"}, {"url": site.base + "nao-existe.html"}, {"url": "javascript:alert(1)"}]
    out = {"paginas": pages, "imagens": [site.base + "img/e.jpg", site.base + "img/not-image.txt"]}
    if product:
        out["produto"] = {"nome": "Cafeteira Espresso Exemplo CX-20", "detalhes": "Cafeteira espresso de 15 bar, inox, reservatório de 1,2 L.",
                          "categoria": "cozinha", "valor": "450,00"}
    return out
