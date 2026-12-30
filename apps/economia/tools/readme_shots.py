#!/usr/bin/env python3
"""Refaz as imagens do README (docs/inicio.png, lista.png, roteiro.png e ofertas.png).

Abre a página do add-on (app/www/index.html) num servidor local em porta livre, sem o add-on: ela roda com
o exemplo embutido (nenhum dado pessoal). O relógio fica parado no dia do exemplo (18/10, 10h) e o aviso "Exemplo"
some da tela. Celular de 390 x 844 com densidade 2 (PNG de 780 x 1688), tema escuro.

    python3 tools/readme_shots.py           grava em docs/
    python3 tools/readme_shots.py /tmp/x    grava em outra pasta (para conferir antes)

Precisa do Playwright: pip install playwright && python3 -m playwright install chromium
"""
import datetime
import functools
import http.server
import os
import struct
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WWW = os.path.join(ROOT, "app", "www")
SAMPLE_DAY = datetime.datetime(2026, 10, 18, 10, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=-3)))
WIDTH, HEIGHT, DENSITY = 390, 844, 2


class Page(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def calm_down(pg):
    """Espera as animações (o cupom saindo da impressora, a troca de tela) terminarem. A barra do alto, que anda com a
    rolagem (outra linha do tempo), não termina nunca: fica de fora."""
    pg.wait_for_function("document.getAnimations().every(a => a.playState !== 'running' || a.timeline !== document.timeline"
                         " || (a.effect && a.effect.getTiming().iterations === Infinity))", timeout=15000)
    pg.wait_for_timeout(300)


def scroll_until(pg, selector, leeway=12):
    y = pg.locator(selector).first.evaluate("e => e.getBoundingClientRect().top + scrollY")
    pg.evaluate("y => scrollTo(0, y)", max(0, y - leeway))
    calm_down(pg)


def png_size(full_path):
    with open(full_path, "rb") as f:
        hdr = f.read(24)
    return struct.unpack(">II", hdr[16:24])


def main():
    exit_ = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(ROOT, "docs")
    os.makedirs(exit_, exist_ok=True)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Page, directory=WWW))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/index.html"
    errors = []
    with sync_playwright() as p:
        nav = p.chromium.launch()
        ctx = nav.new_context(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=DENSITY,
                              color_scheme="dark", has_touch=True, locale="pt-BR", timezone_id="America/Sao_Paulo")
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.clock.set_fixed_time(SAMPLE_DAY)
        pg.goto(url)
        pg.wait_for_selector("#wish > li")  # a lista do exemplo na tela
        pg.add_style_tag(content="#banner{display:none!important}")
        calm_down(pg)

        def photo(name):
            full_path = os.path.join(exit_, name + ".png")
            pg.screenshot(path=full_path)
            if png_size(full_path) != (WIDTH * DENSITY, HEIGHT * DENSITY):
                errors.append(f"{name}.png com tamanho {png_size(full_path)}")
            print("ok", full_path)

        # Minha lista, no alto: o cupom de economia e as oportunidades
        photo("inicio")
        # um item da lista: a melhor compra, os outros preços com o ✓ e as ações
        lyso = pg.locator("#wish > li", has_text="Desinfetante lavanda").first
        lyso.wait_for()
        scroll_until(pg, "#wish > li:has-text('Desinfetante lavanda')")
        photo("lista")
        # Roteiro: paradas, total e o que comprar em cada loja
        pg.click(".tabbar [data-view=roteiro]")
        calm_down(pg)
        scroll_until(pg, "#v-roteiro .sec-meta", leeway=8)
        photo("roteiro")
        # Ofertas dos mercados perto de casa
        pg.click(".tabbar [data-view=ofertas]")
        calm_down(pg)
        pg.locator("#cats button", has_text="Mercados").click()
        calm_down(pg)
        scroll_until(pg, "#v-ofertas .panel:has(#h-ofertas)")
        photo("ofertas")
        nav.close()
    srv.shutdown()
    if errors:
        raise SystemExit("Erros na página: " + "; ".join(errors))


if __name__ == "__main__":
    main()
