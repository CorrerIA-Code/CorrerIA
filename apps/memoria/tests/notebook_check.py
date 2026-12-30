# MemorIA «Mandar ao Gemini Notebook» nas Opções do Ajustes do
# bloco. Sem o CorrerIA ligado aqui ou sem o Gemini Notebook conectado lá (o estado.json do CorrerIA, inventado pela página
# com el.api.nb), nada aparece; conectado: a chave Gemini Notebook (uma opção de ligar e desligar, sem botão; ligada
# e salva, vai ao notebook), o status (na fila, enviado, o erro, já estava igual) e, só com ela ligada, a chave «Mandar de
# novo quando mudar» (desligada de início) com a frase da cópia nova; desconectado com a janela aberta, some. 390 px claro e
# escuro e 1280 px.
#
# Usa a prévia (sem servidor): cd frontend && npm run build, e então
#   python3 tests/notebook_check.py [pasta das capturas]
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


OVER = """(el) => {
  const W = window.innerWidth, bad = [];
  for (const e of el.renderRoot.querySelectorAll(".sheet *")) {
    const r = e.getBoundingClientRect();
    if (r.width && (r.right > W + 1 || r.left < -1)) bad.push(e.tagName.toLowerCase() + "." + [...e.classList].join(".") + " " + Math.round(r.left) + ".." + Math.round(r.right));
  }
  const s = el.renderRoot.querySelector(".sheet");
  for (const e of el.renderRoot.querySelectorAll(".block-opts .opt-rows *")) {
    const r = e.getBoundingClientRect(), q = s.getBoundingClientRect();
    if (r.width && (r.right > q.right + 1 || r.left < q.left - 1)) bad.push("fora da janela " + e.className);
  }
  return bad.slice(0, 4);
}"""

NB = "(el, v) => { el.api.notebookState(); Object.assign(el.api.nb, v); el.api.emitNotebook(); }"
STATUS = "(el, v) => { el.api.notebookState(); el.api.nb.blocos[v.id] = v.st; el.api.emitNotebook(); }"


def open_(a, bid):
    a.evaluate("(el, id) => { el._closeSheet(); el._openBlockSheet(el._block(id)); }", bid)
    a.locator(".sheet .block-opts").wait_for()


def status(a):
    loc = a.locator(".sheet .nb-status")
    return " ".join(loc.inner_text().split()) if loc.count() else ""


with sync_playwright() as p:
    b = p.chromium.launch()
    for scheme, w, h in (("light", 390, 844), ("dark", 390, 844), ("light", 1280, 900)):
        tag = f"{scheme} {w}px"
        mobile = w < 700
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if mobile else 1, color_scheme=scheme, has_touch=mobile, is_mobile=mobile)
        ctx.set_default_timeout(8000)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(PREVIEW)
        a = pg.locator("memoria-app")
        a.locator(".page-title").first.wait_for()
        pg.wait_for_timeout(400)
        bid = a.evaluate("(el) => el._data.blocks.find((b) => !b.archived).id")
        name = a.evaluate("(el, id) => el._block(id).name", bid)

        # ---- desligado: o CorrerIA desligado e nada conectado; só conectado lá, sem o CorrerIA aqui, também não
        open_(a, bid)
        check(a.locator(".sheet .nb-row").count() == 0 and "Gemini" not in a.locator(".sheet").inner_text(), f"{tag}: sem o CorrerIA nem o notebook, nada do Gemini Notebook")
        a.evaluate(NB, {"conectado": True})
        pg.wait_for_timeout(100)
        check(a.locator(".sheet .nb-row").count() == 0, f"{tag}: conectado no CorrerIA, mas o CorrerIA desligado aqui: escondido")
        a.evaluate("(el) => el.api.saveSettings({ app: { correria: true } })")
        a.evaluate(NB, {"conectado": False})
        pg.wait_for_timeout(150)
        check(a.locator(".sheet .nb-row").count() == 0, f"{tag}: o CorrerIA ligado, mas desconectado do Gemini Notebook: escondido")
        # o bloco novo também não tem (só o bloco que já existe)
        a.evaluate(NB, {"conectado": True})
        a.evaluate("(el) => { el._closeSheet(); el._openBlockSheet(null); }")
        pg.wait_for_timeout(150)
        check(a.locator(".sheet .nb-row").count() == 0, f"{tag}: o Novo bloco não tem o Gemini Notebook")

        # ---- conectado: a opção Gemini Notebook, uma chave desligada como a do Arquivar, sem botão; desligada, sem o Mandar de novo
        open_(a, bid)
        row = a.locator(".sheet .nb-row")
        check(row.count() == 1, f"{tag}: conectado: a linha do Gemini Notebook nas Opções")
        nb = a.locator('.sheet input[aria-label="Gemini Notebook"]')
        check(nb.count() == 1 and not nb.is_checked() and a.locator(".sheet .nb-mandar").count() == 0, f"{tag}: a chave Gemini Notebook, desligada, sem o botão")
        sw = a.locator('.sheet input[aria-label="Mandar de novo quando mudar"]')
        check(sw.count() == 0, f"{tag}: desligada: sem o «Mandar de novo quando mudar»")
        check(status(a) == "", f"{tag}: nunca mandado: sem status")
        PLACE = "(e) => { const r = e.closest('.switch').getBoundingClientRect(); return [Math.round(r.right), Math.round(r.width), Math.round(r.height)]; }"
        pg.wait_for_timeout(400)  # a janela termina de abrir
        g_file, g_nb = a.locator('.sheet input[aria-label="Arquivar"]').evaluate(PLACE), nb.evaluate(PLACE)
        check(g_file == g_nb, f"{tag}: a chave no lugar e no tamanho da do Arquivar ({g_file}, {g_nb})")
        hint = " ".join(a.locator(".sheet .block-opts").inner_text().split())
        # sem a frase dos servidores do Google
        check("servidores do Google" not in hint and "Guarda o texto das folhas deste bloco no seu notebook do Google." in hint, f"{tag}: sem a frase dos servidores do Google ({hint!r})")
        # ligada: aparece o «Mandar de novo quando mudar», desligado, com a frase revista; ainda não vai (vale ao Salvar)
        nb.evaluate("(e) => e.click()")
        pg.wait_for_timeout(150)
        check(sw.count() == 1 and not sw.is_checked(), f"{tag}: ligada: o «Mandar de novo quando mudar», desligado de início")
        # Recuado embaixo do Gemini Notebook, sem a linha entre os dois
        child = a.locator(".sheet .nb-row + .row.sub-row")
        x_parent = a.locator(".sheet .nb-row .label").evaluate("(e) => Math.round(e.getBoundingClientRect().left)")
        x_child = child.locator(".label").evaluate("(e) => Math.round(e.getBoundingClientRect().left)")
        check(child.count() == 1 and x_child > x_parent, f"{tag}: o «Mandar de novo quando mudar» recuado embaixo do Gemini Notebook ({x_parent} → {x_child})")
        line = child.evaluate("(e) => parseFloat(getComputedStyle(e).borderTopWidth)")
        check(line == 0, f"{tag}: sem a linha entre o Gemini Notebook e o «Mandar de novo» ({line})")
        keys = [a.locator(f'.sheet input[aria-label="{n}"]').evaluate("(e) => Math.round(e.closest('.switch').getBoundingClientRect().right)") for n in ("Gemini Notebook", "Mandar de novo quando mudar")]
        check(keys[0] == keys[1], f"{tag}: as duas chaves alinhadas à direita ({keys})")
        hint = " ".join(a.locator(".sheet .block-opts").inner_text().split())
        check("Toda semana, se o bloco mudou, manda o texto de novo. Cada envio entra no notebook como uma cópia nova; as antigas ficam lá até você apagar." in hint and "Quando deixar" not in hint, f"{tag}: a frase revista do Mandar de novo ({hint!r})")
        check(a.evaluate("(el, id) => (el.api.nb.blocos[id] || {}).estado || ''", bid) == "", f"{tag}: ligada, ainda não vai (vale ao Salvar)")
        check(a.evaluate(OVER) == [], f"{tag}: nada passa da tela nem da janela ({a.evaluate(OVER)})")

        # ---- Salvar: vai ao notebook (na fila, com o aviso), e a chave fica no bloco
        a.locator(".sheet .sheet-actions button", has_text="Salvar").click()
        pg.wait_for_timeout(400)
        check(a.evaluate("(el, id) => el.api.data.blocks.find((b) => b.id === id).nb", bid) is True, f"{tag}: nb salvo no bloco {name}")
        check(a.evaluate("(el, id) => (el.api.nb.blocos[id] || {}).estado", bid) == "fila", f"{tag}: o pedido chegou ao servidor")
        check("Na fila do CorrerIA" in a.locator(".toast").inner_text(), f"{tag}: o aviso da fila")
        open_(a, bid)
        check(a.locator('.sheet input[aria-label="Gemini Notebook"]').is_checked() and status(a) == "Na fila do CorrerIA", f"{tag}: aberto de novo, ligada, «Na fila do CorrerIA» ({status(a)})")
        # ---- o CorrerIA diz como foi
        a.evaluate(STATUS, {"id": bid, "st": {"estado": "enviado", "texto": "Enviado ao Gemini Notebook em 13/12"}})
        pg.wait_for_timeout(100)
        check(status(a) == "Enviado ao Gemini Notebook em 13/12" and "ok" in a.locator(".sheet .nb-status").get_attribute("class"), f"{tag}: «Enviado ao Gemini Notebook em 13/12», verde")
        pg.screenshot(path=str(SHOTS / f"notebook-{scheme}-{w}-enviado.png"))
        # o status fica com o Gemini Notebook, em cima do «Mandar de novo»
        check(a.locator(".sheet .nb-row .nb-status").count() == 1 and a.locator(".sheet .row.sub-row .nb-status").count() == 0, f"{tag}: o status na linha do Gemini Notebook")
        if scheme == "light" and os.environ.get("E2E_PRINTS"):
            a.locator(".sheet .block-opts").scroll_into_view_if_needed()
            a.locator(".sheet .block-opts").screenshot(path=str(Path(os.environ["E2E_PRINTS"]) / f"memoria-notebook-sub-{w}.png"))
        a.evaluate(STATUS, {"id": bid, "st": {"estado": "erro", "texto": "Não foi enviado: O notebook chegou ao limite de fontes."}})
        pg.wait_for_timeout(100)
        check(status(a) == "Não foi enviado: O notebook chegou ao limite de fontes." and "bad" in a.locator(".sheet .nb-status").get_attribute("class"), f"{tag}: o motivo do erro em palavras simples, vermelho")
        color = a.locator(".sheet .nb-status").evaluate("(e) => getComputedStyle(e).color")
        check(color != a.locator(".sheet .nb-row .label").evaluate("(e) => getComputedStyle(e).color"), f"{tag}: o erro em outra cor ({color})")
        a.evaluate(STATUS, {"id": bid, "st": {"estado": "repetido", "texto": "Já estava igual lá"}})
        pg.wait_for_timeout(100)
        check(status(a) == "Já estava igual lá", f"{tag}: «Já estava igual lá»")
        check(a.evaluate(OVER) == [], f"{tag}: com o status, nada passa ({a.evaluate(OVER)})")
        a.locator(".sheet .nb-row").scroll_into_view_if_needed()
        pg.screenshot(path=str(SHOTS / f"notebook-{scheme}-{w}.png"))

        # ---- o «Mandar de novo quando mudar» vale ao Salvar e fica no bloco
        sw.evaluate("(e) => e.click()")
        check(sw.is_checked(), f"{tag}: a chave liga")
        a.locator(".sheet .sheet-actions button", has_text="Salvar").click()
        pg.wait_for_timeout(300)
        check(a.evaluate("(el, id) => el.api.data.blocks.find((b) => b.id === id).nb_auto", bid) is True, f"{tag}: nb_auto salvo no bloco {name}")
        open_(a, bid)
        check(a.locator('.sheet input[aria-label="Mandar de novo quando mudar"]').is_checked(), f"{tag}: aberto de novo, a chave ligada")
        # ---- desligada: somem o status e o «Mandar de novo»; salva, nada mais vai (o que já foi fica lá)
        before = a.evaluate("(el) => JSON.stringify(el.api.nb.blocos)")
        a.locator('.sheet input[aria-label="Gemini Notebook"]').evaluate("(e) => e.click()")
        pg.wait_for_timeout(150)
        check(sw.count() == 0 and status(a) == "", f"{tag}: desligada: somem o «Mandar de novo» e o status")
        a.locator(".sheet .sheet-actions button", has_text="Salvar").click()
        pg.wait_for_timeout(300)
        check(a.evaluate("(el, id) => ['nb', 'nb_auto'].filter((k) => k in el.api.data.blocks.find((b) => b.id === id))", bid) == [], f"{tag}: desligada, saem o nb e o nb_auto do bloco")
        check(a.evaluate("(el) => JSON.stringify(el.api.nb.blocos)") == before, f"{tag}: desligada, nada mais vai")
        open_(a, bid)
        check(not a.locator('.sheet input[aria-label="Gemini Notebook"]').is_checked(), f"{tag}: aberto de novo, desligada")

        # ---- desconectado com a janela aberta: some
        open_(a, bid)
        check(a.locator(".sheet .nb-row").count() == 1, f"{tag}: ainda conectado")
        a.evaluate(NB, {"conectado": False})
        pg.wait_for_timeout(150)
        check(a.locator(".sheet .nb-row").count() == 0, f"{tag}: desconectado lá: some da janela aberta")
        # e mandar sem estar conectado dá o aviso (a tela velha)
        a.evaluate("(el, id) => el._nbSend(id)", bid)
        pg.wait_for_timeout(200)
        check("Não consegui mandar: O Gemini Notebook não está conectado no CorrerIA." in a.locator(".toast").inner_text(), f"{tag}: sem conexão, o aviso em palavras simples")

        check(not errs, f"{tag}: sem erro na página ({errs[:2]})")
        ctx.close()
    b.close()

print(f"\n{n_ok} ok, {len(failed)} falharam")
if failed:
    for f in failed:
        print("  -", f)
    sys.exit(1)
