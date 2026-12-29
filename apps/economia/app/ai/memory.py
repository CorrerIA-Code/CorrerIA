"""A Memória da IA da casa."""
from shared import ai_memory
import os

import settings

# A Memória da IA é uma só, da casa, na pasta share do Home Assistant (share/familia/memoria_ia.json; ai_memory.py, igual nos apps em Python). Este
# app tem o cartão dela (Integrações), lê e escreve ali e a põe na frente de toda instrução da IA daqui.
MEMORIA_ARQ = os.environ.get("MEMORIA_IA_ARQ") or os.path.join(os.path.dirname(settings.SHARE.rstrip("/")) or "/share", "familia", "memoria_ia.json")


def lembrancas_da_casa(agora=None):
    """O bloco da Memória da IA para as instruções da IA ("" sem nada nela)."""
    return ai_memory.para_a_ia(MEMORIA_ARQ, agora)


def memoria_estado():
    return {"lista": ai_memory.ler(MEMORIA_ARQ), "max": ai_memory.MAX_FRASES}


def memoria_mudar(c, quem=""):
    """{acao: nova, texto} guarda uma frase; {acao: apagar, id} tira. Devolve a lista de agora (ErroMemoria diz o que vale)."""
    if c.get("acao") == "apagar":
        ai_memory.esquecer(c.get("id"), MEMORIA_ARQ)
    else:
        ai_memory.lembrar(c.get("texto"), "EconomIA", quem or "", MEMORIA_ARQ)
    return memoria_estado()
