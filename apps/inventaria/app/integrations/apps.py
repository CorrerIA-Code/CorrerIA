"""A ligação com os outros apps: a chave, o arquivo na pasta share e o que está ligado."""
import os
import re
import threading
import time

from ai import requests_inventaria as requests
from data import files, store
from integrations import economia
from services import attachments as services_attachments, devices, enabled, news_settings, warranty
import settings
from shared.late_call import after
from shared import app_link
from helpers import dates


class Connection(app_link.Connection):
    """integracao: os outros apps leem os cômodos e as peças; correria: o CorrerIA, com as ferramentas."""

    def __init__(self, name="integracao", fields=None):
        super().__init__(settings.DATA_DIR, settings.SHARE_DIR, name, fields if fields is not None else {"app": "inventario", "nome": "InventarIA"},
                         settings.VERSION, settings.PORT, "INV_URL_INTERNA", settings.log.warning)
        self._lock = threading.Lock()

    def now(self):
        return dates.now_iso()  # com o fuso, como o resto do app


CONNECTION = Connection()


# O CorrerIA usa as ferramentas daqui: lê e grava o inventário. Só com Mais > Configurações > Integrações > CorrerIA ligado (desligado de
# início; não depende da IA, porque quem pensa é a de lá): grava share/inventario/correria.json com uma chave própria (/data/correria.key);
# desligado, o arquivo some e a rota responde 401.
CORRERIA_SUBJECT = "inventário da casa: cômodos, itens com valor, categorias e os bens (casa, terreno, carro)"


# O correria.json também diz `tela`, o endereço desta tela no navegador, dentro do Home Assistant (o X-Ingress-Path de cada pedido; guardado
# em /data/tela.txt), e `novos`, o que o + daqui cria, na ordem do menu e só o que está ligado. O CorrerIA abre <tela>/?novo=<tipo>&janela=1
# num quadro.
INGRESS_PATH = re.compile(r"/api/hassio_ingress/[A-Za-z0-9_-]{8,128}")
NEW_ONES = (("item", "Item", "package", after(enabled, "items_enabled")),
         ("catalog", "Catalogar itens com IA", "sparkles", lambda: enabled.items_enabled() and requests.ai_enabled()),  # Como no menu do +
         ("bem", "Bem", "car", after(enabled, "assets_enabled")),
         ("consumivel", "Consumível", "droplet", after(enabled, "consumables_enabled")), ("comodo", "Cômodo", "door-open", after(enabled, "items_enabled")),
         # A Nova categoria e o Catalogar itens com IA
         ("categoria", "Categoria", "layers", lambda: enabled.items_enabled() or enabled.assets_enabled() or enabled.consumables_enabled()),
         ("venda", "Item à venda", "tag", lambda: enabled.items_enabled() or enabled.assets_enabled()),
         # O Amar e o Odiar marca ou produto, com a condição da tela Amados e odiados (os consumíveis ligados); Item amado e Item odiado: um só, a
         # janela escolhe Amei ou Odiei
         ("gosto", "Gostos", "heart", after(enabled, "consumables_enabled")),
         ("cupom", "Nota fiscal", "receipt", lambda: enabled.items_enabled() or enabled.consumables_enabled()))
# O app do computador não está no menu: só se cria pela ferramenta


def correria_new() -> list:
    return [{"tipo": t, "nome": n, "ic": i} for t, n, i, is_enabled in NEW_ONES if is_enabled()]


class CorrerIAConnection(Connection):
    def __init__(self):
        super().__init__("correria", {"app": "inventario", "nome": "InventarIA", "assunto": CORRERIA_SUBJECT,
                                      "ferramentas": "/api/integracao/ferramentas"})
        self.screen_file = os.path.join(settings.DATA_DIR, "tela.txt")
        self._screen = None
        self.features = None  # o último recursos gravado

    def screen(self) -> str:
        """/api/hassio_ingress/<token>, ou "" sem saber ainda (o app não foi aberto desde que instalou)."""
        if self._screen is None:
            with self._lock:
                if self._screen is None:
                    try:
                        with open(self.screen_file, encoding="utf-8") as f:
                            t = f.read().strip()
                    except OSError:
                        t = ""
                    self._screen = t if INGRESS_PATH.fullmatch(t) else ""
        return self._screen

    def invoice_screen(self, header) -> None:
        """Um pedido da tela pelo ingress: o endereço novo fica guardado e vai para o correria.json."""
        p = str(header or "").rstrip("/")
        if p == self.screen() or not INGRESS_PATH.fullmatch(p):
            return
        with self._lock:
            if p == self._screen:  # outro pedido da mesma tela chegou antes
                return
            self._screen = p
            try:
                files.write_private(self.screen_file, p)
            except OSError as e:  # só depois de reiniciar ele falta, até a tela ser aberta de novo
                settings.log.warning("Não consegui guardar o endereço da tela (%s)", e)
        correria_publish()

    def extras(self) -> dict:
        self.features = correria_resources()
        return {**({"tela": self.screen()} if self.screen() else {}), "novos": correria_new(), "recursos": self.features}


def correria_connection() -> Connection:
    return CorrerIAConnection()


CORRERIA = correria_connection()


def correria_enabled() -> bool:
    return store.STORE.settings.get("correria") is True


def correria_usage() -> dict | None:
    """O último uso das ferramentas ({app: o cliente, como Claude, em, nome: a ferramenta}), para a tela mostrar quando foi.
    Fica num arquivo: continua valendo depois de reiniciar ou atualizar o app."""
    u = files.read_json_ok(os.path.join(settings.DATA_DIR, "correria_uso.json"))
    return u if isinstance(u, dict) and u.get("em") else None


def correria_publish():
    CORRERIA.publish(correria_enabled())


# O `recursos` do correria.json diz ao CorrerIA o que está ligado aqui, cada id com a chave daqui (a tabela no DOCS.md). O valor_hoje e o
# compras_economia também dependem do GerencIA e do EconomIA compartilharem: o arquivo é gravado de novo quando o mapa muda (correria_check).
def correria_resources() -> dict:
    items, assets = enabled.items_enabled(), enabled.assets_enabled()
    return {"consumiveis": enabled.consumables_enabled(), "bens": assets, "areas": items, "novidades": news_settings.news_enabled() and requests.ai_enabled(),
            "aparelhos": devices.devices_on(), "luz": devices.electricity_on(), "valor_hoje": enabled.deprec_enabled(), "compras_economia": economia.economia_on(), "ia": requests.ai_enabled(),
            "zonas": enabled.zones_enabled() and items, "garantia": warranty.warranty_enabled() and (items or assets), "anexos": services_attachments.attachments_enabled(), "pecas": devices.parts_on()}


def correria_check():
    """Grava o correria.json de novo se o recursos mudou sem passar pelas Configurações (o GerencIA ou o EconomIA)."""
    if correria_enabled() and getattr(CORRERIA, "features", None) != correria_resources():
        correria_publish()


def connection_loop():
    # regravado a cada 15 minutos: um arquivo velho quer dizer que o InventarIA parou ou saiu
    while True:
        CONNECTION.publish()
        correria_publish()
        time.sleep(15 * 60)


# Como o consumível era antes da compra vinda do EconomIA, para o desfazer dela (inteiro, com a duração e o dia de onde ela conta): {id:
# {dia: o da compra, antes: o que ele era, dela: a duração e o durAt que ela gravou}}. No disco, por ECO_SHOPPING_DAYS dias: o Desfazer pode
# chegar depois de este app reiniciar.
ECO_SHOPPING_FILE, ECO_SHOPPING_DAYS = os.path.join(settings.DATA_DIR, "compras-do-economia.json"), 7
