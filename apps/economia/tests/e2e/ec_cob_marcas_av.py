# A cobertura da tela: o Escolher a marca (e o genérico), o Avaliar, o «Esse preço está bom?», a escolha da IA que reconhece o
# produto e o Apagar de cada chave, em cada resposta do servidor: na fila, com erro, sem nada, recusada e sem conexão. A lista que
# chega de novo não tira o que se escreve no Procurar nem o cursor. O servidor é de mentira; tudo inventado.
import asyncio

from api_falsa import em_ordem
from base_e2e import check, resumo
from estados import tela

LISTA = [{"produto": "Café", "compras": ["2026-10-01"], "listas": ["feira"]}, {"produto": "Leite", "compras": []}, {"produto": "Remédio da Ana 50 mg", "compras": []}]
CFG = {"lista": LISTA, "sync": {"ativo": False}, "usar_ia": True, "historico": [], "opcoes": {"listas": True}, "listas": [{"id": "feira", "nome": "Feira", "padrao": True, "comprados": ["cafe"]}]}
SEM = "Sem conexão com o Home Assistant. Tente de novo."
LINHAS = [{"chave": "a", "nome": "Café Serra Azul 500 g", "marca": "Serra Azul", "loja": "Mercado Sol", "lojas": 3, "preco": 18.5, "quantidade": 0.5, "unidade": "kg", "por_unidade": 37, "contra": 0, "foto": "0123456789abcdef"},
          {"chave": "b", "nome": "Café em cápsulas", "marca": "Vale Verde", "loja": "Mercado Serra", "preco": 20, "quantidade": 10, "unidade": "un", "por_unidade": 2, "contra": 12, "odiado": {"nome": "Café em cápsulas"}},
          {"chave": "c", "nome": "Leite", "loja": "Mercado Serra", "preco": 5}]
PRONTO = {"estado": "pronto", "em": "2026-12-01T10:00:00-03:00", "lojas": ["Mercado Sol", "Mercado Serra"], "linhas": LINHAS, "gostos": True}
FOTO = '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40"><rect width="40" height="40"/></svg>'
CORPO = "txt('#jnCorpo').replace(/\\u00a0/g, ' ')"


DESFAZ = "(async () => { el('gostoDesfazer').click(); await ate(() => !el('toast').hidden && !el('gostoDesfazer')); return txt('#toast'); })()"


async def as_marcas():
    async with tela(config=CFG) as (pg, api):
        await pg.route("**/api/marcas/foto*", lambda r: r.fulfill(body=FOTO, content_type="image/svg+xml"))
        # o Buscar item que não começa vira o Buscar preço
        for resposta in ((500, {}), (400, {"erro": "Sem CEP."}), (None, {})):
            api.respostas["POST api/marcas"] = resposta
            api.pedidos.clear()
            await pg.evaluate("async () => { T.BUSCA_IT = {}; T.buscarItem('Café'); await quieto(); await dorme(50); T.BUSCA_IT = {}; }")
            check(("POST", "api/buscar-itens") in api.pedidos, f"o Escolher a marca não abriu ({resposta[0]}): busca o preço ({api.pedidos})")
        # o que a janela diz em cada estado
        troca = {"produto": "Remédio da Ana 50 mg", "receita": True}
        casos = [({"estado": "fila"}, None, ["Na fila: a busca das marcas de Café começa quando a de agora terminar."], True), ({"estado": "buscando"}, None, ["Buscando café nas lojas"], True),
                 ({"estado": "erro"}, None, ["A busca falhou. Tente de novo."], False), ({"estado": "erro", "msg": "O site caiu."}, None, ["O site caiu."], False),
                 (dict(PRONTO, linhas=[], lojas=["Mercado Sol"]), None, ["Não achei Café nas lojas com busca no site (Mercado Sol). Tente com outro nome."], False), (dict(PRONTO, linhas=[], lojas=None), None, ["Não achei Café nas lojas com busca no site. Tente com outro nome."], False),
                 (dict(PRONTO, linhas=[]), troca, ["Não achei um genérico igual nas lojas com busca no site (Mercado Sol, Mercado Serra)."], False),
                 (PRONTO, None, ["no lugar de «Café»", "Vale Verde", "10 unidades · Vale Verde · Mercado Serra", "R$ 2,00/un.", "+12% por unidade", "o menor por quilo", "Mercado Sol e mais 2", "Vocês não gostam"], False), (dict(PRONTO, gostos=False), troca, ["no lugar de «Remédio da Ana 50 mg»", "Com receita, a troca é com o farmacêutico"], False), (None, None, [], False)]
        for dado, tr, frases, parado in casos:
            r = await pg.evaluate("async ([d, t]) => { T.abreMarcas('Café', d || {}, t); const r = [" + CORPO + ", document.querySelector('[data-marcas]').disabled, txt('#jnTit')]; clearTimeout(T.MARCAS_JN.t); T.fechaJanela(); await quieto(); return r; }", [dado, tr])
            check(all(f in r[0] for f in frases) and r[1] is parado and r[2] == ("Escolher o genérico" if tr else "Escolher a marca"), f"a janela em {(dado or {}).get('estado')} ({r})")
        # a lista chega de novo enquanto se escreve: o que se escreveu, o que está à vista e o cursor ficam
        api.respostas["GET api/marcas"] = (200, PRONTO)
        await pg.evaluate("(d) => T.abreMarcas('Café', d)", PRONTO)
        await pg.click("#marcaBuscaIn")
        await pg.keyboard.type("azul serra")
        r = await pg.evaluate("""async () => { el('marcaBuscaIn').setSelectionRange(4, 4); const vis = () => [...document.querySelectorAll('.marca-l')].filter((l) => !l.hidden).map((l) => l.querySelector('b').textContent);
          const a = vis(); T.lerMarcas(); await quieto(); await dorme(50); const f = document.activeElement; return [a, vis(), f.id, f.value, f.selectionStart, el('marcaNada').hidden, el('marcaBuscaX').hidden]; }""")
        check(r == [["Café Serra Azul 500 g"], ["Café Serra Azul 500 g"], "marcaBuscaIn", "azul serra", 4, True, False], f"a lista chegou de novo e o Procurar ficou como estava ({r})")
        r = await pg.evaluate("async () => { muda('#marcaBuscaIn', 'nada disso'); T.pintaMarcas(); const a = el('marcaNada').hidden; document.querySelector('[data-marca-bx]').click(); return [a, el('marcaNada').hidden, document.querySelectorAll('.marca-l:not([hidden])').length]; }")
        check(r == [False, True, 3], f"nada achado; o × limpa ({r})")
        # a resposta que falha não muda a janela; o foco num botão continua nele
        api.respostas["GET api/marcas"] = em_ordem((200, {"erro": "Não deu."}), (None, {}), (200, PRONTO))
        r = await pg.evaluate("""async () => { const r = []; for (let i = 0; i < 3; i++) { document.querySelector('[data-gosto="odiei"][data-chave="b"]').focus(); T.lerMarcas(); await quieto(); await dorme(40); r.push(document.activeElement.dataset.gosto + document.activeElement.dataset.chave); }
          document.querySelector('[data-marcas]').focus(); T.pintaMarcas(); r.push(document.activeElement.dataset.marcas); el('jnX').focus(); T.pintaMarcas(); r.push(document.activeElement.id); return r; }""")
        check(r == ["odieib", "odieib", "odieib", "de-novo", "jnX"], f"o foco fica onde estava ({r})")
        # a foto amplia; o toque no vazio não faz nada; o Buscar de novo recusado volta
        r = await pg.evaluate("async () => { document.querySelector('.marca-foto[data-ver-foto]').click(); const a = el('fotoLb').hidden; el('fotoLbX').click(); await quieto(); await dorme(80); document.querySelector('#jnCorpo .marca-corpo').click(); return [a, !!T.JN]; }")
        check(r == [False, True], f"a foto maior e a janela por baixo ({r})")
        for resposta, frase in (((500, {}), "Não consegui começar a busca. Tente de novo."), ((None, {}), SEM)):
            api.respostas["POST api/marcas"] = resposta
            r = await pg.evaluate("async () => { const b = document.querySelector('[data-marcas]'); return [await aviso(() => b.click()), b.disabled]; }")
            check(r == [frase, False], f"o Buscar de novo recusado ({r})")
        # escolher: recusado, o que já está na lista, o que saiu dela e o que deu certo
        for resposta, frase in (((500, {}), "Não consegui guardar a escolha. Tente de novo."), ((None, {}), SEM)):
            api.respostas["POST api/marcas/escolher"] = resposta
            r = await pg.evaluate("async () => { const b = document.querySelector('[data-marca-esc=\"a\"]'); return [await aviso(() => b.click()), b.disabled]; }")
            check(r == [frase, False], f"a escolha recusada ({r})")
        r = await pg.evaluate("async () => { const a = await aviso(() => document.querySelector('[data-marca-esc=\"c\"]').click()); const l = T.estado.lista; T.estado.lista = l.filter((i) => i.produto !== 'Café'); const b = await aviso(() => document.querySelector('[data-marca-esc=\"a\"]').click()); T.estado.lista = l; return [a, b]; }")
        check(r == ['"Leite" já está na lista', '"Café" não está mais na lista.'], f"o que já está e o que saiu ({r})")
        # os gostos: recusado e, com o Desfazer, o de antes
        api.respostas["POST api/gostos"] = (500, {})
        r = await pg.evaluate("async () => { const b = document.querySelector('[data-gosto=\"amei\"][data-chave=\"a\"]'); return [await aviso(() => b.click()), b.disabled]; }")
        check(r == ["O InventarIA não respondeu. Tente de novo.", False], f"o Amar recusado ({r})")
        api.respostas["POST api/gostos"] = (200, {"gostos": {"amados": [], "odiados": []}})
        r = await pg.evaluate("""async () => { const a = await aviso(() => document.querySelector('[data-gosto=\"odiei\"][data-chave=\"b\"]').click()); return [a, await """ + DESFAZ + """]; }""")
        check(r == ['"Café em cápsulas" saiu dos odiados Desfazer', "Desfeito"], f"tirar dos odiados e desfazer ({r})")
        r = await pg.evaluate("async () => { await aviso(() => document.querySelector('[data-gosto=\"amei\"][data-chave=\"a\"]').click()); return !!el('gostoDesfazer'); }")
        api.respostas["POST api/gostos"] = (None, {})
        r = await pg.evaluate("() => " + DESFAZ)
        check(r == SEM, f"o Desfazer sem conexão ({r})")
        # deu certo: o item troca de nome, o comprado da lista vai junto e o código de barras entra
        api.respostas["POST api/marcas/escolher"] = (200, {"produto": "Café Serra Azul 500 g", "ean": "7890000000000"})
        r = await pg.evaluate("async () => { const m = await aviso(() => document.querySelector('[data-marca-esc=\"a\"]').click()); const i = T.estado.lista[0]; return [m, i.produto, i.ean, T.estado.listas[0].comprados, !!T.JN]; }")
        check(r == ['"Café" trocado por "Café Serra Azul 500 g"', "Café Serra Azul 500 g", "7890000000000", ["cafe serra azul 500 g"], False], f"a escolha feita ({r})")
        # o item saiu da lista enquanto o servidor guardava: nada muda
        r = await pg.evaluate("""async (d) => { T.abreMarcas('Leite', d); document.querySelector('[data-marca-esc="b"]').click(); T.estado.lista = T.estado.lista.filter((i) => i.produto !== 'Leite'); await quieto(); await dorme(50); const r = [T.estado.lista.length, !!T.JN]; T.fechaJanela(); await quieto(); T.lerMarcas(); T.segueMarcas(); T.pintaMarcas(); T.filtraMarcas(); return r; }""", PRONTO)
        check(r == [2, True], f"o item saiu enquanto a escolha ia ({r})")


async def o_avaliar():
    async with tela(config=CFG) as (pg, api):
        api.respostas["GET api/gostos"] = (200, {"ligados": True, "amados": [{"nome": "Café Sol"}], "odiados": [{"nome": "Marca Lua", "tipo": "marca", "porque": "amarga"}, {"nome": "Chá Lua", "tipo": "produto"}]})
        casos = [((500, {}), ["Sem conexão com o Home Assistant."]), ((400, {"erro": "A IA está desligada."}), ["A IA está desligada."]), ((None, {}), [SEM]), ((200, {"estado": "erro"}), ["A avaliação falhou. Tente de novo."]),
                 ((200, {"estado": "pronto", "nada": True, "erro": "A última tentativa falhou."}), ["A última tentativa falhou.", "Não achei avaliações desse produto."]),
                 ((200, {"estado": "pronto", "media": 4.36, "total": 1, "fontes": [{"site": "Loja A", "link": "https://www.loja-a.example/x", "nota": 4, "avaliacoes": 1}, {"site": "Loja B", "link": "https://loja-b.example/"}, {"site": "Loja C", "link": "x", "nota": 3.5, "avaliacoes": 1234}],
                         "veredito": {"texto": "Vale.", "link": "sem endereço"}, "em": "2026-12-01T10:00:00-03:00"}), ["4,4de 5 · 1 avaliação", "Loja A4 de 5 · 1 avaliação", "Loja B", "Loja C3,5 de 5 · 1.234 avaliações", "Veredito: Vale. fonte", "Avaliado "]),
                 ((200, {"estado": "pronto", "media": 4}), ["4de 5"])]
        for resposta, frases in casos:
            api.respostas["POST api/avaliar"] = resposta
            r = await pg.evaluate("async () => { T.abreAvaliacao('Café Sol', 'Café'); await ate(() => !document.querySelector('.marca-gira'), 2000); await dorme(30); const r = " + CORPO + "; T.fechaJanela(); await quieto(); return r; }")
            check(all(f in r for f in frases) and "Comparado com «Café»" in r, f"a avaliação, com {str(resposta)[:50]} ({r})")
        # fechar antes de a resposta vir; as leituras que falham continuam; o foco no Avaliar de novo fica
        api.respostas["POST api/avaliar"] = (200, {"estado": "buscando"})
        api.respostas["GET api/avaliar"] = em_ordem((200, {}), (None, {}), (200, {"estado": "pronto", "nada": True}))
        r = await pg.evaluate("""async () => { T.abreAvaliacao('Café Sol'); T.fechaJanela(); await quieto(); await dorme(40); T.lerAvaliacao(); T.segueAvaliacao(); T.pedeAvaliacao(); T.pintaAvaliacao(); const a = !!T.JN;
          T.abreAvaliacao('Café Sol'); await quieto(); T.lerAvaliacao(); await quieto(); T.lerAvaliacao(); await quieto(); const b = !!document.querySelector('.marca-gira'); T.lerAvaliacao(); await quieto(); await dorme(40);
          document.querySelector('[data-av]').focus(); T.pintaAvaliacao(); const c = document.activeElement.dataset.av; document.querySelector('#jnCorpo').click(); el('jnX').focus(); T.pintaAvaliacao(); return [a, b, c, """ + CORPO + """, document.activeElement.id]; }""")
        check(r[0] is False and r[1] is True and r[2] == "de-novo" and "Não achei avaliações desse produto." in r[3] and r[4] == "jnX", f"as leituras até a resposta ({r})")
        api.respostas["POST api/avaliar"] = (None, {})
        r = await pg.evaluate("async () => { document.querySelector('[data-av]').click(); T.fechaJanela(); await quieto(); await dorme(40); return !!T.JN; }")
        check(r is False, "fechada antes do erro: nada volta")
        # sem a IA, o Avaliar não abre; o Vocês amam e o odiado no Novo item
        r = await pg.evaluate("""async () => { T.estado.usar_ia = false; T.abreAvaliacao('Café'); const a = [!!T.JN, T.botaoAvaliar('Café')]; T.estado.usar_ia = true; T.abreAdd(); await dorme(60); const d = async (t) => { el('novoItem').value = t; T.dicaGosto(); return txt('#addGosto'); };
          const r = [await d('marca lua'), await d('Chá Lua'), await d('caf')]; el('addGosto').click(); document.querySelector('[data-usar-gosto]').click(); r.push(el('novoItem').value, el('addGosto').hidden); return a.concat(r); }""")
        check(r == [False, "", "Vocês marcaram a marca Marca Lua como odiada: amarga.", "Vocês marcaram Chá Lua como odiado.", "Vocês amam: Café Sol", "Café Sol", True], f"os gostos no Novo item ({r})")


async def o_preco_bom():
    of = "() => { const o = T.D.categorias.flatMap((c) => c.ofertas || [])[0]; return T.idOf(o); }"
    async with tela(config=CFG) as (pg, api):
        i = await pg.evaluate(of)
        casos = [((None, {}), [SEM]), ((200, {"ok": False}), ["Não consegui saber agora. Tente de novo."]), ((200, {"ok": False, "msg": "Sem crédito."}), ["Sem crédito."]), ((200, {"ok": True, "veredito": "bom", "texto": "Barato."}), ["Bom Barato."]),
                 ((200, {"ok": True, "veredito": "caro", "texto": "Há mais barato.", "fontes": [{"url": "https://loja.example/x", "titulo": "Loja A"}]}), ["Caro Há mais barato.", "Fontes: Loja A"]), ((200, {"ok": True, "veredito": "normal", "texto": "Na média."}), ["Normal Na média."]), ((200, {"ok": True, "veredito": "?", "texto": "Não sei."}), ["Não sei."])]
        for resposta, frases in casos:
            api.respostas["POST api/preco-bom"] = resposta
            api.pedidos.clear()
            r = await pg.evaluate("async (i) => { T.precoBom(i); T.precoBom(i); const d = document.createElement('div'), t = () => { d.innerHTML = T.blocoPrecoBom(i); return d.textContent; }; const a = t(); await quieto(); await ate(() => !T.PB_PEDE[i]); return [a, t()]; }", i)
            check(r[0] == "Procurando o preço no Brasil…" and all(f in r[1] for f in frases) and api.pedidos.count(("POST", "api/preco-bom")) == 1, f"o preço está bom? ({resposta[1]}): {r}")


async def as_chaves():
    """O que o servidor não guardou não é dito como feito: o Apagar de cada chave, a escolha da IA e a cor."""
    async with tela(config=CFG) as (pg, api):
        for bt, nome in (("shApagar", "shopee"), ("alApagar", "aliexpress"), ("spApagar", "serpapi"), ("bApagar", "brave"), ("mlApagar", "ml"), ("iApagar", "instagram"), ("gApagar", "google")):
            r = []
            for resposta in ((500, {}), (403, {"erro": "Só quem administra o Home Assistant pode mudar isso."}), (None, {}), (200, {})):
                api.respostas["PUT api/integracoes"] = resposta
                r.append(await pg.evaluate("async (b) => await aviso(() => el(b).click())", bt))
            check(r[:3] == ["Não consegui apagar. Tente de novo.", "Só quem administra o Home Assistant pode mudar isso.", SEM] and ("apagada" in r[3] or r[3] == "Mercado Livre desligado"), f"o Apagar de {nome}: só diz que apagou quando apagou ({r})")
        cor = {"sentido": {"modo": "", "correria": {"ok": True}}}
        for resposta, valor, frase in (((500, {}), "desligado", "Não consegui salvar. Tente de novo."), ((None, {}), "desligado", SEM), ((200, {"sentido": {"modo": "correria", "correria": {"ok": True}}}), "correria", "O Gemini pelo CorrerIA não respondeu. Tente de novo."), ((200, {"sentido": {"modo": "correria", "erro": "Sem crédito.", "correria": {"ok": True}}}), "correria", "Sem conexão com o Home Assistant.")):
            api.respostas["PUT api/integracoes"] = resposta
            api.respostas["POST api/integracoes/testar"] = (200, {}) if "não respondeu" in frase else (None, {})
            r = await pg.evaluate("async (c) => { T.pintaSentido(c); muda('#iaSentido', 'correria'); await quieto(); await dorme(60); return [el('iaSentido').value, txt('#sentSt'), el('sentSt').className]; }", cor)
            check(r == [valor, frase, "ia-st erro"], f"a IA que reconhece o produto, com {resposta[0]} ({r})")
        r = await pg.evaluate("() => { T.pintaSentido({sentido: {modo: 'correria', erro: 'Sem crédito.', correria: {ok: true}}}); const a = txt('#sentSt'); T.pintaSentido(null); const b = el('iaSentido').disabled; T.pintaSentido({sentido: {modo: 'correria', correria: {ok: true}}}); return [a, b, txt('#sentSt')]; }")
        check(r[:2] == ["Sem crédito.", True] and r[2].startswith("Acerta qual oferta"), f"o que a escolha diz ({r})")
        for resposta, frase in (((500, {}), "Não consegui salvar a cor. Tente de novo."), ((None, {}), SEM), ((200, {}), "Cor da casa")):
            api.respostas["POST api/cor"] = resposta
            r = await pg.evaluate("async () => await aviso(() => T.gravaCor('Cor da casa'))")
            check(r == frase, f"a cor ({r})")


async def main():
    for f in (as_marcas, o_avaliar, o_preco_bom, as_chaves):
        await f()


asyncio.run(main())
resumo()
