"""O que o leitor de tela e o teclado encontram (igual nos 8 apps): a régua (screen_ruler.py) chama em cada tela, e o pé (window_footer.py), em cada janela.

nome um botão, um campo, uma janela ou uma imagem sem nome para o leitor de tela
  papel o papel errado, ou um aria-* que não vale ou aponta para nada (o axe-core confere estes dois, com as regras da WCAG)
  estado uma chave, uma escolha ou uma aba que não diz se está ligada
  desenho um gráfico com letras soltas, sem o resumo dele
  janela aberta sem dizer que é uma janela, ou com o foco do lado de fora
  foco andando com o Tab: some, sai da janela, para numa coisa que não se vê ou volta para trás
  linha a alça de arrastar ou a lixeira que o teclado não alcança, e a ordem que não muda com o Alt e as setas (accessibility.js)
  cursor no computador, a tela ou a janela que abre sem o cursor no campo dela; no celular, o cursor num campo, que abriria o teclado

SCREEN_READER=only mede só isto, num navegador só (o resto da régua e do pé fica de fora): é o jeito de rodar no computador; SCREEN_READER=cursor, só o cursor.
CURSOR_LOG=<arquivo> guarda onde ele ficou em cada tela e janela, uma linha de JSON para cada.
O que um app ainda não consertou fica no tests/screen_reader_gaps.txt dele, uma expressão por linha; a lista só encurta."""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
CURSOR_ONLY = os.environ.get("SCREEN_READER") == "cursor"
ONLY = CURSOR_ONLY or os.environ.get("SCREEN_READER") == "only"

# As regras do axe-core que valem aqui. O contraste e o tamanho dos botões são da régua.
RULES = {"color-contrast": False, "target-size": False, "region": False, "landmark-one-main": False, "page-has-heading-one": False, "bypass": False, "heading-order": False,
          "landmark-unique": False, "meta-viewport": False, "aria-dialog-name": False, "label-content-name-mismatch": False}
ROLE = re.compile(r"^aria-(?!command-name|dialog-name|input-field-name|meter-name|progressbar-name|toggle-field-name|tooltip-name|treeitem-name)|^(nested-interactive|list|listitem|dlitem|definition-list|scope|td-|th-|tabindex|presentation)")


def axe_source():
    """O axe-core, só de teste (MPL-2.0), que o npm ci da raiz traz."""
    folder = HERE
    while not os.path.isfile(path := os.path.join(folder, "node_modules", "axe-core", "axe.min.js")):
        above = os.path.dirname(folder)
        if above == folder:
            raise RuntimeError("falta o axe-core: rode npm ci na raiz do repositório")
        folder = above
    with open(path, encoding="utf-8") as f:
        return f.read()


COMMON = r"""
  const all = [], walk = (r) => { for (const e of r.querySelectorAll('*')) { all.push(e); if (e.shadowRoot) walk(e.shadowRoot); } }; walk(document);
  const parent = (e) => e.parentElement || (e.getRootNode() && e.getRootNode().host) || null;
  const isVisible = (e) => { if (!e.getClientRects().length || (e.checkVisibility && !e.checkVisibility({ visibilityProperty: true, opacityProperty: true }))) return false; const b = e.getBoundingClientRect(); return b.width > 0.5 && b.height > 0.5; };
  const isInside = (e, box) => { for (let p = e; p; p = parent(p)) if (p === box) return true; return false; };
  const clean = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const tag = (e) => { const c = (typeof e.className === 'string' ? e.className : e.getAttribute('class') || '').trim().split(/\s+/).filter(Boolean).slice(0, 3).join('.'); return e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + (c ? '.' + c : ''); };
  const path = (e) => { const p = parent(e); return (p ? tag(p) + ' > ' : '') + tag(e); };
  const isSilent = (e) => { for (let p = e; p; p = parent(p)) if (p.getAttribute('aria-hidden') === 'true' || p.hasAttribute('inert')) return true; return false; };
  const dialogs = all.filter((e) => e.matches('dialog[open], [role=dialog], [role=alertdialog]') && isVisible(e)), top = dialogs[dialogs.length - 1] || null;
  const labelOf = (e) => { const ids = e.getAttribute('aria-labelledby'), r = e.getRootNode(); return clean(e.getAttribute('aria-label') || (ids ? ids.split(/\s+/).map((i) => (r.getElementById(i) || {}).textContent || '').join(' ') : '') || e.getAttribute('title')); };
  const focused = () => { let a = document.activeElement; while (a && a.shadowRoot && a.shadowRoot.activeElement) a = a.shadowRoot.activeElement; return a; };
"""

# Cada coisa da tela; devolve [tipo, elemento, texto]
MEASURE = r"""async ([rules, windowSelector]) => {""" + COMMON + r"""
  const out = [], seen = new Set(), report = (kind, e, text) => { const l = [kind, path(e), clean(text).slice(0, 110)], k = l.join('|'); if (!seen.has(k)) { seen.add(k); out.push(l); } };
  // o axe-core
  const result = await window.axe.run(document, { resultTypes: ['violations'], rules: Object.fromEntries(Object.entries(rules).map(([k, v]) => [k, { enabled: v }])) });
  const find = (target) => { let root = document, e = null; for (const s of target.flat()) { e = root && root.querySelector(s); root = e && e.shadowRoot; } return e; };
  for (const v of result.violations) for (const n of v.nodes) { const e = find(n.target); if (!e || (top && !isInside(e, top))) continue;
    if (v.id === 'nested-interactive' && [...e.querySelectorAll('a[href], button, input, select, textarea, [tabindex]')].every((x) => x.tabIndex >= 0 || !isVisible(x) || x.matches('.fold-all-button, [data-res], [data-rod]'))) continue;  // a linha inteira é o alvo do toque, e o teclado chega ao botão de dentro (o Tab, as setas ou o F6)
    if (v.id === 'aria-allowed-role' && e.localName === 'label' && e.hasAttribute('aria-expanded')) continue;  // o título do campo que fecha é o nome do campo e o botão que o fecha
    report(v.id, e, (n.any[0] || n.all[0] || n.none[0] || {}).message + ' · ' + (clean(e.innerText).slice(0, 30) || labelOf(e))); }
  const used = all.filter((e) => isVisible(e) && !isSilent(e) && (!top || isInside(e, top)));
  const STATES = ['aria-checked', 'aria-pressed', 'aria-selected', 'aria-current', 'aria-expanded'];
  const plain = (s) => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  for (const e of used) {
    // a chave e a escolha marcada
    if (e.matches('button, [role=button], a[href]') && !STATES.some((a) => e.hasAttribute(a))) {
      if (e.matches('.sw, .switch, .key')) report('estado', e, 'a chave não diz se está ligada · ' + (clean(e.innerText) || labelOf(e)));
      else if (e.matches('.on, .ativo, .sel, .checked, .atual')) report('estado', e, 'a escolhida não diz que está escolhida · ' + (clean(e.innerText) || labelOf(e))); }
    // o que está escrito no botão tem de estar no nome dele (quem fala com o aparelho diz o que lê): uma palavra basta
    if (e.matches('button, a[href], [role=button], [role=tab], [role=switch], [role=radio], [role=option]') && e.hasAttribute('aria-label')) {
      const words = plain(e.innerText || '').match(/\p{L}{3,}/gu) || [], n = plain(labelOf(e));
      if (words.length && !words.some((w) => n.includes(w))) report('nome', e, 'o nome não tem o que está escrito: «' + clean(e.innerText).slice(0, 40) + '», e o nome é «' + labelOf(e).slice(0, 50) + '»'); }
    // o desenho com letras ou o que se pinta (canvas): o resumo no aria-label, com role=img
    if (e.localName === 'canvas' && !labelOf(e)) report('desenho', e, 'sem o resumo');
    const pictured = parent(e) && parent(e).closest('[role=img]');
    if (e.localName === 'svg' && e.getAttribute('role') !== 'img' && !pictured && e.querySelector('text')) report('desenho', e, 'letras soltas: ' + clean([...e.querySelectorAll('text')].map((t) => t.textContent).join(' ')).slice(0, 60));
    // o gráfico: os números no nome dele, ou na tabela que ele aponta (aria-details)
    if (e.getAttribute('role') === 'img' && !pictured && /\d/.test(clean(e.textContent)) && !/\d/.test(labelOf(e)) && !e.hasAttribute('aria-details')) report('desenho', e, 'sem os números: «' + labelOf(e) + '»'); }
  // a janela: o nome, o papel e o foco dentro dela
  if (top && !labelOf(top)) report('nome', top, 'a janela sem nome · ' + clean(top.innerText).slice(0, 30));
  if (top && !isInside(focused(), top)) report('janela', top, 'aberta com o foco do lado de fora · ' + (labelOf(top) || clean(top.innerText)).slice(0, 30));
  const box = windowSelector ? all.filter((e) => e.matches(windowSelector) && isVisible(e)).pop() : null;
  if (box) { let d = box; while (d && !d.matches('dialog, [role=dialog], [role=alertdialog]')) d = parent(d); d = d || box.querySelector('[role=dialog], dialog');
    if (!d) report('janela', box, 'sem dizer que é uma janela (role=dialog)'); else if (!d.matches('dialog') && d.getAttribute('aria-modal') !== 'true') report('janela', d, 'sem dizer que o resto está parado (aria-modal)'); }
  return out; }"""

# O Tab: onde o foco está depois de cada um
FOCUS = r"""(reset) => {""" + COMMON + r"""
  const a = focused(); if (reset) window.__tabStops = { ids: new Map(), n: 0 };
  if (!a || a === document.body || a === document.documentElement) return null;
  const v = window.__tabStops, idOf = (e) => { if (!v.ids.has(e)) v.ids.set(e, ++v.n); return v.ids.get(e); };
  const b = a.getBoundingClientRect(); let pinned = false, scrolled = 0;
  for (let p = a; p; p = parent(p)) { if (/fixed|sticky/.test(getComputedStyle(p).position)) pinned = true; if (p !== a) scrolled += p.scrollTop || 0; }
  const card = a.closest('section, article, form, li, .card, .panel, .sec, [role=dialog], dialog');
  return { id: idOf(a), path: path(a), name: (clean(a.innerText) || labelOf(a) || a.getAttribute('placeholder') || '').slice(0, 40), visible: isVisible(a) || a.matches('select, input[type=radio], input[type=checkbox], input[type=file]'),
    silent: isSilent(a), outside: !!(top && !isInside(a, top)), pinned, onScreen: b.bottom > 0 && b.top < innerHeight && b.right > 0 && b.left < innerWidth,
    top: b.top + scrolled, bottom: b.bottom + scrolled, left: b.left, right: b.right, card: card ? idOf(card) : 0 }; }"""


# As linhas com a alça ou a lixeira: o que o teclado não alcança. focus: põe o foco na 1ª linha da 1ª lista que se arrasta e devolve os nomes dela, na ordem
ROWS = r"""(focus) => {""" + COMMON + r"""
  const A = window.accessibility, label = (b) => b.getAttribute('aria-label') || '';
  const buttons = all.filter((e) => e.matches('button') && isVisible(e) && !isSilent(e) && (!top || isInside(e, top)) && (e.matches('.grip') || ((e.tabIndex < 0 || e.hasAttribute('data-auto-stop')) && /^(Apagar|Tirar|Remover|Excluir)\b/.test(label(e)))));
  if (!A) return focus ? { names: [] } : buttons.map((b) => ['linha', path(b), 'sem o accessibility.js: ' + label(b)]);
  const reach = (b) => { const at = A.rowAt(b); return at && at.row && [...at.row.querySelectorAll('a[href], button, input, select, textarea, [tabindex]')].find((x) => x !== b && !x.matches('select') && (isVisible(x) || (x.matches('input[type=checkbox], input[type=radio]') && x.getClientRects().length)) && (x.tabIndex >= 0 || x.matches('[data-res], [data-rod]'))) || (b.hasAttribute('data-auto-stop') ? b : null); };
  const grips = buttons.filter((b) => b.matches('.grip')), listOf = (g) => { const at = A.rowAt(g); return at && at.row ? at.row.parentElement : null; };
  if (!focus) return buttons.filter((b) => !(b.matches('.grip') && grips.length < 2) && !reach(b)).map((b) => ['linha', path(b), 'o teclado não alcança: ' + label(b)]);
  const list = grips.map(listOf).find((l) => l && grips.filter((g) => listOf(g) === l).length > 1), mine = grips.filter((g) => listOf(g) === list);
  if (focus === 'start' && list && reach(mine[0])) { document.documentElement.setAttribute('data-focus', 'teclado'); reach(mine[0]).focus(); }
  const at = A.rowAt(focused());
  return { names: list ? mine.map(label) : [], here: at && at.grip ? label(at.grip) : '', said: A.spoken }; }"""


def move_rows(pg):
    """O Alt com as setas na primeira lista que se arrasta: a linha desce e volta, com o foco junto e o lugar novo dito."""
    start = pg.evaluate(ROWS, "start")
    if len(start["names"]) < 2:
        return []
    first, second = start["names"][:2]
    if first == second:
        return []
    for key, wanted, place in (("Alt+ArrowDown", [second, first], 2), ("Alt+ArrowUp", [first, second], 1)):
        pg.keyboard.press(key)
        for _ in range(40):
            pg.wait_for_timeout(60)
            now = pg.evaluate(ROWS, "look")
            if now["names"][:2] == wanted and now["here"] == first and f": {place} de " in now["said"]:
                break
        else:
            return [["linha", key, f"a ordem ficou {now['names'][:3]}, o foco em «{now['here']}» e o leitor de tela ouviu «{now['said']}»; era para «{first}» ficar em {place}"]]
    return []


# O foco sai de onde está, menos numa janela
LET_GO = "() => { let a = document.activeElement; while (a && a.shadowRoot && a.shadowRoot.activeElement) a = a.shadowRoot.activeElement; if (a && !a.closest('dialog, [role=dialog], [role=alertdialog]')) a.blur(); }"


def walk_tab(pg, limit=160):
    """Anda com o Tab até dar a volta: o que está errado no caminho e em quantos lugares ele para."""
    errors, before, seen, outside = [], None, set(), 0
    pg.evaluate(LET_GO)
    pg.evaluate(FOCUS, True)
    for _ in range(limit):
        pg.keyboard.press("Tab")
        f = pg.evaluate(FOCUS, False)
        for _ in range(50):  # a tela rola devagar até o foco (o scroll-behavior: smooth), e o WebKit começa um instante depois
            if not f or f["onScreen"]:
                break
            pg.wait_for_timeout(50)
            f = pg.evaluate(FOCUS, False)
        if f is None:  # o navegador: depois do último
            outside += 1
            if outside > 1:
                break
            before = None
            continue
        if f["id"] in seen:
            break
        seen.add(f["id"])
        why = stop_error(f, before)
        if why:
            errors.append(["foco", f["path"], f"{why} · {f['name']}"])
        before = f
    return errors, len(seen)


def stop_error(f, before):
    """O que está errado onde o Tab parou, ou None."""
    if f["outside"]:
        return "saiu da janela"
    if not f["visible"]:
        return "parou numa coisa que não se vê"
    if f["silent"]:
        return "parou numa coisa que o leitor de tela não lê"
    if not f["onScreen"]:
        return "parou fora da tela"
    if before and f["card"] and f["card"] == before["card"] and not f["pinned"] and not before["pinned"] and f["bottom"] <= before["top"] + 1 and f["left"] < before["right"]:
        return f"voltou para trás, depois de «{before['name']}»"
    return None


# O campo em que o cursor tem de estar: na janela, o primeiro de texto à vista; na tela, o Procurar ou o campo marcado com data-main-field
CURSOR = r"""(windowSelector) => {""" + COMMON + r"""
  const TEXT = 'textarea, input:not([type]), input[type=text], input[type=search], input[type=email], input[type=url], input[type=tel], input[type=number]';
  const boxes = windowSelector ? all.filter((e) => e.matches(windowSelector) && isVisible(e)) : dialogs, box = boxes[boxes.length - 1] || null;
  const hit = (e) => { const b = e.getBoundingClientRect(); let h = document.elementFromPoint(b.left + b.width / 2, b.top + Math.min(b.height / 2, 20)); while (h && h.shadowRoot) { const d = h.shadowRoot.elementFromPoint(b.left + b.width / 2, b.top + Math.min(b.height / 2, 20)); if (!d || d === h) break; h = d; } return h; };
  const ready = (e) => e.matches(TEXT) && isVisible(e) && !e.disabled && !e.readOnly && !e.closest('[inert], [data-no-cursor]') && isInside(hit(e), e);
  const isSearch = (e) => e.matches('input[type=search], input[data-busca], [data-busca] input') && !e.closest('nav, aside, .side, #side, #sidebar');
  const fields = all.filter(ready), wanted = box ? fields.find((e) => isInside(e, box)) : fields.find(isSearch) || fields.find((e) => e.matches('[data-main-field]'));
  const a = focused(), nameOf = (e) => labelOf(e) || clean([...(e.labels || [])].map((l) => l.innerText).join(' ')) || e.getAttribute('placeholder') || '';
  const title = box ? labelOf(box.closest('dialog, [role=dialog], [role=alertdialog]') || box) : clean((all.find((e) => e.localName === 'h1' && isVisible(e)) || {}).innerText);
  // a mesma tela noutro estado não acabou de abrir: o cursor fica onde a pessoa o deixou
  const screen = [title, ...all.filter((e) => e.matches('[role=tab][aria-selected=true]') && isVisible(e)).map((e) => clean(e.innerText))].join('|'), opened = !!box || window.__cursorScreen !== screen; if (!box) window.__cursorScreen = screen;
  return { window: !!box, opened, title, touch: matchMedia('(hover: none)').matches, wanted: wanted ? path(wanted) : '', name: wanted ? nameOf(wanted).slice(0, 50) : '', at: a ? path(a) : '', typing: !!a && a.matches(TEXT) && !a.readOnly,
    keyboard: !!a && a.matches('button:focus-visible, a[href]:focus-visible, [role=button]:focus-visible'), right: !!wanted && (a === wanted || (!!box && ready(a) && isInside(a, box))), suggesting: all.some((e) => e.matches('.sug-box') && isVisible(e)), others: box ? [] : fields.filter((e) => !e.closest('nav, aside, .side, #side, #sidebar')).map(path).slice(0, 6) }; }"""


def cursor(pg, window="", where="", fresh=True):
    """No computador, o cursor já no campo da tela ou da janela que acabou de abrir (fresh); no celular, em campo nenhum. where é só para o CURSOR_LOG."""
    c = pg.evaluate(CURSOR, window)
    for _ in range(15):  # a tela põe o cursor um instante depois de abrir, e um navegador lento demora mais
        if c["touch"] or c["right"] or c["keyboard"] or not (fresh and c["opened"] and c["wanted"]):
            break
        pg.wait_for_timeout(100)
        c = {**pg.evaluate(CURSOR, window), "opened": True}
    if os.environ.get("CURSOR_LOG"):
        with open(os.environ["CURSOR_LOG"], "a", encoding="utf-8") as f:
            f.write(json.dumps({"app": os.path.basename(os.path.dirname(HERE)), "where": where, "width": pg.viewport_size["width"], **c}, ensure_ascii=False) + "\n")
    if c["touch"]:
        return [["cursor", c["at"], "no celular, num campo de texto: o teclado abriria"]] if c["typing"] else []
    if not (fresh and c["opened"] and c["wanted"]) or c["keyboard"]:  # quem anda pelo teclado fica onde está
        return []
    if c["right"]:
        return [["cursor", c["at"], "a lista de sugestões aberta por cima da janela, sem a pessoa escrever"]] if c["window"] and c["suggesting"] else []
    return [["cursor", c["wanted"], f"fora do campo «{c['name']}», em {c['at'] or 'nada'}"]]


OWN = ("estado", "desenho", "janela", "nome", "linha", "cursor")  # os tipos que o MEASURE dá; os outros são o nome da regra do axe-core


def check(pg, window="", tab=True, where="", fresh=True):
    """O que está errado na tela ou na janela aberta: [[tipo, elemento, texto], …]."""
    misplaced = cursor(pg, window, where, fresh)  # antes do Tab, que o tira do lugar
    if CURSOR_ONLY:
        return misplaced
    if not pg.evaluate("() => !!window.axe"):
        pg.evaluate(axe_source())
    found = [[kind, el, text] if kind in OWN else ["papel" if ROLE.match(kind) else "nome", el, f"{kind}: {text}"] for kind, el, text in pg.evaluate(MEASURE, [RULES, window])]
    if tab:
        found += walk_tab(pg)[0] + pg.evaluate(ROWS, "") + move_rows(pg)
        pg.evaluate(LET_GO)  # o botão em que o Tab parou ficaria com o foco na tela seguinte, como de quem anda pelo teclado
    return misplaced + found


def known_gaps():
    """O que o app já sabe que falta: tests/screen_reader_gaps.txt."""
    path = os.path.join(HERE, "screen_reader_gaps.txt")
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [x.strip() for x in f if x.strip() and not x.startswith("#")]
