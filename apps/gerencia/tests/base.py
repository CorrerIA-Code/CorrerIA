"""Ajuda dos testes: o caminho do app e dados de exemplo (nada real)."""
import atexit
import os
import re
import shutil
import signal
import sys
import tempfile
from pathlib import Path

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(RAIZ, "app")


def screen_source():
    """A tela como foi escrita (as partes da web/, na ordem do main.js, sem os import), para o teste que lê o código: o app.js é montado pelo esbuild,
    com outras aspas e outros nomes."""
    web = Path(RAIZ, "web")
    parts = re.findall(r'^import "\./(.+?)";$', (web / "main.js").read_text(encoding="utf-8"), re.M)
    text = "".join((web / part).read_text(encoding="utf-8") for part in parts)
    return re.sub(r"^import [^\n]*;\n|^export (?=const |let |function |async function )", "", text, flags=re.M)

if APP not in sys.path:
    sys.path.insert(0, APP)

from tests.fakes import ServidorFalso, ler_pdf, porta_fechada  # noqa: E402

_ = ServidorFalso, ler_pdf, porta_fechada  # os testes pegam daqui

INDICES = {"cdi": 13.65, "selic": 13.75, "ipca": 4.5, "tr": 0.1}


_TEMPS = []  # as pastas de pasta_temp, apagadas no fim do processo
_SERVIDORES = []  # os Servidor de pé: parados antes (no Windows, um arquivo aberto não sai)


def pasta_temp(teste=None):
    """Uma pasta temporária: com o teste, sai no fim dele; sem, no fim do processo, mesmo com falha."""
    p = tempfile.mkdtemp(prefix="gerencia-teste-")
    if teste is not None:
        teste.addCleanup(shutil.rmtree, p, True)
    else:
        _TEMPS.append(p)
    return p


def iniciar_playwright():
    """sync_playwright.start com a pasta temporária do Playwright e do Chromium (o perfil, os artifacts) numa pasta_temp: some no fim do processo
    mesmo se o navegador não fechar direito (antes ficavam na pasta Temp)."""
    from playwright.sync_api import sync_playwright
    pasta = pasta_temp()
    antes = {k: os.environ.get(k) for k in ("TMP", "TEMP", "TMPDIR")}
    os.environ.update({k: pasta for k in antes})
    try:
        return sync_playwright().start()  # o driver leva o ambiente de agora; o Python continua com a pasta de antes
    finally:
        for k, v in antes.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


@atexit.register
def _apagar_temps():
    for s in _SERVIDORES:
        if s.proc.poll() is None:
            s.parar()
        elif not s.log.closed:
            s.log.close()
    for p in _TEMPS:
        shutil.rmtree(p, ignore_errors=True)


import json


def lugares_pdf(dados):
    """Onde fica cada texto de um PDF feito pelo pdf.py, página por página: [(x, y, tamanho, texto)], o y contado do alto da folha."""
    import re
    import zlib
    altura = float(re.search(rb"/MediaBox \[0 0 [\d.]+ ([\d.]+)\]", dados).group(1))
    paginas = []
    for m in re.finditer(rb"/Length (\d+) /Filter /FlateDecode >>\nstream\n", dados):
        ops = zlib.decompress(dados[m.end():m.end() + int(m.group(1))])
        paginas.append([(float(x), altura - float(y), float(tam), re.sub(rb"\\(.)", rb"\1", t).decode("cp1252"))
                        for tam, x, y, t in re.findall(rb"BT /F\d ([\d.]+) Tf [^(]*? ([-\d.]+) ([-\d.]+) Td \(((?:\\.|[^\\)])*)\) Tj", ops)])
    return paginas


def esvaziar(pasta):
    """Tira o banco e o arquivo dos dados de uma pasta, e o server.py deste processo esquece o que lembrava deles."""
    for nome in ("gerencia.db", "gerencia.db-journal", "gerencia-copia.db", "gerencia.json"):
        if os.path.exists(os.path.join(pasta, nome)):
            os.remove(os.path.join(pasta, nome))
    s = sys.modules.get("server")
    if s and hasattr(s, "BANCO") and os.path.abspath(s.DATA_DIR) == os.path.abspath(pasta):
        s.BANCO.esquecer()


def banco_de(pasta):
    """O banco de um Servidor, aberto pelo teste, como o app abre."""
    s = importar_servidor() if "server" not in sys.modules else sys.modules["server"]
    return s.database.Banco(pasta, "gerencia", s.DOCS, s.VISOES, s.VERSAO, lambda *a: None)


def casa_que_ja_usava(pasta):
    """Numa casa nova (sem o gerencia.json) o que vai além do básico começa desligado; os testes começam como uma casa que já usava, com o arquivo
    vazio, para valerem os ajustes de sempre (Servidor(env={"CASA_NOVA": "1"}) não). O servidor passa o arquivo para o banco quando abre."""
    esvaziar(pasta)
    with open(os.path.join(pasta, "gerencia.json"), "w", encoding="utf-8") as f:
        f.write("{}")


# onde moram as funções do servidor: os testes usam tudo pelo nome server (o facade.py)
SERVER_MODULES = """assistant.analysis assistant.benefits assistant.definitions_gerencia assistant.email_bills assistant.energy assistant.entries assistant.fixed assistant.hours assistant.investments assistant.registers assistant.values_gerencia ai.conversation ai.prompts ai.reading ai.requests_gerencia ai.speech ai.tools ai.usage ai.whatsapp data.backup data.exports shared.safe_files data.house
data.imports data.store data.tables helpers.pdf_passwords integrations.apps integrations.bill_emails integrations.card_purchases
integrations.central_bank integrations.energy integrations.fund_quotas integrations.home_assistant integrations.open_finance integrations.quotes integrations.sensors integrations.unread_purchases data.bank_notices
reports.charts reports.common reports.opportunities reports.wealth services.benefits services.card_limit services.due_dates
services.investment_offers services.promotions services.savings_tips services.work_hours settings shared.usage_days shared.app_link shared.http_app"""


def importar_servidor():
    """Importa o server.py com as pastas num lugar temporário, a IA e a fala simuladas (nada do Home Assistant)."""
    raiz = pasta_temp()
    for k, sub in (("GERENCIA_DATA", "data"), ("GERENCIA_SHARE", "share"), ("GERENCIA_MEDIA", "media")):
        os.environ[k] = os.path.join(raiz, sub)
        os.makedirs(os.environ[k], exist_ok=True)
    casa_que_ja_usava(os.environ["GERENCIA_DATA"])
    os.environ["GERENCIA_INVENTARIO"] = os.path.join(raiz, "inventario-nao-existe.json")
    os.environ["GERENCIA_CRONOLOGIA"] = os.path.join(raiz, "cronologia-nao-existe.json")  # As cores das pessoas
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
    import server
    from tests import facade
    return facade.install(server, SERVER_MODULES)


import subprocess
import time as _time
import urllib.error
import urllib.request


class Servidor:
    """O server.py de verdade num processo, numa porta livre, com pastas temporárias e a IA e a fala simuladas."""

    def __init__(self, env=None):
        self.raiz = pasta_temp()
        self.dirs = {k: os.path.join(self.raiz, k) for k in ("data", "share", "media")}
        for p in self.dirs.values():
            os.makedirs(p, exist_ok=True)
        if not (env or {}).get("CASA_NOVA"):
            casa_que_ja_usava(self.dirs["data"])
        self.porta = porta_fechada()
        e = dict(os.environ)
        for k in ("SUPERVISOR_TOKEN", "HASSIO_TOKEN", "GERENCIA_FONTES_MOCK"):
            e.pop(k, None)
        e.update({"GERENCIA_DEV": "1", "GERENCIA_IA_MOCK": "1", "GERENCIA_PORTA": str(self.porta), "GERENCIA_DATA": self.dirs["data"],
                  "GERENCIA_SHARE": self.dirs["share"], "GERENCIA_MEDIA": self.dirs["media"], "GERENCIA_DOLAR": "5.0",
                  "GERENCIA_INVENTARIO": os.path.join(self.raiz, "inventario.json"), "GERENCIA_URL_INTERNA": f"http://127.0.0.1:{self.porta}",
                  "GERENCIA_CRONOLOGIA": os.path.join(self.raiz, "cronologia.json"),  # As cores das pessoas (a CronologIA)
                  # o Banco Central fica num endereço que não responde: os índices são os de partida
                  "GERENCIA_BCB": "http://127.0.0.1:9/serie/{s}",
                  # o Tesouro Direto também: os testes que precisam dele passam o endereço de um servidor de mentira
                  "GERENCIA_TESOURO": "http://127.0.0.1:9/tesouro.csv", "GERENCIA_TESOURO_DADOS": "http://127.0.0.1:9/dados.csv",
                  "GERENCIA_PROMOS_BASE": "http://127.0.0.1:9/promo/",  # E as páginas das assinaturas
                  "GERENCIA_ANEEL": "http://127.0.0.1:9/aneel", "GERENCIA_PLUGGY": "http://127.0.0.1:9/pluggy", "GERENCIA_PTAX": "http://127.0.0.1:9/ptax", "GERENCIA_BRASILAPI": "http://127.0.0.1:9/brasilapi",
                  "TABELAS_URL": "http://127.0.0.1:9/tables",  # E a tabela do imposto dos investimentos
                  "GERENCIA_BRAPI": "http://127.0.0.1:9/brapi"})  # E as cotações da B3
        e.update(env or {})
        self.log = open(os.path.join(self.raiz, "server.log"), "w")
        cmd = [sys.executable, "-u", os.path.join(APP, "server.py")]
        if os.environ.get("COVERAGE_CHILD"):  # tools/coverage.py: conta as linhas deste processo também
            cmd[2:2] = [os.path.join(RAIZ, "..", "..", "tools", "coverage.py"), "--child"]
        # no Windows, o terminate não dá ao filho a chance de gravar: com a medida, ele ganha um grupo e o Ctrl+Break (SIGBREAK)
        grupo = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.environ.get("COVERAGE_CHILD") else 0
        self.proc = subprocess.Popen(cmd, env=e, stdout=self.log, stderr=subprocess.STDOUT, cwd=APP, creationflags=grupo)
        _SERVIDORES.append(self)
        self.url = f"http://127.0.0.1:{self.porta}"
        for _ in range(100):
            try:
                urllib.request.urlopen(self.url + "/api/rev", timeout=1)
                return
            except (urllib.error.URLError, ConnectionError, OSError):
                _time.sleep(0.05)
        raise RuntimeError("o servidor não subiu: " + Path(self.log.name).read_text())

    def pedir(self, metodo, caminho, corpo=None, cabecalhos=None, cru=False):
        """(status, cabeçalhos, corpo): corpo em JSON quando a resposta é JSON, senão bytes."""
        dados = corpo if isinstance(corpo, (bytes, type(None))) else json.dumps(corpo).encode()
        req = urllib.request.Request(self.url + caminho, data=dados, method=metodo, headers=dict({"Content-Type": "application/json"}, **(cabecalhos or {})))
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                status, cab, b = r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            status, cab, b = e.code, dict(e.headers), e.read()
        if not cru and "json" in cab.get("Content-Type", ""):
            b = json.loads(b or b"null")
        return status, cab, b

    def get(self, caminho, **kw):
        return self.pedir("GET", caminho, **kw)

    def post(self, caminho, corpo=None, **kw):
        return self.pedir("POST", caminho, corpo if corpo is not None else {}, **kw)

    def put(self, caminho, corpo, **kw):
        return self.pedir("PUT", caminho, corpo, **kw)

    def parar(self):
        if os.environ.get("COVERAGE_CHILD") and hasattr(signal, "CTRL_BREAK_EVENT"):
            os.kill(self.proc.pid, signal.CTRL_BREAK_EVENT)  # o tools/coverage.py grava as linhas no SIGBREAK
        else:
            self.proc.terminate()
        try:
            self.proc.wait(5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        self.log.close()
