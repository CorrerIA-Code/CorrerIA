#!/usr/bin/env python3
"""O que está fixo no código e pode mudar por decisão de fora: as constantes, os endereços, as datas, os valores e as expressões que reconhecem uma resposta de fora.
Só lista. Quem julga é a pessoa ou a IA: a skill fixed-values diz como.

  python3 tools/fixed_values.py                       quantos há em cada módulo
  python3 tools/fixed_values.py gerencia [palavra]    os suspeitos do GerencIA, com o arquivo e a linha: endereço, data, preço, limite, frase dos outros
  python3 tools/fixed_values.py gerencia --all        todas as constantes, para uma leitura completa
  python3 tools/fixed_values.py --since <commit>      só o que mudou desde esse commit (também com o módulo)"""
import ast
import os
import re
import subprocess
import sys
import warnings

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE = re.compile(r"^(?:apps/([^/]+)/(?:app|rootfs/app|web|frontend/src)|(shared)/(?:python|node|lit|web|browser)|(site)/app|(android)/\w+/src/main)/.+\.(?:py|js|mjs|kt)$")
TEXT = re.compile(r"^docs/topics/.+\.md$")
INSTALL = re.compile(r"^(?:apps|extras)/[^/]+/(?:config\.yaml|Dockerfile[\w.]*|apparmor\.txt)$|^site/(?:Dockerfile|compose\.yml)$|^android/.+\.gradle(?:\.kts)?$|^\.github/workflows/.+\.yml$")
SKIP = re.compile(r"/www/|/tests?/|/vendor/|/styles?/|/icons?(?:/|\.js$)|\.test\.|/preview/")
URL = re.compile(r"(?:https?|wss?)://(?!www\.w3\.org|localhost|127\.|supervisor|homeassistant\b|[\w.-]*exemplo)[\w.-]+\.[a-z]{2,}[^\s\"'`<>)]*|\b[\w-]+\.(?:com|gov|org|net|io|ai|dev|app)(?:\.br)?(?=/|$)")
FACT = re.compile(r"\b20(?:2[4-9]|3\d)\b|\b\d{2}/\d{2}/\d{4}\b|\d+(?:[.,]\d+)?\s?%|(?:R|US)\$\s?\d[\d.,]*")
PROSE = re.compile(r"(?i)\b(?:grátis|de graça|por dia|por mês|por minuto|vence|vale por|limite|idade|até)\b[^.|]{0,40}\d|\d[^.|]{0,25}\b(?:por dia|por mês|por minuto|dias|horas|MB|GB|pedidos|buscas)\b")
STRING = re.compile(r"\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`")
JS_TOP = re.compile(r"^(?:export\s+)?(?:const|let|var)\s+[\w{\[]")
KT_TOP = re.compile(r"^\s{0,8}(?:private |internal |public )?(?:const )?va[lr] [A-Z_]{3,}")
JS_FUNCTION = re.compile(r"=\s*(?:async\s*)?(?:function|\([^)]*\)\s*=>|\w+\s*=>)|=\s*(?:css|html|svg)`|document\.|customElements")
JS_REGEX = re.compile(r"(?<![\w)\]<])/(?![/* ])((?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+)/[gimsuy]*(?=\.(?:test|exec)\(|[,)])")
STYLE = re.compile(r"translate\(|gradient|rgba?\(|color-mix|\b(?:width|height|margin|padding|flex|border|transform|opacity)\s*:")
WORDS = re.compile(r"[A-Za-zÀ-ú]{4,}")
PLAIN = (0, 1, 2, -1, "", True, False, None)
NAME = re.compile(r"(?i)price|preco|limit|max_|quota|cota|days|dias|valid|expire|venc|bank|banco|store|loja|brand|marca|version|versao|user.?agent|navegador|domain|host|model|plan[os]?\b|tax|imposto|rate|year|ano\b|address|endereco|site")


def short(text, size=170):
    return re.sub(r"\s+", " ", text).strip()[:size]


def python_values(source):
    """(linha, trecho, os valores), do ast: as atribuições do alto e das classes e, dentro das funções, só endereço, fato e expressão regular."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        tree = ast.parse(source)
    found, covered = [], set()

    def constants(node):
        return [n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and n.value not in PLAIN and not isinstance(n.value, (bytes, type(...)))]

    def top(body):
        for node in body:
            if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None and (values := constants(node.value)):
                found.append((node.lineno, ast.get_source_segment(source, node) or "", values))
                covered.update(range(node.lineno, (node.end_lineno or node.lineno) + 1))
            elif isinstance(node, (ast.ClassDef, ast.If, ast.Try)):
                top(node.body)
    top(tree.body)
    docs = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs and node.lineno not in covered and (URL.search(node.value) or FACT.search(node.value)):
            found.append((node.lineno, node.value, [node.value]))
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and getattr(node.func.value, "id", "") == "re" and node.args and node.lineno not in covered:
            pattern = node.args[0]
            if isinstance(pattern, ast.Constant) and isinstance(pattern.value, str) and WORDS.search(pattern.value):
                found.append((node.lineno, "re: " + pattern.value, [pattern.value]))
    return found


def script_values(source, top):
    """O mesmo para JavaScript e Kotlin, linha a linha: basta para achar, e quem lê abre o trecho."""
    source = re.sub(r"/\*[\s\S]*?\*/", lambda m: "\n" * m[0].count("\n"), source)
    lines, found, skip = source.split("\n"), [], 0
    for i, line in enumerate(lines):
        if i < skip or not line.strip() or re.match(r"\s*(?://|import )", line):
            continue
        if top.match(line) and not JS_FUNCTION.search(line):
            end = i + 1
            if re.search(r"[\[{(`]\s*(?://.*)?$|=\s*$", line):
                while end < len(lines) and end - i < 80 and not re.match(r"[\]})`]", lines[end]):
                    end += 1
                end += 1
            text = "\n".join(re.sub(r"(?<![:\"'`/])//\s.*$", "", x) for x in lines[i:end])
            values = STRING.findall(text) + re.findall(r"\b\d{2,}(?:[._]\d+)*\b", STRING.sub("", text)) + [m[1] for m in JS_REGEX.finditer(text)]
            if values:
                found.append((i + 1, text, values))
                skip = end
                continue
        facts = [m[0] for pattern in (URL, FACT) for m in pattern.finditer(line)]
        patterns = [m[1] for m in JS_REGEX.finditer(line) if len(WORDS.findall(m[1])) > 1]
        if patterns or (facts and re.search(r"[\"'`]", line) and not STYLE.search(line)):
            found.append((i + 1, line, facts + patterns))
    return found


def text_values(source, extra=PROSE):
    return [(i, line, values) for i, line in enumerate(source.split("\n"), 1)
            if not line.startswith("<") and (values := [m[0] for pattern in (FACT, extra) if pattern for m in pattern.finditer(line)])]


def install_values(source):
    return [(i, line, [line.strip()]) for i, line in enumerate(source.split("\n"), 1)
            if re.search(r"^\s*(?:FROM|ARG|image:|uses:|homeassistant:|compileSdk|targetSdk|minSdk)|\bVERSION\b|\d+\.\d+\.\d+", line) and not re.match(r"\s*(?:#|version:)", line)]


def module_of(path):
    """O módulo e o leitor de um arquivo; (None, None) quando ele não entra."""
    if SKIP.search(path):
        return None, None
    if m := CODE.match(path):
        return next(g for g in m.groups() if g), python_values if path.endswith(".py") else lambda s: script_values(s, KT_TOP if path.endswith(".kt") else JS_TOP)
    return ("manual", text_values) if TEXT.match(path) else ("instalação", install_values) if INSTALL.match(path) else (None, None)


def suspect(text, values):
    """Cheira a decisão de fora: um endereço, uma data, um valor, um limite, ou uma constante com nome disso. O resto só aparece com o --all."""
    joined = " ".join(map(str, values))
    return bool(URL.search(joined) or FACT.search(joined) or PROSE.search(joined) or text.startswith("re: ") or NAME.search(text.split("=")[0]))


def git(*args):
    return subprocess.run(["git", "-C", ROOT, *args], capture_output=True, check=True).stdout.decode("utf-8")


def changed(commit):
    """{caminho: as linhas novas desde o commit}"""
    out, path = {}, ""
    for line in git("diff", "-U0", "--no-color", "--no-ext-diff", commit).split("\n"):
        if line.startswith("+++ b/"):
            path = line[6:]
        elif m := re.match(r"@@ .*\+(\d+)(?:,(\d+))? @@", line):
            out.setdefault(path, set()).update(range(int(m[1]), int(m[1]) + int(m[2] or 1)))
    return out


def sweep(commit=""):
    """{módulo: [(caminho, linha, trecho, suspeito)]}"""
    out, lines = {}, changed(commit) if commit else None
    for path in git("ls-files", "-co", "--exclude-standard", "-z").split("\0"):
        module, read = module_of(path)
        if not module or not os.path.isfile(full := os.path.join(ROOT, path)) or (commit and path not in lines):
            continue
        with open(full, encoding="utf-8", errors="replace") as f:
            found = read(f.read())
        out.setdefault(module, []).extend((path, line, short(text), suspect(text, values)) for line, text, values in sorted(found, key=lambda x: x[0]) if not commit or line in lines[path])
    return out


def main(args):
    commit = args.pop(args.index("--since") + 1) if "--since" in args else ""
    names = [a for a in args if not a.startswith("--")]
    found = sweep(commit)
    if not names and not commit:
        for module, items in sorted(found.items()):
            print(f"{module}: {sum(x[3] for x in items)} suspeitos, de {len(items)} constantes em {len({x[0] for x in items})} arquivos")
        return 0
    if names and names[0] not in found and not commit:
        print("Não conheço «" + names[0] + "». Há: " + ", ".join(sorted(found)))
        return 1
    last = ""
    for path, line, text, is_suspect in (x for module, items in sorted(found.items()) if not names or module == names[0] for x in items):
        if (is_suspect or "--all" in args) and all(n.lower() in (path + text).lower() for n in names[1:]):
            if path != last:
                print("## " + path)
                last = path
            print(f"{line} {text}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
