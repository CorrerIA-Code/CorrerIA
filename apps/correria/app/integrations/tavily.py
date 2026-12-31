"""A pesquisa na internet da Conversa pelo Tavily (créditos grátis todo mês, sem cartão), no lugar da busca da IA paga. Quantos créditos o plano dá e
quantos já foram, é ele que diz (o /usage); até a primeira resposta, ninguém mostra um número. Sem crédito, desligado ou sem resposta, devolve None, e a IA de sempre pesquisa. https://docs.tavily.com/documentation/api-reference/endpoint/search"""
import http.client
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

from data import tables
from helpers import key_shape
from shared import home_country, key_domains

API = os.environ.get("CORRERIA_TAVILY", "")  # só para testes, no lugar do da tabela
KEY_RE = re.compile(r"^tvly-[A-Za-z0-9_-]{16,80}$")
MAX_BYTES = 2 * 1024 * 1024
MAX_RESULTS = 6
SYNC = 6 * 3600  # de quanto em quanto pergunta a conta do mês (o /usage aceita 10 pedidos a cada 10 minutos)
PAUSE = 300
BAD_KEY = "O Tavily não aceitou a chave. Copie de novo do painel deles."
SPENT = "Os créditos do mês acabaram. A IA de sempre pesquisa até eles voltarem."
SILENT = "O Tavily não respondeu. A IA de sempre pesquisa no lugar."


def most_pages():
    """Quantas páginas cabem numa busca deles (tabela service-limits)."""
    return tables.service_limit("tavily", "paginas")


class TavilyError(Exception):
    """Uma frase para a tela. spent: acabaram os créditos; wait: por quantos segundos não perguntar."""

    def __init__(self, text, spent=False, wait=PAUSE):
        super().__init__(text)
        self.spent, self.wait = spent, wait


def _ask(key, path, body=None, timeout=25):
    headers = {"Authorization": f"Bearer {key}", "Accept": "application/json", "User-Agent": "CorrerIA", **({"Content-Type": "application/json"} if body else {})}
    req = urllib.request.Request((API or tables.address("tavily")) + path, data=json.dumps(body).encode() if body else None, headers=headers, method="POST" if body else "GET")
    try:
        with key_domains.open_with_key("tavily", req, timeout=timeout) as r:
            answer = json.loads(r.read(MAX_BYTES))
    except urllib.error.HTTPError as e:
        e.close()
        if e.code in (432, 433):  # o limite do plano e o do pago por uso
            raise TavilyError(SPENT, spent=True, wait=SYNC) from None
        after = str(e.headers.get("Retry-After") or "")
        raise TavilyError(BAD_KEY if e.code == 401 else SILENT, wait=min(int(after), 3600) if after.isdigit() else PAUSE) from None
    except (OSError, ValueError, http.client.HTTPException):
        raise TavilyError(SILENT) from None
    if not isinstance(answer, dict):
        raise TavilyError(SILENT)
    return answer


def _count(value):
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def read_usage(answer):
    """(os créditos usados, o limite) da conta: o da chave, se ela tem um, ou o do plano. O limite que o Tavily não disse é None."""
    account, own = answer.get("account") or {}, answer.get("key") or {}
    pairs = [(_count(own.get("usage")), _count(own.get("limit"))), (_count(account.get("plan_usage")), _count(account.get("plan_limit")))]
    full = [(used, limit) for used, limit in pairs if used is not None and limit]
    return min(full, key=lambda p: p[1] - p[0]) if full else (next((used for used, _ in pairs if used is not None), 0), None)


def test_key(key):
    """O Salvar e testar: pergunta a conta do mês, que não gasta crédito. ValueError com o que fazer."""
    with key_shape.tested(key, "Tavily", KEY_RE, "tvly-"):
        try:
            _ask(key, "/usage")
        except TavilyError as e:
            raise ValueError("O Tavily não respondeu. Tente de novo." if str(e) == SILENT else str(e)) from None
    return key


def as_text(answer):
    """Os resultados para a IA, com o site de cada um; "" sem nenhum."""
    lines = []
    for x in (answer.get("results") or [])[:MAX_RESULTS]:
        if isinstance(x, dict) and str(x.get("url") or "").startswith(("https://", "http://")):
            lines.append((" ".join(str(x.get("title") or "").split())[:160], str(x["url"])[:400], " ".join(str(x.get("content") or "").split())))
    if not lines:
        return ""
    found, sources = "\n\n".join(f"{title}: {content}" for title, _, content in lines), "\n".join(f"- {title}: {url}" for title, url, _ in lines)
    return f"{found}\n\nFontes:\n{sources}"


class Tavily:
    """A chave e a escolha ficam no config.json; a conta do mês, no arquivo daqui ({used, limit, synced, wait_until, error, spent})."""

    def __init__(self, path, read, write, config, log):
        self.path, self.read, self.write, self.config, self.log = path, read, write, config, log
        self.lock = threading.Lock()

    def _state(self):
        d = self.read(self.path)
        return d if isinstance(d, dict) else {}

    def _save(self, **changes):
        with self.lock:
            self.write(self.path, json.dumps(dict(self._state(), **changes)))

    def reset(self):
        """Outra chave: a conta recomeça."""
        with self.lock:
            self.write(self.path, "{}")

    def sync(self, now=None):
        """Lê a conta do mês no Tavily, no máximo de 6 em 6 horas. É ela que diz quando os créditos voltaram."""
        now, state = now or time.time(), self._state()
        if now - (state.get("synced") or 0) < SYNC:
            return
        self._save(synced=now)
        try:
            used, limit = read_usage(_ask(self.config()["tavily_key"], "/usage", timeout=8))
            spent = limit is not None and used >= limit
            back = not spent and state.get("spent")
            self._save(used=used, limit=limit, spent=spent, **({"wait_until": 0, "error": ""} if back else {}))
        except TavilyError as e:
            self.log("Tavily: a conta do mês não veio:", e)

    def ready(self, now=None):
        """A Conversa pode pesquisar por aqui agora."""
        c = self.config()
        if not (c["tavily_key"] and c["tavily_on"]):
            return False
        state = self._state()
        if state.get("spent"):
            self.sync(now)
            state = self._state()
        return not state.get("spent") and (now or time.time()) >= (state.get("wait_until") or 0)

    def search(self, question):
        """O texto com o que achou e as fontes; None: quem pesquisa é a IA de sempre."""
        answer = self._find({"query": question[:tables.service_limit("tavily", "letras")], "search_depth": "basic", "max_results": MAX_RESULTS, **({"country": "brazil"} if home_country.told() == "BR" else {}), "include_usage": True})
        return answer and as_text(answer) or None

    def pages(self, question, since, sites=()):
        """As páginas de `since` para cá, só destes sites quando há: [{title, url, content, published_date}]; None: quem pesquisa é a IA de sempre."""
        answer = self._find({"query": question[:tables.service_limit("tavily", "letras")], "search_depth": "basic", "max_results": most_pages(), "start_date": since.isoformat(), "include_published_date": True, "include_usage": True,
                             **({"include_domains": list(sites)} if sites else {})})
        return None if answer is None else [x for x in answer.get("results") or [] if isinstance(x, dict) and str(x.get("url") or "").startswith(("https://", "http://"))]

    def _find(self, body):
        if not self.ready():
            return None
        try:
            answer = _ask(self.config()["tavily_key"], "/search", body)
        except TavilyError as e:
            self.log("Tavily:", e)
            self._save(error=str(e), wait_until=time.time() + e.wait, **({"spent": True} if e.spent else {}))
            return None
        state, spent = self._state(), _count((answer.get("usage") or {}).get("credits"))
        self._save(used=(state.get("used") or 0) + (1 if spent is None else spent), error="", wait_until=0)
        return answer

    def quota(self):
        """{usadas, limite, restam}, ou None enquanto o Tavily não disse o limite."""
        state = self._state()
        used, limit = _count(state.get("used")) or 0, _count(state.get("limit"))
        return None if not limit else {"usadas": used, "limite": limit, "restam": 0 if state.get("spent") else max(0, limit - used)}

    def card(self):
        """Para o cartão das Integrações; None sem a chave."""
        c = self.config()
        if not c["tavily_key"]:
            return None
        state = self._state()
        if time.time() - (state.get("synced") or 0) >= SYNC:
            threading.Thread(target=self.sync, daemon=True).start()
        return {"on": c["tavily_on"], "cota": self.quota(), "acabou": state.get("spent") is True, "erro": "" if state.get("spent") else str(state.get("error") or "")}
