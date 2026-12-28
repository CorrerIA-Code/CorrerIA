"""O que o servidor guarda na memória enquanto roda."""
import os
import threading

import settings

LEITURAS = {}

BUSCA = {"rodando": False, "etapa": None, "atual": 0, "total": 0, "erro": None, "avisos": [], "terminou_em": None}
_trava = threading.Lock()
# configuração: cada gravação aumenta "rev"; o diário guarda o que veio do HA para juntar com o painel
_cfg_trava = threading.Lock()
_similares_trava = threading.Lock()
SIMILARES_FILE = os.path.join(settings.DATA, "similares.json")  # os similares achados de cada item (guardar_similares)
DIARIO = []
DIARIO_MAX = 300
# a revisão completa: a revisão mais nova que perdeu entradas no corte do diário (não dá mais para juntar inteira)
_DIARIO_CORTE = {"rev": 0}
# a revisão completa: quem gravou cada revisão pela tela (o X-Pagina da página); a mesma página gravando de novo não é conflito
_REV_PAGINA = {}
SYNC = {"ultima": None, "erro": None, "chegaram": 0, "enviados": 0}
SEM_SINCRONIZAR = "Não consegui sincronizar agora. O EconomIA tenta de novo em um minuto."
