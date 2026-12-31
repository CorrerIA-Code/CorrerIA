#!/usr/bin/env python3
"""As conferências de toda mudança, numa porta só. O GitHub roda e reprova.

  python3 tools/check.py          todas
  python3 tools/check.py --base   grava as bases do que melhorou (elas só descem)

cópias       o shared/manifest.json certo e nenhuma cópia de shared/ no git (sync_shared.py)
telas        letra, maiúsculas, campo de número, caixinha e style="…px" fora do padrão (style.py)
documentação os DOCS.md montados em dia (build_docs.py)
imagens      toda imagem dos manuais existe, e toda imagem é citada (manual_shots.py)
versão       a do config.yaml é a primeira do CHANGELOG.md, em cada app
tamanho      nenhum arquivo de código passa de 900 linhas; os de antes estão em tools/baselines/size.json e só encolhem
instruções   o CLAUDE.md, os AGENTS.md, as regras e as skills curtos o bastante para carregar inteiros
junto        a versão, o teste, o manual e a imagem mudam com o código e com a tela (together.py)
ferramentas  nenhum módulo perto do número de ferramentas que o CorrerIA aceita de cada um (tool_count.py)
vigia        tudo o que vem de fora tem quem confira: os pacotes, as cópias feitas à mão e as tabelas (watched.py)
escrita      nenhum vício de texto de IA nem palavra de repartição no que a pessoa lê (writing.py)
módulo       o InventarIA é «inventaria»; o identificador de antes, só no que está gravado nas casas (modules.py)
nomes        cada função pedida a um módulo do app existe (names.py)
chaves       toda chave que sai para um serviço de fora passa pela lista dos domínios (key_exits.py)
gravado      nenhum nome de arquivo ou de tabela que já está na casa das pessoas sumiu do código (stored_names.py)
Python       ruff; JavaScript, eslint (npm ci na raiz)

Só biblioteca padrão do Python; o ruff e o eslint, quando instalados: sem um deles, a linha sai com «–», e nunca com ✓."""
import glob
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES = os.path.join(ROOT, "tools", "baselines", "size.json")
MAX_LINES = 900
MISSING = {"Python": "pip install -r tools/requirements.txt", "JavaScript": "npm ci, na raiz"}
MAX_INSTRUCTIONS = {"CLAUDE.md": 60, "AGENTS.md": 130, "apps/*/AGENTS.md": 110, ".agents/rules/*.md": 60, ".agents/skills/*/SKILL.md": 170}
CODE = (".py", ".js", ".mjs", ".css", ".kt")


def tracked():
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return [f for f in out.split("\n") if f and os.path.isfile(os.path.join(ROOT, f))]


def lines(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return sum(1 for _ in f)


def run(*cmd):
    """As linhas do que saiu, só quando o programa reprova."""
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"}, check=False)
    return ([x for x in (r.stdout + r.stderr).split("\n") if x.strip()][-40:] or [f"parou com o código {r.returncode}, sem dizer por quê"]) if r.returncode else []


def tool(name, *args):
    return run(sys.executable, os.path.join(ROOT, "tools", name), *args)


def cards():
    """A ficha de cada módulo e de cada extra: é por ela que o Home Assistant acha um app no repositório."""
    return sorted(p for area in ("apps", "extras") for p in glob.glob(os.path.join(ROOT, area, "*", "config.yaml")))


def versions():
    bad = []
    for config in cards():
        folder = os.path.dirname(config)
        with open(config, encoding="utf-8") as f:
            version = re.search(r'^version:\s*"?([^"\s]+)', f.read(), re.M)[1]
        with open(os.path.join(folder, "CHANGELOG.md"), encoding="utf-8") as f:
            first = re.search(r"^## (\S+)", f.read(), re.M)[1]
        if version != first:
            bad.append(f"{os.path.basename(folder)}: o config.yaml diz {version}, e o CHANGELOG.md começa em {first}")
        for copy in ("app/settings.py", "web/core/constants.js"):  # um módulo escreve a versão também no código
            path = os.path.join(folder, *copy.split("/"))
            if os.path.exists(path):
                with open(path, encoding="utf-8") as f:
                    if (found := re.search(r"""\bVERSION = ["'](\d+\.\d+\.\d+)["']""", f.read())) and found[1] != version:
                        bad.append(f"{os.path.basename(folder)}: o config.yaml diz {version}, e o {copy}, {found[1]}")
    return bad


def store_cards():
    """A ficha de cada módulo (config.yaml): com dois-pontos ou # num texto sem aspas, o Home Assistant não a lê, e o módulo some da loja."""
    bad = []
    for config in cards():
        with open(config, encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                value = re.match(r"\s*(?:- )?[\w/]+: +([^\"'\[{>|#\s].*)", line.split(" #")[0])
                if value and (": " in value[1] or value[1].rstrip().endswith(":")):
                    bad.append(f"{os.path.relpath(config, ROOT)}:{i}: ponha o texto entre aspas")
    return bad


def sizes(save=False):
    with open(SIZES, encoding="utf-8") as f:
        base = json.load(f)
    now = {f: n for f in tracked() if f.endswith(CODE) and not re.search(r"vendor/|\.min\.|/tests?/|^shared/testing/", f) and (n := lines(f)) > MAX_LINES}
    if save:
        base = {f: min(n, base.get(f, n)) for f, n in sorted(now.items())}
        with open(SIZES, "w", encoding="utf-8", newline="\n") as f:
            json.dump(base, f, ensure_ascii=False, indent=1)
            f.write("\n")
    return [f"{f}: {n} linhas (o máximo é {max(MAX_LINES, base.get(f, 0))}); separe por assunto" for f, n in sorted(now.items()) if n > base.get(f, MAX_LINES)]


def instructions():
    bad = []
    for pattern, limit in MAX_INSTRUCTIONS.items():
        for p in glob.glob(os.path.join(ROOT, pattern)):
            f = os.path.relpath(p, ROOT).replace(os.sep, "/")
            if (n := lines(f)) > limit:
                bad.append(f"{f}: {n} linhas (o máximo é {limit}); leve o detalhe para a pasta reference/ da skill ou docs/rules/")
    return bad


def ruff():
    if not importlib.util.find_spec("ruff") and not shutil.which("ruff"):
        return None
    return run(*([sys.executable, "-m", "ruff"] if importlib.util.find_spec("ruff") else ["ruff"]), "check", "-q", ".")


def eslint():
    bin_ = os.path.join(ROOT, "node_modules", "eslint", "bin", "eslint.js")
    return run("node", bin_, "--quiet", ".") if os.path.exists(bin_) else None


def main(args):
    save = "--base" in args
    if save:
        tool("style.py", "--base")
        tool("stored_names.py", "--base")
    checks = {"cópias": lambda: tool("sync_shared.py", "--check"), "telas": lambda: tool("style.py"), "documentação": lambda: tool("build_docs.py", "--check"),
              "imagens": lambda: tool("manual_shots.py", "--check"),
              "versão": versions, "ficha": store_cards, "tamanho": lambda: sizes(save), "instruções": instructions, "junto": lambda: tool("together.py"), "ferramentas": lambda: tool("tool_count.py"), "vigia": lambda: tool("watched.py"), "escrita": lambda: tool("writing.py"), "módulo": lambda: tool("modules.py"), "nomes": lambda: tool("names.py"), "chaves": lambda: tool("key_exits.py"), "gravado": lambda: tool("stored_names.py"), "Python": ruff, "JavaScript": eslint}
    failed = 0
    for name, check in checks.items():
        bad = check()
        if bad is None:  # nunca um ✓ do que não rodou
            print(f"– {name}: não conferi, falta instalar ({MISSING[name]})")
            continue
        failed += bool(bad)
        print(f"{'✗' if bad else '✓'} {name}" + "".join(f"\n    {x}" for x in bad))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
