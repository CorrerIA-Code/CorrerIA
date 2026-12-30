# EconomIA 0.16.6–0.17.7: Mais › Lojas: abas por tipo de loja, procurar loja pelo nome (em todas as abas), Só sem fonte de preço, desmarcar
# (Inativas) e marcar de novo, clube na linha da loja, loja sem localização em Online. Todas as lojas online desmarcadas, nas Lojas, nas Ofertas e na
# busca, e a volta de uma; 390 px escuro, 320 e 1280 px claro.
import asyncio
import os
from datetime import date, timedelta

from playwright.async_api import async_playwright

from base_e2e import TABS, CEP, FOLDS, SHOTS, App, open_actions, open_more, check, waits, page, summary, was_saved, shot

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    {"id": "farmacias", "nome": "Farmácias", "singular": "Farmácia",
     "redes": [{"id": "farm-raia", "nome": "Droga Raia"}, {"id": "farm-farmacias-serra", "nome": "Farmácias Serra"}],
     "lojas": [{"rede": "farm-raia", "distancia_km": 0.8, "endereco": "Rua A, 1", "horario": "Online", "fontes": ["Mapa"]},
               {"rede": "farm-farmacias-serra", "distancia_km": 1.4, "endereco": "Rua B, 2", "fontes": ["Mapa"],
                "preco_fonte": {"como": "site", "exemplo": "Dipirona 1g por R$ 9,90"}}], "cupons": [], "ofertas": []},
    {"id": "mercados", "nome": "Mercados", "singular": "Mercado",
     "redes": [{"id": "merc-mercado-sol", "nome": "Mercado Sol"}, {"id": "merc-mercado-rio", "nome": "Mercado Rio"}, {"id": "merc-atacado-norte", "nome": "Atacado Norte"},
               {"id": "merc-lua", "nome": "Mercado Lua"}],
     "lojas": [{"rede": "merc-mercado-sol", "distancia_km": 1.1, "endereco": "Rua C, 3", "fontes": ["Mapa", "Site"]},
               {"rede": "merc-mercado-rio", "distancia_km": 2.0, "endereco": "Rua D, 4", "fontes": ["Mapa", "Site"]},
               {"rede": "merc-atacado-norte", "distancia_km": 4.2, "endereco": "Rua E, 5", "fontes": ["Mapa"]},
               {"rede": "merc-lua", "distancia_km": None, "fontes": ["Site"]}], "cupons": [], "ofertas": []},
    {"id": "petshops", "nome": "Pet shops", "singular": "Pet shop",
     "redes": [{"id": "pets-pet-lua", "nome": "Pet Lua"}],
     "lojas": [{"rede": "pets-pet-lua", "distancia_km": None, "fontes": ["Site"]}], "cupons": [], "ofertas": []},
    {"id": "online", "nome": "Online", "singular": "Online", "redes": [], "lojas": [], "cupons": [], "ofertas": []}],
    "lista": []}


def before(S):
    S.write_json(S.OFFERS, OFFERS)
    # A tabela dos nomes dos clubes que a casa baixou, mais nova que a do módulo
    names = S.TABLES.table("suggested-names")
    day = date.fromisoformat(names["updated"]) + timedelta(days=1)
    os.makedirs(S.TABLES.saved, exist_ok=True)
    S.write_json(os.path.join(S.TABLES.saved, "suggested-names.json"), {**names, "updated": day.isoformat(), "data": {**names["data"], "clubes": [{"redes": ["atacado norte"], "nome": "Clube Norte"}, {"redes": ["mercado sol"], "nome": ""}]}})
    S.TABLES._tables.pop("suggested-names", None)
    # Os benefícios do clube que a IA já achou para a Drogaria Serra
    S.write_json(S.CLUBS_FILE, {S.store_key("Farmácias Serra"): {"loja": "Farmácias Serra", "clube": "Clube Serra", "custo": "Grátis",
                                  "como_entrar": "CPF no caixa", "beneficios": [{"titulo": "Desconto de clube", "detalhe": "Até 40% em remédios marcados."}],
                                  "fonte": "https://www.farmaciasserra.exemplo/club", "em": "2026-11-09T10:00:00+00:00"},
                                  # A IA já procurou e não achou clube na Droga Raia
                                  S.store_key("Droga Raia"): {"loja": "Droga Raia", "clube": "", "beneficios": [], "em": "2026-11-09T10:00:00+00:00"},
                                  # O clube de pontos do Mercado Rio (sem o botão na lista do app), achado pela IA
                                  S.store_key("Mercado Rio"): {"loja": "Mercado Rio", "clube": "Clube Mercado Rio", "beneficios": [{"titulo": "Pontos", "detalhe": "Troca por produtos."}],
                                                             "em": "2026-11-09T10:00:00+00:00"}})


async def open_stores(pg):
    await open_more(pg, "lojas")
    await pg.wait_for_timeout(500)


async def names(pg):
    return [n.strip() for n in await pg.locator("#mp-lojas .group > ul.rows .r-name").all_inner_texts()]


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["farmacias", "mercados", "petshops", "online"], "lista": []}
    with App(cfg, fetch=False, before=before) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1500)
            await open_stores(pg)
            tabs = [t.strip() for t in await pg.locator("#stores-tabs button").all_inner_texts()]
            check(tabs == ["Farmácias", "Mercados", "Pet shops", "Online"], f"abas por tipo de loja ({tabs})")
            # A marca de cada loja é a de selecionar dos apps, não a caixinha do navegador: um círculo de 26 px, marcado cheio
            mk = await pg.evaluate("""() => { const e = [...document.querySelectorAll('#mp-lojas input[data-rede]')].find((x) => x.getClientRects().length && x.checked), c = getComputedStyle(e);
              return [c.appearance, Math.round(e.getBoundingClientRect().width), Math.round(e.getBoundingClientRect().height), c.borderTopLeftRadius, c.backgroundColor !== 'rgba(0, 0, 0, 0)']; }""")
            check(mk == ["none", 26, 26, "50%", True], f"a marca da loja: círculo de 26 px, marcado cheio ({mk})")
            check(await names(pg) == ["Droga Raia", "Farmácias Serra"], f"aba Farmácias ({await names(pg)})")
            # No celular, a aba Online saía da tela; e cada loja repetia de três a cinco botões iguais e dizia o que não tem («Sem localização» ao
            # lado da distância, «Sem clube de vantagens»)
            for wid in (390, 320, 1280):
                await pg.set_viewport_size({"width": wid, "height": 844})
                await pg.wait_for_timeout(200)
                ab = await pg.evaluate(TABS, "#stores-tabs")
                # a 320 px, dentro do cartão, elas rolam: a ponta esmaecida com a seta diz que há mais
                more = await pg.evaluate("() => { const w = document.querySelector('#stores-tabs').closest('.tab-row-wrap'); return !!w && w.className; }")
                check((ab["cabe"] or wid == 320 and "right" in str(more)) and ab["alto"] == 50 and ab["marcadas"] == 1 and ab["icones"] == (0 if wid < 600 else 4),
                      f"{wid} px: as abas das lojas inteiras ({ab}, {more})")
            await pg.set_viewport_size({"width": 390, "height": 844})
            await pg.wait_for_timeout(200)
            vis = await pg.evaluate("() => [...document.querySelectorAll('#stores-cats li.row')].map((l) => [...l.querySelectorAll('.store-buttons button')].map((b) => b.textContent.trim()))")
            check(vis == [["Adicionar site", "Ações"], ["Sou do clube", "Ações"]], f"à vista, só o que a loja guarda ou pede (a sem preços pede o site) e as Ações ({vis})")
            txt = await pg.inner_text("#stores-cats")
            check("Sem localização" not in txt and "Sem clube" not in txt, f"nada do que a loja não tem ({txt[:300]})")
            await open_actions(pg.locator("#stores-cats"))
            vis = await pg.evaluate("() => [...document.querySelectorAll('#stores-cats li.row')].map((l) => [...l.querySelectorAll('.store-buttons button')].map((b) => b.textContent.trim()))")
            check(vis == [["Adicionar site", "Ações", "Desconto", "Benefícios", "Testar agora"], ["Sou do clube", "Ações"]], f"nas Ações, o resto, só da loja tocada ({vis})")
            await pg.locator("#stores-cats .opener-actions").first.click()
            check(await pg.locator("#stores-cats [data-testar]").count() == 0, "outro toque fecha")
            await pg.click('#stores-tabs [data-loja-aba="mercados"]')
            await pg.wait_for_timeout(300)
            check(await names(pg) == ["Mercado Sol", "Mercado Rio", "Atacado Norte"], f"aba Mercados, da mais perto para a mais longe ({await names(pg)})")
            check(await pg.get_attribute('#stores-tabs [data-loja-aba="mercados"]', "aria-selected") == "true", "aba marcada")
            await pg.locator("#mp-lojas").screenshot(path=SHOTS + "/ecj-mercados.png")
            # loja sem localização: em Online
            await pg.click('#stores-tabs [data-loja-aba="petshops"]')
            await pg.wait_for_timeout(300)
            check("Pet Lua" not in await names(pg), "Pet Lua (sem localização) sai de Pet shops")
            await pg.click('#stores-tabs [data-loja-aba="online"]')
            await pg.wait_for_timeout(300)
            txt = await pg.locator("#mp-lojas").inner_text()
            check("PET SHOPS SEM LOCALIZAÇÃO" in txt.upper() and "Pet Lua" in txt, "e aparece em Online, no grupo sem localização")
            # O Benefícios também nas lojas online (o Meli+ do Mercado Livre)
            ml = pg.locator("#mp-lojas li.row", has=pg.locator(".r-name", has_text="Mercado Livre")).first
            await open_actions(ml)
            check(await ml.locator('[data-clube-ben="mkt:mercadolivre"]').count() == 1, "Mercado Livre com o botão Benefícios")
            # A assinatura com frete grátis é o Sou do clube da linha (saiu de Compras online)
            sa = ml.locator('[data-assin="melimais"]')
            check(await sa.count() == 1 and (await sa.inner_text()).strip() == "Sou do clube" and await sa.get_attribute("aria-pressed") == "false"
                  and "Meli+" in await sa.get_attribute("aria-label"), "Mercado Livre: Sou do clube (o Meli+)")
            amz = pg.locator("#mp-lojas li.row", has=pg.locator(".r-name", has_text="Amazon")).first
            check(await amz.locator('[data-assin="prime"]').count() == 1, "Amazon: Sou do clube (o Prime)")
            check(await pg.locator("#pAss").count() == 0, "sem as Assinaturas com frete grátis em Compras online")
            await sa.click()
            await pg.wait_for_timeout(900)
            check("melimais" in (app.saved_config().get("online") or {}).get("assinaturas", []), "marcar grava o Meli+")
            sa = pg.locator('#mp-lojas [data-assin="melimais"]').first
            check(await sa.get_attribute("aria-pressed") == "true", "a caixinha marcada")
            await sa.click()
            await pg.wait_for_timeout(900)
            check("melimais" not in (app.saved_config().get("online") or {}).get("assinaturas", []), "e desmarcar tira")
            # As inativas da aba (de todos os grupos: online, mercados e pet shops sem localização) numa só, no fim
            inat = pg.locator("#mp-lojas details.inactive")
            n0 = await inat.locator("li.row").count()  # os marketplaces não escolhidos
            for network in ("merc-lua", "pets-pet-lua"):
                await pg.locator(f'#mp-lojas input[data-rede="{network}"]').uncheck()
                await pg.wait_for_timeout(800)
            check(await inat.count() == 1 and f"Inativas ({n0 + 2})" in await inat.locator(":scope > summary").inner_text()
                  and await inat.locator('input[data-rede="merc-lua"]').count() == 1 and await inat.locator('input[data-rede="pets-pet-lua"]').count() == 1,
                  f"uma só Inativas na aba, com as dos outros grupos ({await inat.count()}, {n0})")
            check(not await inat.evaluate("d => d.open"), "recolhida")
            check(await inat.evaluate("d => !d.nextElementSibling || !d.nextElementSibling.querySelector('li.row')") and
                  await pg.evaluate("() => { const d = document.querySelector('#mp-lojas details.inactive'); return [...document.querySelectorAll('#mp-lojas li.row')].every(r => d.contains(r) || (r.compareDocumentPosition(d) & Node.DOCUMENT_POSITION_FOLLOWING)); }"),
                  "no fim, depois de todas as lojas ativas")
            txt = (await pg.locator("#mp-lojas").inner_text()).upper()
            check("MERCADOS SEM LOCALIZAÇÃO" not in txt and "PET SHOPS SEM LOCALIZAÇÃO" not in txt, "os grupos sem nenhuma loja ativa somem")
            await inat.locator(":scope > summary").click()
            for network in ("merc-lua", "pets-pet-lua"):
                await pg.locator(f'#mp-lojas input[data-rede="{network}"]').check()
                await pg.wait_for_timeout(800)
            check(await inat.locator("li.row").count() == n0 and await pg.locator("#mp-lojas .group h3", has_text="Mercados sem localização").count() == 1,
                  "marcadas de novo, voltam ao grupo delas")
            # As Inativas que o Procurar mostra abertas não ficam guardadas como abertas pela pessoa
            await inat.locator(":scope > summary").click()
            await pg.fill("#store-search", "a")
            await pg.wait_for_timeout(300)
            check(await inat.count() == 1 and await inat.evaluate("d => d.open"), "procurando, as Inativas aparecem abertas")
            await pg.fill("#store-search", "")
            await pg.wait_for_timeout(300)
            check(not await inat.evaluate("d => d.open") and await pg.evaluate("document.querySelectorAll('#mp-lojas details.inactive').length") == 1, "e, sem a busca, voltam fechadas")
            await pg.click('#stores-tabs [data-loja-aba="farmacias"]')
            await pg.click('#stores-tabs [data-loja-aba="online"]')
            check(not await inat.evaluate("d => d.open"), "também depois de ir a outra aba")
            await inat.locator(":scope > summary").click()
            await pg.click('#stores-tabs [data-loja-aba="farmacias"]')
            await pg.click('#stores-tabs [data-loja-aba="online"]')
            check(await inat.evaluate("d => d.open"), "as que a pessoa abre continuam abertas")
            # procurar pelo nome: vale em todas as abas
            await pg.fill("#store-search", "serr")
            await pg.wait_for_timeout(400)
            check(await names(pg) == ["Farmácias Serra"], f"procurar 'serr' acha a Drogaria Serra em outra aba ({await names(pg)})")
            check(all(await pg.locator("#stores-tabs button").evaluate_all("bs => bs.map(b => b.getAttribute('aria-selected') === 'false')")), "procurando, nenhuma aba fica marcada")
            await pg.fill("#store-search", "")
            await pg.wait_for_timeout(300)
            # O Só sem fonte de preço no cartão do Filtros, embaixo do Procurar; fecha pelo título, com o escolhido ao lado
            check(await pg.is_visible("#stores-upper") and (await pg.inner_text("#stores-filters-l")).strip() == "Filtros", "o cartão do Filtros")
            await pg.click("#stores-filters-l")
            check(await pg.is_hidden("#stores-filters-body") and (await pg.inner_text("#stores-filters-val")).strip() == "· Todas"
                  and await pg.get_attribute("#stores-filters-l", "aria-expanded") == "false", "fechado, com o «· Todas»")
            await pg.click("#stores-filters-l")
            check(await pg.is_visible("#only-no-source"), "aberto de novo")
            # Só sem fonte de preço
            await pg.click('#stores-tabs [data-loja-aba="farmacias"]')
            await pg.check("#only-no-source")
            await pg.wait_for_timeout(300)
            check(await names(pg) == ["Droga Raia"], f"só sem fonte: a Drogaria Serra (com site) sai ({await names(pg)})")
            # A Drogaria Serra foi testada e tem fonte, mas a última busca não trouxe preço dela: os preços vêm na próxima
            await pg.uncheck("#only-no-source")
            await pg.wait_for_timeout(300)
            # De onde vem o preço fica dentro do Como foi testado
            ni = await pg.locator("#mp-lojas li", has=pg.locator('input[data-rede="farm-farmacias-serra"]')).first.locator("details[data-fonte]").text_content()
            check("A última busca foi antes deste teste: os preços desta loja vêm na próxima." in ni, f"Drogaria Serra testada: os preços vêm na próxima busca ({ni[:120]})")
            await pg.check("#only-no-source")
            await pg.wait_for_timeout(300)
            await pg.uncheck("#only-no-source")
            await pg.wait_for_timeout(300)
            # desmarcar: vai para Inativas e para a config
            await pg.locator('#mp-lojas input[data-rede="farm-raia"]').uncheck()
            await pg.wait_for_timeout(1000)
            inat = pg.locator("#mp-lojas details.inactive")
            check(await inat.count() == 1 and "Inativas (1)" in await inat.locator(":scope > summary").inner_text(), "Droga Raia em Inativas")
            check("farm-raia" in (app.saved_config().get("lojas") or {}).get("ignorar", []), "gravado em lojas.ignorar")
            await inat.locator(":scope > summary").click()
            await pg.locator('#mp-lojas input[data-rede="farm-raia"]').check()
            await pg.wait_for_timeout(1000)
            check("farm-raia" not in (app.saved_config().get("lojas") or {}).get("ignorar", []), "marcar de novo volta a acompanhar")
            # Os benefícios do clube, guardados, num toque; numa loja com clube ainda sem os benefícios, o botão para a IA procurar
            ben = pg.locator('#mp-lojas details[data-clube-det="farm-farmacias-serra"]')
            check(await ben.count() == 1 and "Benefícios do Clube Serra" in await ben.locator("summary").inner_text(), "os benefícios do Clube Serra")
            # O Benefícios fica sempre nos botões (os benefícios mudam: procura de novo daqui a meses); dentro, só o achado
            mountains = pg.locator("#mp-lojas li.row", has=pg.locator('input[data-rede="farm-farmacias-serra"]')).first
            await open_actions(mountains)
            check(await mountains.locator('.store-buttons [data-clube-ben="farm-farmacias-serra"]').count() == 1 and await ben.locator("[data-clube-ben]").count() == 0,
                  "Drogaria Serra: o Benefícios nos botões também com os benefícios guardados")
            # Na loja sem clube, o Benefícios para procurar de novo (sem o selo que dizia o que ela não tem)
            raia = pg.locator("#mp-lojas li.row", has=pg.locator('input[data-rede="farm-raia"]')).first
            await open_actions(raia)
            check(await raia.locator(".chip", has_text="Sem clube").count() == 0 and await raia.locator('.store-buttons [data-clube-ben="farm-raia"]').count() == 1,
                  "Droga Raia, sem clube: nada escrito, com o Benefícios nas Ações")
            db = await pg.evaluate(FOLDS, "#mp-lojas details")
            check(len(db) >= 1 and all(x[1] for x in db), f"os recolhidos com a seta no fim da linha ({db})")
            check(await raia.locator(".r-l", has_text="Online").count() == 0, "o horário Online (não é horário) não aparece")
            await ben.locator("summary").click()
            bt = (await ben.inner_text()).replace("\xa0", " ")
            check("Desconto de clube Até 40% em remédios marcados." in bt and "Custo: Grátis" in bt and "Como entrar: CPF no caixa" in bt and "farmaciasserra.exemplo" in bt, f"o que o clube dá, com a fonte ({bt[:160]})")
            await pg.click('#stores-tabs [data-loja-aba="mercados"]')
            await pg.wait_for_timeout(300)
            await open_actions(pg.locator("#stores-cats"))
            check(await pg.locator('#mp-lojas [data-clube-ben]').count() >= 1, "loja com clube sem os benefícios: Benefícios do clube")
            # O Mercado Rio (clube de pontos, sem o botão de início) ganha o Sou do clube depois que a IA achou os benefícios
            ang = pg.locator('#mp-lojas [data-clube="merc-mercado-rio"]')
            check(await ang.count() == 1 and "Sou do Clube Mercado Rio" in await ang.get_attribute("aria-label"), "Mercado Rio: Sou do clube, pelos benefícios achados")
            check(await pg.locator('#mp-lojas [data-clube="merc-mercado-sol"]').count() == 0, "Mercado Sol: a tabela diz que o clube só junta pontos, e o botão não aparece")
            check("Sou do Clube Norte" in (await pg.locator('#mp-lojas [data-clube="merc-atacado-norte"]').get_attribute("aria-label") or ""), "Atacado Norte: o nome do clube vem da tabela")
            await pg.click('#stores-tabs [data-loja-aba="farmacias"]')
            await pg.wait_for_timeout(300)
            # clube na linha da loja (Drogaria Serra: Clube Serra)
            club = pg.locator('#mp-lojas [data-clube="farm-farmacias-serra"]')
            check(await club.count() == 1 and (await club.inner_text()).strip() == "Sou do clube" and "Clube Serra" in await club.get_attribute("aria-label"),
                  "clube da Drogaria Serra na linha da loja: Sou do clube, com a caixinha")
            await club.click()
            await pg.wait_for_timeout(1000)
            check(await pg.get_attribute('#mp-lojas [data-clube="farm-farmacias-serra"]', "aria-pressed") == "true", "toque marca que é do clube")
            check("farm-farmacias-serra" in (app.saved_config().get("clubes") or []), "gravado em clubes")
            await pg.locator("#mp-lojas").screenshot(path=SHOTS + "/ecj-farmacias.png")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()
            await all_unmarked(p)


COFFEE = "Café Solar 500 g"
NONE_OF_THEM = "Nenhuma loja online está marcada. Marque as que quiser em Mais › Lojas › Online."


def with_online(*networks):
    """A última busca com o Mercado Solaris e as lojas online dadas; o café custa menos na Amazon."""
    names_on = {"onli-mercado-livre": "Mercado Livre", "onli-amazon": "Amazon"}
    price_values = dict({"merc-solaris": 19.9}, **{r: {"preco": {"onli-amazon": 17.9}.get(r, 18.9), "frete": 0} for r in networks})
    return {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "lista": [{"produto": COFFEE, "precos": price_values}], "categorias": [
        {"id": "mercados", "nome": "Mercados", "singular": "Mercado", "redes": [{"id": "merc-solaris", "nome": "Mercado Solaris"}],
         "lojas": [{"rede": "merc-solaris", "distancia_km": 0.6, "endereco": "Rua A, 1", "fontes": ["Mapa"]}], "cupons": [], "ofertas": []},
        {"id": "online", "nome": "Online", "singular": "Online", "redes": [{"id": r, "nome": names_on[r]} for r in networks],
         "lojas": [{"rede": r, "distancia_km": None, "fontes": ["Site"]} for r in networks], "cupons": [], "ofertas": []}]}


async def online_tab(pg, computer=False):
    await open_more(pg, "lojas", computer)
    await pg.click('#stores-tabs [data-loja-aba="online"]')
    await waits(pg, "() => document.querySelector('#stores-tabs [data-loja-aba=\"online\"]').getAttribute('aria-selected') === 'true'")
    return (await pg.locator("#mp-lojas .group > :not(h3)").first.inner_text()).strip()


async def all_unmarked(p):
    """Com todas as lojas online desmarcadas, a busca seguia no Mercado Livre e na Amazon, e a tela não dizia por que não havia preço online."""
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "online"], "lista": [{"produto": COFFEE}], "online": {"marketplaces": ["mercadolivre", "amazon"], "mercados_entrega": False},
           "usar_ia": False}
    marked_list = lambda c: c["online"]["marketplaces"]  # noqa: E731

    def before(S):
        S.write_json(S.OFFERS, with_online("onli-mercado-livre", "onli-amazon"))
        S.write_secrets({"serpapi": {"key": "chave-serp", "shopping": False}})  # o Google Shopping também traz as lojas do bairro

    with App(cfg, fetch=False, before=before, prepare=lambda l: l.route_list.update({"/serpapi": lambda p_: {}}), service_list=True) as app:
        b, pg = await page(p, open_items=True)
        await pg.goto(app.url)
        await waits(pg, "() => /17,90/.test(document.querySelector('#wish').textContent)")
        await online_tab(pg)
        for network in ("onli-amazon", "onli-mercado-livre"):
            await pg.locator(f'#mp-lojas input[data-rede="{network}"]').uncheck()
        check(await was_saved(app, lambda c: marked_list(c) == []), f"desmarcadas as duas: nenhuma na busca ({marked_list(app.saved_config())})")
        await pg.reload()
        t = await online_tab(pg)
        check(t == "Nenhuma loja online está marcada. Abra Inativas e marque as que quiser.", f"recarregada a página, continuam desmarcadas, e as Lojas dizem o caminho ({t})")
        check(await pg.locator("#mp-lojas .inactive input:checked").count() == 0 and await pg.locator('#mp-lojas .inactive input[data-rede="onli-amazon"]').count() == 1, "as duas nas Inativas")
        await shot(pg, "lojas-online-nenhuma-390")
        await pg.click('.tabbar [data-view="ofertas"]')
        await pg.click('#cats [data-cat="online"]')
        check(await pg.inner_text("#deals .empty") == NONE_OF_THEM, f"nas Ofertas, o motivo e o caminho ({await pg.inner_text('#deals')})")
        await shot(pg, "ofertas-online-nenhuma-390")

        # a busca de tudo e a de um item: só nas lojas do bairro, e o Procurado em diz por que não há online
        await pg.click('.tabbar [data-view="lista"]')
        check("17,90" not in await pg.inner_text("#wish") and "19,90" in await pg.inner_text("#wish"), "sem os preços das lojas desmarcadas")
        await pg.click("#fetch")
        await waits(pg, "() => document.getElementById('toast').textContent === 'Ofertas atualizadas'", 60000)
        await pg.locator("#wish [data-buscapreco]").first.click()
        await waits(pg, "() => /nenhuma loja online marcada/.test(document.querySelector('#wish').textContent)", 60000)
        t = await pg.locator("#wish .i-searched").first.text_content()
        check(t.endswith(" · nenhuma loja online marcada (Mais › Lojas)"), f"o Procurado em ({t})")
        check(app.stores.requests_of("/giassi") and not app.stores.requests_of("/serpapi"), f"as do bairro, e nenhuma pergunta às lojas online ({app.stores.requests_of('/serpapi')})")

        # só o Online ligado e nada marcado: a busca diz o que falta, no item e no alto
        app.S.write_config(dict(app.S.load_config(), categorias=["online"]))
        await pg.reload()
        await waits(pg, "() => !document.getElementById('fetch').disabled")
        await pg.locator("#wish [data-buscapreco]").first.click()
        await waits(pg, "() => !!document.querySelector('#wish .i-error')", 20000)
        check(await pg.inner_text("#wish .i-error") == NONE_OF_THEM, f"no item, o motivo e o caminho ({await pg.inner_text('#wish .i-error')})")
        await pg.click("#fetch")
        await waits(pg, "() => document.getElementById('search-msg').classList.contains('err')", 20000)
        check(await pg.inner_text("#search-msg .ra-t") == NONE_OF_THEM and app.stores.requests_of("/serpapi") == [], f"só com o Online, a busca diz o que falta ({await pg.inner_text('#search-msg')})")
        await shot(pg, "buscar-online-nenhuma-390")
        check(await pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), "o aviso não passa da tela")

        # marcada de novo depois de uma busca sem ela, a Amazon volta com os preços (ficava escondida)
        app.S.write_config(dict(app.S.load_config(), categorias=["mercados", "online"]))
        app.S.write_json(app.S.OFFERS, with_online())
        await pg.reload()
        await online_tab(pg)
        await pg.locator("#mp-lojas .inactive > summary").click()
        check(await pg.locator("#search-msg").is_visible(), "o erro da última busca no alto")
        await pg.check('#mp-lojas input[data-mkt="amazon"]')
        check(await pg.locator("#search-msg").is_hidden(), "marcada uma loja, o «Nenhuma loja online está marcada» sai")
        check(await was_saved(app, lambda c: marked_list(c) == ["amazon"] and c["lojas"]["ignorar"] == ["onli-mercado-livre"]), f"a Amazon volta à busca e sai das escondidas ({app.saved_config()['lojas']})")
        app.S.write_json(app.S.OFFERS, with_online("onli-amazon"))
        await pg.reload()
        await waits(pg, "() => /17,90/.test(document.querySelector('#wish').textContent)")
        check("Amazon" in await pg.inner_text("#wish") and await pg.locator("#search-msg").is_hidden() and await pg.locator("#wish .i-error").count() == 0, "a Amazon de volta ao item, com o preço, e sem o erro velho")
        check(not pg.errors, f"sem erros na página {pg.errors}")
        await b.close()

        app.S.write_config(dict(app.S.load_config(), online={"marketplaces": [], "mercados_entrega": False}, lojas={}))
        for width in (320, 1280):
            b, pg = await page(p, width, 844, dark_tone=False, tap=width < 1000)
            await pg.goto(app.url)
            await waits(pg, "() => document.querySelectorAll('#wish li.item').length === 1")
            t = await online_tab(pg, width >= 1000)
            check(t.endswith("Abra Inativas e marque as que quiser.") and await pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"[{width}] as Lojas ({t})")
            await shot(pg, f"lojas-online-nenhuma-{width}")
            await b.close()


asyncio.run(main())
summary()
