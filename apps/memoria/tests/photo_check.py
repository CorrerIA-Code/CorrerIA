# MemorIA 1.132.0 (a ideia ME-N03): a foto dentro da folha: o botão Foto na barra da escrita, escolher e tirar, a foto no lugar do cursor,
# duas lado a lado, aberta em tela cheia, Tirar da folha com o Desfazer, o Voltar do celular, a Tela cheia e a que não está mais guardada.
#
# Usa a prévia (sem servidor): cd frontend && npm run build, e então
#   python3 tests/photo_check.py [pasta das fotos]
import base64, os, sys, tempfile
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


# um desenho inventado, feito no navegador: um sol e uma casa
DRAWING = """([w, h]) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d');
  x.fillStyle = '#bfe3ff'; x.fillRect(0, 0, w, h); x.fillStyle = '#7ec46b'; x.fillRect(0, h * 0.75, w, h); x.fillStyle = '#ffd34d'; x.beginPath(); x.arc(w * 0.8, h * 0.2, w * 0.09, 0, 7); x.fill();
  x.fillStyle = '#e07a5f'; x.fillRect(w * 0.25, h * 0.45, w * 0.35, h * 0.35); return c.toDataURL('image/jpeg', 0.8).split(',')[1]; }"""
SHEET = """(el) => { const q = (x) => x.getBoundingClientRect(), v = el.renderRoot.querySelector('.pad .ink-view:not(.measure)'), f = [...(v ? v.querySelectorAll('.photo-dialog') : [])], cs = v && getComputedStyle(v);
  return {n: f.length, alto: f.map((x) => Math.round(q(x).height)), larg: f.map((x) => Math.round(q(x).width)), topo: f.map((x) => Math.round(q(x).top)), pronta: f.every((x) => x.querySelector('img').naturalWidth > 0),
    fora: f.filter((x) => q(x).right > q(v).right - parseFloat(cs.paddingRight) + 1).length, lado: document.documentElement.scrollWidth - innerWidth}; }"""
BAR = """(el) => { const q = (x) => x.getBoundingClientRect(), t = el.renderRoot.querySelector('.wtools'), b = [...t.children].map(q), p = [...el.renderRoot.querySelectorAll('.wpop button')];
  return {n: b.length, menor: Math.round(Math.min(...b.map((x) => x.width))), sobra: Math.round(b.at(-1).right - q(t).right), junta: b.some((x, i) => i && x.left < b[i - 1].right - 0.5), corta: [...t.children, ...p].filter((x) => x.scrollWidth > x.clientWidth + 1).length,
    pop: p.map((x) => x.innerText.trim()), popLarg: new Set(p.map((x) => Math.round(q(x).width))).size, popAlto: p.map((x) => Math.round(q(x).height))}; }"""

with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
    for w, h, theme_name in ((390, 844, "light"), (320, 640, "dark"), (1280, 800, "light")):
        phone_num = w < 700
        tag = f"{w} px"
        ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=theme_name, has_touch=phone_num, is_mobile=phone_num, device_scale_factor=2 if phone_num else 1, permissions=["camera"])
        ctx.set_default_timeout(8000)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(PREVIEW)
        a = pg.locator("memoria-app")
        a.locator(".page-title").first.wait_for()
        pg.wait_for_timeout(300)
        horizontal, vertical = [{"name": f"{n}.jpg", "mimeType": "image/jpeg", "buffer": base64.b64decode(pg.evaluate(DRAWING, t))} for n, t in (("sol", [2000, 1500]), ("casa", [900, 1200]))]
        waits = lambda ms=350: pg.wait_for_timeout(ms)
        toast = lambda: " ".join(a.locator(".toast").inner_text().split())
        text = lambda: a.evaluate("(el) => el._page(el._pad.page).text")
        bid = a.evaluate("async (el) => { const b = await el.api.saveBlock({name: 'Escola do Davi', color: 'azul'}); await el.api.savePage({block: b.id, text: 'Desenhos do Davi\\nO sol e a casa\\nPara a parede'}); return b.id; }")
        waits(300)
        a.evaluate("(el, id) => el._go('/bloco/' + id)", bid)
        waits(500)
        ta = a.locator(".pad textarea.ink").first
        photo = a.locator("nav.write .wbtn[aria-label='Foto']")
        menu = a.locator("nav.write .wpop")

        # ---- a barra: seis botões e o Pronto na largura do celular; a Foto abre as duas escolhas, sem fechar o teclado
        ta.click()
        ta.evaluate("(t) => { const i = t.value.indexOf('casa'); t.setSelectionRange(i, i); }")
        photo.click()
        waits(200)
        m = a.evaluate(BAR)
        check(m["n"] == 7 and m["sobra"] <= 0 and not m["junta"] and m["corta"] == 0 and m["menor"] >= 32, f"{tag}: a barra cabe na tela ({m})")
        check(m["pop"] == ["Tirar foto", "Escolher foto"] and m["popLarg"] == 1 and m["popAlto"] == [50, 50] and photo.get_attribute("aria-expanded") == "true", f"{tag}: as duas escolhas ({m['pop']})")
        check(a.evaluate("(el) => el.renderRoot.activeElement?.matches('textarea.ink')"), f"{tag}: o cursor continua na folha")
        pg.screenshot(path=str(SHOTS / f"foto-barra-{w}.png"))

        # ---- escolher: entra embaixo da linha do cursor
        with pg.expect_file_chooser() as fc:
            menu.locator("button", has_text="Escolher foto").click()
        check(fc.value.is_multiple(), f"{tag}: dá para escolher várias")
        fc.value.set_files([horizontal])
        a.locator(".pad .photo-dialog img").first.wait_for()
        waits(500)
        t = text().split("\n")
        check(len(t) == 4 and t[0] == "Desenhos do Davi" and t[2].startswith("[Foto ") and t[2].endswith("h]") and t[3] == "Para a parede" and toast() == "Foto na folha", f"{tag}: embaixo da linha do cursor ({t})")
        m = a.evaluate(SHEET)
        check(m["n"] == 1 and m["alto"] == [224] and m["pronta"] and m["fora"] == 0 and m["lado"] <= 0, f"{tag}: 7 linhas de altura, dentro da folha ({m})")

        # ---- outra ao lado: com o cursor na linha da foto
        ta.evaluate("(t) => { t.focus(); const i = t.value.indexOf(']') + 1; t.setSelectionRange(i, i); }")
        waits(200)
        photo.click()
        with pg.expect_file_chooser() as fc:
            menu.locator("button", has_text="Escolher foto").click()
        fc.value.set_files([vertical])
        waits(900)
        t = text().split("\n")
        m = a.evaluate(SHEET)
        check(len(t) == 4 and t[2].count("[Foto ") == 2 and t[2].endswith("v]") and m["n"] == 2 and m["alto"] == [224, 224], f"{tag}: a segunda ao lado ({t[2]})")
        check(m["fora"] == 0 and m["lado"] <= 0, f"{tag}: as duas dentro da folha ({m})")
        waits(3500)
        pg.screenshot(path=str(SHOTS / f"foto-folha-{w}.png"))

        # ---- o toque abre em tela cheia, sem começar a escrever; o Voltar fecha só ela
        mini = a.locator(".pad .ink-view:not(.measure) .photo-dialog")
        screen = a.locator(".photo-screen")
        mini.first.click()
        waits(300)
        g = screen.evaluate("(d) => { const q = (x) => x.getBoundingClientRect(), i = q(d.querySelector('img')), t = q(d.querySelector('.photo-remove')); return [i.left >= 0 && i.right <= innerWidth && i.top >= 0 && i.bottom <= innerHeight, i.width > 200, t.left >= 0 && t.right <= innerWidth, Math.round(t.height)]; }")
        check(g[:3] == [True, True, True] and g[3] == 50 and a.evaluate("(el) => el._editing == null"), f"{tag}: a foto inteira, com o Tirar da folha ({g})")
        check(a.evaluate("(el) => el.renderRoot.activeElement?.getAttribute('aria-label')") == "Fechar", f"{tag}: o foco vai para o Fechar")
        pg.screenshot(path=str(SHOTS / f"foto-aberta-{w}.png"))
        pg.go_back()
        waits(300)
        check(screen.count() == 0 and a.locator(".pad .photo-dialog").count() > 0 and a.evaluate("(el) => el._view().name") == "block", f"{tag}: o Voltar fecha só a foto")
        mini.first.click()
        waits(200)
        pg.keyboard.press("Escape")
        waits(300)
        check(screen.count() == 0 and a.evaluate("(el) => el._view().name") == "block" and not a.evaluate("() => !!(history.state && history.state.rvFoto)"), f"{tag}: o Esc fecha")

        # ---- Tirar da folha, e o Desfazer
        before = text()
        mini.last.click()
        waits(200)
        screen.locator(".photo-remove").click()
        waits(500)
        check(screen.count() == 0 and text().count("[Foto ") == 1 and "[Foto  " not in text() and toast().startswith("Foto tirada da folha"), f"{tag}: Tirar da folha ({text()!r})")
        a.locator(".toast button", has_text="Desfazer").click()
        waits(300)
        check(text() == before and a.evaluate(SHEET)["n"] == 2, f"{tag}: o Desfazer traz de volta")

        # ---- a lista de Folhas e o nome: sem a marca
        a.evaluate("async (el, id) => { await el.api.savePage({block: id, text: '[Foto abc1234q]\\nReceita da Maria Aparecida'}); await el.api.savePage({block: id, text: '[Foto abc1234q]'}); el._go('/buscar'); await el.updateComplete; }", bid)
        waits(600)
        rows = a.locator("main").inner_text()
        check("[Foto" not in rows and "Receita da Maria Aparecida" in rows and "\nFoto\n" in rows, f"{tag}: nas Folhas, o nome sem a marca")

        # ---- a que não está mais guardada: o lugar dela diz, e dá para tirar
        a.evaluate("(el, id) => el._go('/bloco/' + id)", bid)
        waits(700)
        missing = a.locator(".pad .ink-view:not(.measure) .photo-dialog.missing")
        check(missing.count() == 1 and missing.inner_text() == "Foto não encontrada" and missing.evaluate("(x) => x.getBoundingClientRect().height") == 224, f"{tag}: a foto que falta")
        missing.click()
        waits(200)
        check("não está mais guardada" in screen.inner_text(), f"{tag}: aberta, ela diz por quê")
        screen.locator(".cam-btn").click()
        waits(300)

        # ---- numa folha nova, tirar com a câmera do app
        a.evaluate("(el, id) => el._openPage(id, 'new')", bid)
        waits(700)
        ta.click()
        photo.click()
        menu.locator("button", has_text="Tirar foto").click()
        cam = a.locator(".cam")
        cam.locator(".cam-shutter:not([disabled])").wait_for()
        waits(500)
        check(cam.locator(".cam-title").inner_text() == "Tirar foto" and cam.locator(".cam-hint").inner_text() == "Enquadre e toque no botão", f"{tag}: a câmera do MemorIA")
        cam.locator(".cam-shutter").click()
        cam.locator(".cam-done", has_text="(1)").click()
        a.locator(".pad .ink-view:not(.measure) .photo-dialog img").first.wait_for()
        waits(500)
        t = text()
        check(t.startswith("[Foto ") and len(t) == 15 and a.evaluate(SHEET)["pronta"] and cam.count() == 0, f"{tag}: a folha nova nasce com a foto ({t})")

        # ---- Procurar nas fotos: a chave, o Ler as de antes, o que há na foto embaixo dela, o Corrigir e a busca
        mini.first.click()
        waits(300)
        check(a.locator(".photo-fix").count() == 0, f"{tag}: desligada, a foto não fala da busca")
        pg.keyboard.press("Escape")
        waits(200)
        a.evaluate("(el) => el._go('/config/opcoes')")
        waits(600)
        pn = a.locator("#procurar")
        pn.locator(".switch").click()
        waits(300)
        check("fotos de antes" in pn.inner_text(), f"{tag}: ligada, oferece ler as de antes")
        leeway = pn.evaluate("(p) => { const q = (x) => x.getBoundingClientRect(); return [Math.round(q(p).bottom - q(p.querySelector('.btn')).bottom), Math.round(q(p.querySelector('.sec-ic, .ic, svg')).top - q(p).top)]; }")
        check(leeway[0] == 24 or leeway[0] == 23, f"{tag}: o botão não cola na borda do cartão ({leeway})")
        pn.locator("button.btn").click()
        waits(100)
        check("Lendo as fotos: falta" in pn.inner_text(), f"{tag}: diz quantas faltam")
        a.evaluate("async (el) => { for (let i = 0; i < 60 && el._photosWithoutWords(); i++) await new Promise((r) => setTimeout(r, 100)); }")
        waits(200)
        check("Lendo" not in pn.inner_text() and "antes" not in pn.inner_text(), f"{tag}: lidas todas, o botão sai")
        a.evaluate("(el, id) => el._go('/bloco/' + id)", bid)
        waits(700)
        a.locator(".pad .ink-view:not(.measure) .photo-dialog:not(.missing)").first.click()
        waits(400)
        wide = screen.evaluate("(d) => { const q = (x) => x.getBoundingClientRect(), pe = q(d.querySelector('.photo-footer')), b = [...d.querySelectorAll('.photo-footer .btn')].map(q), t = q(d.querySelector('.photo-said')); return [Math.round(t.width - pe.width), b.length, Math.round(b[0].width - b[1].width), b[0].height, b[0].top === b[1].top, t.bottom <= b[0].top, q(d.querySelector('img')).bottom <= t.top]; }")
        check(wide == [0, 2, 0, 50, True, True, True], f"{tag}: o que há na foto na largura toda, e os dois botões iguais ({wide})")
        screen.locator(".photo-fix").click()
        waits(200)
        field = screen.locator("textarea")
        field.fill("Portão novo da garagem")
        check(field.evaluate("(t) => Math.round(t.getBoundingClientRect().width - t.closest('.photo-footer').getBoundingClientRect().width)") == 0, f"{tag}: o campo na largura toda")
        pg.keyboard.press("Escape")
        waits(150)
        check(screen.count() == 1 and field.count() == 0 and "Quadro de luz" in screen.inner_text(), f"{tag}: o Esc desiste da correção e deixa a foto")
        screen.locator(".photo-fix").click()
        field.fill("Portão novo da garagem")
        screen.locator(".btn.primary").click()
        waits(400)
        check(screen.locator(".photo-said").inner_text() == "Portão novo da garagem", f"{tag}: a correção fica")
        screen.locator(".cam-btn").click()
        waits(300)
        a.evaluate("(el) => el._go('/buscar')")
        waits(500)
        a.locator("main input").first.fill("garagem")
        waits(500)
        check("Na foto: Portão novo da garagem" in a.locator("main").inner_text(), f"{tag}: o Procurar acha pela foto e mostra o porquê")
        a.locator("main input").first.fill("")
        a.evaluate("(el, id) => el._go('/bloco/' + id)", bid)
        waits(700)

        # ---- na Tela cheia (só em tela grande), a foto abre só para olhar
        if w >= 1000:
            a.evaluate("(el) => el._setFull(true)")
            waits(700)
            a.locator(".pad .ink-view:not(.measure) .photo-dialog").first.click()
            waits(200)
            check(screen.count() == 1 and screen.locator(".photo-remove").count() == 0, f"{tag}: na Tela cheia, sem o Tirar da folha")
            pg.keyboard.press("Escape")
            waits(300)
            check(screen.count() == 0 and a.evaluate("(el) => el._fullOn()"), f"{tag}: o Esc fecha a foto e deixa a Tela cheia")
        check(errs == [], f"{tag}: nenhum erro na página ({errs[:2]})")
        ctx.close()
    b.close()

print(f"\n{n_ok} ok, {len(failed)} falhas")
for f in failed:
    print(" -", f)
sys.exit(1 if failed else 0)
