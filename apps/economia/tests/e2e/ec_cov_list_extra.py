# A cobertura da tela: o que muda a lista e o que o servidor recusa: limpar os preços de um item, o Quanto pagou? (sem loja, sem
# conexão, desfeito no meio), as listas prontas, quem abre o app, as Novidades e as contagens de um só. O servidor é de mentira.
import asyncio

from base_e2e import check, resumo
from ec_cov_route_plan_more import casa, item
from states import tela

SEM_REDE = (None, {})


async def limpar_precos():
    itens = [item("Arroz", {"azul": 10, "verde": 12}), item("Vela", {"azul": 3})]
    d = casa(itens, [{"produto": "Arroz", "escolha": {"rede": "verde", "q": None, "obs": ""}}, {"produto": "Vela"}])
    d["ofertas"]["relatorio"] = {"sem_preco": ["Arroz", "Pilha"], "sugestoes": {"Arroz": ["Arroz de Exemplo"], "Pilha": ["Pilha AA"]}}
    async with tela(**d, estado={"parecidos": {"Arroz": [], "Vela": []}, "similares": {"Arroz": []}}) as (pg, api):
        toca = "async () => { T.irPara('lista'); T.tudo(); return [await aviso(() => document.querySelector('[data-limpar-preco=\"0\"]').click()), T.precosDe('Arroz').length, !!T.estado.lista[0].escolha]; }"
        for resposta, frase in (((500, {}), "Não consegui limpar. Tente de novo."), ((409, {"erro": "Espere a busca terminar."}), "Espere a busca terminar."), (SEM_REDE, "Sem conexão com o Home Assistant. Tente de novo.")):
            api.respostas["POST api/limpar-preco"] = resposta
            r = await pg.evaluate(toca)
            check(r == [frase, 2, True], f"recusado, os preços e a escolha ficam ({r})")
        api.respostas["POST api/limpar-preco"] = (200, {"ok": True})
        r = await pg.evaluate(toca)
        check(r == ["Preços limpos: Arroz", 0, False], f"limpar os preços ({r})")
        r = await pg.evaluate("() => [T.D.relatorio.sem_preco, Object.keys(T.D.relatorio.sugestoes), Object.keys(T.SIM_SALVOS), T.precosDe('Vela').length]")
        check(r == [["Pilha"], ["Pilha"], [], 1], f"só o que é dele sai ({r})")
        check(any(m == "PUT" and "config" in c for m, c in api.pedidos), "a escolha que saiu foi gravada")


PAGA = """async (o) => { T.irPara('lista'); T.tudo(); T.abrePago(T.pagoDoItem(T.estado.lista[o.i || 0])); await dorme(40);
  if (o.loja != null) document.querySelector(`[data-ploja="${o.loja}"]`).click(); if (o.outra != null) el('pagoOutra').value = o.outra; if (o.preco != null) muda('#pagoPreco', o.preco);
  const m = await aviso(() => el('pagoSalvar').click()); return [m, el('pagoErro') && !el('pagoErro').hidden ? txt('#pagoErro') : '']; }"""


async def quanto_pagou():
    itens = [item("Arroz", {"azul": 10, "verde": 12})]
    d = casa(itens, [{"produto": "Arroz", "qtd": 2, "escolha": {"rede": "verde", "q": None, "obs": ""}}, {"produto": "Coisa rara"}])
    async with tela(**d) as (pg, api):
        r = await pg.evaluate("() => { const c = T.pagoDoItem(T.estado.lista[0]); return [c.loja, c.precos, c.n]; }")
        check(r == ["verde", {"azul": 10, "verde": 12}, 2], f"começa na loja escolhida ({r})")
        for o, frase in (({"preco": ""}, "Escreva quanto pagou, em reais."), ({"loja": "", "outra": "  ", "preco": "9"}, "Escreva o nome da loja.")):
            r = await pg.evaluate(PAGA, o)
            check(r[1] == frase, f"falta dizer ({r})")
            await pg.evaluate("async () => { T.JN.foto = null; T.fechaJanela(); await dorme(60); }")
        api.respostas["POST api/pago"] = (400, {"erro": "Preço alto demais."})
        r = await pg.evaluate(PAGA, {"loja": "azul", "preco": "9,50"})
        check(r[1] == "Preço alto demais." and await pg.evaluate("() => !el('pagoSalvar').disabled"), f"o servidor recusou: a janela fica ({r})")
        # sem conexão, espera na fila; a fila manda quando ela volta
        api.respostas["POST api/pago"] = SEM_REDE
        r = await pg.evaluate("async () => [await aviso(() => el('pagoSalvar').click()), T.pagosNaFila().map((x) => x.corpo.itens[0].preco)]")
        check(r == ["Sem conexão. O preço vai quando a conexão voltar.", [9.5]], f"sem conexão ({r})")
        r = await pg.evaluate("async () => { clearTimeout(T.pagoT); T.pagoT = null; T.mandaPagos(); await ate(() => !T.PAGO_VAI); const p = T.pagoT != null; clearTimeout(T.pagoT); return [T.pagosNaFila().length, p]; }")
        check(r == [1, True], f"ainda sem conexão, tenta depois ({r})")
        api.respostas["POST api/pago"] = (200, {"id": "p1"})
        # desfeito enquanto ia: o que o servidor guardou sai de lá
        r = await pg.evaluate("async () => { T.mandaPagos(); T.desfazPago({k: T.pagosNaFila()[0].k}); await ate(() => !T.PAGO_VAI && !T.pagosNaFila().length); await quieto(); return T.pagosNaFila().length; }")
        check(r == 0 and api.corpos("POST api/pago")[-1] == {"desfazer": "p1"}, f"desfeito no meio ({api.corpos('POST api/pago')[-2:]})")
        # o servidor recusa o Desfazer: a pessoa vê
        api.respostas["POST api/pago"] = (500, {})
        check(await pg.evaluate("async () => aviso(() => T.desfazPago({id: 'p1'}))") == "Não consegui guardar o preço. Tente de novo.", "o Desfazer recusado")
        # fechada enquanto gravava: não fica guardado
        api.respostas["POST api/pago"] = (200, {"id": "p2"})
        await pg.evaluate("async () => { T.irPara('lista'); T.abrePago(T.pagoDoItem(T.estado.lista[0])); await dorme(40); muda('#pagoPreco', '7'); el('pagoSalvar').click(); T.PAGO = null; await quieto(); await dorme(60); }")
        check(api.corpos("POST api/pago")[-1] == {"desfazer": "p2"}, "fechada no meio, o preço não fica")
        # sem loja nenhuma no bairro: o campo do nome, livre
        r = await pg.evaluate("""async () => { T.D.categorias = []; T.indexa(); T.abrePago({nome: 'Coisa rara', itens: [{produto: 'Coisa rara', qtd: 1}], n: 1, precos: {}, loja: '', lojas: [], data: T.hojeSP(), msg: ''}); await dorme(40);
          const campo = [!!el('pagoLojas'), el('pagoOutra').hidden, document.querySelector('label[for=pagoOutra]') != null]; muda('#pagoPreco', '5'); return campo.concat(await aviso(() => el('pagoSalvar').click())); }""")
        check(r[:3] == [False, False, True] and r[3].replace("\xa0", " ") == "Coisa rara: R$ 5,00", f"sem lojas ({r})")


async def as_listas():
    d = casa([item("Arroz", {"azul": 10})], [{"produto": "Arroz", "listas": ["mensal", "festa"]}, {"produto": "Vela", "listas": ["mensal"]}], listas=[{"id": "mensal", "nome": "Mensal", "padrao": True, "comprados": ["arroz"]}, {"id": "festa", "nome": "Festa", "icone": "🎈"}], opcoes={"listas": True})
    async with tela(**d) as (pg, api):
        r = await pg.evaluate("""async () => { const r = []; T.irPara('lista'); T.ui.listaAtual = 'festa'; T.tudo(); r.push(txt('#listasExtra').includes('Começar de novo'));
          r.push(await aviso(() => document.querySelector('[data-lpadrao]').click()), T.estado.listas.map((l) => !!l.padrao)); document.querySelector('[data-lren]').click(); await dorme(40); r.push(el('listaPadrao') ? el('listaPadrao').checked : null, el('listaNome').value);
          el('listaNome').value = 'Festa da Ana'; r.push(await aviso(() => T.JN.salvar()), T.nomeLista('festa')); return r; }""")
        check(r == [False, "Festa agora é a lista padrão", [False, True], True, "Festa", "Lista salva", "Festa da Ana"], f"a padrão e o nome ({r})")
        r = await pg.evaluate("""async () => { await dorme(60); document.querySelector('[data-lmover]').click(); await dorme(40); document.querySelector('[data-lmtodos]').click(); await dorme(20); const b = txt('[data-lmok]'), m = await aviso(() => document.querySelector('[data-lmok]').click());
          return [b, m, T.estado.lista.map((i) => i.listas || [])]; }""")
        check(r[0] == "Mover 1 item" and r[1] == '"Arroz" foi para Mensal' and r[2] == [["mensal"], ["mensal"]], f"mover um ({r})")
        r = await pg.evaluate("""async () => { await dorme(60); const x = () => document.querySelector('[data-ldel]').click(); x(); await dorme(40); document.querySelector('[data-lx]').click(); await dorme(60); const fica = T.estado.listas.length; x(); await dorme(40);
          const m = await aviso(() => document.querySelector('[data-lapagar]').click()); await dorme(60); return [fica, m, T.ui.listaAtual, T.estado.listas.map((l) => l.padrao), !!document.querySelector('[data-ldel]')]; }""")
        check(r == [2, "Lista Festa da Ana apagada · Mensal agora é a padrão", "mensal", [True], False], f"apagar a padrão; a última não se apaga ({r})")
        # o Procurar similar põe e tira: o item das duas listas só sai desta
        api.respostas["GET api/nome-item"] = (200, {"nome": "Vela"})
        r = await pg.evaluate("""async () => { T.estado.listas.push({id: 'casa', nome: 'Casa'}); T.estado.lista[1].listas = ['mensal', 'casa']; T.tudo(); const toca = async () => { const b = document.createElement('button'); b.dataset.simpor = '0'; b.dataset.simNome = 'Vela Exemplo 100 g'; el('wish').appendChild(b); const m = await aviso(() => b.click()); b.remove(); return m; };
          const a = await toca(), l1 = T.estado.lista.map((i) => i.listas); const c = await toca(); return [a, l1, c]; }""")
        check(r == ['"Vela" saiu da lista', [["mensal"], ["casa"]], '"Vela" saiu da lista'], f"o similar que já está ({r})")


async def quem_abre_e_novidades():
    logins = [{"id": "u1", "nome": "Ana", "admin": True, "pode": True}, {"id": "u2", "nome": "Beto", "admin": False, "pode": False}]
    r0 = {"GET api/acesso": (500, {}), "GET api/novidades": (500, {})}
    async with tela(estado={"usuario": {"nome": "Ana", "admin": True}}, respostas=r0) as (pg, api):
        r = await pg.evaluate("async () => { T.ACESSO = null; T.irPara('mais', 'config'); T.carregaAcesso(); await ate(() => document.querySelector('[data-acesso-de-novo]')); return [txt('#opAcessoC').includes('Tentar de novo'), el('opAcesso').hidden]; }")
        check(r == [True, False], f"sem resposta, o Tentar de novo ({r})")
        api.respostas["GET api/acesso"] = (200, {"administra": True, "todos": True, "logins": logins})
        r = await pg.evaluate("async () => { document.querySelector('[data-acesso-de-novo]').click(); await ate(() => document.querySelector('[data-acesso-todos=\"\"]')); return document.querySelectorAll('#opAcessoC .pick').length; }")
        check(r == 2, f"todos da casa: sem a lista de quem ({r})")
        muda = {"todos": False, "logins": logins, "administra": True}
        api.respostas["POST api/acesso"] = (200, muda)
        r = await pg.evaluate("async () => { const a = await aviso(() => document.querySelector('[data-acesso-todos=\"\"]').click()); return [a, [...document.querySelectorAll('[data-acesso-quem]')].map((b) => [b.textContent, b.disabled])]; }")
        check(r == ["Só quem você escolher abre o EconomIA", [["Ana", True], ["Beto", False]]], f"só alguns ({r})")
        com_beto = [logins[0], dict(logins[1], pode=True)]
        api.respostas["POST api/acesso"] = (200, dict(muda, logins=com_beto))
        r = [await pg.evaluate("async () => aviso(() => document.querySelector('[data-acesso-quem=u2]').click())")]
        api.respostas["POST api/acesso"] = (200, dict(muda, logins=logins))
        r.append(await pg.evaluate("async () => aviso(() => document.querySelector('[data-acesso-quem=u2]').click())"))
        api.respostas["POST api/acesso"] = (200, dict(muda, logins=com_beto))
        r.append(await pg.evaluate("async () => { el('toastMais').click(); await ate(() => txt('#toast') === 'Desfeito'); return txt('#toast'); }"))
        check(r == ["Beto abre o EconomIA", "Beto não abre mais o EconomIA", "Desfeito"] and api.corpos("POST api/acesso")[-1] == {"todos": False, "quem": ["u2"]}, f"quem abre, e o Desfazer ({r} {api.corpos('POST api/acesso')[-1]})")
        api.respostas["POST api/acesso"] = (500, {})
        r = await pg.evaluate("async () => [await aviso(() => document.querySelector('[data-acesso-todos=\"1\"]').click()), T.ACESSO.todos]")
        check(r == ["Sem conexão com o Home Assistant. Tente de novo.", False], f"recusado, fica como estava ({r})")
        api.respostas["POST api/acesso"] = (200, dict(muda, todos=True))
        check(await pg.evaluate("async () => aviso(() => document.querySelector('[data-acesso-todos=\"1\"]').click())") == "Todos da casa abrem o EconomIA", "todos de novo")
        # as Novidades: sem resposta pede de novo; sem versões, nada; de uma versão só, sem as anteriores
        r = await pg.evaluate("async () => { T.NOVIDADES = null; T.carregaNovidades(); await ate(() => T.NOVIDADES === null); return [T.NOVIDADES, !!el('novidades')]; }")
        check(r == [None, False], f"as Novidades sem resposta ({r})")
        api.respostas["GET api/novidades"] = (200, {"versoes": []})
        await pg.evaluate("async () => { T.carregaNovidades(); await quieto(); await dorme(40); }")
        check(not await pg.evaluate("() => !!el('novidades')"), "sem versões, sem o cartão")
        api.respostas["GET api/novidades"] = (200, {"versoes": [{"versao": "1.0.0", "itens": ["**Lista**: nova", "sem par ** aqui"]}]})
        r = await pg.evaluate("async () => { T.NOVIDADES = null; T.carregaNovidades(); await ate(() => el('novidades')); return [el('novidades').querySelector('.nov-l').innerHTML.replace(/<!--.*?-->/g, ''), !!el('novAntes')]; }")
        check(r == ["<li><b>Lista</b>: nova</li><li>sem par ** aqui</li>", False], f"de uma versão só ({r})")


async def um_so():
    """As contagens de um só: «1 item saiu», «um dia», «resta 1 busca»."""
    d = casa([item("Arroz", {"azul": 10})], [{"produto": "Arroz", "compras": ["2026-11-01", "2026-11-02", "2026-11-03"]}, {"produto": "Vela"}])
    async with tela(**d) as (pg, api):
        r = await pg.evaluate("() => [1, 2, 44, 60].map(T.tempoTxt).concat([1, 2, 1500].map(T.restaTxt))")
        check(r == ["um dia", "uns 2 dias", "uns 44 dias", "uns 2 meses", "resta 1", "restam 2", "restam 1.500"], f"o tempo e o que resta ({r})")
        check("Você compra a cada ~1 dia ·" in await pg.evaluate("() => { T.irPara('lista'); T.tudo(); return txt('#wish'); }"), "compra todo dia")
        r = await pg.evaluate("async () => { T.entraSel('vela'); await dorme(40); T.abreAlt(); await dorme(40); const t = txt('#jnTitTxt'); return [t, await aviso(() => el('selRemover').click()), T.estado.lista.map((i) => i.produto)]; }")
        check(r == ["Alterar 1 item", "1 item saiu da lista e ficou no histórico", ["Arroz"]], f"tirar um ({r})")
        await pg.evaluate("async () => { T.saiSel(); await dorme(60); T.DIRETAS = [{nome: 'Mercado Azul', atende: false}]; return true; }")
        api.respostas["GET api/lojas-diretas"] = (200, {"lojas": [{"nome": "Mercado Azul", "atende": False}]})
        r = await pg.evaluate("async () => { T.irPara('mais', 'config'); T.carregaDiretas(); await ate(() => !el('opDiretasSt').textContent.startsWith('Verificando')); return el('opDiretasSt').textContent; }")
        check(r == "0 de 1 loja com preço direto.", f"de uma loja só ({r})")


async def main():
    await limpar_precos()
    await quanto_pagou()
    await as_listas()
    await quem_abre_e_novidades()
    await um_so()


if __name__ == "__main__":
    asyncio.run(main())
    resumo()
