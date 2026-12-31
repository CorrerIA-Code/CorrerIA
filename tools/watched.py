#!/usr/bin/env python3
"""Quem vigia cada coisa que vem de fora: os pacotes, as versões das linguagens nas ações, as cópias feitas à mão e as tabelas. O que não tem ninguém reprova no tools/check.py.

  python3 tools/watched.py           só o que está sem vigia
  python3 tools/watched.py --list    tudo, com quem vigia cada um

pacotes   um arquivo que pede pacotes (Dockerfile, package.json, requirements.txt…) sem linha no .github/dependabot.yml
versões   o Python, o Node ou o Gradle de uma ação do GitHub diferente do das imagens e do Android (que o Dependabot troca), ou uma imagem com um que nenhuma ação testa
cópias    um programa de fora guardado no repositório (o Lit) sem a versão dele no package.json, que é o que o Dependabot lê
tabelas   uma tabela de shared/tables que o robô não lê nem lembra uma pessoa de conferir

Só biblioteca padrão do Python."""
import fnmatch
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROBOT = os.path.join(ROOT, "tools", "tables", "robot")
# o nome do arquivo que pede pacotes, e como o Dependabot chama esse tipo
KINDS = (("Dockerfile*", "docker"), ("compose*.yml", "docker-compose"), ("package.json", "npm"), ("requirements*.txt", "pip"), ("build.gradle.kts", "gradle"), ("action.yml", "github-actions"))
COPIES = {"shared/vendor/lit-all.min.js": "lit"}  # {a cópia: o pacote dela no package.json}
PROGRAMS = ("*.min.js", "*.wasm", "*.jar")
NO_COPY = {"android/gradle/wrapper/gradle-wrapper.jar": "o Dependabot troca junto com o Gradle"}
# sem pacote de fora: o compose dos testes usa só a imagem que o próprio teste monta
NO_PACKAGES = {"site/tests/compose.test.yml": "só a imagem do próprio site"}
# o Node que vem em cada base do Home Assistant (o do Alpine dela). A base nova aparece sem ninguém até alguém pôr o dela aqui: está no registro
# da montagem da imagem, em «Installing nodejs»
BASE_NODE = {"3.24": "24"}
NOBODY = "NINGUÉM"


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


def tracked():
    return subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout.split("\n")


def dependabot(text):
    """[(tipo, pasta)] do dependabot.yml; a pasta pode ter um asterisco."""
    out = []
    for block in re.split(r"(?m)^\s*- package-ecosystem:\s*", re.sub(r"(?m)#.*$", "", text))[1:]:
        kind, places = block.split("\n", 1)[0].strip(), re.search(r"director(?:y|ies):\s*(.+)", block)
        out += [(kind, place.rstrip("/") or "/") for place in re.findall(r'"([^"]+)"', places.group(1) if places else "")]
    return out


def packages(files, watched):
    """[(o quê, quem vigia)] dos arquivos que pedem pacotes. No Gradle, a pasta de cima já olha as de dentro."""
    out = []
    for path in files:
        folder, name = "/" + os.path.dirname(path), os.path.basename(path)
        kind = next((k for pattern, k in KINDS if fnmatch.fnmatch(name, pattern)), "")
        if not kind or name == "package.json" and not re.search(r'ependencies"\s*:\s*\{\s*"', read(path)):
            continue
        folder = folder.rstrip("/") or "/"
        seen = path in NO_PACKAGES or any(k == kind and (fnmatch.fnmatch(folder, place) or kind == "gradle" and (folder + "/").startswith(place + "/")) for k, place in watched)
        out.append((path, NO_PACKAGES.get(path) or ("Dependabot, todo mês" if seen else NOBODY)))
    return out


def languages(files):
    """[(a linguagem e a versão, quem vigia)]: as das ações do GitHub e as das imagens têm de ser as mesmas."""
    used, asked = {}, {}  # {(linguagem, versão): o primeiro arquivo}
    for path in files:
        if os.path.basename(path).startswith("Dockerfile"):
            for image, number in re.findall(r"(?m)^FROM (python|node|ghcr\.io/home-assistant/base):([\d.]+)", read(path)):
                known = image in ("python", "node")
                used.setdefault((image, number) if known else ("node", BASE_NODE.get(number, f"da base {number} do Home Assistant")), path)
        elif path.endswith("gradle-wrapper.properties"):
            used.setdefault(("gradle", re.search(r"gradle-([\d.]+)-", read(path)).group(1)), path)
        elif path.startswith(".github/") and path.endswith(".yml"):
            for language, number in re.findall(r"(?m)^\s*(python|node|gradle)-version:\s*[\"']?([\d.]+)", read(path)):
                asked.setdefault((language, number), path)
    out = [(f"{language} {number} ({path})", f"a mesma do {used[language, number]}, que o Dependabot troca" if (language, number) in used else NOBODY)
           for (language, number), path in sorted(asked.items())]
    return out + [(f"{language} {number} ({path}), que nenhuma ação testa", NOBODY) for (language, number), path in sorted(used.items()) if (language, number) not in asked]


def copies(files):
    wants = json.loads(read("package.json"))["devDependencies"]
    return [(path, NO_COPY.get(path) or (f"Dependabot, pelo {COPIES[path]} {wants[COPIES[path]]} do package.json" if COPIES.get(path) in wants else NOBODY))
            for path in files if any(fnmatch.fnmatch(path, pattern) for pattern in PROGRAMS)]


def tables():
    """Quem confere cada tabela, pela conta do próprio robô (o sources do update.py). Só abrir os endereços dela não basta: diz que a página existe,
    não que o escrito na tabela continua certo."""
    sys.path.insert(0, ROBOT)
    import update
    folder, who = os.path.join(ROOT, "shared", "tables"), {}
    for name, (_, of_page) in update.sources(folder).items():
        for table in of_page if name != update.LINKS else ():
            who.setdefault(table, []).append(name)
    out = []
    for file in sorted(name for name in os.listdir(folder) if name.endswith(".json")):
        table = file[:-5]
        seen = [f"o robô confere: {', '.join(who[table][:2])}{f' e mais {len(who[table]) - 2}' if len(who[table]) > 2 else ''}"] if table in who else []
        if table in update.BY_HAND:
            seen.append("lembra uma pessoa todo " + ("ano" if update.BY_HAND[table] is update.YEARLY else "trimestre"))
        out.append((file, "; ".join(seen) or NOBODY))
    return out


def reviews():
    import update
    return [(title, f"o robô abre uma issue todo ano, em {day[3:]}/{day[:2]}") for title, day, _ in update.REVIEWS]


def everything():
    files = tracked()
    return {"Pacotes": packages(files, dependabot(read(".github/dependabot.yml"))), "Versões nas ações": languages(files), "Cópias feitas à mão": copies(files), "Tabelas": tables(), "Varreduras do ano": reviews()}


def main(args):
    found = everything()
    missing = [(what, name) for what, rows in found.items() for name, who in rows if who == NOBODY]
    if "--list" in args:
        for what, rows in found.items():
            print(f"\n{what} ({len(rows)})")
            print("\n".join(f"  {'✗' if who == NOBODY else '✓'} {name:<48} {who}" for name, who in rows))
        print()
    print("\n".join(f"{name}: ninguém vigia ({what.lower()}). Veja a skill watched" for what, name in missing) or ("tudo tem quem vigie" if "--list" in args else ""))
    return 1 if missing else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
