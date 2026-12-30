# A cobertura da tela: caminhos da Minha lista que os outros testes não passam: o Comparar sem o botão, o Selecionar de outra lista e com um marcado
# que sumiu, as listas prontas sem nenhuma, o «Quis dizer» da busca que não achou, a escolha de uma loja que sumiu, o Buscando… na lista resumida, o
# Selecionar já aberto e com o Comparar, os toques fora dos botões, o Desmarcar que não vale, o Agrupar sem a escolha, o Enter no nome do cartão, o
# histórico de preços (o mesmo dia, o mesmo preço, sem a loja, 7 dias, aberto), contra a média, o Tirar de uma lista de quem está em duas, o Limpar
# de vários e o Desfazer que junta. Pelo window.ECO_T; tudo inventado.
import asyncio
from datetime import datetime, timedelta, timezone

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, page, summary
from inside import on_the_inside

TODAY = (datetime.now(timezone.utc) - timedelta(hours=3)).date()
D = lambda n: (TODAY + timedelta(days=n)).isoformat()  # noqa: E731

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("merc-azul", "Mercado Azul", 0.8), ("merc-verde", "Mercado Verde", 1.5)])],
    "lista": [{"produto": "Arroz de Exemplo", "precos": {"merc-azul": 20, "merc-verde": 22}}, {"produto": "Feijão de Exemplo", "precos": {"merc-azul": 8}}],
    "relatorio": {"sugestoes": {"Abacaxii": "Abacaxi"}}}
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "usar_ia": True, "ia": {"entidade": "ai_task.exemplo"},
       "lista": [{"produto": "Arroz de Exemplo"}, {"produto": "Feijão de Exemplo"}, {"produto": "Abacaxii"}]}


async def main():
    with App(CFG, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p, without_csp=True)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            await on_the_inside(pg, app.url)

            # -- o «Quis dizer», a escolha de uma loja que sumiu, o Buscando… na resumida
            r = await pg.evaluate("""async () => { const T = ECO_T, r = []; T.goTo('lista');
              T.D.relatorio = Object.assign(T.D.relatorio || {}, {sugestoes: {'Abacaxii': 'Abacaxi'}, sem_preco: ['Abacaxii']});
              T.ui.lista = 'completa'; T.renderList(); r.push(document.getElementById('wish').textContent.indexOf('Quis dizer') >= 0);
              const fe = T.state.lista.find((it) => it.produto === 'Feijão de Exemplo'); fe.escolha = {rede: 'rede-sumida'}; T.renderList(); r.push(document.getElementById('wish').textContent.indexOf('Sua escolha (a loja) não veio') >= 0);
              delete fe.escolha;
              T.ui.lista = 'resumida'; T.SEARCH_IT = {[T.norm('Abacaxii')]: {nome: 'Abacaxii', estado: 'buscando', msg: ''}}; T.renderList(); r.push(document.getElementById('wish').textContent.indexOf('Buscando…') >= 0);
              T.SEARCH_IT = {}; T.ui.lista = 'completa'; T.renderList(); return r; }""")
            check(r[0] is True, "o «Quis dizer» da busca que não achou")
            check(r[1] is True and r[2] is True, f"a escolha de uma loja que sumiu; o Buscando… na resumida ({r})")

            # -- o Comparar sem o botão; o Selecionar já aberto, com o Comparar, de outra lista e com um marcado que sumiu
            r = await pg.evaluate("""async () => { const T = ECO_T, r = [];
              T.CMP = {sel: {}}; T.state.usar_ia = false; T.renderList(); r.push(T.CMP); T.state.usar_ia = true; T.renderList();
              T.enterCompare(); T.enterSel(); r.push(T.CMP, !!T.SELL); const s0 = T.SELL; T.enterSel(); r.push(T.SELL === s0);
              T.SELL.sel['nao-existe'] = true; T.renderList(); r.push('nao-existe' in T.SELL.sel);
              T.SELL.lista = 'outra'; T.renderList(); r.push(T.SELL); await dorme(200);
              history.pushState({sell: true}, ''); T.enterSel(); r.push(!!T.SELL); T.leaveSel(); await dorme(200); r.push(T.SELL);
              return r; }""")
            check(r[0] is None and r[1] is None and r[2] is True and r[3] is True, f"o Comparar sem o botão; com o Selecionar ({r[:4]})")
            check(r[4] is False and r[5] is None and r[6] is True and r[7] is None, f"o Selecionar ({r[4:]})")

            # -- os toques fora dos botões, o Desmarcar que não vale, o Agrupar sem escolha, o Enter no nome
            r = await pg.evaluate("""async () => { const T = ECO_T, r = [], cl = (id) => document.getElementById(id).dispatchEvent(new MouseEvent('click', {bubbles: true}));
              const t = document.getElementById('toast'); t.hidden = false; cl('toast'); r.push(t.hidden); t.hidden = true;
              cl('visLista'); cl('listaAgrupar'); cl('wishComprados');
              const bd = document.createElement('button'); bd.dataset.descomprar = '99'; document.getElementById('wishComprados').appendChild(bd); bd.click(); bd.remove();
              const bg = document.createElement('button'); bg.dataset.agrupar = ''; document.getElementById('listaAgrupar').appendChild(bg); bg.click(); r.push(T.ui.agrupar);
              T.ui.agrupar = 'nenhum'; T.ui.lista = 'resumida'; T.RES_OPEN = {}; T.renderList();
              const k = T.norm('Arroz de Exemplo'); T.RES_OPEN[k] = true; T.renderList();
              const h = document.querySelector('#wish .i-head[data-fechar]'); h.dispatchEvent(new KeyboardEvent('keydown', {key: 'x', bubbles: true}));
              r.push(!!T.RES_OPEN[k]); h.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true})); r.push(!!T.RES_OPEN[k]);
              const li = document.querySelector('#wish li[data-k]'); T.enterCompare(); li.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, cancelable: true})); r.push(T.SELL);
              document.getElementById('cmpBtn').click(); r.push(T.CMP); await dorme(200);
              T.CMP = null; document.getElementById('cmpGo').disabled = false; document.getElementById('cmpGo').click();
              T.ui.lista = 'completa'; T.renderList(); return r; }""")
            check(r[0] is False and r[1] == "" and r[2] is True and r[3] is False, f"os toques; o Agrupar sem escolha; o Enter ({r[:4]})")
            check(r[4] is None and r[5] is None, f"segurar com o Comparar; o botão do Comparar sai ({r[4:]})")

            # -- o histórico de preços e contra a média
            r = await pg.evaluate("""(d) => { const T = ECO_T, k = T.norm('Arroz de Exemplo'), x = {it: {produto: 'Arroz de Exemplo'}}, r = [];
              r.push(T.contraMedia(10, 0), T.contraMedia(12, 10), T.contraMedia(8, 10));
              T.DAY_PRICES[k] = [[d[0], 10], [d[0], 10]]; r.push(renderDetached(T.historyBlock(x)).innerHTML);
              T.DAY_PRICES[k] = d.map((y, i) => [y, 10 + (i % 3), i % 2 ? 'Mercado Azul' : '']); T.DET_OPEN[k + '|hist'] = true; r.push(renderDetached(T.historyBlock(x)).innerHTML);
              delete T.DAY_PRICES[k]; delete T.DET_OPEN[k + '|hist']; return r; }""", [D(-7), D(-6), D(-5), D(-4), D(-3), D(-2), D(-1), D(0)])
            check(r[:3] == ["na média", "20% acima da média", "20% abaixo da média"], f"contra a média ({r[:3]})")
            check("hist-graf" in r[3] and "em 2 dias" in r[3] and "na média" in r[3], "o mesmo dia e o mesmo preço")
            check(" open" in r[4] and "poucos dias" not in r[4] and "(Mercado Azul)" in r[4], "7 dias ou mais, aberto, com e sem a loja")

            # -- o Tirar de uma lista de quem está em duas; o Limpar de vários; o Desfazer que junta
            r = await pg.evaluate("""async () => { const T = ECO_T, r = [];
              T.state.opcoes.listas = true; T.state.listas = [{id: 'semana', nome: 'Semana', comprados: []}, {id: 'mes', nome: 'Mês', comprados: []}];
              T.state.lista.forEach((it) => { it.listas = ['semana', 'mes']; }); T.ui.listaAberta = 'semana'; T.state.roteiro.listas = ['semana']; T.renderList();
              const i = T.state.lista.findIndex((it) => it.produto === 'Arroz de Exemplo');
              const bt = document.createElement('button'); bt.dataset.rm = String(i); document.getElementById('wish').appendChild(bt);
              const ab = T.currentList(); bt.click(); r.push(ab, T.state.lista[i].listas);
              document.getElementById('limpar').click(); r.push(document.getElementById('limparTxt').textContent);
              document.getElementById('limparNao').click();
              T.state.opcoes.listas = false; T.state.listas = []; T.state.lista.forEach((it) => { delete it.listas; }); T.renderList();
              document.getElementById('limpar').click(); r.push(document.getElementById('limparTxt').textContent.slice(0, 30));
              document.getElementById('limparSim').click(); await dorme(400);
              T.state.lista.push({produto: 'Arroz de Exemplo'}, {produto: 'Pão de Exemplo'});
              document.getElementById('selDesfazer').click(); await dorme(50); r.push(T.state.lista.map((it) => it.produto).sort());
              return r; }""")
            check(r[1] == ["mes"] if r[0] == "semana" else True, f"o Tirar de uma lista de quem está em duas ({r[:2]})")
            check("os " in r[2] and r[3].startswith("Tirar os 3 itens da lista?"), f"o Limpar de vários ({r[2:4]})")
            check(r[4] == ["Abacaxii", "Arroz de Exemplo", "Feijão de Exemplo", "Pão de Exemplo"], f"o Desfazer junta sem repetir ({r[4]})")

            # -- as listas prontas sem nenhuma lista
            r = await pg.evaluate("""() => { const T = ECO_T, l0 = T.state.lista; T.state.opcoes.listas = true; T.state.listas = []; T.state.lista = []; T.renderList();
              const t = document.getElementById('wish').textContent; T.state.lista = l0; T.state.opcoes.listas = false; T.renderList(); return t; }""")
            check("Nenhuma lista. Crie a primeira em Nova lista." in r, f"as listas prontas sem nenhuma ({r})")

            check(not errors, f"nenhum erro na tela ({errors})")
            await b.close()


asyncio.run(main())
summary()
