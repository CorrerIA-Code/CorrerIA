# MemorIA 1.119.0: nada do que se escreve se perde. O servidor de verdade e duas telas (o celular da Ana e o computador do
# Beto) na mesma folha: cada um marca caixas e escreve ao mesmo tempo, em linhas diferentes (fica tudo, em uma folha só) e na
# mesma linha (as duas versões, e só duas); a folha e o bloco apagados no outro aparelho; o Desfazer da folha (com os horários)
# e o do bloco; a conexão que cai (o servidor é parado e volta), com o app aberto e com o app fechado; apagar sem conexão; e um
# texto maior que uma folha. Uma casa inventada (tests/fixtures/home.mjs).
#   python3 tests/two_screens_check.py [pasta das fotos]
import os, shutil, socket, subprocess, sys, tempfile, time
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parent.parent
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


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def wait_port(port, t=10):
    end = time.time() + t
    while time.time() < end:
        try:
            socket.create_connection(("127.0.0.1", port), 0.3).close()
            return True
        except OSError:
            time.sleep(0.1)
    return False


def until(fn, t=8):
    """Espera fn ficar verdade (ou o tempo acabar) e devolve o último valor."""
    end = time.time() + t
    v = fn()
    while not v and time.time() < end:
        time.sleep(0.1)
        v = fn()
    return v


tmp = Path(tempfile.mkdtemp(prefix="memoria-duas-"))
(tmp / "media").mkdir()
subprocess.run(["node", "-e", "import('./tests/fixtures/home.mjs').then((m) => require('fs').writeFileSync(process.argv[1], JSON.stringify(m.home(Date.now()))))", str(tmp / "memoria.json")], cwd=REPO, check=True)
ha_port, port = free_port(), free_port()
ha = subprocess.Popen(["node", "dev/fake-ha.mjs"], cwd=REPO, env=dict(os.environ, FAKE_HA_PORT=str(ha_port), FAKE_MEDIA_DIR=str(tmp / "media")), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
wait_port(ha_port)
env = dict(os.environ, MEMORIA_DEV="1", PORT=str(port), HA_WS_URL=f"ws://127.0.0.1:{ha_port}/api/websocket", HA_REST_URL=f"http://127.0.0.1:{ha_port}/api", HA_TOKEN="dev", DATA_DIR=str(tmp), MEDIA_DIR=str(tmp / "media"), SHARE_DIR=str(tmp / "share"))
srv = None


def goes_up():
    global srv
    srv = subprocess.Popen(["node", "rootfs/app/server.js"], cwd=REPO, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return wait_port(port)


def to():
    time.sleep(2.2)  # o arquivo é gravado um instante depois da última mudança
    srv.kill()
    srv.wait()


check(goes_up(), "o servidor está de pé")
BASE = f"http://127.0.0.1:{port}/"
WITHOUT = "Sem conexão. O que você escrever fica guardado neste aparelho."

try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        errs = []

        def screen(ctx):
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(BASE)
            pg.locator("memoria-app").locator("main .page").first.wait_for()
            pg.wait_for_timeout(400)
            return pg

        phone_num = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, has_touch=True, is_mobile=True)
        comp = b.new_context(viewport={"width": 1280, "height": 900})
        for c in (phone_num, comp):
            c.set_default_timeout(8000)
        ana, beto = screen(phone_num), screen(comp)
        el = lambda pg, js, arg=None: pg.locator("memoria-app").evaluate(js, arg)
        # as folhas de um bloco como o servidor as tem, e como uma tela mostra
        texts = lambda pg, block: el(pg, "async (el, b) => (await el.api.bootstrap()).data.pages.filter((p) => p.block === b).sort((x, y) => x.created - y.created).map((p) => p.text)", block)
        opened = lambda pg: el(pg, "(el) => (el._page(el._pad && el._pad.page) || {}).text")
        notice = lambda pg: el(pg, "(el) => (el._toast && el._toast.text) || ''")
        cleaned = lambda pg: el(pg, "(el) => el._saving.size === 0 && !Object.keys(localStorage).some((k) => k.startsWith('memoria.nao-salvo'))")

        def block(name, *sheets):
            """Um bloco novo, com as folhas; as duas telas abrem a primeira."""
            ids = el(ana, """async (el, [nome, folhas]) => {
              const b = await el.api.saveBlock({ name: nome });
              const ids = [b.id];
              for (const text of folhas) { ids.push((await el.api.savePage({ block: b.id, text })).id); await new Promise((r) => setTimeout(r, 5)); }
              return ids;
            }""", [name, list(sheets)])
            for pg in (ana, beto):
                until(lambda: el(pg, "(el, id) => !!el._page(id)", ids[-1]))
                el(pg, "(el, [b, p]) => el._openPage(b, p)", ids[:2])
                pg.wait_for_timeout(350)
            return ids

        def cursor(pg, pos=None):
            """A pessoa toca na folha (no celular, só o toque abre o teclado: phone-keyboard.js) e põe o cursor na letra pos (sem dizer, no fim)."""
            bx = pg.locator("memoria-app").locator(".pad .leaf").first.bounding_box()
            pg.mouse.click(bx["x"] + bx["width"] / 2, bx["y"] + bx["height"] * 0.7)
            pg.wait_for_timeout(100)
            el(pg, """(el, pos) => {
              const p = el._page(el._pad.page), at = pos == null ? p.text.length : pos;
              const tas = [...el.renderRoot.querySelectorAll(".pad textarea.ink")];
              const seg = tas.length > 1 && at > tas[0].value.length, ta = seg ? tas[1] : tas[0];
              ta.focus({ preventScroll: true });
              const n = seg ? at - tas[0].value.length - 1 : at;
              ta.setSelectionRange(n, n);
            }""", pos)
            pg.wait_for_timeout(150)

        def where(pg):
            """O texto da folha com o cursor em |."""
            return el(pg, "(el) => { const ta = el.renderRoot.activeElement; if (!ta || !ta.matches('textarea.ink')) return 'sem o cursor'; const t = el._page(el._pad.page).text, at = el._absOf(ta, ta.selectionStart); return t.slice(0, at) + '|' + t.slice(at); }")

        # ---------- ME-F02: a mesma folha nas duas telas
        item_list, sheet = block("Compras da festa", "Festa\n☐ Pão\n☐ Leite\n☐ Ovos\n☐ Café")[:2]
        speakers = [pg.locator("memoria-app").locator(".ink-view:not(.measure) .chk") for pg in (ana, beto)]
        speakers[0].nth(0).click(no_wait_after=True)
        speakers[1].nth(1).click(no_wait_after=True)
        speakers[0].nth(2).click(no_wait_after=True)
        speakers[1].nth(3).click(no_wait_after=True)
        every_one = "Festa\n☑ Pão\n☑ Leite\n☑ Ovos\n☑ Café"
        check(until(lambda: opened(ana) == every_one and opened(beto) == every_one), f"cada um marcou duas caixas: as quatro marcadas nas duas telas ({opened(ana)!r})")
        check(texts(ana, item_list) == [every_one], f"em uma folha só ({texts(ana, item_list)})")

        cursor(ana, 5)
        cursor(beto)
        for i in range(4):  # os dois escrevendo ao mesmo tempo, com pausas em que cada um salva
            ana.keyboard.type([" da", " Ana", " e do", " Beto"][i], delay=40)
            beto.keyboard.type([" com", " leite", " e", " mel"][i], delay=40)
            ana.wait_for_timeout([700, 100, 900, 50][i])
        together_list = "Festa da Ana e do Beto\n☑ Pão\n☑ Leite\n☑ Ovos\n☑ Café com leite e mel"
        check(until(lambda: opened(ana) == together_list and opened(beto) == together_list and cleaned(ana) and cleaned(beto)), f"os dois escreveram em linhas diferentes: tudo nas duas telas ({opened(ana)!r} e {opened(beto)!r})")
        check(texts(ana, item_list) == [together_list], "e na única folha do bloco")
        check(where(ana) == together_list.replace("Beto\n", "Beto|\n"), f"o cursor da Ana ficou no lugar ({where(ana)!r})")
        check(where(beto) == together_list + "|", f"e o do Beto também ({where(beto)!r})")
        ana.screenshot(path=str(SHOTS / "duas-junto-390.png"))
        check(notice(ana) == "" and notice(beto) == "", "sem aviso nenhum")

        dinner, _ = block("Jantar", "Jantar:")
        cursor(ana)
        cursor(beto)
        el(beto, "(el) => { el._segura = el.api.savePage; el.api.savePage = async (x) => (await new Promise((r) => (el._solta = r)), el._segura.call(el.api, x)); }")
        beto.keyboard.type(" lasanha")
        beto.wait_for_timeout(750)
        ana.keyboard.type(" pizza")
        until(lambda: texts(ana, dinner) == ["Jantar: pizza"])
        el(beto, "(el) => { el.api.savePage = el._segura; el._solta(); }")
        check(until(lambda: "virou uma folha nova" in notice(beto)), f"na mesma linha: a versão do Beto vira uma folha nova ({notice(beto)!r})")
        beto.wait_for_timeout(300)
        beto.screenshot(path=str(SHOTS / "duas-conflito-1280.png"))
        check(where(beto) == "Jantar: lasanha|", f"e ele continua escrevendo nela ({where(beto)!r})")
        for part in (" de", " queijo", " com", " salada"):
            beto.keyboard.type(part)
            ana.keyboard.type("!")
            beto.wait_for_timeout(750)
        two_of = ["Jantar: pizza!!!!", "Jantar: lasanha de queijo com salada"]
        check(until(lambda: texts(ana, dinner) == two_of), f"e só há duas folhas, por mais que os dois escrevam ({texts(ana, dinner)})")

        # ---------- ME-F05: a folha e o bloco apagados no outro aparelho
        messages_left, r1 = block("Recados", "Ligar para a escola", "Outro recado")[:2]
        cursor(ana)
        ana.keyboard.type(" amanhã cedo")
        el(beto, "(el, id) => el.api.deletePage(id)", r1)
        check(until(lambda: notice(ana) == "Esta folha foi apagada em outro aparelho. O que você escreveu virou uma folha nova."), f"o Beto apagou a folha em que a Ana escrevia: o aviso ({notice(ana)!r})")
        ana.wait_for_timeout(300)
        ana.screenshot(path=str(SHOTS / "duas-apagada-390.png"))
        check(where(ana) == "Ligar para a escola amanhã cedo|", f"e a Ana continua na folha nova ({where(ana)!r})")
        ana.keyboard.type("!")
        check(until(lambda: texts(beto, messages_left) == ["Outro recado", "Ligar para a escola amanhã cedo!"]), f"com tudo o que ela escreveu ({texts(beto, messages_left)})")
        el(beto, "(el, b) => el._openPage(b)", messages_left)
        beto.wait_for_timeout(300)
        ana.locator("memoria-app").evaluate("(el, b) => el.api.deleteBlock(b)", messages_left)
        check(until(lambda: notice(beto) == "Este bloco foi apagado em outro aparelho." and el(beto, "(el) => el._view().name") == "shelf"), f"o bloco apagado: o Beto volta para Blocos, com o aviso ({notice(beto)!r})")

        # ---------- ME-F01 e ME-T13: o Desfazer
        medicines, d1 = block("Remédios da Ana", "☐ Vitamina", "Segunda folha")[:2]
        el(ana, "(el, id) => el.api.savePage({ id, times: ['07:00', '19:00'], dur: 60 })", d1)
        until(lambda: el(ana, "(el, id) => (el._page(id).times || []).length", d1) == 2)
        before = el(ana, "(el, id) => { const { updated, ...p } = el._page(id); return p; }", d1)
        a = ana.locator("memoria-app")

        def delete_sheet(pg):
            """O ⋯ da folha › a lixeira › Apagar folha."""
            q = pg.locator("memoria-app")
            q.locator('.pad [aria-label="Opções da folha"]').first.click()
            q.locator('.sheet [aria-label="Apagar folha"]').click()
            q.locator(".sheet .btn.danger", has_text="Apagar folha").click()

        delete_sheet(ana)
        until(lambda: texts(beto, medicines) == ["Segunda folha"])
        a.locator(".toast button", has_text="Desfazer").click()
        until(lambda: len(texts(beto, medicines)) == 2)
        after = el(beto, "async (el, id) => { const { updated, ...p } = (await el.api.bootstrap()).data.pages.find((p) => p.id === id) || {}; return p; }", d1)
        check(after == before, f"Desfazer a folha apagada: ela volta igual, com os horários e o Fica no Agora ({after})")
        ana.wait_for_timeout(400)
        a.locator("nav .tab", has_text="Blocos").click()
        ana.wait_for_timeout(400)
        el(ana, "(el, b) => el._openBlockSheet(el._block(b))", medicines)
        a.locator('.sheet [aria-label="Apagar bloco"]').click()
        ana.wait_for_timeout(300)
        text = a.locator(".sheet").inner_text()
        ana.screenshot(path=str(SHOTS / "duas-apagar-bloco-390.png"))
        check("As 2 folhas deste bloco também serão apagadas." in text and "Não dá para desfazer" not in text, f"a confirmação do bloco, sem o «Não dá para desfazer» ({text!r})")
        a.locator(".sheet .btn.danger", has_text="Apagar bloco").click()
        check(until(lambda: texts(beto, medicines) == []), "o bloco saiu com as folhas")
        ana.wait_for_timeout(200)
        ana.screenshot(path=str(SHOTS / "duas-desfazer-bloco-390.png"))
        a.locator(".toast button", has_text="Desfazer").click()
        check(until(lambda: len(texts(beto, medicines)) == 2 and el(beto, "(el, b) => (el._block(b) || {}).name", medicines) == "Remédios da Ana"), f"e o Desfazer traz o bloco e as folhas, nas duas telas ({texts(beto, medicines)})")
        check(notice(ana) == "Bloco de volta aos blocos", f"com o aviso ({notice(ana)!r})")

        # ---------- ME-F07, F09 e C01: sem conexão
        journey, v1 = block("Viagem", "Malas", "Documentos")[:2]
        cursor(ana)
        to()
        band = a.locator(".offline")
        band.wait_for()
        check(band.inner_text().strip() == WITHOUT, f"o servidor caiu: a faixa diz o que acontece ({band.inner_text()!r})")
        ana.keyboard.type(" e mochilas")
        ana.wait_for_timeout(900)
        for w, h in ((390, 844), (320, 740)):
            ana.set_viewport_size({"width": w, "height": h})
            ana.wait_for_timeout(250)
            ana.screenshot(path=str(SHOTS / f"duas-sem-conexao-{w}.png"))
        ana.set_viewport_size({"width": 390, "height": 844})
        g = el(ana, "() => Object.keys(localStorage).filter((k) => k.startsWith('memoria.nao-salvo')).flatMap((k) => Object.values(JSON.parse(localStorage.getItem(k)))).map((x) => x.text)")
        check(g == ["Malas e mochilas"], f"o que ela escreve fica guardado no aparelho ({g})")
        delete_sheet(beto)
        beto.wait_for_timeout(300)
        check(notice(beto) == "Sem conexão: a folha não foi apagada" and opened(beto) == "Malas", f"apagar sem conexão: a folha fica, e a tela diz ({notice(beto)!r}, {opened(beto)!r})")
        check(goes_up(), "o servidor voltou")
        check(until(lambda: el(ana, "(el) => el._online") and el(beto, "(el) => el._online") and texts(beto, journey) == ["Malas e mochilas", "Documentos"], 25), f"e o texto foi sozinho ({texts(beto, journey) if el(beto, '(el) => el._online') else 'sem conexão'})")
        check(until(lambda: cleaned(ana) and not band.count()), "sem a faixa, e sem nada guardado no aparelho")
        check(where(ana) == "Malas e mochilas|", f"a Ana ainda com o cursor no lugar ({where(ana)!r})")

        to()
        band.wait_for()
        ana.keyboard.type(" novas")
        ana.wait_for_timeout(200)
        ana.close()  # o app fecha sem ter salvado
        goes_up()
        check(until(lambda: el(beto, "(el) => el._online && !el._aReler"), 25) and texts(beto, journey)[0] == "Malas e mochilas", "o app da Ana fechou sem conexão: o servidor não tem o que ela escreveu")
        el(beto, "(el, [b, id]) => el.api.savePage({ id, block: b, text: 'Lista da viagem\\nMalas e mochilas' })", [journey, v1])
        ana = screen(phone_num)
        a = ana.locator("memoria-app")
        check(until(lambda: texts(beto, journey) == ["Lista da viagem\nMalas e mochilas novas", "Documentos"]), f"ela abre de novo: o texto vai, junto com o que mudou no meio ({texts(beto, journey)})")
        check(until(lambda: cleaned(ana)), "e o aparelho não guarda mais nada")

        # ---------- Adicionar sem conexão, e a janela descartada antes de ela voltar: esse bloco não nasce depois
        def new_block(name):
            el(ana, "(el) => el._openBlockSheet(null)")
            a.locator(".sheet input[type=text]").first.fill(name)
            a.locator(".sheet .btn.primary").click()

        to()
        a.locator(".offline").wait_for()
        new_block("Feira de sábado")
        a.locator(".sheet .btn.primary").click(force=True)  # outro toque, enquanto espera
        el(ana, "(el) => el._requestClose()")
        a.locator(".leave-discard").click()
        a.locator(".sheet").wait_for(state="detached")
        new_block("Feira de domingo")
        goes_up()
        # a tentativa de conexão que falha antes de ele subir devolve o pedido na hora: a janela fica aberta, com o nome, e ela toca de novo
        until(lambda: el(ana, "(el) => el._online"), 25)
        if not until(lambda: el(ana, "(el) => !el._sheet"), 2):
            a.locator(".sheet .btn.primary").click()
        fairs = lambda: el(beto, "async (el) => (await el.api.bootstrap()).data.blocks.map((b) => b.name).filter((n) => n.startsWith('Feira de'))")
        until(lambda: el(beto, "(el) => el._online") and fairs(), 25)
        ana.wait_for_timeout(1500)
        check(fairs() == ["Feira de domingo"], f"Adicionar sem conexão e Descartar: só nasce o bloco que ela quis ({fairs()})")
        check(until(lambda: el(ana, "(el) => !el._sheet && el._block(el._view().id)?.name") == "Feira de domingo"), "e a tela abre nele")

        # ---------- ME-F06: um texto maior que uma folha
        minutes_log = block("Ata", "Ata da reunião\n", "A folha seguinte")[0]
        long = "\n".join(f"linha {i}" for i in range(12000))
        cursor(ana)
        el(ana, """(el, t) => { const ta = el.renderRoot.activeElement; ta.setRangeText(t, ta.selectionStart, ta.selectionEnd, "end"); ta.dispatchEvent(new Event("input", { bubbles: true, composed: true })); }""", long)
        # o aviso, quando ele aparece na tela (130 mil letras num computador ocupado demoram a desenhar)
        spoken = ana.locator("memoria-app").locator(".toast span", has_text="folhas seguidas").first.inner_text(timeout=30000)
        check(spoken == "O texto não cabe numa folha só: ficou em 3 folhas seguidas.", f"colar 130 mil letras: o aviso ({spoken!r})")
        ana.wait_for_timeout(300)
        ana.screenshot(path=str(SHOTS / "duas-comprido-390.png"))
        until(lambda: len(texts(beto, minutes_log)) == 4 and cleaned(ana), 15)
        t = texts(beto, minutes_log)
        check(len(t) == 4 and t[3] == "A folha seguinte" and "\n".join(t[:3]) == "Ata da reunião\n" + long, f"em 3 folhas seguidas, antes da que já vinha depois, sem perder nada ({[len(x) for x in t]})")
        check(where(ana).endswith("linha 11999|"), f"e o cursor no fim do que foi colado ({where(ana)[-20:]!r})")

        check(errs == [], f"sem erro na página ({errs})")
        b.close()
finally:
    for pr in (srv, ha):
        pr.kill()
        pr.wait()
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n{n_ok} PASS, {len(failed)} FAIL; fotos em {SHOTS}")
sys.exit(1 if failed else 0)
