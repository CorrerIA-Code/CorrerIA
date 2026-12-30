# EconomIA 1.119.0: o Claude e o Gemini do CorrerIA nas caixas das IAs (Mais › Configurações › Integrações › IA). Com
# «Usar com o CorrerIA» ligado e o share/correria/central.json, Para conversar e Para ler fotos e PDFs mostram os dois (a de
# pesquisar não, e vazia ela vira a padrão do Home Assistant); a escolhida cabe na caixa fechada a 390 px; a Conversa vai
# pelo CorrerIA e o Uso da IA mostra «Claude pelo CorrerIA», o custo e onde ver o consumo. O arquivo some, Verificar de
# novo: a caixa fica só com o nome (cabe a 390 px) e o porquê vai no alto do cartão. Desligar a opção tira os dois.
import asyncio
import json
import os

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, FakeHA, open_more, check, waits, page, summary

USAGE = {"entrada": 1200, "saida": 300, "custo_usd": 0.0042}
LEFT = "O Claude pelo CorrerIA não está mais disponível. Ligue em Mais › Configurações › Integrações › CorrerIA e confira as Chaves para os módulos no CorrerIA."
REQUESTS = []
EXTRA = {}  # O que mais vem no uso (o precos_de do CorrerIA 1.141.0)


def prepares(stores):
    def generate(p):
        body = p.json()
        REQUESTS.append((p.header_map.get("X-App"), body))
        return {"data": json.dumps({"resposta": "Oi, Ana. A lista está em dia.", "acoes": []}), "ia": body["ia"], "modelo": "modelo-x", "uso": dict(USAGE, **EXTRA)}
    stores.route_list["/api/central/gerar"] = generate


def central(app):
    file = os.path.join(app.folder, "correria", "central.json")
    os.makedirs(os.path.dirname(file), exist_ok=True)
    with open(file, "w", encoding="utf-8") as f:
        json.dump({"versao": 1, "url": app.stores.base, "gerar": {"rota": "/api/central/gerar"},
                   "ia": [{"id": "correria.claude", "nome": "Claude (pelo CorrerIA)", "modelo": "modelo-claude"},
                          {"id": "correria.gemini", "nome": "Gemini (pelo CorrerIA)", "modelo": "modelo-gemini"}]}, f)
    return file


def chat(app, text):
    import urllib.error
    try:
        return app.api("POST", "api/chat", {"mensagens": [{"de": "eu", "texto": text}], "tela": "lista"})
    except urllib.error.HTTPError as e:
        return json.loads(e.read() or b"null")


async def options(pg, sel):
    return [t.strip() for t in await pg.locator(f"#{sel} option").all_inner_texts()]


FITS = """(id) => {  // o texto da escolhida cabe na caixa fechada (a largura dela menos os recuos, onde fica a seta)
  const s = document.getElementById(id), cs = getComputedStyle(s), cx = document.createElement('canvas').getContext('2d');
  cx.font = cs.fontWeight + ' ' + cs.fontSize + ' ' + cs.fontFamily;
  const txt = s.options[s.selectedIndex].text, livre = s.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
  return {txt, texto: Math.ceil(cx.measureText(txt).width), livre: Math.floor(livre), largura: innerWidth};
}"""


async def fits(pg, sel, txt):
    m = await pg.evaluate(FITS, sel)
    check(m["txt"] == txt and m["largura"] == 390 and m["texto"] <= m["livre"],
          f"«{txt}» cabe na caixa fechada a 390 px ({m['texto']} px de texto em {m['livre']} px; {m['txt']!r})")


async def main():
    ha = FakeHA()
    ha.task_ai("ai_task.da_casa", "IA da casa")
    cfg = {"cep": CEP, "categorias": ["mercados"], "lista": [{"produto": "Café Pilão 500 g"}]}
    with App(cfg, fetch=False, prepare=prepares, ha=ha) as app:
        file = central(app)
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await open_more(pg, "integracoes")
            await waits(pg, "() => document.querySelectorAll('#ai-conversation option').length > 1")
            check(await options(pg, "ai-conversation") == ["Padrão do Home Assistant", "IA da casa"], "sem a opção CorrerIA, só as do Home Assistant")
            await pg.click("#correria")
            await waits(pg, "() => [...document.querySelectorAll('#ai-conversation option')].some(o => o.value === 'correria.claude')")
            conv, photos, search = await options(pg, "ai-conversation"), await options(pg, "ai-photos"), await options(pg, "ai-search")
            check(conv == ["Padrão do Home Assistant", "IA da casa", "Claude pelo CorrerIA", "Gemini pelo CorrerIA"], f"ligar a opção: os dois em Para conversar ({conv})")
            check(photos == ["Igual à de conversar", "IA da casa", "Claude pelo CorrerIA", "Gemini pelo CorrerIA"], f"e em Para ler fotos e PDFs ({photos})")
            check(not any("CorrerIA" in t for t in search), f"a de pesquisar não (por lá a IA não busca na web) ({search})")
            vals = await pg.evaluate("[...document.querySelectorAll('#ai-conversation option')].map(o => o.value)")
            check(vals[2:] == ["correria.claude", "correria.gemini"], f"o valor é o id ({vals})")
            await pg.select_option("#ai-conversation", "correria.claude")
            for _ in range(30):
                if (app.saved_config().get("ia") or {}).get("conversa") == "correria.claude":
                    break
                await pg.wait_for_timeout(100)
            check(app.saved_config()["ia"]["conversa"] == "correria.claude", "a escolha fica gravada")
            await fits(pg, "ai-conversation", "Claude pelo CorrerIA")
            check((await options(pg, "ai-search"))[0] == "Padrão do Home Assistant", "a de pesquisar vazia diz que é a padrão do Home Assistant")
            check(await pg.text_content("#ai-photos-st") == "Usando o Claude pelo CorrerIA.", "a de fotos vazia: a de conversar")
            check(await pg.locator("#ai-reason").is_hidden(), "nada de aviso enquanto está disponível")
            await pg.locator('#v-mais section[aria-labelledby="h-ia"]').screenshot(path=SHOTS + "/ecce-caixas.png")
            # a Conversa pelo CorrerIA e o Uso da IA
            r = chat(app, "oi")
            check(r.get("resposta") == "Oi, Ana. A lista está em dia.", f"a Conversa responde pelo CorrerIA ({r})")
            check(REQUESTS and REQUESTS[-1][0] == "economia" and REQUESTS[-1][1]["ia"] == "correria.claude", "o pedido vai à central com o id do app")
            check(not ha.ai_calls, "nada pela tarefa de IA do Home Assistant")
            await pg.reload()
            await pg.wait_for_timeout(1000)
            await open_more(pg, "integracoes")
            await waits(pg, "() => /Claude pelo CorrerIA/.test(document.getElementById('usage-last').textContent)")
            row = await pg.text_content("#usage-last li")
            check("Claude pelo CorrerIA" in row and "US$\u00a00,0042" in row and "≈ 2 mil tokens" in row, f"a chamada: o nome, os tokens e o custo ({row})")
            notes_list = await pg.evaluate("[...document.querySelectorAll('#usage-prov .usage-remark')].map((p) => p.textContent.trim())")
            # Sem a nota embaixo do custo, só a de onde ver o consumo
            check(notes_list == ["Claude, Gemini e ChatGPT pelo CorrerIA: o consumo e o custo ficam no Uso da IA do CorrerIA; o limite de cada módulo, em Chaves para os módulos."],
                  f"1.134.1: só a nota de onde ver o consumo, sem a do custo ({notes_list})")
            note = " ".join(notes_list)
            # O custo pelo CorrerIA em quadros e a lista do mês por tipo
            cost = await pg.evaluate("""() => [document.querySelector('#usage-cost-panel .usage-sec').textContent,
              [...document.querySelectorAll('#usage-cost-panel .usage-tile')].map((t) => [...t.children].map((x) => x.textContent)),
              [...document.querySelectorAll('#usage-cost-panel .usage-cost li')].map((li) => [...li.children].map((x) => x.textContent))]""")
            check(cost[0] == "Custo pelo CorrerIA" and cost[1][0] == ["Hoje", "US$\u00a00", "menos de 1 centavo"] and cost[2] == [["EconomIA: Conversa por chat", "menos de US$\u00a00,01", "2 mil tokens"]],
                  f"o custo: os quadros e a lista do mês ({cost})")
            check("Claude Console" not in note, "sem a nota do Claude Console: a chave é a do CorrerIA")
            await pg.locator('#v-mais section[aria-labelledby="h-uso"]').screenshot(path=SHOTS + "/ecce-uso.png")
            # Com o precos_de do CorrerIA, também nenhuma nota do custo nem o mês dos preços
            EXTRA["precos_de"] = "2026-11"
            chat(app, "oi de novo")
            await pg.reload()
            await pg.wait_for_timeout(1000)
            await open_more(pg, "integracoes")
            await waits(pg, "() => document.querySelectorAll('#usage-last li').length >= 2")
            prov = await pg.text_content("#usage-prov")
            check("estima o custo" not in prov and "deste mês" not in prov and "novembro" not in prov, f"1.134.1: sem a nota do custo, com o mês ou sem ele ({prov[:160]})")
            EXTRA.clear()
            # o arquivo some: Verificar de novo, a caixa só com o nome e o porquê no alto do cartão
            os.remove(file)
            await pg.click("#ai-test")
            await waits(pg, "() => !document.getElementById('ai-reason').hidden")
            check(await pg.text_content("#ai-reason") == LEFT, "o porquê no alto do cartão")
            box = await pg.evaluate("(() => { const m = document.getElementById('ai-reason'), s = document.querySelector('#ai-detail .sub-box'); return m.getBoundingClientRect().top - s.getBoundingClientRect().top < 20; })()")
            check(box, "o aviso é o primeiro do quadro das IAs")
            check(await pg.evaluate("document.getElementById('ai-conversation').value") == "correria.claude", "a escolhida continua (nunca outra no lugar)")
            await fits(pg, "ai-conversation", "Claude pelo CorrerIA")
            check(not any("não encontrada" in t for t in await options(pg, "ai-conversation")), "sem o «(não encontrada)»")
            await pg.locator('#v-mais section[aria-labelledby="h-ia"]').screenshot(path=SHOTS + "/ecce-saiu.png")
            n = len(REQUESTS)
            r = chat(app, "e agora?")
            check(r.get("erro") == LEFT, f"a Conversa diz o mesmo ({r})")
            check(len(REQUESTS) == n and not [c for c in ha.ai_calls if c.get("task_name") == "EconomIA: Conversa por chat"], "e não chama nenhuma IA")
            testes = [c for c in ha.ai_calls if c.get("task_name") == "EconomIA: Testar a IA"]
            check(testes and all("entity_id" not in c for c in testes), "o Verificar de novo testa a busca na web na padrão do Home Assistant")
            # de volta o arquivo; desligar a opção tira os dois
            central(app)
            await pg.click("#ai-test")
            await waits(pg, "() => document.getElementById('ai-reason').hidden")
            await pg.click("#correria")
            await waits(pg, "() => !document.getElementById('ai-reason').hidden")
            conv = await options(pg, "ai-conversation")
            check(conv == ["Padrão do Home Assistant", "IA da casa", "Claude pelo CorrerIA"], f"desligada: só a escolhida, pelo nome ({conv})")
            check(await options(pg, "ai-photos") == ["Igual à de conversar", "IA da casa"], "e a de fotos sem nenhuma")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()


asyncio.run(main())
summary()
