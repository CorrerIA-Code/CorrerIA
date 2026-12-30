# A tela em Lit: o que se pinta de novo é o mesmo elemento. O campo em que se escreve fica, com o cursor; o ícone que o app põe pelo texto do botão
# acompanha o texto; o que se mudou à mão volta ao que o estado diz; o aviso (toast) serve para os dois jeitos; e nada do que uma pessoa ou uma loja
# escreve vira marcação.
import asyncio

from base_e2e import check, summary
from states import screen

PAYLOAD = '<img src=x onerror="window.ENTROU=1">'
CFG = {"lista": [{"produto": "Café", "compras": []}, {"produto": f"Chá {PAYLOAD}", "compras": []}],
       "historico": [{"produto": f"Pão {PAYLOAD}", "compras": ["2026-11-02"]}], "listas": [{"id": "casa", "nome": f"Casa {PAYLOAD}", "comprados": []}], "opcoes": {"listas": False},
       "reposicao": [{"id": "rep1", "nome": f"Vela {PAYLOAD}", "cada": 30, "unidade": "dia", "desde": "2026-10-01"}, {"id": "rep2", "nome": "Filtro", "cada": 60, "unidade": "dia", "desde": "2026-11-20"}]}


async def same_element():
    async with screen(config=CFG, width=1280, height=900) as (pg, api):
        await pg.click("#side-search-in")
        await pg.keyboard.type("caf")
        r = await pg.evaluate("""async () => { const i = document.activeElement; i.setSelectionRange(1, 1); T.renderSide(); T.renderList(); await dorme(60);
          return [i.id, document.activeElement === i, i === el('side-search-in'), i.selectionStart, i.value, [...el('side-items').children].filter((b) => !b.hidden).length]; }""")
        check(r == ["side-search-in", True, True, 1, "caf", 1], f"o Procurar da barra lateral continua o mesmo, com o cursor e o filtro ({r})")
        # o ícone posto pelo texto do botão: o Lit troca só o texto, no mesmo botão
        r = await pg.evaluate("""async () => { const b = document.createElement('button'), text = document.createTextNode('Salvar'), icons = () => [...b.querySelectorAll('svg')].map((s) => s.innerHTML); b.append(text); document.body.append(b);
          await dorme(60); const first = icons(); text.data = 'Cancelar'; await dorme(60); const second = icons(); text.data = 'Outra coisa'; await dorme(60); const last = icons(); b.remove(); return [first.length, second.length, first[0] !== second[0], last.length]; }""")
        check(r == [1, 1, True, 0], f"o ícone acompanha o texto do botão ({r})")
        # ler duas vezes: a quantidade que a pessoa mudou não fica na leitura seguinte
        r = await pg.evaluate("""async () => { T.openAdd(); T.opensPhoto('texto'); const q = () => [...el('photo-items').querySelectorAll('.quantity b')].map((b) => b.textContent), v = () => el('photo-items').querySelector('textarea').value;
          T.showRead([{produto: 'Arroz', quantidade: '1'}, {produto: 'Feijão', quantidade: '2'}]); const a = q(); await clica('#photo-items [data-fq="1"]', 0); muda('#photo-items textarea', 'Outro'); const b = [q(), v()];
          T.showRead([{produto: 'Arroz', quantidade: '1'}]); return [a, b, q(), v(), el('photo-items').querySelector('[data-fq="-1"]').disabled]; }""")
        check(r == [["1", "2"], [["2", "2"], "Outro"], ["1"], "Arroz", True], f"a leitura seguinte começa do que veio ({r})")
        # o aviso: com o Desfazer, só com o texto, com um botão só e com o Desfazer de novo
        r = await pg.evaluate("""() => { const t = el('toast'), bs = () => [...t.querySelectorAll('button')].map((b) => b.id); T.showUndo('Um'); const a = bs(); T.toast('Dois'); const b = [bs(), t.textContent];
          T.toastDoes('Três', 'Desfazer', () => {}); const c = bs(); T.showUndo('Quatro'); return [a, b, c, bs(), t.querySelector('.toast-m').textContent]; }""")
        check(r == [["sel-undo"], [[], "Dois"], ["toast-more"], ["sel-undo"], "Quatro"], f"o aviso nos quatro jeitos ({r})")
        # o − e o + da Reposição não tiram a linha de baixo do dedo; ao gravar, a lista se arruma
        r = await pg.evaluate("""async () => { T.closeDialog(); T.ui.repAgrupar = 'nenhum'; T.goTo('mais', 'reposicao'); await dorme(100); const l = () => [...document.querySelectorAll('#restock-items [data-rep]')].map((b) => b.dataset.rep), a = l(), b = document.querySelector('#restock-items [data-rep-dias="1"][data-id="rep1"]');
          for (let i = 0; i < 90; i++) b.click(); const c = [l(), document.querySelector('#restock-items [data-rep="rep1"] small').textContent.includes('120 dias'), b.isConnected]; await ate(() => l()[0] !== a[0], 4000); return [a, c, l()]; }""")
        check(r == [["rep1", "rep2"], [["rep1", "rep2"], True, True], ["rep2", "rep1"]], f"os dias mudam na linha, e a ordem só ao gravar ({r})")


async def nothing_becomes_markup():
    async with screen(config=CFG, width=1280, height=900) as (pg, api):
        r = await pg.evaluate("""async (payload) => { const c = T.D.categorias.find((x) => (x.ofertas || []).length); c.ofertas[0].produto = 'Oferta ' + payload; c.ofertas[0].condicao = payload; T.indexes(); T.everything(); const seen = [];
          const look = async (place) => { await dorme(80); seen.push([place, document.body.textContent.includes(payload), document.querySelectorAll('img[src="x"]').length]); };
          T.goTo('lista'); await look('lista'); T.HIST_OPEN = true; T.openAdd(); T.renderHist(); await look('historico'); T.toast(payload); T.showUndo(payload); await look('aviso'); T.closeDialog();
          T.goTo('ofertas'); T.ui.aba = c.id; T.CAT = c; T.renderScreenOffers(); await look('ofertas'); T.goTo('roteiro'); T.renderItinerary(); await look('roteiro'); T.goTo('mais', 'reposicao'); await look('reposicao');
          T.state.opcoes.listas = true; T.ui.listaAtual = 'casa'; T.goTo('lista'); T.renderList(); await look('listas'); T.state.lojas.adicionar.push({categoria: 'mercados', nome: 'Loja ' + payload}); T.goTo('mais', 'lojas'); T.renderStores(); await look('lojas');
          T.openDialog(payload, '', payload); await look('janela'); return [seen.filter((v) => !v[1] || v[2]), window.ENTROU || 0]; }""", PAYLOAD)
        check(r == [[], 0], f"o que uma pessoa ou uma loja escreve sai como texto em toda tela ({r})")


async def main():
    await same_element()
    await nothing_becomes_markup()
    summary()

asyncio.run(main())
