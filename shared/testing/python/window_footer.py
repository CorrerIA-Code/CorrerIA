"""O pé das janelas (este arquivo é igual nos 8 apps: o tools/build.py põe as cópias no lugar).

O Salvar, o Adicionar e a lixeira ficam sempre à vista, presos no fim da janela. Abre cada janela em 390, 320 e 1280 px e diz o que está errado:

pé os botões não estão no fim da janela, na largura dela e com o fundo dela
  à vista um botão do pé fora da tela ou embaixo de outra coisa, com a janela no começo, no meio ou no fim
  último há alguma coisa depois dos botões
  vão do último campo aos botões, com a janela no fim, menos ou mais do que o combinado (8 a 22 px)
  coberto o respiro de cima dos botões (uma sombra) passa por cima do que vem antes, com a janela no fim
  linha a linha em cima dos botões aparece sem ter mais nada para baixo, ou falta quando há

Quem usa é o teste de cada app, que diz a página e como abrir cada janela:

    errors = Foot(url, [("Novo item", "() => …")], dialog=".sheet", foot=".sheet-actions", is_ready="main").measure()

PE_FOTOS=<pasta> guarda a foto de cada janela. Em cada uma, também o que o leitor de tela e o teclado encontram e onde está o cursor (screen_reader.py);
SCREEN_READER=only mede só isso."""
import json
import os
import re

from playwright.sync_api import sync_playwright

try:
    import screen_reader
except ImportError:  # nos apps em que tests é um pacote
    from tests import screen_reader

SCREEN_LIST = ((390, 844), (320, 568), (1280, 720))

MEASURE_JS = r"""async ([janela, pe]) => {
  const todos = []; const anda = (r) => { for (const e of r.querySelectorAll('*')) { todos.push(e); if (e.shadowRoot) anda(e.shadowRoot); } }; anda(document);
  const visto = (e) => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden', quadro = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  const j = todos.filter((e) => e.matches(janela) && visto(e)).pop(); if (!j) return { sem: 'a janela não abriu' };
  const p = [...j.querySelectorAll(pe)].filter(visto).pop(); if (!p) return { sem: 'sem os botões' };
  const rola = (function acha(e) { for (let x = e; x; x = x.parentElement) { if (/auto|scroll/.test(getComputedStyle(x).overflowY)) return x; if (x === j) break; } return j; })(p.parentElement);
  const em = (x, y) => { let e = document.elementFromPoint(x, y); while (e && e.shadowRoot) { const d = e.shadowRoot.elementFromPoint(x, y); if (!d || d === e) break; e = d; } return e; };
  const erros = [], botoes = [...p.querySelectorAll('button, a')].filter(visto), sombra = [], alto = rola.scrollHeight - rola.clientHeight;
  const caixa = () => { const s = getComputedStyle(j), r = j.getBoundingClientRect(); return { e: r.left + parseFloat(s.borderLeftWidth), d: r.left + parseFloat(s.borderLeftWidth) + j.clientWidth, b: r.bottom - parseFloat(s.borderBottomWidth) }; };
  for (const onde of alto > 2 ? [0, 0.5, 1] : [0]) { rola.scrollTop = alto * onde; await quadro(); await quadro();
    const c = caixa(), q = p.getBoundingClientRect(); sombra.push(getComputedStyle(p).boxShadow);
    if (Math.abs(c.b - q.bottom) > 1 || Math.abs(q.left - c.e) > 1 || Math.abs(c.d - q.right) > 1) erros.push('pé: fora do fim da janela (' + [q.left - c.e, c.d - q.right, c.b - q.bottom].map(Math.round) + ')');
    for (const b of botoes) { const r = b.getBoundingClientRect(), n = em(r.left + r.width / 2, r.top + r.height / 2), t = (b.innerText || b.getAttribute('aria-label') || '').trim();
      if (r.top < 0 || r.bottom > innerHeight + 0.5) erros.push('à vista: ' + t + ' fora da tela'); else if (!n || !(b.contains(n) || n.contains(b))) erros.push('à vista: ' + t + ' embaixo de ' + (n ? n.className || n.tagName : 'nada')); } }
  if (getComputedStyle(p).backgroundColor === 'rgba(0, 0, 0, 0)') erros.push('pé: sem o fundo da janela');
  for (let n = p.nextElementSibling; n; n = n.nextElementSibling) if (visto(n) && n.getBoundingClientRect().height > 1 && getComputedStyle(n).position !== 'absolute' && getComputedStyle(n).position !== 'fixed') { erros.push('último: depois dos botões há ' + (n.className || n.tagName)); break; }
  let a = p.previousElementSibling; while (a && (!visto(a) || a.getBoundingClientRect().height < 1)) a = a.previousElementSibling;
  const vao = a && botoes.length ? Math.round(botoes[0].getBoundingClientRect().top - a.getBoundingClientRect().bottom) : null, alta = Math.max(0, ...[...getComputedStyle(p).boxShadow.matchAll(/0px -([\d.]+)px 0px 0px/g)].slice(0, 1).map((m) => +m[1]));
  if (a && p.getBoundingClientRect().top - alta < a.getBoundingClientRect().bottom - 0.5) erros.push('coberto: ' + (a.className || a.tagName) + ' por ' + Math.round(a.getBoundingClientRect().bottom - p.getBoundingClientRect().top + alta) + ' px'); rola.scrollTop = 0; await quadro();
  return { erros, vao, alto, sombra, em: a ? a.className || a.tagName : '' }; }"""


class Foot:
    def __init__(self, url, dialogs, *, dialog=".sheet", foot=".sheet-actions", is_ready="main", before=None, gap=(8, 22), loose=(), touched=(), screen_list=SCREEN_LIST, waits=450, context=None):
        self.url, self.dialogs, self.dialog, self.foot, self.is_ready, self.before, self.gap = url, dialogs, dialog, foot, is_ready, before, gap
        self.loose, self.screen_list, self.waits, self.context = [(re.compile(a), b) for a, b in loose], screen_list, waits, context or {}
        self.touched = touched  # as janelas em que o teste já mexeu depois de abrir: o cursor fica onde ele o deixou
        self.seen_items = {}

    def _errors(self, r):
        if r.get("sem"):
            return [r["sem"]]
        e = list(r["erros"])
        if r["vao"] is not None and not self.gap[0] <= r["vao"] <= self.gap[1]:
            e.append(f"vão: {r['vao']} px até os botões, depois de {r['em']}")
        if r["alto"] > 60 and r["sombra"][0] == r["sombra"][-1]:
            e.append("linha: a mesma sombra no começo e no fim da rolagem")
        return e

    def measure(self):
        errors, photos, gaps, read = [], os.environ.get("PE_FOTOS"), [re.compile(x) for x in screen_reader.known_gaps()], {}
        with sync_playwright() as p:
            b = p.chromium.launch()
            for width, height in (self.screen_list if not screen_reader.ONLY else self.screen_list[:1] + self.screen_list[-1:]):
                ctx = b.new_context(viewport={"width": width, "height": height}, has_touch=width < 700, is_mobile=width < 700, locale="pt-BR", **{"timezone_id": "America/Sao_Paulo", **self.context})
                pg = ctx.new_page()
                pg.goto(self.url, timeout=30000)
                pg.wait_for_selector(self.is_ready, timeout=30000)
                pg.set_default_timeout(9000)
                pg.wait_for_timeout(700)
                if self.before:
                    self.before(pg)
                for name, opens in self.dialogs:
                    try:
                        pg.evaluate(opens) if isinstance(opens, str) else opens(pg)
                        pg.wait_for_timeout(self.waits)
                        r = {"erros": [], "vao": 18, "alto": 99, "sombra": "ab"} if screen_reader.ONLY else pg.evaluate(MEASURE_JS, [self.dialog, self.foot])  # só o leitor: nada do pé
                        for kind, element, text in screen_reader.check(pg, self.dialog, tab=width > 1000, where=name, fresh=name not in self.touched) if width != 320 else screen_reader.cursor(pg, self.dialog, name):
                            if not any(q.search(f"{kind}: {element} «{text}»") for q in gaps):
                                read.setdefault(f"{kind}: {element} «{text}»", []).append(f"{name} {width}")
                    except Exception as e:  # noqa: BLE001
                        r = {"sem": "não abri: " + str(e).splitlines()[0][:160]}
                    for w in [width] if not screen_reader.ONLY else [w for w, _ in self.screen_list]:
                        self.seen_items[(name, w)] = r
                    if photos:
                        pg.screenshot(path=os.path.join(photos, re.sub(r"\W+", "-", name) + f"-{width}.png"))
                    for x in self._errors(r):
                        t = f"{name} ({width} px): {x}"
                        if not any(q.search(t) for q, _ in self.loose) and t not in errors:
                            errors.append(t)
                ctx.close()
            b.close()
        return errors + [f"Leitor de tela | {x} | {', '.join(where)}" for x, where in read.items()]


if __name__ == "__main__":
    print(json.dumps({"telas": SCREEN_LIST}))


NOTICE = """async ([tag, opens]) => { const el = document.querySelector(tag), box = (e) => e.getBoundingClientRect(), wait = (ms) => new Promise((ok) => setTimeout(ok, ms));
  await (0, eval)(`(${opens})`)(); await wait(450);
  el._showToast("O arquivo passa de 500 MB, o máximo para importar. Copie o .zip para a pasta share do Home Assistant e use Ver backups.", { label: "Desfazer", run() {} });
  await el.updateComplete; await wait(400);
  const a = box(el.renderRoot.querySelector(".toast")), foot = [...el.renderRoot.querySelectorAll(".sheet > .sheet-actions button")].map(box);
  return { botoes: foot.length, cobre: foot.some((b) => a.top < b.bottom && a.bottom > b.top && a.left < b.right && a.right > b.left), fora: a.top < 0 || a.bottom > innerHeight || a.left < 0 || a.right > innerWidth }; }"""


def long_notice(url, tag, opens):
    """Nos três em Lit, o aviso comprido e com botão, no computador de tela baixa: aparece inteiro e não cobre os botões do pé. opens: a janela comprida."""
    errors = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, h in ((1000, 600), (1280, 720)):
            page = b.new_page(viewport={"width": w, "height": h})
            page.goto(url)
            page.wait_for_selector(f"{tag} .page-title")
            page.wait_for_timeout(700)
            m = page.evaluate(NOTICE, [tag, opens])
            if not m["botoes"] or m["cobre"] or m["fora"]:
                errors.append(f"{w}x{h}: o aviso comprido cobre os botões ou sai da tela ({m})")
            page.close()
        b.close()
    return errors
