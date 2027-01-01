# ResolvIA, com o navegador, no celular (390 e 320 px) e no computador: o pé da janela sempre à vista (o Adicionar, o Salvar e a lixeira), o Novo
# item com Mais detalhes, o Adiar nos Atrasados, o Repete Todo ano e De meses em meses, o Quando avisar, o Criar backup sozinho e os Apagados.
import os, shutil, subprocess, time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright
REPO = os.environ.get("E2E_RESOLVIA", "")
SP = os.environ["E2E_TMP"]
HA_PORT = os.environ.get("E2E_HA_PORT", "8123")
APP_PORT = os.environ.get("E2E_APP_PORT", "8099")
TZ = "America/Sao_Paulo"
DATA, SHARE = f"{SP}/rvid-data", f"{SP}/rvid-share"
for d in (DATA, SHARE): shutil.rmtree(d, ignore_errors=True)
os.makedirs(SHARE); os.makedirs(f"{SP}/shots", exist_ok=True)
with open(f"{SP}/rvid_fake.log", "w") as exit_:
    fake = subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, FAKE_HA_TOKEN="test", FAKE_HA_PORT=HA_PORT, TZ=TZ), stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(0.6)
with open(f"{SP}/rvid_app.log", "w") as exit_:
    app = subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=dict(os.environ, TZ=TZ, RESOLVIA_DEV="1", HA_WS_URL=f"ws://127.0.0.1:{HA_PORT}/api/websocket", HA_TOKEN="test", DATA_DIR=DATA, SHARE_DIR=SHARE, PORT=APP_PORT, RESOLVIA_BACKUP_MS="3600000", RESOLVIA_LIVRE="1e12"), stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(1.0)
URL = f"http://127.0.0.1:{APP_PORT}/"
HOME = "todo.casa"
passed, failed = 0, []
def check(c, label):
    global passed
    label = label.replace("\n", " ")
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c: passed += 1
    else: failed.append(label)
WS = """(m) => new Promise((res) => { const ws = new WebSocket(location.origin.replace('http', 'ws') + '/ws'); ws.onopen = () => ws.send(JSON.stringify({ id: 1, ...m })); ws.onmessage = (e) => { const r = JSON.parse(e.data); if (r.type === 'result') { res(r); ws.close(); } }; })"""
day = lambda n: (datetime.now(ZoneInfo(TZ)) + timedelta(days=n)).strftime("%Y-%m-%d")
br = lambda d: f"{d[8:]}/{d[5:7]}/{d[:4]}"
# o pé: encostado no fim da janela, na largura toda, com o fundo dela, e o botão dentro da tela e por cima do que rola
PE = """(el) => { const s = el.shadowRoot.querySelector('.sheet'), p = s.querySelector(':scope > .sheet-actions'), r = s.getBoundingClientRect(), q = p.getBoundingClientRect();
  const b = p.querySelector('.btn.primary').getBoundingClientRect(), no = el.shadowRoot.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2);
  return {rola: s.scrollHeight - s.clientHeight, fim: Math.round(r.bottom - q.bottom), dentro: b.top >= r.top && b.bottom <= innerHeight, toca: !!no && !!no.closest('.btn.primary'),
    lados: [Math.round(q.left - r.left), Math.round(r.right - q.right)], fundo: getComputedStyle(p).backgroundColor === getComputedStyle(s).backgroundColor, folga: Math.round(r.bottom - b.bottom),
    ultimo: s.lastElementChild === p}; }"""
ROW = """(el) => getComputedStyle(el.shadowRoot.querySelector('.sheet > .sheet-actions')).boxShadow"""
# o vão entre o último campo e os botões, com a janela no fim
GAP = """(el) => { const s = el.shadowRoot.querySelector('.sheet'); s.scrollTop = s.scrollHeight; const p = s.querySelector(':scope > .sheet-actions'); let a = p.previousElementSibling;
  while (a && !a.offsetHeight) a = a.previousElementSibling; if (a.classList.contains('detail-fields')) { a = [...a.children].filter((x) => x.offsetHeight).pop(); }
  return Math.round(p.querySelector('.btn').getBoundingClientRect().top - a.getBoundingClientRect().bottom); }"""
FITS = """(el, sel) => [...el.shadowRoot.querySelectorAll(sel)].every((x) => { const r = x.getBoundingClientRect(), s = x.closest('.sheet, .panel').getBoundingClientRect(); return r.left >= s.left && r.right <= s.right + 0.5 && x.scrollWidth <= x.clientWidth + 1; })"""


def correct_foot(x):
    return x["fim"] == 0 and x["dentro"] and x["toca"] and x["lados"] == [0, 0] and x["fundo"] and x["folga"] == 22 and x["ultimo"]


def screen(b, w, h, theme_name):
    phone_num = w < 700
    tag = f"{w} px"
    ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=theme_name, has_touch=phone_num, is_mobile=phone_num, device_scale_factor=2 if phone_num else 1, timezone_id=TZ)
    ctx.set_default_timeout(8000)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    a = pg.locator("resolvia-panel")
    ws = lambda m: pg.evaluate(WS, m)
    photo = lambda name: pg.screenshot(path=f"{SP}/shots/rvid-{name}-{w}.png")
    svc = lambda service, data, item_list=HOME: ws({"type": "call_service", "domain": "todo", "service": service, "service_data": data, "target": {"entity_id": item_list}})
    items = lambda item_list=HOME: (ws({"type": "todo/item/list", "entity_id": item_list}).get("result") or {}).get("items", [])
    finds = lambda name, item_list=HOME: next((i for i in items(item_list) if i["summary"] == name and i["status"] == "needs_action"), None)
    goes = lambda path: (a.evaluate("(el, p) => el._go(p)", path), pg.wait_for_timeout(500))
    opens = lambda: (a.evaluate("(el) => el._openAdd('todo.casa')"), pg.wait_for_timeout(450))
    edits = lambda name: (a.evaluate("(el, n) => { const l = el._list('todo.casa'); el._openEdit(l, l.items.find((i) => i.summary === n)); }", name), pg.wait_for_timeout(450))
    closes = lambda: (a.evaluate("(el) => el._closeSheet()"), pg.wait_for_timeout(350))
    sheet = a.locator(".sheet")
    pg.goto(URL)
    a.locator(".page-title").first.wait_for()
    ws({"type": "resolvia/prefs/set_app", "prefs": {"repeat_on": True, "points_on": True, "rooms_on": True}})
    pg.reload(); a.locator(".page-title").first.wait_for(); pg.wait_for_timeout(900)

    # ---- Nova tarefa: a Tarefa, a Lista e o Prazo, sem rolar; o resto em Mais detalhes
    opens()
    fields = lambda: [t.split("\n")[0].strip() for t in sheet.locator(".flabel:visible").all_inner_texts()]
    check(fields() == ["Tarefa", "Lista", "Prazo"], f"{tag}: a Nova tarefa abre com a Tarefa, a Lista e o Prazo ({fields()})")
    line = sheet.locator(".detail-line")
    check(line.count() == 1 and line.get_attribute("aria-expanded") == "false" and line.inner_text().strip() == "Mais detalhes", f"{tag}: Mais detalhes, fechado")
    sides = sheet.evaluate("(s) => ['.flabel[aria-expanded]', '.detail-line'].map((q) => { const r = s.querySelector(q).getBoundingClientRect(), i = s.querySelector(q + ' .lbl-ic').getBoundingClientRect(); return [Math.round(i.left), Math.round(r.right)]; })")
    check(sides[0] == sides[1], f"{tag}: Mais detalhes alinhado com os outros campos ({sides})")
    x = a.evaluate(PE)
    check(correct_foot(x), f"{tag}: o pé da Nova tarefa no fim da janela ({x})")
    if h >= 700: check(x["rola"] <= 0, f"{tag}: a Nova tarefa cabe na tela, sem rolar ({x['rola']})")
    v = a.evaluate(GAP)
    check(v == 8, f"{tag}: fechado, 8 px da linha de 40 px até os botões, 19 do texto dela ({v})")
    photo("novo")
    line.click(); pg.wait_for_timeout(300)
    inside = fields()
    check(inside[:3] == ["Tarefa", "Lista", "Prazo"] and "Repete" in inside and "Observações" in inside and "Anexos" in inside, f"{tag}: aberto, os outros campos ({inside})")
    pg.wait_for_timeout(200)
    x = a.evaluate(PE)
    check(correct_foot(x) and x["rola"] > 100, f"{tag}: com tudo aberto a janela rola e os botões continuam à vista ({x})")
    before = a.evaluate(ROW)
    photo("novo-aberto")
    v = a.evaluate(GAP)
    pg.wait_for_timeout(250)
    check(17 <= v <= 19, f"{tag}: 18 px do último campo aos botões ({v})")
    check(before != a.evaluate(ROW) and correct_foot(a.evaluate(PE)), f"{tag}: a linha em cima do pé só enquanto há mais para baixo")
    closes()
    pg.reload(); a.locator(".page-title").first.wait_for(); pg.wait_for_timeout(900)
    opens()
    check(sheet.locator(".detail-line").get_attribute("aria-expanded") == "true", f"{tag}: o aparelho lembra que Mais detalhes estava aberto")

    # ---- Fechar tudo e Abrir tudo: o Mais detalhes vai junto, e os campos de dentro dele também
    everything = sheet.locator(".sheet-head .fold-all-button")
    open_items = lambda: sheet.locator(".flabel[aria-expanded=true]:visible, .detail-line[aria-expanded=true]").count()
    everything.click(); pg.wait_for_timeout(350)
    check(open_items() == 0 and sheet.locator(".detail-line").get_attribute("aria-expanded") == "false", f"{tag}: Fechar tudo fecha também o Mais detalhes ({open_items()})")
    everything.click(); pg.wait_for_timeout(350)
    closed = sheet.locator(".flabel[aria-expanded=false]").count()
    check(sheet.locator(".detail-line").get_attribute("aria-expanded") == "true" and closed == 0, f"{tag}: Abrir tudo abre o Mais detalhes e o que há dentro ({closed} fechados)")

    # ---- Repete: Todo ano e De meses em meses
    mode = lambda name: (sheet.locator(".rep-modes .pick", has_text=name).click(), pg.wait_for_timeout(250))
    name = f"Pagar o seguro {w}"
    sheet.locator("textarea").first.fill(name)
    # sem o dia, o Salvar não vai: o campo abre, também com o Mais detalhes fechado, e diz o que falta
    asks = lambda: (sheet.locator(".sheet-actions .btn.primary").click(), pg.wait_for_timeout(400))
    missing = sheet.locator("#missing-repete")
    sees = lambda: missing.count() == 1 and missing.evaluate("(e) => { const r = e.getBoundingClientRect(), n = e.getRootNode().elementFromPoint(r.left + 20, r.top + r.height / 2); return !!n && (n === e || e.contains(n)); }")
    mode("Dias da semana")
    sheet.locator(".wdp.on").click(); pg.wait_for_timeout(200)
    sheet.locator(".detail-line").click(); pg.wait_for_timeout(300)
    asks()
    check(sheet.count() == 1 and not finds(name) and missing.inner_text().strip() == "Escolha o dia da semana.", f"{tag}: Dias da semana sem nenhum dia: não salva, e diz o que falta")
    check(sheet.locator(".detail-line").get_attribute("aria-expanded") == "true" and sees(), f"{tag}: o Mais detalhes abre, e o aviso fica à vista")
    photo("repete-falta")
    sheet.locator(".wdp").nth(1).click(); pg.wait_for_timeout(200)
    check(missing.count() == 0, f"{tag}: escolhido o dia, o aviso sai")
    mode("Todo mês")
    sheet.locator(".time-row input.num").fill(""); pg.wait_for_timeout(200)
    asks()
    check(not finds(name) and missing.inner_text().strip() == "Escreva o dia." and sees(), f"{tag}: Todo mês sem o dia: também diz o que falta")
    check(sheet.locator(".time-row input.num").get_attribute("aria-invalid") == "true", f"{tag}: o campo vazio fica com a borda vermelha")
    mode("Todo ano")
    nums = sheet.locator(".time-row input.num")
    nums.first.fill("10")
    sheet.locator("select.rep-month").select_option("1"); pg.wait_for_timeout(250)
    nxt = a.evaluate("(el) => el._form.date")
    check(nxt and nxt[5:] == "01-10", f"{tag}: Todo ano: o prazo já no próximo dia 10 de janeiro ({nxt})")
    check(a.evaluate(FITS, ".rep-modes .pick, .time-row > *"), f"{tag}: Todo ano: nada passa da janela")
    sheet.locator(".rep-modes").scroll_into_view_if_needed()
    photo("repete-ano")
    sheet.locator(".detail-line").click(); pg.wait_for_timeout(300)
    says = " ".join(sheet.locator(".detail-line").inner_text().split())
    check(says == "Mais detalhes · Repete todo dia 10 de janeiro", f"{tag}: fechado, a linha diz o que há ({says})")
    photo("novo-diz")
    sheet.locator(".sheet-actions .btn.primary").click(); pg.wait_for_timeout(700)
    check(sheet.count() == 0 and (finds(name) or {}).get("due") == nxt, f"{tag}: adicionado com o prazo da repetição ({finds(name)})")
    rule_def = lambda n: a.evaluate("(el, n) => el._rules.find((r) => r.summary === n) || {}", n)
    r = rule_def(name)
    check((r.get("tipo"), r.get("dia"), r.get("mes")) == ("ano", 10, 1), f"{tag}: a regra de todo ano ({r})")
    edits(name)
    order = fields()
    check(sheet.locator(".detail-line").count() == 0 and order.index("Repete") < order.index("Prazo"), f"{tag}: no Editar, os campos como sempre ({order})")
    check(correct_foot(a.evaluate(PE)), f"{tag}: o pé do Editar, com a lixeira ({a.evaluate(PE)})")
    photo("editar")
    mode("De meses em meses")
    check(nums.count() == 2 and nums.first.input_value() == "6" and nums.nth(1).input_value() == "10", f"{tag}: De meses em meses começa em 6, no dia do prazo")
    check(a.evaluate(FITS, ".rep-modes .pick, .time-row > *"), f"{tag}: De meses em meses: nada passa da janela")
    sheet.locator(".rep-modes").scroll_into_view_if_needed()
    photo("repete-meses")
    sheet.locator(".sheet-actions .btn.primary").click(); pg.wait_for_timeout(700)
    r = rule_def(name)
    check((r.get("tipo"), r.get("cada"), r.get("dia")) == ("meses", 6, 10), f"{tag}: a regra de seis em seis meses ({r})")
    # ---- o X pergunta: na janela, com a repetição mudada; nas Opções, antes de parar de repetir
    edits(name)
    mode("Todo mês")
    sheet.locator(".sheet-head .icon-btn[aria-label=Fechar]").click(); pg.wait_for_timeout(300)
    check(a.locator("#leave-t").inner_text() == "Salvar as mudanças?", f"{tag}: o X com a repetição mudada pergunta")
    a.locator(".leave-discard").click(); pg.wait_for_timeout(400)
    check(sheet.count() == 0 and rule_def(name).get("tipo") == "meses", f"{tag}: Descartar deixa a repetição de antes")
    goes("/config/opcoes")
    stop = a.locator("#repeat .row", has_text=name).locator("[aria-label='Parar de repetir']")
    stop.scroll_into_view_if_needed(); stop.click(); pg.wait_for_timeout(400)
    check(sheet.locator("h3").inner_text().strip() == "Parar de repetir?" and rule_def(name).get("tipo") == "meses", f"{tag}: o X das Opções pergunta antes")
    photo("repete-parar")
    sheet.locator(".btn", has_text="Cancelar").click(); pg.wait_for_timeout(400)
    check(sheet.count() == 0 and rule_def(name).get("tipo") == "meses", f"{tag}: Cancelar deixa a repetição")
    stop.click(); pg.wait_for_timeout(400)
    sheet.locator(".btn.primary").click(); pg.wait_for_timeout(700)
    check(sheet.count() == 0 and not rule_def(name) and finds(name), f"{tag}: confirmado, para de repetir, e a tarefa fica")

    # ---- Adiar, no cartão Atrasados
    afternoon = f"Levar o carro {w}"
    svc("add_item", {"item": afternoon, "due_date": day(-2)}); pg.wait_for_timeout(500)
    svc("add_item", {"item": f"Regar as plantas {w}", "due_date": day(1)})
    goes(""); pg.wait_for_timeout(500)
    row = a.locator(".due-group[data-card=late] .item", has_text=afternoon)
    check(row.locator(".snooze").count() == 1 and a.locator(".due-group[data-card=tomorrow] .snooze").count() == 0, f"{tag}: Adiar só nos Atrasados")
    m = row.locator(".snooze").evaluate("(e) => { const r = e.getBoundingClientRect(), i = e.closest('.item').getBoundingClientRect(), cs = getComputedStyle(e); return [Math.round(r.height), r.left >= i.left && r.right <= i.right, cs.fontSize, cs.borderTopWidth]; }")
    check(m[0] == 36 and m[1] and m[2] == "14px", f"{tag}: o Adiar pequeno, dentro da linha ({m})")
    clipped = row.locator(".chip, .tag, .meta > *").evaluate_all("(l) => l.filter((e) => e.scrollWidth > e.clientWidth + 1 || [...e.querySelectorAll('span')].some((s) => s.scrollWidth > s.clientWidth + 1)).map((e) => e.textContent.trim())")
    check(not clipped, f"{tag}: a lista e o prazo inteiros ao lado do Adiar ({clipped})")
    row.scroll_into_view_if_needed(); photo("atrasados")
    row.locator(".snooze").click(); pg.wait_for_timeout(400)
    ops = [t.strip() for t in sheet.locator(".pick").all_inner_texts()]
    check(ops[0] == "Amanhã" and ops[-1] == "Outra data" and "Hoje" not in ops, f"{tag}: as datas do Adiar ({ops})")
    photo("adiar")
    sheet.locator(".pick", has_text="Amanhã").click(); pg.wait_for_timeout(600)
    check(finds(afternoon)["due"] == day(1) and "Adiado para amanhã" in a.locator(".toast").inner_text(), f"{tag}: adiado para amanhã, com o aviso ({a.locator('.toast').inner_text()})")
    a.locator(".toast button").click(); pg.wait_for_timeout(600)
    check(finds(afternoon)["due"] == day(-2), f"{tag}: o Desfazer devolve o prazo")
    row.locator(".snooze").click(); pg.wait_for_timeout(300)
    sheet.locator(".pick", has_text="Outra data").click(); pg.wait_for_timeout(300)
    check(sheet.locator(".cal").count() == 1, f"{tag}: Outra data abre o calendário")
    photo("adiar-cal"); closes()

    # ---- Quando avisar
    a.evaluate("(el) => el._saveAppPrefs({ due_alert: true, due_alert_days: null })")
    goes("/config/opcoes"); pg.wait_for_timeout(500)
    block = a.locator(".field:has(> #warning-before)")
    esc = lambda: [t.strip() for t in block.locator(".pick.on").all_inner_texts()]
    days = lambda: a.evaluate("(el) => el._app('due_alert_days', 0) || 0")
    check([t.strip() for t in block.locator(".pick").all_inner_texts()] == ["No dia", "Na véspera", "3 dias antes", "Outro"] and esc() == ["No dia"], f"{tag}: Quando avisar, no dia ({esc()})")
    block.locator(".pick", has_text="Na véspera").click(); pg.wait_for_timeout(500)
    check(esc() == ["Na véspera"] and days() == 1 and "o que vence amanhã" in block.inner_text(), f"{tag}: Na véspera ({days()})")
    block.locator(".pick", has_text="Outro").click(); pg.wait_for_timeout(300)
    n = block.locator("input.num"); n.fill("5"); n.blur(); pg.wait_for_timeout(500)
    check(esc() == ["Outro"] and days() == 5 and "em 5 dias" in block.inner_text(), f"{tag}: Outro, 5 dias antes ({days()})")
    block.scroll_into_view_if_needed(); photo("avisar")
    block.locator(".pick", has_text="No dia").click(); pg.wait_for_timeout(500)
    check(esc() == ["No dia"] and days() == 0 and n.count() == 0, f"{tag}: de volta para o dia")

    # ---- Dados: Criar backup sozinho e os Apagados, com tudo o que o item tinha
    goes("/config/dados"); pg.wait_for_timeout(500)
    key = a.locator("input[aria-label='Criar backup sozinho']")
    folder = f"{SHARE}/resolvia"
    zips = lambda: [f for f in (os.listdir(folder) if os.path.isdir(folder) else []) if f.endswith(".zip")]
    check(key.is_checked(), f"{tag}: Criar backup sozinho, ligado de início")
    if not zips():
        stashes = lambda: a.evaluate("(el) => [el._prefs.app.backup_auto, 'backup_auto' in el._prefs.app]")
        key.evaluate("(e) => e.click()"); pg.wait_for_timeout(700)
        check(stashes() == [False, True] and not zips(), f"{tag}: desligada, fica guardado e nenhum backup sai ({stashes()}, {zips()})")
        key.evaluate("(e) => e.click()")
        for _ in range(40):
            if zips(): break
            pg.wait_for_timeout(150)
        check(len(zips()) == 1 and stashes()[1] is False, f"{tag}: ligada de novo, o app já cria o que falta ({zips()}, {stashes()})")
    ws({"type": "resolvia/points/set", "entity_id": HOME, "summary": afternoon, "points": 5})
    svc("remove_item", {"item": [finds(afternoon)["uid"]]}); pg.wait_for_timeout(500)
    check(finds(afternoon) is None, f"{tag}: o item saiu da lista")
    a.locator("#apagados").scroll_into_view_if_needed(); photo("dados")
    a.locator("#apagados .btn").click(); pg.wait_for_timeout(700)
    x = sheet.locator(".data-item", has_text=afternoon)
    check(x.count() == 1 and "Casa · " in x.inner_text(), f"{tag}: Ver apagados mostra o item e a lista ({x.inner_text() if x.count() else '-'})")
    photo("apagados")
    x.locator(".btn").click(); pg.wait_for_timeout(900)
    came_back = finds(afternoon)
    pts = ws({"type": "resolvia/points/get"})["result"]["points"].get(HOME, {})
    check(came_back and came_back["due"] == day(-2) and pts.get(afternoon.lower()) == 5, f"{tag}: Trazer de volta, com o prazo e os pontos ({came_back}, {pts})")
    check(sheet.locator(".data-item", has_text=afternoon).count() == 0, f"{tag}: e ele sai dos Apagados")
    closes()
    check(not errs, f"{tag}: sem erro na página ({errs[:2]})")
    ctx.close()


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, h, theme_name in ((390, 844, "light"), (320, 568, "dark"), (1280, 720, "light")):
            screen(b, w, h, theme_name)
        # numa tela baixa (o teclado aberto), o pé deixa o lugar para o que se escreve
        pg = b.new_page(viewport={"width": 390, "height": 400})
        pg.goto(URL); pg.wait_for_timeout(1000)
        pg.locator("resolvia-panel").evaluate("(el) => el._openAdd('todo.casa')"); pg.wait_for_timeout(400)
        check(pg.locator("resolvia-panel .sheet > .sheet-actions").evaluate("(e) => getComputedStyle(e).position") == "static", "400 px de altura: o pé não fica preso")
        b.close()
finally:
    app.terminate(); fake.terminate()
print(f"{passed} checks passed" if not failed else f"{len(failed)} FAILED, {passed} passed")
