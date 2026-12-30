"""O que o servidor guarda na memória enquanto roda."""
import os
import threading

import settings

READINGS = {}

SEARCH = {"rodando": False, "etapa": None, "atual": 0, "total": 0, "erro": None, "avisos": [], "terminou_em": None}
lock = threading.Lock()
# configuração: cada gravação aumenta "rev"; o diário guarda o que veio do HA para juntar com o painel
cfg_lock = threading.Lock()
similar_lock = threading.Lock()
SIMILAR_FILE = os.path.join(settings.DATA, "similares.json")  # os similares achados de cada item (store_similar)
JOURNAL = []
JOURNAL_MAX = 300
# a revisão mais nova que perdeu entradas no corte do diário (não dá mais para juntar inteira)
JOURNAL_CUTOFF = {"rev": 0}
# quem gravou cada revisão pela tela (o X-Pagina da página); a mesma página gravando de novo não é conflito
REV_PAGE = {}
SYNC = {"ultima": None, "erro": None, "chegaram": 0, "enviados": 0}
NO_SYNC = "Não consegui sincronizar agora. O EconomIA tenta de novo em um minuto."
