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
PAGE = re.compile(r"^apps/([^/]+)/web/.+\.html$")  # os textos da tela que moram em html
INSTALL = re.compile(r"^(?:apps|extras)/[^/]+/(?:config\.yaml|Dockerfile[\w.]*|apparmor\.txt)$|^site/(?:Dockerfile|compose\.yml)$|^android/.+\.gradle(?:\.kts)?$|^\.github/workflows/.+\.yml$")
SKIP = re.compile(r"/www/|/tests?/|/vendor/|/styles?/|/icons?(?:/|\.js$)|\.test\.|/preview/")
URL = re.compile(r"(?:https?|wss?)://(?!www\.w3\.org|localhost|127\.|supervisor|homeassistant\b|[\w.-]*exemplo)[\w.-]+\.[a-z]{2,}[^\s\"'`<>)]*|\b[\w-]+\.(?:com|gov|org|net|io|ai|dev|app)(?:\.br)?(?=/|$)")
FACT = re.compile(r"\b20(?:2[4-9]|3\d)\b|\b\d{2}/\d{2}/\d{4}\b|\d+(?:[.,]\d+)?\s?%|(?:R|US)\$\s?\d[\d.,]*")
# o que supõe o Brasil, que é de cada casa: o código do telefone, o fuso, o país e o idioma
COUNTRY = re.compile(r"(?<=[\"'`])\+?55(?=[\"'`$\\])|America/Sao_Paulo|(?<=[\"'`])BR(?=[\"'`])|\bpt[-_]BR\b")
PROSE = re.compile(r"(?i)\b(?:grátis|de graça|por dia|por mês|por minuto|vence|vale por|limite|idade|até)\b[^.|]{0,40}\d|\d[^.|]{0,25}\b(?:por dia|por mês|por minuto|dias|horas|MB|GB|pedidos|buscas)\b")
STRING = re.compile(r"\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`")
JS_TOP = re.compile(r"^(?:export\s+)?(?:const|let|var)\s+[\w{\[]")
KT_TOP = re.compile(r"^\s{0,8}(?:private |internal |public )?(?:const )?va[lr] [A-Z_]{3,}")
JS_FUNCTION = re.compile(r"=\s*(?:async\s*)?(?:function|\([^)]*\)\s*=>|\w+\s*=>)|=\s*(?:css|html|svg)`|document\.|customElements")
JS_REGEX = re.compile(r"(?<![\w)\]<])/(?![/* ])((?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+)/[gimsuy]*(?=\.(?:test|exec)\(|[,)])")
STYLE = re.compile(r"translate\(|gradient|rgba?\(|color-mix|\b(?:width|height|margin|padding|flex|border|transform|opacity)\s*:")
WORDS = re.compile(r"[A-Za-zÀ-ú]{4,}")
PLAIN = (0, 1, 2, -1, "", True, False, None)
# o que se escreve no meio do código, e não numa constante: {o que é: como aparece}
INLINE = {
    "corte": re.compile(r"\[\s*(?:0\s*)?:\s*(?:\d{1,6}|[A-Z][A-Z_]{2,})\s*\]|\[\s*-(?:\d{1,6}|[A-Z][A-Z_]{2,})\s*:\s*\]|\.slice\(\s*(?:0\s*,\s*)?-?(?:\d{1,6}|[A-Z][A-Z_]{2,})\s*\)|\.(?:take|takeLast|splice)\(\d+"
                        r"|(?:\blen\([^()]*(?:\([^()]*\))?[^()]*\)|\.(?:length|size))\s*(?:<|>|<=|>=)\s*\d{1,6}\b|[\"']?\b(?:limit|maxResults|per_page|pageSize|maxlength)[\"']?\s*[:=]\s*[\"']?\$?\{?(?:\d+|[A-Z][A-Z_]{2,})|\bmax\w*\(|\bislice\("),
    "prazo": re.compile(r"\btimedelta\([^()]*\d[^()]*\)|\b(?:add|plus|minus)\w*\([^()]*(?:\([^()]*\))?[^()]*,\s*-?\d{1,4}\s*\)|\bsleep\(\s*\d[\d.]*|\b\d[\d_.]*\s*\*\s*(?:\d+\s*\*\s*)*(?:3600|86400|604800|60)(?:_?000)?\b"
                        r"|\b(?:3600|86400|604800)(?:_?000)?\s*\*\s*\d+|\b\d[\d_]*\s*\*\s*(?:DAY|HOUR|DIA|HORA|MINUTE|MINUTO)\w*|\b(?:DAY|HOUR|DIA|HORA|MINUTE|MINUTO)\w*\s*\*\s*\d+"),
    "nomes": re.compile(r"(?:[\"'][\w .&-]{3,}[\"']\s*,\s*){2,}[\"'][\w .&-]{3,}[\"']|(?:[\w-]{3,}(?:\\?\.\w+)*\|){2,}[\w-]{3,}"),
}
# «[:10]» de uma data e o começo de um código ou de um erro não são limite de nada; «[:30]» de uma lista por data é
DATE_PIECE, DATE_WORD = {4, 5, 7, 8, 10, 13, 16, 19}, re.compile(r"(?i)iso|date|data\b|\bdia|day|month|\bmes\b|now|today|hoje|\bem\b|_at\b|hora|time")
CODE_WORD = re.compile(r"(?i)hash|digest|\bsha|uuid|token|erro?r?\b|exc\b|digits|cnpj|cpf|upper\(|charAt")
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
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs and node.lineno not in covered and (URL.search(node.value) or COUNTRY.search(repr(node.value)) or FACT.search(node.value)):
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
        facts = [m[0] for pattern in (URL, FACT, COUNTRY) for m in pattern.finditer(line)]
        patterns = [m[1] for m in JS_REGEX.finditer(line) if len(WORDS.findall(m[1])) > 1]
        if patterns or (facts and re.search(r"[\"'`]", line) and not STYLE.search(line)):
            found.append((i + 1, line, facts + patterns))
    return found


def is_term(found):
    """Se o prazo é uma escolha, e não conta de calendário: ontem, amanhã, a semana e o quadro do mês (35 e 42 dias) não são."""
    numbers = [float(n.replace("_", "")) for n in re.findall(r"\d[\d_]*(?:\.\d+)?", found[0])]
    if found[0].startswith("sleep"):
        return numbers[0] >= 1
    if "*" not in found[0]:  # timedelta(days=30), addDays(dia, 30)
        return any(n not in (0, 1, 6, 7, 24, 35, 42) for n in numbers)
    return any(n not in (0, 1, 60, 1000, 3600, 86400, 604800, 60000, 3600000, 86400000, 604800000) for n in numbers)  # 7 * 86400


def is_limit(code, cut):
    """Se o corte é um limite: não o pedaço de uma data, o começo de um código, nem um 0, 1 ou 2."""
    around, numbers = code[max(0, cut.start() - 60):cut.end() + 12], re.findall(r"\d+", cut[0])  # no slice(0, 50), o que vale é o 50
    if numbers and (int(numbers[-1]) < 3 or int(numbers[-1]) in DATE_PIECE and DATE_WORD.search(around)):
        return False
    return not CODE_WORD.search(around)


def inline(source, known):
    """O que está no meio do código: os cortes, os prazos e as listas de nomes, nas linhas que as constantes não cobrem."""
    found = []
    for number, line in enumerate(source.split("\n"), 1):
        code = line.strip()
        if number in known or not code or code.startswith(("#", "//", "*", "/*", "import ", "from ")):
            continue
        kinds = [kind for kind, pattern in INLINE.items() if any(is_limit(code, m) if kind == "corte" else is_term(m) if kind == "prazo" else True for m in pattern.finditer(code))]
        if kinds:
            found.append((number, f"{'/'.join(kinds)}: {code}", kinds))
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
        read = python_values if path.endswith(".py") else lambda s: script_values(s, KT_TOP if path.endswith(".kt") else JS_TOP)

        def both(source):
            found = read(source)
            covered = {line + k for line, text, _ in found for k in range(text.count("\n") + 1)}
            return found + inline(source, covered)
        return next(g for g in m.groups() if g), both
    if m := PAGE.match(path):
        return m[1], text_values
    return ("manual", text_values) if TEXT.match(path) else ("instalação", install_values) if INSTALL.match(path) else (None, None)


NUMBER = re.compile(r"(?<![\w.#-])\d{2,}(?:[._]\d+)*\b|\b\d+ ?\*{1,2} ?\d+")
LIMIT = re.compile(r"(?i)max|min\b|min_|limit|most|least|top|every|after|before|window|wait|pause|timeout|days|hours|_ms|_w\b|group|until|from|start|end|keep|size|page|batch|cap\b|times")


def suspect(text, values):
    """Cheira a decisão de fora ou a limite: um endereço, uma data, um valor, um corte, uma lista de nomes, ou uma constante com nome ou número disso. O resto só com o --all."""
    joined, name = " ".join(map(str, values)), text.split("=")[0]
    words = [v for v in values if isinstance(v, str) and WORDS.search(v)]
    return bool(text.split(":")[0].split("/")[0] in INLINE or URL.search(joined) or COUNTRY.search(text) or COUNTRY.search(repr(text)) or FACT.search(joined) or PROSE.search(joined)
                or text.startswith("re: ") or INLINE["nomes"].search(text) or NAME.search(name) or len(words) > 2 or NUMBER.search(joined) and (LIMIT.search(name) or "*" in text or len(NUMBER.findall(joined)) > 2))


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
