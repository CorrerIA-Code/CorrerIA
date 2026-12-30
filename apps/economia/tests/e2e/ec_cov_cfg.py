# A cobertura da tela: os caminhos da busca das Configurações (fora delas, ao sair e ao voltar com algo escrito, o X fora delas, uma aba que não
# existe), o go_to com o Comparar e o Selecionar abertos, os benefícios do clube de uma loja (a aba sem clube, o que a IA achou, com e sem os
# detalhes, a procura que falha, que cai e que não acha clube) e o Abrir na loja de uma oferta vista numa página geral (a busca do site da loja e a
# do Google com o site). Pelo window.ECO_T (inside.py); tudo inventado.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, page, summary
from inside import on_the_inside

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("merc-azul", "Mercado Azul", 0.8), ("merc-verde", "Mercado Verde", None)]),
    category("farmacias", [("farm-ana", "Farmácia da Ana", 1.2)])],
    "lista": [{"produto": "Arroz de Exemplo", "precos": {"merc-azul": 20, "merc-verde": 22}}]}
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "usar_ia": True, "ia": {"entidade": "ai_task.exemplo"},
       "lista": [{"produto": "Arroz de Exemplo"}]}

MOCK = """() => { const f0 = window.fetch; window.R = {};
  window.fetch = (u, o) => { const k = ((o && o.method) || 'GET') + ' ' + String(u).replace(/\\?.*/, ''); const r = window.R[k]; if (!r) return f0(u, o);
    if (r === 'cai') return new Promise((ok, no) => setTimeout(() => no(new TypeError('Failed to fetch')), 10));
    return new Promise((ok) => setTimeout(() => ok({ok: r.ok, json: () => Promise.resolve(r.j)}), 10)); };
  return true; }"""


async def main():
    with App(CFG, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p, without_csp=True)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            await on_the_inside(pg, app.url)
            await pg.evaluate(MOCK)

            # -- a busca das Configurações
            r = await pg.evaluate("""async () => { const T = ECO_T, r = [], inp = document.getElementById('cfg-search-in');
              T.goTo('lista'); T.USAGE = {}; inp.value = 'backup'; inp.dispatchEvent(new Event('input')); await dorme(50);
              r.push(document.getElementById('cfg-search-nothing').hidden);
              T.goTo('mais', 'config'); r.push(T.CFG_Q, document.getElementById('cfg-search-x').hidden, document.getElementById('more-tabs').hidden);
              T.goTo('mais', 'lojas'); r.push(T.CFG_Q, inp.value);
              T.CFG_Q = 'zzz'; T.goTo('lista'); document.getElementById('cfg-search-x').click(); r.push(T.CFG_Q);
              T.configTab('nao-existe'); r.push(T.ui.maisAba); T.goTo('lista'); return r; }""")
            check(r[0] is True and r[1] == "backup" and r[2] is False, f"a busca fora e ao voltar às Configurações ({r[:4]})")
            check(r[4] == "" and r[5] == "" and r[6] == "" and r[7] == "integracoes", f"sair limpa; o X fora; a aba que não existe ({r[4:]})")

            # -- o go_to com o Comparar e o Selecionar abertos
            r = await pg.evaluate("""() => { const T = ECO_T; T.goTo('lista'); T.enterCompare(); const a = !!T.CMP; T.goTo('roteiro');
              const b = T.CMP; T.goTo('lista'); T.enterSel(); const c = !!T.SELL; T.goTo('ofertas'); const d = T.SELL; T.goTo('lista'); return [a, b, c, d]; }""")
            check(r == [True, None, True, None], f"o Comparar e o Selecionar acabam ao sair da lista ({r})")

            # -- os benefícios do clube
            r = await pg.evaluate("""() => { const T = ECO_T, cat = T.D.categorias.find((c) => c.id === 'mercados'), l = cat.lojas[0], k = T.storeKey('Mercado Azul'), r = [];
              r.push(renderDetached(T.benefitsHtml({id: 'outra'}, l)).innerHTML);
              T.BEN_CLUBS[k] = {clube: 'Clube Azul', beneficios: [{titulo: 'Desconto', detalhe: 'de 5%'}, {titulo: 'Brinde'}], custo: 'grátis', como_entrar: 'pelo app', em: '2026-11-01T10:00:00-03:00', fonte: 'https://azul.exemplo/clube'};
              r.push(renderDetached(T.benefitsHtml(cat, l)).innerHTML);
              T.BEN_CLUBS[k] = {clube: 'Clube Azul'}; r.push(renderDetached(T.benefitsHtml(cat, l)).innerHTML);
              T.BEN_CLUBS[k] = {beneficios: [{titulo: 'Desconto'}]}; r.push(renderDetached(T.benefitsHtml(null, l)).innerHTML);
              delete T.BEN_CLUBS[k]; return r; }""")
            check(r[0] == "", "a aba sem clube")
            check("Benefícios do Clube Azul · " in r[1] and "<b>Desconto</b> de 5%" in r[1] and "<b>Brinde</b></li>" in r[1] and "Custo: grátis" in r[1] and "Como entrar: pelo app" in r[1] and "Fonte: azul.exemplo" in r[1], f"tudo ({r[1][:200]})")
            check("<ul>" not in r[2] and "Benefícios do Clube Azul</summary>" in r[2], f"só o clube ({r[2][:200]})")
            check("Benefícios do clube</summary>" in r[3], f"sem o nome do clube ({r[3][:200]})")
            r = await pg.evaluate("""async () => { const T = ECO_T, t = document.getElementById('toast'), r = [];
              const vai = async (rid, resp, lote) => { R['POST api/clube/beneficios'] = resp; await quieto(); t.hidden = true; t.textContent = ''; const e = await T.searchBenefits(rid, lote); return [e, t.hidden ? '' : t.textContent]; };
              r.push(await vai('merc-azul', {ok: false, j: {}}), await vai('merc-azul', {ok: false, j: {erro: 'A IA não respondeu.'}}, true));
              r.push(await vai('merc-azul', {ok: true, j: {beneficios: []}}), await vai('merc-azul', {ok: true, j: {beneficios: [{titulo: 'Desconto'}]}}));
              r.push(await vai('nao-existe', {ok: true, j: {clube: 'Clube X'}}), await vai('merc-azul', 'cai', true));
              delete R['POST api/clube/beneficios']; delete T.BEN_CLUBS[T.storeKey('Mercado Azul')]; T.renderStores(); return r; }""")
            check(r[0] == ["Não consegui procurar agora. Tente de novo.", "Não consegui procurar agora. Tente de novo."] and r[1] == ["A IA não respondeu.", ""], f"a procura falha ({r[:2]})")
            check(r[2] == ["", "Não achei clube de vantagens em Mercado Azul"] and r[3] == ["", "Benefícios do clube guardados"], f"sem clube; sem o nome ({r[2:4]})")
            check(r[4] == ["", "Benefícios do Clube X guardados"] and r[5] == ["Sem conexão com o Home Assistant. Tente de novo.", ""], f"uma loja fora das abas; cai no lote ({r[4:]})")
            r = await pg.evaluate("""() => { const T = ECO_T; T.state.categorias = ['mercados', 'farmacias']; const a = T.benefitStores();
              T.state.categorias = ['mercados']; return a; }""")
            check(r[:2] == ["merc-azul", "merc-verde"] and "farm-ana" in r, f"as lojas dos benefícios, a sem distância depois ({r})")

            # -- o Abrir na loja de uma oferta vista numa página geral
            r = await pg.evaluate("""() => { const T = ECO_T, k = T.storeKey('Mercado Azul');
              T.SITE_SEARCHES[k] = 'https://azul.exemplo/busca?q={}';
              const a = T.offerLink({rede: 'merc-azul', produto: 'Arroz de Exemplo · 5 kg', fonte: 'https://azul.exemplo/'});
              delete T.SITE_SEARCHES[k];
              const b = T.offerLink({rede: 'merc-verde', produto: 'Feijão de Exemplo', fonte: 'https://www.verde.exemplo/'});
              return [a.url, b.url]; }""")
            check(r[0] == "https://azul.exemplo/busca?q=Arroz%20de%20Exemplo", f"a busca do site da loja ({r[0]})")
            check(r[1] in ("https://www.google.com/search?q=site%3Averde.exemplo%20Feij%C3%A3o%20de%20Exemplo",) or "verde.exemplo" in r[1], f"a busca no Google com o site ({r[1]})")

            check(not errors, f"nenhum erro na tela ({errors})")
            await b.close()


asyncio.run(main())
summary()
