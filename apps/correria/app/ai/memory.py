"""As lembranças da casa."""
from shared import ai_memory
import os

from integrations import house_assist
import settings

# As lembranças da casa são frases que valem em toda conversa da IA. A memória é uma só, de todos os apps, na pasta share
# (share/familia/memoria_ia.json, pelo ai_memory.py); as deste arquivo antigo vão para lá, e ele sai
MEMORIES_FILE = os.path.join(settings.DATA_DIR, "lembrancas.json")
MEMORIES_SHARE = os.path.join(settings.SHARE_DIR, "correria", "lembrancas.json")  # o que o CorrerIA publicava para os outros apps: sai
MEMORY_FILE = os.environ.get("MEMORIA_IA_ARQ") or os.path.join(settings.SHARE_DIR, "familia", "memoria_ia.json")
MAX_MEMORIES = ai_memory.MAX_SENTENCES


def memories():
    return ai_memory.read(MEMORY_FILE)


def remember(text, person=None):
    """Guarda uma frase na memória da casa (a mesma não entra duas vezes). Devolve o texto guardado; ValueError diz o que vale."""
    ai_memory.remember(text, "CorrerIA", str((person or {}).get("nome") or ""), MEMORY_FILE)
    return " ".join(str(text or "").split())[:ai_memory.MAX_LETTERS]


def forget_memory(lid):
    ai_memory.forget(lid, MEMORY_FILE)


def memories_text(search=None):
    """Correria_lembrancas: as frases da Memória da IA, numeradas. Busca, só as que têm o trecho (o número
    continua o da lista inteira, que o correria_esquecer usa)."""
    ls = memories()
    if not ls:
        return "A Memória da IA está vazia."
    q = house_assist.fold(" ".join(str(search or "").split()))
    found = [(i, l) for i, l in enumerate(ls, 1) if not q or q in house_assist.fold(str(l.get("texto") or ""))]
    if not found:
        return f"Nenhuma das {len(ls)} frases da Memória da IA tem «{search}»."
    n = len(found)
    rows = [f"{n} {'frase' if n == 1 else 'frases'} na Memória da IA da casa" + (f" com «{search}» (de {len(ls)}):" if q else ":")]
    for i, l in found:
        at = str(l.get("em") or "")[:10]
        src = ", ".join(x for x in (str(l.get("app") or ""), f"{at[8:10]}/{at[5:7]}/{at[:4]}" if len(at) == 10 else "") if x)
        rows.append(f"{i}. {l.get('texto')}" + (f" ({src})" if src else ""))
    return "\n".join(rows)


def forget_sentence(v):
    """Correria_esquecer: apaga uma frase pelo número (o de correria_lembrancas) ou por um trecho. ValueError diz o que vale."""
    ls = memories()
    t = " ".join(str(v or "").split())
    if not t:
        raise ValueError("Falta a frase: o número de correria_lembrancas ou um trecho dela.")
    if t.isdigit():
        found = [ls[int(t) - 1]] if 1 <= int(t) <= len(ls) else []
    else:
        n = house_assist.fold(t)
        found = [l for l in ls if n in house_assist.fold(str(l.get("texto") or ""))]
    if not found:
        raise ValueError("Não achei essa frase na Memória da IA. Veja as de agora em correria_lembrancas.")
    if len(found) > 1:
        raise ValueError(f"{len(found)} frases têm esse trecho: mande o número (correria_lembrancas).")
    try:
        forget_memory(found[0]["id"])
    except ai_memory.MemoryFailure as e:
        raise ValueError(str(e)) from e
    return f"Apagada da Memória da IA: «{found[0].get('texto')}»."
