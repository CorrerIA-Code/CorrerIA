# MemorIA 1.119.0: a busca e os filtros de Blocos e de Folhas.
#  - a casa sem nenhum bloco: o Agora, Blocos e Folhas dizem o que houve e têm o Novo bloco, qualquer que seja o Agrupar por;
#  - no Filtros, cada grupo com o título e o ícone (De quem é, Categoria), e só o que há para filtrar;
#  - a categoria inativa: no Filtros, só com algum bloco à vista nela; no Alterar e no bloco novo, nunca;
#  - o que os filtros escondem todo: a frase e o Limpar filtros; tudo arquivado: o Incluir arquivados;
#  - o Seu dia segue a busca e os filtros;
#  - procurar palavras separadas, com cada uma marcada e a lista inteira;
#  - com o Usar categorias desligado, nenhuma tela diz o nome de uma categoria.
#
# Usa a prévia (sem servidor): cd frontend && npm run build, e então
#   python3 tests/filters_check.py [pasta das fotos]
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


# os dados da prévia (e do servidor imitado) mudados pelo teste: muda(d) recebe os dados
CHANGES = """async (el, muda) => { const d = structuredClone(el.api.data); (new Function('d', muda))(d); el.api.data = d; el._data = structuredClone(d); el._enterView && el._enterView(); el.requestUpdate(); await el.updateComplete; }"""
# o vão entre o título do grupo e os botões dele, e entre um grupo e o seguinte
GAPS = """(el) => { const f = [...el.renderRoot.querySelectorAll('.filters > .field')].map((x) => [x.querySelector('.flabel').getBoundingClientRect(), x.querySelector('.pick').getBoundingClientRect(), x.getBoundingClientRect()]);
  return { dentro: f.map(([t, p]) => Math.round(p.top - t.bottom)), entre: f.slice(1).map(([t], i) => Math.round(t.top - f[i][2].bottom)) }; }"""

with sync_playwright() as p:
    b = p.chromium.launch()
    for w, theme_name in ((390, "dark"), (320, "light"), (1280, "light")):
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
        pg.wait_for_timeout(300)
        start = a.evaluate("(el) => JSON.stringify(el.api.data)")

        def data(change=""):
            """A casa de antes, com a mudança."""
            a.evaluate("(el, x) => { el.api.data = JSON.parse(x); }", start)
            a.evaluate(CHANGES, change)
            pg.wait_for_timeout(150)

        def stashes(**k):
            """O que o aparelho lembra (memoria.<nome com pontos>); None: esquece."""
            a.evaluate("(el, k) => { for (const [n, v] of Object.entries(k)) v === null ? localStorage.removeItem(n) : localStorage.setItem(n, JSON.stringify(v)); el.requestUpdate(); }", {"memoria." + n.replace("_", "."): v for n, v in k.items()})
            pg.wait_for_timeout(150)

        def goes(route):
            a.evaluate("(el, r) => el._go(r)", route)
            pg.wait_for_timeout(350)

        def opens():
            for _ in range(a.locator(".filters-label[aria-expanded=false]").count()):
                a.locator(".filters-label[aria-expanded=false]").first.click()
                pg.wait_for_timeout(120)

        texts = lambda sel: [x.strip() for x in a.locator(sel).all_inner_texts()]
        fits = lambda: a.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth")

        # ---- a casa sem nenhum bloco
        data("d.blocks = []; d.pages = [];")
        # O Agora da casa nova é o «Vamos começar»: uma frase, o Novo bloco e o Importar backup, um
        # por linha no celular e lado a lado no computador; o cartão não dobra
        goes("")
        m = a.evaluate("(el) => [...el.renderRoot.querySelectorAll('.intro-acts > .btn')].map((x) => { const r = x.getBoundingClientRect(); return [x.textContent.trim(), ...[r.left, r.width, r.height].map(Math.round)]; })")
        check(texts(".page .intro h2") == ["Vamos começar"] and [x[0] for x in m] == ["Novo bloco", "Importar backup"] and a.locator(".intro.fold").count() == 0 and fits(), f"{tag}: Agora sem nenhum bloco: o Vamos começar ({m})")
        check(abs(m[0][2] - m[1][2]) <= 1 and m[0][3] == m[1][3] == 50 and (m[0][1] == m[1][1]) == (w < 1000), f"{tag}: Agora sem nenhum bloco: os dois botões do mesmo tamanho ({m})")
        pg.screenshot(path=str(SHOTS / f"filtros-vazio-agora-{w}.png"))
        for route, name, h3 in (("/blocos", "Blocos", "Comece um bloco"), ("/buscar", "Folhas", "Nenhuma folha")):
            goes(route)
            buttons = texts(".page > .sheet-actions .btn")
            check(texts(".page .empty h3") == [h3] and buttons == ["Importar backup", "Novo bloco"], f"{tag}: {name} sem nenhum bloco: o que houve e os botões ({texts('.page .empty h3')} {buttons})")
            check(a.locator(".upper-list, .search-box, .search-quick").count() == 0 and fits(), f"{tag}: {name} sem nenhum bloco: nada para procurar nem filtrar")
            m = a.evaluate("(el) => { const q = (s) => [...el.renderRoot.querySelectorAll(s)].map((x) => { const r = x.getBoundingClientRect(); return [r.left, r.right, r.height].map(Math.round); }); return [q('.now-empty')[0], ...q('.page > .sheet-actions .btn')]; }")
            check(m[1][0] == m[0][0] and m[2][1] == m[0][1] and abs((m[1][1] - m[1][0]) - (m[2][1] - m[2][0])) <= 1 and m[1][2] == m[2][2] == 50, f"{tag}: {name} sem nenhum bloco: os dois botões do mesmo tamanho, na largura do cartão ({m})")
            pg.screenshot(path=str(SHOTS / f"filtros-vazio-{name.lower()}-{w}.png"))
        goes("/blocos")
        for how in ("cat", "hora", "nenhum"):
            stashes(blocos_agrupar=how, blocos_vista="lista" if how == "hora" else None)
            check(texts(".page > .sheet-actions .btn") == ["Importar backup", "Novo bloco"], f"{tag}: Blocos vazio, Agrupar por {how}: o Novo bloco")
        stashes(blocos_agrupar=None, blocos_vista=None)
        a.locator(".page > .sheet-actions .btn", has_text="Novo bloco").click()
        a.locator(".sheet h3", has_text="Novo bloco").wait_for()
        pg.go_back()
        a.locator(".sheet").wait_for(state="detached")

        # ---- o Filtros: o título de cada grupo, com o ícone; a categoria inativa sem bloco à vista fora dele
        inactive = "d.categories.push({ id: 'catreforma1', name: 'Reforma antiga', color: 'coral', order: 2, inactive: true, created: 1, updated: 1 });"
        data(inactive + "d.blocks.find((b) => b.id === 'viagem00001').category = 'catreforma1';")  # só no arquivado
        for route, name in (("/blocos", "Blocos"), ("/buscar", "Folhas")):
            goes(route)
            opens()
            tit = a.evaluate("(el) => [...el.renderRoot.querySelectorAll('.filters > .field > .flabel')].map((x) => [x.textContent.trim(), !!x.querySelector('svg.lbl-ic')])")
            check(tit == [["De quem é", True], ["Categoria", True]], f"{tag}: {name} › Filtros: o título e o ícone de cada grupo ({tit})")
            v = a.evaluate(GAPS)
            check(all(7 <= x <= 8 for x in v["dentro"]) and v["entre"] == [18], f"{tag}: {name} › Filtros: 8 px do título aos botões e 18 px entre os grupos ({v})")
            check(texts(".cat-filter .pick") == ["Todas", "Pessoal", "Trabalho", "Sem categoria"], f"{tag}: {name}: sem a categoria inativa, que só o arquivado tem ({texts('.cat-filter .pick')})")
            check(fits(), f"{tag}: {name}: dentro da tela")
            pg.screenshot(path=str(SHOTS / f"filtros-{name.lower()}-{w}.png"))
        a.locator(".search-opts .pick").click()
        pg.wait_for_timeout(200)
        check("Reforma antiga" in texts(".cat-filter .pick"), f"{tag}: Folhas com os arquivados: a inativa tem um bloco à vista")
        a.locator(".cat-filter .pick", has_text="Reforma antiga").click()
        pg.wait_for_timeout(200)
        check(texts(".page-sheet .label") == ["Mala", "Roteiro da serra"], f"{tag}: e filtra por ela ({texts('.page-sheet .label')})")
        a.locator(".search-opts .pick").click()
        pg.wait_for_timeout(200)
        check(a.locator(".cat-filter .pick.on").inner_text().strip() == "Todas" and len(texts(".page-sheet .label")) == 6, f"{tag}: sem os arquivados, a inativa some e vale Todas")
        stashes(buscar_categoria=None, buscar_arquivados=None)
        # o Alterar e o bloco novo: só as ativas
        data(inactive + "d.blocks.find((b) => b.id === 'ideias00001').category = 'catreforma1';")
        goes("/blocos")
        a.evaluate("(el) => el._setShelfView('lista')")
        pg.wait_for_timeout(300)
        a.evaluate("(el) => el._selStart('trabalho001')")
        pg.wait_for_timeout(200)
        a.locator("[data-sel-change]").click()
        a.locator(".sheet .bulk-pick").first.wait_for()
        op = texts(".sheet [aria-labelledby='bk-cat'] .pick")
        check(op == ["Manter", "Pessoal", "Trabalho", "Sem categoria"], f"{tag}: Alterar: só as categorias ativas ({op})")
        pg.go_back()
        a.locator(".sheet").wait_for(state="detached")
        a.evaluate("(el) => { el._selEnd(); el._setShelfView(''); }")
        pg.wait_for_timeout(300)
        goes("/blocos")
        a.locator(".cat-filter .pick", has_text="Reforma antiga").click()
        pg.wait_for_timeout(200)
        check(texts(".cover .sticker b") == ["Ideias"], f"{tag}: Blocos: a inativa com um bloco à vista filtra ({texts('.cover .sticker b')})")
        a.evaluate("(el) => el._openBlockSheet(null)")
        check(a.evaluate("(el) => el._form.category") == "", f"{tag}: o bloco novo não entra na categoria inativa do Filtros")
        pg.go_back()
        a.locator(".sheet").wait_for(state="detached")
        a.locator(".cat-filter .pick", has_text="Pessoal").click()
        a.evaluate("(el) => el._openBlockSheet(null)")
        check(a.evaluate("(el) => el._form.category") == "catpessoal1", f"{tag}: e na ativa, entra")
        pg.go_back()
        a.locator(".sheet").wait_for(state="detached")
        stashes(blocos_categoria=None)

        # ---- só o que há para filtrar
        data("d.blocks = d.blocks.filter((b) => b.id === 'ideias00001'); d.pages = d.pages.filter((x) => x.block === 'ideias00001'); d.categories = [];")
        a.evaluate("(el) => { el._people = ['Ana']; el.requestUpdate(); }")
        goes("/buscar")
        check(a.locator(".upper-list").count() == 0 and texts(".page-sheet .label") == ["Bolo de cenoura", "Ideias para a casa"], f"{tag}: Folhas com um bloco e nada para filtrar: sem o cartão do Filtros")
        a.evaluate("(el) => { el._people = ['Ana', 'Beto']; el.requestUpdate(); }")
        pg.wait_for_timeout(150)
        opens()
        check(a.locator(".who-filter").count() == 1 and a.locator(".search-opts").count() == 0, f"{tag}: com mais uma pessoa, só o De quem é (sem o Incluir arquivados)")

        # ---- os filtros que não deixam nada, e a casa com tudo arquivado
        data("d.blocks = d.blocks.filter((b) => b.owner === 'Beto');")
        for route, name, item_list, sentence, back in (("/blocos", "Blocos", ".cover .sticker b", "Nenhum bloco com esses filtros.", ["Treino"]),
                                                ("/buscar", "Folhas", ".page-sheet .label", "Nenhuma folha com esses filtros.", ["Treino B — costas e bíceps", "Treino A — peito e tríceps"])):
            goes(route)
            check(a.locator(".search-nothing").inner_text().split("\n")[0] == sentence and a.locator(".search-nothing .btn").inner_text().strip() == "Limpar filtros", f"{tag}: {name}: os filtros não deixam nada: a frase e o botão")
            pg.screenshot(path=str(SHOTS / f"filtros-nada-{name.lower()}-{w}.png"))
            a.locator(".search-nothing .btn").click()
            pg.wait_for_timeout(200)
            check(texts(item_list) == back and a.locator(".search-nothing").count() == 0, f"{tag}: {name}: o Limpar filtros traz a lista de volta ({texts(item_list)})")
        stashes(blocos_pessoa=None, buscar_pessoa=None)
        data("d.blocks = d.blocks.filter((b) => b.archived);")
        check("Todas as folhas estão em blocos arquivados." in a.locator(".search-nothing").inner_text(), f"{tag}: Folhas com tudo arquivado diz isso")
        a.locator(".search-nothing .btn", has_text="Incluir arquivados").click()
        pg.wait_for_timeout(200)
        check(texts(".page-sheet .label") == ["Mala", "Roteiro da serra"], f"{tag}: e o Incluir arquivados mostra")
        stashes(buscar_arquivados=None)

        # ---- o Seu dia com a busca e os filtros
        data()
        goes("/blocos")
        day = lambda: sorted(set(texts(".your-day .day-row .label")))
        integer = day()
        check(integer == ["Diário", "Trabalho"], f"{tag}: o Seu dia, com os horários de hoje ({integer})")
        a.locator("#search-blocos").fill("diário")
        pg.wait_for_timeout(200)
        check(day() == ["Diário"], f"{tag}: procurando, só os do bloco achado ({day()})")
        pg.screenshot(path=str(SHOTS / f"filtros-dia-{w}.png"))
        a.locator("#search-blocos").fill("ideias")
        pg.wait_for_timeout(200)
        check(a.locator(".your-day").count() == 0 and texts(".cover .sticker b") == ["Ideias"], f"{tag}: o bloco achado não tem horário: sem o Seu dia")
        a.locator("#search-blocos").fill("")
        opens()
        a.locator(".cat-filter .pick", has_text="Trabalho").click()
        pg.wait_for_timeout(200)
        check(day() == ["Trabalho"], f"{tag}: e com a categoria do Filtros ({day()})")
        a.locator(".cat-filter .pick", has_text="Todas").click()
        pg.wait_for_timeout(200)
        check(day() == integer, f"{tag}: sem filtro, o dia inteiro")
        check(a.locator('[data-grupo="arquivados"] > .grp-h').get_attribute("tabindex") == "-1", f"{tag}: o título Arquivados fora do Tab, como os outros que abrem e fecham")

        # ---- procurar palavras separadas
        a.locator("#search-blocos").fill("ana diario")
        pg.wait_for_timeout(200)
        check(texts(".cover .sticker b") == ["Diário"], f"{tag}: Blocos: as palavras em qualquer ordem, no nome e em de quem é ({texts('.cover .sticker b')})")
        a.locator("#search-blocos").fill("")
        data("d.pages.push({ id: 'pgracao00001', block: 'ideias00001', text: '🛒 Mercado\\n\\n☐ Ração do Rex\\n☐ Sabão', times: [], created: 5, updated: 5 });"
              "d.pages.push({ id: 'pgracao00002', block: 'ideias00001', text: 'Veterinário\\n\\nVacina do Rex na sexta; perguntar da ração', times: [], created: 9, updated: 9 });"
              "d.pages.push({ id: 'pgracao00003', block: 'ideias00001', text: 'Trocar a ração Rex por outra', times: [], created: 1, updated: 1 });")
        goes("/buscar")
        a.locator(".search-box input").fill("ração rex")
        pg.wait_for_timeout(500)
        found = texts(".page-sheet .label")
        check(found == ["Trocar a ração Rex por outra", "Veterinário", "🛒 Mercado"], f"{tag}: as folhas com as duas palavras, a da frase primeiro ({found})")
        marked = a.evaluate("(el) => [...el.renderRoot.querySelectorAll('.page-sheet')].map((r) => [...r.querySelectorAll('mark')].map((m) => m.textContent))")
        check(marked == [["ração Rex"], ["Rex", "ração"], ["Ração", "Rex"]], f"{tag}: cada palavra marcada ({marked})")
        pg.screenshot(path=str(SHOTS / f"filtros-palavras-{w}.png"))
        if not phone_num:
            a.locator(".side-search input").fill("rex sabão")
            pg.wait_for_timeout(200)
            check(texts(".side-list .sl-name") == ["Ideias"], f"{tag}: a barra lateral também ({texts('.side-list .sl-name')})")
            a.locator(".side-search input").fill("")
        # a lista inteira, com a contagem certa
        data("for (let i = 0; i < 100; i++) d.pages.push({ id: 'pgmuita' + String(i).padStart(5, '0'), block: 'ideias00001', text: 'Compra ' + i + '\\ncarvão', times: [], created: i + 1, updated: i + 1 });")
        a.locator(".search-box input").fill("carvao")
        pg.wait_for_timeout(900)
        check(a.locator(".sel-head .sel-n").inner_text() == "100 folhas encontradas" and a.locator(".page-sheet").count() == 100, f"{tag}: todas as folhas achadas na lista ({a.locator('.sel-head .sel-n').inner_text()}, {a.locator('.page-sheet').count()})")
        a.locator(".search-box input").fill("")

        # ---- o Agora sem horário diz onde escolher
        data("d.blocks.forEach((b) => { b.periods = []; b.times = []; }); d.pages.forEach((x) => { x.times = []; });")
        goes("")
        check(a.locator(".now-empty p").first.inner_text() == "Um bloco ou uma folha com horário abre aqui sozinho. Escolha o horário no lápis do bloco, em Blocos, ou no ⋯ da folha.", f"{tag}: o Agora sem horário aponta o lápis de Blocos")

        # ---- o Usar categorias desligado: nenhuma tela diz o nome de uma
        data("d.categories = [{ ...d.categories[0], name: 'Jardinagem' }]; d.blocks.forEach((b) => { b.category = d.categories[0].id; }); d.app.cats_off = true;")
        everything = "(el) => el.renderRoot.textContent + [...el.renderRoot.querySelectorAll('*')].map((x) => (x.shadowRoot ? x.shadowRoot.textContent : '')).join('')"
        for route in ("", "/buscar", "/blocos", "/bloco/diario00001", "/mais", "/graficos", "/relatorio"):
            goes(route)
            pg.wait_for_timeout(500 if route == "/relatorio" else 0)
            check("Jardinagem" not in a.evaluate(everything), f"{tag}: sem categorias, {route or 'o Agora'} não diz o nome de uma")
        goes("/blocos")
        a.locator("#search-blocos").fill("jardinagem")
        pg.wait_for_timeout(200)
        check(a.locator(".cover").count() == 0 and "Nada com esse nome" in a.locator(".search-nothing").inner_text(), f"{tag}: e a busca de Blocos não acha por ela")
        check(not errs, f"{tag}: nenhum erro na página {errs}")
        ctx.close()
    b.close()

print(f"{n_ok} checks passed" if not failed else f"{len(failed)} FAILED, {n_ok} passed")
print(f"screenshots in {SHOTS}")
sys.exit(1 if failed else 0)
