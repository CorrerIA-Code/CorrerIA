# A cobertura da tela: o Roteiro e o Comprar agora em muitas casas: a ordem do Google que não vem, o carrinho da loja com tudo o
# que ele pode dizer, o pedido online de dois, o limite do mês (cabe, passa, acabou, passou) com o Deixar para depois, a compra
# começada numa loja que saiu, a tela acesa e o texto do Mandar a lista. O servidor é de mentira; tudo inventado.
import asyncio
import datetime

from base_e2e import categoria, check, resumo
from estados import tela

HOJE = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-3))).date()
dia = lambda n: (HOJE + datetime.timedelta(days=n)).isoformat()  # noqa: E731
CATS = [categoria("mercados", [("azul", "Mercado Azul", 1), ("verde", "Mercado Verde", 2), ("rosa", "Mercado Rosa", 3)]), categoria("farmacias", [("farma", "Farmácia da Ana", 1)]),
        categoria("online", [("net", "Loja Online Exemplo", None)])]
CFG = {"cep": "01001000", "raio_km": 5, "categorias": ["mercados", "farmacias", "online"], "clubes": [], "sync": {"ativo": False}, "listas": [], "descontos": {}, "reposicao": [], "historico": []}


def item(nome, precos, **k):
    return dict({"produto": nome, "precos": precos}, **k)


def casa(itens, lista=None, **cfg):
    return {"config": dict(CFG, lista=lista or [{"produto": i["produto"]} for i in itens], **cfg), "ofertas": {"categorias": CATS, "lista": itens, "gerado_em": dia(0) + "T10:00:00-03:00"}}


LIMPO = "(s) => txt(s).replace(/\\u00a0/g, ' ')"


async def as_paradas():
    itens = [item("Arroz", {"azul": 10, "verde": 10}), item("Feijão", {"azul": 10, "rosa": 10}), item("Sabão", {"net": {"preco": 2, "frete": 1, "prazo_dias": 1}, "azul": 12}), item("Vela", {"net": {"preco": 3, "frete": None, "prazo_dias": 4}}),
             item("Pilha", {"net": {"preco": 4, "frete": 0}}), item("Colírio", {}), item("Luva", {})]
    d = casa(itens, [{"produto": "Arroz", "qtd": 3}, {"produto": "Feijão"}, {"produto": "Sabão", "qtd": 2}, {"produto": "Vela"}, {"produto": "Pilha"}, {"produto": "Colírio", "qtd": 2}, {"produto": "Luva"}], roteiro={"paradas": 3, "escopo": "tudo"})
    async with tela(**d) as (pg, _api):
        await pg.evaluate("() => { T.irPara('roteiro'); T.pintaRoteiro(); }")
        r = await pg.evaluate(LIMPO, "#rotRes")
        check("em 1 parada + pedido online" in r and "Com 2 paradas" not in r, f"duas lojas pelo mesmo preço: fica a que resolve numa parada ({r})")
        check("3 × Arroz" in r and "R$ 30,00" in r and "2 × Sabão" in r and "R$ 6,00 c/ frete" in r and "R$ 3,00 + frete" in r and "chega em 4 dias" in r, f"a quantidade em cada linha ({r})")
        check("Sem preço em nenhuma loja2 itens2 × ColírioLuva" in r.replace("\n", ""), f"os sem preço, com a quantidade ({r})")
        # só o que se compra pela internet: sem sair de casa
        r = await pg.evaluate("""() => { const l = T.estado.lista; T.estado.lista = l.filter((i) => ['Vela', 'Pilha'].includes(i.produto)); T.pintaRoteiro(); const a = txt('#rotRes');
          T.estado.categorias = ['mercados', 'farmacias']; T.pintaRoteiro(); const b = txt('#rotRes'); T.estado.categorias = ['mercados', 'farmacias', 'online'];
          T.estado.lista = l; T.pintaRoteiro(); return [a, b]; }""")
        check("sem sair de casa" in r[0] and "Abrir rota" not in r[0] and r[1].startswith("Os preços aparecem depois"), f"só pela internet; e com o Online desligado ({r})")
        # o texto do Mandar a lista: com o que foi achado e o que ficou sem preço
        r = (await pg.evaluate("() => T.textoDaLista()")).replace("\xa0", " ")
        check("Loja Online Exemplo (online): R$ 13,00 + frete" in r and "- 2 × Sabão: R$ 6,00 (com frete)" in r and "Sem preço\n- 2 × Colírio\n- Luva" in r, f"o texto da lista ({r})")


async def a_ordem():
    """Duas paradas: a ordem do Google que não vem (recusada, com o motivo, sem conexão) deixa a da mais perto; a que vem vale."""
    itens = [item("Arroz", {"azul": 10}), item("Feijão", {"verde": 10})]
    d = casa(itens, roteiro={"paradas": 2, "escopo": "tudo"})
    km = {"azul": {"km": 1.2, "min": 4}, "verde": {"km": 30, "min": 65}}
    async with tela(respostas={"GET api/rotas": (200, {"ligado": True, "lojas": km})}, **d) as (pg, api):
        nomes = "() => [...document.querySelectorAll('#rotRes .parada-h b')].map((b) => b.textContent)"
        for resposta, frase in (((500, {}), ""), ((200, {"ordem": [], "erro": "O Google não respondeu."}), "O Google não respondeu."), ((None, {}), ""), ((200, {"ordem": ["verde"], "km": 9, "min": 20}), "")):
            api.respostas["POST api/rotas/roteiro"] = resposta
            r = await pg.evaluate("""async () => { T.ROTA_ROT = {}; T.ROTAS_ERRO = ''; T.irPara('roteiro'); T.carregaRotas(); await quieto(); await ate(() => T.ROTAS_LIGADO); T.pintaRoteiro(); await quieto(); await dorme(80); T.pintaRoteiro(); return txt('#rotRes').replace(/\\u00a0/g, ' '); }""")
            check(await pg.evaluate(nomes) == ["Mercado Azul", "Mercado Verde"] and frase in r and "Ordem pelo Google" not in r, f"a ordem do Google não veio ({resposta[0]}): da mais perto ({r})")
        check("1,2 km · 4 min de carro" in r and "30,0 km · 1 h 05 de carro" in r, f"a distância de carro ({r})")
        api.respostas["POST api/rotas/roteiro"] = (200, {"ordem": ["verde", "azul"], "km": 31, "min": 60})
        r = await pg.evaluate("""async () => { T.ROTA_ROT = {}; T.pintaRoteiro(); await quieto(); await dorme(80); return txt('#rotRes').replace(/\\u00a0/g, ' '); }""")
        check(await pg.evaluate(nomes) == ["Mercado Verde", "Mercado Azul"] and "Ordem pelo Google, de carro: 31,0 km e 1 h, ida e volta." in r, f"a ordem do Google ({r})")
        check(await pg.evaluate("() => T.carroTxt('rosa')") == "", "a loja sem rota")


async def o_carrinho():
    itens = [item("Arroz", {"azul": 10}), item("Feijão", {"azul": 5})]
    async with tela(estado={"carrinho": ["Mercado Azul"]}, **casa(itens, [{"produto": "Arroz", "qtd": 2}, {"produto": "Feijão"}])) as (pg, api):
        await pg.evaluate("() => { T.irPara('roteiro'); T.pintaRoteiro(); }")
        cheio = {"loja": "Mercado Azul", "subtotal": 25, "itens": [{"produto": "Arroz", "quantidade": 2, "total": 20, "de": 12}, {"produto": "Feijão", "quantidade": 1, "total": 5}], "retirada": {"preco": 3, "onde": "Centro"},
                 "entrega": {"preco": 9.5}, "frete_gratis": "Faltam R$ 75,00 para o frete grátis", "promocoes": ["Leve 3, pague 2"], "fora": ["Vela"], "sem_produto": ["Luva"]}
        casos = [(cheio, ["2 × Arroz de R$ 12,00R$ 20,00", "FeijãoR$ 5,00", "No siteR$ 25,00", "Retirar (Centro): R$ 3,00 · Entregar: R$ 9,50, total de R$ 34,50", "Faltam R$ 75,00 para o frete grátis.", "Promoções no carrinho: Leve 3, pague 2.", "Fora do estoque agora: Vela.", "Sem o produto achado no site: Luva."]),
                 ({"loja": "Mercado Azul", "retirada": {}, "entrega": {}}, ["No siteR$ 0,00", "Retirar: grátis · Entregar: grátis"])]
        for resposta, frases in casos:
            api.respostas["POST api/carrinho"] = (200, resposta)
            r = await pg.evaluate("async () => { document.querySelector('[data-carrinho]').click(); await ate(() => T.JN); const t = [txt('#jnTit'), txt('#jnCorpo').replace(/\\u00a0/g, ' ')]; T.fechaJanela(); await quieto(); return t; }")
            check(r[0] == "Carrinho no Mercado Azul" and all(f in r[1] for f in frases), f"o carrinho no site ({r})")
        for resposta, frase in (((502, {}), "O site da loja não respondeu. Tente de novo."), ((502, {"erro": "O carrinho mudou."}), "O carrinho mudou."), ((None, {}), "Sem conexão com o Home Assistant. Tente de novo.")):
            api.respostas["POST api/carrinho"] = resposta
            r = await pg.evaluate("async () => { const b = document.querySelector('[data-carrinho]'); const t = await aviso(() => b.click()); return [t, b.disabled, b.textContent]; }")
            check(r == [frase, False, "Simular carrinho"], f"o carrinho não veio e o botão volta ({r})")


async def o_limite():
    """O limite do mês: cabe, passa, acabou no zero e já passou; só com o que é do mercado; e o Deixar para depois."""
    itens = [item("Arroz", {"azul": 40}), item("Feijão", {"azul": 10}), item("Pilha", {"azul": 1}), item("Vela", {"net": {"preco": 5, "frete": 0}, "azul": 9}), item("Pomada da Ana", {"farma": 30}), item("Luva", {}), item("Balde", {})]
    lista = [{"produto": "Arroz", "qtd": 2, "compras": [dia(-40), dia(-10)]}, {"produto": "Feijão"}, {"produto": "Pilha"}, {"produto": "Vela"}, {"produto": "Pomada da Ana"}, {"produto": "Luva"}, {"produto": "Balde"}]
    rep = [{"id": "repo1", "nome": "Feijão", "cada": 10, "unidade": "dia", "desde": dia(-12)}]
    cons = {"inventario": {"tem": True, "itens": [{"nome": "Vela", "dura_ate": dia(5)}]}, "cronologia": {"tem": False}}
    lim = lambda gasto, **k: (200, dict({"nome": "Mercado", "gasto": gasto, "limite": 800, "ate": "2026-12-31", "categorias": ["Mercado"]}, **k))  # noqa: E731
    casos = [(100, "Mercado: sobram R$ 700,00 do limite até 31/12. No mercado, esta lista dá R$ 96,00 e cabe. 2 itens sem preço ficam fora da conta.", None),
             (750, "Passa R$ 46,00 do limite do mêsMercado: sobram R$ 50,00 até 31/12. No mercado, esta lista dá R$ 96,00. 2 itens sem preço ficam fora da conta.", "Passa R$ 46,00"),
             (800, "O limite do mês já acabouMercado: nada sobra até 31/12. No mercado, esta lista dá R$ 96,00.", "O limite já acabou"), (850, "O limite do mês já passouMercado: R$ 50,00 acima até 31/12.", "O limite já passou")]
    async with tela(respostas={"GET api/limite": lim(100), "GET api/reposicao/fontes": (200, cons)}, **casa(itens, lista, reposicao=rep, repor={"limite": True, "inventario": True}, roteiro={"paradas": 2, "escopo": "tudo"})) as (pg, api):
        await pg.evaluate("async () => { T.irPara('roteiro'); T.carregaRepFontes(); await quieto(); await ate(() => T.consDe('Vela')); }")
        for gasto, frase, pe in casos:
            api.respostas["GET api/limite"] = lim(gasto)
            r = await pg.evaluate("async (g) => { await ate(() => !T.LIM_PEDINDO); T.pedeLimite(true); await ate(() => T.LIM && T.LIM.gasto === g); T.pintaRoteiro(); return txt('#rotLimite').replace(/\\u00a0/g, ' '); }", gasto)
            check(frase in r.replace("/2026", ""), f"o limite, com {gasto} gastos ({r})")
            if pe:
                r = await pg.evaluate("async () => { el('rotDepois').click(); await ate(() => T.JN); el('depFim').dispatchEvent(new MouseEvent('click', {bubbles: true})); return [txt('#cpTot').replace(/\\u00a0/g, ' '), el('depFim').disabled, [...document.querySelectorAll('#jnCorpo [role=checkbox]')].map((b) => b.textContent.replace(/\\s+/g, ' ').trim())]; }")
                check(pe in r[0] and r[1] is True, f"o pé da janela ({r})")
                if gasto < 850:
                    await pg.evaluate("async () => { T.fechaJanela(); await quieto(); }")
        # a ordem: primeiro o que ainda dura mais, depois o que não se sabe, no fim o que já acabou
        check([x.split("Dura")[0].split("2 uni")[0].strip()[:4] for x in r[2]] == ["Arro", "Vela", "Pilh", "Feij"] and "2 unidadesDura mais 20 dias" in r[2][0] and "Dura mais 5 dias" in r[2][1] and "Dura" not in r[2][2] and "Já acabou" in r[2][3], f"o que pode esperar vem primeiro ({r[2]})")
        r = await pg.evaluate("""async () => { const bs = [...document.querySelectorAll('#jnCorpo [role=checkbox]')]; bs[0].click(); bs[1].click(); const pe = txt('#cpTot').replace(/\\u00a0/g, ' '); const m = await aviso(() => el('depFim').click()); return [pe, m, T.estado.lista.map((i) => i.produto)]; }""")
        check(r[1] == "2 itens saíram da lista" and r[2] == ["Feijão", "Pilha", "Pomada da Ana", "Luva", "Balde"], f"o Deixar para depois tira os escolhidos ({r})")
        r = await pg.evaluate("async () => { el('rotDepois').click(); await ate(() => T.JN); document.querySelector('#jnCorpo [role=checkbox]').click(); return await aviso(() => el('depFim').click()); }")
        check(r == "1 item saiu da lista", f"e um só ({r})")
        # sobrou só a farmácia: o limite do mercado não aparece
        r = await pg.evaluate("() => { T.estado.lista = T.estado.lista.filter((i) => i.produto === 'Pomada da Ana'); T.pintaRoteiro(); const a = !!el('rotLimite'); T.abreDepois(); return [a, !!T.JN]; }")
        check(r == [False, False], f"só a farmácia: nada do limite do mercado ({r})")


async def a_compra():
    itens = [item("Arroz", {"azul": 10}, base={"quantidade": 1, "unidade": "kg"}, tamanhos=[{"rede": "azul", "embalagem": "Pacote 5 kg", "quantidade": 5, "preco": 30}]), item("Feijão", {"azul": 5}), item("Luva", {})]
    lista = [{"produto": "Arroz", "escolha": {"rede": "azul", "q": 1}}, {"produto": "Feijão", "qtd": 2}, {"produto": "Luva", "qtd": 3}]
    init = """(() => { window.TRAVAS = []; window.PEDE = 'ok'; Object.defineProperty(navigator, 'wakeLock', {configurable: true, value: {request: () => new Promise((ok, no) => { const t = {released: false, release: () => { t.released = true; return Promise.reject(new Error('já solta')); }};
      TRAVAS.push(t); if (PEDE === 'nao') no(new Error('recusado')); else if (PEDE === 'ok') ok(t); else window.DEPOIS = () => ok(t); })}}); })()"""
    async with tela(init=init, **casa(itens, lista)) as (pg, _api):
        await pg.evaluate("() => { T.irPara('roteiro'); T.pintaRoteiro(); }")
        r = await pg.evaluate("""async () => { document.querySelector('[data-comprar]').click(); await ate(() => T.JN); await dorme(50); el('cpLista').dispatchEvent(new MouseEvent('click', {bubbles: true}));
          return [[...document.querySelectorAll('.cp-l')].map((b) => b.textContent.replace(/\\s+/g, ' ').trim().replace(/\\u00a0/g, ' ')), TRAVAS.length, txt('#cpTot').replace(/\\u00a0/g, ' ')]; }""")
        linhas = [x.replace("\xa0", " ") for x in r[0]]
        check(any("Compensa levar" in x for x in linhas) and any("3 unidades" in x and "sem preço" in x for x in linhas) and r[2] == "R$ 0,00no carrinho · faltam 3" and r[1] == 1, f"a lista da loja, com a dica e o sem preço; a tela fica acesa ({r})")
        # voltar para o app: a trava que ainda vale não é pedida de novo; a que o navegador soltou é
        r = await pg.evaluate("""async () => { const v = () => document.dispatchEvent(new Event('visibilitychange')); v(); const a = TRAVAS.length; TRAVAS[0].released = true; v(); await dorme(30); const b = TRAVAS.length;
          PEDE = 'depois'; TRAVAS[1].released = true; v(); T.fechaJanela(); await quieto(); await dorme(60); DEPOIS(); await dorme(30); return [a, b, TRAVAS.map((t) => t.released), T.ACESA]; }""")
        check(r == [1, 2, [True, True, True], None], f"a trava da tela: uma por vez, e a que chega depois de fechar é solta ({r})")
        # recusada: o vídeo mudo no lugar; fechada antes da recusa, nada
        r = await pg.evaluate("""async () => { PEDE = 'nao'; const abre = async () => { document.querySelector('[data-comprar]').click(); await ate(() => T.JN); }; await abre(); await ate(() => document.querySelector('video.tela-acesa')); const a = !!document.querySelector('video.tela-acesa');
          document.dispatchEvent(new Event('visibilitychange')); const b = document.querySelectorAll('video.tela-acesa').length; T.fechaJanela(); await quieto(); await dorme(60); const c = document.querySelectorAll('video.tela-acesa').length;
          T.telaAcesa(true); T.telaAcesa(false); await dorme(30); const d = document.querySelectorAll('video.tela-acesa').length;
          const cs = HTMLCanvasElement.prototype.captureStream; HTMLCanvasElement.prototype.captureStream = () => { throw new Error('sem vídeo'); }; T.telaAcesa(true); await dorme(30); const e = document.querySelectorAll('video.tela-acesa').length; T.telaAcesa(false); HTMLCanvasElement.prototype.captureStream = cs; PEDE = 'ok'; return [a, b, c, d, e]; }""")
        check(r == [True, 1, 0, 0, 0], f"recusada, o vídeo mudo, que sai ao fechar ({r})")
        # marca um: a compra fica guardada; a loja que saiu das paradas continua à mão
        r = await pg.evaluate("""async () => { document.querySelector('[data-comprar]').click(); await ate(() => T.JN); document.querySelector('.cp-l').click(); await dorme(500); T.fechaJanela(); await quieto(); await dorme(60); const a = txt('#rotRes [data-comprar]');
          T.itemDe('Arroz'); T.D.lista.forEach((i) => { i.precos = i.produto === 'Luva' ? {verde: 3} : {}; i.tamanhos = []; }); T.D.categorias[0].redes = T.D.categorias[0].redes.filter((r) => r.id !== 'azul'); T.indexa(); T.pintaRoteiro();
          const b = txt('#rotRes .parada'); document.querySelector('#rotRes [data-comprar="azul"]').click(); await ate(() => T.JN); return [a, b, txt('#jnTit')]; }""")
        check(r[0] == "Continuar a compra" and r[1].startswith("Mercado Azul1 item marcado") and r[2] == "Compra em Mercado Azul", f"a compra começada numa loja que saiu ({r})")
        r = await pg.evaluate("async () => { const m = await aviso(() => el('cpFim').click()); return [m, T.PAGO && T.PAGO.loja, T.estado.lista.filter((i) => (i.compras || []).length).map((i) => i.produto)]; }")
        check(len(r[2]) == 1 and r[1] in (None, ""), f"termina a compra de uma loja que saiu ({r})")
        # a lista mudou em outro aparelho: o que está marcado já não está nela
        r = await pg.evaluate("""async () => { T.pintaRoteiro(); document.querySelector('#rotRes [data-comprar="verde"]').click(); await ate(() => T.JN); document.querySelector('.cp-l').click(); T.estado.lista = T.estado.lista.filter((i) => i.produto !== 'Luva'); el('cpFim').click(); await dorme(50); const a = !!T.JN; T.fechaJanela(); await quieto(); await dorme(500); return a; }""")
        check(r is True, "o marcado saiu da lista: o Terminar não registra nada")


async def o_texto():
    """O Mandar a lista: o preço de clube, o similar escolhido, o tamanho que compensa e o preço visto antes, cada um dito."""
    antes, agora = dia(-3) + "T10:00:00-03:00", dia(0) + "T10:00:00-03:00"
    itens = [item("Arroz", {"azul": {"preco": 12, "clube": 10}}, vistos={"azul": {"via": "site", "em": antes}, "verde": {"via": "site", "em": agora}}),
             item("Frango", {"azul": 20}, base={"quantidade": 1, "unidade": "kg"}, similares=[{"rede": "azul", "nome": "Sobrecoxa 1 kg", "quantidade": 1, "preco": 14}]),
             item("Sabão", {"azul": 10}, base={"quantidade": 1, "unidade": "kg"}, tamanhos=[{"rede": "azul", "embalagem": "Pacote 2 kg", "quantidade": 2, "preco": 12}, {"rede": "azul", "embalagem": "Pacote 3 kg", "quantidade": 3, "preco": 20}]),
             item("Vela", {"rosa": 4})]
    lista = [{"produto": "Arroz"}, {"produto": "Frango", "similares": True, "escolha": {"rede": "azul", "q": 1, "obs": "Sobrecoxa 1 kg", "sim": True}}, {"produto": "Sabão", "compras": [dia(-30), dia(-15), dia(-1)]}, {"produto": "Vela"}]
    async with tela(**casa(itens, lista, clubes=["azul"], roteiro={"paradas": 1, "escopo": "tudo"})) as (pg, _api):
        r = (await pg.evaluate("() => T.textoDaLista()")).replace("\xa0", " ")
        for f in ("- Arroz: R$ 10,00 (clube, visto em ", "- Frango: R$ 14,00 (similar: Sobrecoxa 1 kg)", "- Sabão: R$ 12,00 (Pacote 2 kg)", "Sem preço nestas lojas\n- Vela"):
            check(f in r, f"no texto: {f!r} ({r})")
        await pg.evaluate("() => { T.irPara('roteiro'); T.pintaRoteiro(); }")
        r = await pg.evaluate(LIMPO, "#rotRes")
        check("Similar: Sobrecoxa 1 kg" in r and "Pacote 2 kg, o que compensa mais" in r and "Sem preço nas lojas deste roteiro1 item" in r, f"e nas paradas ({r})")
        # copiar sem o clipboard do navegador, e com ele sem deixar
        r = await pg.evaluate("""async () => { Object.defineProperty(navigator, 'clipboard', {configurable: true, value: undefined}); const e0 = document.execCommand, r = [];
          document.execCommand = () => true; r.push(await aviso(() => T.mandaLista())); document.execCommand = () => { throw new Error('não'); }; r.push(await aviso(() => T.mandaLista())); document.execCommand = e0; return r; }""")
        check(r == ["Lista copiada", "Não consegui copiar. Tente de novo."], f"copiar à mão ({r})")


async def main():
    for f in (as_paradas, a_ordem, o_carrinho, o_limite, a_compra, o_texto):
        await f()


if __name__ == "__main__":
    asyncio.run(main())
    resumo()
