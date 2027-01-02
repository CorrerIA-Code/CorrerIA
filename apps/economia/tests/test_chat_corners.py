"""A Conversa do EconomIA e as opções que a IA muda, nos cantos: o que cabe no que se conta a ela, o arquivo grande, a ação que vale e cada limite. Casa
inventada (Ana, Beto), hoje 20/06/2026."""
import base64
import importlib
import json
import unittest
from unittest import mock

from support import clean, server

TODAY = "2026-06-20"


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.C, cls.O = importlib.import_module("ai.conversation"), importlib.import_module("assistant.option_tools")

    def setUp(self):
        self.swap(self.C.dates, "today_br", lambda: TODAY)

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)


class Told(Base):
    """O que se conta à IA: tudo até o limite, e daí em diante quantos ficaram de fora."""

    def told(self, stores=0, online=0, totals=0, loved=0, **cfg):
        row = lambda n, cat, km: {"nome": n, "tipo": cat, "cat": cat, "dist": km, "loja": True, "regional": False}  # noqa: E731
        info = {**{f"o{i}": row(f"Web {i}", "online", None) for i in range(online)}, **{f"m{i}": row(f"Loja {i}", "mercados", 1) for i in range(stores)}}
        self.swap(self.C.export, "followed_networks", lambda cfg, of: (info, lambda r: r in info))
        self.swap(self.C.offers, "totals_by_store", lambda cfg, of, only_missing: ([(f"m{i}", {"itens": 1, "total": 10, "economia": 0}) for i in range(totals)], 0, {"lojas": [], "linhas": [], "fora": [], "sem_preco": [], "total": 0}, info))
        self.swap(self.C.tastes, "home_tastes", lambda cfg=None: {"amados": [{"nome": f"Doce {i}"} for i in range(loved)], "odiados": []})
        return self.C.chat_context("lista", cfg, {})

    def test_the_stores(self):
        self.assertIn("Lojas acompanhadas: Loja 0 (mercados, 1 km); Web 0 (online).", self.told(stores=1, online=1), "a do bairro antes da online")
        self.assertNotIn("; e mais", self.told(stores=30))
        self.assertIn("; e mais 1.", self.told(stores=31))

    def test_the_totals(self):
        self.assertNotIn("no Roteiro", self.told(stores=12, totals=10))
        self.assertIn("E mais 1 loja, com o total no Roteiro.", self.told(stores=12, totals=11))
        self.assertIn("E mais 2 lojas, com o total no Roteiro.", self.told(stores=12, totals=12))

    def test_the_ready_lists(self):
        two = [{"id": "a", "nome": "Semanal", "padrao": True}, {"id": "b", "nome": "Festa"}, {"nome": "Sem id"}, "estragada"]
        self.assertIn("Listas prontas: Semanal (padrão), Festa.", self.told(opcoes={"listas": True}, listas=two))
        self.assertIn("Listas prontas: Semanal.", self.told(opcoes={"listas": True}, listas=two[:1]))

    def test_what_they_love(self):
        most = self.C.MAX_CHAT_LOVED
        self.assertNotIn("; e mais", self.told(loved=most))
        self.assertIn("; e mais 1.", self.told(loved=most + 1))

    def test_the_list(self):
        most = self.C.MAX_CHAT_ITEMS
        names = [{"produto": f"Item{i}"} for i in range(most + 1)]
        self.assertNotIn("- e mais", self.told(lista=names[:most]))
        self.assertIn("- e mais 1 itens", self.told(lista=names))
        self.assertIn("\n- 2 × Café", self.told(lista=[{"produto": "Café", "qtd": 2}]))

    def test_what_was_bought_before(self):
        most = self.C.MAX_CHAT_HIST
        hist = [{"produto": f"Item{i}", "compras": ["2026-06-01"]} for i in range(most + 1)]
        self.assertNotIn("; e mais", self.told(historico=hist[:most]))
        self.assertIn("; e mais 1.", self.told(historico=hist))

    def test_the_coupons(self):
        most = self.C.MAX_CHAT_COUPONS
        mine = [{"beneficio": f"R$ {i}", "rede": "x"} for i in range(most + 1)]
        self.assertIn("\nCupons válidos:\n", self.told(cupons_meus=mine[:most]))
        self.assertIn(f"\nCupons válidos ({most + 1}):\n", self.told(cupons_meus=mine))

    def test_what_to_buy_again(self):
        most = self.C.MAX_CHAT_RESTOCK
        reps = [{"id": f"r{i}", "nome": f"Coisa{i}", "cada": 1, "unidade": "mes", "desde": TODAY} for i in range(most + 1)]
        self.swap(self.C.restock, "restock_items", lambda cfg: reps[:self.count])
        for self.count, more in ((most, False), (most + 1, True)):
            self.assertEqual("\n- e mais 1" in self.told(), more)


class Talking(Base):
    def test_a_name_of_two_letters(self):
        cfg = {"lista": [{"produto": "Pó"}]}
        self.assertEqual(self.C.valid_actions([{"tipo": "comprei", "produto": "pó"}, {"tipo": "por_na_lista", "produto": "Mé"}, {"tipo": "por_na_lista", "produto": "x"}], cfg),
                         [{"tipo": "comprei", "produto": "Pó"}, {"tipo": "por_na_lista", "produto": "Mé"}])

    def file(self, size=4, kind="image/jpeg", **more):
        return {"b64": f"data:{kind};base64," + base64.b64encode(b"x" * size).decode(), **more}

    def test_up_to_fifteen_megabytes(self):
        most = 15 * 1024 * 1024
        self.assertEqual(len(self.C.chat_files({"anexos": [self.file(most)]})[0][0]), most)
        with self.assertRaisesRegex(self.S.FileError, "até 15 MB"):
            self.C.chat_files({"anexos": [self.file(most + 1)]})

    def test_the_file_with_no_name(self):
        got = self.C.chat_files({"anexos": [self.file(), self.file(kind="application/pdf"), self.file(nome="nota do Beto.pdf", kind="application/pdf")]})
        self.assertEqual([n for _, _, n in got], ["foto.jpg", "arquivo.pdf", "nota do Beto.pdf"])

    def talk(self, messages, files=(), answer=None):
        """Devolve (o que a IA recebeu de conversa, a resposta)."""
        seen = []
        self.swap(self.C.options, "is_ai_enabled", lambda cfg=None: True)
        self.swap(self.C, "chat_context", lambda *a: "")
        self.swap(self.C, "chat_instructions", lambda context, messages, files, manual: seen.append(messages) or "")
        reply = lambda *a, **k: answer or {"resposta": "Oi"}  # noqa: E731
        self.swap(self.C.requests, "ai_with_files", reply)
        self.swap(self.C.requests, "call_ai_task", reply)
        return [list(m) for m in self.C.talk({"mensagens": messages, "anexos": list(files)}).items()] and seen[0]

    def test_the_photo_alone(self):
        """A foto mandada sem texto é a pergunta; a que a página já anotou não entra duas vezes."""
        mine, hers = {"de": "eu", "texto": "Isto é caro?"}, {"de": "ia", "texto": "Oi"}
        sent = ("eu", "[mandou foto.jpg]")
        self.assertEqual(self.talk([], [self.file()]), [sent])
        self.assertEqual(self.talk([hers], [self.file()]), [("ia", "Oi"), sent])
        self.assertEqual(self.talk([mine], [self.file()]), [("eu", "[mandou foto.jpg] Isto é caro?")])
        self.assertEqual(self.talk([{"de": "eu", "texto": "", "anexos": ["foto.jpg"]}], [self.file()]), [sent])

    def test_too_many_things_to_do(self):
        self.swap(self.C, "MAX_CHAT_ACTIONS", 2)
        self.swap(self.C.options, "is_ai_enabled", lambda cfg=None: True)
        self.swap(self.C, "chat_context", lambda *a: "")
        for count, said in ((2, "Pronto"), (3, "Pronto\n(Mais 1 ficam para depois: peça de novo.)")):
            self.swap(self.C.requests, "call_ai_task", lambda *a, count=count, **k: {"resposta": "Pronto", "acoes": [{"tipo": "por_na_lista", "produto": f"Item {i}"} for i in range(count)]})
            got = self.C.talk({"mensagens": [{"de": "eu", "texto": "Põe na lista"}]})
            self.assertEqual((got["resposta"], len(got["acoes"])), (said, 2))

    def test_how_to_do_it_with_what_the_house_has(self):
        """A resposta do manual sabe das ofertas guardadas."""
        given = []
        self.S.write_json(self.S.OFFERS, {"categorias": [{"id": "mercados"}]})
        self.swap(self.C.option_tools, "_tool_options", lambda a, cfg, of: given.append(of.get("categorias")) or "{}")
        self.talk([{"de": "eu", "texto": "Como faço para criar uma lista pronta?"}])
        self.assertEqual(given, [[{"id": "mercados"}]])


class Options(Base):
    def change(self, cfg=None, **a):
        cfg = {} if cfg is None else cfg
        return self.O._tool_change_options(a, cfg, {})[0], cfg

    def refuses(self, error, cfg=None, **a):
        with self.assertRaisesRegex(ValueError, error):
            self.change(cfg, **a)

    def test_the_ones_of_now(self):
        self.swap(self.O.export, "followed_networks", lambda cfg, of: ({"m1": {"nome": "Mercado Sol"}}, None))
        got = json.loads(self.O._tool_options({}, {"raio_km": 5, "clubes": ["m1", "saiu"]}, {}))
        self.assertEqual((got["raio_km"], got["clubes"]), (5, ["Mercado Sol", "saiu"]))

    def test_each_limit(self):
        self.assertEqual(self.change(raio_km=1)[1]["raio_km"], 1)
        self.assertEqual(self.change(criancas=0, adultos=20, gatos=1)[1]["perfil"], {"adultos": 20, "criancas": 0, "pets": {"gato": 1}})
        for a in ({"raio_km": True}, {"raio_km": .5}, {"raio_km": "2"}):
            self.refuses("^raio_km: de 1 a ", **a)
        for v in (True, 21, -1, "2"):
            self.refuses("^bebes: de 0 a 20", bebes=v)
        low, high = self.O.options.DROP_SPAN
        for v in (str(low), low - 1, high + 1, True):
            self.refuses("^avisar_quando_baixar_pct: de ", avisar_quando_baixar_pct=v)

    def test_which_fuels(self):
        self.assertEqual(self.change(combustiveis=["etanol", "gasolina", 5])[1]["combustiveis"], [k for k, _ in self.O.anp.PRODUCTS_LIST if k in (self.O.anp.product("gasolina"), self.O.anp.product("etanol"))])
        for v in ([], ["querosene"], ["etanol", "querosene"], "etanol"):
            self.refuses("^combustiveis: pelo menos um", combustiveis=v)

    def test_every_how_many_days(self):
        for n, said in ((1, "a cada 1 dia."), (2, "a cada 2 dias."), (0, "só quando pedido.")):
            self.assertTrue(self.change(buscar_preco_a_cada_dias=n)[0].endswith(said))

    def test_how_far_they_deliver(self):
        """Mais longe que as lojas de perto; um raio estragado vale os 2 km de início."""
        self.assertEqual(self.change({"raio_km": "torto"}, distancia_entrega_km=3)[1]["online"]["entrega_km"], 3)
        self.refuses("^distancia_entrega_km: mais que os 5 km", {"raio_km": 5}, distancia_entrega_km=5)

    def test_when_to_search_again(self):
        """O tipo de loja ou o CEP novo já pede uma busca; o resto, não."""
        self.swap(self.O.postal_code, "cep_address", lambda d: {})
        hint = "economia_buscar_agora"
        for a, yes in (({"tipos": ["mercados"]}, True), ({"cep": "01001-000"}, True), ({"raio_km": 3}, True), ({"adultos": 2}, False)):
            self.assertEqual(hint in self.change(**a)[0], yes, a)

    def test_which_offer_to_hide(self):
        sol, lua = {"produto": "Café Sol", "rede": "m1", "_loja": "Sol"}, {"produto": "Café Lua", "rede": "m1", "_loja": "Sol"}
        for offers, ok in (([sol], True), ([sol, dict(sol)], True), ([sol, lua], False)):
            self.swap(self.O.offers, "_live_offers", lambda cfg, of, offers=offers: (offers, []))
            cfg = {}
            if ok:
                self.O._tool_hide({"produto": "café"}, cfg, {})
                self.assertEqual(cfg["ocultas"], ["m1|Café Sol"])
            else:
                with self.assertRaisesRegex(ValueError, r"^Mais de uma oferta: Café Sol \(Sol\); Café Lua \(Sol\)"):
                    self.O._tool_hide({"produto": "café"}, cfg, {})


if __name__ == "__main__":
    unittest.main()
