# Só quem administra o Home Assistant importa, restaura e apaga tudo.
# - quem não administra não vê o Importar, as Versões anteriores, o Começar do zero, o Ver backups nem o Importar lista do Vamos
#   começar; o Criar backup, sozinho, fica como os outros botões da aba; o aviso dos dados que não abriram diz a quem pedir;
# - quem administra, e quando o app não sabe quem é, vê tudo; aí o servidor confere, e a tela mostra a frase dele;
# - o .json do Exportar é juntado à lista pela tela: com a recusa, nada entra;
# - as chaves da casa (1.174.0): quem não administra vê o estado, testa e muda as opções, sem os campos e os botões de mexer.
# O Home Assistant e o app ficam na mesma origem, como no Ingress. Casa, pessoas e itens inventados.
import asyncio
import json

from playwright.async_api import async_playwright

from base_e2e import CEP, App, HAFalso, abrir_fontes, abrir_mais, check, espera, resumo, shot
from apoio import estraga
from quem_abre import CASA, fecha, na_casa

CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Arroz de Exemplo"}, {"produto": "Feijão de Exemplo"}]}
TODOS = ["Exportar", "Backup na pasta share", "Tabelas", "Importar", "Versões anteriores", "Onde ficam os dados", "Começar do zero"]
SO = "Só quem administra "
PEDE = "Quem administra pode restaurar uma versão."
DADOS = """() => { const v = (e) => !!(e && e.getClientRects().length), q = (s) => [...document.querySelectorAll(s)].filter(v);
  const c = document.getElementById('bkCriar'), s = c.closest('section'), e = getComputedStyle(s), p = parseFloat(e.paddingLeft) + parseFloat(e.borderLeftWidth), r = c.getBoundingClientRect(), k = s.getBoundingClientRect();
  return {cartoes: q('#mp-dados > section').map((x) => x.querySelector('h2').textContent.trim()), bk: q('#bkCriar, #bkVer').map((x) => x.textContent.trim()),
    texto: document.getElementById('mp-dados').innerText, largura: Math.round(r.width), dentro: Math.round(k.width - 2 * p), direita: Math.round(k.right - p - r.right),
    aviso: v(document.getElementById('dadosNao')) ? document.querySelector('#dadosNao .sec-meta').textContent : '', sobra: document.documentElement.scrollWidth - innerWidth}; }"""
AGORA = """() => { const v = (e) => !!(e && e.getClientRects().length), c = document.getElementById('dadosAviso');
  return {txt: v(c) ? document.getElementById('dadosTxt').textContent : '', botoes: [...c.querySelectorAll('button')].filter(v).map((b) => b.textContent.trim()), linha: v(c.querySelector('.row-form')),
    comecar: [...document.querySelectorAll('#comecar button')].filter(v).map((b) => b.textContent.trim()), sobra: document.documentElement.scrollWidth - innerWidth}; }"""


def casa(app):
    return [i["produto"] for i in app.config_salva().get("lista", [])]


async def os_cartoes(p, app):
    for largura, altura, escuro in ((320, 700, False), (390, 844, True), (1280, 900, False)):
        for usuario, dono in (({"id": "u-beto", "is_admin": False}, False), ({"id": "u-ana", "is_admin": True}, True), (None, True)):
            if usuario is None and largura != 390:
                continue
            b, pg, fr = await na_casa(p, app, usuario, (usuario or CASA[0])["id"], largura, altura, escuro)
            quem = "quem administra" if usuario and dono else "sem saber quem é" if dono else "quem não administra"
            await abrir_mais(fr, "dados", largura > 999)
            d = await fr.evaluate(DADOS)
            check(d["cartoes"] == (TODOS if dono else ["Exportar", "Backup na pasta share", "Tabelas", "Onde ficam os dados"]), f"[{largura}] {quem}: os cartões ({d['cartoes']})")
            check(d["bk"] == (["Criar backup", "Ver backups"] if dono else ["Criar backup"]) and d["sobra"] <= 0, f"[{largura}] {quem}: os botões do Backup ({d['bk']})")
            if not dono:
                falta = [t for t in ("Importar", "Versões anteriores", "Apagar tudo", "Ver backups") if t in d["texto"]]
                check(not falta, f"[{largura}] nada na aba fala do que a pessoa não vê ({falta})")
                check(d["largura"] == (280 if largura > 999 else d["dentro"]) and d["direita"] == 0, f"[{largura}] o Criar backup sozinho, como os outros botões ({d['largura']} de {d['dentro']}, {d['direita']} à direita)")
                await shot(pg, f"quem-administra-{largura}")
            check(not pg.erros, f"[{largura}] sem erros na página {pg.erros}")
            await fecha(b, pg)


async def o_servidor_recusa(p, app):
    """Sem saber quem é, os botões aparecem; o servidor diz não, e a tela mostra a frase dele, sem mudar nada."""
    outra = {"lista": [{"produto": "Detergente de Exemplo"}]}
    arq = {"name": "economia.json", "mimeType": "application/json", "buffer": json.dumps(outra).encode()}
    versao = app.api("POST", "/api/versoes/guardar", {"motivo": "limpar"})["nome"]
    check(bool(versao), "há uma versão para restaurar")
    antes = casa(app)
    b, pg, fr = await na_casa(p, app, None, "u-beto")
    await abrir_mais(fr, "dados")
    await fr.set_input_files("#impArq", arq)
    await espera(fr, "() => document.getElementById('impMsg').textContent !== ''")
    check(await fr.text_content("#impMsg") == SO + "importa dados." and await fr.locator("#impMsg.err").count() == 1, f"o .json: a frase do servidor ({await fr.text_content('#impMsg')})")
    await fr.evaluate("() => { document.getElementById('impMsg').textContent = ''; }")
    await fr.set_input_files("#impArq", {"name": "lista.xlsx", "mimeType": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "buffer": b"PK"})
    await espera(fr, "() => document.getElementById('impMsg').textContent !== ''")
    check(await fr.text_content("#impMsg") == SO + "importa dados.", "a planilha: a mesma frase")
    await fr.click("#zeroBtn")
    await fr.click("#zeroSim")
    await espera(fr, "() => document.getElementById('zeroMsg').textContent !== ''")
    check(await fr.text_content("#zeroMsg") == SO + "apaga tudo.", f"o Apagar tudo ({await fr.text_content('#zeroMsg')})")
    await fr.click("#verBtn")
    await fr.click('#verLista [data-ver="0"]')
    await fr.click('#verLista [data-ver-sim="0"]')
    await espera(fr, "() => !!document.querySelector('#jnCorpo .hint.err')")
    check(await fr.text_content("#jnCorpo .hint.err") == SO + "restaura uma cópia.", "o Restaurar de uma versão")
    check(casa(app) == antes and await fr.evaluate("() => document.querySelectorAll('#wish li[data-k]').length") == 2, f"e a lista continua a mesma ({casa(app)})")
    check(not pg.erros, f"sem erros na página {pg.erros}")
    await fecha(b, pg)
    # quem administra importa
    b, pg, fr = await na_casa(p, app, {"id": "u-ana", "is_admin": True}, "u-ana")
    await abrir_mais(fr, "dados")
    await fr.set_input_files("#impArq", arq)
    await espera(fr, "() => /entrou na lista/.test(document.getElementById('impMsg').textContent)")
    await espera(fr, "() => document.getElementById('toast').textContent === 'Lista importada'")
    check(casa(app) == antes + ["Detergente de Exemplo"], f"quem administra importa ({casa(app)})")
    await fecha(b, pg)


async def o_agora(p):
    for usuario in ({"id": "u-beto", "is_admin": False}, {"id": "u-ana", "is_admin": True}):
        dono, ha = usuario["is_admin"], HAFalso()
        ha.usuarios = CASA
        with App({}, buscar=False, ha=ha) as app:  # a casa nova: o Vamos começar
            b, pg, fr = await na_casa(p, app, usuario, usuario["id"], 320, 700)
            await espera(fr, "() => !document.getElementById('comecar').hidden")
            v = await fr.evaluate(AGORA)
            check(v["comecar"] == ["Salvar o CEP", "Adicionar item"] + (["Importar lista"] if dono else []) and v["sobra"] <= 0, f"Vamos começar, administra {dono}: {v}")
            await fecha(b, pg)
        ha = HAFalso()
        ha.usuarios = CASA
        with App(CFG, buscar=False, ha=ha) as app:  # os dados que não abriram, sem nenhuma versão
            inteiro = app.config_salva()
            estraga(app.S, app.S.CONFIG)
            b, pg, fr = await na_casa(p, app, usuario, usuario["id"])
            await espera(fr, "() => !document.getElementById('dadosAviso').hidden")
            v = await fr.evaluate(AGORA)
            como = "Restaure um backup ou importe um arquivo." if dono else PEDE
            check(v["txt"] == "Não consegui abrir os dados guardados. Nada foi apagado. " + como and v["botoes"] == (["Ver backups"] if dono else []) and v["linha"] == dono, f"não abriram, administra {dono}: {v}")
            await shot(pg, f"quem-administra-nao-abriu-{'ana' if dono else 'beto'}")
            await abrir_mais(fr, "dados")
            d = await fr.evaluate(DADOS)
            check(como in d["aviso"] and "ficam desligados" in d["aviso"], f"e em Dados ({d['aviso']})")
            # com uma versão boa: o app já voltou a ela
            app.S.gravar_config(inteiro, troca=True)
            app.api("GET", "/api/estado")  # o servidor vê que voltou a abrir
            app.S.guardar_versao("importar", forcar=True)
            estraga(app.S, app.S.CONFIG)
            await fecha(b, pg)
            b, pg, fr = await na_casa(p, app, usuario, usuario["id"])
            await espera(fr, "() => !document.getElementById('dadosAviso').hidden")
            v = await fr.evaluate(AGORA)
            check("Voltei à versão" in v["txt"] and v["botoes"] == (["Ver versões", "Entendi"] if dono else ["Entendi"]), f"voltou a uma versão, administra {dono}: {v}")
            await fecha(b, pg)


CHAVES = """() => { const v = (e) => !!(e && e.getClientRects().length), f = document.getElementById('fontes'), s = f.closest('section');
  return {botoes: [...f.querySelectorAll('.row-form button, .row-form a')].filter(v).map((b) => b.id), campos: [...f.querySelectorAll('input.field, details')].filter(v).map((b) => b.id),
    chaves: [...f.querySelectorAll('.switch')].filter(v).map((b) => b.id), estado: document.getElementById('bSt').textContent, dica: v(document.getElementById('fontesAdm')),
    diz: document.getElementById('fontesAdm').textContent, ml: document.getElementById('mlSt').textContent, sobra: document.documentElement.scrollWidth - innerWidth}; }"""
DICA = SO + "muda as chaves e as contas da casa."


async def as_chaves(p, app):
    S, linhas = app.S, ("shopee", "ali", "serp", "google", "brave", "insta")
    S.grava_segredos({})
    b, pg, fr = await na_casa(p, app, {"id": "u-beto", "is_admin": False}, "u-beto")
    await abrir_mais(fr, "integracoes")
    await abrir_fontes(fr, *linhas)
    v = await fr.evaluate(CHAVES)
    check(v["botoes"] == [] and v["campos"] == [] and v["dica"] and v["diz"] == DICA and v["estado"] == "Desligado.", f"sem nenhuma chave, só o estado e a dica: {v}")
    await fecha(b, pg)
    S.grava_segredos({"serpapi": {"key": "serp-inventada"}, "brave": {"key": "brave-inventada"}, "google": {"key": "google-inventada"},
                      "ml": {"app_id": "123456", "secret": "ml-inventada", "url_retorno": "https://www.exemplo.com"}})
    for largura, altura, escuro in ((320, 700, False), (390, 844, True), (1280, 900, False)):
        b, pg, fr = await na_casa(p, app, {"id": "u-beto", "is_admin": False}, "u-beto", largura, altura, escuro)
        await abrir_mais(fr, "integracoes", largura > 999)
        await fr.click("#h-fontes")
        await espera(fr, "() => document.getElementById('fontesAdm').getClientRects().length > 0")
        await shot(pg, f"quem-administra-chaves-{largura}")
        await abrir_fontes(fr, *linhas, "ml")
        await espera(fr, "() => document.getElementById('bSt').textContent === 'Ligado.'")
        v = await fr.evaluate(CHAVES)
        check(sorted(v["botoes"]) == ["bTestar", "gTestar", "mlTestar", "spTestar"] and v["campos"] == [], f"[{largura}] quem não administra só testa as guardadas: {v['botoes']} {v['campos']}")
        check(sorted(v["chaves"]) == ["opSair", "spAmazon", "spMl", "spShopping"], f"[{largura}] as opções continuam ({v['chaves']})")
        check(v["dica"] and v["ml"] == "Falta autorizar." and v["sobra"] <= 0, f"[{largura}] a dica e o estado do Mercado Livre ({v['ml']}, sobra {v['sobra']})")
        if largura == 390:
            await fr.click("#spAmazon")
            await espera(fr, "() => !document.getElementById('spAmazon').checked")
            for _ in range(80):
                if S.segredos()["serpapi"].get("amazon") is False:
                    break
                await pg.wait_for_timeout(50)
            check(S.segredos()["serpapi"].get("amazon") is False and S.segredos()["serpapi"]["key"] == "serp-inventada", "a opção do SerpApi grava, e a chave fica")
        check(not pg.erros, f"[{largura}] sem erros na página {pg.erros}")
        await fecha(b, pg)
    # quem administra tem tudo
    b, pg, fr = await na_casa(p, app, {"id": "u-ana", "is_admin": True}, "u-ana")
    await abrir_mais(fr, "integracoes")
    await abrir_fontes(fr, *linhas, "ml")
    await espera(fr, "() => document.getElementById('bSt').textContent === 'Ligado.'")
    v = await fr.evaluate(CHAVES)
    check({"bSalvar", "bTestar", "bApagar", "mlAutorizar", "mlConectar", "shSalvar", "shTestar"} <= set(v["botoes"]) and "shApagar" not in v["botoes"] and {"bKey", "gComo", "mlComo", "mlCodigo"} <= set(v["campos"]) and not v["dica"],
          f"quem administra: {v['botoes']} {v['campos']}")
    await fr.click("#bApagar")
    await espera(fr, "() => document.getElementById('toast').textContent === 'Chave do Brave apagada'")
    check("brave" not in S.segredos(), "e apaga a chave")
    await fecha(b, pg)
    # sem saber quem é, os campos aparecem; o servidor recusa, e a tela mostra a frase dele
    b, pg, fr = await na_casa(p, app, None, "u-beto")
    await abrir_mais(fr, "integracoes")
    await abrir_fontes(fr, "google", "brave", "ml")
    await espera(fr, "() => document.getElementById('gSt').textContent.startsWith('Ligada')")
    await fr.fill("#bKey", "brave-do-beto")
    await fr.click("#bSalvar")
    await espera(fr, "() => /administra/.test(document.getElementById('bSt').textContent)")
    check(await fr.text_content("#bSt") == DICA, "o Salvar: a frase do servidor")
    await fr.click("#gApagar")
    await espera(fr, "() => /administra/.test(document.getElementById('toast').textContent)")
    check(await fr.text_content("#toast") == DICA, "o Apagar também")
    await fr.fill("#mlCodigo", "TG-abc123")
    await fr.click("#mlConectar")
    await espera(fr, "() => /administra/.test(document.getElementById('mlSt').textContent)")
    check(await fr.text_content("#mlSt") == DICA, "e o Conectar do Mercado Livre")
    check("brave" not in S.segredos() and S.segredos()["google"] == {"key": "google-inventada"}, "e nada mudou")
    check(not pg.erros, f"sem erros na página {pg.erros}")
    await fecha(b, pg)


async def main():
    ha = HAFalso()
    ha.usuarios = CASA
    async with async_playwright() as p:
        with App(CFG, buscar=False, ha=ha) as app:
            await os_cartoes(p, app)
            await o_servidor_recusa(p, app)
            await as_chaves(p, app)
        await o_agora(p)
    resumo()


asyncio.run(main())
