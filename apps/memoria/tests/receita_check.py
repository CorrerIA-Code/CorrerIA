# MemorIA 1.138.0 (a ideia ME-L02, "Cole o link, fica só a receita"): a chave em Opções › Nova folha, a Receita da internet da Nova folha,
# o erro no campo, a Revisar folha com a foto ao lado e a folha com a foto embaixo do nome.
#
# Usa a prévia (sem servidor): cd frontend && npm run build, e então
#   python3 tests/receita_check.py [pasta das fotos]
import os, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parent.parent
PREVIEW = REPO / "preview" / "memoria-preview.html"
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


SOBRA = "(el) => { const s = el.renderRoot.querySelector('.sheet') || el.renderRoot.querySelector('main'); return s.scrollWidth - s.clientWidth; }"
CORTA = "(el) => [...el.renderRoot.querySelectorAll('.sheet button span, .sheet .btn')].filter((b) => b.scrollWidth > b.clientWidth + 1).map((b) => b.textContent.trim())"

with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h, tema in ((390, 844, "light"), (320, 640, "dark"), (1280, 800, "light")):
        fone = w < 700
        tag = f"{w} px"
        ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=tema, has_touch=fone, is_mobile=fone, device_scale_factor=2 if fone else 1)
        ctx.set_default_timeout(8000)
        pg = ctx.new_page()
        erros = []
        pg.on("pageerror", lambda e: erros.append(str(e)))
        pg.goto(PREVIEW.as_uri())
        a = pg.locator("memoria-app")
        a.locator(".page-title").first.wait_for()
        pg.wait_for_timeout(400)

        def foto(nome):
            pg.wait_for_timeout(350)
            pg.screenshot(path=str(SHOTS / f"receita-{nome}-{w}.png"))

        # ---- desligada: nem a opção na Nova folha
        a.evaluate("(el) => { el._openNew(); }")
        a.locator(".sheet .imp-opt").first.wait_for()
        check(a.locator(".imp-opt", has_text="Receita da internet").count() == 0, f"{tag}: desligada, a Nova folha não a mostra")
        a.evaluate("(el) => { el._closeSheet(); }")
        a.locator(".sheet").wait_for(state="detached")

        # ---- a chave
        a.evaluate("(el) => { el._go('/config/opcoes'); }")
        caixa = a.locator("#nova-folha")
        caixa.wait_for()
        caixa.scroll_into_view_if_needed()
        foto("opcoes")
        caixa.locator("label.switch").click()
        pg.wait_for_function("() => document.querySelector('memoria-app')._app('receita_on', false) === true")
        check(a.evaluate(SOBRA) <= 0, f"{tag}: Opções: nada passa da borda")

        # ---- o passo
        a.evaluate("(el) => { el._openNew(); }")
        a.locator(".imp-opt", has_text="Receita da internet").click()
        campo = a.get_by_label("Link da receita")
        campo.wait_for()
        a.locator(".sheet .btn.primary", has_text="Buscar").click()
        pg.wait_for_function("() => document.querySelector('memoria-app').renderRoot.querySelector('.sheet .field-error')")
        check("Cole o link da receita." in a.locator(".sheet .field-error").inner_text(), f"{tag}: sem o link, ele é pedido")
        campo.fill("https://receitas.exemplo/erro")
        a.locator(".sheet .btn.primary", has_text="Buscar").click()
        a.locator(".sheet .imp-loading").wait_for()
        check("Lendo a receita…" in a.locator(".sheet").inner_text(), f"{tag}: a espera diz o que faz")
        a.locator(".sheet .field-error").wait_for()
        check("não deixa o MemorIA ler" in a.locator(".sheet .field-error").inner_text() and campo.input_value().endswith("/erro"), f"{tag}: o erro fica no campo, com o link")
        check(a.evaluate(SOBRA) <= 0 and not a.evaluate(CORTA), f"{tag}: o passo cabe {a.evaluate(CORTA)}")
        alt = a.evaluate("(el) => [...el.renderRoot.querySelectorAll('.sheet-actions .btn')].map((x) => Math.round(x.getBoundingClientRect().height))")
        check(set(alt) == {50}, f"{tag}: os botões com 50 px ({alt})")
        foto("erro")
        # o Voltar volta para as opções
        pg.go_back()
        a.locator(".imp-opt", has_text="Receita da internet").wait_for()
        a.locator(".imp-opt", has_text="Receita da internet").click()
        campo.wait_for()
        check(campo.input_value() == "", f"{tag}: aberto de novo, o campo vem limpo")

        # ---- a folha para revisar
        campo.fill("https://receitas.exemplo/bolo")
        campo.press("Enter")
        a.locator(".sheet .review-text").wait_for()
        t = a.locator(".sheet .review-text").input_value()
        check(t.startswith("Bolo de cenoura\nRende 8 porções · 1 h\n\n**Ingredientes**\n- 3 cenouras") and "[Foto" not in t, f"{tag}: Revisar folha: só a receita")
        check(a.locator(".sheet .thumbs img").count() == 1 and a.locator(".sheet .extra-row").count() == 0, f"{tag}: a foto ao lado, sem o Mais fotos")
        check(a.evaluate(SOBRA) <= 0, f"{tag}: Revisar folha cabe")
        foto("revisar")
        antes = a.evaluate("(el) => el._data.pages.length")
        a.locator(".sheet .btn.primary", has_text="Adicionar").click()
        a.locator(".sheet").wait_for(state="detached")
        folha = a.evaluate("(el) => el._data.pages.at(-1).text")
        check(a.evaluate("(el) => el._data.pages.length") == antes + 1 and folha.split("\n")[1].startswith("[Foto ") and folha.split("\n")[0] == "Bolo de cenoura", f"{tag}: a folha nasce com a foto embaixo do nome")
        foto("folha")

        # ---- sem a foto e sem os passos: a dica; Adicionar e abrir outro volta para as opções
        a.evaluate("(el) => { el._openNew(); }")
        a.locator(".imp-opt", has_text="Receita da internet").click()
        campo.fill("https://receitas.exemplo/sem-foto-sem-passos-ia")
        campo.press("Enter")
        a.locator(".sheet .review-text").wait_for()
        txt = a.locator(".sheet").inner_text()
        check("não trouxe o modo de preparo" in txt and "Lido por Google AI Task." in txt and a.locator(".sheet .thumbs").count() == 0, f"{tag}: o que faltou é dito, e quem leu")
        foto("sem-passos")
        a.locator(".sheet .btn", has_text="Adicionar e abrir outro").click()
        a.locator(".imp-opt", has_text="Receita da internet").wait_for()
        check("[Foto" not in a.evaluate("(el) => el._data.pages.at(-1).text"), f"{tag}: sem a foto, só o texto")
        check(not erros, f"{tag}: sem erro na página {erros[:2]}")
        ctx.close()
    b.close()

print(f"\n{n_ok} ok, {len(failed)} failed")
sys.exit(1 if failed else 0)
