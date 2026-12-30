# EconomIA 1.36.0: Comparar com IA. O botão Comparar (ao lado de Completa/Resumida) deixa marcar as opções dos cartões (a
# melhor compra, as outras lojas, os tamanhos, os similares, de itens diferentes); o toque marca em vez de abrir o link;
# Comparar leva as escolhidas à Conversa, e a IA diz o que vale mais a pena (marca, rendimento, preço do que se aproveita).
# O Voltar do celular e Cancelar saem do Comparar. Lojas e preços inventados.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, FakeHA, category, check, waits, page, summary, shot

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("merc-azul", "Mercado Azul", 0.8), ("merc-sol", "Atacado Sol", 3.0)])],
    "lista": [
        {"produto": "Peito de frango", "precos": {"merc-azul": 18.0, "merc-sol": 19.0}, "base": {"quantidade": 0.4, "unidade": "kg"},
         "tamanhos": [{"rede": "merc-sol", "embalagem": "Peito de frango com osso 1,5 kg", "quantidade": 1.5, "preco": 14.4}]},
        {"produto": "Filé de peito de frango", "precos": {"merc-azul": 13.0}, "base": {"quantidade": 1, "unidade": "kg"}}]}
REQUESTS = []


def answers(body):
    REQUESTS.append(body["instructions"])
    return {"resposta": "Leve o filé: sem osso, o quilo aproveitado sai mais barato.", "acoes": []}


def cleaned(s):
    return " ".join(s.replace("\xa0", " ").split())


async def main():
    ha = FakeHA()
    ha.task_ai("ai_task.busca", "Busca")
    ha.ai_answers("Conversa", answers)
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "ia": {"busca": "ai_task.busca"},
           "lista": [{"produto": "Peito de frango"}, {"produto": "Filé de peito de frango"}]}
    with App(cfg, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS), ha=ha) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(400)
            btn = pg.locator("#cmpBtn")
            check(await btn.is_visible() and cleaned(await btn.inner_text()) == "Comparar", "o botão Comparar na barra da lista")
            # O Ver como (Completa ou Resumida) foi para o alto, como o Agrupar por; o Comparar fica embaixo, na barra da contagem
            speakers = [await pg.locator(s).bounding_box() for s in ("#vis-list", "#cmpBtn", "#list-n")]
            check(speakers[1]["y"] >= speakers[0]["y"] + speakers[0]["height"] and abs((speakers[1]["y"] + speakers[1]["height"] / 2) - (speakers[2]["y"] + speakers[2]["height"] / 2)) < 2,
                  f"embaixo do Ver como, na linha da contagem ({speakers})")
            # ----- Voltar do celular sai do Comparar -----
            other_ones = "[...document.querySelectorAll('#wish details.i-more')].map((d) => d.open)"
            check(await pg.evaluate(other_ones) == [False, False] or await pg.evaluate(other_ones) == [False], "as Outras opções começam fechadas")
            await btn.click()
            await pg.wait_for_timeout(200)
            check(all(await pg.evaluate(other_ones)), "no Comparar, abrem")
            check(await pg.locator("#cmpBar").is_visible() and cleaned(await pg.locator("#cmpN").inner_text()) == "Toque nas opções: duas ou mais.", "a barra do Comparar")
            check(await pg.locator("#cmpGo").is_disabled(), "Comparar só com 2 ou mais")
            await pg.go_back()
            await pg.wait_for_timeout(400)
            check(not await pg.locator("#cmpBar").is_visible() and await btn.get_attribute("aria-pressed") == "false", "o Voltar do celular sai do Comparar")
            check(await pg.locator("#wish").is_visible(), "e fica na Minha lista")
            # O que o Comparar abriu não fica como aberto pela pessoa
            check(not any(await pg.evaluate(other_ones)), "as Outras opções voltam fechadas")
            await pg.click('.tabbar [data-view="ofertas"]')
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(300)
            check(not any(await pg.evaluate(other_ones)), "também depois de sair da tela e voltar")
            # ----- marcar de dois itens: a melhor compra do frango e o filé -----
            await btn.click()
            await pg.wait_for_timeout(200)
            chicken = pg.locator("#wish li.item", has_text="Peito de frango").filter(has_not_text="Filé").first
            file_ = pg.locator("#wish li.item", has_text="Filé de peito de frango").first
            pages = len(b.contexts[0].pages)
            await chicken.locator(".i-best").click()
            await pg.wait_for_timeout(200)
            check(len(b.contexts[0].pages) == pages and pg.url.startswith(app.url), "o toque marca, sem abrir a loja")
            check(await chicken.locator(".i-best[data-cmp-sel]").count() == 1, "a melhor compra marcada")
            await file_.locator(".i-best").click()
            await chicken.locator(".i-others li").first.click()
            await pg.wait_for_timeout(200)
            check(cleaned(await pg.locator("#cmpN").inner_text()) == "3 escolhidas" and not await pg.locator("#cmpGo").is_disabled(), "3 escolhidas")
            await chicken.locator(".i-others li").first.click()  # desmarca
            await pg.wait_for_timeout(200)
            check(cleaned(await pg.locator("#cmpN").inner_text()) == "2 escolhidas", "o toque de novo desmarca")
            check(await pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), "nada passa da largura")
            await shot(pg, "comparar-marcando")
            # ----- Comparar: a conversa abre com as opções e a resposta da IA -----
            await pg.click("#cmpGo")
            await waits(pg, "() => document.querySelectorAll('.chat-msg-body.ai-mark:not(.thinking)').length === 1")
            me = cleaned(await pg.locator(".chat-msg-body.from-me").last.text_content())
            check(me.startswith("Compare e diga o que vale mais a pena comprar:")
                  and "1. Peito de frango com osso 1,5 kg: R$ 14,40 (R$ 9,60/kg), em Atacado Sol" in me
                  and "2. Filé de peito de frango, 1 kg: R$ 13,00 (R$ 13,00/kg), em Mercado Azul" in me, f"a pergunta com as opções ({me})")
            check(await pg.locator(".chat-msg-body.ai-mark").last.text_content() == "Leve o filé: sem osso, o quilo aproveitado sai mais barato.", "a resposta da IA")
            check(REQUESTS and "Para comparar opções" in REQUESTS[-1] and "quanto custa o que se aproveita" in REQUESTS[-1], "a IA recebe como comparar")
            check(app.saved_config().get("lista") and not await pg.locator("#cmpBar").is_visible(), "o Comparar fecha ao ir para a conversa")
            await shot(pg, "comparar-conversa")
            # o Voltar fecha a conversa e não volta ao Comparar
            await pg.go_back()
            await pg.wait_for_timeout(400)
            check(await pg.locator("#chat").is_hidden() and not await pg.locator("#cmpBar").is_visible(), "o Voltar fecha a conversa")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()


asyncio.run(main())
summary()
