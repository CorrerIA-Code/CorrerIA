"""A página do add-on com uma API de mentira, servida pelo próprio Chromium (sem servidor nem porta), para os testes de tela que conferem o que a
pessoa vê quando o Home Assistant falha: sem conexão (o pedido cai) ou com a resposta de erro.

b, pg, api = await open_addon(p, modo="cai") # cada api/* (menos o api/estado) cai
    api.respostas["api/testar-ia"] = (200, {...}) # uma resposta fixa para um caminho (None no lugar do 200: cai)
    api.respostas["PUT api/integracoes"] = (500, {...}) # ou só para um método
    api.respostas["api/ler-lista"] = in_order((200, {"status": "lendo"}), (200, {...})) # uma resposta de cada vez
    api.pedidos # [(método, caminho)] do que a página pediu

O api/estado é o do exemplo embutido na página (a config e as ofertas de exemplo), como se viesse do add-on."""
import json
import os
import re

from base_e2e import HERE, waits, page

PAGE = os.path.join(os.path.dirname(os.path.dirname(HERE)), "app", "www", "index.html")
URL = "http://addon.test/"


def in_order(*responses):
    """Uma resposta a cada pedido, na ordem; a última fica para os seguintes."""
    queue = list(responses)

    def answer(_request):
        return queue.pop(0) if len(queue) > 1 else queue[0]
    return answer


def example():
    with open(PAGE, encoding="utf-8") as f:
        html = f.read()
    return json.loads(re.search(r'<script type="application/json" id="dados">(.*?)</script>', html, re.S).group(1))


class FakeApi:
    def __init__(self, mode):
        self.mode = mode  # "cai": o pedido cai (sem conexão); "erro": 500 com {erro}; "vazio": 200 com {}; "pagina": 502 que não é JSON; "sessao": 401 que não é JSON
        self.responses = {}
        self.requests = []
        self.sent_items = []
        ex = example()
        cfg = dict(ex["config_exemplo"], cep="01001000")  # um CEP inventado: o Buscar e o Comparar vão à API
        self.state = {"config": cfg, "ofertas": ex, "usuario": "Ana"}  # o nome, como o X-Remote-User-Display-Name

    def bodies(self, key):
        """O que a tela mandou em cada pedido desses («POST api/pago»), na ordem."""
        return [body for k, body in self.sent_items if k == key]

    async def serve(self, route):
        url = route.request.url
        full_path = url[len(URL):].split("#")[0]
        base = full_path.split("?")[0]
        if not base:
            with open(PAGE, "rb") as f:
                await route.fulfill(body=f.read(), content_type="text/html")
            return
        if base.startswith("fonts/"):  # a letra do app: sem ela, cada máquina mede com a dela (a do Linux é bem mais larga)
            with open(os.path.join(os.path.dirname(PAGE), *base.split("/")), "rb") as f:
                await route.fulfill(body=f.read(), content_type="font/woff")
            return
        method = route.request.method
        self.requests.append((method, full_path))
        if method != "GET" and "json" in route.request.headers.get("content-type", ""):
            self.sent_items.append((f"{method} {base}", json.loads(route.request.post_data or "null")))
        for key in (f"{method} {full_path}", f"{method} {base}", full_path, base):
            if key in self.responses:
                r = self.responses[key]
                st, body = r(route.request) if callable(r) else r
                if st is None:
                    await route.abort()
                else:
                    await route.fulfill(status=st, body=json.dumps(body), content_type="application/json")
                return
        if base == "api/estado":
            await route.fulfill(body=json.dumps(self.state), content_type="application/json")
        elif not base.startswith("api/") or self.mode == "cai":
            await route.abort()
        elif self.mode == "erro":
            await route.fulfill(status=500, body=json.dumps({"erro": "O Home Assistant de teste recusou."}), content_type="application/json")
        elif self.mode == "pagina":  # O que o Home Assistant responde enquanto o app reinicia
            await route.fulfill(status=502, body="502: Bad Gateway", content_type="text/plain")
        elif self.mode == "sessao":  # E quando a sessão dele acabou (a aba aberta desde ontem)
            await route.fulfill(status=401, body="401: Unauthorized", content_type="text/plain")
        else:
            await route.fulfill(body="{}", content_type="application/json")


async def open_addon(p, mode="cai", **kw):
    api = FakeApi(mode)
    b, pg = await page(p, **kw)
    await pg.context.route(URL + "**", api.serve)
    await pg.goto(URL)
    await waits(pg, "() => document.querySelectorAll('#wish > li').length > 0")
    return b, pg, api
