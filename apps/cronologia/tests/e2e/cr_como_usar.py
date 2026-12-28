# CronologIA: a Conversa responde com o que o manual diz e o Abrir leva à tela certa, no celular (390 e 320 px) e no computador; todo caminho escrito
# no manual existe na tela, com tudo ligado.
import os, sys, json, asyncio, subprocess
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import REPO, Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

HA_TELAS = {"Pessoas", "Aplicativo complementar", "Dispositivos e serviços", "Sistema", "Assistentes de voz", "Áreas, etiquetas e zonas", "Aplicativos", "Tags"}
LIGADO = {f"{k}_on": True for k in ("resolvia", "gerencia", "odisseia", "sono", "correria", "memoria", "tempo", "sair", "mandar", "contagem", "folhas", "mala", "preparar", "carros", "sensors")}
MANUAL = json.loads(subprocess.run(["node", "--input-type=module", "-e", "const { Manual } = await import(process.argv[1]); console.log(JSON.stringify(new Manual('CronologIA').conhecidos()))", Path(f"{REPO}/rootfs/app/shared/manual.js").as_uri()], capture_output=True, text=True, encoding="utf-8").stdout)
st = Stack("crcousar", data={"app": {**LIGADO, "horario_livre": True, "score": {"enabled": True, "participants": ["Ana", "Beto"]}, "vacinas": {"on": True}, "documentos": {"on": True}, "people": {"Ana": {}, "Beto": {}}}})
ABRE = """async (e, n) => { const s = window.abreCaminho.sabe(n, e._mapaTelas()); if (!s) return "sem tela"; const el = await window.abreCaminho.ir(n, { ...e._mapaTelas(), espera: 500 });
  const d = (t) => t.normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").toLowerCase(); return !s.resto.length || (el && d(el.textContent).includes(d(n[n.length - 1]))) ? "" : "não achei " + n[n.length - 1]; }"""


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for nome, w, h, tema in (("cel", 390, 844, "dark"), ("estreito", 320, 700, "light"), ("pc", 1280, 860, "light")):
            ctx = await b.new_context(viewport={"width": w, "height": h}, color_scheme=tema, has_touch=w < 1000, is_mobile=w < 1000)
            pg = await ctx.new_page(); pg.set_default_timeout(8000)
            errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto(URL); await pg.wait_for_timeout(2200)
            a = pg.locator("cronologia-app"); chat = a.locator(".sheet .chat")
            async def pergunta(t):
                n = await chat.locator(".chat-msg.ia .chat-bubble:not(.typing)").count()
                await chat.locator("textarea").click(); await chat.locator("textarea").fill(t)
                await chat.locator(".chat-send").click()
                async def veio(): return await chat.locator(".chat-msg.ia .chat-bubble:not(.typing)").count() > n
                await wait_for(veio, f"{nome}: a resposta de «{t}»")
            await a.evaluate("(e) => e._openChat()"); await pg.wait_for_timeout(500)
            await pergunta("Como faço para achar um horário livre?")
            txt = await chat.locator(".chat-msg.ia .chat-bubble").last.inner_text()
            check(txt == "Ligue em Mais › Configurações › Opções › Adicionar.", f"{nome}: a resposta sai do manual, com o caminho ({txt})")
            linha = chat.locator(".chat-act")
            check(await linha.count() == 1 and (await linha.inner_text()).split("\n") == ["Adicionar", "Mais › Configurações › Opções", "Abrir"], f"{nome}: a tela com o Abrir ({await linha.all_inner_texts()})")
            m = await linha.evaluate("(x) => { const s = x.closest('.chat').getBoundingClientRect(), r = x.getBoundingClientRect(), b = x.querySelector('button').getBoundingClientRect(); return r.left >= s.left - 1 && r.right <= s.right + 1 && b.right <= r.right; }")
            check(m, f"{nome}: nada passa da largura")
            check(await chat.locator(".chat-all").count() == 0, f"{nome}: o Abrir não entra no Fazer todas")
            await pg.screenshot(path=f"{SP}/shots/crcu-resposta-{nome}.png")
            await linha.locator("button").click(); await pg.wait_for_timeout(1200)
            alvo = await a.evaluate("(e) => { const c = [...e.renderRoot.querySelectorAll('*')].filter((x) => x.childElementCount < 7 && x.textContent.trim() === 'Adicionar' && x.getClientRects().length && x.closest('.panel')).pop(); const r = c && c.getBoundingClientRect(); const d = c && c.closest('[aria-expanded]'); return { path: e._path, chat: !!e.renderRoot.querySelector('.sheet .chat'), aberto: d ? d.getAttribute('aria-expanded') : '', vista: !!r && r.top >= 0 && r.top < innerHeight }; }")
            check(alvo["path"] == "/config/opcoes" and not alvo["chat"] and alvo["aberto"] != "false" and alvo["vista"], f"{nome}: o Abrir leva ao cartão, aberto e à vista ({alvo})")
            await pg.screenshot(path=f"{SP}/shots/crcu-abriu-{nome}.png")
            onde = await a.evaluate("async (e) => { const el = await window.abreCaminho.ir(['Mais', 'Configurações', 'Opções', 'Adicionar'], e._mapaTelas()); return !!el && !!el.closest('.panel'); }")
            check(onde, f"{nome}: o contorno fica no cartão, não no botão Adicionar do alto")
            if nome == "cel":
                await a.evaluate("(e) => e._openChat()"); await pg.wait_for_timeout(500)
                await pergunta("O que tenho amanhã?")
                check(await chat.locator(".chat-act").count() == 1, "a pergunta dos dados fica sem o Abrir")
                await a.evaluate("(e) => e._closeSheet()"); await pg.wait_for_timeout(400)
                # todo caminho que o manual escreve existe na tela (o Atalho no celular só aparece dentro do Home Assistant)
                ruins = []
                for nomes in MANUAL:
                    r = await a.evaluate(ABRE, nomes)
                    if r and nomes[-1] != "Atalho no celular" and not (r == "sem tela" and nomes[2:3] and nomes[2] in HA_TELAS): ruins.append(f"{' › '.join(nomes[1:])}: {r}")
                check(not ruins, f"os caminhos do manual existem na tela ({ruins})")
                # o CorrerIA manda abrir pelo endereço /ir/…
                # numa página dentro do Home Assistant: a de volta é outra janela, e só ela manda o endereço
                ha = await ctx.new_page(); await ha.add_init_script("window.parent = new MessageChannel().port1")
                await ha.goto(pg.url); await ha.wait_for_timeout(1800)
                await ha.evaluate("() => window.dispatchEvent(new MessageEvent('message', { data: { type: 'home-assistant/properties', route: { path: '/ir/Mais/' + encodeURIComponent('Família') } }, source: window.parent }))"); await ha.wait_for_timeout(1200)
                check(await ha.locator("cronologia-app").evaluate("(e) => e._path") == "/mais/avisos", "o endereço /ir/Mais/Família abre a Família"); await ha.close()
            check(not errs, f"{nome}: sem erro na página {errs[:2]}")
            await ctx.close()
        await b.close()


try:
    asyncio.run(main())
finally:
    st.stop()
summary()
