"""Oportunidades de investimento com o servidor de verdade (tema escuro e claro, celular e computador): as taxas do
Tesouro Direto (a tabela de exemplo em fixtures/treasury_invest.csv), o alvo de cada família, a página de ofertas de
um banco cadastrado (inventado, servida aqui mesmo) lida pela IA simulada, o equivalente em CDB da LCA, quanto rende em
destaque, o Conferir agora e, em
Opções, o aviso no celular com o horário, o Testar e quem recebe. Bancos, taxas e pessoas inventados."""
import json
import os
import sys
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, yes, state, spaces, photo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'app'))
from services import calc  # noqa: E402

SP = sys.argv[1]
errors = []
PAGE = """<html><body><h1>Banco Sol: renda fixa</h1><ul>
<li>CDB Banco Sol 125% do CDI, liquidez diária</li><li>LCA Banco Sol 96% do CDI vence em 10/12/2029</li>
<li>Fundo Sol Multimercado 140% do CDI no ano</li></ul></body></html>""".encode()


class Page(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(PAGE)))
        self.end_headers()
        self.wfile.write(PAGE)


# as taxas e as ofertas vêm do servidor em segundo plano: até 30 s (no GitHub, com a bateria toda, 15 s já não bastou)
srv = ThreadingHTTPServer(("127.0.0.1", 0), Page)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_address[1]}/renda-fixa"


def req(full_path, body=None, method="GET"):
    r = urllib.request.Request("http://localhost:8099/" + full_path, data=json.dumps(body).encode() if body is not None else None, method=method,
                               headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(r).read())


def rows(pg, g):
    return pg.evaluate("""g => [...document.querySelectorAll(`#oportunidades .op-grupo[data-grupo="${g}"] .op-row`)].map(r => [
        r.querySelector('.op-t b').textContent, r.querySelector('.op-v b').textContent, r.classList.contains('passa'),
        (r.querySelector('.op-v small') || {}).textContent || ''])""", g)


with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, color_scheme="dark")
    pg.set_default_timeout(8000)
    pg.on("pageerror", lambda e: errors.append("PAGEERROR " + str(e)))
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    pg.goto("http://localhost:8099/")
    pg.wait_for_timeout(600)
    pg.click('#nav [data-a="tab"][data-v="mais"]')
    pg.click('[data-a="mais-tela"][data-v="invest"]')
    pg.wait_for_selector("#oportunidades .op-row", timeout=30000)
    is_equal([x[0] for x in rows(pg, "pre")], ["Tesouro Prefixado 2032", "Tesouro Prefixado 2029"], "Tesouro: os prefixados, do maior para o menor")
    is_equal([x[0] for x in rows(pg, "ipca")], ["Tesouro IPCA+ 2032", "Tesouro IPCA+ 2040"], "Tesouro: Renda+ e Educa+ ficam de fora")
    has(pg.inner_text("#oportunidades .dica-quando"), "Tesouro Direto: taxas de hoje", "a hora das taxas")

    # o alvo do IPCA+ marca o que passou
    pg.fill('[data-op-alvo="op_ipca"]', "7")
    pg.locator('[data-op-alvo="op_ipca"]').dispatch_event("change")
    pg.wait_for_timeout(500)
    is_equal(state(pg)["ajustes"]["op_ipca"], 7, "o alvo fica gravado no servidor")
    is_equal([(x[0], x[2]) for x in rows(pg, "ipca")], [("Tesouro IPCA+ 2032", True), ("Tesouro IPCA+ 2040", False)], "IPCA + 7,04% passou do alvo de 7%")

    # as ofertas vêm dos bancos cadastrados: sem página, o banco vai para a busca na internet (a IA simulada não busca na web, e a linha diz)
    d = req("api/state")
    d["bancos"] = [{"id": "b-sol", "nome": "Banco Sol", "cor": "#FFA23E", "contas": [{"id": "k-sol", "pessoa": "Ana", "cartao": False, "fechamento": 1, "vencimento": 10}]}]
    req("api/state", d, "PUT")
    pg.reload()
    pg.wait_for_function("() => ((document.querySelector('#oportunidades .op-busca') || {}).textContent || '').includes('não busca na internet')", timeout=30000)
    is_equal(pg.inner_text("#oportunidades .op-busca"),
          "Pela busca na internet: Banco Sol. A IA escolhida para pesquisar não busca na internet. Escolha outra em Mais › Configurações › Integrações.", "o banco sem página")
    is_equal(pg.locator("#op-url, #oportunidades .op-pag, #oportunidades .op-sem").count(), 0, "sem lista de páginas para pôr à mão")
    # a página do banco: a IA simulada lê, o fundo fica de fora, a LCA vem com o equivalente em CDB
    pg.click('#oportunidades .op-busca [data-a="banco"]')
    pg.fill("#b-ofertas", URL)
    pg.click('#folhas [data-a="b-salvar"]:not([data-mais])')
    pg.wait_for_function("() => (document.querySelector('#oportunidades .op-bancos') || {}).textContent === 'Ofertas dos seus bancos: Banco Sol (2 ofertas).'", timeout=30000)
    is_equal(state(pg)["bancos"][0].get("ofertas"), URL, "a página gravada no banco")
    pos = rows(pg, "pos")
    is_equal(pos[0][:2], ["CDB Banco Sol", "125% do CDI"], "a melhor do pós-fixado é a oferta da página")
    # o imposto muda com o dia da compra (a LCA de 2027 em diante paga 5%): a conta é a do servidor, com os índices que ele usa hoje
    like = calc.equivalent({"produto": "lca", "indexador": "cdi_pct", "taxa": 96, "vencimento": "2029-12-10"}, state(pg)["indices"])["valor"]
    is_equal([pos[1][0], pos[1][3]], ["LCA Banco Sol", f"como CDB de {like:.1f}%".replace(".0%", "%").replace(".", ",")], "a LCA com o equivalente em CDB")
    yes(100 < like < 125, "e ele passa do que a LCA paga", like)
    yes(all("Fundo" not in x[0] for x in pos), "o fundo não entra (sem FGC)")
    g = pg.evaluate("""(() => { const r = document.querySelector('#oportunidades .op-row'), g = r.querySelector('.op-ganho'), b = g.querySelector('b');
        return [Math.round(g.getBoundingClientRect().width) === Math.round(r.getBoundingClientRect().width), b.textContent, getComputedStyle(b).color, getComputedStyle(g.querySelector('span')).color,
                g.querySelector('span').textContent]; })()""")
    g = spaces(g)
    yes(g[0] and g[1].startswith("+R$ ") and g[2] != g[3] and g[4] == "em 1 ano com R$ 10 mil", "quanto rende em destaque, na largura toda", g)
    photo(pg, "#oportunidades", f"{SP}/shots/op-invest-escuro.png")

    # Conferir agora
    pg.click('#oportunidades [data-a="op-conferir"]')
    pg.wait_for_function("() => !document.querySelector('#oportunidades [data-a=\"op-conferir\"]').disabled", timeout=30000)
    yes(len(rows(pg, "pos")) >= 3, "depois do Conferir agora, as linhas continuam")

    # Opções: o aviso no celular (fora do Home Assistant não há pessoas: a nota diz o porquê)
    pg.click('[data-a="mais-volta"]') if pg.locator('[data-a="mais-volta"]').count() else None
    pg.goto("http://localhost:8099/")
    pg.wait_for_timeout(500)
    pg.click('#nav [data-a="tab"][data-v="mais"]')
    pg.click('[data-a="mais-tela"][data-v="config"]')
    pg.click('[data-a="mais-aba"][data-v="opcoes"]')
    pg.click('#op-oport [data-a="ajuste"][data-k="op_aviso"]')
    pg.wait_for_selector("#op-hora")
    pg.wait_for_timeout(500)
    is_equal(state(pg)["ajustes"]["op_aviso"], True, "o aviso ligado no servidor")
    is_equal(pg.input_value("#op-hora"), "10:00", "o horário começa às 10:00")
    has(pg.inner_text("#op-oport"), "Fora do Home Assistant não dá para avisar no celular.", "fora do Home Assistant, o porquê")
    pg.select_option("#op-hora", "09:30")
    pg.wait_for_timeout(400)
    is_equal(state(pg)["ajustes"]["op_hora"], "09:30", "o horário gravado")
    photo(pg, "#op-oport", f"{SP}/shots/op-opcoes-escuro.png")
    pg.close()

    # tema claro, celular estreito e computador: nada passa da largura
    for name, vp, schema in (("claro-320", {"width": 320, "height": 800}, "light"), ("computador", {"width": 1280, "height": 900}, "light")):
        pg = b.new_page(viewport=vp, device_scale_factor=2, color_scheme=schema)
        pg.set_default_timeout(8000)
        pg.on("pageerror", lambda e: errors.append("PAGEERROR " + str(e)))
        pg.goto("http://localhost:8099/")
        pg.wait_for_timeout(500)
        if pg.locator('#nav [data-a="tab"][data-v="mais"]').is_visible():
            pg.click('#nav [data-a="tab"][data-v="mais"]')
        else:
            pg.click('[data-a="tab"][data-v="mais"] >> visible=true')
        pg.click('[data-a="mais-tela"][data-v="invest"]')
        pg.wait_for_selector("#oportunidades .op-row", timeout=30000)
        width = pg.evaluate("[document.documentElement.scrollWidth, innerWidth]")
        yes(width[0] <= width[1], f"{name}: nada passa da largura", width)
        photo(pg, "#oportunidades", f"{SP}/shots/op-invest-{name}.png")
        pg.close()
    print("ERROS", errors)
    b.close()
srv.shutdown()
