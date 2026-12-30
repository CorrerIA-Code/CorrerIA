# A cobertura da tela: o Roteiro e o Comprar agora em muitas casas: a ordem do Google que não vem, o carrinho da loja com tudo o
# que ele pode dizer, o pedido online de dois, o limite do mês (cabe, passa, acabou, passou) com o Deixar para depois, a compra
# começada numa loja que saiu, a tela acesa e o texto do Mandar a lista. O servidor é de mentira; tudo inventado.
import asyncio
import datetime

from base_e2e import category, check, summary
from states import screen

TODAY = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-3))).date()
day = lambda n: (TODAY + datetime.timedelta(days=n)).isoformat()  # noqa: E731
CATS = [category("mercados", [("azul", "Mercado Azul", 1), ("verde", "Mercado Verde", 2), ("rosa", "Mercado Rosa", 3)]), category("farmacias", [("farma", "Farmácia da Ana", 1)]),
        category("online", [("net", "Loja Online Exemplo", None)])]
CFG = {"cep": "01001000", "raio_km": 5, "categorias": ["mercados", "farmacias", "online"], "clubes": [], "sync": {"ativo": False}, "listas": [], "descontos": {}, "reposicao": [], "historico": []}


def item(name, price_values, **k):
    return dict({"produto": name, "precos": price_values}, **k)


def home(items, item_list=None, **cfg):
    return {"config": dict(CFG, lista=item_list or [{"produto": i["produto"]} for i in items], **cfg), "offers": {"categorias": CATS, "lista": items, "gerado_em": day(0) + "T10:00:00-03:00"}}


CLEAN = "(s) => txt(s).replace(/\\u00a0/g, ' ')"


async def the_stops():
    items = [item("Arroz", {"azul": 10, "verde": 10}), item("Feijão", {"azul": 10, "rosa": 10}), item("Sabão", {"net": {"preco": 2, "frete": 1, "prazo_dias": 1}, "azul": 12}), item("Vela", {"net": {"preco": 3, "frete": None, "prazo_dias": 4}}),
             item("Pilha", {"net": {"preco": 4, "frete": 0}}), item("Colírio", {}), item("Luva", {})]
    d = home(items, [{"produto": "Arroz", "qtd": 3}, {"produto": "Feijão"}, {"produto": "Sabão", "qtd": 2}, {"produto": "Vela"}, {"produto": "Pilha"}, {"produto": "Colírio", "qtd": 2}, {"produto": "Luva"}], roteiro={"paradas": 3, "escopo": "tudo"})
    async with screen(**d) as (pg, _api):
        await pg.evaluate("() => { T.goTo('roteiro'); T.renderItinerary(); }")
        r = await pg.evaluate(CLEAN, "#route-result")
        check("em 1 parada + pedido online" in r and "Com 2 paradas" not in r, f"duas lojas pelo mesmo preço: fica a que resolve numa parada ({r})")
        check("3 × Arroz" in r and "R$ 30,00" in r and "2 × Sabão" in r and "R$ 6,00 c/ frete" in r and "R$ 3,00 + frete" in r and "chega em 4 dias" in r, f"a quantidade em cada linha ({r})")
        check("Sem preço em nenhuma loja2 itens2 × ColírioLuva" in r.replace("\n", ""), f"os sem preço, com a quantidade ({r})")
        # só o que se compra pela internet: sem sair de casa
        r = await pg.evaluate("""() => { const l = T.state.lista; T.state.lista = l.filter((i) => ['Vela', 'Pilha'].includes(i.produto)); T.renderItinerary(); const a = txt('#route-result');
          T.state.categorias = ['mercados', 'farmacias']; T.renderItinerary(); const b = txt('#route-result'); T.state.categorias = ['mercados', 'farmacias', 'online'];
          T.state.lista = l; T.renderItinerary(); return [a, b]; }""")
        check("sem sair de casa" in r[0] and "Abrir rota" not in r[0] and r[1].startswith("Os preços aparecem depois"), f"só pela internet; e com o Online desligado ({r})")
        # o texto do Mandar a lista: com o que foi achado e o que ficou sem preço
        r = (await pg.evaluate("() => T.listText()")).replace("\xa0", " ")
        check("Loja Online Exemplo (online): R$ 13,00 + frete" in r and "- 2 × Sabão: R$ 6,00 (com frete)" in r and "Sem preço\n- 2 × Colírio\n- Luva" in r, f"o texto da lista ({r})")


async def the_order():
    """Duas paradas: a ordem do Google que não vem (recusada, com o motivo, sem conexão) deixa a da mais perto; a que vem vale."""
    items = [item("Arroz", {"azul": 10}), item("Feijão", {"verde": 10})]
    d = home(items, roteiro={"paradas": 2, "escopo": "tudo"})
    km = {"azul": {"km": 1.2, "min": 4}, "verde": {"km": 30, "min": 65}}
    async with screen(responses={"GET api/rotas": (200, {"ligado": True, "lojas": km})}, **d) as (pg, api):
        names = "() => [...document.querySelectorAll('#route-result .stop-h b')].map((b) => b.textContent)"
        for response, sentence in (((500, {}), ""), ((200, {"ordem": [], "erro": "O Google não respondeu."}), "O Google não respondeu."), ((None, {}), ""), ((200, {"ordem": ["verde"], "km": 9, "min": 20}), "")):
            api.responses["POST api/rotas/roteiro"] = response
            r = await pg.evaluate("""async () => { T.ROUTE_ROT = {}; T.ROUTES_ERROR = ''; T.goTo('roteiro'); T.loadsRoutes(); await quieto(); await ate(() => T.ROUTES_ENABLED); T.renderItinerary(); await quieto(); await dorme(80); T.renderItinerary(); return txt('#route-result').replace(/\\u00a0/g, ' '); }""")
            check(await pg.evaluate(names) == ["Mercado Azul", "Mercado Verde"] and sentence in r and "Ordem pelo Google" not in r, f"a ordem do Google não veio ({response[0]}): da mais perto ({r})")
        check("1,2 km · 4 min de carro" in r and "30,0 km · 1 h 05 de carro" in r, f"a distância de carro ({r})")
        api.responses["POST api/rotas/roteiro"] = (200, {"ordem": ["verde", "azul"], "km": 31, "min": 60})
        r = await pg.evaluate("""async () => { T.ROUTE_ROT = {}; T.renderItinerary(); await quieto(); await dorme(80); return txt('#route-result').replace(/\\u00a0/g, ' '); }""")
        check(await pg.evaluate(names) == ["Mercado Verde", "Mercado Azul"] and "Ordem pelo Google, de carro: 31,0 km e 1 h, ida e volta." in r, f"a ordem do Google ({r})")
        check(await pg.evaluate("() => T.cartTxt('rosa')") == "", "a loja sem rota")


async def the_cart():
    items = [item("Arroz", {"azul": 10}), item("Feijão", {"azul": 5})]
    async with screen(state={"carrinho": ["Mercado Azul"]}, **home(items, [{"produto": "Arroz", "qtd": 2}, {"produto": "Feijão"}])) as (pg, api):
        await pg.evaluate("() => { T.goTo('roteiro'); T.renderItinerary(); }")
        full = {"loja": "Mercado Azul", "subtotal": 25, "itens": [{"produto": "Arroz", "quantidade": 2, "total": 20, "de": 12}, {"produto": "Feijão", "quantidade": 1, "total": 5}], "retirada": {"preco": 3, "onde": "Centro"},
                 "entrega": {"preco": 9.5}, "frete_gratis": "Faltam R$ 75,00 para o frete grátis", "promocoes": ["Leve 3, pague 2"], "fora": ["Vela"], "sem_produto": ["Luva"]}
        cases = [(full, ["2 × Arroz de R$ 12,00R$ 20,00", "FeijãoR$ 5,00", "No siteR$ 25,00", "Retirar (Centro): R$ 3,00 · Entregar: R$ 9,50, total de R$ 34,50", "Faltam R$ 75,00 para o frete grátis.", "Promoções no carrinho: Leve 3, pague 2.", "Fora do estoque agora: Vela.", "Sem o produto achado no site: Luva."]),
                 ({"loja": "Mercado Azul", "retirada": {}, "entrega": {}}, ["No siteR$ 0,00", "Retirar: grátis · Entregar: grátis"])]
        for response, sentences in cases:
            api.responses["POST api/carrinho"] = (200, response)
            r = await pg.evaluate("async () => { document.querySelector('[data-carrinho]').click(); await ate(() => T.DLG); const t = [txt('#jnTit'), txt('#window-body').replace(/\\u00a0/g, ' ')]; T.closeDialog(); await quieto(); return t; }")
            check(r[0] == "Carrinho no Mercado Azul" and all(f in r[1] for f in sentences), f"o carrinho no site ({r})")
        for response, sentence in (((502, {}), "O site da loja não respondeu. Tente de novo."), ((502, {"erro": "O carrinho mudou."}), "O carrinho mudou."), ((None, {}), "Sem conexão com o Home Assistant. Tente de novo.")):
            api.responses["POST api/carrinho"] = response
            r = await pg.evaluate("async () => { const b = document.querySelector('[data-carrinho]'); const t = await aviso(() => b.click()); return [t, b.disabled, b.textContent]; }")
            check(r == [sentence, False, "Simular carrinho"], f"o carrinho não veio e o botão volta ({r})")


async def the_limit():
    """O limite do mês: cabe, passa, acabou no zero e já passou; só com o que é do mercado; e o Deixar para depois."""
    items = [item("Arroz", {"azul": 40}), item("Feijão", {"azul": 10}), item("Pilha", {"azul": 1}), item("Vela", {"net": {"preco": 5, "frete": 0}, "azul": 9}), item("Pomada da Ana", {"farma": 30}), item("Luva", {}), item("Balde", {})]
    item_list = [{"produto": "Arroz", "qtd": 2, "compras": [day(-40), day(-10)]}, {"produto": "Feijão"}, {"produto": "Pilha"}, {"produto": "Vela"}, {"produto": "Pomada da Ana"}, {"produto": "Luva"}, {"produto": "Balde"}]
    rep = [{"id": "repo1", "nome": "Feijão", "cada": 10, "unidade": "dia", "desde": day(-12)}]
    cons = {"inventario": {"tem": True, "itens": [{"nome": "Vela", "dura_ate": day(5)}]}, "cronologia": {"tem": False}}
    lim = lambda expense, **k: (200, dict({"nome": "Mercado", "gasto": expense, "limite": 800, "ate": "2026-12-31", "categorias": ["Mercado"]}, **k))  # noqa: E731
    cases = [(100, "Mercado: sobram R$ 700,00 do limite até 31/12. No mercado, esta lista dá R$ 96,00 e cabe. 2 itens sem preço ficam fora da conta.", None),
             (750, "Passa R$ 46,00 do limite do mêsMercado: sobram R$ 50,00 até 31/12. No mercado, esta lista dá R$ 96,00. 2 itens sem preço ficam fora da conta.", "Passa R$ 46,00"),
             (800, "O limite do mês já acabouMercado: nada sobra até 31/12. No mercado, esta lista dá R$ 96,00.", "O limite já acabou"), (850, "O limite do mês já passouMercado: R$ 50,00 acima até 31/12.", "O limite já passou")]
    async with screen(responses={"GET api/limite": lim(100), "GET api/reposicao/fontes": (200, cons)}, **home(items, item_list, reposicao=rep, repor={"limite": True, "inventario": True}, roteiro={"paradas": 2, "escopo": "tudo"})) as (pg, api):
        await pg.evaluate("async () => { T.goTo('roteiro'); T.loadsRepeatSources(); await quieto(); await ate(() => T.consOf('Vela')); }")
        for expense, sentence, foot in cases:
            api.responses["GET api/limite"] = lim(expense)
            r = await pg.evaluate("async (g) => { await ate(() => !T.LIM_REQUESTING); T.asksLimit(true); await ate(() => T.LIM && T.LIM.gasto === g); T.renderItinerary(); return txt('#route-limit').replace(/\\u00a0/g, ' '); }", expense)
            check(sentence in r.replace("/2026", ""), f"o limite, com {expense} gastos ({r})")
            if foot:
                r = await pg.evaluate("async () => { el('route-later').click(); await ate(() => T.DLG); el('dep-end').dispatchEvent(new MouseEvent('click', {bubbles: true})); return [txt('#purchase-tot').replace(/\\u00a0/g, ' '), el('dep-end').disabled, [...document.querySelectorAll('#window-body [role=checkbox]')].map((b) => b.textContent.replace(/\\s+/g, ' ').trim())]; }")
                check(foot in r[0] and r[1] is True, f"o pé da janela ({r})")
                if expense < 850:
                    await pg.evaluate("async () => { T.closeDialog(); await quieto(); }")
        # a ordem: primeiro o que ainda dura mais, depois o que não se sabe, no fim o que já acabou
        check([x.split("Dura")[0].split("2 uni")[0].strip()[:4] for x in r[2]] == ["Arro", "Vela", "Pilh", "Feij"] and "2 unidadesDura mais 20 dias" in r[2][0] and "Dura mais 5 dias" in r[2][1] and "Dura" not in r[2][2] and "Já acabou" in r[2][3], f"o que pode esperar vem primeiro ({r[2]})")
        r = await pg.evaluate("""async () => { const bs = [...document.querySelectorAll('#window-body [role=checkbox]')]; bs[0].click(); bs[1].click(); const pe = txt('#purchase-tot').replace(/\\u00a0/g, ' '); const m = await aviso(() => el('dep-end').click()); return [pe, m, T.state.lista.map((i) => i.produto)]; }""")
        check(r[1] == "2 itens saíram da lista" and r[2] == ["Feijão", "Pilha", "Pomada da Ana", "Luva", "Balde"], f"o Deixar para depois tira os escolhidos ({r})")
        r = await pg.evaluate("async () => { el('route-later').click(); await ate(() => T.DLG); document.querySelector('#window-body [role=checkbox]').click(); return await aviso(() => el('dep-end').click()); }")
        check(r == "1 item saiu da lista", f"e um só ({r})")
        # sobrou só a farmácia: o limite do mercado não aparece
        r = await pg.evaluate("() => { T.state.lista = T.state.lista.filter((i) => i.produto === 'Pomada da Ana'); T.renderItinerary(); const a = !!el('route-limit'); T.openLater(); return [a, !!T.DLG]; }")
        check(r == [False, False], f"só a farmácia: nada do limite do mercado ({r})")


async def the_purchase():
    items = [item("Arroz", {"azul": 10}, base={"quantidade": 1, "unidade": "kg"}, tamanhos=[{"rede": "azul", "embalagem": "Pacote 5 kg", "quantidade": 5, "preco": 30}]), item("Feijão", {"azul": 5}), item("Luva", {})]
    item_list = [{"produto": "Arroz", "escolha": {"rede": "azul", "q": 1}}, {"produto": "Feijão", "qtd": 2}, {"produto": "Luva", "qtd": 3}]
    init = """(() => { window.TRAVAS = []; window.PEDE = 'ok'; Object.defineProperty(navigator, 'wakeLock', {configurable: true, value: {request: () => new Promise((ok, no) => { const t = {released: false, release: () => { t.released = true; return Promise.reject(new Error('já solta')); }};
      TRAVAS.push(t); if (PEDE === 'nao') no(new Error('recusado')); else if (PEDE === 'ok') ok(t); else window.DEPOIS = () => ok(t); })}}); })()"""
    async with screen(init=init, **home(items, item_list)) as (pg, _api):
        await pg.evaluate("() => { T.goTo('roteiro'); T.renderItinerary(); }")
        r = await pg.evaluate("""async () => { document.querySelector('[data-comprar]').click(); await ate(() => T.DLG); await dorme(50); el('purchase-list').dispatchEvent(new MouseEvent('click', {bubbles: true}));
          return [[...document.querySelectorAll('.purchase-l')].map((b) => b.textContent.replace(/\\s+/g, ' ').trim().replace(/\\u00a0/g, ' ')), TRAVAS.length, txt('#purchase-tot').replace(/\\u00a0/g, ' ')]; }""")
        rows = [x.replace("\xa0", " ") for x in r[0]]
        check(any("Compensa levar" in x for x in rows) and any("3 unidades" in x and "sem preço" in x for x in rows) and r[2] == "R$ 0,00no carrinho · faltam 3" and r[1] == 1, f"a lista da loja, com a dica e o sem preço; a tela fica acesa ({r})")
        # voltar para o app: a trava que ainda vale não é pedida de novo; a que o navegador soltou é
        r = await pg.evaluate("""async () => { const v = () => document.dispatchEvent(new Event('visibilitychange')); v(); const a = TRAVAS.length; TRAVAS[0].released = true; v(); await dorme(30); const b = TRAVAS.length;
          PEDE = 'depois'; TRAVAS[1].released = true; v(); T.closeDialog(); await quieto(); await dorme(60); DEPOIS(); await dorme(30); return [a, b, TRAVAS.map((t) => t.released), T.LIT]; }""")
        check(r == [1, 2, [True, True, True], None], f"a trava da tela: uma por vez, e a que chega depois de fechar é solta ({r})")
        # recusada: o vídeo mudo no lugar; fechada antes da recusa, nada
        r = await pg.evaluate("""async () => { PEDE = 'nao'; const abre = async () => { document.querySelector('[data-comprar]').click(); await ate(() => T.DLG); }; await abre(); await ate(() => document.querySelector('video.screen-awake')); const a = !!document.querySelector('video.screen-awake');
          document.dispatchEvent(new Event('visibilitychange')); const b = document.querySelectorAll('video.screen-awake').length; T.closeDialog(); await quieto(); await dorme(60); const c = document.querySelectorAll('video.screen-awake').length;
          T.screenOn(true); T.screenOn(false); await dorme(30); const d = document.querySelectorAll('video.screen-awake').length;
          const cs = HTMLCanvasElement.prototype.captureStream; HTMLCanvasElement.prototype.captureStream = () => { throw new Error('sem vídeo'); }; T.screenOn(true); await dorme(30); const e = document.querySelectorAll('video.screen-awake').length; T.screenOn(false); HTMLCanvasElement.prototype.captureStream = cs; PEDE = 'ok'; return [a, b, c, d, e]; }""")
        check(r == [True, 1, 0, 0, 0], f"recusada, o vídeo mudo, que sai ao fechar ({r})")
        # marca um: a compra fica guardada; a loja que saiu das paradas continua à mão
        r = await pg.evaluate("""async () => { document.querySelector('[data-comprar]').click(); await ate(() => T.DLG); document.querySelector('.purchase-l').click(); await dorme(500); T.closeDialog(); await quieto(); await dorme(60); const a = txt('#route-result [data-comprar]');
          T.itemOf('Arroz'); T.D.lista.forEach((i) => { i.precos = i.produto === 'Luva' ? {verde: 3} : {}; i.tamanhos = []; }); T.D.categorias[0].redes = T.D.categorias[0].redes.filter((r) => r.id !== 'azul'); T.indexes(); T.renderItinerary();
          const b = txt('#route-result .stop'); document.querySelector('#route-result [data-comprar="azul"]').click(); await ate(() => T.DLG); return [a, b, txt('#jnTit')]; }""")
        check(r[0] == "Continuar a compra" and r[1].startswith("Mercado Azul1 item marcado") and r[2] == "Compra em Mercado Azul", f"a compra começada numa loja que saiu ({r})")
        r = await pg.evaluate("async () => { const m = await aviso(() => el('purchase-end').click()); return [m, T.PAID && T.PAID.loja, T.state.lista.filter((i) => (i.compras || []).length).map((i) => i.produto)]; }")
        check(len(r[2]) == 1 and r[1] in (None, ""), f"termina a compra de uma loja que saiu ({r})")
        # a lista mudou em outro aparelho: o que está marcado já não está nela
        r = await pg.evaluate("""async () => { T.renderItinerary(); document.querySelector('#route-result [data-comprar="verde"]').click(); await ate(() => T.DLG); document.querySelector('.purchase-l').click(); T.state.lista = T.state.lista.filter((i) => i.produto !== 'Luva'); el('purchase-end').click(); await dorme(50); const a = !!T.DLG; T.closeDialog(); await quieto(); await dorme(500); return a; }""")
        check(r is True, "o marcado saiu da lista: o Terminar não registra nada")


async def the_text():
    """O Mandar a lista: o preço de clube, o similar escolhido, o tamanho que compensa e o preço visto antes, cada um dito."""
    before, now = day(-3) + "T10:00:00-03:00", day(0) + "T10:00:00-03:00"
    items = [item("Arroz", {"azul": {"preco": 12, "clube": 10}}, vistos={"azul": {"via": "site", "em": before}, "verde": {"via": "site", "em": now}}),
             item("Frango", {"azul": 20}, base={"quantidade": 1, "unidade": "kg"}, similares=[{"rede": "azul", "nome": "Sobrecoxa 1 kg", "quantidade": 1, "preco": 14}]),
             item("Sabão", {"azul": 10}, base={"quantidade": 1, "unidade": "kg"}, tamanhos=[{"rede": "azul", "embalagem": "Pacote 2 kg", "quantidade": 2, "preco": 12}, {"rede": "azul", "embalagem": "Pacote 3 kg", "quantidade": 3, "preco": 20}]),
             item("Vela", {"rosa": 4})]
    item_list = [{"produto": "Arroz"}, {"produto": "Frango", "similares": True, "escolha": {"rede": "azul", "q": 1, "obs": "Sobrecoxa 1 kg", "sim": True}}, {"produto": "Sabão", "compras": [day(-30), day(-15), day(-1)]}, {"produto": "Vela"}]
    async with screen(**home(items, item_list, clubes=["azul"], roteiro={"paradas": 1, "escopo": "tudo"})) as (pg, _api):
        r = (await pg.evaluate("() => T.listText()")).replace("\xa0", " ")
        for f in ("- Arroz: R$ 10,00 (clube, visto em ", "- Frango: R$ 14,00 (similar: Sobrecoxa 1 kg)", "- Sabão: R$ 12,00 (Pacote 2 kg)", "Sem preço nestas lojas\n- Vela"):
            check(f in r, f"no texto: {f!r} ({r})")
        await pg.evaluate("() => { T.goTo('roteiro'); T.renderItinerary(); }")
        r = await pg.evaluate(CLEAN, "#route-result")
        check("Similar: Sobrecoxa 1 kg" in r and "Pacote 2 kg, o que compensa mais" in r and "Sem preço nas lojas deste roteiro1 item" in r, f"e nas paradas ({r})")
        # copiar sem o clipboard do navegador, e com ele sem deixar
        r = await pg.evaluate("""async () => { Object.defineProperty(navigator, 'clipboard', {configurable: true, value: undefined}); const e0 = document.execCommand, r = [];
          document.execCommand = () => true; r.push(await aviso(() => T.sendList())); document.execCommand = () => { throw new Error('não'); }; r.push(await aviso(() => T.sendList())); document.execCommand = e0; return r; }""")
        check(r == ["Lista copiada", "Não consegui copiar. Tente de novo."], f"copiar à mão ({r})")


async def main():
    for f in (the_stops, the_order, the_cart, the_limit, the_purchase, the_text):
        await f()


if __name__ == "__main__":
    asyncio.run(main())
    summary()
