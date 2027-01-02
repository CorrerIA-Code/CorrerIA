"""Apoio dos testes do EconomIA: o servidor carregado do zero, numa pasta de dados só do teste, e lojas falsas.

- servidor: importa app/server.py de novo (sem o cache das buscas anteriores), com /data numa pasta
  temporária e os endereços das lojas, do Mercado Livre e do Open Food Facts apontando para o FakeStores.
  Sem internet: os pedidos para fora do 127.0.0.1 vão para um proxy que não existe e falham na hora.
- FakeStores: um servidor HTTP local que responde como a busca da VTEX (regiões, busca por texto, por código de
  barras e por seção), o OAuth e o previsor de categorias do Mercado Livre, o Open Food Facts e páginas soltas
  (com cabeçalhos, redirecionamento ou conexão fechada sem resposta). rotas[caminho] = função(pedido) responde como
  o Overpass, o Google Places, o Brave, a Graph API do Instagram, a Shopee ou o AliExpress; env_services aponta tudo para cá.
- prod: um produto no formato da intelligent-search da VTEX.
- O Home Assistant de mentira (API REST, IA, listas, fala para texto e WebSocket) fica em fake_ha.py.

Só biblioteca padrão do Python, como o próprio app."""
import contextlib
import atexit
import importlib
import json
import os
import re
import shutil
import socket
import sqlite3
import sys
import tempfile
import threading
import time
import types
import unittest
import unicodedata
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

import facade
from fake_ha import silence_withdrawal

# Nada de lixo na Temp: tudo o que os testes criam pelo tempfile (o servidor de cada um, as pastas e os arquivos soltos) e o que os processos que
# eles sobem criam pelo TMP (o perfil do Chromium) fica numa pasta da rodada, apagada no fim, mesmo com falha.
TURN_ROUND = tempfile.mkdtemp(prefix="economia-testes-")
tempfile.tempdir = TURN_ROUND
os.environ.update({"TMP": TURN_ROUND, "TEMP": TURN_ROUND, "TMPDIR": TURN_ROUND})
atexit.register(shutil.rmtree, TURN_ROUND, True)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app")
CEP = "01001000"


def read_screen():
    """A página como foi escrita: o painel.html (a tela e o estilo) com as partes da web/, sem os import, no lugar do script montado. É para o teste que
    lê o código: no montado, o esbuild troca as aspas e os nomes."""
    def read(*path):
        with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
            return f.read()
    parts = re.findall(r'^import "\./([^"]+)";$', read("web", "main.js"), re.M)
    script = "".join(re.sub(r"^import [^\n]*;\n|^export (?=const |let |var |function |async function )", "", read("web", *p.split("/")), flags=re.M) for p in parts)
    before, after = read("page", "painel.html").split("/* Feito por tools/build_web.mjs", 1)
    return before + script + "</script>" + after.split("</script>", 1)[1]


def norm(t):
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", str(t)).encode("ascii", "ignore").decode().lower()).strip()


def slug(t):
    return re.sub(r"[^a-z0-9]+", "-", norm(t)).strip("-")


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def prod(name, price, section=None, unit="un", mult=1, ean="", src=None, stock=50, brand=None, link=None):
    """Produto da VTEX. secao: "Açougue/Aves" vira categories ["/Açougue/Aves/", "/Açougue/"]."""
    cats = []
    if section:
        parts = [p for p in section.strip("/").split("/") if p]
        cats = ["/" + "/".join(parts[:i]) + "/" for i in range(len(parts), 0, -1)]
    return {"categories": cats, "productName": name, "brand": brand or name.split()[0], "link": link or ("/" + slug(name) + "/p"),
            "items": [{"itemId": "1", "ean": ean, "measurementUnit": unit, "unitMultiplier": mult,
                       "sellers": [{"sellerId": "1", "commertialOffer": {"Price": price, "ListPrice": src or price, "AvailableQuantity": stock}}]}]}


def ean13(base12):
    """Completa 12 dígitos com o dígito verificador."""
    s = sum(int(x) * (3 if i % 2 == 0 else 1) for i, x in enumerate(reversed(base12)))
    return base12 + str((10 - s % 10) % 10)


CLOSES = "fecha a conexão"  # em paginas: o site fecha a conexão sem responder (proteção contra robôs)


class Request:
    """O que chegou numa rota: método, caminho, query (dict de listas), cabeçalhos e corpo (texto)."""

    def __init__(self, method, full_path, query, header_map, body):
        self.method, self.full_path, self.query, self.header_map, self.body = method, full_path, query, header_map, body

    def json(self):
        try:
            return json.loads(self.body or "null")
        except ValueError:
            return None

    def form(self):
        return {k: v[0] for k, v in urllib.parse.parse_qs(self.body or "").items()}


class FakeStores:
    """Lojas VTEX, Mercado Livre e Open Food Facts de mentira, num servidor local de verdade."""

    def __init__(self):
        self.catalog = {}  # loja -> [produtos]
        self.regions = {"giassi": "giassi01", "angeloni": "superangeloni01"}
        self.vtex = {"giassi", "angeloni"}  # lojas VTEX: sem região para o CEP, respondem [] (as outras pastas não são VTEX: 404)
        self.pages = {}  # caminho -> (status, corpo, tipo) ou (status, corpo, tipo, cabeçalhos) ou FECHA
        self.route_list = {}  # caminho -> função(Pedido) -> dict/list (200, JSON) ou (status, corpo[, tipo[, cabeçalhos]])
        self.off = {}  # ean -> product
        self.sites = {}  # Domínio -> o dia em que foi criado (None: o registro não diz); outro domínio: 404
        self.ml_classes = []  # [(função(texto normalizado) -> bool, domínio, categoria, nome)]
        self.ml = {"acesso": None, "refresh": None, "n": 0, "app": "123456", "segredo": "segredo-ml",
                   "codigo": "TG-abc123", "volta": "https://www.google.com", "status_previsor": 200}
        self.requests = []  # (método, caminho, cabeçalhos)
        # A BrasilAPI de mentira (endereços inventados); outro CEP: 404; o 05999999: fora do ar (500)
        self.ceps = {"01001000": {"street": "Rua das Flores", "neighborhood": "Jardim Exemplo", "city": "Exemplópolis", "state": "SP",
                                  "location": {"type": "Point", "coordinates": {"longitude": "-46.6500", "latitude": "-23.5000"}}},
                     "01002000": {"street": "Avenida dos Ipês", "neighborhood": "Vila Nova", "city": "Exemplópolis", "state": "SP",
                                  "location": {"type": "Point", "coordinates": {}}}}
        self._srv = None

    # ----- servidor -----
    def __enter__(self):
        owner = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _out(self, d, code_id=200, kind="application/json", hdr=None):
                b = d if isinstance(d, bytes) else (d.encode() if isinstance(d, str) else json.dumps(d).encode())
                self.send_response(code_id)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(b)))
                for k, v in (hdr or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(b)

            def _route(self, method, body):
                u = urllib.parse.urlsplit(self.path)
                f = owner.route_list.get(u.path)
                if not f:
                    return False
                r = f(Request(method, u.path, urllib.parse.parse_qs(u.query), dict(self.headers), body))
                if isinstance(r, tuple):
                    self._out(r[1], r[0], *(r[2:3] or ["application/json"]), *(r[3:4] or [None]))
                else:
                    self._out(r)
                return True

            def do_GET(self):
                owner.requests.append(("GET", self.path, dict(self.headers)))
                if not self._route("GET", ""):
                    owner._get(self)

            def do_POST(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n).decode("utf-8", "replace") if n else ""
                owner.requests.append(("POST", self.path, dict(self.headers), body))
                if not self._route("POST", body):
                    owner._post(self, body)

        self._srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self._srv.handle_error = silence_withdrawal(self._srv)
        self.port = self._srv.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        threading.Thread(target=self._srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        return self

    def __exit__(self, *a):
        self._srv.shutdown()
        self._srv.server_close()

    def env(self):
        return {"OFERTAS_VTEX_TESTE": self.base, "OFERTAS_ML_API": self.base + "/ml", "OFERTAS_ML_AUTH": self.base + "/ml-auth",
                "OFERTAS_OFF": self.base + "/off", "OFERTAS_BRASILAPI": self.base + "/brasilapi",
                "OFERTAS_ROTAS_MATRIZ": self.base + "/rotas/matriz", "OFERTAS_ROTAS_ROTA": self.base + "/rotas/rota", "OFERTAS_TOMTOM": self.base + "/tomtom",
                "OFERTAS_RDAP": self.base + "/registro/dns.json"}

    def env_services(self):
        """env mais o mapa (Overpass, Google), Brave, Instagram, Shopee, SerpApi, sites de encartes e a casa, todos aqui."""
        return dict(self.env(), OFERTAS_OVERPASS=self.base + "/overpass", OFERTAS_GOOGLE_PLACES=self.base + "/google/nearby",
                    OFERTAS_GOOGLE_TEXTO=self.base + "/google/texto", OFERTAS_BRAVE=self.base + "/brave",
                    OFERTAS_GRAPH=self.base + "/graph", OFERTAS_SHOPEE_API=self.base + "/shopee", OFERTAS_ALIEXPRESS_API=self.base + "/aliexpress",
                    OFERTAS_SERPAPI=self.base + "/serpapi", OFERTAS_SERPAPI_CONTA=self.base + "/serpapi/account",
                    OFERTAS_FOLHETOS_TESTE=self.base, OFERTAS_CASA="-23.5000,-46.6500", SENTIDO_GEMINI=self.base + "/gemini")

    # ----- respostas -----
    def _get(self, h):
        u = urllib.parse.urlsplit(h.path)
        q = urllib.parse.parse_qs(u.query)
        full_path = u.path
        if full_path in self.pages or h.path in self.pages:
            pg = self.pages.get(h.path, self.pages.get(full_path))
            if pg == CLOSES:
                h.close_connection = True
                return None
            st, body, kind = pg[:3]
            return h._out(body, st, kind, pg[3] if len(pg) > 3 else None)
        if full_path == "/registro/dns.json":  # a lista dos registros, com a forma da IANA
            return h._out({"services": [[["br"], [self.base + "/registro/"]], [["com", "net"], [self.base + "/registro/com/v1/"]]]})
        if full_path.startswith("/registro/"):
            d = full_path.rsplit("/", 1)[-1]
            if d not in self.sites:
                return h._out("", 404)
            evs = [{"eventAction": "last changed", "eventDate": "2026-12-01T10:00:00Z"}]
            evs += [{"eventAction": "registration", "eventDate": self.sites[d] + "T12:00:00Z"}] if self.sites[d] else []
            return h._out({"objectClassName": "domain", "ldhName": d, "events": evs}, 200, "application/rdap+json")
        if full_path.startswith("/brasilapi/cep/v2/"):
            d = full_path.rsplit("/", 1)[-1]
            if d == "05999999":
                return h._out({"message": "fora do ar"}, 500)
            if d in self.ceps:
                return h._out(dict(self.ceps[d], cep=d, service="open-cep"))
            return h._out({"name": "CepPromiseError", "message": "Todos os serviços de CEP retornaram erro.", "type": "service_error"}, 404)
        if full_path.startswith("/ml/sites/MLB/domain_discovery/search"):
            if h.headers.get("Authorization") != f"Bearer {self.ml['acesso']}":
                return h._out({"message": "invalid access token", "error": "unauthorized", "status": 401}, 401)
            if self.ml["status_previsor"] != 200:
                return h._out({"message": "too many requests"}, self.ml["status_previsor"])
            t = norm((q.get("q") or [""])[0])
            lim = int((q.get("limit") or ["4"])[0])
            out = [{"domain_id": d, "domain_name": n, "category_id": c, "category_name": n, "attributes": []}
                   for f, d, c, n in self.ml_classes if f(t)]
            return h._out(out[:lim])
        if full_path.startswith("/off/product/"):  # a v3: o que não existe vem com o 404
            p = self.off.get(full_path.rsplit("/", 1)[-1])
            if not p or (q.get("product_type") or [""])[0] != "all":
                return h._out({"status": "failure", "result": {"id": "product_not_found"}}, 404)
            return h._out({"status": "success", "result": {"id": "product_found"}, "product": p})
        parts = full_path.strip("/").split("/")
        store = parts[0] if parts else ""
        if "regions" in full_path:
            sel = self.regions.get(store)
            if not sel and store not in self.vtex and store not in self.catalog:
                return h._out({"erro": "não é VTEX"}, 404)  # site comum: a API da VTEX não existe
            return h._out([{"id": "v2." + store, "sellers": [{"id": sel, "name": sel}]}] if sel else [])
        if "product_search" in full_path:
            prods = self.catalog.get(store, [])
            rest = full_path.split("product_search", 1)[1].strip("/")
            search_term = (q.get("query") or [""])[0]
            cont = int((q.get("count") or ["12"])[0])
            if rest:  # facetas: category-1/acougue/category-2/aves
                p = rest.split("/")
                slugs = [p[i + 1] for i in range(0, len(p) - 1, 2) if p[i].startswith("category-")]
                prods = [x for x in prods if x["categories"]
                         and [slug(s) for s in max(x["categories"], key=len).strip("/").split("/")][:len(slugs)] == slugs]
            elif search_term.isdigit():
                prods = [x for x in prods if any(it.get("ean") == search_term for it in x["items"])]
            else:
                ws = [w for w in norm(search_term).split() if len(w) >= 3 and w not in ("de", "da", "do", "ou")]
                prods = [x for x in prods if any(w in norm(x["productName"]) for w in ws)]
            return h._out({"products": prods[:cont]})
        h._out({"erro": "não achei"}, 404)
        return None

    def _post(self, h, body):
        if h.path == "/ml/oauth/token":
            f = {k: v[0] for k, v in urllib.parse.parse_qs(body).items()}
            if f.get("client_id") != self.ml["app"] or f.get("client_secret") != self.ml["segredo"]:
                return h._out({"error": "invalid_client", "message": "invalid client"}, 400)
            ok = (f.get("grant_type") == "authorization_code" and f.get("code") == self.ml["codigo"] and f.get("redirect_uri") == self.ml["volta"]) or \
                 (f.get("grant_type") == "refresh_token" and f.get("refresh_token") == self.ml["refresh"])
            if not ok:
                return h._out({"error": "invalid_grant", "message": "error validating grant"}, 400)
            self.ml["n"] += 1
            self.ml["acesso"], self.ml["refresh"] = f"tok-{self.ml['n']}", f"r-{self.ml['n']}"
            return h._out({"access_token": self.ml["acesso"], "token_type": "bearer", "expires_in": 21600, "scope": "offline_access read",
                           "user_id": 1, "refresh_token": self.ml["refresh"]})
        h._out({}, 404)
        return None

    # ----- atalhos -----
    def default_ml_categories(self):
        """Um previsor simples: hambúrguer, almôndega, carne bovina, frango, álcool e limpador."""
        self.ml_classes = [
            (lambda t: "hamburg" in t or "burger" in t, "MLB-HAMBURGERS", "MLB1", "Hambúrgueres"),
            (lambda t: "almondega" in t, "MLB-MEATBALLS", "MLB2", "Almôndegas"),
            (lambda t: any(w in t for w in ("carne", "moid", "acem", "patinho", "bovin")) and "hamburg" not in t and "almondega" not in t,
             "MLB-BEEF", "MLB3", "Carnes Bovinas"),
            (lambda t: any(w in t for w in ("frango", "asa", "coxa")), "MLB-CHICKEN", "MLB4", "Frango"),
            (lambda t: "limpador" in t, "MLB-CLEANERS", "MLB5", "Limpadores"),
            (lambda t: "alcool" in t and "limpador" not in t, "MLB-ALCOHOL", "MLB6", "Álcool"),
        ]

    def requests_of(self, excerpt):
        return [p for p in self.requests if excerpt in p[1]]


def _local_addresses():
    """Localhost e o endereço desta máquina na rede (o teste de acesso de fora do Home Assistant usa)."""
    out = ["127.0.0.1", "localhost"]
    with contextlib.suppress(OSError):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        out.append(s.getsockname()[0])
        s.close()
    return ",".join(dict.fromkeys(out))


# sem internet nos testes: o que não é desta máquina vai para um proxy que não existe (a porta 9 recusa na hora)
NO_INTERNET = {k: "http://127.0.0.1:9" for k in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "all_proxy", "ALL_PROXY")}
NO_INTERNET.update({"no_proxy": _local_addresses(), "NO_PROXY": _local_addresses()})


# Já ao carregar: as peças do servidor leem isto uma vez só, e o arquivo que abre uma direto (sem o server() de baixo) deixava os outros da mesma parte
# sem a rede de mentira
os.environ.update(NO_INTERNET)
os.environ.setdefault("OFERTAS_REDE_LOCAL", "1")
os.environ.setdefault("OFERTAS_DATA", tempfile.mkdtemp(prefix="economia-teste-"))

# onde moram as funções do servidor: os testes usam tudo pelo nome S (o facade.py)
SERVER_MODULES = """services.offer_on_list stores.opening_hours services.vouchers services.invoice_programs services.need_today assistant.need_tools stores.store_contact assistant.contact_tools search.answers search.on_its_own matching.aisles services.next_trip services.at_market integrations.house_expenses services.away services.days_away search.flyer_prices ai.conversation ai.meaning ai.memory ai.reading ai.requests_economia ai.search_prompts ai.speech ai.usage assistant.common assistant.definitions_economia
assistant.files assistant.list_tools assistant.option_tools assistant.price_tools assistant.restock_tools assistant.run assistant.schema
assistant.store_tools assistant.purchase_tools assistant.own_price_tools assistant.food_tools data.backup data.config data.documents data.export data.files data.page_revisions data.versions flyers.aggregators flyers.flyer_sites data.old_names
flyers.instagram flyers.store_site flyers.weekly helpers.dates helpers.money helpers.text_economia integrations.aliexpress integrations.correria_economia
integrations.cronologia integrations.google_routes integrations.tomtom integrations.home_assistant integrations.inventory integrations.keys
integrations.mercado_livre integrations.overpass integrations.postal_code integrations.purchases integrations.quotas
integrations.sensors integrations.serpapi integrations.serpapi_answers integrations.shopee integrations.store_rating integrations.web matching.barcodes matching.item_name matching.loose
matching.match matching.sections matching.size matching.suggestions matching.vocabulary search.brands search.compare search.direct matching.same_item services.same_question services.fuel_choice services.fuel_chart services.refuels services.kitchen_gas assistant.fuel_tools
search.focused search.merge search.queue search.results search.run search.silent_stores search.without_ai search.store_apis services.allergy services.at_home services.cleared_prices ai.chat_tools services.cheapest services.shopping_account services.own_discount services.price_tiers services.not_this services.paid_here services.usual_store services.shelf_price services.yield_price services.swaps routes.house_routes services.season services.keeping services.dog_food matching.yields assistant.house_tools matching.store_parts
services.ethanol services.fair_price services.fuel services.generics services.list_sync services.month_limit services.notices services.number_options services.numbers
services.offers services.options services.popular_pharmacy services.price_drop services.price_history services.receipt services.restock services.food_rules services.allergy_rules services.restock_rhythm services.running_out services.item_record services.item_wait services.item_fields services.person_view services.list_sheet services.forgotten services.travel services.fits_money services.past_purchases services.report_purchases routes.purchase_routes routes.report_routes services.purchase_record
services.reviews services.shopping_list services.spending services.tastes services.what_changed settings state stores.benefits stores.cart stores.catalog
stores.direct stores.home_mark stores.house_stores stores.known_stores stores.find stores.map stores.names stores.offers_page stores.price_test stores.region stores.routine stores.site_age
stores.sites stores.store_list stores.turns shared.usage_days shared.app_link shared.http_app shared.internet services.official_tables services.farmacia_popular services.clock integrations.google_quota"""


# A casa dos testes já tem duas lojas com preço direto (as redes falsas do FakeStores), com o site conferido há pouco: o módulo não traz nenhuma
HOUSE_STORES = {site: {"nome": name, "categoria": "mercados", "vtex": True, "permite": True, "da_casa": True, "em": "2099-01-01T00:00:00+00:00"}
                for name, site in (("Giassi", "https://www.giassi.com.br"), ("Angeloni", "https://super.angeloni.com.br"))}


def server(env=None):
    """O módulo server.py carregado do zero, com a pasta de dados própria. Devolve (módulo, pasta, mensagens do log)."""
    folder = tempfile.mkdtemp(prefix="economia-teste-")
    os.environ.update({"OFERTAS_DATA": folder, "OFERTAS_MEDIA": os.path.join(folder, "media"), "OFERTAS_SHARE": os.path.join(folder, "share"), "OFERTAS_ALLOW_ALL": "1",
                       "OFERTAS_CRONOLOGIA": os.path.join(folder, "cronologia", "integracao.json"),  # As cores das pessoas
                       "OFERTAS_BACKUP_SEG": "86400",  # O Criar backup sozinho espera 1 min depois de o app abrir; nos testes, não chega
                       "OFERTAS_BACKUP_LIVRE": "0",  # e o disco deste computador, cheio ou não, não entra na conta
                       "OFERTAS_REDE_LOCAL": "1", "OFERTAS_HA_API": "http://127.0.0.1:9/api", "OFERTAS_HA_WS": "ws://127.0.0.1:9/websocket"})
    os.environ.update(NO_INTERNET)
    for k in ("OFERTAS_VTEX_TESTE", "OFERTAS_ML_API", "OFERTAS_ML_AUTH", "OFERTAS_OFF", "OFERTAS_SHOPEE_API", "OFERTAS_ALIEXPRESS_API",
              "OFERTAS_SERPAPI", "OFERTAS_SERPAPI_CONTA", "OFERTAS_OVERPASS",
              "OFERTAS_GOOGLE_PLACES", "OFERTAS_GOOGLE_TEXTO", "OFERTAS_BRAVE", "OFERTAS_GRAPH", "OFERTAS_FOLHETOS_TESTE",
              "OFERTAS_CASA", "OFERTAS_ANP", "OFERTAS_ITENS", "OFERTAS_VOZ_SIMULADA", "OFERTAS_ESPERA_COTA", "OFERTAS_SYNC_SEG", "OFERTAS_AUTO_ENCARTES",
              "OFERTAS_BRASILAPI", "SUPERVISOR_TOKEN", "HASSIO_TOKEN", "SENTIDO_GEMINI",
              "OFERTAS_ROTAS_MATRIZ", "OFERTAS_ROTAS_ROTA", "OFERTAS_TOMTOM", "OFERTAS_RDAP", "OFERTAS_CMED"):
        os.environ.pop(k, None)
    os.environ.update(env or {})
    if APP not in sys.path:
        sys.path.insert(0, APP)
    facade.forget(SERVER_MODULES)
    sys.modules.pop("integrations.anp", None)
    sys.modules.pop("shared.ai_memory", None)  # de novo a cada servidor: sem a lista guardada de outro teste (e a cobertura vê o módulo inteiro)
    S = facade.install(importlib.import_module("server"), SERVER_MODULES)
    if "OFERTAS_VTEX_TESTE" in (env or {}):
        keep_used = S.house_stores.keep_used
        S.house_stores.keep_used = lambda: {**{site: dict(row) for site, row in HOUSE_STORES.items()}, **keep_used()}
    msgs = []
    S.log = msgs.append
    return S, folder, msgs


def clean(folder):
    shutil.rmtree(folder, ignore_errors=True)


# Os dados moram no banco (/data/economia.db), e os testes falam deles pelo nome do arquivo de antes (S.CONFIG, S.OFERTAS…)
def exists(S, file):
    return S.DATABASE.exists(S._doc(file))


def strip(S, file):
    S.DATABASE.delete(S._doc(file))


def _in_database(S, f):
    c = sqlite3.connect(S.DATABASE.file)
    try:
        with c:
            return f(c)
    finally:
        c.close()


def kept(S, file):
    """O que está no banco no lugar deste arquivo, sem passar pelo app: as linhas do documento."""
    doc = S._doc(file)
    return _in_database(S, lambda c: [c.execute("SELECT chave, dados FROM geral WHERE doc = ? ORDER BY chave", (doc,)).fetchall()]
                     + [c.execute(f"SELECT id, ordem, dados FROM {t} ORDER BY id").fetchall() for t in S.DATABASE._tables(S.DOCS[doc]).values()])


def spoils(S, file):
    """Uma linha cortada no documento: ele não abre mais. Devolve o guardado dele."""
    _in_database(S, lambda c: c.execute("INSERT OR REPLACE INTO geral VALUES (?, 'cortado', 99, '{\"lista\": [')", (S._doc(file),)))
    return kept(S, file)


def bad(S):
    """As cópias do banco que estragou, ao lado dele."""
    return sorted(f for f in os.listdir(S.DATA) if f.startswith("economia.db.ruim-"))


VOCAB_NAMES = [t.format(m=m) for m in ("Ypê", "Veja", "Tirol", "Omo", "Comfort", "Neve", "Pilão", "Bauducco", "Qboa", "Scotch", "Araras",
                                        "Lysoform", "Itambé", "Melitta", "Santa", "Coamo", "Limpol", "Brilhante", "Downy", "Sadia")
               for t in ("Álcool Líquido 46 INPM Limpeza {m} 1L", "Desinfetante Pinho {m} 500ml", "Detergente Líquido Neutro {m} 500ml",
                         "Sabão em Pó Lavagem Perfeita {m} 1kg", "Amaciante Concentrado {m} 1L", "Limpador Multiuso Limpeza Pesada {m} 500ml",
                         "Papel Higiênico Folha Dupla {m} 12un", "Leite Integral {m} 1L", "Peito de Frango Congelado {m} 1kg")]


class Scenario(unittest.TestCase):
    """Para cada teste: lojas falsas (com mapa, Brave, Instagram, Shopee e sites de encartes), o Home Assistant falso
    (fake_ha.py) e o servidor carregado do zero numa pasta só dele. Sem espera de cota (QUOTA_WAIT = 0)."""

    def setUp(self):
        from fake_ha import FakeHA
        self.stores = FakeStores().__enter__()
        self.ha = FakeHA().__enter__()
        self.S, self.folder, self.log = server(dict(self.stores.env_services(), **self.ha.env()))
        self.S.QUOTA_WAIT = 0
        self.stores.route_list["/overpass"] = lambda p: {"elements": []}  # o mapa responde, e não há nada perto; quem quer lojas, ou o mapa mudo, troca

    def tearDown(self):
        self.ha.__exit__()
        self.stores.__exit__()
        clean(self.folder)

    def config(self, **kw):
        cfg = {"cep": CEP, "raio_km": 2, "categorias": ["mercados"], "lista": []}
        cfg.update(kw)
        return self.S.write_config(cfg)

    def offers(self, datum):
        self.S.write_json(self.S.OFFERS, datum)

    def waits(self, cond, seconds=10, msg="a condição não aconteceu"):
        """Espera a condição ficar verdadeira (sem sleep fixo); falha depois do tempo."""
        end = time.time() + seconds
        while time.time() < end:
            r = cond()
            if r:
                return r
            time.sleep(0.02)
        self.fail(msg)
        return None


class OneServer(unittest.TestCase):
    """Um servidor só para a classe inteira, sem lojas nem Home Assistant: para as contas, e para o que se testa trocando o que vem de fora."""

    @classmethod
    def setUpClass(cls):
        cls.S, cls.folder, cls.log = server()
        cls.addClassCleanup(clean, cls.folder)

    def swap(self, where, **new):
        """Troca estes nomes do módulo até o fim do teste."""
        for name, value in new.items():
            p = mock.patch.object(where, name, value)
            p.start()
            self.addCleanup(p.stop)


def clock(base, **swap):
    """O relógio do módulo com o que o teste troca (o sleep que não espera, a hora de mentira); o resto continua o de verdade."""
    return types.SimpleNamespace(**{**{k: v for k, v in vars(base).items() if not k.startswith("_")}, **swap})


def category(cid, networks, offers=(), coupons=()):
    """Uma categoria do ofertas.json: redes = [(id, nome, distância ou None, {extras da loja})]."""
    names = {"farmacias": ("Farmácias", "Farmácia"), "mercados": ("Mercados", "Mercado"), "petshops": ("Pet shops", "Pet shop"),
             "online": ("Online", "Online")}[cid]
    return {"id": cid, "nome": names[0], "singular": names[1], "redes": [{"id": r[0], "nome": r[1], "curto": r[1][:16]} for r in networks],
            "lojas": [dict({"rede": r[0], "distancia_km": r[2], "fontes": ["Mapa"]}, **(r[3] if len(r) > 3 else {})) for r in networks],
            "cupons": list(coupons), "ofertas": list(offers), "contas": []}
