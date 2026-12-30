"""As pastas, as portas, os endereços e os limites do app, e o registro."""
from shared import app_version
from shared import release_notes
import os
import re
import threading
from collections import defaultdict
from datetime import datetime

from integrations import whatsapp


def cor_ok(cor) -> dict:
    """{"cor": "#rrggbb"} quando a cor do GerencIA é uma cor de verdade, senão {}."""
    c = str(cor or "").strip()
    return {"cor": c} if re.fullmatch(r"#[0-9A-Fa-f]{3}(?:[0-9A-Fa-f]{3})?", c) else {}

VERSAO = app_version.do_app(os.path.dirname(os.path.abspath(__file__)))
NOVIDADES = release_notes.ler()  # As Novidades da versão, no Sobre (o CHANGELOG.md, lido uma vez)
DATA_DIR = os.environ.get("CORRERIA_DATA", "/data")
SHARE_DIR = os.environ.get("CORRERIA_SHARE", "/share")
MEDIA_DIR = os.environ.get("CORRERIA_MEDIA", "/media")
SSL_DIR = os.environ.get("CORRERIA_SSL", "/ssl")
PORTA = int(os.environ.get("CORRERIA_PORTA", "8099"))
PORTA_WEBHOOK = int(os.environ.get("CORRERIA_PORTA_WEBHOOK", "8443"))
# A porta do túnel da Cloudflare (o app Cloudflared): a mesma porta pública, em http e só na rede de casa (o https é o da Cloudflare, na 443, sem
# abrir porta no roteador); só com o túnel ligado na tela
PORTA_TUNEL = int(os.environ.get("CORRERIA_PORTA_TUNEL", "8444"))
WWW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "www")
DEV = os.environ.get("CORRERIA_DEV") == "1"            # no computador: a tela sem o painel e Ana e Beto de exemplo
LOG_HTTP = os.environ.get("CORRERIA_LOG_HTTP") != "0"   # no computador, cada pedido no registro (os testes desligam)
TOKEN = os.environ.get("SUPERVISOR_TOKEN")
HA_API = os.environ.get("CORRERIA_HA_API", "http://supervisor/core/api")
HA_WS = os.environ.get("CORRERIA_HA_WS", "ws://supervisor/core/websocket")  # A Energia (energy/get_prefs)
SUPERVISOR = os.environ.get("CORRERIA_SUPERVISOR", "http://supervisor")  # O endereço da tela de cada app (addons/<slug>/info)
GRAPH = os.environ.get("CORRERIA_GRAPH", whatsapp.GRAPH)
# Só o painel do Home Assistant (ingress). A própria máquina fica de fora: o Chrome virtual roda nela, e um site aberto nele poderia mandar
# pedidos como se fosse o painel (até «destranque a porta» na Conversa)
PERMITIDOS = {"172.30.32.2"}
CONFIG_ARQ = os.path.join(DATA_DIR, "config.json")
CANAL = threading.local()  # o canal da pergunta que está na IA agora (whatsapp ou conversa), para o Uso da IA
CONVERSAS_ARQ = os.path.join(DATA_DIR, "conversas.json")
MCP_ARQ = os.path.join(DATA_DIR, "mcp.json")
RONDAS_ARQ = os.path.join(DATA_DIR, "rondas.json")  # O histórico das rondas (as últimas 500)
PULOS_ARQ = os.path.join(DATA_DIR, "ronda_pulos.json")  # {ronda: {cômodo, ou "": quando foi pulada}}
PENDENTE_VALE = 30 * 60       # uma mudança proposta espera o "sim" por até 30 minutos
MAX_MCP = 1024 * 1024
MAX_CORPO = 3 * 1024 * 1024   # a Meta manda até 3 MB
MAX_HISTORICO = 16            # as últimas mensagens de cada pessoa que vão junto com a pergunta
HORAS_CONVERSA = 12           # depois disso, a conversa recomeça
MAX_REGISTRO = 60             # as últimas mensagens que a tela mostra
PESSOA_RE = re.compile(r"^person\.[a-z0-9_]+$")

TRAVA = threading.Lock()
# uma pergunta de cada vez por pessoa (a conversa fica na ordem); RLock: o álbum fecha dentro do tratar quando ALBUM_SEG é 0
travas_numero = defaultdict(threading.RLock)
ESTADO = {"ultimo_webhook": None, "assinatura_errada": None, "verificado_em": None, "conta": None, "conta_em": None, "conta_erro": "", "ia": None}


def log(*a):
    print(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)


def agora_iso():
    return datetime.now().isoformat(timespec="seconds")


IA_RE = re.compile(r"^(ai_task\.[a-z0-9_]+)?$")
IA_ESCOLHA_RE = re.compile(r"^(ai_task\.[a-z0-9_]+|claude|gemini|chatgpt|openrouter)?$")  # A de ler fotos e a de pesquisar
QUEM_RESPONDE = {"ha": "IA do Home Assistant", "claude": "Claude API", "gemini": "Gemini API", "chatgpt": "ChatGPT API", "openrouter": "OpenRouter API"}  # os nomes em Quem responde na Conversa
GEMINI_CHAVE_RE = re.compile(r"^[A-Za-z0-9._-]{30,200}$")  # A do Google AI Studio (AIza…, 39 letras)
CLAUDE_CHAVE_RE = re.compile(r"^sk-ant-[A-Za-z0-9_-]{20,250}$")  # e a do Claude Console (sk-ant-api03-…)
CHATGPT_CHAVE_RE = re.compile(r"^sk-(?!ant-|or-)[A-Za-z0-9_-]{20,300}$")  # A da OpenAI (sk-proj-…)
OPENROUTER_CHAVE_RE = re.compile(r"^sk-or-[A-Za-z0-9_-]{20,250}$")  # sk-or-v1-… e 64 letras e números
CHAVE_RE = {"gemini": GEMINI_CHAVE_RE, "claude": CLAUDE_CHAVE_RE, "chatgpt": CHATGPT_CHAVE_RE, "openrouter": OPENROUTER_CHAVE_RE}
CHAVE_COMECA = {"gemini": "AIza", "claude": "sk-ant-", "chatgpt": "sk-", "openrouter": "sk-or-"}
STT_RE = re.compile(r"^(stt\.[a-z0-9_]{1,80}|correria\.(?:gemini|chatgpt))?$")  # Ou o Gemini daqui; Ou o ChatGPT
# A tela mostra as de sempre e o Outro; aqui vale qualquer número da faixa
RECOLHER_MAX = 120  # em minutos: a Conversa da Tela cheia recolhe depois de tanto sem uso (a tela: 1, 3, 5 e 10)
APAGAR_MAX = 3650  # em dias: as conversas paradas há mais que isso saem (a tela: 7, 30 e 90; 0: nunca)


# Num erro que ninguém previu, a tela diz o que fazer; o texto do programa (em inglês) fica no Registro
ERRO_TXT = "Não consegui fazer isso agora. Tente de novo."
