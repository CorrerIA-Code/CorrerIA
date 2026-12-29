"""As pastas, os endereços e os limites do app, e o registro."""
from shared import app_version
import os
import re
import sys
import threading
from datetime import datetime

from integrations import gamerpower
from integrations import igdb as G
from integrations import book_search as L
from integrations import omdb
from shared import release_notes
from services import leaving_soon as SD
from integrations import tmdb as T

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)


VERSAO = app_version.do_app(os.path.dirname(os.path.abspath(__file__)))
DA_VERSAO = release_notes.ler()  # O Novidades da versão do Sobre, esta e as cinco de antes (o CHANGELOG.md)
DEV = os.environ.get("ODISSEIA_DEV") == "1"
DATA_DIR = os.environ.get("ODISSEIA_DATA", "/data")
SHARE_DIR = os.environ.get("ODISSEIA_SHARE", "/share/odisseia")
# As cores das pessoas e dos pets moram na CronologIA (o `pessoas` do integracao.json de lá)
CRONOLOGIA_ARQ = os.environ.get("ODISSEIA_CRONOLOGIA", "/share/cronologia/integracao.json")
GERENCIA_ARQ = os.environ.get("ODISSEIA_GERENCIA", "/share/gerencia/integracao.json")  # As assinaturas da casa
WWW = os.environ.get("ODISSEIA_WWW", os.path.join(AQUI, "www"))
PORTA = int(os.environ.get("ODISSEIA_PORTA", "8099"))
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
OL_INTERVALO = float(os.environ.get("ODISSEIA_OL_INTERVALO", L.INTERVALO))
GB_API = os.environ.get("ODISSEIA_GB", L.GB_API)  # O Google Books e a BrasilAPI
GB_IMG = os.environ.get("ODISSEIA_GB_IMG", L.GB_IMG)
BRASILAPI = os.environ.get("ODISSEIA_BRASILAPI", L.BRASILAPI)
MOTN_API = os.environ.get("ODISSEIA_MOTN", SD.API)  # O que sai dos streamings
OMDB_API = os.environ.get("ODISSEIA_OMDB", omdb.API)  # As notas do público e da crítica
GAMERPOWER_API = os.environ.get("ODISSEIA_GAMERPOWER", gamerpower.API)  # Os jogos grátis das lojas
SEGREDOS_ARQ = os.path.join(DATA_DIR, "segredos.json")
CAPAS = os.path.join(DATA_DIR, "capas")
VERSOES = os.path.join(DATA_DIR, "versoes")
BACKUPS = os.path.join(SHARE_DIR, "backups")
PERMITIDOS = {"172.30.32.2", "127.0.0.1", "::1"}  # o ingress do Home Assistant chega sempre por este endereço
# O endereço da tela no navegador, dentro do Home Assistant (/api/hassio_ingress/<token>), pelo cabeçalho X-Ingress-Path de cada pedido; vai
# para o correria.json (tela), e o Adicionar do CorrerIA abre a janela de cadastro daqui num quadro. Fica no /data, para depois de reiniciar
INGRESS_RE = re.compile(r"^/api/hassio_ingress/[A-Za-z0-9_-]{8,128}$")
TELA_ARQ = os.path.join(DATA_DIR, "tela.txt")
MAX_CORPO = 1024 * 1024
MAX_IMPORTAR = 120 * 1024 * 1024
# Os erros do Importar e das pastas do Home Assistant, iguais nos 8 apps. O arquivo vem em base64 no pedido (4 letras a cada 3 bytes): o máximo do
# arquivo é 3/4 do MAX_IMPORTAR
GRANDE_IMPORTAR = f"O arquivo passa de {MAX_IMPORTAR * 3 // 4 // 1048576} MB, o máximo para importar."
NAO_E_BACKUP = "Este arquivo não é um backup do OdisseIA. Escolha o arquivo de um Exportar ou de um backup."
DANIFICADO = "O arquivo está danificado. Exporte de novo e tente outra vez."
INCOMPLETO = "O arquivo está incompleto ou não é um backup. Baixe de novo e tente outra vez."
COMPACTADO = "O arquivo foi compactado de um jeito que o OdisseIA não lê. Use o arquivo do Exportar como veio."
COM_SENHA = "O .zip tem senha. Use um backup sem senha."
SEM_MIDIA = ("O OdisseIA não consegue gravar na pasta de mídia do Home Assistant, por onde os arquivos vão à IA. Confira se há "
             "espaço livre e reinicie o OdisseIA em Configurações › Aplicativos do Home Assistant.")
SEM_SHARE = ("O OdisseIA não consegue gravar na pasta do Home Assistant onde ficam os backups. Confira se há espaço livre e "
             "reinicie o OdisseIA em Configurações › Aplicativos do Home Assistant.")
TRAVA = threading.RLock()
ERRO_INTERNO = "O OdisseIA falhou ao fazer isso. Tente de novo; se repetir, veja o Registro do OdisseIA."


def log(*partes):
    print(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), *partes, flush=True)


def agora_iso():
    return datetime.now().isoformat(timespec="seconds")
