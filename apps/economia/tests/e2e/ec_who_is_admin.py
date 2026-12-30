# Só quem administra o Home Assistant importa, restaura e apaga tudo.
# - quem não administra não vê o Importar, as Versões anteriores, o Começar do zero, o Ver backups nem o Importar lista do Vamos
#   começar; o Criar backup, sozinho, fica como os outros botões da aba; o aviso dos dados que não abriram diz a quem pedir;
# - quem administra, e quando o app não sabe quem é, vê tudo; aí o servidor confere, e a tela mostra a frase dele;
# - o .json do Exportar é juntado à lista pela tela: com a recusa, nada entra;
# - as chaves da casa: quem não administra vê o estado, testa e muda as opções, sem os campos e os botões de mexer.
# O Home Assistant e o app ficam na mesma origem, como no Ingress. Casa, pessoas e itens inventados.
import asyncio
import json

from playwright.async_api import async_playwright

from base_e2e import CEP, App, FakeHA, open_sources, open_more, check, waits, summary, shot
from support import spoils
from who_can_open import HOME, closes, at_home

CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Arroz de Exemplo"}, {"produto": "Feijão de Exemplo"}]}
ALL = ["Exportar", "Backup na pasta share", "Tabelas", "Importar", "Versões anteriores", "Onde ficam os dados", "Começar do zero"]
SO = "Só quem administra "
ASKS = "Quem administra pode restaurar uma versão."
DATA = """() => { const v = (e) => !!(e && e.getClientRects().length), q = (s) => [...document.querySelectorAll(s)].filter(v);
  const c = document.getElementById('backup-create'), s = c.closest('section'), e = getComputedStyle(s), p = parseFloat(e.paddingLeft) + parseFloat(e.borderLeftWidth), r = c.getBoundingClientRect(), k = s.getBoundingClientRect();
  return {cartoes: q('#mp-dados > section').map((x) => x.querySelector('h2').textContent.trim()), bk: q('#backup-create, #backup-see').map((x) => x.textContent.trim()),
    texto: document.getElementById('mp-dados').innerText, largura: Math.round(r.width), dentro: Math.round(k.width - 2 * p), direita: Math.round(k.right - p - r.right),
    aviso: v(document.getElementById('dadosNao')) ? document.querySelector('#dadosNao .sec-meta').textContent : '', sobra: document.documentElement.scrollWidth - innerWidth}; }"""
NOW = """() => { const v = (e) => !!(e && e.getClientRects().length), c = document.getElementById('dadosAviso');
  return {txt: v(c) ? document.getElementById('data-txt').textContent : '', botoes: [...c.querySelectorAll('button')].filter(v).map((b) => b.textContent.trim()), linha: v(c.querySelector('.row-form')),
    comecar: [...document.querySelectorAll('#comecar button')].filter(v).map((b) => b.textContent.trim()), sobra: document.documentElement.scrollWidth - innerWidth}; }"""


def home(app):
    return [i["produto"] for i in app.saved_config().get("lista", [])]


async def the_cards(p, app):
    for width, height, dark_tone in ((320, 700, False), (390, 844, True), (1280, 900, False)):
        for user_id, owner in (({"id": "u-beto", "is_admin": False}, False), ({"id": "u-ana", "is_admin": True}, True), (None, True)):
            if user_id is None and width != 390:
                continue
            b, pg, fr = await at_home(p, app, user_id, (user_id or HOME[0])["id"], width, height, dark_tone)
            who = "quem administra" if user_id and owner else "sem saber quem é" if owner else "quem não administra"
            await open_more(fr, "dados", width > 999)
            d = await fr.evaluate(DATA)
            check(d["cartoes"] == (ALL if owner else ["Exportar", "Backup na pasta share", "Tabelas", "Onde ficam os dados"]), f"[{width}] {who}: os cartões ({d['cartoes']})")
            check(d["bk"] == (["Criar backup", "Ver backups"] if owner else ["Criar backup"]) and d["sobra"] <= 0, f"[{width}] {who}: os botões do Backup ({d['bk']})")
            if not owner:
                missing = [t for t in ("Importar", "Versões anteriores", "Apagar tudo", "Ver backups") if t in d["texto"]]
                check(not missing, f"[{width}] nada na aba fala do que a pessoa não vê ({missing})")
                check(d["largura"] == (280 if width > 999 else d["dentro"]) and d["direita"] == 0, f"[{width}] o Criar backup sozinho, como os outros botões ({d['largura']} de {d['dentro']}, {d['direita']} à direita)")
                await shot(pg, f"quem-administra-{width}")
            check(not pg.errors, f"[{width}] sem erros na página {pg.errors}")
            await closes(b, pg)


async def the_server_refuses(p, app):
    """Sem saber quem é, os botões aparecem; o servidor diz não, e a tela mostra a frase dele, sem mudar nada."""
    another = {"lista": [{"produto": "Detergente de Exemplo"}]}
    file = {"name": "economia.json", "mimeType": "application/json", "buffer": json.dumps(another).encode()}
    version = app.api("POST", "/api/versoes/guardar", {"motivo": "limpar"})["nome"]
    check(bool(version), "há uma versão para restaurar")
    before = home(app)
    b, pg, fr = await at_home(p, app, None, "u-beto")
    await open_more(fr, "dados")
    await fr.set_input_files("#imp-file", file)
    await waits(fr, "() => document.getElementById('impMsg').textContent !== ''")
    check(await fr.text_content("#impMsg") == SO + "importa dados." and await fr.locator("#impMsg.err").count() == 1, f"o .json: a frase do servidor ({await fr.text_content('#impMsg')})")
    await fr.evaluate("() => { document.getElementById('impMsg').textContent = ''; }")
    await fr.set_input_files("#imp-file", {"name": "lista.xlsx", "mimeType": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "buffer": b"PK"})
    await waits(fr, "() => document.getElementById('impMsg').textContent !== ''")
    check(await fr.text_content("#impMsg") == SO + "importa dados.", "a planilha: a mesma frase")
    await fr.click("#zeroBtn")
    await fr.click("#zero-yes")
    await waits(fr, "() => document.getElementById('zeroMsg').textContent !== ''")
    check(await fr.text_content("#zeroMsg") == SO + "apaga tudo.", f"o Apagar tudo ({await fr.text_content('#zeroMsg')})")
    await fr.click("#see-btn")
    await fr.click('#verLista [data-ver="0"]')
    await fr.click('#verLista [data-ver-sim="0"]')
    await waits(fr, "() => !!document.querySelector('#window-body .hint.err')")
    check(await fr.text_content("#window-body .hint.err") == SO + "restaura uma cópia.", "o Restaurar de uma versão")
    check(home(app) == before and await fr.evaluate("() => document.querySelectorAll('#wish li[data-k]').length") == 2, f"e a lista continua a mesma ({home(app)})")
    check(not pg.errors, f"sem erros na página {pg.errors}")
    await closes(b, pg)
    # quem administra importa
    b, pg, fr = await at_home(p, app, {"id": "u-ana", "is_admin": True}, "u-ana")
    await open_more(fr, "dados")
    await fr.set_input_files("#imp-file", file)
    await waits(fr, "() => /entrou na lista/.test(document.getElementById('impMsg').textContent)")
    await waits(fr, "() => document.getElementById('toast').textContent === 'Lista importada'")
    check(home(app) == before + ["Detergente de Exemplo"], f"quem administra importa ({home(app)})")
    await closes(b, pg)


async def the_now(p):
    for user_id in ({"id": "u-beto", "is_admin": False}, {"id": "u-ana", "is_admin": True}):
        owner, ha = user_id["is_admin"], FakeHA()
        ha.users = HOME
        with App({}, fetch=False, ha=ha) as app:  # a casa nova: o Vamos começar
            b, pg, fr = await at_home(p, app, user_id, user_id["id"], 320, 700)
            await waits(fr, "() => !document.getElementById('comecar').hidden")
            v = await fr.evaluate(NOW)
            check(v["comecar"] == ["Salvar o CEP", "Adicionar item"] + (["Importar lista"] if owner else []) and v["sobra"] <= 0, f"Vamos começar, administra {owner}: {v}")
            await closes(b, pg)
        ha = FakeHA()
        ha.users = HOME
        with App(CFG, fetch=False, ha=ha) as app:  # os dados que não abriram, sem nenhuma versão
            integer = app.saved_config()
            spoils(app.S, app.S.CONFIG)
            b, pg, fr = await at_home(p, app, user_id, user_id["id"])
            await waits(fr, "() => !document.getElementById('dadosAviso').hidden")
            v = await fr.evaluate(NOW)
            how = "Restaure um backup ou importe um arquivo." if owner else ASKS
            check(v["txt"] == "Não consegui abrir os dados guardados. Nada foi apagado. " + how and v["botoes"] == (["Ver backups"] if owner else []) and v["linha"] == owner, f"não abriram, administra {owner}: {v}")
            await shot(pg, f"quem-administra-nao-abriu-{'ana' if owner else 'beto'}")
            await open_more(fr, "dados")
            d = await fr.evaluate(DATA)
            check(how in d["aviso"] and "ficam desligados" in d["aviso"], f"e em Dados ({d['aviso']})")
            # com uma versão boa: o app já voltou a ela
            app.S.write_config(integer, swap=True)
            app.api("GET", "/api/estado")  # o servidor vê que voltou a abrir
            app.S.store_version("importar", force=True)
            spoils(app.S, app.S.CONFIG)
            await closes(b, pg)
            b, pg, fr = await at_home(p, app, user_id, user_id["id"])
            await waits(fr, "() => !document.getElementById('dadosAviso').hidden")
            v = await fr.evaluate(NOW)
            check("Voltei à versão" in v["txt"] and v["botoes"] == (["Ver versões", "Entendi"] if owner else ["Entendi"]), f"voltou a uma versão, administra {owner}: {v}")
            await closes(b, pg)


KEYS = """() => { const v = (e) => !!(e && e.getClientRects().length), f = document.getElementById('sources'), s = f.closest('section');
  return {botoes: [...f.querySelectorAll('.row-form button, .row-form a')].filter(v).map((b) => b.id), campos: [...f.querySelectorAll('input.field, details')].filter(v).map((b) => b.id),
    chaves: [...f.querySelectorAll('.switch')].filter(v).map((b) => b.id), estado: document.getElementById('bSt').textContent, dica: v(document.getElementById('sources-adm')),
    diz: document.getElementById('sources-adm').textContent, ml: document.getElementById('mlSt').textContent, sobra: document.documentElement.scrollWidth - innerWidth}; }"""
HINT = SO + "muda as chaves e as contas da casa."


async def the_keys(p, app):
    S, rows = app.S, ("shopee", "ali", "serp", "google", "brave", "insta")
    S.write_secrets({})
    b, pg, fr = await at_home(p, app, {"id": "u-beto", "is_admin": False}, "u-beto")
    await open_more(fr, "integracoes")
    await open_sources(fr, *rows)
    v = await fr.evaluate(KEYS)
    check(v["botoes"] == [] and v["campos"] == [] and v["dica"] and v["diz"] == HINT and v["estado"] == "Desligado.", f"sem nenhuma chave, só o estado e a dica: {v}")
    await closes(b, pg)
    S.write_secrets({"serpapi": {"key": "serp-inventada"}, "brave": {"key": "brave-inventada"}, "google": {"key": "google-inventada"},
                      "ml": {"app_id": "123456", "secret": "ml-inventada", "url_retorno": "https://www.exemplo.com"}})
    for width, height, dark_tone in ((320, 700, False), (390, 844, True), (1280, 900, False)):
        b, pg, fr = await at_home(p, app, {"id": "u-beto", "is_admin": False}, "u-beto", width, height, dark_tone)
        await open_more(fr, "integracoes", width > 999)
        await fr.click("#h-fontes")
        await waits(fr, "() => document.getElementById('sources-adm').getClientRects().length > 0")
        await shot(pg, f"quem-administra-chaves-{width}")
        await open_sources(fr, *rows, "ml")
        await waits(fr, "() => document.getElementById('bSt').textContent === 'Ligado.'")
        v = await fr.evaluate(KEYS)
        check(sorted(v["botoes"]) == ["b-test", "g-test", "ml-test", "sp-test"] and v["campos"] == [], f"[{width}] quem não administra só testa as guardadas: {v['botoes']} {v['campos']}")
        check(sorted(v["chaves"]) == ["option-leave", "spAmazon", "spMl", "spShopping"], f"[{width}] as opções continuam ({v['chaves']})")
        check(v["dica"] and v["ml"] == "Falta autorizar." and v["sobra"] <= 0, f"[{width}] a dica e o estado do Mercado Livre ({v['ml']}, sobra {v['sobra']})")
        if width == 390:
            await fr.click("#spAmazon")
            await waits(fr, "() => !document.getElementById('spAmazon').checked")
            for _ in range(80):
                if S.secret_keys()["serpapi"].get("amazon") is False:
                    break
                await pg.wait_for_timeout(50)
            check(S.secret_keys()["serpapi"].get("amazon") is False and S.secret_keys()["serpapi"]["key"] == "serp-inventada", "a opção do SerpApi grava, e a chave fica")
        check(not pg.errors, f"[{width}] sem erros na página {pg.errors}")
        await closes(b, pg)
    # quem administra tem tudo
    b, pg, fr = await at_home(p, app, {"id": "u-ana", "is_admin": True}, "u-ana")
    await open_more(fr, "integracoes")
    await open_sources(fr, *rows, "ml")
    await waits(fr, "() => document.getElementById('bSt').textContent === 'Ligado.'")
    v = await fr.evaluate(KEYS)
    check({"b-save", "b-test", "b-delete", "ml-authorize", "ml-connect", "sh-save", "sh-test"} <= set(v["botoes"]) and "sh-delete" not in v["botoes"] and {"b-key", "g-how-to", "ml-how-to", "ml-code"} <= set(v["campos"]) and not v["dica"],
          f"quem administra: {v['botoes']} {v['campos']}")
    await fr.click("#b-delete")
    await waits(fr, "() => document.getElementById('toast').textContent === 'Chave do Brave apagada'")
    check("brave" not in S.secret_keys(), "e apaga a chave")
    await closes(b, pg)
    # sem saber quem é, os campos aparecem; o servidor recusa, e a tela mostra a frase dele
    b, pg, fr = await at_home(p, app, None, "u-beto")
    await open_more(fr, "integracoes")
    await open_sources(fr, "google", "brave", "ml")
    await waits(fr, "() => document.getElementById('gSt').textContent.startsWith('Ligada')")
    await fr.fill("#b-key", "brave-do-beto")
    await fr.click("#b-save")
    await waits(fr, "() => /administra/.test(document.getElementById('bSt').textContent)")
    check(await fr.text_content("#bSt") == HINT, "o Salvar: a frase do servidor")
    await fr.click("#g-delete")
    await waits(fr, "() => /administra/.test(document.getElementById('toast').textContent)")
    check(await fr.text_content("#toast") == HINT, "o Apagar também")
    await fr.fill("#ml-code", "TG-abc123")
    await fr.click("#ml-connect")
    await waits(fr, "() => /administra/.test(document.getElementById('mlSt').textContent)")
    check(await fr.text_content("#mlSt") == HINT, "e o Conectar do Mercado Livre")
    check("brave" not in S.secret_keys() and S.secret_keys()["google"] == {"key": "google-inventada"}, "e nada mudou")
    check(not pg.errors, f"sem erros na página {pg.errors}")
    await closes(b, pg)


async def main():
    ha = FakeHA()
    ha.users = HOME
    async with async_playwright() as p:
        with App(CFG, fetch=False, ha=ha) as app:
            await the_cards(p, app)
            await the_server_refuses(p, app)
            await the_keys(p, app)
        await the_now(p)
    summary()


asyncio.run(main())
