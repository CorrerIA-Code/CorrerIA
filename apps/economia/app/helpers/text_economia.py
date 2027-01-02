"""Textos: sem acento, o endereço e o apelido."""
import html as html_mod
import re
import unicodedata
import urllib.request

# ---------- utilidades de limpeza ----------
def slug(clipped_text, limit=40):
    t = unicodedata.normalize("NFD", str(clipped_text)).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:limit] or "item"


def url_ok(u):
    return isinstance(u, str) and u.startswith(("https://", "http://")) and len(u) < 600


def source_ok(u):
    """Link da fonte; aceita "loja.com.br/x" sem https. Sem link válido, None."""
    if url_ok(u):
        return u
    u = str(u or "").strip()
    if u and " " not in u and re.match(r"^[\w-]+(\.[\w-]+)+(/.*)?$", u) and len(u) < 600:
        return "https://" + u
    return None


def clipped_text(v, limit=120):
    return str(v).strip()[:limit] if v not in (None, "") else None


def join_and(names):
    """«Kimbino, Shopee e Amazon»."""
    names = list(names)
    return ", ".join(names[:-1]) + " e " + names[-1] if len(names) > 1 else "".join(names)


# uma letra ou um desenho de fora do nosso alfabeto (os sinais de pontuação não contam); a mesma conta da página (OUT_AZ)
_OUT_AZ = re.compile("[^\x00-\xbf\u2000-\u206f\u3000-\u303f\ufe00-\ufe0f]")


def norm(s):
    """O nome para comparar: sem acento, sem maiúsculas e só com letras e números. O que é só emoji ou noutro alfabeto (japonês, russo) é
    ele mesmo, em minúsculas: vazio, seria igual a qualquer outro assim."""
    # o sinal que não é ASCII separa como os outros: o apóstrofo do iPhone («Caixa d’água») sumia, e a mesma compra tinha um nome na tela e outro aqui
    t = re.sub("[\u0300-\u036f]", "", unicodedata.normalize("NFD", str(s).lower()))
    t = re.sub(r"[^a-z0-9]+", " ", t).strip()
    return t or (" ".join(str(s).lower().split()) if _OUT_AZ.search(str(s)) else "")


def strip_tags(t):
    return " ".join(html_mod.unescape(re.sub(r"(?s)<[^>]+>", " ", t)).split())


def url_text(u):
    full_path = urllib.parse.unquote(urllib.parse.urlsplit(u).path).rstrip("/")
    if full_path.endswith("/p"):
        full_path = full_path[:-2]
    return re.sub(r"[-_]+", " ", full_path.rsplit("/", 1)[-1])
