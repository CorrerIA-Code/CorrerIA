"""O texto da casa em HTML, para virar um documento do Google (google_sheets.py): o Resumo do mês e um bloco do MemorIA.

Todo o texto passa pelo escape: um nome com < ou & aparece como foi escrito, nunca vira uma marca. As marcas das folhas do MemorIA
(**negrito**, ++maior++, {cor:texto}, as caixas e os links [Nome](https://…)) saem como negrito, letra maior, cor, caixa e link."""
import re
from html import escape

from integrations.sheet_rows import SPLIT, ListError, object_, strip_numbers

MAX_LETTERS = 1_000_000  # um documento do Google vai até 1,02 milhão
TRUNCATED = "(continua: leia com memoria_ler_folha)"  # o fim de uma folha que não coube na leitura do bloco
# as cores das folhas do MemorIA no papel claro (o FORMAT_INK do format.js dele)
COLORS = {"vermelho": "#c42a1f", "laranja": "#b45309", "verde": "#3f7a17", "azul": "#0b67a8", "lilas": "#6d3fd6"}
_FORMAT = re.compile(r"\*\*(?=\S)([^\n]*?\S)\*\*|\+\+(?=\S)([^\n]*?\S)\+\+|\{(" + "|".join(COLORS) + r"):([^{}\n]+)\}")
_LINK = re.compile(r"\[([^\[\]\n]{1,200})\]\((https?://[^\s()<>]+(?:\([^\s()<>]*\)[^\s()<>]*)*)\)|(https?://[^\s<>\"]+)", re.I)
_CASH = re.compile(r"^([ \t]*)(☐|☑|\[ \]|\[[xX]\])[ \t]?")


def page(title, body):
    return f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{escape(title)}</title></head><body>{body}</body></html>'


def _formatted(t):
    """O texto com o negrito, o maior e as cores, um dentro do outro; o resto escapado."""
    out, src = "", 0
    for m in _FORMAT.finditer(t):
        out += escape(t[src:m.start()])
        if m.group(1) is not None:
            out += f"<b>{_formatted(m.group(1))}</b>"
        elif m.group(2) is not None:
            out += f'<span style="font-size:15pt">{_formatted(m.group(2))}</span>'
        else:
            out += f'<span style="color:{COLORS[m.group(3)]}">{_formatted(m.group(4))}</span>'
        src = m.end()
    return out + escape(t[src:])


def row_html(t):
    """Uma linha de uma folha: os links (só http e https) e as marcas."""
    out, src = "", 0
    for m in _LINK.finditer(t):
        name, url = m.group(1), m.group(2) or m.group(3)
        rest = ""
        if not name:  # um endereço solto: a pontuação do fim é da frase, menos o parêntese que ele mesmo abriu
            url, rest = re.fullmatch(r"(.*?)([.,;:!?)\]]*)", url).groups()
            while rest.startswith(")") and url.count("(") > url.count(")"):
                url, rest = url + ")", rest[1:]
        out += _formatted(t[src:m.start()]) + f'<a href="{escape(url)}">{_formatted(name) if name else escape(url)}</a>' + escape(rest)
        src = m.end()
    return out + _formatted(t[src:])


def without_brands(t):
    """O texto de um título, sem as marcas nem a metade de um emoji, que o corte do MemorIA deixa no fim de um nome comprido."""
    before, t = None, t.encode("utf-8", "ignore").decode("utf-8")
    while before != t:
        before, t = t, _FORMAT.sub(lambda m: next(x for x in (m.group(1), m.group(2), m.group(4)) if x is not None), t)
    return _LINK.sub(lambda m: m.group(1) or m.group(3), t)


def sheet_html(n, text):
    """Uma folha: a primeira linha é o título (uma folha que começa com uma caixa chama Folha N) e cada linha, um parágrafo."""
    rows = strip_numbers(text).replace("\r", "").split("\n")
    i = next((k for k, l in enumerate(rows) if l.strip()), None)
    if i is None:
        return ""
    with_box = bool(_CASH.match(rows[i]))
    body = rows[i if with_box else i + 1:]
    while body and not body[0].strip():
        body.pop(0)
    while body and not body[-1].strip():
        body.pop()
    out = f"<h2>{escape(f'Folha {n}' if with_box else without_brands(rows[i].strip()))}</h2>"
    for l in body:
        c = _CASH.match(l)
        out += f"<p>{('☐ ' if c.group(2) in ('☐', '[ ]') else '☑ ') if c else ''}{row_html(l[c.end():] if c else l)}</p>"
    return out


def html_block(name, sheets):
    """Um bloco inteiro: o nome e cada folha, na ordem. folhas: [(o número, o texto)]."""
    return page(name, f"<h1>{escape(without_brands(name))}</h1>" + ("".join(sheet_html(n, t) for n, t in sheets) or "<p>O bloco está vazio.</p>"))


def md_html(title, md):
    """O Markdown do Resumo do mês (#, ##, - com recuo, **negrito** e parágrafos)."""
    out, level = "", 0

    def until(n):
        nonlocal out, level
        while level > n:
            out, level = out + "</li></ul>", level - 1

    for l in strip_numbers(md).split("\n"):
        t = re.match(r"(#{1,3}) +(.+)", l)
        item = re.match(r"( *)- (.*)", l)
        if item:
            n = min(len(item.group(1)) // 2 + 1, level + 1)
            if n > level:
                out, level = out + "<ul>", n
            else:
                until(n)
                out += "</li>"
            out += "<li>" + _formatted(item.group(2))
            continue
        until(0)
        if t:
            out += f"<h{len(t.group(1))}>{_formatted(t.group(2))}</h{len(t.group(1))}>"
        elif l.strip():
            out += f"<p>{_formatted(l.strip())}</p>"
    until(0)
    return page(title, out)


def read_blocks(use, block):
    """(o nome, as folhas) de um bloco do MemorIA, inteiro: a leitura do bloco traz as últimas folhas até um tanto de texto, e as que
    faltam são lidas uma a uma. Se o bloco mudou no meio, ListError de agora."""
    v = object_(use, "ler_bloco", {"bloco": block})
    came_list = {int(x.get("n") or 0): x for x in v.get("folhas") or [] if isinstance(x, dict)}
    sheets, letters = [], 0
    for n in range(1, int(v.get("folhas_no_bloco") or 0) + 1):
        x = came_list.get(n)
        text = x.get("texto") if x else None
        if not isinstance(text, str) or text.endswith(TRUNCATED):
            f = object_(use, "ler_folha", {"folha": x["id"]} if x and x.get("id") else {"bloco": block, "numero": n})
            text = f.get("texto")
            if not isinstance(text, str) or f.get("bloco_id") != v.get("id"):
                raise ListError("O bloco mudou no meio da leitura.", after=True)
        letters += len(text)
        if letters > MAX_LETTERS:
            raise ListError("O bloco é grande demais para um documento do Google. O documento fica como estava.", step=SPLIT)
        sheets.append((n, text))
    return str(v.get("nome") or "Bloco"), sheets
