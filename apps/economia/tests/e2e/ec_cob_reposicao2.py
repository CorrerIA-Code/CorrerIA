# A cobertura da tela: Mais › Reposição e o cartão do Agora em muitas casas: os grupos, o Selecionar, o − e o + dos dias, o que já
# está e o que não cabe (200), a foto do consumível pelo id, o item que saiu noutro aparelho, o que acaba no InventarIA e o aviso
# que espera a conexão. O servidor é de mentira; tudo inventado.
import asyncio
import datetime

from api_falsa import em_ordem
from base_e2e import check, resumo
from estados import tela

HOJE = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-3))).date()
dia = lambda n: (HOJE + datetime.timedelta(days=n)).isoformat()  # noqa: E731
FOTO = '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40"><rect width="40" height="40"/></svg>'


def rep(i, nome, cada=30, unidade="dia", desde=0, **k):
    return dict({"id": f"rep{i}", "nome": nome, "cada": cada, "unidade": unidade, "desde": dia(desde)}, **k)


CASA = [rep(1, "Vela", desde=-40), rep(2, "Leite UHT", 10, desde=-5), rep(3, "Filtro da Ana", 1, "mes", desde=-10), rep(4, "Pilha", 12, "mes"), rep(5, "Sabão de casa", 30, desde=-3, origem="inventario", foto="c1"), rep(6, "Vitamina do Beto", 30, origem="cronologia")]
FONTES = {"cronologia": {"tem": True, "itens": [{"nome": "Vitamina do Beto"}]}, "inventario": {"tem": True, "painel": "/app/abc_inventario", "itens": [
    {"nome": "Sabão Coral 2 L", "id": "c1", "foto": "c1", "dias": 45, "dura_ate": dia(30)}, {"nome": "Esponja", "id": "c2", "foto": "c2", "dura_ate": dia(2)}, {"nome": "Amaciante", "dura_ate": dia(2)}, {"nome": "Álcool", "dura_ate": dia(0)}, {"nome": "", "dura_ate": dia(1)}, {"nome": "Esponja", "dura_ate": dia(5)}]}}
CFG = {"lista": [], "historico": [], "sync": {"ativo": False}, "reposicao": CASA, "repor": {"inventario": True, "cronologia": True}}
ABRE = "async () => { T.irPara('mais', 'reposicao'); T.pintaReposicao(); await ate(() => T.REP_F); await dorme(60); T.pintaReposicao(); }"
GRUPOS = "() => [...document.querySelectorAll('#repLista .rep-grp')].map((g) => [[...g.querySelector('h2 > .fold-btn').childNodes].find((x) => x.nodeType === 3).data, g.querySelector('.sec-n').textContent, [...g.querySelectorAll('.hist-add > b')].map((b) => [...b.childNodes].find((x) => x.nodeType === 3).data)])"


async def com_fotos(pg):
    async def foto(r):
        await r.fulfill(status=200, body=FOTO, content_type="image/svg+xml") if "id=c1" in r.request.url else await r.fulfill(status=404, body="")
    await pg.route("**/api/reposicao/foto*", foto)


async def a_lista():
    async with tela(config=CFG, respostas={"GET api/reposicao/fontes": (200, FONTES)}) as (pg, api):
        await com_fotos(pg)
        await pg.evaluate(ABRE)
        # o consumível mudou de nome lá: a foto continua, pelo id guardado no item
        await pg.evaluate("() => ate(() => document.querySelector('#repLista img.rep-foto'))")
        r = await pg.evaluate("() => [...document.querySelectorAll('#repLista li')].filter((l) => l.querySelector('img.rep-foto')).map((l) => [...l.querySelector('b').childNodes].find((x) => x.nodeType === 3).data)")
        check(r == ["Sabão de casa"], f"a foto do consumível pelo id ({r})")
        # os grupos
        casos = [("categoria", [["Farmácia", "1", ["Vitamina do Beto"]], ["Sem categoria", None, None]]), ("origem", [["Você", "4", None], ["CronologIA", "1", None], ["InventarIA", "1", None]]),
                 ("quando", [["Hora de repor", "1", ["Vela"]], ["Nesta semana", "1", ["Leite UHT"]], ["Neste mês", "3", None], ["Mais tarde", "1", ["Pilha"]]]), ("nenhum", [["Itens da reposição", "6", None]])]
        for como, espera_ in casos:
            await pg.evaluate("(c) => document.querySelector('[data-rep-agrupar=\"' + c + '\"]').click()", como)
            r = await pg.evaluate(GRUPOS)
            check(all(any(g[0] == n and (q is None or g[1] == q) and (its is None or sorted(g[2]) == sorted(its)) for g in r) for n, q, its in espera_), f"agrupada por {como} ({r})")
        # procurar: nada achado, na lista corrida
        r = await pg.evaluate("() => { muda('#repBusca', 'nada disso'); const a = [document.querySelectorAll('#repLista .rep-grp').length, el('repNada').hidden, txt('#repN')]; muda('#repBusca', 'pilha'); a.push(txt('#repN')); el('repAgrupar').click(); return a; }")
        check(r == [0, False, "0 de 6 itens", "1 de 6 itens"], f"a procura ({r})")
        # o Selecionar com a procura: só o que está à vista fica marcado; o segundo toque desmarca; a foto aparece
        r = await pg.evaluate("""async () => { muda('#repBusca', ''); el('repSel').click(); const m = (id) => document.querySelector('[data-selrep="' + id + '"]').click(), n = () => Object.keys(T.SELL.sel).length; m('rep1'); m('rep4'); m('rep5'); const r = [n(), document.querySelectorAll('.rep-sel img.rep-foto').length]; m('rep5'); r.push(n());
          muda('#repBusca', 'pilha'); r.push(n()); muda('#repBusca', ''); document.querySelector('#repLista').dispatchEvent(new MouseEvent('contextmenu', {bubbles: true})); return r; }""")
        check(r == [3, 1, 2, 1], f"o Selecionar ({r})")
        r = await pg.evaluate("async () => { const m = await aviso(() => el('selApagarRep').click()); return [m, T.estado.reposicao.length, !!T.SELL]; }")
        check(r == ['"Pilha" saiu da reposição', 5, False], f"apagar um pelo Selecionar ({r})")
        # um dia a menos e um a mais: volta ao que era e nada é gravado; o limite não passa
        api.pedidos.clear()
        r = await pg.evaluate("""async () => { const b = (n, id) => document.querySelector('[data-rep-dias="' + n + '"][data-id="' + id + '"]').click(); b(1, 'rep1'); b(-1, 'rep1'); const t = T.REP_TOQUES.rep1; clearTimeout(t.timer); T.repGravaDias('rep1', t); await dorme(50);
          const x = T.repDe('rep1'), c = x.cada; x.cada = 1; T.repPasso(x, -1); const a = x.cada; x.cada = 365; T.repPasso(x, 1); const z = x.cada; x.cada = c; T.repPasso(undefined, 1); return [c, a, z]; }""")
        check(r == [30, 1, 365] and not [p for p in api.pedidos if p[0] == "PUT" or "config" in p[1]], f"um dia a menos e um a mais, sem gravar ({r}, {api.pedidos})")
        # pela janela dos dias, com o item fora da procura
        r = await pg.evaluate("""async () => { muda('#repBusca', 'leite'); T.abreRepDias('rep1'); document.querySelector('#jnCorpo [data-rep-dias="1"]').click(); const a = txt('#jnCorpo .rep-dias-val b'), t = T.REP_TOQUES.rep1; clearTimeout(t.timer); T.fechaJanela(); await quieto(); muda('#repBusca', '');
          const m = await aviso(() => T.repGravaDias('rep1', t)); T.abreRepDias('nada'); return [a, m, !!T.JN]; }""")
        check(r[0] == "A cada 31 dias" and r[1].startswith("Vela: a cada 31 dias, hora de repor") and r[2] is False, f"a janela dos dias ({r})")
        # saíram noutro aparelho antes de a tela saber: o toque não faz nada
        r = await pg.evaluate("""async () => { const v = T.estado.reposicao; T.estado.reposicao = []; for (const s of ['[data-rep-apaga]', '[data-rep-dmenu]', '[data-rep]', '[data-rep-dias="1"]']) document.querySelector('#repLista ' + s).click();
          document.querySelector('#repLista [data-rep]').dispatchEvent(new MouseEvent('contextmenu', {bubbles: true})); T.REP_EDIT = 'rep9'; el('repApagar').click(); T.REP_EDIT = null; await dorme(30); const r = [!!T.JN, !!T.SELL]; T.estado.reposicao = v; return r; }""")
        check(r == [False, False], f"os toques num item que já saiu ({r})")


async def a_janela():
    async with tela(config=dict(CFG, reposicao=CASA[:2]), respostas={"GET api/reposicao/fontes": (200, FONTES)}) as (pg, api):
        await com_fotos(pg)
        await pg.evaluate(ABRE)
        fonte = "(v) => { const s = el('repFonte'); if (![...s.options].some((o) => o.value === v)) s.add(new Option(v, v)); s.value = v; s.dispatchEvent(new Event('change')); }"
        # um consumível com foto: o A cada vem com a duração dele e o item guarda a foto
        r = await pg.evaluate("async () => { T.abreRep(null); (" + fonte + ")('inventario|Sabão Coral 2 L'); el('repVarios').click(); const a = [el('repCada').value, el('repUn').value, document.querySelectorAll('.rep-vario').length]; const m = await aviso(() => el('repForm').requestSubmit()); const x = T.estado.reposicao[2]; return a.concat([m, x.origem, x.foto, !!T.JN]); }")
        check(r == ["45", "dia", 1, '"Sabão Coral 2 L" volta em 45 dias', "inventario", "c1", False], f"um consumível na Nova reposição ({r})")
        # vários: um que já está, dois que já estão, todos repetidos e o que não cabe
        varios = """async (nomes) => { T.abreRep(null); T.REP_VARIOS = nomes.map((n) => ({nome: n, origem: ''})); T.pintaVarios(); const m = await aviso(() => el('repForm').requestSubmit()); const r = [m, T.estado.reposicao.length]; if (T.JN) { T.repEditar(null); T.fechaJanela(); await quieto(); } return r; }"""
        for nomes, frase, n in ((["Vela", "Luva"], '"Luva" volta em 30 dias (1 já estava na reposição)', 4), (["Vela", "Luva", "Rolha", "Fita"], "2 itens adicionados (2 já estavam na reposição)", 6), (["Vela", "Fita"], "Esses itens já estão na reposição.", 6)):
            r = await pg.evaluate(varios, nomes)
            check(r == [frase, n], f"vários de uma vez ({r})")
        r = await pg.evaluate("async () => { while (T.estado.reposicao.length < 199) T.estado.reposicao.push({id: 'x' + T.estado.reposicao.length, nome: 'Item ' + T.estado.reposicao.length, cada: 9, unidade: 'dia', desde: T.hojeSP()}); return (" + varios + ")(['Um', 'Dois']); }")
        check(r == ['"Um" volta em 30 dias', 200], f"só o que cabe ({r})")
        r = await pg.evaluate(varios, ["Dois"])
        check(r == ["A reposição chegou a 200 itens.", 200], f"cheia ({r})")
        r = await pg.evaluate("async () => { T.abreRep(null); el('repNome').value = 'Três'; const m = await aviso(() => el('repForm').requestSubmit()); T.repEditar(null); T.fechaJanela(); await quieto(); T.REP_COMP = {produto: 'Três', em: T.hojeSP(), rep: null, con: null, n: 0, un: 'dia'}; return [m, await aviso(() => T.repEscolheDur(1, 'mes'))]; }")
        check(r == ["A reposição chegou a 200 itens.", "A Reposição chegou a 200 itens."], f"cheia, pelos outros caminhos ({r})")
        # mudar o que é do remédio para um nome da pessoa: deixa de ser de lá; um ano conta 365 dias para o InventarIA
        r = await pg.evaluate("""async () => { T.estado.reposicao = [{id: 'r1', nome: 'Vitamina do Beto', cada: 30, unidade: 'dia', desde: T.hojeSP(), origem: 'cronologia'}]; T.abreRep(T.estado.reposicao[0]); muda('#repNome', 'Vitamina da Ana'); const m = await aviso(() => el('repForm').requestSubmit());
          return [m, T.estado.reposicao[0].origem || '']; }""")
        check(r == ["Salvo", ""], f"o nome mudado à mão ({r})")
        api.pedidos.clear()
        api.respostas["POST api/reposicao/comprado"] = (200, {"dura_ate": dia(365)})
        r = await pg.evaluate("async () => { T.repComprou('Esponja'); const m = await aviso(() => T.repEscolheDur(12, 'mes')); await dorme(80); return [m, T.consDe('Esponja').dura_ate, T.invNaFila().length]; }")
        check(r[0].startswith('"Esponja" volta em ') and r[1] == dia(365) and r[2] == 0, f"comprado, para um ano ({r})")


async def o_agora():
    """O cartão do Agora com o que acaba no InventarIA: a ordem, a foto que falha, o abrir lá e o Pôr todos."""
    listas = {"opcoes": {"listas": True}, "listas": [{"id": "feira", "nome": "Feira", "padrao": True, "comprados": []}, {"id": "casa", "nome": "Casa", "comprados": []}]}
    async with tela(config=dict(CFG, reposicao=[], **listas), respostas={"GET api/reposicao/fontes": (200, FONTES)}) as (pg, _api):
        await com_fotos(pg)
        await pg.evaluate("async () => { T.irPara('lista'); await ate(() => T.REP_F); T.pintaReposicao(); await ate(() => !el('invAgora').hidden); }")
        r = await pg.evaluate("() => [txt('#invAgoraN'), [...document.querySelectorAll('#invAgoraLista .rep-txt')].map((x) => x.textContent), document.querySelectorAll('#invAgoraLista a.rep-ln').length]")
        check(r[0] == "3 itens" and [x.split("Acaba")[0] for x in r[1]] == ["Álcool", "Amaciante", "Esponja"] and r[1][0] == "ÁlcoolAcaba hoje" and r[2] == 1, f"o que acaba, do mais perto; no mesmo dia, pelo nome ({r})")
        r = await pg.evaluate("async () => { const m = await aviso(() => document.querySelector('[data-inv-por=\"Esponja\"]').click()), a = el('invAgoraTodos').hidden; T.estado.listas.push({id: 'x', nome: 'X', comprados: []}); T.ui.listaAtual = 'casa'; T.tudo(); const m2 = await aviso(() => T.porTodos(['Esponja'])); const it = T.estado.lista[0]; return [m, a, m2, it.listas, T.estado.lista.length]; }")
        check(r == ['"Esponja" entrou em Feira', False, "1 item entrou em Casa", ["feira", "casa"], 1], f"numa lista e na outra ({r})")
        r = await pg.evaluate("""async () => { const c = T.estado.listas.filter((l) => l.id === 'casa')[0]; c.comprados = ['esponja', 'outro']; const m = await aviso(() => T.porTodos(['Esponja'])); const a = c.comprados.slice(); const m2 = await aviso(() => T.porOuTira('Esponja')); const b = T.estado.lista[0].listas.slice(); T.ui.listaAtual = 'feira'; const m3 = await aviso(() => T.porOuTira('Esponja')); T.porTodos([]);
          return [m, a, m2, b, m3, T.estado.lista.length]; }""")
        check(r == ["1 item entrou em Casa", ["outro"], '"Esponja" saiu de Casa', ["feira"], '"Esponja" saiu de Feira', 0], f"o comprado volta a faltar; tirar de uma e da última ({r})")
        # sem lista nenhuma aberta para pôr
        r = await pg.evaluate("async () => { T.estado.listas = []; return [await aviso(() => T.porOuTira('Esponja')), await aviso(() => T.porTodos(['Esponja']))]; }")
        check(r == ["Crie uma lista para pôr itens."] * 2, f"sem lista ({r})")


async def o_aviso():
    """O InventarIA avisado da compra: sem conexão, espera e vai de novo; com o motivo de lá, a frase diz."""
    async with tela(config=dict(CFG, reposicao=[]), respostas={"GET api/reposicao/fontes": (200, FONTES), "POST api/reposicao/comprado": em_ordem((502, {}), (200, {"aviso": "O InventarIA está desligado."}))}) as (pg, _api):
        await pg.evaluate("async () => { await ate(() => T.REP_F); T.pintaReposicao(); }")
        r = await pg.evaluate("async () => { T.repComprou('Esponja'); await quieto(); await ate(() => !T.INV_VAI); const a = [T.invNaFila().length, txt('#repComprouTxt')]; clearTimeout(T.invT); T.mandaInv(); await ate(() => !T.invNaFila().length); return a.concat([T.invNaFila().length, txt('#repComprouTxt')]); }")
        check(r[0] == 1 and "o InventarIA mostra até quando dura" in r[1] and r[2] == 0 and "O InventarIA está desligado." in r[3], f"o aviso que esperou ({r})")
        # o Desfazer: o consumível volta à data de antes; o que não tinha data fica sem ela
        r = await pg.evaluate("() => { const c = T.consDe('Esponja'); T.inventariaDisse({rota: 'desfeito', corpo: {nome: 'Esponja', dura_ate: '2026-12-31'}}, {ok: true}); const a = c.dura_ate; T.inventariaDisse({rota: 'desfeito', corpo: {nome: 'Esponja', dura_ate: ''}}, {aviso: 'x'}); return [a, 'dura_ate' in c]; }")
        check(r == ["2026-12-31", False], f"o Desfazer da compra ({r})")


async def main():
    for f in (a_lista, a_janela, o_agora, o_aviso):
        await f()


asyncio.run(main())
resumo()
