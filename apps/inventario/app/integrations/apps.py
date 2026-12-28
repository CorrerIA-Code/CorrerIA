"""A ligação com os outros apps: a chave, o arquivo na pasta share e o que está ligado."""
import os
import re
import threading
import time

from ai import requests
from data import files, store
from integrations import economia
from services import attachments as services_attachments, devices, enabled, news_settings, warranty
import settings
from shared import ligacao
from helpers import dates


class Conexao(ligacao.Conexao):
    """integracao: os outros apps leem os cômodos e as peças; correria: o CorrerIA, com as ferramentas."""

    def __init__(self, nome="integracao", campos=None):
        super().__init__(settings.DATA_DIR, settings.SHARE_DIR, nome, campos if campos is not None else {"app": "inventario", "nome": "InventarIA"},
                         settings.VERSION, settings.PORT, "INV_URL_INTERNA", settings.log.warning)
        self._trava = threading.Lock()

    def agora(self):
        return dates.now_iso()  # com o fuso, como o resto do app


CONEXAO = Conexao()


# O CorrerIA (o WhatsApp e qualquer IA com MCP) usa as ferramentas daqui (ferramentas.py): lê e
# grava o inventário. Só com Mais > Configurações > Integrações > CorrerIA ligado (desligado de início; não depende da IA,
# porque quem pensa é a IA do CorrerIA, o Claude ou o Gemini): grava share/inventario/correria.json com uma chave própria
# (/data/correria.key); desligado, o arquivo some e a rota responde 401.
CORRERIA_ASSUNTO = "inventário da casa: cômodos, itens com valor, categorias e os bens (casa, terreno, carro)"


# O correria.json também diz `tela`, o endereço desta tela no navegador, dentro do Home Assistant (o X-Ingress-Path que o ingress manda a cada
# pedido; guardado em /data/tela.txt), e `novos`, o que o + daqui cria, na ordem do menu e só o que está ligado. O CorrerIA abre
# <tela>/?novo=<tipo>&janela=1 num quadro (o app.js).
INGRESS_PATH = re.compile(r"/api/hassio_ingress/[A-Za-z0-9_-]{8,128}")
NOVOS = (("item", "Item", "package", lambda: enabled.itens_enabled()),
         ("catalog", "Catalogar itens com IA", "sparkles", lambda: enabled.itens_enabled() and requests.ai_enabled()),  # Como no menu do +
         ("bem", "Bem", "car", lambda: enabled.bens_enabled()),
         ("consumivel", "Consumível", "droplet", lambda: enabled.consumiveis_enabled()), ("comodo", "Cômodo", "door-open", lambda: enabled.itens_enabled()),
         # A Nova categoria e o Catalogar itens com IA
         ("categoria", "Categoria", "layers", lambda: enabled.itens_enabled() or enabled.bens_enabled() or enabled.consumiveis_enabled()),
         # O Pôr à venda
         ("venda", "Item à venda", "tag", lambda: enabled.itens_enabled() or enabled.bens_enabled()),
         # O Amar e o Odiar marca ou produto, com a condição da tela Amados e odiados (os consumíveis ligados); Item amado e Item odiado: um só, a
         # janela escolhe Amei ou Odiei
         ("gosto", "Gostos", "heart", lambda: enabled.consumiveis_enabled()),
         # 1.196.0 / 1.197.0: Nota / Cupom fiscal (NF-e / NFC-e) movido do CorrerIA para o InventarIA
         ("cupom", "Nota fiscal", "receipt", lambda: enabled.itens_enabled() or enabled.consumiveis_enabled()))
# O Novo app dos apps do computador saiu do menu (era da 1.176.0); pelo chat, a ferramenta continua


def correria_novos() -> list:
    return [{"tipo": t, "nome": n, "ic": i} for t, n, i, ligado in NOVOS if ligado()]


class ConexaoCorrerIA(Conexao):
    def __init__(self):
        super().__init__("correria", {"app": "inventario", "nome": "InventarIA", "assunto": CORRERIA_ASSUNTO,
                                      "ferramentas": "/api/integracao/ferramentas"})
        self.arq_tela = os.path.join(settings.DATA_DIR, "tela.txt")
        self._tela = None
        self.recursos = None  # o último recursos gravado

    def tela(self) -> str:
        """/api/hassio_ingress/<token>, ou "" sem saber ainda (o app não foi aberto desde que instalou)."""
        if self._tela is None:
            with self._trava:
                if self._tela is None:
                    try:
                        with open(self.arq_tela, encoding="utf-8") as f:
                            t = f.read().strip()
                    except OSError:
                        t = ""
                    self._tela = t if INGRESS_PATH.fullmatch(t) else ""
        return self._tela

    def nota_tela(self, cabecalho) -> None:
        """Um pedido da tela pelo ingress: o endereço novo fica guardado e vai para o correria.json."""
        p = str(cabecalho or "").rstrip("/")
        if p == self.tela() or not INGRESS_PATH.fullmatch(p):
            return
        with self._trava:
            if p == self._tela:  # outro pedido da mesma tela chegou antes
                return
            self._tela = p
            try:
                files.write_private(self.arq_tela, p)
            except OSError as e:  # só depois de reiniciar ele falta, até a tela ser aberta de novo
                settings.log.warning("Não consegui guardar o endereço da tela (%s)", e)
        correria_publicar()

    def extras(self) -> dict:
        self.recursos = correria_recursos()
        return {**({"tela": self.tela()} if self.tela() else {}), "novos": correria_novos(), "recursos": self.recursos}


def correria_conexao() -> Conexao:
    return ConexaoCorrerIA()


CORRERIA = correria_conexao()


def correria_enabled() -> bool:
    return store.STORE.settings.get("correria") is True


def correria_uso() -> dict | None:
    """O último uso das ferramentas ({app: o cliente, como Claude, em, nome: a ferramenta}), para a tela mostrar quando foi.
    Fica num arquivo: continua valendo depois de reiniciar ou atualizar o app."""
    u = files.read_json_ok(os.path.join(settings.DATA_DIR, "correria_uso.json"))
    return u if isinstance(u, dict) and u.get("em") else None


def correria_publicar():
    CORRERIA.publicar(correria_enabled())


# O `recursos` do correria.json diz ao CorrerIA o que está ligado aqui, cada id com a chave daqui (a tabela no DOCS.md). O valor_hoje e o
# compras_economia também dependem do GerencIA e do EconomIA compartilharem: o arquivo é gravado de novo quando o mapa muda (correria_conferir).
def correria_recursos() -> dict:
    itens, bens = enabled.itens_enabled(), enabled.bens_enabled()
    return {"consumiveis": enabled.consumiveis_enabled(), "bens": bens, "areas": itens, "novidades": news_settings.news_enabled() and requests.ai_enabled(),
            "aparelhos": devices.aparelhos_on(), "luz": devices.luz_on(), "valor_hoje": enabled.deprec_enabled(), "compras_economia": economia.economia_on(), "ia": requests.ai_enabled(),
            "zonas": enabled.zones_enabled() and itens, "garantia": warranty.garantia_enabled() and (itens or bens), "anexos": services_attachments.anexos_enabled(), "pecas": devices.pecas_on()}


def correria_conferir():
    """Grava o correria.json de novo se o recursos mudou sem passar pelas Configurações (o GerencIA ou o EconomIA)."""
    if correria_enabled() and getattr(CORRERIA, "recursos", None) != correria_recursos():
        correria_publicar()


def conexao_loop():
    # regravado a cada 15 minutos: um arquivo velho quer dizer que o InventarIA parou ou saiu
    while True:
        CONEXAO.publicar()
        correria_publicar()
        time.sleep(15 * 60)


# Como o consumível era antes da compra vinda do EconomIA, para o desfazer dela (inteiro, também com a duração e o dia de onde ela conta: a compra
# que alguém anotou aqui logo antes sumia): {id: {dia: o da compra, antes: o que ele era, dela: a duração e o durAt que ela gravou}}. No disco, por
# COMPRAS_ECO_DIAS dias: o Desfazer que esperava este app abrir chegava depois de ele reiniciar, e a validade e o lote da embalagem antiga não
# voltavam.
COMPRAS_ECO_ARQ, COMPRAS_ECO_DIAS = os.path.join(settings.DATA_DIR, "compras-do-economia.json"), 7
