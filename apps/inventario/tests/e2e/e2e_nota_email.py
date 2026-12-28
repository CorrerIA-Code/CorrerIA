"""IN-Q02 («A nota que falta está no seu e-mail»): a chave em Integrações › CorrerIA (sem os Anexos ou sem o Gmail, o motivo; para quem não está em
Quem recebe, o aviso); num item sem nota, o Procurar no e-mail: a lista, o e-mail escolhido, a nota nos Anexos com o Desfazer, o que marcar, o
e-mail sem arquivo, nada achado e o erro. O CorrerIA é de mentira e a casa é inventada."""
import base64
import hashlib
import json
import os
import threading
import time
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import e2e_lib
from e2e_lib import CONTRASTE, OVERFLOW, TMP, FakeHA, main

e2e_lib.SIZES.setdefault("cel390", (390, 844, True))
CORTES = "es => es.filter(e => e.offsetWidth && e.scrollWidth > e.clientWidth + 1).map(e => e.textContent.trim())"
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
XML = """<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe"><NFe><infNFe Id="NFe42261212345678000190550020000123451000123456"><ide><nNF>12345</nNF>
<dhEmi>2024-03-10T10:00:00-03:00</dhEmi></ide><emit><CNPJ>12345678000190</CNPJ><xFant>Loja Sol</xFant></emit><det nItem="1"><prod><cProd>1</cProd>
<xProd>GELADEIRA FROST FREE LUME 400L</xProd><uCom>UN</uCom><qCom>1</qCom><vUnCom>3200.00</vUnCom><vProd>3200.00</vProd></prod></det></infNFe></NFe></nfeProc>"""
EMAILS = [
    {"id": "m1", "de": "Loja Sol (lojasol.exemplo)", "assunto": "Sua nota fiscal eletrônica da compra de março está aqui", "dia": "2024-03-11", "arquivos": ["danfe-000123451.pdf", "nota.xml"]},
    {"id": "m2", "de": "Loja Sol (lojasol.exemplo)", "assunto": "Pedido confirmado: Geladeira Lume 400 litros", "dia": "2024-03-10", "arquivos": []}]
b64 = lambda x: base64.b64encode(x).decode()  # noqa: E731


class Correria(BaseHTTPRequestHandler):
    pedidos, emails, espera, erro = [], EMAILS, 0, ""

    def log_message(self, *a):
        pass

    def do_POST(self):
        c, k = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}"), type(self)
        rota = self.path.rsplit("/", 1)[-1]
        k.pedidos.append((rota, c))
        time.sleep(k.espera)
        st, d = 200, {"emails": k.emails}
        if k.erro:
            st, d = 400, {"erro": k.erro}
        elif rota == "pegar":
            arqs = [{"nome": "danfe-000123451.pdf", "tipo": "pdf", "b64": b64(PDF)}, {"nome": "nota.xml", "tipo": "xml", "b64": b64(XML.encode())}] if c["email"] == "m1" else []
            d = {"loja": "Loja Sol", "de": EMAILS[0]["de"], "assunto": "", "dia": "2024-03-10", "texto": "Obrigado.", "arquivos": arqs}
        dado = json.dumps(d).encode()
        self.send_response(st)
        self.send_header("Content-Length", str(len(dado)))
        self.end_headers()
        self.wfile.write(dado)


async def body(r, p):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Correria)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    arq = os.path.join(TMP, "chrome-nota.json")

    def publica(**mais):
        with open(arq, "w", encoding="utf-8") as f:
            json.dump({"versao": 1, "url": f"http://127.0.0.1:{srv.server_address[1]}", **mais}, f)
    publica()
    r.start(search=False, mock_ai=False, ha=FakeHA(), env={"INV_CHROME_CORRERIA": arq, "INV_HOJE": date.today().isoformat()})  # o hoje da tela
    r.api("PUT", "/api/settings", {"correria": True, "ai": False})
    sala = r.data()["rooms"][0]["id"]
    gela = r.api("POST", "/api/items", {"name": "Geladeira", "brand": "Lume", "room": sala, "cat": "eletro", "value": 3000, "qty": "1"})["item"]
    b = await r.browser(p)

    # -- a chave: sem os Anexos e sem o Gmail, o motivo; para quem não está em Quem recebe, a frase a mais; de início, desligada
    ctx, pg = await r.page(b, "cel390", "dark", user_id="beto")
    linha = pg.locator("#p-correria li", has=pg.locator("#nota-h"))
    await r.open(pg, "#/mais/integracoes", "#p-correria")
    r.eq((await linha.locator(".motivo").inner_text(), await linha.locator("input").count()), ("Ligue antes Anexos, em Configurações › Opções.", 0), "sem os Anexos: o motivo")
    r.api("PUT", "/api/settings", {"anexos": True})
    await pg.reload()
    await r.open(pg, "#/mais/integracoes", "#p-correria")
    r.eq(await linha.locator(".motivo").inner_text(), "Ligue o Gmail no CorrerIA 1.186.0, em Integrações › Conta do Google.", "sem o Gmail: o motivo")
    publica(nota=[hashlib.sha256(b"ana").hexdigest()[:16]])
    await pg.reload()
    await r.open(pg, "#/mais/integracoes", "#p-correria")
    r.check("Quem recebe" in await linha.locator(".ot span").last.inner_text(), "quem não está em Quem recebe sabe por que não vê o botão")
    r.check(not await linha.locator("input").is_checked(), "a chave vem desligada")
    await linha.scroll_into_view_if_needed()
    await linha.locator(".switch").click()
    await pg.locator("#toasts .toast", has_text="Opção ligada").wait_for(timeout=8000)
    r.check(await pg.evaluate(OVERFLOW), "as Integrações cabem")
    await r.shot(pg, "chave-cel390-dark")
    await r.open(pg, f"#/i/{gela['id']}", ".ihead")
    await pg.locator('dialog.sheet [data-act="anexo-add"]').wait_for(timeout=8000)
    r.eq(await pg.locator('[data-act="anexo-mail"]').count(), 0, "o e-mail é da Ana: para o Beto o botão não aparece")
    await ctx.close()

    # -- o botão, a lista e a nota: em cada tamanho
    async def abre(pg):
        await r.open(pg, f"#/i/{gela['id']}", ".ihead")
        bt = pg.locator('dialog.sheet [data-act="anexo-mail"]')
        await bt.scroll_into_view_if_needed()
        return bt

    for tam, tema in (("cel390", "dark"), ("estreito", "light"), ("pc", "light")):
        ctx, pg = await r.page(b, tam, tema, accent="laranja", user_id="ana")
        bt = await abre(pg)
        r.eq(await pg.locator("dialog.sheet .anx-add .btn").evaluate_all(CORTES), [], f"{tam}: os três botões inteiros")
        await r.shot(pg, f"ficha-{tam}-{tema}")
        Correria.espera = 0.5
        await bt.click()
        dlg = pg.locator("dialog", has=pg.locator('[data-slot="nota"]'))
        await dlg.get_by_text("Procurando no seu e-mail").wait_for(timeout=8000)
        await dlg.locator("[data-email]").first.wait_for(timeout=8000)
        Correria.espera = 0
        r.eq((Correria.pedidos[-1][1]["quem"], Correria.pedidos[-1][1]["nome"]), ("ana", "Geladeira Lume"), f"{tam}: procura já ao abrir, com a marca")
        r.eq(await dlg.locator("[data-email] .nm").all_inner_texts(), [m["assunto"] for m in EMAILS], f"{tam}: os e-mails")
        r.check(await pg.evaluate(OVERFLOW), f"{tam}: a janela cabe")
        r.eq(await dlg.locator(".nm, .z, .btn, .help").evaluate_all(CORTES), [], f"{tam}: nada cortado")
        ct = await pg.evaluate(CONTRASTE, [".nota-l .nm", ".nota-l .z", "dialog .help"])
        r.check(all(x and x >= 4.5 for x in ct), f"{tam}: se lê ({ct})")
        await r.shot(pg, f"lista-{tam}-{tema}")

        # o e-mail sem arquivo, o Voltar e o da nota
        await dlg.locator("[data-email]").nth(1).click()
        await dlg.get_by_text("O e-mail não traz a nota em arquivo.").wait_for(timeout=8000)
        r.eq(await dlg.locator(".anx-sug b").all_inner_texts(), ["Comprado em", "Loja"], f"{tam}: sem arquivo, o que o e-mail diz")
        await r.shot(pg, f"sem-arquivo-{tam}-{tema}")
        await dlg.get_by_role("button", name="Voltar").click()
        await dlg.locator("[data-email]").first.click()
        t = pg.locator(".toast", has_text="Nota guardada nos anexos").first
        await t.wait_for(timeout=8000)
        r.eq([x.split("\n")[1] for x in await dlg.locator(".anx-sug-t").all_inner_texts()], ["10/03/2024", "R$\xa03.200", "Loja Sol"], f"{tam}: o que a nota diz")
        await r.shot(pg, f"nota-{tam}-{tema}")
        await dlg.locator("input[value=loja]").locator("..").click()
        await dlg.get_by_role("button", name="Usar os marcados").click()
        t2 = pg.locator(".toast", has_text="Item atualizado com o anexo").first
        await t2.wait_for(timeout=8000)
        it = next(i for i in r.data()["items"] if i["id"] == gela["id"])
        r.eq((it["value"], it["valueAt"][:10], "Loja:" in (it.get("details") or ""), len(it["anexos"])), (3200, "2024-03-10", False, 1), f"{tam}: só o marcado, e a nota guardada")
        r.eq(await pg.locator('dialog.sheet [data-act="anexo-mail"]').count(), 0, f"{tam}: com a nota, o botão sai")
        await t2.get_by_role("button", name="Desfazer").click()
        await pg.locator(".toast", has_text="Desfeito").first.wait_for(timeout=8000)
        it = next(i for i in r.data()["items"] if i["id"] == gela["id"])
        r.eq(it["value"], 3000, f"{tam}: o Desfazer")
        r.api("DELETE", f"/api/items/{gela['id']}/anexos/{it['anexos'][0]['file']}")
        await ctx.close()

    # -- o Desfazer da nota, nada achado, o campo vazio e o erro com o Tentar de novo
    ctx, pg = await r.page(b, "cel390", "light", user_id="ana")
    await (await abre(pg)).click()
    dlg = pg.locator("dialog", has=pg.locator('[data-slot="nota"]'))
    await dlg.locator("[data-email]").first.click()
    await pg.locator(".toast", has_text="Nota guardada").first.get_by_role("button", name="Desfazer").click()
    await pg.locator(".toast", has_text="Desfeito").first.wait_for(timeout=8000)
    r.eq(next(i for i in r.data()["items"] if i["id"] == gela["id"]).get("anexos") or [], [], "o Desfazer tira a nota dos anexos")
    await dlg.get_by_role("button", name="Voltar").click()
    Correria.emails = []
    await dlg.locator("#nm-q").fill("Loja Lua")
    await dlg.locator("#nm-q").press("Enter")
    await dlg.get_by_text("Nada achado no seu e-mail.").wait_for(timeout=8000)
    r.eq(Correria.pedidos[-1][1]["nome"], "Loja Lua", "outras palavras, com o Enter")
    Correria.erro = "O CorrerIA não conseguiu ler o Gmail."
    await dlg.locator("[data-ok]").click()
    await dlg.get_by_text("O CorrerIA não conseguiu ler o Gmail.").wait_for(timeout=8000)
    await r.shot(pg, "erro-cel390-light")
    Correria.erro, Correria.emails = "", EMAILS
    await dlg.locator("[data-nm-denovo]").click()
    await dlg.locator("[data-email]").first.wait_for(timeout=8000)
    await dlg.locator("[data-x]").click()
    await dlg.wait_for(state="detached", timeout=5000)
    await ctx.close()
    await b.close()
    srv.shutdown()


if __name__ == "__main__":
    main("e2e_nota_email", body)
