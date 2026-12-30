# EconomIA 1.79.0: o Adicionar do CorrerIA. Dentro de um Home Assistant de mentira (a mesma origem, como no Ingress, com o X-Ingress-Path em cada
# pedido), uma página em volta faz o papel do CorrerIA: abre <tela>/?novo=<tipo>&janela=1 num quadro, guarda os avisos que chegam (pronto, salvo,
# fechou) e manda a ordem fechar. Confere: só a janela de cadastro na página, salvar de verdade (o item na lista, a reposição), fechar com e sem
# mudança, o X, o Esc, o Descartar, o Salvar da pergunta, os quadrinhos do Adicionar item (o Histórico também salva), um tipo que o app não tem, o
# endereço da tela no correria.json, nenhuma entrada no histórico e o caminho /novo/<tipo> com o app de sempre. Casa e itens inventados.
import asyncio
import json
import os

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, check, waits, page, summary

TOKEN = "/api/hassio_ingress/TokenDeTeste123"
HA = "http://ha.test"
# a página em volta (o CorrerIA): os avisos que chegam do quadro, a ordem fechar e um quadro novo para cada vez
FRAME = """<!doctype html><html><body style="margin:0">
<script>
window.avisos = [];
addEventListener('message', (e) => {
  const f = document.querySelector('iframe');
  if (e.data && e.data.novo) avisos.push(Object.assign({origem: e.origin, doQuadro: !!f && e.source === f.contentWindow}, e.data));
});
window.abre = (q) => {
  document.querySelectorAll('iframe').forEach((f) => f.remove());
  avisos.length = 0;
  const f = document.createElement('iframe');
  f.src = '%s/' + q;
  f.style.cssText = 'position:fixed;inset:0;width:100%%;height:100%%;border:0';
  document.body.append(f);
};
window.manda = (o) => document.querySelector('iframe').contentWindow.postMessage(o, location.origin);
</script></body></html>""" % TOKEN

CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "correria": True,
       "lista": [{"produto": "Leite integral", "compras": []}],
       "historico": [{"produto": "Sabonete de erva-doce", "compras": ["2026-10-01", "2026-11-01"], "saiu": "2026-11-02"}],
       "reposicao": [{"id": "aaaa1", "nome": "Ração 15 kg", "cada": 30, "unidade": "dia", "desde": "2026-11-20"}]}

DIALOG_ONLY = """() => {
  const vis = (s) => { const e = document.querySelector(s); return !!e && getComputedStyle(e).display !== 'none' && !e.hidden; };
  const j = document.querySelector('#window .window').getBoundingClientRect();
  return {janela: vis('#window'), alto: vis('header.header'), barra: vis('#views'), lado: vis('#sidebar'), telaAtras: vis('#v-lista'),
    fundo: getComputedStyle(document.getElementById('window')).backgroundColor,
    pagina: getComputedStyle(document.body).backgroundColor === getComputedStyle(document.querySelector('#window .window')).backgroundColor,
    sombra: getComputedStyle(document.querySelector('#window .window')).boxShadow,
    inteira: Math.round(j.width) === innerWidth && Math.round(j.height) === innerHeight,
    titulo: document.getElementById('window-heading-txt').textContent};
}"""


def saved_config(app):
    return app.saved_config()


async def notices(pg):
    return await pg.evaluate("() => avisos.map((a) => { const o = Object.assign({}, a); delete o.origem; delete o.doQuadro; return o; })")


async def board(pg, q):
    """Abre o quadro (o que o CorrerIA faz) e espera o primeiro aviso; devolve o quadro."""
    await pg.evaluate("(q) => abre(q)", q)
    await waits(pg, "() => avisos.length > 0", 15000)
    return next(f for f in pg.frames if f.parent_frame and not f.is_detached() and "novo=" in f.url)


async def wait_notice(pg, n):
    await waits(pg, f"() => avisos.length >= {n}")


async def main():
    with App(CFG, fetch=False) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            base = app.url.rstrip("/")
            header_map = []
            network = {"como": "", "gravou": 0}  # Caiu (o salvar não chega) ou lenta (chega e não responde)

            async def serve(route):
                url = route.request.url
                if url.rstrip("/") == HA:
                    await route.fulfill(body=FRAME, content_type="text/html")
                elif url.startswith(HA + TOKEN + "/"):
                    # pelo servidor do app, como o Ingress faz: com o endereço da tela no cabeçalho
                    hdr = dict(route.request.headers, **{"x-ingress-path": TOKEN})
                    header_map.append(url)
                    if route.request.method == "PUT" and url.endswith("/api/config"):
                        network["gravou"] += 1
                        if network["como"] == "caiu":
                            return await route.abort()
                        if network["como"] == "lenta":
                            return None
                    await route.fulfill(response=await route.fetch(url=base + "/" + url[len(HA + TOKEN + "/"):], headers=hdr))
                else:
                    await route.fulfill(status=404, body="")
                return None

            await pg.context.route(HA + "/**", serve)
            await pg.goto(HA + "/")
            hist0 = await pg.evaluate("history.length")

            # ----- o item da lista de compras: só a janela, o pronto e o salvo com o nome -----
            fr = await board(pg, "?novo=item&janela=1")
            check(await notices(pg) == [{"novo": "pronto", "tipo": "item"}], f"o pronto, com o tipo ({await notices(pg)})")
            check(await pg.evaluate("() => avisos[0].origem === location.origin && avisos[0].doQuadro"), "o aviso vem do quadro, com a origem da página")
            so = await fr.evaluate(DIALOG_ONLY)
            check(so["janela"] and so["titulo"] == "Novo item", f"a janela Novo item aberta ({so['titulo']})")
            check(not so["alto"] and not so["barra"] and not so["lado"] and not so["telaAtras"],
                  f"sem o alto, a barra de baixo, a barra lateral e a tela atrás ({so})")
            check(so["fundo"] == "rgba(0, 0, 0, 0)" and so["sombra"] == "none" and so["pagina"],
                  f"sem a sombra escura: o fundo da página é o do cartão ({so['fundo']}, {so['sombra']})")
            check(so["inteira"], "a janela ocupa a página toda")
            check(await fr.evaluate("() => document.getElementById('window-body').contains(document.getElementById('addForm'))"),
                  "dentro, o Adicionar item de sempre (o campo, Onde comprar e o Adicionar)")
            check(await fr.evaluate("() => getComputedStyle(document.querySelector('#addForm button[type=submit]')).backgroundColor") == "rgb(26, 127, 55)",
                  "o Adicionar da janela é o verde (o botão que grava)")
            await pg.screenshot(path=os.path.join(SHOTS, "ec-novo-item.png"))
            with open(os.path.join(app.folder, "share", "correria.json"), encoding="utf-8") as f:
                cj = json.load(f)
            check(cj.get("tela") == TOKEN, f"o endereço da tela (o X-Ingress-Path) no correria.json ({cj.get('tela')})")
            check([n["tipo"] for n in cj.get("novos", [])] == ["item", "reposicao"], f"os novos no correria.json ({cj.get('novos')})")
            await fr.fill("#new-item", "Café torrado 500 g")
            await fr.click("#addForm button[type=submit]")
            await wait_notice(pg, 2)
            check(await notices(pg) == [{"novo": "pronto", "tipo": "item"}, {"novo": "salvo", "tipo": "item", "nome": "Café torrado 500 g"}],
                  f"o salvo, com o nome do item ({await notices(pg)})")
            check("Café torrado 500 g" in [i["produto"] for i in saved_config(app)["lista"]], "o item está na lista do servidor")
            check(await fr.evaluate("() => document.getElementById('window').hidden"), "depois do salvo, a janela fecha")

            # ----- O Adicionar e abrir
            # outro avisa o adicionado e deixa a janela aberta, limpa; o Adicionar depois fecha com o salvo do que faltava -----
            fr = await board(pg, "?novo=item&janela=1")
            bt = await fr.evaluate("""() => { const o = document.getElementById('add-other'), a = document.querySelector('#addForm button[type=submit]'),
              ro = o.getBoundingClientRect(), ra = a.getBoundingClientRect();
              return [o.hidden, o.textContent.trim(), Math.round(ro.width) === Math.round(ra.width), Math.round(ro.top) === Math.round(ra.top), ro.left < ra.left]; }""")
            check(bt == [False, "Adicionar e abrir outro", True, True, True], f"o Adicionar e abrir outro à esquerda do Adicionar, do mesmo tamanho ({bt})")
            await fr.fill("#new-item", "Feijão preto 1 kg")
            await fr.click("#add-other")
            await wait_notice(pg, 2)
            check((await notices(pg))[1:] == [{"novo": "adicionado", "tipo": "item", "nome": "Feijão preto 1 kg"}], f"o adicionado, com o nome ({await notices(pg)})")
            check(await fr.evaluate("() => !document.getElementById('window').hidden && document.getElementById('new-item').value === ''"),
                  "a janela fica aberta, com o campo limpo")
            check("Adicionado. Pode adicionar o próximo." in await fr.evaluate("() => document.getElementById('toast').textContent"), "o aviso do próximo")
            check("Feijão preto 1 kg" in [i["produto"] for i in saved_config(app)["lista"]], "o item no servidor")
            await fr.fill("#new-item", "Lentilha 500 g")
            await fr.click("#addForm button[type=submit]")
            await wait_notice(pg, 3)
            check((await notices(pg))[2:] == [{"novo": "salvo", "tipo": "item", "nome": "Lentilha 500 g"}], f"o Adicionar depois: o salvo só do novo ({await notices(pg)})")
            fr = await board(pg, "?novo=item&janela=1")
            await fr.fill("#new-item", "Grão-de-bico 500 g")
            await fr.click("#add-other")
            await wait_notice(pg, 2)
            await fr.click("#window-x")
            await wait_notice(pg, 3)
            check([a["novo"] for a in await notices(pg)] == ["pronto", "adicionado", "fechou"], f"o outro e o X: o adicionado e o fechou ({await notices(pg)})")

            # ----- a ordem fechar sem mudança: fecha e avisa -----
            fr = await board(pg, "?novo=item&janela=1")
            await pg.evaluate("() => manda({novo: 'outra coisa'})")
            await fr.evaluate("() => window.postMessage({novo: 'fechar'}, location.origin)")  # do próprio quadro: não vale
            await pg.wait_for_timeout(300)
            check(await fr.evaluate("() => !document.getElementById('window').hidden"), "só a ordem fechar da página em volta fecha")
            await pg.evaluate("() => manda({novo: 'fechar'})")
            await wait_notice(pg, 2)
            check((await notices(pg))[1:] == [{"novo": "fechou", "tipo": "item"}], f"fechar sem mudança: o fechou ({await notices(pg)})")

            # ----- a ordem fechar com mudança: a pergunta; de novo, fecha sem salvar -----
            fr = await board(pg, "?novo=item&janela=1")
            await fr.fill("#new-item", "Pão de forma")
            await pg.evaluate("() => manda({novo: 'fechar'})")
            await waits(fr, "() => !document.getElementById('leave-window').hidden")
            check(len(await notices(pg)) == 1, "com mudança: a pergunta Salvar as mudanças?, sem aviso ainda")
            await pg.screenshot(path=os.path.join(SHOTS, "ec-novo-pergunta.png"))
            await pg.evaluate("() => manda({novo: 'fechar'})")
            await wait_notice(pg, 2)
            check((await notices(pg))[1:] == [{"novo": "fechou", "tipo": "item"}], "com a pergunta aberta, fechar fecha sem salvar")
            check("Pão de forma" not in [i["produto"] for i in saved_config(app)["lista"]], "e nada foi salvo")

            # ----- o X, o Esc e o Descartar avisam o fechou; o Salvar da pergunta, o salvo -----
            fr = await board(pg, "?novo=item&janela=1")
            await fr.click("#window-x")
            await wait_notice(pg, 2)
            check((await notices(pg))[1:] == [{"novo": "fechou", "tipo": "item"}], "o X: fechou")
            fr = await board(pg, "?novo=item&janela=1")
            await fr.press("#new-item", "Escape")
            await wait_notice(pg, 2)
            check((await notices(pg))[1:] == [{"novo": "fechou", "tipo": "item"}], "o Esc: fechou")
            fr = await board(pg, "?novo=item&janela=1")
            await fr.fill("#new-item", "Detergente")
            await fr.click("#window-x")
            await fr.click("#leave-discard-button")
            await wait_notice(pg, 2)
            check((await notices(pg))[1:] == [{"novo": "fechou", "tipo": "item"}], "o Descartar da pergunta: fechou")
            fr = await board(pg, "?novo=item&janela=1")
            await fr.fill("#new-item", "Arroz 5 kg")
            await pg.evaluate("() => manda({novo: 'fechar'})")
            await fr.click("#leave-save-button")
            await wait_notice(pg, 2)
            check((await notices(pg))[1:] == [{"novo": "salvo", "tipo": "item", "nome": "Arroz 5 kg"}], f"o Salvar da pergunta: salvo ({await notices(pg)})")

            # ----- os quadrinhos abrem e fecham pelos botões deles; o Histórico põe na lista e salva -----
            fr = await board(pg, "?novo=item&janela=1")
            await fr.click("#barcode-btn")
            check(await fr.evaluate("() => !document.getElementById('barcode-box').hidden"), "o Código de barras abre dentro da janela")
            await fr.click("#barcode-btn")
            check(await fr.evaluate("() => document.getElementById('barcode-box').hidden"), "e fecha pelo botão dele")
            await fr.click("#histBtn")
            await fr.click(".hist-add[data-hist]")
            await wait_notice(pg, 2)
            check((await notices(pg))[1:] == [{"novo": "salvo", "tipo": "item", "nome": "Sabonete de erva-doce"}], f"o Histórico: salvo ({await notices(pg)})")
            check("Sabonete de erva-doce" in [i["produto"] for i in saved_config(app)["lista"]], "o item do histórico voltou para a lista")

            # ----- a Nova reposição -----
            fr = await board(pg, "?novo=reposicao&janela=1")
            check(await notices(pg) == [{"novo": "pronto", "tipo": "reposicao"}], "a reposição: o pronto")
            so = await fr.evaluate(DIALOG_ONLY)
            check(so["janela"] and so["titulo"] == "Nova reposição" and not so["alto"] and not so["barra"], f"só a janela Nova reposição ({so['titulo']})")
            await fr.click("#window-x")  # Sem o Cancelar
            await wait_notice(pg, 2)
            check((await notices(pg))[1:] == [{"novo": "fechou", "tipo": "reposicao"}], "o X sem mudança: fechou")
            fr = await board(pg, "?novo=reposicao&janela=1")
            await fr.fill("#restock-name", "Filtro de água")
            await fr.fill("#restock-every", "6")
            await fr.click("#restock-save")
            await wait_notice(pg, 2)
            check((await notices(pg))[1:] == [{"novo": "salvo", "tipo": "reposicao", "nome": "Filtro de água"}], f"a reposição: salvo ({await notices(pg)})")
            rep = [(r["nome"], r["cada"], r["unidade"]) for r in saved_config(app).get("reposicao", [])]
            check(("Filtro de água", 6, "dia") in rep, f"a reposição no servidor ({rep})")
            # O Adicionar e abrir outro da Nova reposição, com o A cada de antes
            fr = await board(pg, "?novo=reposicao&janela=1")
            await fr.fill("#restock-name", "Vela do filtro")
            await fr.fill("#restock-every", "9")
            await fr.click("#restock-other")
            await wait_notice(pg, 2)
            check((await notices(pg))[1:] == [{"novo": "adicionado", "tipo": "reposicao", "nome": "Vela do filtro"}], f"a reposição: o adicionado ({await notices(pg)})")
            check(await fr.evaluate("() => [!document.getElementById('window').hidden, document.getElementById('restock-name').value, document.getElementById('restock-every').value]") == [True, "", "9"],
                  "a janela fica aberta, sem o nome e com o A cada de antes")
            await fr.click("#window-x")
            await wait_notice(pg, 3)
            check((await notices(pg))[2:] == [{"novo": "fechou", "tipo": "reposicao"}], f"o X depois, sem mudança: fecha sem perguntar ({await notices(pg)})")

            # ----- Sem conexão na hora de salvar, a janela fica com o que a pessoa escreveu e diz o que houve; antes, ela
            # fechava calada e o item se perdia, e o Adicionar e abrir outro deixava a janela em branco depois do X -----
            SEES = "(c) => [!document.getElementById('window').hidden, document.querySelector(c).value, document.getElementById('toast').textContent]"
            WITHOUT = "Sem conexão com o Home Assistant. Tente de novo."
            names = lambda where: [i.get("produto") or i.get("nome") for i in saved_config(app)[where]]  # noqa: E731
            for kind, where, field, bt, other in (("item", "lista", "#new-item", "#addForm button[type=submit]", "#add-other"), ("reposicao", "reposicao", "#restock-name", "#restock-save", "#restock-other")):
                fr = await board(pg, f"?novo={kind}&janela=1")
                await fr.fill(field, "Aveia 1 kg")
                network["como"] = "caiu"
                for each in (bt, other):
                    await fr.evaluate("() => { document.getElementById('toast').textContent = ''; }")
                    await fr.click(each)
                    await waits(fr, "() => document.getElementById('toast').textContent !== ''")
                    await pg.wait_for_timeout(300)
                    saw = await fr.evaluate(SEES, field)
                    check(saw == [True, "Aveia 1 kg", WITHOUT] and len(await notices(pg)) == 1, f"{kind}, {each} sem conexão: a janela fica, com o texto e o aviso ({saw}, {await notices(pg)})")
                network["como"] = ""
                await fr.click(bt)
                await wait_notice(pg, 2)
                check((await notices(pg))[1:] == [{"novo": "salvo", "tipo": kind, "nome": "Aveia 1 kg"}], f"{kind}: a conexão volta, e o mesmo toque salva ({await notices(pg)})")
                check(names(where).count("Aveia 1 kg") == 1, f"{kind}: uma vez só no servidor ({names(where)})")

                fr = await board(pg, f"?novo={kind}&janela=1")
                await fr.fill(field, "Granola 1 kg")
                network["como"] = "caiu"
                await fr.click(other)
                await waits(fr, f"() => document.getElementById('toast').textContent === '{WITHOUT}'")
                network["como"] = ""
                await fr.click("#window-x")
                await fr.click("#leave-discard-button")
                await wait_notice(pg, 2)
                check((await notices(pg))[1:] == [{"novo": "fechou", "tipo": kind}], f"{kind}: o X e o Descartar fecham ({await notices(pg)})")
                check("Granola 1 kg" not in names(where), f"{kind}: o descartado não entra ({names(where)})")

            # fechada com a gravação sem resposta: em 3 s, o fechou com o erro (o CorrerIA avisa); e o segundo toque não grava outra vez
            fr = await board(pg, "?novo=item&janela=1")
            await fr.fill("#new-item", "Granola 1 kg")
            network.update(como="lenta", gravou=0)
            for _ in range(2):
                await fr.evaluate("() => document.querySelector('#addForm button[type=submit]').click()")
                await pg.wait_for_timeout(200)
            check(network["gravou"] == 1, f"gravando, o segundo toque não vale ({network})")
            await fr.click("#window-x")
            await fr.click("#leave-discard-button")
            await wait_notice(pg, 2)
            check((await notices(pg))[1:] == [{"novo": "fechou", "tipo": "item", "erro": "salvar"}], f"sem resposta: o fechou com o erro salvar ({await notices(pg)})")
            network["como"] = ""

            # ----- um tipo que o app não tem -----
            await board(pg, "?novo=carro&janela=1")
            await pg.wait_for_timeout(200)
            check(await notices(pg) == [{"novo": "fechou", "tipo": "carro", "erro": "tipo"}], f"um tipo que não há: fechou com o erro ({await notices(pg)})")

            # ----- nenhuma entrada no histórico em todo o caminho -----
            check(await pg.evaluate("history.length") == hist0, f"nenhuma entrada no histórico ({hist0} → {await pg.evaluate('history.length')})")
            check(len(header_map) > 0, "os pedidos do quadro passam pelo ingress de mentira")

            # ----- /novo/<tipo> (sem o endereço da tela): o app de sempre, com o cadastro aberto -----
            await pg.evaluate("() => abre('')")
            await pg.wait_for_timeout(300)
            fr = next(f for f in pg.frames if f.parent_frame and not f.is_detached())
            await waits(fr, "() => document.getElementById('hello').textContent.indexOf('Econom') >= 0")
            await pg.evaluate("() => manda({type: 'home-assistant/properties', route: {path: '/novo/reposicao'}})")
            await waits(fr, "() => !document.getElementById('window').hidden")
            n = await fr.evaluate("""() => ({titulo: document.getElementById('window-heading-txt').textContent, tela: !document.getElementById('mp-reposicao').hidden,
              alto: getComputedStyle(document.querySelector('header.header')).display !== 'none', hist: !!(history.state && history.state.janela)})""")
            check(n == {"titulo": "Nova reposição", "tela": True, "alto": True, "hist": True},
                  f"/novo/reposicao: Mais › Reposição com a Nova reposição aberta, com a entrada no histórico ({n})")
            await fr.click("#window-x")
            await pg.evaluate("() => manda({type: 'home-assistant/properties', route: {path: '/novo/item'}})")
            await waits(fr, "() => !document.getElementById('v-lista').hidden && !document.getElementById('window').hidden")
            await fr.wait_for_timeout(300)
            n = await fr.evaluate("""() => ({janela: !document.getElementById('window').hidden, titulo: document.getElementById('window-heading-txt').textContent,
              campo: !!document.getElementById('new-item').offsetParent, hist: !!(history.state && history.state.janela)})""")
            check(n == {"janela": True, "titulo": "Novo item", "campo": True, "hist": True}, f"/novo/item (1.108.0): o Agora, com a janela Novo item aberta ({n})")
            await fr.click("#window-x")
            # O toque no aviso das lojas novas e dos benefícios abre Mais › Lojas
            await pg.evaluate("() => manda({type: 'home-assistant/properties', route: {path: '/mais/lojas'}})")
            await waits(fr, "() => !document.getElementById('mp-lojas').hidden")
            check(await fr.text_content("#screenTitle") == "Lojas", "/mais/lojas: Mais › Lojas")
            check(await notices(pg) == [], "fora do modo janela, nenhum aviso do Adicionar")

            # ----- aberto sozinho (sem a página em volta): a janela, sem erro -----
            await pg.goto(app.url + "?novo=item&janela=1")
            await waits(pg, "() => !document.getElementById('window').hidden")
            check(await pg.evaluate("() => document.getElementById('window-heading-txt').textContent") == "Novo item", "aberto sozinho: a janela Novo item")
            errors = [e for e in pg.errors if "ERR_FAILED" not in e]  # a conexão que caiu, de propósito
            check(errors == [], f"sem erros na página ({errors})")
            await b.close()
    summary()


if __name__ == "__main__":
    asyncio.run(main())
