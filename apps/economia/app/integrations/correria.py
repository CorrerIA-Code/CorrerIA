"""A ligação com o CorrerIA: a chave, o endereço e o que ele pode criar."""
import hmac
import json
import os
import re
import socket
import threading

from assistant import definitions
from data import config
from helpers import dates
from integrations import serpapi, shopee
from services import fair_price, fuel, options, restock
import settings
from shared import ligacao

# ---------- CorrerIA: o WhatsApp, o Claude e o Gemini usam a lista e as ofertas daqui pelas ferramentas ----------
# Com Mais › Configurações › Integrações › CorrerIA ligado, o arquivo share/economia/correria.json diz onde estão as
# ferramentas e a chave (o contrato é o mesmo de todos os apps da família: ver o AGENTS.md do CorrerIA). Sem a IA daqui:
# as ferramentas só leem e gravam, com as regras da tela.
CORRERIA_USO = {"ultimo": None}  # a última ferramenta usada: {"app": "Claude", "em", "nome"}
CORRERIA_ASSUNTO = ("compras da casa: a lista de compras, o preço de cada item nos mercados, farmácias e pet shops do bairro "
                    "e online, ofertas e cupons")
CORRERIA_INSTRUCOES = (
    "EconomIA: a lista de compras da casa e os preços dos mercados, farmácias e pet shops do bairro e online, da última busca "
    "de preços (que roda no app). Valores em reais e datas no formato AAAA-MM-DD. Comece por economia_lista; economia_preco "
    "diz onde um produto está mais barato. Use o nome do item como está na lista. economia_reposicao mostra o que a casa "
    "compra de tempos em tempos e o que está na hora de repor. Antes de gravar, diga à pessoa o que vai ser feito.")


def correria_ligada(cfg=None):
    return (config.ler_config() if cfg is None else cfg).get("correria") is True


def correria_chave():
    return ligacao.chave_de(settings.CORRERIA_CHAVE)


def atalho(host=None):
    """Mais › Configurações › Opções › Atalho no celular: o caminho do painel do app no Home Assistant (/app/<slug>, desde
    o 2026.2), pelo nome do contêiner: a1b2c3d4-ofertas-do-bairro -> /app/a1b2c3d4_ofertas_do_bairro. OFERTAS_HOST faz o
    papel do nome nos testes; fora do Home Assistant, None (o cartão não aparece)."""
    h = host or os.environ.get("OFERTAS_HOST") or socket.gethostname()
    return "/app/" + h.replace("-", "_") if re.fullmatch(r"[a-z0-9]+-ofertas-do-bairro", h or "") else None


# ---------- O Adicionar do CorrerIA ----------
# O correria.json diz o endereço da tela no navegador (`tela`: o X-Ingress-Path que o ingress manda a cada pedido da tela,
# guardado em /data/tela.txt) e o que dá para criar aqui (`novos`); o CorrerIA abre <tela>/?novo=<tipo>&janela=1 num
# quadro, e a página mostra só a janela de cadastro daquele tipo (veja "1.79.0, o Adicionar do CorrerIA" em docs/tecnico.md).
INGRESS_CAMINHO = re.compile(r"/api/hassio_ingress/[A-Za-z0-9_-]{8,128}")
_TELA_TRAVA = threading.Lock()


def tela_lida():
    """O endereço guardado da última vez (sem saber ainda, o app nunca aberto desde que instalou: None)."""
    try:
        with open(settings.TELA_ARQ, encoding="utf-8") as f:
            t = f.read().strip()
    except OSError:
        return None
    return t if INGRESS_CAMINHO.fullmatch(t) else None


TELA = {"caminho": tela_lida()}


def anotar_tela(cabecalho):
    """Um pedido da tela pelo ingress: o endereço dela no navegador. Mudou (o token do ingress muda numa instalação nova),
    guarda em /data/tela.txt (600) e grava o correria.json de novo."""
    p = str(cabecalho or "").strip().rstrip("/")
    if not INGRESS_CAMINHO.fullmatch(p) or p == TELA["caminho"]:
        return
    with _TELA_TRAVA:
        if p == TELA["caminho"]:
            return
        TELA["caminho"] = p
        try:
            os.makedirs(settings.DATA, exist_ok=True)
            tmp = settings.TELA_ARQ + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(p)
            os.chmod(tmp, 0o600)
            os.replace(tmp, settings.TELA_ARQ)
        except OSError as e:
            settings.log(f"não consegui guardar o endereço da tela ({e})")
    publicar_correria()


def correria_novos(cfg):
    """O que o Adicionar do CorrerIA cria aqui, na ordem da tela: o item da lista de compras (com as listas prontas
    ligadas, só com uma lista: sem lista aberta, nada entra) e a Nova reposição de Mais › Reposição."""
    listas = (cfg.get("opcoes") or {}).get("listas") is True
    tem_lista = any(isinstance(x, dict) and x.get("id") and x.get("nome") for x in cfg.get("listas") or [])
    novos = [{"tipo": "item", "nome": "Item", "ic": "shopping-cart"}] if not listas or tem_lista else []
    return [*novos, {"tipo": "reposicao", "nome": "Reposição", "ic": "repeat"}]


CORRERIA_VISTO = {"como": None}  # o que o último correria.json gravado disse: (ligado, novos, recursos)
# O que está ligado, com os nomes da família (o CONTRATO.md do CorrerIA): online (a aba Online de Mais › Lojas), shopee (a Shopee marcada no Online,
# com as chaves), postos (os Postos de combustível), repor (a Reposição de algum app: os remédios do CronologIA ou os consumíveis do InventarIA),
# folhetos (os Folhetos de Mais › Configurações › Opções) e ia (Usar IA). Vai no correria.json e decide a lista de ferramentas.
FERR_DA_CHAVE = {"combustivel": "postos", "ler_arquivo": "ia", "avaliar_produto": "ia", "preco_bom": "preco_bom", "reclame_aqui": "reclame_aqui"}


def recursos(cfg=None):
    cfg = config.ler_config() if cfg is None else cfg
    online = "online" in (cfg.get("categorias") or list(settings.CATEGORIAS))
    return {"online": online, "shopee": online and bool(shopee.shopee_ligada(cfg)), "postos": bool(fuel.postos_on(cfg)),
            "repor": restock.repor_ligado(cfg, "inventario") or restock.repor_ligado(cfg, "cronologia"), "folhetos": options.opcao("folhetos", cfg), "ia": options.ia_ligada(cfg),
            "preco_bom": bool(fair_price.preco_bom_modo(cfg)), "reclame_aqui": bool(serpapi.serpapi_chave())}


def ferramentas_ligadas(cfg=None):
    """As ferramentas do CorrerIA com a chave delas ligada (a recusa na hora fica, por garantia): sem os Postos, sem o
    economia_combustivel (e o economia_mudar_opcoes não fala dele); sem Usar IA, sem o economia_ler_arquivo (a foto é
    lida pela IA)."""
    r = recursos(cfg)
    out = [f for f in definitions.FERRAMENTAS_CORRERIA if r.get(FERR_DA_CHAVE.get(f["nome"]), True)]
    if not r["postos"]:
        out = [dict(f, descricao=f["descricao"].replace("Combustíveis e no economia_combustivel", "Combustíveis")) if f["nome"] == "mudar_opcoes" else f
               for f in out]
    return out


def instrucoes_correria(cfg=None):
    """O CORRERIA_INSTRUCOES pelas chaves: sem a aba Online, sem o «e online». Com as listas prontas ligadas, a lista padrão pelo nome e a ordem de
    não perguntar qual."""
    txt = CORRERIA_INSTRUCOES if recursos(cfg)["online"] else CORRERIA_INSTRUCOES.replace(" do bairro e online, da ", " do bairro, da ")
    pad = config.lista_padrao(cfg) if restock.listas_ligadas(cfg or {}) else None
    if pad:
        txt += (f" Para pôr na lista sem a pessoa dizer qual lista pronta, use a lista padrão, «{pad['nome']}» (economia_por_na_lista "
                "sem lista): não pergunte em qual lista.")
    return txt
_CORRERIA_TRAVA = threading.Lock()


def correria_conferir(cfg):
    """Depois de gravar a configuração: o correria.json de novo só se mudou o ligado ou o que dá para criar."""
    if (correria_ligada(cfg), correria_novos(cfg), recursos(cfg)) != CORRERIA_VISTO["como"]:
        publicar_correria(cfg)


def publicar_correria(cfg=None):
    """Grava (ligado) ou apaga (desligado) share/economia/correria.json, só com permissão do dono e de uma vez."""
    cfg = config.ler_config() if cfg is None else cfg
    if config.NAO_ABRIU:  # O arquivo de antes fica, e o CorrerIA recebe o erro, em vez de perder o EconomIA
        return
    with _CORRERIA_TRAVA:  # A tela nova (um pedido da página) e a configuração gravada podem chegar juntas
        CORRERIA_VISTO["como"] = (correria_ligada(cfg), correria_novos(cfg), recursos(cfg))
        try:
            if not correria_ligada(cfg):
                if os.path.exists(settings.CORRERIA_ARQ):
                    os.remove(settings.CORRERIA_ARQ)
                return
            url, ip_url = ligacao.endereco("OFERTAS_URL_INTERNA", settings.PORT)
            corpo = {"app": "economia", "nome": "EconomIA", "assunto": CORRERIA_ASSUNTO, "versao": settings.VERSAO,
                     "url": url, "ip_url": ip_url, "chave": correria_chave(), "ferramentas": "/api/integracao/ferramentas", "gravado_em": dates.agora(),
                     "novos": correria_novos(cfg), "recursos": recursos(cfg)}
            if TELA["caminho"]:  # sem saber ainda, sem a chave
                corpo["tela"] = TELA["caminho"]
            os.makedirs(settings.SHARE, exist_ok=True)
            tmp = settings.CORRERIA_ARQ + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(corpo, f, ensure_ascii=False, indent=1)
            os.chmod(tmp, 0o600)
            os.replace(tmp, settings.CORRERIA_ARQ)
        except OSError as e:
            settings.log(f"CorrerIA: não consegui gravar {settings.CORRERIA_ARQ} ({e})")


def correria_autorizado(headers):
    h = headers.get("Authorization") or ""
    return h.startswith("Bearer ") and hmac.compare_digest(h[7:].strip().encode(), correria_chave().encode())
