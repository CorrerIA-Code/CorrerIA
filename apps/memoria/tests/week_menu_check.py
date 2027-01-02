# MemorIA 1.131.0 (a ideia ME-N04): o Cardápio da semana: a chave nos Ajustes do bloco, o botão no bloco, a semana, a escolha do dia, o Pôr
# tudo na lista, a linha «Hoje: …» no Agora e na Tela cheia, com a folha ainda inteira na tela.
#
# Usa a prévia (sem servidor): cd frontend && npm run build, e então
#   python3 tests/week_menu_check.py [pasta das fotos]
import datetime, os, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parent.parent
PREVIEW = os.environ.get("MEMORIA_PREVIEW_URL") or (REPO / "preview" / "memoria-preview.html").as_uri()
SHOTS = Path(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MEMORIA_SHOTS", Path(tempfile.gettempdir()) / "memoria-shots"))
SHOTS.mkdir(parents=True, exist_ok=True)
n_ok, failed = 0, []


def check(c, label):
    global n_ok
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c:
        n_ok += 1
    else:
        failed.append(label)


RECIPES = ["Lasanha\nIngredientes\n3 ovos\n500 g de carne moída\nModo de preparo\nAsse por 40 minutos", "Bolo de fubá\n☐ 2 ovos\n☐ 1 xícara de fubá",
            "Torta de frango com requeijão e milho da Maria Aparecida, a de domingo\n☐ 1 lata de milho"]
DIALOG = """(el) => { const s = el.renderRoot.querySelector('.sheet'), q = (x) => x.getBoundingClientRect(), bs = [...s.querySelectorAll('.meal-plan-days > .menu-row, .meal-plan-sheets > .pick')], b = bs.map(q);
  return {sobra: s.scrollWidth - s.clientWidth, colunas: new Set(b.map((x) => Math.round(x.left))).size, larguras: new Set(b.map((x) => Math.round(x.width))).size,
    fora: bs.filter((x) => q(x).right > q(s).right + 0.5 || x.scrollWidth > x.clientWidth + 1).length, altos: b.map((x) => Math.round(x.height)), pe: Math.round(q(s.querySelector('.sheet-actions')).top - Math.max(...b.map((x) => x.bottom)))}; }"""
PAGE = """(el) => { const m = el.renderRoot.querySelector('main'), c = [...m.querySelectorAll('.meal-plan-today')], q = (x) => x.getBoundingClientRect(), p = m.querySelector('.pad');
  return {textos: c.map((x) => x.innerText.trim()), alto: c.map((x) => Math.round(q(x).height)), esq: c.length && Math.round(q(c[0]).left - q(m.querySelector('.page')).left), dir: c.length && Math.round(q(c[c.length - 1]).right - q(m.querySelector('.page')).right),
    vao: p && c.length ? Math.round(q(p).top - q(c[c.length - 1]).bottom) : 0, rola: m.scrollHeight - m.clientHeight, lado: document.documentElement.scrollWidth - innerWidth}; }"""

with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h, theme_name in ((390, 844, "light"), (320, 640, "dark"), (1280, 800, "light")):
        phone_num = w < 700
        tag = f"{w} px"
        ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=theme_name, has_touch=phone_num, is_mobile=phone_num, device_scale_factor=2 if phone_num else 1)
        ctx.set_default_timeout(8000)
        ctx.clock.set_system_time(datetime.datetime.now().replace(hour=12))  # a semana começa em hoje: à meia-noite, os 7 dias andam
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(PREVIEW)
        a = pg.locator("memoria-app")
        a.locator(".page-title").first.wait_for()
        pg.wait_for_timeout(300)
        sheet = a.locator(".sheet")
        toast = lambda: " ".join(a.locator(".toast").inner_text().split())
        waits = lambda ms=350: pg.wait_for_timeout(ms)
        bid = a.evaluate("async (el, textos) => { const b = await el.api.saveBlock({name: 'Receitas', color: 'laranja'}); for (const text of textos) await el.api.savePage({block: b.id, text}); return b.id; }", RECIPES)
        waits()

        was_scrolling = a.evaluate(PAGE)["rola"]  # o Agora sem a linha

        # ---- a chave nos Ajustes do bloco: ligada e salva, o botão aparece no bloco
        a.evaluate("(el, id) => el._go('/bloco/' + id)", bid)
        waits()
        check(a.locator(".meal-plan-today").count() == 0, f"{tag}: sem a opção, o bloco como sempre")
        a.evaluate("(el, id) => el._openBlockSheet(el._block(id))", bid)
        waits()
        a.evaluate("(el) => { const f = el.renderRoot.querySelector('.sheet .block-opts'); if (!f.querySelector('.row')?.offsetHeight) f.querySelector('.flabel').click(); }")
        waits(200)
        key = sheet.locator(".block-opts .row", has_text="Cardápio da semana")
        key.scroll_into_view_if_needed()
        pg.screenshot(path=str(SHOTS / f"cardapio-opcao-{w}.png"))
        key.locator(".switch").click()
        sheet.locator(".sheet-actions .btn.primary").click()
        waits(500)
        m = a.evaluate(PAGE)
        check(m["textos"] == ["Cardápio da semana"] and m["alto"] == [50] and m["esq"] == -m["dir"] and m["lado"] <= 0 and m["rola"] <= 1, f"{tag}: o botão da largura da folha, sem rolar a tela ({m})")
        check(m["vao"] >= 8, f"{tag}: o vão até a folha ({m['vao']})")

        # ---- a semana e a escolha do dia
        a.locator(".meal-plan-today").click()
        sheet.locator(".meal-plan-days").wait_for()
        waits()
        days = sheet.locator(".meal-plan-days > .menu-row")
        t = [x.split("\n") for x in days.all_inner_texts()]
        check(len(t) == 7 and t[0] == ["Hoje", "Nada escolhido"] and t[1][0] == "Amanhã", f"{tag}: os 7 dias ({t})")
        check(sheet.locator(".sheet-actions").count() == 0, f"{tag}: sem nada a comprar, sem o Pôr tudo na lista")
        days.nth(0).click()
        sheet.locator(".meal-plan-sheets").wait_for()
        waits()
        m = a.evaluate(DIALOG)
        check(m["sobra"] <= 0 and m["fora"] == 0 and m["larguras"] <= 2 and min(m["altos"]) >= 50, f"{tag}: as folhas em botões iguais, nada cortado ({m})")
        check(a.evaluate("(el) => (el.renderRoot.activeElement || {}).tagName === 'INPUT'") == (w >= 1000), f"{tag}: no computador, o cursor já no campo; no celular, nada abre o teclado sozinho")
        pg.screenshot(path=str(SHOTS / f"cardapio-dia-{w}.png"))
        sheet.locator(".meal-plan-sheets .pick", has_text="Lasanha").click()
        waits(600)
        check(days.nth(0).inner_text().split("\n") == ["Hoje", "Lasanha"], f"{tag}: o toque escolhe e volta para a semana")
        days.nth(1).click()
        waits()
        sheet.locator(".meal-plan-other input").fill("Pizza")
        sheet.locator(".sheet-actions .btn.primary").click()
        waits(600)
        days.nth(2).click()
        waits()
        sheet.locator(".meal-plan-sheets .pick", has_text="Torta").click()
        waits(600)
        days.nth(3).click()
        waits()
        sheet.locator(".meal-plan-sheets .pick", has_text="Bolo").click()
        waits(600)
        check([x.split("\n")[1] for x in days.all_inner_texts()][:5] == ["Lasanha", "Pizza", RECIPES[2].split("\n")[0], "Bolo de fubá", "Nada escolhido"], f"{tag}: o Outro e as outras folhas")
        m = a.evaluate(DIALOG)
        check(m["sobra"] <= 0 and m["fora"] == 0 and m["colunas"] == (2 if w > 1000 else 1) and m["larguras"] == 1 and (m["pe"] >= 14 or h < 700), f"{tag}: a semana inteira na janela ({m})")
        pg.screenshot(path=str(SHOTS / f"cardapio-{w}.png"))
        days.nth(1).click()
        waits()
        check(sheet.locator(".meal-plan-other input").input_value() == "Pizza", f"{tag}: o Outro abre com o que estava")
        sheet.locator(".sheet-actions .btn", has_text="Cancelar").click()
        waits(500)

        # ---- O Usar antes de vencer: a receita que leva o que vence; o toque põe no primeiro dia livre, e o Desfazer tira
        check(sheet.locator(".use-before").count() == 0, f"{tag}: sem nada para vencer, sem o Usar antes de vencer")
        a.evaluate("""async (el, id) => { const d = (n) => { const x = new Date(Date.now() + n * 86400000); return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, '0')}-${String(x.getDate()).padStart(2, '0')}`; };
          await el.api.savePage({block: id, text: 'Estrogonofe da Maria Aparecida\\n☐ 1 caixa de creme de leite\\n☐ 500 g de peito de frango'});
          await el.api.savePage({block: id, text: 'Sopa de abóbora\\n☐ 1 kg de abóbora'});
          el.api.vencendo = [{nome: 'Creme de leite Lume caixinha 200 g', tambem: [], vence: d(5)}, {nome: 'Pasta de polir Lume', tambem: [], vence: d(2)}, {nome: 'Frango em cubos', tambem: [], vence: d(10)}, {nome: 'Abóbora cabotiá', tambem: [], vence: d(12)}]; await el._readExpiring(); }""", bid)
        waits(500)
        use = sheet.locator(".use-before .menu-row")
        use.first.scroll_into_view_if_needed()
        waits(200)
        t = [x.split("\n") for x in use.all_inner_texts()]
        check(len(t) == 2 and t[0][0] == "Estrogonofe da Maria Aparecida" and "Creme de leite Lume caixinha 200 g vence" in t[0][1] and "· Frango em cubos vence em" in t[0][1] and t[1] == ["Sopa de abóbora", t[1][1]] and "Abóbora cabotiá vence em" in t[1][1], f"{tag}: só o que tem receita, a que usa mais coisa primeiro ({t})")
        m = a.evaluate(DIALOG)
        check(m["sobra"] <= 0 and m["fora"] == 0 and m["larguras"] == 1, f"{tag}: o Usar antes de vencer cabe na janela ({m})")
        pg.screenshot(path=str(SHOTS / f"cardapio-vence-{w}.png"))
        use.first.click()
        waits(700)
        check(days.nth(4).inner_text().split("\n")[1] == "Estrogonofe da Maria Aparecida" and use.count() == 1, f"{tag}: o toque põe no primeiro dia livre, e sai da lista")
        a.locator(".toast button", has_text="Desfazer").click()
        waits(700)
        check(days.nth(4).inner_text().split("\n")[1] == "Nada escolhido" and use.count() == 2, f"{tag}: o Desfazer tira")

        # ---- o Pôr tudo na lista: a janela da lista de compras com as receitas somadas
        sheet.locator(".sheet-actions .btn", has_text="Pôr tudo na lista").click()
        sheet.locator(".purchase").first.wait_for()
        waits()
        names = a.evaluate("(el) => [...el.renderRoot.querySelectorAll('.purchase')].map((l) => l.querySelector('input').value)")
        check(names == ["Ovos", "Carne moída", "Milho", "Fubá"] and "3 ovos (Lasanha) · 2 ovos (Bolo de fubá)" in sheet.inner_text(), f"{tag}: os ingredientes da semana, um de cada ({names})")
        pg.screenshot(path=str(SHOTS / f"cardapio-compras-{w}.png"))
        sheet.locator(".sheet-actions .btn.primary").click()
        waits(700)
        check("Ovos" in a.evaluate("(el) => [...el.api.lista]") and "na lista de compras" in toast(), f"{tag}: na lista ({toast()})")
        a.evaluate("(el) => el._closeSheet()")
        waits(500)

        # ---- o de hoje no bloco e no Agora; o toque abre a receita
        m = a.evaluate(PAGE)
        check(m["textos"] == ["Hoje: Lasanha"] and m["rola"] <= 1, f"{tag}: o bloco diz o de hoje ({m})")
        pg.screenshot(path=str(SHOTS / f"cardapio-bloco-{w}.png"))
        a.evaluate("(el) => el._go('/')")
        waits(600)
        m = a.evaluate(PAGE)
        check(m["textos"] == ["Hoje: Lasanha"] and m["alto"] == [50] and m["lado"] <= 0 and m["esq"] == -m["dir"] and m["rola"] <= max(was_scrolling, 1), f"{tag}: o Agora diz o de hoje, sem rolar mais do que antes ({m}, antes {was_scrolling})")
        pg.screenshot(path=str(SHOTS / f"cardapio-agora-{w}.png"))
        a.locator(".meal-plan-today").click()
        waits(600)
        check(a.evaluate("(el) => [el._view().id, el._page(el._pad.page).text.split('\\n')[0]]") == [bid, "Lasanha"], f"{tag}: o toque abre a receita")

        # ---- a Tela cheia (só na tela grande): a linha em cima e a folha inteira na tela
        if w > 1000:
            a.evaluate("(el) => { el._go('/'); el._setFull ? el._setFull(true) : el._toggleFull(); }")
            waits(700)
            m = a.evaluate(PAGE)
            check(a.evaluate("(el) => el._fullOn()") and m["textos"] == ["Hoje: Lasanha"] and m["rola"] <= 1, f"{tag}: a Tela cheia diz o de hoje, sem rolar ({m})")
            pg.screenshot(path=str(SHOTS / "cardapio-cheia.png"))
        check(not errs, f"{tag}: sem erro na página {errs}")
        ctx.close()
    b.close()

print(f"\n{n_ok} ok, {len(failed)} fail")
for f in failed:
    print("  -", f)
sys.exit(1 if failed else 0)
