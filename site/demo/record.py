"""Grava um app sem prévia própria (o OdisseIA e o CorrerIA) para a demonstração: liga o servidor de verdade com a casa inventada dele, passeia pelas
telas e guarda o que ele respondeu. Uso: python record.py <odisseia|correria> <a pasta do repositório> <a pasta de saída> (pede o playwright).

Na saída: os arquivos da tela, no mesmo caminho em que o servidor os dá, e o gravado.js, com as respostas de api/…; quem responde é o mock-server.js."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from urllib.parse import urlsplit

AQUI = os.path.dirname(os.path.abspath(__file__))
CAB = {"X-Remote-User-Id": "u-ana", "X-Remote-User-Display-Name": "Ana Exemplo"}
# o que cada tela pede ao servidor sem a pessoa tocar em nada; o resto vem do passeio
APPS = {
    "odisseia": {
        "liga": ["dev/run.py"], "porta": "PORTA",
        "rotas": ["estado", "rev", "biblioteca", "precos", "lojas", "assistidos", "graficos", "novidades", "novidades/pessoas", "novidades/versao", "juntos", "ia", "uso", "dados",
                  "conversa", "acesso", "memoria-ia"],
    },
    "correria": {
        "liga": [os.path.join(AQUI, "correria_house.py")], "porta": "PORTA",
        "rotas": ["estado", "conversa", "conversas", "dados", "rondas", "rondas/editor", "quadro", "agora", "novidades", "relatorio", "casa/graficos", "acesso", "encomendas", "paginas", "assuntos",
                  "lembrancas", "alexa", "caixas", "mcps", "programar"],
    },
}


def porta_livre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def pedir(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=CAB), timeout=20) as r:
        return r.status, r.headers.get("Content-Type", ""), r.read()


def passear(pg, roteiro):
    """Cada passo é um seletor a tocar (o primeiro à vista), uma tecla («=Escape») ou «/», que abre o app de novo; o que não existe na tela é pulado."""
    for passo in roteiro:
        if passo == "/":
            pg.reload()
            pg.wait_for_timeout(700)
        elif passo.startswith("="):
            pg.keyboard.press(passo[1:])
        else:
            alvo = pg.locator(passo).locator("visible=true").first
            if not alvo.count():
                print("  não achei", passo)
                continue
            alvo.click(timeout=4000)
        pg.wait_for_timeout(350)


def gravar(app, repo, saida):
    from playwright.sync_api import sync_playwright
    a, porta = APPS[app], porta_livre()
    base = f"http://127.0.0.1:{porta}/"
    registro = tempfile.TemporaryFile()  # noqa: SIM115  num arquivo: um cano cheio pararia o servidor
    p = subprocess.Popen([sys.executable, "-B", "-X", "utf8", *a["liga"]], cwd=repo, env={**os.environ, a["porta"]: str(porta)}, stdout=registro, stderr=subprocess.STDOUT)
    respostas, arquivos = {}, {}
    try:
        for _ in range(240):
            try:
                pedir(base + "api/estado")
                break
            except OSError:
                if p.poll() is not None:
                    registro.seek(0)
                    raise SystemExit(f"{app} não ligou:\n{registro.read().decode('utf-8', 'replace')[-1500:]}") from None
                time.sleep(0.25)

        def guardar(url, status, tipo, corpo):
            u = urlsplit(url)
            rota = u.path[1:] + (f"?{u.query}" if u.query else "")
            if rota.startswith("api/") and "json" in tipo:
                respostas[rota] = {"status": status, "corpo": json.loads(corpo)}
            elif status == 200:
                arquivos[u.path[1:] or "index.html"] = corpo

        for r in a["rotas"]:
            try:
                guardar(f"{base}api/{r}", *pedir(f"{base}api/{r}"))
            except OSError as e:
                print(f"  api/{r}: {e}")

        with sync_playwright() as pw:
            nav = pw.chromium.launch()
            for largura in (390, 1280):
                pg = nav.new_page(viewport={"width": largura, "height": 900}, extra_http_headers=CAB, locale="pt-BR", timezone_id="America/Sao_Paulo")

                vistos = set()
                pg.on("response", lambda r, v=vistos: v.add(r.url) if r.request.method == "GET" and r.url.startswith(base) and r.status < 300 else None)
                pg.goto(base, timeout=20000)
                pg.wait_for_timeout(1500)
                with open(os.path.join(AQUI, f"tour_{app}.json"), encoding="utf-8") as f:
                    passear(pg, json.load(f))
                pg.close()
                for u in sorted(vistos):  # o corpo, pedido de novo: ler o da página no meio do passeio trava o playwright
                    rota = u[len(base):]
                    if rota not in respostas and (rota or "index.html") not in arquivos:
                        try:
                            guardar(u, *pedir(u))
                        except OSError as e:
                            print(f"  {rota}: {e}")
            nav.close()
    finally:
        p.kill()
        p.wait()
        registro.close()
    for caminho, corpo in arquivos.items():
        destino = os.path.join(saida, *caminho.split("/"))
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        with open(destino, "wb") as f:
            f.write(corpo)
    with open(os.path.join(saida, "gravado.js"), "w", encoding="utf-8", newline="\n") as f:
        f.write("window.GRAVADO = " + json.dumps({"em": int(time.time() * 1000), "respostas": respostas}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ";\n")
    for nome in ("mock-server.js", f"{app}.js"):
        with open(os.path.join(AQUI, nome), encoding="utf-8") as de, open(os.path.join(saida, nome if nome == "mock-server.js" else "house.js"), "w", encoding="utf-8", newline="\n") as f:
            f.write(de.read())
    indice = os.path.join(saida, "index.html")
    with open(indice, encoding="utf-8") as f:
        t = f.read()
    onde = t.index("<script")
    with open(indice, "w", encoding="utf-8", newline="\n") as f:
        f.write(t[:onde] + '<script src="gravado.js"></script><script src="mock-server.js"></script><script src="house.js"></script>\n' + t[onde:])
    print(f"{app}: {len(respostas)} respostas, {len(arquivos)} arquivos")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    gravar(sys.argv[1], os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3]))
