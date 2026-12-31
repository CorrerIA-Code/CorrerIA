"""O que era curto por cuidado vem inteiro: as listas do quadro, as lojas do e-mail, a pasta de fotos, o que chega do celular, o Programar. E o que é de fora vem das
tabelas: as chaves, os provedores de e-mail, os erros do PacoteVício e o áudio da Alexa. Tudo inventado."""
import json
import os
import re
import shutil
import tempfile
import unittest
import unittest.mock as mock
from datetime import date

from tests.test_board import S
from board import pages, settings as board_settings  # noqa: E402
from helpers import key_shape  # noqa: E402
from ai import search_tools  # noqa: E402
from integrations import coding_texts, echo_devices, gov_mailbox, phone_share, photo_folder, sheet_rows, youtube  # noqa: E402
from services import coding_queue, gov_rules, number_options, service_errors, tracking  # noqa: E402
from shared import home_country  # noqa: E402
from shared.live_tables import bundled  # noqa: E402

LOOKS = re.compile(r"^tvly-[a-z]{16}$")
ANA = {"nome": "Ana", "login": "u-ana"}


class Keys(unittest.TestCase):
    def test_who_decides_is_the_test(self):
        with key_shape.tested("novo-jeito-de-chave-123", "Tavily", LOOKS, "tvly-"):
            pass  # o teste aceitou: a chave vale, mesmo com outro começo
        with self.assertRaisesRegex(ValueError, r"^Não aceitou\. A chave também parece diferente das que o Tavily costuma dar, que começam com tvly-"), key_shape.tested("novo-jeito-de-chave-123", "Tavily", LOOKS, "tvly-"):
            raise ValueError("Não aceitou.")
        with self.assertRaisesRegex(ValueError, r"^Não aceitou\.$"), key_shape.tested("tvly-" + "a" * 16, "Tavily", LOOKS, "tvly-"):
            raise ValueError("Não aceitou.")

    def test_the_key_of_another_service_stays_here(self):
        for key, service, says in (("sk-ant-abc123456", "ChatGPT", "é do Claude"), ("tvly-abcdefgh", "Crawl4AI", "é do Tavily"), ("curta", "Tavily", "inteira"), ("com espaço no meio", "Tavily", "inteira"), ("AIza12345678", "Claude", "é do Google")):
            with self.assertRaisesRegex(ValueError, says):
                key_shape.check(key, service)
        for service in ("Gemini", "YouTube", "Google"):
            key_shape.check("AIza12345678", service)


class Tables(unittest.TestCase):
    def test_the_mail_of_everyone(self):
        self.assertTrue(all(map(gov_rules.is_of_all, ("gmail.com", "outlook.com.br", "hotmail.com", "proton.me", "zoho.com", "live.com"))))
        self.assertFalse(any(map(gov_rules.is_of_all, ("lojalua.exemplo", "outlookstore.exemplo", "gov.br", ""))))
        self.addCleanup(gov_rules.use_mail_table, bundled(gov_rules.TABLE))
        new = {"provedores": [{"dominios": ["correio-novo.exemplo"]}]}
        gov_rules.check_mail_table(new)
        gov_rules.use_mail_table(new)
        self.assertEqual((gov_rules.is_of_all("correio-novo.exemplo"), gov_rules.is_of_all("gmail.com")), (True, False))
        for wrong in (None, {}, {"provedores": []}, {"provedores": [{"dominios": ["x"]}]}, {"provedores": [{"dominios": ["<b>.com"]}]}):
            with self.assertRaises(ValueError):
                gov_rules.check_mail_table(wrong)

    def test_the_parcel_errors(self):
        self.assertIn("consultas do mês acabaram", tracking.explain("quota_exceeded"))
        self.assertEqual(tracking.explain("codigo_novo"), "O PacoteVício não respondeu. Tente de novo daqui a pouco.")
        self.assertTrue(tracking.explain("multiple_shipments", ["A1", "B2"]).endswith(": A1, B2."))
        self.addCleanup(service_errors.use_table, bundled(service_errors.TABLE))
        data = json.loads(json.dumps(bundled(service_errors.TABLE)))
        data["pacotevicio"]["codigo_novo"] = "O PacoteVício está em manutenção até amanhã."
        service_errors.check_table(data)
        service_errors.use_table(data)
        self.assertEqual(tracking.explain("codigo_novo"), "O PacoteVício está em manutenção até amanhã.")

    def test_the_audio_for_alexa(self):
        self.assertEqual(S.tables.service_limit("alexa", "segundos_do_audio"), 240)
        asked = []
        box = next(c for c in vars(echo_devices).values() if isinstance(c, type) and hasattr(c, "written"))
        box = box.__new__(box)
        box.public_item, box.converter = lambda: "https://casa.exemplo.com", lambda pcm: asked.append(len(pcm)) or b""
        with self.assertRaises(AttributeError):  # só até a gravação virar MP3
            box.written(bytes(32_000 * 300))
        self.assertEqual(asked, [32_000 * 241], "quatro minutos, e não dois")


class HouseCountry(unittest.TestCase):
    def test_where_to_search(self):
        """A busca da IA, dos vídeos e das rádios é a do país da casa; sem ninguém dizer qual, vai sem ele."""
        self.addCleanup(home_country.use, None)
        home_country.use(None)
        self.assertEqual((search_tools.near(search_tools.WEB_SEARCH), search_tools.near(search_tools.CHATGPT_WEB_SEARCH)), (search_tools.WEB_SEARCH, search_tools.CHATGPT_WEB_SEARCH))
        for country in ("BR", "PT"):
            home_country.use(lambda here=country: {"country": here})
            for tool in (search_tools.WEB_SEARCH, search_tools.CHATGPT_WEB_SEARCH):
                self.assertEqual(search_tools.near(tool), {**tool, "user_location": {"type": "approximate", "country": country}})
        asked = []
        with mock.patch.object(youtube, "_grab", lambda url, **_more: asked.append(url) or {}):
            youtube.fetch("k", "receita")
            self.assertIn("regionCode=PT", asked[-1])
            home_country.use(None)
            youtube.fetch("k", "receita")
            self.assertNotIn("regionCode", asked[-1])

    def test_a_full_day_of_the_calendar(self):
        """Um dia com mais compromissos do que a agenda manda por vez: o CorrerIA pede o resto, e a planilha sai inteira."""
        rows, asked = [{"id": n} for n in range(1_203)], []

        def use(name, args):
            start = args.get("a_partir_de", 1)
            asked.append(start)
            part = rows[start - 1:][:500]
            return json.dumps({"encontrados": len(rows), "mostrando": len(part), "eventos": part, **({"proximo": start + 500} if start + 499 < len(rows) else {})})
        day = date(2026, 12, 30)
        self.assertEqual((sheet_rows._events(use, day, day), asked), (rows, [1, 501, 1001]))


class Lists(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_a_long_list_becomes_more_pages(self):
        page = {"id": "sala", "titulo": "Sala", "bloco": "esq_cima", "linhas": [{"nome": "Total", "valor": "30", "destaque": True}] + [{"nome": f"Tomada {n}", "valor": "1 W"} for n in range(30)]}
        flight = {"id": "voo", "titulo": "Voos", "bloco": "esq_cima", "linhas": [{"nome": f"XX{n}", "valor": "", "voo": {"n": n}} for n in range(5)]}
        got = pages.for_screen([page, flight, {"id": "placar", "titulo": "Placar", "bloco": "x", "placar": True}])
        self.assertEqual([(p["id"], p["titulo"], len(p.get("linhas") or [])) for p in got],
                         [("sala", "Sala (1 de 3)", 15), ("sala~2", "Sala (2 de 3)", 15), ("sala~3", "Sala (3 de 3)", 3), ("voo", "Voos (1 de 2)", 4), ("voo~2", "Voos (2 de 2)", 1), ("placar", "Placar", 0)])
        self.assertEqual([r["nome"] for p in got[:3] for r in p["linhas"] if not r.get("destaque")], [f"Tomada {n}" for n in range(30)], "nenhuma some")
        self.assertEqual(pages.for_screen([dict(page, linhas=page["linhas"][:9])])[0]["titulo"], "Sala")
        mine = [{"nome": f"Sensor {n}", "valor": "1"} for n in range(20)]
        self.assertEqual([len(p["linhas"]) for p in pages.for_screen([{"id": "m1", "titulo": "Meus", "bloco": "x", "linhas": mine}])], [8, 8, 4], "sem resumo no alto, oito por página")

    def test_a_list_of_mine_with_many_sensors(self):
        q = {"ligado": True, "trocas": {}, "listas": [{"id": "m1", "nome": "A casa inteira " + "x" * 60, "ligada": True, "bloco": "esq_cima", "sensores": [{"id": f"sensor.t{n}"} for n in range(60)]}]}
        l = board_settings.clear(q)["listas"][0]
        self.assertEqual((len(l["sensores"]), len(l["nome"])), (60, 75))

    def test_a_deep_folder_of_photos(self):
        folder = os.path.join(self.tmp, *photo_folder.FOLDER.split("/"), *[f"p{n}" for n in range(9)])
        os.makedirs(folder)
        with open(os.path.join(folder, "a.jpg"), "wb") as f:
            f.write(b"\xff\xd8\xff")
        self.assertEqual(sum(1 for _ in photo_folder.PhotoFolder(self.tmp)._walk()), 1)

    def test_what_came_from_the_phone(self):
        kept, days, now = {"L": None}, [7], [1_000_000.0]
        m = phone_share.SentItems(lambda: kept["L"], lambda L: kept.update(L=L), lambda: now[0], days=lambda: days[0])
        for n in range(90):
            now[0] += 200
            self.assertTrue(m.by({"login": f"u{n % 9}", "url": "", "texto": f"item {n}"}))
        self.assertEqual(len(m._all()), 90, "todos ficam")
        now[0] += 8 * 86400
        self.assertEqual(len(m._all()), 0)
        days[0] = 0
        self.assertEqual(len(m._all()), 90, "Sempre")
        self.assertEqual((number_options.NUMBERS["celular_dias"].start, number_options.NUMBERS["celular_dias"].unlimited), (7, "Sempre"))

    def test_the_stores_of_before(self):
        box = next(c for c in vars(gov_mailbox).values() if isinstance(c, type) and hasattr(c, "stores"))
        box = box.__new__(box)
        ids, asked = [f"m{n}" for n in range(250)], []
        box.account = mock.Mock(allows=lambda _x: True, ask_for=lambda _m, url: {"id": url.rsplit("/", 1)[1].split("?")[0]})
        box.choices = lambda: {"remetentes": [], "agenda": []}
        box._ids = lambda q, pages: asked.append(pages) or ids
        with mock.patch.object(gov_rules, "domain_of", lambda m: f"loja{int(m['id'][1:]) // 50}.exemplo"), mock.patch.object(gov_mailbox, "domain_store", lambda d: d), \
                mock.patch.object(gov_rules, "who_sent", lambda m, d: ("ok", "Loja", "")):
            got = [box.stores(n) for n in range(3)]
        self.assertEqual([[x["dominio"] for x in r["lojas"]] for r in got], [["loja0.exemplo", "loja1.exemplo"], ["loja2.exemplo", "loja3.exemplo"], ["loja4.exemplo"]])
        self.assertEqual([r["mais"] for r in got], [True, True, False])


class Coding(unittest.TestCase):
    """O pedido comprido, todos os passos, a resposta inteira e os pedidos mais velhos que os da lista."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.time = [1_800_000_000.0]
        self.p = self.new_one()
        self.p.machines["a" * 12] = {"nome": "PC", "chave": "", "desde": 0}
        self.p.alive["a" * 12] = {"n": 0, "visto": 9e12, "foi": {}, "programas": {"claude": {"tem": True, "logado": True, "limites": {}}}, "projetos": [{"id": "b" * 12, "nome": "Loja"}]}

    def new_one(self):
        return coding_queue.Coding(self.tmp, lambda: {"ia": "auto", "fora": []}, lambda *a: None, clock=lambda: self.time[0])

    def ask(self, text="x"):
        self.time[0] += 60
        pid = self.p.ask_for(text, "b" * 12, "auto", ANA)
        return pid, self.p._find(pid)

    def test_a_long_one_goes_whole(self):
        pid, p = self.ask("Corrige isto. " * 3_000)
        self.assertEqual(len(p["texto"]), 41_999)
        for n in range(300):
            self.p._event(p, {"t": "passo", "texto": f"Leu o arquivo {n} " + "z" * 2_000})
        self.p._event(p, {"t": "fim", "texto": "Fiz. " * 20_000, "mudou": [{"nome": f"a{n}.py", "mais": 1, "menos": 0} for n in range(900)]})
        shown = self.p.screen()["pedidos"][0]
        self.assertEqual((len(shown["texto"]), len(shown["mudou"]), len(shown["passos"]), shown["passos_n"]), (100_000, 900, 120, 300))
        steps = self.p.steps(pid)
        self.assertEqual((len(steps), len(steps[0]["texto"]), steps[0]["texto"][:16]), (300, 2_016, "Leu o arquivo 0 "))

    def test_the_old_requests_stay(self):
        ids = []
        for n in range(100):
            pid, p = self.ask(f"pedido {n}")
            self.p._event(p, {"t": "passo", "texto": f"passo {n}"})
            self.p._event(p, {"t": "fim", "texto": "ok", "dif": f"+{n}", "mudou": [{"nome": "a", "mais": 1, "menos": 0}]})
            ids.append(pid)
        self.p = self.new_one()  # o CorrerIA reiniciou
        page = self.p.screen()
        self.assertEqual((len(page["pedidos"]), page["antigos"], page["pedidos"][-1]["pedido"]), (40, True, "pedido 60"))
        first = self.p.older()
        second = self.p.older(first["pedidos"][-1]["id"])
        self.assertEqual([p["pedido"] for p in first["pedidos"] + second["pedidos"]], [f"pedido {n}" for n in range(59, -1, -1)])
        self.assertEqual((first["mais"], second["mais"]), (True, False))
        self.assertEqual((self.p.difference(ids[0]), self.p.steps(ids[0])), ("+0", [{"t": "passo", "texto": "passo 0"}]))
        self.p.delete(ids[0])
        self.assertEqual([n for n in os.listdir(os.path.join(self.tmp, "programar")) if ids[0] in n], [], "apagado, sai tudo dele")
        with self.assertRaisesRegex(coding_queue.CodingError, "não existe mais"):
            self.p.steps(ids[0])

    def test_antigravity_reads_a_long_order_from_a_file(self):
        file = coding_texts.long_order(self.tmp, "a" * 12, "Pedido comprido. " * 5_000)
        with open(file, encoding="utf-8") as f:
            self.assertEqual(len(f.read()), 85_000)


if __name__ == "__main__":
    unittest.main()
