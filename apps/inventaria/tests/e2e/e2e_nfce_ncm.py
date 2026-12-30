"""Na revisão da Nota fiscal, o Ignorar de um item com o NCM pergunta: só este produto ou todo o NCM. Com o servidor de verdade: os dois do mesmo NCM
vão juntos para os Ignorados, com o NCM escrito na linha, e voltam juntos; só o produto leva um; sem o NCM (só zeros ou só noves), um toque só; o
que tem as duas regras volta de vez; a nota lida de novo já vem com eles fora. Uma linha aberta de cada vez, com o que foi tocado no mesmo lugar
da tela. E o NCM com os pontos no Nunca controlar das Configurações. Loja e produtos inventados."""
import os
import tempfile

from e2e_lib import SIZES, main

SIZES.update(c390=(390, 844, True))
NCM, POINTS_LIST, EAN = "07051900", "0705.19.00", "7891000200308"
KEY = "43261112345678000195550010000123451123456787"
SOAP, COFFEE, OIL, CANDLE, LETTUCE, RICE, BEANS, ARUGULA, TOTE, PAPER = range(10)
PRODUCTS_LIST = [("SABAO EXEMPLO", "34012010", ""), ("CAFE EXEMPLO", "09012100", ""), ("OLEO EXEMPLO", "15079011", ""), ("VELA EXEMPLO", "00000000", ""),
            ("ALFACE EXEMPLO", NCM, ""), ("ARROZ EXEMPLO", "10063021", EAN), ("FEIJAO EXEMPLO", "07133319", ""), ("RUCULA EXEMPLO", NCM, ""),
            ("SACOLA EXEMPLO", "99999999", ""), ("PAPEL EXEMPLO", "48181000", "")]
HINT = "NCM é o código do tipo de produto. Nesta nota, "

# as linhas da lista e as dos Ignorados, as escolhas abertas (de qual linha) e o que cada Ignorar diz que abre
STATE = """() => { const d = document.querySelector('dialog[open]'), li = [...d.querySelectorAll('.nfce-li')], n = (l) => Number(l.dataset.nfceLi);
  return { lista: li.filter((l) => !l.closest('.nfce-ign-group')).map(n), fora: li.filter((l) => l.closest('.nfce-ign-group')).map(n), desmarcados: li.filter((l) => l.classList.contains('off')).map(n),
    ops: [...d.querySelectorAll('.nfce-dur-ops')].map((o) => [o.classList.contains('nfce-ign-ops') ? 'ignorar' : 'repor', n(o.closest('.nfce-li'))]),
    abre: Object.fromEntries(li.map((l) => [n(l), l.querySelector('.nfce-dest[data-d="ignorar"]').getAttribute('aria-expanded')])),
    marcas: Object.fromEntries(li.flatMap((l) => [...l.querySelectorAll('.nfce-tag.outside')].map((t) => [n(l), t.textContent.trim()]))) }; }"""
# as duas escolhas: o tamanho, o lugar, o texto e o ícone inteiros, a letra de sempre e a dica dentro da linha
MEASURE_JS = """(idx) => { const d = document.querySelector('dialog[open]'), li = d.querySelector(`[data-nfce-li="${idx}"]`), o = li.querySelector('.nfce-ign-ops'), r = (e) => e.getBoundingClientRect(), z = Math.round, L = r(li), t = (e) => e.textContent.replace(/\\s+/g, ' ').trim();
  const bs = [...o.querySelectorAll('.pick-grid > .pk')], seg = r(li.querySelector('.nfce-dest-seg')), p = o.querySelector('.help'), G = r(o);
  const cabe = (b) => { const g = document.createRange(), x = r(b); g.selectNodeContents(b); const q = g.getBoundingClientRect(); return q.left >= x.left + 5.5 && q.right <= x.right - 5.5 && b.scrollWidth <= b.clientWidth + 1 && b.scrollHeight <= b.clientHeight + 1 && x.left >= L.left && x.right <= L.right + 0.5; };
  const txt = (b) => { const g = document.createRange(); g.selectNodeContents(b.querySelector('span')); return g; };
  const ign = li.querySelector('.nfce-dest[data-d="ignorar"]'), cor = document.createElement('i'); cor.style.color = 'var(--tag-edge)'; d.append(cor); const edge = getComputedStyle(cor).color; cor.remove();
  return { linhas: bs.map((b) => new Set([...txt(b).getClientRects()].map((q) => z(q.top))).size), junto: bs.every((b) => Math.abs(txt(b).getBoundingClientRect().left - r(b.querySelector('svg')).right - 6) <= 2),
    borda: getComputedStyle(ign).borderTopColor === edge && getComputedStyle(li.querySelector('.nfce-dest:not(.on, [data-d="ignorar"])')).borderTopColor !== edge,
    textos: bs.map(t), icones: bs.map((b) => { const s = b.querySelector('svg'); return s.getClientRects().length ? s.querySelector('use').getAttribute('href') : ''; }), altos: [...new Set(bs.map((b) => z(r(b).height)))],
    larguras: bs.map((b) => z(r(b).width)), tops: bs.map((b) => z(r(b).top)), lefts: bs.map((b) => z(r(b).left)), cabe: bs.every(cabe), letra: [...new Set(bs.map((b) => getComputedStyle(b).fontSize))], grade: [z(G.left), z(G.right)], fim: z(Math.max(...bs.map((b) => r(b).right))),
    tres: [z(seg.left), z(seg.right)], embaixo: r(bs[0]).top >= seg.bottom - 0.5, dica: t(p), dicaLetra: getComputedStyle(p).fontSize, dicaCabe: r(p).right <= L.right + 0.5 && r(p).bottom <= L.bottom,
    sobra: d.scrollWidth <= d.clientWidth + 1 && document.documentElement.scrollWidth <= innerWidth }; }"""
TOP = "(i) => Math.round(document.querySelector(`dialog[open] [data-nfce-li='${i}']`).getBoundingClientRect().top)"
IN_MIDDLE = "(i) => document.querySelector(`dialog[open] [data-nfce-li='${i}']`).scrollIntoView({ block: 'center' })"


def xml():
    det = "".join(f'<det nItem="{i}"><prod><cProd>{i}</cProd><cEAN>{e or "SEM GTIN"}</cEAN><xProd>{n}</xProd><NCM>{c}</NCM><uCom>UN</uCom><qCom>1</qCom>'
                  f'<vUnCom>5.00</vUnCom><vProd>5.00</vProd></prod></det>' for i, (n, c, e) in enumerate(PRODUCTS_LIST, 1))
    return (f'<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe"><NFe><infNFe Id="NFe{KEY}"><ide><dhEmi>2026-11-03T10:00:00-03:00</dhEmi><nNF>12345</nNF>'
            f'<mod>55</mod></ide><emit><xNome>Mercado Exemplo</xNome></emit>{det}<total><ICMSTot><vNF>50.00</vNF></ICMSTot></total></infNFe></NFe></nfeProc>')


async def read(pg, file):
    if not await pg.locator("dialog[open] #nfce-file").count():
        await pg.evaluate("() => window.INV_T.openFiscalReceipt()")
        await pg.wait_for_selector("dialog[open] #nfce-file", state="attached")
        await pg.wait_for_timeout(300)
    await pg.set_input_files("dialog[open] #nfce-file", file)
    await pg.wait_for_selector("dialog[open] .nfce-li")
    await pg.wait_for_timeout(300)


async def did_notify(pg, txt):
    try:
        await pg.wait_for_function("(t) => [...document.querySelectorAll('#toasts .tmsg')].some((m) => m.textContent === t)", arg=txt, timeout=6000)
        return txt
    except Exception:
        return await pg.evaluate("() => [...document.querySelectorAll('#toasts .tmsg')].map((m) => m.textContent)")


async def revision(r, b, file, size, theme_name):
    tag = f"[{size} {theme_name}]"
    rule_list = lambda: r.api("GET", "api/data")["settings"]["nfce_ignorar"]  # noqa: E731
    r.app.request("PUT", "api/settings", {"nfce_ignorar": []})
    ctx, pg = await r.page(b, size, theme_name, without_csp=True)
    await r.on_the_inside(pg, "#/", "#view")
    await read(pg, file)
    state = lambda: pg.evaluate(STATE)  # noqa: E731
    bt = lambda i, d: pg.locator(f'dialog[open] [data-nfce-li="{i}"] .nfce-dest[data-d="{d}"]')  # noqa: E731
    choice = lambda i, a: pg.locator(f'dialog[open] [data-nfce-li="{i}"] [data-nfce="{a}"]')  # noqa: E731

    # o Ignorar diz que abre só onde há o NCM: nem os zeros nem os noves são um
    e = await state()
    r.eq([i for i, v in e["abre"].items() if v is None], [str(CANDLE), str(TOTE)], f"{tag} o Ignorar vai direto só nos dois sem o NCM")
    # abre embaixo dos três botões, sem gravar nada, com a linha e o foco no lugar
    await pg.evaluate(IN_MIDDLE, LETTUCE)
    await pg.wait_for_timeout(150)
    t0 = await pg.evaluate(TOP, LETTUCE)
    await bt(LETTUCE, "ignorar").click()
    await pg.wait_for_selector("dialog[open] .nfce-ign-ops")
    await pg.wait_for_timeout(200)
    e = await state()
    r.eq([e["ops"], e["abre"][str(LETTUCE)], e["fora"], rule_list()], [[["ignorar", LETTUCE]], "true", [], []], f"{tag} o Ignorar abre as escolhas, e nada muda antes de escolher")
    r.check(abs(await pg.evaluate(TOP, LETTUCE) - t0) <= 1, f"{tag} a linha fica no lugar")
    r.check(await bt(LETTUCE, "ignorar").evaluate("(x) => x === document.activeElement"), f"{tag} o foco continua no Ignorar")
    m = await pg.evaluate(MEASURE_JS, LETTUCE)
    r.eq([m["textos"], m["icones"]], [["Só este produto", f"Todo o NCM {POINTS_LIST}"], ["#i-tag", "#i-receipt"]], f"{tag} as duas escolhas, com o ícone de cada uma")
    r.eq([m["altos"], m["letra"], m["cabe"], m["sobra"]], [[50], ["14px"], True, True], f"{tag} 50 px, a letra das outras escolhas, nada cortado")
    single = size == "estreito"  # 320 px: uma embaixo da outra
    r.check(abs(m["larguras"][0] - m["larguras"][1]) <= 1 and (m["lefts"][0] == m["lefts"][1] and m["tops"][1] - m["tops"][0] == 58 if single else m["tops"][0] == m["tops"][1]), f"{tag} do mesmo tamanho, alinhadas ({m})")
    r.check(m["lefts"][0] == m["grade"][0] and abs(m["fim"] - m["grade"][1]) <= 1 and m["embaixo"] and (size == "pc" or [m["lefts"][0], m["fim"]] == m["tres"]), f"{tag} na largura toda, embaixo dos três botões")
    r.eq([m["linhas"], m["junto"], m["borda"]], [[1, 2] if size == "c390" else [1, 1], True, True], f"{tag} o ícone ao lado do texto, também em duas linhas, e o Ignorar aberto com a borda na cor do app")
    r.eq([m["dica"], m["dicaLetra"], m["dicaCabe"]], [HINT + "2 itens têm esse.", "13px", True], f"{tag} a dica diz o que é e quantos têm")
    await r.shot(pg, f"escolhas-{size}-{theme_name}")
    # tocar de novo fecha; uma linha aberta de cada vez, também com o Quando repor; Consumível ou Item fecha
    await bt(LETTUCE, "ignorar").click()
    e = await state()
    r.eq([e["ops"], e["abre"][str(LETTUCE)]], [[], "false"], f"{tag} tocar de novo fecha")
    steps = []
    for target in (choice(BEANS, "dur"), bt(LETTUCE, "ignorar"), bt(RICE, "ignorar"), choice(BEANS, "dur"), choice(BEANS, "dur"), bt(RICE, "ignorar"), bt(RICE, "item"), bt(RICE, "consumivel")):
        await target.click()
        steps.append((await state())["ops"])
    r.eq(steps, [[["repor", BEANS]], [["ignorar", LETTUCE]], [["ignorar", RICE]], [["repor", BEANS]], [], [["ignorar", RICE]], [], []], f"{tag} uma aberta de cada vez, e o Item fecha")

    # todo o NCM: os dois vão, os 8 números ficam na lista e a linha de baixo não sai do lugar
    await pg.evaluate(IN_MIDDLE, LETTUCE)
    await bt(LETTUCE, "ignorar").click()
    await pg.wait_for_selector("dialog[open] .nfce-ign-ops")
    await pg.wait_for_timeout(200)
    t0 = await pg.evaluate(TOP, RICE)
    await choice(LETTUCE, "ign-ncm").click()
    notice = f"NCM {POINTS_LIST} · 2 itens"
    r.eq(await did_notify(pg, f"Nunca controlar: {notice}"), f"Nunca controlar: {notice}", f"{tag} o aviso com o NCM e quantos foram")
    e = await state()
    r.eq([e["fora"], e["desmarcados"], e["ops"], rule_list()], [[LETTUCE, ARUGULA], [LETTUCE, ARUGULA], [], [NCM]], f"{tag} todo o NCM: os dois nos Ignorados, e os 8 números no Nunca controlar")
    r.check(abs(await pg.evaluate(TOP, RICE) - t0) <= 1, f"{tag} a linha de baixo fica no lugar")
    r.eq(e["marcas"], {str(LETTUCE): f"NCM {POINTS_LIST}", str(ARUGULA): f"NCM {POINTS_LIST}"}, f"{tag} nos Ignorados, a linha diz o NCM que pegou")
    await pg.locator("dialog[open] .nfce-ign-group > .lbl").click()
    await pg.locator(f'dialog[open] [data-nfce-li="{ARUGULA}"]').scroll_into_view_if_needed()
    await pg.wait_for_timeout(200)
    r.check(await pg.evaluate("() => [...document.querySelectorAll('dialog[open] .nfce-ign-group .nfce-li')].every((l) => { const L = l.getBoundingClientRect(), t = l.querySelector('.nfce-tag.outside').getBoundingClientRect(); return t.width > 0 && t.left >= L.left && t.right <= L.right; })"), f"{tag} a marca à vista, dentro da linha")
    await r.shot(pg, f"ignorados-{size}-{theme_name}")
    # Consumível num deles devolve os dois e limpa a lista
    await bt(ARUGULA, "consumivel").click()
    r.eq(await did_notify(pg, f"Voltou a controlar: {notice}"), f"Voltou a controlar: {notice}", f"{tag} o aviso da volta diz o NCM e quantos voltaram")
    e = await state()
    r.eq([e["fora"], e["desmarcados"], e["marcas"], rule_list()], [[], [], {}, []], f"{tag} um que volta solta os dois, marcados, e a lista fica vazia")

    # só este produto: vai um, pelo nome; depois o NCM pelo outro: o primeiro fica com as duas regras e volta de vez
    await bt(LETTUCE, "ignorar").click()
    await choice(LETTUCE, "ign-so").click()
    r.eq(await did_notify(pg, "Nunca controlar: Alface Exemplo"), "Nunca controlar: Alface Exemplo", f"{tag} só este produto: o aviso com o nome")
    e = await state()
    r.eq([e["fora"], e["marcas"], rule_list()], [[LETTUCE], {}, ["Alface Exemplo"]], f"{tag} só este produto leva um, sem a marca do NCM")
    await bt(ARUGULA, "ignorar").click()
    r.check((await pg.text_content("dialog[open] .nfce-ign-ops .help")).endswith("2 itens têm esse."), f"{tag} a dica conta também o que já está ignorado")
    await choice(ARUGULA, "ign-ncm").click()
    await pg.wait_for_function("() => document.querySelectorAll('dialog[open] .nfce-ign-group .nfce-li').length === 2", timeout=6000)
    e = await state()
    r.eq([rule_list(), sorted(e["marcas"])], [["Alface Exemplo", NCM], [str(LETTUCE), str(ARUGULA)]], f"{tag} com as duas regras, a linha também diz o NCM")
    await bt(LETTUCE, "item").click()
    await pg.wait_for_function("() => !document.querySelector('dialog[open] .nfce-ign-group')", timeout=6000)
    r.eq([(await state())["fora"], rule_list()], [[], []], f"{tag} voltar tira as duas regras: nada sobra na lista")

    # sem o NCM, um toque só; com um só do NCM, a frase e o aviso no singular; com o código de barras, é ele que fica na lista
    await bt(CANDLE, "ignorar").click()
    r.eq(await did_notify(pg, "Nunca controlar: Vela Exemplo"), "Nunca controlar: Vela Exemplo", f"{tag} sem o NCM, um toque só")
    r.eq([(await state())["fora"], rule_list()], [[CANDLE], ["Vela Exemplo"]], f"{tag} e o nome vai para a lista")
    await bt(RICE, "ignorar").click()
    r.eq((await pg.text_content("dialog[open] .nfce-ign-ops .help")).strip(), HINT + "só este item tem esse.", f"{tag} com um só, a dica no singular")
    await choice(RICE, "ign-ncm").click()
    r.eq(await did_notify(pg, "Nunca controlar: NCM 1006.30.21 · 1 item"), "Nunca controlar: NCM 1006.30.21 · 1 item", f"{tag} o aviso no singular")
    await bt(RICE, "consumivel").click()
    await did_notify(pg, "Voltou a controlar: NCM 1006.30.21 · 1 item")
    await bt(RICE, "ignorar").click()
    await choice(RICE, "ign-so").click()
    await did_notify(pg, "Nunca controlar: Arroz Exemplo")
    r.eq(rule_list(), ["Vela Exemplo", EAN], f"{tag} só este produto, com o código de barras: vai o código")

    # a mesma nota outra vez: o servidor já traz os do NCM fora, com a marca
    r.app.request("PUT", "api/settings", {"nfce_ignorar": [NCM]})
    await pg.reload()
    await ctx.close()
    ctx, pg = await r.page(b, size, theme_name, without_csp=True)
    await r.on_the_inside(pg, "#/", "#view")
    await read(pg, file)
    e = await pg.evaluate(STATE)
    r.eq([e["fora"], e["desmarcados"], sorted(e["marcas"].values())], [[LETTUCE, ARUGULA], [LETTUCE, ARUGULA], [f"NCM {POINTS_LIST}"] * 2], f"{tag} na próxima nota, os do NCM já vêm fora, com a marca")
    await ctx.close()


async def configurations(r, b, size):
    """O Nunca controlar: os 8 números com os pontos (na lista, no X e nos avisos); com menos números, como a pessoa escreveu."""
    r.app.request("PUT", "api/settings", {"nfce_ignorar": [NCM, "070519", EAN, "pão francês"]})
    ctx, pg = await r.page(b, size, "dark")
    await r.open(pg, "#/mais/opcoes", "#p-nfce")
    item_list = lambda: pg.evaluate("() => [...document.querySelectorAll('#p-nfce .nfce-ign-l li')].map((l) => [l.querySelector('.nfce-ign-t').textContent.replace(/\\s+/g, ' ').trim(), l.querySelector('button').getAttribute('aria-label')])")  # noqa: E731
    r.eq(await item_list(), [[f"{POINTS_LIST} NCM", f"Tirar {POINTS_LIST}"], ["070519 NCM", "Tirar 070519"], [f"{EAN} código de barras", f"Tirar {EAN}"], ["pão francês", "Tirar pão francês"]], f"[{size}] o NCM com os pontos")
    await pg.evaluate("document.querySelector('#p-nfce').scrollIntoView({ block: 'center' })")
    await r.shot(pg, f"lista-{size}")
    await pg.click(f'#p-nfce [aria-label="Tirar {POINTS_LIST}"]')
    r.eq(await did_notify(pg, f"Tirado: {POINTS_LIST}"), f"Tirado: {POINTS_LIST}", f"[{size}] o aviso de tirar")
    await pg.fill("#nfce-ign-in", NCM)
    await pg.click('[data-act="nfce-ign-add"]')
    r.eq(await did_notify(pg, f"Adicionado: {POINTS_LIST}"), f"Adicionado: {POINTS_LIST}", f"[{size}] o aviso de adicionar, escrito sem os pontos")
    r.eq([(await item_list())[-1][0], r.api("GET", "api/data")["settings"]["nfce_ignorar"][-1]], [f"{POINTS_LIST} NCM", NCM], f"[{size}] na lista com os pontos, guardado só com os números")
    await pg.fill("#nfce-ign-in", POINTS_LIST)
    await pg.click('[data-act="nfce-ign-add"]')
    r.eq(await did_notify(pg, "Já está na lista."), "Já está na lista.", f"[{size}] escrito com os pontos, é o mesmo")
    await ctx.close()


async def body(r, p):
    r.start(search=False)
    r.app.request("PUT", "api/settings", {"consumiveis": True, "nfce_ignorar": []})
    file = os.path.join(tempfile.mkdtemp(), "nota.xml")
    with open(file, "w", encoding="utf-8") as f:
        f.write(xml())
    b = await r.browser(p)
    for size, theme_name in (("estreito", "dark"), ("c390", "light"), ("c390", "dark"), ("pc", "light"), ("pc", "dark")):
        await revision(r, b, file, size, theme_name)
    for size in ("c390", "pc"):
        await configurations(r, b, size)
    r.app.request("PUT", "api/settings", {"nfce_ignorar": []})
    await b.close()


main("nfce_ncm", body)
