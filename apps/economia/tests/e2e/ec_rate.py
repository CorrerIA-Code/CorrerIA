# O Avaliar: um botão «Avaliar» com a estrela no cartão do item e em cada linha dos Similares e
# do Comparar tamanhos; o «Pôr na lista» e o «Trocar por este» viram botões com ícone, lado a lado e do mesmo tamanho; a
# janela «Avaliação» com o girando da família, a média e quantas avaliações em cada fonte, 3 prós e 3 contras, o que se
# repete, o veredito contra o item de agora, tudo com o link; «Não achei avaliações desse produto»; o Avaliar de novo; o
# Amar e o Odiar ali. A página do add-on com a API de mentira (fake_api.py); produtos e marcas inventados.
import asyncio
import json

from playwright.async_api import async_playwright

from fake_api import URL, FakeApi
from base_e2e import check, waits, page, summary, shot

MILK, MOUNTAINS, CASH = "Leite Vaca Feliz 1 L", "Leite Serra Azul 1 L", "Leite Vaca Feliz 1 L caixa com 12"
L = "https://avaliacoes.exemplo.test/"
READY_ONE = {"produto": MILK, "em": "2026-12-13T13:00:00+00:00", "media": 4.6, "total": 1560,
          "fontes": [{"site": "Mercado Livre", "nota": 4.7, "avaliacoes": 1250, "link": L + "ml"}, {"site": "Amazon", "nota": 4.4, "avaliacoes": 310, "link": L + "amazon"}],
          "pros": [{"texto": "Cremoso e sem gosto de caixa", "link": L + "ml#1"}, {"texto": "Rende bem no café", "link": L + "ml#2"}, {"texto": "Validade longa", "link": L + "amazon#1"}],
          "contras": [{"texto": "A tampa vaza às vezes", "link": L + "ml#3"}, {"texto": "Caixa amassa no transporte", "link": L + "amazon#2"}],
          "alertas": [{"texto": "Várias pessoas falam da tampa vazando", "link": L + "reclame"}],
          "veredito": {"comparado": "", "texto": "Vale a pena: boa nota e muitas avaliações.", "link": L + "ml"}, "nada": False, "estado": "pronto"}


def item(name):
    return "#wish li.item[data-k=\"" + name.lower() + "\"]"


class Home:
    def __init__(self):
        self.posts, self.readings, self.done_tastes, self.loved, self.refusal = [], 0, [], [], False

    def post_rate(self, req):
        b = json.loads(req.post_data)
        self.posts.append(b)
        if self.refusal:
            return 400, {"erro": "A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações › Usar IA."}
        if b["produto"] == MOUNTAINS:  # a guardada: na hora
            return 200, dict(READY_ONE, produto=MOUNTAINS, atual=MILK, media=3.9, total=42, veredito={"comparado": "pior", "texto": "Nota menor e mais reclamações de gosto.", "link": L + "serra"})
        if b["produto"] == CASH:
            return 200, {"produto": CASH, "atual": MILK, "estado": "pronto", "nada": True, "fontes": [], "pros": [], "contras": [], "alertas": [], "veredito": None, "em": READY_ONE["em"]}
        self.readings = 0
        return 202, {"produto": b["produto"], "estado": "buscando"}

    def get_rate(self, _req):
        self.readings += 1
        return 200, ({"produto": MILK, "estado": "buscando"} if self.readings < 2 else READY_ONE)

    def post_taste(self, req):
        b = json.loads(req.post_data)
        self.done_tastes.append(b)
        self.loved = [{"nome": b["nome"], "tipo": "produto"}] if b["gosto"] == "amei" else []
        return 200, {"ok": True, "antes": {"gosto": ""}, "gostos": {"amados": self.loved, "odiados": []}}


async def main():
    async with async_playwright() as p:
        home = Home()
        api = FakeApi("vazio")
        api.state["config"]["lista"] += [{"produto": MILK, "compras": [], "similares": True}]
        api.state["config"]["repor"] = {"inventario": True}
        api.state["ofertas"]["lista"] += [
            {"produto": MILK, "base": {"quantidade": 1, "unidade": "L"}, "precos": {"sol": 4.49, "lua": 4.59},
             "similares": [{"nome": MOUNTAINS, "rede": "sol", "preco": 4.29, "quantidade": 1, "unidade": "L"}],
             "tamanhos": [{"rede": "sol", "quantidade": 12, "preco": 50.0, "embalagem": "caixa com 12"}]}]
        api.responses["POST api/avaliar"] = home.post_rate
        api.responses["GET api/avaliar"] = home.get_rate
        api.responses["GET api/gostos"] = lambda _r: (200, {"ligados": True, "amados": home.loved, "odiados": []})
        api.responses["POST api/gostos"] = home.post_taste
        b, pg = await page(p, dark_tone=False, open_items=True)
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        await pg.context.route(URL + "**", api.serve)
        await pg.goto(URL)
        await waits(pg, "() => document.querySelectorAll('#wish li.item').length > 0")
        it = pg.locator(item(MILK))

        # o Avaliar do cartão (a estrela), junto dos outros botões
        bt = it.locator(".i-buttons .i-rate")
        check(await bt.count() == 1 and (await bt.text_content()).strip() == "Avaliar" and await bt.locator("svg").count() == 1, "o Avaliar com a estrela no cartão")
        await bt.click()
        await waits(pg, "() => !document.getElementById('window').hidden && document.getElementById('window-heading-txt').textContent === 'Avaliação'")
        advances = await pg.text_content("#window-body")
        check("Procurando as avaliações de " + MILK + " na internet" in advances and await pg.locator("#window-body .brand-rotate").count() == 1, "o girando da família")
        check(await pg.get_attribute('#window-body [data-av="de-novo"]', "disabled") is not None, "procurando: o Avaliar de novo espera")
        check(home.posts[0] == {"produto": MILK, "atual": "", "de_novo": False}, f"o pedido ({home.posts[0]})")
        await waits(pg, "() => !!document.querySelector('#window-body .notice-average')", 8000)
        body = await pg.text_content("#window-body")
        check("4,6" in body and "1.560 avaliações" in body, f"a média e o total ({body[:120]})")
        sources = await pg.eval_on_selector_all("#window-body .notice-sources a", "as => as.map(a => [a.textContent, a.getAttribute('href'), a.target])")
        check(sources == [["Mercado Livre4,7 de 5 · 1.250 avaliações", L + "ml", "_blank"], ["Amazon4,4 de 5 · 310 avaliações", L + "amazon", "_blank"]], f"cada fonte com a nota, quantas e o link ({sources})")
        lis = await pg.eval_on_selector_all("#window-body .notice-block li", "ls => ls.map(l => !!l.querySelector('a.notice-source[href^=\"https://\"]'))")
        check(len(lis) == 6 and all(lis), f"cada pró, contra e alerta com o link ({lis})")
        tits = await pg.eval_on_selector_all("#window-body .notice-block > b", "bs => bs.map(b => b.textContent)")
        check(tits == ["Prós", "Contras", "Atenção: se repete"], f"os blocos ({tits})")
        check("Veredito: Vale a pena: boa nota e muitas avaliações." in body, "o veredito do item de agora")
        check(await pg.locator("#window-body .taste-btn").count() == 2, "o Amar e o Odiar na janela")
        await shot(pg, "avaliacao")

        # o Amar marca no InventarIA e fica marcado
        await pg.click('#window-body [data-gosto="amei"]')
        await waits(pg, "() => document.querySelector('#window-body [data-gosto=\"amei\"]').getAttribute('aria-pressed') === 'true'")
        check(home.done_tastes == [{"nome": MILK, "tipo": "produto", "gosto": "amei"}], f"o Amar ({home.done_tastes})")
        # o Avaliar de novo pergunta outra vez
        await pg.click('#window-body [data-av="de-novo"]')
        await waits(pg, "() => !!document.querySelector('#window-body .notice-average')", 8000)
        check(home.posts[-1] == {"produto": MILK, "atual": "", "de_novo": True}, f"de novo ({home.posts[-1]})")
        await pg.keyboard.press("Escape")
        await waits(pg, "() => document.getElementById('window').hidden")

        # os Similares: o Pôr na lista, o Trocar por este e o Avaliar lado a lado, do mesmo tamanho
        await it.locator("summary", has_text="Similares").click()
        bs = it.locator(".yes-list .yes-actions button")
        speakers = [await bs.nth(i).bounding_box() for i in range(await bs.count())]
        texts = [(await bs.nth(i).text_content()).strip() for i in range(await bs.count())]
        icon_list = [await bs.nth(i).locator("svg").count() for i in range(await bs.count())]
        check(texts == ["Pôr na lista", "Trocar por este", "Avaliar"] and icon_list == [1, 1, 1], f"os três botões com ícone ({texts}, {icon_list})")
        # Dois por linha, com o ícone ao lado (eram três numa linha, com o ícone em cima e a letra de 13)
        check(round(speakers[0]["y"]) == round(speakers[1]["y"]) < round(speakers[2]["y"]) and abs(speakers[0]["width"] - speakers[1]["width"]) < 2 and abs(speakers[2]["width"] - speakers[0]["width"] * 2 - 8) < 2
              and all(round(c["height"]) == 50 for c in speakers), f"dois por linha, com 50 px, e o último na largura toda ({speakers})")
        await it.scroll_into_view_if_needed()
        await shot(pg, "avaliar-similares")
        await bs.nth(2).click()
        await waits(pg, "() => /Pior que o de agora:/.test(document.getElementById('window-body').textContent)", 6000)
        check(home.posts[-1] == {"produto": MOUNTAINS, "atual": MILK, "de_novo": False}, f"o similar contra o item ({home.posts[-1]})")
        check("Comparado com «" + MILK + "», o item de agora" in await pg.text_content("#window-body"), "a janela diz contra quem")
        await pg.keyboard.press("Escape")

        # o Comparar tamanhos: a estrela em cada linha; sem avaliações, o «Não achei»
        await it.locator("summary", has_text="Comparar tamanhos").click()
        est = it.locator('.i-size [data-avaliar="' + CASH + '"]')
        check(await est.count() == 1 and await est.get_attribute("data-avaliar-atual") == MILK, "a estrela na linha do tamanho")
        # A estrela não é um Escolher (o .choice-btn é só o da escolha: o teste do Escolher acha um botão por linha)
        check("notice-btn" in (await est.get_attribute("class")).split() and await pg.locator("#wish .choice-btn[data-avaliar]").count() == 0,
              "a estrela com a classe dela, não a do Escolher")
        await est.click()
        await waits(pg, "() => /Não achei avaliações desse produto\\./.test(document.getElementById('window-body').textContent)", 6000)
        check(await pg.locator("#window-body .notice-average").count() == 0, "nada achado: sem média")
        # o erro (a IA desligada no servidor): o porquê, e dá para tentar de novo
        home.refusal = True
        await pg.click('#window-body [data-av="de-novo"]')
        await waits(pg, "() => /A IA está desligada/.test(document.getElementById('window-body').textContent)", 6000)
        check(await pg.is_enabled('#window-body [data-av="de-novo"]'), "o erro: dá para tentar de novo")
        await pg.keyboard.press("Escape")

        # sem a IA, nenhum Avaliar
        api.state["config"]["usar_ia"] = False
        await pg.reload()
        await waits(pg, "() => document.querySelectorAll('#wish li.item').length > 0")
        check(await pg.locator("#wish [data-avaliar]").count() == 0, "sem a IA, sem o Avaliar")
        check(not errors, f"sem erros na página ({errors})")
        await b.close()
    summary()


asyncio.run(main())
