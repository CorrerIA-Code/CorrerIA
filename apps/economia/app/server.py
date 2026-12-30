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
    moved_app.receber(settings.DATA, settings.SHARE, "economia", settings.log)

from shared.http_app import Pedido, Servidor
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
from services import charts_economia as graficos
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
ACESSO = access_control.Acesso(settings.DATA, settings.SHARE_CASA, os.path.basename(settings.SHARE.rstrip("/")), lambda comando: ws_ha.perguntar(settings.HA_WS, home_assistant.token_ha(), comando), todos=False, dev=settings.ALLOW_ALL)


# ---------- HTTP ----------
class Painel(Pedido):
    APP = "EconomIA"

    @property
    def DEV(self):  # no computador de quem programa, sem o Home Assistant
        return settings.ALLOW_ALL

    @property
    def ACESSO(self):  # quem abre este app
        return ACESSO
    server_version = "EconomIA/" + settings.VERSAO
    perguntar_ha = staticmethod(lambda comando: ws_ha.perguntar(settings.HA_WS, home_assistant.token_ha(), comando))

    def log_message(self, fmt, *args):
        pass

    def _permitido(self):
        if settings.ALLOW_ALL or self.client_address[0] in settings.INGRESS_IPS:
            # O endereço da tela, para o Adicionar do CorrerIA. O Home Assistant 2027.12 manda só o X-Forwarded-Prefix, igual; com os dois, o de
            # sempre (um Home Assistant mais velho deixa passar o do navegador)
            correria.anotar_tela(self.headers.get("X-Ingress-Path") or self.headers.get("X-Forwarded-Prefix"))
            return self.liberado()
        # O corpo (até 1 MB) é lido antes do 403: deixado na conexão, no Windows ela cai antes da resposta
        self.descartar(teto=1024 * 1024)
        self.enviar(403, {"erro": "Acesso só pelo Home Assistant."})
        return False

    def _corpo_pequeno(self, limite):
        """O corpo de uma rota que aceita o pedido vazio ou estragado como {}: lido (ou jogado fora, se passa do limite) sempre antes da
        resposta. Deixado na conexão, no Windows ela cai (RST)."""
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:  # o tamanho não diz onde o corpo acaba: a conexão fecha depois da resposta
            self.close_connection = True
            return {}
        if n <= 0:
            return {}
        if n >= limite:
            self.descartar(n)
            return {}
        try:
            dado = json.loads(self.rfile.read(n) or b"{}")
        except (ValueError, OSError):
            return {}
        return dado if isinstance(dado, dict) else {}

    def _corpo(self, limite=settings.MAX_BODY, opcional=False):
        try:
            tamanho = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            tamanho = -1
        if tamanho == 0 and opcional:
            return {}
        if tamanho < 0:
            self.enviar(400, {"erro": "Tamanho do pedido inválido."})
            return None
        if tamanho == 0:
            self.enviar(400, {"erro": "O pedido veio vazio."})
            return None
        if tamanho > limite:
            self.descartar(tamanho)
            self.enviar(413, {"erro": "O pedido é grande demais."})
            return None
        try:
            dado = json.loads(self.rfile.read(tamanho).decode("utf-8"))
        except ValueError:
            dado = None
        if not isinstance(dado, dict):
            self.enviar(400, {"erro": "Conteúdo inválido."})
            return None
        return dado

    def _ferramentas(self):
        """O CorrerIA, de outro contêiner do Home Assistant, com a chave de share/economia/correria.json (sem a IA daqui)."""
        if config.dados_nao_abriram() and correria.correria_autorizado(self.headers):  # O erro, não uma lista vazia
            self._corpo_pequeno(1)
            return self.enviar(503, {"erro": config.NAO_ABRIU_TXT})
        if not correria.correria_ligada() or not correria.correria_autorizado(self.headers):
            return self.enviar(401, {"erro": "Chave inválida ou CorrerIA desligado no EconomIA."})
        if self.command == "GET":
            cfg = config.ler_config()
            return self.enviar(200, {"instrucoes": correria.instrucoes_correria(cfg), "ferramentas": correria.ferramentas_ligadas(cfg)})
        dado = self._corpo(limite=60 * 1024 * 1024)  # Com a foto de ler_arquivo (até 6 fotos de 6 MB, em base64)
        if dado is None:
            return None
        if not isinstance(dado, dict):
            return self.enviar(400, {"erro": "Mande {nome, argumentos}."})
        nome = str(dado.get("nome") or "")
        if nome not in assistant_run.FERR_IMPL:
            return self.enviar(404, {"erro": f"Ferramenta desconhecida: {nome[:40]}. Vale: " + ", ".join(assistant_run.FERR_IMPL) + "."})
        cliente = str(dado.get("cliente") or self.headers.get("X-App") or "CorrerIA")[:40]
        try:
            texto = assistant_run.usar_ferramenta(nome, dado.get("argumentos"), cliente, anexo=dado.get("anexo"),
                                    anexos=dado.get("anexos") if isinstance(dado.get("anexos"), list) else None)
        except schema.ErroFerramenta as e:
            return self.enviar(400, {"erro": str(e)})
        except Exception as e:  # noqa: BLE001
            # um erro inesperado responde, em vez de fechar a conexão
            settings.log(f"ferramenta {nome}: {type(e).__name__}: {e}")
            return self.enviar(500, {"erro": "O EconomIA falhou ao fazer isso. Tente de novo; se repetir, veja o Registro do EconomIA."})
        # O Agora do CorrerIA pede a cada minuto: não conta como uso; os indicadores, só com os gráficos
        if nome != "agora" and not (nome == "indicadores" and not (dado.get("argumentos") or {}).get("graficos")):
            correria.CORRERIA_USO["ultimo"] = {"app": cliente, "em": dates.agora(), "nome": nome}
        return self.enviar(200, {"texto": texto})

    def _compras(self):
        """O InventarIA, o CronologIA e o MemorIA, de outro contêiner do Home Assistant, com a chave de share/economia/integracao.json."""
        if config.dados_nao_abriram() and purchases.integracao_autorizada(self.headers):
            self._corpo_pequeno(1)
            return self.enviar(503, {"erro": config.NAO_ABRIU_TXT})
        app = purchases.compras_quem(self.headers)
        if app not in purchases.compras_ligadas(config.ler_config()) or not purchases.integracao_autorizada(self.headers):
            self._corpo_pequeno(1)
            opcoes = " ou ".join([purchases.COMPRAS_APPS[app][1]] if app else [o for _, o in purchases.COMPRAS_APPS.values()])
            return self.enviar(401, {"erro": f"O EconomIA recusou. Lá, ligue Mais › Configurações › Opções › {opcoes}."})
        if app == "InventarIA":  # Os consumíveis podem ter mudado agora mesmo (um criado, um com outro nome ou, no Juntar, com os
            inventory.consumiveis_inventaria()  # nomes de dois): lidos antes de responder
        if self.command == "GET":
            nome = " ".join((urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("nome") or [""])[0].split())[:120]
            if len(text.norm(nome)) < 2:
                return self.enviar(400, {"erro": "Mande nome."})
            return self.enviar(200, purchases.compras_de(nome, app=app))
        dado = self._corpo()
        if dado is None:
            return None
        if not isinstance(dado, dict):
            return self.enviar(400, {"erro": "Mande {nome, acao}."})
        try:
            return self.enviar(200, purchases.compras_fazer(dado, app))
        except schema.ErroFerramenta as e:
            return self.enviar(400, {"erro": str(e)})

    def _limpeza(self):
        """O CronologIA pergunta os produtos de limpeza que faltam, com a chave de share/economia/integracao.json."""
        cfg = config.ler_config()
        if purchases.compras_quem(self.headers) != "CronologIA" or "CronologIA" not in purchases.compras_ligadas(cfg) or not purchases.integracao_autorizada(self.headers):
            return self.enviar(401, {"erro": f"O EconomIA recusou. Lá, ligue Mais › Configurações › Opções › {purchases.COMPRAS_APPS['CronologIA'][1]}."})
        if config.dados_nao_abriram():
            return self.enviar(503, {"erro": config.NAO_ABRIU_TXT})
        return self.enviar(200, {"versao": settings.VERSAO, "produtos": purchases.limpeza_falta(cfg)})

    def _sair(self):
        """O CronologIA pede o lugar e o tempo de carro de um compromisso, com a chave de share/economia/integracao.json."""
        if not google_routes.sair_ligado(config.ler_config()) or not purchases.integracao_autorizada(self.headers):
            self._corpo_pequeno(1)
            return self.enviar(401, {"erro": f"O EconomIA recusou. Lá, ligue {google_routes.SAIR_ONDE}."})
        dado = self._corpo()
        if dado is None:
            return None
        if not isinstance(dado, dict):
            return self.enviar(400, {"erro": "Mande {local}."})
        try:
            return self.enviar(200, google_routes.hora_de_sair(dado))
        except schema.ErroFerramenta as e:
            return self.enviar(400, {"erro": str(e)})

    def do_GET(self):
        if urllib.parse.urlsplit(self.path).path == "/api/integracao/ferramentas":
            return self._ferramentas()
        if urllib.parse.urlsplit(self.path).path == "/api/integracao/compras":
            return self._compras()
        if urllib.parse.urlsplit(self.path).path == "/api/integracao/limpeza":
            return self._limpeza()
        if not self._permitido():
            return None
        rota = urllib.parse.urlsplit(self.path).path
        if rota in ("/", "/index.html") or rota.startswith("/fonts/"):
            self.arquivo(settings.WWW, rota)
        elif rota == "/api/estado":
            cfg_e = config.config_cru()
            # Os amados e os odiados do InventarIA; Sem esperar por ele (None: a página pede de novo depois)
            gostos_ja = tastes.gostos_casa(cfg_e, ja=True)
            gostos = gostos_ja or tastes.SEM_GOSTOS
            of_e = tastes.sem_odiados(data_files.ler_json(settings.OFERTAS), cfg_e, gostos)
            self.enviar(200, {
                "config": cfg_e or None,
                "dados": config.dados_aviso(),  # O arquivo dos dados que estragou
                "sem_banco": bool(documents.BANCO.falhou),  # Os dados não passaram para o banco e seguem nos arquivos de antes
                "ofertas": of_e,
                "amados": tastes.amados_da_lista(cfg_e, of_e, gostos),
                "comparacoes": compare.comparacoes_da_tela(),  # Com o dia nos preços de um site novo
                "tabelas": official_tables.for_screen(), "nomes_dos_clubes": official_tables.club_names(), "lojas_online": official_tables.TABLES.data(official_tables.STORES), "folhetos": {"sites": flyer_sites.for_screen(), "sem_desde": weekly.none_since(cfg_e or {})},  # Dados › Tabelas, o Sou do clube e a aba Online
                "farmacia_popular": popular_pharmacy.de_graca_tela(cfg_e, of_e),  # O que sai de graça lá
                "carrinho": sorted(v["nome"] for v in stores_direct.todas_diretas().values() if v.get("nome")),  # As lojas com o Simular carrinho
                "usuario":self.headers.get("X-Remote-User-Display-Name") or self.headers.get("X-Remote-User-Name") or None,
                "busca": state.BUSCA,
                "sync": state.SYNC,
                "uso_ia": usage.uso_resumo(),
                "clubes": data_files.ler_json(benefits.CLUBES_FILE, {}) or {},
                "buscas": offers_page.buscas_dos_sites(),
                "similares": results.similares_salvos(cfg_e),
                "parecidos": data_files.ler_json(loose.PARECIDOS, {}) or {},  # Item -> lojas onde veio pela busca solta
                "procurados": data_files.ler_json(silent_stores.PROCURADOS, {}) or {},  # Onde o Buscar item procurou cada item
                "precos_dia": price_history.precos_da_tela(),
                "baixas": price_history.baixas_da_casa(cfg_e or {}),
                "correria": {"ligada": correria.correria_ligada(), "ultimo": correria.CORRERIA_USO["ultimo"]},
                "atalho": correria.atalho(),
                "reclame_aqui": bool(serpapi.serpapi_chave()),  # A nota da loja da internet no Comparar preço
                "sem_resposta": silent_stores.sem_resposta(),  # As lojas que não respondem há duas buscas ou mais
                "pela_api": serpapi.pela_api(),
                **({"gostos_depois": True} if gostos_ja is None else {}),
            })
        elif rota == "/api/todos":
            try:
                self.enviar(200, {"listas": home_assistant.listas_ha()})
            except settings.ErroBusca as e:
                self.enviar(502, {"erro": str(e)})
        elif rota == "/api/busca":
            self.enviar(200, queue.estado_busca())
        elif rota == "/api/reposicao/fontes":
            fontes = inventory.reposicao_fontes()
            if not access_control.abre(settings.SHARE_CASA, "inventario", self.headers.get("X-Remote-User-Id")):  # A ficha lá, só para quem abre o InventarIA
                fontes["inventario"].pop("painel", None)
            self.enviar(200, fontes)
        elif rota == "/api/acesso":
            self.sobre_acesso(lambda: ACESSO.estado(self.headers.get("X-Remote-User-Id")))
        elif rota == "/api/limite":  # A lista cabe no mês?
            self.enviar(200, month_limit.limite_mercado())
        elif rota == "/api/reposicao/foto":  # A miniatura do consumível do InventarIA, pela rota daqui
            iid = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("id") or [""])[0]
            cfg_f = config.ler_config()
            d = inventory.foto_inventaria(iid) if restock.repor_ligado(cfg_f, "inventario") or restock.repor_ligado(cfg_f, "fotos") else None
            if d:
                self.enviar(200, d, "image/jpeg", {"Cache-Control": "private, max-age=3600"})
            else:
                self.enviar(404, {"erro": "Sem foto."})
        elif rota == "/api/foto-item":  # A que a pessoa pôs no item
            d = purchase_photos.abre(backup.FOTOS_ITEM, (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("id") or [""])[0])
            if d:
                self.enviar(200, d, "image/jpeg", {"Cache-Control": "private, max-age=86400"})
            else:
                self.enviar(404, {"erro": "Sem foto."})
        elif rota == "/api/uso-ia":
            self.enviar(200, usage.uso_resumo())
        elif rota == "/api/cep":  # O endereço do CEP (a BrasilAPI), para o campo preencher o resto
            g = postal_code.cep_endereco((urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("cep") or [""])[0])
            self.enviar(200, dict(g, ok=not g.get("nada"), endereco=postal_code.endereco_txt(g)) if g else {"ok": False})
        elif rota in ("/api/graficos", "/api/relatorio.pdf") and config.dados_nao_abriram():  # O porquê, não os zeros de uma casa vazia
            self.enviar(503, {"erro": config.NAO_ABRIU_TXT})
        elif rota == "/api/graficos":  # Mais › Gráficos e Mais › Relatório, com o SVG pronto; Na largura do cartão
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            self.enviar(200, graficos.para_tela(numbers.dados_graficos(), *((q.get(k) or [None])[0] for k in ("larg", "cheia"))))
        elif rota == "/api/relatorio.pdf":  # O Baixar PDF do Relatório (o app do Home Assistant não imprime)
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            cor, tinta = [(x if re.fullmatch(r"#[0-9a-fA-F]{6}", x) else "") for x in ((q.get(k) or [""])[0].strip() for k in ("cor", "tinta"))]
            d = numbers.dados_graficos()
            corpo = graficos.gerar_pdf(d, cor=cor or "#8BD45F", tinta=tinta, itens=(q.get("itens") or ["0"])[0] == "1", quando=dates.br_data(dates.hoje_br()),
                                       cartoes=graficos.cartoes_a_mostrar(config.ler_config(), "relatorio"))
            self.enviar(200, corpo, "application/pdf", extra={"Content-Disposition": f'attachment; filename="{graficos.nome_arquivo(d)}"'})
        elif rota == "/api/combustivel":  # Os preços dos postos da cidade (ANP); ?buscar=1 atualiza se está velho
            self.enviar(200, fuel.combustivel_estado(buscar="buscar=1" in urllib.parse.urlsplit(self.path).query))
        elif rota == "/api/memoria-ia":  # A Memória da IA, de todos os apps
            self.enviar(200, memory.memoria_estado())
        elif rota == "/api/avisos/pessoas":  # O Quem recebe
            try:
                self.enviar(200, {"pessoas": notices.pessoas_aviso(self.headers.get("X-Remote-User-Id"))})
            except Exception as e:  # noqa: BLE001
                self.enviar(200, {"pessoas": None, "erro": str(e) if isinstance(e, settings.ErroBusca) else "Não consegui ver as pessoas da casa."})
        elif rota == "/api/voz/status":
            if "novo=1" in urllib.parse.urlsplit(self.path).query:  # O Verificar de novo do Falar: lê os motores de novo, sem esperar o minuto
                speech.VOZ.cache = None
            self.enviar(200, speech.voz_status())
        elif rota == "/api/rotas":  # De carro, pelo Routes (a ida de cada loja acompanhada)
            cfg_r = config.ler_config()
            lojas_r = google_routes.rotas_lojas(cfg_r, data_files.ler_json(settings.OFERTAS, {}) or {})
            self.enviar(200, {"ligado": google_routes.tem_rotas(), "lojas": lojas_r, "erro": google_routes.erro_das_rotas(), "tomtom": bool(tomtom.key())})
        elif rota == "/api/integracoes":
            ch = keys.segredos().get("shopee") or {}
            al = keys.segredos().get("aliexpress") or {}
            ig = keys.segredos().get("instagram") or {}
            ml = mercado_livre.ml_conf()
            self.enviar(200, {"shopee": {"app_id": str(ch.get("app_id") or ""), "tem_senha": bool(ch.get("secret")), **keys.recusa_da_chave("shopee")},
                             "aliexpress": {"app_key": str(al.get("app_key") or ""), "tem_senha": bool(al.get("secret")), **keys.recusa_da_chave("aliexpress")},
                             "serpapi": serpapi.serpapi_estado(), "google": google_quota.card(),
                             "instagram": {"tem_chave": bool(ig.get("token")), "usuario": ig.get("usuario"), **keys.recusa_da_chave("instagram")},
                             "tomtom": tomtom.status(),
                             "brave": dict({"tem_chave": bool(sites.brave_chave())}, **({"cota": bc} if sites.brave_chave() and (bc := quotas.cota_ler("brave")) else {}), **keys.recusa_da_chave("brave")),
                             "sentido": meaning.sentido_estado(config.ler_config()), "preco_bom": fair_price.preco_bom_estado(config.ler_config()),
                             "ml": {"app_id": str(ml.get("app_id") or ""), "tem_senha": bool(ml.get("secret")), "url_retorno": str(ml.get("url_retorno") or ""),
                                    "conectado": mercado_livre.ml_ligado(), "autorizar": mercado_livre.ml_autorizar_url(ml), "erro": mercado_livre._ml["erro"], **keys.recusa_da_chave("ml")}})
        elif rota == "/api/gostos":  # Os amados e os odiados, lidos do InventarIA agora
            cfg_g = config.ler_config()
            self.enviar(200, dict(tastes.gostos_casa(cfg_g, esperar=True), ligados=tastes.gostos_ligados(cfg_g)))  # O amar e o odiar ligados
        elif rota == "/api/marcas":  # O Escolher a marca de um item (o andamento e o que as lojas têm)
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            nome = " ".join((q.get("item") or [""])[0].split())[:120]
            self.enviar(200, generics.so_genericos(brands.marcas_do_item(nome), (q.get("genericos_de") or [""])[0]) if nome else {"erro": "Mande o item."})
        elif rota == "/api/avaliar":  # A janela Avaliação acompanha a busca das avaliações
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            prod = " ".join(((q.get("produto") or [""])[0]).split())[:160]
            self.enviar(200, reviews.estado_avaliacao(prod, " ".join(((q.get("atual") or [""])[0]).split())[:160] or None) if len(text.norm(prod)) >= 2 else {"erro": "Mande o produto."})
        elif rota == "/api/marcas/foto":  # A foto do produto, pela rota daqui (o navegador nunca fala com a loja)
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            f = brands.foto_marca((q.get("id") or [""])[0], grande=(q.get("grande") or [""])[0] == "1")
            if f:
                self.enviar(200, f[0], f[1], {"Cache-Control": "private, max-age=86400"})
            else:
                self.enviar(404, {"erro": "Sem foto."})
        elif rota == "/api/corrigir":
            t = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("texto") or [""])[0][:120]
            self.enviar(200, {"texto": vocabulary.corrige_texto(t)})
        elif rota == "/api/nome-item":
            t = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("nome") or [""])[0][:120]
            self.enviar(200, {"nome": item_name.nome_do_item(t)})
        elif rota == "/api/sugestoes":
            t = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("q") or [""])[0][:80]
            self.enviar(200, {"nomes": suggestions.sugestoes_nomes(t)})
        elif rota == "/api/produto-por-codigo":
            ean = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("ean") or [""])[0]
            try:
                self.enviar(200, barcodes.produto_por_ean(ean, config.ler_config()))
            except Exception as e:  # noqa: BLE001
                self.enviar(200, {"ok": False, "msg": settings.com_motivo("Não consegui procurar agora. Tente de novo.", f"código {ean[:20]}: {e}")})
        elif rota == "/api/lojas-mapa/teste":
            self.enviar(200, price_test.SONDA)
        elif rota == "/api/lojas-mapa":
            m = data_files.ler_json(map_mod.LOJAS_MAPA, {}) or {}
            self.enviar(200, {"fontes": m.get("fontes") or [], "em": m.get("em"), "lojas": m.get("lojas") or {}})
        elif rota == "/api/folhetos":
            self.enviar(200, {"lojas": weekly.folhetos_painel(config.ler_config())})
        elif rota == "/api/lojas-diretas":
            self.enviar(200, {"lojas": stores_direct.lojas_diretas_status(config.ler_config())})
        elif rota == "/api/novidades":  # O cartão Novidades da versão, no Sobre
            self.enviar(200, {"versoes": settings.NOVIDADES})
        elif rota == "/api/backups":
            self.enviar(200, backup.backups_da_tela())
        elif rota == "/api/versoes":
            self.enviar(200, {"versoes": versions.listar_versoes()})
        elif rota == "/api/dados/banco":
            if self.recusado("banco", corpo_lido=True):
                return None
            try:
                corpo = config.baixar_banco()
            except (settings.ErroBusca, ValueError) as e:
                return self.enviar(503 if isinstance(e, settings.ErroBusca) else 409, {"erro": str(e)})
            self.enviar(200, corpo, "application/vnd.sqlite3", {"Content-Disposition": f'attachment; filename="economia-{dates.hoje_br()}.db"'})
        elif rota == "/api/exportar/ofertas.json":
            self.baixar(data_files.json_bytes(data_files.ler_json(settings.OFERTAS, {}) or {}, 2), "application/json; charset=utf-8", f"economia-ofertas-{dates.hoje_br()}.json")
        elif rota == "/api/ias":
            try:
                self.enviar(200, requests.ias_disponiveis())
            except settings.ErroBusca as e:  # sem o Home Assistant, o Claude e o Gemini do CorrerIA continuam
                centrais = requests.ia_centrais()
                self.enviar(502, dict({"erro": str(e), "tarefas": [], "agentes": []}, **({"centrais": centrais} if centrais else {})))
        elif rota == "/api/ler-lista":
            job = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("id") or [""])[0]
            if job not in state.LEITURAS:
                return self.enviar(404, {"erro": "Leitura não encontrada."})
            self.enviar(200, state.LEITURAS[job])
        elif rota in ("/api/exportar/lista.xlsx", "/api/exportar/lista.json"):
            formato = "json" if rota.endswith(".json") else "xlsx"
            if config.dados_nao_abriram():
                return self.enviar(503, {"erro": config.NAO_ABRIU_TXT})
            self.baixar(*export.exportar(formato), f"economia-minha-lista-{dates.hoje_br()}.{formato}")
        elif rota == "/api/saude":
            self.enviar(200, {"ok": True})
        else:
            self.enviar(404, {"erro": "Não encontrado"})
        return None

    def _pagina(self):
        """O id da página aberta (o X-Pagina que ela manda ao gravar), para saber que a revisão de antes foi dela mesma."""
        return re.sub(r"[^A-Za-z0-9_-]", "", str(self.headers.get("X-Pagina") or ""))[:40]

    @staticmethod
    def _gravar_da_pagina(cfg, atual, base, cur, pagina, troca=False):
        """Com a cfg_trava: junta o que o diário tem depois da revisão da página e grava. Devolve (novo, mesclado). troca: o Importar com o arquivo
        dos dados que não abriu."""
        mesclado = False
        if cur > base:
            for d in state.DIARIO:
                if d["rev"] > base:
                    journal.aplicar_diario(cfg, d)
                    mesclado = True
        cfg["rev"] = config._rev_nova() if troca else cur
        try:
            versions.guardar_versao("auto")
        except OSError as e:
            settings.log(f"versão anterior: {e}")
        novo = config.gravar_config(cfg, troca=troca)
        journal._da_pagina(novo["rev"], pagina)
        return novo, mesclado

    def do_PUT(self):
        if not self._permitido():
            return None
        rota = urllib.parse.urlsplit(self.path).path
        if rota == "/api/config":
            cfg = self._corpo()
            if cfg is None:
                return None
            try:
                base = int(cfg.get("rev") or 0)
            except (TypeError, ValueError):
                return self.enviar(400, {"erro": "Revisão inválida."})
            pagina, importa = self._pagina(), cfg.pop("importar", None) is True
            if importa and self.recusado("importar", corpo_lido=True):
                return None
            try:
                with state.cfg_trava:
                    atual = config.ler_config()
                    cur = int(atual.get("rev") or 0)
                    if config.NAO_ABRIU and not importa:
                        raise config.DadosNaoAbriram()
                    if journal._sem_juntar(base, cur, pagina):
                        novo = None
                    else:
                        novo, mesclado = self._gravar_da_pagina(cfg, atual, base, cur, pagina, troca=bool(config.NAO_ABRIU))
            except config.DadosNaoAbriram as e:  # 503: a mudança espera na tela e entra depois do Restaurar
                return self.enviar(503, {"erro": str(e)})
            except Exception as e:  # noqa: BLE001 (a conexão fechava, e a página dizia «Sem conexão» para o disco cheio)
                settings.log(f"gravar o config.json: {type(e).__name__}: {e}")
                return self.enviar(500, {"erro": "Não consegui salvar. Veja se há espaço livre no Home Assistant e tente de novo."})
            if novo is None:  # o outro aparelho gravou no meio, e não dá para juntar: recusa, em vez de gravar por cima
                return self.enviar(409, {"erro": "A lista mudou em outro aparelho. Confira e tente de novo.", "config": atual})
            ligados = options.sensores_ligados(atual), options.ia_ligada(atual)
            if correria.correria_ligada(novo) != correria.correria_ligada(atual):
                correria.publicar_correria(novo)
            if (options.sensores_ligados(novo), options.ia_ligada(novo)) != ligados:
                threading.Thread(target=usage.publica_sensor_uso, daemon=True).start()
            elif options.sensores_ligados(novo) and fuel.postos_on(novo) != fuel.postos_on(atual):  # O sensor da gasolina, na hora
                threading.Thread(target=sensors.publica_sensores_lista, kwargs={"forcar": True}, daemon=True).start()
            self.enviar(200, {"ok": True, "config": novo, "mesclado": mesclado, "de_graca": popular_pharmacy.de_graca_da_casa(novo)})  # O item novo já com a etiqueta
        elif rota == "/api/integracoes":
            dado = self._corpo()
            if dado is None:
                return None
            if keys.mexe_nas_chaves(dado) and self.recusado("chaves", corpo_lido=True):
                return None
            seg = keys.segredos()
            if "shopee" in dado:
                novo = dado.get("shopee")
                if not novo:
                    seg.pop("shopee", None)
                else:
                    atual = seg.get("shopee") or {}
                    app = re.sub(r"\s", "", str(novo.get("app_id") or ""))[:40]
                    senha = str(novo.get("secret") or "").strip()[:200]
                    if not app:
                        return self.enviar(400, {"erro": "Falta o App ID da Shopee."})
                    seg["shopee"] = {"app_id": app, "secret": senha or (atual.get("secret") if atual.get("app_id") == app else "")}
            if "aliexpress" in dado:
                novo = dado.get("aliexpress")
                if not novo:
                    seg.pop("aliexpress", None)
                else:
                    atual = seg.get("aliexpress") or {}
                    app = re.sub(r"\s", "", str(novo.get("app_key") or ""))[:40]
                    senha = re.sub(r"\s", "", str(novo.get("secret") or ""))[:200]
                    if not app:
                        return self.enviar(400, {"erro": "Falta o App Key do AliExpress."})
                    seg["aliexpress"] = {"app_key": app, "secret": senha or (atual.get("secret") if atual.get("app_key") == app else "")}
            if "serpapi" in dado:
                novo = dado.get("serpapi")
                if not novo:
                    seg.pop("serpapi", None)
                    for arq in (serpapi.SERPAPI_CACHE, store_rating.RECLAME_AQUI):
                        with contextlib.suppress(OSError):
                            os.remove(arq)
                else:
                    atual = seg.get("serpapi") if isinstance(seg.get("serpapi"), dict) else {}
                    chave = re.sub(r"\s", "", str(novo.get("key") or ""))[:160] or str(atual.get("key") or "")
                    if not chave:
                        return self.enviar(400, {"erro": "Falta a chave do SerpApi."})
                    seg["serpapi"] = {
                        "key": chave,
                        "amazon": bool(novo["amazon"]) if "amazon" in novo else atual.get("amazon", True),
                        "shopping": bool(novo["shopping"]) if "shopping" in novo else atual.get("shopping", True),
                        # Fica guardada como estava, para desligar a Amazon não desligar o Mercado Livre junto
                        "ml": bool(novo["ml"]) if "ml" in novo else serpapi.serpapi_ml_opcao(atual),
                    }
            if "google" in dado:
                novo = dado.get("google")
                chave = re.sub(r"\s", "", str((novo or {}).get("key") or ""))[:120]
                if chave:
                    seg["google"] = {"key": chave}
                elif not novo:
                    seg.pop("google", None)
                with contextlib.suppress(OSError):
                    os.remove(map_mod.LOJAS_MAPA)  # a próxima busca já usa (ou deixa de usar) o Google
            if wrong := google_quota.keep_own(seg, dado):
                return self.enviar(400, {"erro": wrong})
            if "brave" in dado:
                novo = dado.get("brave")
                chave = re.sub(r"\s", "", str((novo or {}).get("key") or ""))[:120]
                if chave:
                    seg["brave"] = {"key": chave}
                elif not novo:
                    seg.pop("brave", None)
            if "tomtom" in dado:
                tomtom.keep_key(seg, dado["tomtom"])
            if "ml" in dado:
                novo = dado.get("ml")
                if not novo:
                    seg.pop("ml", None)
                else:
                    atual = seg.get("ml") or {}
                    app = re.sub(r"\D", "", str(novo.get("app_id") or ""))[:30]
                    senha = re.sub(r"\s", "", str(novo.get("secret") or ""))[:200]
                    volta = str(novo.get("url_retorno") or "").strip()[:300]
                    if not app:
                        return self.enviar(400, {"erro": "Falta o App ID do Mercado Livre."})
                    if not re.match(r"https://[^\s/]+\.[^\s]+", volta):
                        return self.enviar(400, {"erro": "A URL de retorno precisa ser a mesma do app no Mercado Livre e começar com https://."})
                    mesmo = atual.get("app_id") == app
                    x = {"app_id": app, "secret": senha or (atual.get("secret") if mesmo else ""), "url_retorno": volta}
                    if mesmo and atual.get("url_retorno") == volta and not senha:  # a autorização continua valendo
                        x.update({k: atual[k] for k in ("access_token", "refresh_token", "expira") if k in atual})
                    seg["ml"] = x
                keys.grava_segredos(seg)
                ml = seg.get("ml") or {}
                return self.enviar(200, {"ok": True, "ml": {"app_id": str(ml.get("app_id") or ""), "tem_senha": bool(ml.get("secret")),
                                                           "url_retorno": str(ml.get("url_retorno") or ""), "conectado": mercado_livre.ml_ligado(),
                                                           "autorizar": mercado_livre.ml_autorizar_url(ml)}})
            if dado.get("sentido") in meaning.MODOS_GEMINI:  # Sem a chave própria (o «gemini» e o «chave» não valem mais)
                with state.cfg_trava:  # no diário, para a página que gravar com a revisão anterior não dar conflito
                    c = config.ler_config()
                    c["sentido"] = dado["sentido"]
                    try:
                        journal._no_diario([{"tipo": "cfg", "chave": "sentido", "valor": dado["sentido"]}], config.gravar_config(c)["rev"])
                    except config.DadosNaoAbriram as e:
                        return self.enviar(503, {"erro": str(e)})
            if "instagram" in dado:
                novo = dado.get("instagram")
                chave = re.sub(r"\s", "", str((novo or {}).get("token") or ""))[:600]
                if chave:
                    seg["instagram"] = {"token": chave}  # a conta do Instagram é achada de novo no teste
                elif not novo:
                    seg.pop("instagram", None)
            keys.grava_segredos(seg)
            purchases.integracao_conferir(config.ler_config())  # A Hora de sair do CronologIA só vale com a chave do TomTom ou do Google
            correria.correria_conferir(config.ler_config())  # O que depende de uma chave daqui (a Shopee, o Reclame Aqui) aparece ou sai na hora
            ch, al = seg.get("shopee") or {}, seg.get("aliexpress") or {}
            self.enviar(200, {"ok": True, "shopee": {"app_id": str(ch.get("app_id") or ""), "tem_senha": bool(ch.get("secret"))},
                             "aliexpress": {"app_key": str(al.get("app_key") or ""), "tem_senha": bool(al.get("secret"))},
                             "serpapi": serpapi.serpapi_estado(),
                             "google": {"tem_chave": bool((seg.get("google") or {}).get("key")), "limites": google_quota.for_screen()}, "tomtom": tomtom.status(),
                             "sentido": meaning.sentido_estado(config.ler_config()), "preco_bom": fair_price.preco_bom_estado(config.ler_config())})
        elif rota == "/api/ofertas":
            dado = self._corpo()
            if dado is None:
                return None
            if not isinstance(dado.get("categorias"), list):
                return self.enviar(400, {"erro": "Faltou a lista de categorias."})
            data_files.gravar_json(settings.OFERTAS, dado)
            self.enviar(200, {"ok": True})
        else:
            self._corpo_pequeno(1)
            self.enviar(404, {"erro": "Não encontrado"})
        return None

    def do_POST(self):
        if urllib.parse.urlsplit(self.path).path == "/api/integracao/ferramentas":
            return self._ferramentas()
        if urllib.parse.urlsplit(self.path).path == "/api/integracao/sair":
            return self._sair()
        if urllib.parse.urlsplit(self.path).path == "/api/integracao/compras":
            return self._compras()
        if not self._permitido():
            return None
        if self.recusado({"/api/importar/planilha": "importar", "/api/versoes/restaurar": "restaurar", "/api/backup/restaurar": "restaurar",
                           "/api/zerar": "zerar", "/api/integracoes/ml/conectar": "chaves"}.get(urllib.parse.urlsplit(self.path).path)):
            return None
        if urllib.parse.urlsplit(self.path).path == "/api/acesso":
            dado = self._corpo(20000)
            return None if dado is None else self.sobre_acesso(lambda: ACESSO.mudar(self.headers.get("X-Remote-User-Id"), dado))
        if urllib.parse.urlsplit(self.path).path == "/api/sincronizar-lista":
            try:
                list_sync.sincronizar_lista()
            except settings.ErroBusca as e:
                state.SYNC["erro"] = str(e)
            except Exception as e:  # noqa: BLE001
                # como a volta de cada minuto, em vez de fechar a conexão
                state.SYNC["erro"] = settings.com_motivo(state.SEM_SINCRONIZAR, e)
            return self.enviar(200, {"sync": state.SYNC, "rev": int(config.ler_config().get("rev") or 0)})
        if urllib.parse.urlsplit(self.path).path == "/api/memoria-ia":
            dado = self._corpo(4000)
            if dado is None:
                return None
            try:
                return self.enviar(200, memory.memoria_mudar(dado if isinstance(dado, dict) else {},
                                                     self.headers.get("X-Remote-User-Display-Name") or self.headers.get("X-Remote-User-Name") or ""))
            except ai_memory.ErroMemoria as e:
                return self.enviar(400, {"erro": str(e)})
        if urllib.parse.urlsplit(self.path).path == "/api/voz":
            try:
                tamanho = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                return self.enviar(400, {"erro": "Tamanho do pedido inválido."})
            if tamanho <= 0 or tamanho > voice_input.MAX_BYTES + 4096:
                return self.enviar(413, {"erro": "Fale até 2 minutos de cada vez."})
            try:
                return self.enviar(200, speech.voz_texto(self.rfile.read(tamanho)))
            except settings.ErroBusca as e:
                return self.enviar(400, {"erro": str(e)})
        if urllib.parse.urlsplit(self.path).path == "/api/lojas-mapa/atualizar":
            dado = self._corpo_pequeno(20000)
            if queue._ocupada() or price_test.SONDA["rodando"]:
                return self.enviar(200, {"ok": False, "msg": "Espere a busca terminar." if state.BUSCA["rodando"] else "Estou testando as lojas. Espere terminar."})
            return self.enviar(200, find.atualizar_lojas_mapa(dado))
        if urllib.parse.urlsplit(self.path).path == "/api/avisos/testar":  # O Testar no meu celular
            dado = self._corpo_pequeno(2000)
            try:
                return self.enviar(200, notices.testar_aviso(self.headers.get("X-Remote-User-Id"), dado.get("tipo")))
            except settings.ErroBusca as e:
                return self.enviar(400, {"erro": str(e)})
        if urllib.parse.urlsplit(self.path).path == "/api/pago":  # O Quanto pagou? (e o Desfazer dele)
            dado = self._corpo(100000)
            if dado is None:
                return None
            try:
                return self.enviar(200, spending.pago_desfazer(dado["desfazer"]) if dado.get("desfazer") else spending.pago_guardar(dado))
            except settings.ErroBusca as e:
                return self.enviar(400, {"erro": str(e)})
            except Exception as e:  # noqa: BLE001  (o disco cheio)
                return self.enviar(500, {"erro": settings.com_motivo("Não consegui guardar o preço. Tente de novo.", e)})
        if urllib.parse.urlsplit(self.path).path == "/api/clube/beneficios":
            dado = self._corpo_pequeno(2000)
            if not options.ia_ligada():
                return self.enviar(409, {"erro": options.IA_DESLIGADA})
            try:
                return self.enviar(200, benefits.beneficios_clube(dado))
            except settings.ErroBusca as e:
                return self.enviar(400, {"erro": str(e)})
        if urllib.parse.urlsplit(self.path).path == "/api/regiao/atualizar":
            dado = self._corpo_pequeno(2000)
            if queue._ocupada():
                return self.enviar(200, {"ok": False, "msg": "Espere a busca terminar."})
            return self.enviar(200, find.atualizar_regiao(dado))
        if urllib.parse.urlsplit(self.path).path == "/api/lojas-mapa/testar-loja":
            dado = self._corpo_pequeno(10000)
            if price_test.SONDA.get("rodando"):
                return self.enviar(409, {"ok": False, "msg": "Já tem um teste rodando. Espere ele terminar."})
            cat_id, rid = str(dado.get("categoria") or ""), str(dado.get("rede") or "")[:80]
            if (cat_id not in price_test.TERMO_TESTE and cat_id != "online") or not rid:
                return self.enviar(400, {"ok": False, "msg": "Loja inválida."})
            price_test.SONDA["rodando"] = True
            threading.Thread(target=price_test.sonda_loja, args=(config.ler_config(), cat_id, rid), daemon=True).start()
            return self.enviar(200, {"ok": True})
        if urllib.parse.urlsplit(self.path).path == "/api/preco-bom":  # «Esse preço está bom?» de uma oferta (id) ou de um preço
            d = self._corpo_pequeno(10000)
            cfg_pb = config.ler_config()
            if d.get("id"):
                _, o, _ = compare.acha_oferta(str(d["id"])[:200])
                if not o:
                    return self.enviar(200, {"ok": False, "msg": compare.OFERTA_SUMIU})
                t = compare.tamanho_da_oferta(o)
                return self.enviar(200, fair_price.preco_bom(cfg_pb, compare.termo_da_oferta(o.get("produto")), o.get("preco_oferta"), offers.tam_txt(t) if t else None))
            return self.enviar(200, fair_price.preco_bom(cfg_pb, d.get("produto"), d.get("preco"), d.get("tamanho")))
        if urllib.parse.urlsplit(self.path).path == "/api/rotas/roteiro":  # A melhor ordem das lojas do Roteiro
            ids = self._corpo_pequeno(10000).get("ids")
            ro = google_routes.rota_roteiro(config.ler_config(), data_files.ler_json(settings.OFERTAS, {}) or {}, [str(x) for x in ids][:25] if isinstance(ids, list) else [])
            return self.enviar(200, ro or {"erro": google_routes.erro_das_rotas()})
        if urllib.parse.urlsplit(self.path).path == "/api/integracoes/testar":
            serv = self._corpo_pequeno(10000).get("servico")
            if serv == "sentido":  # O Pelo CorrerIA (a chave própria, «gemini», saiu)
                return self.enviar(200, meaning.testar_sentido())
            testes = {"google": google_routes.testar_google, "tomtom": google_routes.testar_tomtom, "instagram": instagram.testar_instagram, "brave": sites.testar_brave, "ml": mercado_livre.testar_ml, "serpapi": serpapi.testar_serpapi,
                      "aliexpress": aliexpress.testar_aliexpress, "shopee": shopee.testar_shopee}
            serv = serv if isinstance(serv, str) and serv in testes else "shopee"
            r = testes[serv]()
            keys.anota_recusa(serv, r)
            return self.enviar(200, dict(r, **keys.recusa_da_chave(serv)))
        if urllib.parse.urlsplit(self.path).path == "/api/integracoes/ml/conectar":
            dado = self._corpo()
            if dado is None:
                return None
            try:
                mercado_livre.ml_conectar((dado or {}).get("codigo"))
            except settings.ErroBusca as e:
                return self.enviar(400, {"ok": False, "msg": str(e)})
            except Exception as e:  # noqa: BLE001
                return self.enviar(400, {"ok": False, "msg": settings.com_motivo("Não consegui conectar. Tente de novo.", f"Mercado Livre: {e}")})
            return self.enviar(200, mercado_livre.testar_ml())
        if urllib.parse.urlsplit(self.path).path == "/api/ler-encarte":
            dado = self._corpo(settings.MAX_FOTOS_BODY)
            if dado is None:
                return None
            if not options.ia_ligada():
                return self.enviar(400, {"erro": options.IA_DESLIGADA})
            job = reading.comeca_encarte(dado)
            if not job:
                return self.enviar(400, {"erro": "Escolha as fotos do encarte e diga de qual loja é."})
            return self.enviar(202, {"id": job})
        if urllib.parse.urlsplit(self.path).path == "/api/versoes/guardar":
            dado = self._corpo(opcional=True)
            if dado is None:
                return None
            # o Importar junta o arquivo à lista na tela: é aqui, na cópia feita antes, que o servidor diz se a pessoa pode
            if dado.get("motivo") == "importar" and self.recusado("importar", corpo_lido=True):
                return None
            motivo = dado.get("motivo") if dado.get("motivo") in ("importar", "limpar") else "auto"  # os que a tela pede; os outros são do servidor
            try:
                return self.enviar(200, {"nome": versions.guardar_versao(motivo, forcar=True)})
            except OSError as e:
                return self.enviar(500, {"erro": settings.com_motivo("Não consegui guardar a cópia. Veja se há espaço livre no Home Assistant e tente de novo.", e)})
        if urllib.parse.urlsplit(self.path).path == "/api/backup":
            try:
                backup.criar_backup()
            except settings.ErroBusca as e:
                return self.enviar(400, {"erro": str(e)})
            return self.enviar(200, {"ok": True, **backup.backups_da_tela()})
        if urllib.parse.urlsplit(self.path).path == "/api/backup/restaurar":
            dado = self._corpo()
            if dado is None:
                return None
            try:
                novo = backup.restaurar_backup(dado.get("nome"))
                if list_sync.sync_ligado(novo):
                    list_sync._sincronizar_logo()
                return self.enviar(200, {"ok": True, "config": novo})
            except settings.ErroBusca as e:
                return self.enviar(400, {"erro": str(e)})
        if urllib.parse.urlsplit(self.path).path == "/api/cor":
            dado = self._corpo()
            if dado is None:
                return None
            try:
                rev = options.gravar_cor(dado.get("cor"), dado.get("cor_dia"))
            except config.DadosNaoAbriram as e:
                return self.enviar(503, {"erro": str(e)})
            journal._da_pagina(rev, self._pagina())  # o Salvar seguinte desta página não dá conflito por causa da cor
            return self.enviar(200, {"ok": True, "rev": rev})
        if urllib.parse.urlsplit(self.path).path == "/api/graficos/ordem":  # a Ordem dos cartões: A dos Gráficos; A do Relatório
            dado = self._corpo()
            if dado is None:
                return None
            try:
                rev, novo = options.gravar_ordem_cartoes(dado)
            except ValueError:
                return self.enviar(400, {"erro": "Pedido inválido."})
            except config.DadosNaoAbriram as e:
                return self.enviar(503, {"erro": str(e)})
            journal._da_pagina(rev, self._pagina())
            return self.enviar(200, dict(novo, ok=True, rev=rev))
        if urllib.parse.urlsplit(self.path).path == "/api/dados/entendi":  # O aviso da versão que voltou sai para a casa toda
            self._corpo_pequeno(2000)
            config.esquecer_volta()
            return self.enviar(200, {"ok": True, "dados": config.dados_aviso()})
        if urllib.parse.urlsplit(self.path).path == "/api/zerar":
            novo = export.zerar()
            if list_sync.sync_ligado(novo):  # O que o app pôs na lista do Home Assistant sai de lá agora, não na próxima volta
                list_sync._sincronizar_logo()
            return self.enviar(200, {"ok": True, "config": novo})
        if urllib.parse.urlsplit(self.path).path == "/api/importar/planilha":
            dado = self._corpo(limite=settings.MAX_BODY * 4)
            if dado is None:
                return None
            try:
                return self.enviar(200, export.ler_planilha(base64.b64decode(str(dado.get("xlsx") or ""), validate=False)))
            except settings.ErroBusca as e:
                return self.enviar(400, {"erro": str(e)})
            except ValueError as e:  # o base64 ou o texto de dentro da planilha estragado
                return self.enviar(400, {"erro": settings.com_motivo(settings.DANIFICADO, e)})
        if urllib.parse.urlsplit(self.path).path == "/api/versoes/restaurar":
            dado = self._corpo()
            if dado is None:
                return None
            try:
                novo = versions.restaurar_versao(dado.get("nome"))
                if list_sync.sync_ligado(novo):  # a lista volta também para a do Home Assistant
                    list_sync._sincronizar_logo()
                return self.enviar(200, {"ok": True, "config": novo})
            except settings.ErroBusca as e:
                return self.enviar(400, {"erro": str(e)})
        if urllib.parse.urlsplit(self.path).path == "/api/testar-ia":
            dado = self._corpo(opcional=True)
            if dado is None:
                return None
            try:
                return self.enviar(200, requests.testar_ia("fotos" if dado.get("uso") == "fotos" else "busca"))
            except settings.ErroBusca as e:
                return self.enviar(200, {"ok": False, "msg": str(e)})
        if urllib.parse.urlsplit(self.path).path == "/api/chat":
            dado = self._corpo(settings.MAX_CHAT_BODY)  # Com o clipe, as fotos ou o PDF vêm junto
            if dado is None:
                return None
            try:
                return self.enviar(200, conversation.conversar(dado))
            except settings.ErroBusca as e:
                return self.enviar(400, {"erro": str(e)})
        if urllib.parse.urlsplit(self.path).path == "/api/ler-lista":
            dado = self._corpo(settings.MAX_FOTOS_BODY)
            if dado is None:
                return None
            if not options.ia_ligada():
                return self.enviar(400, {"erro": options.IA_DESLIGADA})
            job = reading.comeca_leitura(dado)
            if not job:
                return self.enviar(400, {"erro": "Escolha uma foto ou cole o texto da mensagem."})
            return self.enviar(202, {"id": job})
        rota = urllib.parse.urlsplit(self.path).path
        if rota == "/api/genericos":  # Os genéricos e o preço máximo por lei dos remédios da lista
            dado = self._corpo()
            if dado is None:
                return None
            itens = dado.get("itens") if isinstance(dado, dict) else None
            if not isinstance(itens, list):
                return self.enviar(400, {"erro": "Mande itens."})
            generics.cmed_comecar(config.ler_config(), de_novo=dado.get("de_novo") is True)
            return self.enviar(200, generics.genericos(allergy._alerg_itens([dict(i, produto=i["produto"][:120]) for i in itens[:400] if isinstance(i, dict) and isinstance(i.get("produto"), str) and i["produto"].strip()])))
        if rota == "/api/tabelas":  # Dados › Tabelas › Atualizar agora
            if self._corpo(opcional=True) is None:
                return None
            return self.enviar(200, official_tables.refresh_now())
        if rota == "/api/alergias":  # O que da lista alguém da casa não pode comer
            dado = self._corpo()
            if dado is None:
                return None
            itens = dado.get("itens") if isinstance(dado, dict) else None
            if not isinstance(itens, list):
                return self.enviar(400, {"erro": "Mande itens."})
            return self.enviar(200, allergy.alergias(allergy._alerg_itens([dict(i, produto=i["produto"][:120]) for i in itens[:400] if isinstance(i, dict) and isinstance(i.get("produto"), str) and i["produto"].strip()])))
        if rota in ("/api/fotos-da-lista", "/api/foto-item"):
            dado = self._corpo()
            if dado is None:
                return None
            dado = dado if isinstance(dado, dict) else {}
            if rota == "/api/foto-item":
                try:
                    return self.enviar(200, {"id": purchase_photos.guarda(backup.FOTOS_ITEM, dado.get("foto"), config.config_cru())})
                except ValueError as e:
                    return self.enviar(400, {"erro": str(e)})
                except OSError as e:
                    settings.log(f"foto do item: {e}")
                    return self.enviar(507, {"erro": "Não consegui guardar a foto. Veja se há espaço livre no Home Assistant."})
            nomes = dado.get("nomes")
            if not isinstance(nomes, list):
                return self.enviar(400, {"erro": "Mande nomes."})
            return self.enviar(200, inventory.fotos_da_lista([n[:120] for n in nomes[:400] if isinstance(n, str) and n.strip()]))
        if rota == "/api/em-casa":  # O que da lista a casa já tem
            dado = self._corpo()
            if dado is None:
                return None
            nomes = dado.get("nomes") if isinstance(dado, dict) else None
            if not isinstance(nomes, list):
                return self.enviar(400, {"erro": "Mande nomes."})
            return self.enviar(200, at_home.em_casa([n[:120] for n in nomes[:400] if isinstance(n, str) and n.strip()]))
        if rota == "/api/reposicao/comprado":
            # O Comprei hoje avisa o InventarIA (o consumível de lá volta a contar de hoje, com a duração dita aqui)
            dado = self._corpo()
            if dado is None:
                return None
            dias = dado.get("dias") if isinstance(dado, dict) else None
            if dias is not None and (isinstance(dias, bool) or not isinstance(dias, int) or not 1 <= dias <= 3650):
                return self.enviar(400, {"erro": "dias vale de 1 a 3650."})
            if not isinstance(dado, dict) or len(text.norm(dado.get("nome") or "")) < 2:
                return self.enviar(400, {"erro": "Mande nome."})
            return self.enviar(200, inventory.inventaria_comprado(dado.get("nome"), dias, *inventory._aviso_da_pagina(dado)))
        if rota == "/api/reposicao/desfeito":  # O Desfazer do Comprei hoje, com o Dura até de antes da compra
            dado = self._corpo()
            if dado is None:
                return None
            dado = dado if isinstance(dado, dict) else {}
            nome, ate = " ".join(str(dado.get("nome") or "").split())[:120], dado.get("dura_ate")
            if len(text.norm(nome)) < 2 or ate != "" and not (isinstance(ate, str) and dates.data_ok(ate)):
                return self.enviar(400, {"erro": "Mande nome e dura_ate (AAAA-MM-DD, ou vazio)."})
            return self.enviar(200, inventory.inventaria_desfazer(nome, ate, *inventory._aviso_da_pagina(dado)))
        if rota == "/api/limpar-preco":  # Limpa os preços e o que foi pesquisado de um item
            dado = self._corpo()
            if dado is None:
                return None
            try:
                return self.enviar(200, shopping_list.limpar_preco_item((dado or {}).get("produto")))
            except ValueError as e:
                return self.enviar(400, {"erro": str(e)})
        if rota == "/api/avaliar":  # O Avaliar (de_novo: pergunta outra vez, mesmo com a guardada)
            dado = self._corpo()
            if dado is None:
                return None
            return self.enviar(*reviews.pedir_avaliacao(dado.get("produto"), dado.get("atual"), dado.get("de_novo") is True))
        if rota == "/api/ofertas/da-lista":  # O «Está na sua lista» e o Só o que está na lista das Ofertas
            dado = self._corpo()
            if dado is None:
                return None
            itens = dado.get("itens") if isinstance(dado.get("itens"), list) else []
            return self.enviar(200, {"da_lista": offers.ofertas_na_lista(config.ler_config(), data_files.ler_json(settings.OFERTAS, {}) or {}, [x for x in itens if isinstance(x, str)][:500])})
        if rota in ("/api/marcas", "/api/marcas/escolher", "/api/gostos"):
            dado = self._corpo()
            if dado is None:
                return None
            if rota == "/api/gostos":  # o amar e o odiar da linha, gravados no InventarIA
                return self.enviar(*tastes.marcar_gosto(dado))
            nome = " ".join(str(dado.get("item") or "").split())[:120]
            if not nome:
                return self.enviar(400, {"erro": "Mande o item."})
            if rota == "/api/marcas/escolher":
                try:
                    return self.enviar(200, dict(brands.escolher_marca(nome, str(dado.get("chave") or "")), ok=True))
                except ValueError as e:
                    return self.enviar(400, {"erro": str(e)})
            # o Buscar item: o item com marca segue a busca de sempre (a página decide pelo generico: false)
            if dado.get("so_generico") and not brands.item_generico(nome, config.ler_config()):
                return self.enviar(200, {"item": nome, "generico": False})
            if not config.config_cru().get("cep"):
                return self.enviar(400, {"erro": "Salve o CEP em Configurações › Casa antes de buscar."})
            return self.enviar(202, dict(generics.so_genericos(brands.pedir_marcas(nome, de_novo=dado.get("de_novo") is True), dado.get("genericos_de")), generico=True))
        if rota == "/api/carrinho":  # Os itens de uma parada do roteiro no carrinho do site da loja
            dado = self._corpo()
            if dado is None:
                return None
            try:
                return self.enviar(200, cart.simular_carrinho(config.ler_config(), dado.get("loja"), dado.get("itens")))
            except settings.ErroBusca as e:
                return self.enviar(400, {"erro": str(e)})
            except Exception as e:  # noqa: BLE001
                return self.enviar(502, {"erro": settings.com_motivo(cart.CARRINHO_MUDO, e)})
        if rota == "/api/reclame-aqui":  # A nota da loja da internet, do Comparar preço
            dado = self._corpo()
            if dado is None:
                return None
            nome = text.texto(dado.get("loja"), 80)
            if not nome:
                return self.enviar(400, {"erro": "Mande a loja."})
            try:
                return self.enviar(200, dict(store_rating.reclame_aqui(nome, dado.get("link")), ok=True))
            except serpapi.ErroSerpApi as e:
                return self.enviar(200, {"ok": False, "msg": str(e)})
        if rota == "/api/site-da-loja":  # Desde quando o site da loja existe, na janela dela
            dado = self._corpo()
            if dado is None:
                return None
            nome = text.texto(dado.get("loja"), 80)
            if not nome:
                return self.enviar(400, {"erro": "Mande a loja."})
            try:
                return self.enviar(200, dict(site_age.loja_desde(nome, dado.get("link")), ok=True))
            except site_age.SiteMudo as e:
                return self.enviar(200, {"ok": False, "msg": settings.com_motivo(site_age.SITE_MUDO, e)})
        if rota not in ("/api/buscar", "/api/buscar-itens", "/api/comparar"):
            self._corpo_pequeno(1)  # o corpo jogado fora antes do 404: no Windows, a conexão cairia antes da resposta
            return self.enviar(404, {"erro": "Não encontrado"})
        alvo, args = search_run.buscar, ()
        if rota == "/api/comparar":
            dado = self._corpo()
            if dado is None:
                return None
            oid = dado.get("id")
            if not isinstance(oid, str) or not compare.acha_oferta(oid)[1]:
                return self.enviar(400, {"erro": compare.OFERTA_SUMIU})
            alvo, args = compare.comparar_oferta, (oid,)
        if rota == "/api/buscar-itens":
            dado = self._corpo()
            if dado is None:
                return None
            nomes = {text.norm(n): n for n in shopping_list.nomes_da_lista(config.config_cru())}
            pedidos = [i for i in dado.get("itens") or [] if isinstance(i, str)] if isinstance(dado.get("itens"), list) else []
            itens = list(dict.fromkeys(nomes[text.norm(i)] for i in pedidos if text.norm(i) in nomes))
            if not itens:
                return self.enviar(400, {"erro": "Esse item não está na lista."})
            alvo, args = queue.buscar_itens, (itens[:focused.MAX_FOCADA],)
        if not config.config_cru().get("cep"):
            return self.enviar(400, {"erro": "Salve o CEP em Configurações › Casa antes de buscar."})
        # Nada é recusado; o que não começa agora entra na fila (veja pedir_busca)
        if alvo is queue.buscar_itens:
            return self.enviar(202, {"ok": True, "itens": queue.pedir_busca("itens", args[0])})
        self.enviar(202, {"ok": True, "fila": queue.pedir_busca("comparar" if alvo is compare.comparar_oferta else "tudo", args[0] if args else None) == "fila"})
        return None


def main():
    os.makedirs(settings.DATA, exist_ok=True)
    config.abrir_dados()
    settings.log("chave do Home Assistant: " + ("encontrada" if home_assistant.token_ha() else "AUSENTE (a busca e a lista do HA não vão funcionar)"))
    threading.Thread(target=list_sync.laco_sincronizacao, daemon=True).start()
    threading.Thread(target=backup.laco_backup, daemon=True).start()  # O Criar backup sozinho
    threading.Thread(target=official_tables.loop, daemon=True).start()  # Dados › Tabelas, uma vez por semana
    threading.Thread(target=ACESSO.laco, daemon=True).start()  # Quem abre, para os outros apps e o menu do Home Assistant
    correria.publicar_correria()  # o endereço e a versão de agora (ou apaga o arquivo, se desligado)
    purchases.publicar_integracao()  # O das compras (o InventarIA e o CronologIA), com algum deles ligado em Opções › Reposição
    meaning.gemini_migrar()  # A chave própria do Gemini saiu
    threading.Thread(target=requests.opcao_ia_migrar, daemon=True).start()  # A opção da aba Configuração saiu (à parte: o Supervisor pode demorar)
    tastes.gostos_casa(ja=True)  # Já lendo, para a primeira página vir com os amados e os odiados
    servidor = Servidor(("0.0.0.0", settings.PORT), Painel)
    settings.log(f"painel no ar na porta {settings.PORT}; dados em {settings.DATA}")
    servidor.serve_forever()


if __name__ == "__main__":
    main()
