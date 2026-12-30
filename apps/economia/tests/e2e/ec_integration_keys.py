# EconomIA 0.19.0: Mais › Integrações: Shopee (senha errada e certa, a assinatura conferida), Google Places, Brave e
# Instagram (salvar e testar, chave só como ••••, Apagar), a IA do Home Assistant (as tarefas e os assistentes do HA falso,
# escolher e testar sozinho) e o Uso da IA (quadros, gráfico dos 7 dias, tipos, últimas chamadas, painel do provedor).
import asyncio
import hashlib
import json
import os
import urllib.parse
from datetime import datetime, timedelta, timezone

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, FakeHA, open_sources, open_more, check, waits, page, summary, was_saved

TODAY = (datetime.now(timezone.utc) - timedelta(hours=3)).date()
# Os Últimos pedidos: o de antes (a nota), o de depois (nenhum), o resumo (como o .usage-last do CorrerIA), a seta e o relógio, e o título
LAST_ITEM = """(() => { const d = document.querySelector('section[aria-labelledby="h-uso"] details.usage-last:not(.usage-where)'), s = d.querySelector('summary'), c = getComputedStyle(s), i = s.querySelectorAll('svg');
  return [d.parentElement.previousElementSibling.lastElementChild.id, d.nextElementSibling, c.display, c.listStyleType, c.fontWeight, i.length, i[0].innerHTML.includes('m9 18 6-6-6-6') && i[1].innerHTML.includes('M12 7v5l3 2'),
          s.textContent.trim()]; })()"""
# As partes do Uso da IA na ordem do CorrerIA e as distâncias entre elas (16 acima do título, 10 antes da dobra das notas, 4 entre duas notas, os
# Últimos pedidos logo embaixo da dobra); o custo em quadros e a lista do mês em linhas. Sem o Em 7 dias; as notas na dobra Onde ver o consumo e o
# saldo
PARTS = """(() => { const c = document.getElementById('usage-body'), r = (e) => e.getBoundingClientRect(), $ = (s) => c.querySelector(s);
  const ordem = [...c.querySelectorAll(':scope > .usage-hist > *, :scope > .usage-cons > *')].filter((e) => !e.hidden && e.getClientRects().length).map((e) => e.id || e.className);
  const notas = [...c.querySelectorAll('#usage-prov .usage-remark')], sec = $('#usage-cost-panel .usage-sec'), ult = $('details.usage-last:not(.usage-where)');
  const gap = (a, b) => Math.round(r(b).top - r(a).bottom);
  const tiles = [...c.querySelectorAll('#usage-cost-panel .usage-tile')].map((t) => [...t.children].map((x) => x.textContent));
  const v = $('#usage-cost-panel .usage-tile .v'), cv = getComputedStyle(v);
  const linhas = [...c.querySelectorAll('#usage-cost-panel .usage-cost li')].map((li) => { const cs = getComputedStyle(li), b = li.querySelector('b'), val = li.querySelector('.v'), t = li.querySelector('.t');
    return [b.textContent, val.textContent, t.textContent, cs.display, cs.borderTopWidth, cs.fontSize, getComputedStyle(val).whiteSpace,
            Math.abs(r(val).right - r(li).right) <= 1 && r(b).left - r(li).left <= 1, Math.abs(r(t).width - li.clientWidth) <= 1, r(t).top >= r(val).bottom - 1]; });
  return {ordem, em7: c.textContent.includes('Em 7 dias') || !!$('#usoTipos'),
          custo: [sec && sec.textContent, sec ? gap($('#usage-cap'), sec) : null, sec && !!sec.querySelector('svg'), tiles, cv.fontSize, cv.whiteSpace, linhas],
          notas: [notas.map((n) => n.textContent), gap($('#usage-cost-panel'), $('#usage-prov')), notas.length > 1 ? gap(notas[0], notas[1]) : null, gap($('#usage-prov'), ult)]}; })()"""


def shopee(p):
    cred = dict(x.split("=", 1) for x in p.header_map["Authorization"].replace("SHA256 ", "").split(", "))
    correct = hashlib.sha256((cred["Credential"] + cred["Timestamp"] + p.body + "segredo-shopee").encode()).hexdigest()
    if cred["Signature"] != correct:
        return {"errors": [{"message": "invalid signature", "extensions": {"code": 10020}}]}
    return {"data": {"productOfferV2": {"nodes": [{"productName": "Café Pilão Tradicional 500g", "priceMin": "17.90"}]}}}


def prepares(stores):
    stores.route_list["/shopee"] = shopee
    stores.route_list["/google/nearby"] = lambda p: ({"places": [{"id": "1", "displayName": {"text": "Farmácia Bem Estar"}, "types": ["pharmacy"],
                                                            "location": {"latitude": -23.5045, "longitude": -46.65}}]}
                                               if p.header_map.get("X-Goog-Api-Key") == "chave-google" else (403, {"error": {"message": "API key not valid"}}))
    stores.route_list["/brave"] = lambda p: {"web": {"results": [{"url": "https://www.mercadosol.exemplo", "title": "Mercado Sol"}]}}
    stores.route_list["/serpapi/account"] = lambda p: ({"searches_per_month": 250, "this_month_usage": 10, "total_searches_left": 240, "plan_renewal_date": "2027-01-16"}
                                                 if (p.query.get("api_key") or [""])[0] == "chave-serpapi" else (401, {"error": "Invalid API key"}))
    stores.route_list["/graph/me/accounts"] = lambda p: {"data": [{"instagram_business_account": {"id": "99", "username": "casa"}}]}
    stores.route_list["/graph/99"] = lambda p: {"business_discovery": {"username": "instagram"}}
    stores.route_list["/graph/debug_token"] = lambda p: {"data": {"expires_at": 0}}


def before(S):
    yesterday = (TODAY - timedelta(days=1)).isoformat()
    # O custo dos pedidos pelo CorrerIA (o de hoje, abaixo de 1 centavo) e por tipo, para os quadros e a lista do mês
    S.write_json(S.USAGE_FILE, {"dias": {yesterday: {"chamadas": 2, "erros": 0, "cota": 1, "tokens": 3000, "imagens": 0, "segundos": 40, "tipos": {"busca": 2},
                                                "ias": {"ai_task.claude": 2}, "custo_usd": 0.0523, "custo_tipos": {"busca": {"usd": 0.0523, "tokens": 3000}}},
                                        TODAY.isoformat(): {"chamadas": 0, "custo_usd": 0.004, "custo_tipos": {"conversa": {"usd": 0.004, "tokens": 800}}}},
                               "ultimas": [{"quando": f"{yesterday}T15:00:00+00:00", "tipo": "busca", "ia": "ai_task.claude", "resultado": "cota", "segundos": 2.0,
                                            "tokens": 1500, "imagens": 0}]})


async def st(pg, el, txt, ms=25000):
    try:
        await waits(pg, f"() => document.getElementById('{el}').textContent.indexOf({json.dumps(txt)}) >= 0", ms)
    except Exception as e:  # noqa: BLE001  (no GitHub, mais lento: diz o que esperava e o que ficou)
        raise AssertionError(f"#{el} não mostrou {txt!r} em {ms // 1000} s (está: {await pg.text_content('#' + el)!r})") from e
    return await pg.text_content("#" + el)


async def main():
    ha = FakeHA()
    ha.task_ai("ai_task.claude", "Claude")
    ha.task_ai("ai_task.openai", "OpenAI", attachments=False)
    ha.agent("conversation.gemini", "Gemini")
    ha.ai_answers("Testar a IA", {"busca": True, "exemplo": "Mercado Sol, café por R$ 19,90", "fonte": "https://www.mercadosol.exemplo/cafe"})
    with App({"cep": CEP, "categorias": ["mercados"], "lista": []}, fetch=False, prepare=prepares, before=before, ha=ha, service_list=True) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await open_more(pg, "integracoes")
            await open_sources(pg)
            await st(pg, "shSt", "Desligada")
            check(await pg.text_content("#gSt") == "Desligada: as lojas vêm só do OpenStreetMap." and await pg.text_content("#bSt") == "Desligado.", "começa tudo desligado")
            # ----- Shopee -----
            await pg.fill("#sh-app", "18300000001")
            await pg.fill("#sh-password", "senha-errada")
            await pg.click("#sh-save")
            await st(pg, "shSt", "recusou o App ID")
            check("error" in await pg.get_attribute("#shSt", "class"), "senha errada: a Shopee recusa (a assinatura não confere)")
            await pg.fill("#sh-password", "segredo-shopee")
            await pg.click("#sh-save")
            t = await st(pg, "shSt", "Pronta")
            check(t == "Pronta. Exemplo: Café Pilão Tradicional 500g por R$ 17,90.", f"Shopee pronta ({t})")
            check(await pg.input_value("#sh-password") == "••••••••••••••••" and await pg.locator("#sh-password-ok").is_visible(), "a senha aparece só como ••••")
            check((app.S.read_json(app.folder + "/segredos.json") or {}).get("shopee") == {"app_id": "18300000001", "secret": "segredo-shopee"}, "a senha fica no Home Assistant")
            # ----- Google -----
            await pg.click("#g-save")
            check(await pg.text_content("#gSt") == "Cole a chave do Google.", "sem chave: pede a chave")
            await pg.fill("#g-key", "chave-errada")
            await pg.click("#g-save")
            t = await st(pg, "gSt", "recusou")
            check(t == "O Google recusou a chave. Confira em Mais › Configurações › Integrações › Mais fontes de preço.", f"chave errada ({t})")
            await pg.fill("#g-key", "chave-google")
            await pg.click("#g-save")
            t = await st(pg, "gSt", "Pronta")
            check(t == "Pronta: 1 farmácias a até 1 km, a mais perto é Farmácia Bem Estar (0,5 km).", f"Google pronto ({t})")
            # ----- Brave, SerpApi e Instagram -----
            await pg.fill("#b-key", "chave-brave")
            await pg.click("#b-save")
            check(await st(pg, "bSt", "Pronta") == "Pronta: o EconomIA procura o site das lojas que o mapa não traz.", "Brave pronto")
            # O uso do mês na faixa da cota, embaixo do estado
            bc, gc = " ".join((await pg.text_content("#b-quota")).split()), [" ".join(x.split()) for x in await pg.locator("#gLimits .api-quota-top").all_text_contents()]
            check(bc == "Usado neste mês1 buscapelo EconomIA", f"o Brave sem limite por mês: só quantas buscas foram ({bc})")
            check(len(gc) == 3 and gc[0] == "Procurar lojas1 de 900restam 899", f"Google mostra pedidos do mês ({gc})")
            await pg.click("#sp-save")
            check(await pg.text_content("#spSt") == "Cole a chave do SerpApi.", "SerpApi sem chave: pede a chave")
            await pg.fill("#sp-key", "chave-errada")
            await pg.click("#sp-save")
            t = await st(pg, "spSt", "recusou")
            check("recusou a chave" in t and "error" in await pg.get_attribute("#spSt", "class"), f"SerpApi chave errada ({t})")
            # a recusada continua com erro ao mexer numa opção e ao reabrir o app (dizia «Ligado» de novo)
            sp = """() => [document.getElementById('spSt').textContent, document.querySelector('[data-fonte="serp"] .grouping-val').textContent]"""
            await pg.click("#spShopping")
            await waits(pg, "() => !document.getElementById('spShopping').checked && /recusou a chave/.test(document.getElementById('spSt').textContent)")
            await pg.click("#spShopping")
            await was_saved(app, lambda c: (app.S.read_json(app.folder + "/segredos.json") or {}).get("serpapi", {}).get("shopping") is True)
            check(await pg.evaluate(sp) == ["O SerpApi recusou a chave. Confira em serpapi.com.", "· Com erro"], f"mexer na opção não apaga o erro ({await pg.evaluate(sp)})")
            await pg.reload()
            await pg.wait_for_timeout(600)
            await open_more(pg, "integracoes")
            await open_sources(pg)
            await st(pg, "spSt", "recusou")
            check(await pg.evaluate(sp) == ["O SerpApi recusou a chave. Confira em serpapi.com.", "· Com erro"], f"reabrir o app também não ({await pg.evaluate(sp)})")
            await pg.fill("#sp-key", "chave-serpapi")
            await pg.click("#sp-save")
            t = await st(pg, "spSt", "Pronta")
            check(t == "Pronta: 10 de 250 buscas usadas neste mês (restam 240).", f"SerpApi pronto com cota ({t})")
            check(await pg.input_value("#sp-key") == "••••••••••••••••" and await pg.locator("#sp-key-ok").is_visible() and await pg.locator("#spOpts").is_visible(),
                  "SerpApi: chave só como •••• e opções visíveis")
            await pg.click("#spShopping")
            await st(pg, "spSt", "Ligado: Amazon e Mercado Livre.")
            await pg.click("#spShopping")
            await st(pg, "spSt", "Ligado: Amazon, Google Shopping e Mercado Livre.")
            await pg.fill("#i-key", "EAAG-chave-instagram")
            await pg.click("#i-save")
            t = await st(pg, "iSt", "Pronta")
            check(t == "Pronta: conta @casa. Consigo ler os posts das contas comerciais das lojas. A chave não vence.", f"Instagram pronto ({t})")
            await pg.locator('#v-mais [data-fonte="shopee"]').screenshot(path=SHOTS + "/ecic-shopee.png")
            # recarregar: tudo ligado, nenhuma chave volta para a página
            await pg.reload()
            await pg.wait_for_timeout(1000)
            await open_more(pg, "integracoes")
            await open_sources(pg)
            await st(pg, "iSt", "Ligado")
            check(await pg.text_content("#shSt") == "Ligada. Os preços da Shopee vêm direto da Shopee.", "Shopee ligada")
            check(await pg.text_content("#gSt") == "Ligada: as lojas vêm do OpenStreetMap e do Google Maps.", "Google ligado")
            check(await pg.text_content("#iSt") == "Ligado com a conta @casa: os encartes postados pelas lojas entram na busca.", "Instagram ligado, com a conta")
            sc = " ".join((await pg.text_content("#sp-quota")).split())
            check("10 de 250 buscas" in sc and "restam 240" in sc and await pg.locator("#sp-quota").is_visible(), f"SerpApi ligado com cota após recarregar ({sc})")
            html = await pg.content()
            check(all(x not in html for x in ("segredo-shopee", "chave-google", "chave-brave", "chave-serpapi", "EAAG-chave")), "nenhuma chave está na página")
            await pg.click("#sp-delete")
            await st(pg, "spSt", "Desligado")
            check("serpapi" not in (app.S.read_json(app.folder + "/segredos.json") or {}), "Apagar tira a chave do SerpApi")
            await pg.click("#g-delete")
            await st(pg, "gSt", "Desligada")
            check("google" not in (app.S.read_json(app.folder + "/segredos.json") or {}), "Apagar tira a chave do Google")
            await pg.click("#sh-delete")
            await st(pg, "shSt", "Desligada")
            # ----- IA (a IA de cada uso, como nos outros apps) -----
            title_list = [t.strip() for t in await pg.locator('section[aria-labelledby="h-ia"] .set-t').all_inner_texts()]
            check(title_list[:4] == ["Usar IA", "Para conversar", "Para ler fotos e PDFs", "Para pesquisar na internet"], f"as IAs na ordem da família ({title_list})")
            check((await pg.locator("#h-ia").inner_text()).strip() == "IA", "o cartão se chama só IA")
            conv = [t.strip() for t in await pg.locator("#ai-conversation option").all_inner_texts()]
            check(conv == ["Padrão do Home Assistant", "Claude", "OpenAI"], f"IAs para conversar: só tarefas de IA ({conv})")
            opts = [t.strip() for t in await pg.locator("#ai-search option").all_inner_texts()]
            check(opts == ["Igual à de conversar", "Tarefa de IA: Claude", "Tarefa de IA: OpenAI", "Assistente: Gemini"], f"IAs para pesquisar ({opts})")
            photos = [t.strip() for t in await pg.locator("#ai-photos option").all_inner_texts()]
            check(photos == ["Igual à de conversar", "Claude", "(não lê imagens) OpenAI"], f"IAs para fotos ({photos})")
            await pg.select_option("#ai-conversation", "ai_task.openai")
            for _ in range(80):  # até 8 s: com a máquina carregada, a gravação demora
                if (app.saved_config().get("ia") or {}).get("conversa") == "ai_task.openai":
                    break
                await pg.wait_for_timeout(100)
            check(app.saved_config()["ia"]["conversa"] == "ai_task.openai", "a de conversar fica gravada")
            await pg.select_option("#ai-search", "ai_task.claude")
            t = await st(pg, "ai-search-st", "Pronta")
            check(t == "Pronta para buscar ofertas. Exemplo: Mercado Sol, café por R$ 19,90", f"testa sozinho ao escolher ({t})")
            check(app.saved_config()["ia"]["busca"] == "ai_task.claude" and ha.ai_calls[-1]["entity_id"] == "ai_task.claude", "escolhida e usada")
            await pg.select_option("#ai-photos", "ai_task.openai")
            t = await st(pg, "ai-photos-st", "não lê")
            check(t == "Essa IA não lê imagens." and "error" in await pg.get_attribute("#ai-photos-st", "class"), "IA de fotos que não lê imagens")
            await pg.locator('#v-mais section[aria-labelledby="h-ia"]').screenshot(path=SHOTS + "/ecic-ia.png")
            # ----- Uso da IA -----
            await pg.click("#tab-dados")
            await pg.click("#tab-integracoes")
            await waits(pg, "() => document.querySelectorAll('#usage-chart .usage-bar').length === 7")
            try:  # o gráfico já estava desenhado com o uso de antes: espera chegar a contagem nova (o Testar de agora há pouco)
                await waits(pg, "() => /^\\s*hoje\\s*1\\b/i.test(document.querySelector('#usage-tiles .usage-tile').innerText)", 8000)
            except Exception:  # noqa: BLE001  (o check abaixo mostra o que ficou)
                pass
            tiles = [t.replace("\n", " ") for t in await pg.locator("#usage-tiles .usage-tile").all_inner_texts()]
            check(tiles[0].upper().startswith("HOJE 1") and tiles[1].upper().startswith("7 DIAS 3") and "1 recusado pelo limite" in tiles[1], f"quadros de uso ({tiles})")
            check(await pg.locator("#usage-cap").is_hidden(), "1.144.0: hoje, a linha do dia não aparece: o número já está no quadrinho")
            await pg.locator("#usage-chart .usage-bar").nth(5).click()
            cap = await pg.text_content("#usage-cap")
            check(await pg.locator("#usage-cap").is_visible() and cap.endswith(f"{(TODAY - timedelta(days=1)):%d/%m}: 2 pedidos, 1 recusado pelo limite."), f"tocar na barra de ontem ({cap})")
            await waits(pg, "() => !document.querySelector('#usage-chart').getAnimations({ subtree: true }).length")  # a barra é a mesma: a cor muda aos poucos
            # Os quadros com a borda, no tom do cartão; as barras cinza e a do dia
            # escolhido na cor do app, sem transparência
            vis = await pg.evaluate("""() => { const t = getComputedStyle(document.querySelector('#usage-tiles .usage-tile')), c = getComputedStyle(document.querySelector('#usage-tiles').closest('section'));
                const b = [...document.querySelectorAll('#usage-chart .usage-bar i')].map(i => [getComputedStyle(i).backgroundColor, getComputedStyle(i).opacity]);
                const ac = document.createElement('i'); ac.style.color = 'var(--accent)'; document.body.append(ac); const cor = getComputedStyle(ac).color; ac.remove();
                return [t.borderTopWidth, t.backgroundColor === c.backgroundColor, b, cor]; }""")
            other_ones = {x[0] for i, x in enumerate(vis[2]) if i != 5}
            check(vis[:2] == ["1px", True] and vis[2][5] == [vis[3], "1"] and len(other_ones) == 1 and vis[3] not in other_ones,
                  f"os quadros com a borda; as barras cinza e a escolhida na cor do app ({vis})")
            last = await pg.text_content("#usage-last")
            # O teste é «Testar a IA»
            check("Testar a IA" in last and "recusado pelo limite" in last and "Claude" in last, "últimos pedidos, com o resultado e o nome da IA")
            # O último do cartão, depois da nota, com a seta e o relógio do CorrerIA
            last_det = await pg.evaluate(LAST_ITEM)
            check(last_det[:7] == ["usage-prov", None, "inline-flex", "none", "600", 2, True] and last_det[7].startswith("Últimos pedidos ("), f"Últimos pedidos: o último do cartão, no padrão do CorrerIA ({last_det})")
            check(await pg.evaluate("document.getElementById('usage-chart').getAttribute('aria-label')") == "Pedidos à IA nos últimos 7 dias", "o gráfico: pedidos")
            check((await pg.text_content('section[aria-labelledby="h-uso"] .set-head .sec-meta')).strip() == "Quantas vezes o EconomIA usou a IA, dia a dia.", "o texto de cima do Uso da IA")
            # A dobra Onde ver o consumo e o saldo, fechada de início; aberta, as notas com os links
            where = await pg.evaluate("(() => { const d = document.getElementById('usage-prov'), s = d.querySelector('summary'); return [d.tagName, d.open, s.textContent.trim(), s.querySelectorAll('svg').length, !d.querySelector('.usage-remark').checkVisibility()]; })()")
            check(where == ["DETAILS", False, "Onde ver o consumo e o saldo", 2, True], f"a dobra das notas, fechada de início, com a seta e o ícone ({where})")
            await pg.click("#usage-prov summary")
            await pg.wait_for_timeout(200)
            check(await pg.evaluate("document.getElementById('usage-prov').open") and await pg.locator("#usage-prov a[href='https://platform.claude.com/usage']").is_visible(),
                  "aberta, as notas com os links")
            prov = await pg.text_content("#usage-prov")
            check("OpenAI: veja o consumo e o custo em platform.openai.com/usage." in prov and "Claude: veja o consumo e o custo no Claude Console. O saldo fica em Billing." in prov,
                  f"1.45.0: o painel do provedor de cada IA em uso (fotos: OpenAI; as chamadas: Claude) ({prov[:160]})")
            u = await pg.evaluate(PARTS)
            check(u["ordem"] == ["usage-tiles", "usage-chart", "usage-day-count", "usage-cap", "usage-cost-panel", "usage-prov", "usage-last"] and not u["em7"],
                  f"a ordem do CorrerIA: números, barras, dias, linha do dia, custo, notas, Últimos pedidos; sem o Em 7 dias ({u['ordem']})")
            c = u["custo"]
            month = [x[:3] for x in c[6]]
            check(c[0] == "Custo pelo CorrerIA" and c[1] == 16 and c[2] and c[4] == "20px" and c[5] == "nowrap",
                  f"o custo: o título com o ícone, 16 acima; os valores de 20 px numa linha ({c[:3]} {c[4:6]})")
            check(c[3][0] == ["Hoje", "US$\u00a00", "menos de 1 centavo"] and c[3][1] == ["7 dias", "US$\u00a00,06"] and c[3][2][0] == "Este mês",
                  f"os quadros: abaixo de 1 centavo, «US$ 0» e «menos de 1 centavo» ({c[3]})")
            # Cada linha do custo começa pelo nome do app
            check(["EconomIA: Conversa por chat", "menos de US$\u00a00,01", "800 tokens"] in month and (month[0] == ["EconomIA: Pesquisar preços da lista na internet", "US$\u00a00,05", "3 mil tokens"] or TODAY.day == 1)
                  and all(x[3:] == ["grid", "1px", "14px", "nowrap", True, True, True] for x in c[6]),
                  f"a lista do mês: o nome à esquerda, o valor à direita, os tokens embaixo, uma linha por tipo ({c[6]})")
            n = u["notas"]
            # Sem a nota embaixo do custo, só as dos provedores
            check(len(n[0]) == 2 and not any("estima o custo" in t or "deste mês" in t for t in n[0]) and n[1] == 10 and n[2] == 4 and n[3] == 0,
                  f"as notas: sem a do custo, a dobra 10 abaixo do custo, 4 entre duas; os Últimos pedidos logo embaixo da dobra ({n})")
            prints = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "_revisao", "prints")
            if os.path.isdir(prints):  # o print do cartão a 390 px (a largura da página aqui)
                check(await pg.evaluate("innerWidth") == 390, "o print a 390 px")
                # o cartão inteiro, sem o aviso, a barra de baixo e as abas fixas por cima (só no print)
                await pg.set_viewport_size({"width": 390, "height": 2400})
                await pg.evaluate("""() => { document.getElementById('toast').hidden = true; const s = document.createElement('style'); s.id = 'soPrint';
                  s.textContent = '.tabbar,#toast,.cfg-abas,.more-tab-row,[role=tablist]{visibility:hidden!important}'; document.head.appendChild(s); }""")
                await pg.wait_for_timeout(300)
                await pg.locator('#v-mais section[aria-labelledby="h-uso"]').screenshot(path=os.path.join(prints, "economia-uso-390.png"))
                await pg.evaluate("document.getElementById('soPrint').remove()")
                await pg.set_viewport_size({"width": 390, "height": 844})
            links = await pg.evaluate("[...document.querySelectorAll('#usage-prov a')].map(a => a.getAttribute('href'))")
            check("https://platform.claude.com/usage" in links and "https://platform.claude.com/settings/billing" in links and "https://platform.openai.com/usage" in links
                  and {"console.cloud.google.com"}.isdisjoint(urllib.parse.urlsplit(h).hostname for h in links), f"com o link de cada um, sem o Cloud Console ({links})")
            # No celular, um embaixo do outro; no computador, o cartão na largura toda e os dois lado a lado
            LAY = """() => { const c = document.querySelector('section[aria-labelledby="h-uso"]'), g = c.parentElement.getBoundingClientRect(), b = c.getBoundingClientRect();
              const h = c.querySelector('.usage-hist').getBoundingClientRect(), u = c.querySelector('.usage-cons').getBoundingClientRect();
              return [Math.round(b.width - g.width), Math.round(u.left - h.right), Math.round(h.top - u.top), Math.abs(h.width - u.width) <= 1]; }"""
            cel = await pg.evaluate(LAY)
            check(cel[2] < 0, f"no celular, os Últimos pedidos embaixo do histórico ({cel})")
            await pg.set_viewport_size({"width": 1280, "height": 900})
            await pg.wait_for_timeout(300)
            pc = await pg.evaluate(LAY)
            check(pc == [0, 18, 0, True], f"no computador, o Uso da IA na largura toda, o histórico e os Últimos pedidos lado a lado ({pc})")
            await pg.set_viewport_size({"width": 390, "height": 844})
            await pg.locator('#v-mais section[aria-labelledby="h-uso"]').screenshot(path=SHOTS + "/ecic-uso.png")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()


asyncio.run(main())
summary()
