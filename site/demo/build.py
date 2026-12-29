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

AQUI = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(AQUI)
sys.path[:0] = [AQUI, os.path.join(os.path.dirname(SITE), "tools")]
from modules import module_id

APPS = [("correria", "CorrerIA"), ("cronologia", "CronologIA"), ("resolvia", "ResolvIA"), ("memoria", "MemorIA"), ("gerencia", "GerencIA"), ("inventaria", "InventarIA"),
        ("economia", "EconomIA"), ("odisseia", "OdisseIA")]
PREVIAS = {"resolvia": "resolvia-preview.html", "cronologia": "cronologia-preview.html", "memoria": "memoria-preview.html", "gerencia": "gerencia-previa.html"}
OS_APPS = os.path.join(os.path.dirname(SITE), "apps")
# nada sai destas páginas, nem por engano: só os arquivos ao lado
CSP = "default-src 'self' 'unsafe-inline' data: blob:; connect-src 'self' data: blob:; object-src 'none'; form-action 'none'; base-uri 'self'"
META = f'<meta http-equiv="Content-Security-Policy" content="{CSP}">'
RAIZ = "/correria"


def ler(caminho):
    with open(caminho, encoding="utf-8") as f:
        return f.read()


def gravar_txt(caminho, texto):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)


def trancar(pagina):
    """A CSP logo no começo do <head> e sem as letras do Google (as da família já vêm com o app)."""
    pagina = re.sub(r"<link[^>]+https://fonts\.(?:googleapis|gstatic)\.com[^>]*>\s*", "", pagina)
    m = re.search(r"<meta charset=[^>]*>", pagina, re.I)
    if not m:
        raise SystemExit("Uma prévia sem o <meta charset>.")
    return pagina[:m.end()] + META + pagina[m.end():]


def inventaria(repo, destino):
    subprocess.run([sys.executable, "-B", "-X", "utf8", os.path.join(repo, "tools", "build_preview.py"), destino], check=True, stdout=subprocess.DEVNULL)
    web = os.path.join(repo, "app", "web")
    shutil.copytree(os.path.join(web, "fonts"), os.path.join(destino, "fonts"), dirs_exist_ok=True)
    letras = "\n".join(re.findall(r"@font-face \{[^}]*\}", ler(os.path.join(web, "style.css"))))
    p = ler(os.path.join(destino, "index.html"))
    p = re.sub(r'<div class="pv-note".*?</div>', "", p, count=1, flags=re.S)  # o aviso é o da demonstração inteira
    gravar_txt(os.path.join(destino, "index.html"), p.replace("<style>", f"<style>\n{letras}\n", 1))


def app(ident, saida, gravados):
    destino = os.path.join(saida, "apps", module_id(ident))
    os.makedirs(destino, exist_ok=True)
    if ident in PREVIAS:
        shutil.copyfile(os.path.join(OS_APPS, ident, "preview", PREVIAS[ident]), os.path.join(destino, "index.html"))
    elif ident == "inventaria":
        inventaria(os.path.join(OS_APPS, ident), destino)
    elif ident == "economia":  # a página já abre sozinha com o exemplo dela
        shutil.copytree(os.path.join(OS_APPS, "economia", "app", "www"), destino, dirs_exist_ok=True)
    elif gravados:
        shutil.copytree(os.path.join(gravados, ident), destino, dirs_exist_ok=True)
    else:
        import record
        record.gravar(ident, os.path.join(OS_APPS, ident), destino)
    pagina = os.path.join(destino, "index.html")
    t = ler(pagina)
    if ident == "resolvia":  # a barra do alto do aplicativo do Home Assistant, que a prévia imita e aqui não existe
        if "topbar:!0" not in t:
            raise SystemExit("A prévia do ResolvIA mudou: não achei a barra do alto.")
        t = t.replace("topbar:!0", "topbar:!1")
    if ident == "economia":  # com o demo e 1234, o endereço do app no site é igual ao do Home Assistant, e ele esperaria o servidor
        no_ha = 'location.pathname.indexOf("/hassio_ingress/") >= 0'
        if no_ha not in t:
            raise SystemExit("A página do EconomIA mudou: não achei onde ela pergunta se está no Home Assistant.")
        t = t.replace(no_ha, "false")
    gravar_txt(pagina, trancar(t))


def em_volta(saida):
    """A página em volta: a casca do site com o endereço depois do #, para abrir de qualquer pasta."""
    www, versao = os.path.join(SITE, "app", "www"), re.search(r'^version:\s*"?([^"\s]+)', ler(os.path.join(OS_APPS, "correria", "config.yaml")), re.M).group(1)
    for nome in ("android-app.js", "shell.js", "icons.js", "receive-notices.js", "site.css", "icon.svg", "icon-180.png", "icon-192.png"):
        shutil.copyfile(os.path.join(www, nome), os.path.join(saida, nome))
    shutil.copyfile(os.path.join(SITE, "app", "lib", "addresses.js"), os.path.join(saida, "addresses.js"))
    shutil.copytree(os.path.join(www, "fonts"), os.path.join(saida, "fonts"), dirs_exist_ok=True)
    dados = {"apps": [{"id": module_id(i), "nome": n, "tela": f"apps/{module_id(i)}/", "endereco": f"#{RAIZ if i == 'correria' else f'{RAIZ}/{i}'}"} for i, n in APPS],
             "pessoa": {"id": "u-ana", "nome": "Ana", "admin": True}, "ha": "", "base": "ha", "aparelhos": True, "site": ".", "demo": True, "solta": True}
    alto = f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">{META}<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"><meta name="color-scheme" content="light dark">
<title>%s</title><meta name="description" content="O CorrerIA numa demonstração, com pessoas e dados inventados."><link rel="icon" href="icon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="icon-180.png">
<meta name="theme-color" content="#fafafa" media="(prefers-color-scheme: light)"><meta name="theme-color" content="#111111" media="(prefers-color-scheme: dark)"><link rel="stylesheet" href="site.css?v={versao}">"""
    gravar_txt(os.path.join(saida, "index.html"), alto % "Demonstração do CorrerIA" + f"""
<script type="application/json" id="dados">{json.dumps(dados, ensure_ascii=False).replace("<", chr(92) + "u003c")}</script></head>
<body class="casca"><home-assistant></home-assistant><script type="module" src="shell.js?v={versao}"></script></body></html>
""")
    gravar_txt(os.path.join(saida, "sobre.html"), alto % "Sobre a demonstração" + """</head>
<body><main class="caixa"><h1>Demonstração</h1>
<p>Todos os módulos, com pessoas e dados inventados. Pode tocar em tudo: nada é guardado e nada sai desta página. O que você muda some ao recarregar.</p>
<p>A Conversa do CorrerIA responde só a alguns exemplos. A câmera, os avisos no celular e as contas de fora não funcionam aqui.</p>
<a class="btn pri" href="./">Abrir a demonstração</a></main></body></html>
""")


def montar(saida, gravados=""):
    os.makedirs(saida, exist_ok=True)
    em_volta(saida)
    for ident, _nome in APPS:
        app(ident, saida, gravados)
    total = sum(os.path.getsize(os.path.join(d, a)) for d, _s, arqs in os.walk(saida) for a in arqs)
    print(f"demonstração: {len(APPS)} módulos, {total / 1e6:.1f} MB")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    resto = sys.argv[1:]
    prontos = resto[resto.index("--gravados") + 1] if "--gravados" in resto else ""
    montar(os.path.abspath(resto[0]), os.path.abspath(prontos) if prontos else "")
