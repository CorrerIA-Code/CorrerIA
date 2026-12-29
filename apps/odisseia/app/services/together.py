"""Escolher juntos: cada um responde no seu celular."""
import threading

from ai import ai_odisseia as IA
from services import choose_together
from data import store
from integrations import home_assistant
from services import covers
from services import news
import settings

# ---------------------------------------------------------------- Escolher juntos (choose_together.py)

JUNTOS = choose_together.Juntos()


def _juntos_valem(d):
    """Os títulos que podem estar numa escolha: os filmes e as séries do Quero ver."""
    return {t["id"] for t in d["titulos"] if t["tipo"] in ("filme", "serie") and t["situacao"] == "quero"}


def juntos_tela(d, usuario):
    """{pode: quem tem login (só eles respondem no seu celular), agora: a escolha aberta para quem está na tela, ou None}."""
    return {"pode": [p["id"] for p in home_assistant.pessoas() if p.get("usuario")], "agora": JUNTOS.ver(home_assistant.eu(usuario), _juntos_valem(d))}


def juntos_chamar(de, quem):
    """O aviso no celular de quem foi chamado; o toque abre a escolha."""
    try:
        ps = {p["id"]: p for p in news.AVISOS.pessoas()}
    except (*covers.ERROS, IA.ErroIA, ValueError, TypeError) as e:
        settings.log("Avisos: sem as pessoas do Home Assistant:", e)
        return 0
    nome = next((p["nome"] for p in home_assistant.pessoas() if p["id"] == de), "").split(" ")[0]
    alvos = list(dict.fromkeys(c for pid in quem for c in (ps.get(pid) or {}).get("celulares", [])))
    texto = {"title": "Escolher juntos", "message": f"{nome} chamou você para escolher o que ver."}
    return news.AVISOS.enviar(alvos, texto, "odisseia-juntos", caminho="/juntos", canal="Escolher juntos") if alvos else 0


def juntos_agir(corpo, usuario):
    d = store.ler()
    pid, valem, acao = home_assistant.eu(usuario), _juntos_valem(d), corpo.get("acao")
    if acao == "comecar":
        chamar = JUNTOS.comecar(pid, corpo.get("quem"), corpo.get("ids"), [p["id"] for p in home_assistant.pessoas() if p.get("usuario")], valem)
        if chamar:
            threading.Thread(target=juntos_chamar, args=(pid, chamar), daemon=True).start()
    elif acao == "votar":
        JUNTOS.votar(pid, corpo.get("id"), corpo.get("sim"), valem)
    elif acao in ("seguir", "fechar", "sair"):
        getattr(JUNTOS, acao)(pid, valem)
    else:
        raise ValueError("Ação desconhecida.")
    return juntos_tela(d, usuario)
