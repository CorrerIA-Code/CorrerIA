"""As lembranças da casa."""
from shared import ai_memory
import os

from integrations import house_assist
import settings

# As lembranças da casa são frases que valem em toda conversa da IA. A memória é uma só, de todos os apps, na pasta share
# (share/familia/memoria_ia.json, pelo ai_memory.py); as deste arquivo antigo vão para lá, e ele sai
LEMBRANCAS_ARQ = os.path.join(settings.DATA_DIR, "lembrancas.json")
LEMBRANCAS_SHARE = os.path.join(settings.SHARE_DIR, "correria", "lembrancas.json")  # o que o CorrerIA publicava para os outros apps: sai
MEMORIA_ARQ = os.environ.get("MEMORIA_IA_ARQ") or os.path.join(settings.SHARE_DIR, "familia", "memoria_ia.json")
MAX_LEMBRANCAS = ai_memory.MAX_FRASES


def lembrancas():
    return ai_memory.ler(MEMORIA_ARQ)


def lembrar(texto, pessoa=None):
    """Guarda uma frase na memória da casa (a mesma não entra duas vezes). Devolve o texto guardado; ValueError diz o que vale."""
    ai_memory.lembrar(texto, "CorrerIA", str((pessoa or {}).get("nome") or ""), MEMORIA_ARQ)
    return " ".join(str(texto or "").split())[:ai_memory.MAX_LETRAS]


def esquecer(lid):
    ai_memory.esquecer(lid, MEMORIA_ARQ)


def texto_lembrancas(busca=None):
    """Correria_lembrancas: as frases da Memória da IA, numeradas. Busca, só as que têm o trecho (o número
    continua o da lista inteira, que o correria_esquecer usa)."""
    ls = lembrancas()
    if not ls:
        return "A Memória da IA está vazia."
    q = house_assist.dobrar(" ".join(str(busca or "").split()))
    achadas = [(i, l) for i, l in enumerate(ls, 1) if not q or q in house_assist.dobrar(str(l.get("texto") or ""))]
    if not achadas:
        return f"Nenhuma das {len(ls)} frases da Memória da IA tem «{busca}»."
    n = len(achadas)
    linhas = [f"{n} {'frase' if n == 1 else 'frases'} na Memória da IA da casa" + (f" com «{busca}» (de {len(ls)}):" if q else ":")]
    for i, l in achadas:
        em = str(l.get("em") or "")[:10]
        de = ", ".join(x for x in (str(l.get("app") or ""), f"{em[8:10]}/{em[5:7]}/{em[:4]}" if len(em) == 10 else "") if x)
        linhas.append(f"{i}. {l.get('texto')}" + (f" ({de})" if de else ""))
    return "\n".join(linhas)


def esquecer_frase(v):
    """Correria_esquecer: apaga uma frase pelo número (o de correria_lembrancas) ou por um trecho. ValueError diz o que vale."""
    ls = lembrancas()
    t = " ".join(str(v or "").split())
    if not t:
        raise ValueError("Falta a frase: o número de correria_lembrancas ou um trecho dela.")
    if t.isdigit():
        achadas = [ls[int(t) - 1]] if 1 <= int(t) <= len(ls) else []
    else:
        n = house_assist.dobrar(t)
        achadas = [l for l in ls if n in house_assist.dobrar(str(l.get("texto") or ""))]
    if not achadas:
        raise ValueError("Não achei essa frase na Memória da IA. Veja as de agora em correria_lembrancas.")
    if len(achadas) > 1:
        raise ValueError(f"{len(achadas)} frases têm esse trecho: mande o número (correria_lembrancas).")
    try:
        esquecer(achadas[0]["id"])
    except ai_memory.ErroMemoria as e:
        raise ValueError(str(e)) from e
    return f"Apagada da Memória da IA: «{achadas[0].get('texto')}»."
