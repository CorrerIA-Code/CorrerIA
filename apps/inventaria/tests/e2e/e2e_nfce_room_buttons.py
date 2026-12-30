"""Na revisão da Nota fiscal (NF-e / NFC-e), o Cômodo para os itens da casa em botões (o pick-grid do Catalogar, 50 px, dentro da tela) e ele e os
Itens da nota fecham pelo título, com o Abrir tudo e o Fechar tudo no alto da janela; o Cômodo escolhido é o que vai para o servidor. A nota lida
é trocada por dentro (o window.F): loja, itens e valores inventados."""
import os
import re
import tempfile

from e2e_lib import INV_FAKE, main

NOTE = {"emitente": "Mercado Exemplo", "data": "01/12/2026", "cnpj": "", "total": 31.5, "itens": [
    {"nome": "Sabão Exemplo", "qtd": 1, "un": "UN", "preco_total": 9.5, "destino": "consumivel"},
    {"nome": "Panela Exemplo", "qtd": 1, "un": "UN", "preco_total": 22, "destino": "item"}]}


async def body(r, p):
    r.start(search=False)
    r.app.request("PUT", "api/settings", {"consumiveis": True})
    b = await r.browser(p)
    file = os.path.join(tempfile.mkdtemp(), "nota.xml")
    with open(file, "w", encoding="utf-8") as f:
        f.write("<nfeProc>exemplo</nfeProc>")
    for size in ("cel", "estreito", "pc"):
        ctx, pg = await r.page(b, size, "dark", without_csp=True)
        await r.on_the_inside(pg, "#/", "#view")
        r.check(await pg.evaluate(INV_FAKE), f"[{size}] a API trocada por dentro")
        await pg.evaluate("""(nota) => { window.F('POST', '^api/nfce/ler$', { nota });
          window.F('GET', '^api/nfce/estado$', { chrome: { disponivel: false }, gerencia: { ligado: false }, pendentes: [], ia_on: false });
          window.SALVOU = null; window.F('POST', '^api/nfce/salvar$', (b) => { window.SALVOU = b; return { ok: true, criados: 2 }; }); }""", NOTE)
        await pg.evaluate("() => window.INV_T.openFiscalReceipt()")
        await pg.wait_for_selector("dialog[open] #nfce-file", state="attached")
        # A janela larga das de adicionar, no começo e na revisão
        async def width(step):
            # a largura sem a animação de abrir (o pop muda a escala; no CI, medir no meio dela dava 946 de 960)
            w = await pg.evaluate("""() => { const d = { width: document.querySelector('dialog[open]').offsetWidth };
              const lado = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--side-w')) || 0;
              return [Math.round(d.width), innerWidth, innerWidth >= 1000 ? Math.round(Math.min(1280, innerWidth - lado - 48)) : innerWidth < 700 ? innerWidth : null]; }""")
            if w[2] is not None:
                r.check(abs(w[0] - w[2]) <= 1, f"[{size}] {step}: a janela com {w[2]} px ({w[0]} de {w[1]})")
            else:
                r.check(w[0] > 660, f"[{size}] {step}: a janela mais larga que a simples ({w[0]} de {w[1]})")
        await width("o começo")
        await pg.set_input_files("dialog[open] #nfce-file", file)
        await pg.wait_for_selector("dialog[open] .nfce-room .pick-grid .pk")
        await pg.wait_for_timeout(300)
        dlg = pg.locator("dialog[open]")
        await width("a revisão")
        # o Cômodo em botões: um por cômodo, o primeiro marcado, 50 px, dentro da tela; sem a caixa de seleção
        names = [t.strip() for t in await dlg.locator(".nfce-room .pk").all_inner_texts()]
        r.check(len(names) >= 2, f"[{size}] um botão por cômodo ({names})")
        r.eq(await dlg.locator("#nfce-room, .nfce-room select").count(), 0, f"[{size}] sem a caixa de seleção")
        r.eq(await dlg.locator(".nfce-room .pk.on").count(), 1, f"[{size}] um marcado")
        bad = await pg.evaluate("""() => [...document.querySelectorAll('dialog[open] .nfce-room .pk')].map((k) => k.getBoundingClientRect())
          .filter((x) => Math.round(x.height) !== 50 || x.right > innerWidth + 1 || x.left < -1).length""")
        r.eq(bad, 0, f"[{size}] os botões com 50 px, dentro da tela")
        # tocar num outro: marca só ele
        await dlg.locator(".nfce-room .pk").nth(1).click()
        await pg.wait_for_timeout(200)
        r.eq([t.strip() for t in await dlg.locator(".nfce-room .pk.on").all_inner_texts()], [names[1]], f"[{size}] o tocado fica marcado")
        # O círculo do Selecionar das listas, na cor do app com o visto; tocar desmarca e deixa o item apagado
        ck = """() => { const k = document.querySelector('dialog[open] .nfce-li .nfce-ck .pk'), c = getComputedStyle(k);
          return [Math.round(k.getBoundingClientRect().width), c.borderRadius, c.backgroundColor, getComputedStyle(document.querySelector('dialog[open] .nfce-li .nfce-chk')).opacity]; }"""
        tag = await pg.evaluate("() => { const i = document.createElement('i'); i.style.color = 'var(--tag)'; document.body.append(i); const c = getComputedStyle(i).color; i.remove(); return c; }")
        v0 = await pg.evaluate(ck)
        r.eq([v0[0], v0[1], v0[2], v0[3]], [26, "50%", tag, "0"], f"[{size}] o check: o círculo de 26 px, marcado na cor do app")
        await dlg.locator(".nfce-li .nfce-ck").first.click()
        await pg.wait_for_function("() => document.querySelector('dialog[open] .nfce-li').classList.contains('off')", timeout=4000)
        r.check((await pg.evaluate(ck))[2] != tag, f"[{size}] desmarcado, o círculo vazio")
        await dlg.locator(".nfce-li .nfce-ck").first.click()
        await pg.wait_for_function("() => !document.querySelector('dialog[open] .nfce-li').classList.contains('off')", timeout=4000)
        # O Consumível e o Item lado a lado em cada item, um marcado; tocar no outro marca ele
        sec = dlg.locator(".nfce-li").first.locator(".nfce-dest-seg .nfce-dest")
        r.eq([t.strip() for t in await sec.all_text_contents()], ["Consumível", "Item", "Ignorar"], f"[{size}] as opções lado a lado (1.214.0: e o Ignorar)")
        r.eq(await dlg.locator(".nfce-li").first.locator(".nfce-dest.on").count(), 1, f"[{size}] uma marcada")
        before = await dlg.locator(".nfce-li").first.locator(".nfce-dest.on").get_attribute("data-d")
        another = "item" if before == "consumivel" else "consumivel"
        await dlg.locator(".nfce-li").first.locator(f'.nfce-dest[data-d="{another}"]').click()
        await pg.wait_for_function("(d) => document.querySelector('dialog[open] .nfce-li .nfce-dest.on').dataset.d === d", arg=another, timeout=4000)
        r.eq(await dlg.locator(".nfce-li").first.locator(".nfce-dest.on").get_attribute("aria-pressed"), "true", f"[{size}] tocar no outro marca ele")
        await dlg.locator(".nfce-li").first.locator(f'.nfce-dest[data-d="{another}"]').click()
        r.eq(await dlg.locator(".nfce-li").first.locator(".nfce-dest.on").get_attribute("data-d"), another, f"[{size}] tocar de novo no marcado não troca")
        await dlg.locator(".nfce-li").first.locator(f'.nfce-dest[data-d="{before}"]').click()
        await pg.wait_for_function("(d) => document.querySelector('dialog[open] .nfce-li .nfce-dest.on').dataset.d === d", arg=before, timeout=4000)
        await pg.wait_for_timeout(100)  # A linha desenhada de novo, e o no-clipping.js no quadro seguinte
        wid = await pg.evaluate("() => [...document.querySelectorAll('dialog[open] .nfce-li .nfce-dest')].every((b) => b.scrollWidth <= b.clientWidth + 1 && b.getBoundingClientRect().right <= innerWidth + 1)")
        r.check(wid, f"[{size}] o Consumível e o Item cabem, sem cortar")
        await r.shot(pg, f"nfce-1206-destino-{size}")
        # o Cômodo e os Itens da nota fecham pelo título; o Abrir tudo e o Fechar tudo no alto
        r.eq(await dlg.locator(".field.foldable > .lbl[aria-expanded]").count(), 2, f"[{size}] o Cômodo e os Itens da nota fecham")
        top = dlg.locator(".dlg-h .fold-all-button")
        await top.wait_for(state="visible")
        await top.click()
        await pg.wait_for_timeout(250)
        r.eq(await dlg.locator(".field.foldable.shut").count(), 2, f"[{size}] o Fechar tudo fecha os dois")
        r.check(await dlg.locator(".nfce-list").is_hidden() and await dlg.locator(".nfce-room .pick-grid").is_hidden(), f"[{size}] fechados, só os títulos")
        await top.click()
        await pg.wait_for_timeout(250)
        r.eq(await dlg.locator(".field.foldable.shut").count(), 0, f"[{size}] o Abrir tudo abre os dois")
        await dlg.locator(".nfce-items > .lbl").click()
        await pg.wait_for_timeout(200)
        r.check(await dlg.locator(".nfce-list").is_hidden(), f"[{size}] o título dos Itens da nota fecha só ele")
        await dlg.locator(".nfce-items > .lbl").click()
        await pg.wait_for_timeout(200)
        if size in ("cel", "pc"):
            await r.shot(pg, f"nfce-1204-{size}")
        # salvar: o cômodo tocado vai para o servidor
        await dlg.locator('[data-nfce="salvar"]').click()
        await pg.wait_for_function("() => !!window.SALVOU", timeout=8000)
        living_room = await pg.evaluate("(n) => (window.INV_T.D.rooms.find((x) => x.name === n) || {}).id", names[1])
        r.eq((await pg.evaluate("() => window.SALVOU"))["room"], living_room, f"[{size}] o cômodo escolhido vai para o servidor")
        # O Lançar gasto no GerencIA com a chave das Configurações, e o banco e a categoria com a cor do GerencIA (bancos e categorias inventados)
        if size in ("cel", "pc"):
            await pg.keyboard.press("Escape")
            await pg.wait_for_function("() => !document.querySelector('dialog[open]')", timeout=8000)
            await pg.evaluate("""() => window.F('GET', '^api/nfce/estado$', { chrome: { disponivel: false }, pendentes: [], ia_on: false, gerencia: { ligado: true,
              contas: [{ id: 'k-azul', nome: 'Banco Azul · Ana', banco: 'Banco Azul', cartao: false, debito: true, cor: '#62B5FF' },
                       { id: 'k-verde', nome: 'Banco Verde · Ana', banco: 'Banco Verde', cartao: true, cor: '#3DBE8B' },
                       { id: 'k-cart', nome: 'Carteira', banco: '', cartao: false, debito: true, cor: 'azul; x' },
                       { id: 'k-roxo', nome: 'Banco Roxo · Beto', banco: 'Banco Roxo', cartao: true, debito: false, cor: '#A78BFA' }],
              categorias: [{ id: 'c-feira', nome: 'Feira', cor: '#8BD45F' }, { id: 'c-casa', nome: 'Casa' }] } })""")
            await pg.evaluate("() => window.INV_T.openFiscalReceipt()")
            await pg.wait_for_selector("dialog[open] #nfce-file", state="attached")
            await pg.set_input_files("dialog[open] #nfce-file", file)
            await pg.locator('dialog[open] [data-nfce="ir-fin"]').click()  # com o GerencIA ligado, o Prosseguir leva ao lançamento
            await pg.wait_for_selector("dialog[open] .nfce-gerencia-h")
            r.eq(await dlg.locator(".nfce-gerencia-h .switch #nfce-gerencia-on[role=switch]").count(), 1, f"[{size}] o Lançar gasto no GerencIA com a chave")
            r.eq(await dlg.locator(".nfce-gerencia-h .nfce-chk").count(), 0, f"[{size}] sem a caixa de marcar")
            if not await dlg.locator("#nfce-gerencia-on").is_checked():
                await dlg.locator(".nfce-gerencia-t").click()
            await pg.wait_for_selector("dialog[open] .nfce-gerencia-body .pk[data-nfce=ger-cat]")
            colors = await pg.evaluate("""() => ['ger-conta', 'ger-cat'].map((a) => [...document.querySelectorAll(`dialog[open] .pk[data-nfce=${a}]`)]
              .map((k) => [k.textContent.trim(), k.querySelector('.dot') ? getComputedStyle(k.querySelector('.dot')).backgroundColor : '', !!k.querySelector('svg')]))""")
            r.eq(colors, [[["Banco Azul · Ana", "rgb(98, 181, 255)", False], ["Banco Verde · Ana", "rgb(61, 190, 139)", False], ["Carteira", "", True]], [["Feira", "rgb(139, 212, 95)", False], ["Casa", "", True]]],
                 f"[{size}] o pontinho na cor do banco e da categoria; sem cor (ou uma que não é cor), o ícone")
            await dlg.locator(".pk[data-nfce=ger-cat]", has_text="Feira").click()
            await pg.wait_for_timeout(200)
            marked = await pg.evaluate("""() => { const k = document.querySelector('dialog[open] .pk[data-nfce=ger-cat].on'), c = getComputedStyle(k);
              return [k.textContent.trim(), c.borderTopColor, c.backgroundColor !== getComputedStyle(document.querySelector('dialog[open] .pk[data-nfce=ger-cat]:not(.on)')).backgroundColor]; }""")
            r.eq(marked, ["Feira", "rgb(139, 212, 95)", True], f"[{size}] marcada, a borda e o fundo na cor dela")
            await r.shot(pg, f"nfce-1205-cores-{size}")
            # No crédito, o Outro abre o campo da quantidade, com quanto fica cada parcela embaixo; escolher uma das 12 fecha o campo
            await dlg.locator('[data-nfce="ger-forma"][data-v="credito"]').click()
            await pg.wait_for_selector("dialog[open] .pk[data-nfce=ger-parc]")
            # No crédito, só os cartões (e o primeiro marcado); à vista, só as contas
            r.eq([t.strip() for t in await dlg.locator(".pk[data-nfce=ger-conta]").all_text_contents()], ["Banco Verde · Ana", "Banco Roxo · Beto"], f"[{size}] no crédito, só as contas com cartão")
            r.eq(await dlg.locator(".pk[data-nfce=ger-conta].on").get_attribute("data-v"), "k-verde", f"[{size}] e a primeira marcada")
            r.eq((await dlg.locator("#nfce-ger-conta-l").text_content()).strip(), "Cartão", f"[{size}] o título diz Cartão")
            parcs = await dlg.locator(".pk[data-nfce=ger-parc]").all_text_contents()
            r.eq((len(parcs), parcs[-1].strip()), (13, "Outro"), f"[{size}] as 12 parcelas e o Outro")
            r.eq(await dlg.locator("#nfce-gerencia-installment-n").count(), 0, f"[{size}] sem o Outro, sem o campo")
            await dlg.locator('.pk[data-nfce=ger-parc][data-v="outro"]').click()
            await pg.wait_for_selector("dialog[open] #nfce-gerencia-installment-n")
            r.eq(await dlg.locator('.pk[data-nfce=ger-parc].on').get_attribute("data-v"), "outro", f"[{size}] o Outro marcado")
            await dlg.locator("#nfce-gerencia-installment-n").fill("18")
            r.check(re.match(r"^18x de R\$", (await dlg.locator("#nfce-gerencia-installment-v").text_content()).strip()) is not None, f"[{size}] 18x de quanto, embaixo")
            r.eq(await pg.evaluate("() => document.activeElement && document.activeElement.id"), "nfce-gerencia-installment-n", f"[{size}] o cursor fica no campo")
            # O campo dos outros (os cantos, a altura e a borda do Descrição), sem as setas do navegador, na grade logo depois do Outro, na mesma
            # linha dele, e nada sai da janela
            field = await pg.evaluate("""() => { const d = document.querySelector('dialog[open]'), c = d.querySelector('#nfce-gerencia-installment-n'), o = d.querySelector('#nfce-gerencia-desc');
              const k = d.querySelector('.pk[data-nfce=ger-parc][data-v="outro"]'), cs = getComputedStyle(c), os = getComputedStyle(o), v = d.querySelector('#nfce-gerencia-installment-v');
              const rc = c.getBoundingClientRect(), rk = k.getBoundingClientRect(), rv = v.getBoundingClientRect(), rd = d.getBoundingClientRect();
              return { input: c.classList.contains('input'), tipo: c.type, nome: c.getAttribute('aria-label'), semRotulo: !d.querySelector('.nfce-installment-n .lbl'),
                cantos: cs.borderTopLeftRadius === os.borderTopLeftRadius, altura: Math.round(rc.height) === Math.round(o.getBoundingClientRect().height),
                borda: cs.borderTopWidth === os.borderTopWidth && cs.fontSize === os.fontSize, alturaBotao: Math.abs(rc.height - rk.height) < 2,
                naGrade: c.closest('.pick-grid') === k.closest('.pick-grid') && c.parentElement.previousElementSibling === k,
                mesmaLinha: Math.abs(rc.top - rk.top) < 2, aoLado: rc.left >= rk.right - 1, valorEmbaixo: rv.top >= rc.bottom - 1 && rv.width > 0,
                cabe: rc.right <= rd.right + 1 && rv.right <= rd.right + 1 && d.scrollWidth <= d.clientWidth + 1 && document.documentElement.scrollWidth <= innerWidth }; }""")
            r.eq({k: field[k] for k in ("input", "tipo", "nome", "semRotulo", "cantos", "altura", "borda", "alturaBotao", "naGrade", "valorEmbaixo", "cabe")},
                 {"input": True, "tipo": "text", "nome": "Quantas parcelas", "semRotulo": True, "cantos": True, "altura": True, "borda": True,
                  "alturaBotao": True, "naGrade": True, "valorEmbaixo": True, "cabe": True}, f"[{size}] o campo das parcelas no padrão, ao lado do Outro")
            r.check(field["mesmaLinha"] and field["aoLado"], f"[{size}] na mesma linha do Outro, à direita dele")
            await dlg.locator("#nfce-gerencia-installment-n").fill("1a2")
            r.eq(await dlg.locator("#nfce-gerencia-installment-n").input_value(), "12", f"[{size}] só os números ficam no campo")
            await dlg.locator("#nfce-gerencia-installment-n").fill("18")
            await dlg.locator("#nfce-gerencia-installment-n").fill("500")
            r.check((await dlg.locator("#nfce-gerencia-installment-v").text_content()).strip().startswith("120x"), f"[{size}] no máximo 120")
            await dlg.locator('.pk[data-nfce=ger-parc][data-v="3"]').click()
            await pg.wait_for_function("() => !document.querySelector('dialog[open] #nfce-gerencia-installment-n')", timeout=5000)
            r.eq(await dlg.locator('.pk[data-nfce=ger-parc].on').get_attribute("data-v"), "3", f"[{size}] uma das 12 fecha o campo")
            await dlg.locator('.pk[data-nfce=ger-parc][data-v="outro"]').click()
            await pg.wait_for_selector("dialog[open] #nfce-gerencia-installment-n")
            r.eq(await dlg.locator("#nfce-gerencia-installment-n").input_value(), "3", f"[{size}] o Outro começa com a quantidade de agora")
            await r.shot(pg, f"nfce-1206-parcelas-{size}")
            await dlg.locator('[data-nfce="ger-forma"][data-v="vista"]').click()
            await pg.wait_for_function("() => !document.querySelector('dialog[open] .pk[data-nfce=ger-parc]')", timeout=5000)
            r.eq([t.strip() for t in await dlg.locator(".pk[data-nfce=ger-conta]").all_text_contents()], ["Banco Azul · Ana", "Banco Verde · Ana", "Carteira"],
                 f"[{size}] à vista, as que aceitam débito (a com cartão também; a só de crédito, não)")
            r.eq(await dlg.locator(".pk[data-nfce=ger-conta].on").get_attribute("data-v"), "k-verde", f"[{size}] a conta do cartão continua marcada (aceita débito)")
            await dlg.locator(".nfce-gerencia-t").click()
            await pg.wait_for_function("() => !document.querySelector('dialog[open] .nfce-gerencia-body')", timeout=5000)
            r.check(not await dlg.locator("#nfce-gerencia-on").is_checked(), f"[{size}] a chave desliga o lançamento")
        r.check(not [l for l in r.logs if "pageerror" in l], f"[{size}] sem erros na página")
        await ctx.close()
    await b.close()


main("nfce_1204", body)
