# MemorIA 1.136.0 (a ideia ME-S01, "Gravar a consulta ou a reunião"): na Nova folha, o Gravar conversa com um microfone de mentira do
# navegador; a faixa em todas as telas; a rede que cai; o cartão do Agora; e a janela O que fazer com a de outro app (inventada).
#
# Usa a prévia (sem servidor): cd frontend && npm run build, e então
#   python3 tests/record_check.py [pasta das fotos]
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


# a janela de cadastro da CronologIA ou do ResolvIA, inventada: o nome, o dia e a hora do endereço, o Salvar e o fechar que pedem a ela
ANOTHER_ONE = """<!DOCTYPE html><meta charset="utf-8"><body style="margin:0;font-family:sans-serif"><div class="sheet" style="padding:20px"><div style="height:260px">
<h3>Novo</h3><input id="nome"><input id="quando"><button id="salvar">Salvar</button></div></div><script>
const q = new URLSearchParams(location.search), diz = (novo) => parent.postMessage({novo, tipo: q.get('novo')}, location.origin);
nome.value = q.get('nome'); quando.value = (q.get('data') || '') + ' ' + (q.get('hora') || ''); salvar.onclick = () => diz('salvo');
onmessage = (e) => e.data.novo === 'fechar' && diz('fechou'); setTimeout(() => diz('pronto'), 200);</script></body>"""
REMAINDER = "(el) => { const s = el.renderRoot.querySelector('.sheet') || el.renderRoot.querySelector('main'); return [s.scrollWidth - s.clientWidth, [...s.querySelectorAll('button span, .btn')].filter((b) => b.offsetWidth && b.scrollWidth > b.clientWidth + 1).map((b) => b.textContent.trim())]; }"
HEIGHTS = "(el, q) => [...el.renderRoot.querySelectorAll(q)].map((b) => Math.round(b.getBoundingClientRect().height))"

with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"])
    for w, h, theme_name in ((390, 844, "light"), (320, 640, "dark"), (1280, 800, "light")):
        phone_num = w < 700
        tag = f"{w} px"
        ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=theme_name, has_touch=phone_num, is_mobile=phone_num, device_scale_factor=2 if phone_num else 1, permissions=["microphone"])
        ctx.set_default_timeout(8000)
        ctx.route("http://localhost:8199/**", lambda r: r.fulfill(body=ANOTHER_ONE if "/app/" in r.request.url else PREVIEW.read_text(encoding="utf-8"), content_type="text/html; charset=utf-8"))
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto("http://localhost:8199/")
        a = pg.locator("memoria-app")
        a.locator(".page-title").first.wait_for()
        pg.wait_for_timeout(400)
        sheet = a.locator(".sheet")
        band = a.locator(".strip-recording")
        photo = lambda name: pg.screenshot(path=str(SHOTS / f"gravar-{name}-{w}.png"))
        new_one = lambda: (a.evaluate("(el) => el._openNew('pick')"), pg.wait_for_timeout(400))
        option = sheet.locator(".imp-opt", has_text="Gravar conversa")

        # ---- desligado de início; a chave no Falar
        new_one()
        check(option.count() == 0, f"{tag}: desligado de início, a opção não aparece")
        a.evaluate("(el) => el._closeSheet()")
        pg.wait_for_timeout(300)
        a.evaluate("(el) => el._go('/config')")
        pg.wait_for_timeout(500)
        a.evaluate("(el) => { const f = el.renderRoot.querySelector('#falar'); if (f.classList.contains('folded')) f.querySelector('.more-head').click(); }")
        pg.wait_for_timeout(300)
        key = a.locator("#falar .switch-row", has_text="Gravar conversa")
        key.locator("input[role=switch]").evaluate("(e) => e.click()")
        pg.wait_for_timeout(300)
        check("Avise quem vai ser gravado" in a.locator("#falar").inner_text(), f"{tag}: ligada, a chave diz para avisar e para onde o áudio vai")
        key.scroll_into_view_if_needed()
        photo("chave")

        # ---- começar
        a.evaluate("(el) => el._go('')")
        new_one()
        check(option.count() == 1, f"{tag}: a opção na Nova folha")
        photo("nova")
        option.click()
        pg.wait_for_timeout(500)
        check("Avise quem vai ser gravado" in sheet.inner_text() and sheet.locator(".pick.list").count() > 1, f"{tag}: antes de gravar, o aviso e o bloco")
        check(a.evaluate(REMAINDER) == [0, []], f"{tag}: nada corta nem passa da largura ({a.evaluate(REMAINDER)})")
        photo("comecar")
        sheet.locator(".btn", has_text="Começar a gravar").click()
        sheet.locator(".voice-state", has_text="Gravando").wait_for()
        pg.wait_for_timeout(3300)
        photo("gravando")
        check(sheet.locator(".sheet-actions .btn").count() == 2 and a.evaluate(REMAINDER) == [0, []], f"{tag}: gravando, o Descartar e o Pronto")
        wid = [round(x.bounding_box()["width"]) for x in sheet.locator(".sheet-actions .btn").all()]
        check(wid[0] < wid[1], f"{tag}: o Descartar é o pequeno, à esquerda ({wid})")

        # ---- a janela fechada: a gravação continua, com a faixa em todas as telas
        sheet.locator("[aria-label=Fechar]").click()
        pg.wait_for_timeout(500)
        check(sheet.count() == 0 and band.is_visible() and "Gravando 0:0" in band.inner_text(), f"{tag}: fechada, a faixa diz que continua ({band.inner_text()})")
        a.evaluate("(el) => el._go('/blocos')")
        pg.wait_for_timeout(300)
        check(band.is_visible(), f"{tag}: também em Blocos")
        photo("faixa")
        a.evaluate("(el) => { el.api.semRede = true; }")
        pg.wait_for_timeout(5200)
        band.click()
        pg.wait_for_timeout(400)
        check("Sem conexão" in sheet.inner_text(), f"{tag}: sem a rede, o áudio espera no aparelho")
        photo("semrede")
        sheet.locator(".btn", has_text="Pronto").click()
        pg.wait_for_timeout(300)
        check("Guardando a gravação" in sheet.inner_text(), f"{tag}: o Pronto espera a rede")
        photo("guardando")
        a.evaluate("(el) => { el.api.semRede = false; el._go(''); }")
        band.wait_for(state="detached")
        check(band.count() == 0, f"{tag}: terminou, a faixa sai")
        heard = a.evaluate("(el) => el.api.som / 32000")
        check(heard >= 8, f"{tag}: o som inteiro chegou ({heard:.1f} s)")

        # ---- o cartão do Agora
        a.evaluate("(el) => { el._go('/blocos'); el._go(''); }")
        card = a.locator(".panel.recording")
        card.locator(".btn", has_text="Abrir a folha").wait_for()
        pg.wait_for_timeout(300)
        check(a.evaluate("(el) => el._openNow()") >= 1 and a.evaluate("(el) => el._nowLabel(el._openNow())").endswith("1 conversa gravada"), f"{tag}: pronta, conta no número do Agora")
        check(a.evaluate(REMAINDER)[0] == 0, f"{tag}: o cartão não passa da largura")
        photo("pronta")

        # ---- O que fazer
        card.locator(".btn", has_text="O que fazer").click()
        pg.wait_for_timeout(500)
        check(sheet.locator(".pending-item").count() == 3 and sheet.locator(".pending-bts .pick").count() == 9, f"{tag}: três linhas, cada uma com três destinos")
        check(a.evaluate(REMAINDER) == [0, []], f"{tag}: os botões inteiros ({a.evaluate(REMAINDER)})")
        check(len(set(a.evaluate(HEIGHTS, ".pending-bts .pick"))) == 1, f"{tag}: os botões da mesma altura ({a.evaluate(HEIGHTS, '.pending-bts .pick')})")
        photo("fazer")
        sheet.locator("[aria-label='Pôr na agenda: Voltar na consulta']").click()
        q = pg.frame_locator("memoria-app .sheet-rv iframe")
        q.locator("#nome").wait_for()
        a.locator(".sheet-rv.ready").wait_for()
        pg.wait_for_timeout(500)
        check(q.locator("#nome").input_value() == "Voltar na consulta" and q.locator("#quando").input_value() == "2027-01-08 15:30", f"{tag}: a janela da agenda já preenchida")
        check(abs(sheet.bounding_box()["height"] - 300) < 40, f"{tag}: da altura do que ela tem ({sheet.bounding_box()['height']:.0f})")
        pg.go_back()
        sheet.locator(".pending-item").first.wait_for()
        pg.wait_for_timeout(400)
        check(sheet.locator(".pending-gone").count() == 0, f"{tag}: o Voltar fecha só a janela do outro app, sem marcar")
        sheet.locator("[aria-label='Pôr na agenda: Voltar na consulta']").click()
        a.locator(".sheet-rv.ready").wait_for()
        q.locator("#salvar").click()
        sheet.locator(".pending-gone").wait_for()
        check(sheet.locator(".pending-gone").inner_text().strip() == "Na agenda", f"{tag}: salva, a linha diz para onde foi")
        photo("foi")
        pg.go_back()
        pg.wait_for_timeout(500)
        check(sheet.count() == 0 and card.count() == 1, f"{tag}: o Voltar fecha a lista, e o cartão fica")
        card.locator(".btn", has_text="Abrir a folha").click()
        pg.wait_for_timeout(700)
        txt = a.evaluate("(el) => el._page(el._pad.page).text")
        check("☑ Voltar na consulta: 08/01/2027 às 15:30 (na agenda)" in txt, f"{tag}: a folha aberta, com a linha marcada")
        photo("folha")
        check(a.evaluate("(el) => el._pendingRecordings()") == 0, f"{tag}: aberta, sai do Agora")
        a.evaluate("(el) => el._openPageMenu(el._pad.page)")
        pg.wait_for_timeout(400)
        check(sheet.locator(".menu-row", has_text="O que fazer").count() == 1, f"{tag}: e o O que fazer continua no ⋯ da folha")

        # ---- os outros estados do cartão
        a.evaluate("""(el) => { el._closeSheet(); el._go(''); const b = el._blocks()[0].id, em = new Date(2027, 0, 4, 14, 5).getTime();
          el.api.grava.gravacoes = [{id: 'p', bloco: b, em, estado: 'parada', segundos: 1920}, {id: 'f', bloco: b, em, estado: 'falhou', segundos: 4000, erro: 'O Gemini pelo CorrerIA não respondeu. Tente de novo.'}, {id: 'e', bloco: b, em, estado: 'escrevendo', segundos: 3000, parte: 2, partes: 8}];
          el.api.emitWrite(); }""")
        pg.wait_for_timeout(700)
        check(card.count() == 3 and a.evaluate(REMAINDER)[0] == 0, f"{tag}: a que parou, a que falhou e a que está sendo escrita")
        card.first.scroll_into_view_if_needed()
        photo("cartoes")
        card.nth(0).locator("[aria-label='Apagar a gravação']").click()
        pg.wait_for_timeout(400)
        photo("apagar")
        sheet.locator(".btn.danger").click()
        pg.wait_for_timeout(500)
        check(card.count() == 2, f"{tag}: apagada, o cartão sai")
        check(not errs, f"{tag}: sem erros na página ({errs})")
        ctx.close()
    b.close()

print(f"{n_ok} ok, {len(failed)} falhas")
for f in failed:
    print("  FALHOU", f)
sys.exit(1 if failed else 0)
