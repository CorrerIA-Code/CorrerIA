"""O Crawl4AI (https://github.com/unclecode/crawl4ai, Apache-2.0): o outro leitor de página, para quem não tem o Chrome na imagem. Dois jeitos:

- em casa, num computador da pessoa: o endereço e a senha do programa (o CRAWL4AI_API_TOKEN dele). Pede uns 4 GB de memória;
- na nuvem deles: uma chave grátis, com créditos todo mês e sem cartão. Quantos restam, a resposta diz.

Na nuvem, um site que barra programas faz o serviço insistir com outro navegador. Aqui isso não vale: a página que só veio desse jeito é jogada fora.
https://docs.crawl4ai.com/core/self-hosting/ e https://crawl4ai.com/llms-full.txt"""
import http.client
import json
import os
import re
import urllib.error
import urllib.request

from helpers import key_shape
from integrations.page_reader import NOT_OPEN, SLOW, Refused, patience
from shared import internet, key_domains

CLOUD = os.environ.get("CORRERIA_CRAWL4AI", "https://api.crawl4ai.com")
PLACES = ("home", "cloud")
KEY_RE = re.compile(r"^sk_live_[A-Za-z0-9_-]{8,200}$")
TOKEN_RE = re.compile(r"^[!-~]{8,200}$")
EXAMPLE = "https://example.com/"  # a página do teste, feita para isso (a IANA cuida dela)
MAX_BYTES = 12 * 1024 * 1024
SPARE = 5  # segundos a mais que a espera da página, para a resposta chegar
BAD_KEY = "O Crawl4AI não aceitou a chave. Copie de novo do painel deles."
BAD_TOKEN = "O Crawl4AI não aceitou a senha. É a que está no CRAWL4AI_API_TOKEN dele."
SILENT = "O Crawl4AI não respondeu. Tente de novo."
SILENT_HOME = "O Crawl4AI não respondeu nesse endereço. Veja se ele está ligado."
SPENT = "Os créditos do Crawl4AI acabaram por este mês."
WALL = "Esse site pede verificação de robô, e o CorrerIA não passa por ela."
ROBOTS = "O site não deixa programas lerem essa página."
LOGIN = "Essa página pede login, e o leitor não entra em conta nenhuma."
REASONS = {"target_blocked": (WALL, "verificacao"), "target_captcha": (WALL, "verificacao"), "blocked": (WALL, "verificacao"), "target_login_required": (LOGIN, "recusou"),
           "target_opted_out": (ROBOTS, "robots"), "target_timeout": (SLOW, "nao_abriu"), "timeout": (SLOW, "nao_abriu")}


_opener = urllib.request.build_opener(internet.NoRedirect(), urllib.request.ProxyHandler({}))


def _ask(address, key, body, timeout, cloud=False):
    """(o status, a resposta, os cabeçalhos). OSError sem resposta. O de casa é o endereço que a pessoa escreveu; a chave da nuvem só vai à nuvem."""
    if cloud:
        key_domains.to("crawl4ai", address)
    req = urllib.request.Request(address, data=json.dumps(body).encode(), headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "CorrerIA"})
    try:
        with _opener.open(req, timeout=timeout) as r:
            status, raw, headers = r.status, r.read(MAX_BYTES + 1), r.headers
    except urllib.error.HTTPError as e:
        with e:
            status, raw, headers = e.code, e.read(MAX_BYTES + 1), e.headers
    except http.client.HTTPException as e:
        raise OSError("resposta cortada") from e
    if len(raw) > MAX_BYTES:
        raise OSError("resposta grande demais")
    try:
        answer = json.loads(raw)
    except ValueError:
        answer = None
    return status, answer if isinstance(answer, dict) else {}, headers


def _text(value):
    return value if isinstance(value, str) else ""


def _dict(value):
    return value if isinstance(value, dict) else {}


def _read_home(address, token, url):
    params = {"check_robots_txt": True, "cache_mode": "bypass", "wait_until": "load", "delay_before_return_html": 2, "page_timeout": max(10, patience() - 10) * 1000}
    status, answer, _ = _ask(address + "/crawl", token, {"urls": [url], "crawler_config": {"type": "CrawlerRunConfig", "params": params}}, patience() + SPARE)
    if status in (401, 403):
        raise Refused(BAD_TOKEN, "sem_leitor")
    if status in (429, 503):
        raise Refused("O Crawl4AI está ocupado. Tente de novo.", "ocupado")
    results = answer.get("results")
    page = _dict(results[0]) if isinstance(results, list) and results else {}
    said = _text(page.get("error_message")).lower()
    if "robots.txt" in said:
        raise Refused(ROBOTS, "robots")
    if "anti-bot" in said or "captcha" in said:
        raise Refused(WALL, "verificacao")
    if status != 200 or page.get("success") is not True:
        raise Refused(NOT_OPEN)
    code = page.get("status_code")
    return {"url": _text(page.get("redirected_url")) or _text(page.get("url")) or url, "title": _text(_dict(page.get("metadata")).get("title")),
            "text": "", "html": _text(page.get("html")), "status": code if isinstance(code, int) else 0}


def _read_cloud(key, url, engine="browser"):
    status, answer, headers = _ask(CLOUD + "/tools/scrape", key, {"url": url, "format": "html", "engine": engine, "proxy": "standard", "timeout": patience()}, patience() + SPARE, cloud=True)
    reason, page = _dict(answer.get("failure")).get("reason") or answer.get("error"), _dict(answer.get("data"))
    if status == 401:
        raise Refused(BAD_KEY, "sem_leitor")
    if status == 402:
        raise Refused(SPENT, "sem_leitor")
    if status == 429:
        raise Refused("O Crawl4AI aceita 10 páginas por minuto. Espere um pouco.", "ocupado")
    if status != 200 or page.get("ok") is not True:
        raise Refused(*(REASONS.get(reason) if isinstance(reason, str) else None) or (NOT_OPEN, "nao_abriu"))
    # O site barrou, e o serviço deu a volta: por outro navegador, por um endereço de casa alugado ou de outro país
    if page.get("engine") == "browser-heavy" or _text(page.get("exit")).startswith("residential") or page.get("seen_from_after_block"):
        raise Refused(WALL, "verificacao")
    left = _text(headers.get("x-c4-allowance-left"))
    return {"url": _text(page.get("final_url")) or url, "title": "", "text": "", "html": _text(page.get("html")), "status": 200,
            "credits_left": float(left) if re.fullmatch(r"\d{1,9}(\.\d+)?", left) else None}


def read(config, url, engine="browser"):
    """{url, title, text, html, status, credits_left?} pelo Crawl4AI que a pessoa ligou."""
    home = config["crawl4ai_place"] == "home"
    try:
        return _read_home(config["crawl4ai_url"], config["crawl4ai_token"], url) if home else _read_cloud(config["crawl4ai_key"], url, engine)
    except OSError as e:
        raise Refused(SILENT_HOME if home else SILENT, "sem_leitor") from e


def is_ready(config):
    return bool(config["crawl4ai_url"] and config["crawl4ai_token"]) if config["crawl4ai_place"] == "home" else bool(config["crawl4ai_key"])


def test_key(key):
    """O Salvar e testar da nuvem: lê a página de exemplo (até 0,1 crédito). ValueError com o que fazer."""
    with key_shape.tested(key, "Crawl4AI", KEY_RE, "sk_live_"):
        read({"crawl4ai_place": "cloud", "crawl4ai_key": key}, EXAMPLE, engine="auto")
    return key


def test_home(address, token):
    """O Salvar e testar do que está em casa: lê a página de exemplo por ele."""
    if not TOKEN_RE.match(token):
        raise ValueError("Essa senha parece incompleta. É a que está no CRAWL4AI_API_TOKEN dele.")
    read({"crawl4ai_place": "home", "crawl4ai_url": address, "crawl4ai_token": token}, EXAMPLE)
