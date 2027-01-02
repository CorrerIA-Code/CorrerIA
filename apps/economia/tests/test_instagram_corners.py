"""Os encartes do Instagram nos cantos: por que a conta não abriu, quais lojas se acompanham, quantos posts novos se leem e até quando valem. Lojas e
contas inventadas, hoje 20/06/2026."""
import importlib
import io
import json
import unittest
import urllib.error
from datetime import datetime
from unittest import mock

from support import category, clean, server

TODAY = "2026-06-20"
KEY = {"instagram": {"token": "chave-de-teste", "ig_id": "77", "usuario": "casa_da_ana"}}


def noon(day):
    """O meio-dia de um dia, no relógio da casa, com o fuso: cai nesse dia em qualquer lugar."""
    return datetime.fromisoformat(day + "T12:00:00").astimezone().strftime("%Y-%m-%dT%H:%M:%S%z")


def post(number, day="2026-06-19", **more):
    return {"id": str(number), "media_type": "IMAGE", "caption": "Oferta da semana", "media_url": "https://img.example/1.jpg", "permalink": f"https://www.instagram.com/p/{number}/", "timestamp": noon(day), **more}


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.I = importlib.import_module("flyers.instagram")

    def setUp(self):
        self.keys = KEY
        self.swap(self.I.keys, "secret_keys", lambda: self.keys)
        self.swap(self.I.dates, "today_br", lambda: TODAY)
        self.S.write_json(self.S.OFFERS, {})
        self.S.write_json(self.I.INSTAGRAM, {})
        self.log.clear()

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)


class Key(Base):
    def test_it_needs_the_two(self):
        self.assertTrue(self.I.insta_ready())
        for half in ({"token": "x"}, {"ig_id": "7"}, {}):
            self.keys = {"instagram": half}
            self.assertFalse(self.I.insta_ready(), half)

    def test_why_it_was_refused(self):
        """Cada motivo pede uma coisa diferente da pessoa."""
        not_found, no_permission = "conta não encontrada ou não é comercial", "a chave não tem as permissões"
        for error, said in (({"code": 110}, not_found), ({"error_subcode": 2207013}, not_found), ({"message": "Cannot find User"}, not_found), ({"code": 10}, no_permission), ({"code": 200}, no_permission),
                            ({"message": "Missing permission"}, no_permission), ({"code": 111}, "O Instagram recusou o pedido"), ({"error_subcode": 2207014}, "O Instagram recusou o pedido")):
            refusal = urllib.error.HTTPError("https://graph.example", 400, "Bad Request", {}, io.BytesIO(json.dumps({"error": error}).encode()))
            with mock.patch.object(self.I.key_domains, "open_with_key", mock.Mock(side_effect=refusal)), self.assertRaisesRegex(self.S.SearchError, "^" + said):
                self.I.graph_get("me", {}, "x")

    def test_whose_account_it_is(self):
        self.swap(self.I, "graph_get", lambda path, *a, **k: {"data": {"expires_at": 0}} if path == "debug_token" else {"business_discovery": {"username": "instagram"}})
        self.assertEqual(self.I.testar_instagram(), {"ok": True, "msg": "Pronta: conta @casa_da_ana. Consigo ler os posts das contas comerciais das lojas. A chave não vence."})


class Stores(Base):
    def test_which_ones_to_follow(self):
        mkts = category("mercados", [("m1", "Mercado Sol", 5, {"social": "@mercadosol"}), ("m2", "Mercado Longe", 5.1, {"social": "@longe"})])
        self.S.write_json(self.S.OFFERS, {"categorias": ["estragada", mkts, category("online", [("o1", "Loja Web", 1, {"social": "@lojaweb"})])]})
        cfg = {"raio_km": 5, "lojas": {"adicionar": ["estragada", {"nome": "Farmácia Lua, Centro", "categoria": "farmacias", "site": "https://www.instagram.com/farmacialua/"}, {"nome": "Empório", "site": "@emporio"}]}}
        self.assertEqual(self.I.instagram_stores(cfg), [{"nome": "Farmácia Lua", "categoria": "farmacias", "handle": "farmacialua"}, {"nome": "Empório", "categoria": "mercados", "handle": "emporio"},
                                                        {"nome": "Mercado Sol", "categoria": "mercados", "handle": "mercadosol"}])

    def test_the_posts_of_the_last_eight_days(self):
        posts = ["estragado", post(1, "2026-06-12"), post(2, "2026-06-11"), post(3, caption="Bom dia"), post(4, media_type="VIDEO")]
        self.assertEqual([p["id"] for p in self.I.flyer_posts(posts)], ["1"])

    def test_asked_again_only_after_half_a_day(self):
        kept = {"contas": {"sol": {"em": "2099-01-01T00:00:00+00:00", "posts": [post(1)], "erro": None}}}
        self.assertEqual(self.I.insta_posts("sol", kept), ([post(1)], None))


class Search(Base):
    """Uma busca: os posts já lidos e os novos."""

    def setUp(self):
        super().setUp()
        self.asked, self.read, self.answer = [], [], {"ofertas": [{"produto": "Café", "preco": 10}, {"produto": "Chá", "preco": 5}], "validade": TODAY}
        self.swap(self.I.options, "option", lambda name, cfg=None: True)
        self.swap(self.I.options, "is_ai_enabled", lambda cfg: True)
        self.swap(self.I, "insta_posts", lambda handle, cache: self.asked.append(handle) or ([post(f"{handle}-{i}") for i in range(3)], None))
        self.swap(self.I.web, "download", lambda u, most: b"foto")
        self.swap(self.I.store_site, "flyer_instructions", lambda *a: "")
        self.swap(self.I.requests, "ai_with_files", lambda *a: self.read.append(1) or self.answer)
        self.swap(self.I.weekly, "flyer_result", lambda store, flyer, r, cfg: ({"lojas": [{"nome": store["nome"], "folheto": flyer["url"], "folheto_ate": flyer["ate"]}]}, r))

    def go(self, read_before=None, **more):
        self.S.write_json(self.I.INSTAGRAM, {"lidos": read_before or {}})
        cfg = {"lista": [{"produto": "Café"}], "lojas": {"adicionar": [{"nome": n, "categoria": "mercados", "site": "@" + n.lower()} for n in ("Sol", "Lua")]}}
        got = self.I.search_instagram(cfg, ["mercados"], {}, **more)
        return [(c["lojas"][0]["instagram"], c["lojas"][0]["instagram_ate"]) for c, _ in got], self.S.read_json(self.I.INSTAGRAM, {}).get("lidos") or {}

    def old(self, until, day="2099-01-01T00:00:00+00:00"):
        return {"handle": "sol", "url": "https://www.instagram.com/p/velho/", "ate": until, "lido_em": day, "r": {"ofertas": [{}]}}

    def test_until_when_a_read_one_counts(self):
        """Vale até o último dia, inclusive, mesmo lido há muito tempo; o vencido sai, e o sem data, dez dias depois de lido."""
        shown, kept = self.go({"a": self.old(TODAY), "b": self.old("2026-06-19"), "c": self.old(None), "d": self.old("2026-06-30", "2020-01-01T00:00:00+00:00"), "e": self.old(None, "2020-01-01T00:00:00+00:00")}, read=False)
        self.assertEqual([until for _, until in shown], [TODAY, None, "2026-06-30"])
        self.assertEqual(sorted(kept), ["a", "c", "d"])
        self.assertEqual((self.asked, self.read), ([], []), "sem ler os novos, ninguém pergunta ao Instagram")

    def test_without_the_key(self):
        self.keys = {}
        self.assertEqual(self.go({"a": self.old(TODAY)})[0], [])
        self.assertEqual(self.asked, [])

    def test_no_more_than_the_limit(self):
        shown, _ = self.go(max_new=3)
        self.assertEqual((len(shown), len(self.read), self.asked), (3, 3, ["sol"]), "a segunda loja fica para a próxima busca")

    def test_the_last_day_still_counts(self):
        self.answer["lista"] = ["estragado", {"item": 1, "produto": "Café", "precos": [1]}, {"produto": "Vassoura"}]
        shown, kept = self.go(max_new=1)
        self.assertEqual(shown, [("https://www.instagram.com/p/sol-0/", TODAY)])
        self.assertEqual(kept["sol-0"]["r"]["lista"], [{"produto": "Café", "precos": [1]}])
        self.assertIn("Instagram de Sol: post de 2026-06-19 2 oferta(s)", self.log)
        self.answer["validade"] = "2026-06-19"
        shown, kept = self.go(max_new=1)
        self.assertEqual((shown, kept["sol-0"]["r"]), ([], None))

    def test_an_expired_post_is_read_once(self):
        """O encarte vencido saía do guardado no dia seguinte, e a IA lia o mesmo post de novo enquanto ele tivesse menos de oito dias."""
        self.answer["validade"] = "2026-06-19"
        _, kept = self.go(max_new=3)
        self.go(kept, max_new=3)
        self.assertEqual(len(self.read), 6, "na segunda busca, só os da outra loja")


class AnotherKey(Base):
    def setUp(self):
        super().setUp()
        self.answer, self.asked = [], []

        def graph(path, params, token, timeout=25):
            self.asked.append(params["fields"].split("(")[1].split(")")[0])
            if isinstance(self.answer, str):
                raise self.S.SearchError(self.answer)
            return {"business_discovery": {"media": {"data": self.answer}}}
        self.swap(self.I, "graph_get", graph)
        self.swap(self.I.options, "option", lambda name, cfg=None: True)
        self.swap(self.I.options, "is_ai_enabled", lambda cfg: True)
        self.S.silent_stores.reset_query()
        self.cfg = {"lista": [], "lojas": {"adicionar": [{"nome": n, "categoria": "mercados", "site": "@" + n.lower()} for n in ("Sol", "Lua", "Mar")]}}

    def go(self):
        self.asked.clear()
        self.I.search_instagram(self.cfg, ["mercados"], {})
        return list(self.asked)

    def test_the_error_is_not_kept(self):
        """Trocada a chave vencida, a busca seguia sem ler as lojas por 12 horas. E, com ela vencida, uma pergunta basta."""
        self.S.write_json(self.I.INSTAGRAM, {})
        self.answer = f"A chave do Instagram {self.I.EXPIRED}. Gere outra."
        self.assertEqual(self.go(), ["sol"])
        self.assertEqual(self.S.answers.notices(), [], "a chave vencida tem o aviso dela")
        self.answer = []
        self.assertEqual(self.go(), ["sol", "lua", "mar"])

    def test_the_error_an_older_version_kept(self):
        now = self.S.now()
        self.S.write_json(self.I.INSTAGRAM, {"contas": {"sol": {"em": now, "posts": [], "erro": f"A chave do Instagram {self.I.EXPIRED}."}, "lua": {"em": now, "posts": [], "erro": self.I.NOT_BUSINESS}}})
        self.assertEqual(self.go(), ["sol", "mar"], "o que ele disse da conta continua valendo")

    def test_it_did_not_reply(self):
        self.S.write_json(self.I.INSTAGRAM, {})
        self.answer = "O Instagram recusou o pedido. Veja o motivo no Registro do EconomIA."
        self.assertEqual(self.go(), ["sol", "lua"])
        self.assertEqual(self.S.answers.notices(), ["Instagram não respondeu. Os folhetos ficam para a próxima busca."])


if __name__ == "__main__":
    unittest.main()
