#!/usr/bin/env python3
"""A conferência da escrita (a skill ui-writing, «Como escrever»): os vícios de texto de IA e as palavras de repartição, no que a pessoa lê.

  python3 tools/writing.py            confere tudo (sai com 1 se há um caso); o tools/check.py roda
  python3 tools/writing.py <arquivo>  só estes

Olha os textos da tela, as frases do servidor, o manual, o README e a versão mais nova de cada CHANGELOG. Não olha comentário, teste, nem o que se escreve para uma IA ler.
O que ela não vê: se o texto é curto, se diz o que a pessoa precisa e se alguém falaria assim. Isso é de quem escreve."""
import ast
import os
import re
import subprocess
import sys
import warnings

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
START = r"(?:^|(?<=[.!?:»] )|(?<=[\"'`>]))"
# (o que se procura, o que fazer)
RULES = [(re.compile(pattern, re.I if fold else 0), fix) for pattern, fix, fold in (
    (r"\bnão (?:só|somente|apenas)\b[^.;]{1,80}\b(?:mas|como|e sim) também\b", "diga as duas coisas em ordem direta", True),
    (r"\bvale (?:destacar|ressaltar|lembrar|notar|mencionar|a pena (?:destacar|lembrar|notar))\b", "tire: diga logo a coisa", True),
    (r"\bé (?:importante|fundamental|essencial|crucial) (?:que|notar|ressaltar|lembrar|destacar|saber)\b", "tire: diga logo a coisa", True),
    (START + r"(?:Além disso|Ademais|Outrossim|Em suma|Em resumo|Dito isso|Nesse sentido|Dessa forma|Desse modo|Portanto|Vale dizer)\b", "comece pela ideia", False),
    (r"(?<=\w) — (?=\w)", "ponto, dois-pontos ou vírgula no lugar do travessão", False),
    (r"\b(?:poderos[oa]s?|incrív(?:el|eis)|revolucionári[oa]s?|inovador(?:a|es|as)?|robust[oa]s?|intuitiv[oa]s?|impressionantes?|inigualáve(?:l|is))\b", "sem elogio: diga o que faz", True),
    (r"\b(?:aproveite ao máximo|na palma d[ae] (?:sua )?mão|sem complicaç(?:ão|ões)|experiência (?:única|completa|perfeita)|soluç(?:ão|ões) complet[oa]s?|leve [^.]{3,30} a outro nível)\b", "sem propaganda", True),
    (r"\bde (?:forma|maneira|modo) (?:simples|fácil|rápida|rápido|intuitiv[oa]|eficiente|prátic[oa]|inteligente|automátic[oa])\b", "tire, ou troque por uma palavra", True),
    (r"\b(?:salv|envi|cri|apag|atualiz|grav|conclu|cadastr|remov|import|export|process)\w* com sucesso\b", "o verbo basta: «Salvo»", True),
    (r"\b(?:o|a|os|as|ao|do|da|pelo|pela|seu|sua) usuári[oa]s?\b", "«você», ou «a pessoa»", True),
    (r"\b(?:utiliz(?:e|ar|ando|a|am)|efetu(?:e|ar|ando)|realiz(?:e|ar|ando) (?:o|a|os|as|um|uma)|visando|mediante|a fim de|no intuito de|com o objetivo de)\b", "a palavra comum: usar, fazer, para", True),
    (r"\b(?:Ops|Oops|Infelizmente|Por favor)\b", "tire: diga o que houve e o que fazer", False),
    (r"\bclique aqui\b", "o link diz aonde vai", True),
)]
# o arquivo e o pedaço do texto que ficam, com o porquê
KEEP = (
    (".py", "usuário e a senha", "o nome de quem entra num serviço de outro"),
    ("settings-apps.js", "usuário do sistema", "o nome que a Meta dá a ele"),
    ("telegram.js", "usuário dele, que termina em", "o nome que o Telegram dá"),
    ("telegram.md", "usuário dele, que termina em", "o nome que o Telegram dá"),
    ("page_reader.py", "usuário do leitor", "o usuário do Linux, na imagem"),
    ("sheet_rows.py", "Casa — Lista de compras", "o nome de uma planilha"),
    ("news_batch.py", "nome — detalhes", "a lista que vai para a IA"),
    ("memoria/correria.md", "«Mercado — 13/12/2026»", "o título de uma nota, como ela fica"),
)
SCREEN = re.compile(r"^(?:apps/[^/]+/(?:web|frontend/src)|shared/(?:web|lit)|site/app)/.+\.(?:js|mjs)$|^apps/[^/]+/rootfs/app/.+\.js$")
SERVER = re.compile(r"^(?:apps/[^/]+/app|shared/python)/.+\.py$")
PROSE = re.compile(r"^docs/topics/.+\.md$|^README\.md$|^apps/[^/]+/(?:README|CHANGELOG)\.md$")
SKIP = re.compile(r"/www/|/tests?/|/vendor/|/ai/|/preview/|\.test\.|/node_modules/")
STRING = re.compile(r"\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`")
COMMENT = re.compile(r"/\*[\s\S]*?\*/|^\s*//[^\n]*$|(?<=[\s;,{}()])//\s[^\n]*$", re.M)
WORDS = re.compile(r"[a-zà-ú]{2,}(?:[ ,;:]+[\wà-ú«»*()]+){2,}", re.I)


def blank(match):
    return re.sub(r"[^\n]", " ", match[0])


def texts(path, source):
    """(linha, texto) do que a pessoa lê neste arquivo."""
    if path.endswith(".md"):
        if path.endswith("CHANGELOG.md"):  # as versões antigas ficam como foram publicadas
            source = "\n## ".join(source.split("\n## ")[:2])
        return [(i, line) for i, line in enumerate(source.split("\n"), 1)]
    if path.endswith(".py"):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                tree = ast.parse(source)
            except SyntaxError:  # quem confere se o arquivo abre é outro
                return []
        docs = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}
        return [(n.lineno, n.value) for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs and WORDS.search(n.value)]
    source = COMMENT.sub(blank, source)
    return [(source.count("\n", 0, m.start()) + 1, m[0]) for m in STRING.finditer(source) if WORDS.search(m[0])]


def problems(path, source):
    out = []
    for line, text in texts(path, source):
        for pattern, fix in RULES:
            for m in pattern.finditer(text):
                around = re.sub(r"\s+", " ", text[max(0, m.start() - 30):m.end() + 30]).strip()
                if not any(path.endswith(place) and piece in around for place, piece, _ in KEEP):
                    out.append(f"{path}:{line}: «{m[0].strip()}»: {fix}   (…{around}…)")
    return list(dict.fromkeys(out))


def files():
    listed = subprocess.run(["git", "-C", ROOT, "ls-files", "-co", "--exclude-standard"], capture_output=True, text=True, encoding="utf-8", check=True).stdout.split("\n")
    return [f for f in listed if (SCREEN.match(f) or SERVER.match(f) or PROSE.match(f)) and not SKIP.search(f)]


def main(args):
    found = []
    for path in [os.path.relpath(os.path.abspath(a), ROOT).replace(os.sep, "/") for a in args] or files():
        full = os.path.join(ROOT, path)
        if os.path.isfile(full) and (not args or ((SCREEN.match(path) or SERVER.match(path) or PROSE.match(path)) and not SKIP.search(path))):
            with open(full, encoding="utf-8") as f:
                found += problems(path, f.read())
    print("\n".join(found), end="\n" if found else "")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
