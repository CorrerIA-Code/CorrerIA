# MemorIA 1.119.0: na Nova folha, o que se cola não se perde. Um toque fora da janela, o X ou o Voltar com um texto colado, ou
# com o que a IA leu e a pessoa corrigiu: a pergunta «Salvar as mudanças?», como nas outras janelas (o Salvar cria a folha no
# bloco escolhido). A mensagem maior que a IA lê de uma vez fica inteira, como veio, com o motivo; a maior que uma folha segue
# na seguinte. E a Revisar folha: 18 px entre a caixa e os botões, e quem organizou (a mensagem) ou leu (as fotos).
#
# Usa a prévia (sem servidor): cd frontend && npm run build, e então
#   python3 tests/new_page_check.py [pasta das fotos]
import base64, os, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parent.parent
PREVIEW = os.environ.get("MEMORIA_PREVIEW_URL") or (REPO / "preview" / "memoria-preview.html").as_uri()
SHOTS = Path(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MEMORIA_SHOTS", Path(tempfile.gettempdir()) / "memoria-shots"))
SHOTS.mkdir(parents=True, exist_ok=True)
PHOTO = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
n_ok, failed = 0, []


def check(c, label):
    global n_ok
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c:
        n_ok += 1
    else:
        failed.append(label)


with sync_playwright() as p:
    b = p.chromium.launch()
    for w, theme_name in ((390, "light"), (1280, "dark")):
        phone_num = w < 700
        tag = f"{w} px"
        ctx = b.new_context(viewport={"width": w, "height": 844}, color_scheme=theme_name, has_touch=phone_num, is_mobile=phone_num, device_scale_factor=2 if phone_num else 1)
        ctx.set_default_timeout(8000)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(PREVIEW)
        a = pg.locator("memoria-app")
        a.locator(".page-title").first.wait_for()
        pg.wait_for_timeout(400)
        sheets = lambda block: a.evaluate("(el, b) => el._pagesOf(b).map((p) => p.text)", block)
        how_many_of = lambda: a.evaluate("(el) => el._data.pages.length")
        question = a.locator(".leave-box")
        field = a.locator(".sheet textarea").first
        outside = lambda: pg.mouse.click(w / 2, 6)

        def paste(text=None):
            """Adicionar uma folha › Colar mensagem, com o texto."""
            a.evaluate("(el) => el._openNew()")
            pg.wait_for_timeout(450)
            a.locator(".sheet .imp-opt", has_text="Colar mensagem").click()
            pg.wait_for_timeout(300)
            if text:  # de uma vez, como uma colagem (o fill do Playwright põe linha por linha: 34 mil letras levam 20 s)
                field.evaluate("(ta, t) => { ta.focus(); ta.setRangeText(t, 0, ta.value.length, 'end'); ta.dispatchEvent(new Event('input', { bubbles: true, composed: true })); }", text)
                pg.wait_for_timeout(80)

        def has_left():
            a.locator(".sheet").wait_for(state="detached", timeout=30000)  # 70 mil letras num computador ocupado demoram a desenhar
            pg.wait_for_timeout(250)

        def notice(with_):
            """O aviso de baixo que tem este pedaço, quando ele aparece na tela."""
            return a.locator(".toast span", has_text=with_).first.inner_text(timeout=30000)

        n0 = how_many_of()
        paste("Reunião sexta 10h")
        outside()
        pg.wait_for_timeout(300)
        check(question.is_visible() and "Salvar as mudanças?" in question.inner_text(), f"{tag}: texto colado e um toque fora: a pergunta")
        pg.screenshot(path=str(SHOTS / f"nova-pergunta-{w}.png"))
        outside()
        pg.wait_for_timeout(250)
        check(not question.count() and field.input_value() == "Reunião sexta 10h", f"{tag}: um toque fora da pergunta continua na janela, com o texto")
        a.locator(".sheet .sheet-head").get_by_label("Fechar", exact=True).click()
        question.locator("button", has_text="Descartar").click()
        has_left()
        check(how_many_of() == n0, f"{tag}: Descartar: nenhuma folha")

        paste("Reunião sexta 10h")
        a.locator(".sheet .block-pick .pick", has_text="Ideias").click()
        outside()
        question.locator("button", has_text="Salvar").click()
        has_left()
        check(sheets("ideias00001")[-1] == "Reunião sexta 10h", f"{tag}: Salvar: a folha no bloco escolhido ({sheets('ideias00001')[-1]!r})")
        check(a.evaluate("(el) => el._view().name === 'block' && el._page(el._pad.page).text") == "Reunião sexta 10h", f"{tag}: e ela abre")

        # o Voltar: do Colar para as opções, das opções a pergunta, e com a pergunta aberta fecha sem salvar
        n0 = how_many_of()
        paste("Outro recado")
        pg.go_back()
        pg.wait_for_timeout(400)
        check(a.locator(".sheet .imp-opt").count() > 0 and not question.count(), f"{tag}: o Voltar vai do Colar mensagem para as opções")
        pg.go_back()
        pg.wait_for_timeout(500)
        check(question.is_visible() and a.locator(".sheet").count() == 1, f"{tag}: o Voltar de novo: a pergunta")
        pg.go_back()
        has_left()
        check(how_many_of() == n0, f"{tag}: e com a pergunta aberta, fecha sem salvar")
        paste("Mais um recado")
        outside()
        pg.wait_for_timeout(250)
        pg.go_back()
        has_left()
        check(how_many_of() == n0 and a.evaluate("(el) => el._view().name") == "block", f"{tag}: também com a pergunta por cima do Colar mensagem")

        # sem texto, nada a perguntar
        paste()
        a.locator(".sheet .block-pick .pick", has_text="Trabalho").click()
        outside()
        has_left()
        check(how_many_of() == n0, f"{tag}: só o bloco escolhido, sem texto: fecha sem perguntar")

        # o que a IA organizou e a pessoa corrigiu
        paste("Lista da feira\nbanana\nmaçã")
        a.locator(".sheet .btn.primary", has_text="Organizar").click()
        a.locator(".sheet textarea.review-text").wait_for()
        pg.wait_for_timeout(200)
        check(a.locator(".sheet .sheet-note.top").inner_text() == "Organizado por Google AI Task.", f"{tag}: a mensagem é organizada ({a.locator('.sheet .sheet-note.top').inner_text()!r})")
        field.fill("Lista da feira da Ana\nbanana\nmaçã\nuva")
        gaps = a.evaluate("""(el) => { const c = [...el.renderRoot.querySelector('.sheet').children].filter((x) => x.getClientRects().length).map((x) => x.getBoundingClientRect());
          const i = [...el.renderRoot.querySelector('.sheet').children].filter((x) => x.getClientRects().length).findIndex((x) => x.matches('.review-text')); return c.slice(i + 1).map((r, k) => Math.round(r.top - c[i + k].bottom)); }""")
        check(gaps and all(v == 18 for v in gaps), f"{tag}: Revisar folha: 18 px entre a caixa, os botões e o bloco ({gaps})")
        pg.screenshot(path=str(SHOTS / f"nova-revisar-{w}.png"))
        outside()
        question.locator("button", has_text="Salvar").click()
        has_left()
        every_one = a.evaluate("(el) => el._data.pages.map((p) => p.text)")
        check("Lista da feira da Ana\nbanana\nmaçã\nuva" in every_one, f"{tag}: corrigido na Revisar folha e fechado: o Salvar guarda o corrigido")

        # as fotos: lidas
        a.evaluate("(el) => el._openNew()")
        pg.wait_for_timeout(400)
        a.locator("#mm-photos").set_input_files({"name": "folha.png", "mimeType": "image/png", "buffer": PHOTO})
        a.locator(".sheet textarea.review-text").wait_for()
        check(a.locator(".sheet .sheet-note.top").inner_text() == "Lido por Google AI Task.", f"{tag}: as fotos são lidas")
        outside()
        question.locator("button", has_text="Descartar").click()
        has_left()

        # a mensagem comprida em que a IA para no meio: o que ela leu fica, a tela diz o que falta, e o Ler o resto continua
        rows = [f"linha {i} da conversa" for i in range(1500)]
        paste("\n".join(rows))
        a.evaluate("(el) => { el.api.para = true; }")
        a.locator(".sheet .btn.primary", has_text="Organizar").click()
        a.locator(".sheet textarea.review-text").wait_for()
        pg.wait_for_timeout(200)
        note = a.locator(".sheet .imp-error.soft").inner_text().strip()
        check(note == "A IA parou no meio: falta ler o fim da mensagem.", f"{tag}: parou no meio, e diz o que falta ({note!r})")
        pg.screenshot(path=str(SHOTS / f"nova-grande-{w}.png"))
        a.locator(".sheet .imp-rest").click()
        a.locator(".sheet .imp-rest").wait_for(state="detached")
        a.locator(".sheet textarea.review-text").wait_for()
        a.locator(".sheet .btn.primary", has_text="Adicionar").click()
        has_left()
        check([l for l in a.evaluate("(el) => el._page(el._pad.page).text").split("\n") if l] == rows, f"{tag}: e a folha com todas as linhas, até a última")

        # maior que uma folha: segue na outra
        rows = [f"linha {i} da conversa" for i in range(3000)]
        paste("\n".join(rows))
        a.locator(".sheet .btn.outline", has_text="Como está").click()
        spoken = notice("folhas seguidas")
        check(spoken == "O texto não cabe numa folha só: ficou em 2 folhas seguidas.", f"{tag}: 70 mil letras: o aviso ({spoken!r})")
        has_left()
        two_of = a.evaluate("(el) => { const l = el._pagesOf(el._pad.block); return l.slice(l.findIndex((p) => p.id === el._pad.page)).map((p) => p.text); }")
        check(len(two_of) == 2 and "\n".join(two_of) == "\n".join(rows), f"{tag}: em duas folhas seguidas, sem perder uma linha ({[len(x) for x in two_of]})")
        check(errs == [], f"{tag}: sem erro na página ({errs})")
        ctx.close()
    b.close()

print(f"\n{n_ok} PASS, {len(failed)} FAIL; fotos em {SHOTS}")
sys.exit(1 if failed else 0)
