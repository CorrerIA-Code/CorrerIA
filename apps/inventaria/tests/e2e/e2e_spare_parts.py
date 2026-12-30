"""IN-V02 («Qual refil, qual filtro, qual saco»): a chave nas Opções (desligada, some de tudo) e, na ficha de um item da casa, O que ele usa: sem a
marca e o modelo, o que falta e o campo; Procurar traz as peças com o código, o tempo e a página, e cada uma só fica guardada com o toque; o
carrinho põe na lista de compras com o código no nome; a Nova peça à mão (o Outro livre), a Editar peça, o Apagar e o Desfazer; a busca acha pelo
código. O CorrerIA e o EconomIA são de mentira e a casa é inventada."""
import json
import os
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "integration"))
from test_economia import KEY, FakeEconomia  # noqa: E402  o mesmo EconomIA de mentira dos testes do servidor

from e2e_lib import CONTRAST, OVERFLOW, SIZES, FakeHA, main  # noqa: E402

SIZES.setdefault("cel390", (390, 844, True))
CUTOFFS = "es => es.filter(e => e.offsetWidth && e.scrollWidth > e.clientWidth + 1).map(e => e.textContent.trim())"
SITE = "https://www.marcax.example/pecas/f123"
SPARE_PARTS = [{"nome": "Filtro de água", "codigo": "F123", "dias": 182, "url": SITE}, {"nome": "Lâmpada interna", "codigo": "LMP-0456-BR", "dias": 0, "url": "https://loja.example/p/lampada"},
         {"nome": "Inventada", "codigo": "X1", "dias": 30, "url": "https://nao-veio.example/x"}]
# os botões da peça: do tamanho dos de linha do app (40 px, 36 no computador) e sem sair da ficha
BUTTONS = """() => [...document.querySelectorAll('dialog.sheet .item-used-by button')].filter((b) => b.offsetWidth).map((b) => { const q = b.getBoundingClientRect(), c = b.closest('.item-used-by').getBoundingClientRect();
  return [b.textContent.trim().slice(0, 30), Math.round(q.height), q.left >= c.left - 1 && q.right <= c.right + 1]; })"""


class Central(BaseHTTPRequestHandler):
    requests, spare_parts, waits, error = [], SPARE_PARTS, 0, ""

    def log_message(self, *a):
        pass

    def do_POST(self):
        k = type(self)
        k.requests.append(json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}"))
        time.sleep(k.waits)
        st, d = (429, {"erro": k.error}) if k.error else (200, {"texto": "", "dados": {"pecas": k.spare_parts}, "modelo": "m",
                                                              "fontes": [{"titulo": "marcax.example", "url": SITE}, {"titulo": "Loja", "url": "https://loja.example/p/lampada"}]})
        datum = json.dumps(d).encode()
        self.send_response(st)
        self.send_header("Content-Length", str(len(datum)))
        self.end_headers()
        self.wfile.write(datum)


def is_online(class_name):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), class_name)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


async def body(r, p):
    folder = tempfile.mkdtemp(prefix="inv-pecas-")
    cen, url = is_online(Central)
    echo, eurl = is_online(FakeEconomia)
    FakeEconomia.names, FakeEconomia.all_at_once = set(), True
    central, file = os.path.join(folder, "central.json"), os.path.join(folder, "integracao.json")
    with open(central, "w", encoding="utf-8") as f:
        json.dump({"versao": 1, "url": url, "ip_url": None, "buscar": {"modelo": "gemini-2.5-flash", "rota": "/api/central/buscar"}}, f)
    with open(file, "w", encoding="utf-8") as f:
        json.dump({"app": "economia", "nome": "EconomIA", "versao": "1.153.6", "url": eurl, "ip_url": None, "chave": KEY, "compras": "/api/integracao/compras"}, f)
    r.start(search=False, ha=FakeHA(), env={"INV_CENTRAL": central, "INV_ECONOMIA": file})
    r.api("PUT", "/api/settings", {"correria": True, "bens": True, "consumiveis": True})
    r.api("POST", "api/rooms", {"kind": "consumiveis"})
    freezes = r.api("POST", "/api/items", {"room": "cozinha", "name": "Geladeira Marca X", "cat": "utilidades", "brand": "Marca X", "model": "AB123", "value": 3000})["item"]
    vase = r.api("POST", "/api/items", {"room": "sala", "name": "Aspirador de exemplo", "cat": "utilidades", "brand": "Marca Y"})["item"]
    cream = r.api("POST", "/api/items", {"room": "consumiveis", "name": "Creme de mãos", "dur": 180})["item"]
    b = await r.browser(p)

    def spare_parts(iid=freezes["id"]):
        return next(i for i in r.data()["items"] if i["id"] == iid).get("pecas") or []

    # -- a chave: desligada, nada na ficha; ligada, o campo dobrado
    ctx, pg = await r.page(b, "cel390", "dark", accent="laranja")
    await r.open(pg, f"#/i/{freezes['id']}", ".ihead")
    r.eq(await pg.locator(".item-used-by").count(), 0, "desligada: nada na ficha")
    await r.open(pg, "#/mais/opcoes", "#p-pecas")
    r.check(not await pg.locator("#p-pecas input").is_checked(), "a chave vem desligada")
    await pg.locator("#p-pecas").scroll_into_view_if_needed()
    await pg.locator("#p-pecas .switch").click()
    await pg.locator("#toasts .toast").first.wait_for(timeout=8000)
    r.eq(r.data()["settings"]["pecas"], True, "ligada")
    r.check(await pg.evaluate(OVERFLOW), "as Opções cabem")
    await r.shot(pg, "chave-cel390-dark")
    await r.open(pg, f"#/i/{freezes['id']}", ".item-used-by")
    fold = pg.locator('.item-used-by [data-act="usa-dobra"]')
    r.eq((await fold.get_attribute("aria-expanded"), await fold.locator("small").inner_text(), await pg.locator('.item-used-by [data-act="usa-procurar"]').count()), ("false", "Nada guardado", 0),
         "o campo começa dobrado")

    # -- sem o modelo: o que falta e o campo; num bem ou num consumível, nada
    await r.open(pg, f"#/i/{cream['id']}", ".ihead")
    r.eq(await pg.locator(".item-used-by").count(), 0, "num consumível, nada")
    await r.open(pg, f"#/i/{vase['id']}", ".item-used-by")
    await pg.click('.item-used-by [data-act="usa-dobra"]')
    r.check(await pg.locator(".item-used-by").get_by_text("Para procurar, falta o modelo.").is_visible(), "diz o que falta")
    await r.shot(pg, "falta-cel390-dark")
    await pg.click('.item-used-by [data-act="usa-marca"]')
    field = pg.locator('dialog[open] input[name="model"]').last
    await field.wait_for(timeout=8000)
    r.check(await field.is_visible(), "o botão leva aos campos Marca e Modelo")
    await r.shot(pg, "marca-cel390-dark")
    await ctx.close()

    # -- procurar, conferir, guardar e a lista de compras: em cada tamanho
    for size, theme_name in (("cel390", "dark"), ("cel390", "light"), ("estreito", "light"), ("pc", "light"), ("pc", "dark")):
        tag = f"[{size} {theme_name}]"
        ctx, pg = await r.page(b, size, theme_name, accent="laranja", init="try{localStorage.setItem('inv:usa-aberto','true')}catch(e){}")
        await r.open(pg, f"#/i/{freezes['id']}", ".item-used-by")
        await pg.locator(".item-used-by").scroll_into_view_if_needed()
        n = len(Central.requests)
        Central.waits = 0.5
        await pg.click('.item-used-by [data-act="usa-procurar"]')
        if not n:  # as outras vezes, a resposta já está guardada (30 dias)
            await pg.locator(".item-used-by").get_by_text("Procurando as peças").wait_for(timeout=8000)
        await pg.locator(".item-used-by .uses-finding li").first.wait_for(timeout=8000)
        Central.waits = 0
        if not n:
            r.eq([x in json.dumps(Central.requests[-1], ensure_ascii=False) for x in ("Marca X", "AB123", "Geladeira", "3000", "Davi")], [True, True, False, False, False],
                 f"{tag} só a marca, o modelo e a categoria saem")
        r.eq(await pg.locator(".item-used-by .uses-finding li b").all_inner_texts(), ["Filtro de água", "Lâmpada interna"], f"{tag} a peça de uma página que não veio na pesquisa não aparece")
        r.eq(await pg.locator(".item-used-by .uses-finding li").first.locator(".ttx > span").all_inner_texts(), ["F123 · troca a cada 6 meses", "marcax.example"], f"{tag} o código, o tempo e o site")
        r.eq(await pg.locator(".item-used-by").get_by_text("Compare o código com o da peça velha").count(), 1, f"{tag} comparar com a peça velha, uma vez")
        r.eq(spare_parts(), [], f"{tag} nada fica guardado sozinho")
        r.check(await pg.evaluate(OVERFLOW), f"{tag} cabe")
        r.eq(await pg.locator(".item-used-by b, .item-used-by .ttx span, .item-used-by .btn").evaluate_all(CUTOFFS), [], f"{tag} nada cortado")
        await pg.locator(".item-used-by .uses-finding").scroll_into_view_if_needed()
        await r.shot(pg, f"achadas-{size}-{theme_name}")
        await pg.locator('.item-used-by [data-act="usa-guardar"]').first.click()
        t = pg.locator(".toast", has_text="Filtro de água: guardada na ficha").first
        await t.wait_for(timeout=8000)
        r.eq([(x["codigo"], x["cada"], x["url"]) for x in spare_parts()], [("F123", 180, SITE)], f"{tag} só a do toque")
        r.eq(await pg.locator(".item-used-by .uses-finding .pill").all_inner_texts(), ["Guardada"], f"{tag} a guardada diz que está")
        r.eq(await pg.locator('.item-used-by [data-act="usa-dobra"] small').inner_text(), "1 peça", f"{tag} o título conta")

        # o carrinho: põe com o código no nome, e tira
        cart = pg.locator('.item-used-by [data-act="linha-compra"]').first
        await cart.click()
        await pg.locator('.item-used-by [data-act="linha-compra"][aria-pressed="true"]').wait_for(timeout=8000)
        r.eq(FakeEconomia.names, {"Filtro de água F123"}, f"{tag} o nome na lista leva o código")
        r.eq([x for x in await pg.evaluate(BUTTONS) if x[1] < 36 or not x[2]], [], f"{tag} os botões do tamanho do dedo, dentro da ficha")
        ct = await pg.evaluate(CONTRAST, [".item-used-by .uses-l b", ".item-used-by .uses-l .ttx span", ".item-used-by .uses-finding .help", ".item-used-by .uses-h small"])
        r.check(all(x and x >= 4.5 for x in ct), f"{tag} se lê ({ct})")
        await pg.locator(".item-used-by").scroll_into_view_if_needed()
        await r.shot(pg, f"guardada-{size}-{theme_name}")
        await pg.locator('.item-used-by [data-act="linha-compra"]').first.click()
        await pg.locator('.item-used-by [data-act="linha-compra"][aria-pressed="false"]').wait_for(timeout=8000)
        r.eq(FakeEconomia.names, set(), f"{tag} o mesmo botão tira")

        # a janela à mão, com o Outro livre
        await pg.click('.item-used-by [data-act="usa-nova"]')
        dlg = pg.locator("dialog[open]", has=pg.locator("[data-peca]"))
        await dlg.wait_for(timeout=8000)
        await dlg.locator("[data-ok]").click()
        r.eq(await dlg.locator("[data-err]").inner_text(), "Escreva o que é a peça.", f"{tag} sem o nome")
        await dlg.locator("#part-name").fill("Borracha da porta")
        await dlg.locator('label.chip:has(input[value="outro"])').click()
        await dlg.locator("#part-n").fill("99")
        await dlg.locator("#part-u").select_option("365")
        await dlg.locator("[data-ok]").click()
        r.eq(await dlg.locator("[data-err]").inner_text(), "Trocar a cada: até 10 anos.", f"{tag} tempo demais")
        await dlg.locator("#part-n").fill("45")
        await dlg.locator("#part-u").select_option("1")
        r.check(await pg.evaluate(OVERFLOW), f"{tag} a janela cabe")
        r.eq(await dlg.locator(".btn, .chip, label, .lbl").evaluate_all(CUTOFFS), [], f"{tag} a janela sem corte")
        await r.shot(pg, f"nova-{size}-{theme_name}")
        await dlg.locator("[data-ok]").click()
        await pg.locator(".toast", has_text="Borracha da porta: guardada na ficha").first.wait_for(timeout=8000)
        r.eq([(x["nome"], x["codigo"], x["cada"], "url" in x) for x in spare_parts()][1:], [("Borracha da porta", "", 45, False)], f"{tag} à mão, sem página")

        # corrigir, apagar e o Desfazer
        await pg.locator('.item-used-by [data-act="usa-editar"]').nth(1).click()
        await dlg.wait_for(timeout=8000)
        r.eq([await dlg.locator("#part-name").input_value(), await dlg.locator("#part-n").input_value(), await dlg.locator("h2").inner_text()], ["Borracha da porta", "45", "Editar peça"], f"{tag} a Editar abre com o que há")
        # o Apagar é o do app: a lixeira vermelha à esquerda, e o Salvar no resto da linha (o tamanho sem o encolhido da janela que abre)
        foot = await dlg.locator(".dlg-f").evaluate("""f => { const [a, s] = f.children, A = a.getBoundingClientRect(), S = s.getBoundingClientRect(), P = f.getBoundingClientRect(), c = getComputedStyle(f);
            const t = document.createElement('i'); t.style.color = 'var(--danger)'; f.append(t); const cor = getComputedStyle(t).color; t.remove();
            return [a.textContent.trim(), a.getAttribute('aria-label'), getComputedStyle(a).color === cor, a.offsetWidth, a.offsetHeight, A.left < S.left && Math.abs(A.top - S.top) < 1,
                    Math.abs(S.right - (P.right - parseFloat(c.paddingRight))) < 1.5, Math.round(S.left - A.right) <= 16]; }""")
        r.eq(foot, ["", "Apagar", True, 58, 50, True, True, True], f"{tag} o Apagar pequeno e vermelho, e o Salvar no resto")
        await dlg.locator("#part-code").fill("B77")
        await r.shot(pg, f"editar-{size}-{theme_name}")
        await dlg.locator("[data-ok]").click()
        await pg.locator(".toast", has_text="Peça salva").first.wait_for(timeout=8000)
        r.eq([x["codigo"] for x in spare_parts()], ["F123", "B77"], f"{tag} corrigida")
        await pg.locator('.item-used-by [data-act="usa-editar"]').first.click()
        await dlg.locator("[data-tirar]").click()
        t = pg.locator(".toast", has_text="Filtro de água: apagada da ficha").first
        await t.wait_for(timeout=8000)
        r.eq([x["codigo"] for x in spare_parts()], ["B77"], f"{tag} apagada")
        await t.get_by_role("button", name="Desfazer").click()
        await pg.locator(".item-used-by > .uses-l li").nth(1).wait_for(timeout=8000)
        r.eq([x["codigo"] for x in spare_parts()], ["F123", "B77"], f"{tag} o Desfazer devolve")
        await ctx.close()
        r.api("PUT", f"/api/items/{freezes['id']}", {"pecas": []})

    # -- a busca do app acha pelo código; nada achado, o erro e o Adicionar e abrir outro
    ctx, pg = await r.page(b, "cel390", "light", accent="laranja", init="try{localStorage.setItem('inv:usa-aberto','true')}catch(e){}")
    await r.open(pg, f"#/i/{freezes['id']}", ".item-used-by")
    Central.spare_parts = []
    await pg.click('.item-used-by [data-act="usa-procurar"]')
    await pg.locator(".item-used-by .uses-finding li").first.wait_for(timeout=8000)  # a resposta vale 30 dias
    await pg.click('.item-used-by [data-act="usa-procurar"]')
    await pg.locator(".item-used-by .uses-nothing").wait_for(timeout=8000)
    await r.shot(pg, "nada-cel390-light")
    Central.error = "O CorrerIA pediu um tempo."
    await pg.click('.item-used-by [data-act="usa-procurar"]')
    await pg.locator(".item-used-by .formerr").wait_for(timeout=8000)
    await r.shot(pg, "erro-cel390-light")
    Central.error, Central.spare_parts = "", SPARE_PARTS
    await pg.click('.item-used-by [data-act="usa-nova"]')
    dlg = pg.locator("dialog[open]", has=pg.locator("[data-peca]"))
    for name, code_id in (("Filtro de água", "F123"), ("Saco", "S9")):
        await dlg.locator("#part-name").fill(name)
        await dlg.locator("#part-code").fill(code_id)
        await dlg.locator("[data-outro]").click()
        await pg.locator(".toast", has_text=f"{name}: guardada na ficha").first.wait_for(timeout=8000)
        r.eq((await dlg.locator("#part-name").input_value(), await dlg.locator("#part-code").input_value()), ("", ""), f"{name}: os campos limpos")
    r.eq([x["codigo"] for x in spare_parts()], ["F123", "S9"], "Adicionar e abrir outro guarda as duas")
    await dlg.locator("[data-x]").click()
    await dlg.wait_for(state="detached", timeout=5000)
    await r.open(pg, "#/buscar?q=f123", "#view")
    await pg.locator(f'[data-id="{freezes["id"]}"], a[href*="{freezes["id"]}"]').first.wait_for(timeout=8000)
    r.check(True, "a busca acha pelo código da peça")
    r.api("PUT", "/api/settings", {"pecas": False})
    await r.open(pg, f"#/i/{freezes['id']}", ".ihead")
    r.eq((await pg.locator(".item-used-by").count(), len(spare_parts())), (0, 2), "desligada: some da ficha e o guardado fica")
    await ctx.close()
    await b.close()
    for s in (cen, echo):
        s.shutdown()


if __name__ == "__main__":
    main("e2e_spare_parts", body)
