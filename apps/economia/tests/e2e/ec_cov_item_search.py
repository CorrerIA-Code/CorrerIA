# A busca de cada item.. Cada card com o seu estado (Na fila, Buscando…), o erro só no card dele, o toque no que já busca só diz o andamento, o
# resultado de cada um no card dele quando termina (o /api/busca), o Comparar de cada oferta do mesmo jeito; e o «parecido» (a loja escreve de outro
# jeito). Pelo window.ECO_T, com o fetch de mentira; tudo inventado.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, page, summary
from inside import on_the_inside

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("merc-azul", "Mercado Azul", 0.8), ("merc-verde", "Mercado Verde", 1.5)])],
    "lista": [{"produto": "Café Sol 500 g", "precos": {"merc-azul": 20, "merc-verde": 22}}]}
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Café Sol 500 g"}, {"produto": "Sabão Coral"}, {"produto": "Ração Rex"}]}


async def main():
    with App(CFG, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p, without_csp=True)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            await on_the_inside(pg, app.url)
            r = await pg.evaluate("""async () => { const T = ECO_T, r = [], f0 = window.fetch, t = document.getElementById('toast');
              T.MODE = 'addon'; T.goTo('lista'); T.ui.lista = 'completa';
              const card = (n) => document.querySelector('#wish li.item[data-k="' + T.norm(n) + '"]');
              const tx = (n) => (card(n) ? card(n).textContent.replace(/\\s+/g, ' ') : '');
              let pedidos = [], resp = {};
              window.fetch = (u, o) => { const s = String(u);
                if (s.indexOf('api/buscar-itens') >= 0){ const n = JSON.parse(o.body).itens[0]; pedidos.push(n); return Promise.resolve({ok: true, json: () => Promise.resolve({ok: true, itens: {[n]: resp[n]}})}); }
                if (s.indexOf('api/busca') >= 0) return new Promise(() => {});  // o acompanhamento fica parado: o teste diz o estado
                return f0(u, o); };
              try {
                // dois itens: o primeiro começa, o segundo entra na fila; nenhum para o outro
                resp = {'Sabão Coral': {estado: 'buscando', msg: ''}, 'Ração Rex': {estado: 'fila', msg: ''}};
                T.searchPrice('Sabão Coral'); await dorme(50); T.searchPrice('Ração Rex'); await dorme(50);
                r.push(pedidos.slice(), T.itSearch('Sabão Coral'), T.itSearch('Ração Rex'), /Buscando…/.test(tx('Sabão Coral')), /Na fila/.test(tx('Ração Rex')));
                t.hidden = true; T.searchPrice('Ração Rex'); r.push(pedidos.length, t.textContent);
                // o /api/busca: o sabão terminou com preço, a ração começou; depois a ração terminou sem preço; o café, com erro
                r.push(T.searchItems({rodando: true, itens: {'Sabão Coral': {estado: 'pronto', msg: ''}, 'Ração Rex': {estado: 'buscando', msg: ''}}}));
                r.push(T.itSearch('Sabão Coral'), /Buscando…/.test(tx('Ração Rex')));
                r.push(T.searchItems({rodando: false, itens: {'Ração Rex': {estado: 'pronto', msg: 'Não achei preço. Tente com marca e tamanho.'},
                  'Café Sol 500 g': {estado: 'erro', msg: 'As lojas não responderam. Tente de novo.'}}}));
                r.push(/Não achei preço/.test(tx('Ração Rex')), /As lojas não responderam/.test(tx('Café Sol 500 g')),
                  /As lojas não responderam/.test(tx('Ração Rex')) || /As lojas não responderam/.test(tx('Sabão Coral')));
                // o Comparar de cada oferta: duas, cada uma com o seu estado; a que sumiu do /api/busca terminou
                T.COMPARING = {a: 'buscando', b: 'fila'};
                r.push(T.searchComparisons({rodando: true, tipo: 'comparar', comparando: ['b']}), JSON.stringify(T.COMPARING));
                T.COMPARING = {c: 'pede'}; r.push(T.searchComparisons({rodando: false, comparando: []}), JSON.stringify(T.COMPARING)); T.COMPARING = {};
                // o parecido: a loja que escreve de outro jeito
                // 1.126.0 («Tirar essa info parecido a loja xxxxx»): a frase do item saiu, com uma loja ou com todas
                T.SIMILAR = {[T.norm('Café Sol 500 g')]: ['Mercado Azul']}; T.renderList(); r.push(!/Parecido em|não tem com esse nome/.test(tx('Café Sol 500 g')));
                T.SIMILAR = {[T.norm('Café Sol 500 g')]: ['Mercado Azul', 'Mercado Verde']}; T.renderList(); r.push(!/Parecido:|não tem com esse nome/.test(tx('Café Sol 500 g')));
                T.SIMILAR = {}; T.renderList(); r.push(/Parecido/.test(tx('Café Sol 500 g')));
                // a resumida diz o estado de cada um
                T.SEARCH_IT = {[T.norm('Ração Rex')]: {nome: 'Ração Rex', estado: 'fila', msg: ''}}; T.ui.lista = 'resumida'; T.renderList();
                r.push(/Na fila/.test(tx('Ração Rex')));
                // o Buscar ofertas gira só com a busca de tudo
                T.showSearch({rodando: true, tipo: 'itens', tudo: '', etapa: 'ração rex', total: 1}); r.push(document.getElementById('buscar').disabled);
                T.showSearch({rodando: true, tipo: 'itens', tudo: 'fila', total: 1}); r.push(document.getElementById('buscarTxt').textContent);
                T.showSearch({rodando: false}, true);
              } finally { window.fetch = f0; T.SEARCH_IT = {}; T.ui.lista = 'completa'; T.renderList(); }
              return r; }""")
            check(r[0] == ["Sabão Coral", "Ração Rex"] and r[1:5] == ["buscando", "fila", True, True], f"dois itens: um busca, o outro na fila, cada card com o seu ({r[:5]})")
            check(r[5] == 2 and r[6] == "Ração Rex está na fila: começa quando a busca de agora terminar.", f"o toque no que espera só diz o andamento ({r[5:7]})")
            check(r[7] is True and r[8] == "" and r[9] is True, f"o sabão terminou (o preço é o aviso); a ração começou ({r[7:10]})")
            check(r[10] is True and r[11] is True and r[12] is True and r[13] is False, f"o «não achei» e o erro, cada um no seu card ({r[10:14]})")
            check(r[14] == "a" and r[15] == '{"b":"buscando"}' and r[16] is None and r[17] == '{"c":"pede"}', f"o Comparar de cada oferta: a que sumiu terminou, a seguinte começou ({r[14:18]})")
            check(r[18:21] == [True, True, False], f"o «parecido» ({r[18:21]})")
            check(r[21] is True, "a resumida diz Na fila")
            check(r[22] is False and r[23] == "Na fila…", f"o Buscar ofertas só com a busca de tudo ({r[22:24]})")
            check(not errors, f"sem erro na página ({errors[:2]})")
            await b.close()
    summary()


asyncio.run(main())
