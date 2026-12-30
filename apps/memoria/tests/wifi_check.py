# MemorIA 1.137.0: o Wi-Fi da visita (ME-P01) e o telefone que vira botão (ME-P05).
# O Wi-Fi: a linha no ⋯ da folha, a janela (o que falta em cada campo, a pergunta ao fechar), o cartão no alto da folha com o QR Code
# lido de volta da foto da tela, quadradinho por quadradinho, com o fundo branco e a margem também no escuro, a senha escondida até
# tocar, o Tirar com o Desfazer, e o cartão no caderno aberto, no Rolar e na Tela cheia. O telefone: o Ligar e o WhatsApp ao lado do
# número na folha (sem mudar o texto, também depois de escrever) e na resposta da Conversa.
#
# Usa a prévia (sem servidor) e o node: cd frontend && npm run build, e então
#   python3 tests/wifi_check.py [pasta das fotos]
import base64, json, os, subprocess, sys, tempfile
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


NETWORK, PASSWORD = "Casa Aurora Visitas", "cafe-quente"
QR = (REPO / "rootfs" / "app" / "reports" / "qr.js").as_uri()
CORRECT = json.loads(subprocess.run(["node", "--input-type=module", "-e", f"import {{ matrix }} from '{QR}'; console.log(JSON.stringify(matrix('WIFI:T:WPA;S:{NETWORK};P:{PASSWORD};;').map((l) => [...l].map(Boolean))))"],
                                  capture_output=True, text=True, check=True).stdout)
SHEET = "Para a visita\n☐ Toalha no armário\nPediatra: (51) 99999-1234\n**Portaria** 51 3333-1234, dia todo\nFarmácia 0800 333 1234"

# a foto do desenho, de volta aos quadradinhos: o meio de cada um, claro ou escuro, com a margem
READ_PHOTO = """async ([png, n]) => { const img = new Image(); img.src = 'data:image/png;base64,' + png; await img.decode();
  const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const x = c.getContext('2d'); x.drawImage(img, 0, 0);
  const claro = (i, j) => { const d = x.getImageData(Math.floor((i + 0.5) * img.width / n), Math.floor((j + 0.5) * img.height / n), 1, 1).data; return d[0] > 240 && d[1] > 240 && d[2] > 240 ? 1 : d[0] < 15 && d[1] < 15 && d[2] < 15 ? 0 : -1; };
  return Array.from({length: n}, (_, j) => Array.from({length: n}, (_, i) => claro(i, j))); }"""
# o cartão e a folha: nada passa da folha, o texto de baixo nas linhas do caderno, os botões com o texto inteiro
MEASURE_JS = """(el) => { const v = [...el.renderRoot.querySelectorAll('.ink-view')].find((x) => !x.closest('.measure') && x.querySelector('.wf') && x.getBoundingClientRect().height), q = (x) => x.getBoundingClientRect();
  const f = q(v.closest('.leaf')), wf = v.querySelector('.wf'), qr = q(wf.querySelector('.wf-qr')), b = [...wf.querySelectorAll('.btn')];
  const alem = [...wf.querySelectorAll('*')].filter((x) => q(x).width && (q(x).right > f.right + 1 || q(x).left < f.left - 1)).map((x) => x.className.baseVal || x.className || x.tagName);
  return {alem, qr: [Math.round(qr.width), Math.round(qr.height)], linhas: Math.round(q(wf).height) % 32, botoes: b.map((x) => [x.textContent.trim(), Math.round(q(x).height), x.scrollWidth <= x.clientWidth, Math.round(q(x).width)]),
    colunaDosBotoes: Math.round(q(wf.querySelector('.wf-btns')).width), rola: v.scrollWidth - v.clientWidth, letra: b.length ? getComputedStyle(b[0]).fontSize : ''}; }"""
# os botões do telefone: na altura da linha (sem empurrar a de baixo), com o texto inteiro, dentro da folha
TEL = """(el) => { const q = (x) => x.getBoundingClientRect(), l = [...el.renderRoot.querySelectorAll('.ink-view:not(.measure) .lnk.tel')].filter((x) => q(x).width && !x.closest('.measure'));
  return l.map((x) => { const f = q(x.closest('.leaf')), s = x.querySelector('span'); return [x.textContent.trim(), x.getAttribute('href'), q(x).height <= 32 && q(x).right <= f.right && q(x).left >= f.left && s.scrollWidth <= s.clientWidth && s.scrollHeight <= s.clientHeight + 1]; }); }"""
BUTTONS = [["Ligar", "tel:+5551999991234", True], ["WhatsApp", "https://wa.me/5551999991234", True], ["Ligar", "tel:+555133331234", True], ["Ligar", "tel:08003331234", True]]

with sync_playwright() as p:
    b = p.chromium.launch()
    reader = b.new_page()
    for w, h, theme_name in ((390, 844, "light"), (390, 844, "dark"), (320, 640, "light"), (320, 640, "dark"), (1280, 800, "light"), (1280, 800, "dark")):
        phone_num = w < 700
        tag, n = f"{w} px {'escuro' if theme_name == 'dark' else 'claro'}", f"{w}-{theme_name}"
        ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=theme_name, has_touch=phone_num, is_mobile=phone_num, device_scale_factor=2 if phone_num else 1)
        ctx.set_default_timeout(8000)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(PREVIEW)
        a = pg.locator("memoria-app")
        a.locator(".page-title").first.wait_for()
        pg.wait_for_timeout(400)
        sheet = a.locator(".sheet")
        toast = lambda: " ".join(a.locator(".toast").inner_text().split())
        text = lambda: a.evaluate("(el, id) => el._page(id).text", pid)
        wifi = lambda: a.evaluate("(el, id) => el._wifiOf(id) || null", pid)
        card = a.locator(".ink-view:visible .wf").first

        # ---- o telefone na folha
        pid = a.evaluate("async (el, t) => { const p = await el.api.savePage({block: 'ideias00001', text: t}); await new Promise((r) => setTimeout(r, 100)); el._openPage('ideias00001', p.id); return p.id; }", SHEET)
        pg.wait_for_timeout(700)
        has = a.evaluate(TEL)
        check(has == BUTTONS, f"{tag}: o Ligar e o WhatsApp ao lado de cada telefone, inteiros e na altura da linha ({has})")
        check(text() == SHEET, f"{tag}: o texto da folha não muda")
        pg.screenshot(path=str(SHOTS / f"telefone-{n}.png"))
        # o toque no botão não abre a folha para escrever; escrever não leva os botões para o texto
        a.evaluate("(el) => { for (const x of el.renderRoot.querySelectorAll('.lnk.tel')) x.addEventListener('click', (e) => e.preventDefault()); }")
        a.locator(".ink-view:visible .lnk.tel").first.click()
        pg.wait_for_timeout(200)
        check(a.evaluate("(el) => el._editing") is None, f"{tag}: o toque no Ligar não abre a folha para escrever")
        a.evaluate("""(el, id) => { el._editPage ? el._editPage(id) : 0; }""", pid)
        point = a.evaluate("""(el) => { const s = [...el.renderRoot.querySelectorAll('.ink-view span[data-o]')].find((x) => x.textContent.includes('dia todo') && x.getBoundingClientRect().width); if (!s) return null;
          const t = [...s.childNodes].find((x) => x.nodeType === 3), i = t.textContent.indexOf('dia todo'), r = document.createRange(); r.setStart(t, i); r.setEnd(t, i + 1); const q = r.getBoundingClientRect(); return [q.x + 1, q.y + q.height / 2, Number(s.dataset.o) + i]; }""")
        pg.mouse.click(point[0], point[1])
        pg.wait_for_timeout(400)
        pg.keyboard.type("o ")
        pg.wait_for_timeout(900)
        check(text() == SHEET.replace("dia todo", "o dia todo"), f"{tag}: escrever depois do telefone põe a letra no lugar do toque, e só ela ({text()!r})")
        a.evaluate("(el) => { el.renderRoot.activeElement && el.renderRoot.activeElement.blur(); }")
        pg.wait_for_timeout(500)
        check([x[1] for x in a.evaluate(TEL)] == [x[1] for x in BUTTONS], f"{tag}: ao parar de escrever, os botões voltam")

        # ---- a linha no ⋯ e a janela
        a.evaluate("(el) => el._openPageMenu()")
        pg.wait_for_timeout(400)
        a.evaluate("(el) => { for (const f of el.renderRoot.querySelectorAll('.sheet .field.page-opts .flabel')) if (!f.closest('.field').querySelector('.menu-row')?.offsetHeight) f.click(); }")
        row = sheet.locator(".menu-row", has_text="Wi-Fi da visita")
        check(row.count() == 1, f"{tag}: o Wi-Fi da visita no ⋯ da folha")
        row.scroll_into_view_if_needed()
        pg.screenshot(path=str(SHOTS / f"wifi-menu-{n}.png"))
        row.click()
        pg.wait_for_timeout(500)
        focus = a.evaluate("(el) => (el.renderRoot.activeElement || {}).tagName === 'INPUT'")
        check(focus == (not phone_num), f"{tag}: {'nada abre o teclado sozinho' if phone_num else 'o cursor no nome da rede'}")
        fields = [" ".join(t.split()) for t in sheet.locator(".flabel").all_inner_texts()]
        check(fields == ["Nome da rede", "Segurança", "Senha", "Opções"], f"{tag}: os campos ({fields})")
        check(sheet.locator("#wf-password").get_attribute("type") == "password", f"{tag}: a senha escondida ao escrever")
        pg.screenshot(path=str(SHOTS / f"wifi-janela-{n}.png"))
        save = sheet.locator(".sheet-actions .btn.primary")
        save.click()
        check(sheet.locator(".field-error").all_inner_texts() == ["Escreva o nome da rede."], f"{tag}: sem o nome, o aviso no campo")
        sheet.locator('input[data-obrigatorio="rede"]').fill(NETWORK)
        sheet.locator("#wf-password").fill("cafe")
        save.click()
        check(sheet.locator(".field-error").all_inner_texts() == ["A senha do Wi-Fi tem pelo menos 8 letras ou números."], f"{tag}: a senha curta, o aviso no campo")
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(SHOTS / f"wifi-falta-{n}.png"))
        # fechar com mudança pergunta
        sheet.locator('[aria-label="Fechar"]').first.click()
        pg.wait_for_timeout(300)
        box = a.locator(".leave-box")
        check(box.is_visible() and "Salvar as mudanças?" in box.inner_text(), f"{tag}: fechar com mudança pergunta")
        pg.screenshot(path=str(SHOTS / f"wifi-pergunta-{n}.png"))
        box.locator("button", has_text="Salvar").last.click()
        pg.wait_for_timeout(300)
        check(not box.is_visible() and a.evaluate("(el) => el._sheet") == "wifi" and sheet.locator(".field-error").count() == 1 and wifi() is None, f"{tag}: o Salvar da pergunta com a senha curta fica na janela, com o aviso")
        sheet.locator("#wf-password").fill(PASSWORD)
        sheet.locator('.wf-field [aria-label="Mostrar a senha"]').click()
        check(sheet.locator("#wf-password").get_attribute("type") == "text", f"{tag}: o olho mostra a senha")
        save.click()
        pg.wait_for_timeout(700)
        check(wifi() == {"rede": NETWORK, "senha": PASSWORD} and toast() == "Wi-Fi na folha", f"{tag}: guardado ({wifi()}, {toast()})")
        check("o dia todo" in text() and PASSWORD not in a.evaluate("(el, id) => JSON.stringify(el._page(id))", pid), f"{tag}: a senha fica fora da folha")

        # ---- o cartão
        card.wait_for()
        m = a.evaluate(MEASURE_JS)
        check(m["alem"] == [] and m["rola"] <= 0 and m["linhas"] == 0 and m["qr"][0] == m["qr"][1] and m["qr"][0] % 32 == 0 and m["qr"][0] >= (224 if w < 360 else 288), f"{tag}: o cartão cabe na folha, o desenho grande e o texto nas linhas ({m})")
        check([x[:3] for x in m["botoes"]] == [["Mostrar a senha", 50, True], ["Imprimir", 50, True]] and (not phone_num or all(abs(x[3] - m["colunaDosBotoes"]) <= 1 for x in m["botoes"])), f"{tag}: os botões inteiros, de 50 px{', da largura toda' if phone_num else ''} ({m['botoes']})")
        drawing = card.locator(".wf-qr")
        drawing.scroll_into_view_if_needed()
        a.evaluate("(el) => { for (const x of el.renderRoot.querySelectorAll('.toast')) x.style.visibility = 'hidden'; }")
        side = len(CORRECT) + 8
        read_data = reader.evaluate(READ_PHOTO, [base64.b64encode(drawing.screenshot()).decode(), side])
        a.evaluate("(el) => { for (const x of el.renderRoot.querySelectorAll('.toast')) x.style.visibility = ''; }")
        inner = [[c == 0 for c in l[4:-4]] for l in read_data[4:-4]]
        margin = {c for j, l in enumerate(read_data) for i, c in enumerate(l) if not (4 <= i < side - 4 and 4 <= j < side - 4)}
        # o canto do branco é redondo: fora dele aparece a folha
        check(inner == CORRECT and margin <= {1, -1} and all(c == 1 for l in read_data[1:-1] for c in l[1:-1] if c != 0), f"{tag}: a foto do QR Code, quadradinho por quadradinho, com a margem branca")
        check(PASSWORD not in card.inner_text() and "••••••••" in card.inner_text(), f"{tag}: a senha escondida")
        pg.screenshot(path=str(SHOTS / f"wifi-cartao-{n}.png"))
        card.locator(".btn", has_text="Mostrar a senha").click()
        pg.wait_for_timeout(200)
        check(PASSWORD in card.inner_text() and a.evaluate("(el) => el._editing") is None, f"{tag}: um toque mostra a senha, sem abrir a folha para escrever")
        pg.screenshot(path=str(SHOTS / f"wifi-senha-{n}.png"))
        card.locator(".btn", has_text="Imprimir").click()
        pg.wait_for_timeout(200)
        check(toast() == "Na prévia o PDF não é baixado.", f"{tag}: o Imprimir ({toast()})")
        a.evaluate("(el) => el._go('/blocos')")
        pg.wait_for_timeout(300)
        a.evaluate("(el, id) => el._openPage('ideias00001', id)", pid)
        pg.wait_for_timeout(500)
        check(PASSWORD not in card.inner_text(), f"{tag}: ao sair da folha, a senha se esconde")

        # ---- no Rolar (celular) e na Tela cheia (computador)
        if phone_num:
            a.evaluate("(el) => el.api.saveSettings ? el.api.saveSettings({app: {view: 'rolar'}}) : 0")
            a.evaluate("(el) => { el._data = {...el._data, app: {...el._data.app, view: 'rolar'}}; }")
            pg.wait_for_timeout(500)
            m = a.evaluate(MEASURE_JS)
            check(a.locator(".pad.roll").count() == 1 and m["alem"] == [], f"{tag}: no Rolar, o cartão na folha ({m})")
            card.scroll_into_view_if_needed()
            pg.wait_for_timeout(200)
            pg.screenshot(path=str(SHOTS / f"wifi-rolar-{n}.png"))
            a.evaluate("(el) => { const {view, ...app} = el._data.app; el._data = {...el._data, app}; el.api.saveSettings && el.api.saveSettings({app: {view: 'caderno'}}); }")
            pg.wait_for_timeout(400)
        else:
            a.evaluate("(el) => el._go('/agora')")
            pg.wait_for_timeout(400)
            a.locator(".brand-head .full-btn:visible").first.click()
            pg.wait_for_timeout(300)
            a.evaluate("(el, id) => el._openPage('ideias00001', id)", pid)
            pg.wait_for_timeout(600)
            check(a.evaluate("(el) => el.hasAttribute('full')") and [x[0] for x in a.evaluate(MEASURE_JS)["botoes"]] == ["Mostrar a senha"], f"{tag}: na Tela cheia, o desenho sem o Imprimir")
            pg.screenshot(path=str(SHOTS / f"wifi-cheia-{n}.png"))
            a.locator(".full-leave").click()
            pg.wait_for_timeout(400)
            check(not a.evaluate("(el) => el.hasAttribute('full')"), f"{tag}: fora da Tela cheia")
        a.evaluate("(el, id) => el._openPage('ideias00001', id)", pid)
        pg.wait_for_timeout(500)

        # ---- mudar para sem senha, tirar e desfazer
        a.evaluate("(el, id) => el._openWifi(id)", pid)
        pg.wait_for_timeout(400)
        check(sheet.locator('input[data-obrigatorio="rede"]').input_value() == NETWORK and save.inner_text().strip() == "Salvar", f"{tag}: mudar abre com o que já tem")
        pg.screenshot(path=str(SHOTS / f"wifi-mudar-{n}.png"))
        sheet.locator(".seg button", has_text="Sem senha").click()
        check(sheet.locator("#wf-password").count() == 0, f"{tag}: sem senha, o campo some")
        save.click()
        pg.wait_for_timeout(600)
        check(wifi() == {"rede": NETWORK} and "Sem senha" in card.inner_text(), f"{tag}: a rede sem senha")
        pg.screenshot(path=str(SHOTS / f"wifi-aberta-{n}.png"))
        a.evaluate("(el, id) => el._openWifi(id)", pid)
        pg.wait_for_timeout(300)
        remove = sheet.locator('[aria-label="Tirar o Wi-Fi da folha"]')
        q = lambda x: x.bounding_box()
        check(q(remove)["x"] < q(save)["x"] and q(remove)["width"] < q(save)["width"] and "danger" in remove.get_attribute("class"), f"{tag}: o Tirar, menor, em vermelho, à esquerda")
        remove.click()
        pg.wait_for_timeout(500)
        check(wifi() is None and card.count() == 0 and toast() == "Wi-Fi tirado da folha Desfazer", f"{tag}: tirado ({toast()})")
        a.locator(".toast button", has_text="Desfazer").click()
        pg.wait_for_timeout(500)
        check(wifi() == {"rede": NETWORK} and card.count() == 1, f"{tag}: o Desfazer põe de volta")

        # ---- apagar a folha diz que a senha não fica em Apagados; o Desfazer devolve tudo
        a.evaluate("(el, id) => el._confirmDeletePage(id)", pid)
        pg.wait_for_timeout(300)
        check("A senha do Wi-Fi não fica em Apagados." in sheet.inner_text(), f"{tag}: apagar a folha avisa da senha")
        pg.screenshot(path=str(SHOTS / f"wifi-apagar-{n}.png"))
        sheet.locator(".btn", has_text="Apagar folha").click()
        pg.wait_for_timeout(500)
        check(wifi() is None, f"{tag}: a folha apagada leva o Wi-Fi")
        a.locator(".toast button", has_text="Desfazer").click()
        pg.wait_for_timeout(1500)
        check(wifi() == {"rede": NETWORK} and "Pediatra" in text(), f"{tag}: o Desfazer traz a folha com o Wi-Fi")

        # ---- a resposta da Conversa
        a.evaluate("(el) => { el._openChat(); el._setChat ? 0 : 0; el._chat = {...el._chat, messages: [{role: 'user', text: 'Qual é o telefone da pediatra?'}, {role: 'ia', text: 'A pediatra atende no (51) 99999-1234. A portaria é o 51 3333-1234.'}]}; }")
        pg.wait_for_timeout(500)
        bubble = a.locator(".chat-bubble").last
        hrefs = [x.get_attribute("href") for x in bubble.locator("a.lnk.tel").all()]
        check(hrefs == ["tel:+5551999991234", "https://wa.me/5551999991234", "tel:+555133331234"], f"{tag}: na Conversa, os botões ao lado dos telefones ({hrefs})")
        fits = bubble.evaluate("(x) => { const r = x.getBoundingClientRect(); return [...x.querySelectorAll('.lnk')].every((l) => { const q = l.getBoundingClientRect(); return q.left >= r.left && q.right <= r.right && q.top >= r.top && q.bottom <= r.bottom; }); }")
        check(fits, f"{tag}: os botões dentro da bolha")
        pg.screenshot(path=str(SHOTS / f"telefone-conversa-{n}.png"))
        check(a.evaluate("() => document.documentElement.scrollWidth <= innerWidth"), f"{tag}: nada passa da largura")
        check(not errs, f"{tag}: sem erros na página ({errs})")
        ctx.close()
    b.close()

print(f"\n{n_ok} ok, {len(failed)} com falha")
for f in failed:
    print("  FAIL", f)
sys.exit(1 if failed else 0)
