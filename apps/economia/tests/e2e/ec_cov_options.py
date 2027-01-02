# A cobertura da tela: Opções › Lista de compras e a Reposição em cada resposta dos outros apps (o GerencIA, o InventarIA, o
# CronologIA e a tabela da Anvisa): ligado, desligado, com aviso, sem nada, um só, muitos e sem resposta. A frase embaixo de
# cada chave, o ponto dela e o que muda na lista. O servidor é de mentira; tudo inventado.
import asyncio

from base_e2e import check, summary
from states import screen

ITEM_LIST = [{"produto": "Leite UHT integral · 1 L", "compras": []}, {"produto": "Pinho Sol", "compras": []}, {"produto": "Remédio da Ana 50 mg", "compras": []}]
CFG = {"usar_ia": True, "lista": ITEM_LIST, "sync": {"ativo": False}, "repor": {}}

# (a chave, o campo do repor, a rota, o que o aviso diz, a frase desligada, [(o que o servidor responde, a frase, o ponto)])
KEYS = [
    ("option-limit", "limite", "GET api/limite", "Limite do mercado", "O Roteiro diz se a compra cabe no Limite por mês do GerencIA.", [
        ({"aviso": "Ligue o Limite por mês no GerencIA.", "categorias": []}, "Ligue o Limite por mês no GerencIA.", "error"),
        ({"nome": "Mercado", "gasto": 100, "limite": 800, "ate": "2026-12-31", "categorias": ["Mercado", "Feira"]}, "Mercado: R$ 100,00 de R$ 800,00 neste mês.", "ok"),
        ("nada", "", ""), (None, "", "")]),
    ("option-house", "casa", "POST api/em-casa", "Já tem em casa", "A lista mostra o que a casa já tem, pelo InventarIA.", [
        ({"tem": True, "aviso": "O InventarIA não respondeu."}, "O InventarIA não respondeu.", "error"), ({"tem": True, "total": 1}, "1 item no InventarIA.", "ok"),
        ({"tem": True, "total": 1200}, "1.200 itens no InventarIA.", "ok"), ({"tem": True, "itens": "torto"}, "Nenhum item no InventarIA.", ""), (None, "Não consegui perguntar ao InventarIA agora. Tento de novo em alguns minutos.", "error")]),
    ("option-photos", "fotos", "POST api/fotos-da-lista", "Foto do que vocês compram", "A lista e o Comprar agora mostram a foto e o preço da última compra.", [
        ({"aviso": "O InventarIA não respondeu."}, "O InventarIA não respondeu.Num item sem foto", "error"), ({"total": 1}, "1 consumível com foto no InventarIA. Num item sem foto, ponha a sua nas Ações.", "ok"),
        ({"total": 14}, "14 consumíveis com foto no InventarIA. Num item sem foto, ponha a sua nas Ações.", "ok"), ({"total": 0}, "Num item sem foto, ponha a sua nas Ações.", "ok"), (None, "Não consegui perguntar ao InventarIA agora. Tento de novo em alguns minutos.", "error")]),
    ("option-allergy", "alergia", "POST api/alergias", "Alergias da família", "A lista avisa quando alguém não pode comer o produto.", [
        ({"aviso": "O CronologIA não respondeu."}, "O CronologIA não respondeu.", "error"), ({"pessoas": ["Beto"]}, "De Beto. Sem aviso não quer dizer que pode: leia o rótulo.", "ok"),
        ({"pessoas": [], "itens": "torto"}, "", ""), (None, "Não consegui perguntar ao CronologIA agora. Tento de novo em alguns minutos.", "error")]),
    ("option-generic", "generico", "POST api/genericos", "O mesmo remédio, mais barato", "Os genéricos do remédio da lista e o preço máximo por lei, pela tabela da Anvisa.", [
        ({"buscando": True}, "Baixando a tabela da Anvisa…", ""), ({"aviso": "A tabela da Anvisa não veio."}, "A tabela da Anvisa não veio.", "error"), ({}, "", ""),
        ({"tabela": "2026-12-20"}, "Salve o CEP em Configurações › Casa para ver o preço máximo do seu estado.", "error"),
        ({"tabela": "2026-12-20", "uf": "ES", "itens": "torto"}, "Tabela da Anvisa de 20/12/2026, com o preço máximo de ES.", "ok"), (None, "Não consegui ver a tabela da Anvisa agora. Tento de novo em alguns minutos.", "error")]),
]
CHANGES = """async ([id, liga]) => { const m = await aviso(() => muda('#' + id, liga)); await dorme(80); return [m, txt('#' + id + '-st').replace(/\\u00a0/g, ' '), el(id + '-st').className.replace('ai-st', '').trim()]; }"""


async def the_keys():
    async with screen(config=CFG) as (pg, api):
        await pg.evaluate("() => T.goTo('mais', 'config')")
        for id_, field, route, name, disabled, cases in KEYS:
            for response, sentence, point in cases:
                api.responses[route] = (None, {}) if response is None else (200, response)
                r = await pg.evaluate(CHANGES, [id_, True])
                sentence = sentence.replace(".Num item sem foto", ".")
                check(r == [name + ": ligado", sentence, point], f"{name}, com {str(response)[:60]} ({r})")
                r = await pg.evaluate(CHANGES, [id_, False])
                check(r[1:] == [disabled, ""] and r[0] == name + ": desligado", f"{name}: desligado ({r})")
        # as receitas e os dois da Reposição
        r = await pg.evaluate("async () => [await aviso(() => muda('#option-recipes', true)), await aviso(() => muda('#option-recipes', false)), T.state.repor.memoria]")
        check(r == ["Receitas do MemorIA: ligado", "Receitas do MemorIA: desligado", False], f"as receitas ({r})")
        for response, sentences in (({"cronologia": {"tem": True, "itens": [{"nome": "Vitamina da Ana"}]}, "inventario": {"tem": False}}, ["1 remédio.", "O InventarIA não está nesta casa."]),
                                 ({"cronologia": {"tem": True, "aviso": "O CronologIA não respondeu."}, "inventario": {"tem": True, "itens": [{"nome": "Sabão"}, {"nome": "Pilhas"}]}}, ["O CronologIA não respondeu.", "2 consumíveis."]),
                                 ("nada", ["O CronologIA não está nesta casa.", "O InventarIA não está nesta casa."]), ({"cronologia": {"tem": True}, "inventario": {"tem": True}}, ["Nenhum remédio cadastrado.", "Nenhum consumível cadastrado."])):
            api.responses["GET api/reposicao/fontes"] = (200, response)
            r = await pg.evaluate("async () => { for (const i of ['option-rep-cron', 'option-rep-inv']){ muda('#' + i, true); await quieto(); } await dorme(150); return [txt('#option-rep-cron-st'), txt('#option-rep-inv-st')]; }")
            check(r == sentences, f"a Reposição lê os outros apps ({r})")
        r = await pg.evaluate("async () => { muda('#option-rep-inv', false); await quieto(); await dorme(100); return txt('#option-rep-inv-st'); }")
        check(r == "Os consumíveis do InventarIA entram na escolha da Reposição.", f"desligada, para que serve ({r})")
        # voltar ao app relê os outros apps; o que não vem não apaga o que há
        api.responses["GET api/reposicao/fontes"] = (None, {})
        r = await pg.evaluate("async () => { T.RESTOCK_F_T = 0; T.repCameBack(); await dorme(100); return [T.RESTOCK_F_ASKING, txt('#option-rep-cron-st')]; }")
        check(r == [False, "Nenhum remédio cadastrado."], f"voltou sem conexão: fica o que havia ({r})")


async def in_list():
    """O que cada chave põe embaixo do item, e o que muda quando a lista muda no meio da pergunta."""
    milk, lyso, rem = (i["produto"] for i in ITEM_LIST)
    is_enabled = dict(CFG, repor={"casa": True, "alergia": True, "generico": True, "fotos": True}, cep="01001000")
    home = {"tem": True, "total": 9, "itens": {milk: {"txt": "Tem 2, na Cozinha", "quais": "Leite da Ana, Leite do Beto"}, "Sabão novo": {"txt": "Tem 1, na Lavanderia", "quais": ""}}}
    allergy = {"pessoas": ["Beto"], "itens": {milk: {"txt": "Tem leite: Beto não pode.", "curto": "Tem leite", "tipo": "tem"}, lyso: {"txt": "Leia o rótulo.", "curto": "Rótulo", "tipo": "rotulo"}}}
    gen = {"tabela": "2026-12-20", "uf": "ES", "itens": {rem: {"genericos": 1, "receita": True, "maximo": 30, "quantos": "30 comprimidos", "acima": ["flor"], "acima_nomes": ["Drogaria Flor"], "conferir": True, "mais_barato": {"preco": 9.9, "loja": "Farmácia da Ana"}, "busca": "Remédio 50 mg"},
                                                         lyso: {"genericos": 3, "maximo": 0, "acima": [], "acima_nomes": []}}}
    async with screen(config=is_enabled, responses={"POST api/em-casa": (200, home), "POST api/alergias": (200, allergy), "POST api/genericos": (200, gen)}, open_items=True) as (pg, api):
        await pg.evaluate("async () => { await ate(() => document.querySelector('.i-house') && document.querySelector('.i-allergy') && document.querySelector('.i-gen')); }")
        r = await pg.evaluate("() => [...document.querySelectorAll('.i-house, .i-allergy, .i-gen, .i-max')].map((e) => e.textContent.replace(/\\s+/g, ' ').trim())")
        for sentence in ("Tem 2, na Cozinha (Leite da Ana, Leite do Beto). Tirar da lista", "Tem leite: Beto não pode.", "Leia o rótulo.", "Há 1 genérico com a mesma substância e dose. O mais barato, R$ 9,90 (Farmácia da Ana). Procurar genéricosCom receita, a troca é com o farmacêutico ou o médico.",
                      "Há 3 genéricos com a mesma substância e dose. Procurar genéricos", "Preço máximo por lei: R$ 30,00 (30 comprimidos). Acima dele: Drogaria Flor. Confira se é o mesmo laboratório."):
            check(sentence in [x.replace("\xa0", " ") for x in r], f"na lista: {sentence} ({r})")
        # o item novo que a casa já tem: dito na hora
        r = await pg.evaluate("async () => { T.state.lista.push({produto: 'Sabão novo', compras: []}); return [await aviso(() => T.asksHome()), txt('.i-house')]; }")
        check(r[0] == "Sabão novo: tem 1, na Lavanderia.", f"o que entrou e já existe em casa ({r})")
        # a lista muda enquanto a resposta vem: pergunta de novo, com a lista de agora
        api.requests.clear()
        await pg.evaluate("""async () => { T.asksHome(true); T.asksAllergy(true); T.asksGenerics(true); T.asksPhotos(true); T.state.lista.push({produto: 'Vela', compras: []}); await dorme(300); }""")
        n = {c: sum(1 for m, x in api.requests if x == c) for c in ("api/em-casa", "api/alergias", "api/genericos", "api/fotos-da-lista")}
        check(all(v == 2 for v in n.values()), f"a lista mudou no meio: cada um pergunta de novo ({n})")
        # Procurar genéricos: o que o servidor recusa volta no aviso e o botão vale de novo; o que dá abre a janela
        for response, sentence in (((500, {}), "Não consegui começar a busca. Tente de novo."), ((400, {"erro": "A busca de agora ainda não terminou."}), "A busca de agora ainda não terminou.")):
            api.responses["POST api/marcas"] = response
            r = await pg.evaluate("async () => { const b = document.querySelector('[data-generico]'); return [await aviso(() => b.click()), b.disabled]; }")
            check(r == [sentence, False], f"Procurar genéricos recusado ({r})")
        # Tirar da lista, pela linha da casa
        r = await pg.evaluate("async () => { const n = T.state.lista.length; document.querySelector('.i-house [data-rm]').click(); await quieto(); return [n - T.state.lista.length, T.state.lista.some((i) => /^Leite/.test(i.produto))]; }")
        check(r == [1, False], f"o Tirar da lista ({r})")


async def the_photos():
    """Pôr, trocar e tirar a foto de um item, com a foto que não abre, sem conexão e recusada."""
    async with screen(config=dict(CFG, repor={"fotos": True}), open_items=True) as (pg, api):
        await pg.evaluate("""() => { window.arquivo = async (id, bom) => { const dt = new DataTransfer(); let bl = new Blob(['isto não é uma foto'], {type: 'image/jpeg'});
            if (bom) { const c = document.createElement('canvas'); c.width = c.height = 40; c.getContext('2d').fillRect(0, 0, 40, 40); bl = await new Promise((r) => c.toBlob(r, 'image/jpeg')); }
            dt.items.add(new File([bl], 'foto.jpg', {type: 'image/jpeg'})); el(id).files = dt.files; el(id).dispatchEvent(new Event('change', {bubbles: true})); }; HTMLInputElement.prototype.click = function () {}; }""")
        by = "async (bom) => await aviso(async () => { document.querySelector('[data-por-foto]').click(); await arquivo('item-photo-file', bom); })"
        r = await pg.evaluate(by, False)
        check(r == "Não consegui abrir essa foto. Tente outra.", f"o arquivo que não é foto ({r})")
        for response, sentence in (((None, {}), "Sem conexão com o Home Assistant. Tente de novo."), ((500, {"erro": "A pasta das fotos está cheia."}), "A pasta das fotos está cheia."), ((200, {"id": "0123456789abcdef"}), "Foto em Leite UHT integral · 1 L")):
            api.responses["POST api/foto-item"] = response
            r = await pg.evaluate(by, True)
            check(r == sentence, f"a foto do item ({r})")
        check(await pg.evaluate("() => T.state.lista[0].foto") == "0123456789abcdef", "o item guarda a foto")
        r = await pg.evaluate("async () => [await aviso(() => document.querySelector('[data-tira-foto]').click()), T.state.lista[0].foto || '']")
        check(r == ["Foto tirada de Leite UHT integral · 1 L", ""], f"o Tirar a foto ({r})")
        # na janela Novo item: a foto entra, sai no × e a que não abre diz por quê
        r = await pg.evaluate("""async () => { T.openAdd(); await dorme(60); const r = []; el('new-photo-bt').click();
          T.PHOTO_FOR = ''; await arquivo('item-photo-file', true); await ate(() => T.NEW_PHOTO); r.push(txt('#new-photo-bt'), txt('#add-photo .fl-val'), !!document.querySelector('#new-photo-view img'));
          document.querySelector('#new-photo-view .photo-rm').click(); r.push(txt('#new-photo-bt'), txt('#add-photo .fl-val'));
          r.push(await aviso(async () => { T.PHOTO_FOR = ''; await arquivo('item-photo-file', false); })); r.push(el('new-photo-bt').disabled); return r; }""")
        check(r == ["Trocar a foto", "· 1 foto", True, "Escolher foto", "· Nenhuma", "Não consegui abrir essa foto. Tente outra.", False], f"a foto no Novo item ({r})")


async def main():
    await the_keys()
    await in_list()
    await the_photos()


asyncio.run(main())
summary()
