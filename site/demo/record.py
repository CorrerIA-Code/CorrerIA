"""Grava um app sem prévia própria (o OdisseIA e o CorrerIA) para a demonstração: liga o servidor de verdade com a casa inventada dele, passeia pelas
telas e guarda o que ele respondeu. Uso: python record.py <odisseia|correria> <a pasta do repositório> <a pasta de saída> (pede o playwright).

Na saída: os arquivos da tela, no mesmo caminho em que o servidor os dá, e o gravado.js, com as respostas de api/…; quem responde é o mock-server.js."""
import contextlib
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from urllib.parse import urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
HDR = {"X-Remote-User-Id": "u-ana", "X-Remote-User-Display-Name": "Ana Exemplo"}
# o que cada tela pede ao servidor sem a pessoa tocar em nada; o resto vem do passeio
APPS = {
    "odisseia": {
        "liga": ["dev/run.py"], "porta": "PORTA",
        "rotas": ["estado", "rev", "biblioteca", "precos", "lojas", "assistidos", "graficos", "novidades", "novidades/pessoas", "novidades/versao", "juntos", "ia", "uso", "dados",
                  "conversa", "acesso", "memoria-ia"],
    },
    "correria": {
        "liga": [os.path.join(HERE, "correria_house.py")], "porta": "PORTA",
        "rotas": ["estado", "conversa", "conversas", "dados", "rondas", "rondas/editor", "quadro", "agora", "novidades", "relatorio", "casa/graficos", "acesso", "encomendas", "paginas", "assuntos",
                  "lembrancas", "alexa", "caixas", "mcps", "programar"],
    },
}


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def ask_for(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=HDR), timeout=20) as r:
        return r.status, r.headers.get("Content-Type", ""), r.read()


def stroll(pg, itinerary):
    """Cada passo é um seletor a tocar (o primeiro à vista), uma tecla («=Escape») ou «/», que abre o app de novo; o que não existe na tela é pulado."""
    for step in itinerary:
        if step == "/":
            pg.reload()
            pg.wait_for_timeout(700)
        elif step.startswith("="):
            pg.keyboard.press(step[1:])
        else:
            target = pg.locator(step).locator("visible=true").first
            if not target.count():
                print("  não achei", step)
                continue
            target.click(timeout=4000)
        pg.wait_for_timeout(350)


@contextlib.contextmanager
def running(app, repo):
    """O servidor de verdade do app, com a casa inventada dele: o endereço, enquanto durar o with."""
    a, port = APPS[app], free_port()
    base = f"http://127.0.0.1:{port}/"
    log = tempfile.TemporaryFile()  # noqa: SIM115  num arquivo: um cano cheio pararia o servidor
    p = subprocess.Popen([sys.executable, "-B", "-X", "utf8", *a["liga"]], cwd=repo, env={**os.environ, a["porta"]: str(port)}, stdout=log, stderr=subprocess.STDOUT)
    try:
        for _ in range(240):
            try:
                ask_for(base + "api/estado")
                break
            except OSError:
                if p.poll() is not None:
                    log.seek(0)
                    raise SystemExit(f"{app} não ligou:\n{log.read().decode('utf-8', 'replace')[-1500:]}") from None
                time.sleep(0.25)
        yield base
    finally:
        p.kill()
        p.wait()
        log.close()


def write(app, repo, exit_):
    from playwright.sync_api import sync_playwright
    responses, files = {}, {}
    with running(app, repo) as base:
        def stash(url, status, kind, body):
            u = urlsplit(url)
            route = u.path[1:] + (f"?{u.query}" if u.query else "")
            if route.startswith("api/") and "json" in kind:
                responses[route] = {"status": status, "corpo": json.loads(body)}
            elif status == 200:
                files[u.path[1:] or "index.html"] = body

        for r in APPS[app]["rotas"]:
            try:
                stash(f"{base}api/{r}", *ask_for(f"{base}api/{r}"))
            except OSError as e:
                print(f"  api/{r}: {e}")

        with sync_playwright() as pw:
            nav = pw.chromium.launch()
            for width in (390, 1280):
                pg = nav.new_page(viewport={"width": width, "height": 900}, extra_http_headers=HDR, locale="pt-BR", timezone_id="America/Sao_Paulo")

                seen_items = set()
                pg.on("response", lambda r, v=seen_items: v.add(r.url) if r.request.method == "GET" and r.url.startswith(base) and r.status < 300 else None)
                pg.goto(base, timeout=20000)
                pg.wait_for_timeout(1500)
                with open(os.path.join(HERE, f"tour_{app}.json"), encoding="utf-8") as f:
                    stroll(pg, json.load(f))
                pg.close()
                for u in sorted(seen_items):  # o corpo, pedido de novo: ler o da página no meio do passeio trava o playwright
                    route = u[len(base):]
                    if route not in responses and (route or "index.html") not in files:
                        try:
                            stash(u, *ask_for(u))
                        except OSError as e:
                            print(f"  {route}: {e}")
            nav.close()
    for full_path, body in files.items():
        destination = os.path.join(exit_, *full_path.split("/"))
        os.makedirs(os.path.dirname(destination), exist_ok=True)
        with open(destination, "wb") as f:
            f.write(body)
    with open(os.path.join(exit_, "gravado.js"), "w", encoding="utf-8", newline="\n") as f:
        f.write("window.GRAVADO = " + json.dumps({"em": int(time.time() * 1000), "respostas": responses}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ";\n")
    for name in ("mock-server.js", f"{app}.js"):
        with open(os.path.join(HERE, name), encoding="utf-8") as src, open(os.path.join(exit_, name if name == "mock-server.js" else "house.js"), "w", encoding="utf-8", newline="\n") as f:
            f.write(src.read())
    index = os.path.join(exit_, "index.html")
    with open(index, encoding="utf-8") as f:
        t = f.read()
    where = t.index("<script")
    with open(index, "w", encoding="utf-8", newline="\n") as f:
        f.write(t[:where] + '<script src="gravado.js"></script><script src="mock-server.js"></script><script src="house.js"></script>\n' + t[where:])
    print(f"{app}: {len(responses)} respostas, {len(files)} arquivos")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    write(sys.argv[1], os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3]))
