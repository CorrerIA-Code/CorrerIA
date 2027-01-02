"""O que o servidor guarda na memória enquanto roda."""
import os
import threading

import settings

READINGS = {}

SEARCH = {"rodando": False, "etapa": None, "atual": 0, "total": 0, "erro": None, "avisos": [], "terminou_em": None}
lock = threading.Lock()
# configuração: cada gravação aumenta "rev", e a página que gravou com a de antes recebe a de agora para juntar
cfg_lock = threading.Lock()
similar_lock = threading.Lock()
SIMILAR_FILE = os.path.join(settings.DATA, "similares.json")  # os similares achados de cada item (store_similar)
SIMILARS_ASKED = {}  # os itens de que o Onde dá para economizar pediu os similares, e quando (o swaps.ask_similars)
# quem gravou cada revisão pela tela (o X-Pagina da página); a mesma página gravando de novo não é conflito
REV_PAGE, REV_PAGE_MAX = {}, 300
SYNC = {"ultima": None, "erro": None, "chegaram": 0, "enviados": 0}
NO_SYNC = "Não consegui sincronizar agora. O EconomIA tenta de novo em um minuto."
