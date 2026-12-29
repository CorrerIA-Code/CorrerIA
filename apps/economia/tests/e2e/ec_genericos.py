# EconomIA: Opções › Lista de compras › O mesmo remédio, mais barato baixa a tabela da Anvisa (de mentira, cmed_falsa.py); no remédio da lista,
# quantos genéricos há, o mais barato que as farmácias mostraram e o preço máximo por lei, com o preço acima dele em vermelho; o Procurar genéricos
# abre as opções do genérico, e escolher uma troca o item. Laboratórios, lojas e preços inventados; o servidor é o do app.
import asyncio
import os
import re

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, abrir_mais, categoria, check, espera, pagina, resumo, salvo
from cmed_falsa import Anvisa, cod
from fake_tables import bundled

COZA, LOSA, DIPI, ARROZ = "Cozalume 50 mg 30 comprimidos", "Losartana 50 mg", "Dipirona gotas 500 mg/ml 20 ml", "Arroz 5 kg"
GENERICO = "Losartana Potássica 50 mg Genérico Lume 30 comprimidos"
LISTA = [{"produto": COZA}, {"produto": LOSA, "ean": cod(10)}, {"produto": DIPI}, {"produto": ARROZ}]
FORA = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
DIA = "/".join(reversed(bundled("medicine-icms")["updated"].split("-")))
RECEITA = "Com receita, a troca é com o farmacêutico ou o médico."


def limpo(t):
    return " ".join((t or "").replace("\xa0", " ").split())


def antes(S):
    S._guarda_cep(S.cep_digitos(CEP), {"cep": CEP, "rua": "", "bairro": "", "cidade": "Exemplópolis", "uf": "ES"})
    S.gravar_json(S.OFERTAS, {"versao": 2, "gerado_em": S.agora(), "categorias": [categoria("farmacias", [("farm-sol", "Drogaria Sol", 1.0), ("farm-lua", "Farmácia Lua", 2.0)])],
                              "lista": [{"produto": COZA, "precos": {"farm-sol": 72.5, "farm-lua": 81.9}}, {"produto": LOSA, "precos": {"farm-sol": 36.9}}]})
    S.guarda_marcas("Losartana 50 mg 30 comprimidos", {"item": "Losartana 50 mg 30 comprimidos", "em": S.agora(), "parecido": False, "lojas": ["Farmácia Lua"], "fotos": {}, "linhas": [
        {"chave": "gen1", "nome": GENERICO, "marca": "Lume", "preco": 12.4, "loja": "Farmácia Lua", "ean": "", "lojas": [{"loja": "Farmácia Lua", "preco": 12.4, "link": "", "cat": "farmacias", "site": "https://lua.exemplo"}]},
        {"chave": "coza", "nome": "Cozalume 50 mg 60 comprimidos", "marca": "Cozalume", "preco": 9.9, "loja": "Farmácia Lua", "ean": "", "lojas": [{"loja": "Farmácia Lua", "preco": 9.9, "link": "", "cat": "farmacias", "site": "https://lua.exemplo"}]}]})


async def main():
    with Anvisa() as anvisa, App({"cep": CEP, "raio_km": 5, "categorias": ["farmacias"], "lista": LISTA}, buscar=False, antes=antes, env={"OFERTAS_CMED": anvisa.pagina}) as app:
        ofertas = app.ofertas_salvas()
        async with async_playwright() as p:
            for w, escuro in ((390, False), (320, True), (1280, False), (390, True), (1280, True)):
                rot, lado = f"{w}{'-escuro' if escuro else ''}", w > 1000
                app.S.gravar_json(app.S.OFERTAS, ofertas)
                app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], "lista": LISTA, "historico": [], "repor": {}})
                pedidos = len(anvisa.pedidos)
                b, pg = await pagina(p, w, 900 if lado else 844, toque=not lado, escuro=escuro)
                await pg.goto(app.url)
                await espera(pg, "() => document.querySelectorAll('#wish .item').length === 4")
                await pg.wait_for_timeout(600)
                check(await pg.locator(".i-gen, .i-max").count() == 0 and len(anvisa.pedidos) == pedidos, f"{rot}: desligado, nada na lista e nada na internet")
                await abrir_mais(pg, "opcoes", lado)
                sec = pg.locator("#opListaSec")
                await sec.scroll_into_view_if_needed()
                check(not await pg.is_checked("#opGenerico") and limpo(await pg.text_content("#opGenericoSt")) == "Os genéricos do remédio da lista e o preço máximo por lei, pela tabela da Anvisa.", f"{rot}: vem desligado")
                check(await pg.evaluate("() => !!document.querySelector('label[for=opGenerico]').closest('.set-row').querySelector('svg')"), f"{rot}: a chave com o ícone, como as outras")
                await pg.click("#opGenerico")
                await espera(pg, "() => /^Tabela da Anvisa de 24\\/12\\/2026, com o preço máximo de ES\\.$/.test(document.getElementById('opGenericoSt').textContent)", 60000)
                check(await salvo(app, lambda c: c["repor"].get("generico") is True), f"{rot}: baixou a tabela e diz de quando ela é")
                # ---- o ICMS do estado: o da tabela, ou um dos que a planilha tem
                check(limpo(await pg.text_content("#opIcmsSt")) == f"Muda o preço máximo por lei. Na tabela de {DIA}, é 17%." and await pg.input_value("#opIcms") == "", f"{rot}: o ICMS da tabela, com o dia dela")
                opcoes = [limpo(x) for x in await pg.locator("#opIcms option").all_text_contents()]
                check(opcoes[0] == "O da tabela" and {"12%", "17%", "20,5%", "23%"} <= set(opcoes), f"{rot}: só os que a planilha tem ({opcoes})")
                caixa = await pg.evaluate("() => { const s = document.getElementById('opIcms'), r = s.getBoundingClientRect(), c = s.closest('.sub-box').getBoundingClientRect(); return [Math.round(r.height), r.left >= c.left && r.right <= c.right]; }")
                check(caixa == [50, True], f"{rot}: a caixa com 50 px, dentro do quadro ({caixa})")
                await sec.screenshot(path=f"{SHOTS}/ec-genericos-opcoes-{rot}.png")
                await pg.select_option("#opIcms", "22")
                check(await salvo(app, lambda c: c["repor"].get("icms") == "22"), f"{rot}: o ICMS escolhido fica guardado")
                await espera(pg, "() => document.getElementById('wish').textContent.includes('83,20')")
                await pg.select_option("#opIcms", "")
                check(await salvo(app, lambda c: "icms" not in c["repor"]), f"{rot}: O da tabela tira o escolhido")
                await espera(pg, "() => document.getElementById('wish').textContent.includes('78,20')")
                await pg.click('#lado [data-lado="lista"]' if lado else '.tabbar [data-view="lista"]')
                await espera(pg, "() => document.querySelectorAll('#wish .i-gen').length === 3")
                li = lambda nome: pg.locator("#wish .item", has=pg.locator(".i-prod", has_text=nome))  # noqa: B023, E731
                linhas = {n: [limpo(x) for x in await li(n).locator(".i-gen, .i-max").all_text_contents()] for n in (COZA, LOSA, DIPI, ARROZ)}
                check(linhas == {
                    COZA: [f"Há 3 genéricos com a mesma substância e dose. O mais barato, R$ 12,40 (Farmácia Lua). Procurar genéricos{RECEITA}", "Preço máximo por lei: R$ 78,20. Acima dele: Farmácia Lua."],
                    LOSA: [f"Há 3 genéricos com a mesma substância e dose. O mais barato, R$ 12,40 (Farmácia Lua). Procurar genéricos{RECEITA}", "Preço máximo por lei: R$ 38,20 (30 comprimidos)."],
                    DIPI: ["Há 2 genéricos com a mesma substância e dose. Procurar genéricos"], ARROZ: []}, f"{rot}: os genéricos e o máximo ({linhas})")
                deal = await pg.evaluate("() => { const s = document.createElement('i'); s.style.color = 'var(--deal)'; document.body.appendChild(s); const c = getComputedStyle(s).color; s.remove(); return c; }")
                await li(COZA).locator(".i-outras summary").click()
                cores = await li(COZA).evaluate("(e) => ({melhor: getComputedStyle(e.querySelector('.i-best .por')).color, outro: getComputedStyle(e.querySelector('.i-others b')).color, aviso: getComputedStyle(e.querySelector('.i-acima')).color})")
                check(cores["outro"] == deal and cores["aviso"] == deal and cores["melhor"] != deal, f"{rot}: em vermelho, só o preço acima do máximo ({cores}, {deal})")
                medida = await pg.evaluate("() => ['.i-gen', '.i-max'].map((s) => getComputedStyle(document.querySelector('#wish ' + s)).fontSize)")
                check(medida == ["13px", "13px"], f"{rot}: a letra das outras linhas da ficha ({medida})")
                await pg.screenshot(path=f"{SHOTS}/ec-genericos-lista-{rot}.png", full_page=True)
                check(await pg.evaluate(FORA) <= 0, f"{rot}: nada passa da largura")
                # ---- o Procurar genéricos: as opções do genérico, no lugar do remédio
                await li(COZA).locator("[data-generico]").click()
                await espera(pg, "() => document.querySelectorAll('#jnCorpo .marca-l').length === 1")
                check(limpo(await pg.text_content("#jnTit")) == "Escolher o genérico" and f"no lugar de «{COZA}». {RECEITA}" in limpo(await pg.text_content("#jnCorpo")), f"{rot}: a janela diz quem sai e de quem é a decisão")
                check(GENERICO in limpo(await pg.text_content("#jnCorpo .marca-l")), f"{rot}: só o genérico igual; a marca e a caixa de 60 ficam de fora")
                await pg.wait_for_timeout(300)
                await pg.screenshot(path=f"{SHOTS}/ec-genericos-janela-{rot}.png")
                await pg.locator("#jnCorpo .marca-esc", has_text=GENERICO).click()
                await espera(pg, "() => document.getElementById('janela').hidden")
                check(await salvo(app, lambda c: GENERICO in [i["produto"] for i in c["lista"]] and COZA not in [i["produto"] for i in c["lista"]]), f"{rot}: o genérico entrou no lugar")
                await pg.locator("#toast button", has_text="Desfazer").click()
                check(await salvo(app, lambda c: COZA in [i["produto"] for i in c["lista"]] and GENERICO not in [i["produto"] for i in c["lista"]]), f"{rot}: o Desfazer traz o de antes")
                # ---- desligar tira tudo
                await abrir_mais(pg, "opcoes", lado)
                await pg.click("#opGenerico")
                check(await salvo(app, lambda c: not c["repor"].get("generico")) and await pg.locator(".i-gen, .i-max").count() == 0, f"{rot}: desligar tira as linhas")
                check(not pg.erros, f"{rot}: sem erro na página ({pg.erros})")
                await b.close()
            check(len([x for x in anvisa.pedidos if "xlsx" in x]) == 1, f"a planilha baixou uma vez só ({anvisa.pedidos})")
            # ---- a Resumida, com o mais barato acima do máximo; o site fora do ar; sem o CEP
            app.S.gravar_json(app.S.OFERTAS, {**ofertas, "lista": [{"produto": COZA, "precos": {"farm-sol": 90.0}}]})
            app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], "lista": LISTA, "repor": {"generico": True}})
            b, pg = await pagina(p, 390, 844, toque=True)
            await pg.goto(app.url)
            await espera(pg, "() => document.querySelectorAll('#wish .i-gen').length === 3")
            check(await pg.evaluate("() => !!document.querySelector('#wish .i-best .por.acima')"), "o Mais barato acima do máximo fica vermelho")
            await pg.click('#visLista [data-vis="resumida"]')
            await espera(pg, "() => document.querySelectorAll('#wish .item.mini').length === 4")
            check(await pg.locator("#wish .i-mini-v b.acima").count() == 1, "na Resumida também")
            await pg.screenshot(path=f"{SHOTS}/ec-genericos-resumida-390.png", full_page=True)
            await b.close()
    with Anvisa() as fora:
        fora.codigo = 503
        with App({"cep": "", "categorias": ["farmacias"], "lista": LISTA, "repor": {"generico": True}}, buscar=False, env={"OFERTAS_CMED": fora.pagina}) as app:
            async with async_playwright() as p:
                b, pg = await pagina(p, 390, 844, toque=True)
                await pg.goto(app.url)
                await abrir_mais(pg, "opcoes")
                await espera(pg, "() => document.getElementById('opGenericoSt').textContent === 'Não consegui abrir a tabela de preços da Anvisa agora.'", 30000)
                check(await pg.evaluate("() => document.getElementById('opGenericoSt').classList.contains('erro')"), "o site da Anvisa fora do ar: a chave diz")
                fora.codigo = 200
                await pg.click("#opGenerico")
                await salvo(app, lambda c: not c["repor"].get("generico"))
                await pg.click("#opGenerico")
                await espera(pg, "() => /^Salve o CEP em Configurações › Casa para ver o preço máximo do seu estado\\.$/.test(document.getElementById('opGenericoSt').textContent)", 30000)
                check(True, "ligar de novo tenta na hora; sem o CEP, diz o que falta")
                await pg.click('.tabbar [data-view="lista"]')
                await espera(pg, "() => document.querySelectorAll('#wish .i-gen').length === 3")
                check(await pg.locator(".i-max").count() == 0, "sem o estado, nenhum preço máximo")
                await pg.locator("[data-generico]").first.click()
                await espera(pg, "() => /Salve o CEP/.test(document.getElementById('toast').textContent)")
                check(not pg.erros, f"sem erro na página ({pg.erros})")
                await b.close()
    # ---- a página sozinha, com o exemplo
    async with async_playwright() as p:
        b, pg = await pagina(p, 390, 844, toque=True)
        await pg.context.route(re.compile("^https?://"), lambda rota: rota.abort())
        await pg.goto("file://" + os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "page", "painel.html"))
        await pg.wait_for_timeout(2500)
        await abrir_mais(pg, "opcoes")
        await pg.click("#opGenerico")
        await espera(pg, "() => /^Tabela da Anvisa de /.test(document.getElementById('opGenericoSt').textContent)")
        await pg.click('.tabbar [data-view="lista"]')
        await espera(pg, "() => document.querySelectorAll('#wish .i-gen').length > 0")
        await pg.locator("[data-generico]").first.click()
        await espera(pg, "() => !document.getElementById('toast').hidden")
        check(await pg.locator("#wish .i-max").count() > 0 and not pg.erros, f"no exemplo, o remédio da casa inventada mostra as duas linhas ({pg.erros})")
        await b.close()
    resumo()


asyncio.run(main())
