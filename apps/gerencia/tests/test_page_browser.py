"""A página que só se monta num navegador, pelo Leitor de página do CorrerIA: os benefícios e as milhas, o plano anual das dicas, as promoções e as ofertas dos
bancos. A Central e os sites são de mentira; os preços, inventados."""
import json
import os
import threading
import unittest
import unittest.mock as mock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tests.base import importar_servidor
from tests.test_internet import _Paginas

S = importar_servidor()
from ai import reading  # noqa: E402
from integrations import page_browser as B  # noqa: E402
from services import investment_offers, promotion_search, promotions, savings_tips, subscription_tips  # noqa: E402

SHELL = '<html><body><div id="root"></div><script src="/app.js"></script></body></html>'
BENEFITS = "<html><body><h1>Cartão Exemplo</h1><p>Sala VIP grátis duas vezes por ano e seguro para o celular da casa.</p></body></html>"


class FakeCentral:
    def __init__(self):
        self.reply, self.asked = (200, {"url": "x", "titulo": "", "texto": "", "html": BENEFITS}), []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(handler):
                body = json.loads(handler.rfile.read(int(handler.headers["Content-Length"])))
                self.asked.append((handler.path, handler.headers["X-App"], body["url"]))
                data = json.dumps(self.reply[1]).encode()
                handler.send_response(self.reply[0])
                handler.send_header("Content-Length", str(len(data)))
                handler.end_headers()
                handler.wfile.write(data)

            def log_message(handler, *a):
                pass
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class Base(unittest.TestCase):
    def setUp(self):
        self.central, self.site = FakeCentral(), _Paginas({"/p": SHELL})
        self.addCleanup(self.central.close)
        self.addCleanup(self.site.fechar)
        self.url = f"http://127.0.0.1:{self.site.porta}/p"
        self.file = os.path.join(S.DATA_DIR, "central-do-teste.json")
        self.addCleanup(lambda: os.path.exists(self.file) and os.remove(self.file))
        for target, name, value in ((B.requests, "CENTRAL_ARQ", self.file), (S, "IA_MOCK", True)):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        d = S.vazio()
        d["ajustes"].update(ia=True, correria=True)
        S.salvar(d, versao=False)
        self.reader(True)

    def reader(self, on):
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump({"versao": 1, "url": self.central.url, "ip_url": None, **({"pagina": {"rota": "/api/central/pagina"}} if on else {})}, f)

    def shows(self, html):
        self.central.reply = (200, {"url": self.url, "html": html})


class Benefits(Base):
    def text(self):
        return reading._fonte_ia({"texto": self.url}, "Benefícios")[1]

    def test_reads_in_the_browser_only_what_came_empty(self):
        self.assertIn("Sala VIP grátis duas vezes por ano", self.text())
        self.assertEqual(self.central.asked, [("/api/central/pagina", "gerencia", self.url)])
        self.site.rotas["/p"] = "<html><body><p>" + "Seguro para o celular e sala VIP. " * 30 + "</p><script>1</script></body></html>"
        self.assertIn("Seguro para o celular", self.text())
        self.assertEqual(len(self.central.asked), 1, "a página que veio inteira não vai ao navegador")

    def test_says_where_to_turn_it_on(self):
        self.reader(False)
        with self.assertRaisesRegex(ValueError, r"^Essa página só aparece num navegador\. No CorrerIA, ligue Mais › Configurações › Integrações › Leitor de página\. Ou tente um print dela\.$"):
            self.text()
        d = S.ler()
        d["ajustes"]["correria"] = False
        S.salvar(d, versao=False)
        with self.assertRaisesRegex(ValueError, "Ligue Usar com o CorrerIA"):
            self.text()
        self.assertEqual(self.central.asked, [])

    def test_what_the_reader_cannot_read(self):
        self.central.reply = (502, {"erro": "O site não deixa programas lerem essa página.", "motivo": "robots"})
        with self.assertRaisesRegex(ValueError, r"^O site não deixa programas lerem essa página\. Tente um print dela\.$"):
            self.text()
        self.site.rotas["/p"] = "<p>Cartão Exemplo, com sala VIP e seguro para o celular da casa.</p><script>1</script>"
        self.assertIn("com sala VIP", self.text(), "o pouco que a leitura simples trouxe continua valendo")
        self.site.rotas["/p"] = SHELL
        self.shows("<p>oi</p>")
        for page in (SHELL, "<p>oi</p>"):  # também a que não tem o que montar
            self.site.rotas["/p"] = page
            with self.assertRaisesRegex(ValueError, r"^A página não mostrou o texto\. Tente um print dela\.$"):
                self.text()
        self.assertEqual(len(self.central.asked), 3)


class ByThemselves(Base):
    def test_the_yearly_plan(self):
        service = dict(subscription_tips.POR_ID["spotify"], url=self.url)
        self.shows("<h2>Premium Individual</h2><p>R$ 23,90 por mês</p><p>R$ 239,00 por ano</p>")
        read = lambda: savings_tips.conferir_fonte(service, S.ler())["status"]
        with mock.patch.object(savings_tips, "FONTES_MOCK", ""):
            self.assertIn(read(), ("ok", "nao_confere"), "os preços do navegador chegaram à IA")
            self.central.reply = (502, {"erro": "x", "motivo": "nao_abriu"})
            self.assertEqual(read(), "sem_precos")
            self.reader(False)
            self.assertEqual(read(), "sem_navegador")
        self.assertIn("Ligue o Leitor de página no CorrerIA", subscription_tips.TEXTOS["sem_navegador"])

    def test_the_promotions(self):
        service = dict(promotion_search.POR_ID["paramount"], url=self.url)
        self.shows("<h2>Essencial</h2><p>R$ 24,90/mês</p>")
        with mock.patch.object(promotions, "PROMOS_BASE", ""), mock.patch.object(promotions, "promo_busca", side_effect=lambda serv, d, base, velho, why: {**base, "status": why}) as search:
            read = promotions.ler_pagina_promo(service, S.ler())
            self.assertNotIn(read["status"], ("sem_precos", "sem_acesso"))
            search.assert_not_called()
            self.reader(False)
            read = promotions.ler_pagina_promo(service, S.ler())
            self.assertEqual((read["status"], read["navegador"]), ("sem_precos", True))

    def test_the_offers_of_a_bank(self):
        self.shows("<h2>CDB Banco Sol</h2><p>110% do CDI, com liquidez diária, a partir de R$ 100,00</p>")
        read = investment_offers.ler_pagina_ofertas(self.url, S.ler())
        self.assertNotIn(read["status"], ("sem_acesso",))
        self.assertEqual(len(self.central.asked), 1)
        self.reader(False)
        read = investment_offers.ler_pagina_ofertas(self.url, S.ler())
        self.assertEqual((read["status"], read["navegador"]), ("sem_ofertas", True))

    def test_the_screen_knows_a_page_needs_a_browser(self):
        d = S.ler()
        d["bancos"] = [{"id": "b", "nome": "Banco Sol", "ofertas": self.url}]
        S.salvar(d, versao=False)
        self.addCleanup(investment_offers.oport_gravar, {})
        investment_offers.oport_gravar({"paginas": {self.url: {"status": "sem_ofertas", "navegador": True, "em": S.agora_iso(), "ofertas": []}}})
        self.reader(False)
        self.assertTrue(investment_offers.oport_estado(S.ler(), disparar=False)["navegador"])
        self.reader(True)
        self.assertFalse(investment_offers.oport_estado(S.ler(), disparar=False)["navegador"], "ligado, o aviso sai")


if __name__ == "__main__":
    unittest.main()
