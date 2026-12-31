"""Ajuda dos testes: o caminho do app e dados de exemplo (nada real)."""
import atexit
import os
import re
import shutil
import signal
import sys
import tempfile
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app")


def screen_source():
    """A tela como foi escrita (as partes da web/, na ordem do main.js, sem os import), para o teste que lê o código: o app.js é montado pelo esbuild,
    com outras aspas e outros nomes."""
    web = Path(ROOT, "web")
    parts = re.findall(r'^import "\./(.+?)";$', (web / "main.js").read_text(encoding="utf-8"), re.M)
    text = "".join((web / part).read_text(encoding="utf-8") for part in parts)
    return re.sub(r"^import [^\n]*;\n|^export (?=const |let |function |async function )", "", text, flags=re.M)

if APP not in sys.path:
    sys.path.insert(0, APP)

from tests.fakes import FakeServer, read_pdf, closed_port  # noqa: E402

_ = FakeServer, read_pdf, closed_port  # os testes pegam daqui

INDICES = {"cdi": 13.65, "selic": 13.75, "ipca": 4.5, "tr": 0.1}


_TEMPS = []  # as pastas de temp_folder, apagadas no fim do processo
_SERVERS = []  # os Servidor de pé: parados antes (no Windows, um arquivo aberto não sai)


def temp_folder(teste=None):
    """Uma pasta temporária: com o teste, sai no fim dele; sem, no fim do processo, mesmo com falha."""
    p = tempfile.mkdtemp(prefix="gerencia-teste-")
    if teste is not None:
        teste.addCleanup(shutil.rmtree, p, True)
    else:
        _TEMPS.append(p)
    return p


def start_playwright():
    """sync_playwright.start com a pasta temporária do Playwright e do Chromium (o perfil, os artifacts) numa temp_folder: some no fim do processo
    mesmo se o navegador não fechar direito (antes ficavam na pasta Temp)."""
    from playwright.sync_api import sync_playwright
    folder = temp_folder()
    before = {k: os.environ.get(k) for k in ("TMP", "TEMP", "TMPDIR")}
    os.environ.update({k: folder for k in before})
    try:
        return sync_playwright().start()  # o driver leva o ambiente de agora; o Python continua com a pasta de antes
    finally:
        for k, v in before.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


@atexit.register
def _delete_temps():
    for s in _SERVERS:
        if s.proc.poll() is None:
            s.stop()
        elif not s.log.closed:
            s.log.close()
    for p in _TEMPS:
        shutil.rmtree(p, ignore_errors=True)


import json


def pdf_places(data):
    """Onde fica cada texto de um PDF feito pelo pdf.py, página por página: [(x, y, tamanho, texto)], o y contado do alto da folha."""
    import zlib
    height = float(re.search(rb"/MediaBox \[0 0 [\d.]+ ([\d.]+)\]", data).group(1))
    pages = []
    for m in re.finditer(rb"/Length (\d+) /Filter /FlateDecode >>\nstream\n", data):
        ops = zlib.decompress(data[m.end():m.end() + int(m.group(1))])
        pages.append([(float(x), height - float(y), float(size), re.sub(rb"\\(.)", rb"\1", t).decode("cp1252"))
                        for size, x, y, t in re.findall(rb"BT /F\d ([\d.]+) Tf [^(]*? ([-\d.]+) ([-\d.]+) Td \(((?:\\.|[^\\)])*)\) Tj", ops)])
    return pages


def empty_out(folder):
    """Tira o banco e o arquivo dos dados de uma pasta, e o server.py deste processo esquece o que lembrava deles."""
    for name in ("gerencia.db", "gerencia.db-journal", "gerencia-copia.db", "gerencia.json"):
        if os.path.exists(os.path.join(folder, name)):
            os.remove(os.path.join(folder, name))
    s = sys.modules.get("server")
    if s and hasattr(s, "DATABASE") and os.path.abspath(s.DATA_DIR) == os.path.abspath(folder):
        s.DATABASE.forget()


def bank_of(folder):
    """O banco de um Servidor, aberto pelo teste, como o app abre."""
    s = import_server() if "server" not in sys.modules else sys.modules["server"]
    return s.database.Database(folder, "gerencia", s.DOCS, s.VIEW_MODES, s.VERSION, lambda *a: None)


def home_already_using(folder):
    """Numa casa nova (sem o gerencia.json) o que vai além do básico começa desligado; os testes começam como uma casa que já usava, com o arquivo
    vazio, para valerem os ajustes de sempre (Server(env={"CASA_NOVA": "1"}) não). O servidor passa o arquivo para o banco quando abre."""
    empty_out(folder)
    with open(os.path.join(folder, "gerencia.json"), "w", encoding="utf-8") as f:
        f.write("{}")


# onde moram as funções do servidor: os testes usam tudo pelo nome server (o facade.py)
SERVER_MODULES = """assistant.analysis assistant.benefits assistant.definitions_gerencia assistant.email_bills assistant.energy assistant.entries assistant.fixed assistant.hours assistant.investments assistant.registers assistant.values_gerencia ai.conversation ai.prompts ai.reading ai.requests_gerencia ai.speech ai.tools ai.usage ai.whatsapp data.backup data.exports shared.safe_files data.house
data.imports data.store data.tables helpers.pdf_passwords integrations.apps integrations.bill_emails integrations.card_purchases
integrations.central_bank integrations.energy integrations.fund_quotas integrations.home_assistant integrations.open_finance integrations.quotes integrations.sensors integrations.unread_purchases data.bank_notices
reports.charts reports.common reports.opportunities reports.wealth services.benefits services.card_limit services.due_dates
services.investment_offers services.pending_notices services.promotions services.savings_tips services.work_hours settings shared.usage_days shared.app_link shared.http_app"""


PREPARED = False


def prepare():
    """As pastas num lugar temporário, a IA e a fala simuladas (nada do Home Assistant), antes de qualquer peça do servidor abrir: ela lê isto uma vez só.
    Quem chama é o tests/__init__.py. Sem isso, o arquivo que abria uma peça direto deixava os da mesma parte com a casa de verdade."""
    global PREPARED
    if PREPARED:
        return
    PREPARED = True
    root = temp_folder()
    for k, sub in (("GERENCIA_DATA", "data"), ("GERENCIA_SHARE", "share"), ("GERENCIA_MEDIA", "media")):
        os.environ[k] = os.path.join(root, sub)
        os.makedirs(os.environ[k], exist_ok=True)
    home_already_using(os.environ["GERENCIA_DATA"])
    os.environ["GERENCIA_INVENTARIO"] = os.path.join(root, "inventario-nao-existe.json")
    os.environ["GERENCIA_CRONOLOGIA"] = os.path.join(root, "cronologia-nao-existe.json")  # As cores das pessoas
    os.environ["GERENCIA_IA_MOCK"] = "1"
    os.environ["GERENCIA_DEV"] = "1"
    # o Tesouro Direto (a tabela e os dados abertos) num endereço que não responde: nada sai para a internet
    os.environ.setdefault("GERENCIA_TESOURO", "http://127.0.0.1:9/tesouro.csv")
    os.environ.setdefault("GERENCIA_TESOURO_DADOS", "http://127.0.0.1:9/dados.csv")
    os.environ.setdefault("GERENCIA_PROMOS_BASE", "http://127.0.0.1:9/promo/")
    os.environ.setdefault("GERENCIA_PTAX", "http://127.0.0.1:9/ptax")
    os.environ.setdefault("GERENCIA_ANEEL", "http://127.0.0.1:9/aneel")  # E os preços da luz
    os.environ.setdefault("GERENCIA_PLUGGY", "http://127.0.0.1:9/pluggy")  # E o extrato dos bancos
    os.environ.setdefault("TABELAS_URL", "http://127.0.0.1:9/tables")  # E a tabela do imposto dos investimentos
    os.environ.setdefault("GERENCIA_BRASILAPI", "http://127.0.0.1:9/brasilapi")  # E os feriados e os bancos
    os.environ.pop("GERENCIA_ENERGIA_MOCK", None)
    os.environ.setdefault("GERENCIA_BRAPI", "http://127.0.0.1:9/brapi")  # As cotações da B3 também # 1.64.0: as páginas das assinaturas também
    for k in ("SUPERVISOR_TOKEN", "HASSIO_TOKEN"):
        os.environ.pop(k, None)


def import_server():
    """O server.py, com tudo o que os testes trocam nele (tests/facade.py)."""
    prepare()
    import server
    from tests import facade
    return facade.install(server, SERVER_MODULES)


import subprocess
import time as _time
import urllib.error
import urllib.request


class Server:
    """O server.py de verdade num processo, numa porta livre, com pastas temporárias e a IA e a fala simuladas."""

    def __init__(self, env=None):
        self.root = temp_folder()
        self.dirs = {k: os.path.join(self.root, k) for k in ("data", "share", "media")}
        for p in self.dirs.values():
            os.makedirs(p, exist_ok=True)
        if not (env or {}).get("CASA_NOVA"):
            home_already_using(self.dirs["data"])
        self.port = closed_port()
        e = dict(os.environ)
        for k in ("SUPERVISOR_TOKEN", "HASSIO_TOKEN", "GERENCIA_FONTES_MOCK"):
            e.pop(k, None)
        e.update({"GERENCIA_DEV": "1", "GERENCIA_IA_MOCK": "1", "GERENCIA_PORTA": str(self.port), "GERENCIA_DATA": self.dirs["data"],
                  "GERENCIA_SHARE": self.dirs["share"], "GERENCIA_MEDIA": self.dirs["media"], "GERENCIA_DOLAR": "5.0",
                  "GERENCIA_INVENTARIO": os.path.join(self.root, "inventario.json"), "GERENCIA_URL_INTERNA": f"http://127.0.0.1:{self.port}",
                  "GERENCIA_CRONOLOGIA": os.path.join(self.root, "cronologia.json"),  # As cores das pessoas (a CronologIA)
                  # o Banco Central fica num endereço que não responde: os índices são os de partida
                  "GERENCIA_BCB": "http://127.0.0.1:9/serie/{s}",
                  # o Tesouro Direto também: os testes que precisam dele passam o endereço de um servidor de mentira
                  "GERENCIA_TESOURO": "http://127.0.0.1:9/tesouro.csv", "GERENCIA_TESOURO_DADOS": "http://127.0.0.1:9/dados.csv",
                  "GERENCIA_PROMOS_BASE": "http://127.0.0.1:9/promo/",  # E as páginas das assinaturas
                  "GERENCIA_ANEEL": "http://127.0.0.1:9/aneel", "GERENCIA_PLUGGY": "http://127.0.0.1:9/pluggy", "GERENCIA_PTAX": "http://127.0.0.1:9/ptax", "GERENCIA_BRASILAPI": "http://127.0.0.1:9/brasilapi",
                  "TABELAS_URL": "http://127.0.0.1:9/tables",  # E a tabela do imposto dos investimentos
                  "GERENCIA_BRAPI": "http://127.0.0.1:9/brapi"})  # E as cotações da B3
        e.update(env or {})
        self.log = open(os.path.join(self.root, "server.log"), "w")
        cmd = [sys.executable, "-u", os.path.join(APP, "server.py")]
        if os.environ.get("COVERAGE_CHILD"):  # tools/coverage.py: conta as linhas deste processo também
            cmd[2:2] = [os.path.join(ROOT, "..", "..", "tools", "coverage.py"), "--child"]
        # no Windows, o terminate não dá ao filho a chance de gravar: com a medida, ele ganha um grupo e o Ctrl+Break (SIGBREAK)
        group = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.environ.get("COVERAGE_CHILD") else 0
        self.proc = subprocess.Popen(cmd, env=e, stdout=self.log, stderr=subprocess.STDOUT, cwd=APP, creationflags=group)
        _SERVERS.append(self)
        self.url = f"http://127.0.0.1:{self.port}"
        for _ in range(100):
            try:
                urllib.request.urlopen(self.url + "/api/rev", timeout=1)
                return
            except (urllib.error.URLError, ConnectionError, OSError):
                _time.sleep(0.05)
        raise RuntimeError("o servidor não subiu: " + Path(self.log.name).read_text())

    def ask_for(self, method, full_path, body=None, header_map=None, uncooked=False, timeout=30):
        """(status, cabeçalhos, corpo): corpo em JSON quando a resposta é JSON, senão bytes."""
        data = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode()
        req = urllib.request.Request(self.url + full_path, data=data, method=method, headers=dict({"Content-Type": "application/json"}, **(header_map or {})))
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                status, hdr, b = r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            status, hdr, b = e.code, dict(e.headers), e.read()
        if not uncooked and "json" in hdr.get("Content-Type", ""):
            b = json.loads(b or b"null")
        return status, hdr, b

    def get(self, full_path, **kw):
        return self.ask_for("GET", full_path, **kw)

    def post(self, full_path, body=None, **kw):
        return self.ask_for("POST", full_path, body if body is not None else {}, **kw)

    def put(self, full_path, body, **kw):
        return self.ask_for("PUT", full_path, body, **kw)

    def stop(self):
        if os.environ.get("COVERAGE_CHILD") and hasattr(signal, "CTRL_BREAK_EVENT"):
            os.kill(self.proc.pid, signal.CTRL_BREAK_EVENT)  # o tools/coverage.py grava as linhas no SIGBREAK
        else:
            self.proc.terminate()
        try:
            self.proc.wait(5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        self.log.close()
