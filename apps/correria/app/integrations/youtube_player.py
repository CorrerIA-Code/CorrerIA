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


def csp_pagina(corpo):
    csp = security.csp(corpo, img="https://i.ytimg.com") + f"; frame-src 'self' {SITE}"
    return csp.replace("script-src 'self'", f"script-src 'self' {SITE}", 1) if config.ler_config()["youtube_on"] else csp


def youtube_ligado(c=None):
    """O YouTube vale com a chave dele e a Tela cheia ligadas e o painel da CronologIA com os botões no alto."""
    c = c or config.ler_config()
    pn = state.painel() if c["youtube_on"] and c["cheia"] else None
    return bool(pn and pn.endswith("&conversa=1"))


def youtube_get(p, qs):
    c = config.ler_config()
    if not youtube_ligado(c):
        raise ValueError("O YouTube da Tela cheia está desligado.")
    if p == "/api/youtube":  # os Recentes, se há a chave da busca e o Chrome virtual (dentro do CorrerIA)
        return {"recentes": context.YT.recentes(), "chave": bool(c["youtube_chave"]), "chrome": context.CHROME.estado()}
    if p == "/api/youtube/buscar":
        return {"resultados": context.YT.search(c["youtube_chave"], (qs.get("q") or [""])[0], settings.agora_iso()[:10])}
    if p == "/api/youtube/titulo":  # o vídeo da vez, na fila ou na lista: o script do YouTube só diz o id
        video = youtube.ler_link((qs.get("id") or [""])[0])
        return {"titulo": youtube.titulo(video)["titulo"] if video and video["id"] else ""}
    if p == "/api/youtube/pedido":  # o que a IA pôs para tocar (o youtube_tocar); a Tela cheia pergunta a cada 3 segundos
        return context.YT.pedido_de()
    raise LookupError("Não achei.")


def youtube_post(p, c):
    if p == "/api/youtube/chave":  # Configurações › Integrações › YouTube: confere e guarda (vazio apaga)
        v = str(c.get("chave") or "").strip()
        config.salvar_config({"youtube_chave": youtube.testar_chave(v) if v else ""})
        return state.estado()
    if not youtube_ligado():
        raise ValueError("O YouTube da Tela cheia está desligado.")
    if p == "/api/youtube/abrir":  # o link colado, um da busca ou dos Recentes: entra nos Recentes, com o título
        return {"video": context.YT.abrir(c, settings.agora_iso()), "recentes": context.YT.recentes()}
    if p == "/api/youtube/esquecer":  # tira dos Recentes
        return {"recentes": context.YT.esquecer(c.get("id"), c.get("lista"))}
    raise LookupError("Não achei.")
