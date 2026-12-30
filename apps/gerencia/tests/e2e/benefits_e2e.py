"""Benefícios lidos pela IA com o servidor de verdade (tema escuro e claro, celular e computador): a página dos
benefícios de um cartão inventado (servida aqui mesmo) lida pela IA simulada, a conferência (a anuidade fica de fora),
o cadastro ligado à conta e ao cartão, a lista com Cadastrar e Ler com IA lado a lado e do mesmo tamanho, e nada
passando da largura. Banco, cartão e pessoas inventados."""
import json
import sys
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from _checks import is_equal, has, yes, state, go_to_more, photo

SP = sys.argv[1]
B = "http://localhost:8099/"
errors = []
PAGE = """<html><head><title>Cartão Coral Black</title></head><body><h1>Benefícios do cartão Coral Black</h1><ul>
<li>6 acessos à sala VIP por ano, com 1 acompanhante</li><li>US$ 100 em créditos de uso por mês no app parceiro</li>
<li>Seguro viagem internacional para toda a família</li><li>Anuidade de R$ 1.200,00</li>
<li>Anuidade grátis com R$ 50 mil investidos</li></ul></body></html>""".encode()


class Page(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(PAGE)))
        self.end_headers()
        self.wfile.write(PAGE)


srv = ThreadingHTTPServer(("127.0.0.1", 0), Page)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_address[1]}/coral-black"


def req(p, c=None, m="GET"):
    r = urllib.request.Request(B + p, data=json.dumps(c).encode() if c is not None else None, method=m, headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(r).read())


# um banco inventado com a conta da Ana e o cartão Black
d = req("api/state")
d["bancos"] = [{"id": "b-coral", "nome": "Banco Coral", "cor": "#FF7A59", "contas": [
    {"id": "k-ana", "pessoa": "Ana", "cartao": True, "cartao_nivel": "Black", "fechamento": 5, "vencimento": 12}]}]
req("api/state", d, "PUT")

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, color_scheme="dark")
    pg.set_default_timeout(8000)
    pg.on("pageerror", lambda e: errors.append("PAGEERROR " + str(e)))
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    pg.goto(B)
    pg.wait_for_timeout(600)
    go_to_more(pg, "beneficios")
    # A leitura com IA nos quadrinhos do alto do Novo benefício, e o Explicar com IA embaixo. Nenhum botão de novo nos cartões; o Adicionar abre a
    # escolha
    is_equal(pg.evaluate("[...document.querySelectorAll('#beneficios > .btn, #ben-cartoes > .btn, #metas > .btn')].map(b => b.textContent.trim())"),
          [], "sem o Novo benefício e o Nova oportunidade nos cartões")
    def new_item(which):
        pg.click('[data-a="novo"]:visible')
        pg.wait_for_selector(f'#sheets [data-a="{which}"]')
        is_equal(pg.evaluate("[...document.querySelectorAll('#sheets .op-t b')].map(b => b.textContent)"), ["Benefício", "Oportunidade"], "o Adicionar: Benefício ou Oportunidade")
        pg.click(f'#sheets [data-a="{which}"]')

    new_item("ben-novo")
    pg.wait_for_selector('#sheets .imp-field')
    order = pg.evaluate("[...document.querySelectorAll('#sheets .dialog-body > *')].map(c => c.querySelector('#fben-nome') ? 'nome' : c.matches('.imp-field') ? 'ia' : c.matches('.benefit-explain') ? 'explicar' : '').filter(Boolean)")
    is_equal(order, ["nome", "ia", "explicar"], "o Nome em primeiro, a leitura depois dele, o Explicar no fim")
    pg.screenshot(path=f"{SP}/shots/ben-novo-escuro.png")
    pg.click('[data-a="origem-modo"][data-v="conta"]')  # Nenhum, Conta ou Fixo; depois a conta
    pg.click('[data-a="fben-origem"][data-v="conta:k-ana"]')
    pg.click('#sheets .imp-tile[data-ini="texto"]')
    pg.wait_for_selector("#bler-txt")
    is_equal(pg.inner_text("#sheets .dialog-header h2").strip(), "Colar mensagem", "o Colar mensagem por cima do Novo benefício")
    pg.fill("#bler-txt", URL)
    pg.locator("#bler-txt").dispatch_event("input")
    pg.screenshot(path=f"{SP}/shots/ben-ler-escuro.png")
    pg.click('#sheets [data-a="bler-ler"]')
    pg.wait_for_selector("#sheets .bler-it", timeout=15000)
    items = pg.evaluate("[...document.querySelectorAll('#sheets .bler-it')].map(b => b.innerText.replace(/\\s+/g, ' ').trim())")
    is_equal(items, ["Sala VIP 6 por ano · com 1 acompanhante", "Créditos de uso US$ 100 por mês", "Seguro viagem Vantagem", "Sem anuidade Investindo R$ 50 mil"],
          "a página lida pela IA: a anuidade fica de fora; a anuidade grátis com R$ 50 mil investidos vem em Oportunidades (1.54)")
    has(pg.inner_text("#sheets .bler-sec"), "Oportunidades", "as oportunidades embaixo dos benefícios")
    has(pg.inner_text("#sheets .da-intro"), "De Banco Coral · Ana · Black.", "de onde vêm")
    pg.screenshot(path=f"{SP}/shots/ben-conferir-escuro.png")
    pg.click('#sheets [data-a="bler-salvar"]')
    pg.wait_for_timeout(800)
    is_equal(pg.locator("#sheets .page-sheet").count(), 0, "cadastrou: fecha também o Novo benefício")
    bs = state(pg)["beneficios"]
    is_equal([(x["nome"], x["origem"], x["tipo"], x.get("total"), x.get("moeda"), x["renova"]) for x in bs],
          [("Sala VIP", "conta:k-ana", "contagem", 6, None, "ano"), ("Créditos de uso", "conta:k-ana", "saldo", 100, "USD", "mes"),
           ("Seguro viagem", "conta:k-ana", "vantagem", None, None, "nunca")], "os três cadastrados no servidor, ligados ao cartão")
    is_equal(pg.locator(".more-panel .benefit-group .benefit-row").count(), 3, "a lista com os três (1.161.0: os do cartão, no Benefícios de Cartões)")
    photo(pg, ".more-panel", f"{SP}/shots/ben-lista-escuro.png")
    mt = state(pg)["metas"]
    is_equal([(x["tipo"], x["origem"], x["valor"], x["ganha"]) for x in mt], [("investido", "conta:k-ana", 50000, "Sem anuidade")], "a oportunidade, no servidor")
    is_equal(pg.evaluate("[...document.querySelectorAll('#metas .benefit-row')].map(r => r.innerText.replace(/\\s+/g, ' ').trim())"),
          ["Sem anuidade Banco Coral · Ana · Black · com R$ 50 mil investidos faltam R$ 50 mil tem R$ 0"], "Oportunidades: quanto falta")
    photo(pg, "#metas", f"{SP}/shots/ben-oportunidades-escuro.png")
    new_item("meta-nova")
    pg.wait_for_selector('#sheets .imp-field')
    is_equal(pg.evaluate("document.querySelector('#sheets .dialog-body > .form-field + .form-field').matches('.imp-field')"), True, "a Nova oportunidade com a leitura logo depois do O que ganha")
    pg.screenshot(path=f"{SP}/shots/ben-nova-oportunidade-escuro.png")
    pg.click('#sheets .dialog-header [data-a="fechar"]')
    pg.wait_for_timeout(300)
    usage = req("api/ia/uso")
    has(json.dumps(usage, ensure_ascii=False), "beneficios", "conta no Uso da IA")
    pg.close()

    for name, vp, schema in (("claro-320", {"width": 320, "height": 800}, "light"), ("computador", {"width": 1280, "height": 900}, "light")):
        pg = b.new_page(viewport=vp, device_scale_factor=2, color_scheme=schema)
        pg.set_default_timeout(8000)
        pg.on("pageerror", lambda e: errors.append("PAGEERROR " + str(e)))
        pg.goto(B)
        pg.wait_for_timeout(500)
        go_to_more(pg, "beneficios")
        width = pg.evaluate("[document.documentElement.scrollWidth, innerWidth]")
        yes(width[0] <= width[1], f"{name}: nada passa da largura", width)
        cuts = pg.evaluate("[...document.querySelectorAll('.more-panel .btn')].filter(b => b.getClientRects().length && b.scrollWidth > b.clientWidth + 1).map(b => b.textContent.trim())")
        is_equal(cuts, [], f"{name}: os botões sem cortar")
        photo(pg, "#beneficios", f"{SP}/shots/ben-lista-{name}.png")
        photo(pg, "#metas", f"{SP}/shots/ben-oportunidades-{name}.png")
        pg.click('[data-a="novo"]:visible')
        pg.screenshot(path=f"{SP}/shots/ben-adicionar-{name}.png")
        pg.click('#sheets [data-a="ben-novo"]')
        pg.wait_for_selector('#sheets .imp-field')
        cuts = pg.evaluate("[...document.querySelectorAll('#sheets .imp-tile')].filter(b => b.scrollWidth > b.clientWidth + 1).map(b => b.textContent.trim())")
        is_equal(cuts, [], f"{name}: os quadrinhos sem cortar")
        pg.screenshot(path=f"{SP}/shots/ben-novo-{name}.png")
        pg.click('[data-a="origem-modo"][data-v="conta"]')
        pg.click('[data-a="fben-origem"][data-v="conta:k-ana"]')
        pg.click('#sheets .imp-tile[data-ini="texto"]')
        pg.wait_for_selector("#bler-txt")
        pg.fill("#bler-txt", "6 acessos à sala VIP por ano\nFrete grátis")
        pg.locator("#bler-txt").dispatch_event("input")
        pg.click('#sheets [data-a="bler-ler"]')
        pg.wait_for_selector("#sheets .bler-it", timeout=15000)
        width = pg.evaluate("[document.documentElement.scrollWidth, innerWidth]")
        yes(width[0] <= width[1], f"{name}: a conferência cabe", width)
        is_equal(pg.evaluate("[...document.querySelectorAll('#sheets .bler-it')].map(b => [b.getAttribute('aria-checked'), (b.querySelector('em') || {}).textContent || ''])"),
              [["false", "já cadastrado"], ["true", ""]], f"{name}: o que já está cadastrado vem desmarcado")
        pg.screenshot(path=f"{SP}/shots/ben-conferir-{name}.png")
        pg.close()
    print("ERROS", errors)
    b.close()
srv.shutdown()
