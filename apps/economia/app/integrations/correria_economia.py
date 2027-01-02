"""A ligação com o CorrerIA: a chave, o endereço e o que ele pode criar."""
import hmac
import json
import os
import re
import socket
import threading

from assistant import definitions_economia as definitions
from data import config
from helpers import dates
from integrations import serpapi, shopee
from services import fair_price, fuel, options, restock
import settings
from shared import app_link

# O CorrerIA usa a lista e as ofertas pelas ferramentas daqui, que só leem e gravam, com as regras da tela e sem a IA. Com Mais ›
# Configurações › Integrações › CorrerIA ligado, o share/economia/correria.json diz onde elas estão e a chave (o contrato, igual em todos os
# apps, está no contract.md, na skill ai-standards).
CORRERIA_USAGE = {"ultimo": None}  # a última ferramenta usada: {"app": "Claude", "em", "nome"}
CORRERIA_SUBJECT = ("compras da casa: a lista de compras, o preço de cada item nos mercados, farmácias e pet shops do bairro "
                    "e online, ofertas e cupons")
CORRERIA_INSTRUCTIONS = (
    "EconomIA: a lista de compras da casa e os preços dos mercados, farmácias e pet shops do bairro e online, da última busca "
    "de preços (que roda no EconomIA). Valores em reais e datas no formato AAAA-MM-DD. Comece por economia_lista; economia_preco "
    "diz onde um produto está mais barato. Use o nome do item como está na lista. economia_reposicao mostra o que a casa "
    "compra de tempos em tempos e o que está na hora de repor. Antes de gravar, diga à pessoa o que vai ser feito.")


def correria_is_enabled(cfg=None):
    return (config.load_config() if cfg is None else cfg).get("correria") is True


def correria_key():
    return app_link.key_of(settings.CORRERIA_KEY)


def shortcut(host=None):
    """O Atalho no celular: o caminho do painel do app no Home Assistant (/app/<slug>), pelo nome do contêiner: a1b2c3d4-ofertas-do-bairro
    -> /app/a1b2c3d4_ofertas_do_bairro. OFERTAS_HOST faz o papel do nome nos testes; fora do Home Assistant, None (o cartão não aparece)."""
    h = host or os.environ.get("OFERTAS_HOST") or socket.gethostname()
    return "/app/" + h.replace("-", "_") if re.fullmatch(r"[a-z0-9]+-ofertas-do-bairro", h or "") else None


# O Adicionar do CorrerIA. O correria.json diz o endereço da tela no navegador (`tela`: o X-Ingress-Path de cada pedido, guardado em
# /data/tela.txt) e o que dá para criar aqui (`novos`); o CorrerIA abre <tela>/?novo=<tipo>&janela=1 num quadro, e a página mostra só a
# janela de cadastro daquele tipo.
INGRESS_PATH_PREFIX = re.compile(r"/api/hassio_ingress/[A-Za-z0-9_-]{8,128}")
_SCREEN_LOCK = threading.Lock()


def read_screen():
    """O endereço guardado da última vez (sem saber ainda, o app nunca aberto desde que instalou: None)."""
    try:
        with open(settings.SCREEN_PATH, encoding="utf-8") as f:
            t = f.read().strip()
    except OSError:
        return None
    return t if INGRESS_PATH_PREFIX.fullmatch(t) else None


SCREEN = {"caminho": read_screen()}


def note_screen(header):
    """Um pedido da tela pelo ingress: o endereço dela no navegador. Mudou (o token do ingress muda numa instalação nova),
    guarda em /data/tela.txt (600) e grava o correria.json de novo."""
    p = str(header or "").strip().rstrip("/")
    if not INGRESS_PATH_PREFIX.fullmatch(p) or p == SCREEN["caminho"]:
        return
    with _SCREEN_LOCK:
        if p == SCREEN["caminho"]:
            return
        SCREEN["caminho"] = p
        try:
            os.makedirs(settings.DATA, exist_ok=True)
            tmp = settings.SCREEN_PATH + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(p)
            os.chmod(tmp, 0o600)
            os.replace(tmp, settings.SCREEN_PATH)
        except OSError as e:
            settings.log(f"não consegui guardar o endereço da tela ({e})")
    publish_to_correria()


def correria_new(cfg):
    """O que o Adicionar do CorrerIA cria aqui, na ordem da tela: o item da lista de compras (com as listas prontas
    ligadas, só com uma lista: sem lista aberta, nada entra) e a Nova reposição de Mais › Reposição."""
    all_lists = (cfg.get("opcoes") or {}).get("listas") is True
    has_list = any(isinstance(x, dict) and x.get("id") and x.get("nome") for x in cfg.get("listas") or [])
    new_ones = [{"tipo": "item", "nome": "Item", "ic": "shopping-cart"}] if not all_lists or has_list else []
    return [*new_ones, {"tipo": "reposicao", "nome": "Reposição", "ic": "repeat"}]


CORRERIA_SEEN = {"como": None}  # o que o último correria.json gravado disse: (ligado, novos, recursos)
# O que está ligado, com os nomes da família: online (a aba Online de Mais › Lojas), shopee (a Shopee marcada no Online, com as chaves),
# postos (os Postos de combustível), repor (a Reposição de algum app), folhetos e ia (Usar IA). Vai no correria.json e decide a lista de
# ferramentas.
KEY_TOOLS = {**dict.fromkeys(("combustivel", "abastecimentos", "abasteci", "apagar_abastecimento"), "postos"), "ler_arquivo": "ia", "avaliar_produto": "ia", "preco_bom": "preco_bom", "reclame_aqui": "reclame_aqui",
             "nova_lista": "listas", "editar_lista": "listas"}


def features(cfg=None):
    cfg = config.load_config() if cfg is None else cfg
    online = "online" in (cfg.get("categorias") or list(settings.CATEGORIES))
    return {"online": online, "shopee": online and bool(shopee.shopee_enabled(cfg)), "postos": bool(fuel.gas_stations_on(cfg)),
            "repor": restock.restock_enabled(cfg, "inventario") or restock.restock_enabled(cfg, "cronologia"), "folhetos": options.option("folhetos", cfg), "ia": options.is_ai_enabled(cfg), "listas": restock.enabled_lists(cfg),
            "preco_bom": bool(fair_price.good_price_mode(cfg)), "reclame_aqui": bool(serpapi.serpapi_key())}


def enabled_tools(cfg=None):
    """As ferramentas do CorrerIA com a chave delas ligada (a recusa na hora fica, por garantia): sem os Postos, sem o
    economia_combustivel (e o economia_mudar_opcoes não fala dele); sem Usar IA, sem o economia_ler_arquivo (a foto é
    lida pela IA)."""
    r = features(cfg)
    out = [f for f in definitions.CORRERIA_TOOLS if r.get(KEY_TOOLS.get(f["nome"]), True)]
    if not r["postos"]:
        out = [dict(f, descricao=f["descricao"].replace("Combustíveis e no economia_combustivel", "Combustíveis")) if f["nome"] == "mudar_opcoes" else f
               for f in out]
    return out


def correria_instructions(cfg=None):
    """O CORRERIA_INSTRUCTIONS pelas chaves: sem a aba Online, sem o «e online». Com as listas prontas ligadas, a lista padrão pelo nome e a ordem de
    não perguntar qual."""
    txt = CORRERIA_INSTRUCTIONS if features(cfg)["online"] else CORRERIA_INSTRUCTIONS.replace(" do bairro e online, da ", " do bairro, da ")
    pad = config.default_list(cfg) if restock.enabled_lists(cfg or {}) else None
    if pad:
        txt += (f" Para pôr na lista sem a pessoa dizer qual lista pronta, use a lista padrão, «{pad['nome']}» (economia_por_na_lista "
                "sem lista): não pergunte em qual lista.")
    return txt
_CORRERIA_LOCK = threading.Lock()


def correria_check(cfg):
    """Depois de gravar a configuração: o correria.json de novo só se mudou o ligado ou o que dá para criar."""
    if (correria_is_enabled(cfg), correria_new(cfg), features(cfg)) != CORRERIA_SEEN["como"]:
        publish_to_correria(cfg)


def publish_to_correria(cfg=None):
    """Grava (ligado) ou apaga (desligado) share/economia/correria.json, só com permissão do dono e de uma vez."""
    cfg = config.load_config() if cfg is None else cfg
    if config.DID_NOT_OPEN:  # O arquivo de antes fica, e o CorrerIA recebe o erro, em vez de perder o EconomIA
        return
    with _CORRERIA_LOCK:  # A tela nova (um pedido da página) e a configuração gravada podem chegar juntas
        CORRERIA_SEEN["como"] = (correria_is_enabled(cfg), correria_new(cfg), features(cfg))
        try:
            if not correria_is_enabled(cfg):
                if os.path.exists(settings.CORRERIA_FILE):
                    os.remove(settings.CORRERIA_FILE)
                return
            url, ip_url = app_link.own_address("OFERTAS_URL_INTERNA", settings.PORT)
            body = {"app": "economia", "nome": "EconomIA", "assunto": CORRERIA_SUBJECT, "versao": settings.VERSION,
                     "url": url, "ip_url": ip_url, "chave": correria_key(), "ferramentas": "/api/integracao/ferramentas", "gravado_em": dates.now(),
                     "novos": correria_new(cfg), "recursos": features(cfg)}
            if SCREEN["caminho"]:  # sem saber ainda, sem a chave
                body["tela"] = SCREEN["caminho"]
            os.makedirs(settings.SHARE, exist_ok=True)
            tmp = settings.CORRERIA_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(body, f, ensure_ascii=False, indent=1)
            os.chmod(tmp, 0o600)
            os.replace(tmp, settings.CORRERIA_FILE)
        except OSError as e:
            settings.log(f"CorrerIA: não consegui gravar {settings.CORRERIA_FILE} ({e})")


def correria_authorized(headers):
    h = headers.get("Authorization") or ""
    return h.startswith("Bearer ") and hmac.compare_digest(h[7:].strip().encode(), correria_key().encode())
