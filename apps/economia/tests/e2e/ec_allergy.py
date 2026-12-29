# EconomIA: Opções › Lista de compras › Alergias da família, com as alergias do CronologIA 1.247.0; na lista, a linha «Tem leite: Davi não pode.» no
# item (pelo nome ou pelo código de barras), o selo na Resumida, o aviso ao pôr um item e a lista colada. O CronologIA, a base e a IA são de mentira;
# casa inventada.
import asyncio
import datetime
import json
import os

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, HAFalso, abrir_mais, check, espera, novo_item, pagina, resumo

LISTA = [{"produto": "Doce Lume 200 g", "ean": "7891000100103"}, {"produto": "Leite integral 1 L"}, {"produto": "Tempero Lume", "ean": "7896004000008"}, {"produto": "Arroz 5 kg"}, {"produto": "Bolo de laranja"}]
FORA = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
MSG = {"itens": [{"produto": "Pão francês", "quantidade": "6"}, {"produto": "Banana"}]}
ALERGIAS = [{"nome": "Davi", "evita": ["leite", "gluten"], "outras": []}, {"nome": "Ana", "evita": ["lactose"], "outras": ["kiwi"]}]


def limpo(t):
    return " ".join((t or "").replace("\xa0", " ").split())


async def main():
    ha = HAFalso()
    ha.tarefa_ia("ai_task.claude", "Claude")
    ha.responde_ia("foto ou mensagem", MSG)
    arq = {}

    def antes(S):
        pasta = os.path.join(S.SHARE_CASA, "cronologia")
        os.makedirs(pasta, exist_ok=True)
        arq["cr"] = os.path.join(pasta, "integracao.json")
        grava([])
        hoje = datetime.date.today().isoformat()
        with open(os.path.join(S.DATA, "alergenos.json"), "w", encoding="utf-8") as f:  # o que a base já disse
            json.dump({"7891000100103": {"em": hoje, "p": {"tem": ["en:milk"], "tracos": ["en:gluten"], "txt": "", "sem": [], "comida": True}}, "7896004000008": {"em": hoje, "p": {}}}, f)

    def grava(alergias):
        with open(arq["cr"], "w", encoding="utf-8") as f:
            json.dump({"app": "CronologIA", "alergias": alergias}, f)
    with App({"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": LISTA}, buscar=False, antes=antes, ha=ha) as app:
        async with async_playwright() as p:
            for w in (390, 320, 1280):
                grava([])
                app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], "lista": LISTA, "historico": [], "repor": {}})
                b, pg = await pagina(p, w, 900 if w > 1000 else 844, toque=w < 1000, escuro=w == 320)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                check(await pg.locator(".i-alergia").count() == 0, f"{w} px: desligado, a lista não fala de alergia")
                await abrir_mais(pg, "opcoes", w > 1000)
                sec = pg.locator("#opListaSec")
                await sec.scroll_into_view_if_needed()
                check(not await pg.is_checked("#opAlergia") and limpo(await pg.text_content("#opAlergiaSt")) == "A lista avisa quando alguém não pode comer o produto.", f"{w} px: vem desligado")
                await pg.click("#opAlergia")
                await espera(pg, "() => /Marque as alergias no CronologIA: Mais › Família/.test(document.getElementById('opAlergiaSt').textContent)")
                check(app.config_salva()["repor"]["alergia"] is True, f"{w} px: sem ninguém marcado, diz onde marcar")
                grava(ALERGIAS)
                await pg.reload()
                await pg.wait_for_timeout(1200)
                await abrir_mais(pg, "opcoes", w > 1000)
                await espera(pg, "() => /^De Davi e Ana\\. Um item sem aviso não está liberado: leia o rótulo\\.$/.test(document.getElementById('opAlergiaSt').textContent)")
                await sec.scroll_into_view_if_needed()
                await sec.screenshot(path=f"{SHOTS}/ec-alergia-opcoes-{w}.png")
                await pg.click('.tabbar [data-view="lista"]' if w < 1000 else '#lado [data-lado="lista"]')
                await espera(pg, "() => document.querySelectorAll('#wish .i-alergia').length === 4")
                linhas = [limpo(x) for x in await pg.locator("#wish .i-alergia").all_text_contents()]
                check(sorted(linhas) == sorted(["Tem leite: Davi não pode. Tem lactose: Ana não pode. Pode ter traços de glúten: Davi não pode.", "Tem leite: Davi não pode. Tem lactose: Ana não pode.",
                                                "Leia o rótulo por causa de Davi e Ana.", "Costuma ter leite e glúten. Leia o rótulo por causa de Davi e Ana."]), f"{w} px: pelo código, pelo nome, sem saber e o que costuma ter ({linhas})")
                await pg.screenshot(path=f"{SHOTS}/ec-alergia-lista-{w}.png", full_page=True)
                check(await pg.evaluate(FORA) <= 0, f"{w} px: nada passa da largura")
                # ---- a Resumida
                res = pg.locator("button:visible", has_text="Resumida").first
                if await res.count():
                    await res.click()
                    await pg.wait_for_timeout(400)
                    selos = [limpo(x) for x in await pg.locator("#wish .chip.alerg").all_text_contents()]
                    check(sorted(selos) == ["Leia o rótulo", "Leia o rótulo", "Tem leite", "Tem leite"], f"{w} px: o selo na Resumida ({selos})")
                    await pg.screenshot(path=f"{SHOTS}/ec-alergia-resumida-{w}.png")
                    check(await pg.evaluate(FORA) <= 0, f"{w} px: a Resumida cabe na largura")
                # ---- a mensagem colada
                await novo_item(pg)
                await pg.wait_for_timeout(400)
                await pg.click("#textoBtn")
                await pg.fill("#fotoTxt", "6 pães e banana")
                await pg.click("#fotoLer")
                await espera(pg, "() => document.querySelectorAll('#fotoItens li').length === 2")
                notas = [limpo(x) for x in await pg.locator("#fotoItens .foto-nota").all_text_contents()]
                check(notas == ["Tem glúten: Davi não pode."], f"{w} px: a lista colada avisa antes de adicionar ({notas})")
                check(not pg.erros, f"{w} px: sem erro na página ({pg.erros})")
                await b.close()
            # ---- pôr um item: o aviso na hora
            app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], "lista": LISTA[3:4], "historico": [], "repor": {"alergia": True}})
            b, pg = await pagina(p, 390, 844, toque=True)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1500)
            await pg.evaluate("() => { document.getElementById('novoItem').value = 'Queijo prato'; document.getElementById('addForm').requestSubmit(); }")
            await espera(pg, "() => /Queijo prato: tem leite: Davi não pode\\./.test(document.getElementById('toast').textContent)")
            check(True, "ao pôr na lista, o aviso")
            # A gravação que demora mais que a resposta das alergias não cobre o aviso
            async def devagar(rota):
                if rota.request.method == "PUT":
                    await asyncio.sleep(1.2)
                await rota.continue_()
            await pg.route("**/api/config", devagar)
            await pg.evaluate("() => { document.getElementById('novoItem').value = 'Requeijão'; document.getElementById('addForm').requestSubmit(); }")
            await espera(pg, "() => /Requeijão: tem leite/.test(document.getElementById('toast').textContent)")
            await pg.wait_for_timeout(1500)
            check("Requeijão: tem leite: Davi não pode." in await pg.text_content("#toast"), "gravando devagar, o aviso da alergia é o que fica")
            await b.close()
    resumo()


asyncio.run(main())
