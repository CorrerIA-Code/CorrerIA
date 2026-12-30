# Os dados que estragaram (a revisão final; no banco): o que não abre não vira uma casa vazia.
# - com uma versão de antes que abre, o app volta a ela, e o alto do Agora conta: «Os dados não abriram», a data da versão, o
#   Ver versões e o Entendi, que tira o aviso para a casa toda;
# - sem nenhuma, o aviso com o Ver backups; o que a pessoa põe na lista espera na tela, nada é gravado por cima, e em
#   Configurações › Dados o Exportar e o Criar backup ficam apagados, com o porquê em cima; os Gráficos e o Relatório dizem o
#   mesmo, sem os zeros de uma casa vazia, e o Baixar PDF fica apagado;
# - o Restaurar traz a casa de volta, com o que esperava na tela junto; o Importar e o Começar do zero também saem dali.
# Casa e itens inventados.
import asyncio
import json
import os

from playwright.async_api import async_playwright

from base_e2e import CEP, App, open_more, add, check, waits, page, summary, shot
from support import spoils, kept, bad

CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Arroz de Exemplo"}, {"produto": "Feijão de Exemplo"}]}
NO = "Não consegui abrir os dados guardados. Nada foi apagado. Restaure um backup ou importe um arquivo."
CARD_ITEM = """() => { const c = document.getElementById('dadosAviso'), v = (e) => !!(e && e.getClientRects().length);
  const q = (s) => v(document.querySelector(s));
  return {tem: v(c), titulo: c.querySelector('h2').textContent.trim(), txt: document.getElementById('data-txt').textContent,
    botoes: [...c.querySelectorAll('button')].filter(v).map((b) => b.textContent.trim()), icones: [...c.querySelectorAll('button')].filter(v).every((b) => b.querySelector('svg')),
    primeiro: [...document.querySelectorAll('#v-lista .panel')].filter(v)[0] === c, abre: !!c.querySelector('.fold-btn'),
    comecar: q('#comecar'), banner: q('#banner-action'), itens: [...document.querySelectorAll('#wish li[data-k]')].length,
    sobra: document.documentElement.scrollWidth - innerWidth}; }"""
REL = """(tela) => { const v = (e) => !!(e && e.getClientRects().length), c = document.getElementById(tela === 'graficos' ? 'gr-body' : 'report-body'), a = document.getElementById('report-pdf');
  return {frase: (c.querySelector('.hint') || {textContent: ''}).textContent, zeros: c.querySelectorAll('.g-num, .g-svg, .report-header').length, tentar: v(c.querySelector('[data-tenta]')),
    pdf: [a.getAttribute('href'), getComputedStyle(a).opacity < .6], sobra: document.documentElement.scrollWidth - innerWidth}; }"""
DATA = """() => { const v = (e) => !!(e && e.getClientRects().length); const a = ['export-xlsx', 'export-json', 'export-of', 'export-bank'].map((i) => document.getElementById(i));
  return {aviso: v(document.getElementById('dadosNao')) ? document.querySelector('#dadosNao .sec-meta').textContent : '',
    baixar: a.filter((x) => x.getAttribute('href')).length, apagados: a.filter((x) => getComputedStyle(x).opacity < .6).length,
    criar: !document.getElementById('backup-create').disabled, sobra: document.documentElement.scrollWidth - innerWidth}; }"""


def cuts(app):
    return spoils(app.S, app.S.CONFIG)


def file(app):
    return kept(app.S, app.S.CONFIG)


def names(app):
    return [i["produto"] for i in app.saved_config()["lista"]]


async def came_back(p):
    for width, height, dark_tone in ((390, 844, True), (1280, 900, False)):
        with App(CFG, fetch=False) as app:
            name = app.S.store_version("importar", force=True)
            app.S.write_config(dict(app.saved_config(), lista=CFG["lista"] + [{"produto": "Depois da versão"}]))
            cuts(app)
            b, pg = await page(p, width, height, dark_tone=dark_tone, tap=width < 1000)
            await pg.goto(app.url)
            await waits(pg, "() => !document.getElementById('dadosAviso').hidden")
            v = await pg.evaluate(CARD_ITEM)
            d = app.S.datetime.strptime(name[7:22], "%Y%m%d-%H%M%S")
            check(v["titulo"] == "Os dados não abriram" and v["txt"] == f"O arquivo dos dados estragou. Voltei à versão de {d:%d/%m/%Y, %H:%M}. O que mudou depois dela se perdeu.",
                  f"[{width}] o aviso diz a que versão voltou ({v['txt']})")
            check(v["primeiro"] and v["botoes"] == ["Ver versões", "Entendi"] and v["icones"] and not v["abre"], f"[{width}] é o 1º cartão do Agora, com os dois botões, e não fecha pelo título ({v})")
            check(v["itens"] == 2 and not v["comecar"] and v["sobra"] <= 0, f"[{width}] a lista da versão, sem o Vamos começar ({v})")
            await shot(pg, f"dados-voltou-{width}")
            await pg.click("#data-see")
            await waits(pg, "() => document.querySelectorAll('#verLista li').length === 1")
            check((await pg.inner_text("#window-heading-txt")).strip() == "Versões anteriores", f"[{width}] o Ver versões abre a janela")
            await pg.keyboard.press("Escape")
            await waits(pg, "() => document.getElementById('window').hidden")
            await pg.click("#data-got-it")
            await waits(pg, "() => document.getElementById('dadosAviso').hidden")
            await pg.reload()
            await waits(pg, "() => document.querySelectorAll('#wish li[data-k]').length === 2")
            check(not (await pg.evaluate(CARD_ITEM))["tem"], f"[{width}] o Entendi tira o aviso, também depois de abrir de novo")
            check(not pg.errors, f"[{width}] sem erros na página {pg.errors}")
            await b.close()


async def did_not_open(p):
    for width, height, dark_tone in ((390, 844, False), (1280, 900, True)):
        with App(CFG, fetch=False) as app:
            app.S.create_backup()
            clipped = cuts(app)
            b, pg = await page(p, width, height, dark_tone=dark_tone, tap=width < 1000)
            await pg.goto(app.url)
            await waits(pg, "() => !document.getElementById('dadosAviso').hidden")
            v = await pg.evaluate(CARD_ITEM)
            check(v["txt"] == NO and v["botoes"] == ["Ver backups"] and v["primeiro"], f"[{width}] sem versão: o aviso com o Ver backups ({v})")
            check(not v["comecar"] and not v["banner"] and v["itens"] == 0 and v["sobra"] <= 0, f"[{width}] sem o Vamos começar nem o Salvar o CEP ({v})")
            await shot(pg, f"dados-nao-abriu-{width}")
            await add(pg, "Café de Exemplo")
            await waits(pg, "() => /por salvar/.test(document.getElementById('by-save').textContent)")
            check(file(app) == clipped, f"[{width}] o item posto espera na tela e nada é gravado por cima")
            await open_more(pg, "dados", width > 999)
            d = await pg.evaluate(DATA)
            check(d["aviso"].startswith(NO) and "ficam desligados" in d["aviso"], f"[{width}] em Dados, o porquê em cima ({d['aviso']})")
            check(d["baixar"] == 0 and d["apagados"] == 4 and not d["criar"] and d["sobra"] <= 0, f"[{width}] o Exportar e o Criar backup apagados ({d})")
            await pg.evaluate("() => window.scrollTo(0, 0)")
            await shot(pg, f"dados-nao-abriu-config-{width}")
            for screen in ("graficos", "relatorio"):
                await open_more(pg, screen, width > 999)
                await waits(pg, f"() => document.querySelector('#{'gr-body' if screen == 'graficos' else 'report-body'} [data-tenta]')")  # o Carregando… também é uma .hint
                r = await pg.evaluate(REL, screen)
                check(r["frase"] == app.S.DID_NOT_OPEN_TXT and r["zeros"] == 0 and r["tentar"] and r["sobra"] <= 0, f"[{width}] {screen}: o porquê, sem os zeros de uma casa vazia ({r})")
            check(r["pdf"] == [None, True], f"[{width}] o Baixar PDF apagado ({r['pdf']})")
            await shot(pg, f"dados-nao-abriu-relatorio-{width}")
            await open_more(pg, "dados", width > 999)
            await pg.click("#backup-see")
            await pg.click('#bkLista [data-bk="0"]')
            await pg.click('#bkLista [data-bk-sim="0"]')
            await waits(pg, "() => document.getElementById('window').hidden && document.getElementById('dadosAviso').hidden")
            await waits(pg, "() => document.getElementById('by-save').hidden")
            check(sorted(names(app)) == ["Arroz de Exemplo", "Café de Exemplo", "Feijão de Exemplo"], f"[{width}] o backup volta, com o que esperava na tela ({names(app)})")
            check(app.saved_config()["cep"] == CEP, f"[{width}] e o CEP da casa")
            d = await pg.evaluate(DATA)
            check(not d["aviso"] and d["baixar"] == 4 and d["criar"], f"[{width}] o Exportar e o Criar backup voltam ({d})")
            await open_more(pg, "relatorio", width > 999)
            await waits(pg, "() => document.querySelector('#report-body .report-header')")
            r = await pg.evaluate(REL, "relatorio")
            check(r["zeros"] > 1 and not r["frase"] and r["pdf"][0].startswith("api/relatorio.pdf?") and not r["pdf"][1], f"[{width}] e o Relatório, com o Baixar PDF ({r})")
            check(not pg.errors, f"[{width}] sem erros na página {pg.errors}")
            await b.close()


async def import_and_reset(p):
    with App(CFG, fetch=False) as app:
        exported = json.dumps(app.api("GET", "/api/exportar/lista.json"))
        cuts(app)
        b, pg = await page(p)
        await pg.goto(app.url)
        await waits(pg, "() => !document.getElementById('dadosAviso').hidden")
        await open_more(pg, "dados")
        await pg.set_input_files("#imp-file", {"name": "economia.json", "mimeType": "application/json", "buffer": exported.encode()})
        await waits(pg, "() => document.getElementById('dadosAviso').hidden")
        check(names(app) == ["Arroz de Exemplo", "Feijão de Exemplo"] and "importar" not in app.saved_config(), f"o Importar grava a casa de volta ({names(app)})")
        check(len(bad(app.S)) == 1, f"e a cópia do banco estragado continua ao lado ({bad(app.S)})")
        # de novo sem abrir: o Começar do zero
        cuts(app)
        await pg.reload()
        await waits(pg, "() => !document.getElementById('dadosAviso').hidden")
        await open_more(pg, "dados")
        await pg.click("#zeroBtn")
        t = await pg.inner_text("#zeroTxt")
        check("continua guardado" in t and "Versões" not in t, f"o Começar do zero não promete uma cópia que não há ({t})")
        await pg.click("#zero-yes")
        await waits(pg, "() => document.getElementById('dadosAviso').hidden && document.getElementById('zero-confirm').hidden")
        check(app.saved_config().get("lista", []) == [], "e a casa começa vazia")
        check(not pg.errors, f"sem erros na página {pg.errors}")
        await b.close()


async def without_bank(p):
    """Os dados que não passaram para o banco: o app segue nos arquivos de antes, e a aba Dados conta."""
    def before(S):  # a casa como estava numa versão
        cfg = S.load_config()
        S.DATABASE.forget()
        os.remove(S.DATABASE.file)
        with open(S.CONFIG, "w", encoding="utf-8") as f:
            json.dump(cfg, f)
        os.makedirs(os.path.join(S.DATABASE.file + ".montando", "x"))  # uma pasta no lugar do arquivo que o app monta
    for width, height, dark_tone in ((390, 844, False), (1280, 900, True)):
        with App(CFG, fetch=False, before=before) as app:
            b, pg = await page(p, width, height, dark_tone=dark_tone, tap=width < 1000)
            await pg.goto(app.url)
            await waits(pg, "() => document.querySelectorAll('#wish li[data-k]').length === 2")
            await add(pg, "Café de Exemplo")
            await waits(pg, "() => document.getElementById('by-save').hidden")
            await open_more(pg, "dados", width > 999)
            c = await pg.evaluate("""() => { const c = document.getElementById('semBanco'), t = [...document.querySelectorAll('#mp-dados .panel')].filter((x) => x.getClientRects().length);
              return {tem: t[0] === c, titulo: c.querySelector('h2').textContent.trim(), txt: c.querySelector('.sec-meta').textContent, sobra: document.documentElement.scrollWidth - innerWidth}; }""")
            check(c["tem"] and c["titulo"] == "Os dados não mudaram de lugar" and c["txt"].endswith("reinicie o EconomIA.") and c["sobra"] <= 0, f"[{width}] o cartão no alto de Dados ({c})")
            await shot(pg, f"dados-sem-banco-{width}")
            check(len(names(app)) == 3 and os.path.exists(app.S.CONFIG) and not os.path.exists(app.S.DATABASE.file), f"[{width}] e o módulo segue nos arquivos de antes ({names(app)})")
            check(not pg.errors, f"[{width}] sem erros na página {pg.errors}")
            await b.close()


async def main():
    async with async_playwright() as p:
        await came_back(p)
        await did_not_open(p)
        await import_and_reset(p)
        await without_bank(p)
    summary()


asyncio.run(main())
