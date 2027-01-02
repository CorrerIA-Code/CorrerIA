# A cobertura da tela: Mais › Reposição e o cartão do Agora em muitas casas: os grupos, o Selecionar, o − e o + dos dias, o que já
# está e o que não cabe (200), a foto do consumível pelo id, o item que saiu noutro aparelho, o que acaba no InventarIA e o aviso
# que espera a conexão. O servidor é de mentira; tudo inventado.
import asyncio
import datetime

from fake_api import in_order
from base_e2e import check, summary
from states import screen

TODAY = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-3))).date()
day = lambda n: (TODAY + datetime.timedelta(days=n)).isoformat()  # noqa: E731
PHOTO = '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40"><rect width="40" height="40"/></svg>'


def rep(i, name, each=30, measure_unit="dia", since=0, **k):
    return dict({"id": f"rep{i}", "nome": name, "cada": each, "unidade": measure_unit, "desde": day(since)}, **k)


HOME = [rep(1, "Vela", since=-40), rep(2, "Leite UHT", 10, since=-5), rep(3, "Filtro da Ana", 1, "mes", since=-10), rep(4, "Pilha", 12, "mes"), rep(5, "Sabão de casa", 30, since=-3, origem="inventario", foto="c1"), rep(6, "Vitamina do Beto", 30, origem="cronologia")]
SOURCES = {"cronologia": {"tem": True, "itens": [{"nome": "Vitamina do Beto"}]}, "inventario": {"tem": True, "painel": "/app/abc_inventario", "itens": [
    {"nome": "Sabão Coral 2 L", "id": "c1", "foto": "c1", "dias": 45, "dura_ate": day(30)}, {"nome": "Esponja", "id": "c2", "foto": "c2", "dura_ate": day(2)}, {"nome": "Amaciante", "dura_ate": day(2)}, {"nome": "Álcool", "dura_ate": day(0)}, {"nome": "", "dura_ate": day(1)}, {"nome": "Esponja", "dura_ate": day(5)}]}}
CFG = {"lista": [], "historico": [], "sync": {"ativo": False}, "reposicao": HOME, "repor": {"inventario": True, "cronologia": True}}
OPENS = "async () => { T.goTo('mais', 'reposicao'); T.renderRestock(); await ate(() => T.RESTOCK_KEPT.all); await dorme(60); T.renderRestock(); }"
GROUPS = "() => [...document.querySelectorAll('#restock-items .restock-grp')].map((g) => [[...g.querySelector('h2 > .fold-btn').childNodes].find((x) => x.nodeType === 3).data, g.querySelector('.sec-n').textContent, [...g.querySelectorAll('.hist-add > b')].map((b) => [...b.childNodes].find((x) => x.nodeType === 3).data)])"


async def with_photos(pg):
    async def photo(r):
        await r.fulfill(status=200, body=PHOTO, content_type="image/svg+xml") if "id=c1" in r.request.url else await r.fulfill(status=404, body="")
    await pg.route("**/api/reposicao/foto*", photo)


async def the_list():
    async with screen(config=CFG, responses={"GET api/reposicao/fontes": (200, SOURCES)}) as (pg, api):
        await with_photos(pg)
        await pg.evaluate(OPENS)
        # o consumível mudou de nome lá: a foto continua, pelo id guardado no item
        await pg.evaluate("() => ate(() => document.querySelector('#restock-items img.restock-photo'))")
        r = await pg.evaluate("() => [...document.querySelectorAll('#restock-items li')].filter((l) => l.querySelector('img.restock-photo')).map((l) => [...l.querySelector('b').childNodes].find((x) => x.nodeType === 3).data)")
        check(r == ["Sabão de casa"], f"a foto do consumível pelo id ({r})")
        # os grupos
        cases = [("categoria", [["Farmácia", "1", ["Vitamina do Beto"]], ["Sem categoria", None, None]]), ("origem", [["Você", "4", None], ["CronologIA", "1", None], ["InventarIA", "1", None]]),
                 ("quando", [["Hora de repor", "1", ["Vela"]], ["Nesta semana", "1", ["Leite UHT"]], ["Neste mês", "3", None], ["Mais tarde", "1", ["Pilha"]]]), ("nenhum", [["Itens da reposição", "6", None]])]
        for how, waits_ in cases:
            await pg.evaluate("(c) => document.querySelector('[data-rep-agrupar=\"' + c + '\"]').click()", how)
            r = await pg.evaluate(GROUPS)
            check(all(any(g[0] == n and (q is None or g[1] == q) and (its is None or sorted(g[2]) == sorted(its)) for g in r) for n, q, its in waits_), f"agrupada por {how} ({r})")
        # procurar: nada achado, na lista corrida
        r = await pg.evaluate("() => { muda('#restock-search', 'nada disso'); const a = [document.querySelectorAll('#restock-items .restock-grp').length, el('restock-nothing').hidden, txt('#restock-n')]; muda('#restock-search', 'pilha'); a.push(txt('#restock-n')); el('restock-grouping').click(); return a; }")
        check(r == [0, False, "0 de 6 itens", "1 de 6 itens"], f"a procura ({r})")
        # o Selecionar com a procura: só o que está à vista fica marcado; o segundo toque desmarca; a foto aparece
        r = await pg.evaluate("""async () => { muda('#restock-search', ''); el('restock-sel').click(); const m = (id) => document.querySelector('[data-selrep="' + id + '"]').click(), n = () => Object.keys(T.SELL.sel).length; m('rep1'); m('rep4'); m('rep5'); const r = [n(), document.querySelectorAll('.restock-sel img.restock-photo').length]; m('rep5'); r.push(n());
          muda('#restock-search', 'pilha'); r.push(n()); muda('#restock-search', ''); document.querySelector('#restock-items').dispatchEvent(new MouseEvent('contextmenu', {bubbles: true})); return r; }""")
        check(r == [3, 1, 2, 1], f"o Selecionar ({r})")
        r = await pg.evaluate("async () => { const m = await aviso(() => el('sel-delete-rep').click()); return [m, T.state.reposicao.length, !!T.SELL]; }")
        check(r == ['"Pilha" saiu da reposição', 5, False], f"apagar um pelo Selecionar ({r})")
        # um dia a menos e um a mais: volta ao que era e nada é gravado; o limite não passa
        api.requests.clear()
        r = await pg.evaluate("""async () => { const b = (n, id) => document.querySelector('[data-rep-dias="' + n + '"][data-id="' + id + '"]').click(); b(1, 'rep1'); b(-1, 'rep1'); const t = T.RESTOCK_TAPS.rep1; clearTimeout(t.timer); T.restockWriteDays('rep1', t); await dorme(50);
          const x = T.restockOf('rep1'), c = x.cada; x.cada = 1; T.restockStep(x, -1); const a = x.cada; x.cada = 365; T.restockStep(x, 1); const z = x.cada; x.cada = c; T.restockStep(undefined, 1); return [c, a, z]; }""")
        check(r == [30, 1, 365] and not [p for p in api.requests if p[0] == "PUT" or "config" in p[1]], f"um dia a menos e um a mais, sem gravar ({r}, {api.requests})")
        # pela janela dos dias, com o item fora da procura
        r = await pg.evaluate("""async () => { muda('#restock-search', 'leite'); T.openRepeatDays('rep1'); document.querySelector('#window-body [data-rep-dias="1"]').click(); const a = txt('#window-body .restock-days-val b'), t = T.RESTOCK_TAPS.rep1; clearTimeout(t.timer); T.closeDialog(); await quieto(); muda('#restock-search', '');
          const m = await aviso(() => T.restockWriteDays('rep1', t)); T.openRepeatDays('nada'); return [a, m, !!T.DLG]; }""")
        check(r[0] == "A cada 31 dias" and r[1].startswith("Vela: a cada 31 dias, hora de repor") and r[2] is False, f"a janela dos dias ({r})")
        # saíram noutro aparelho antes de a tela saber: o toque não faz nada
        r = await pg.evaluate("""async () => { const v = T.state.reposicao; T.state.reposicao = []; for (const s of ['[data-rep-apaga]', '[data-rep-dmenu]', '[data-rep]', '[data-rep-dias="1"]']) document.querySelector('#restock-items ' + s).click();
          document.querySelector('#restock-items [data-rep]').dispatchEvent(new MouseEvent('contextmenu', {bubbles: true})); T.RESTOCK_EDIT = 'rep9'; el('restock-delete').click(); T.RESTOCK_EDIT = null; await dorme(30); const r = [!!T.DLG, !!T.SELL]; T.state.reposicao = v; return r; }""")
        check(r == [False, False], f"os toques num item que já saiu ({r})")


async def the_dialog():
    async with screen(config=dict(CFG, reposicao=HOME[:2]), responses={"GET api/reposicao/fontes": (200, SOURCES)}) as (pg, api):
        await with_photos(pg)
        await pg.evaluate(OPENS)
        source = "(v) => { const s = el('restock-source'); if (![...s.options].some((o) => o.value === v)) s.add(new Option(v, v)); s.value = v; s.dispatchEvent(new Event('change')); }"
        # um consumível com foto: o A cada vem com a duração dele e o item guarda a foto
        r = await pg.evaluate("async () => { T.openRepeat(null); (" + source + ")('inventario|Sabão Coral 2 L'); el('restock-several').click(); const a = [el('restock-every').value, el('restock-unit').value, document.querySelectorAll('.restock-varies').length]; const m = await aviso(() => el('restock-form').requestSubmit()); const x = T.state.reposicao[2]; return a.concat([m, x.origem, x.foto, !!T.DLG]); }")
        check(r == ["45", "dia", 1, '"Sabão Coral 2 L" volta em 45 dias', "inventario", "c1", False], f"um consumível na Nova reposição ({r})")
        # vários: um que já está, dois que já estão, todos repetidos e numa reposição com mais de 200
        several = """async (nomes) => { T.openRepeat(null); T.RESTOCK_SEVERAL = nomes.map((n) => ({nome: n, origem: ''})); T.renderSeveral(); const m = await aviso(() => el('restock-form').requestSubmit()); const r = [m, T.state.reposicao.length]; if (T.DLG) { T.restockEdit(null); T.closeDialog(); await quieto(); } return r; }"""
        for names, sentence, n in ((["Vela", "Luva"], '"Luva" volta em 30 dias (1 já estava na reposição)', 4), (["Vela", "Luva", "Rolha", "Fita"], "2 itens adicionados (2 já estavam na reposição)", 6), (["Vela", "Fita"], "Esses itens já estão na reposição.", 6)):
            r = await pg.evaluate(several, names)
            check(r == [sentence, n], f"vários de uma vez ({r})")
        r = await pg.evaluate("async () => { while (T.state.reposicao.length < 199) T.state.reposicao.push({id: 'x' + T.state.reposicao.length, nome: 'Item ' + T.state.reposicao.length, cada: 9, unidade: 'dia', desde: T.todayISO()}); return (" + several + ")(['Um', 'Dois']); }")
        check(r == ["2 itens adicionados", 201], f"com 199 na reposição, entram os dois ({r})")
        r = await pg.evaluate(several, ["Dois"])
        check(r == ['"Dois" já está na reposição', 201] or r == ["Esses itens já estão na reposição.", 201], f"o que já está ({r})")
        r = await pg.evaluate("async () => { T.openRepeat(null); el('restock-name').value = 'Três'; const m = await aviso(() => el('restock-form').requestSubmit()); T.restockEdit(null); T.closeDialog(); await quieto(); T.RESTOCK_COMP = {produto: 'Três', em: T.todayISO(), rep: null, con: null, n: 0, un: 'dia'}; return [m, await aviso(() => T.restockChooseDur(1, 'mes'))]; }")
        check(r[0] == '"Três" volta em 30 dias' and r[1].startswith('"Três" volta em '), f"passou de 200, pelos outros caminhos ({r})")
        # mudar o que é do remédio para um nome da pessoa: deixa de ser de lá; um ano conta 365 dias para o InventarIA
        r = await pg.evaluate("""async () => { T.state.reposicao = [{id: 'r1', nome: 'Vitamina do Beto', cada: 30, unidade: 'dia', desde: T.todayISO(), origem: 'cronologia'}]; T.openRepeat(T.state.reposicao[0]); muda('#restock-name', 'Vitamina da Ana'); const m = await aviso(() => el('restock-form').requestSubmit());
          return [m, T.state.reposicao[0].origem || '']; }""")
        check(r == ["Salvo", ""], f"o nome mudado à mão ({r})")
        api.requests.clear()
        api.responses["POST api/reposicao/comprado"] = (200, {"dura_ate": day(365)})
        r = await pg.evaluate("async () => { T.restockBought('Esponja'); const m = await aviso(() => T.restockChooseDur(12, 'mes')); await dorme(80); return [m, T.consOf('Esponja').dura_ate, T.invInQueue().length]; }")
        check(r[0].startswith('"Esponja" volta em ') and r[1] == day(365) and r[2] == 0, f"comprado, para um ano ({r})")


async def the_now():
    """O cartão do Agora com o que acaba no InventarIA: a ordem, a foto que falha, o abrir lá e o Pôr todos."""
    all_lists = {"opcoes": {"listas": True}, "listas": [{"id": "feira", "nome": "Feira", "padrao": True, "comprados": []}, {"id": "casa", "nome": "Casa", "comprados": []}]}
    async with screen(config=dict(CFG, reposicao=[], **all_lists), responses={"GET api/reposicao/fontes": (200, SOURCES)}) as (pg, _api):
        await with_photos(pg)
        await pg.evaluate("async () => { T.goTo('lista'); await ate(() => T.RESTOCK_KEPT.all); T.renderRestock(); await ate(() => !el('invAgora').hidden); }")
        r = await pg.evaluate("() => [txt('#inventory-now-n'), [...document.querySelectorAll('#inventory-now-list .restock-txt')].map((x) => x.textContent), document.querySelectorAll('#inventory-now-list a.restock-ln').length]")
        check(r[0] == "3 itens" and [x.split("Acaba")[0] for x in r[1]] == ["Álcool", "Amaciante", "Esponja"] and r[1][0] == "ÁlcoolAcaba hoje" and r[2] == 1, f"o que acaba, do mais perto; no mesmo dia, pelo nome ({r})")
        r = await pg.evaluate("async () => { const m = await aviso(() => document.querySelector('[data-inv-por=\"Esponja\"]').click()), a = el('inventory-now-all').hidden; T.state.listas.push({id: 'x', nome: 'X', comprados: []}); T.ui.listaAtual = 'casa'; T.everything(); const m2 = await aviso(() => T.putAll(['Esponja'])); const it = T.state.lista[0]; return [m, a, m2, it.listas, T.state.lista.length]; }")
        check(r == ['"Esponja" entrou em Feira', False, "1 item entrou em Casa", ["feira", "casa"], 1], f"numa lista e na outra ({r})")
        r = await pg.evaluate("""async () => { const c = T.state.listas.filter((l) => l.id === 'casa')[0]; c.comprados = ['esponja', 'outro']; const m = await aviso(() => T.putAll(['Esponja'])); const a = c.comprados.slice(); const m2 = await aviso(() => T.putOrRemove('Esponja')); const b = T.state.lista[0].listas.slice(); T.ui.listaAtual = 'feira'; const m3 = await aviso(() => T.putOrRemove('Esponja')); T.putAll([]);
          return [m, a, m2, b, m3, T.state.lista.length]; }""")
        check(r == ["1 item entrou em Casa", ["outro"], '"Esponja" saiu de Casa', ["feira"], '"Esponja" saiu de Feira', 0], f"o comprado volta a faltar; tirar de uma e da última ({r})")
        # sem lista nenhuma aberta para pôr
        r = await pg.evaluate("async () => { T.state.listas = []; return [await aviso(() => T.putOrRemove('Esponja')), await aviso(() => T.putAll(['Esponja']))]; }")
        check(r == ["Crie uma lista para pôr itens."] * 2, f"sem lista ({r})")


async def the_notice():
    """O InventarIA avisado da compra: sem conexão, espera e vai de novo; com o motivo de lá, a frase diz."""
    async with screen(config=dict(CFG, reposicao=[]), responses={"GET api/reposicao/fontes": (200, SOURCES), "POST api/reposicao/comprado": in_order((502, {}), (200, {"aviso": "O InventarIA está desligado."}))}) as (pg, _api):
        await pg.evaluate("async () => { await ate(() => T.RESTOCK_KEPT.all); T.renderRestock(); }")
        r = await pg.evaluate("async () => { T.restockBought('Esponja'); await quieto(); await ate(() => !T.INV_SENDING); const a = [T.invInQueue().length, txt('#restock-bought-txt')]; clearTimeout(T.invT); T.sendInv(); await ate(() => !T.invInQueue().length); return a.concat([T.invInQueue().length, txt('#restock-bought-txt')]); }")
        check(r[0] == 1 and "o InventarIA mostra até quando dura" in r[1] and r[2] == 0 and "O InventarIA está desligado." in r[3], f"o aviso que esperou ({r})")
        # o Desfazer: o consumível volta à data de antes; o que não tinha data fica sem ela
        r = await pg.evaluate("() => { const c = T.consOf('Esponja'); T.inventariaDisse({rota: 'desfeito', corpo: {nome: 'Esponja', dura_ate: '2026-12-31'}}, {ok: true}); const a = c.dura_ate; T.inventariaDisse({rota: 'desfeito', corpo: {nome: 'Esponja', dura_ate: ''}}, {aviso: 'x'}); return [a, 'dura_ate' in c]; }")
        check(r == ["2026-12-31", False], f"o Desfazer da compra ({r})")


async def main():
    for f in (the_list, the_dialog, the_now, the_notice):
        await f()


asyncio.run(main())
summary()
