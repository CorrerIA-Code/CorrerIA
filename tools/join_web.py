#!/usr/bin/env python3
"""Junta as partes da tela dos apps em JavaScript puro, e as folhas de estilo dos cinco em Python, no arquivo que o app serve. A tela que já é em Lit
sai do tools/build_web.mjs (o LIT do tools/build.py): aqui, dela, só o CSS.

  python3 tools/join_web.py [app …]     junta (o tools/build.py chama sozinho)

As partes moram em apps/<app>/web (core, api, helpers, components, screens, styles), uma por assunto. Cada uma diz o que usa das outras
(import) e o que oferece (export), como qualquer módulo; aqui essas linhas saem, porque tudo fica num arquivo só, na ordem de sempre. Uma
variável só recebe valor no arquivo dela: os outros chamam a função que ela oferece (setSEL). O apps/<app>/web/order.json diz
o que sai e em que ordem: {"app/www/app.js": ["core/constants.js", …], "app/www/styles.css": [...]}. As partes de JavaScript ficam
dentro de uma função só, como sempre foi: cada uma usa as funções das outras, e a ordem só importa para o que roda ao abrir. O que
começa com shared/ é a cópia da parte comum (o shared/manifest.json, em web/parts). Na folha de estilo comum (o common.css), cada
trecho começa com «/* apps: gerencia odisseia */»: só vai para os apps que a linha diz.

Uma página (page.html) recebe cada lista no lugar do {{nome}}: {"page/painel.html": {"template": "page.html", "styles": [...]}}. O {{opening}}
é a logo do app, animada, que aparece até a tela abrir: o que é de todos (o shared/opening) com o desenho do app (o opening.html ao lado da
página). Os três em Lit só têm aqui a página: apps/<app>/frontend/order.json.
O que sai daqui não se edita nem vai para o git. Só a biblioteca padrão do Python."""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOTE = "Feito por tools/join_web.py com as partes de apps/{app}/web (a ordem está no order.json). Não edite aqui."

def folder(app):
    """Onde moram as partes da tela: web, ou frontend nos apps em Lit."""
    return next((os.path.join(ROOT, "apps", app, d) for d in ("web", "frontend") if os.path.isfile(os.path.join(ROOT, "apps", app, d, "order.json"))), "")

def order(app):
    """{o que sai: as partes} do app; vazio no que não tem a tela em partes."""
    if not folder(app):
        return {}
    with open(os.path.join(folder(app), "order.json"), encoding="utf-8") as f:
        return json.load(f)

def outputs():
    """Os arquivos gerados, a partir da raiz: a conferência dos padrões lê as partes, não estes."""
    import build  # aqui dentro: o build.py importa este
    return {f"apps/{app}/{out}" for app in sorted(os.listdir(os.path.join(ROOT, "apps"))) for out in order(app)} | {f"apps/{a}/{out}" for a, out in build.LIT.items()}

def read(app, part):
    with open(os.path.join(folder(app), part), encoding="utf-8", newline="") as f:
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

def opening(app):
    """A logo da abertura, pronta para a página: o comum com o do app, sem os comentários."""
    shared = "shared" if os.path.basename(folder(app)) == "web" else "src/shared"
    css, logo = re.fullmatch(r"\s*<style>\n(.*)</style>\s*(<svg.*</svg>)\s*", re.sub(r"<!--.*?-->", "", read(app, "opening.html"), flags=re.S), re.S).groups()
    common = re.sub(r"<!--.*?-->\n", "", read(app, f"{shared}/opening.html"), flags=re.S)
    return common.replace("{{css}}\n", css).replace("{{logo}}", logo)

def build(app):
    for out, parts in order(app).items():
        if isinstance(parts, dict):
            lists = {"opening": opening(app), **{k: join(app, v) for k, v in parts.items() if k != "template"}}
            text = re.sub(r"^(?:/\* )?\{\{(\w+)\}\}(?: \*/)?\n", lambda m: lists.pop(m.group(1)), read(app, parts["template"]), flags=re.M)
            if lists:
                raise SystemExit(f"{parts['template']} do {app}: falta o lugar de {', '.join(lists)}")
        else:
            text = f"/* {NOTE.format(app=app)} */\n{join(app, parts)}"
        path = os.path.join(ROOT, "apps", app, out)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

if __name__ == "__main__":
    for name in sys.argv[1:] or sorted(os.listdir(os.path.join(ROOT, "apps"))):
        build(name)
