"""Monta a demonstração: os 8 apps numa pasta de páginas prontas, sem servidor, com a casa inventada (Ana e Beto).

python build.py <a pasta de saída> [--gravados <pasta>] (depois do tools/build.py)

A mesma pasta serve a página do GitHub, o usuário demo do site do CorrerIA e o modo de demonstração do aplicativo do Android. Nada dela entra no git.
  index.html, android-app.js, shell.js, addresses.js, icons.js, receive-notices.js, site.css a página em volta dos apps (a do site, com D.solta)
  apps/<id>/index.html o app: a prévia dele ou, no OdisseIA e no CorrerIA, o que o record.py gravou. O id é o do tools/modules.py: um site instalado
  antes baixa a demonstração de hoje e procura por ele
--gravados: onde já estão as pastas odisseia e correria do record.py (sem isto, grava agora, e pede o playwright)."""
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(os.path.dirname(SITE), "tools")]
from modules import module_id

APPS = [("correria", "CorrerIA"), ("cronologia", "CronologIA"), ("resolvia", "ResolvIA"), ("memoria", "MemorIA"), ("gerencia", "GerencIA"), ("inventaria", "InventarIA"),
        ("economia", "EconomIA"), ("odisseia", "OdisseIA")]
PREVIEWS = {"resolvia": "resolvia-preview.html", "cronologia": "cronologia-preview.html", "memoria": "memoria-preview.html", "gerencia": "gerencia-previa.html"}
THE_APPS = os.path.join(os.path.dirname(SITE), "apps")
# nada sai destas páginas, nem por engano: só os arquivos ao lado
CSP = "default-src 'self' 'unsafe-inline' data: blob:; connect-src 'self' data: blob:; object-src 'none'; form-action 'none'; base-uri 'self'"
META = f'<meta http-equiv="Content-Security-Policy" content="{CSP}">'
ROOT = "/correria"


def read(full_path):
    with open(full_path, encoding="utf-8") as f:
        return f.read()


def write_txt(full_path, text):
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    with open(full_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def lock_up(page):
    """A CSP logo no começo do <head> e sem as letras do Google (as da família já vêm com o app)."""
    page = re.sub(r"<link[^>]+https://fonts\.(?:googleapis|gstatic)\.com[^>]*>\s*", "", page)
    m = re.search(r"<meta charset=[^>]*>", page, re.I)
    if not m:
        raise SystemExit("Uma prévia sem o <meta charset>.")
    return page[:m.end()] + META + page[m.end():]


def inventaria(repo, destination):
    subprocess.run([sys.executable, "-B", "-X", "utf8", os.path.join(repo, "tools", "build_preview.py"), destination], check=True, stdout=subprocess.DEVNULL)
    web = os.path.join(repo, "app", "web")
    shutil.copytree(os.path.join(web, "fonts"), os.path.join(destination, "fonts"), dirs_exist_ok=True)
    letters = "\n".join(re.findall(r"@font-face \{[^}]*\}", read(os.path.join(web, "style.css"))))
    p = read(os.path.join(destination, "index.html"))
    p = re.sub(r'<div class="pv-note".*?</div>', "", p, count=1, flags=re.S)  # o aviso é o da demonstração inteira
    write_txt(os.path.join(destination, "index.html"), p.replace("<style>", f"<style>\n{letters}\n", 1))


def app(ident, exit_, written):
    destination = os.path.join(exit_, "apps", module_id(ident))
    os.makedirs(destination, exist_ok=True)
    if ident in PREVIEWS:
        shutil.copyfile(os.path.join(THE_APPS, ident, "preview", PREVIEWS[ident]), os.path.join(destination, "index.html"))
    elif ident == "inventaria":
        inventaria(os.path.join(THE_APPS, ident), destination)
    elif ident == "economia":  # a página já abre sozinha com o exemplo dela
        shutil.copytree(os.path.join(THE_APPS, "economia", "app", "www"), destination, dirs_exist_ok=True)
    elif written:
        shutil.copytree(os.path.join(written, ident), destination, dirs_exist_ok=True)
    else:
        import record
        record.write(ident, os.path.join(THE_APPS, ident), destination)
    page = os.path.join(destination, "index.html")
    t = read(page)
    if ident == "resolvia":  # a barra do alto do aplicativo do Home Assistant, que a prévia imita e aqui não existe
        if "topbar:!0" not in t:
            raise SystemExit("A prévia do ResolvIA mudou: não achei a barra do alto.")
        t = t.replace("topbar:!0", "topbar:!1")
    if ident == "economia":  # com o demo e 1234, o endereço do app no site é igual ao do Home Assistant, e ele esperaria o servidor
        in_ha = 'location.pathname.indexOf("/hassio_ingress/") >= 0'
        if in_ha not in t:
            raise SystemExit("A página do EconomIA mudou: não achei onde ela pergunta se está no Home Assistant.")
        t = t.replace(in_ha, "false")
    write_txt(page, lock_up(t))


def around(exit_):
    """A página em volta: a casca do site com o endereço depois do #, para abrir de qualquer pasta."""
    www, version = os.path.join(SITE, "app", "www"), re.search(r'^version:\s*"?([^"\s]+)', read(os.path.join(THE_APPS, "correria", "config.yaml")), re.M).group(1)
    for name in ("android-app.js", "shell.js", "icons.js", "receive-notices.js", "site.css", "icon.svg", "icon-180.png", "icon-192.png"):
        shutil.copyfile(os.path.join(www, name), os.path.join(exit_, name))
    shutil.copyfile(os.path.join(SITE, "app", "lib", "addresses.js"), os.path.join(exit_, "addresses.js"))
    shutil.copytree(os.path.join(www, "fonts"), os.path.join(exit_, "fonts"), dirs_exist_ok=True)
    data = {"apps": [{"id": module_id(i), "nome": n, "tela": f"apps/{module_id(i)}/", "endereco": f"#{ROOT if i == 'correria' else f'{ROOT}/{i}'}"} for i, n in APPS],
             "pessoa": {"id": "u-ana", "nome": "Ana", "admin": True}, "ha": "", "base": "ha", "aparelhos": True, "site": ".", "demo": True, "solta": True}
    top_edge = f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">{META}<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"><meta name="color-scheme" content="light dark">
<title>%s</title><meta name="description" content="O CorrerIA numa demonstração, com pessoas e dados inventados."><link rel="icon" href="icon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="icon-180.png">
<meta name="theme-color" content="#fafafa" media="(prefers-color-scheme: light)"><meta name="theme-color" content="#111111" media="(prefers-color-scheme: dark)"><link rel="stylesheet" href="site.css?v={version}">"""
    write_txt(os.path.join(exit_, "index.html"), top_edge % "Demonstração do CorrerIA" + f"""
<script type="application/json" id="dados">{json.dumps(data, ensure_ascii=False).replace("<", chr(92) + "u003c")}</script></head>
<body class="casca"><home-assistant></home-assistant><script type="module" src="shell.js?v={version}"></script></body></html>
""")
    write_txt(os.path.join(exit_, "sobre.html"), top_edge % "Sobre a demonstração" + """</head>
<body><main class="caixa"><h1>Demonstração</h1>
<p>Todos os módulos, com pessoas e dados inventados. Pode tocar em tudo: nada é guardado e nada sai desta página. O que você muda some ao recarregar.</p>
<p>A Conversa do CorrerIA responde só a alguns exemplos. A câmera, os avisos no celular e as contas de fora não funcionam aqui.</p>
<a class="btn pri" href="./">Abrir a demonstração</a></main></body></html>
""")


def build(exit_, written=""):
    os.makedirs(exit_, exist_ok=True)
    around(exit_)
    for ident, _name in APPS:
        app(ident, exit_, written)
    total = sum(os.path.getsize(os.path.join(d, a)) for d, _s, file_list in os.walk(exit_) for a in file_list)
    print(f"demonstração: {len(APPS)} módulos, {total / 1e6:.1f} MB")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    rest = sys.argv[1:]
    ready_items = rest[rest.index("--gravados") + 1] if "--gravados" in rest else ""
    build(os.path.abspath(rest[0]), os.path.abspath(ready_items) if ready_items else "")
