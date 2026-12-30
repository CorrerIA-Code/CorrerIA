# MemorIA 1.73.3: o lápis (Editar bloco) em cada caderno, embaixo à direita, na
# altura dos horários e sem cobrir nenhum; na Lista e nas linhas do Buscar, no fim da linha, antes da seta. O toque abre o
# Ajustes do bloco daquele bloco e não abre o bloco; o toque no resto do caderno e da linha continua abrindo. Fica no Tab;
# no Selecionar do Buscar, não há. 390 px (escuro), 320 px (claro) e o computador (1280 px, a lista em duas colunas).
#
# Usa a prévia (sem servidor): cd frontend && npm run build, depois
#   python3 tests/pencil_check.py [pasta das capturas]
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


# cada caderno: o lápis à vista, dentro da capa, no canto de baixo à direita, centrado na altura dos horários e sem cobrir
# nenhum deles
COVERS = """(el) => [...el.renderRoot.querySelectorAll('.shelf .front-cover')].map((c) => {
  const cv = c.querySelector('.cover').getBoundingClientRect(), l = c.querySelector('.pencil');
  if (!l) return [c.querySelector('.sticker b').textContent.trim(), 'sem lápis'];
  const r = l.getBoundingClientRect(), cs = getComputedStyle(l);
  const chips = [...c.querySelectorAll('.when span')].map((s) => s.getBoundingClientRect());
  const ultima = chips[chips.length - 1];
  const vista = r.width >= 28 && r.height >= 28 && cs.display !== 'none' && cs.visibility === 'visible';
  const canto = r.right <= cv.right && r.right >= cv.right - 14 && r.bottom <= cv.bottom && r.bottom >= cv.bottom - 14;
  const altura = Math.abs((r.top + r.bottom) / 2 - (ultima.top + ultima.bottom) / 2) <= 4;
  const livre = chips.every((s) => s.right <= r.left || s.bottom <= r.top);
  return [c.querySelector('.sticker b').textContent.trim(), vista, canto, altura, livre, l.getAttribute('aria-label'), l.tabIndex];
})"""
# cada linha (Lista e Buscar): o lápis à vista, dentro da linha, à direita, antes da seta, sem cobrir o nome
ROWS = """(el, sel) => [...el.renderRoot.querySelectorAll(sel)].map((w) => {
  const row = w.querySelector('.block-row'), rr = row.getBoundingClientRect(), l = w.querySelector('.pencil');
  if (!l) return [row.querySelector('.label').textContent.trim(), 'sem lápis'];
  const r = l.getBoundingClientRect(), ch = row.querySelector('.chev').getBoundingClientRect(), g = row.querySelector('.grow').getBoundingClientRect();
  const cs = getComputedStyle(l);
  const vista = r.width >= 34 && r.height >= 34 && cs.display !== 'none' && cs.visibility === 'visible';
  // Até 360 px o nome usa a linha toda, e o lápis fica embaixo dele
    const nome = row.querySelector('.label').getBoundingClientRect(), estreita = innerWidth <= 360;
    const lugar = r.right <= ch.left && r.top >= rr.top && r.bottom <= rr.bottom && (estreita ? r.top >= nome.bottom - 2 : r.right >= ch.left - 20 && r.left >= g.right - 1);
  const meio = estreita || Math.abs((r.top + r.bottom) / 2 - (rr.top + rr.bottom) / 2) <= 2;
  return [row.querySelector('.label').textContent.trim(), vista, lugar, meio, l.getAttribute('aria-label'), l.tabIndex];
})"""


def texts(loc):
    return [" ".join(t.split()) for t in loc.all_inner_texts()]


with sync_playwright() as p:
    b = p.chromium.launch()
    for scheme, w, h in (("dark", 390, 844), ("light", 320, 700), ("light", 1280, 900)):
        tag = f"{scheme} {w}px"
        furniture = w < 1000
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if furniture else 1, color_scheme=scheme, has_touch=furniture, is_mobile=furniture)
        # Na primeira vez, no celular, os Filtros, o Agrupar por e o Ver como começam fechados: aqui, abertos
        ctx.add_init_script("try{for(const k of ['blocos.filtros','buscar.filtros','blocos.agrupar-fechado','blocos.ver-fechado','buscar.agrupar.fechado'])if(localStorage.getItem('memoria.'+k)===null)localStorage.setItem('memoria.'+k,'false')}catch(e){}")
        ctx.set_default_timeout(8000)
        # Blocos sem grupos (Nenhum), em Capas
        ctx.add_init_script("try{localStorage.setItem('memoria.blocos.agrupar','\"nenhum\"')}catch(e){}")
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(PREVIEW)
        a = pg.locator("memoria-app")
        a.locator(".page-title").first.wait_for()
        pg.wait_for_timeout(400)
        a.evaluate("(el) => el._go('/blocos')")
        pg.wait_for_timeout(500)
        view = lambda: a.evaluate("(el) => el._view().name")
        sheet = a.locator(".sheet")

        # ---- nos cadernos
        covers = a.evaluate(COVERS)
        names = [c[0] for c in covers]
        check(len(covers) >= 3 and all(c[1:] == [True, True, True, True, "Editar bloco", 0] for c in covers), f"{tag}: o lápis em cada caderno, embaixo à direita, na altura dos horários ({covers})")
        pg.screenshot(path=str(SHOTS / f"lapis-{scheme}-{w}-capas.png"))
        target = names[1]
        a.locator(".shelf .front-cover", has_text=target).locator(".pencil").click()
        sheet.wait_for()
        pg.wait_for_timeout(300)
        title = sheet.locator(".sheet-head h3").inner_text().strip()
        name = sheet.locator("input[type=text]").first.input_value()
        check(title == "Ajustes do bloco" and name == target, f"{tag}: o lápis abre o Ajustes de {target} ({title}, {name})")
        check(view() == "shelf", f"{tag}: e não abre o bloco ({view()})")
        pg.screenshot(path=str(SHOTS / f"lapis-{scheme}-{w}-ajustes.png"))
        pg.go_back()
        pg.wait_for_timeout(400)
        check(sheet.count() == 0 and view() == "shelf", f"{tag}: o Voltar fecha a janela e fica em Blocos")
        a.locator(".shelf .front-cover", has_text=target).locator(".cover .sticker").click()
        pg.wait_for_timeout(500)
        check(view() == "block", f"{tag}: o toque no caderno continua abrindo o bloco")
        pg.go_back()
        pg.wait_for_timeout(500)

        # ---- na Lista
        a.locator(".grouping .view-choice button", has_text="Lista").click()
        pg.wait_for_timeout(400)
        rows = a.evaluate(ROWS, ".shelf-list .bl-line")
        check(len(rows) == len(names) and all(l[1:] == [True, True, True, "Editar bloco", 0] for l in rows), f"{tag}: na Lista, o lápis no fim de cada linha, antes da seta ({rows})")
        borders = a.evaluate("(el) => [...el.renderRoot.querySelectorAll('.shelf-list .bl-line > .block-row')].map((r) => getComputedStyle(r).borderTopWidth)")
        # O Agrupar por Nenhum é um grupo só, e no computador o grupo fica em duas colunas, sem as linhas
        if w >= 1000:
            check(borders and all(x == "0px" for x in borders), f"{tag}: no computador, o grupo em duas colunas, sem as linhas ({borders})")
        else:
            check(borders[0] == "0px" and all(x == "1px" for x in borders[1:]), f"{tag}: a linha fina entre os blocos, sem a de cima ({borders})")
        pg.screenshot(path=str(SHOTS / f"lapis-{scheme}-{w}-lista.png"))
        a.locator(".shelf-list .bl-line", has_text=target).locator(".pencil").click()
        sheet.wait_for()
        pg.wait_for_timeout(300)
        check(sheet.locator("input[type=text]").first.input_value() == target and view() == "shelf", f"{tag}: na Lista, o lápis abre o Ajustes, não o bloco")
        sheet.locator(".sheet-head button[aria-label=Fechar]").click()
        pg.wait_for_timeout(400)
        a.locator(".shelf-list .bl-line", has_text=target).locator(".block-row .label").click()
        pg.wait_for_timeout(500)
        check(view() == "block", f"{tag}: o toque na linha continua abrindo o bloco")
        pg.go_back()
        pg.wait_for_timeout(500)
        if not furniture:
            # Com o Procurar à vista, a lista sai do Tab; a seta do lado vai da linha para o lápis dela
            a.locator(".shelf-list .bl-line").first.locator(".block-row").focus()
            pg.keyboard.press("ArrowRight")
            focus = a.evaluate("(el) => { const f = el.renderRoot.activeElement; return f ? f.className : ''; }")
            check("pencil" in focus, f"{tag}: a seta do lado vai da linha para o lápis dela ({focus})")
            pg.keyboard.press("Tab")
            focus = a.evaluate("(el) => { const f = el.renderRoot.activeElement; return f && f.closest('.bl-line') ? f.className : ''; }")
            check(not focus, f"{tag}: e o Tab sai da lista ({focus})")
        a.locator(".grouping .view-choice button", has_text="Capas").click()
        pg.wait_for_timeout(300)

        # ---- em Folhas, sem o lápis (são as folhas); no Selecionar de Blocos, em Lista, também não
        a.locator("nav .tab", has_text="Folhas").click() if furniture else a.evaluate("(el) => el._go('/buscar')")
        pg.wait_for_timeout(500)
        check(a.locator(".page-sheet").count() >= 1 and a.locator(".page .pencil").count() == 0, f"{tag}: em Folhas, sem o lápis")
        a.evaluate("(el) => { el._go('/blocos'); el._setShelfView('lista'); }")
        pg.wait_for_timeout(500)
        search = a.evaluate(ROWS, ".shelf-list .bl-line")
        check(len(search) >= 1 and all(l[1:] == [True, True, True, "Editar bloco", 0] for l in search), f"{tag}: em Blocos, o lápis em cada linha ({search})")
        if a.locator("[data-sel-start]").count():
            a.locator("[data-sel-start]").click()
            pg.wait_for_timeout(300)
            check(a.locator(".shelf-list .pencil").count() == 0 and a.locator(".shelf-list .block-row.selr").count() >= 1, f"{tag}: no Selecionar, o lápis some")
            a.locator(".sel-head .icon-btn").click()
            pg.wait_for_timeout(300)
        check(not errs, f"{tag}: no page errors {errs[:2]}")
        ctx.close()

    # ---- na Tela cheia não há lápis (como os três pontinhos da folha)
    ctx = b.new_context(viewport={"width": 1280, "height": 900}, color_scheme="dark")
    # Na primeira vez, no celular, os Filtros, o Agrupar por e o Ver como começam fechados: aqui, abertos
    ctx.add_init_script("try{for(const k of ['blocos.filtros','buscar.filtros','blocos.agrupar-fechado','blocos.ver-fechado','buscar.agrupar.fechado'])if(localStorage.getItem('memoria.'+k)===null)localStorage.setItem('memoria.'+k,'false')}catch(e){}")
    ctx.set_default_timeout(8000)
    ctx.add_init_script("try{localStorage.setItem('memoria.blocos.agrupar','\"nenhum\"')}catch(e){}")
    pg = ctx.new_page()
    pg.goto(PREVIEW)
    a = pg.locator("memoria-app")
    a.locator(".page-title").first.wait_for()
    a.evaluate("(el) => el._go('/blocos')")
    pg.wait_for_timeout(400)
    # o atributo full (o que a Tela cheia põe no app), lido logo depois de pôr, antes de o app desenhar de novo
    vis = a.evaluate("async (el) => { await el.updateComplete; const n = el.renderRoot.querySelectorAll('.pencil').length; el.setAttribute('full', ''); const v = [...el.renderRoot.querySelectorAll('.pencil')].filter((l) => getComputedStyle(l).display !== 'none').length; el.removeAttribute('full'); return n > 0 ? v : -1; }")
    check(vis == 0, f"Tela cheia: nenhum lápis à vista ({vis})")
    ctx.close()
    b.close()

print(f"\n{n_ok} checks passed" + (f", {len(failed)} FAILED:" if failed else ""))
for f in failed:
    print("  - " + f)
print(f"screenshots in {SHOTS}")
sys.exit(1 if failed else 0)
