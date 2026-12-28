#!/usr/bin/env python3
"""Junta as partes da tela dos cinco apps em JavaScript puro no arquivo que o app serve.

  python3 tools/join_web.py [app …]     junta (o tools/build.py chama sozinho)

As partes moram em apps/<app>/web (core, api, helpers, components, screens, styles), uma por assunto. Cada uma diz o que usa das outras
(import) e o que oferece (export), como qualquer módulo; aqui essas linhas saem, porque tudo fica num arquivo só, na ordem de sempre. Uma
variável só recebe valor no arquivo dela: os outros chamam a função que ela oferece (setSEL). O apps/<app>/web/order.json diz
o que sai e em que ordem: {"app/www/app.js": ["core/constants.js", …], "app/www/styles.css": [...]}. As partes de JavaScript ficam
dentro de uma função só, como sempre foi: cada uma usa as funções das outras, e a ordem só importa para o que roda ao abrir. O que
começa com shared/ é a cópia da parte comum (o shared/manifest.json, em web/parts). Na folha de estilo comum (o common.css), cada
trecho começa com «/* apps: gerencia odisseia */»: só vai para os apps que a linha diz.

Uma página (page.html) recebe cada lista no lugar do {{nome}}: {"page/painel.html": {"template": "page.html", "styles": [...]}}.
O que sai daqui não se edita nem vai para o git. Só a biblioteca padrão do Python."""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOTE = "Feito por tools/join_web.py com as partes de apps/{app}/web (a ordem está no order.json). Não edite aqui."

def order(app):
    """{o que sai: as partes} do app; vazio num app que não tem a tela em partes."""
    try:
        with open(os.path.join(ROOT, "apps", app, "web", "order.json"), encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, NotADirectoryError):
        return {}

def outputs():
    """Os arquivos gerados, a partir da raiz: a conferência dos padrões lê as partes, não estes."""
    return {f"apps/{app}/{out}" for app in sorted(os.listdir(os.path.join(ROOT, "apps"))) for out in order(app)}

def read(app, part):
    with open(os.path.join(ROOT, "apps", app, "web", part), encoding="utf-8", newline="") as f:
        text = f.read().replace("\r\n", "\n")
    if part.endswith(".js"):
        text = re.sub(r'^import \{[^}]*\} from "[^"]*";\n(?:\n(?!import))?|^/\* global [^\n]* \*/\n', "", text, flags=re.M)
        text = re.sub(r"^export (?=const |let |var |class |function |async function )", "", text, flags=re.M)
    if part.endswith(".css"):  # a folha comum: só os trechos deste app
        text = re.sub(r"^/\* apps: ([\w ]+) \*/\n(.*?)(?=^/\* apps: |\Z)", lambda m: m.group(2) if app in m.group(1).split() else "", text, flags=re.M | re.S)
    return text

def join(app, parts):
    text = "".join(read(app, p) for p in parts)
    return f"(() => {{\n'use strict';\n{text}}})();\n" if parts[0].endswith(".js") else text

def build(app):
    for out, parts in order(app).items():
        if isinstance(parts, dict):
            lists = {k: join(app, v) for k, v in parts.items() if k != "template"}
            text = re.sub(r"^(?:/\* )?\{\{(\w+)\}\}(?: \*/)?\n", lambda m: lists.pop(m.group(1)), read(app, parts["template"]), flags=re.M)
            if lists:
                raise SystemExit(f"apps/{app}/web/{parts['template']}: falta o lugar de {', '.join(lists)}")
        else:
            text = f"/* {NOTE.format(app=app)} */\n{join(app, parts)}"
        path = os.path.join(ROOT, "apps", app, out)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

if __name__ == "__main__":
    for name in sys.argv[1:] or sorted(os.listdir(os.path.join(ROOT, "apps"))):
        build(name)
