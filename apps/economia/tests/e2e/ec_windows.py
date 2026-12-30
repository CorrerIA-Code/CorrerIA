# O acabamento das janelas: em todas, o título com a letra das janelas e o ícone em 32 px, 18 px dos quatro lados (iam de 4 a 28 px, conforme a
# janela), as escolhas sem espaço vazio no fim da linha e todo texto com contraste de 4,5 ou mais; a pergunta «Salvar as mudanças?» igual às outras
# janelas; os vãos da faixa Sem preços e das Oportunidades. Cada janela é aberta pela função dela (o inside.py). Tudo inventado; nada sai para a
# internet.
import asyncio
import datetime
import json

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, category, check, page, summary
from inside import on_the_inside

ALL_LISTS = [{"id": "semana", "nome": "Compra semanal"}, {"id": "mes", "nome": "Compra mensal"}, {"id": "festa", "nome": "Farmácia da Ana e do Beto"}]
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias"], "opcoes": {"listas": True}, "listas": ALL_LISTS,
       "lista": [{"produto": "Pinho Sol", "listas": ["semana"]}, {"produto": "Café Sol 500 g", "listas": ["semana"]}],
       "reposicao": [{"id": "r1", "nome": "Filtro de água", "dias": 180, "ultima": "2026-01-10"}]}
OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [category("mercados", [("merc-mercado-sol", "Mercado Sol", 1.0), ("merc-atacado-norte", "Atacado Norte", 2.0)]),
                                                                                  category("farmacias", [("farm-farmacia-azul", "Farmácia Azul", 1.0)])], "lista": [
    {"produto": "Pinho Sol", "precos": {"merc-mercado-sol": 21.9, "merc-atacado-norte": 19.9}, "base": {"quantidade": 1, "unidade": "L"},
     "tamanhos": [{"rede": "merc-atacado-norte", "embalagem": "Galão 5 L", "quantidade": 5, "preco": 69.9}]},
    {"produto": "Café Sol 500 g", "precos": {"merc-mercado-sol": 18.9, "merc-atacado-norte": 15.9}}]}
YESTERDAY = (datetime.datetime.now() - datetime.timedelta(days=1)).isoformat(timespec="seconds")
LINK = "https://exemplo.test/"


def row(key, name, price, contra, **more):
    return {"chave": key, "nome": name, "marca": "", "preco": price, "loja": "Mercado Sol", "lojas": 2, "quantidade": 1, "unidade": "L", "por_unidade": price, "contra": contra, **more}


def company(reputation, note, resolve, complaints):
    return {"nome": "Loja Lume Online", "link": LINK, "site": "lojalume.com.br", "reputacao": reputation, "nota": note, "resolve": resolve, "reclamacoes": complaints}


DATA = {
    "AV": {"produto": "Café Sol 500 g", "estado": "pronto", "em": YESTERDAY, "media": 4.6, "total": 1560, "fontes": [{"site": "Loja Um", "nota": 4.7, "avaliacoes": 1250, "link": LINK}, {"site": "Loja Dois", "nota": 4.4, "avaliacoes": 310, "link": LINK}],
           "veredito": {"comparado": "", "texto": "Vale a pena.", "link": LINK}, "pros": [{"texto": "Rende bem", "link": LINK}], "contras": [{"texto": "A embalagem rasga", "link": LINK}], "alertas": [{"texto": "Pacote aberto", "link": LINK}]},
    "AVB": {"produto": "Café", "estado": "buscando"}, "AVN": {"produto": "Café", "estado": "pronto", "em": YESTERDAY, "nada": True},
    "MK": {"produto": "Leite", "estado": "pronto", "em": YESTERDAY, "gostos": {"amados": [], "odiados": [], "ligados": True}, "linhas": [
        row("a", "Leite Vaca Feliz 1 L", 4.59, 2, amado={"tipo": "produto", "nome": "Leite Vaca Feliz 1 L"}), row("b", "Leite Serra Azul 1 L", 4.49, 0), row("c", "Leite Campo Verde 1 L", 5.29, 18, odiado={"tipo": "marca", "nome": "Campo Verde"})]},
    "MKN": {"produto": "Leite", "estado": "pronto", "em": YESTERDAY, "linhas": [], "lojas": ["Mercado Sol"], "gostos": {"amados": [], "odiados": [], "ligados": True}}}
DIALOGS = [
    ("Avaliação", "ECO_T.openDialog('Avaliação', 'h-lista', ECO_T.htmlReview({produto: AV.produto, dado: AV}), null, true)"),
    ("Avaliação procurando", "ECO_T.openDialog('Avaliação', 'h-lista', ECO_T.htmlReview({produto: 'Café', atual: 'Café Lua', dado: AVB}), null, true)"),
    ("Avaliação sem nada", "ECO_T.openDialog('Avaliação', 'h-lista', ECO_T.htmlReview({produto: 'Café', dado: AVN}), null, true)"),
    ("Escolher a marca", "ECO_T.openMarks('Leite', MK)"),
    ("Escolher a marca sem nada", "ECO_T.openMarks('Leite', MKN)"),
    ("Novo item", "ECO_T.openItemDialog()"),
    ("Nova reposição", "ECO_T.openRepeat()"),
    ("um item da Reposição", "ECO_T.openRepeatDays(ECO_T.state.reposicao[0].id)"),
    ("Nova loja", "ECO_T.openStore()"),
    ("Encarte", "ECO_T.openEnc()"),
    ("Ordem dos cartões", "ECO_T.openOrder('graficos')"),
    ("Ordem dos cartões do Relatório", "ECO_T.openOrder('relatorio')"),
    ("Desconto fixo", "ECO_T.openDiscount(Object.keys(ECO_T.G)[0])"),
    ("Falar", "(ECO_T.iaOn = () => true, ECO_T.VOICE_ST = {pronta: true}, ECO_T.openSpeech())"),
    ("Versões anteriores", "ECO_T.openDialog('Versões anteriores', 'h-ver', ECO_T.htmlVersions({t: 'Sem cópias.'}))"),
    ("Backups", "ECO_T.openDialog('Backups', 'h-bk', ECO_T.htmlBackups({t: 'Sem backups.'}))"),
    ("Nova lista", "document.querySelector('#lists-bar [data-lnova]').click()"),
    ("Mover itens", "document.querySelector('#lists-extra [data-lmover]').click()"),
    ("Alterar", "(document.querySelector('#selBtn').click(), document.querySelector('#sel-all').click(), ECO_T.openAlt())"),
    # A loja da internet, com a nota do Reclame Aqui, a que não resolve nada, a que não achou e com erro
    *[(f"Loja da internet, {n}", f"ECO_T.openDialog('Loja Lume', 'h-lojas', ECO_T.htmlComplain(loja({json.dumps(d, ensure_ascii=False)})))") for n, d in (
        ("com a nota", {"em": YESTERDAY, "empresa": company("Ótima", 8.4, 90.2, 1234)}), ("não recomendada", {"em": YESTERDAY, "empresa": company("Não recomendada", 0, 0, 37)}),
        ("sem achar", {"em": YESTERDAY, "empresa": None}), ("com erro", {"msg": "O SerpApi não respondeu. Tente de novo."}))],
]
# o alto (da linha do título ao primeiro texto, campo ou caixa), o pé, o título, a sobra no fim da última linha de escolhas e os
# textos com pouco contraste (a opacidade de quem está em volta conta)
MEASURE_JS = """() => {
  const c = document.getElementById('window-body'), jn = document.querySelector('#window .window'), cab = jn.querySelector('.window-header').getBoundingClientRect();
  const vis = (e) => { const s = getComputedStyle(e); return e.getClientRects().length && s.visibility !== 'hidden' && +s.opacity > .01; };
  const caixa = (e) => { const s = getComputedStyle(e); return /^(INPUT|SELECT|TEXTAREA|BUTTON|IMG)$/.test(e.tagName) || parseFloat(s.borderTopWidth) > 0; };
  let alto = 1e9; for (const e of c.querySelectorAll('*')) { if (!vis(e) || e.closest('svg')) continue; const t = [...e.childNodes].some((x) => x.nodeType === 3 && x.nodeValue.trim()); if (!t && !caixa(e)) continue; alto = Math.min(alto, e.getBoundingClientRect().top - cab.bottom); }
  c.scrollTop = 1e6; const fundo = Math.max(...[...c.querySelectorAll('*')].filter((e) => vis(e) && !e.closest('svg') && caixa(e) || e.tagName === 'P' && vis(e)).map((e) => e.getBoundingClientRect().bottom)); const pe = jn.getBoundingClientRect().bottom - fundo; c.scrollTop = 0;
  const h = jn.querySelector('.window-header h2'), hs = getComputedStyle(h), ic = jn.querySelector('.window-header .h-ic').getBoundingClientRect();
  const sobra = [...c.querySelectorAll('.choices')].filter(vis).map((g) => { const bs = [...g.children].filter(vis); return bs.length ? Math.round(g.getBoundingClientRect().right - bs[bs.length - 1].getBoundingClientRect().right) : 0; });
  const cv = document.createElement('canvas').getContext('2d', {willReadFrequently: true}); cv.canvas.width = cv.canvas.height = 1;
  const rgba = (s) => { cv.clearRect(0, 0, 1, 1); cv.fillStyle = s; cv.fillRect(0, 0, 1, 1); const d = cv.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
  const mix = (a, b) => [0, 1, 2].map((i) => a[i] * a[3] + b[i] * (1 - a[3])).concat(1), lum = (k) => { const f = (v) => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }; return .2126 * f(k[0]) + .7152 * f(k[1]) + .0722 * f(k[2]); };
  const fracos = []; const w = document.createTreeWalker(jn, NodeFilter.SHOW_TEXT); let n;
  while ((n = w.nextNode())) { const e = n.parentElement, t = n.nodeValue.trim(); if (!t || !vis(e) || e.closest('[disabled]')) continue; let op = 1, cheio = false; const fs = [];
    for (let x = e; x; x = x.parentElement) { const s = getComputedStyle(x); if (!cheio) { const b = rgba(s.backgroundColor); if (b[3] > 0) fs.push(b); cheio = b[3] >= 1; } op *= +s.opacity; }
    let bg = [255, 255, 255, 1]; for (const b of fs.reverse()) bg = mix(b, bg); const cs = getComputedStyle(e), k = rgba(cs.color); k[3] *= op; const a = lum(mix(k, bg)), b = lum(bg), r = (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
    if (r < (parseFloat(cs.fontSize) >= 20 ? 3 : 4.5)) fracos.push(t.slice(0, 24) + ' ' + r.toFixed(1)); }
  return {alto: Math.round(alto), pe: Math.round(pe), titulo: [hs.fontSize, hs.fontWeight, hs.fontFamily.includes('Condensed')], ic: Math.round(ic.width), sobra, fracos}; }"""
LEAVE = """() => { const h = document.getElementById('sairTit'), s = getComputedStyle(h); return [document.getElementById('leave-window').hidden, s.fontSize, s.fontWeight, s.fontFamily.includes('Condensed'), Math.round(h.querySelector('.h-ic').getBoundingClientRect().width), document.querySelector('.leave-box p').textContent]; }"""
GAPS = """() => { const R = (s) => document.querySelector(s).getBoundingClientRect(), f = R('#no-prices > *'); return [Math.round(f.top - R('#cats').bottom), Math.round(R('#v-ofertas .of-grid').top - f.bottom)]; }"""


async def main():
    with App(CFG, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            for width, dark_tone in ((390, False), (320, True), (1000, True), (1280, False)):
                tag = f"[{width} {'escuro' if dark_tone else 'claro'}]"
                b, pg = await page(p, width, 900, dark_tone=dark_tone, tap=width < 1000, without_csp=True, args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"], permissions=["microphone"])
                await on_the_inside(pg, app.url)
                await pg.wait_for_timeout(900)
                await pg.evaluate("(d) => { Object.assign(window, d); window.loja = (r) => ({produto: 'Café Sol 500 g', p: {preco: 15.9, carrinho: true, fonte: 'https://exemplo.test/'}, dado: r}); }", DATA)
                for name, js in DIALOGS:
                    await pg.evaluate("() => { " + js + "; }")
                    await pg.wait_for_timeout(250)
                    if name == "Falar":
                        await pg.wait_for_timeout(500)
                        d = await pg.evaluate("[...document.querySelectorAll('#speech-ready path')].map((x) => x.getAttribute('d')).join()")
                        check(d == "M20 6 9 17l-5-5", f"{tag} Falar: o Pronto com o ícone de certo ({d})")
                    m = await pg.evaluate(MEASURE_JS)
                    check(17 <= m["alto"] <= 20 and 17 <= m["pe"] <= 19, f"{tag} {name}: 18 px em cima e embaixo ({m['alto']} e {m['pe']})")
                    check(m["titulo"] == ["22px", "600", True] and m["ic"] == 32, f"{tag} {name}: o título das janelas ({m['titulo']}, ícone {m['ic']})")
                    check(all(x <= 2 for x in m["sobra"]), f"{tag} {name}: as escolhas até a borda ({m['sobra']})")
                    check(not m["fracos"], f"{tag} {name}: todo texto dá para ler ({m['fracos']})")
                    if width in (390, 1280) and name in ("Avaliação", "Escolher a marca", "Alterar"):
                        await pg.screenshot(path=SHOTS + f"/ecjan-{name.split()[0]}-{width}.png")
                    await pg.evaluate("() => { if (ECO_T.DLG) ECO_T.DLG.foto = null; ECO_T.closeDialog(); }")
                    await pg.wait_for_timeout(200)
                # a pergunta ao sair, com a letra das janelas
                await pg.evaluate("document.getElementById('leave-window').hidden = false")
                s = await pg.evaluate(LEAVE)
                check(s == [False, "22px", "600", True, 32, "Você mudou e não salvou."], f"{tag} Salvar as mudanças?: igual às outras janelas ({s})")
                await pg.evaluate("document.getElementById('leave-window').hidden = true")
                # as Oportunidades no recuo dos outros cartões; a faixa Sem preços a 18 px das abas e do Resumo
                x = await pg.evaluate("""() => ['.opps', '#listasWrap'].map((s) => { const c = document.querySelector(s), h = c.querySelector('h2 .h-ic'); return Math.round(h.getBoundingClientRect().left - c.getBoundingClientRect().left); })""")
                check(x == [19, 19], f"{tag} Agora: o título das Oportunidades no lugar do das Listas ({x})")
                await pg.evaluate("() => { ECO_T.noPrices = () => [{rede: Object.keys(ECO_T.G)[0]}]; ECO_T.renderScreenOffers(); }")
                await pg.click('[data-lado="ofertas"]' if width >= 1000 else '.tabbar [data-view="ofertas"]')
                await pg.wait_for_timeout(400)
                v = await pg.evaluate(GAPS)
                check(v == [18, 18], f"{tag} Ofertas: a faixa Sem preços a 18 px das abas e do Resumo ({v})")
                check(not pg.errors, f"{tag} sem erro na página ({pg.errors[:2]})")
                await b.close()
    summary()


asyncio.run(main())
