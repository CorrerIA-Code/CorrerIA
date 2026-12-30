"""O Relatório para o seguro. No Filtros do Relatório, o Tipo (Completo ou Para o seguro) e o A partir de (três valores e o Outro); cada item com a
foto, o valor e o que se sabe da compra, do mais caro para o mais barato, o total e as notas em imagem; o aviso de quem está sem foto ou sem nota,
que leva ao Falta; o Baixar PDF, com as notas preparadas uma vez só, igual à tela. 320, 390, 820, 1000 e 1280 px, claro e escuro. Casa, lojas e
notas inventadas."""
import ast
import asyncio
import json
import os
import re
import tempfile
import zlib

from e2e_lib import CONTRAST, OVERFLOW, SIZES, TESTS, main

SIZES.update(c390=(390, 844, True), t1000=(1000, 800, False))
PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF"
RAW = {"Content-Type": "application/octet-stream"}
INSURANCE = "try { localStorage.setItem('inv:reportTipo', '\"seguro\"'); localStorage.setItem('inv:rep-filtros-fechado', 'false'); } catch (e) {}"  # um aparelho em que a pessoa já o escolheu
# cada item do relatório, como a pessoa lê
ITEMS = """() => [...document.querySelectorAll('.rsg')].map((l) => { const t = (s) => (l.querySelector(s) || { textContent: '' }).textContent.trim().replace(/\\u00a0/g, ' ');
  return { nome: t('.rsg-h b'), onde: t('.rsg-h p'), era: t('.rsg-v small'), valor: t('.rsg-v').replace(t('.rsg-v small'), ''), foto: !!l.querySelector('.rsg-ft img'), ilustra: t('.rsg-il'),
    pares: [...l.querySelectorAll('.rsg-d > div')].map((d) => [d.querySelector('dt').textContent, d.querySelector('dd').textContent]) }; })"""
# as escolhas do Filtros: [o título, [os botões], o marcado]
CHOICES = """() => [...document.querySelectorAll('.rep-tools .field')].map((f) => [f.querySelector('.lbl').textContent.trim(), [...f.querySelectorAll('.chip')].map((b) => b.textContent.trim().replace(/\\u00a0/g, ' ')),
  [...f.querySelectorAll('.chip[aria-pressed=true]')].map((b) => b.textContent.trim().replace(/\\u00a0/g, ' ')).join()])"""
MEASUREMENTS = """() => { const card = document.querySelector('.rep-tools > .upper-list').getBoundingClientRect(), tools = document.querySelector('.rep-tools').getBoundingClientRect();
  const grupos = [...document.querySelectorAll('.rep-tools .chips')].map((g) => { const bs = [...g.querySelectorAll('.chip')].map((b) => b.getBoundingClientRect());
    return [new Set(bs.map((b) => Math.round(b.top))).size, [...new Set(bs.map((b) => Math.round(b.height)))].join(), Math.round(bs[0].left - card.left), Math.round(card.right - Math.max(...bs.map((b) => b.right)))]; });
  const p = document.querySelector('.rep-pdf').getBoundingClientRect(), a = document.querySelector('.rsg-missing')?.getBoundingClientRect();
  return { grupos, pdf: [Math.round(p.width), Math.round(p.height), Math.round(tools.right - p.right)], aviso: a && [Math.round(a.width - tools.width), a.height >= 50],
    cortado: [...document.querySelectorAll('.rep-tools .chip, .rsg-missing, .rsg-h b, .rsg-v, .rsg-d dd, .rsg-d dt')].filter((e) => e.scrollWidth > e.clientWidth + 1).map((e) => e.textContent.trim()) }; }"""
MISSING = "() => { const a = document.querySelector('.rsg-missing'); return a && [a.querySelector('span').textContent.replace(/\\u00a0/g, ' '), a.getAttribute('href')]; }"
NOTES = "() => [...document.querySelectorAll('.rsg-note')].map((f) => [f.querySelector('b').textContent, f.querySelector('figcaption span').textContent])"
# uma nota de verdade, feita na página: um PNG grande com um texto
MAKES_INVOICE = """async ([url, w, h, cor]) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d'); x.fillStyle = cor; x.fillRect(0, 0, w, h); x.fillStyle = '#222';
  x.font = '120px sans-serif'; x.fillText('Loja Exemplo', 80, 200); const blob = await new Promise((r) => c.toBlob(r, 'image/png'));
  const r = await fetch(url, { method: 'POST', body: blob, headers: { 'Content-Type': 'application/octet-stream' } }); return [r.status, (await r.json()).item.anexos.at(-1).file]; }"""


def purchases():
    """A lista do teste de unidade, lida do arquivo: a tela e o insurance.py acham a mesma loja e o mesmo dia."""
    with open(os.path.join(TESTS, "unit", "test_u_insurance.py"), encoding="utf-8") as f:
        no = next(n for n in ast.parse(f.read()).body if isinstance(n, ast.Assign) and n.targets[0].id == "SHOPPING")
    return ast.literal_eval(no.value)


def pages(raw):
    """Os textos de cada página do PDF, na ordem."""
    out = []
    for m in re.finditer(rb"stream\n(.*?)\nendstream", raw, re.S):
        try:
            ops = zlib.decompress(m[1]).decode("cp1252")
        except zlib.error:
            continue  # uma foto
        out.append([re.sub(r"\\(.)", r"\1", t) for t in re.findall(r"\(((?:[^()\\]|\\.)*)\) Tj", ops)])
    return out


async def body(r, p):
    ger = os.path.join(tempfile.mkdtemp(prefix="inv-ger-"), "integracao.json")
    with open(ger, "w", encoding="utf-8") as f:
        json.dump({"app": "gerencia", "nome": "GerencIA", "depreciacao": {"eletronicos": 20, "outros": 10}}, f)
    r.start(search=False, env={"INV_GERENCIA": ger})
    r.api("PUT", "api/settings", {"anexos": True, "bens": True, "consumiveis": True})
    r.api("POST", "api/rooms", {"kind": "bens"})
    r.api("POST", "api/items", {"room": "bens", "name": "Terreno do sítio", "cat": "imoveis", "value": 90000})
    home = sorted((i for i in r.data()["items"] if i["room"] != "bens"), key=lambda i: (-(i.get("value") or 0), i["id"]))  # dois do mesmo valor: pelo código, como na tela
    rich = [i["id"] for i in home if (i.get("value") or 0) >= 500]
    r.eq((len(home), len(rich), sum(i["value"] for i in home[:16])), (38, 16, 23330), "a casa de teste")
    for iid, (details, day, _, _) in zip(rich, purchases()):
        r.api("PUT", f"api/items/{iid}", {"details": details, **({"valueAt": day} if day else {})})
    r.api("PUT", f"api/items/{rich[0]}", {"brand": "Marca Exemplo", "model": "NB-14 2024", "qty": "2"})
    vals = {i["id"]: i["value"] for i in home}
    b = await r.browser(p)
    ctx, pg = await r.page(b, "c390", "light", accent="ouro")

    async def waits(page, expr):  # o wait_for_function repete a conta com o eval, que a CSP do app recusa
        for _ in range(100):
            if await page.evaluate(expr):
                return
            await page.wait_for_timeout(80)
        r.check(False, f"não chegou: {expr}")

    # -- o Relatório de sempre é o Completo; o Tipo fica no Filtros, que no celular começa fechado, com o escolhido ao lado
    await r.open(pg, "#/relatorio", ".report")
    r.eq((await pg.text_content("#rep-filters-h")).strip(), "Filtros · Completo, com itens, fotos", "fechado, o Filtros diz o Tipo")
    await pg.click("#rep-filters-h")
    r.eq(await pg.evaluate(CHOICES), [["Tipo", ["Completo", "Para o seguro"], "Completo"]], "o Tipo, com o Completo marcado")
    r.eq((await pg.locator(".rep-sw").count(), await pg.locator(".rep-room").count() > 5), (2, True), "as chaves e os cômodos de sempre")
    await pg.click("#rep-kind-seguro")
    await pg.wait_for_selector(".rsg")
    r.eq(await pg.evaluate("document.activeElement.id"), "rep-kind-seguro", "o foco fica no botão tocado")
    r.eq(await pg.evaluate(CHOICES), [["Tipo", ["Completo", "Para o seguro"], "Para o seguro"], ["A partir de", ["R$ 500", "R$ 1.000", "R$ 5.000", "Outro"], "R$ 500"]], "o A partir de, com R$ 500 marcado")
    r.eq((await pg.locator(".rep-sw, .rep-room, .rep-g, .order-end").count(), (await pg.text_content(".rcab h2")).strip()), (0, "Relatório"), "nada do Completo; o título continua Relatório")

    # -- os itens: só os da casa, do mais caro para o mais barato, com o que se sabe da compra
    its = await pg.evaluate(ITEMS)
    r.eq((len(its), [i["valor"] for i in its][:3], "Terreno" in json.dumps(its)), (16, ["R$ 3.800", "R$ 2.600", "R$ 2.300"], False), "os 16 a partir de R$ 500, sem os bens")
    for i, (details, _, store, day) in zip(its, purchases()):
        pairs = dict(i["pares"])
        r.eq((pairs.get("Loja", ""), pairs.get("Comprado em", "")), (store, day), f"a compra: {details!r}")
    r.eq(its[0]["pares"], [["Marca", "Marca Exemplo"], ["Modelo", "NB-14 2024"], ["Comprado em", "12/03/2025"], ["Loja", "Loja Exemplo"], ["Quantidade", "2"]], "tudo do primeiro, nesta ordem")
    r.eq((await pg.evaluate("[...document.querySelectorAll('.report .kpi')].map((k) => k.textContent.trim().replace(/\\s+/g, ' '))"), (await pg.text_content(".rsg-tot")).replace("\xa0", " ")),
         (["TotalR$ 23.330", "Itens16"], "TotalR$ 23.330"), "o total no alto e no fim")
    row = (await pg.text_content(".rcab .rmeta")).replace("\xa0", " ")
    r.check(row.startswith("Para o seguro · a partir de R$ 500 · ") and "valor de hoje" not in row, f"o cabeçalho diz o que é ({row})")
    photos = sum(i["foto"] for i in its)
    r.check(0 < photos < 16 and await pg.locator(".rsg-ft svg").count() == 16 - photos, f"a foto de cada um, e o quadro com o ícone em quem não tem ({photos} com foto)")

    # -- o aviso: quem está sem foto ou sem nota, e o caminho
    with_note = sum(bool(re.search(r"(?<!sem )nota fiscal|cupom fiscal|nf-e", d.lower())) for d, *_ in purchases())
    notice = await pg.evaluate(MISSING)
    r.eq(notice, [f"{16 - photos} itens sem foto, {16 - with_note} sem nota", "#/itens?falta=foto,nota"], "o aviso conta só os do relatório")
    await pg.click(".rsg-missing")
    await pg.wait_for_selector("#results .irow")
    r.eq(await pg.evaluate("[...document.querySelectorAll('[data-act=\"search-falta\"][aria-pressed=true]')].map((x) => x.dataset.v)"), ["foto", "nota"], "o Completar abre os Itens com o Falta marcado")
    await pg.go_back()
    await pg.wait_for_selector(".rsg")

    # -- A partir de: os prontos, o vazio e o Outro
    await pg.click("#rep-min-1000")
    r.eq((len(await pg.evaluate(ITEMS)), await pg.evaluate("document.activeElement.id")), (sum(v >= 1000 for v in vals.values()), "rep-min-1000"), "a partir de R$ 1.000")
    await pg.click("#rep-min-5000")
    r.eq((await pg.locator(".rsg").count(), (await pg.text_content(".rsg-empty")).replace("\xa0", " "), await pg.locator("button.rep-pdf[disabled]").count(), await pg.evaluate(MISSING)),
         (0, "Nenhum item a partir de R$ 5.000. Escolha um valor menor em Filtros.", 1, None), "sem nenhum: diz o que fazer, e o Baixar PDF fica desligado")
    await pg.click("#rep-min-outro")
    r.eq((await pg.input_value("#rep-min"), await pg.get_attribute("#rep-min", "inputmode"), await pg.get_attribute("#rep-min", "aria-label")),
         ("5000", "decimal", "A partir de quantos reais"), "o Outro abre com o que valia")
    for written_text, is_valid in (("1500,00", "1500"), ("1.200", "1200"), ("R$ 1800,4", "1800"), ("1500,50", "1500")):
        await pg.fill("#rep-min", written_text)
        await pg.press("#rep-min", "Enter")
        await waits(pg, f"document.querySelector('#rep-min')?.value === '{is_valid}'")
        r.eq(await pg.evaluate("localStorage.getItem('inv:reportMin')"), is_valid, f"{written_text}: vale R$ {is_valid}")
    await pg.click("#rep-min-5000")
    await pg.click("#rep-min-outro")
    await pg.fill("#rep-min", "0")
    await pg.press("#rep-min", "Enter")
    await pg.wait_for_timeout(350)
    r.eq((await pg.locator("#rep-min-err:not([hidden])").count(), (await pg.text_content("#rep-min-err")).replace("\xa0", " "), await pg.evaluate("localStorage.getItem('inv:reportMin')")),
         (1, "De R$ 1 a R$ 10.000.000.", "5000"), "fora da faixa: o erro, e nada muda")
    await pg.fill("#rep-min", "2500")
    await pg.press("#rep-min", "Enter")
    await pg.wait_for_selector(".rsg")
    r.eq((len(await pg.evaluate(ITEMS)), [x[2] for x in await pg.evaluate(CHOICES)]), (2, ["Para o seguro", "Outro"]), "R$ 2.500, no Outro")

    # -- fechado, o Filtros diz a escolha; o aparelho lembra
    await pg.click("#rep-filters-h")
    r.eq(((await pg.text_content("#rep-filters-h")).replace("\xa0", " ").strip(), await pg.locator(".rep-choice:visible").count(), await pg.locator(".rep-pdf:visible").count()),
         ("Filtros · Para o seguro, a partir de R$ 2.500", 0, 1), "fechado: a escolha ao lado, e o Baixar PDF fora")
    await pg.click("#rep-filters-h")
    await r.open(pg, "#/relatorio", ".rsg")
    r.eq((await pg.input_value("#rep-min"), await pg.locator(".rsg").count()), ("2500", 2), "ao abrir de novo, o mesmo tipo e o mesmo valor")
    await r.open(pg, "#/mais", ".menu-list")
    r.eq(await pg.evaluate("document.querySelector('.menu-row[href=\"#/relatorio\"] .mb > span').textContent"), "Para o seguro, com as fotos e as notas. Baixa em PDF.", "a linha do Mais diz o que vai abrir")

    # -- as notas: as em imagem no fim, uma embaixo da outra; as em PDF, só o nome
    st, big = await pg.evaluate(MAKES_INVOICE, [f"api/items/{rich[0]}/anexos?nome=nota%20do%20notebook.png", 3000, 4000, "#fffbe8"])
    st2, _ = await pg.evaluate(MAKES_INVOICE, [f"api/items/{rich[1]}/anexos?nome=recibo.png", 900, 600, "#eef6ff"])
    st3, _, _ = r.app.request("POST", f"api/items/{rich[1]}/anexos?nome=Nota%20fiscal.pdf", raw=PDF, headers=RAW)
    st4, _, _ = r.app.request("POST", f"api/items/{rich[1]}/anexos?nome=Garantia.pdf", raw=PDF, headers=RAW)
    r.eq((st, st2, st3, st4), (201, 201, 201, 201), "os anexos")
    await r.open(pg, "#/relatorio", ".rsg-note")
    names = [i["nome"] for i in await pg.evaluate(ITEMS)]
    r.eq(await pg.evaluate(NOTES), [[names[0], f"{its[0]['onde'].split(' · ')[0]} · nota do notebook.png"], [names[1], f"{its[1]['onde'].split(' · ')[0]} · recibo.png"]], "as duas em imagem, com o nome do item")
    r.eq([dict(i["pares"]).get("Nota") or dict(i["pares"]).get("Notas") for i in await pg.evaluate(ITEMS)], ["nota do notebook.png", "recibo.png, Nota fiscal.pdf"], "em cada item, o nome de todas (a garantia não é nota)")
    r.eq(await pg.text_content(".rsg-pdfs"), "1 nota em PDF não entra no relatório: baixe no item e mande junto.", "e a que é PDF, dita antes de baixar")
    for k in range(2):
        await pg.locator(".rsg-note img").nth(k).scroll_into_view_if_needed()
    await waits(pg, "[...document.querySelectorAll('.rsg-note img')].every((i) => i.complete && i.naturalWidth > 0)")
    r.eq(await pg.evaluate("[...document.querySelectorAll('.rsg-note img')].map((i) => i.naturalWidth)"), [3000, 900], "na tela, a imagem inteira enquanto não há a cópia")

    # -- Baixar PDF: as cópias menores feitas uma vez só, com o andamento no botão, e o PDF igual à tela
    sendings, wording = [], []
    pg.on("request", lambda q: sendings.append(q.url.split("/")[-2]) if q.method == "POST" and q.url.endswith("/menor") else None)
    await pg.evaluate("""() => { window.DIZ = []; new MutationObserver(() => { const b = document.querySelector('.rep-pdf'), t = b && b.textContent.trim(); if (b && b.disabled && window.DIZ.at(-1) !== t) window.DIZ.push(t); })
      .observe(document.querySelector('#view'), { childList: true, characterData: true, subtree: true }); }""")

    async def lowers(page=pg):
        async with page.expect_download(timeout=40000) as dl:
            await page.click('[data-act="rep-pdf"]')
        d = await dl.value
        with open(await d.path(), "rb") as f:
            return d.suggested_filename, f.read()
    name, raw = await lowers()
    wording = await pg.evaluate("window.DIZ")
    r.eq((len(sendings), sendings[0] == big), (2, True), "as duas cópias vão ao servidor")
    r.eq(wording[-2:], ["Preparando as notas: 1 de 2", "Preparando as notas: 2 de 2"], "o botão diz quanto falta")
    r.check(re.fullmatch(r"inventario-seguro-\d{4}-\d\d-\d\d\.pdf", name) and raw.startswith(b"%PDF-"), f"o PDF baixa ({name})")
    st, _, backup = r.app.get(f"api/items/{rich[0]}/anexos/{big}/menor")
    r.check(st == 200 and backup[:2] == b"\xff\xd8" and len(backup) < 1536 * 1024, f"a cópia é um JPG leve ({len(backup) // 1024} KB)")
    r.eq([re.search(rb"/Width (\d+) /Height (\d+)", x).groups() for x in re.findall(rb"/Subtype /Image /Width \d+ /Height \d+", raw)][-2:], [(b"1200", b"1600"), (b"900", b"600")], "do tamanho das fotos do app, sem aumentar a pequena")
    r.eq((await pg.locator("a.rep-pdf").count(), (await pg.text_content(".rep-pdf")).strip(), await pg.locator(".toast", has_text="Baixando o PDF…").count()), (1, "Baixar PDF", 1), "depois, o botão volta")
    _, raw = await lowers()
    r.eq((len(sendings), await pg.evaluate("window.DIZ.length")), (2, len(wording)) if await pg.evaluate("window.DIZ.at(-1) === 'Preparando as notas: 2 de 2'") else (2, len(wording) + 1), "na segunda vez, nenhuma cópia de novo")

    async def is_equal(page, raw, label):
        """O que se lê na tela está no PDF, na mesma ordem: o cabeçalho, os números, cada item com tudo, o total e as notas."""
        ps, screen, together = pages(raw), await page.evaluate(ITEMS), []
        for x in ps:
            together += x
        pos, missing = 0, []
        for i in screen:
            for t in (i["nome"], i["onde"], i["valor"], *([i["era"]] if i["era"] else []), *([i["ilustra"]] if i["ilustra"] else []), *[t for pair in i["pares"] for t in pair]):
                if t not in together:
                    missing.append(t)
            if i["nome"] in together:
                new_item = together.index(i["nome"], pos)
                pos = new_item + 1
        r.eq(missing, [], f"{label}: tudo o que se lê em cada item está no PDF, na mesma ordem")
        hdr = (await page.text_content(".rcab .rmeta")).replace("\xa0", " ")
        tot = (await page.text_content(".rsg-tot b")).replace("\xa0", " ")
        without = lambda x: re.sub(r"\d\d/\d\d/\d{4} às \d\d:\d\d", "quando", x)  # noqa: E731 (o minuto pode virar entre a tela e o PDF)
        r.check(without(hdr) == without(next(t for t in ps[0] if t.startswith("Para o seguro"))) and "quando" in without(hdr) and tot in together, f"{label}: o mesmo cabeçalho e o mesmo total ({hdr}, {tot})")
        notes_list = [x[1] for x in await page.evaluate(NOTES)]
        r.eq([x for x in together if x in notes_list], notes_list, f"{label}: as mesmas notas, na mesma ordem")
        return ps
    ps = await is_equal(pg, raw, "R$ 2.500")
    r.eq(len(ps), 3, "uma página para a lista e uma para cada nota")

    # -- uma nota que não abre vai só com o nome, e o aviso diz
    r.app.request("POST", f"api/items/{rich[0]}/anexos?nome=foto%20da%20nota.jpg", raw=b"\xff\xd8\xff\xe0" + b"\x00" * 200, headers=RAW)
    await r.open(pg, "#/relatorio", ".rsg-note")
    _, raw = await lowers()
    await pg.locator(".toast", has_text="1 nota não abriu e vai só com o nome").wait_for(timeout=8000)
    r.check(any("foto da nota.jpg" in t for t in pages(raw)[0]) and len(pages(raw)) == 3, "a que não abre: só o nome, e o PDF sai")
    await pg.locator(".rsg-note img").nth(1).scroll_into_view_if_needed()
    await waits(pg, "document.querySelectorAll('.rsg-note').length === 2")
    await is_equal(pg, raw, "com a que não abre")

    # -- a conexão que cai no meio: nenhum PDF sem as notas; e uma nota comprida continua dando para ler
    st, long = await pg.evaluate(MAKES_INVOICE, [f"api/items/{rich[1]}/anexos?nome=nota%20do%20pedido.png", 1080, 9000, "#f4fff4"])
    st2, another = await pg.evaluate(MAKES_INVOICE, [f"api/items/{rich[1]}/anexos?nome=nota%202.png", 800, 1000, "#fff4f4"])
    r.eq((st, st2), (201, 201), "mais duas notas")
    await r.open(pg, "#/relatorio", ".rsg-note")
    went_down, was_done = [], []
    pg.on("download", lambda d: went_down.append(d.url))

    async def falls(route):
        was_done.append(1)
        await (route.continue_() if len(was_done) == 1 else route.abort())
    await pg.route("**/menor", falls)
    await pg.click('[data-act="rep-pdf"]')
    await pg.locator(".toast", has_text="Sem conexão com o Home Assistant. Tente de novo.").wait_for(timeout=15000)
    await waits(pg, "document.querySelector('a.rep-pdf')")
    r.eq((len(was_done), went_down), (2, []), "a queda no meio: o aviso, e nada baixa")
    await pg.unroute("**/menor")
    _, _, backup = r.app.get(f"api/items/{rich[1]}/anexos/{long}/menor")
    m = re.search(rb"\xff[\xc0\xc2]\x00\x11\x08(..)(..)", backup, re.S)
    r.eq((int.from_bytes(m[1], "big"), int.from_bytes(m[2], "big")), (4000, 480), "a nota comprida: 4000 de altura, com a letra inteira")

    async def slowly(route):
        await asyncio.sleep(0.8)
        await route.continue_()
    await pg.route("**/menor", slowly)
    async with pg.expect_download(timeout=40000) as dl:
        await pg.click('[data-act="rep-pdf"]')
        await pg.click("#rep-min-1000")
    r.check("min=2500&" in (await dl.value).url, "quem muda o valor no meio recebe o PDF do toque")
    await pg.unroute("**/menor")
    for x in (long, another):
        r.api("DELETE", f"api/items/{rich[1]}/anexos/{x}")
    await r.open(pg, "#/relatorio", ".rsg")
    await pg.click("#rep-min-outro")

    # -- escrever no Outro e tocar direto no Baixar PDF: um toque só, com o valor novo; e quem anda pelo Tab não perde o lugar
    await pg.fill("#rep-min", "2000")
    async with pg.expect_download(timeout=40000) as dl:
        await pg.click('[data-act="rep-pdf"]', delay=80)
    r.check("min=2000&" in (await dl.value).url, "o Baixar PDF logo depois de escrever leva o valor novo")
    await waits(pg, "document.querySelectorAll('.rsg').length === 3")
    await pg.fill("#rep-min", "2500")
    await pg.focus(".rep-pdf")
    await waits(pg, "document.querySelectorAll('.rsg').length === 2")
    r.eq(await pg.evaluate("document.activeElement.className"), "btn primary rep-pdf", "o foco continua onde estava")

    # -- sem conexão, nada baixa e o botão volta
    await ctx.set_offline(True)
    await pg.click('[data-act="rep-pdf"]')
    await pg.wait_for_selector(".toast.err, .toast[role=alert], .toast", timeout=8000)
    await waits(pg, "document.querySelector('a.rep-pdf')")
    r.eq((await pg.text_content(".rep-pdf")).strip(), "Baixar PDF", "sem conexão: o aviso, e o botão volta")
    await ctx.set_offline(False)
    await ctx.close()

    # -- a casa inteira, com a depreciação do GerencIA: o valor de hoje, o gravado ao lado, e o PDF igual
    r.api("PUT", "api/settings", {"deprec": True})
    r.api("PUT", f"api/items/{rich[2]}", {"value": 8000, "valueAt": "2024-06-10"})
    ctx, pg = await r.page(b, "pc", "light", accent="azul", init=INSURANCE)
    await r.open(pg, "#/relatorio", ".rsg")
    await pg.click("#rep-min-outro")
    r.eq(await pg.evaluate("[document.activeElement.id, getSelection().toString()]"), ["rep-min", "500"], "no computador, o Outro abre pronto para escrever por cima")
    await pg.click("#rep-min-500")
    its = await pg.evaluate(ITEMS)
    r.check(any(i["era"] == "R$ 8.000 em 10/06/2024" and i["valor"] != "R$ 8.000" for i in its) and "valor de hoje" in await pg.text_content(".rcab .rmeta"), "o valor de hoje, com o gravado e a data dele")
    _, raw = await lowers(pg)
    await pg.evaluate("document.querySelectorAll('.rsg-note img').forEach((i) => { i.loading = 'eager'; })")
    await waits(pg, "document.querySelectorAll('.rsg-note').length === 2")
    await is_equal(pg, raw, "o valor de hoje")
    r.api("PUT", "api/settings", {"deprec": False})

    # -- com os Anexos desligados: nenhuma nota, e o aviso diz onde ligar
    r.api("PUT", "api/settings", {"anexos": False})
    await r.open(pg, "#/relatorio", ".rsg")
    r.eq((await pg.locator(".rsg-note, .rsg-pdfs").count(), await pg.text_content(".rsg-notices > p")), (0, "Para guardar as notas, ligue Anexos em Mais › Configurações › Opções."), "sem os Anexos")
    _, raw = await lowers(pg)
    await is_equal(pg, raw, "sem os Anexos")
    r.api("PUT", "api/settings", {"anexos": True})

    # -- impresso: sem os botões, um item nunca partido em duas páginas, cada nota na sua
    await r.open(pg, "#/relatorio", ".rsg-note")
    await pg.emulate_media(media="print")
    r.eq(await pg.evaluate("""() => [getComputedStyle(document.querySelector('.rep-tools')).display, getComputedStyle(document.querySelector('.rsg')).breakInside, getComputedStyle(document.querySelector('.rsg-note')).breakBefore]"""),
         ["none", "avoid", "page"], "impresso")
    await pg.emulate_media(media="screen")
    # -- de volta ao Completo, tudo como era
    await pg.click("#rep-kind-completo")
    await pg.wait_for_selector(".rep-room")
    r.eq((await pg.locator(".rsg, .rsg-missing").count(), await pg.locator(".rep-sw").count(), "api/relatorio.pdf?" in await pg.get_attribute(".rep-pdf", "href")), (0, 2, True), "o Completo, com as chaves e o PDF dele")
    await ctx.close()

    # -- as medidas em cada largura, claro e escuro
    for size, left, one, four in (("estreito", "light", 1, 2), ("c390", "dark", 1, 2), ("tablet", "light", 1, 2), ("t1000", "dark", 1, 1), ("pc", "light", 1, 1)):
        ctx, pg = await r.page(b, size, left, accent="ouro", init=INSURANCE)
        await r.open(pg, "#/relatorio", ".rsg")
        m = await pg.evaluate(MEASUREMENTS)
        r.eq([g[:2] for g in m["grupos"]], [[one, "50"], [four, "50"]], f"{size}: os botões de 50 px, o Tipo numa linha e os valores em {four}")
        r.check(all(abs(g[2] - 15) <= 1 and abs(g[3] - 15) <= 1 for g in m["grupos"]) and m["cortado"] == [], f"{size}: de um lado ao outro do cartão, nada cortado ({m['grupos']}, {m['cortado']})")
        wide = size in ("t1000", "pc")
        r.check((m["pdf"] == [280, 50, 0] if wide else m["pdf"][1:] == [50, 0] and m["pdf"][0] >= 280) and m["aviso"] == [0, True], f"{size}: o Baixar PDF e o aviso ({m['pdf']}, {m['aviso']})")
        r.check(await pg.evaluate(OVERFLOW), f"{size}: sem rolagem para o lado")
        cs = await pg.evaluate(CONTRAST, [".rsg-missing span", ".rsg-missing b", ".rsg-h p", ".rsg-d dt", ".rsg-v", ".chip[aria-pressed=true]", ".rsg-note figcaption span"])
        r.check(min(cs) >= 4.5, f"{size}: o contraste ({cs})")
        await r.shot(pg, f"relatorio-{size}", full_page=size in ("c390", "pc"))
        await ctx.close()

    # -- sem nenhum item da casa (só os bens), não há seguro a escolher
    r.api("PUT", "api/settings", {"itens": False})
    ctx, pg = await r.page(b, "c390", "light", accent="ouro", init=INSURANCE)
    await r.open(pg, "#/relatorio", ".report")
    r.eq((await pg.locator("#rep-kind-l, .rsg-empty").count(), await pg.locator(".rep-sw").count() > 0), (0, True), "sem os itens da casa: o Relatório de sempre, sem o Tipo")
    await ctx.close()
    await b.close()


main("seguro", body)
