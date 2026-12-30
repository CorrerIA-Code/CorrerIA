# MemorIA 1.128.0 (as ideias aprovadas): em Dados, os Apagados com o Trazer de volta, o Criar backup sozinho e o Importar que aceita
# .txt e .md (a pessoa confere antes); no ⋯ da folha, as Versões desta folha, com o Desfazer.
#
# Usa a prévia (sem servidor): cd frontend && npm run build, e então
#   python3 tests/deleted_check.py [pasta das fotos]
import os, sys, tempfile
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


def file(name, text, mime="text/plain"):
    return {"name": name, "mimeType": mime, "buffer": text if isinstance(text, bytes) else text.encode("utf-8")}


# nada passa da largura da janela, e nenhum botão encosta no texto do lado
FITS = """(el) => { const s = el.renderRoot.querySelector('.sheet'), r = s.getBoundingClientRect();
  return s.scrollWidth <= s.clientWidth + 1 && [...s.querySelectorAll('.data-item')].every((i) => { const d = i.firstElementChild, t = d.getBoundingClientRect(), b = i.querySelector('.btn'), q = b && b.getBoundingClientRect();
    return i.getBoundingClientRect().right <= r.right + 1 && t.width > 120 && [...d.children].every((x) => x.scrollWidth <= x.clientWidth + 1) && (!b || q.left >= t.right - 1 || q.top >= t.bottom - 1); }); }"""
# os cartões de Dados: dois por linha no computador, cada linha com a mesma altura, e nenhum sozinho em meia largura
CARDS = """(el) => { const d = el.renderRoot.querySelector('#dados'), r = el.renderRoot.querySelector('.cfg-pairs').getBoundingClientRect(), l = [...d.children].filter((x) => x.offsetHeight).map((x) => x.getBoundingClientRect());
  const linhas = Map.groupBy(l, (x) => Math.round(x.top));
  return [...linhas.values()].map((v) => [v.length, new Set(v.map((x) => Math.round(x.height))).size === 1, Math.abs(v[0].left - r.left) <= 1 && Math.abs(v.at(-1).right - r.right) <= 1]); }"""

with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h, theme_name in ((390, 844, "light"), (320, 640, "dark"), (1280, 860, "light")):
        phone_num = w < 700
        tag = f"{w} px"
        ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=theme_name, has_touch=phone_num, is_mobile=phone_num, device_scale_factor=2 if phone_num else 1)
        ctx.set_default_timeout(8000)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(PREVIEW)
        a = pg.locator("memoria-app")
        a.locator(".page-title").first.wait_for()
        pg.wait_for_timeout(400)
        sheet, toast = a.locator(".sheet"), a.locator(".toast")
        goes = lambda path: (a.evaluate("(el, p) => el._go(p)", path), pg.wait_for_timeout(350))
        photo = lambda name: pg.screenshot(path=str(SHOTS / f"{name}-{w}.png"))

        # ---- Dados: o Criar backup sozinho e os Apagados
        goes("/config/dados")
        key = a.locator("#dados .switch input[aria-label='Criar backup sozinho']")
        key.wait_for(state="attached")
        # Ligado de início; guarda só o desligado
        check(key.is_checked(), f"{tag}: o Criar backup sozinho começa ligado")
        a.locator("#dados .switch-row .switch").click()
        pg.wait_for_timeout(200)
        check(a.evaluate("(el) => el._data.app.backup_auto === false") and not key.is_checked(), f"{tag}: desligado, fica gravado")
        a.locator("#dados .switch-row .switch").click()
        pg.wait_for_timeout(200)
        check(a.evaluate("(el) => !('backup_auto' in el._data.app)") and key.is_checked(), f"{tag}: ligado de novo, nada guardado")
        photo("dados")
        # Pouco espaço livre, o backup sozinho espera e a tela diz; desligado, nada a dizer
        little = a.locator("#dados .data-note", has_text="O backup sozinho está parado: há menos de 2 GB livres no Home Assistant. Libere espaço.")
        check(little.count() == 0, f"{tag}: com espaço, nenhum aviso")
        a.evaluate("(el) => { el._backups = { ...el._backups, sem_espaco: true }; el.requestUpdate(); }")
        little.wait_for()
        check(a.locator("#dados .btn.primary", has_text="Criar backup").is_enabled(), f"{tag}: com pouco espaço, o botão continua valendo")
        photo("dados-sem-espaco")
        a.locator("#dados .switch-row .switch").click()
        little.wait_for(state="detached")
        a.locator("#dados .switch-row .switch").click()
        little.wait_for()
        a.evaluate("(el) => { const { sem_espaco, ...b } = el._backups; el._backups = b; el.requestUpdate(); }")
        little.wait_for(state="detached")
        rows = a.evaluate(CARDS)
        check([x[0] for x in rows] == ([1] * 7 if phone_num else [2, 2, 2, 1]) and all(x[1] and x[2] for x in rows), f"{tag}: os cartões de Dados alinhados ({rows})")
        a.evaluate("(el) => { el._manages = () => false; el.requestUpdate(); }")
        pg.wait_for_timeout(200)
        rows = a.evaluate(CARDS)
        check([x[0] for x in rows] == ([1] * 4 if phone_num else [2, 2]) and all(x[1] and x[2] for x in rows), f"{tag}: e também para quem não administra ({rows})")
        a.evaluate("(el) => { delete el._manages; el.requestUpdate(); }")
        pg.wait_for_timeout(200)
        card = a.locator("#apagados")
        card.locator(".btn").click()
        sheet.locator(".sheet-note", has_text="Nada apagado nos últimos 30 dias.").wait_for()
        check(True, f"{tag}: sem nada apagado, a janela diz")
        a.evaluate("(el) => el._closeSheet()")
        pg.wait_for_timeout(300)
        # A lista que não veio: o porquê, e o Tentar de novo na mesma janela
        for who, opens, item_list in (("backups", "_openBackups", ".data-item, .sheet-note"), ("versions", "_openVersions", ".data-item, .sheet-note"), ("apagados", "_openDeleted", ".sheet-note")):
            a.evaluate("(el, k) => { el.api[k] = async () => { throw new Error('Falhou'); }; }", who)
            a.evaluate("(el, k) => el[k]()", opens)
            came = sheet.locator(".did-not-come")
            came.wait_for()
            pg.wait_for_timeout(350)  # a janela acaba de crescer
            m = came.evaluate("""(n) => { const b = n.querySelector('.btn'), r = b.getBoundingClientRect(), s = n.closest('.sheet').getBoundingClientRect(), d = n.getBoundingClientRect();
              return { frase: n.querySelector('p').textContent, alto: r.height, larg: Math.round(d.width - r.width), pc: Math.round(r.width), dentro: r.left >= s.left && r.right <= s.right, vao: Math.round(r.top - n.querySelector('p').getBoundingClientRect().bottom) }; }""")
            check(m["frase"] == "O MemorIA não respondeu." and m["dentro"] and m["alto"] == 50 and m["vao"] == 12 and (m["larg"] == 0 if phone_num else m["pc"] == 280), f"{tag}: {who}: sem resposta, a janela diz o porquê ({m})")
            photo(f"nao-veio-{who}")
            a.evaluate("(el, k) => { delete el.api[k]; }", who)
            came.locator(".btn").click()
            sheet.locator(item_list).first.wait_for()
            check(came.count() == 0 and a.evaluate("(el) => el._sheet") == who, f"{tag}: {who}: o Tentar de novo traz a lista na mesma janela")
            a.evaluate("(el) => el._closeSheet()")
            pg.wait_for_timeout(300)

        ids = a.evaluate("""async (el) => { const bs = el._blocks(), f = el._pagesOf(bs[0].id).find((x) => x.text.trim());
          const o = await el.api.saveBlock({ name: 'Festa de aniversário da Maria Aparecida', color: 'rosa' }); await el.api.savePage({ block: o.id, text: 'Convidados' }); await el.api.savePage({ block: o.id, text: 'Bolo' });
          await el.api.deletePage(f.id); await el.api.deleteBlock(o.id); return { folha: f.id, texto: f.text, bloco: o.id, nome: bs[0].name }; }""")
        pg.wait_for_timeout(200)
        card.locator(".btn").click()
        items = sheet.locator(".data-item")
        items.first.wait_for()
        rows = [x.replace("\n", " | ") for x in items.locator("> div").all_inner_texts()]
        check(len(rows) == 2 and rows[0].startswith("Festa de aniversário da Maria Aparecida") and "Bloco com 2 folhas · " in rows[0], f"{tag}: o bloco apagado, com as folhas e quando ({rows})")
        check(f"| {ids['nome']} · " in rows[1], f"{tag}: a folha diz de que bloco é ({rows[1]})")
        check(a.evaluate(FITS), f"{tag}: a lista cabe na janela")
        photo("apagados")
        items.nth(1).get_by_role("button", name="Trazer de volta").click()
        toast.filter(has_text=f"Folha de volta ao bloco {ids['nome']}").wait_for()
        check(a.evaluate("(el, i) => el._page(i.folha)?.text === i.texto", ids), f"{tag}: a folha voltou igual")
        pg.wait_for_function("() => document.querySelector('memoria-app').renderRoot.querySelectorAll('.sheet .data-item').length === 1")
        items.first.get_by_role("button", name="Trazer de volta").click()
        toast.filter(has_text="Bloco de volta aos blocos").wait_for()
        toast.get_by_role("button", name="Ver").click()
        pg.wait_for_timeout(500)
        check(a.evaluate("(el, i) => el._path === '/bloco/' + i.bloco && el._pagesOf(i.bloco).length === 2 && !el._sheet", ids), f"{tag}: o Ver do aviso abre o bloco, com as 2 folhas")

        # ---- Versões desta folha
        a.evaluate("(el, i) => el._openPage(el._page(i.folha).block, i.folha)", ids)
        pg.wait_for_timeout(500)
        a.evaluate("(el) => el._openPageMenu()")
        opc = sheet.locator(".page-opts")
        opc.wait_for()
        view = opc.locator(".menu-row", has_text="Versões desta folha")
        if not view.is_visible():
            opc.locator(".flabel").click()
        view.click()
        versions = sheet.locator(".version")
        versions.first.wait_for()
        check(versions.count() == 2 and "Fermento" in versions.first.locator(".version-txt").inner_text(), f"{tag}: as versões mostram o texto de cada uma")
        check(a.evaluate(FITS), f"{tag}: as versões cabem na janela")
        photo("versoes")
        versions.first.get_by_role("button", name="Voltar a").click()
        toast.filter(has_text="Folha como estava em ").wait_for()
        check(a.evaluate("(el, i) => el._page(i.folha).text === i.texto + '\\n☐ Fermento\\n☐ Canela em pó' && !el._sheet", ids), f"{tag}: a folha voltou ao texto daquele dia")
        toast.get_by_role("button", name="Desfazer").click()
        pg.wait_for_timeout(300)
        check(a.evaluate("(el, i) => el._page(i.folha).text === i.texto", ids), f"{tag}: o Desfazer volta ao texto de agora")

        # ---- Importar arquivos de texto
        goes("/config/dados")
        enters = a.locator("#mm-import")
        enters.set_input_files([file("Receitas.md", "# Receitas da Ana\n\n## Bolo de cenoura\n- [ ] Cenoura\n- [x] Ovos\n\n## Pudim\nLeite\n"), file("Lista de compras.txt", "P\u00e3o\nLeite".encode("cp1252"))])
        items.first.wait_for()
        rows = [x.replace("\n", " | ") for x in items.locator("> div").all_inner_texts()]
        check(rows == ["Receitas da Ana | 2 folhas · Bolo de cenoura, Pudim", "Lista de compras | 1 folha · Pão"], f"{tag}: a janela mostra o que vai entrar ({rows})")
        check(a.evaluate(FITS), f"{tag}: a janela do Importar cabe")
        photo("textos")
        before = a.evaluate("(el) => el._blocks().length")
        sheet.get_by_role("button", name="Trazer 2 blocos").click()
        toast.filter(has_text="2 blocos novos, com 3 folhas").wait_for()
        check(a.evaluate("(el, n) => el._blocks().length === n + 2 && el._data.pages.some((p) => p.text === 'Bolo de cenoura\\n☐ Cenoura\\n☑ Ovos')", before), f"{tag}: os blocos entram ao lado dos outros")
        toast.get_by_role("button", name="Ver").click()
        pg.wait_for_timeout(300)
        check(a.evaluate("(el) => el._path") == "/blocos", f"{tag}: o Ver do aviso abre os Blocos")
        for names, notice in (([file("foto.txt", b"\x89PNG\x00\x01")], "“foto.txt” não é um arquivo de texto."), ([file("branco.txt", " \n")], "Nenhum texto nesses arquivos."),
                             ([file("a.txt", "a"), file("b.json", "{}", "application/json")], "Escolha um backup sozinho ou só arquivos de texto.")):
            enters.set_input_files(names)
            toast.filter(has_text=notice).wait_for()
            check(not a.evaluate("(el) => el._sheet"), f"{tag}: {notice}")
        enters.set_input_files([file("casa.json", "{}", "application/json")])
        sheet.locator(".sheet-head", has_text="Importar arquivo?").wait_for()
        check(True, f"{tag}: um .json pergunta antes de trocar tudo, como sempre")
        check(not errs, f"{tag}: nenhum erro na tela {errs}")
        ctx.close()
    b.close()

print(f"{n_ok} ok, {len(failed)} com falha" + (": " + "; ".join(failed) if failed else ""))
sys.exit(1 if failed else 0)
