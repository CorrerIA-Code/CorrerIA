"""O código de um módulo para o tools/options_off.py: de que opção um texto fala, onde ele está escrito, a chave da opção e quem a lê no servidor."""
import functools
import itertools
import json
import re
import subprocess
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APPS = ("correria", "resolvia", "cronologia", "memoria", "gerencia", "inventaria", "economia", "odisseia")
OFF_REPLY = re.compile(r"\bdesligad[oa]s?\b|\bligue\b|não est(?:á|ão) ligad[oa]s?|precisa (?:estar )?ligad[oa]", re.I)
HOUSE_FILES = re.compile(r"/(preview|dev|seed)/.*\.(js|py|json)$|/demo[-.\w]*\.js$|/(mock|fake)[-_.\w]*\.(js|py)$|-demo\.js$")
# as palavras que não dizem de que opção se fala
PLAIN = set("""a o as os um uma e ou de do da dos das em no na nos nas com sem por pelo pela pelos pelas para que quem se ao aos cada como mais menos meu minha seu sua dele dela
usar uso mostrar controlar controle permitir criar buscar busca procurar guardar conferir trazer acompanhar somar avisar aviso ver ler ligar marcar mandar achar contar atualizar corrigir
sozinho sozinhos sozinha celular casa dia dias hoje modulo modulos outro outros outra outras novo novos nova vem sao tem fora faz integracao""".split())


def plain(text):
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c)).lower()


def stem(word):
    """«Cômodos» e «cômodo» são a mesma palavra."""
    word = plain(word)
    for end, new in (("oes", "ao"), ("ais", "al"), ("eis", "el"), ("ns", "m"), ("res", "r"), ("s", "")):
        if len(word) > 4 and word.endswith(end):
            return word[:-len(end)] + new
    return word


def words_of(text):
    """As palavras que dizem de que opção se fala; a sigla fica em maiúsculas, para «IA» não casar com «ia»."""
    found = [w if w.isupper() and len(w) < 5 else stem(w) for w in re.findall(r"[^\W\d_]+", text) if not {plain(w), stem(w)} & PLAIN]
    found = frozenset(w for w in found if len(w) > 2 or w.isupper())
    return found - set(APPS) or found  # em «Cômodos do InventarIA», o que diz a opção é o cômodo


def bare(text):
    """As palavras separadas, sem as aspas, os parênteses e a pontuação das pontas."""
    return [re.sub(r"^\W+|\W+$", "", w) for w in text.split()]


@functools.lru_cache(maxsize=None)
def says(text, words):
    return bool(words) and words <= frozenset(w if w in words else stem(w) for w in re.findall(r"[^\W\d_]+", text))


def token(text):
    """O texto sem os números: «3 itens» e «5 itens» são o mesmo."""
    return re.sub(r"\d+", "#", text).strip()


class Source:
    """Os textos do código de um módulo: diz se um texto da tela é do app ou é um dado da casa, e onde ele está escrito."""

    def __init__(self, app):
        manifest = json.loads((ROOT / "shared" / "manifest.json").read_text(encoding="utf-8"))
        tracked = subprocess.run(["git", "ls-files", f"apps/{app}"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout.split("\n")
        keep = [f for f in tracked if re.search(r"\.(js|mjs|py|html)$", f) and not re.search(r"/(tests?|tools|dev|preview|vendor|docs|seed)/|\.min\.|/demo[-.]|-demo", f)]
        shared = [f"shared/{folder}/{f}" for folder, files in manifest["files"].items() for f, apps in files.items() if app in apps and re.search(r"\.(js|py|html)$", f)]
        self.files = {f: (ROOT / f).read_text(encoding="utf-8").split("\n") for f in keep + shared if (ROOT / f).is_file()}
        self.index([f for f in tracked if f not in self.files and HOUSE_FILES.search(f)] + ["tools/manual_shots_house.js", "site/demo/correria_house.py"])

    def index(self, house=()):
        """As linhas sem as etiquetas do HTML, sem as contas do meio e sem os comentários."""
        noise = re.compile(r"""^\s*(?://|\*|/\*|#|\"{3}).*|\s(?://|#) .*$|/\*.*?\*/|<[^>]*>|\$\{[^}'\"`]*\}|&nbsp;|\\u00a0""")
        self.lines = [(f, n, text) for f, lines in self.files.items() for n, line in enumerate(lines, 1) if (text := " ".join(noise.sub(" ", line).split()))]
        self.whole = "\n".join(line for _, _, line in self.lines)
        self.pairs = {pair for _, _, line in self.lines for pair in itertools.pairwise(bare(line))}
        self.house = "\n".join((ROOT / f).read_text(encoding="utf-8", errors="replace") for f in house)
        self.refusals = [(f, line) for f, _, line in self.lines if OFF_REPLY.search(line)]

    @functools.lru_cache(maxsize=None)
    def find(self, text, words=frozenset()):
        """arquivo:linha do pedaço mais comprido do texto que está escrito no código; "" quando ele é um dado."""
        parts = text.split()
        together = [pair in self.pairs for pair in itertools.pairwise(bare(text))]  # sem as duas palavras juntas em lugar nenhum, nem vale procurar o pedaço
        for size in range(min(len(parts), 9), min(len(parts), 2) - 1, -1) if parts else ():
            for at in range(len(parts) - size + 1):
                piece = " ".join(parts[at:at + size])
                if all(together[at:at + size - 1]) and (not words or says(piece, words)) and piece in self.whole:
                    return next((f"{f}:{n}" for f, n, line in self.lines if piece in line), "")
        return ""

    @functools.lru_cache(maxsize=None)
    def invented(self, text):
        """Se o texto é um nome da casa inventada: um item, uma pessoa, um banco."""
        return bool(re.search(r"\b(?:Ana|Beto)\b", text)) or any(f"{q}{text}{q}" in self.house for q in "\"'`") or bool(re.search(r"[·•(+]|R\$", text))

    @functools.cached_property
    def server(self):
        return {f: lines for f, lines in self.files.items() if f.endswith(".py") or "/rootfs/" in f or f.startswith("shared/node/")}

    @functools.cached_property
    def screen(self):
        return {f: lines for f, lines in self.files.items() if f not in self.server}

    @functools.cached_property
    def server_words(self):
        return set(re.findall(r"\w+", "\n".join("\n".join(lines) for lines in self.server.values())))


def title(option):
    return f"{option['tab']} › {option['head']} › {option['name']}" + (f" ({option['n']})" if option["n"] > 1 else "")


def vocabulary(option, options_of_app):
    """As palavras da opção. Nenhuma quando o nome serve a qualquer uma («Avisar no celular», «Conferir sozinho»): as do cartão falam do assunto, que continua com ela desligada."""
    return words_of(option["name"]) if sum(o["name"] == option["name"] for o in options_of_app) == 1 else frozenset()


def key_of(option, source, changed=()):
    """O nome da chave no código: o que mudou de valor ao virar, o que a tela guarda no próprio botão ou o que ela grava na linha do nome, desde que o servidor também o leia. "" quando não dá para ter certeza."""
    saved = []
    for lines in source.screen.values():
        for n, line in enumerate(lines):
            if option["name"] in line:
                saved += re.findall(r"(?:app: |\(|, )\{ (?!app\b)(\w+): ", " ".join(lines[n:n + 3]))
    return next((word for word in [*changed, *(d for d in option["data"] if re.fullmatch(r"[a-z][a-z_]+", d)), *saved] if word in source.server_words), "")


def readers(key, files):
    """Onde uma parte do código (o server ou o screen do Source) lê a chave: {arquivo: [linhas]}."""
    found = {}
    for f, lines in files.items():
        at = [n for n, line in enumerate(lines, 1) if key and key in line and re.search(rf"[\"'.]{key}\b", line)]
        if at:
            found[f] = at
    return found
