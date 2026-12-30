"""Com o servidor de verdade e um GerencIA de mentira: a chave em Integrações › GerencIA (o motivo num GerencIA antigo), os produtos da nota juntos
por categoria com o total de cada uma, trocar um produto ou todos, o valor que muda junto, o gasto que vira uma compra com uma parte para cada
categoria, o Desfazer que tira todas, a próxima nota que lembra e a resposta que se perdeu. Com a chave desligada, a Categoria única de sempre.
Tudo inventado."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "integration"))
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "app"))
from expense_house import Home, turns_on  # noqa: E402  o mesmo GerencIA de mentira dos testes do servidor
from services.split_receipt import sum_  # noqa: E402

from e2e_lib import SIZES, main  # noqa: E402
from e2e_nfce_real_server import read  # noqa: E402

SIZES.update(c320=(320, 700, True), c390=(390, 844, True), t1280=(1280, 900, False))
PRODUCTS_LIST = [("ARROZ LUME 5KG", "10063021", 1, 29.9), ("CAFE LUME 500G", "09012100", 2, 18.9), ("RACAO PARA CAES ADULTOS LUME SABOR CARNE COM VEGETAIS 10KG", "23091000", 1, 64.0),
            ("PANELA LUME 20CM", "73239300", 1, 30.0), ("PANO DE PRATO LUME", "63029100", 2, 5.1), ("SACOLA PLASTICA", "39232190", 1, 0.1)]
READ = """() => { const d = document.querySelector('dialog[open]'), t = (e) => (e ? e.innerText.replace(/\\s+/g, ' ').trim() : null);
  return { grupos: [...d.querySelectorAll('[data-nfce="sep-grupo"]')].map((b) => [t(b.querySelector('b')), t(b.querySelector('.nm')), t(b.querySelector('.val')), b.getAttribute('aria-expanded')]),
    produtos: [...d.querySelectorAll('[data-nfce="sep-item"]')].map((b) => [t(b.querySelector('b')), t(b.querySelector('.nfce-sep-v'))]), todos: !!d.querySelector('[data-nfce="sep-todos"]'),
    grade: [...d.querySelectorAll('[data-nfce="sep-cat"]')].map((b) => t(b)), marcada: [...d.querySelectorAll('[data-nfce="sep-cat"].on')].map((b) => t(b)),
    foco: (document.activeElement.dataset || {}).nfce || '' }; }"""
MEASURE_JS = """() => { const d = document.querySelector('dialog[open]'), out = [];
  if (d.scrollWidth > d.clientWidth + 1 || document.documentElement.scrollWidth > innerWidth) out.push('sobra para o lado');
  for (const b of d.querySelectorAll('.nfce-sep button, [data-nfce="gasto-desfazer"]')) { const r = b.getBoundingClientRect(); if (r.height < 49.5) out.push([b.innerText, r.height]);
    if (b.scrollWidth > b.clientWidth + 1) out.push([b.innerText, 'cortado']);
    const v = b.querySelector('.val, .nfce-sep-v'), n = b.querySelector('.nb'); if (v && n) { const V = v.getBoundingClientRect(), N = n.getBoundingClientRect(); if (V.left < N.right - 0.5 && V.top < N.bottom - 0.5 && N.top < V.bottom - 0.5) out.push([b.innerText, 'o valor em cima do nome']); } }
  return out; }"""


def xml(key, items=PRODUCTS_LIST, discount=0.0):
    det = "".join(f'<det nItem="{i}"><prod><cProd>{i}</cProd><cEAN>SEM GTIN</cEAN><xProd>{n}</xProd><NCM>{c}</NCM><uCom>UN</uCom><qCom>{q}</qCom><vUnCom>{v}</vUnCom>'
                  f'<vProd>{q * v:.2f}</vProd></prod></det>' for i, (n, c, q, v) in enumerate(items, 1))
    total = sum(q * v for _, _, q, v in items) - discount
    return (f'<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe"><NFe><infNFe Id="NFe{key}"><ide><dhEmi>2026-11-03T10:00:00-03:00</dhEmi><nNF>12345</nNF>'
            f'<mod>65</mod></ide><emit><xNome>Mercado da Praca</xNome></emit>{det}<total><ICMSTot><vNF>{total:.2f}</vNF></ICMSTot></total></infNFe></NFe></nfeProc>')


async def body(r, p):
    folder = tempfile.mkdtemp(prefix="inv-nota-separada-")
    srv, ger, color, publishes = turns_on(folder)
    publishes(partes=None)
    r.start(search=False, env={"INV_GERENCIA": ger, "INV_CHROME_CORRERIA": color})
    r.api("PUT", "/api/settings", {"consumiveis": True, "nfce_ignorar": ["sacola"]})
    r.api("POST", "/api/rooms", {"kind": "consumiveis"})

    def note(n, **more):
        file = os.path.join(folder, f"nota{n}.xml")
        with open(file, "w", encoding="utf-8") as f:
            f.write(xml("422612" + "12345678000190" + f"65002000012345{n}000123456", **more))
        return file

    async def until_the_expense(pg, n, **more):
        await read(pg, note(n, **more))
        await pg.click('dialog[open] [data-nfce="ir-fin"]')
        await pg.wait_for_selector("dialog[open] .nfce-gerencia-form")

    async def plays(pg, sel):
        await pg.locator(f"dialog[open] {sel}").first.click()
        await pg.wait_for_timeout(120)
        return await pg.evaluate(READ)
    dose = lambda cat: f'[data-nfce="sep-grupo"][data-v="{cat}"]'  # noqa: E731
    cat = lambda c: f'[data-nfce="sep-cat"][data-v="{c}"]'  # noqa: E731
    b = await r.browser(p)

    # -- a chave: o motivo num GerencIA de antes e sem o CorrerIA; ligada, vale para a casa
    ctx, pg = await r.page(b, "c390", "dark", without_csp=True)
    row = pg.locator("#p-gerencia li", has=pg.locator("#sep-h"))
    await r.open(pg, "#/mais/integracoes", "#p-gerencia")
    r.eq((await row.locator(".reason").inner_text(), await row.locator("input").count()), ("Atualize o GerencIA.", 0), "um GerencIA de antes: o motivo")
    publishes()
    await pg.reload()
    await row.locator(".reason").wait_for()
    r.eq(await row.locator(".reason").inner_text(), "Ligue antes Usar com o CorrerIA.", "sem o CorrerIA: o motivo")
    r.api("PUT", "/api/settings", {"correria": True})
    await pg.reload()
    await row.locator("input").wait_for(state="attached")
    r.eq((await row.locator("input").is_checked(), await row.locator(".reason").count()), (False, 0), "vem desligada")

    # -- desligada: a Categoria única de sempre, pelo CorrerIA
    await r.on_the_inside(pg, "#/", "#view")
    await until_the_expense(pg, 1)
    r.eq((await pg.locator("dialog[open] #nfce-ger-cat-l").inner_text(), await pg.locator("dialog[open] .nfce-sep").count()), ("Categoria", 0), "desligada: uma categoria só")
    await pg.click('dialog[open] [data-nfce="salvar"]')
    await pg.wait_for_selector("dialog[open] .nfce-alert.ok")
    r.eq(([x for x, _ in Home.requests if x != "/api/central/chrome/estado"], await pg.locator('[data-nfce="gasto-desfazer"]').count()), (["/api/central/gerencia/lancar"], 0), "desligada: como antes, sem o Desfazer")
    await pg.locator('dialog[open] [data-nfce="fechar"]').last.click()

    await r.open(pg, "#/mais/integracoes", "#p-gerencia")
    await row.locator(".switch").click()
    await pg.locator(".toast", has_text="Opção ligada").wait_for()
    r.check(r.data()["settings"]["nota_separada"] is True, "gravada")
    await row.scroll_into_view_if_needed()
    await r.shot(pg, "chave-390")

    # -- ligada: os produtos separados, com o desconto na maior e o ignorado contando
    await r.on_the_inside(pg, "#/", "#view")
    await until_the_expense(pg, 2, discount=5)
    await pg.wait_for_selector("dialog[open] .nfce-sep")
    t = await pg.evaluate(READ)
    r.eq(t["grupos"], [["Pets", "1 produto", "R$ 64", "false"], ["Mercado", "3 produtos, desconto de R$ 5", "R$ 62,80", "false"], ["Casa", "2 produtos", "R$ 40,20", "false"]],
         "as categorias com o total: a sacola, no Nunca controlar, também foi paga")
    r.eq(await pg.locator("dialog[open] #nfce-ger-cat-l").count(), 0, "sem a Categoria única")
    r.eq(await pg.evaluate(MEASURE_JS), [], "390 px: nada cortado nem para o lado")
    await r.shot(pg, "grupos-390-dark")
    t = await plays(pg, dose("c-casa"))
    r.eq((t["produtos"], t["todos"], t["grade"], t["foco"]), ([["Panela Lume 20CM", "R$ 30"], ["Pano de Prato Lume", "R$ 10,20"]], True, [], "sep-grupo"), "aberta: os produtos e o Trocar todos")
    t = await plays(pg, '[data-nfce="sep-item"][data-v="4"]')
    r.eq((t["grade"], t["marcada"]), (["Mercado", "Pets", "Casa", "Farmácia", "Lazer"], ["Casa"]), "um produto: as categorias, sem Investimentos, com a de agora marcada")
    await r.shot(pg, "um-produto-390-dark")
    r.eq(await pg.evaluate(MEASURE_JS), [], "390 px, aberta: nada cortado")
    t = await plays(pg, cat("c-mercado"))
    r.eq(([g[:3] for g in t["grupos"]], t["produtos"]), ([["Mercado", "4 produtos, desconto de R$ 5", "R$ 73"], ["Pets", "1 produto", "R$ 64"], ["Casa", "1 produto", "R$ 30"]], [["Panela Lume 20CM", "R$ 30"]]), "o produto mudou de categoria")
    t = await plays(pg, dose("c-pets"))
    r.eq((len(t["produtos"]), t["todos"], t["marcada"]), (1, False, ["Pets"]), "um produto só: as categorias já aparecem")
    t = await plays(pg, dose("c-pets"))
    r.eq((t["produtos"], t["grade"]), ([], []), "o mesmo toque fecha")
    await plays(pg, dose("c-mercado"))
    t = await plays(pg, '[data-nfce="sep-todos"]')
    r.eq((t["marcada"], t["foco"]), (["Mercado"], "sep-todos"), "Trocar todos")
    await r.shot(pg, "todos-390-dark")
    t = await plays(pg, cat("c-lazer"))
    r.eq(([g[0] for g in t["grupos"]], [g[3] for g in t["grupos"]]), (["Lazer", "Pets", "Casa"], ["false"] * 3), "todos foram, e a categoria nova fica fechada")
    await plays(pg, dose("c-lazer"))
    await plays(pg, '[data-nfce="sep-todos"]')
    await plays(pg, cat("c-mercado"))
    await pg.fill("dialog[open] #nfce-gerencia-val", "180,10")
    t = await pg.evaluate(READ)
    r.eq([g[:3] for g in t["grupos"]], [["Mercado", "4 produtos, mais R$ 8,10", "R$ 86,10"], ["Pets", "1 produto", "R$ 64"], ["Casa", "1 produto", "R$ 30"]], "o valor muda, a maior acompanha")
    rows = [("c-mercado", 29.9), ("c-mercado", 37.8), ("c-pets", 64), ("c-casa", 30), ("c-mercado", 10.2), ("c-mercado", 0.1)]
    for paid in (0.03, 10, 94.01, 300.55):
        await pg.fill("dialog[open] #nfce-gerencia-val", f"{paid:.2f}".replace(".", ","))
        screen = await pg.evaluate("() => [...document.querySelectorAll('dialog[open] [data-nfce=\"sep-grupo\"]')].map((b) => [b.dataset.v, Number(b.querySelector('.val').innerText.replace(/[^0-9,]/g, '').replace(',', '.'))])")
        r.eq({c: v for c, v in screen if v}, {x["categoria"]: x["valor"] for x in sum_(rows, paid)}, f"R$ {paid}: a conta da tela é a do servidor, também com um desconto maior do que a categoria")
    await pg.fill("dialog[open] #nfce-gerencia-val", "167,00")

    # -- lançar: uma compra, três partes
    Home.requests.clear()
    await pg.click('dialog[open] [data-nfce="ger-forma"][data-v="credito"]')
    await pg.click('dialog[open] [data-nfce="ger-parc"][data-v="2"]')
    await pg.click('dialog[open] [data-nfce="salvar"]')
    await pg.wait_for_selector('dialog[open] [data-nfce="gasto-desfazer"]')
    (purchase, was_done), = Home.purchases.items()
    r.eq((was_done["partes"], was_done["valor"], was_done["conta"], was_done["cartao"], was_done["parcelas"], was_done["data"]),
         ([{"categoria": "c-mercado", "valor": 73.0}, {"categoria": "c-pets", "valor": 64.0}, {"categoria": "c-casa", "valor": 30.0}], 167, "k-sol", True, 2, "2026-11-03"), "a compra: a conta da tela é a do servidor")
    r.eq([x for x, _ in Home.requests], ["/api/integracao/nova"], "um pedido só, direto ao GerencIA")
    r.eq(" ".join((await pg.locator("dialog[open] .nfce-alert.ok").nth(1).inner_text()).split()),
         "Gasto lançado no GerencIA: R$ 167,00 · Cartão de crédito (2x). Mercado R$ 73 Pets R$ 64 Casa R$ 30", "o fim diz quanto foi em cada uma")
    r.eq(await pg.evaluate(MEASURE_JS), [], "o fim: nada cortado")
    await r.shot(pg, "feito-390-dark")

    # -- o Desfazer: sem resposta, diz; depois tira todas e volta ao gasto
    Home.mode = "recusa"
    await pg.click('dialog[open] [data-nfce="gasto-desfazer"]')
    await pg.wait_for_selector("dialog[open] .nfce-alert.error")
    r.check(len(Home.purchases) == 1 and await pg.is_enabled('dialog[open] [data-nfce="gasto-desfazer"]'), "não deu: diz e deixa tentar de novo")
    Home.mode = ""
    await pg.click('dialog[open] [data-nfce="gasto-desfazer"]')
    await pg.wait_for_selector("dialog[open] .nfce-gerencia-form")
    t = await pg.evaluate(READ)
    r.eq((Home.purchases, [g[0] for g in t["grupos"]], (await pg.locator('dialog[open] .nfce-footer [data-nfce="salvar"]').inner_text()).strip()), ({}, ["Mercado", "Pets", "Casa"], "Lançar no GerencIA"), "o Desfazer tira todas e volta ao gasto, com as mesmas categorias")
    r.eq(r.api("GET", "/api/data")["notas"][0].get("falta_gasto"), True, "a nota volta às Pendentes")

    # -- a resposta que se perdeu: diz para lançar de novo, e não repete
    Home.mode = "mudo"
    await pg.click('dialog[open] [data-nfce="salvar"]')
    await pg.wait_for_selector("dialog[open] .nfce-alert.error")
    r.eq((await pg.locator("dialog[open] .nfce-alert.error").inner_text()).strip(), "O GerencIA não respondeu a tempo. Lance de novo: o gasto não entra repetido.", "sem resposta")
    Home.mode = ""
    await pg.click('dialog[open] [data-nfce="salvar"]')
    await pg.wait_for_selector('dialog[open] [data-nfce="gasto-desfazer"]')
    r.eq((len(Home.purchases), list(Home.purchases) == [purchase]), (1, False), "de novo: uma compra só, e não a que foi desfeita")

    # -- a próxima nota lembra o que a pessoa escolheu
    await pg.click('dialog[open] [data-nfce="voltar"]')
    await until_the_expense(pg, 3)
    await pg.wait_for_selector("dialog[open] .nfce-sep")
    t = await pg.evaluate(READ)
    r.eq([g[:3] for g in t["grupos"]], [["Mercado", "4 produtos", "R$ 78"], ["Pets", "1 produto", "R$ 64"], ["Casa", "1 produto", "R$ 30"]], "o pano já vem em Mercado")
    await ctx.close()

    # -- os outros tamanhos, claro e escuro
    for n, (size, theme_name) in enumerate((("c390", "light"), ("c320", "light"), ("t1280", "light"), ("t1280", "dark")), 4):
        ctx, pg = await r.page(b, size, theme_name, without_csp=True)
        await r.on_the_inside(pg, "#/", "#view")
        await until_the_expense(pg, n)
        await pg.wait_for_selector("dialog[open] .nfce-sep")
        await plays(pg, dose("c-mercado"))
        await plays(pg, '[data-nfce="sep-item"][data-v="0"]')
        r.eq(await pg.evaluate(MEASURE_JS), [], f"[{size} {theme_name}] nada cortado nem para o lado")
        await pg.locator("dialog[open] .nfce-sep").evaluate("(e) => e.scrollIntoView({ block: 'start' })")
        await r.shot(pg, f"grupos-{size}-{theme_name}")
        await pg.click('dialog[open] [data-nfce="salvar"]')
        await pg.wait_for_selector('dialog[open] [data-nfce="gasto-desfazer"]')
        r.eq(await pg.evaluate(MEASURE_JS), [], f"[{size} {theme_name}] o fim: nada cortado")
        await r.shot(pg, f"feito-{size}-{theme_name}")
        await ctx.close()
    await b.close()
    srv.shutdown()


if __name__ == "__main__":
    main("e2e_split_receipt", body)
