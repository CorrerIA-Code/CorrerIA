"""As anotações do MemorIA na ficha. Um MemorIA de mentira (o share/memoria/integracao.json pelo INV_MEMORIA, a rota das anotações com a chave): o
cartão MemorIA em Integrações só aparece com o arquivo, a chave começa desligada e, ligada, a ficha de um item da casa mostra os blocos ligados a
ele, com a última folha no papel do bloco (1.156.0 e 1.157.0); um item sem bloco diz como ligar. Blocos e textos inventados."""
import json
import os
import tempfile
import threading
from urllib.parse import quote
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from e2e_lib import OVERFLOW, main

KEY = "chave-de-teste-memoria"
# O botão de adicionar de uma seção: a cor (e a de um .btn de prova no mesmo lugar), a largura, a da seção e a altura
SECTION_BUTTON = """(sel) => { const b = document.querySelector(sel), box = b.parentElement, t = document.createElement('button'); t.className = 'btn'; t.textContent = 'x';
  box.appendChild(t); const ref = getComputedStyle(t).backgroundColor; t.remove(); const cs = getComputedStyle(box);
  return [getComputedStyle(b).backgroundColor, ref, Math.round(b.getBoundingClientRect().width), Math.round(box.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight)),
    Math.round(b.getBoundingClientRect().height), b.classList.contains('new-button'), !!b.querySelector('use[href="#i-plus"]')]; }"""


class FakeMemoria(BaseHTTPRequestHandler):
    requests, by_item = [], {}

    def log_message(self, *a):
        pass

    def do_GET(self):
        item = self.path.split("item=", 1)[-1]
        type(self).requests.append((self.path, self.headers.get("Authorization")))
        ok = self.headers.get("Authorization") == "Bearer " + KEY
        datum = json.dumps({"versao": "1.89.0", "ligado": True, "anotacoes": type(self).by_item.get(item, [])} if ok else {"erro": "chave"}).encode()
        self.send_response(200 if ok else 401)
        self.send_header("Content-Length", str(len(datum)))
        self.end_headers()
        self.wfile.write(datum)


BLOCKS = "[...document.querySelectorAll('dialog.sheet [data-slot=item-anotacoes] .note-down')].map(li => [li.querySelector('.atx b').textContent.trim(), li.querySelector('.page-sheet') ? li.querySelector('.page-sheet').className : ''])"


async def body(r, p):
    mem = ThreadingHTTPServer(("127.0.0.1", 0), FakeMemoria)
    threading.Thread(target=mem.serve_forever, daemon=True).start()
    file = os.path.join(tempfile.mkdtemp(prefix="inv-mem-"), "integracao.json")
    with open(file, "w", encoding="utf-8") as f:
        json.dump({"app": "memoria", "nome": "MemorIA", "versao": "1.89.0", "url": f"http://127.0.0.1:{mem.server_address[1]}",
                   "chave": KEY, "anotacoes": "/api/integracao/anotacoes", "painel": "/app/memoria_dev"}, f)
    r.start(env={"INV_MEMORIA": file})
    home = [i for i in r.data()["items"] if not i.get("archived")][:2]
    with_, without = home[0], home[1]
    # Um bem inventado
    _st, _h, area = r.app.request("POST", "api/rooms", {"kind": "bens"})
    _st, _h, created = r.app.request("POST", "api/items", {"room": area["room"]["id"], "name": "Carro de teste", "cat": "veiculos"})
    well = created.get("item") or created
    FakeMemoria.by_item = {with_["id"]: [
        {"bloco_id": "b-manut", "bloco": "Manutenção", "cor": "azul", "folhas": 3, "titulo": "Filtro", "texto": "Trocar a cada 6 meses\nAna comprou o refil",
         "atualizada": "2026-11-20T10:00:00-03:00", "papel": "quadriculado", "letra": "normal"},
        {"bloco_id": "b-ideias", "bloco": "Ideias da Ana", "cor": "rosa", "folhas": 1, "texto": "Pintar de azul", "papel": "liso"}],
        well["id"]: [{"bloco_id": "b-carros", "bloco": "Carros", "cor": "verde", "folhas": 1, "texto": "Revisão em março", "papel": "pautado"}]}
    b = await r.browser(p)

    ctx, pg = await r.page(b, "cel", "light")
    await r.open(pg, "#/config/integracoes", "#p-memoria-app")
    r.eq((await pg.text_content("#p-memoria-app h2")).strip(), "MemorIA", "o cartão MemorIA em Integrações")
    r.check(not await pg.is_checked('[data-input="memoria-on"]'), "de início, desligado (De início, o básico)")
    await r.open(pg, f"#/i/{with_['id']}", "dialog.sheet h1")
    r.eq(await pg.locator('dialog.sheet [data-slot="item-anotacoes"]').count(), 0, "desligado, a ficha não tem as anotações")
    await pg.keyboard.press("Escape")
    await r.open(pg, "#/config/integracoes", "#p-memoria-app")
    await pg.click('label.switch:has([data-input="memoria-on"])')
    await pg.wait_for_function("() => document.querySelector('[data-input=\"memoria-on\"]').checked")
    await r.shot(pg, "integracoes")
    await pg.wait_for_timeout(300)
    r.eq(r.data()["settings"]["memoria"], True, "a chave liga no servidor")
    await ctx.close()

    for size, scheme in (("cel", "dark"), ("pc", "light")):
        tag = f"[{size} {scheme}]"
        ctx, pg = await r.page(b, size, scheme)
        await r.open(pg, f"#/i/{with_['id']}", 'dialog.sheet [data-slot="item-anotacoes"] .note-down')
        r.eq((await pg.text_content('dialog.sheet [data-slot="item-anotacoes"] h3')).strip(), "Anotações no MemorIA", f"{tag} o título")
        blocks = await pg.evaluate(BLOCKS)
        r.eq([x[0] for x in blocks], ["Manutenção", "Ideias da Ana"], f"{tag} os blocos ligados ao item")
        r.check("paper-quadriculado" in blocks[0][1] and " normal" in blocks[0][1], f"{tag} a folha no papel e na letra do bloco ({blocks[0][1]})")
        r.check("paper-liso" in blocks[1][1], f"{tag} o liso ({blocks[1][1]})")
        r.check("3 folhas" in await pg.text_content("dialog.sheet .note-down .atx"), f"{tag} quantas folhas")
        r.check("Ana comprou o refil" in await pg.text_content("dialog.sheet .note-down .page-sheet"), f"{tag} o texto da última folha")
        r.check(await pg.evaluate(OVERFLOW), f"{tag} sem rolagem para o lado")
        await pg.locator('dialog.sheet [data-slot="item-anotacoes"]').scroll_into_view_if_needed()
        await r.shot(pg, f"ficha-{size}-{scheme}")
        await pg.keyboard.press("Escape")
        await r.open(pg, f"#/i/{without['id']}", 'dialog.sheet [data-slot="anotacoes-lista"] p')
        r.check("Nenhum bloco ligado" in await pg.text_content('dialog.sheet [data-slot="anotacoes-lista"]'), f"{tag} sem bloco, diz como ligar")
        await pg.keyboard.press("Escape")
        await r.open(pg, f"#/i/{well['id']}", 'dialog.sheet [data-slot="item-anotacoes"] .note-down')
        r.eq([x[0] for x in await pg.evaluate(BLOCKS)], ["Carros"], f"{tag} 1.172.2: num bem também, os blocos ligados a ele")
        await ctx.close()
    # Um item com muitas anotações: as dez mais novas e o Ver todas, que traz o resto
    FakeMemoria.by_item[well["id"]] = [{"bloco_id": f"b-{i}", "bloco": f"Revisão {i}", "cor": "verde", "folhas": 1, "texto": f"Óleo da revisão {i}"} for i in range(40)]
    ctx, pg = await r.page(b, "cel", "light")
    await r.open(pg, f"#/i/{well['id']}", 'dialog.sheet [data-act="anotacoes-todas"]')
    r.eq(len(await pg.evaluate(BLOCKS)), 10, "muitas anotações: as dez primeiras")
    r.eq((await pg.text_content('dialog.sheet [data-act="anotacoes-todas"]')).strip(), "Ver todas (40)", "e quantas são")
    await pg.click('dialog.sheet [data-act="anotacoes-todas"]')
    r.eq([x[0] for x in await pg.evaluate(BLOCKS)][-1], "Revisão 39", "o Ver todas mostra até a última")
    r.eq(await pg.locator('dialog.sheet [data-act="anotacoes-todas"]').count(), 0, "e sai da tela")
    r.check(await pg.evaluate(OVERFLOW), "sem rolagem para o lado")
    await ctx.close()
    # Sem a tela do MemorIA, sem a Nova folha; com ela (MemorIA 1.98.0), a Nova folha abre a janela de lá num quadro, com o id e o nome do item, e a
    # lista vem de novo depois de salvar
    ctx, pg = await r.page(b, "cel", "light", without_csp=True)
    await r.open(pg, f"#/i/{without['id']}", 'dialog.sheet [data-slot="anotacoes-lista"] p')
    r.eq(await pg.locator('dialog.sheet [data-act="folha-nova"]').count(), 0, "1.169.0: sem a tela do MemorIA, sem a Nova folha")
    await ctx.close()
    screen = "/api/hassio_ingress/MemTeste_123"
    with open(file, "w", encoding="utf-8") as f:
        json.dump({"app": "memoria", "nome": "MemorIA", "versao": "1.98.0", "url": f"http://127.0.0.1:{mem.server_address[1]}",
                   "chave": KEY, "anotacoes": "/api/integracao/anotacoes", "painel": "/app/memoria_dev", "tela": screen}, f)
    ctx, pg = await r.page(b, "cel", "light", without_csp=True)
    await r.open(pg, f"#/i/{without['id']}", 'dialog.sheet [data-act="folha-nova"]')
    r.eq((await pg.text_content('dialog.sheet [data-act="folha-nova"]')).strip(), "Nova folha", "1.169.0: a Nova folha nas Anotações no MemorIA")
    r.check("Nenhuma anotação deste item ainda." in await pg.text_content('dialog.sheet [data-slot="anotacoes-lista"]'), "1.169.0: sem bloco, sem o como ligar (a Nova folha liga)")
    await pg.locator('dialog.sheet [data-act="folha-nova"]').scroll_into_view_if_needed()
    # A Nova folha no botão de sempre, na largura da seção
    bg, ref, bw, wid, bh, new_one, more = await pg.evaluate(SECTION_BUTTON, 'dialog.sheet [data-act="folha-nova"]')
    r.check(bg == ref and bg != "rgb(200, 60, 10)" and not new_one, f"1.186.0: a Nova folha na cor de um botão de sempre ({bg})")
    r.check(abs(bw - wid) <= 1 and bh == 50 and more, f"1.186.0: na largura da seção, com o +, da altura de sempre ({bw} de {wid}, {bh})")
    await r.shot(pg, "nova-folha")
    before = len(FakeMemoria.requests)
    await pg.click('dialog.sheet [data-act="folha-nova"]')
    await pg.wait_for_selector("dialog.rv-board iframe")
    safe = "-_.!~*'()"
    awaited = f"{screen}/?novo=folha&janela=1&equipamento={quote(without['id'], safe=safe)}&nome={quote(without['name'], safe=safe)}"
    r.eq(await pg.get_attribute("dialog.rv-board iframe", "src"), awaited, "1.169.0: a janela Nova folha do MemorIA, com o item")
    r.check("Abrindo o MemorIA" in await pg.text_content("dialog.rv-board .rv-waiting"), "1.169.0: o Abrindo o MemorIA… até o pronto")
    board = None
    for _ in range(50):
        board = next((f for f in pg.frames if "novo=folha" in f.url), None)
        if board:
            break
        await pg.wait_for_timeout(100)
    r.check(board is not None, "o quadro abriu")
    await board.wait_for_load_state()
    await board.evaluate("parent.postMessage({novo: 'pronto', tipo: 'folha'}, location.origin)")
    await pg.wait_for_selector("dialog.rv-board.ready")
    # A janela com a altura do que o outro app tem dentro (a .sheet da página toda dos apps em Lit), e crescendo quando lá dentro cresce
    await board.evaluate("""() => { document.body.innerHTML = '<div class="sheet" style="position:fixed;inset:0;margin:0;overflow-y:auto;padding:18px 20px 22px;box-sizing:border-box">'
      + '<h2 style="margin:0;height:40px">Nova folha</h2><div id="corpo" style="height:160px"></div></div>'; }""")
    alt = "() => Math.round(document.querySelector('dialog.rv-board').getBoundingClientRect().height)"
    await pg.wait_for_function(f"() => Math.abs(({alt})() - 240) <= 3", timeout=4000)
    r.check(True, "1.173.0: a janela fica com a altura do que há dentro (240 px), sem o espaço vazio")
    await board.evaluate("document.getElementById('corpo').style.height = '360px'")
    await pg.wait_for_function(f"() => Math.abs(({alt})() - 440) <= 3", timeout=4000)
    r.check(True, "1.173.0: lá dentro cresceu, a janela cresce junto")
    await board.evaluate("parent.postMessage({novo: 'salvo', tipo: 'folha', nome: 'Revisão de teste'}, location.origin)")
    await pg.locator(".toast", has_text="Folha criada no MemorIA: Revisão de teste").wait_for(timeout=6000)
    await pg.wait_for_timeout(300)
    r.eq(await pg.locator("dialog.rv-board").count(), 0, "1.169.0: salvo, o quadro fecha")
    r.check(len(FakeMemoria.requests) > before, "1.169.0: e a lista das anotações vem de novo")
    await ctx.close()
    # No computador, com a largura das janelas de adicionar
    ctx, pg = await r.page(b, "pc", "light", without_csp=True)
    await r.open(pg, f"#/i/{without['id']}", 'dialog.sheet [data-act="folha-nova"]')
    await pg.click('dialog.sheet [data-act="folha-nova"]')
    await pg.wait_for_selector("dialog.rv-board iframe")
    wid = await pg.evaluate("() => [Math.round(document.querySelector('dialog.rv-board').getBoundingClientRect().width), innerWidth]")
    r.check(wid[0] > 800 and wid[0] <= wid[1], f"1.173.0: no computador, a janela larga ({wid[0]} de {wid[1]} px)")
    await ctx.close()
    r.check(all(c == "Bearer " + KEY for _, c in FakeMemoria.requests), "todo pedido ao MemorIA vai com a chave")
    await b.close()
    mem.shutdown()


main("e2e_memoria_annotations", body)
