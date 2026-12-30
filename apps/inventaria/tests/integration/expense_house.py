"""O GerencIA e o CorrerIA de mentira do Lançar gasto da Nota fiscal, para os testes do servidor (test_u_split_receipt.py) e da tela
(e2e_split_receipt.py). O contrato é o do GerencIA 1.223.0: POST /api/integracao/nova com a compra dividida em partes (tudo ou nada; o mesmo
número de novo não repete) e /api/integracao/desfazer. Contas, categorias e chaves inventadas."""
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KEY = "chave-do-gerencia-" + "x" * 24
ACCOUNTS = [{"id": "k-sol", "nome": "Banco Sol", "banco": "Sol", "cartao": True, "debito": True, "cor": "#FFA23E"}, {"id": "k-lua", "nome": "Banco Lua", "cartao": False, "debito": True}]
CATEGORIES = [{"id": "c-mercado", "nome": "Mercado", "cor": "#4ED3A6"}, {"id": "c-pets", "nome": "Pets", "cor": "#8BD45F"}, {"id": "c-casa", "nome": "Casa", "cor": "#62B5FF"},
              {"id": "c-farmacia", "nome": "Farmácia", "cor": "#FF77A9"}, {"id": "c-lazer", "nome": "Lazer"}, {"id": "c-investimentos", "nome": "Investimentos"}]


class Home(BaseHTTPRequestHandler):
    purchases = {}     # o que está lançado no GerencIA: {número da compra: o pedido}
    requests = []     # (rota, corpo), na ordem
    mode = ""        # "recusa": diz que não; "mudo": grava e não responde; "surdo": nem grava nem responde
    only_in_the = ""       # o modo só vale para esta rota
    says = "Uma das categorias não existe mais no GerencIA. Escolha outra."

    def log_message(self, *a):
        pass

    def _send(self, status, body):
        b = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/api/central/gerencia/opcoes":
            return self._send(200, {"ligado": True, "contas": ACCOUNTS, "categorias": CATEGORIES})
        return self._send(200, {"disponivel": False, "ligado": False})

    def do_POST(self):
        c, body, route = type(self), json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}"), self.path
        c.requests.append((route, body))
        if route == "/api/central/gerencia/lancar":
            return self._send(200, {"ok": True, "texto": "Lançado."})
        if route.startswith("/api/integracao/") and self.headers.get("Authorization") != "Bearer " + KEY:
            return self._send(401, {"erro": ""})
        mode = c.mode if c.only_in_the in ("", route) else ""
        if mode == "recusa":
            return self._send(400, {"erro": c.says})
        already, out = False, {}
        if route == "/api/integracao/nova" and mode != "surdo":
            already = body["compra"] in c.purchases
            if round(sum(p["valor"] for p in body["partes"]) * 100) != round(body["valor"] * 100):
                return self._send(400, {"erro": "A soma das partes não dá o valor da compra."})
            out = {"id": "compra:" + body["compra"], "ja": already, "partes": c.purchases.setdefault(body["compra"], body)["partes"]}
        elif route == "/api/integracao/desfazer" and mode != "surdo":
            c.purchases.pop(body["id"].removeprefix("compra:"), None)
        if mode:  # o pedido chegou e a resposta não volta
            self.close_connection = True
            return self.connection.close()
        return self._send(200, {"ok": True, **out})


def turns_on(folder):
    """Sobe os dois num endereço só. Devolve (servidor, o integracao.json do GerencIA, o chrome.json do CorrerIA, publishes(**mais))."""
    Home.purchases, Home.requests, Home.mode, Home.only_in_the = {}, [], "", ""
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Home)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url, ger, color = f"http://127.0.0.1:{srv.server_address[1]}", os.path.join(folder, "gerencia.json"), os.path.join(folder, "chrome.json")

    def publishes(**more):
        datum = {"app": "gerencia", "versao": "1.223.0", "url": url, "chave": KEY, "recebimentos": "/api/integracao/nova", "partes": True, **more}
        with open(ger, "w", encoding="utf-8") as f:
            json.dump({k: v for k, v in datum.items() if v is not None}, f)
        n = publishes.n = getattr(publishes, "n", 0) + 1
        os.utime(ger, (1_700_000_000 + n, 1_700_000_000 + n))  # o app relê o arquivo pela hora dele
    publishes()
    with open(color, "w", encoding="utf-8") as f:
        json.dump({"versao": 1, "url": url}, f)
    return srv, ger, color, publishes
