"""As pastas, os endereços, os limites e o que uma casa nova traz ligado."""
import os
import re
from datetime import datetime

from services import calc
from services import hourly_salary
from services import emergency_fund
from services import due_notices

VERSAO = "1.249.2"
PORTA = int(os.environ.get("GERENCIA_PORTA", "8099"))
DATA_DIR = os.environ.get("GERENCIA_DATA", "/data")
SHARE_DIR = os.environ.get("GERENCIA_SHARE", "/share/gerencia")
# As cores das pessoas e dos pets moram na CronologIA (o `pessoas` do integracao.json de lá)
CRONOLOGIA_ARQ = os.environ.get("GERENCIA_CRONOLOGIA", "/share/cronologia/integracao.json")
WWW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "www")
VERSOES = os.path.join(DATA_DIR, "versoes")
FOTOS = os.path.join(DATA_DIR, "fotos")
MEDIA_ROOT = os.environ.get("GERENCIA_MEDIA", "/media")
IA_TMP_REL = "gerencia/ia-temp"  # relativo a /media (fonte de mídia "local" do Home Assistant)
HA_API = os.environ.get("GERENCIA_HA_API", "http://supervisor/core/api")
HA_WS = os.environ.get("GERENCIA_HA_WS", "ws://supervisor/core/websocket")
IA_MOCK = os.environ.get("GERENCIA_IA_MOCK") == "1"
RE_FOTO = re.compile(r"[0-9]{8}-[0-9]{6}-[0-9a-f]{6}\.jpg")
DEV = os.environ.get("GERENCIA_DEV") == "1"
TOKEN = os.environ.get("SUPERVISOR_TOKEN") or os.environ.get("HASSIO_TOKEN")
# O ingress do Home Assistant sempre chega por este endereço.
PERMITIDOS = {"172.30.32.2", "127.0.0.1", "::1"}

MAX_VERSOES = 3
INTERVALO_VERSAO = 10 * 60
MAX_CORPO = 25 * 1024 * 1024

# O Importar, as pastas e o Falar dizem o que houve e o que fazer, com o mesmo texto dos outros apps
GRANDE_IMPORTAR = f"O arquivo passa de {MAX_CORPO // 1048576} MB, o máximo para importar."
MAX_ABERTO = 4 * MAX_CORPO  # Um .zip pequeno pode crescer mil vezes ao abrir e encher a memória ou o disco
NAO_E_BACKUP = "Este arquivo não é um backup do GerencIA. Escolha o arquivo de um Exportar ou de um backup."
DANIFICADO = "O arquivo está danificado. Exporte de novo e tente outra vez."
INCOMPLETO = "O arquivo está incompleto ou não é um backup. Baixe de novo e tente outra vez."
COMPACTADO = "O arquivo foi compactado de um jeito que o GerencIA não lê. Use o arquivo do Exportar como veio."
COM_SENHA = "O .zip tem senha. Use um backup sem senha."
SEM_MIDIA = ("O GerencIA não consegue gravar na pasta de mídia do Home Assistant, por onde os arquivos vão à IA. Confira se há "
             "espaço livre e reinicie o GerencIA em Configurações › Aplicativos do Home Assistant.")
SEM_SHARE = ("O GerencIA não consegue gravar na pasta do Home Assistant onde ficam os backups. Confira se há espaço livre e "
             "reinicie o GerencIA em Configurações › Aplicativos do Home Assistant.")
# o voice_input.py é igual em vários apps: o texto daqui se troca aqui, sem mexer no de todos
VOZ_COMO = ("Para falar em vez de digitar, o Home Assistant precisa de um assistente de voz com fala para texto. Crie um no "
            "Home Assistant, em Configurações › Assistentes de voz. Com o Home Assistant Cloud, ele já vem pronto.")
VOZ_SEM_MOTOR = "Para falar, o Home Assistant precisa de um assistente de voz"
# Sem o parêntese de código; o cartão IA mostra o Como configurar (sem_ia)
SEM_IA = "Nenhuma IA configurada no Home Assistant."

INDICES_PADRAO = {"auto": True, "fonte": "padrao", "atualizado_em": None, "datas": {}, "erro": None}  # os números de partida entram pela tabela (services/starting_rates.py)

# sensores: desligado até ligar em Mais › Configurações › Integrações; sensores_v marca os dados que já têm essa escolha
# cor_dia: a Cor do dia (Mais › Configurações › Aparência), ligada por padrão, também para quem já tinha escolhido uma cor
AJUSTES_PADRAO = {"tema": "auto", "cor": "#62B5FF", "cor_dia": True, "corrigir": True, "sensores": False, "sensores_v": 2, "ia_entidade": "", "ia_fotos": "", "ia_pesquisa": "", "voz_motor": "", "integracao": True, "bens": True, "bens_taxas": {},
                  "ia": True, "dicas": True, "dicas_auto": True, "dicas_freq": "mes", "dicas_hora": "08:00", "dicas_aviso": False, "dicas_para": [],
                  "email": False, "email_de": [], "email_remetentes": [], "email_aviso": False, "email_para": [], "correria": False,
                  "compras": False, "compras_sensores": {},  # A compra do cartão pelo aviso do banco: {o sensor: de quem é}; None: a escolha da versão de antes ainda não veio
                  "compras_fora": [],  # Só até ela vir: os celulares que tinham ficado de fora
                  "openfinance": False,  # O extrato dos bancos pelo Open Finance (as chaves ficam no bancos.json)
                  # Oportunidades de investimento (Mais › Invest): o que a pessoa quer (Avisar quando passar de: % do CDI,
                  # % ao ano, IPCA + %; None = não escolheu), as páginas de ofertas e o aviso no celular no horário
                  "op_cdi": None, "op_pre": None, "op_ipca": None, "op_aviso": False, "op_para": [], "op_hora": "10:00", "op_dias": 1, "op_simular": 10000,
                  # O mês fecha (Mais › Configurações › Opções › Fluxo de caixa): no último dia, num dia fixo ou no dia em que o salário entra
                  # (calc.fecha_cfg); e o Salário por hora (hourly_salary.py)
                  "mes_fecha": "ultimo", "mes_dia": calc.FECHA_DIA_PADRAO, "mes_fixo": "",
                  "dividir": False, "pix": {},  # O Dividir gastos e a chave Pix de cada pessoa (who_owes.py)
                  "financia": False,
                  "reembolsos": False,  # O que volta do plano, da empresa ou de alguém (refund.py)
                  "reserva_meta": emergency_fund.META,  # A meta da Reserva, em meses de gasto (emergency_fund.py)
                  "ano_inv": "", "ano_conta": [],  # As Contas do ano: onde o dinheiro fica e o que entra uma vez por ano (yearly_bills.py)
                  "hora_on": False, "hora_fixo": "", "hora_valor": 0, "hora_mes": hourly_salary.ESTIMATIVA_PADRAO,
                  "hora_aviso": False, "hora_aviso_hora": hourly_salary.AVISO_HORA, "hora_aviso_dias": list(hourly_salary.AVISO_DIAS), "hora_aviso_para": [],
                  "hora_folgas": [],  # Os dias marcados com Não trabalhei
                  **due_notices.AJUSTES,  # O Avisar no celular da conta e do investimento que vencem
                  # A Conta de luz busca o preço do kWh sozinha a cada en_cada dias (0: nunca) e avisa quem está em en_para quando ele muda
                  "en_cada": 0, "en_aviso": False, "en_para": [],
                  # O Procurar sozinho dos benefícios (no ben_hora, a cada ben_dias dias; o aviso para ben_para)
                  "ben_auto": False, "ben_dias": 30, "ben_hora": "10:00", "ben_para": [],
                  # Gráficos › Ordem dos cartões (vazia: a ordem de sempre, todos à vista)
                  "graficos_ordem": [], "graficos_ocultos": [],
                  # Agora › Ordem dos cartões, do mesmo jeito
                  "agora_ordem": [], "agora_ocultos": [],
                  # Relatório › Ordem dos cartões, os das três abas numa lista só; vale na tela e no PDF
                  "relatorio_ordem": [], "relatorio_ocultos": [],
                  # Os avisos sem o que resolver aqui (promoção, milhas, benefício para usar) que a pessoa já abriu: continuam na lista, fora do
                  # número do Agora
                  "avisos_vistos": [],
                  "backup_auto": True,  # O Criar backup sozinho (Dados › Backup na pasta share); só um desligado desliga
                  # As Oportunidades ligam e desligam a busca do Tesouro e das páginas dos bancos, a leitura delas pela IA, as assinaturas em
                  # promoção e o aviso
                  "oportunidades": True}
# Numa casa nova (sem o arquivo de dados ainda), o CronologIA, os Bens da casa e as Dicas de economia começam desligados e se ligam nas
# Configurações; uma casa que já usava fica como estava
DESLIGADOS_NA_NOVA = {"integracao": False, "bens": False, "dicas": False, "oportunidades": False}
# o que faz sentido em cada Avisar quando passar de (fora disso, não escolheu)
OP_FAIXA = {"op_cdi": (50.0, 300.0), "op_pre": (1.0, 60.0), "op_ipca": (0.0, 30.0)}
# Conferir sozinho: de quanto em quanto tempo os preços das assinaturas são conferidos de novo na página oficial
DICAS_FREQ = {"semana": 7, "quinzena": 15, "mes": 30}
AVISOS_VISTOS_MAX = 100  # Quantos avisos já abertos ficam guardados (avisos_vistos)
PEDIDOS_MAX = 20  # Os números das últimas gravações da tela (o pedido do put_state)
HORA_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
LISTAS = ("bancos", "investimentos", "historico", "lancamentos", "recorrencias", "categorias", "beneficios", "metas", "horas", "cofrinhos", "financiamentos")


def log(*a):
    print(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)


def agora_iso():
    return datetime.now().isoformat(timespec="seconds")
