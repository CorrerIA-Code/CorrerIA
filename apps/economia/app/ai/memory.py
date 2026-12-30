"""A Memória da IA da casa."""
from shared import ai_memory
import os

import settings

# A Memória da IA é uma só, da casa, na pasta share do Home Assistant (share/familia/memoria_ia.json; ai_memory.py, igual nos apps em Python). Este
# app tem o cartão dela (Integrações), lê e escreve ali e a põe na frente de toda instrução da IA daqui.
MEMORY_FILE = os.environ.get("MEMORIA_IA_ARQ") or os.path.join(os.path.dirname(settings.SHARE.rstrip("/")) or "/share", "familia", "memoria_ia.json")


def home_memories(now=None):
    """O bloco da Memória da IA para as instruções da IA ("" sem nada nela)."""
    return ai_memory.to_the_ai(MEMORY_FILE, now)


def memory_state():
    return {"lista": ai_memory.read(MEMORY_FILE), "max": ai_memory.MAX_SENTENCES}


def memory_change(c, who=""):
    """{acao: nova, texto} guarda uma frase; {acao: apagar, id} tira. Devolve a lista de agora (MemoryFailure diz o que vale)."""
    if c.get("acao") == "apagar":
        ai_memory.forget(c.get("id"), MEMORY_FILE)
    else:
        ai_memory.remember(c.get("texto"), "EconomIA", who or "", MEMORY_FILE)
    return memory_state()
