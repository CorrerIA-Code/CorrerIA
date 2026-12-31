"""Refaz as capturas do README (docs/*.png) com o servidor de verdade e o TMDB e o IGDB de mentira dos testes (títulos e
jogos inventados; Ana e Beto). Uso: python3 tools/readme_shots.py (precisa do playwright). Nada sai para a internet."""
import os
import sys
import threading
from http.server import ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import support  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

S = support.S
EXIT = os.path.join(ROOT, "docs")


def home():
    """A mesma casa do dev/run.py."""
    support.clear()
    S.store_key(support.KEY)
    S.store_igdb(support.IGDB_ID, support.IGDB_SECRET)
    S.add({"tipo": "serie", "tmdb": 202, "situacao": "quero"}, "person.ana")
    S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"}, "person.beto")
    S.add({"tipo": "serie", "tmdb": 204, "situacao": "visto"}, "person.ana")
    S.add({"tipo": "filme", "tmdb": 103, "situacao": "visto"}, "")
    S.add({"tipo": "jogo", "igdb": 701, "situacao": "visto"}, "person.beto")
    S.add({"tipo": "jogo", "igdb": 703, "situacao": "quero"}, "person.ana")
    d = S.read()
    for kind, name in (("filme", "Para ver em família"), ("filme", "Clássicos"), ("serie", "Para ver a dois"), ("jogo", "Para jogar junto")):
        S.R.change_categories(d, {"acao": "nova", "tipo": kind, "nome": name})
    S.save_titles(d)
    series = next(t for t in d["titulos"] if t["tmdb"] == 202)
    S.change_title({"acao": "mudar", "id": series["id"], "campos": {"temp": 1, "ep": 3, "categoria": d["categorias"]["serie"][0]["id"]}})
    return series["id"]


def main():
    os.makedirs(EXIT, exist_ok=True)
    series = home()
    srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        pg = nav.new_page(viewport={"width": 390, "height": 844}, color_scheme="dark", device_scale_factor=2,
                          extra_http_headers={"X-Remote-User-Id": "u-ana", "X-Remote-User-Display-Name": "Ana Exemplo"})
        pg.goto(url)
        pg.wait_for_selector("#nav [data-v=agora]")
        pg.wait_for_timeout(800)
        pg.screenshot(path=f"{EXIT}/agora.png")
        pg.click('#nav [data-a="adicionar"]')
        pg.wait_for_selector(".posters .poster")
        pg.wait_for_timeout(800)
        pg.screenshot(path=f"{EXIT}/adicionar.png")
        pg.keyboard.press("Escape")
        pg.wait_for_selector(".page-sheet", state="detached")
        pg.click(f'[data-a="abrir"][data-id="{series}"]')
        pg.wait_for_selector(".page-sheet")
        pg.wait_for_timeout(600)
        pg.screenshot(path=f"{EXIT}/titulo.png")
        pg.keyboard.press("Escape")
        pg.wait_for_selector(".page-sheet", state="detached")
        pg.click("#nav [data-v=vistos]")
        pg.wait_for_timeout(800)
        pg.screenshot(path=f"{EXIT}/concluidos.png")
        nav.close()
    srv.shutdown()
    print("ok")


if __name__ == "__main__":
    main()
