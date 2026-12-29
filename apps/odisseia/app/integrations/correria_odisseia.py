"""A ligação com o CorrerIA: a chave, o arquivo na pasta share e o endereço da tela."""
import os

from services import title_rules as R
from ai import tools
from data import store
from integrations import gamerpower
import settings
from shared import safe_files
from shared import app_link

# ---------------------------------------------------------------- CorrerIA (o WhatsApp e qualquer IA com MCP)

class Conexao(app_link.Conexao):
    def __init__(self):
        super().__init__(settings.DATA_DIR, settings.SHARE_DIR, "correria", {
            "app": "odisseia", "nome": "OdisseIA", "ferramentas": "/api/integracao/ferramentas",
            "assunto": "filmes, séries, jogos e livros da casa: o que cada um quer ver (jogar, ler) ou já viu (jogou, leu), episódios, categorias e onde assistir",
        }, settings.VERSAO, settings.PORTA, "ODISSEIA_URL_INTERNA", settings.log)

    def extras(self):
        """O Adicionar do CorrerIA: a tela no navegador (sem saber ainda, sem ela), o que o + daqui cria e os recursos."""
        return {**({"tela": tela()} if tela() else {}), "novos": tools.novos(store.ler()), "recursos": recursos(store.ler())}


CORRERIA = Conexao()


def recursos(d):
    """O que está ligado aqui, para o CorrerIA: os tipos de Opções › O que controlar, o Guardar o que foi concluído (historico) e o Usar IA."""
    lig = R.tipos_ligados(d)
    return {"filmes": "filme" in lig, "series": "serie" in lig, "jogos": "jogo" in lig, "livros": "livro" in lig,
            "historico": R.guarda_concluidos(d), "ia": d["ajustes"].get("ia") is not False, "novidades": R.novidades_ligadas(d),
            "biblioteca": bool(R.lojas_ligadas(d)), "precos": R.precos_ligados(d) or R.gratis_ligado(d) or gamerpower.is_on(d["ajustes"])}


def correria_ligada():
    """Com os dados que não abriram, a ligação fica como estava (o arquivo dela no share diz): senão, ela se desligaria sozinha, e o backup
    restaurado voltaria sem o CorrerIA."""
    d = store.ler()
    return os.path.exists(CORRERIA.arq_share) if isinstance(d, store._NaoAbriu) else d["ajustes"]["correria"]


def publicar_correria():
    if not store.nao_abriram():  # o arquivo da ligação fica como estava, com o que esta casa usa
        CORRERIA.publicar(correria_ligada())


TELA = {"v": None}  # o endereço da tela no navegador (None: ainda não lido do /data)


def tela():
    if TELA["v"] is None:
        try:
            with open(settings.TELA_ARQ, encoding="utf-8") as f:
                t = f.read().strip()
        except OSError:
            t = ""
        TELA["v"] = t if settings.INGRESS_RE.match(t) else ""
    return TELA["v"]


def notar_ingress(headers):
    """Um pedido da tela pelo ingress: o endereço dela no navegador (X-Ingress-Path), guardado e dito ao CorrerIA.
    O Home Assistant 2027.12 manda só o X-Forwarded-Prefix, com o mesmo endereço. Com os dois, vale o X-Ingress-Path: um
    Home Assistant mais velho deixa passar o outro como o navegador mandou."""
    p = str(headers.get("X-Ingress-Path") or headers.get("X-Forwarded-Prefix") or "").rstrip("/")
    if not settings.INGRESS_RE.match(p) or p == tela():
        return
    TELA["v"] = p
    try:
        safe_files.gravar(settings.TELA_ARQ, p, 0o600)
    except OSError as e:  # só depois de reiniciar ele falta, até a tela abrir de novo
        settings.log("Não consegui guardar o endereço da tela:", e)
    publicar_correria()
