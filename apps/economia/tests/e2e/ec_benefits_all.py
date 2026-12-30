# EconomIA 1.39.0: Mais › Lojas › Benefícios de todas: a IA procura os benefícios do clube das lojas que você acompanha,
# uma de cada vez (uma por rede, pelo nome), com o andamento e o Parar; as procuradas nos últimos 60 dias ficam de fora;
# os benefícios achados ficam recolhidos em cada loja.
import asyncio
import re
import threading
import time
from datetime import datetime, timedelta, timezone

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, FakeHA, open_actions, open_more, check, waits, page, summary

NOW = datetime.now(timezone.utc)
OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    {"id": "farmacias", "nome": "Farmácias", "singular": "Farmácia",
     "redes": [{"id": "farm-raia", "nome": "Droga Raia"}, {"id": "farm-farmacias-serra", "nome": "Farmácias Serra"}, {"id": "farm-sol", "nome": "Farmácia Sol"}],
     "lojas": [{"rede": "farm-raia", "distancia_km": 0.8, "endereco": "Rua A, 1", "fontes": ["Mapa"]},
               {"rede": "farm-farmacias-serra", "distancia_km": 1.4, "endereco": "Rua B, 2", "fontes": ["Mapa"]},
               {"rede": "farm-sol", "distancia_km": 1.9, "endereco": "Rua F, 6", "fontes": ["Mapa"]}], "cupons": [], "ofertas": []},
    {"id": "mercados", "nome": "Mercados", "singular": "Mercado",
     "redes": [{"id": "merc-mercado-vale", "nome": "Mercado Vale"}, {"id": "merc-mercado-vale2", "nome": "Mercado Vale - Centro"}, {"id": "merc-atacado-norte", "nome": "Atacado Norte"}],
     "lojas": [{"rede": "merc-mercado-vale", "distancia_km": 1.1, "endereco": "Rua C, 3", "fontes": ["Mapa"]},
               {"rede": "merc-mercado-vale2", "distancia_km": 2.5, "endereco": "Rua G, 7", "fontes": ["Mapa"]},
               {"rede": "merc-atacado-norte", "distancia_km": 4.2, "endereco": "Rua E, 5", "fontes": ["Mapa"]}], "cupons": [], "ofertas": []}],
    "lista": []}
CLUBS = {"Farmácias Serra": "Clube Serra", "Mercado Vale": "Clube Vale", "Mercado Livre": "Meli+"}


def before(S):
    S.write_json(S.OFFERS, OFFERS)
    S.write_json(S.CLUBS_FILE, {
        # procurada ontem: fica de fora
        S.store_key("Farmácias Serra"): {"loja": "Farmácias Serra", "clube": "Clube Serra", "beneficios": [{"titulo": "Desconto", "detalhe": "Até 40%."}],
                                           "em": (NOW - timedelta(days=1)).isoformat()},
        # procurada há três meses: entra de novo
        S.store_key("Droga Raia"): {"loja": "Droga Raia", "clube": "", "beneficios": [], "em": (NOW - timedelta(days=90)).isoformat()}})


STOPPED_AT = threading.Event()


def answers(body):
    STOPPED_AT.wait(20)  # A primeira loja só responde depois do Parar (com a máquina ocupada, os 0,6 s passavam antes)
    time.sleep(0.6)
    name = store_from(body)
    club = CLUBS.get(name)
    if not club:
        return {"clube": "", "beneficios": []}
    return {"clube": club, "custo": "Grátis", "beneficios": [{"titulo": "Preço de clube", "detalhe": "Ofertas para quem é do clube."}]}


def store_from(body):
    """O task_name é um nome só para todos os clubes («EconomIA: Achar os benefícios do clube de uma loja»); a loja vem nas instruções."""
    return re.search(r"programa de fidelidade\) da loja (.+?)(?: \([^)]*\))?, que atende", body["instructions"]).group(1)


def requests(ha):
    return [store_from(b) for _, c, _, b in ha.requests_of("ai_task/generate_data") if "benefícios do clube" in b.get("task_name", "")]


async def main():
    ha = FakeHA()
    ha.task_ai("ai_task.busca", "Busca")
    ha.ai_answers("benefícios do clube", answers)
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["farmacias", "mercados"], "ia": {"busca": "ai_task.busca"}, "lista": [],
           "lojas": {"ignorar": ["merc-atacado-norte"]}}
    with App(cfg, fetch=False, before=before, ha=ha) as app:
        async with async_playwright() as p:
            for width in (390, 320):
                b, pg = await page(p, width=width)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                await open_more(pg, "lojas")
                await pg.wait_for_timeout(500)
                every_one, find = pg.locator("#benefit-all"), pg.locator("#find-stores-2")
                bt, ba = await every_one.bounding_box(), await find.bounding_box()
                check(await every_one.is_visible() and "Benefícios de todas" in await every_one.inner_text() and await every_one.locator("svg").count() >= 1,
                      f"{width} px: Benefícios de todas, com o ícone")
                # 1.126.2 / 1.127.0: os dois botões no fim do cartão, depois da lista (e sem #add-store dentro do cartão)
                cats_box = await pg.locator("#stores-cats").bounding_box()
                check(await pg.locator("#lojasSec #add-store").count() == 0 and ba["y"] >= cats_box["y"] + cats_box["height"],
                      f"{width} px: Encontrar lojas e Benefícios no fim do cartão, depois da lista ({ba}, {cats_box})")
                # no celular, um embaixo do outro, na largura do cartão
                check(abs(bt["x"] - ba["x"]) < 1 and bt["y"] > ba["y"] and abs(bt["height"] - ba["height"]) < 1 and abs(bt["width"] - ba["width"]) < 2,
                      f"{width} px: embaixo do Encontrar lojas, do mesmo tamanho ({bt}, {ba})")
                wide = await pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                check(wide <= 0, f"{width} px: nada passa da largura ({wide})")
                if width == 320:
                    await pg.locator("#mp-lojas").screenshot(path=SHOTS + "/ecbt-320.png")
                    await b.close()
                    break

                # Parar: termina a loja que está sendo procurada e para
                await every_one.click()
                await waits(pg, "() => /Procurando os benefícios: 1 de 5 · Droga Raia/.test(document.getElementById('benefit-all-msg').textContent)")
                check((await every_one.inner_text()).strip() == "Parar", "durante a procura, o botão vira Parar")
                bt2, ba2 = await every_one.bounding_box(), await find.bounding_box()
                check(abs(bt2["x"] - bt["x"]) < 1 and abs(bt2["width"] - bt["width"]) < 1 and abs(bt2["height"] - bt["height"]) < 1
                      and abs((bt2["y"] - ba2["y"]) - (bt["y"] - ba["y"])) < 1,
                      f"no mesmo lugar (embaixo do Encontrar lojas) e do mesmo tamanho ({bt2}, {ba2} vs {bt}, {ba})")
                await open_actions(pg.locator("#stores-cats li.row", has_text="Farmácia Sol"))  # O Benefícios de cada loja nas Ações dela
                check(await pg.locator("#mp-lojas [data-clube-ben]").count() == 1 and await pg.locator('#mp-lojas [data-clube-ben]:not([disabled])').count() == 0, "os Benefícios de cada loja esperam")
                await pg.locator("#mp-lojas").screenshot(path=SHOTS + "/ecbt-andamento.png")
                await every_one.click()
                check("Parando depois desta loja" in await pg.text_content("#benefit-all-msg"), "Parar: avisa que para depois desta loja")
                STOPPED_AT.set()
                await waits(pg, "() => /Benefícios procurados/.test(document.getElementById('benefit-all-msg').textContent)")
                msg = await pg.text_content("#benefit-all-msg")
                check(msg == "Benefícios procurados em 1 loja. Nenhuma com clube.", f"parou depois da primeira ({msg})")
                check(requests(ha) == ["Droga Raia"], f"só a Droga Raia foi perguntada ({requests(ha)})")
                check((await every_one.inner_text()).strip() == "Benefícios de todas", "volta a Benefícios de todas")

                # de novo: as que faltam, uma por rede (o Mercado Vale - Centro é o mesmo Mercado Vale; a Drogaria Serra foi procurada ontem;
                # o Atacado Norte você não acompanha), e as lojas online que você acompanha (o Mercado Livre e a Amazon, de início)
                await every_one.click()
                await waits(pg, "() => /Benefícios procurados/.test(document.getElementById('benefit-all-msg').textContent)", 20000)
                msg = await pg.text_content("#benefit-all-msg")
                check(msg == "Benefícios procurados em 4 lojas: 2 com clube.", f"as outras quatro ({msg})")
                check(requests(ha) == ["Droga Raia", "Farmácia Sol", "Mercado Vale", "Mercado Livre", "Amazon"], f"uma vez cada, da mais perto para a mais longe ({requests(ha)})")
                saved_items = app.api("GET", "/api/estado").get("clubes") or {}
                check(any(v.get("clube") == "Clube Vale" for v in saved_items.values()), "os benefícios do Mercado Vale guardados")
                # recolhidos, como o Como foi testado
                await pg.click('#stores-tabs [data-loja-aba="mercados"]')
                await pg.wait_for_timeout(300)
                det = pg.locator('#mp-lojas details[data-clube-det="merc-mercado-vale"]')
                check(await det.count() == 1 and "Benefícios do Clube Vale" in await det.locator("summary").inner_text()
                      and await det.get_attribute("open") is None, "Mercado Vale: os benefícios recolhidos")
                # tudo procurado há pouco: avisa e não pergunta de novo
                await every_one.click()
                await pg.wait_for_timeout(400)
                check("já foram procurados nos últimos 60 dias" in await pg.text_content("#toast"), "tudo procurado: avisa")
                check(len(requests(ha)) == 5, "e não pergunta à IA de novo")
                await b.close()
    summary()


asyncio.run(main())
