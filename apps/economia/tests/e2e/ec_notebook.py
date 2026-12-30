# EconomIA: o notebook estreito, de 1000 a 1199 px, em que as Configurações já vão em duas colunas e os cartões ficam com uns 280 px por dentro: o
# alto da tela numa linha só (o Adicionar caía sozinho para a segunda), o título na altura dos botões sem o Olá, a chave no fim da linha (caía para
# baixo do texto), o Verificar de novo dentro da caixa dele, os dias e as Restrições sem o nome partido nem colado na borda. E, a 1280 px, o Alterar
# sem partir a palavra («Automá-tico»).
import asyncio
import json

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, FakeHA, category, check, page, summary

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [category("mercados", [("merc-azul", "Mercado Azul", 0.8)])],
           "lista": [{"produto": "Arroz", "precos": {"merc-azul": 20}}]}
PEOPLE_LIST = {"pessoas": [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True}, {"id": "person.beto", "nome": "Beto", "celular": True, "eu": False}]}

TOP = """() => { const c = document.querySelector('.top-acts'), v = [...c.children].filter((e) => e.getClientRects().length).map((e) => e.getBoundingClientRect()),
    h = document.querySelector('#screenTitle').getBoundingClientRect(), meio = (r) => r.top + r.height / 2;
  return {botoes: v.length, linhas: new Set(v.map((r) => Math.round(meio(r)))).size, desvio: Math.round(Math.abs(meio(h) - meio(v[0]))), nomes: [...c.querySelectorAll('.top-lbl')].filter((e) => e.getClientRects().length).map((e) => e.textContent)}; }"""
# as chaves que caíram para baixo do texto e as palavras partidas ou coladas na borda dos botões de escolha
KEYS = """() => [...document.querySelectorAll('.set-row')].filter((l) => l.getClientRects().length && l.querySelector(':scope > .switch')).map((l) => {
  const t = l.firstElementChild.getBoundingClientRect(), s = l.querySelector(':scope > .switch').getBoundingClientRect();
  return [l.querySelector('label').textContent, s.left >= t.right - 1 && s.top < t.bottom && s.bottom > t.top, Math.round(t.width)]; })"""
NAMES = """(raiz) => { const ruins = []; document.querySelectorAll(raiz).forEach((b) => { if (!b.getClientRects().length) return; const t = b.querySelector('span'), r = b.getBoundingClientRect();
    const g = document.createRange(); g.selectNodeContents(b); const c = g.getBoundingClientRect(); if (c.left - r.left < 5 || r.right - c.right < 5) ruins.push('colado: ' + t.textContent);
    const re = /[\\p{L}\\p{N}]{3,}/gu, n = [...t.childNodes].find((x) => x.nodeType === 3); let m; while ((m = re.exec(n.data))) { const p = document.createRange(); p.setStart(n, m.index); p.setEnd(n, m.index + m[0].length);
      const l = p.getClientRects(); if (l.length > 1 && l[l.length - 1].top - l[0].top > 4) ruins.push('partido: ' + t.textContent); } }); return ruins; }"""


async def go_to(pg, tab):
    await pg.click('#sidebar [data-lado="mais"]')
    await pg.click("#menu-config")
    await pg.click("#tab-" + tab)
    await pg.wait_for_timeout(400)


async def main():
    ha = FakeHA()
    ha.task_ai("ai_task.busca", "Busca")
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias", "petshops"], "usar_ia": True, "lojas_cada": 15, "lojas_aviso": True, "lojas_para": ["person.ana"],
           "lista": [{"produto": "Arroz"}, {"produto": "Feijão"}], "listas": [{"id": "semanal", "nome": "Compra semanal"}], "opcoes": {"listas": True}}
    with App(cfg, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS), ha=ha) as app:
        async with async_playwright() as p:
            for w in (1000, 1100, 1199):
                b, pg = await page(p, width=w, height=900, dark_tone=False, tap=False)
                await pg.route("**/api/avisos/pessoas", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(PEOPLE_LIST)))
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                await pg.evaluate("document.querySelectorAll('.top-acts [hidden]').forEach((e) => { if (e.closest('.mic-top') === e) e.hidden = false; })")  # o Falar também à vista
                for side in ("lista", "roteiro", "ofertas", "reposicao", "graficos"):
                    await pg.click(f'#sidebar [data-lado="{side}"]')
                    await pg.wait_for_timeout(200)
                    t = await pg.evaluate(TOP)
                    check(t["botoes"] == 4 and t["linhas"] == 1, f"{w} {side}: os quatro botões do alto numa linha só ({t})")
                    if side not in ("reposicao", "graficos"):  # nelas, o ‹ Mais fica em cima do título
                        check(t["desvio"] <= 3, f"{w} {side}: o título na altura dos botões ({t['desvio']} px)")
                    check("Buscar ofertas" in t["nomes"], f"{w} {side}: o Buscar ofertas com o nome ({t['nomes']})")
                await go_to(pg, "opcoes")
                await pg.wait_for_timeout(400)
                ch = await pg.evaluate(KEYS)
                check(len(ch) >= 5 and all(x[1] for x in ch), f"{w}: nas Opções, cada chave à direita do texto ({[x for x in ch if not x[1]]})")
                check(all(x[2] > 110 for x in ch), f"{w}: e o texto com a largura que sobra ({min(x[2] for x in ch)} px)")
                bad = await pg.evaluate(NAMES, ".op-field .picks > .pick, #option-fuel .pick")
                check(bad == [], f"{w}: os dias e os combustíveis inteiros, sem encostar na borda ({bad})")
                cols = await pg.evaluate("new Set([...document.querySelectorAll('#option-stores-every .pick')].map((x) => Math.round(x.getBoundingClientRect().top))).size")
                check(cols in (1, 3), f"{w}: os prazos numa linha ou dois a dois, com o Outro na última ({cols} linhas)")
                await pg.screenshot(path=f"{SHOTS}/ecnote-opcoes-{w}.png")
                await go_to(pg, "integracoes")
                ch = await pg.evaluate(KEYS)
                check(ch and all(x[1] for x in ch), f"{w}: nas Integrações também ({[x for x in ch if not x[1]]})")
                outside = await pg.evaluate("""() => [...document.querySelectorAll('#mp-integracoes .row-form > *')].filter((e) => e.getClientRects().length).filter((e) => { const r = e.getBoundingClientRect(), c = e.closest('.sub-box, .panel').getBoundingClientRect();
                    return r.left < c.left + 10 || r.right > c.right - 10; }).map((e) => e.textContent.trim())""")
                check(outside == [], f"{w}: os botões dentro da caixa deles ({outside})")
                await go_to(pg, "casa")
                bad = await pg.evaluate(NAMES, "#household-restriction .pick, #household-int .pick, #household-never .pick, #catsCfg .pick")
                check(bad == [], f"{w}: na Casa, as escolhas inteiras ({bad})")
                gap = await pg.evaluate("(() => { const c = document.querySelectorAll('#mp-casa .cols > .col'); return Math.round(c[1].getBoundingClientRect().left - c[0].getBoundingClientRect().right); })()")
                check(gap == 18, f"{w}: 18 px entre as duas colunas da Casa ({gap})")
                check(await pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{w}: nada passa da largura")
                check(not pg.errors, f"{w}: sem erros na página {pg.errors}")
                await b.close()
            # ----- o Alterar, a 1280 px e no celular -----
            for w, h in ((1280, 900), (390, 844)):
                b, pg = await page(p, width=w, height=h, dark_tone=False, tap=w < 1000)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1000)
                await pg.click("#selBtn")
                await pg.click("#sel-all")
                await pg.click("#sel-edit")
                await pg.wait_for_timeout(400)
                bad = await pg.evaluate(NAMES, ".sel-alt .seg.choices > button")
                n = await pg.locator(".sel-alt .seg.choices > button").count()
                check(n >= 6 and bad == [], f"{w}: no Alterar, nenhum nome partido nem colado na borda ({n}, {bad})")
                await b.close()


asyncio.run(main())
summary()