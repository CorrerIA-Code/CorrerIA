# EconomIA 1.110.0, o Escolher a marca.amo" ou que eu selecionei um produto "odiado""; e "Sim" (marcar ali mesmo). Confere: o Buscar item do item sem
# marca abre a janela (o com marca, a busca de sempre); o andamento; os amados no alto, os odiados no fim e em cinza; o preço por litro; o Amar e o
# Odiar (o mesmo toque tira, o Desfazer, a ordem na hora, o InventarIA fora); escolher troca o item da lista (com o Desfazer); o «não achei» e o
# «parecido»; e a dica do Novo item. A página do add-on com a API de mentira (fake_api.py); marcas inventadas.
import asyncio
import base64
import json

from playwright.async_api import async_playwright

from fake_api import URL, FakeApi
from base_e2e import check, waits, page, summary, shot

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
COW, FIELD, MOUNTAINS, SUN = "Leite Integral Vaca Feliz 1 L", "Leite Desnatado Campo Verde 1 L", "Leite Integral Serra Azul 1 L", "Leite Integral Sol Nascente 1 L"
# as linhas guardadas, do mais barato por litro (o servidor ordena; aqui, os gostos são postos como o servidor faria)
ROWS = [
    {"chave": "c-serra", "nome": MOUNTAINS, "marca": "Serra Azul", "preco": 4.49, "loja": "Mercado Azul", "lojas": 1, "quantidade": 1, "unidade": "L", "por_unidade": 4.49, "contra": 0},
    {"chave": "c-vaca", "nome": COW, "marca": "Vaca Feliz", "preco": 4.59, "loja": "Mercado Verde", "lojas": 2, "quantidade": 1, "unidade": "L", "por_unidade": 4.59, "contra": 2, "foto": "0123456789abcdef"},
    {"chave": "c-sol", "nome": SUN, "marca": "Sol Nascente", "preco": 4.99, "loja": "Mercado Azul", "lojas": 1, "quantidade": 1, "unidade": "L", "por_unidade": 4.99, "contra": 11},
    {"chave": "c-campo", "nome": FIELD, "marca": "Campo Verde", "preco": 5.29, "loja": "Mercado Azul", "lojas": 1, "quantidade": 1, "unidade": "L", "por_unidade": 5.29, "contra": 18},
]


class Home:
    """O servidor de mentira: os gostos (como o InventarIA guarda) e a busca das marcas."""

    def __init__(self):
        self.loved = [{"tipo": "produto", "nome": COW}]
        self.disliked = [{"tipo": "marca", "nome": "Campo Verde"}]
        self.inventaria = True  # False: o InventarIA fora do ar
        self.readings = 0
        self.empty = False
        self.similar = False
        self.marked_items = []
        self.refusal = False  # o Buscar de novo recusado
        self.falls = 0  # quantas leituras do andamento caem

    def tastes(self):
        return {"amados": list(self.loved), "odiados": list(self.disliked), "ligados": True}

    def rows(self):
        out = []
        for l in ROWS:
            x = dict(l)
            a = next((o for o in self.loved if o["nome"] in (l["nome"], l["marca"])), None)
            o = next((o for o in self.disliked if o["nome"] in (l["nome"], l["marca"])), None)
            if a:
                x["amado"] = a
            elif o:
                x["odiado"] = o
            out.append(x)
        return [x for x in out if "amado" in x] + [x for x in out if "amado" not in x and "odiado" not in x] + [x for x in out if "odiado" in x]

    def brands(self, state):
        d = {"item": "Leite", "estado": state, "msg": "", "gostos": True}
        if getattr(self, "sem_inventaria", False):  # Ligado no EconomIA, sem o InventarIA na casa
            d.update(gostos=False, aviso_gostos="O InventarIA não está nesta casa.")
        if state == "pronto":
            d.update(em="2026-12-13T10:00:00-03:00", parecido=self.similar, lojas=["Mercado Azul", "Mercado Verde"],
                     linhas=[] if self.empty else self.rows())
        return d

    def post_brands(self, req):
        b = json.loads(req.post_data)
        if b["item"] != "Leite":
            return 200, {"item": b["item"], "generico": False}
        if self.refusal:
            return 400, {"erro": "Salve o CEP em Configurações › Casa antes de buscar."}
        self.readings = 0
        return 202, dict(self.brands("buscando"), generico=True)

    def get_brands(self, _req):
        if self.falls:
            self.falls -= 1
            return None, None
        self.readings += 1
        return 200, self.brands("buscando" if self.readings < 2 else "pronto")

    def post_taste(self, req):
        b = json.loads(req.post_data)
        self.marked_items.append(b)
        if not self.inventaria:
            return 502, {"erro": "O InventarIA não respondeu. Tente de novo."}
        same = lambda o: o["nome"] == b["nome"] and o["tipo"] == b["tipo"]  # noqa: E731
        before = next(({"gosto": g} for g, ls in (("amei", self.loved), ("odiei", self.disliked)) for o in ls if same(o)), {"gosto": ""})
        self.loved = [o for o in self.loved if not same(o)]
        self.disliked = [o for o in self.disliked if not same(o)]
        if b["gosto"]:
            (self.loved if b["gosto"] == "amei" else self.disliked).append({"tipo": b["tipo"], "nome": b["nome"]})
        return 200, {"ok": True, "antes": before, "gostos": {"amados": self.loved, "odiados": self.disliked}}


ORDER = "() => [...document.querySelectorAll('#window-body .brand-l')].map(l => l.querySelector('.brand-txt b').textContent + (l.classList.contains('loved') ? ' +' : l.classList.contains('hated') ? ' -' : ''))"


async def main():
    async with async_playwright() as p:
        home = Home()
        api = FakeApi("vazio")
        api.state["config"]["lista"] += [{"produto": "Leite", "compras": []}, {"produto": "Sabão Brilhex 1 kg", "compras": []}]
        api.state["config"]["repor"] = {"inventario": True}
        api.responses["POST api/marcas"] = home.post_brands
        api.responses["GET api/marcas"] = home.get_brands
        api.responses["POST api/gostos"] = home.post_taste
        api.responses["GET api/gostos"] = lambda _r: (200, home.tastes())
        api.responses["POST api/marcas/escolher"] = (200, {"ok": True, "produto": COW})
        api.responses["POST api/buscar-itens"] = lambda r: (202, {"ok": True, "itens": {json.loads(r.post_data)["itens"][0]: {"estado": "buscando", "msg": ""}}})
        b, pg = await page(p, dark_tone=False, open_items=True)
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        await pg.context.route(URL + "**", api.serve)
        await pg.context.route(URL + "api/marcas/foto**", lambda r: r.fulfill(body=PNG, content_type="image/png"))
        await pg.goto(URL)
        await waits(pg, "() => document.querySelectorAll('#wish li.item').length > 0")
        milk = pg.locator("#wish li.item", has_text="Leite").filter(has_not_text="UHT")

        # o Buscar item do «Leite» abre a janela; ela acompanha a busca sozinha
        await milk.locator("[data-buscaitem]").first.click()
        await waits(pg, "() => !document.getElementById('window').hidden && document.getElementById('window-heading-txt').textContent === 'Escolher a marca'")
        advances = await pg.text_content("#window-body .brand-moving")
        check("Buscando leite nas lojas com busca no site" in advances, f"o andamento ({advances})")
        check(await pg.get_attribute('#window-body [data-marcas="de-novo"]', "disabled") is not None, "buscando: o Buscar de novo espera")
        check(not any(m == "POST" and c.startswith("api/buscar-itens") for m, c in api.requests), "sem a busca de preço de sempre")
        await waits(pg, "() => document.querySelectorAll('#window-body .brand-l').length === 4", 6000)
        order = await pg.evaluate(ORDER)
        check(order == [COW + " +", MOUNTAINS, SUN, FIELD + " -"], f"os amados no alto, os odiados no fim ({order})")
        # O tamanho, a loja e quanto a mais por litro
        mountains = await pg.locator("#window-body .brand-l", has_text=MOUNTAINS).text_content()
        field = await pg.locator("#window-body .brand-l", has_text=FIELD).text_content()
        check("1 L · Mercado Azul" in mountains and "o menor por litro" in mountains and "+18% por litro" in field, f"o contexto ({mountains} | {field})")
        cow = pg.locator("#window-body .brand-l").nth(0)
        txt = " ".join((await cow.inner_text()).split())
        check("Vocês amam" in txt and "Mercado Verde e mais 1" in txt and "R$ 4,59/L" in txt, f"o coração, a loja e o preço por litro ({txt})")
        check(await cow.locator("img.brand-photo").get_attribute("src") == "api/marcas/foto?id=0123456789abcdef", "a foto pela rota daqui")
        await waits(pg, "() => document.querySelector('#window-body img.brand-photo').naturalWidth > 0")
        # A foto grande por cima da janela; o Voltar do celular fecha só a foto, e a janela fica
        await cow.locator("img.brand-photo").click()
        await waits(pg, "() => !document.getElementById('photo-lb').hidden")
        await pg.wait_for_timeout(200)
        await pg.evaluate("history.back()")
        await pg.wait_for_timeout(500)
        check(await pg.evaluate("[document.getElementById('photo-lb').hidden, document.getElementById('window').hidden]") == [True, False], "o Voltar fecha a foto e deixa a janela")
        field = pg.locator("#window-body .brand-l").nth(3)
        check("Vocês não gostam" in await field.inner_text(), "o odiado diz")
        f = await field.locator(".brand-choice").evaluate("e => getComputedStyle(e).filter + ' ' + getComputedStyle(e).opacity")
        check("grayscale" in f, f"o odiado em cinza ({f})")
        btns = await pg.evaluate("() => [...document.querySelectorAll('#window-body .brand-l')[1].querySelectorAll('.taste-btn')].map(b => [b.getAttribute('aria-label'), b.getAttribute('aria-pressed'), Math.round(b.getBoundingClientRect().width)])")
        check(btns == [["Amar: " + MOUNTAINS, "false", 36], ["Odiar: " + MOUNTAINS, "false", 36]], f"o Amar e o Odiar, só com o ícone e o nome para quem não vê ({btns})")
        check(await pg.evaluate("() => { const c = document.getElementById('window-body'); return c.scrollWidth <= c.clientWidth; }"), "nada passa da largura")
        check(await pg.evaluate("() => [...document.querySelectorAll('#window-body .brand-l')].every(l => l.scrollWidth <= l.clientWidth + 1)"), "cada linha cabe")
        await shot(pg, "marcas-janela")
        # A seta para baixo do Procurar vai ao produto achado (o Enter escolhe), e para cima volta ao campo
        await pg.fill("#brand-search-in", " ".join(reversed(MOUNTAINS.split())))  # As palavras em qualquer ordem
        await pg.keyboard.press("ArrowDown")
        check((await pg.evaluate("document.activeElement.getAttribute('aria-label') || ''")).startswith("Escolher " + MOUNTAINS), "a seta para baixo vai ao produto achado")
        await pg.keyboard.press("ArrowUp")
        check(await pg.evaluate("document.activeElement.id") == "brand-search-in", "para cima, volta ao campo")
        await pg.fill("#brand-search-in", "")

        # Amar: vai para o alto, na hora; o mesmo toque tira; o Desfazer volta
        await pg.locator("#window-body .brand-l").nth(1).locator('[data-gosto="amei"]').click()
        await waits(pg, "() => document.querySelectorAll('#window-body .brand-l.loved').length === 2")
        order = await pg.evaluate(ORDER)
        check(order == [MOUNTAINS + " +", COW + " +", SUN, FIELD + " -"], f"amado: sobe (entre os amados, o mais barato por litro primeiro) ({order})")
        check(home.marked_items[-1] == {"nome": MOUNTAINS, "tipo": "produto", "gosto": "amei"}, f"só o nome, o tipo e a marcação ({home.marked_items[-1]})")
        toast = await pg.text_content("#toast")
        check(toast.startswith('"' + MOUNTAINS + '" entrou nos amados') and "Desfazer" in toast, f"o aviso com o Desfazer ({toast})")
        mountains = pg.locator("#window-body .brand-l", has_text=MOUNTAINS)
        check(await mountains.locator('[data-gosto="amei"]').get_attribute("aria-pressed") == "true", "o coração marcado")
        await pg.click("#taste-undo")
        await waits(pg, "() => document.querySelectorAll('#window-body .brand-l.loved').length === 1")
        check(home.marked_items[-1] == {"nome": MOUNTAINS, "tipo": "produto", "gosto": ""}, f"o Desfazer manda o de antes ({home.marked_items[-1]})")
        # Odiar: vai para o fim, em cinza
        await pg.locator("#window-body .brand-l", has_text=SUN).locator('[data-gosto="odiei"]').click()
        await waits(pg, "() => document.querySelectorAll('#window-body .brand-l.hated').length === 2")
        order = await pg.evaluate(ORDER)
        check(order == [COW + " +", MOUNTAINS, SUN + " -", FIELD + " -"], f"odiado: desce ({order})")
        await shot(pg, "marcas-odiado")
        # o mesmo toque tira (o coração do amado)
        await pg.locator("#window-body .brand-l", has_text=COW).locator('[data-gosto="amei"]').click()
        await waits(pg, "() => document.querySelectorAll('#window-body .brand-l.loved').length === 0")
        check(home.marked_items[-1] == {"nome": COW, "tipo": "produto", "gosto": ""}, "tirar dos amados")
        check((await pg.text_content("#toast")).startswith('"' + COW + '" saiu dos amados'), "o aviso de tirar")
        # o Desfazer com o InventarIA fora: o aviso de erro; de novo, volta
        home.inventaria = False
        await pg.click("#taste-undo")
        await waits(pg, "() => document.getElementById('toast').textContent === 'O InventarIA não respondeu. Tente de novo.'")
        home.inventaria = True
        await pg.locator("#window-body .brand-l", has_text=COW).locator('[data-gosto="amei"]').click()
        await waits(pg, "() => document.querySelectorAll('#window-body .brand-l.loved').length === 1")
        # o InventarIA fora: o aviso de erro e tudo como estava
        home.inventaria = False
        before = await pg.evaluate(ORDER)
        await pg.locator("#window-body .brand-l", has_text=MOUNTAINS).locator('[data-gosto="amei"]').click()
        await waits(pg, "() => document.getElementById('toast').textContent === 'O InventarIA não respondeu. Tente de novo.'")
        check(await pg.evaluate(ORDER) == before and await mountains.locator('[data-gosto="amei"]').get_attribute("aria-pressed") == "false"
              and await mountains.locator('[data-gosto="amei"]').is_enabled(), "fora do ar: nada muda, e dá para tentar de novo")
        home.inventaria = True

        # escolher: a busca guardada sumiu (o aviso, e a janela fica); depois, o item da lista vira o produto; o Desfazer volta
        api.responses["POST api/marcas/escolher"] = (400, {"erro": "Essa marca não está mais na busca. Toque em Buscar de novo."})
        await pg.locator("#window-body .brand-l", has_text=COW).locator(".brand-choice").click()
        await waits(pg, "() => document.getElementById('toast').textContent === 'Essa marca não está mais na busca. Toque em Buscar de novo.'")
        check(not await pg.evaluate("document.getElementById('window').hidden"), "o erro de escolher: a janela fica")
        api.responses["POST api/marcas/escolher"] = (200, {"ok": True, "produto": COW})
        await pg.locator("#window-body .brand-l", has_text=COW).locator(".brand-choice").click()
        await waits(pg, "() => document.getElementById('window').hidden")
        toast = await pg.text_content("#toast")
        check(toast.startswith('"Leite" trocado por "' + COW + '"') and "Desfazer" in toast, f"trocado, com o Desfazer ({toast})")
        check(await pg.locator("#wish li.item", has_text=COW).count() == 1, "o produto escolhido na lista")
        await pg.click("#sel-undo")
        await waits(pg, "() => [...document.querySelectorAll('#wish li.item .i-prod')].some(e => e.textContent === 'Leite')")
        check(await pg.locator("#wish li.item", has_text=COW).count() == 0, "o Desfazer volta o «Leite»")

        # o «não achei» e o «parecido», pelo Buscar de novo
        await milk.locator("[data-buscaitem]").first.click()
        await waits(pg, "() => document.querySelectorAll('#window-body .brand-l').length === 4", 6000)
        home.refusal = True
        await pg.click('#window-body [data-marcas="de-novo"]')
        await waits(pg, "() => document.getElementById('toast').textContent === 'Salve o CEP em Configurações › Casa antes de buscar.'")
        check(await pg.is_enabled('#window-body [data-marcas="de-novo"]'), "recusado: dá para tentar de novo")
        home.refusal, home.empty, home.falls = False, True, 1  # a primeira leitura do andamento cai: a janela segue
        await pg.click('#window-body [data-marcas="de-novo"]')
        await waits(pg, "() => /Não achei Leite nas lojas com busca no site \\(Mercado Azul, Mercado Verde\\)/.test(document.getElementById('window-body').textContent)", 12000)
        home.empty, home.similar, home.sem_inventaria = False, True, True
        await pg.click('#window-body [data-marcas="de-novo"]')
        # O parecido sem a frase «Parecido: as lojas não têm com esse nome»; a lista vem como as outras
        await waits(pg, "() => document.querySelectorAll('#window-body .brand-l').length > 0 && /O InventarIA não está nesta casa/.test(document.getElementById('window-body').textContent)", 6000)
        check(await pg.locator("#window-body .brand-l").count() > 0 and "Parecido:" not in await pg.text_content("#window-body"), "o não achei e o parecido, sem a frase")
        check("O InventarIA não está nesta casa." in await pg.text_content("#window-body")
              and await pg.locator("#window-body [data-gosto]").count() == 0, "sem o InventarIA: o porquê no lugar do amar e do odiar")
        home.sem_inventaria = False
        # O Buscar preço do cartão busca só o preço, sem a janela (o Buscar item abre sempre o Escolher a marca)
        await pg.click("#window-x")
        await waits(pg, "() => document.getElementById('window').hidden")
        async with pg.expect_request(lambda r: "api/buscar-itens" in r.url and r.method == "POST") as rq:
            await milk.locator("[data-buscapreco]").first.click()
        check(json.loads((await rq.value).post_data) == {"itens": ["Leite"]} and await pg.evaluate("document.getElementById('window').hidden"), "só o preço, sem a janela")
        async with pg.expect_request(lambda r: "api/buscar-itens" in r.url and r.method == "POST") as rq:
            await pg.locator("#wish li.item", has_text="Sabão Brilhex").locator("[data-buscapreco]").first.click()
        check(json.loads((await rq.value).post_data) == {"itens": ["Sabão Brilhex 1 kg"]} and await pg.evaluate("document.getElementById('window').hidden"),
              "com marca: a busca de sempre")

        # a dica do Novo item: o amado (tocar usa o nome) e o odiado em laranja; as marcações de agora já valem
        await pg.evaluate("() => { document.getElementById('toast').hidden = true; }")
        await pg.click("#tabAdd")
        await waits(pg, "() => document.getElementById('window-heading-txt').textContent === 'Novo item'")
        await pg.fill("#new-item", "leite")
        await waits(pg, "() => !document.getElementById('add-taste').hidden")
        hint = await pg.evaluate("() => [...document.querySelectorAll('#add-taste > span')].map(s => s.textContent.replace(/\\s+/g, ' '))")
        check(hint == ["Vocês amam: " + COW, "Vocês marcaram " + SUN + " como odiado."], f"o amado e o odiado de agora (o Odiar da janela já vale) ({hint})")
        await pg.locator("#add-taste [data-usar-gosto]").first.click()
        check(await pg.input_value("#new-item") == COW, "tocar usa o nome")
        await pg.fill("#new-item", "Leite Campo Verde")
        await waits(pg, "() => /odiada/.test(document.getElementById('add-taste').textContent)")
        hint = " ".join((await pg.text_content("#add-taste")).split())
        check(hint == "Vocês marcaram a marca Campo Verde como odiada.", f"o aviso do odiado ({hint})")
        color = await pg.evaluate("() => [getComputedStyle(document.querySelector('#add-taste .gd-hated')).color, getComputedStyle(document.documentElement).getPropertyValue('--warn')]")
        check(color[0] == "rgb(126, 83, 0)", f"em laranja, a cor de aviso do app ({color})")
        check(await pg.is_enabled("#addOk"), "nunca impede de pôr")
        await shot(pg, "marcas-dica")
        await pg.fill("#new-item", "Arroz")
        await waits(pg, "() => document.getElementById('add-taste').hidden")
        check(True, "sem amado nem odiado, sem dica")
        check(not errors, f"sem erro na página ({errors})")
        await b.close()

        # escuro, no computador: a janela larga
        api2 = FakeApi("vazio")
        home2 = Home()
        api2.state = api.state
        api2.responses.update({"POST api/marcas": home2.post_brands, "GET api/marcas": home2.get_brands, "GET api/gostos": lambda _r: (200, home2.tastes())})
        b, pg = await page(p, width=1280, height=800, dark_tone=True, tap=False, open_items=True)
        await pg.context.route(URL + "**", api2.serve)
        await pg.context.route(URL + "api/marcas/foto**", lambda r: r.fulfill(body=PNG, content_type="image/png"))
        await pg.goto(URL)
        await waits(pg, "() => document.querySelectorAll('#wish li.item').length > 0")
        await pg.locator("#wish li.item", has_text="Leite").filter(has_not_text="UHT").locator("[data-buscaitem]").first.click()
        await waits(pg, "() => document.querySelectorAll('#window-body .brand-l').length === 4", 6000)
        check(await pg.evaluate("() => document.querySelector('#window .window').classList.contains('is-wide')"), "a janela larga")
        await shot(pg, "marcas-escuro")
        await b.close()
    summary()


asyncio.run(main())
