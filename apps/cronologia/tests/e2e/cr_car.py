# CronologIA: o carro pelos quilômetros, com o navegador, no celular (390 e 320 px) e no computador: a chave, o carro novo, a manutenção que vence
# pelo que vier primeiro, a leitura que muda o dia, o Feito que pergunta o painel e o Agora. Tudo inventado.
import os, sys, json, asyncio, datetime
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

hoje = datetime.date.today()
dia = lambda n: (hoje + datetime.timedelta(days=n)).isoformat()
CAL = "calendar.casa"
# o carro da Ana, com 2.000 km por mês e a última leitura de 40 dias atrás; o Solaris, sem leitura
CARROS = [{"id": "ana", "nome": "Carro da Ana", "sensor": "", "por_mes": 1000, "leituras": [{"em": dia(-100), "km": 40000}, {"em": dia(-40), "km": 44000}]}]
st = Stack("crcarro", data={"app": {"people": {"Ana": {}}}, "carros": CARROS}, fake_env={"FAKE_CARRO": "1"})
LARGA = "() => document.documentElement.scrollWidth > innerWidth + 1"
nota = lambda ultima, feita: f"#manutencao\nA cada: 1 ano\nAvisar: 7 dias antes\nFeito em: {"/".join(reversed(ultima.split("-")))}\nQuilômetros: 10.000 km\nCarro: Carro da Ana\nFeita com: {feita} km"
evs = lambda nome: st.events(CAL, dia(-30), dia(800), nome)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        errs = []
        for n, (w, h, tema) in enumerate(((390, 844, "light"), (320, 640, "dark"), (1280, 900, "light"))):
            ctx = await b.new_context(viewport={"width": w, "height": h}, timezone_id="America/Sao_Paulo", locale="pt-BR", device_scale_factor=2 if w < 1000 else 1, color_scheme=tema, has_touch=w < 1000)
            ctx.set_default_timeout(8000)
            A = await ctx.new_page(); A.on("pageerror", lambda e: errs.append(str(e)))
            await A.goto(URL); await A.wait_for_timeout(1500)
            a = A.locator("cronologia-app"); janela = a.locator(".sheet"); aviso = a.locator(".toast")
            async def foto(nome, loc=None):
                if loc: await loc.scroll_into_view_if_needed()
                await A.wait_for_timeout(350); await A.screenshot(path=f"{SP}/shots/crcarro-{nome}-{w}.png")
                check(not await A.evaluate(LARGA), f"{w} px: {nome} não passa da largura")
            async def txt(loc): return " ".join((await loc.inner_text()).split())
            if n == 0:
                await a.evaluate("(e) => e._go('/config/opcoes')"); await A.wait_for_timeout(700)
                sw = a.locator("input[aria-label='Carro pelos quilômetros']")
                check(not await sw.is_checked(), "desligado de início")
                await foto("opcoes", sw); await sw.locator("xpath=..").click()
                await wait_for(lambda: st.stored()["app"].get("carros_on") is True, "ligado")
                st.create(CAL, {"summary": "Troca de óleo", "dtstart": dia(265), "dtend": dia(266), "description": nota(dia(-100), "40.000")})
            # Mais › Família › Carros e a janela do carro
            await a.evaluate("(e) => e._go('/mais/avisos')"); await A.wait_for_timeout(700)
            linha = a.locator("#carros .person-row", has_text="Carro da Ana"); await linha.wait_for()
            await foto("familia", a.locator("#carros"))
            await linha.click(); await janela.wait_for(); await A.wait_for_timeout(300)
            t = await txt(janela)
            check("Troca de óleo" in t and "km por mês" in t, f"{w} px: o ritmo e a manutenção do carro ({t[:200]})")
            await foto("carro")
            if n == 0:
                campo = janela.locator("#carro-km")
                await campo.fill("100"); await janela.get_by_role("button", name="Anotar").click(); await A.wait_for_timeout(300)
                check("o painel marcava" in await txt(aviso), "o número menor que o de antes é recusado, dizendo o de antes")
                await foto("recusa")
                await campo.fill("49.500"); await janela.get_by_role("button", name="Anotar").click()
                await wait_for(lambda: len(st.stored()["carros"][0]["leituras"]) == 3, "a leitura guardada")
                await A.wait_for_timeout(900)
                e = evs("Troca de óleo")[0]
                check(e["start"][:10] < dia(20), f"com 49.500 km, a troca vem para os próximos dias ({e['start']})")
                await foto("anotado", janela.locator("[data-leitura]").last)
                check("Troca de óleo" in await txt(aviso), f"o aviso diz a manutenção que mudou ({await txt(aviso)})")
            await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(500)
            # o carro novo, com o Outro e o sensor do Home Assistant
            await a.locator("#carros .add-line").click(); await janela.locator("#carro-nome").wait_for(); await A.wait_for_timeout(500)
            await janela.locator("#carro-nome").fill(f"Solaris {w}")
            await janela.get_by_role("radio", name="Outro").click(); await A.wait_for_timeout(200)
            await foto("novo"); await foto("novo-fim", janela.locator(".sheet-actions"))
            if n == 0:
                await janela.get_by_role("button", name="Salvar").click(); await A.wait_for_timeout(300)
                check("Escreva os quilômetros do painel" in await txt(aviso), "sem os quilômetros não salva")
                await janela.get_by_role("radio", name="Odometer").click(); await A.wait_for_timeout(200)
                check(await janela.locator("#carro-novo-km").count() == 0, "ligado ao Home Assistant, não pede o número")
                await janela.get_by_role("button", name="Salvar").click()
                await wait_for(lambda: any(c["leituras"] and c["leituras"][0]["km"] == 18250 for c in st.stored()["carros"]), "o carro lê o painel sozinho")
                await A.wait_for_timeout(500)
            else: await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(500)
            # a manutenção nova: o Quilômetros, o carro e o dia que vem primeiro
            await a.evaluate("(e) => e._openKindForm({ kind: 'manutencao' })"); await janela.wait_for(); await A.wait_for_timeout(400)
            grupo = janela.get_by_role("radiogroup", name="Quilômetros")
            await foto("form", grupo)
            await grupo.get_by_role("radio", name="10.000").click(); await A.wait_for_timeout(200)
            await janela.get_by_role("radiogroup", name="Carro").get_by_role("radio", name="Carro da Ana").click(); await A.wait_for_timeout(300)
            await foto("form-km", janela.locator("#kf-kmfeita"))
            check("pelos quilômetros" in await txt(janela), f"{w} px: diz que vence pelos quilômetros")
            await grupo.get_by_role("radio", name="Outro").click(); await A.wait_for_timeout(300)
            await foto("form-outro", grupo)
            await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(500)
            # o Agora: a manutenção perto, com os quilômetros; e a leitura velha pede outra
            await a.evaluate("(e) => e._go('/agora')"); await A.wait_for_timeout(700)
            cartao = a.locator(".maint", has_text="Troca de óleo").first; await cartao.wait_for()
            check("faltam" in await txt(cartao), f"{w} px: quantos quilômetros faltam ({await txt(cartao)})")
            await foto("agora", cartao)
            await cartao.locator(".maint-main").click(); await janela.wait_for(); await A.wait_for_timeout(500)
            check("Última leitura do painel" in await txt(janela), f"{w} px: a ficha diz de quando é a leitura")
            await foto("ficha", janela.locator(".fact", has_text="Última leitura"))
            await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(500)
            if w == 1280:
                await cartao.get_by_role("button", name="Feito").click(); await janela.locator("#kmfeito-km").wait_for(); await foto("feito")
                await janela.locator("#kmfeito-km").fill("49.900"); await janela.get_by_role("button", name="Feito").click()
                await wait_for(lambda: "Feita com: 49.900 km" in evs("Troca de óleo")[0].get("description", ""), "o Feito guarda os quilômetros")
                e = evs("Troca de óleo")[0]
                check(dia(60) < e["start"][:10] < dia(330), f"a próxima vem pelos quilômetros, antes de um ano ({e['start']})")
                await a.get_by_role("button", name="Desfazer").click()
                await wait_for(lambda: "Feita com: 40.000 km" in evs("Troca de óleo")[0].get("description", ""), "o Desfazer devolve")
                pub = json.loads(Path(f"{st.dir}/share/cronologia/integracao.json").read_text())
                check(any(c["nome"] == "Carro da Ana" and c["km"] == 49900 for c in pub.get("carros", [])), "o InventarIA lê os quilômetros do carro")
            elif w == 390:
                await cartao.get_by_role("button", name="Feito").click(); await janela.locator("#kmfeito-km").wait_for(); await foto("feito")
                await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(400)
                await a.evaluate("(e) => { const ix = e._home; e._home = { ...ix, carros: ix.carros.map((c) => ({ ...c, pede: true, em: '2026-10-01' })) }; }"); await A.wait_for_timeout(300)
                pede = a.locator(".maint", has_text="Quantos quilômetros tem").first
                check(await pede.count() == 1, "a leitura velha pede outra no Agora"); await foto("pede", pede)
            await ctx.close()
        check(not errs, f"sem erro na página ({errs})")
        await b.close()

try:
    asyncio.run(main())
finally:
    st.stop()
summary()
