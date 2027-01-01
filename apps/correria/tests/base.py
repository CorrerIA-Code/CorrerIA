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
import threading
import types
import time
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app")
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
HOME_ADM = [{"id": "u-ana", "is_owner": True, "group_ids": ["system-admin"]}, {"id": "u-beto", "is_owner": False, "group_ids": ["system-users"]}]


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
    web = os.path.join(ROOT, "web")

    def read(name):
        with open(os.path.join(web, *name.split("/")), encoding="utf-8") as f:
            return f.read()
    parts = re.findall(r'^import "\./(.+?)";', read("main.js"), re.M)
    return "".join(re.sub(r"^import [^\n]*;\n|^export (?=const |let |function |async function )", "", read(p), flags=re.M) for p in parts)


def without_comments(markup):
    """O HTML sem os comentários, que o Lit deixa no lugar de cada pedaço."""
    return re.sub(r"<!--.*?-->", "", markup, flags=re.S)


def via_panel(server):
    """Como na casa, sem o modo de desenvolvimento: o pedido do teste, que sai do 127.0.0.1, conta como vindo do painel do Home Assistant."""
    return mock.patch.multiple(server, DEV=False, ALLOWED={"127.0.0.1"})


def says_who_manages(teste, server, users=None):
    """O Home Assistant de mentira responde quem administra a casa (HOME_ADM) ou, com um erro em usuarios, não responde. A resposta
    vale um minuto (admin_request): a que outro teste deixou não entra neste, nem a deste no próximo."""
    server._admin_of.clear()
    teste.addCleanup(server._admin_of.clear)
    def command(url, token, cmd, timeout=10):
        assert cmd == {"type": "config/auth/list"}, cmd
        if isinstance(users, Exception):
            raise users
        return HOME_ADM if users is None else users
    p = mock.patch.object(server.ws_ha, "ask", command)
    p.start()
    teste.addCleanup(p.stop)


_FOLDERS = []  # as pastas sem um teste dono: saem no fim dos testes


def delete_folder(folder, due_date=5.0):
    """Apaga a pasta. No Windows, um arquivo que um servidor do teste acabou de fechar pode ficar ocupado um instante
    (WinError 32): tenta de novo até ela sumir, no máximo `prazo` segundos."""
    end = time.monotonic() + due_date
    while True:
        shutil.rmtree(folder, ignore_errors=True)
        if not os.path.exists(folder) or time.monotonic() > end:
            return
        time.sleep(0.05)


def insistent_swap():
    """Para os testes de pedidos ao mesmo tempo: no Windows, trocar um arquivo que outro pedido está lendo dá «acesso negado» (WinError
    5), e aqui a troca tenta de novo até ele soltar. No add-on (Linux), quem lê não segura ninguém."""
    replace = os.replace

    def insist(src, to):
        end = time.monotonic() + 5
        while True:
            try:
                return replace(src, to)
            except PermissionError:
                if time.monotonic() > end:
                    raise
                time.sleep(0.005)
    return mock.patch.object(os, "replace", insist)


def remove(file, due_date=5.0):
    """Apaga o arquivo, se existe. No Windows, um arquivo que uma linha de fundo do servidor ainda tem aberto (a resposta de um teste anterior
    gravando a conversa, os sensores lendo a configuração) não sai na hora (WinError 32): tenta de novo até sair, no máximo `prazo` segundos. O
    que mora no banco sai de lá, e o banco que não abre sai inteiro."""
    s = sys.modules.get("server")
    if s and s._doc(file):
        try:
            return s._remove_datum(file)
        except (OSError, ValueError):
            s.DATABASE.forget()
            file = s.DATABASE.file
    end = time.monotonic() + due_date
    while True:
        try:
            os.remove(file)
            return None
        except FileNotFoundError:
            return None
        except PermissionError:
            if time.monotonic() > end:
                raise
            time.sleep(0.02)


def _database(s):
    return contextlib.closing(sqlite3.connect(s.DATABASE.file, isolation_level=None))


def read_data(file):
    with open(file, encoding="utf-8") as f:
        return f.read()


def raw(s, name):
    """O que está guardado no lugar deste arquivo, sem passar pelo app: os bytes dele ou, no banco, as linhas dele."""
    doc = s.OF_BANK.get(name)
    if not doc:
        with open(os.path.join(s.DATA_DIR, name), "rb") as f:
            return f.read()
    with _database(s) as c:
        rows = c.execute("SELECT chave, ordem, dados FROM geral WHERE doc = ? ORDER BY chave", (doc,)).fetchall()
        return repr([rows] + [c.execute(f"SELECT id, ordem, dados FROM {t} ORDER BY id").fetchall() for t in s.DATABASE._tables(s.DOCS[doc]).values()]).encode()


def spoil(s, name, cutoff=0.5):
    """O arquivo cortado (0: vazio); no banco, uma linha cortada do documento. Devolve o bruto dele depois."""
    doc = s.OF_BANK.get(name)
    if doc:
        with _database(s) as c:
            for table in s.DATABASE._tables(s.DOCS[doc]).values() if doc in s.ROW_DOCS else ():
                c.execute(f"UPDATE {table} SET dados = '{{\"cortad' WHERE rowid = (SELECT max(rowid) FROM {table})")
            c.execute("INSERT OR REPLACE INTO geral VALUES (?, 'cortado', 99, '{\"tela')", (doc,))
    else:
        b = raw(s, name)
        with open(os.path.join(s.DATA_DIR, name), "wb") as f:
            f.write(b[:int(len(b) * cutoff)])
    return raw(s, name)


def bad(s, name):
    """As cópias do que estragou, ao lado: as do arquivo ou as do banco."""
    beginning = ("correria.db" if name in s.OF_BANK else name) + ".ruim-"
    return sorted(a for a in os.listdir(s.DATA_DIR) if a.startswith(beginning))


def wait_board(pg, url, ms=10000):
    """O frame da página cujo endereço passa em url (uma função), esperando ele aparecer: o iframe entra na página antes de
    o endereço dele carregar, e com a suíte inteira o pg.frame(url=...) logo depois às vezes vinha None."""
    end = time.monotonic() + ms / 1000
    while True:
        f = pg.frame(url=url)
        if f is not None:
            return f
        if time.monotonic() > end:
            raise AssertionError(f"o quadro não apareceu em {ms} ms: {[x.url for x in pg.frames]}")
        pg.wait_for_timeout(50)


def no_site(pg, devices=False, base="site"):
    """A tela como a página do site do CorrerIA a abre (`site-apps.js`): a base nele e o Home Assistant só com os aparelhos, ou nem isso."""
    pg.evaluate("([a, b]) => { window.parent = { correriaSite: { base: b, aparelhos: a, apps: [], pessoa: 'Ana', conta: '#' } }; CORRERIA_TESTE.render(); }", [devices, base])


def temp_folder(teste=None):
    """Uma pasta temporária nova. Com o teste, sai no fim dele (addCleanup), também quando ele falha; sem, no fim dos
    testes. Nada fica na pasta Temp."""
    folder = tempfile.mkdtemp(prefix="correria-teste-")
    if teste is not None:
        teste.addCleanup(delete_folder, folder)
    else:
        _FOLDERS.append(folder)
    return folder


@atexit.register
def _delete_folders():
    for folder in _FOLDERS:
        delete_folder(folder, due_date=2.0)


free_port = fakes.closed_port


class FakeServer(fakes.FakeServer):
    """O corpo dos pedidos já em JSON, e o «não achei» no formato da Meta e do Google."""
    JSON = True
    NOTHING = {"error": {"message": "não achei"}}

    def __init__(self, *args, **options):
        super().__init__(*args, **options)
        other_house = sys.modules.get("integrations.home_assistant")
        if other_house:  # a lista dos aparelhos da casa do teste anterior não passa para esta
            other_house.STATES.forget()


class FakeGoal(FakeServer):
    """A Graph API da Meta: guarda o que o CorrerIA mandou (mensagens e "lida")."""
    NUMBER_ID = "109876543210"

    def __init__(self):
        super().__init__()
        self.route_list[f"/{self.NUMBER_ID}/messages"] = lambda h, c: (200, {"messaging_product": "whatsapp", "messages": [{"id": "wamid.resp"}]})
        self.route_list[f"/{self.NUMBER_ID}"] = (200, {"display_phone_number": "+55 11 4000-0000", "verified_name": "CorrerIA Code", "id": self.NUMBER_ID})

    def texts(self):
        """O texto de cada mensagem mandada (também o corpo das com botões), na ordem."""
        return [(c["to"], c["text"]["body"] if c.get("type") == "text" else c["interactive"]["body"]["text"])
                for m, p, h, c in self.requests if isinstance(c, dict) and c.get("type") in ("text", "interactive")]

    def buttons(self):
        """Os botões de cada mensagem com botões: [[(id, título)]]."""
        return [[(b["reply"]["id"], b["reply"]["title"]) for b in c["interactive"]["action"]["buttons"]]
                for m, p, h, c in self.requests if isinstance(c, dict) and c.get("type") == "interactive"]

    def read_items(self):
        return [c for m, p, h, c in self.requests if isinstance(c, dict) and c.get("status") == "read"]


def certificate(folder):
    """Um certificado próprio (como o do Duck DNS, mas sem valer na internet) em pasta/fullchain.pem e privkey.pem."""
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=localhost",
                    "-keyout", os.path.join(folder, "privkey.pem"), "-out", os.path.join(folder, "fullchain.pem")],
                   check=True, capture_output=True)


# onde moram as funções do servidor: os testes usam tudo pelo nome server (o facade.py)
SERVER_MODULES = """ai.answer ai.app_tools ai.home_ai ai.mcp_server ai.memory ai.providers ai.round_tools ai.screen_chat board.apps board.catalog board.energy board.feeds board.flights board.leisure board.house board.lines board.now board.pages board.photos board.preview board.screen board.settings board.states
context data.backup data.store
integrations.alexa_devices integrations.browser_bridge integrations.calendars integrations.home_assistant integrations.house_states integrations.notebooks
integrations.outside_mcp integrations.receipts integrations.sensors integrations.spotify_player integrations.whatsapp_account integrations.youtube_player
services.access services.arrivals services.coding services.config services.from_phone services.government_emails
services.home_alerts services.house_search services.incoming services.messages services.notices services.parcel_tracking services.parcels services.public_door
services.round_steps services.scam_check services.state services.voice settings shared.app_link shared.http_app data.conversation_store data.message_log"""


def screen_chats(key):
    """As conversas da tela de um login, inteiras: {atual, lista: [{id, titulo, …, mensagens}]}, a mais recente primeiro."""
    from ai import screen_chat
    from data import conversation_store
    return {"atual": screen_chat.opened_conversation(key), "lista": [{**h, "mensagens": conversation_store.messages(key, h["id"])} for h in screen_chat._heads(key)]}


def whole_log():
    """As últimas mensagens e mudanças de todos os canais, a mais nova primeiro."""
    from data import message_log
    return sorted((r for c in message_log.CHANNELS for r in message_log.latest(c, 0)), key=lambda r: r["em"], reverse=True)


def clear_conversations(server):
    """Sem conversa nenhuma, no WhatsApp, no Telegram e na tela, e sem as últimas mensagens."""
    for file in (server.CONVERSATIONS_FILE, server.SCREEN_CHATS_FILE, server.LOG_FILE):
        server._remove_datum(file)


def put_screen_chats(key, conversations=(), current=None):
    """Só estas conversas, {id, titulo, criada, atualizada, mensagens}, ficam nesse login."""
    from data import conversation_store
    conversation_store.remove_all(key)
    if conversations:
        conversation_store.put(key, conversations, current)


@contextlib.contextmanager
def only_loops(server, *names):
    """O main do servidor abre os laços do app, que rodam para sempre com o relógio de verdade: num teste, eles mexiam nos arquivos de teste seguintes (as rondas e as
    planilhas do Google caíam às vezes). Aqui só começam os de names. Devolve os nomes de todos os que o main abriria."""
    opened = []

    def thread(target, **more):
        opened.append(target.__name__)
        return threading.Thread(target=target, **more) if target.__name__ in names else mock.Mock()
    with mock.patch.dict(server.main.__globals__, threading=types.SimpleNamespace(Thread=thread)):
        yield opened


PREPARED = False


def prepare():
    """As pastas num lugar temporário, antes de qualquer peça do servidor abrir: ela lê isto uma vez só. Quem chama é o tests/__init__.py. Sem isso, um
    arquivo que abria uma peça direto só passava quando outro rodava antes dele."""
    global PREPARED
    if PREPARED:
        return
    PREPARED = True
    base = temp_folder()
    for k, sub in (("CORRERIA_DATA", "data"), ("CORRERIA_SHARE", "share"), ("CORRERIA_SSL", "ssl")):
        os.environ[k] = os.path.join(base, sub)
        os.makedirs(os.environ[k], exist_ok=True)
    os.environ.setdefault("CORRERIA_DEV", "1")
    os.environ.setdefault("CORRERIA_LOG_HTTP", "0")
    os.environ.setdefault("CORRERIA_ALBUM_SEG", "0")  # Sem esperar o álbum do WhatsApp (o teste dele liga)
    os.environ.pop("SUPERVISOR_TOKEN", None)


def import_server(**env):
    """O server.py com as pastas temporárias (uma vez por processo; os testes mudam as variáveis do módulo)."""
    if "server" in sys.modules:
        return sys.modules["server"]
    prepare()
    os.environ.update(env)
    s = facade.install(importlib.import_module("server"), SERVER_MODULES)
    s.REAL_SPACE, s.free_space = s.free_space, lambda: 10 ** 12  # Nenhum teste depende do disco deste computador
    return s


FAKE_TOOLS = [
    {"nome": "resumo", "titulo": "Resumo", "descricao": "O que tem hoje.", "entrada": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
     "grava": False, "apaga": False},
    {"nome": "lancar", "titulo": "Lançar gasto", "descricao": "Lança um gasto.",
     "entrada": {"type": "object", "properties": {"descricao": {"type": "string"}, "valor": {"type": "number"}}, "required": ["descricao", "valor"],
                 "additionalProperties": False}, "grava": True, "apaga": False},
    {"nome": "apagar", "titulo": "Apagar", "descricao": "Apaga um gasto.", "entrada": {"type": "object", "properties": {"id": {"type": "string"}}},
     "grava": True, "apaga": True},
]


class FakeApp(FakeServer):
    """Um app da família com o contrato das ferramentas (GET lista, POST chama). .completed-list guarda os POST."""

    def __init__(self, name="GerencIA", tools=None, key="chave-de-teste-" + "x" * 20):
        super().__init__()
        self.name, self.key, self.done = name, key, []
        item_list = FAKE_TOOLS if tools is None else tools

        def route(h, c):
            if h.headers.get("Authorization") != f"Bearer {self.key}":
                return 401, {"erro": "Chave inválida."}
            if h.command == "GET":
                return 200, {"instrucoes": f"{name}: dicas.", "ferramentas": item_list}
            self.done.append(c)
            if c["nome"] == "resumo":
                return 200, {"texto": f"Hoje no {name}: 3 contas, R$ 120,00."}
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
        self.route_list["/api/integracao/ferramentas"] = route

    def publish(self, share, app="gerencia", route=None, features=None):
        os.makedirs(os.path.join(share, app), exist_ok=True)
        with open(os.path.join(share, app, "correria.json"), "w", encoding="utf-8") as f:
            json.dump({"app": app, "nome": self.name, "assunto": "um assunto", "url": self.url, "chave": self.key, "versao": "9.9.9",
                       "ferramentas": "/api/integracao/ferramentas", **({"rota": route} if route else {}),
                       **({"recursos": features} if features is not None else {})}, f)


def _board():
    """O quadro inteiro por um nome só (Q.limpar, Q.linhas_modelo), mesmo dividido em board/*."""
    import_server()
    return facade.install(types.ModuleType("quadro"), " ".join(m for m in SERVER_MODULES.split() if m.startswith("board.")))


BOARD = _board()
