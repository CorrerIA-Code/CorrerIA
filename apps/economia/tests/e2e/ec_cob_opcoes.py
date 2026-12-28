# A cobertura da tela: Opções › Lista de compras e a Reposição em cada resposta dos outros apps (o GerencIA, o InventarIA, o
# CronologIA e a tabela da Anvisa): ligado, desligado, com aviso, sem nada, um só, muitos e sem resposta. A frase embaixo de
# cada chave, o ponto dela e o que muda na lista. O servidor é de mentira; tudo inventado.
import asyncio

from base_e2e import check, resumo
from estados import tela

LISTA = [{"produto": "Leite UHT integral · 1 L", "compras": []}, {"produto": "Pinho Sol", "compras": []}, {"produto": "Remédio da Ana 50 mg", "compras": []}]
CFG = {"usar_ia": True, "lista": LISTA, "sync": {"ativo": False}, "repor": {}}

# (a chave, o campo do repor, a rota, o que o aviso diz, a frase desligada, [(o que o servidor responde, a frase, o ponto)])
CHAVES = [
    ("opLimite", "limite", "GET api/limite", "Limite do mercado", "O Roteiro diz se a compra cabe no Limite por mês do GerencIA.", [
        ({"aviso": "Ligue o Limite por mês no GerencIA.", "categorias": []}, "Ligue o Limite por mês no GerencIA.", "erro"),
        ({"nome": "Mercado", "gasto": 100, "limite": 800, "ate": "2026-12-31", "categorias": ["Mercado", "Feira"]}, "Mercado: R$ 100,00 de R$ 800,00 neste mês.", "ok"),
        ("nada", "", ""), (None, "", "")]),
    ("opCasa", "casa", "POST api/em-casa", "Já tem em casa", "A lista mostra o que a casa já tem, pelo InventarIA.", [
        ({"tem": True, "aviso": "O InventarIA não respondeu."}, "O InventarIA não respondeu.", "erro"), ({"tem": True, "total": 1}, "1 item no InventarIA.", "ok"),
        ({"tem": True, "total": 1200}, "1.200 itens no InventarIA.", "ok"), ({"tem": True, "itens": "torto"}, "Nenhum item no InventarIA.", ""), (None, "", "")]),
    ("opFotos", "fotos", "POST api/fotos-da-lista", "Foto do que vocês compram", "A lista e o Comprar agora mostram a foto e o preço da última compra.", [
        ({"aviso": "O InventarIA não respondeu."}, "O InventarIA não respondeu.Num item sem foto", "erro"), ({"total": 1}, "1 consumível com foto no InventarIA. Num item sem foto, ponha a sua nas Ações.", "ok"),
        ({"total": 14}, "14 consumíveis com foto no InventarIA. Num item sem foto, ponha a sua nas Ações.", "ok"), ({"total": 0}, "Num item sem foto, ponha a sua nas Ações.", "ok"), (None, "", "")]),
    ("opAlergia", "alergia", "POST api/alergias", "Alergias da família", "A lista avisa quando alguém não pode comer o produto.", [
        ({"aviso": "O CronologIA não respondeu."}, "O CronologIA não respondeu.", "erro"), ({"pessoas": ["Beto"]}, "De Beto. Um item sem aviso não está liberado: leia o rótulo.", "ok"),
        ({"pessoas": [], "itens": "torto"}, "", ""), (None, "", "")]),
    ("opGenerico", "generico", "POST api/genericos", "O mesmo remédio, mais barato", "Os genéricos do remédio da lista e o preço máximo por lei, pela tabela da Anvisa.", [
        ({"buscando": True}, "Baixando a tabela da Anvisa…", ""), ({"aviso": "A tabela da Anvisa não veio."}, "A tabela da Anvisa não veio.", "erro"), ({}, "", ""),
        ({"tabela": "2026-12-20"}, "Salve o CEP em Configurações › Casa para ver o preço máximo do seu estado.", "erro"),
        ({"tabela": "2026-12-20", "uf": "ES", "itens": "torto"}, "Tabela da Anvisa de 20/12/2026, com o preço máximo de ES.", "ok"), (None, "", "")]),
]
MUDA = """async ([id, liga]) => { const m = await aviso(() => muda('#' + id, liga)); await dorme(80); return [m, txt('#' + id + 'St').replace(/\\u00a0/g, ' '), el(id + 'St').className.replace('ia-st', '').trim()]; }"""


async def as_chaves():
    async with tela(config=CFG) as (pg, api):
        await pg.evaluate("() => T.irPara('mais', 'config')")
        for id_, campo, rota, nome, desligada, casos in CHAVES:
            for resposta, frase, ponto in casos:
                api.respostas[rota] = (None, {}) if resposta is None else (200, resposta)
                r = await pg.evaluate(MUDA, [id_, True])
                frase = frase.replace(".Num item sem foto", ".")
                check(r == [nome + ": ligado", frase, ponto], f"{nome}, com {str(resposta)[:60]} ({r})")
                r = await pg.evaluate(MUDA, [id_, False])
                check(r[1:] == [desligada, ""] and r[0] == nome + ": desligado", f"{nome}: desligado ({r})")
        # as receitas e os dois da Reposição
        r = await pg.evaluate("async () => [await aviso(() => muda('#opReceitas', true)), await aviso(() => muda('#opReceitas', false)), T.estado.repor.memoria]")
        check(r == ["Receitas do MemorIA: ligado", "Receitas do MemorIA: desligado", False], f"as receitas ({r})")
        for resposta, frases in (({"cronologia": {"tem": True, "itens": [{"nome": "Vitamina da Ana"}]}, "inventario": {"tem": False}}, ["1 remédio.", "O InventarIA não está compartilhando: ligue em InventarIA › Opções."]),
                                 ({"cronologia": {"tem": True, "aviso": "O CronologIA não respondeu."}, "inventario": {"tem": True, "itens": [{"nome": "Sabão"}, {"nome": "Pilhas"}]}}, ["O CronologIA não respondeu.", "2 consumíveis."]),
                                 ("nada", ["O CronologIA não está neste Home Assistant.", "O InventarIA não está compartilhando: ligue em InventarIA › Opções."]), ({"cronologia": {"tem": True}, "inventario": {"tem": True}}, ["Nenhum remédio cadastrado.", "Nenhum consumível cadastrado."])):
            api.respostas["GET api/reposicao/fontes"] = (200, resposta)
            r = await pg.evaluate("async () => { for (const i of ['opRepCron', 'opRepInv']){ muda('#' + i, true); await quieto(); } await dorme(150); return [txt('#opRepCronSt'), txt('#opRepInvSt')]; }")
            check(r == frases, f"a Reposição lê os outros apps ({r})")
        r = await pg.evaluate("async () => { muda('#opRepInv', false); await quieto(); await dorme(100); return txt('#opRepInvSt'); }")
        check(r == "Os consumíveis do InventarIA entram na escolha da Reposição.", f"desligada, para que serve ({r})")
        # voltar ao app relê os outros apps; o que não vem não apaga o que há
        api.respostas["GET api/reposicao/fontes"] = (None, {})
        r = await pg.evaluate("async () => { T.REP_F_T = 0; T.repVoltou(); await dorme(100); return [T.REP_F_PEDINDO, txt('#opRepCronSt')]; }")
        check(r == [False, "Nenhum remédio cadastrado."], f"voltou sem conexão: fica o que havia ({r})")


async def na_lista():
    """O que cada chave põe embaixo do item, e o que muda quando a lista muda no meio da pergunta."""
    leite, lyso, rem = (i["produto"] for i in LISTA)
    ligado = dict(CFG, repor={"casa": True, "alergia": True, "generico": True, "fotos": True}, cep="01001000")
    casa = {"tem": True, "total": 9, "itens": {leite: {"txt": "Tem 2, na Cozinha", "quais": "Leite da Ana, Leite do Beto"}, "Sabão novo": {"txt": "Tem 1, na Lavanderia", "quais": ""}}}
    alergia = {"pessoas": ["Beto"], "itens": {leite: {"txt": "Tem leite: Beto não pode.", "curto": "Tem leite", "tipo": "tem"}, lyso: {"txt": "Leia o rótulo.", "curto": "Rótulo", "tipo": "rotulo"}}}
    gen = {"tabela": "2026-12-20", "uf": "ES", "itens": {rem: {"genericos": 1, "receita": True, "maximo": 30, "quantos": "30 comprimidos", "acima": ["flor"], "acima_nomes": ["Drogaria Flor"], "conferir": True, "mais_barato": {"preco": 9.9, "loja": "Farmácia da Ana"}, "busca": "Remédio 50 mg"},
                                                         lyso: {"genericos": 3, "maximo": 0, "acima": [], "acima_nomes": []}}}
    async with tela(config=ligado, respostas={"POST api/em-casa": (200, casa), "POST api/alergias": (200, alergia), "POST api/genericos": (200, gen)}, abertos=True) as (pg, api):
        await pg.evaluate("async () => { await ate(() => document.querySelector('.i-casa') && document.querySelector('.i-alergia') && document.querySelector('.i-gen')); }")
        r = await pg.evaluate("() => [...document.querySelectorAll('.i-casa, .i-alergia, .i-gen, .i-max')].map((e) => e.textContent.replace(/\\s+/g, ' ').trim())")
        for frase in ("Tem 2, na Cozinha (Leite da Ana, Leite do Beto). Tirar da lista", "Tem leite: Beto não pode.", "Leia o rótulo.", "Há 1 genérico com a mesma substância e dose. O mais barato, R$ 9,90 (Farmácia da Ana). Procurar genéricosCom receita, a troca é com o farmacêutico ou o médico.",
                      "Há 3 genéricos com a mesma substância e dose. Procurar genéricos", "Preço máximo por lei: R$ 30,00 (30 comprimidos). Acima dele: Drogaria Flor. Confira se é o mesmo laboratório."):
            check(frase in [x.replace("\xa0", " ") for x in r], f"na lista: {frase} ({r})")
        # o item novo que a casa já tem: dito na hora
        r = await pg.evaluate("async () => { T.estado.lista.push({produto: 'Sabão novo', compras: []}); return [await aviso(() => T.pedeCasa()), txt('.i-casa')]; }")
        check(r[0] == "Sabão novo: tem 1, na Lavanderia.", f"o que entrou e já existe em casa ({r})")
        # a lista muda enquanto a resposta vem: pergunta de novo, com a lista de agora
        api.pedidos.clear()
        await pg.evaluate("""async () => { T.pedeCasa(true); T.pedeAlergia(true); T.pedeGenericos(true); T.pedeFotos(true); T.estado.lista.push({produto: 'Vela', compras: []}); await dorme(300); }""")
        n = {c: sum(1 for m, x in api.pedidos if x == c) for c in ("api/em-casa", "api/alergias", "api/genericos", "api/fotos-da-lista")}
        check(all(v == 2 for v in n.values()), f"a lista mudou no meio: cada um pergunta de novo ({n})")
        # Procurar genéricos: o que o servidor recusa volta no aviso e o botão vale de novo; o que dá abre a janela
        for resposta, frase in (((500, {}), "Não consegui começar a busca. Tente de novo."), ((400, {"erro": "A busca de agora ainda não terminou."}), "A busca de agora ainda não terminou.")):
            api.respostas["POST api/marcas"] = resposta
            r = await pg.evaluate("async () => { const b = document.querySelector('[data-generico]'); return [await aviso(() => b.click()), b.disabled]; }")
            check(r == [frase, False], f"Procurar genéricos recusado ({r})")
        # Tirar da lista, pela linha da casa
        r = await pg.evaluate("async () => { const n = T.estado.lista.length; document.querySelector('.i-casa [data-rm]').click(); await quieto(); return [n - T.estado.lista.length, T.estado.lista.some((i) => /^Leite/.test(i.produto))]; }")
        check(r == [1, False], f"o Tirar da lista ({r})")


async def as_fotos():
    """Pôr, trocar e tirar a foto de um item, com a foto que não abre, sem conexão e recusada."""
    async with tela(config=dict(CFG, repor={"fotos": True}), abertos=True) as (pg, api):
        await pg.evaluate("""() => { window.arquivo = async (id, bom) => { const dt = new DataTransfer(); let bl = new Blob(['isto não é uma foto'], {type: 'image/jpeg'});
            if (bom) { const c = document.createElement('canvas'); c.width = c.height = 40; c.getContext('2d').fillRect(0, 0, 40, 40); bl = await new Promise((r) => c.toBlob(r, 'image/jpeg')); }
            dt.items.add(new File([bl], 'foto.jpg', {type: 'image/jpeg'})); el(id).files = dt.files; el(id).dispatchEvent(new Event('change', {bubbles: true})); }; HTMLInputElement.prototype.click = function () {}; }""")
        por = "async (bom) => await aviso(async () => { document.querySelector('[data-por-foto]').click(); await arquivo('itemFotoArq', bom); })"
        r = await pg.evaluate(por, False)
        check(r == "Não consegui abrir essa foto. Tente outra.", f"o arquivo que não é foto ({r})")
        for resposta, frase in (((None, {}), "Sem conexão com o Home Assistant. Tente de novo."), ((500, {"erro": "A pasta das fotos está cheia."}), "A pasta das fotos está cheia."), ((200, {"id": "0123456789abcdef"}), "Foto em Leite UHT integral · 1 L")):
            api.respostas["POST api/foto-item"] = resposta
            r = await pg.evaluate(por, True)
            check(r == frase, f"a foto do item ({r})")
        check(await pg.evaluate("() => T.estado.lista[0].foto") == "0123456789abcdef", "o item guarda a foto")
        r = await pg.evaluate("async () => [await aviso(() => document.querySelector('[data-tira-foto]').click()), T.estado.lista[0].foto || '']")
        check(r == ["Foto tirada de Leite UHT integral · 1 L", ""], f"o Tirar a foto ({r})")
        # na janela Novo item: a foto entra, sai no × e a que não abre diz por quê
        r = await pg.evaluate("""async () => { T.abreAdd(); await dorme(60); const r = []; el('novaFotoBt').click();
          T.FOTO_PARA = ''; await arquivo('itemFotoArq', true); await ate(() => T.NOVA_FOTO); r.push(txt('#novaFotoBt'), txt('#addFoto .fl-val'), !!document.querySelector('#novaFotoVe img'));
          document.querySelector('#novaFotoVe .foto-rm').click(); r.push(txt('#novaFotoBt'), txt('#addFoto .fl-val'));
          r.push(await aviso(async () => { T.FOTO_PARA = ''; await arquivo('itemFotoArq', false); })); r.push(el('novaFotoBt').disabled); return r; }""")
        check(r == ["Trocar a foto", "· 1 foto", True, "Escolher foto", "· Nenhuma", "Não consegui abrir essa foto. Tente outra.", False], f"a foto no Novo item ({r})")


async def main():
    await as_chaves()
    await na_lista()
    await as_fotos()


asyncio.run(main())
resumo()
