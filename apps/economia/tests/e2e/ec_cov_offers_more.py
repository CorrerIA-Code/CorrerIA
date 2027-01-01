# A cobertura da tela: os caminhos da tela Ofertas que o ec_offers e o ec_cob_ofertas não passam: o Destaque com um filtro e uma busca, as ofertas
# vazias (a busca sem nada, todas escondidas, nenhuma), o menu de uma oferta (abrir, fechar, Nunca com uma palavra, o perfil, o Vale a pena de uma
# que sumiu, esconder, Nunca uma etiqueta e o Mostrar de cada uma), o Procurar nas outras lojas (sem CEP, com uma busca rodando, recusado, já
# rodando, sem conexão) e os cupons (o seu, o vencido, o Copiar sem a área de transferência). Pelo window.ECO_T (inside.py); lojas, ofertas e
# cupons inventados.
import asyncio
from datetime import datetime, timedelta, timezone

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, page, summary
from inside import on_the_inside

TODAY = (datetime.now(timezone.utc) - timedelta(hours=3)).date()
D = lambda n: (TODAY + timedelta(days=n)).isoformat()  # noqa: E731

OF = [{"rede": "merc-azul", "produto": "Café de Exemplo · 500 g", "preco_oferta": 12, "preco_normal": 16, "tags": ["cafe"]},
      {"rede": "merc-verde", "produto": "Biscoito de Exemplo", "preco_oferta": 4, "preco_normal": 5, "tags": ["doces"]},
      {"rede": "merc-verde", "produto": "Sabão de Exemplo", "preco_oferta": 9, "tags": ["limpeza"]}]
COUPONS = [{"rede": "merc-azul", "codigo": "EXEMPLO10", "beneficio": "R$ 10 de desconto", "condicao": "Acima de R$ 100", "status": "confirmado", "valor": 10, "valido_ate": D(5)},
       {"rede": "merc-verde", "codigo": "VERDE5", "beneficio": "Desconto de 5%", "condicao": "Em tudo", "status": "confirmado", "valor": 5, "valido_ate": D(-2)}]
OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("merc-azul", "Mercado Azul", 0.8), ("merc-verde", "Mercado Verde", 1.5), ("merc-cinza", "Mercado Cinza", 2.0)], OF, COUPONS)], "lista": []}
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "usar_ia": True, "ia": {"entidade": "ai_task.exemplo"}, "lista": [{"produto": "Arroz de Exemplo"}],
       "cupons_meus": [{"rede": "merc-azul", "beneficio": "Frete grátis de exemplo", "produto": "Arroz", "valido_ate": D(3)},
                       {"rede": "merc-azul", "beneficio": "Brinde de exemplo", "valido_ate": D(-1)}]}

# toca no botão de ação de uma oferta (no #deals ou no #deals-inactive) e devolve o aviso
ACTION = """() => { window.acao = async (attrs, raiz = 'deals', ms = 120) => {
  const t = document.getElementById('toast'); await quieto(); t.hidden = true; t.textContent = '';
  const b = document.createElement('button'); b.type = 'button'; Object.entries(attrs).forEach(([k, v]) => b.setAttribute(k, v));
  document.getElementById(raiz).appendChild(b); b.click(); await dorme(ms); await quieto(); return t.hidden ? '' : t.textContent.trim(); };
  window.vazio = () => (document.querySelector('#deals .empty, #deals .search-nothing p') || {}).textContent || '';
  return true; }"""

# o fetch do api/comparar troca pelo pedido: {ok, j} ou 'cai'
COMPARES = """async (resp) => { const f0 = window.fetch, t = document.getElementById('toast'); await quieto();
  window.fetch = (u, o) => { if (String(u).indexOf('api/comparar') < 0) return f0(u, o);
    if (resp === 'cai') return Promise.reject(new TypeError('Failed to fetch'));
    return Promise.resolve({ok: resp.ok, json: () => Promise.resolve(resp.j)}); };
  t.hidden = true; t.textContent = '';
  try { ECO_T.compare('merc-azul|Café de Exemplo · 500 g'); await dorme(150); } finally { window.fetch = f0; }
  const c = ECO_T.COMPARING['merc-azul|Café de Exemplo · 500 g'] || null; ECO_T.COMPARING = {};
  return [t.hidden ? '' : t.textContent.trim(), c]; }"""


async def main():
    with App(CFG, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p, without_csp=True)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            await on_the_inside(pg, app.url)
            await pg.evaluate(ACTION)
            await pg.evaluate("() => { ECO_T.ui.aba = 'mercados'; ECO_T.goTo('ofertas'); }")

            # -- o resumo: o cupom em reais; o Destaque com um filtro e uma busca
            r = await pg.evaluate("""async () => { const T = ECO_T; T.renderScreenOffers();
              const s = document.getElementById('sum-coupon-s').textContent;
              T.filterSel = 'merc-verde'; T.OF_SEARCH = 'bisc'; document.getElementById('of-search').value = 'bisc'; T.renderDeals();
              document.getElementById('factTop').click(); await dorme(50);
              return [s, T.filterSel, T.OF_SEARCH, document.getElementById('of-search').value]; }""")
            check(r[0].startswith("Mercado Azul · R$ 10 de desconto · vence em") and r[1:] == ["todas", "", ""], f"o resumo e o Destaque ({r})")
            await pg.evaluate("""() => { const T = ECO_T, t0 = T.TOP_ID; T.TOP_ID = null; document.getElementById('factTop').click(); T.TOP_ID = 'nao-existe';
              document.getElementById('factTop').click(); T.TOP_ID = t0; return true; }""")

            # -- as ofertas vazias
            r = await pg.evaluate("""async () => { const T = ECO_T, b = document.getElementById('of-search'), r = [];
              b.value = 'nada disso'; b.dispatchEvent(new Event('input', {bubbles: true})); await dorme(30); r.push(vazio());
              b.value = ''; b.dispatchEvent(new Event('input', {bubbles: true}));
              T.G['merc-cinza'].nota = 'O Mercado Cinza não tem ofertas de exemplo.'; T.filterSel = 'merc-cinza'; T.renderDeals(); r.push(vazio());
              T.filterSel = 'todas'; const oc = T.state.ocultas; T.state.ocultas = T.CAT.ofertas.map(T.idOf); T.renderDeals(); r.push(vazio());
              T.state.ocultas = oc; const of = T.CAT.ofertas; T.CAT.ofertas = []; T.renderDeals(); r.push(vazio()); T.CAT.ofertas = of;
              T.renderScreenOffers(); const f = document.getElementById('filters'); f.querySelectorAll('.pick')[1].click(); const um = T.filterSel; f.click(); f.querySelector('.pick').click(); r.push([um !== 'todas', T.filterSel]);
              return r; }""")
            check(r[0] == "Nada com esse nome. Tente outra palavra." and r[1] == "O Mercado Cinza não tem ofertas de exemplo.", f"a busca sem nada; a loja sem ofertas ({r[:2]})")
            check(r[2] == "Todas as ofertas daqui foram escondidas pelo seu perfil." and r[3] == "Nenhuma oferta nas lojas que você acompanha. Toque em Buscar ofertas.", f"escondidas; nenhuma ({r[2:4]})")
            check(r[4] == [True, "todas"], f"um toque filtra a loja, e o Todas volta ({r[4]})")

            # -- a vencida ontem sai da lista, do Destaque e das Escondidas; a que vale até hoje fica
            r = await pg.evaluate("""(ds) => { const T = ECO_T, of = T.CAT.ofertas, r = () => document.querySelector('#deals-inactive').textContent;
              const o = (nome, d) => ({rede: 'merc-azul', produto: nome, preco_oferta: 5, preco_normal: 50, valido_ate: d});
              T.CAT.ofertas = of.concat([o('Queijo Vencido', ds[0]), o('Queijo de Hoje', ds[1])]); T.filterSel = 'todas'; T.renderScreenOffers();
              const a = [...document.querySelectorAll('#deals .d-prod')].map((e) => e.textContent.trim()), topo = document.getElementById('sumTopS').textContent;
              const oc = T.state.ocultas; T.state.ocultas = ['merc-azul|Queijo Vencido']; T.renderDeals(); const esc = r();
              T.state.ocultas = oc; T.CAT.ofertas = of; T.renderScreenOffers(); return [a, topo, esc]; }""", [D(-1), D(0)])
            check("Queijo de Hoje" in r[0] and "Queijo Vencido" not in r[0] and len(r[0]) == len(OF) + 1, f"a vencida sai da lista ({r[0]})")
            check(r[1].startswith("Queijo de Hoje") and "Vencido" not in r[2], f"e do Destaque e das Escondidas ({r[1:]})")

            # -- o menu de uma oferta
            r = await pg.evaluate("""async () => { const T = ECO_T, id = 'merc-azul|Café de Exemplo · 500 g', r = [];
              await acao({'data-act': 'menu', 'data-id': id}); r.push(T.openMenu === id);
              await acao({'data-act': 'menu', 'data-id': id}); r.push(T.openMenu);
              await acao({'data-act': 'menu', 'data-id': id}); await acao({'data-act': 'fechar'}); r.push(T.openMenu);
              await acao({'data-act': 'menu', 'data-id': id}); await acao({'data-act': 'termo', 'data-id': id}); r.push(!!document.getElementById('term-in'));
              const f = document.querySelector('#deals .term-form');
              document.getElementById('term-in').value = ' '; f.requestSubmit(); await dorme(80); await quieto(); r.push(document.getElementById('toast').textContent);
              document.getElementById('term-in').value = 'Café'; f.requestSubmit(); await dorme(80); await quieto(); r.push(document.getElementById('toast').textContent, T.state.perfil.nunca_produtos.slice());
              r.push(await acao({'data-act': 'mostrar', 'data-termo': 'café'}, 'deals-inactive'), T.state.perfil.nunca_produtos.length);
              const o = document.createElement('form'); o.className = 'other'; document.getElementById('deals').appendChild(o); o.addEventListener('submit', (e) => e.preventDefault()); o.requestSubmit();
              r.push(await acao({'data-act': 'avaliar', 'data-id': 'nao-existe'}));
              r.push(await acao({'data-act': 'esconder', 'data-id': id}), T.state.ocultas.indexOf(id) >= 0);
              r.push(await acao({'data-act': 'mostrar', 'data-id': id}, 'deals-inactive'), T.state.ocultas.indexOf(id) >= 0);
              r.push(await acao({'data-act': 'nunca', 'data-tag': 'doces'}), T.state.perfil.nunca.indexOf('doces') >= 0);
              await acao({'data-act': 'nunca', 'data-tag': 'doces'}); r.push(T.state.perfil.nunca.filter((x) => x === 'doces').length);
              r.push(await acao({'data-act': 'mostrar', 'data-tag': 'doces'}, 'deals-inactive'), T.state.perfil.nunca.indexOf('doces'));
              await acao({'data-act': 'perfil'}); r.push(T.ui.view + '/' + T.ui.maisTela + '/' + T.ui.maisAba);
              T.goTo('ofertas'); return r; }""")
            check(r[:4] == [True, None, None, True], f"abrir, fechar e o Nunca com uma palavra ({r[:4]})")
            check(r[4] == "Escreva uma palavra do produto." and r[5] == "Você não vai mais ver ofertas com “Café”" and r[6] == ["Café"], f"o Nunca com uma palavra ({r[4:7]})")
            check(r[7] == "Volta a aparecer" and r[8] == 0 and r[9] == "", f"mostrar a palavra de novo; o Vale a pena de uma que sumiu ({r[7:10]})")
            check(r[10:14] == ["Oferta escondida", True, "Volta a aparecer", False], f"esconder e mostrar ({r[10:14]})")
            check(r[14].startswith("Você não vai mais ver") and r[15] is True and r[16] == 1 and r[17] == "Volta a aparecer" and r[18] == -1, f"Nunca a etiqueta ({r[14:19]})")
            check(r[19] == "mais/config/casa", f"o perfil: Configurações › Casa ({r[19]})")

            # -- Procurar nas outras lojas
            r = await pg.evaluate("""async () => { const T = ECO_T, t = document.getElementById('toast'), r = [], cep = T.state.cep;
              T.state.cep = ''; t.hidden = true; T.compare('x'); r.push(t.textContent, T.ui.maisTela); T.state.cep = cep; T.goTo('ofertas');
              T.COMPARING = {x: 'fila'}; t.hidden = true; T.compare('x'); r.push(t.textContent); T.COMPARING = {}; return r; }""")
            # A oferta que já está na fila só diz o andamento (antes: «Já tem uma busca rodando»)
            check(r == ["Salve o CEP antes de buscar.", "config", "Na fila: começa quando a busca de agora terminar."], f"sem CEP; a oferta já na fila ({r})")
            c = await pg.evaluate(COMPARES, {"ok": False, "j": {"erro": "Recusada de exemplo."}})
            check(c == ["Recusada de exemplo.", None], f"o Procurar recusado ({c})")
            c = await pg.evaluate(COMPARES, {"ok": False, "j": {}})
            check(c == ["Não consegui começar a busca. Tente de novo.", None], f"o Procurar recusado sem o porquê ({c})")
            c = await pg.evaluate(COMPARES, "cai")
            check(c[1] is None, f"o Procurar sem conexão ({c})")
            c = await pg.evaluate(COMPARES, {"ok": True, "j": {"ok": True, "fila": True}})
            check(c[0] == "Na fila: começa quando a busca de agora terminar." and c[1] in ("fila", None), f"o Procurar com outra rodando: na fila ({c})")

            # -- os cupons: o seu (com o produto), o vencido e o Copiar sem a área de transferência
            r = await pg.evaluate("""async () => { const T = ECO_T; T.renderCoupons();
              const tk = [...document.querySelectorAll('#tickets .ticket')].map((x) => x.textContent.replace(/\\u00a0/g, ' '));
              const inat = document.getElementById('tickets-inactive').textContent;
              Object.defineProperty(navigator, 'clipboard', {value: {writeText: () => { throw new Error('sem'); }}, configurable: true});
              const c = document.querySelector('#tickets .copy'); c.click(); await dorme(30); const a = c.textContent;
              Object.defineProperty(navigator, 'clipboard', {value: {writeText: () => Promise.reject(new Error('não'))}, configurable: true});
              c.click(); await dorme(50); const b = c.textContent, ic = [c.querySelectorAll('svg').length]; await dorme(1800); ic.push(c.querySelectorAll('svg').length, c.textContent);
              const cm = T.state.cupons_meus, cc = T.CAT.cupons; T.state.cupons_meus = []; T.CAT.cupons = [cc[1]]; T.renderCoupons();
              const v1 = document.getElementById('tickets').textContent; T.CAT.cupons = []; T.renderCoupons(); const v2 = document.getElementById('tickets').textContent;
              T.state.cupons_meus = cm; T.CAT.cupons = cc; T.renderCoupons(); return [tk, inat, a, b, v1, v2, ic]; }""")
            check(any("Em Arroz" in t and "Seu cupom" in t for t in r[0]), f"o seu cupom, com o produto ({r[0]})")
            check("Vencidos (1)" in r[1] and "Brinde" not in r[1], f"os vencidos (o seu vencido nem aparece) ({r[1][:80]})")
            check(r[2] == "Selecionado" and r[3] == "Selecionado", f"o Copiar sem a área de transferência ({r[2:4]})")
            check(r[6] == [1, 1, "Copiar"], f"1.144.0: o Copiar volta com o ícone (sumia no primeiro toque) ({r[6]})")
            check(r[4] == "Nenhum cupom válido agora." and r[5] == "Nenhum cupom das lojas que você acompanha.", f"sem cupons ({r[4:6]})")

            check(not errors, f"nenhum erro na tela ({errors})")
            await b.close()


asyncio.run(main())
summary()
