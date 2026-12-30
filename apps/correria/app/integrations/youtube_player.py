"""O YouTube da Tela cheia."""
from shared import security

from integrations import youtube
import context
from services import config, state
import settings

# ---------------------------------------------------------------- O YouTube da Tela cheia
# O player do YouTube (www.youtube.com/embed, o normal: a conta do Google do navegador da TV vale, com o Premium e o
# histórico) num quadro, as capas da busca (i.ytimg.com) e, só com o YouTube ligado, o script oficial do tocador.
SITE = "https://www.youtube.com"


def page_csp(body):
    csp = security.csp(body, img="https://i.ytimg.com") + f"; frame-src 'self' {SITE}"
    return csp.replace("script-src 'self'", f"script-src 'self' {SITE}", 1) if config.load_config()["youtube_on"] else csp


def youtube_enabled(c=None):
    """O YouTube vale com a chave dele e a Tela cheia ligadas e o painel da CronologIA com os botões no alto."""
    c = c or config.load_config()
    pn = state.dashboard() if c["youtube_on"] and c["cheia"] else None
    return bool(pn and pn.endswith("&conversa=1"))


def _how_many(qs):
    asked = (qs.get("quantos") or [""])[0]
    return int(asked) if asked.isdecimal() else None


def youtube_get(p, qs):
    c = config.load_config()
    if not youtube_enabled(c):
        raise ValueError("O YouTube da Tela cheia está desligado.")
    if p == "/api/youtube":  # os Recentes, se há a chave da busca e o Chrome virtual (dentro do CorrerIA)
        return {**context.YT.shown(_how_many(qs)), "chave": bool(c["youtube_chave"]), "chrome": context.CHROME.state()}
    if p == "/api/youtube/buscar":
        return {"resultados": context.YT.search(c["youtube_chave"], (qs.get("q") or [""])[0], settings.now_iso()[:10])}
    if p == "/api/youtube/titulo":  # o vídeo da vez, na fila ou na lista: o script do YouTube só diz o id
        video = youtube.read_link((qs.get("id") or [""])[0])
        return {"titulo": youtube.title(video)["titulo"] if video and video["id"] else ""}
    if p == "/api/youtube/pedido":  # o que a IA pôs para tocar (o youtube_tocar); a Tela cheia pergunta a cada 3 segundos
        return context.YT.request_of()
    raise LookupError("Não achei.")


def youtube_post(p, c):
    if p == "/api/youtube/chave":  # Configurações › Integrações › YouTube: confere e guarda (vazio apaga)
        v = str(c.get("chave") or "").strip()
        config.save_config({"youtube_chave": youtube.testar_chave(v) if v else ""})
        return state.app_state()
    if not youtube_enabled():
        raise ValueError("O YouTube da Tela cheia está desligado.")
    if p == "/api/youtube/abrir":  # o link colado, um da busca ou dos Recentes: entra nos Recentes, com o título
        return {"video": context.YT.open_(c, settings.now_iso()), **context.YT.shown()}
    if p == "/api/youtube/esquecer":  # tira dos Recentes
        context.YT.forget(c.get("id"), c.get("lista"))
        return context.YT.shown(c.get("quantos") if isinstance(c.get("quantos"), int) else None)
    raise LookupError("Não achei.")
