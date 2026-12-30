"""As pastas, os endereços, os limites, as categorias de início e os erros do app."""
from shared import app_version
from shared import database
import errno
import logging
from shared import release_notes
import os
import re
import threading


VERSION = app_version.do_app(os.path.dirname(os.path.abspath(__file__)))
NEWS_ITEMS_VERSION = release_notes.read()  # O CHANGELOG.md desta versão e das de antes (Sobre › Novidades da versão)
DEV = os.environ.get("INV_DEV") == "1"
DATA_DIR = os.environ.get("INV_DATA", "/data")
SEED_DIR = os.environ.get("INV_SEED", "/app/seed")
WEB_DIR = os.environ.get("INV_WEB", "/app/web")
SHARE_DIR = os.environ.get("INV_SHARE", "/share/inventario")
# o arquivo do GerencIA na pasta share: a depreciação de cada categoria, para o Valor de hoje
GERENCIA_FILE = os.environ.get("INV_GERENCIA") or os.path.join(os.path.dirname(SHARE_DIR.rstrip("/")), "gerencia", "integracao.json")
# o do ResolvIA: com Usar equipamentos ligado lá, ele publica os equipamentos (os itens daqui) e a tarefa de cada um o do EconomIA: com Consumíveis
# do InventarIA ligado lá (Opções › Reposição), ele publica o endereço e a chave
ECONOMIA_FILE = os.environ.get("INV_ECONOMIA") or os.path.join(os.path.dirname(SHARE_DIR.rstrip("/")), "economia", "integracao.json")
RESOLVIA_FILE = os.environ.get("INV_RESOLVIA") or os.path.join(os.path.dirname(SHARE_DIR.rstrip("/")), "resolvia", "integracao.json")
# o do MemorIA: com Usar equipamentos ligado lá, ele publica a rota das anotações de cada item
MEMORIA_APP_FILE = os.environ.get("INV_MEMORIA") or os.path.join(os.path.dirname(SHARE_DIR.rstrip("/")), "memoria", "integracao.json")
# o do CronologIA: a tela dele no navegador e o espelho (as manutenções e as rotinas que ele leva às listas do ResolvIA, com o calendário e
# o evento de lá, CronologIA), para a ficha abrir o Editar de lá
CRONOLOGIA_FILE = os.environ.get("INV_CRONOLOGIA") or os.path.join(os.path.dirname(SHARE_DIR.rstrip("/")), "cronologia", "integracao.json")
# o central.json do CorrerIA: a central da chave do Gemini, sem segredo; com o `buscar`, a busca com fonte vai por ele
HUB_FILE = os.environ.get("INV_CENTRAL") or os.path.join(os.path.dirname(SHARE_DIR.rstrip("/")), "correria", "central.json")
CORRERIA_CHROME_FILE = os.environ.get("INV_CHROME_CORRERIA") or os.path.join(os.path.dirname(SHARE_DIR.rstrip("/")), "correria", "chrome.json")
# o que a casa escolheu no CorrerIA e vale aqui também: {bateria_fraca}
CORRERIA_HOUSE_FILE = os.environ.get("INV_CASA_CORRERIA") or os.path.join(os.path.dirname(SHARE_DIR.rstrip("/")), "correria", "casa.json")
EAN_CACHE_FILE = os.path.join(DATA_DIR, "ean_cache.json")
NFCE_CACHE_FILE = os.path.join(DATA_DIR, "nfce_cache.json")
NFCE_CACHE_LOCK = threading.Lock()
INVOICE_DEADLINE = 20  # O EconomIA compara cada linha da nota com a lista inteira
NFCE_SAVING = threading.Lock()  # Uma nota de cada vez (r_nfce_save)
MEDIA_ROOT = os.environ.get("INV_MEDIA", "/media")
PORT = int(os.environ.get("INV_PORT", "8099"))
ALLOWED_IPS = {ip.strip() for ip in os.environ.get("INV_ALLOW", "172.30.32.2").split(",") if ip.strip()}
HA_API = os.environ.get("INV_HA_API", "http://supervisor/core/api")
SUPERVISOR_TOKEN = os.environ.get("SUPERVISOR_TOKEN") or os.environ.get("HASSIO_TOKEN")
AI_MOCK = os.environ.get("INV_AI_MOCK") == "1"

DATA_FILE = os.path.join(DATA_DIR, "inventario.json")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")
CAME_BACK_FILE = os.path.join(DATA_DIR, "voltou.json")  # {"em": a data da versão que entrou no lugar do arquivo estragado}
USAGE_FILE = os.path.join(DATA_DIR, "uso_ia.json")
NEWS_FILE = os.path.join(DATA_DIR, "novidades.json")  # novidades conferidas e a escolha da IA (não entra no inventário)
FIPE_FILE = os.path.join(DATA_DIR, "fipe.json")  # A Tabela FIPE de cada código consultado (guardada por FIPE_DAYS)
FIPE_DAYS = 7
PAR_FILE = os.path.join(DATA_DIR, "pareceres.json")  # O parecer da IA de cada consumível (não entra no inventário)
REC_FILE = os.path.join(DATA_DIR, "recursos.json")  # os recursos de cada equipamento, ditos pela IA (não entra no inventário)
MARKET_FILE = os.path.join(DATA_DIR, "precos_mercado.json")  # Preço médio de venda de usados no Brasil, pela IA (não entra no inventário)
DELETED_FILE = os.path.join(DATA_DIR, "apagados.json")  # O que saiu nos últimos 30 dias (Dados › Apagados; não entra no inventário)
SECRETS_FILE = os.path.join(DATA_DIR, "segredos.json")  # chaves de APIs externas (600; nunca saem para a tela)
APIS_CACHE_FILE = os.path.join(DATA_DIR, "apis_cache.json")  # cota mensal de Google Cloud Vision e SerpApi
ML_CONDITION_FILE = os.path.join(DATA_DIR, "mercado_livre_condicao.json")  # os códigos de novo e de usado (mercado_livre_condition.py)
VISION_API = os.environ.get("INV_VISION_API", "https://vision.googleapis.com/{v}/images:annotate")  # a versão vem da tabela (shared/api_versions.py)
SERPAPI_API = os.environ.get("INV_SERPAPI", "https://serpapi.com/search.json")
SERPAPI_ACCOUNT = os.environ.get("INV_SERPAPI_CONTA", "https://serpapi.com/account")
APIS_LOCK = threading.Lock()
APPS_FILE = os.path.join(DATA_DIR, "apps.json")  # os apps usados nos celulares, pelo sensor Último app usado (não entra no inventário)
APPS_PC_FILE = os.path.join(DATA_DIR, "apps_pc.json")  # Os apps do computador, escritos pela pessoa ou lidos pela IA (não entra no inventário)
PHOTOS_DIR = os.path.join(DATA_DIR, "photos")
THUMBS_DIR = os.path.join(DATA_DIR, "thumbs")
ATTACHMENTS_DIR = os.path.join(DATA_DIR, "anexos")  # Os anexos dos itens e dos bens (nota fiscal, garantia, manual, recibo)
HISTORY_DIR = os.path.join(DATA_DIR, "history")
TMP_DIR = os.path.join(DATA_DIR, "tmp")
AI_TMP_REL = "inventario/ia-temp"  # relativo a /media (fonte de mídia "local" do HA)

MAX_BODY = 30 * 1024 * 1024
HISTORY_KEEP = 3  # versões anteriores: as 3 automáticas e as 3 de antes de uma mudança mais recentes, cada grupo à parte
HISTORY_EVERY = 10 * 60  # no máximo uma cópia automática a cada 10 minutos

CATS = {
    "eletronicos": "Eletrônicos", "moveis": "Móveis", "decoracao": "Decoração e arte",
    "colecao": "Colecionáveis", "cozinha": "Cozinha e bar", "texteis": "Tapetes e têxteis",
    "plantas": "Plantas", "livros": "Livros e jogos", "pets": "Pets", "saude": "Saúde",
    "vestuario": "Roupas e calçados", "utilidades": "Utilidades", "imoveis": "Imóveis", "veiculos": "Veículos", "outros": "Outros",
}
# Os consumíveis têm as categorias deles (à parte das da casa; os ids começam por "c-"), já com sugestões
CONS_CATS = {
    "c-limpeza": "Limpeza", "c-higiene": "Higiene e cuidados", "c-despensa": "Cozinha e despensa", "c-farmacia": "Farmácia",
    "c-pets": "Pets", "c-papelaria": "Escritório e papelaria", "c-manutencao": "Manutenção e reparos", "c-eletronicos": "Pilhas e eletrônicos",
    "c-carro": "Carro", "c-jardim": "Jardim", "c-outros": "Outros",
}
CONS_OTHERS = "c-outros"
ANOS_MAX = 100  # quantos anos um tipo de item pode durar
# A paleta da família (as 12 cores, a mesma ordem da tela); cada categoria tem uma (cor)
COLORS = ("vermelho", "coral", "laranja", "ouro", "verde", "menta", "turquesa", "azul", "indigo", "lilas", "rosa", "grafite")
# a cor de cada uma (o --a da folha de estilo): a barra de cada categoria nos gráficos do relatório em PDF
HEX_COLORS = {"vermelho": "#ff5a4f", "coral": "#ff8a65", "laranja": "#ffa23e", "ouro": "#f2c14e", "verde": "#8bd45f", "menta": "#4ed3a6",
             "turquesa": "#3ccbda", "azul": "#62b5ff", "indigo": "#8f9bff", "lilas": "#b99bff", "rosa": "#ff77a9", "grafite": "#b5b9c2"}
# a duração estimada de um consumível, em dias: os atalhos da tela (qualquer número de 1 a 3650 vale)
DURATIONS = ((7, "1 semana"), (15, "15 dias"), (30, "1 mês"), (90, "3 meses"), (180, "6 meses"), (365, "1 ano"))
AREAS = ("bens", "consumiveis")  # as áreas do sistema, fora da lista de cômodos e sempre depois deles, nesta ordem
ASSET_CATS = ("imoveis", "veiculos")  # os bens fora de casa (casa, terreno, carro); o resto vai em Outros
# as categorias fixas (sem Renomear nem Apagar): Eletrônicos (as novidades), Utilidades e Veículos (os Recursos de cada equipamento, que a
# IA diz)
FIXED_CATS = ("eletronicos", "utilidades", "veiculos")
REC_CATS = ("eletronicos", "utilidades", "veiculos")
MARKET_CATS = FIXED_CATS  # Categorias fixas da lista em lote de Pesquisas da IA › Preços de mercado
SAFE_CAT = re.compile(r"[a-z0-9][a-z0-9_-]{0,40}")
SAFE_FILE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,150}\.(?:jpe?g|png|webp)")
# O nome de um anexo no disco é só o sorteado (nada do que a pessoa escreveu): 24 letras de 0 a f e o tipo
ATTACHMENT_FILE = re.compile(r"[a-f0-9]{24}\.(?:pdf|jpg|png|webp)")
ATTACHMENT_MAX = 15 * 1024 * 1024  # cada anexo, como os arquivos da Conversa (chat_attachments)
ATTACHMENTS_MAX = 6  # por item
ATTACHMENT_EXT = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
LOOSE_ATTACHMENT_DAYS = 30  # um anexo sem item (o item foi apagado ou vendido e apagado) sai depois disso
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,80}")
ID_SEQ = re.compile(r"([a-z0-9]{1,8})-(\d{1,6})")  # o id de um item: o código do cômodo de quando nasceu e o número (sal-003)
BACKUP_NAME = re.compile(r"[^/\\\x00-\x1f.][^/\\\x00-\x1f]{0,150}\.zip", re.I)  # "inventario (1).zip", "- Cópia.zip"; sem barra nem ponto no começo
HISTORY_NAME = re.compile(r"inventario-(\d{8}-\d{6})(?:-(\d{1,3}))?\.json")  # -2, -3…: outra cópia no mesmo segundo
HISTORY_REASONS = "motivos.json"  # dentro de history/: por que cada cópia foi feita (antes de importar, antes de restaurar)

log = logging.getLogger("inventaria")


class ApiError(Exception):
    """msg: a frase para a pessoa. tecnico: o texto do Home Assistant ou da IA como veio, só para o Registro e o Uso da IA, nunca para a
    tela. demorou: passou do tempo de esperar a resposta. recusou: o Home Assistant respondeu que não, o que não é falta de resposta.
    said: só o que ele respondeu, sem o código nosso na frente; vazio quando não respondeu."""
    technical, took_long, refused, said = "", False, False, ""

    def __init__(self, status: int, msg: str, **extra):
        super().__init__(msg)
        self.status, self.msg, self.extra = status, msg, extra


def technical_error(status: int, msg: str, technical, took_long: bool = False) -> ApiError:
    """O ApiError com a frase para a pessoa e, à parte, o texto técnico numa linha só."""
    e = ApiError(status, msg)
    e.technical, e.took_long = " ".join(str(technical).split())[:300], took_long
    return e


# As frases da família, as mesmas nos 8 apps (a da cota é a QUOTA_MSG)
HA_MUTE = "O Home Assistant não respondeu. Espere um pouco e tente de novo."
HA_REFUSED = "O Home Assistant recusou o pedido. Tente de novo."
AI_MUTE = "A IA não respondeu. Tente de novo."


# O arquivo dos dados que não abre e o disco que não grava
DID_NOT_OPEN = "Não consegui abrir os dados guardados, e nada foi gravado. Restaure um backup em Mais › Configurações › Dados."
DID_NOT_OPEN_OUTSIDE = "O InventarIA não conseguiu abrir os dados dele. Abra o InventarIA e restaure um backup."
DISK_FULL = "O disco do Home Assistant está cheio. Nada foi salvo."
DID_NOT_WRITE = "Não consegui gravar no disco do Home Assistant. Nada foi salvo. Tente de novo."


class WriteFailed(ApiError, OSError):
    """O disco não gravou (cheio ou com defeito): a memória volta ao que está nele, e a tela diz o porquê. É também um
    OSError, para quem já trata a gravação que falha."""


def disk_full(e) -> bool:
    return isinstance(e, OSError) and (e.errno in (errno.ENOSPC, errno.EDQUOT) or "disk is full" in str(e))  # o SQLite diz com palavras


def did_not_write(e) -> WriteFailed:
    log.error("não gravou no disco: %s", e)
    if isinstance(e, database.DatabaseDamaged) or isinstance(e.__cause__, database.DatabaseDamaged):  # as opções moram no mesmo banco dos dados que não abriram
        return WriteFailed(409, DID_NOT_OPEN)
    return WriteFailed(507, DISK_FULL) if disk_full(e) else WriteFailed(500, DID_NOT_WRITE)


# -- rotas

# Aparência > Cor do app: vale para a casa toda. A paleta da família (as mesmas 12 cores em todos os apps, na ordem); None
# enquanto ninguém escolheu (a tela adota a do aparelho na primeira vez). Uma cor de antes da paleta vira a mais próxima.
ACCENTS = COLORS
OLD_ACCENTS = {"amarelo": "ouro", "kraft": "coral", "cinza": "grafite"}
NEWS_TICK = max(1, int(os.environ.get("INV_NEWS_TICK") or 1800))  # de quanto em quanto tempo o app olha se está na hora (s)
GERENCIA_NOT_SHARED = "O GerencIA não está compartilhando: ligue em GerencIA › Integrações com outros módulos."
