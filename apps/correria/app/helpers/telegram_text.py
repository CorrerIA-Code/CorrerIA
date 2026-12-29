"""O texto das respostas no Telegram: o *negrito*, o _itálico_ e as listas viram trechos marcados (as entities da API), e o texto longo vai em partes.

O texto vai limpo, com os trechos à parte: o que a IA escreve nunca é lido como marcação e nenhuma mensagem é recusada por um sinal solto. Um trecho
é (começo, fim, tipo), contado em letras do Python; o Telegram conta em pedaços de UTF-16, e quem converte é o entities()."""
import re

# Um de cada vez, da esquerda para a direita. O sinal grudado numa letra não abre nem fecha (nome_de_arquivo, 2*3*4)
_MARKS = re.compile(r"```(?:[\w+-]*\n)?(?P<pre>[\s\S]+?)```|`(?P<code>[^`\n]+)`"
                    r"|(?<![\w*])\*(?=[^\s*])(?P<bold>[^*\n]+)(?<=\S)\*(?![\w*])"
                    r"|(?<!\w)_(?=[^\s_])(?P<italic>[^_\n]+)(?<=\S)_(?!\w)"
                    r"|(?<![\w~])~(?=[^\s~])(?P<strikethrough>[^~\n]+)(?<=\S)~(?![\w~])")
_BULLET = re.compile(r"(?m)^([ \t]*)[-*][ \t]+(?=\S)")


def parse(text):
    """(o texto sem os sinais, os trechos marcados)."""
    return _parse(_BULLET.sub(r"\1• ", str(text or "").replace("\r\n", "\n")).strip())


def _parse(text):
    plain, spans, last = "", [], 0
    for m in _MARKS.finditer(text):
        plain += text[last:m.start()]
        kind, inside = m.lastgroup, m.group(m.lastgroup)
        inner, nested = (inside, []) if kind in ("pre", "code") else _parse(inside)
        start = len(plain)
        plain += inner
        spans.append((start, len(plain), kind))
        spans += [(a + start, b + start, k) for a, b, k in nested]
        last = m.end()
    return plain + text[last:], spans


def units(text):
    """O tamanho como o Telegram conta: um emoji vale dois."""
    return len(text) + sum(c > "\uffff" for c in text)


def _fits(text, start, limit):
    """Até onde o texto cabe em limit, a partir de start."""
    end = start
    while end < len(text) and limit > 0:
        limit -= 2 if text[end] > "\uffff" else 1
        end += limit >= 0
    return end


def cut(plain, spans, limit):
    """As partes que cabem em limit, [(texto, trechos)], quebrando de preferência entre parágrafos. O trecho que passa de uma parte continua na outra."""
    out, start = [], 0
    while start < len(plain):
        end = _fits(plain, start, limit)
        if end < len(plain):
            middle = start + (end - start) // 2
            end = next((at for at in (plain.rfind(gap, start, end) for gap in ("\n\n", "\n", " ")) if at >= middle), end)
        part = plain[start:end].rstrip()
        if part:
            out.append((part, [(max(a - start, 0), min(b - start, len(part)), kind) for a, b, kind in spans if a < start + len(part) and b > start]))
        start = end + len(plain[end:]) - len(plain[end:].lstrip())
    return out


def entities(part, spans):
    """Os trechos no formato da API."""
    return [{"type": kind, "offset": units(part[:a]), "length": units(part[a:b])} for a, b, kind in spans if b > a]
