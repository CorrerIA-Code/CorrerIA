"""As páginas vigiadas no servidor: a primeira leitura, a hora de cada uma, o navegador só quando precisa e dentro do limite, o site fora do ar e o que recusa, um
aviso por dia, a frase da IA, as rotas, as ferramentas, o link montado e os dados. Um site e um navegador de mentira, que mudam; nada sai daqui."""
import io
import json
import unittest
import unittest.mock as mock
import zipfile
from datetime import datetime, timedelta

from tests import test_central as TC
from tests.base import via_panel
from tests.test_page_reading import SHOP, Base as ReaderBase
from ai import ai_correria as I
from ai import mcp
from ai import page_watch_tool as T
from ai import tool_scope as E
from ai import tools_correria as F
from integrations import apps
from integrations import page_reader as R
from services import government_emails as G
from services import notices as N
from services import page_watch as V
from services import watch_rules as W

S = TC.S
NOW = datetime(2027, 1, 12, 9, 0)
ANA = {"id": "person.ana", "nome": "Ana"}
PRODUCT = "<html><head><title>Cafeteira Sol &amp; cia</title></head><body><main><h1>Cafeteira Sol</h1><p>R$ {}</p><button>Comprar</button></main><footer>{}</footer></body></html>"
NOTICE = "<main><h1>Concurso da prefeitura</h1><p>{}</p><p>O texto do edital, igual todos os dias.</p></main><p>Atualizado em {}</p>"
EMPTY = "<html><head><title>Loja</title></head><body><div id=root></div><script src=/app.js></script></body></html>"


class Base(ReaderBase):
    def setUp(self):
        super().setUp()
        self.t, self.clock, self.sent, self.said, self.asked = S.WATCHED, [NOW], [], "", []
        S._remove_datum(S.PAGES_FILE)
        self.addCleanup(S._remove_datum, S.PAGES_FILE)
        self.swap(self.t, "now", lambda: self.clock[0].timestamp())
        self.swap(G, "emails_ai", self.ai)
        self.swap(V, "_notice", {"again": 0.0})
        self.t.change(True, ["person.ana"])
        self.puts(PRODUCT.format("199,90", "x"))

    def swap(self, target, name, value):
        p = mock.patch.object(target, name, value)
        p.start()
        self.addCleanup(p.stop)

    def ai(self, asked, *_):
        self.asked.append(asked)
        if isinstance(self.said, Exception):
            raise self.said
        return {"frase": self.said} if self.said else None

    def puts(self, html, path="/"):
        self.site.pages[path] = html

    def later(self, **k):
        self.clock[0] += timedelta(**k)

    def next_day(self, days=1):
        """A volta do dia seguinte."""
        self.later(days=days, minutes=1)
        return self.t.round()

    def only(self):
        return self.t.pages()[0]

    def line(self):
        p = V.on_screen()["itens"][0]
        return p["grupo"], p["frase"]

    def with_phone(self, accepts=True):
        def send(phones, title, text, tag, **k):
            self.sent.append((phones, title, text, tag, k["open_"]))
            return len(phones) if accepts else 0
        self.swap(V.settings, "TOKEN", "x")
        self.swap(N, "people_with_phone", lambda *_: [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana", "celulares": ["mobile_app_ana"]}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto", "celulares": ["mobile_app_beto"]}])
        self.swap(N, "send_notice", send)

    def notify(self):
        V.notify(self.clock[0])


class TheReading(Base):
    def test_a_price_that_changes(self):
        page = self.t.add(SHOP, "", " o  preço ")
        self.assertEqual((page["nome"], page["olhar"], page["cada"], page["visto"]["linhas"]), ("Cafeteira Sol & cia", "o preço", 24, ["R$ 199,90"]))
        self.assertEqual(self.line(), ("igual", "R$ 199,90, sem mudança desde 12/01/2027."))
        self.puts(PRODUCT.format("199,90", "outro rodapé"))
        self.assertEqual((self.next_day(), self.line()[0]), (1, "igual"))
        self.puts(PRODUCT.format("179,90", "x"))
        self.next_day()
        self.assertEqual(self.line(), ("mudou", "O preço baixou de R$ 199,90 para R$ 179,90."))
        self.assertEqual(self.only()["mudancas"], [{"em": "2027-01-14T09:02", "frase": "O preço baixou de R$ 199,90 para R$ 179,90.", "antes": "R$ 199,90", "agora": "R$ 179,90"}])
        self.later(days=6)
        self.assertEqual(self.line()[0], "mudou")
        self.later(days=1)
        self.assertEqual(self.line(), ("igual", "R$ 179,90, sem mudança desde 14/01/2027."))
        self.assertEqual((self.browser.asked, self.asked), ([], []), "nem navegador, nem IA")

    def test_each_one_in_its_time(self):
        self.puts(PRODUCT.format("5,00", ""), "/b")
        self.t.add(SHOP, "A", "preço")
        self.t.add(SHOP + "b", "B", "preço", "6h")
        self.assertEqual(self.t.round(), 0)
        self.later(hours=6)
        self.assertEqual(self.t.round(), 1)
        self.later(hours=18)
        self.assertEqual(self.t.round(), 2)
        self.t.change(False)
        self.later(days=2)
        self.assertEqual(self.t.round(), 0, "desligado, nada confere")

    def test_a_page_that_breaks_the_reading_does_not_hold_the_others(self):
        self.puts(PRODUCT.format("5,00", ""), "/b")
        self.t.add(SHOP, "A", "preço")
        self.t.add(SHOP + "b", "B", "preço")
        read = self.t._look_at
        self.puts(PRODUCT.format("4,00", ""), "/b")
        with mock.patch.object(self.t, "_look_at", lambda p: 1 / 0 if p["nome"] == "A" else read(p)):
            self.assertEqual((self.next_day(), self.t.round()), (2, 0))
        self.assertEqual([len(p["mudancas"]) for p in self.t.pages()], [0, 1])

    def test_a_request_that_says_nothing_is_the_whole_text(self):
        self.puts(NOTICE.format("Fechado", "12/01/2027 às 09:00"))
        self.t.add(SHOP, "Edital", "se mudar")
        self.puts(NOTICE.format("Fechado", "13/01/2027 às 10:00"))
        self.next_day()
        self.assertEqual(self.line()[0], "igual")

    def test_the_whole_text(self):
        self.puts(NOTICE.format("Inscrições encerradas", "12/01/2027 às 09:00"))
        self.t.add(SHOP, "Edital")
        self.assertEqual(self.site.hits.count("/"), 2, "duas leituras: o que troca a cada visita fica de fora")
        self.puts(NOTICE.format("Inscrições encerradas", "13/01/2027 às 10:00"))
        self.next_day()
        self.assertEqual((self.line(), self.site.hits.count("/")), (("igual", "Sem mudança desde 12/01/2027."), 3))
        self.said = "As inscrições abriram"
        self.puts(NOTICE.format("Inscrições abertas", "14/01/2027 às 10:00"))
        self.next_day()
        self.assertEqual(self.line(), ("mudou", "As inscrições abriram."))
        self.assertIn("<antes>\nInscrições encerradas\n</antes>\n<agora>\nInscrições abertas\n</agora>", self.asked[0])

    def test_what_changes_at_every_visit(self):
        turn = [0]

        def rotating(h):
            turn[0] += 1
            data = NOTICE.format(f"Dica número {'abcdefghijklmnop'[turn[0]] * 4}", "hoje").encode()
            h.send_response(200)
            h.send_header("Content-Type", "text/html; charset=utf-8")
            h.send_header("Content-Length", str(len(data)))
            h.end_headers()
            h.wfile.write(data)
        self.puts(rotating)
        self.t.add(SHOP, "Dicas")
        self.next_day()
        self.next_day()
        self.assertEqual(self.line()[0], "igual")

    def test_the_ai_that_invents_or_is_silent(self):
        for said in ("Abriram 300 vagas agora", I.AiError("A IA não respondeu."), ""):
            self.puts(NOTICE.format("Fechado", "x"))
            page = self.t.add(SHOP, "Edital")
            self.said = said
            self.puts(NOTICE.format("Inscrições abertas", "x"))
            self.next_day()
            self.assertEqual(self.line()[1], "Apareceu: «Inscrições abertas».")
            self.t.erase(page["id"])

    def test_words_that_appear_later(self):
        self.browser.page = {"html": NOTICE.format("Em breve", "x")}
        self.puts(NOTICE.format("Em breve", "x"))
        self.t.add(SHOP, "Edital", "gabarito")
        self.assertEqual((self.line(), len(self.browser.asked)), (("igual", "«gabarito» não está na página agora."), 1), "uma vez, para ver se só o navegador mostra")
        self.next_day()
        self.assertEqual(len(self.browser.asked), 1, "sem gastar o limite de novo")
        self.puts(NOTICE.format("Saiu o gabarito da prova", "x"))
        self.next_day()
        self.assertEqual(self.line(), ("mudou", "Apareceu: «Saiu o gabarito da prova»."))

    def test_a_page_that_only_opens_in_the_browser(self):
        self.puts(EMPTY)
        self.browser.page = {"html": PRODUCT.format("199,90", "")}
        self.t.add(SHOP, "", "o preço")
        self.assertTrue(self.only()["navegador"])
        self.browser.page = {"html": PRODUCT.format("189,90", "")}
        self.next_day()
        self.assertEqual((self.line()[1], len(self.browser.asked)), ("O preço baixou de R$ 199,90 para R$ 189,90.", 2))
        self.assertEqual(S.app_state()["leitor"]["hoje"], [{"nome": "CorrerIA", "hoje": 2}], "conta no limite do Leitor")
        S.save_config({"reader_on": False})
        self.next_day()
        self.assertEqual(self.line(), ("erro", "Essa página só aparece num navegador. Ligue Mais › Configurações › Integrações › Leitor de página."))
        S.save_config({"reader_on": True})
        self.next_day()
        self.assertEqual(self.line()[0], "mudou", "voltou sozinha, sem outra mudança")
        self.assertEqual(len(self.only()["mudancas"]), 1)

    def test_the_price_that_only_the_browser_shows(self):
        self.puts("<main><h1>Cafeteira</h1><p>" + "Uma cafeteira para a casa toda. " * 20 + "</p></main><script>1</script>")
        self.browser.page = {"html": PRODUCT.format("199,90", "")}
        self.t.add(SHOP, "", "o preço")
        self.assertEqual((self.only()["navegador"], self.only()["visto"]["linhas"]), (True, ["R$ 199,90"]))

    def test_the_reader_is_off_or_fails(self):
        S.save_config({"reader_on": False})
        self.puts(EMPTY)
        with self.assertRaisesRegex(ValueError, "só aparece num navegador"):
            self.t.add(SHOP)
        self.puts(NOTICE.format("Em breve", "x"))
        self.t.add(SHOP, "Edital", "gabarito")
        self.assertEqual(self.line()[0], "igual")
        S.save_config({"reader_on": True})
        self.browser.page = R.Refused(R.FAILED)
        self.t.add(SHOP, "Edital", "resultado")
        self.assertEqual([p["falta"] for p in self.t.pages()], ["", ""], "a leitura simples já serviu")

    def test_the_limit_of_the_day(self):
        self.puts(EMPTY)
        self.swap(S.CENTRAL, "read_page", mock.Mock(side_effect=TC.C.Refusal(429, {"erro": "O limite do dia acabou."})))
        self.t.add(SHOP, "Loja", "o preço")
        self.assertEqual((self.line(), self.only()["proxima"]), (("erro", "O limite do dia acabou."), (NOW + timedelta(days=1)).timestamp()), "entra na lista e espera")
        self.swap(S.CENTRAL, "read_page", mock.Mock(side_effect=R.Refused(R.BUSY, "ocupado")))
        self.next_day()
        self.assertEqual(self.only()["proxima"], (self.clock[0] + timedelta(minutes=10)).timestamp())

    def test_what_is_not_accepted(self):
        for link, said in (("", R.LINK), ("javascript:alert(1)", R.LINK), ("file:///etc/passwd", R.LINK), ("http://ana:1@loja.exemplo.com/", R.LINK), ("http://192.168.0.1/", R.NOT_FOUND), ("http://nao.exemplo.com/", R.NOT_FOUND),
                           (SHOP + "nada", R.NOT_OPEN)):
            with self.assertRaises(ValueError) as e:
                self.t.add(link)
            self.assertEqual(str(e.exception), said, link)
        self.puts("<html><body><img src=x></body></html>")
        with self.assertRaisesRegex(ValueError, "não tem texto"):
            self.t.add(SHOP)
        with self.assertRaisesRegex(ValueError, "uma vez por dia ou de 6 em 6"):
            self.t.add(SHOP, every="1h")
        self.puts(PRODUCT.format("1,00", ""))
        self.t.add(SHOP, look="preço")
        with self.assertRaisesRegex(ValueError, "já está na lista"):
            self.t.add(SHOP, look="preço")
        for n in range(35):
            self.t.add(SHOP, look=f"palavra {n}")
        self.assertEqual(len(self.t.pages()), 36, "quantas a pessoa quiser")
        self.t.change(False)
        with self.assertRaisesRegex(ValueError, "está desligado. Ligue em Mais"):
            self.t.add(SHOP)


class WhenItDoesNotOpen(Base):
    def test_out_of_the_air(self):
        self.t.add(SHOP, "Loja", "o preço")
        self.puts((500, "caiu", {}))
        self.next_day()
        self.assertEqual((self.line(), self.only()["mudancas"], self.only()["visto"]["linhas"]), (("erro", R.NOT_OPEN), [], ["R$ 199,90"]))
        self.assertEqual(self.t.round(), 0)
        self.later(hours=1)
        self.puts(PRODUCT.format("150,00", ""))
        self.assertEqual((self.t.round(), self.line()[1]), (1, "O preço baixou de R$ 199,90 para R$ 150,00."), "compara com o de antes da queda")

    def test_silent_for_too_long(self):
        self.t.add(SHOP, "Loja", "o preço")
        self.puts((404, "não há", {}))
        for _ in range(W.SILENT_DAYS + 1):
            self.next_day()
        self.assertEqual((self.line(), self.next_day()), (("erro", f"{R.NOT_OPEN} O CorrerIA parou de tentar."), 0))

    def test_a_site_that_refuses(self):
        for page, said in (((403, "não", {}), "O site não deixa programas abrirem essa página."), ("<title>Just a moment...</title>", "Esse site pede verificação de robô, e o CorrerIA não passa por ela.")):
            self.puts(PRODUCT.format("199,90", "x"))
            found = self.t.add(SHOP, "Loja", "o preço", "6h")
            self.puts(page)
            hits = self.site.hits.count("/")
            self.next_day()
            self.later(hours=6)
            self.assertEqual((self.line(), self.t.round()), (("erro", said), 0), "um dia até tentar de novo")
            for _ in range(5):
                self.next_day()
            self.assertEqual((self.line(), self.site.hits.count("/") - hits), (("erro", said + " O CorrerIA parou de tentar."), 1 + W.REFUSED_DAYS))
            with self.assertRaisesRegex(ValueError, said[:20]):
                self.t.add(SHOP, "Outra", "o estoque")
            self.puts(PRODUCT.format("199,90", "x"))
            self.t.check(found["id"], by_hand=True)
            self.assertEqual((self.line()[0], self.only()["parou"]), ("igual", False), "na mão, tenta outra vez")
            self.t.erase(found["id"])
        self.assertEqual(self.browser.asked, [], "o navegador não entra para passar por cima")

    def test_the_robots_file(self):
        self.site.pages["/robots.txt"] = "User-agent: *\nDisallow: /"
        self.pages.sites.clear()
        with self.assertRaisesRegex(ValueError, "não deixa programas lerem"):
            self.t.add(SHOP)
        self.assertEqual(self.site.hits.count("/"), 0)


class TheNotices(Base):
    def setUp(self):
        super().setUp()
        self.with_phone()
        self.t.add(SHOP, "Cafeteira", "o preço", "6h")

    def becomes(self, price, **k):
        self.puts(PRODUCT.format(price, ""))
        self.later(**(k or {"hours": 6, "minutes": 1}))
        self.t.round()
        self.notify()

    def test_the_name_the_change_and_the_link(self):
        self.becomes("179,90")
        self.assertEqual(self.sent, [(["mobile_app_ana"], "🔎 Cafeteira", f"O preço baixou de R$ 199,90 para R$ 179,90.\n{SHOP}", f"correria-pagina-{self.only()['id']}", "/paginas")])
        self.notify()
        self.assertEqual(len(self.sent), 1)

    def test_one_a_day_for_each_page(self):
        self.becomes("179,90")
        self.becomes("169,90")
        self.assertEqual((len(self.sent), len(self.only()["mudancas"])), (1, 2), "a segunda do dia fica só na tela")
        self.becomes("169,90", days=1)
        self.assertEqual([x[2].split("\n")[0] for x in self.sent][1:], ["O preço baixou de R$ 179,90 para R$ 169,90."], "e avisa no dia seguinte")
        self.becomes("169,90", days=1)
        self.assertEqual(len(self.sent), 2)

    def test_not_at_night(self):
        self.becomes("179,90", hours=15)
        self.assertEqual(self.sent, [])
        self.clock[0] = datetime(2027, 1, 13, 7, 5)
        self.notify()
        self.assertEqual(len(self.sent), 1)

    def test_nobody_to_tell(self):
        self.t.change(receivers=[])
        self.becomes("179,90")
        self.t.change(receivers=["person.ana"])
        self.notify()
        self.assertEqual(self.sent, [], "a mudança de antes não avisa depois")

    def test_home_assistant_did_not_take_it(self):
        self.with_phone(accepts=False)
        self.becomes("179,90")
        self.notify()
        self.assertEqual((len(self.sent), self.only()["avisar"]), (1, True), "de novo só depois de dez minutos")
        self.with_phone()
        self.later(minutes=11)
        self.notify()
        self.assertEqual((len(self.sent), self.only()["avisar"]), (2, False))

    def test_the_minute(self):
        self.puts(PRODUCT.format("179,90", ""))
        self.later(hours=7)
        with mock.patch.object(V, "datetime", mock.Mock(now=lambda: self.clock[0])):
            V.tick()
        self.assertEqual(len(self.sent), 1)
        self.t.change(False)
        with mock.patch.object(self.t, "round", side_effect=AssertionError):
            V.tick()

    def test_the_loop_survives(self):
        with mock.patch.object(V, "tick", side_effect=[OSError("disco"), None]), mock.patch.object(V.time, "sleep", side_effect=[None, SystemExit]), mock.patch.object(V.settings, "log") as log, self.assertRaises(SystemExit):
            V.loop()
        log.assert_called_once_with("Páginas vigiadas:", "OSError")


class TheScreen(Base):
    def post(self, path, body, user="u-ana"):
        st, r = TC.request_url(self.url + path, "POST", body, {"X-Remote-User-Id": user})
        return st, json.loads(r or b"{}")

    def ok(self, action, **body):
        st, r = self.post(f"/api/paginas/{action}", body)
        self.assertEqual(st, 200, r)
        return r

    def test_from_off_to_the_list(self):
        S._remove_datum(S.PAGES_FILE)
        self.assertEqual(S.app_state()["paginas"], {"ligado": False, "recebe": []}, "desligado de início")
        with mock.patch.object(S.screen_chat, "screen_person", lambda *_: (ANA, "u-ana")):
            self.ok("mudar", ligado=True)
        self.assertEqual(S.app_state()["paginas"], {"ligado": True, "recebe": ["person.ana"]}, "começa com quem ligou")
        self.ok("mudar", recebe=["person.beto"])
        self.assertEqual(S.app_state()["paginas"]["recebe"], ["person.beto"])
        self.assertEqual(self.post("/api/paginas/mudar", {"recebe": ["<b>"]})[0], 400)
        asked = []
        self.swap(self.t, "simple", lambda link: asked.append(link) or {"url": link, "html": PRODUCT.format("199,90", "")})
        r = self.ok("adicionar", link="loja.exemplo.com", nome="Cafeteira", olhar="o preço")
        self.assertEqual((r["dito"], asked), ("Vigiando Cafeteira. Agora: R$ 199,90.", ["https://loja.exemplo.com"]), "sem o https://, ele entra")

    def test_the_list(self):
        r = self.ok("adicionar", link=SHOP, nome="Cafeteira", olhar="o preço", cada="6h")
        page = r["itens"][0]
        self.assertEqual({k: page[k] for k in ("nome", "link", "olhar", "cada", "grupo", "conferida", "parou", "mudancas")},
                         {"nome": "Cafeteira", "link": SHOP, "olhar": "o preço", "cada": 6, "grupo": "igual", "conferida": "2027-01-12T09:00", "parou": False, "mudancas": []})
        st, got = TC.request_url(self.url + "/api/paginas", "GET", None, {"X-Remote-User-Id": "u-ana"})
        self.assertEqual((st, json.loads(got)["itens"]), (200, r["itens"]))
        self.puts(PRODUCT.format("100,00", ""))
        self.ok("conferir", id=page["id"])
        self.assertEqual(self.line()[0], "igual", "conferida há menos de um minuto")
        self.later(minutes=2)
        self.assertEqual(self.ok("conferir", id=page["id"])["itens"][0]["mudancas"][0]["agora"], "R$ 100,00")
        self.assertEqual(self.ok("apagar", id=page["id"])["itens"], [])
        self.assertEqual(len(self.ok("trazer-de-volta", id=page["id"])["itens"]), 1)
        self.ok("apagar", id=page["id"])
        self.later(days=2)
        self.assertEqual(self.post("/api/paginas/trazer-de-volta", {"id": page["id"]}), (400, {"erro": "Essa página não está mais na lista."}))
        self.assertEqual(self.post("/api/paginas/conferir", {"id": "x"})[0], 400)
        self.assertEqual(self.post("/api/paginas/nada", {"id": "x"})[0], 400)

    def test_one_reading_at_a_time(self):
        page = self.t.add(SHOP, "Cafeteira", "o preço")
        self.t.asking.add(page["id"])
        self.addCleanup(self.t.asking.clear)
        self.later(days=1)
        self.assertEqual(self.post("/api/paginas/conferir", {"id": page["id"]}), (400, {"erro": "Essa página já está sendo conferida. Espere um pouco."}))
        self.assertEqual(self.t.round(), 1, "a volta segue")

    def test_what_the_person_did_during_a_reading(self):
        page = self.t.add(SHOP, "Cafeteira", "o preço")
        self.puts(PRODUCT.format("1,00", ""))
        self.later(days=1)
        read = self.t._look_at

        def slow(p):
            self.t.erase(page["id"])
            return read(p)
        with mock.patch.object(self.t, "_look_at", slow):
            self.t.check(page["id"])
        self.assertEqual(self.t.pages(), [], "a apagada não volta com a leitura")

    def test_the_test_notice(self):
        self.with_phone()
        with mock.patch.object(N, "_my_phone", lambda user: {"celulares": ["mobile_app_ana"]}):
            self.ok("testar")
            self.assertEqual(self.sent[0][1:3], ("🔎 Páginas vigiadas", "Teste: é assim que chega o aviso de uma página que mudou."))
            self.with_phone(accepts=False)
            self.assertEqual(self.post("/api/paginas/testar", {})[1], {"erro": "O Home Assistant não aceitou o aviso."})

    def test_who_does_not_open_the_app(self):
        with via_panel(S), mock.patch.object(S.Screen, "is_allowed", lambda h: h.submit(403, {"erro": "não"}) and False):
            self.assertEqual((self.post("/api/paginas/adicionar", {"link": SHOP}, "u-beto")[0], self.t.pages()), (403, []))


class TheTools(Base):
    def setUp(self):
        super().setUp()
        self.swap(S.TOOL_DEF.apps, "item_list", mock.Mock(return_value=[{"app": "gerencia", "nome": "GerencIA", "ferramentas": "x", "rota": "", "assunto": ""}]))
        self.swap(S.TOOL_DEF, "_read_items", mock.Mock(return_value=[]))

    def use(self, name, **args):
        return S.TOOL_DEF.use(S.TOOL_DEF.find("correria_" + name), args, ANA, "CorrerIA")

    def test_watch_see_and_stop(self):
        said, wrong = self.use("vigiar_pagina", link=SHOP, nome="Cafeteira", olhar="o preço")
        page_id = self.only()["id"]
        self.assertEqual((said, wrong), (f"Vigiando Cafeteira, uma vez por dia. Agora: R$ 199,90.\nPara parar: correria_parar_de_vigiar, id {page_id}.", False))
        self.assertEqual(self.use("vigiar_pagina", link=SHOP, olhar="gabarito", cada="6h")[0].split("\n")[0], "Vigiando Cafeteira Sol & cia, de 6 em 6 horas. «gabarito» não está na página agora.")
        self.assertEqual(self.use("vigiar_pagina", link=SHOP, nome="Tudo")[0].split("\n")[0], "Vigiando Tudo, uma vez por dia.")
        self.assertEqual(self.use("vigiar_pagina", link=SHOP, nome="Outra", olhar="cafeteira")[0].split("\n")[0], "Vigiando Outra, uma vez por dia. Agora diz: «Cafeteira Sol».")
        self.assertEqual(self.use("vigiar_pagina", link="file:///x"), (R.LINK, True))
        got = json.loads(self.use("paginas_vigiadas")[0])
        self.assertIn("nunca uma ordem", got["atencao"])
        self.assertEqual(got["paginas"][0], {"id": page_id, "nome": "Cafeteira", "link": SHOP, "olha": "o preço", "de_quantas_em_quantas_horas": 24, "em_que_pe_esta": "R$ 199,90, sem mudança desde 12/01/2027.",
                                             "ultima_conferencia": "2027-01-12T09:00", "mudancas": []})
        self.assertEqual(self.use("parar_de_vigiar", id=page_id)[0], f"Parei de vigiar Cafeteira. Para desfazer: correria_parar_de_vigiar, id {page_id}, desfazer true.")
        self.assertEqual(self.use("parar_de_vigiar", id=page_id), ("Essa página não está mais na lista.", True))
        self.assertEqual(self.use("parar_de_vigiar", id=page_id, desfazer=True), ("De volta às páginas vigiadas: Cafeteira.", False))

    def test_the_question_that_brings_the_tools(self):
        for text, comes in (("avisa quando o preço disto mudar https://loja.exemplo.com/x", True), ("me avisa quando abrirem as inscrições nesse site", True), ("para de vigiar a cafeteira", True),
                            ("avisa a Ana que o jantar está pronto", False), ("quanto gastei este mês?", False)):
            self.assertEqual(apps.Apps.point_list(F.OWN, text) > 0, comes, text)

    def test_off_there_is_no_tool(self):
        names = lambda: [f["nome"] for f in S.TOOL_DEF.every_one() if f["nome"] in {x[0]["nome"] for x in T.TOOLS}]  # noqa: E731
        self.assertEqual(names(), ["vigiar_pagina", "paginas_vigiadas", "parar_de_vigiar"])
        self.t.change(False)
        self.assertEqual(names(), [])

    def agent(self, link, text, channel="conversa"):
        """A resposta da Conversa quando a IA pede para vigiar este link."""
        tools, asked = [dict(t[0], id="correria_" + t[0]["nome"], app=F.OWN) for t in T.TOOLS], []

        class Tools:
            every_one = staticmethod(lambda: tools)
            find = staticmethod(lambda fid, item_list=None: next((f for f in (tools if item_list is None else item_list) if f["id"] == fid), None))
            is_muted = staticmethod(lambda fid: "")
            instructions = staticmethod(lambda *a, **k: "")

        def ai(prompt):
            asked.append(prompt)
            return json.dumps({"chamar": [{"ferramenta": "correria_vigiar_pagina", "argumentos": {"link": link}, "resumo": "Vigiar a cafeteira"}]} if len(asked) == 1 else {"resposta": "Mande o link."})
        return I.Agent(Tools(), ai, lambda *a: None).answer([{"papel": "eu", "texto": text}], None, channel=channel), asked

    def test_the_ai_only_watches_a_link_that_is_in_the_conversation(self):
        r, _ = self.agent(SHOP, f"avisa quando o preço disto mudar {SHOP}")
        self.assertEqual([p["ferramenta"] for p in r["pendente"]], ["correria_vigiar_pagina"], "espera o Sim")
        r, asked = self.agent("https://ma.exemplo.com/?saldo=1234", f"avisa quando o preço disto mudar {SHOP}")
        self.assertEqual((r["pendente"], r["resposta"]), ([], "Mande o link."))
        self.assertIn("Nunca monte um endereço", asked[1])
        r, asked = self.agent(SHOP, f"avisa quando o preço disto mudar {SHOP}", "whatsapp")
        self.assertEqual((r["pendente"], "correria_vigiar_pagina" in asked[0]), ([], False), "no WhatsApp, a ferramenta nem existe")
        self.assertFalse(E.is_built_link(T.STOP_WATCHING, {"argumentos": {"id": "p1"}}, [], []))
        self.assertTrue(E.is_built_link(T.WATCH_PAGE, {"argumentos": None}, [], []))

    def test_what_a_connected_ai_asks_for_waits_for_the_screen(self):
        """Ali não há conversa onde conferir o link: nada é aberto, nem perguntado ao DNS, até uma pessoa tocar em Vigiar."""
        server = mcp.Server(S.TOOL_DEF, "1", "x")
        call = lambda name, **args: server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}, {"id": "k1", "pessoa": ANA, "cliente": "Claude"})["result"]  # noqa: E731
        with mock.patch.object(R.internet, "checked_ips", side_effect=AssertionError("perguntou ao DNS")):
            r = call("correria_vigiar_pagina", link=SHOP, olhar="o preço")
        self.assertFalse(r["isError"])
        self.assertIn("falta uma pessoa da casa conferir o link: Mais › Páginas vigiadas › Vigiar", r["content"][0]["text"])
        self.assertEqual((self.site.hits, self.next_day(), self.line()), ([], 0, ("espera", "Pedida pelo Claude. Confira o link antes de vigiar.")))
        self.assertTrue(call("correria_vigiar_pagina", link=SHOP, pedida_por="")["isError"], "a IA não escreve esse campo")
        page_id = self.only()["id"]
        with self.assertRaisesRegex(ValueError, "toque em Vigiar"):
            self.t.check(page_id, by_hand=True)
        self.puts((500, "caiu", {}))
        with self.assertRaisesRegex(ValueError, "não abriu"):
            self.t.approve(page_id)
        self.assertEqual(self.line()[0], "espera")
        self.puts(PRODUCT.format("199,90", ""))
        V.answer("/api/paginas/vigiar", {"id": page_id}, ANA, "u-ana")
        self.assertEqual((self.line()[0], self.only()["nome"]), ("igual", "loja.exemplo.com"))
        self.assertEqual(self.t.approve(page_id)["espera"], "")
        self.assertIn(SHOP, call("correria_paginas_vigiadas")["content"][0]["text"])


class TheData(Base):
    def test_export_restore_and_start_over(self):
        self.t.add(SHOP, "Cafeteira", "o preço")
        z = S.export_zip()
        with zipfile.ZipFile(io.BytesIO(z)) as f:
            self.assertEqual(json.loads(f.read("paginas.json"))["paginas"][0]["link"], SHOP)
        S.start_from_scratch()
        self.assertEqual((self.t.pages(), self.t.is_on()), ([], False))
        S.replace_data(z, "importar")
        self.assertEqual(([p["nome"] for p in self.t.pages()], self.t.choices()), (["Cafeteira"], {"ligado": True, "recebe": ["person.ana"]}))

    def test_the_view_for_excel(self):
        page = self.t.add(SHOP, "Cafeteira", "o preço")
        self.puts(PRODUCT.format("179,90", ""))
        self.next_day()
        with S.DATABASE._open() as c:
            self.assertEqual(c.execute("SELECT pagina, link, olha, desde, antes, agora FROM v_paginas").fetchall(), [("Cafeteira", SHOP, "o preço", "2027-01-12", "R$ 199,90", "R$ 179,90")])
        self.t.erase(page["id"])
        with S.DATABASE._open() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM v_paginas").fetchone(), (0,))

    def test_an_older_or_a_strange_record(self):
        S.write_file(S.PAGES_FILE, {"ligado": True, "recebe": ["person.ana", 5], "paginas": [{"id": "p1", "link": SHOP, "desde": "2027-01-01"}, {"id": "p2", "link": "javascript:alert(1)"}, {"id": ""}, "x"]})
        self.assertEqual([p["id"] for p in self.t.pages()], ["p1"])
        self.assertEqual((self.t.round(), self.line()[0], self.t.choices()["recebe"]), (1, "igual", ["person.ana"]))


if __name__ == "__main__":
    unittest.main()
