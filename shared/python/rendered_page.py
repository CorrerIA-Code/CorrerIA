"""A página que só se monta num navegador, lida pelo Leitor de página do CorrerIA (POST /api/central/pagina; o contrato está no contract-central.md, na skill
ai-standards). O módulo só pede depois que a leitura simples dele abriu a página e não achou o que procurava. O que volta é material de fora, como a página.

read(arq, chave, app, url): {url, title, text, html} ou Unread, com a frase para a pessoa. arq: o central.json (central_ai.arquivo), ou None com a opção
CorrerIA desligada no módulo.
needs_browser(html): a página veio vazia, só com os scripts?"""
import re
import threading
import time

from shared import central_ai

TIMEOUT = 100  # segundos: a vez de quem está na frente, a página e a volta
WHERE = "Mais › Configurações › Integrações › Leitor de página"
OFF = f"Essa página só aparece num navegador. No CorrerIA, ligue {WHERE}."
NOT_LINKED = "Essa página só aparece num navegador. Ligue Usar com o CorrerIA em Mais › Configurações › Integrações › CorrerIA e, no CorrerIA, o Leitor de página."
SCRIPT = re.compile(r"<script\b", re.I)
HIDDEN = re.compile(r"(?is)<(script|style|noscript|template|svg|head)\b[^>]*>.*?</\1\s*>|<[^>]*>")
EMPTY_ROOT = re.compile(r"""<(?:div|main|app-root)\b[^>]*\bid=["']?(?:root|app|__next|__nuxt|___gatsby|q-app|main)["']?[^>]*>\s*</""", re.I)
LITTLE = 400  # letras à vista: menos que isso, com scripts, a página ainda não se montou


class Unread(Exception):
    """A página não veio. reason: "off" (o leitor está desligado, ou o CorrerIA não está ligado aqui), "limit" ou o motivo que o CorrerIA disse
    (robots, verificacao, recusou, arquivo, nao_abriu, ocupado, sem_leitor)."""

    def __init__(self, text, reason):
        super().__init__(text)
        self.reason = reason


class Pace:
    """Quantas páginas por hora um módulo pede sozinho: cada uma leva alguns segundos, e o limite do dia é um só para tudo dele."""

    def __init__(self, per_hour):
        self.per_hour, self.lock, self.recent = per_hour, threading.Lock(), []

    def take(self):
        """Pode pedir mais uma agora? (e conta)"""
        with self.lock:
            now = time.time()
            self.recent = [t for t in self.recent if now - t < 3600]
            if len(self.recent) >= self.per_hour:
                return False
            self.recent.append(now)
            return True


def needs_browser(html):
    html = str(html or "")
    return bool(SCRIPT.search(html)) and (bool(EMPTY_ROOT.search(html)) or len(" ".join(HIDDEN.sub(" ", html).split())) < LITTLE)


def _route(arq):
    central = central_ai.ler(arq) if arq else None
    return central, (central or {}).get("page") or ""


def is_on(arq):
    """O CorrerIA lê páginas para os módulos agora?"""
    return bool(_route(arq)[1])


def read(arq, chave, app, url, timeout=TIMEOUT, log=None):
    central, route = _route(arq)
    if not route:
        raise Unread(OFF if arq else NOT_LINKED, "off")
    try:
        out = central_ai._pedir(central, route, {"url": url}, chave, app, timeout, log, "O Leitor de página")
    except central_ai.Erro as e:
        said = e.said if e.said.endswith((".", "!")) or not e.said else e.said + "."
        raise Unread(said if e.reason else str(e), e.reason or ("limit" if e.codigo == "cota" else "nao_abriu")) from None
    if not isinstance(out.get("html"), str) or not out["html"]:
        raise Unread("O Leitor de página não respondeu no formato esperado. Tente de novo.", "nao_abriu")
    return {key: out[field] if isinstance(out.get(field), str) else "" for key, field in (("url", "url"), ("title", "titulo"), ("text", "texto"), ("html", "html"))}
