"""Os extras: um programa à parte (a pasta extras/ do repositório) que traz um MCP pronto. Ligado, ele grava share/<app>/integracao.json {app, nome,
assunto, resumo, url, ip_url}, sem segredo, e a tela oferece o Ligar em Outros MCPs. O endereço sai daqui, nunca da tela, e só vale o da rede de casa."""
import http.client
import json
import os
import urllib.parse
import urllib.request

from integrations import mcp_client

EXTRAS = ("mcp_brasil",)
MAX_CARD = 64 * 1024
WAIT = 2  # segundos: ele está na mesma máquina, e a tela espera por isto
OFF = "Esse extra não está respondendo. Confira se ele está ligado e tente de novo."


def _inside(url):
    """O endereço, quando é só máquina e porta da rede de casa; senão, vazio."""
    try:
        p = urllib.parse.urlsplit(str(url or ""))
        fine = p.scheme == "http" and p.hostname and p.port and p.path in ("", "/") and not (p.query or p.fragment or p.username or p.password)
    except ValueError:
        return ""
    return f"http://{p.netloc}" if fine and mcp_client.na_rede_de_casa(p.hostname) else ""


def read_card(share, app):
    """O que o extra deixou na pasta share, já conferido; None sem o arquivo ou com um que não vale."""
    try:
        with open(os.path.join(share, app, "integracao.json"), encoding="utf-8") as f:
            card = json.loads(f.read(MAX_CARD))
    except (OSError, ValueError):
        return None
    urls = [u for u in (_inside(card.get("url")), _inside(card.get("ip_url"))) if u] if isinstance(card, dict) and card.get("app") == app else []
    text = lambda key, most: " ".join(str(card.get(key) or "").split())[:most]
    return {"app": app, "nome": text("nome", 40) or app, "assunto": text("assunto", 200), "resumo": text("resumo", 120), "urls": urls} if urls else None


def answers(url, app):
    """É mesmo o extra que atende ali?"""
    try:
        with mcp_client._abrir(urllib.request.Request(url + "/health", headers={"User-Agent": "CorrerIA"}), timeout=WAIT) as r:
            reply = json.loads(r.read(1000))
    except (OSError, ValueError, http.client.HTTPException):
        return False
    return isinstance(reply, dict) and reply.get("app") == app


def available(share, registered):
    """Os extras ligados na casa que ainda não estão entre os MCPs (registered: os cadastrados), com o endereço que respondeu."""
    known, found = {mcp_client.origem(x["url"]) for x in registered}, []
    for card in filter(None, (read_card(share, app) for app in EXTRAS)):
        if not known & {mcp_client.origem(u) for u in card["urls"]}:
            url = next((u for u in card["urls"] if answers(u, card["app"])), None)
            if url:
                found.append({**card, "url": url + "/mcp"})
    return found


def for_screen(share, registered):
    return [{k: x[k] for k in ("app", "nome", "resumo")} for x in available(share, registered)]


def registration(share, registered, app):
    """O cadastro pronto deste extra, como se a pessoa o tivesse escrito; ValueError quando ele não está ligado."""
    x = next((x for x in available(share, registered) if x["app"] == app), None)
    if not x:
        raise ValueError(OFF)
    return {"nome": x["nome"], "url": x["url"], "assunto": x["assunto"]}
