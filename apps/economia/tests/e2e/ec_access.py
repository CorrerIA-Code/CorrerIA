# O cartão Quem abre este app, em Opções. - quem administra escolhe Todos da casa ou Só alguns, e cada login; ele mesmo aparece marcado e travado;
# cada toque com o Desfazer; - quem não administra não vê o cartão; quem não pode abrir vê só a página com o aviso, e a API não entrega nada; - o
# caminho /item/<nome> (o Procurar do CorrerIA) abre o item, também numa lista que não é a aberta. O Home Assistant e o app ficam na mesma origem,
# como no Ingress. Casa, pessoas e itens inventados.
import asyncio
import json
import urllib.request

from playwright.async_api import async_playwright

from base_e2e import CEP, App, HAFalso, abrir_mais, check, espera, resumo, shot
from who_can_open import CASA, fecha, na_casa

CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "opcoes": {"listas": True},
       "listas": [{"id": "semanal", "nome": "Semanal", "padrao": True, "comprados": []}, {"id": "festa", "nome": "Festa", "comprados": []}],
       "lista": [{"produto": "Arroz de Exemplo", "listas": ["semanal"]}, {"produto": "Bolo de Exemplo", "listas": ["festa"]}]}
BOTOES = "() => [...document.querySelectorAll('#opAcessoC .pick')].map((b) => [b.innerText.trim(), b.getAttribute('aria-pressed'), b.disabled])"
MEDE = """() => { const s = document.getElementById('opAcesso').getBoundingClientRect(), b = [...document.querySelectorAll('#opAcessoC .pick')].map((x) => x.getBoundingClientRect());
  const g = document.querySelector('#opAcessoC .sub-box').getBoundingClientRect(), t = document.querySelector('#opAcessoC > .picks').getBoundingClientRect();
  return {sobra: document.documentElement.scrollWidth - innerWidth, baixos: b.filter((x) => x.height < 49).length, dentro: b.every((x) => x.right <= s.right && x.left >= s.left), vao: Math.round(g.top - t.bottom),
    corta: [...document.querySelectorAll('#opAcessoC .pick')].filter((x) => x.scrollWidth > x.clientWidth + 1).length}; }"""


def poe(app, todos, quem=()):
    """Quem abre, pela Ana, direto no servidor; devolve o que ficou."""
    req = urllib.request.Request(app.url + "api/acesso", method="POST", data=json.dumps({"todos": todos, "quem": list(quem)}).encode(), headers={"Content-Type": "application/json", "X-Remote-User-Id": "u-ana"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())


ANA, BETO = {"id": "u-ana", "is_admin": True}, {"id": "u-beto", "is_admin": False}


async def o_cartao(p, app):
    for largura, altura, escuro in ((390, 844, False), (390, 844, True), (320, 700, True), (1280, 900, False)):
        if largura != 390 or escuro:
            poe(app, False)
        tag = f"[{largura}{' escuro' if escuro else ''}]"
        b, pg, fr = await na_casa(p, app, ANA, "u-ana", largura, altura, escuro)
        await abrir_mais(fr, "opcoes", largura > 999)
        await fr.wait_for_selector("#opAcessoC .pick")
        check(await fr.evaluate(BOTOES) == [["Todos da casa", "false", False], ["Só alguns", "true", False], ["Ana", "true", True], ["Beto", "false", False], ["Tablet da sala", "false", False]], f"{tag} nasce só para quem administra ({await fr.evaluate(BOTOES)})")
        await fr.click('#opAcessoC [data-acesso-quem="u-beto"]')
        await fr.wait_for_selector('#opAcessoC [data-acesso-quem="u-beto"][aria-pressed="true"]')
        check("Beto abre o EconomIA" in await fr.inner_text("#toast") and await fr.locator("#toast button").count() == 1, f"{tag} o aviso, com um botão só ({await fr.inner_text('#toast')})")
        await fr.click("#toast button")
        await fr.wait_for_selector('#opAcessoC [data-acesso-quem="u-beto"][aria-pressed="false"]')
        m = await fr.evaluate(MEDE)
        check(m["sobra"] <= 0 and not m["baixos"] and m["dentro"] and not m["corta"] and 10 <= m["vao"] <= 20, f"{tag} as medidas ({m})")
        await fr.evaluate("() => { document.getElementById('toast').hidden = true; document.getElementById('opAcesso').scrollIntoView({block: 'center'}); }")
        await shot(pg, f"acesso-{largura}{'-escuro' if escuro else ''}")
        await fr.click('#opAcessoC [data-acesso-todos="1"]')
        await fr.wait_for_selector("#opAcessoC .sub-box", state="detached")
        check((await fr.evaluate("() => fetch('api/acesso', {cache: 'no-store'}).then((r) => r.json())"))["todos"], f"{tag} todos da casa")
        check(not pg.erros, f"{tag} sem erros na página {pg.erros}")
        await fecha(b, pg)


async def quem_nao_pode(p, app):
    poe(app, False, ["u-beto"])
    b, pg, fr = await na_casa(p, app, BETO, "u-beto")
    await abrir_mais(fr, "opcoes")
    await espera(fr, "() => document.getElementById('opAcesso').hidden")
    check(True, "o Beto abre, e não vê o cartão")
    await fecha(b, pg)
    b, pg, fr = await na_casa(p, app, {"id": "u-tablet", "is_admin": False}, "u-tablet", abre=False)
    await fr.wait_for_selector("h1")
    txt = await fr.inner_text("body")
    check("Este módulo não está liberado para você." in txt and "Arroz" not in await fr.content(), f"o tablet vê só o aviso ({txt})")
    st = await fr.evaluate("() => fetch('api/estado', {cache: 'no-store'}).then((r) => r.json().then((j) => [r.status, j.codigo]))")
    check(st == [403, "sem_acesso"], f"e a API não entrega nada ({st})")
    await shot(pg, "acesso-nao-pode")
    await fecha(b, pg)


async def o_caminho(p, app):
    b, pg, fr = await na_casa(p, app, ANA, "u-ana")
    manda = lambda c: pg.evaluate("(c) => document.querySelector('iframe').contentWindow.postMessage({type: 'home-assistant/properties', route: {path: c}}, '*')", c)  # noqa: E731
    await manda("/item/Bolo%20de%20Exemplo")
    await espera(fr, "() => { const l = document.querySelector('#wish li.achada'); return l && l.dataset.k === 'bolo de exemplo'; }")
    check(await fr.evaluate("() => [...document.querySelectorAll('#wish li[data-k]')].map((l) => l.dataset.k)") == ["bolo de exemplo"], "o item de outra lista: a lista dele abre")
    await manda("/item/Vela%20que%20saiu")
    await espera(fr, "() => document.getElementById('toast').textContent === 'Este item não está mais na lista.'")
    check(not pg.erros, f"sem erros na página {pg.erros}")
    await fecha(b, pg)


async def main():
    ha = HAFalso()
    ha.usuarios = CASA
    async with async_playwright() as p:
        with App(CFG, buscar=False, ha=ha, env={"OFERTAS_ALLOW_ALL": ""}) as app:  # como na casa: só o Ingress, que diz quem é
            await o_cartao(p, app)
            await quem_nao_pode(p, app)
            await o_caminho(p, app)
    resumo()


asyncio.run(main())
