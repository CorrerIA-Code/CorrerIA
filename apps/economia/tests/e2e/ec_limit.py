# EconomIA: Opções › Lista de compras › Limite do mercado, com a categoria do GerencIA; no Roteiro, embaixo do total, quanto sobra do limite e se a
# compra cabe; quando passa, o Deixar para depois, a começar pelo que ainda dura mais, com a conta na hora, o Tirar da lista e o Desfazer. O GerencIA
# é de mentira; casa inventada.
import asyncio
import json
from datetime import datetime, timedelta, timezone

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, abrir_mais, categoria, check, espera, pagina, resumo, salvo

HOJE = (datetime.now(timezone.utc) - timedelta(hours=3)).date()
D = lambda n: (HOJE + timedelta(days=n)).isoformat()  # noqa: E731
OFERTAS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    categoria("mercados", [("merc-solaris", "Mercado Solaris", 0.8)]), categoria("farmacias", [("farm-aurora", "Farmácia Aurora", 1.2)])],
    "lista": [{"produto": "Café Lume 500 g", "precos": {"merc-solaris": 60}}, {"produto": "Arroz 5 kg", "precos": {"merc-solaris": 30}},
              {"produto": "Queijo", "precos": {"merc-solaris": 45}}, {"produto": "Vitamina C", "precos": {"farm-aurora": 25}}]}
LISTA = [{"produto": "Café Lume 500 g", "compras": [D(-32), D(-2)]}, {"produto": "Arroz 5 kg", "compras": [D(-40), D(-20)]}, {"produto": "Queijo"}, {"produto": "Vitamina C"}, {"produto": "Abacaxi"}]
FORA = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"


def limpo(t):
    return " ".join((t or "").replace("\xa0", " ").split())


async def main():
    with App({"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias"], "roteiro": {"paradas": 2}, "lista": LISTA}, buscar=False, antes=lambda S: S.gravar_json(S.OFERTAS, OFERTAS)) as app:
        ate = D(9)
        gasto = {"v": 700}

        async def limite(r):
            cfg = app.config_salva().get("repor") or {}
            cs = [{"nome": "Mercado", "gasto": gasto["v"], "limite": 800}, {"nome": "Restaurante", "gasto": 10, "limite": 900}]
            x = next((c for c in cs if c["nome"] == cfg.get("limite_cat")), cs[0])
            await r.fulfill(status=200, content_type="application/json", body=json.dumps({"tem": True, "ligado": True, "aviso": "", "ate": ate, "categorias": [c["nome"] for c in cs], **x}))
        async with async_playwright() as p:
            for w in (390, 320, 1280):
                app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], "lista": LISTA, "historico": [], "repor": {}})
                gasto["v"] = 700
                b, pg = await pagina(p, w, 900 if w > 1000 else 844, toque=w < 1000, escuro=w == 320)
                await pg.route("**/api/limite", limite)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                aba = '.tabbar [data-view="roteiro"]' if w < 1000 else '#lado [data-lado="roteiro"]'
                await pg.click(aba)
                check(await pg.locator("#rotLimite").count() == 0, f"{w} px: desligado, o Roteiro não fala do limite")
                # ---- a chave, em Opções › Lista de compras
                await abrir_mais(pg, "opcoes", w > 1000)
                sec = pg.locator("#opListaSec")
                await sec.scroll_into_view_if_needed()
                check(not await pg.is_checked("#opLimite") and limpo(await pg.text_content("#opLimiteSt")) == "O Roteiro diz se a compra cabe no Limite por mês do GerencIA."
                      and not await pg.locator("#opLimiteG").is_visible(), f"{w} px: o Limite do mercado vem desligado, sem a categoria")
                await pg.click("#opLimite")
                await espera(pg, "() => !document.getElementById('opLimiteG').hidden")
                ops = [(limpo(await x.text_content()), await x.get_attribute("aria-pressed")) for x in await pg.locator("#opLimiteCat .pick").all()]
                check(ops == [("Mercado", "true"), ("Restaurante", "false")] and limpo(await pg.text_content("#opLimiteSt")) == "Mercado: R$ 700,00 de R$ 800,00 neste mês.",
                      f"{w} px: ligado, a categoria do mercado já vem marcada ({ops})")
                await sec.screenshot(path=f"{SHOTS}/ec-limite-opcoes-{w}.png")
                await pg.click("#opLimiteCat >> text=Restaurante")
                await espera(pg, "() => document.getElementById('opLimiteSt').textContent.startsWith('Restaurante')")
                check(app.config_salva()["repor"]["limite_cat"] == "Restaurante", f"{w} px: a categoria escolhida fica guardada")
                # ---- cabe
                await pg.click(aba)
                await espera(pg, "() => document.getElementById('rotLimite')")
                fim = f"{ate[8:]}/{ate[5:7]}"
                check(limpo(await pg.text_content("#rotLimite")) == f"Restaurante: sobram R$ 890,00 do limite até {fim}. No mercado, esta lista dá R$ 135,00 e cabe. 1 item sem preço fica fora da conta.",
                      f"{w} px: cabe, sem a farmácia na conta ({limpo(await pg.text_content('#rotLimite'))})")
                await pg.locator("#roteiro").screenshot(path=f"{SHOTS}/ec-limite-cabe-{w}.png")
                # ---- passa
                await abrir_mais(pg, "opcoes", w > 1000)
                await pg.click("#opLimiteCat >> text=Mercado")
                await espera(pg, "() => document.getElementById('opLimiteSt').textContent.startsWith('Mercado')")
                await pg.click(aba)
                await espera(pg, "() => document.getElementById('rotDepois')")
                t = limpo(await pg.text_content("#rotLimite"))
                check(t == f"Passa R$ 35,00 do limite do mêsMercado: sobram R$ 100,00 até {fim}. No mercado, esta lista dá R$ 135,00. 1 item sem preço fica fora da conta.Deixar para depois", f"{w} px: passa ({t})")
                await pg.locator("#roteiro").screenshot(path=f"{SHOTS}/ec-limite-passa-{w}.png")
                check(await pg.evaluate(FORA) <= 0, f"{w} px: nada passa da largura")
                await pg.click("#rotDepois")
                await pg.wait_for_selector("#cpLista .cp-l")
                its = [limpo(await x.inner_text()) for x in await pg.locator("#cpLista .cp-l").all()]
                check(its == ["Café Lume 500 g Dura mais 28 dias R$ 60,00", "Queijo R$ 45,00", "Arroz 5 kg Já acabou R$ 30,00"], f"{w} px: o que ainda dura mais vem primeiro ({its})")
                check(limpo(await pg.inner_text("#cpTot")) == "R$ 135,00 Passa R$ 35,00" and await pg.is_disabled("#depFim"), f"{w} px: nada marcado")
                await pg.click("#cpLista .cp-l >> nth=0")
                check(limpo(await pg.inner_text("#cpTot")) == "R$ 75,00 Cabe no limite", f"{w} px: a conta muda na hora ({limpo(await pg.inner_text('#cpTot'))})")
                await pg.wait_for_timeout(200)
                await pg.screenshot(path=f"{SHOTS}/ec-limite-depois-{w}.png")
                await pg.click("#cpLista .cp-l >> nth=0")
                check(await pg.is_disabled("#depFim"), f"{w} px: o toque de novo desmarca")
                await pg.click("#cpLista .cp-l >> nth=0")
                await pg.click("#depFim")
                await espera(pg, "() => document.getElementById('janela').hidden && document.querySelector('#rotLimite.rot-cabe')")
                check(limpo(await pg.text_content("#toast .toast-m")) == "1 item saiu da lista" and await salvo(app, lambda c: len(c["lista"]) == 4), f"{w} px: o café saiu, e agora cabe")
                await pg.click("#selDesfazer")
                await espera(pg, "() => document.getElementById('rotDepois')")
                await pg.wait_for_timeout(700)
                volta = [i["produto"] for i in app.config_salva()["lista"]]
                check(sorted(volta) == sorted(i["produto"] for i in LISTA), f"{w} px: o Desfazer volta ({volta})")
                # ---- o limite já passou
                for v, titulo, frase in ((850, "O limite do mês já passou", "Mercado: R$ 50,00 acima"), (800, "O limite do mês já acabou", "Mercado: nada sobra")):
                    gasto["v"] = v
                    await pg.reload()
                    await espera(pg, f"() => (document.getElementById('rotLimite') || document.body).textContent.includes({json.dumps(titulo)})")
                    t = limpo(await pg.text_content("#rotLimite"))
                    check(t.startswith(titulo) and frase + f" até {fim}. No mercado, esta lista dá R$ 135,00." in t, f"{w} px: {titulo} ({t})")
                check(not pg.erros, f"{w} px: sem erro de JavaScript ({pg.erros})")
                await b.close()
    resumo()


asyncio.run(main())
