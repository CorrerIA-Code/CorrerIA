"""Leitura de cupom fiscal (NFC-e / NF-e) pelo Chrome virtual (CDP local) ou XML/HTML e envio ao InventarIA."""
import base64
import hashlib
import http.client
from http.server import ThreadingHTTPServer
import json
import socket
import struct
import threading
import unittest
import unittest.mock as mock

from tests.base import import_server
S = import_server()
from integrations import chrome  # noqa: E402
from shared import nfce  # noqa: E402
from integrations import apps  # noqa: E402


HTML_SAMPLE = """<!DOCTYPE html><html><head><title>Consulta Pública de NFCe</title></head><body>
<div class="txtCenter">
  <div id="u20" class="txtTopo">MERCADO EXEMPLO LTDA</div>
  <div class="text">CNPJ: 12.345.678/0001-90</div>
</div>
<table id="tabResult">
  <tr id="Item + 1">
    <td><span class="txtTit">CAFE TORRADO 500G</span><span class="RCod">(Código: 1001)</span>
      <br><span class="Rqtd"><strong>Qtde.:</strong>1</span><span class="RUN"><strong>UN: </strong>UN</span>
      <span class="RvlUnit"><strong>Vl. Unit.:</strong> 24,50</span></td>
    <td><span class="valor">24,50</span></td>
  </tr>
  <tr id="Item + 2">
    <td><span class="txtTit">CAFE TORRADO 500G</span><span class="RCod">(Código: 1001)</span>
      <br><span class="Rqtd"><strong>Qtde.:</strong>1</span><span class="RUN"><strong>UN: </strong>UN</span>
      <span class="RvlUnit"><strong>Vl. Unit.:</strong> 24,50</span></td>
    <td><span class="valor">24,50</span></td>
  </tr>
  <tr id="Item + 3">
    <td><span class="txtTit">BATATA INGLESA KG</span><span class="RCod">(Código: 2002)</span>
      <br><span class="Rqtd"><strong>Qtde.:</strong>1,25</span><span class="RUN"><strong>UN: </strong>KG</span>
      <span class="RvlUnit"><strong>Vl. Unit.:</strong> 6,00</span></td>
    <td><span class="valor">7,50</span></td>
  </tr>
  <tr id="Item + 4">
    <td><span class="txtTit">JARRA DE VIDRO 1L</span><span class="RCod">(Código: 3003)</span>
      <br><span class="Rqtd"><strong>Qtde.:</strong>1</span><span class="RUN"><strong>UN: </strong>UN</span>
      <span class="RvlUnit"><strong>Vl. Unit.:</strong> 32,90</span></td>
    <td><span class="valor">32,90</span></td>
  </tr>
</table>
<div id="totalNota">
  <div id="linhaTotal" class="linhaShade"><label>Valor a pagar R$:</label><span class="totalNumb txtMax">89,40</span></div>
</div>
<div id="infos">
  <li><strong>Número: </strong>12345<strong> Série: </strong>2<strong> Emissão: </strong>15/12/2026 10:15:00</li>
  <li><span class="chave">4226 1212 3456 7800 0190 6500 2000 0123 4510 0012 3456</span></li>
</div>
</body></html>"""

XML_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00">
  <NFe><infNFe Id="NFe42261212345678000190650020000123451000123456" versao="4.00">
    <ide><nNF>12345</nNF><serie>2</serie><dhEmi>2026-12-15T10:15:00-03:00</dhEmi></ide>
    <emit><CNPJ>12345678000190</CNPJ><xNome>LOJA EXEMPLO LTDA</xNome><xFant>Loja Exemplo</xFant></emit>
    <det nItem="1"><prod><cProd>10</cProd><cEAN>7890000000011</cEAN><xProd>DETERGENTE NEUTRO 500ML</xProd><uCom>UN</uCom><qCom>3</qCom><vUnCom>2.50</vUnCom><vProd>7.50</vProd></prod></det>
    <det nItem="2"><prod><cProd>20</cProd><cEAN>SEM GTIN</cEAN><xProd>PANO DE PRATO ALGODAO</xProd><uCom>UN</uCom><qCom>2</qCom><vUnCom>9.00</vUnCom><vProd>18.00</vProd></prod></det>
    <total><ICMSTot><vNF>25.50</vNF></ICMSTot></total>
  </infNFe></NFe>
</nfeProc>"""


class _FakeCdp:
    """Servidor HTTP + WebSocket RFC 6455 local simulando o --remote-debugging-port do Chrome."""

    def __init__(self, html=HTML_SAMPLE, url="https://sat.sef.sc.gov.br/nfce/consulta?p=4226", html_detail="", detail_url="https://sat.sef.sc.gov.br/tax.NET/Sat.NFe.Web/Consultas/Nfe_DetalheCert.aspx?rq=abc", open_detail=False):
        self.html = html
        self.url = url
        self.html_detail = html_detail
        self.detail_url = detail_url
        self.open_detail = open_detail
        self.detail_clicks = 0
        self.window_states = []
        self.closed_list = []
        self.open_ones = []
        self.srv = socket.socket()
        self.srv.bind(("127.0.0.1", 0))
        self.srv.listen(8)
        self.port = self.srv.getsockname()[1]
        threading.Thread(target=self._loop, daemon=True).start()

    def close(self):
        self.srv.close()

    def _loop(self):
        while True:
            try:
                c, _ = self.srv.accept()
            except OSError:
                return
            threading.Thread(target=self._serve, args=(c,), daemon=True).start()

    def _ws_send_srv(self, c, data):
        n = len(data)
        if n < 126:
            hdr = bytes([0x81, n])
        elif n < 65536:
            hdr = struct.pack("!BBH", 0x81, 126, n)
        else:
            hdr = struct.pack("!BBQ", 0x81, 127, n)
        c.sendall(hdr + data)

    def _serve(self, c):
        with c:
            data = b""
            while b"\r\n\r\n" not in data:
                d = c.recv(4096)
                if not d:
                    return
                data += d
            hdr_b, _, rest = data.partition(b"\r\n\r\n")
            rows = hdr_b.decode("latin-1").split("\r\n")
            _method, full_path, _ = rows[0].split(" ", 2)
            h = {k.strip().lower(): v.strip() for k, _, v in (x.partition(":") for x in rows[1:])}
            if full_path.startswith("/devtools/"):
                key = h["sec-websocket-key"]
                acceptance = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
                c.sendall(f"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: {acceptance}\r\n\r\n".encode())
                buf = bytearray(rest)
                msg = json.loads(chrome._ws_read_message(c, buf).decode("utf-8"))
                m = msg.get("method")
                if m == "Browser.getWindowForTarget":
                    resp = {"id": msg["id"], "result": {"windowId": 7}}
                elif m == "Browser.setWindowBounds":
                    st_w = ((msg.get("params") or {}).get("bounds") or {}).get("windowState")
                    if st_w:
                        self.window_states.append(st_w)
                    resp = {"id": msg["id"], "result": {}}
                elif m == "Runtime.evaluate":
                    expr = str((msg.get("params") or {}).get("expression") or "")
                    tab_id = full_path.rsplit("/", 1)[-1]
                    if "btnVerDetalhe" in expr:
                        self.detail_clicks += 1
                        if self.html_detail:
                            self.open_detail = True
                        resp = {"id": msg["id"], "result": {"result": {"type": "boolean", "value": bool(self.html_detail)}}}
                    elif tab_id == "nf_det" and self.html_detail:
                        resp = {"id": msg["id"], "result": {"result": {"type": "object", "value": {"url": self.detail_url, "title": "NF-e Detalhada", "html": self.html_detail}}}}
                    else:
                        resp = {"id": msg["id"], "result": {"result": {"type": "object", "value": {"url": self.url, "title": "NFC-e", "html": self.html}}}}
                else:
                    if m == "Page.navigate":
                        self.url = (msg.get("params") or {}).get("url") or self.url
                        self.open_ones.append(self.url)
                    resp = {"id": msg["id"], "result": {}}
                self._ws_send_srv(c, json.dumps(resp).encode("utf-8"))
                return
            if full_path == "/json/list":
                item_list = [
                    {"id": "yt1", "type": "page", "title": "YouTube", "url": "https://www.youtube.com/", "webSocketDebuggerUrl": f"ws://127.0.0.1:{self.port}/devtools/page/yt1"},
                    {"id": "nf1", "type": "page", "title": "NFCe", "url": self.url, "webSocketDebuggerUrl": f"ws://127.0.0.1:{self.port}/devtools/page/nf1"},
                ]
                if self.open_detail and self.html_detail:
                    item_list.append({"id": "nf_det", "type": "page", "title": "NF-e Detalhada", "url": self.detail_url, "webSocketDebuggerUrl": f"ws://127.0.0.1:{self.port}/devtools/page/nf_det"})
                body = json.dumps(item_list).encode()
            elif full_path == "/json/version":
                body = json.dumps({"webSocketDebuggerUrl": f"ws://127.0.0.1:{self.port}/devtools/browser/1"}).encode()
            elif full_path.startswith("/json/close/"):
                aid = full_path.rsplit("/", 1)[-1]
                self.closed_list.append(aid)
                body = b"\"Target is closing\""
            elif full_path.startswith("/json/new?"):
                u = chrome.urllib.parse.unquote(full_path.split("?", 1)[1])
                self.url = u
                self.open_ones.append(u)
                body = json.dumps({"id": "nf2", "type": "page", "url": u, "webSocketDebuggerUrl": f"ws://127.0.0.1:{self.port}/devtools/page/nf2"}).encode()
            else:
                body = b"[]"
            c.sendall(f"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode() + body)


class TestNfceParser(unittest.TestCase):
    def test_normalizar_url_e_chave(self):
        r = nfce.normalize_destination("https://sat.sef.sc.gov.br/nfce/consulta?p=42261212345678000190650020000123451000123456|2|1|1|ABC")
        self.assertTrue(r["url"].startswith("https://sat.sef.sc.gov.br/"))
        self.assertEqual(len(r["chave"]), 44)
        self.assertTrue(nfce.is_invoice_url(r["url"]))

        # chave de 44 dígitos SC (modelo 65) e NF-e (modelo 55)
        r_sc = nfce.normalize_destination("4226 1212 3456 7800 0190 6500 2000 0123 4510 0012 3456")
        self.assertEqual(r_sc["url"], "https://sat.sef.sc.gov.br/nfce/consulta")
        r_nfe = nfce.normalize_destination("42261212345678000190550020000123451000123456")
        self.assertEqual(r_nfe["url"], nfce.receipt_portals.national())

        # rejeita esquemas perigosos e IPs privados
        for bad in ("", "file:///etc/passwd", "javascript:alert(1)", "http://127.0.0.1/x", "http://192.168.1.1/nota", "texto solto"):
            with self.assertRaises(ValueError):
                nfce.normalize_destination(bad)

    def test_parse_html_agrupa_e_sugere_destino(self):
        note = nfce.parse_content(HTML_SAMPLE)
        self.assertEqual(note["origem"], "html")
        self.assertEqual(note["emitente"], "Mercado Exemplo Ltda")
        self.assertEqual(note["cnpj"], "12.345.678/0001-90")
        self.assertEqual(note["data"], "15/12/2026")
        self.assertEqual(note["total"], 89.40)
        self.assertEqual(len(note["chave"]), 44)
        # duas linhas iguais de CAFE (1001, UN) viram 1 linha com qtd=2 e total=49,00
        self.assertEqual(len(note["itens"]), 3)
        coffee, potato, jug = note["itens"]
        self.assertEqual((coffee["qtd"], coffee["preco_total"], coffee["destino"]), (2, 49.0, "consumivel"))
        self.assertEqual((potato["qtd"], potato["un"], potato["preco_unit"], potato["preco_total"]), (1.25, "KG", 6.0, 7.5))
        self.assertEqual((jug["destino"], jug["preco_total"]), ("item", 32.9))

        # página ainda no CAPTCHA orienta o usuário
        with self.assertRaisesRegex(ValueError, "ainda pede a verificação"):
            nfce.parse_html("<html><body><p>Marque Não sou um robô (reCAPTCHA)</p></body></html>")

    def test_parse_xml_e_bloqueio_xxe(self):
        note = nfce.parse_content(XML_SAMPLE)
        self.assertEqual(note["origem"], "xml")
        self.assertEqual(note["emitente"], "Loja Exemplo")
        self.assertEqual(note["data"], "15/12/2026")
        self.assertEqual(note["total"], 25.50)
        self.assertEqual(len(note["itens"]), 2)
        self.assertEqual(note["itens"][0]["destino"], "consumivel")
        self.assertEqual(note["itens"][1]["destino"], "item")
        with self.assertRaisesRegex(ValueError, "declarações externas"):
            nfce.parse_xml("<!DOCTYPE foo [<!ENTITY xxe SYSTEM 'file:///etc/passwd'>]><nfeProc/>")


class TestChromeCdpEServer(unittest.TestCase):
    def test_cdp_abrir_e_ler_html_e_enviar_para_inventaria(self):
        cdp = _FakeCdp()
        self.addCleanup(cdp.close)

        class _Proc:
            def poll(self):
                return None

        c = chrome.Chrome(S.DATA_DIR, lambda *a: None, is_enabled=lambda: True, is_available=True, cdp_port=cdp.port)
        c.proc, c.is_ready = _Proc(), True

        ab = c.open_url("https://sat.sef.sc.gov.br/nfce/consulta?p=42261212345678000190650020000123451000123456")
        self.assertTrue(ab["ok"])
        self.assertEqual(len(cdp.open_ones), 1)

        read_data = c.read_html(choose=nfce.is_invoice_url)
        self.assertIn("MERCADO EXEMPLO LTDA", read_data["html"])
        self.assertIn("sat.sef.sc.gov.br", read_data["url"])

        # bloqueia CDP fora de 127.0.0.1
        with self.assertRaises(ValueError):
            chrome._cdp_command("ws://192.168.1.50:9222/devtools/page/1", "Runtime.evaluate")

        # testa nfce_read e nfce_send no servidor
        calls = []
        f_fake = {"id": "inventario_cadastrar_itens", "app": {"app": "inventario"}, "nome": "cadastrar_itens"}
        with mock.patch.object(S, "CHROME", c), \
             mock.patch.object(S.TOOL_DEF, "find", return_value=f_fake), \
             mock.patch.object(S.TOOL_DEF, "use", side_effect=lambda f, args, p, cl: (calls.append(args), ("Cadastrados.", False))[1]):
            res_read = S.nfce_read({})
            self.assertEqual(len(res_read["nota"]["itens"]), 3)

            res_env = S.nfce_send({
                "emitente": "Mercado Exemplo",
                "data": "15/12/2026",
                "comodo": "Cozinha",
                "itens": [
                    {"nome": "Café torrado 500G", "qtd": 2, "un": "UN", "valor": 49.0, "destino": "consumivel"},
                    {"nome": "Jarra de vidro 1L", "qtd": 1, "un": "UN", "valor": 32.9, "destino": "item"},
                ],
            })
            self.assertTrue(res_env["ok"])
            self.assertEqual((res_env["consumiveis"], res_env["itens"]), (1, 1))
            self.assertEqual(calls[0]["comodo"], "Consumíveis")
            self.assertNotIn("valor", calls[0]["itens"][0])  # consumíveis não aceitam valor no InventarIA
            self.assertEqual(calls[1]["comodo"], "Cozinha")
            self.assertEqual(calls[1]["itens"][0]["valor"], 32.9)

    def test_a_nota_comprida_entra_inteira(self):
        """As 163 linhas de uma compra do mês vão em partes que o InventarIA aceita (até 30 de cada vez); se ele recusa no meio, a pessoa sabe quantas entraram."""
        f, calls = {"id": "inventario_cadastrar_itens", "app": {"app": "inventario"}, "nome": "cadastrar_itens"}, []
        items = [{"nome": f"Produto {n}", "destino": "consumivel" if n % 2 else "item"} for n in range(163)]

        def use(_f, args, _person, _client):
            calls.append(args["itens"])
            return ("Cadastrados.", False) if len(calls) <= accepts else ("Sem espaço.", True)
        with mock.patch.object(S.TOOL_DEF, "find", return_value=f), mock.patch.object(S.TOOL_DEF, "use", side_effect=use):
            accepts = 99
            r = S.nfce_send({"comodo": "Cozinha", "itens": items})
            self.assertEqual((r["consumiveis"], r["itens"], sum(map(len, calls)), max(map(len, calls))), (81, 82, 163, 25))
            self.assertEqual(len({x["nome"] for c in calls for x in c}), 163, "nenhuma ficou para trás")
            calls.clear()
            accepts = 2
            with self.assertRaisesRegex(ValueError, "^Entraram 50 de 163; os outros, não. "):
                S.nfce_send({"comodo": "Cozinha", "itens": items})

    def test_rotas_http_nfce(self):
        cdp = _FakeCdp()
        self.addCleanup(cdp.close)

        class _Proc:
            def poll(self):
                return None

        c = chrome.Chrome(S.DATA_DIR, lambda *a: None, is_enabled=lambda: True, is_available=True, cdp_port=cdp.port)
        c.proc, c.is_ready = _Proc(), True

        calls = []
        f_cad = {"id": "inventario_cadastrar_itens", "app": {"app": "inventario"}, "nome": "cadastrar_itens"}
        f_com = {"id": "inventario_listar_comodos", "app": {"app": "inventario"}, "nome": "listar_comodos"}

        def _find(fid):
            return {"inventario_cadastrar_itens": f_cad, "inventario_listar_comodos": f_com}.get(fid)

        def _use(f, args, p, cl):
            if f["id"] == "inventario_listar_comodos":
                return ("Cômodos: Cozinha, Sala, Consumíveis.", False)
            calls.append(args)
            return ("Cadastrados.", False)

        srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Screen)
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        port = srv.server_address[1]

        def j(method, full_path, body=None):
            h = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            h.request(method, full_path, body=json.dumps(body).encode() if body is not None else None,
                      headers={"Content-Type": "application/json"})
            r = h.getresponse()
            out = (r.status, json.loads(r.read()))
            h.close()
            return out

        with mock.patch.object(S, "CHROME", c), \
             mock.patch.object(S.TOOL_DEF, "find", side_effect=_find), \
             mock.patch.object(S.TOOL_DEF, "use", side_effect=_use), \
             mock.patch.object(S.rounds, "_resumo_inventaria", return_value={"comodos": [{"nome": "Cozinha"}, {"nome": "Sala"}], "opcoes": {"consumiveis": True}}):
            st, dest = j("GET", "/api/nfce/destinos")
            self.assertEqual(st, 200)
            self.assertTrue(dest["inventario"]["ligado"])
            self.assertIn("Cozinha", dest["inventario"]["comodos"])

            st, ab = j("POST", "/api/nfce/abrir", {"url": "42261212345678000190650020000123451000123456"})
            self.assertEqual((st, ab["aguardando"]), (200, False))
            self.assertEqual(ab["url"], "https://sat.sef.sc.gov.br/nfce/consulta")

            st, chrome_read = j("POST", "/api/nfce/ler", {})
            self.assertEqual((st, len(chrome_read["nota"]["itens"])), (200, 3))

            st, xml_read = j("POST", "/api/nfce/ler", {"conteudo": XML_SAMPLE})
            self.assertEqual((st, xml_read["nota"]["origem"], len(xml_read["nota"]["itens"])), (200, "xml", 2))

            st, env = j("POST", "/api/nfce/enviar", {
                "emitente": "Loja Exemplo",
                "data": "15/12/2026",
                "comodo": "Cozinha",
                "itens": [{"nome": "Detergente neutro 500ML", "qtd": 3, "un": "UN", "valor": 7.5, "destino": "consumivel"}],
            })
            self.assertEqual((st, env["ok"], env["consumiveis"]), (200, True, 1))
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0]["comodo"], "Consumíveis")

            st, err = j("POST", "/api/nfce/abrir", {"url": "http://127.0.0.1/interno"})
            self.assertEqual(st, 400)
            self.assertIn("erro", err)

            # Ponte autenticada /api/central/chrome/* para o InventarIA
            h_without = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            h_without.request("GET", "/api/central/chrome/estado")
            self.assertEqual(h_without.getresponse().status, 401)
            h_without.close()

            with mock.patch.object(S.CENTRAL, "app_key", return_value="chave-inv-teste"):
                h_ok = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                h_ok.request("GET", "/api/central/chrome/estado", headers={"X-App": "inventario", "Authorization": "Bearer chave-inv-teste"})
                r_ok = h_ok.getresponse()
                d_ok = json.loads(r_ok.read())
                h_ok.close()
                self.assertEqual((r_ok.status, d_ok["ligado"]), (200, True))

                h_read = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                h_read.request("POST", "/api/central/chrome/ler", body=b"{}", headers={"X-App": "inventario", "Authorization": "Bearer chave-inv-teste", "Content-Type": "application/json"})
                r_read = h_read.getresponse()
                d_read = json.loads(r_read.read())
                h_read.close()
                self.assertEqual(r_read.status, 200)
                self.assertIn("MERCADO EXEMPLO LTDA", d_read["html"])

                h_ab = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                h_ab.request("POST", "/api/central/chrome/abrir", body=json.dumps({"url": "https://sat.sef.sc.gov.br/nfce/consulta?p=4226"}).encode(),
                             headers={"X-App": "inventario", "Authorization": "Bearer chave-inv-teste", "Content-Type": "application/json"})
                r_ab = h_ab.getresponse()
                r_ab.read()
                h_ab.close()
                self.assertEqual(r_ab.status, 200)
                self.assertIn("fullscreen", cdp.window_states)

                h_rs = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                h_rs.request("POST", "/api/central/chrome/restaurar", body=b"{}",
                             headers={"X-App": "inventario", "Authorization": "Bearer chave-inv-teste", "Content-Type": "application/json"})
                r_rs = h_rs.getresponse()
                d_rs = json.loads(r_rs.read())
                h_rs.close()
                self.assertEqual((r_rs.status, d_rs["ok"], d_rs["fechadas"]), (200, True, 1))
                self.assertEqual(cdp.window_states[-1], "maximized")
                self.assertEqual(cdp.closed_list, ["nf1"])

                # Ponte autenticada /api/central/gerencia/* para o InventarIA lançar o gasto da nota
                ger_app = {"app": "gerencia", "nome": "GerencIA", "ferramentas": True, "chave": "chave-ger-teste", "url": "http://127.0.0.1:9"}
                ger_calls = []

                def _ger_use(app, fn, args, person, client, timeout=10):
                    ger_calls.append((fn, args))
                    if fn == "cadastros":
                        return json.dumps({
                            "contas": [
                                {"id": "k-azul", "nome": "Banco Azul", "banco": "Azul", "cartao_de_debito": True, "cartao_de_credito": {"fecha_dia": 10}, "cor": "#62B5FF"},
                                {"id": "k-din", "nome": "Carteira", "banco": "", "cartao_de_debito": True, "cor": "vermelho; x"},
                            ],
                            "categorias": [
                                {"id": "c-merc", "nome": "Supermercado", "tipo": "despesa", "cor": "#8BD45F"},
                                {"id": "c-sal", "nome": "Salário", "tipo": "receita"},
                            ],
                        })
                    return "Lançado."

                with mock.patch.object(S.APPS, "item_list", return_value=[ger_app]), \
                     mock.patch.object(S.APPS, "use", side_effect=_ger_use):
                    h_op = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                    h_op.request("GET", "/api/central/gerencia/opcoes", headers={"X-App": "inventario", "Authorization": "Bearer chave-inv-teste"})
                    r_op = h_op.getresponse()
                    d_op = json.loads(r_op.read())
                    h_op.close()
                    self.assertEqual((r_op.status, d_op["ligado"]), (200, True))
                    self.assertEqual(len(d_op["contas"]), 2)
                    self.assertTrue(d_op["contas"][0]["cartao"])
                    self.assertEqual([x["id"] for x in d_op["categorias"]], ["c-merc"])  # só despesas
                    # A cor do banco e da categoria passa; o que não é uma cor, não
                    self.assertEqual([x.get("cor") for x in d_op["contas"]], ["#62B5FF", None])
                    self.assertEqual(d_op["categorias"][0]["cor"], "#8BD45F")

                    h_ln = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                    h_ln.request("POST", "/api/central/gerencia/lancar",
                                 body=json.dumps({"descricao": "Mercado Central", "valor": 150.5, "data": "2026-12-15", "conta": "k-azul", "categoria": "c-merc", "cartao": True, "parcelas": 2, "obs": "Nota fiscal"}).encode(),
                                 headers={"X-App": "inventario", "Authorization": "Bearer chave-inv-teste", "Content-Type": "application/json"})
                    r_ln = h_ln.getresponse()
                    d_ln = json.loads(r_ln.read())
                    h_ln.close()
                    self.assertEqual((r_ln.status, d_ln["ok"]), (200, True))
                    self.assertEqual(ger_calls[-1][0], "lancar")
                    self.assertEqual(ger_calls[-1][1]["cartao"], True)
                    self.assertEqual(ger_calls[-1][1]["parcelas"], 2)

                    # O total da nota vai junto só quando o GerencIA conhece o valor_total (da 1.192.0 em diante)
                    def post_entry(**more):
                        c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                        c.request("POST", "/api/central/gerencia/lancar",
                                  body=json.dumps({"descricao": "Mercado Central", "valor": 33.33, "conta": "k-azul", "cartao": True, **more}).encode(),
                                  headers={"X-App": "inventario", "Authorization": "Bearer chave-inv-teste", "Content-Type": "application/json"})
                        r = c.getresponse()
                        self.assertEqual((r.status, json.loads(r.read())["ok"]), (200, True))
                        c.close()
                        return ger_calls[-1][1]

                    def knows(*fields):
                        return {"instrucoes": "", "ferramentas": [{"nome": "lancar", "entrada": {"type": "object", "properties": {k: {} for k in fields}}}]}
                    with mock.patch.object(S.APPS, "tools", return_value=knows("valor", "parcelas", "valor_total")):
                        a = post_entry(parcelas=3, valor_total=100)
                        self.assertEqual((a["valor"], a["parcelas"], a["parcela_atual"], a["valor_total"]), (33.33, 3, 1, 100.0))
                        self.assertNotIn("valor_total", post_entry(parcelas=3), "a nota de um InventarIA de antes, sem o total")
                        self.assertNotIn("valor_total", post_entry(valor_total=100), "sem parcelas, o valor já é o total")
                    with mock.patch.object(S.APPS, "tools", return_value=knows("valor", "parcelas")):
                        self.assertNotIn("valor_total", post_entry(parcelas=3, valor_total=100), "um GerencIA de antes recusaria o argumento")
                    with mock.patch.object(S.APPS, "tools", side_effect=apps.NoResponse("O GerencIA não respondeu.")):
                        self.assertNotIn("valor_total", post_entry(parcelas=3, valor_total=100), "sem a lista das ferramentas, o de antes")
                    # O GerencIA que acabou de voltar: a falta de resposta guardada não vale, pergunta de novo
                    S.APPS._failures["gerencia"] = (S.time.time(), (ger_app["chave"], ger_app["url"]), apps.NoResponse("O GerencIA não respondeu agora."))
                    self.addCleanup(S.APPS._failures.pop, "gerencia", None)
                    with mock.patch.object(S.APPS, "_read_tools", return_value=knows("valor", "parcelas", "valor_total")) as has_read:
                        self.assertEqual(post_entry(parcelas=3, valor_total=100)["valor_total"], 100.0)
                        has_read.assert_called_once()

                # O GerencIA sem responder vira a resposta certa (antes, um nome errado no except dava erro 500)
                with mock.patch.object(S.APPS, "item_list", return_value=[ger_app]), \
                     mock.patch.object(S.APPS, "use", side_effect=apps.AppError("O GerencIA não respondeu a tempo.")):
                    h_op = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                    h_op.request("GET", "/api/central/gerencia/opcoes", headers={"X-App": "inventario", "Authorization": "Bearer chave-inv-teste"})
                    r_op = h_op.getresponse()
                    self.assertEqual((r_op.status, json.loads(r_op.read())["ligado"]), (200, False))
                    h_op.close()
                    h_ln = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                    h_ln.request("POST", "/api/central/gerencia/lancar",
                                 body=json.dumps({"descricao": "Mercado Central", "valor": 10, "data": "2026-12-15", "conta": "k-azul", "categoria": "c-merc"}).encode(),
                                 headers={"X-App": "inventario", "Authorization": "Bearer chave-inv-teste", "Content-Type": "application/json"})
                    r_ln = h_ln.getresponse()
                    self.assertEqual((r_ln.status, json.loads(r_ln.read())["erro"]), (400, "O GerencIA não respondeu a tempo."))
                    h_ln.close()

    def test_ler_html_prefere_e_abre_nfce_detalhada(self):
        html_summary = HTML_SAMPLE + '<a id="Body_conFooter_btnVerDetalhe">Ver NFC-e detalhada</a>'
        html_det = '<html><body><div id="Prod"><table class="toggle box"><tr><td class="fixo-prod-serv-descricao"><span>CAFE</span></td></tr></table></div></body></html>'

        class _Proc:
            def poll(self):
                return None

        # 1) Quando a aba detalhada já está aberta junto da resumida, escolhe a detalhada direto sem clicar de novo
        cdp1 = _FakeCdp(
            html=html_summary,
            url="https://sat.sef.sc.gov.br/tax.NET/Sat.NFe.Web/NFCe/NFCe_Detalhes.aspx?rq=1",
            html_detail=html_det,
            open_detail=True,
        )
        self.addCleanup(cdp1.close)
        c1 = chrome.Chrome(S.DATA_DIR, lambda *a: None, is_enabled=lambda: True, is_available=True, cdp_port=cdp1.port)
        c1.proc, c1.is_ready = _Proc(), True
        read1 = c1.read_html(preferred_url="https://sat.sef.sc.gov.br/nfce/consulta?p=4226", choose=nfce.is_invoice_url, wait_detail=0.4, step_detail=0.05)
        self.assertIn("Nfe_DetalheCert.aspx", read1["url"])
        self.assertIn('id="Prod"', read1["html"])
        self.assertEqual(cdp1.detail_clicks, 0)

        # 2) Quando só a resumida (já aberta pós-validação) está na tela, clica em Ver NFC-e detalhada e lê a nova aba
        cdp2 = _FakeCdp(
            html=html_summary,
            url="https://sat.sef.sc.gov.br/tax.NET/Sat.NFe.Web/NFCe/NFCe_Detalhes.aspx?rq=1",
            html_detail=html_det,
            open_detail=False,
        )
        self.addCleanup(cdp2.close)
        c2 = chrome.Chrome(S.DATA_DIR, lambda *a: None, is_enabled=lambda: True, is_available=True, cdp_port=cdp2.port)
        c2.proc, c2.is_ready = _Proc(), True
        read2 = c2.read_html(preferred_url="https://sat.sef.sc.gov.br/nfce/consulta?p=4226", choose=nfce.is_invoice_url, wait_detail=0.6, step_detail=0.05)
        self.assertEqual(cdp2.detail_clicks, 1)
        self.assertIn("Nfe_DetalheCert.aspx", read2["url"])
        self.assertIn('id="Prod"', read2["html"])

        # 3) Se a nova aba não abrir, faz fallback seguro para o HTML resumido sem perder a nota
        cdp3 = _FakeCdp(
            html=html_summary,
            url="https://sat.sef.sc.gov.br/tax.NET/Sat.NFe.Web/NFCe/NFCe_Detalhes.aspx?rq=1",
            html_detail="",
            open_detail=False,
        )
        self.addCleanup(cdp3.close)
        c3 = chrome.Chrome(S.DATA_DIR, lambda *a: None, is_enabled=lambda: True, is_available=True, cdp_port=cdp3.port)
        c3.proc, c3.is_ready = _Proc(), True
        read3 = c3.read_html(preferred_url="https://sat.sef.sc.gov.br/nfce/consulta?p=4226", choose=nfce.is_invoice_url, wait_detail=0.25, step_detail=0.05)
        self.assertIn("MERCADO EXEMPLO LTDA", read3["html"])


if __name__ == "__main__":
    unittest.main()
