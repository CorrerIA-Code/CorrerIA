"""As pastas, os endereços e os limites do app, e o registro."""
from shared import app_version
import os
import re
import sys
import threading
from datetime import datetime

from integrations import igdb as G
from integrations import book_search as L
from integrations import omdb
from shared import release_notes
from services import leaving_soon as SD
from integrations import tmdb as T

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


VERSION = app_version.do_app(os.path.dirname(os.path.abspath(__file__)))
OF_VERSION = release_notes.read()  # O Novidades da versão do Sobre, esta e as cinco de antes (o CHANGELOG.md)
DEV = os.environ.get("ODISSEIA_DEV") == "1"
DATA_DIR = os.environ.get("ODISSEIA_DATA", "/data")
SHARE_DIR = os.environ.get("ODISSEIA_SHARE", "/share/odisseia")
# As cores das pessoas e dos pets moram na CronologIA (o `pessoas` do integracao.json de lá)
CRONOLOGIA_FILE = os.environ.get("ODISSEIA_CRONOLOGIA", "/share/cronologia/integracao.json")
GERENCIA_FILE = os.environ.get("ODISSEIA_GERENCIA", "/share/gerencia/integracao.json")  # As assinaturas da casa
WWW = os.environ.get("ODISSEIA_WWW", os.path.join(HERE, "www"))
PORT = int(os.environ.get("ODISSEIA_PORTA", "8099"))
TOKEN = os.environ.get("SUPERVISOR_TOKEN")
HA_API = os.environ.get("ODISSEIA_HA_API", "http://supervisor/core/api")
HA_WS = os.environ.get("ODISSEIA_HA_WS", "ws://supervisor/core/websocket")  # Os registros (o celular pelo aparelho)
TMDB_API = os.environ.get("ODISSEIA_TMDB", T.API)
TMDB_IMG = os.environ.get("ODISSEIA_TMDB_IMG", T.IMG)
IGDB_API = os.environ.get("ODISSEIA_IGDB", G.API)
IGDB_TOKEN = os.environ.get("ODISSEIA_TWITCH", G.TOKEN)
IGDB_IMG = os.environ.get("ODISSEIA_IGDB_IMG", G.IMG)
# Os livros, pela Open Library (sem conta); nos testes, uma de mentira e sem o intervalo entre os pedidos
OL_API = os.environ.get("ODISSEIA_OL", L.API)
OL_IMG = os.environ.get("ODISSEIA_OL_IMG", L.IMG)
OL_INTERVAL = float(os.environ.get("ODISSEIA_OL_INTERVALO", L.INTERVAL))
GB_API = os.environ.get("ODISSEIA_GB", L.GB_API)  # O Google Books e a BrasilAPI
GB_IMG = os.environ.get("ODISSEIA_GB_IMG", L.GB_IMG)
BRASILAPI = os.environ.get("ODISSEIA_BRASILAPI", "")  # só para testes, no lugar do da tabela
MOTN_API = os.environ.get("ODISSEIA_MOTN", SD.API)  # O que sai dos streamings
OMDB_API = os.environ.get("ODISSEIA_OMDB", omdb.API)  # As notas do público e da crítica
GAMERPOWER_API = os.environ.get("ODISSEIA_GAMERPOWER")  # Os jogos grátis das lojas, nos testes; sem ela, o endereço da tabela
SECRETS_PATH = os.path.join(DATA_DIR, "segredos.json")
COVERS = os.path.join(DATA_DIR, "capas")
VERSIONS = os.path.join(DATA_DIR, "versoes")
BACKUPS = os.path.join(SHARE_DIR, "backups")
ALLOWED = {"172.30.32.2", "127.0.0.1", "::1"}  # o ingress do Home Assistant chega sempre por este endereço
# O endereço da tela no navegador, dentro do Home Assistant (/api/hassio_ingress/<token>), pelo cabeçalho X-Ingress-Path de cada pedido; vai
# para o correria.json (tela), e o Adicionar do CorrerIA abre a janela de cadastro daqui num quadro. Fica no /data, para depois de reiniciar
INGRESS_RE = re.compile(r"^/api/hassio_ingress/[A-Za-z0-9_-]{8,128}$")
SCREEN_PATH = os.path.join(DATA_DIR, "tela.txt")
MAX_BODY = 1024 * 1024
MAX_IMPORT = 120 * 1024 * 1024  # num pedido só; a tela manda em partes, de qualquer tamanho (shared/python/upload_parts.py)
MAX_OPEN = 200 << 20  # até este tamanho, o .zip abre sem olhar quanto cresceu
GROWS = 20  # um .zip malfeito cresce mil vezes ao abrir; o do Exportar, de texto e imagens, nem perto disso
# Os erros do Importar e das pastas do Home Assistant, iguais nos 8 apps. O arquivo vem em base64 no pedido (4 letras a cada 3 bytes): o máximo do
# arquivo é 3/4 do MAX_IMPORT
BIG_IMPORT = f"O arquivo passa de {MAX_IMPORT * 3 // 4 // 1048576} MB, o máximo para importar."
NOT_A_BACKUP = "Este arquivo não é um backup do OdisseIA. Escolha o arquivo de um Exportar ou de um backup."
DAMAGED = "O arquivo está danificado. Exporte de novo e tente outra vez."
INCOMPLETE = "O arquivo está incompleto ou não é um backup. Baixe de novo e tente outra vez."
COMPRESSED = "O arquivo foi compactado de um jeito que o OdisseIA não lê. Use o arquivo do Exportar como veio."
WITH_PASSWORD = "O .zip tem senha. Use um backup sem senha."
NO_MEDIA = "Não consegui preparar o arquivo para a IA. Confira se há espaço livre e reinicie o OdisseIA em Configurações › Aplicativos do Home Assistant."
NO_SHARE = ("O OdisseIA não consegue gravar na pasta do Home Assistant onde ficam os backups. Confira se há espaço livre e "
             "reinicie o OdisseIA em Configurações › Aplicativos do Home Assistant.")
LOCK = threading.RLock()
INTERNAL_ERROR = "O OdisseIA falhou ao fazer isso. Tente de novo; se repetir, veja o Registro do OdisseIA."


def log(*parts):
    print(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), *parts, flush=True)


def now_iso():
    return datetime.now().isoformat(timespec="seconds")
