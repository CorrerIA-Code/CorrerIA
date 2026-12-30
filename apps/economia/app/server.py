#!/usr/bin/env python3
"""EconomIA: o servidor, só com a biblioteca padrão do Python. Tudo fica em /data, no Home Assistant ou no site do CorrerIA: o economia.db
(database.py) tem o perfil, a lista, as lojas, a rotina, as ofertas, os preços, os gastos e o Uso da IA. A IA é a do Home Assistant
(ai_task.generate_data) ou a do CorrerIA.

A página, a configuração e os dados
- GET / a página; GET /api/estado a configuração, as ofertas e quem abriu a página
- PUT /api/config grava a configuração; PUT /api/ofertas grava um ofertas.json pronto
- POST /api/cor {"cor", "cor_dia"}: a cor do app, da casa toda
- GET /api/versoes, POST /api/versoes/guardar {"motivo"} e /api/versoes/restaurar {"nome"}: as versões anteriores
- GET /api/backups, POST /api/backup e /api/backup/restaurar {"nome"}: os backups em share/economia
- GET /api/dados/banco: uma cópia do economia.db (só quem administra)
- POST /api/dados/entendi tira o aviso «Os dados não abriram»; POST /api/zerar: o Começar do zero
- GET /api/exportar/lista.xlsx e lista.json; POST /api/importar/planilha {"xlsx": base64} → {"lista": [{"produto", "compras"}]}
- GET /api/novidades: as novidades da versão, para o Sobre
- POST /api/tabelas: Dados › Tabelas › Atualizar agora → {changed, failed, tables}

A busca
- POST /api/buscar busca tudo agora; POST /api/buscar-itens {"itens": [...]}, só esses. Com outra rodando, entram na fila
- GET /api/busca: o andamento, a fila e o estado de cada item pedido
- POST /api/ofertas/da-lista {"itens"}: quais ofertas são um item da lista
- POST /api/preco-bom {"id"} ou {"produto", "preco", "tamanho"?} → {ok, veredito, texto, fontes} ou {ok: false, msg}
- POST /api/genericos {"itens", "de_novo"}: os genéricos e o preço máximo por lei dos remédios da lista

A marca
- GET /api/marcas?item=&genericos_de=: o andamento e as marcas que as lojas têm (com genericos_de, só os genéricos iguais ao remédio)
- POST /api/marcas {"item", "so_generico"?, "de_novo"?, "genericos_de"?} começa a busca; o item com marca responde {"generico": false}
- POST /api/marcas/escolher {"item", "chave"}: os preços da linha escolhida entram nas ofertas
- GET /api/marcas/foto?id=: a foto do produto, pedida à loja e guardada só na memória
- GET e POST /api/gostos {"nome", "tipo", "gosto"}: os amados e os odiados, que ficam no InventarIA

As lojas
- GET /api/lojas-diretas: as lojas com busca direta no site e se atendem o CEP
- GET /api/lojas-mapa e POST /api/lojas-mapa/atualizar {"raio_km", "categorias"}: as lojas do raio, pelo mapa; GET /api/lojas-mapa/teste:
o teste de preço delas
- POST /api/regiao/atualizar {"entrega_km", "mercados_entrega"}: os mercados da região e se entregam no CEP
- GET /api/rotas → {ligado, lojas: {rede: {km, min}}, erro}; POST /api/rotas/roteiro {"ids"} → {ordem, km, min} ou {erro}
- GET /api/folhetos: as lojas com folheto lido e a última leitura; POST /api/ler-encarte {"imagens", "loja", "categoria"}: a IA lê o
encarte
- POST /api/clube/beneficios {"nome", "clube"}: a IA procura os benefícios do clube da loja
- POST /api/reclame-aqui {"loja", "link"?}: a nota da loja; POST /api/site-da-loja {"loja", "link"?}: desde quando o site existe
- GET /api/cep?cep=: o endereço do CEP

A lista e os outros apps
- GET /api/todos: as listas de tarefas do Home Assistant; POST /api/sincronizar-lista
- POST /api/ler-lista lê fotos ou texto e sugere itens; GET /api/ler-lista?id= o resultado
- POST /api/alergias {"itens"}, /api/em-casa {"nomes"} e /api/fotos-da-lista {"nomes"}: o que cada item ganha na lista
- POST /api/foto-item {"foto": base64} → {"id"}; GET /api/foto-item?id=
- GET /api/reposicao/fontes: os remédios do CronologIA e os consumíveis do InventarIA; GET /api/reposicao/foto?id=: a miniatura de um
deles
- GET /api/limite: o Limite por mês da categoria do mercado, do GerencIA

A IA e as integrações
- GET /api/ias, POST /api/testar-ia e GET /api/uso-ia
- GET /api/voz/status e POST /api/voz (PCM 16 kHz, 16 bits, mono) → {"texto"}
- GET e PUT /api/integracoes: as chaves dos serviços, guardadas em segredos.json (null apaga; só quem administra); as senhas nunca saem
daqui
- POST /api/integracoes/testar {"servico"}; POST /api/integracoes/ml/conectar {"codigo"}: o endereço que abriu depois de autorizar no
Mercado Livre"""
import settings
from shared import moved_app

if __name__ == "__main__":  # antes de carregar o resto: há módulos que leem os dados ao abrir
    moved_app.receive(settings.DATA, settings.SHARE, "economia", settings.log)

from shared.http_app import Request, Server
from shared import access_control
import base64
import json
from shared import ai_memory
import os
import re
import threading
import urllib.request
from shared import voice_input

from services import purchase_photos
from services import charts_economia as charts
from ai import conversation, meaning, memory, reading, requests_economia as requests, speech, usage
from assistant import run as assistant_run
from data import backup, config, documents, export, files as data_files, journal, versions
from flyers import flyer_sites, instagram, weekly
from helpers import dates, text_economia as text
from integrations import (
    aliexpress, correria_economia as correria, google_quota, google_routes, home_assistant, inventory, keys, mercado_livre, postal_code,
    purchases, quotas, sensors, serpapi, shopee, store_rating, tomtom,
)
from matching import barcodes, item_name, loose, suggestions, vocabulary
from search import brands, compare, focused, queue, results, run as search_run, silent_stores
from services import (
    allergy, at_home, fair_price, fuel, generics, list_sync, month_limit, notices,
    numbers, offers, official_tables, options, popular_pharmacy, price_history, restock, reviews, shopping_list,
    spending, tastes,
)
import state
from stores import benefits, cart, direct as stores_direct, find, map as map_mod, offers_page, price_test, site_age, sites
from assistant import schema
from shared import ws_ha
import contextlib


# Quem abre este app: quem decide é o app, não o menu do Home Assistant (panel_admin: false). Nasce só para quem administra
ACCESS = access_control.Access(settings.DATA, settings.SHARE_HOME, os.path.basename(settings.SHARE.rstrip("/")), lambda command: ws_ha.ask(settings.HA_WS, home_assistant.ha_token(), command), all_items=False, dev=settings.ALLOW_ALL)


# ---------- HTTP ----------
class Panel(Request):
    APP = "EconomIA"

    @property
    def DEV(self):  # no computador de quem programa, sem o Home Assistant
        return settings.ALLOW_ALL

    @property
    def ACCESS(self):  # quem abre este app
        return ACCESS
    server_version = "EconomIA/" + settings.VERSION
    ask_ha = staticmethod(lambda command: ws_ha.ask(settings.HA_WS, home_assistant.ha_token(), command))

    def log_message(self, fmt, *args):
        pass

    def _is_allowed(self):
        if settings.ALLOW_ALL or self.client_address[0] in settings.INGRESS_IPS:
            # O endereço da tela, para o Adicionar do CorrerIA. O Home Assistant 2027.12 manda só o X-Forwarded-Prefix, igual; com os dois, o de
            # sempre (um Home Assistant mais velho deixa passar o do navegador)
            correria.note_screen(self.headers.get("X-Ingress-Path") or self.headers.get("X-Forwarded-Prefix"))
            return self.is_released()
        # O corpo (até 1 MB) é lido antes do 403: deixado na conexão, no Windows ela cai antes da resposta
        self.discard(ceiling=1024 * 1024)
        self.submit(403, {"erro": "Acesso só pelo Home Assistant."})
        return False

    def _small_body(self, limit):
        """O corpo de uma rota que aceita o pedido vazio ou estragado como {}: lido (ou jogado fora, se passa do limite) sempre antes da
        resposta. Deixado na conexão, no Windows ela cai (RST)."""
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:  # o tamanho não diz onde o corpo acaba: a conexão fecha depois da resposta
            self.close_connection = True
            return {}
        if n <= 0:
            return {}
        if n >= limit:
            self.discard(n)
            return {}
        try:
            datum = json.loads(self.rfile.read(n) or b"{}")
        except (ValueError, OSError):
            return {}
        return datum if isinstance(datum, dict) else {}

    def _body(self, limit=settings.MAX_BODY, optional=False):
        try:
            dimension = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            dimension = -1
        if dimension == 0 and optional:
            return {}
        if dimension < 0:
            self.submit(400, {"erro": "Tamanho do pedido inválido."})
            return None
        if dimension == 0:
            self.submit(400, {"erro": "O pedido veio vazio."})
            return None
        if dimension > limit:
            self.discard(dimension)
            self.submit(413, {"erro": "O pedido é grande demais."})
            return None
        try:
            datum = json.loads(self.rfile.read(dimension).decode("utf-8"))
        except ValueError:
            datum = None
        if not isinstance(datum, dict):
            self.submit(400, {"erro": "Conteúdo inválido."})
            return None
        return datum

    def _tools(self):
        """O CorrerIA, de outro contêiner do Home Assistant, com a chave de share/economia/correria.json (sem a IA daqui)."""
        if config.data_did_not_open() and correria.correria_authorized(self.headers):  # O erro, não uma lista vazia
            self._small_body(1)
            return self.submit(503, {"erro": config.DID_NOT_OPEN_TXT})
        if not correria.correria_is_enabled() or not correria.correria_authorized(self.headers):
            return self.submit(401, {"erro": "Chave inválida ou CorrerIA desligado no EconomIA."})
        if self.command == "GET":
            cfg = config.load_config()
            return self.submit(200, {"instrucoes": correria.correria_instructions(cfg), "ferramentas": correria.enabled_tools(cfg)})
        datum = self._body(limit=60 * 1024 * 1024)  # Com a foto de ler_arquivo (até 6 fotos de 6 MB, em base64)
        if datum is None:
            return None
        if not isinstance(datum, dict):
            return self.submit(400, {"erro": "Mande {nome, argumentos}."})
        name = str(datum.get("nome") or "")
        if name not in assistant_run.TOOL_IMPL:
            return self.submit(404, {"erro": f"Ferramenta desconhecida: {name[:40]}. Vale: " + ", ".join(assistant_run.TOOL_IMPL) + "."})
        client = str(datum.get("cliente") or self.headers.get("X-App") or "CorrerIA")[:40]
        try:
            message = assistant_run.use_tool(name, datum.get("argumentos"), client, attachment=datum.get("anexo"),
                                    attachments=datum.get("anexos") if isinstance(datum.get("anexos"), list) else None)
        except schema.ToolError as e:
            return self.submit(400, {"erro": str(e)})
        except Exception as e:  # noqa: BLE001
            # um erro inesperado responde, em vez de fechar a conexão
            settings.log(f"ferramenta {name}: {type(e).__name__}: {e}")
            return self.submit(500, {"erro": "O EconomIA falhou ao fazer isso. Tente de novo; se repetir, veja o Registro do EconomIA."})
        # O Agora do CorrerIA pede a cada minuto: não conta como uso; os indicadores, só com os gráficos
        if name != "agora" and not (name == "indicadores" and not (datum.get("argumentos") or {}).get("graficos")):
            correria.CORRERIA_USAGE["ultimo"] = {"app": client, "em": dates.now(), "nome": name}
        return self.submit(200, {"texto": message})

    def _shopping(self):
        """O InventarIA, o CronologIA e o MemorIA, de outro contêiner do Home Assistant, com a chave de share/economia/integracao.json."""
        if config.data_did_not_open() and purchases.is_integration_authorized(self.headers):
            self._small_body(1)
            return self.submit(503, {"erro": config.DID_NOT_OPEN_TXT})
        app = purchases.purchases_who(self.headers)
        if app not in purchases.purchases_enabled(config.load_config()) or not purchases.is_integration_authorized(self.headers):
            self._small_body(1)
            choices = " ou ".join([purchases.SHOPPING_APPS[app][1]] if app else [o for _, o in purchases.SHOPPING_APPS.values()])
            return self.submit(401, {"erro": f"O EconomIA recusou. Lá, ligue Mais › Configurações › Opções › {choices}."})
        if app == "InventarIA":  # Os consumíveis podem ter mudado agora mesmo (um criado, um com outro nome ou, no Juntar, com os
            inventory.consumiveis_inventaria()  # nomes de dois): lidos antes de responder
        if self.command == "GET":
            name = " ".join((urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("nome") or [""])[0].split())[:120]
            if len(text.norm(name)) < 2:
                return self.submit(400, {"erro": "Mande nome."})
            return self.submit(200, purchases.purchases_of(name, app=app))
        datum = self._body()
        if datum is None:
            return None
        if not isinstance(datum, dict):
            return self.submit(400, {"erro": "Mande {nome, acao}."})
        try:
            return self.submit(200, purchases.shopping_do(datum, app))
        except schema.ToolError as e:
            return self.submit(400, {"erro": str(e)})

    def _cleanup(self):
        """O CronologIA pergunta os produtos de limpeza que faltam, com a chave de share/economia/integracao.json."""
        cfg = config.load_config()
        if purchases.purchases_who(self.headers) != "CronologIA" or "CronologIA" not in purchases.purchases_enabled(cfg) or not purchases.is_integration_authorized(self.headers):
            return self.submit(401, {"erro": f"O EconomIA recusou. Lá, ligue Mais › Configurações › Opções › {purchases.SHOPPING_APPS['CronologIA'][1]}."})
        if config.data_did_not_open():
            return self.submit(503, {"erro": config.DID_NOT_OPEN_TXT})
        return self.submit(200, {"versao": settings.VERSION, "produtos": purchases.cleanup_missing(cfg)})

    def _leave(self):
        """O CronologIA pede o lugar e o tempo de carro de um compromisso, com a chave de share/economia/integracao.json."""
        if not google_routes.leave_enabled(config.load_config()) or not purchases.is_integration_authorized(self.headers):
            self._small_body(1)
            return self.submit(401, {"erro": f"O EconomIA recusou. Lá, ligue {google_routes.LEAVE_WHERE}."})
        datum = self._body()
        if datum is None:
            return None
        if not isinstance(datum, dict):
            return self.submit(400, {"erro": "Mande {local}."})
        try:
            return self.submit(200, google_routes.time_to_leave(datum))
        except schema.ToolError as e:
            return self.submit(400, {"erro": str(e)})

    def do_GET(self):
        if urllib.parse.urlsplit(self.path).path == "/api/integracao/ferramentas":
            return self._tools()
        if urllib.parse.urlsplit(self.path).path == "/api/integracao/compras":
            return self._shopping()
        if urllib.parse.urlsplit(self.path).path == "/api/integracao/limpeza":
            return self._cleanup()
        if not self._is_allowed():
            return None
        route = urllib.parse.urlsplit(self.path).path
        if route in ("/", "/index.html") or route.startswith("/fonts/"):
            self.file(settings.WWW, route)
        elif route == "/api/estado":
            cfg_e = config.raw_config()
            # Os amados e os odiados do InventarIA; Sem esperar por ele (None: a página pede de novo depois)
            tastes_already = tastes.home_tastes(cfg_e, already=True)
            taste_list = tastes_already or tastes.NO_TASTES
            of_e = tastes.without_disliked(data_files.read_json(settings.OFFERS), cfg_e, taste_list)
            self.submit(200, {
                "config": cfg_e or None,
                "dados": config.notice_data(read=False),  # O arquivo dos dados que estragou
                "sem_banco": bool(documents.DATABASE.failed),  # Os dados não passaram para o banco e seguem nos arquivos de antes
                "ofertas": of_e,
                "amados": tastes.list_loved(cfg_e, of_e, taste_list),
                "comparacoes": compare.screen_comparisons(),  # Com o dia nos preços de um site novo
                "tabelas": official_tables.for_screen(), "nomes_dos_clubes": official_tables.club_names(), "lojas_online": official_tables.TABLES.data(official_tables.STORES), "folhetos": {"sites": flyer_sites.for_screen(), "sem_desde": weekly.none_since(cfg_e or {})},  # Dados › Tabelas, o Sou do clube e a aba Online
                "farmacia_popular": popular_pharmacy.free_screen(cfg_e, of_e),  # O que sai de graça lá
                "carrinho": sorted(v["nome"] for v in stores_direct.all_direct().values() if v.get("nome")),  # As lojas com o Simular carrinho
                "usuario":self.headers.get("X-Remote-User-Display-Name") or self.headers.get("X-Remote-User-Name") or None,
                "busca": state.SEARCH,
                "sync": state.SYNC,
                "uso_ia": usage.usage_summary(),
                "clubes": data_files.read_json(benefits.CLUBS_FILE, {}) or {},
                "buscas": offers_page.site_searches(),
                "similares": results.saved_similar(cfg_e),
                "parecidos": data_files.read_json(loose.SIMILAR, {}) or {},  # Item -> lojas onde veio pela busca solta
                "procurados": data_files.read_json(silent_stores.SEARCHED_ONES, {}) or {},  # Onde o Buscar item procurou cada item
                "precos_dia": price_history.screen_prices(cfg_e),
                "baixas": price_history.home_write_offs(cfg_e or {}),
                "correria": {"ligada": correria.correria_is_enabled(cfg_e), "ultimo": correria.CORRERIA_USAGE["ultimo"]},
                "atalho": correria.shortcut(),
                "reclame_aqui": bool(serpapi.serpapi_key()),  # A nota da loja da internet no Comparar preço
                "sem_resposta": silent_stores.no_response(),  # As lojas que não respondem há duas buscas ou mais
                "pela_api": serpapi.via_api(),
                **({"gostos_depois": True} if tastes_already is None else {}),
            })
        elif route == "/api/todos":
            try:
                self.submit(200, {"listas": home_assistant.ha_lists()})
            except settings.SearchError as e:
                self.submit(502, {"erro": str(e)})
        elif route == "/api/busca":
            self.submit(200, queue.search_state())
        elif route == "/api/reposicao/fontes":
            sources = inventory.restock_sources()
            if not access_control.opens(settings.SHARE_HOME, "inventario", self.headers.get("X-Remote-User-Id")):  # A ficha lá, só para quem abre o InventarIA
                sources["inventario"].pop("painel", None)
            self.submit(200, sources)
        elif route == "/api/acesso":
            self.about_access(lambda: ACCESS.state(self.headers.get("X-Remote-User-Id")))
        elif route == "/api/limite":  # A lista cabe no mês?
            self.submit(200, month_limit.grocery_limit())
        elif route == "/api/reposicao/foto":  # A miniatura do consumível do InventarIA, pela rota daqui
            iid = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("id") or [""])[0]
            cfg_f = config.load_config()
            d = inventory.foto_inventaria(iid) if restock.restock_enabled(cfg_f, "inventario") or restock.restock_enabled(cfg_f, "fotos") else None
            if d:
                self.submit(200, d, "image/jpeg", {"Cache-Control": "private, max-age=3600"})
            else:
                self.submit(404, {"erro": "Sem foto."})
        elif route == "/api/foto-item":  # A que a pessoa pôs no item
            d = purchase_photos.opens(backup.ITEM_PHOTOS, (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("id") or [""])[0])
            if d:
                self.submit(200, d, "image/jpeg", {"Cache-Control": "private, max-age=86400"})
            else:
                self.submit(404, {"erro": "Sem foto."})
        elif route == "/api/uso-ia":
            self.submit(200, usage.usage_summary())
        elif route == "/api/cep":  # O endereço do CEP (a BrasilAPI), para o campo preencher o resto
            g = postal_code.cep_address((urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("cep") or [""])[0])
            self.submit(200, dict(g, ok=not g.get("nada"), endereco=postal_code.address_txt(g)) if g else {"ok": False})
        elif route in ("/api/graficos", "/api/relatorio.pdf") and config.data_did_not_open():  # O porquê, não os zeros de uma casa vazia
            self.submit(503, {"erro": config.DID_NOT_OPEN_TXT})
        elif route == "/api/graficos":  # Mais › Gráficos e Mais › Relatório, com o SVG pronto; Na largura do cartão
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            self.submit(200, charts.to_screen(numbers.charts_data(), *((q.get(k) or [None])[0] for k in ("larg", "cheia"))))
        elif route == "/api/relatorio.pdf":  # O Baixar PDF do Relatório (o app do Home Assistant não imprime)
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            color, ink = [(x if re.fullmatch(r"#[0-9a-fA-F]{6}", x) else "") for x in ((q.get(k) or [""])[0].strip() for k in ("cor", "tinta"))]
            d = numbers.charts_data()
            body = charts.generate_pdf(d, color=color or "#8BD45F", ink=ink, items=(q.get("itens") or ["0"])[0] == "1", when=dates.br_date(dates.today_br()),
                                       card_list=charts.cards_to_show(config.load_config(), "relatorio"))
            self.submit(200, body, "application/pdf", extra={"Content-Disposition": f'attachment; filename="{charts.file_name(d)}"'})
        elif route == "/api/combustivel":  # Os preços dos postos da cidade (ANP); ?buscar=1 atualiza se está velho
            self.submit(200, fuel.fuel_state(fetch="buscar=1" in urllib.parse.urlsplit(self.path).query))
        elif route == "/api/memoria-ia":  # A Memória da IA, de todos os apps
            self.submit(200, memory.memory_state())
        elif route == "/api/avisos/pessoas":  # O Quem recebe
            try:
                self.submit(200, {"pessoas": notices.notice_people(self.headers.get("X-Remote-User-Id"))})
            except Exception as e:  # noqa: BLE001
                self.submit(200, {"pessoas": None, "erro": str(e) if isinstance(e, settings.SearchError) else "Não consegui ver as pessoas da casa."})
        elif route == "/api/voz/status":
            if "novo=1" in urllib.parse.urlsplit(self.path).query:  # O Verificar de novo do Falar: lê os motores de novo, sem esperar o minuto
                speech.VOICE_PT.cache = None
            self.submit(200, speech.spoken_status())
        elif route == "/api/rotas":  # De carro, pelo Routes (a ida de cada loja acompanhada)
            cfg_r = config.load_config()
            stores_r = google_routes.store_routes(cfg_r, data_files.read_json(settings.OFFERS, {}) or {})
            self.submit(200, {"ligado": google_routes.tem_rotas(), "lojas": stores_r, "erro": google_routes.erro_das_rotas(), "tomtom": bool(tomtom.key())})
        elif route == "/api/integracoes":
            ch = keys.secret_keys().get("shopee") or {}
            al = keys.secret_keys().get("aliexpress") or {}
            ig = keys.secret_keys().get("instagram") or {}
            ml = mercado_livre.ml_conf()
            self.submit(200, {"shopee": {"app_id": str(ch.get("app_id") or ""), "tem_senha": bool(ch.get("secret")), **keys.key_refusal("shopee")},
                             "aliexpress": {"app_key": str(al.get("app_key") or ""), "tem_senha": bool(al.get("secret")), **keys.key_refusal("aliexpress")},
                             "serpapi": serpapi.serpapi_status(), "google": google_quota.card(),
                             "instagram": {"tem_chave": bool(ig.get("token")), "usuario": ig.get("usuario"), **keys.key_refusal("instagram")},
                             "tomtom": tomtom.status(),
                             "brave": dict({"tem_chave": bool(sites.brave_key())}, **({"cota": bc} if sites.brave_key() and (bc := quotas.read_quota("brave")) else {}), **keys.key_refusal("brave")),
                             "sentido": meaning.semantic_status(config.load_config()), "preco_bom": fair_price.good_price_state(config.load_config()),
                             "ml": {"app_id": str(ml.get("app_id") or ""), "tem_senha": bool(ml.get("secret")), "url_retorno": str(ml.get("url_retorno") or ""),
                                    "conectado": mercado_livre.is_ml_enabled(), "autorizar": mercado_livre.ml_authorize_url(ml), "erro": mercado_livre._ml["erro"], **keys.key_refusal("ml")}})
        elif route == "/api/gostos":  # Os amados e os odiados, lidos do InventarIA agora
            cfg_g = config.load_config()
            self.submit(200, dict(tastes.home_tastes(cfg_g, wait=True), ligados=tastes.tastes_enabled(cfg_g)))  # O amar e o odiar ligados
        elif route == "/api/marcas":  # O Escolher a marca de um item (o andamento e o que as lojas têm)
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            name = " ".join((q.get("item") or [""])[0].split())[:120]
            self.submit(200, generics.generics_only(brands.item_brands(name), (q.get("genericos_de") or [""])[0]) if name else {"erro": "Mande o item."})
        elif route == "/api/avaliar":  # A janela Avaliação acompanha a busca das avaliações
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            prod = " ".join(((q.get("produto") or [""])[0]).split())[:160]
            self.submit(200, reviews.rating_state(prod, " ".join(((q.get("atual") or [""])[0]).split())[:160] or None) if len(text.norm(prod)) >= 2 else {"erro": "Mande o produto."})
        elif route == "/api/marcas/foto":  # A foto do produto, pela rota daqui (o navegador nunca fala com a loja)
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            f = brands.brand_photo((q.get("id") or [""])[0], big=(q.get("grande") or [""])[0] == "1")
            if f:
                self.submit(200, f[0], f[1], {"Cache-Control": "private, max-age=86400"})
            else:
                self.submit(404, {"erro": "Sem foto."})
        elif route == "/api/corrigir":
            t = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("texto") or [""])[0][:120]
            self.submit(200, {"texto": vocabulary.fix_text(t)})
        elif route == "/api/nome-item":
            t = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("nome") or [""])[0][:120]
            self.submit(200, {"nome": item_name.item_label(t)})
        elif route == "/api/sugestoes":
            t = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("q") or [""])[0][:80]
            self.submit(200, {"nomes": suggestions.name_suggestions(t)})
        elif route == "/api/produto-por-codigo":
            ean = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("ean") or [""])[0]
            try:
                self.submit(200, barcodes.product_by_ean(ean, config.load_config()))
            except Exception as e:  # noqa: BLE001
                self.submit(200, {"ok": False, "msg": settings.with_reason("Não consegui procurar agora. Tente de novo.", f"código {ean[:20]}: {e}")})
        elif route == "/api/lojas-mapa/teste":
            self.submit(200, price_test.PROBE)
        elif route == "/api/lojas-mapa":
            m = data_files.read_json(map_mod.MAP_STORES, {}) or {}
            self.submit(200, {"fontes": m.get("fontes") or [], "em": m.get("em"), "lojas": m.get("lojas") or {}})
        elif route == "/api/folhetos":
            self.submit(200, {"lojas": weekly.flyers_panel(config.load_config())})
        elif route == "/api/lojas-diretas":
            self.submit(200, {"lojas": stores_direct.direct_stores_status(config.load_config())})
        elif route == "/api/novidades":  # O cartão Novidades da versão, no Sobre
            self.submit(200, {"versoes": settings.NEWS_ITEMS})
        elif route == "/api/backups":
            self.submit(200, backup.screen_backups())
        elif route == "/api/versoes":
            self.submit(200, {"versoes": versions.list_versions()})
        elif route == "/api/dados/banco":
            if self.refused("banco", read_body=True):
                return None
            try:
                body = config.download_database()
            except (settings.SearchError, ValueError) as e:
                return self.submit(503 if isinstance(e, settings.SearchError) else 409, {"erro": str(e)})
            self.submit(200, body, "application/vnd.sqlite3", {"Content-Disposition": f'attachment; filename="economia-{dates.today_br()}.db"'})
        elif route == "/api/exportar/ofertas.json":
            self.download(data_files.json_bytes(data_files.read_json(settings.OFFERS, {}) or {}, 2), "application/json; charset=utf-8", f"economia-ofertas-{dates.today_br()}.json")
        elif route == "/api/ias":
            try:
                self.submit(200, requests.available_ais())
            except settings.SearchError as e:  # sem o Home Assistant, o Claude e o Gemini do CorrerIA continuam
                hubs = requests.ai_hubs()
                self.submit(502, dict({"erro": str(e), "tarefas": [], "agentes": []}, **({"centrais": hubs} if hubs else {})))
        elif route == "/api/ler-lista":
            job = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("id") or [""])[0]
            if job not in state.READINGS:
                return self.submit(404, {"erro": "Leitura não encontrada."})
            self.submit(200, state.READINGS[job])
        elif route in ("/api/exportar/lista.xlsx", "/api/exportar/lista.json"):
            fmt_kind = "json" if route.endswith(".json") else "xlsx"
            if config.data_did_not_open():
                return self.submit(503, {"erro": config.DID_NOT_OPEN_TXT})
            self.download(*export.export_data(fmt_kind), f"economia-minha-lista-{dates.today_br()}.{fmt_kind}")
        elif route == "/api/saude":
            self.submit(200, {"ok": True})
        else:
            self.submit(404, {"erro": "Não encontrado"})
        return None

    def _page(self):
        """O id da página aberta (o X-Pagina que ela manda ao gravar), para saber que a revisão de antes foi dela mesma."""
        return re.sub(r"[^A-Za-z0-9_-]", "", str(self.headers.get("X-Pagina") or ""))[:40]

    @staticmethod
    def _write_from_page(cfg, current, base, cur, page, swap=False):
        """Com a cfg_lock: junta o que o diário tem depois da revisão da página e grava. Devolve (novo, mesclado). troca: o Importar com o arquivo
        dos dados que não abriu."""
        blended = False
        if cur > base:
            for d in state.JOURNAL:
                if d["rev"] > base:
                    journal.apply_daily(cfg, d)
                    blended = True
        cfg["rev"] = config._new_rev() if swap else cur
        try:
            versions.store_version("auto")
        except OSError as e:
            settings.log(f"versão anterior: {e}")
        new_item = config.write_config(cfg, swap=swap)
        journal._of_page(new_item["rev"], page)
        return new_item, blended

    def do_PUT(self):
        if not self._is_allowed():
            return None
        route = urllib.parse.urlsplit(self.path).path
        if route == "/api/config":
            cfg = self._body()
            if cfg is None:
                return None
            try:
                base = int(cfg.get("rev") or 0)
            except (TypeError, ValueError):
                return self.submit(400, {"erro": "Revisão inválida."})
            page, matters = self._page(), cfg.pop("importar", None) is True
            if matters and self.refused("importar", read_body=True):
                return None
            try:
                with state.cfg_lock:
                    current = config.load_config()
                    cur = int(current.get("rev") or 0)
                    if config.DID_NOT_OPEN and not matters:
                        raise config.UnreadableData()
                    if journal._without_merging(base, cur, page):
                        new_item = None
                    else:
                        new_item, blended = self._write_from_page(cfg, current, base, cur, page, swap=bool(config.DID_NOT_OPEN))
            except config.UnreadableData as e:  # 503: a mudança espera na tela e entra depois do Restaurar
                return self.submit(503, {"erro": str(e)})
            except Exception as e:  # noqa: BLE001 (a conexão fechava, e a página dizia «Sem conexão» para o disco cheio)
                settings.log(f"gravar o config.json: {type(e).__name__}: {e}")
                return self.submit(500, {"erro": "Não consegui salvar. Veja se há espaço livre no Home Assistant e tente de novo."})
            if new_item is None:  # o outro aparelho gravou no meio, e não dá para juntar: recusa, em vez de gravar por cima
                return self.submit(409, {"erro": "A lista mudou em outro aparelho. Confira e tente de novo.", "config": current})
            enabled = options.enabled_sensors(current), options.is_ai_enabled(current)
            if correria.correria_is_enabled(new_item) != correria.correria_is_enabled(current):
                correria.publish_to_correria(new_item)
            if (options.enabled_sensors(new_item), options.is_ai_enabled(new_item)) != enabled:
                threading.Thread(target=usage.publishes_usage_sensor, daemon=True).start()
            elif options.enabled_sensors(new_item) and fuel.gas_stations_on(new_item) != fuel.gas_stations_on(current):  # O sensor da gasolina, na hora
                threading.Thread(target=sensors.publishes_list_sensors, kwargs={"force": True}, daemon=True).start()
            self.submit(200, {"ok": True, "config": new_item, "mesclado": blended, "de_graca": popular_pharmacy.home_free_stuff(new_item)})  # O item novo já com a etiqueta
        elif route == "/api/integracoes":
            datum = self._body()
            if datum is None:
                return None
            if keys.touches_keys(datum) and self.refused("chaves", read_body=True):
                return None
            sec = keys.secret_keys()
            if "shopee" in datum:
                new_item = datum.get("shopee")
                if not new_item:
                    sec.pop("shopee", None)
                else:
                    current = sec.get("shopee") or {}
                    app = re.sub(r"\s", "", str(new_item.get("app_id") or ""))[:40]
                    password = str(new_item.get("secret") or "").strip()[:200]
                    if not app:
                        return self.submit(400, {"erro": "Falta o App ID da Shopee."})
                    sec["shopee"] = {"app_id": app, "secret": password or (current.get("secret") if current.get("app_id") == app else "")}
            if "aliexpress" in datum:
                new_item = datum.get("aliexpress")
                if not new_item:
                    sec.pop("aliexpress", None)
                else:
                    current = sec.get("aliexpress") or {}
                    app = re.sub(r"\s", "", str(new_item.get("app_key") or ""))[:40]
                    password = re.sub(r"\s", "", str(new_item.get("secret") or ""))[:200]
                    if not app:
                        return self.submit(400, {"erro": "Falta o App Key do AliExpress."})
                    sec["aliexpress"] = {"app_key": app, "secret": password or (current.get("secret") if current.get("app_key") == app else "")}
            if "serpapi" in datum:
                new_item = datum.get("serpapi")
                if not new_item:
                    sec.pop("serpapi", None)
                    for file in (serpapi.SERPAPI_CACHE, store_rating.RECLAME_AQUI):
                        with contextlib.suppress(OSError):
                            os.remove(file)
                else:
                    current = sec.get("serpapi") if isinstance(sec.get("serpapi"), dict) else {}
                    key = re.sub(r"\s", "", str(new_item.get("key") or ""))[:160] or str(current.get("key") or "")
                    if not key:
                        return self.submit(400, {"erro": "Falta a chave do SerpApi."})
                    sec["serpapi"] = {
                        "key": key,
                        "amazon": bool(new_item["amazon"]) if "amazon" in new_item else current.get("amazon", True),
                        "shopping": bool(new_item["shopping"]) if "shopping" in new_item else current.get("shopping", True),
                        # Fica guardada como estava, para desligar a Amazon não desligar o Mercado Livre junto
                        "ml": bool(new_item["ml"]) if "ml" in new_item else serpapi.serpapi_ml_option(current),
                    }
            if "google" in datum:
                new_item = datum.get("google")
                key = re.sub(r"\s", "", str((new_item or {}).get("key") or ""))[:120]
                if key:
                    sec["google"] = {"key": key}
                elif not new_item:
                    sec.pop("google", None)
                with contextlib.suppress(OSError):
                    os.remove(map_mod.MAP_STORES)  # a próxima busca já usa (ou deixa de usar) o Google
            if wrong := google_quota.keep_own(sec, datum):
                return self.submit(400, {"erro": wrong})
            if "brave" in datum:
                new_item = datum.get("brave")
                key = re.sub(r"\s", "", str((new_item or {}).get("key") or ""))[:120]
                if key:
                    sec["brave"] = {"key": key}
                elif not new_item:
                    sec.pop("brave", None)
            if "tomtom" in datum:
                tomtom.keep_key(sec, datum["tomtom"])
            if "ml" in datum:
                new_item = datum.get("ml")
                if not new_item:
                    sec.pop("ml", None)
                else:
                    current = sec.get("ml") or {}
                    app = re.sub(r"\D", "", str(new_item.get("app_id") or ""))[:30]
                    password = re.sub(r"\s", "", str(new_item.get("secret") or ""))[:200]
                    back = str(new_item.get("url_retorno") or "").strip()[:300]
                    if not app:
                        return self.submit(400, {"erro": "Falta o App ID do Mercado Livre."})
                    if not re.match(r"https://[^\s/]+\.[^\s]+", back):
                        return self.submit(400, {"erro": "A URL de retorno precisa ser a mesma do app no Mercado Livre e começar com https://."})
                    same = current.get("app_id") == app
                    x = {"app_id": app, "secret": password or (current.get("secret") if same else ""), "url_retorno": back}
                    if same and current.get("url_retorno") == back and not password:  # a autorização continua valendo
                        x.update({k: current[k] for k in ("access_token", "refresh_token", "expira") if k in current})
                    sec["ml"] = x
                keys.write_secrets(sec)
                ml = sec.get("ml") or {}
                return self.submit(200, {"ok": True, "ml": {"app_id": str(ml.get("app_id") or ""), "tem_senha": bool(ml.get("secret")),
                                                           "url_retorno": str(ml.get("url_retorno") or ""), "conectado": mercado_livre.is_ml_enabled(),
                                                           "autorizar": mercado_livre.ml_authorize_url(ml)}})
            if datum.get("sentido") in meaning.GEMINI_MODES:  # Sem a chave própria (o «gemini» e o «chave» não valem mais)
                with state.cfg_lock:  # no diário, para a página que gravar com a revisão anterior não dar conflito
                    c = config.load_config()
                    c["sentido"] = datum["sentido"]
                    try:
                        journal._in_journal([{"tipo": "cfg", "chave": "sentido", "valor": datum["sentido"]}], config.write_config(c)["rev"])
                    except config.UnreadableData as e:
                        return self.submit(503, {"erro": str(e)})
            if "instagram" in datum:
                new_item = datum.get("instagram")
                key = re.sub(r"\s", "", str((new_item or {}).get("token") or ""))[:600]
                if key:
                    sec["instagram"] = {"token": key}  # a conta do Instagram é achada de novo no teste
                elif not new_item:
                    sec.pop("instagram", None)
            keys.write_secrets(sec)
            purchases.check_integration(config.load_config())  # A Hora de sair do CronologIA só vale com a chave do TomTom ou do Google
            correria.correria_check(config.load_config())  # O que depende de uma chave daqui (a Shopee, o Reclame Aqui) aparece ou sai na hora
            ch, al = sec.get("shopee") or {}, sec.get("aliexpress") or {}
            self.submit(200, {"ok": True, "shopee": {"app_id": str(ch.get("app_id") or ""), "tem_senha": bool(ch.get("secret"))},
                             "aliexpress": {"app_key": str(al.get("app_key") or ""), "tem_senha": bool(al.get("secret"))},
                             "serpapi": serpapi.serpapi_status(),
                             "google": {"tem_chave": bool((sec.get("google") or {}).get("key")), "limites": google_quota.for_screen()}, "tomtom": tomtom.status(),
                             "sentido": meaning.semantic_status(config.load_config()), "preco_bom": fair_price.good_price_state(config.load_config())})
        elif route == "/api/ofertas":
            datum = self._body()
            if datum is None:
                return None
            if not isinstance(datum.get("categorias"), list):
                return self.submit(400, {"erro": "Faltou a lista de categorias."})
            data_files.write_json(settings.OFFERS, datum)
            self.submit(200, {"ok": True})
        else:
            self._small_body(1)
            self.submit(404, {"erro": "Não encontrado"})
        return None

    def do_POST(self):
        if urllib.parse.urlsplit(self.path).path == "/api/integracao/ferramentas":
            return self._tools()
        if urllib.parse.urlsplit(self.path).path == "/api/integracao/sair":
            return self._leave()
        if urllib.parse.urlsplit(self.path).path == "/api/integracao/compras":
            return self._shopping()
        if not self._is_allowed():
            return None
        if self.refused({"/api/importar/planilha": "importar", "/api/versoes/restaurar": "restaurar", "/api/backup/restaurar": "restaurar",
                           "/api/zerar": "zerar", "/api/integracoes/ml/conectar": "chaves"}.get(urllib.parse.urlsplit(self.path).path)):
            return None
        if urllib.parse.urlsplit(self.path).path == "/api/acesso":
            datum = self._body(20000)
            return None if datum is None else self.about_access(lambda: ACCESS.do_change(self.headers.get("X-Remote-User-Id"), datum))
        if urllib.parse.urlsplit(self.path).path == "/api/sincronizar-lista":
            try:
                list_sync.sync_list()
            except settings.SearchError as e:
                state.SYNC["erro"] = str(e)
            except Exception as e:  # noqa: BLE001
                # como a volta de cada minuto, em vez de fechar a conexão
                state.SYNC["erro"] = settings.with_reason(state.NO_SYNC, e)
            return self.submit(200, {"sync": state.SYNC, "rev": int(config.load_config().get("rev") or 0)})
        if urllib.parse.urlsplit(self.path).path == "/api/memoria-ia":
            datum = self._body(4000)
            if datum is None:
                return None
            try:
                return self.submit(200, memory.memory_change(datum if isinstance(datum, dict) else {},
                                                     self.headers.get("X-Remote-User-Display-Name") or self.headers.get("X-Remote-User-Name") or ""))
            except ai_memory.MemoryFailure as e:
                return self.submit(400, {"erro": str(e)})
        if urllib.parse.urlsplit(self.path).path == "/api/voz":
            try:
                dimension = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                return self.submit(400, {"erro": "Tamanho do pedido inválido."})
            if dimension <= 0 or dimension > voice_input.MAX_BYTES + 4096:
                return self.submit(413, {"erro": "Fale até 2 minutos de cada vez."})
            try:
                return self.submit(200, speech.spoken_text(self.rfile.read(dimension)))
            except settings.SearchError as e:
                return self.submit(400, {"erro": str(e)})
        if urllib.parse.urlsplit(self.path).path == "/api/lojas-mapa/atualizar":
            datum = self._small_body(20000)
            if queue._is_busy() or price_test.PROBE["rodando"]:
                return self.submit(200, {"ok": False, "msg": "Espere a busca terminar." if state.SEARCH["rodando"] else "Estou testando as lojas. Espere terminar."})
            return self.submit(200, find.refresh_map_stores(datum))
        if urllib.parse.urlsplit(self.path).path == "/api/avisos/testar":  # O Testar no meu celular
            datum = self._small_body(2000)
            try:
                return self.submit(200, notices.testar_aviso(self.headers.get("X-Remote-User-Id"), datum.get("tipo")))
            except settings.SearchError as e:
                return self.submit(400, {"erro": str(e)})
        if urllib.parse.urlsplit(self.path).path == "/api/pago":  # O Quanto pagou? (e o Desfazer dele)
            datum = self._body(100000)
            if datum is None:
                return None
            try:
                return self.submit(200, spending.paid_undo(datum["desfazer"]) if datum.get("desfazer") else spending.store_paid(datum))
            except settings.SearchError as e:
                return self.submit(400, {"erro": str(e)})
            except Exception as e:  # noqa: BLE001  (o disco cheio)
                return self.submit(500, {"erro": settings.with_reason("Não consegui guardar o preço. Tente de novo.", e)})
        if urllib.parse.urlsplit(self.path).path == "/api/clube/beneficios":
            datum = self._small_body(2000)
            if not options.is_ai_enabled():
                return self.submit(409, {"erro": options.AI_DISABLED})
            try:
                return self.submit(200, benefits.club_benefits(datum))
            except settings.SearchError as e:
                return self.submit(400, {"erro": str(e)})
        if urllib.parse.urlsplit(self.path).path == "/api/regiao/atualizar":
            datum = self._small_body(2000)
            if queue._is_busy():
                return self.submit(200, {"ok": False, "msg": "Espere a busca terminar."})
            return self.submit(200, find.refresh_region(datum))
        if urllib.parse.urlsplit(self.path).path == "/api/lojas-mapa/testar-loja":
            datum = self._small_body(10000)
            if price_test.PROBE.get("rodando"):
                return self.submit(409, {"ok": False, "msg": "Já tem um teste rodando. Espere ele terminar."})
            cat_id, rid = str(datum.get("categoria") or ""), str(datum.get("rede") or "")[:80]
            if (cat_id not in price_test.TEST_TERM and cat_id != "online") or not rid:
                return self.submit(400, {"ok": False, "msg": "Loja inválida."})
            price_test.PROBE["rodando"] = True
            threading.Thread(target=price_test.probe_store, args=(config.load_config(), cat_id, rid), daemon=True).start()
            return self.submit(200, {"ok": True})
        if urllib.parse.urlsplit(self.path).path == "/api/preco-bom":  # «Esse preço está bom?» de uma oferta (id) ou de um preço
            d = self._small_body(10000)
            cfg_pb = config.load_config()
            if d.get("id"):
                _, o, _ = compare.find_offer(str(d["id"])[:200])
                if not o:
                    return self.submit(200, {"ok": False, "msg": compare.OFFER_GONE})
                t = compare.offer_size(o)
                return self.submit(200, fair_price.good_price(cfg_pb, compare.offer_term(o.get("produto")), o.get("preco_oferta"), offers.size_txt(t) if t else None))
            return self.submit(200, fair_price.good_price(cfg_pb, d.get("produto"), d.get("preco"), d.get("tamanho")))
        if urllib.parse.urlsplit(self.path).path == "/api/rotas/roteiro":  # A melhor ordem das lojas do Roteiro
            ids = self._small_body(10000).get("ids")
            ro = google_routes.itinerary_route(config.load_config(), data_files.read_json(settings.OFFERS, {}) or {}, [str(x) for x in ids][:25] if isinstance(ids, list) else [])
            return self.submit(200, ro or {"erro": google_routes.erro_das_rotas()})
        if urllib.parse.urlsplit(self.path).path == "/api/integracoes/testar":
            serv = self._small_body(10000).get("servico")
            if serv == "sentido":  # O Pelo CorrerIA (a chave própria, «gemini», saiu)
                return self.submit(200, meaning.testar_sentido())
            testes = {"google": google_routes.testar_google, "tomtom": google_routes.testar_tomtom, "instagram": instagram.testar_instagram, "brave": sites.testar_brave, "ml": mercado_livre.testar_ml, "serpapi": serpapi.testar_serpapi,
                      "aliexpress": aliexpress.testar_aliexpress, "shopee": shopee.testar_shopee}
            serv = serv if isinstance(serv, str) and serv in testes else "shopee"
            r = testes[serv]()
            keys.note_refusal(serv, r)
            return self.submit(200, dict(r, **keys.key_refusal(serv)))
        if urllib.parse.urlsplit(self.path).path == "/api/integracoes/ml/conectar":
            datum = self._body()
            if datum is None:
                return None
            try:
                mercado_livre.ml_connect((datum or {}).get("codigo"))
            except settings.SearchError as e:
                return self.submit(400, {"ok": False, "msg": str(e)})
            except Exception as e:  # noqa: BLE001
                return self.submit(400, {"ok": False, "msg": settings.with_reason("Não consegui conectar. Tente de novo.", f"Mercado Livre: {e}")})
            return self.submit(200, mercado_livre.testar_ml())
        if urllib.parse.urlsplit(self.path).path == "/api/ler-encarte":
            datum = self._body(settings.MAX_PHOTOS_BODY)
            if datum is None:
                return None
            if not options.is_ai_enabled():
                return self.submit(400, {"erro": options.AI_DISABLED})
            job = reading.flyer_starts(datum)
            if not job:
                return self.submit(400, {"erro": "Escolha as fotos do encarte e diga de qual loja é."})
            return self.submit(202, {"id": job})
        if urllib.parse.urlsplit(self.path).path == "/api/versoes/guardar":
            datum = self._body(optional=True)
            if datum is None:
                return None
            # o Importar junta o arquivo à lista na tela: é aqui, na cópia feita antes, que o servidor diz se a pessoa pode
            if datum.get("motivo") == "importar" and self.refused("importar", read_body=True):
                return None
            reason = datum.get("motivo") if datum.get("motivo") in ("importar", "limpar") else "auto"  # os que a tela pede; os outros são do servidor
            try:
                return self.submit(200, {"nome": versions.store_version(reason, force=True)})
            except OSError as e:
                return self.submit(500, {"erro": settings.with_reason("Não consegui guardar a cópia. Veja se há espaço livre no Home Assistant e tente de novo.", e)})
        if urllib.parse.urlsplit(self.path).path == "/api/backup":
            try:
                backup.create_backup()
            except settings.SearchError as e:
                return self.submit(400, {"erro": str(e)})
            return self.submit(200, {"ok": True, **backup.screen_backups()})
        if urllib.parse.urlsplit(self.path).path == "/api/backup/restaurar":
            datum = self._body()
            if datum is None:
                return None
            try:
                new_item = backup.restore_backup(datum.get("nome"))
                if list_sync.sync_enabled(new_item):
                    list_sync._sync_soon()
                return self.submit(200, {"ok": True, "config": new_item})
            except settings.SearchError as e:
                return self.submit(400, {"erro": str(e)})
        if urllib.parse.urlsplit(self.path).path == "/api/cor":
            datum = self._body()
            if datum is None:
                return None
            try:
                rev = options.write_color(datum.get("cor"), datum.get("cor_dia"))
            except config.UnreadableData as e:
                return self.submit(503, {"erro": str(e)})
            journal._of_page(rev, self._page())  # o Salvar seguinte desta página não dá conflito por causa da cor
            return self.submit(200, {"ok": True, "rev": rev})
        if urllib.parse.urlsplit(self.path).path == "/api/graficos/ordem":  # a Ordem dos cartões: A dos Gráficos; A do Relatório
            datum = self._body()
            if datum is None:
                return None
            try:
                rev, new_item = options.write_card_order(datum)
            except ValueError:
                return self.submit(400, {"erro": "Pedido inválido."})
            except config.UnreadableData as e:
                return self.submit(503, {"erro": str(e)})
            journal._of_page(rev, self._page())
            return self.submit(200, dict(new_item, ok=True, rev=rev))
        if urllib.parse.urlsplit(self.path).path == "/api/dados/entendi":  # O aviso da versão que voltou sai para a casa toda
            self._small_body(2000)
            config.forget_return()
            return self.submit(200, {"ok": True, "dados": config.notice_data()})
        if urllib.parse.urlsplit(self.path).path == "/api/zerar":
            new_item = export.reset()
            if list_sync.sync_enabled(new_item):  # O que o app pôs na lista do Home Assistant sai de lá agora, não na próxima volta
                list_sync._sync_soon()
            return self.submit(200, {"ok": True, "config": new_item})
        if urllib.parse.urlsplit(self.path).path == "/api/importar/planilha":
            datum = self._body(limit=settings.MAX_BODY * 4)
            if datum is None:
                return None
            try:
                return self.submit(200, export.read_sheet_file(base64.b64decode(str(datum.get("xlsx") or ""), validate=False)))
            except settings.SearchError as e:
                return self.submit(400, {"erro": str(e)})
            except ValueError as e:  # o base64 ou o texto de dentro da planilha estragado
                return self.submit(400, {"erro": settings.with_reason(settings.DAMAGED, e)})
        if urllib.parse.urlsplit(self.path).path == "/api/versoes/restaurar":
            datum = self._body()
            if datum is None:
                return None
            try:
                new_item = versions.restore_version(datum.get("nome"))
                if list_sync.sync_enabled(new_item):  # a lista volta também para a do Home Assistant
                    list_sync._sync_soon()
                return self.submit(200, {"ok": True, "config": new_item})
            except settings.SearchError as e:
                return self.submit(400, {"erro": str(e)})
        if urllib.parse.urlsplit(self.path).path == "/api/testar-ia":
            datum = self._body(optional=True)
            if datum is None:
                return None
            try:
                return self.submit(200, requests.testar_ia("fotos" if datum.get("uso") == "fotos" else "busca"))
            except settings.SearchError as e:
                return self.submit(200, {"ok": False, "msg": str(e)})
        if urllib.parse.urlsplit(self.path).path == "/api/chat":
            datum = self._body(settings.MAX_CHAT_BODY)  # Com o clipe, as fotos ou o PDF vêm junto
            if datum is None:
                return None
            try:
                return self.submit(200, conversation.talk(datum))
            except settings.SearchError as e:
                return self.submit(400, {"erro": str(e)})
        if urllib.parse.urlsplit(self.path).path == "/api/ler-lista":
            datum = self._body(settings.MAX_PHOTOS_BODY)
            if datum is None:
                return None
            if not options.is_ai_enabled():
                return self.submit(400, {"erro": options.AI_DISABLED})
            job = reading.reading_starts(datum)
            if not job:
                return self.submit(400, {"erro": "Escolha uma foto ou cole o texto da mensagem."})
            return self.submit(202, {"id": job})
        route = urllib.parse.urlsplit(self.path).path
        if route == "/api/genericos":  # Os genéricos e o preço máximo por lei dos remédios da lista
            datum = self._body()
            if datum is None:
                return None
            items = datum.get("itens") if isinstance(datum, dict) else None
            if not isinstance(items, list):
                return self.submit(400, {"erro": "Mande itens."})
            generics.cmed_start(config.load_config(), once_more=datum.get("de_novo") is True)
            return self.submit(200, generics.generics(allergy._allerg_items([dict(i, produto=i["produto"][:120]) for i in items[:400] if isinstance(i, dict) and isinstance(i.get("produto"), str) and i["produto"].strip()])))
        if route == "/api/tabelas":  # Dados › Tabelas › Atualizar agora
            if self._body(optional=True) is None:
                return None
            return self.submit(200, official_tables.refresh_now())
        if route == "/api/alergias":  # O que da lista alguém da casa não pode comer
            datum = self._body()
            if datum is None:
                return None
            items = datum.get("itens") if isinstance(datum, dict) else None
            if not isinstance(items, list):
                return self.submit(400, {"erro": "Mande itens."})
            return self.submit(200, allergy.allergies(allergy._allerg_items([dict(i, produto=i["produto"][:120]) for i in items[:400] if isinstance(i, dict) and isinstance(i.get("produto"), str) and i["produto"].strip()])))
        if route in ("/api/fotos-da-lista", "/api/foto-item"):
            datum = self._body()
            if datum is None:
                return None
            datum = datum if isinstance(datum, dict) else {}
            if route == "/api/foto-item":
                try:
                    return self.submit(200, {"id": purchase_photos.stashes(backup.ITEM_PHOTOS, datum.get("foto"), config.raw_config())})
                except ValueError as e:
                    return self.submit(400, {"erro": str(e)})
                except OSError as e:
                    settings.log(f"foto do item: {e}")
                    return self.submit(507, {"erro": "Não consegui guardar a foto. Veja se há espaço livre no Home Assistant."})
            names = datum.get("nomes")
            if not isinstance(names, list):
                return self.submit(400, {"erro": "Mande nomes."})
            return self.submit(200, inventory.list_photos([n[:120] for n in names[:400] if isinstance(n, str) and n.strip()]))
        if route == "/api/em-casa":  # O que da lista a casa já tem
            datum = self._body()
            if datum is None:
                return None
            names = datum.get("nomes") if isinstance(datum, dict) else None
            if not isinstance(names, list):
                return self.submit(400, {"erro": "Mande nomes."})
            return self.submit(200, at_home.at_home([n[:120] for n in names[:400] if isinstance(n, str) and n.strip()]))
        if route == "/api/reposicao/comprado":
            # O Comprei hoje avisa o InventarIA (o consumível de lá volta a contar de hoje, com a duração dita aqui)
            datum = self._body()
            if datum is None:
                return None
            days = datum.get("dias") if isinstance(datum, dict) else None
            if days is not None and (isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= 3650):
                return self.submit(400, {"erro": "dias vale de 1 a 3650."})
            if not isinstance(datum, dict) or len(text.norm(datum.get("nome") or "")) < 2:
                return self.submit(400, {"erro": "Mande nome."})
            return self.submit(200, inventory.inventaria_comprado(datum.get("nome"), days, *inventory._page_notice(datum)))
        if route == "/api/reposicao/desfeito":  # O Desfazer do Comprei hoje, com o Dura até de antes da compra
            datum = self._body()
            if datum is None:
                return None
            datum = datum if isinstance(datum, dict) else {}
            name, until = " ".join(str(datum.get("nome") or "").split())[:120], datum.get("dura_ate")
            if len(text.norm(name)) < 2 or until != "" and not (isinstance(until, str) and dates.data_ok(until)):
                return self.submit(400, {"erro": "Mande nome e dura_ate (AAAA-MM-DD, ou vazio)."})
            return self.submit(200, inventory.inventaria_desfazer(name, until, *inventory._page_notice(datum)))
        if route == "/api/limpar-preco":  # Limpa os preços e o que foi pesquisado de um item
            datum = self._body()
            if datum is None:
                return None
            try:
                return self.submit(200, shopping_list.clear_item_price((datum or {}).get("produto")))
            except ValueError as e:
                return self.submit(400, {"erro": str(e)})
        if route == "/api/avaliar":  # O Avaliar (de_novo: pergunta outra vez, mesmo com a guardada)
            datum = self._body()
            if datum is None:
                return None
            return self.submit(*reviews.request_rating(datum.get("produto"), datum.get("atual"), datum.get("de_novo") is True))
        if route == "/api/ofertas/da-lista":  # O «Está na sua lista» e o Só o que está na lista das Ofertas
            datum = self._body()
            if datum is None:
                return None
            items = datum.get("itens") if isinstance(datum.get("itens"), list) else []
            return self.submit(200, {"da_lista": offers.offers_on_list(config.load_config(), data_files.read_json(settings.OFFERS, {}) or {}, [x for x in items if isinstance(x, str)][:500])})
        if route in ("/api/marcas", "/api/marcas/escolher", "/api/gostos"):
            datum = self._body()
            if datum is None:
                return None
            if route == "/api/gostos":  # o amar e o odiar da linha, gravados no InventarIA
                return self.submit(*tastes.mark_taste(datum))
            name = " ".join(str(datum.get("item") or "").split())[:120]
            if not name:
                return self.submit(400, {"erro": "Mande o item."})
            if route == "/api/marcas/escolher":
                try:
                    return self.submit(200, dict(brands.choose_brand(name, str(datum.get("chave") or "")), ok=True))
                except ValueError as e:
                    return self.submit(400, {"erro": str(e)})
            # o Buscar item: o item com marca segue a busca de sempre (a página decide pelo generico: false)
            if datum.get("so_generico") and not brands.generic_item(name, config.load_config()):
                return self.submit(200, {"item": name, "generico": False})
            if not config.raw_config().get("cep"):
                return self.submit(400, {"erro": "Salve o CEP em Configurações › Casa antes de buscar."})
            return self.submit(202, dict(generics.generics_only(brands.request_brands(name, once_more=datum.get("de_novo") is True), datum.get("genericos_de")), generico=True))
        if route == "/api/carrinho":  # Os itens de uma parada do roteiro no carrinho do site da loja
            datum = self._body()
            if datum is None:
                return None
            try:
                return self.submit(200, cart.simulate_cart(config.load_config(), datum.get("loja"), datum.get("itens")))
            except settings.SearchError as e:
                return self.submit(400, {"erro": str(e)})
            except Exception as e:  # noqa: BLE001
                return self.submit(502, {"erro": settings.with_reason(cart.CART_MUTED, e)})
        if route == "/api/reclame-aqui":  # A nota da loja da internet, do Comparar preço
            datum = self._body()
            if datum is None:
                return None
            name = text.clipped_text(datum.get("loja"), 80)
            if not name:
                return self.submit(400, {"erro": "Mande a loja."})
            try:
                return self.submit(200, dict(store_rating.reclame_aqui(name, datum.get("link")), ok=True))
            except serpapi.SerpApiError as e:
                return self.submit(200, {"ok": False, "msg": str(e)})
        if route == "/api/site-da-loja":  # Desde quando o site da loja existe, na janela dela
            datum = self._body()
            if datum is None:
                return None
            name = text.clipped_text(datum.get("loja"), 80)
            if not name:
                return self.submit(400, {"erro": "Mande a loja."})
            try:
                return self.submit(200, dict(site_age.store_since(name, datum.get("link")), ok=True))
            except site_age.MutedSite as e:
                return self.submit(200, {"ok": False, "msg": settings.with_reason(site_age.SITE_MUTED, e)})
        if route not in ("/api/buscar", "/api/buscar-itens", "/api/comparar"):
            self._small_body(1)  # o corpo jogado fora antes do 404: no Windows, a conexão cairia antes da resposta
            return self.submit(404, {"erro": "Não encontrado"})
        target, args = search_run.fetch, ()
        if route == "/api/comparar":
            datum = self._body()
            if datum is None:
                return None
            oid = datum.get("id")
            if not isinstance(oid, str) or not compare.find_offer(oid)[1]:
                return self.submit(400, {"erro": compare.OFFER_GONE})
            target, args = compare.compare_offer, (oid,)
        if route == "/api/buscar-itens":
            datum = self._body()
            if datum is None:
                return None
            names = {text.norm(n): n for n in shopping_list.list_names(config.raw_config())}
            request_list = [i for i in datum.get("itens") or [] if isinstance(i, str)] if isinstance(datum.get("itens"), list) else []
            items = list(dict.fromkeys(names[text.norm(i)] for i in request_list if text.norm(i) in names))
            if not items:
                return self.submit(400, {"erro": "Esse item não está na lista."})
            target, args = queue.search_items, (items[:focused.MAX_FOCUSED],)
        if not config.raw_config().get("cep"):
            return self.submit(400, {"erro": "Salve o CEP em Configurações › Casa antes de buscar."})
        # Nada é recusado; o que não começa agora entra na fila (veja request_search)
        if target is queue.search_items:
            return self.submit(202, {"ok": True, "itens": queue.request_search("itens", args[0])})
        self.submit(202, {"ok": True, "fila": queue.request_search("comparar" if target is compare.compare_offer else "tudo", args[0] if args else None) == "fila"})
        return None


def main():
    os.makedirs(settings.DATA, exist_ok=True)
    config.open_datastore()
    settings.log("chave do Home Assistant: " + ("encontrada" if home_assistant.ha_token() else "AUSENTE (a busca e a lista do HA não vão funcionar)"))
    threading.Thread(target=list_sync.sync_loop, daemon=True).start()
    threading.Thread(target=backup.backup_loop, daemon=True).start()  # O Criar backup sozinho
    threading.Thread(target=official_tables.loop, daemon=True).start()  # Dados › Tabelas, uma vez por semana
    threading.Thread(target=ACCESS.loop, daemon=True).start()  # Quem abre, para os outros apps e o menu do Home Assistant
    correria.publish_to_correria()  # o endereço e a versão de agora (ou apaga o arquivo, se desligado)
    purchases.publish_integration()  # O das compras (o InventarIA e o CronologIA), com algum deles ligado em Opções › Reposição
    meaning.gemini_migrate()  # A chave própria do Gemini saiu
    threading.Thread(target=requests.migrate_ai_option, daemon=True).start()  # A opção da aba Configuração saiu (à parte: o Supervisor pode demorar)
    tastes.home_tastes(already=True)  # Já lendo, para a primeira página vir com os amados e os odiados
    server = Server(("0.0.0.0", settings.PORT), Panel)
    settings.log(f"painel no ar na porta {settings.PORT}; dados em {settings.DATA}")
    server.serve_forever()


if __name__ == "__main__":
    main()
