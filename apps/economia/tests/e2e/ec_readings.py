# O que a IA leu, os backups e as versões, com a API de mentira (o fake_api.py: a página do add-on servida pelo próprio
# Chromium, sem servidor nem porta): a mensagem colada, o encarte e os cupons do app voltam lidos (ou com o erro da
# leitura), o Encontrar lojas acompanha o teste e oferece o Buscar, e as janelas Backups e Versões anteriores restauram
# (ou dizem por que não). O ec_read_ai confere a leitura com o servidor de verdade (no Windows, ele cai no microfone).
import asyncio

from playwright.async_api import async_playwright

from fake_api import open_addon, in_order
from base_e2e import open_more, check, waits, close_dialog, new_entry, code_png, summary

PHOTO = {"name": "foto.png", "mimeType": "image/png", "buffer": code_png("7891000100103", module=2, background=(300, 220))}
IS_READING = (200, {"status": "lendo"})


async def text(pg, sel):
    return (await pg.text_content(sel) or "").strip()


async def main():
    async with async_playwright() as p:
        b, pg, api = await open_addon(p, "vazio")

        # ----- a mensagem colada: lendo, depois os itens; outra vez, o erro da IA -----
        api.responses["POST api/ler-lista"] = (200, {"id": "L1"})
        api.responses["GET api/ler-lista"] = in_order(IS_READING, (200, {"status": "pronto", "itens": [{"produto": "Leite integral", "quantidade": "2"}, {"produto": "Pão de forma"}]}),
                                                      (200, {"status": "erro", "erro": "A IA não entendeu a mensagem."}))
        await new_entry(pg)
        await pg.click("#text-btn")
        await pg.fill("#fotoTxt", "2 leites integrais e pão de forma")
        await pg.click("#photo-read")
        check(await text(pg, "#photo-msg") == "A IA está lendo…", "a mensagem vai para a IA")
        await waits(pg, "() => document.querySelectorAll('#photo-items li').length === 2", 12000)
        names = await pg.locator("#photo-items textarea").evaluate_all("(ts) => ts.map((t) => t.value)")
        check(names == ["Leite integral", "Pão de forma"] and (await text(pg, "#photo-msg")).startswith("Achei 2 itens."), f"a IA leu os itens ({names})")
        await pg.click("#photo-read")
        await waits(pg, "() => document.getElementById('photo-msg').textContent === 'A IA não entendeu a mensagem.'", 12000)
        check(await pg.locator("#photo-read").is_enabled(), "o erro da leitura aparece, e dá para tentar de novo")
        await pg.click("#text-btn")  # O quadrinho fecha a caixa (sem o Fechar)
        check(await pg.locator("#photo-box").is_hidden(), "o Colar mensagem fecha no mesmo quadrinho")
        await close_dialog(pg)

        # ----- o encarte: as ofertas lidas e os itens que ganharam preço; depois, nenhuma oferta legível -----
        api.responses["POST api/ler-encarte"] = (200, {"id": "E1"})
        api.responses["GET api/ler-lista"] = in_order(IS_READING, (200, {"status": "pronto", "ofertas": 3, "loja": "Mercado Vale", "precos": ["Leite integral"]}),
                                                      (200, {"status": "pronto", "ofertas": 0, "loja": "Mercado Vale", "precos": []}))
        await pg.click('.tabbar [data-view="ofertas"]')
        await pg.set_input_files("#flyer-file", PHOTO)
        await waits(pg, "() => document.querySelectorAll('#flyer-prev img').length === 1")
        await pg.fill("#flyer-store", "Mercado Vale")
        await pg.click("#flyer-read")
        check((await text(pg, "#flyer-msg")).startswith("A IA está lendo a foto do encarte"), "o encarte vai para a IA")
        await waits(pg, "() => document.getElementById('flyer-msg').textContent.startsWith('Li ')", 12000)
        check(await text(pg, "#flyer-msg") == "Li 3 ofertas do Mercado Vale. 1 item da sua lista ganhou preço: Leite integral.", f"as ofertas lidas ({await text(pg, '#flyer-msg')})")
        check(await pg.locator("#flyer-prev img").count() == 0, "a foto sai depois de lida")
        await pg.set_input_files("#flyer-file", PHOTO)
        await waits(pg, "() => document.querySelectorAll('#flyer-prev img').length === 1")
        await pg.click("#flyer-read")
        await waits(pg, "() => document.getElementById('flyer-msg').textContent === 'Não achei ofertas legíveis do Mercado Vale.'", 12000)
        check(True, "sem ofertas legíveis, ele diz")

        # ----- os cupons do app: lidos; depois, o erro -----
        api.responses["GET api/ler-lista"] = in_order(IS_READING, (200, {"status": "pronto", "cupons": [{"loja": "Farmácia Azul", "beneficio": "10% em vitaminas", "codigo": "VITA10", "valido_ate": "2026-12-20"}]}),
                                                      (200, {"status": "erro", "erro": "Não achei cupons nesse print."}))
        await open_more(pg, "lojas")
        await pg.set_input_files("#coupon-file", PHOTO)
        await waits(pg, "() => document.querySelectorAll('#coupon-prev img').length === 1")
        await pg.click("#coupon-read")
        await waits(pg, "() => document.querySelectorAll('#coupon-items li').length === 1", 12000)
        li = await text(pg, "#coupon-items li")
        check("VITA10" in li and "Até 20/12" in li, f"o cupom lido, com o código e a validade ({li})")
        await pg.click("#coupon-read")
        await waits(pg, "() => document.getElementById('coupon-msg').textContent === 'Não achei cupons nesse print.'", 12000)
        check(True, "o erro da leitura dos cupons aparece")

        # ----- o Encontrar lojas: acompanha o teste e oferece o Buscar -----
        api.responses["POST api/lojas-mapa/atualizar"] = (200, {"ok": True, "msg": "Achei 12 lojas."})
        api.responses["GET api/lojas-mapa/teste"] = in_order((200, {"rodando": True, "etapa": "testes", "loja": "Mercado Vale", "atual": 1, "total": 3}),
                                                            (200, {"rodando": True, "etapa": "clubes", "loja": "Farmácia Azul"}),
                                                            (200, {"rodando": False, "resumo": "9 com preço."}))
        await open_more(pg, "casa")
        await pg.click("#find-stores")
        await waits(pg, "() => document.getElementById('where-msg').textContent.includes('Testando o preço de cada loja: Mercado Vale (1 de 3)')", 12000)
        check(True, "o andamento do teste, loja por loja")
        await waits(pg, "() => document.getElementById('where-msg').textContent.includes('Procurando os benefícios do clube: Farmácia Azul')", 12000)
        await waits(pg, "() => !!document.querySelector('#where-msg [data-buscar-ja]')", 12000)
        check((await text(pg, "#where-msg")).startswith("Achei 12 lojas. 9 com preço."), f"o resumo no fim ({await text(pg, '#where-msg')})")
        before = len([c for m, c in api.requests if m == "POST" and c == "api/buscar"])
        await pg.click("#where-msg [data-buscar-ja]")
        await pg.wait_for_timeout(500)
        check(len([c for m, c in api.requests if m == "POST" and c == "api/buscar"]) == before + 1, "o Buscar já da mensagem começa a busca")

        # ----- os Backups e as Versões anteriores -----
        api.responses["GET api/backups"] = (200, {"disponivel": True, "backups": [{"nome": "economia-2026-11-30.zip", "quando": "2026-11-30T10:00:00-03:00", "tamanho": 20480}]})
        api.responses["POST api/backup/restaurar"] = (500, {"erro": "O backup está corrompido."})
        await open_more(pg, "dados")
        await pg.click("#backup-see")
        await waits(pg, "() => !!document.querySelector('#bkLista li')")
        li = await text(pg, "#bkLista li")
        check("30/11/2026 às 10:00" in li and "20 KB · economia-2026-11-30.zip" in li, f"o backup na janela ({li})")
        await pg.click("#bkLista [data-bk]")
        check("Restaurar este backup?" in await text(pg, "#bkLista li"), "Restaurar pergunta antes")
        await pg.click("#bkLista [data-bk-nao]")
        check(await pg.locator("#bkLista [data-bk-sim]").count() == 0, "o Cancelar volta à linha")
        await pg.click("#bkLista [data-bk]")
        await pg.click("#bkLista [data-bk-sim]")
        await waits(pg, "() => document.getElementById('window-body').textContent.includes('O backup está corrompido.')")
        check(True, "o backup que não restaura diz por quê")
        await pg.click("#window-x")
        cfg = dict(api.state["config"], lista=[{"produto": "Arroz agulhinha"}])
        api.responses["GET api/versoes"] = (200, {"versoes": [{"nome": "v1", "quando": "2026-12-01T09:30:00-03:00", "motivo": "automática", "itens": 1, "cep": "01001000"}]})
        api.responses["POST api/versoes/restaurar"] = (200, {"config": cfg})
        await pg.click("#see-btn")
        await waits(pg, "() => !!document.querySelector('#verLista li')")
        check("automática · 1 item · CEP 01001000" in await text(pg, "#verLista li"), "a versão na janela, com o porquê, os itens e o CEP")
        await pg.click("#verLista [data-ver]")
        await pg.click("#verLista [data-ver-nao]")
        await pg.click("#verLista [data-ver]")
        await pg.click("#verLista [data-ver-sim]")
        await waits(pg, "() => document.getElementById('window').hidden")
        check(await pg.evaluate("() => !document.getElementById('toast').hidden && document.getElementById('toast').textContent") == "Versão restaurada", "Versão restaurada")
        await pg.click('.tabbar [data-view="lista"]')
        check("Arroz agulhinha" in await text(pg, "#wish"), "a lista volta como era na versão")
        check(pg.errors == [], f"sem erros na página ({pg.errors})")
        await b.close()
    summary()


if __name__ == "__main__":
    asyncio.run(main())
