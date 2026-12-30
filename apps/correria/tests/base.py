"""Ajuda dos testes do CorrerIA: o caminho do app, pastas temporárias, um servidor HTTP de mentira (a Meta e os apps
da família) e o servidor do CorrerIA com tudo em pastas temporárias. Pessoas e números inventados (Ana, Beto)."""
import atexit
import contextlib
import copy
import importlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import types
import time
from unittest import mock

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(RAIZ, "app")
if APP not in sys.path:
    sys.path.insert(0, APP)

from tests import facade  # noqa: E402

from tests import fakes  # noqa: E402
# Nenhum teste fala com o Google, a Anthropic, a OpenAI nem o OpenRouter de verdade, nem o que esquece de pôr os de mentira (o main lê a lista de modelos sozinho):
# sem eles, todos ficam num endereço que não responde
os.environ["CORRERIA_GEMINI_API"] = os.environ["CORRERIA_CLAUDE_API"] = os.environ["CORRERIA_OPENAI_API"] = os.environ["CORRERIA_OPENROUTER_API"] = os.environ["CORRERIA_MODELS_DEV"] = "http://127.0.0.1:9"
os.environ["TABELAS_URL"] = "http://127.0.0.1:9/tables"  # e a tabela dos preços fica na que vem com o app

ANA = "5511987650001"     # com o 9 do celular
ANA_WA = "551187650001"   # como o WhatsApp manda (sem o 9)
BETO = "5521912340002"


# Quem administra o Home Assistant de mentira (a resposta do config/auth/list): a Ana; o Beto, não
CASA_ADM = [{"id": "u-ana", "is_owner": True, "group_ids": ["system-admin"]}, {"id": "u-beto", "is_owner": False, "group_ids": ["system-users"]}]


def with_official_prices(models=None, read=None):
    """A tabela oficial dos preços com estes modelos a mais, {id: (entrada, saída)}; read: o dia em que o robô leu as três páginas (longe, o models.dev passa na frente)."""
    from ai import official_prices
    table = copy.deepcopy(official_prices.current())
    for model, (entry, out) in (models or {}).items():
        table["modelos"][model] = [{"desde": "2026-01-01", "entrada": entry, "saida": out, "cache_lido": None, "cache_gravado": None}]
    for company in table["empresas"].values() if read else ():
        company["lido"] = read
    return mock.patch.object(official_prices, "_table", table)


def screen_source():
    """A tela como foi escrita: as partes da web/, na ordem do main.js, sem os import e os export. O app.js é montado, com outras aspas e outros nomes."""
    web = os.path.join(RAIZ, "web")

    def read(name):
        with open(os.path.join(web, *name.split("/")), encoding="utf-8") as f:
            return f.read()
    parts = re.findall(r'^import "\./(.+?)";', read("main.js"), re.M)
    return "".join(re.sub(r"^import [^\n]*;\n|^export (?=const |let |function |async function )", "", read(p), flags=re.M) for p in parts)


def without_comments(markup):
    """O HTML sem os comentários, que o Lit deixa no lugar de cada pedaço."""
    return re.sub(r"<!--.*?-->", "", markup, flags=re.S)


def pelo_painel(servidor):
    """Como na casa, sem o modo de desenvolvimento: o pedido do teste, que sai do 127.0.0.1, conta como vindo do painel do Home Assistant."""
    return mock.patch.multiple(servidor, DEV=False, PERMITIDOS={"127.0.0.1"})


def diz_quem_administra(teste, servidor, usuarios=None):
    """O Home Assistant de mentira responde quem administra a casa (CASA_ADM) ou, com um erro em usuarios, não responde."""
    def comando(url, token, cmd, timeout=10):
        assert cmd == {"type": "config/auth/list"}, cmd
        if isinstance(usuarios, Exception):
            raise usuarios
        return CASA_ADM if usuarios is None else usuarios
    p = mock.patch.object(servidor.ws_ha, "perguntar", comando)
    p.start()
    teste.addCleanup(p.stop)


_PASTAS = []  # as pastas sem um teste dono: saem no fim dos testes


def apagar_pasta(pasta, prazo=5.0):
    """Apaga a pasta. No Windows, um arquivo que um servidor do teste acabou de fechar pode ficar ocupado um instante
    (WinError 32): tenta de novo até ela sumir, no máximo `prazo` segundos."""
    fim = time.monotonic() + prazo
    while True:
        shutil.rmtree(pasta, ignore_errors=True)
        if not os.path.exists(pasta) or time.monotonic() > fim:
            return
        time.sleep(0.05)


def troca_insistente():
    """Para os testes de pedidos ao mesmo tempo: no Windows, trocar um arquivo que outro pedido está lendo dá «acesso negado» (WinError
    5), e aqui a troca tenta de novo até ele soltar. No add-on (Linux), quem lê não segura ninguém."""
    trocar = os.replace

    def insiste(de, para):
        fim = time.monotonic() + 5
        while True:
            try:
                return trocar(de, para)
            except PermissionError:
                if time.monotonic() > fim:
                    raise
                time.sleep(0.005)
    return mock.patch.object(os, "replace", insiste)


def remover(arquivo, prazo=5.0):
    """Apaga o arquivo, se existe. No Windows, um arquivo que uma linha de fundo do servidor ainda tem aberto (a resposta de um teste anterior
    gravando a conversa, os sensores lendo a configuração) não sai na hora (WinError 32): tenta de novo até sair, no máximo `prazo` segundos. O
    que mora no banco sai de lá, e o banco que não abre sai inteiro."""
    s = sys.modules.get("server")
    if s and s._doc(arquivo):
        try:
            return s._tirar_dado(arquivo)
        except (OSError, ValueError):
            s.BANCO.esquecer()
            arquivo = s.BANCO.arquivo
    fim = time.monotonic() + prazo
    while True:
        try:
            os.remove(arquivo)
            return None
        except FileNotFoundError:
            return None
        except PermissionError:
            if time.monotonic() > fim:
                raise
            time.sleep(0.02)


def _banco(s):
    return contextlib.closing(sqlite3.connect(s.BANCO.arquivo, isolation_level=None))


def lido(arquivo):
    with open(arquivo, encoding="utf-8") as f:
        return f.read()


def bruto(s, nome):
    """O que está guardado no lugar deste arquivo, sem passar pelo app: os bytes dele ou, no banco, as linhas dele."""
    doc = s.DO_BANCO.get(nome)
    if not doc:
        with open(os.path.join(s.DATA_DIR, nome), "rb") as f:
            return f.read()
    with _banco(s) as c:
        linhas = c.execute("SELECT chave, ordem, dados FROM geral WHERE doc = ? ORDER BY chave", (doc,)).fetchall()
        return repr([linhas] + [c.execute(f"SELECT id, ordem, dados FROM {t} ORDER BY id").fetchall() for t in s.BANCO._tabelas(s.DOCS[doc]).values()]).encode()


def estragar(s, nome, corte=0.5):
    """O arquivo cortado (0: vazio); no banco, uma linha cortada do documento. Devolve o bruto dele depois."""
    doc = s.DO_BANCO.get(nome)
    if doc:
        with _banco(s) as c:
            c.execute("INSERT OR REPLACE INTO geral VALUES (?, 'cortado', 99, '{\"tela')", (doc,))
    else:
        b = bruto(s, nome)
        with open(os.path.join(s.DATA_DIR, nome), "wb") as f:
            f.write(b[:int(len(b) * corte)])
    return bruto(s, nome)


def ruins(s, nome):
    """As cópias do que estragou, ao lado: as do arquivo ou as do banco."""
    comeco = ("correria.db" if nome in s.DO_BANCO else nome) + ".ruim-"
    return sorted(a for a in os.listdir(s.DATA_DIR) if a.startswith(comeco))


def esperar_quadro(pg, url, ms=10000):
    """O frame da página cujo endereço passa em url (uma função), esperando ele aparecer: o iframe entra na página antes de
    o endereço dele carregar, e com a suíte inteira o pg.frame(url=...) logo depois às vezes vinha None."""
    fim = time.monotonic() + ms / 1000
    while True:
        f = pg.frame(url=url)
        if f is not None:
            return f
        if time.monotonic() > fim:
            raise AssertionError(f"o quadro não apareceu em {ms} ms: {[x.url for x in pg.frames]}")
        pg.wait_for_timeout(50)


def no_site(pg, aparelhos=False, base="site"):
    """A tela como a página do site do CorrerIA a abre (`site-apps.js`): a base nele e o Home Assistant só com os aparelhos, ou nem isso."""
    pg.evaluate("([a, b]) => { window.parent = { correriaSite: { base: b, aparelhos: a, apps: [], pessoa: 'Ana', conta: '#' } }; CORRERIA_TESTE.render(); }", [aparelhos, base])


def pasta_temp(teste=None):
    """Uma pasta temporária nova. Com o teste, sai no fim dele (addCleanup), também quando ele falha; sem, no fim dos
    testes. Nada fica na pasta Temp."""
    pasta = tempfile.mkdtemp(prefix="correria-teste-")
    if teste is not None:
        teste.addCleanup(apagar_pasta, pasta)
    else:
        _PASTAS.append(pasta)
    return pasta


@atexit.register
def _apagar_pastas():
    for pasta in _PASTAS:
        apagar_pasta(pasta, prazo=2.0)


porta_livre = fakes.porta_fechada


class ServidorFalso(fakes.ServidorFalso):
    """O corpo dos pedidos já em JSON, e o «não achei» no formato da Meta e do Google."""
    JSON = True
    NADA = {"error": {"message": "não achei"}}


class MetaFalsa(ServidorFalso):
    """A Graph API da Meta: guarda o que o CorrerIA mandou (mensagens e "lida")."""
    NUMERO_ID = "109876543210"

    def __init__(self):
        super().__init__()
        self.rotas[f"/{self.NUMERO_ID}/messages"] = lambda h, c: (200, {"messaging_product": "whatsapp", "messages": [{"id": "wamid.resp"}]})
        self.rotas[f"/{self.NUMERO_ID}"] = (200, {"display_phone_number": "+55 11 4000-0000", "verified_name": "CorrerIA Code", "id": self.NUMERO_ID})

    def textos(self):
        """O texto de cada mensagem mandada (também o corpo das com botões), na ordem."""
        return [(c["to"], c["text"]["body"] if c.get("type") == "text" else c["interactive"]["body"]["text"])
                for m, p, h, c in self.pedidos if isinstance(c, dict) and c.get("type") in ("text", "interactive")]

    def botoes(self):
        """Os botões de cada mensagem com botões: [[(id, título)]]."""
        return [[(b["reply"]["id"], b["reply"]["title"]) for b in c["interactive"]["action"]["buttons"]]
                for m, p, h, c in self.pedidos if isinstance(c, dict) and c.get("type") == "interactive"]

    def lidas(self):
        return [c for m, p, h, c in self.pedidos if isinstance(c, dict) and c.get("status") == "read"]


def certificado(pasta):
    """Um certificado próprio (como o do Duck DNS, mas sem valer na internet) em pasta/fullchain.pem e privkey.pem."""
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=localhost",
                    "-keyout", os.path.join(pasta, "privkey.pem"), "-out", os.path.join(pasta, "fullchain.pem")],
                   check=True, capture_output=True)


# onde moram as funções do servidor: os testes usam tudo pelo nome server (o facade.py)
SERVER_MODULES = """ai.answer ai.app_tools ai.home_ai ai.mcp_server ai.memory ai.providers ai.round_tools ai.screen_chat board.apps board.catalog board.energy board.feeds board.flights board.house board.lines board.now board.pages board.photos board.preview board.screen board.settings board.states
context data.backup data.store
integrations.alexa_devices integrations.browser_bridge integrations.calendars integrations.home_assistant integrations.notebooks
integrations.outside_mcp integrations.receipts integrations.sensors integrations.spotify_player integrations.whatsapp_account integrations.youtube_player
services.access services.arrivals services.coding services.config services.from_phone services.government_emails
services.home_alerts services.house_search services.incoming services.messages services.notices services.parcel_tracking services.parcels services.public_door
services.round_steps services.scam_check services.state services.voice settings shared.app_link shared.http_app"""


def importar_servidor(**env):
    """O server.py com as pastas temporárias (uma vez por processo; os testes mudam as variáveis do módulo)."""
    if "server" in sys.modules:
        return sys.modules["server"]
    base = pasta_temp()
    for k, sub in (("CORRERIA_DATA", "data"), ("CORRERIA_SHARE", "share"), ("CORRERIA_SSL", "ssl")):
        os.environ[k] = os.path.join(base, sub)
        os.makedirs(os.environ[k], exist_ok=True)
    os.environ.setdefault("CORRERIA_DEV", "1")
    os.environ.setdefault("CORRERIA_LOG_HTTP", "0")
    os.environ.setdefault("CORRERIA_ALBUM_SEG", "0")  # Sem esperar o álbum do WhatsApp (o teste dele liga)
    os.environ.pop("SUPERVISOR_TOKEN", None)
    os.environ.update(env)
    s = facade.install(importlib.import_module("server"), SERVER_MODULES)
    s.ESPACO_DE_VERDADE, s.espaco_livre = s.espaco_livre, lambda: 10 ** 12  # Nenhum teste depende do disco deste computador
    return s


FERRAMENTAS_FALSAS = [
    {"nome": "resumo", "titulo": "Resumo", "descricao": "O que tem hoje.", "entrada": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
     "grava": False, "apaga": False},
    {"nome": "lancar", "titulo": "Lançar gasto", "descricao": "Lança um gasto.",
     "entrada": {"type": "object", "properties": {"descricao": {"type": "string"}, "valor": {"type": "number"}}, "required": ["descricao", "valor"],
                 "additionalProperties": False}, "grava": True, "apaga": False},
    {"nome": "apagar", "titulo": "Apagar", "descricao": "Apaga um gasto.", "entrada": {"type": "object", "properties": {"id": {"type": "string"}}},
     "grava": True, "apaga": True},
]


class AppFalso(ServidorFalso):
    """Um app da família com o contrato das ferramentas (GET lista, POST chama). .feitos guarda os POST."""

    def __init__(self, nome="GerencIA", ferramentas=None, chave="chave-de-teste-" + "x" * 20):
        super().__init__()
        self.nome, self.chave, self.feitos = nome, chave, []
        lista = FERRAMENTAS_FALSAS if ferramentas is None else ferramentas

        def rota(h, c):
            if h.headers.get("Authorization") != f"Bearer {self.chave}":
                return 401, {"erro": "Chave inválida."}
            if h.command == "GET":
                return 200, {"instrucoes": f"{nome}: dicas.", "ferramentas": lista}
            self.feitos.append(c)
            if c["nome"] == "resumo":
                return 200, {"texto": f"Hoje no {nome}: 3 contas, R$ 120,00."}
            if c["nome"] == "lancar":
                if not c["argumentos"].get("valor"):
                    return 400, {"erro": "Falta o valor."}
                if c["argumentos"]["valor"] < 0:  # passa na entrada declarada e o app recusa
                    return 400, {"erro": "Categoria não encontrada: Feiras. As categorias: Mercado (c-mercado), Casa (c-casa)."}
                return 200, {"texto": f"Lançado: {c['argumentos'].get('descricao')} · R$ {c['argumentos']['valor']}. id: l1\nmais uma linha"}
            if c["nome"] == "apagar":
                return 200, {"texto": "Apagado."}
            if c["nome"] == "criar_tarefa":  # Como o ResolvIA, com o id no fim (para a IA)
                return 200, {"texto": f"Criada em {c['argumentos'].get('lista')}: {c['argumentos'].get('texto')}. id: todo.casa:t1"}
            if c["nome"] == "editar_tarefa":
                return 200, {"texto": "Tarefa mudada."}
            if c["nome"] == "cadastrar_por_foto":  # Como o InventarIA
                return 200, {"texto": f"Cadastrado pela foto: {len(c.get('anexos') or ([c['anexo']] if c.get('anexo') else []))} foto(s)."}
            return 404, {"erro": f"Ferramenta desconhecida: {c['nome']}."}
        self.rotas["/api/integracao/ferramentas"] = rota

    def publicar(self, share, app="gerencia", rota=None, recursos=None):
        os.makedirs(os.path.join(share, app), exist_ok=True)
        with open(os.path.join(share, app, "correria.json"), "w", encoding="utf-8") as f:
            json.dump({"app": app, "nome": self.nome, "assunto": "um assunto", "url": self.url, "chave": self.chave, "versao": "9.9.9",
                       "ferramentas": "/api/integracao/ferramentas", **({"rota": rota} if rota else {}),
                       **({"recursos": recursos} if recursos is not None else {})}, f)


def _quadro():
    """O quadro inteiro por um nome só (Q.limpar, Q.linhas_modelo), mesmo dividido em board/*."""
    importar_servidor()
    return facade.install(types.ModuleType("quadro"), " ".join(m for m in SERVER_MODULES.split() if m.startswith("board.")))


QUADRO = _quadro()
