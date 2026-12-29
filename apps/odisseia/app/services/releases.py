"""O aviso no dia em que sai algo da lista."""
import json
import os

from ai import ai_odisseia as IA
from services import title_rules as R
from data import store
from integrations import sensors
from services import covers
from services import news
from services import stores
import settings

# ---------------------------------------------------------------- O aviso no dia em que sai algo da lista
SAI_ARQ = os.path.join(settings.DATA_DIR, "sai.json")  # o dia do último aviso: um por dia, também depois de reiniciar
SAI_LINHA = {"filme": "estreia do filme", "jogo": "lançamento do jogo"}


def sai_texto(itens):
    """O aviso, com uma linha por título: [(nome, tipo, o episódio)]."""
    linhas = [f"{nome}: {ep or SAI_LINHA[tipo]}" for nome, tipo, ep in itens]
    mais = [f"e mais {len(linhas) - 6}"] if len(linhas) > 7 else []
    return {"title": "🎬 Sai hoje" if len(linhas) == 1 else f"🎬 Saem hoje {len(linhas)} títulos", "message": "\n".join(linhas[:6] + mais if mais else linhas)}


def sai_volta(agora=None):
    """Uma passada: ligado, a partir do Horário, com algo que sai hoje, um aviso por pessoa de Quem recebe, com o que está marcado
    para ela e o que é de todos. Se nenhum celular recebeu (o Home Assistant reiniciando), a próxima passada tenta de novo."""
    d, agora = store.ler(), agora or news.nov_agora()
    a, hoje = d["ajustes"], agora.date().isoformat()
    if not a["sai_aviso"] or not a["sai_para"] or agora.strftime("%H:%M") < a["sai_hora"] or sai_dia() == hoje:
        return 0
    itens = [t for _, t in R.saem(d, hoje)]
    if not itens:
        return 0
    try:
        ps = {p["id"]: p for p in news.AVISOS.pessoas()}
    except (*covers.ERROS, IA.ErroIA, ValueError, TypeError) as e:
        settings.log("Avisos: sem as pessoas do Home Assistant:", e)
        return 0
    n = 0
    for pid in a["sai_para"]:
        meus = [(t["nome"], t["tipo"], sensors.ep_de(t, hoje)) for t in itens if not a["quem"] or not t["quem"] or pid in t["quem"]]
        cels = (ps.get(pid) or {}).get("celulares") or []
        if meus and cels:
            n += news.AVISOS.enviar(cels, sai_texto(meus), "odisseia-sai", caminho="/", canal="O que sai hoje")
    if n:
        stores._gravar_json(SAI_ARQ, {"dia": hoje})
    return n


def sai_dia():
    try:
        with open(SAI_ARQ, encoding="utf-8") as f:
            return str(json.load(f).get("dia") or "")
    except (OSError, ValueError, AttributeError):
        return ""


def eu_com_celular(usuario):
    """Testar no meu celular: a pessoa que está na tela, com o celular dela; sem um dos dois, o erro diz o que fazer."""
    eu_ = next((p for p in news.AVISOS.pessoas() if usuario and p["user_id"] == usuario), None)
    if not eu_:
        raise ValueError("Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).")
    if not eu_["celulares"]:
        raise ValueError("Nenhum celular ligado a você.")
    return eu_


def sai_testar(usuario):
    n = news.AVISOS.enviar(eu_com_celular(usuario)["celulares"], sai_texto([("Série de exemplo", "serie", "T1 E2"), ("Filme de exemplo", "filme", "")]), "odisseia-teste", caminho="/", canal="O que sai hoje")
    if not n:
        raise ValueError("O Home Assistant não aceitou o aviso.")
    return {"celulares": n}
