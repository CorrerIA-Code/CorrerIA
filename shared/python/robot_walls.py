"""A página que é uma verificação de robô, e não o conteúdo do site: os sinais vêm da tabela robot-walls, só palavras simples. Reconhecer serve para dizer que o site barrou;
nenhum módulo tenta passar por ela."""
import html as html_mod
import re
import unicodedata

TABLE = "robot-walls"
START, SHORT_PAGE = 60_000, 20_000  # letras: onde os sinais aparecem, e até onde a página é curta
NOTHING_ELSE = 400  # letras à vista: numa página de verdade, as palavras de pouco_texto são só um pedaço
LISTS = ("titulos", "certeza", "pouco_texto", "pagina_curta")
HEADER = re.compile(r"[a-z0-9-]{4,60}")
ORDINARY = ('<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Loja de exemplo</title><link rel="stylesheet" href="/style.css">'
            '<script src="/app.js"></script></head><body><div id="root"><h1>Ofertas</h1><p>Arroz, feijão e café com o preço de hoje.</p><img src="/a.png" alt=""><a href="/loja">Ver</a></div></body></html>')


def fold(text):
    """Sem maiúsculas nem acentos."""
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).lower()


def visible_text(html):
    """O texto que a página mostra, sem as marcas."""
    plain = re.sub(r"(?is)<(script|style|noscript|template|svg|head)\b[^>]*>.*?</\1\s*>", " ", html)
    plain = re.sub(r"(?i)<(?:br|/p|/div|/li|/tr|/h[1-6])\b[^>]*>", "\n", plain)
    lines = (" ".join(line.split()) for line in html_mod.unescape(re.sub(r"<[^>]*>", " ", plain)).splitlines())
    return "\n".join(line for line in lines if line)


def check_table(data):
    """Confere a tabela; levanta ValueError. A que chamaria de verificação uma página comum não entra."""
    if not isinstance(data, dict) or not isinstance(data.get("cabecalhos"), dict) or len(data["cabecalhos"]) > 20:
        raise ValueError("os cabeçalhos")
    if not all(HEADER.fullmatch(name) and isinstance(value, str) and len(value) <= 60 for name, value in data["cabecalhos"].items()):
        raise ValueError("um cabeçalho")
    for key in LISTS:
        words = data.get(key)
        if not isinstance(words, list) or not 1 <= len(words) <= 60 or not all(isinstance(w, str) and 6 <= len(w) <= 80 and w.isprintable() and w == fold(w).strip() for w in words):
            raise ValueError(f"a lista {key}")
    if is_wall(data, ORDINARY, {"content-type": "text/html", "server": "nginx"}, short=True):
        raise ValueError("uma página comum passaria por verificação")


def is_wall_title(data, title):
    """O título é o de uma página de verificação?"""
    return fold(html_mod.unescape(title)).strip().startswith(tuple(data["titulos"]))


def is_wall(data, html, headers=None, short=False):
    """A página é uma verificação de robô? short: a página curta também conta pelas palavras de pagina_curta."""
    sent = {str(k).lower(): str(v).lower() for k, v in (headers.items() if headers else [])}
    if any(sent.get(name) and value in ("", sent[name]) for name, value in data["cabecalhos"].items()):
        return True
    start = fold(html[:START])
    title = start.partition("<title>")[2][:200]
    if (title and is_wall_title(data, title)) or any(word in start for word in data["certeza"]):
        return True
    if short and len(html) < SHORT_PAGE and any(word in start for word in data["pagina_curta"]):
        return True
    return any(word in start for word in data["pouco_texto"]) and len(visible_text(html)) < NOTHING_ELSE
