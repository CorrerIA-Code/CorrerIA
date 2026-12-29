"""O GerencIA e o CorrerIA de mentira do Lançar gasto da Nota fiscal, para os testes do servidor (test_u_split_receipt.py) e da tela
(e2e_split_receipt.py). O contrato é o do GerencIA 1.223.0: POST /api/integracao/nova com a compra dividida em partes (tudo ou nada; o mesmo
número de novo não repete) e /api/integracao/desfazer. Contas, categorias e chaves inventadas."""
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CHAVE = "chave-do-gerencia-" + "x" * 24
CONTAS = [{"id": "k-sol", "nome": "Banco Sol", "banco": "Sol", "cartao": True, "debito": True, "cor": "#FFA23E"}, {"id": "k-lua", "nome": "Banco Lua", "cartao": False, "debito": True}]
CATEGORIAS = [{"id": "c-mercado", "nome": "Mercado", "cor": "#4ED3A6"}, {"id": "c-pets", "nome": "Pets", "cor": "#8BD45F"}, {"id": "c-casa", "nome": "Casa", "cor": "#62B5FF"},
              {"id": "c-farmacia", "nome": "Farmácia", "cor": "#FF77A9"}, {"id": "c-lazer", "nome": "Lazer"}, {"id": "c-investimentos", "nome": "Investimentos"}]


class Casa(BaseHTTPRequestHandler):
    compras = {}     # o que está lançado no GerencIA: {número da compra: o pedido}
    pedidos = []     # (rota, corpo), na ordem
    modo = ""        # "recusa": diz que não; "mudo": grava e não responde; "surdo": nem grava nem responde
    so_na = ""       # o modo só vale para esta rota
    diz = "Uma das categorias não existe mais no GerencIA. Escolha outra."

    def log_message(self, *a):
        pass

    def _manda(self, status, corpo):
        b = json.dumps(corpo).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/api/central/gerencia/opcoes":
            return self._manda(200, {"ligado": True, "contas": CONTAS, "categorias": CATEGORIAS})
        return self._manda(200, {"disponivel": False, "ligado": False})

    def do_POST(self):
        c, corpo, rota = type(self), json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}"), self.path
        c.pedidos.append((rota, corpo))
        if rota == "/api/central/gerencia/lancar":
            return self._manda(200, {"ok": True, "texto": "Lançado."})
        if rota.startswith("/api/integracao/") and self.headers.get("Authorization") != "Bearer " + CHAVE:
            return self._manda(401, {"erro": ""})
        modo = c.modo if c.so_na in ("", rota) else ""
        if modo == "recusa":
            return self._manda(400, {"erro": c.diz})
        ja, out = False, {}
        if rota == "/api/integracao/nova" and modo != "surdo":
            ja = corpo["compra"] in c.compras
            if round(sum(p["valor"] for p in corpo["partes"]) * 100) != round(corpo["valor"] * 100):
                return self._manda(400, {"erro": "A soma das partes não dá o valor da compra."})
            out = {"id": "compra:" + corpo["compra"], "ja": ja, "partes": c.compras.setdefault(corpo["compra"], corpo)["partes"]}
        elif rota == "/api/integracao/desfazer" and modo != "surdo":
            c.compras.pop(corpo["id"].removeprefix("compra:"), None)
        if modo:  # o pedido chegou e a resposta não volta
            self.close_connection = True
            return self.connection.close()
        return self._manda(200, {"ok": True, **out})


def liga(pasta):
    """Sobe os dois num endereço só. Devolve (servidor, o integracao.json do GerencIA, o chrome.json do CorrerIA, publica(**mais))."""
    Casa.compras, Casa.pedidos, Casa.modo, Casa.so_na = {}, [], "", ""
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Casa)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url, ger, cor = f"http://127.0.0.1:{srv.server_address[1]}", os.path.join(pasta, "gerencia.json"), os.path.join(pasta, "chrome.json")

    def publica(**mais):
        dado = {"app": "gerencia", "versao": "1.223.0", "url": url, "chave": CHAVE, "recebimentos": "/api/integracao/nova", "partes": True, **mais}
        with open(ger, "w", encoding="utf-8") as f:
            json.dump({k: v for k, v in dado.items() if v is not None}, f)
        n = publica.n = getattr(publica, "n", 0) + 1
        os.utime(ger, (1_700_000_000 + n, 1_700_000_000 + n))  # o app relê o arquivo pela hora dele
    publica()
    with open(cor, "w", encoding="utf-8") as f:
        json.dump({"versao": 1, "url": url}, f)
    return srv, ger, cor, publica
