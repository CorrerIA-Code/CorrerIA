# MemorIA 1.146.0 (o banco SQLite): em Dados › Exportar, a linha «Banco de dados (SQLite)» com o Baixar banco de dados (só para quem administra) e o
# cartão de quando os dados não passaram para o banco.
#
# Usa a prévia (sem servidor): cd frontend && npm run build, e então
#   python3 tests/database_check.py [pasta das fotos]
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


# os botões do Exportar: do mesmo tamanho e no mesmo lugar da linha; e nada passa do cartão
BUTTONS = """(el) => { const u = el.renderRoot.querySelector('#dados .opts'), p = u.closest('.panel').getBoundingClientRect();
  const r = [...u.querySelectorAll('.btn')].map((b) => b.getBoundingClientRect());
  return { n: r.length, iguais: new Set(r.map((x) => [x.left, x.width, x.height].map(Math.round).join())).size === 1,
    cabe: [...u.querySelectorAll('li, .ot, .ot b, .ot span, .btn')].every((x) => x.scrollWidth <= x.clientWidth + 1 || getComputedStyle(x).display === 'inline') && r.every((x) => x.right <= p.right && x.left >= p.left) }; }"""
# o cartão do aviso: o primeiro da aba, com a largura toda, e dentro da tela
NOTICE = """(el) => { const d = el.renderRoot.querySelector('#dados'), c = d.querySelector('.data-notice'), r = c.getBoundingClientRect(), t = d.closest('.cfg-pairs') || d, q = t.getBoundingClientRect();
  return d.firstElementChild === c && Math.abs(r.left - q.left) <= 1 && Math.abs(r.right - q.right) <= 1 && c.scrollWidth <= c.clientWidth + 1; }"""
SENTENCE = "Não consegui atualizar onde os dados ficam guardados. Nada se perdeu. Confira o espaço livre e reinicie o MemorIA."

with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h, theme_name in ((390, 844, "dark"), (320, 640, "light"), (1280, 860, "light")):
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
        a.evaluate("(el) => el._go('/config/dados')")
        rows = a.locator("#dados .opts li")
        rows.first.wait_for()
        pg.wait_for_timeout(300)
        last = rows.last
        check(last.locator("b").inner_text() == "Banco de dados (SQLite)" and last.locator(".btn").inner_text() == "Baixar banco de dados", f"{tag}: o Baixar banco de dados é a última linha do Exportar")
        check(last.locator(".ot span").inner_text() == "Para consultar num programa de banco de dados, como o DB Browser. O Importar não lê este arquivo.", f"{tag}: e diz para que serve")
        check(last.locator("svg").count() == 2, f"{tag}: com o ícone do nome e o do botão")
        r = a.evaluate(BUTTONS)
        check(r == {"n": 4, "iguais": True, "cabe": True}, f"{tag}: os 4 botões iguais e alinhados {r}")
        last.scroll_into_view_if_needed()
        pg.screenshot(path=str(SHOTS / f"banco-exportar-{w}.png"))
        last.locator(".btn").click()
        check(a.locator(".toast").inner_text().startswith("Na prévia"), f"{tag}: o botão pede o arquivo")
        check(a.locator(".data-notice").count() == 0, f"{tag}: tudo certo com o banco, nenhum aviso")

        # ---- os dados não passaram para o banco
        a.evaluate("(el) => el._dataChanged({ voltou: '', nao_abriu: false, falha: '', sem_banco: true })")
        notice = a.locator("#dados .data-notice")
        notice.wait_for()
        text = " ".join(notice.inner_text().split())
        check(text == f"Os dados não mudaram de lugar {SENTENCE}", f"{tag}: o cartão diz o que houve e o que fazer: {text!r}")
        check(a.evaluate(NOTICE), f"{tag}: o cartão é o primeiro, na largura toda")
        check(rows.locator("a.btn").count() == 4 and a.locator(".offline").count() == 0, f"{tag}: o Exportar continua, e sem a faixa vermelha")
        notice.scroll_into_view_if_needed()
        pg.wait_for_timeout(150)
        pg.screenshot(path=str(SHOTS / f"banco-aviso-{w}.png"))
        a.evaluate("(el) => el._go('/')")
        pg.wait_for_timeout(300)
        check(a.locator(".data-notice").count() == 0, f"{tag}: só na aba Dados")

        # ---- quem não administra
        a.evaluate("(el) => { el._manages = () => false; el._go('/config/dados'); }")
        rows.first.wait_for()
        pg.wait_for_timeout(300)
        check([x for x in rows.locator("b").all_inner_texts()] == ["Planilha (CSV)", "Dados completos (JSON)", "Tudo (ZIP)"], f"{tag}: quem não administra não vê o banco")
        check(a.evaluate(BUTTONS)["iguais"], f"{tag}: e os outros 3 seguem alinhados")
        check(not errs, f"{tag}: sem erros na tela {errs}")
        ctx.close()
    b.close()

print(f"\n{n_ok} ok, {len(failed)} falhas")
for f in failed:
    print("  -", f)
sys.exit(1 if failed else 0)
