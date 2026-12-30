# Os prazos que a casa escolhe: no Ajustes do bloco, o Parado depois de e, num bloco com o Cardápio da semana, o Receitas do que vence em; embaixo da chave
# Gravar conversa, o Parar sozinha depois de, com quanto uma hora ocupa e o espaço livre. Usa a prévia: tests/e2e/run.sh days
import os
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parent.parent
PREVIEW = os.environ.get("MEMORIA_PREVIEW_URL") or (REPO / "preview" / "memoria-preview.html").as_uri()
SHOTS = Path(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MEMORIA_SHOTS", Path(tempfile.gettempdir()) / "memoria-shots"))
SHOTS.mkdir(parents=True, exist_ok=True)
n_ok, failed = 0, []
CHOICES = "(s) => [...s.options].map((o) => o.textContent)"
FITS = "(el) => { const m = el.renderRoot.querySelector('.sheet') || el.renderRoot.querySelector('main'); return m.scrollWidth - m.clientWidth; }"
OPEN = "async (el, meal) => { const b = el._blocks()[0]; el._putBlock({ ...b, ...(meal ? { cardapio: true } : {}) }); el._openBlockSheet(el._block(b.id)); await el.updateComplete; }"


def check(c, label):
    global n_ok
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c:
        n_ok += 1
    else:
        failed.append(label)


with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h, scheme in ((390, 844, "dark"), (320, 640, "light"), (1280, 900, "light")):
        tag = f"{w} px"
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, color_scheme=scheme, has_touch=w < 1000, is_mobile=w < 1000)
        ctx.set_default_timeout(8000)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e, errs=errs: errs.append(str(e)))
        pg.goto(PREVIEW)
        a = pg.locator("memoria-app")
        a.locator(".page-title").first.wait_for()
        pg.wait_for_timeout(400)

        # ---- o Ajustes do bloco
        a.evaluate("(el) => el._openBlockSheet(null)")
        pg.wait_for_timeout(500)
        check(a.locator("#idle-days").count() == 0, f"{tag}: no Novo bloco, sem o prazo")
        a.evaluate("async (el) => { await el._closeSheet(); }")
        a.evaluate(OPEN, False)
        idle, due = a.locator("#idle-days select"), a.locator("#use-days select")
        idle.wait_for(state="attached")
        check(idle.input_value() == "30" and due.count() == 0, f"{tag}: 30 dias de início, e sem o cardápio nada fala do que vence")
        check(idle.evaluate(CHOICES) == ["7 dias", "15 dias", "30 dias", "60 dias", "90 dias", "180 dias", "1 ano", "2 anos"], f"{tag}: as escolhas ({idle.evaluate(CHOICES)})")
        idle.select_option("365", force=True)
        a.evaluate("async (el) => { await el._saveBlockSheet(); }")
        pg.wait_for_timeout(500)
        check(a.evaluate("(el) => el._blocks()[0].parado") == 365, f"{tag}: o prazo fica no bloco")
        a.evaluate(OPEN, True)
        due.wait_for(state="attached")
        check(due.input_value() == "14" and idle.input_value() == "365", f"{tag}: com o cardápio e o InventarIA, 14 dias de início; o outro volta como ficou")
        due.select_option("7", force=True)
        a.locator("#use-days").scroll_into_view_if_needed()
        pg.wait_for_timeout(300)
        check(a.evaluate(FITS) <= 0, f"{tag}: a janela não passa da largura")
        pg.screenshot(path=str(SHOTS / f"dias-bloco-{w}.png"))
        a.evaluate("async (el) => { await el._saveBlockSheet(); }")
        pg.wait_for_timeout(500)
        check(a.evaluate("(el) => [el._blocks()[0].vence, el._blocks()[0].parado]") == [7, 365], f"{tag}: um prazo não mexe no outro")

        # ---- o Gravar conversa
        a.evaluate("(el) => el._go('/config/integracoes')")
        pg.wait_for_timeout(500)
        key = a.locator("#falar .switch-row", has_text="Gravar conversa")
        if key.count() == 0:
            a.evaluate("(el) => el._go('/configuracoes/integracoes')")
            pg.wait_for_timeout(500)
        if not key.locator("input").is_checked():
            check(a.locator("#record-hours").count() == 0, f"{tag}: com a chave desligada, sem as horas")
            key.locator("input").click(force=True)
        hours = a.locator("#record-hours select")
        hours.wait_for(state="attached")
        check(hours.input_value() == "2" and "115 MB" in a.locator("#record-hours").inner_text() and "Livres neste momento: 40 GB" in a.locator("#record-hours").inner_text(), f"{tag}: 2 horas de início, o que ocupa e o que há livre")
        hours.select_option("4", force=True)
        pg.wait_for_timeout(400)
        check(a.evaluate("(el) => el._recordHours()") == 4, f"{tag}: a escolha vale na hora")
        a.locator("#record-hours").scroll_into_view_if_needed()
        pg.wait_for_timeout(200)
        pg.screenshot(path=str(SHOTS / f"dias-gravar-{w}.png"))
        check(a.evaluate(FITS) <= 0 and errs == [], f"{tag}: sem rolagem para o lado e sem erros ({errs})")
        ctx.close()
    b.close()

print(f"{n_ok} ok, {len(failed)} falhas")
sys.exit(1 if failed else 0)
