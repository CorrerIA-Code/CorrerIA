"""Textos: sem acento, o endereço e o apelido."""
import html as html_mod
import re
import unicodedata
import urllib.request

# ---------- utilidades de limpeza ----------
def slug(texto, limite=40):
    t = unicodedata.normalize("NFD", str(texto)).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:limite] or "item"


def url_ok(u):
    return isinstance(u, str) and u.startswith(("https://", "http://")) and len(u) < 600


def fonte_ok(u):
    """Link da fonte; aceita "loja.com.br/x" sem https. Sem link válido, None."""
    if url_ok(u):
        return u
    u = str(u or "").strip()
    if u and " " not in u and re.match(r"^[\w-]+(\.[\w-]+)+(/.*)?$", u) and len(u) < 600:
        return "https://" + u
    return None


def texto(v, limite=120):
    return str(v).strip()[:limite] if v not in (None, "") else None


# uma letra ou um desenho de fora do nosso alfabeto (os sinais de pontuação não contam); a mesma conta da página (FORA_AZ)
_FORA_AZ = re.compile("[^\x00-\xbf\u2000-\u206f\u3000-\u303f\ufe00-\ufe0f]")


def norm(s):
    """O nome para comparar: sem acento, sem maiúsculas e só com letras e números. O que é só emoji ou noutro alfabeto (japonês, russo) ficava vazio,
    igual a qualquer outro assim: é ele mesmo, em minúsculas."""
    t = unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode("ascii").lower()
    t = re.sub(r"[^a-z0-9]+", " ", t).strip()
    return t or (" ".join(str(s).lower().split()) if _FORA_AZ.search(str(s)) else "")


def sem_tags(t):
    return " ".join(html_mod.unescape(re.sub(r"(?s)<[^>]+>", " ", t)).split())


def texto_url(u):
    caminho = urllib.parse.unquote(urllib.parse.urlsplit(u).path).rstrip("/")
    if caminho.endswith("/p"):
        caminho = caminho[:-2]
    return re.sub(r"[-_]+", " ", caminho.rsplit("/", 1)[-1])
