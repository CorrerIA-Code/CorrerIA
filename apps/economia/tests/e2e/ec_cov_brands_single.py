# A cobertura da tela: o Escolher a marca (e o genérico), o Avaliar, o «Esse preço está bom?», a escolha da IA que reconhece o
# produto e o Apagar de cada chave, em cada resposta do servidor: na fila, com erro, sem nada, recusada e sem conexão. A lista que
# chega de novo não tira o que se escreve no Procurar nem o cursor. O servidor é de mentira; tudo inventado.
import asyncio

from fake_api import in_order
from base_e2e import check, summary
from states import screen

ITEM_LIST = [{"produto": "Café", "compras": ["2026-10-01"], "listas": ["feira"]}, {"produto": "Leite", "compras": []}, {"produto": "Remédio da Ana 50 mg", "compras": []}]
CFG = {"lista": ITEM_LIST, "sync": {"ativo": False}, "usar_ia": True, "historico": [], "opcoes": {"listas": True}, "listas": [{"id": "feira", "nome": "Feira", "padrao": True, "comprados": ["cafe"]}]}
WITHOUT = "Sem conexão com o Home Assistant. Tente de novo."
ROWS = [{"chave": "a", "nome": "Café Serra Azul 500 g", "marca": "Serra Azul", "loja": "Mercado Sol", "lojas": 3, "preco": 18.5, "quantidade": 0.5, "unidade": "kg", "por_unidade": 37, "contra": 0, "foto": "0123456789abcdef"},
          {"chave": "b", "nome": "Café em cápsulas", "marca": "Vale Verde", "loja": "Mercado Serra", "preco": 20, "quantidade": 10, "unidade": "un", "por_unidade": 2, "contra": 12, "odiado": {"nome": "Café em cápsulas"}},
          {"chave": "c", "nome": "Leite", "loja": "Mercado Serra", "preco": 5}]
READY = {"estado": "pronto", "em": "2026-12-01T10:00:00-03:00", "lojas": ["Mercado Sol", "Mercado Serra"], "linhas": ROWS, "gostos": True}
PHOTO = '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40"><rect width="40" height="40"/></svg>'
BODY = "txt('#window-body').replace(/\\u00a0/g, ' ')"


UNDOES = "(async () => { el('taste-undo').click(); await ate(() => !el('toast').hidden && !el('taste-undo')); return txt('#toast'); })()"


async def the_marks():
    async with screen(config=CFG) as (pg, api):
        await pg.route("**/api/marcas/foto*", lambda r: r.fulfill(body=PHOTO, content_type="image/svg+xml"))
        # o Buscar item que não começa vira o Buscar preço
        for response in ((500, {}), (400, {"erro": "Sem CEP."}), (None, {})):
            api.responses["POST api/marcas"] = response
            api.requests.clear()
            await pg.evaluate("async () => { T.SEARCH_IT = {}; T.searchItem('Café'); await quieto(); await dorme(50); T.SEARCH_IT = {}; }")
            for _ in range(40):  # numa máquina ocupada, o pedido demora mais que a pausa
                if ("POST", "api/buscar-itens") in api.requests:
                    break
                await pg.wait_for_timeout(50)
            check(("POST", "api/buscar-itens") in api.requests, f"o Escolher a marca não abriu ({response[0]}): busca o preço ({api.requests})")
        # o que a janela diz em cada estado
        swap = {"produto": "Remédio da Ana 50 mg", "receita": True}
        cases = [({"estado": "fila"}, None, ["Na fila: a busca das marcas de Café começa quando a de agora terminar."], True), ({"estado": "buscando"}, None, ["Buscando café nas lojas"], True),
                 ({"estado": "erro"}, None, ["A busca falhou. Tente de novo."], False), ({"estado": "erro", "msg": "O site caiu."}, None, ["O site caiu."], False),
                 (dict(READY, linhas=[], lojas=["Mercado Sol"]), None, ["Não achei Café nas lojas com busca no site (Mercado Sol). Tente com outro nome."], False), (dict(READY, linhas=[], lojas=None), None, ["Não achei Café nas lojas com busca no site. Tente com outro nome."], False),
                 (dict(READY, linhas=[]), swap, ["Não achei um genérico igual nas lojas com busca no site (Mercado Sol, Mercado Serra)."], False),
                 (READY, None, ["no lugar de «Café»", "Vale Verde", "10 unidades · Vale Verde · Mercado Serra", "R$ 2,00/un.", "+12% por unidade", "o menor por quilo", "Mercado Sol e mais 2", "Vocês não gostam"], False), (dict(READY, gostos=False), swap, ["no lugar de «Remédio da Ana 50 mg»", "Com receita, a troca é com o farmacêutico"], False), (None, None, [], False)]
        for datum, tr, sentences, stopped in cases:
            r = await pg.evaluate("async ([d, t]) => { T.openMarks('Café', d || {}, t); const r = [" + BODY + ", document.querySelector('[data-marcas]').disabled, txt('#jnTit')]; clearTimeout(T.BRANDS_DLG.t); T.closeDialog(); await quieto(); return r; }", [datum, tr])
            check(all(f in r[0] for f in sentences) and r[1] is stopped and r[2] == ("Escolher o genérico" if tr else "Escolher a marca"), f"a janela em {(datum or {}).get('estado')} ({r})")
        # a lista chega de novo enquanto se escreve: o que se escreveu, o que está à vista e o cursor ficam
        api.responses["GET api/marcas"] = (200, READY)
        await pg.evaluate("(d) => T.openMarks('Café', d)", READY)
        await pg.click("#brand-search-in")
        await pg.keyboard.type("azul serra")
        r = await pg.evaluate("""async () => { el('brand-search-in').setSelectionRange(4, 4); const vis = () => [...document.querySelectorAll('.brand-l')].filter((l) => !l.hidden).map((l) => l.querySelector('b').textContent);
          const a = vis(); T.readBrands(); await quieto(); await dorme(50); const f = document.activeElement; return [a, vis(), f.id, f.value, f.selectionStart, el('brand-nothing').hidden, el('brand-search-x').hidden]; }""")
        check(r == [["Café Serra Azul 500 g"], ["Café Serra Azul 500 g"], "brand-search-in", "azul serra", 4, True, False], f"a lista chegou de novo e o Procurar ficou como estava ({r})")
        r = await pg.evaluate("async () => { muda('#brand-search-in', 'nada disso'); T.renderBrands(); const a = el('brand-nothing').hidden; document.querySelector('[data-marca-bx]').click(); return [a, el('brand-nothing').hidden, document.querySelectorAll('.brand-l:not([hidden])').length]; }")
        check(r == [False, True, 3], f"nada achado; o × limpa ({r})")
        # a resposta que falha não muda a janela; o foco num botão continua nele
        api.responses["GET api/marcas"] = in_order((200, {"erro": "Não deu."}), (None, {}), (200, READY))
        r = await pg.evaluate("""async () => { const r = []; for (let i = 0; i < 3; i++) { document.querySelector('[data-gosto="odiei"][data-chave="b"]').focus(); T.readBrands(); await quieto(); await dorme(40); r.push(document.activeElement.dataset.gosto + document.activeElement.dataset.chave); }
          document.querySelector('[data-marcas]').focus(); T.renderBrands(); r.push(document.activeElement.dataset.marcas); el('window-x').focus(); T.renderBrands(); r.push(document.activeElement.id); return r; }""")
        check(r == ["odieib", "odieib", "odieib", "de-novo", "window-x"], f"o foco fica onde estava ({r})")
        # a foto amplia; o toque no vazio não faz nada; o Buscar de novo recusado volta
        r = await pg.evaluate("async () => { document.querySelector('.brand-photo[data-ver-foto]').click(); const a = el('photo-lb').hidden; el('photo-lb-x').click(); await quieto(); await dorme(80); document.querySelector('#window-body .brand-body').click(); return [a, !!T.DLG]; }")
        check(r == [False, True], f"a foto maior e a janela por baixo ({r})")
        for response, sentence in (((500, {}), "Não consegui começar a busca. Tente de novo."), ((None, {}), WITHOUT)):
            api.responses["POST api/marcas"] = response
            r = await pg.evaluate("async () => { const b = document.querySelector('[data-marcas]'); return [await aviso(() => b.click()), b.disabled]; }")
            check(r == [sentence, False], f"o Buscar de novo recusado ({r})")
        # escolher: recusado, o que já está na lista, o que saiu dela e o que deu certo
        for response, sentence in (((500, {}), "Não consegui guardar a escolha. Tente de novo."), ((None, {}), WITHOUT)):
            api.responses["POST api/marcas/escolher"] = response
            r = await pg.evaluate("async () => { const b = document.querySelector('[data-marca-esc=\"a\"]'); return [await aviso(() => b.click()), b.disabled]; }")
            check(r == [sentence, False], f"a escolha recusada ({r})")
        r = await pg.evaluate("async () => { const a = await aviso(() => document.querySelector('[data-marca-esc=\"c\"]').click()); const l = T.state.lista; T.state.lista = l.filter((i) => i.produto !== 'Café'); const b = await aviso(() => document.querySelector('[data-marca-esc=\"a\"]').click()); T.state.lista = l; return [a, b]; }")
        check(r == ['"Leite" já está na lista', '"Café" não está mais na lista.'], f"o que já está e o que saiu ({r})")
        # os gostos: recusado e, com o Desfazer, o de antes
        api.responses["POST api/gostos"] = (500, {})
        r = await pg.evaluate("async () => { const b = document.querySelector('[data-gosto=\"amei\"][data-chave=\"a\"]'); return [await aviso(() => b.click()), b.disabled]; }")
        check(r == ["O InventarIA não respondeu. Tente de novo.", False], f"o Amar recusado ({r})")
        api.responses["POST api/gostos"] = (200, {"gostos": {"amados": [], "odiados": []}})
        r = await pg.evaluate("""async () => { const a = await aviso(() => document.querySelector('[data-gosto=\"odiei\"][data-chave=\"b\"]').click()); return [a, await """ + UNDOES + """]; }""")
        check(r == ['"Café em cápsulas" saiu dos odiados Desfazer', "Desfeito"], f"tirar dos odiados e desfazer ({r})")
        r = await pg.evaluate("async () => { await aviso(() => document.querySelector('[data-gosto=\"amei\"][data-chave=\"a\"]').click()); return !!el('taste-undo'); }")
        api.responses["POST api/gostos"] = (None, {})
        r = await pg.evaluate("() => " + UNDOES)
        check(r == WITHOUT, f"o Desfazer sem conexão ({r})")
        # deu certo: o item troca de nome, o comprado da lista vai junto e o código de barras entra
        api.responses["POST api/marcas/escolher"] = (200, {"produto": "Café Serra Azul 500 g", "ean": "7890000000000"})
        r = await pg.evaluate("async () => { const m = await aviso(() => document.querySelector('[data-marca-esc=\"a\"]').click()); const i = T.state.lista[0]; return [m, i.produto, i.ean, T.state.listas[0].comprados, !!T.DLG]; }")
        check(r == ['"Café" trocado por "Café Serra Azul 500 g"', "Café Serra Azul 500 g", "7890000000000", ["cafe serra azul 500 g"], False], f"a escolha feita ({r})")
        # o item saiu da lista enquanto o servidor guardava: nada muda
        r = await pg.evaluate("""async (d) => { T.openMarks('Leite', d); document.querySelector('[data-marca-esc="b"]').click(); T.state.lista = T.state.lista.filter((i) => i.produto !== 'Leite'); await quieto(); await dorme(50); const r = [T.state.lista.length, !!T.DLG]; T.closeDialog(); await quieto(); T.readBrands(); T.followsBrands(); T.renderBrands(); T.filterBrands(); return r; }""", READY)
        check(r == [2, True], f"o item saiu enquanto a escolha ia ({r})")


async def the_rate():
    async with screen(config=CFG) as (pg, api):
        api.responses["GET api/gostos"] = (200, {"ligados": True, "amados": [{"nome": "Café Sol"}], "odiados": [{"nome": "Marca Lua", "tipo": "marca", "porque": "amarga"}, {"nome": "Chá Lua", "tipo": "produto"}]})
        cases = [((500, {}), ["Sem conexão com o Home Assistant."]), ((400, {"erro": "A IA está desligada."}), ["A IA está desligada."]), ((None, {}), [WITHOUT]), ((200, {"estado": "erro"}), ["A avaliação falhou. Tente de novo."]),
                 ((200, {"estado": "pronto", "nada": True, "erro": "A última tentativa falhou."}), ["A última tentativa falhou.", "Não achei avaliações desse produto."]),
                 ((200, {"estado": "pronto", "media": 4.36, "total": 1, "fontes": [{"site": "Loja A", "link": "https://www.loja-a.example/x", "nota": 4, "avaliacoes": 1}, {"site": "Loja B", "link": "https://loja-b.example/"}, {"site": "Loja C", "link": "x", "nota": 3.5, "avaliacoes": 1234}],
                         "veredito": {"texto": "Vale.", "link": "sem endereço"}, "em": "2026-12-01T10:00:00-03:00"}), ["4,4de 5 · 1 avaliação", "Loja A4 de 5 · 1 avaliação", "Loja B", "Loja C3,5 de 5 · 1.234 avaliações", "Veredito: Vale. fonte", "Avaliado "]),
                 ((200, {"estado": "pronto", "media": 4}), ["4de 5"])]
        for response, sentences in cases:
            api.responses["POST api/avaliar"] = response
            r = await pg.evaluate("async () => { T.openRating('Café Sol', 'Café'); await ate(() => !document.querySelector('.brand-rotate'), 2000); await dorme(30); const r = " + BODY + "; T.closeDialog(); await quieto(); return r; }")
            check(all(f in r for f in sentences) and "Comparado com «Café»" in r, f"a avaliação, com {str(response)[:50]} ({r})")
        # fechar antes de a resposta vir; as leituras que falham continuam; o foco no Avaliar de novo fica
        api.responses["POST api/avaliar"] = (200, {"estado": "buscando"})
        api.responses["GET api/avaliar"] = in_order((200, {}), (None, {}), (200, {"estado": "pronto", "nada": True}))
        r = await pg.evaluate("""async () => { T.openRating('Café Sol'); T.closeDialog(); await quieto(); await dorme(40); T.readReview(); T.followsRating(); T.asksRating(); T.renderRating(); const a = !!T.DLG;
          T.openRating('Café Sol'); await quieto(); T.readReview(); await quieto(); T.readReview(); await quieto(); const b = !!document.querySelector('.brand-rotate'); T.readReview(); await ate(() => !document.querySelector('.brand-rotate'), 3000); await dorme(40);
          document.querySelector('[data-av]').focus(); T.renderRating(); const c = document.activeElement.dataset.av; document.querySelector('#window-body').click(); el('window-x').focus(); T.renderRating(); return [a, b, c, """ + BODY + """, document.activeElement.id]; }""")
        check(r[0] is False and r[1] is True and r[2] == "de-novo" and "Não achei avaliações desse produto." in r[3] and r[4] == "window-x", f"as leituras até a resposta ({r})")
        api.responses["POST api/avaliar"] = (None, {})
        r = await pg.evaluate("async () => { document.querySelector('[data-av]').click(); T.closeDialog(); await quieto(); await dorme(40); return !!T.DLG; }")
        check(r is False, "fechada antes do erro: nada volta")
        # sem a IA, o Avaliar não abre; o Vocês amam e o odiado no Novo item
        r = await pg.evaluate("""async () => { T.state.usar_ia = false; T.openRating('Café'); const a = [!!T.DLG, T.rateButton('Café')]; T.state.usar_ia = true; T.openAdd(); await dorme(60); const d = async (t) => { el('new-item').value = t; T.tasteHint(); return txt('#add-taste'); };
          const r = [await d('marca lua'), await d('Chá Lua'), await d('caf')]; el('add-taste').click(); document.querySelector('[data-usar-gosto]').click(); r.push(el('new-item').value, el('add-taste').hidden); return a.concat(r); }""")
        check(r == [False, "", "Vocês marcaram a marca Marca Lua como odiada: amarga.", "Vocês marcaram Chá Lua como odiado.", "Vocês amam: Café Sol", "Café Sol", True], f"os gostos no Novo item ({r})")


async def the_good_price():
    of = "() => { const o = T.D.categorias.flatMap((c) => c.ofertas || [])[0]; return T.idOf(o); }"
    async with screen(config=CFG) as (pg, api):
        i = await pg.evaluate(of)
        cases = [((None, {}), [WITHOUT]), ((200, {"ok": False}), ["Não consegui saber agora. Tente de novo."]), ((200, {"ok": False, "msg": "Sem crédito."}), ["Sem crédito."]), ((200, {"ok": True, "veredito": "bom", "texto": "Barato."}), ["Bom Barato."]),
                 ((200, {"ok": True, "veredito": "caro", "texto": "Há mais barato.", "fontes": [{"url": "https://loja.example/x", "titulo": "Loja A"}]}), ["Caro Há mais barato.", "Fontes: Loja A"]), ((200, {"ok": True, "veredito": "normal", "texto": "Na média."}), ["Normal Na média."]), ((200, {"ok": True, "veredito": "?", "texto": "Não sei."}), ["Não sei."])]
        for response, sentences in cases:
            api.responses["POST api/preco-bom"] = response
            api.requests.clear()
            r = await pg.evaluate("async (i) => { T.goodPrice(i); T.goodPrice(i); const t = () => renderDetached(T.goodPriceBlock(i)).textContent; const a = t(); await quieto(); await ate(() => !T.PB_ASKS[i]); return [a, t()]; }", i)
            check(r[0] == "Procurando o preço no Brasil…" and all(f in r[1] for f in sentences) and api.requests.count(("POST", "api/preco-bom")) == 1, f"o preço está bom? ({response[1]}): {r}")


async def the_keys():
    """O que o servidor não guardou não é dito como feito: o Apagar de cada chave, a escolha da IA e a cor."""
    async with screen(config=CFG) as (pg, api):
        for bt, name in (("sh-delete", "shopee"), ("al-delete", "aliexpress"), ("sp-delete", "serpapi"), ("b-delete", "brave"), ("ml-delete", "ml"), ("i-delete", "instagram"), ("g-delete", "google")):
            r = []
            for response in ((500, {}), (403, {"erro": "Só quem administra o Home Assistant pode mudar isso."}), (None, {}), (200, {})):
                api.responses["PUT api/integracoes"] = response
                r.append(await pg.evaluate("async (b) => await aviso(() => el(b).click())", bt))
            check(r[:3] == ["Não consegui apagar. Tente de novo.", "Só quem administra o Home Assistant pode mudar isso.", WITHOUT] and ("apagada" in r[3] or r[3] == "Mercado Livre desligado"), f"o Apagar de {name}: só diz que apagou quando apagou ({r})")
        color = {"sentido": {"modo": "", "correria": {"ok": True}}}
        for response, value, sentence in (((500, {}), "desligado", "Não consegui salvar. Tente de novo."), ((None, {}), "desligado", WITHOUT), ((200, {"sentido": {"modo": "correria", "correria": {"ok": True}}}), "correria", "O Gemini pelo CorrerIA não respondeu. Tente de novo."), ((200, {"sentido": {"modo": "correria", "erro": "Sem crédito.", "correria": {"ok": True}}}), "correria", "Sem conexão com o Home Assistant.")):
            api.responses["PUT api/integracoes"] = response
            api.responses["POST api/integracoes/testar"] = (200, {}) if "não respondeu" in sentence else (None, {})
            r = await pg.evaluate("async (c) => { T.renderSemantic(c); muda('#ai-direction', 'correria'); await quieto(); await dorme(60); return [el('ai-direction').value, txt('#sentSt'), el('sentSt').className]; }", color)
            check(r == [value, sentence, "ai-st error"], f"a IA que reconhece o produto, com {response[0]} ({r})")
        r = await pg.evaluate("() => { T.renderSemantic({sentido: {modo: 'correria', erro: 'Sem crédito.', correria: {ok: true}}}); const a = txt('#sentSt'); T.renderSemantic(null); const b = el('ai-direction').disabled; T.renderSemantic({sentido: {modo: 'correria', correria: {ok: true}}}); return [a, b, txt('#sentSt')]; }")
        check(r[:2] == ["Sem crédito.", True] and r[2].startswith("Acerta qual oferta"), f"o que a escolha diz ({r})")
        for response, sentence in (((500, {}), "Não consegui salvar a cor. Tente de novo."), ((None, {}), WITHOUT), ((200, {}), "Cor da casa")):
            api.responses["POST api/cor"] = response
            r = await pg.evaluate("async () => await aviso(() => T.writeColor('Cor da casa'))")
            check(r == sentence, f"a cor ({r})")


async def main():
    for f in (the_marks, the_rate, the_good_price, the_keys):
        await f()


asyncio.run(main())
summary()
