# EconomIA: Opções › Lista de compras › Já tem em casa, com os itens do InventarIA 1.231.0; na lista, a linha «Tem 2, no Escritório.» com o Tirar da
# lista e o Desfazer; ao pôr um item que a casa já tem, o aviso; na lista da escola colada, o que já tem vem desmarcado e o de uso coletivo vem com o
# aviso. O InventarIA e a IA são de mentira; casa inventada.
import asyncio
import json
import os

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, HAFalso, abrir_mais, check, espera, novo_item, pagina, resumo
from test_em_casa import InventarioInteiro

LISTA = [{"produto": "Fita crepe"}, {"produto": "Leite integral 1 L"}, {"produto": "Tesoura"}]
FORA = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
ESCOLA = {"escola": True, "itens": [{"produto": "Fita crepe Lume"}, {"produto": "Caderno 96 folhas", "quantidade": "4"}, {"produto": "Papel higiênico", "quantidade": "2 pacotes"}, {"produto": "Tesoura", "quantidade": "1"}, {"produto": "Cola branca"}]}


def limpo(t):
    return " ".join((t or "").replace("\xa0", " ").split())


async def main():
    inv, ha = InventarioInteiro(), HAFalso()
    ha.tarefa_ia("ai_task.claude", "Claude")
    ha.responde_ia("foto ou mensagem", ESCOLA)

    def antes(S):
        pasta = os.path.join(S.SHARE_CASA, "inventario")
        os.makedirs(pasta, exist_ok=True)
        with open(os.path.join(pasta, "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"url": inv.url, "chave": "chave-inv", "consumiveis": "/api/integracao/consumiveis"}, f)
    with App({"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": LISTA}, buscar=False, antes=antes, ha=ha) as app:
        async with async_playwright() as p:
            for w in (390, 320, 1280):
                app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], "lista": LISTA, "historico": [], "repor": {}})
                b, pg = await pagina(p, w, 900 if w > 1000 else 844, toque=w < 1000, escuro=w == 320)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                n0 = len(inv.pedidos)
                check(await pg.locator(".i-casa").count() == 0, f"{w} px: desligado, a lista não fala da casa")
                await abrir_mais(pg, "opcoes", w > 1000)
                sec = pg.locator("#opListaSec")
                await sec.scroll_into_view_if_needed()
                check(not await pg.is_checked("#opCasa") and limpo(await pg.text_content("#opCasaSt")) == "A lista mostra o que a casa já tem, pelo InventarIA.", f"{w} px: o Já tem em casa vem desligado")
                await pg.click("#opCasa")
                await espera(pg, "() => /no InventarIA\\.$/.test(document.getElementById('opCasaSt').textContent) && /^4/.test(document.getElementById('opCasaSt').textContent)")
                check(app.config_salva()["repor"]["casa"] is True, f"{w} px: a chave fica guardada, e a frase diz quantos itens há ({n0} pedidos antes)")
                await sec.screenshot(path=f"{SHOTS}/ec-em-casa-opcoes-{w}.png")
                await pg.click('.tabbar [data-view="lista"]' if w < 1000 else '#lado [data-lado="lista"]')
                await espera(pg, "() => document.querySelectorAll('#wish .i-casa').length === 2")
                linhas = [limpo(x) for x in await pg.locator("#wish .i-casa").all_text_contents()]
                check(linhas == ["Tem 2, no Escritório. Tirar da lista", "Tem 2, no Escritório e na Garagem (Tesoura Lume e Tesoura de jardim). Tirar da lista"], f"{w} px: quantos há e onde ({linhas})")
                await pg.screenshot(path=f"{SHOTS}/ec-em-casa-lista-{w}.png", full_page=True)
                check(await pg.evaluate(FORA) <= 0, f"{w} px: nada passa da largura")
                # ---- tirar e desfazer
                await pg.locator("#wish .i-casa button").first.click()
                await espera(pg, "() => document.querySelectorAll('#wish .item').length === 2")
                await pg.wait_for_timeout(700)
                await pg.click("#toast button:has-text('Desfazer')")
                await espera(pg, "() => document.querySelectorAll('#wish .item').length === 3 && document.querySelectorAll('#wish .i-casa').length === 2")
                check(True, f"{w} px: o Tirar da lista tira, e o Desfazer traz de volta com a linha")
                # ---- a lista da escola
                await novo_item(pg)
                await pg.wait_for_timeout(400)
                await pg.click("#textoBtn")
                await pg.fill("#fotoTxt", "Lista de material escolar do Davi: fita crepe, 4 cadernos, papel higiênico, tesoura e cola")
                await pg.click("#fotoLer")
                await espera(pg, "() => document.querySelectorAll('#fotoItens li').length === 5")
                itens = [(limpo(await li.locator("textarea").input_value()), await li.locator("input").is_checked(), [limpo(x) for x in await li.locator(".foto-nota").all_text_contents()])
                         for li in await pg.locator("#fotoItens li").all()]
                check(itens == [("Fita crepe Lume", False, ["Tem 2, no Escritório (Fita crepe).", "A escola não pode pedir."]), ("Caderno 96 folhas", True, []),
                                ("Papel higiênico", True, ["A escola não pode pedir."]), ("Tesoura", False, []), ("Cola branca", True, [])], f"{w} px: a lista da escola ({itens})")
                check("(Lei 12.886/2013)" in await pg.text_content("#fotoMsg"), f"{w} px: a lei, uma vez só")
                await pg.locator("#fotoItens").scroll_into_view_if_needed()
                await pg.screenshot(path=f"{SHOTS}/ec-em-casa-escola-{w}.png")
                check(not pg.erros, f"{w} px: sem erro na página ({pg.erros})")
                await b.close()
            # ---- pôr um item que a casa já tem: o aviso na hora
            app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], "lista": LISTA[1:2], "historico": [], "repor": {"casa": True}})
            b, pg = await pagina(p, 390, 844, toque=True)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1500)
            await pg.evaluate("() => { document.getElementById('novoItem').value = 'Fita crepe'; document.getElementById('addForm').requestSubmit(); }")
            await espera(pg, "() => /Fita crepe: tem 2, no Escritório\\./.test(document.getElementById('toast').textContent)")
            check(True, "ao pôr na lista, o aviso de que a casa já tem")
            await b.close()
    inv.fecha()
    resumo()


asyncio.run(main())
