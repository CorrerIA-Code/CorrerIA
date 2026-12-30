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

TOGETHER = choose_together.TogetherSession()


def _together_valid(d):
    """Os títulos que podem estar numa escolha: os filmes e as séries do Quero ver."""
    return {t["id"] for t in d["titulos"] if t["tipo"] in ("filme", "serie") and t["situacao"] == "quero"}


def together_screen(d, user_id):
    """{pode: quem tem login (só eles respondem no seu celular), agora: a escolha aberta para quem está na tela, ou None}."""
    return {"pode": [p["id"] for p in home_assistant.people_list() if p.get("usuario")], "agora": TOGETHER.view(home_assistant.me(user_id), _together_valid(d))}


def together_call(src, who):
    """O aviso no celular de quem foi chamado; o toque abre a escolha."""
    try:
        ps = {p["id"]: p for p in news.NOTICES.people_list()}
    except (*covers.ERRORS, IA.AiError, ValueError, TypeError) as e:
        settings.log("Avisos: sem as pessoas do Home Assistant:", e)
        return 0
    name = next((p["nome"] for p in home_assistant.people_list() if p["id"] == src), "").split(" ")[0]
    targets = list(dict.fromkeys(c for pid in who for c in (ps.get(pid) or {}).get("celulares", [])))
    text = {"title": "Escolher juntos", "message": f"{name} chamou você para escolher o que ver."}
    return news.NOTICES.submit(targets, text, "odisseia-juntos", full_path="/juntos", channel="Escolher juntos") if targets else 0


def together_act(body, user_id):
    d = store.read()
    pid, are_valid, action = home_assistant.me(user_id), _together_valid(d), body.get("acao")
    if action == "comecar":
        call_fn = TOGETHER.start(pid, body.get("quem"), body.get("ids"), [p["id"] for p in home_assistant.people_list() if p.get("usuario")], are_valid)
        if call_fn:
            threading.Thread(target=together_call, args=(pid, call_fn), daemon=True).start()
    elif action == "votar":
        TOGETHER.vote(pid, body.get("id"), body.get("sim"), are_valid)
    elif action in ("seguir", "fechar", "sair"):
        {"seguir": TOGETHER.follow, "fechar": TOGETHER.close, "sair": TOGETHER.leave}[action](pid, are_valid)
    else:
        raise ValueError("Ação desconhecida.")
    return together_screen(d, user_id)
