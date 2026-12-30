# A cobertura da tela: o que muda a lista e o que o servidor recusa: limpar os preços de um item, o Quanto pagou? (sem loja, sem
# conexão, desfeito no meio), as listas prontas, quem abre o app, as Novidades e as contagens de um só. O servidor é de mentira.
import asyncio

from base_e2e import check, summary
from ec_cov_route_plan_more import home, item
from states import screen

NO_NETWORK = (None, {})


async def clear_prices():
    items = [item("Arroz", {"azul": 10, "verde": 12}), item("Vela", {"azul": 3})]
    d = home(items, [{"produto": "Arroz", "escolha": {"rede": "verde", "q": None, "obs": ""}}, {"produto": "Vela"}])
    d["offers"]["relatorio"] = {"sem_preco": ["Arroz", "Pilha"], "sugestoes": {"Arroz": ["Arroz de Exemplo"], "Pilha": ["Pilha AA"]}}
    async with screen(**d, state={"parecidos": {"Arroz": [], "Vela": []}, "similares": {"Arroz": []}}) as (pg, api):
        plays = "async () => { T.goTo('lista'); T.everything(); return [await aviso(() => document.querySelector('[data-limpar-preco=\"0\"]').click()), T.pricesOf('Arroz').length, !!T.state.lista[0].escolha]; }"
        for response, sentence in (((500, {}), "Não consegui limpar. Tente de novo."), ((409, {"erro": "Espere a busca terminar."}), "Espere a busca terminar."), (NO_NETWORK, "Sem conexão com o Home Assistant. Tente de novo.")):
            api.responses["POST api/limpar-preco"] = response
            r = await pg.evaluate(plays)
            check(r == [sentence, 2, True], f"recusado, os preços e a escolha ficam ({r})")
        api.responses["POST api/limpar-preco"] = (200, {"ok": True})
        r = await pg.evaluate(plays)
        check(r == ["Preços limpos: Arroz", 0, False], f"limpar os preços ({r})")
        r = await pg.evaluate("() => [T.D.relatorio.sem_preco, Object.keys(T.D.relatorio.sugestoes), Object.keys(T.SAVED_YES), T.pricesOf('Vela').length]")
        check(r == [["Pilha"], ["Pilha"], [], 1], f"só o que é dele sai ({r})")
        check(any(m == "PUT" and "config" in c for m, c in api.requests), "a escolha que saiu foi gravada")


PAID_ONE = """async (o) => { T.goTo('lista'); T.everything(); T.openPaid(T.itemPaid(T.state.lista[o.i || 0])); await dorme(40);
  if (o.loja != null) document.querySelector(`[data-ploja="${o.loja}"]`).click(); if (o.outra != null) el('paid-other').value = o.outra; if (o.preco != null) muda('#paid-price', o.preco);
  const m = await aviso(() => el('paid-save').click()); return [m, el('paid-error') && !el('paid-error').hidden ? txt('#paid-error') : '']; }"""


async def how_much_paid():
    items = [item("Arroz", {"azul": 10, "verde": 12})]
    d = home(items, [{"produto": "Arroz", "qtd": 2, "escolha": {"rede": "verde", "q": None, "obs": ""}}, {"produto": "Coisa rara"}])
    async with screen(**d) as (pg, api):
        r = await pg.evaluate("() => { const c = T.itemPaid(T.state.lista[0]); return [c.loja, c.precos, c.n]; }")
        check(r == ["verde", {"azul": 10, "verde": 12}, 2], f"começa na loja escolhida ({r})")
        for o, sentence in (({"preco": ""}, "Escreva quanto pagou, em reais."), ({"loja": "", "outra": "  ", "preco": "9"}, "Escreva o nome da loja.")):
            r = await pg.evaluate(PAID_ONE, o)
            check(r[1] == sentence, f"falta dizer ({r})")
            await pg.evaluate("async () => { T.DLG.foto = null; T.closeDialog(); await dorme(60); }")
        api.responses["POST api/pago"] = (400, {"erro": "Preço alto demais."})
        r = await pg.evaluate(PAID_ONE, {"loja": "azul", "preco": "9,50"})
        check(r[1] == "Preço alto demais." and await pg.evaluate("() => !el('paid-save').disabled"), f"o servidor recusou: a janela fica ({r})")
        # sem conexão, espera na fila; a fila manda quando ela volta
        api.responses["POST api/pago"] = NO_NETWORK
        r = await pg.evaluate("async () => [await aviso(() => el('paid-save').click()), T.paidInQueue().map((x) => x.corpo.itens[0].preco)]")
        check(r == ["Sem conexão. O preço vai quando a conexão voltar.", [9.5]], f"sem conexão ({r})")
        r = await pg.evaluate("async () => { clearTimeout(T.paidT); T.paidT = null; T.sendPaid(); await ate(() => !T.PAID_GOES); const p = T.paidT != null; clearTimeout(T.paidT); return [T.paidInQueue().length, p]; }")
        check(r == [1, True], f"ainda sem conexão, tenta depois ({r})")
        api.responses["POST api/pago"] = (200, {"id": "p1"})
        # desfeito enquanto ia: o que o servidor guardou sai de lá
        r = await pg.evaluate("async () => { T.sendPaid(); T.undoPaid({k: T.paidInQueue()[0].k}); await ate(() => !T.PAID_GOES && !T.paidInQueue().length); await quieto(); return T.paidInQueue().length; }")
        check(r == 0 and api.bodies("POST api/pago")[-1] == {"desfazer": "p1"}, f"desfeito no meio ({api.bodies('POST api/pago')[-2:]})")
        # o servidor recusa o Desfazer: a pessoa vê
        api.responses["POST api/pago"] = (500, {})
        check(await pg.evaluate("async () => aviso(() => T.undoPaid({id: 'p1'}))") == "Não consegui guardar o preço. Tente de novo.", "o Desfazer recusado")
        # fechada enquanto gravava: não fica guardado
        api.responses["POST api/pago"] = (200, {"id": "p2"})
        await pg.evaluate("async () => { T.goTo('lista'); T.openPaid(T.itemPaid(T.state.lista[0])); await dorme(40); muda('#paid-price', '7'); el('paid-save').click(); T.PAID = null; await quieto(); await dorme(60); }")
        check(api.bodies("POST api/pago")[-1] == {"desfazer": "p2"}, "fechada no meio, o preço não fica")
        # sem loja nenhuma no bairro: o campo do nome, livre
        r = await pg.evaluate("""async () => { T.D.categorias = []; T.indexes(); T.openPaid({nome: 'Coisa rara', itens: [{produto: 'Coisa rara', qtd: 1}], n: 1, precos: {}, loja: '', lojas: [], data: T.todayISO(), msg: ''}); await dorme(40);
          const campo = [!!el('paid-stores'), el('paid-other').hidden, document.querySelector('label[for=paid-other]') != null]; muda('#paid-price', '5'); return campo.concat(await aviso(() => el('paid-save').click())); }""")
        check(r[:3] == [False, False, True] and r[3].replace("\xa0", " ") == "Coisa rara: R$ 5,00", f"sem lojas ({r})")


async def the_lists():
    d = home([item("Arroz", {"azul": 10})], [{"produto": "Arroz", "listas": ["mensal", "festa"]}, {"produto": "Vela", "listas": ["mensal"]}], listas=[{"id": "mensal", "nome": "Mensal", "padrao": True, "comprados": ["arroz"]}, {"id": "festa", "nome": "Festa", "icone": "🎈"}], opcoes={"listas": True})
    async with screen(**d) as (pg, api):
        r = await pg.evaluate("""async () => { const r = []; T.goTo('lista'); T.ui.listaAtual = 'festa'; T.everything(); r.push(txt('#lists-extra').includes('Começar de novo'));
          r.push(await aviso(() => document.querySelector('[data-lpadrao]').click()), T.state.listas.map((l) => !!l.padrao)); document.querySelector('[data-lren]').click(); await dorme(40); r.push(el('list-default') ? el('list-default').checked : null, el('list-name').value);
          el('list-name').value = 'Festa da Ana'; r.push(await aviso(() => T.DLG.salvar()), T.listName('festa')); return r; }""")
        check(r == [False, "Festa agora é a lista padrão", [False, True], True, "Festa", "Lista salva", "Festa da Ana"], f"a padrão e o nome ({r})")
        r = await pg.evaluate("""async () => { await dorme(60); document.querySelector('[data-lmover]').click(); await dorme(40); document.querySelector('[data-lmtodos]').click(); await dorme(20); const b = txt('[data-lmok]'), m = await aviso(() => document.querySelector('[data-lmok]').click());
          return [b, m, T.state.lista.map((i) => i.listas || [])]; }""")
        check(r[0] == "Mover 1 item" and r[1] == '"Arroz" foi para Mensal' and r[2] == [["mensal"], ["mensal"]], f"mover um ({r})")
        r = await pg.evaluate("""async () => { await dorme(60); const x = () => document.querySelector('[data-ldel]').click(); x(); await dorme(40); document.querySelector('[data-lx]').click(); await dorme(60); const fica = T.state.listas.length; x(); await dorme(40);
          const m = await aviso(() => document.querySelector('[data-lapagar]').click()); await dorme(60); return [fica, m, T.ui.listaAtual, T.state.listas.map((l) => l.padrao), !!document.querySelector('[data-ldel]')]; }""")
        check(r == [2, "Lista Festa da Ana apagada · Mensal agora é a padrão", "mensal", [True], False], f"apagar a padrão; a última não se apaga ({r})")
        # o Procurar similar põe e tira: o item das duas listas só sai desta
        api.responses["GET api/nome-item"] = (200, {"nome": "Vela"})
        r = await pg.evaluate("""async () => { T.state.listas.push({id: 'casa', nome: 'Casa'}); T.state.lista[1].listas = ['mensal', 'casa']; T.everything(); const toca = async () => { const b = document.createElement('button'); b.dataset.simpor = '0'; b.dataset.simNome = 'Vela Exemplo 100 g'; el('wish').appendChild(b); const m = await aviso(() => b.click()); b.remove(); return m; };
          const a = await toca(), l1 = T.state.lista.map((i) => i.listas); const c = await toca(); return [a, l1, c]; }""")
        check(r == ['"Vela" saiu da lista', [["mensal"], ["casa"]], '"Vela" saiu da lista'], f"o similar que já está ({r})")


async def who_opens_and_news():
    logins = [{"id": "u1", "nome": "Ana", "admin": True, "pode": True}, {"id": "u2", "nome": "Beto", "admin": False, "pode": False}]
    r0 = {"GET api/acesso": (500, {}), "GET api/novidades": (500, {})}
    async with screen(state={"usuario": {"nome": "Ana", "admin": True}}, responses=r0) as (pg, api):
        r = await pg.evaluate("async () => { T.ACCESS = null; T.goTo('mais', 'config'); T.loadsAccess(); await ate(() => document.querySelector('[data-acesso-de-novo]')); return [txt('#option-access-c').includes('Tentar de novo'), el('opAcesso').hidden]; }")
        check(r == [True, False], f"sem resposta, o Tentar de novo ({r})")
        api.responses["GET api/acesso"] = (200, {"administra": True, "todos": True, "logins": logins})
        r = await pg.evaluate("async () => { document.querySelector('[data-acesso-de-novo]').click(); await ate(() => document.querySelector('[data-acesso-todos=\"\"]')); return document.querySelectorAll('#option-access-c .pick').length; }")
        check(r == 2, f"todos da casa: sem a lista de quem ({r})")
        change = {"todos": False, "logins": logins, "administra": True}
        api.responses["POST api/acesso"] = (200, change)
        r = await pg.evaluate("async () => { const a = await aviso(() => document.querySelector('[data-acesso-todos=\"\"]').click()); return [a, [...document.querySelectorAll('[data-acesso-quem]')].map((b) => [b.textContent, b.disabled])]; }")
        check(r == ["Só quem você escolher abre o EconomIA", [["Ana", True], ["Beto", False]]], f"só alguns ({r})")
        with_beto = [logins[0], dict(logins[1], pode=True)]
        api.responses["POST api/acesso"] = (200, dict(change, logins=with_beto))
        r = [await pg.evaluate("async () => aviso(() => document.querySelector('[data-acesso-quem=u2]').click())")]
        api.responses["POST api/acesso"] = (200, dict(change, logins=logins))
        r.append(await pg.evaluate("async () => aviso(() => document.querySelector('[data-acesso-quem=u2]').click())"))
        api.responses["POST api/acesso"] = (200, dict(change, logins=with_beto))
        r.append(await pg.evaluate("async () => { el('toast-more').click(); await ate(() => txt('#toast') === 'Desfeito'); return txt('#toast'); }"))
        check(r == ["Beto abre o EconomIA", "Beto não abre mais o EconomIA", "Desfeito"] and api.bodies("POST api/acesso")[-1] == {"todos": False, "quem": ["u2"]}, f"quem abre, e o Desfazer ({r} {api.bodies('POST api/acesso')[-1]})")
        api.responses["POST api/acesso"] = (500, {})
        r = await pg.evaluate("async () => [await aviso(() => document.querySelector('[data-acesso-todos=\"1\"]').click()), T.ACCESS.todos]")
        check(r == ["Sem conexão com o Home Assistant. Tente de novo.", False], f"recusado, fica como estava ({r})")
        api.responses["POST api/acesso"] = (200, dict(change, todos=True))
        check(await pg.evaluate("async () => aviso(() => document.querySelector('[data-acesso-todos=\"1\"]').click())") == "Todos da casa abrem o EconomIA", "todos de novo")
        # as Novidades: sem resposta pede de novo; sem versões, nada; de uma versão só, sem as anteriores
        r = await pg.evaluate("async () => { T.NEWS_ITEMS = null; T.loadsNews(); await ate(() => T.NEWS_ITEMS === null); return [T.NEWS_ITEMS, !!el('novidades')]; }")
        check(r == [None, False], f"as Novidades sem resposta ({r})")
        api.responses["GET api/novidades"] = (200, {"versoes": []})
        await pg.evaluate("async () => { T.loadsNews(); await quieto(); await dorme(40); }")
        check(not await pg.evaluate("() => !!el('novidades')"), "sem versões, sem o cartão")
        api.responses["GET api/novidades"] = (200, {"versoes": [{"versao": "1.0.0", "itens": ["**Lista**: nova", "sem par ** aqui"]}]})
        r = await pg.evaluate("async () => { T.NEWS_ITEMS = null; T.loadsNews(); await ate(() => el('novidades')); return [el('novidades').querySelector('.news-l').innerHTML.replace(/<!--.*?-->/g, ''), !!el('novAntes')]; }")
        check(r == ["<li><b>Lista</b>: nova</li><li>sem par ** aqui</li>", False], f"de uma versão só ({r})")


async def only_one_item():
    """As contagens de um só: «1 item saiu», «um dia», «resta 1 busca»."""
    d = home([item("Arroz", {"azul": 10})], [{"produto": "Arroz", "compras": ["2026-11-01", "2026-11-02", "2026-11-03"]}, {"produto": "Vela"}])
    async with screen(**d) as (pg, api):
        r = await pg.evaluate("() => [1, 2, 44, 60].map(T.timeTxt).concat([1, 2, 1500].map(T.remainingTxt))")
        check(r == ["um dia", "uns 2 dias", "uns 44 dias", "uns 2 meses", "resta 1", "restam 2", "restam 1.500"], f"o tempo e o que resta ({r})")
        check("Você compra a cada ~1 dia ·" in await pg.evaluate("() => { T.goTo('lista'); T.everything(); return txt('#wish'); }"), "compra todo dia")
        r = await pg.evaluate("async () => { T.enterSel('vela'); await dorme(40); T.openAlt(); await dorme(40); const t = txt('#window-heading-txt'); return [t, await aviso(() => el('sel-remove').click()), T.state.lista.map((i) => i.produto)]; }")
        check(r == ["Alterar 1 item", "1 item saiu da lista e ficou no histórico", ["Arroz"]], f"tirar um ({r})")
        await pg.evaluate("async () => { T.leaveSel(); await dorme(60); T.DIRECT_ONES = [{nome: 'Mercado Azul', atende: false}]; return true; }")
        api.responses["GET api/lojas-diretas"] = (200, {"lojas": [{"nome": "Mercado Azul", "atende": False}]})
        r = await pg.evaluate("async () => { T.goTo('mais', 'config'); T.loadsDirect(); await ate(() => !el('option-direct-st').textContent.startsWith('Verificando')); return el('option-direct-st').textContent; }")
        check(r == "0 de 1 loja com preço direto.", f"de uma loja só ({r})")


async def main():
    await clear_prices()
    await how_much_paid()
    await the_lists()
    await who_opens_and_news()
    await only_one_item()


if __name__ == "__main__":
    asyncio.run(main())
    summary()
