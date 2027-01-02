"""As buscas da IA no limite: o preço de mercado, os recursos, o manual e o recall, a resposta da central e os carros do CronologIA. Casa de teste, hoje
04/11/2026; nenhum pedido sai do computador."""
import unittest
from datetime import datetime, timedelta
from unittest import mock

from _boot import UnitBase, server as S

from ai import web_search
from data import files
from integrations import cronologia
from services import features, manual_recall, market_price, news
import settings

TV, SOUND = "sal-007", "sal-009"
NOW = datetime(2026, 11, 4, 10, 0)


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(ai=True, consumiveis=True, garantia=True)
        area = self.store.create_room({"kind": "consumiveis"})["id"]
        self.coffee = self.store.create_items([{"room": area, "name": "Café"}], "Ana")[0]["id"]

    def job_on_screen(self, kind, module, overview):
        """O andamento que a tela mostra: só o de vários deste assunto, andando e sem ter sido parado."""
        job = {"kind": kind, "stage": "busy", "msg": "1 de 2"}
        for change, want in (({}, "j"), ({"kind": "outro"}, None), ({"stage": "done"}, None), ({"cancelled": True}, None)):
            with mock.patch.object(module.web_pages, "web_jobs", lambda c=change: [("j", {**job, **c})]):
                out = overview()["job"]
            self.assertEqual(out and out["id"], want, change)

    def who_is_alive(self, module, start):
        """De cada grupo, no meio do lote, o primeiro item que ainda existe e não virou consumível."""
        seen = {}
        with mock.patch.object(settings, "SUPERVISOR_TOKEN", "x"), mock.patch.object(module.jobs, "batch", lambda *a, **k: seen.update(alive=a[6], make=a[2]) or {}):
            start()
        row = lambda *ids: [{"id": i} for i in ids]  # noqa: E731
        for ids, want in ((("sumiu", TV), TV), ((self.coffee, SOUND), SOUND), (("sumiu", self.coffee), None)):
            got = seen["alive"](row(*ids))
            self.assertEqual(got and got["id"], want, ids)
        return seen["make"]


class Market(Base):
    def test_the_biggest_price(self):
        """Até R$ 100 milhões."""
        self.assertEqual([market_price._market_num(v) for v in (100_000_000, 100_000_001, 0, "R$ 1.250,50", "1,250.50")], [100_000_000, None, None, 1250.5, 1250.5])

    def test_the_request(self):
        """O pedido leva os detalhes e a categoria, menos quando é Outros ou ela não existe mais."""
        name = self.store.cat_map()["eletronicos"]
        text = market_price.market_prompt({"name": "TV", "details": "Tela  de 50", "cat": "eletronicos"})
        self.assertIn("\nDetalhes: Tela de 50\n", text)
        self.assertIn(f"\nCategoria: {name}\n", text)
        for cat in ("outros", "sumiu"):
            self.assertNotIn("Categoria:", market_price.market_prompt({"name": "TV", "cat": cat}))
        self.assertNotIn("Detalhes:", market_price.market_prompt({"name": "TV"}))

    def save(self, *ids):
        for i in ids:
            market_price.market_save(i, {"preco_medio": 900, "preco_novo": 2000})

    def test_deleting_the_price(self):
        """Apagar tira só o daquele item; um arquivo torto não derruba."""
        self.store.item(TV)["cat"] = self.store.item(SOUND)["cat"] = "moveis"
        self.save(TV, SOUND)
        market_price.market_dismiss(TV)
        self.assertEqual([bool(market_price.market_of(i)) for i in (TV, SOUND)], [False, True])
        for kept in (None, [TV]):
            with mock.patch.object(files, "read_json_ok", lambda *a, k=kept: k):
                self.assertEqual(market_price.market_dismiss(TV), {})

    def test_with_and_without_the_ai(self):
        """Sem o Home Assistant diz por quê; com ele, pesquisa. Pelo SerpApi, a IA pode estar desligada."""
        with mock.patch.object(market_price, "ai_find_market", lambda it, e: {"preco_medio": 900}):
            self.assertApiError(503, market_price.research_market, TV)
            with mock.patch.object(settings, "SUPERVISOR_TOKEN", "x"):
                self.assertEqual(market_price.research_market(TV)["preco_medio"], 900)
        self.store.settings["ai"] = False
        self.assertFalse(market_price.is_market_enabled())
        for fn in (market_price.market_overview, lambda: market_price.market_item(TV), market_price.market_clear):
            self.assertRaises(settings.ApiError, fn)
            with mock.patch.object(market_price.image_search, "serpapi_grocery_on", lambda: True):
                fn()
                self.assertTrue(market_price.is_market_enabled())

    def test_the_prices_on_the_screen(self):
        """O preço guardado vale até o item mudar."""
        self.store.item(TV)["cat"] = "eletronicos"
        self.save(TV)
        self.assertEqual(market_price.market_overview()["itens"][TV]["preco_medio"], 900)
        self.store.item(TV)["name"] = "Outra TV, de outra marca"
        self.assertIsNone(market_price.market_overview()["itens"][TV])

    def test_the_batch(self):
        """O andamento na tela; no meio do lote, quem saiu fica de fora, e o preço vai para todos os iguais que ficaram."""
        self.job_on_screen("merc-lote", market_price, market_price.market_overview)
        self.store.item(TV)["cat"] = "eletronicos"
        make = self.who_is_alive(market_price, lambda: market_price.market_batch_start({"itens": [TV]}))
        with mock.patch.object(market_price, "ai_find_market", lambda it, e: {"preco_medio": 700}):
            make([{"id": i} for i in ("sumiu", self.coffee, TV, SOUND)], self.store.item(TV))
        self.assertEqual([market_price.market_of(i).get("preco_medio") for i in (TV, SOUND, self.coffee)], [700, 700, None])


class Repair(Base):
    def repair(self, done=(), until="", **item):
        self.store.item(TV).update(item)
        with mock.patch.object(market_price.resolvia, "resolvia_repairs", lambda iid: list(done)), mock.patch.object(market_price.warranty, "warranty_until", lambda it: until), \
                mock.patch.object(market_price.warranty, "warranty_days", lambda it, d: 5 if until else None):
            return market_price.repair_of(TV, 100)

    def test_the_warranty_of_the_last_repair(self):
        """A garantia do conserto vale até o dia dela; sem o nome de quem consertou, diz «quem consertou»."""
        row = {"valor": 50, "garantia": "2026-11-04", "nome": "Oficina Lua"}
        self.assertEqual(self.repair([{**row, "garantia": "2026-11-03"}, row])["servico"], {"quem": "Oficina Lua", "ate": "2026-11-04"})
        self.assertEqual(self.repair([{**row, "nome": ""}])["servico"]["quem"], "quem consertou")
        self.assertIsNone(self.repair([{**row, "garantia": "2026-11-03"}])["servico"])

    def test_whose_warranty_it_is(self):
        """É a do cartão só quando a do fabricante já acabou e a do cartão vai mais longe."""
        card = lambda factory, until: "cartao" in self.repair(until=until, warranty=factory)["garantia"]  # noqa: E731
        self.assertEqual([card("2026-11-03", "2027-11-03"), card("2026-11-04", "2027-11-04"), card("2027-01-10", "2028-01-10"), card("2026-11-03", "2026-11-03")],
                         [True, False, False, False])


class Features(Base):
    def setUp(self):
        super().setUp()
        for i in (TV, SOUND):
            self.store.item(i)["cat"] = features.REC_BATCH_CAT

    def test_what_the_ai_says(self):
        """O detalhe vem com qualquer um dos dois nomes."""
        out = features.rec_clean({"recursos": [{"nome": "HDMI", "detalhe": "Três entradas"}, {"nome": "Som", "detail": "20 W"}, "Wi-Fi"]})["recursos"]
        self.assertEqual([(x["nome"], x["detalhe"]) for x in out], [("HDMI", "Três entradas"), ("Som", "20 W"), ("Wi-Fi", "")])

    def test_what_is_kept(self):
        """Os recursos guardados voltam com o site; na tela, só os eletrônicos, com quantos recursos cada um tem."""
        features.rec_save(TV, {"recursos": [{"nome": "HDMI"}, {"nome": "Wi-Fi"}], "fonte": "https://loja.exemplo/tv", "site": "loja.exemplo"})
        self.assertEqual(features.rec_of(TV)["site"], "loja.exemplo")
        out = features.rec_overview()["itens"]
        self.assertEqual((out[TV]["n"], out[SOUND], "sal-001" in out), (2, None, self.store.item("sal-001")["cat"] == features.REC_BATCH_CAT))

    def test_the_same_one_in_two_rooms(self):
        """O mesmo equipamento em dois cômodos é uma busca só: o segundo ganha os recursos do primeiro, que ficam como estavam."""
        twin = self.store.item(SOUND)
        twin.update({k: self.store.item(TV).get(k) for k in ("name", "brand", "model", "details")})
        features.rec_save(TV, {"recursos": [{"nome": "HDMI"}]})
        before = features.rec_read()[TV]
        self.assertEqual(news.news_group_key(twin), news.news_group_key(self.store.item(TV)))
        pending = [m["id"] for ms in features.rec_pending() for m in ms]
        self.assertEqual((TV in pending, SOUND in pending, features.rec_of(SOUND)["recursos"], features.rec_read()[TV]), (False, False, [{"nome": "HDMI"}], before))


class Manual(Base):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(manual_recall, "search_mode", lambda: "correria")
        p.start()
        self.addCleanup(p.stop)
        self.store.item(TV).update(brand="Lua", model="LU50")

    def test_every_day(self):
        """A conferência sozinha vale de um dia em diante; no zero, desligada."""
        for days, on in ((0, False), (1, True), (30, True)):
            self.store.settings["recall_every"] = days
            self.assertEqual(manual_recall.recall_enabled(), on)

    def test_the_part_that_was_cleaned(self):
        """A tela sabe qual parte da resposta a pessoa apagou."""
        key = web_search.key_of("Lua", "LU50")
        for extra, want in (({"limpo": ["manual"]}, ["manual"]), ({}, [])):
            files.write_json_atomic(manual_recall.SEARCH_FILE, {"cache": {key: {"em": "2026-11-01T10:00:00", "r": {"manual": None}, **extra}}})
            self.assertEqual(manual_recall.manual_overview(NOW)["itens"][TV]["limpo"], want)

    def test_the_batch(self):
        """O andamento na tela, e quem ainda existe no meio do lote."""
        self.job_on_screen("manual-lote", manual_recall, manual_recall.manual_overview)
        self.who_is_alive(manual_recall, lambda: manual_recall.manual_batch_start({"itens": [TV]}))


class Central(unittest.TestCase):
    def test_the_json_of_the_answer(self):
        """O JSON pode começar na primeira letra, vir depois de um texto ou depois de uma chave solta."""
        self.assertEqual([web_search.read_json(t) for t in ('{"a": 1}', 'Achei: {"a": 1}.', '{{"a": 1}', "nada", None)], [{"a": 1}] * 3 + [None] * 2)

    def test_the_sources(self):
        """O título da página ou, sem ele, o site; e só os endereços que vieram podem ser guardados."""
        out = web_search.response("", {}, [{"url": "https://loja.exemplo/a", "titulo": "Manual"}, {"url": "https://loja.exemplo/b", "title": "Guide"}, {"url": "https://loja.exemplo/c"}])
        self.assertEqual([f["titulo"] for f in out["fontes"]], ["Manual", "Guide", "loja.exemplo"])
        self.assertEqual(web_search.links(out), {f"https://loja.exemplo/{x}" for x in "abc"})
        self.assertEqual(web_search.links({}), set())

    def test_what_the_central_answers(self):
        """As fontes que a central mandou chegam; sem nenhuma, uma lista vazia."""
        for answer, want in (({"texto": "Oi", "fontes": [{"url": "https://x.exemplo"}]}, [{"url": "https://x.exemplo"}]), ({"texto": "Oi"}, [])):
            reply = mock.MagicMock()
            reply.__enter__.return_value.read.return_value = S.json.dumps(answer).encode()
            with mock.patch.object(web_search, "NO_PROXY", mock.Mock(open=lambda *a, r=reply, **k: r)):
                self.assertEqual(web_search.via_central({"urls": ["http://a"], "rota": "/b"}, "k", "q", "i")["fontes"], want)

    def test_thirty_days(self):
        """A resposta guardada vale 30 dias justos."""
        for age, ok in ((timedelta(days=30), True), (timedelta(days=30, seconds=1), False)):
            state = {"cache": {"k": {"em": (NOW - age).isoformat(), "r": {}}}}
            self.assertEqual(bool(web_search.do_cache(state, "k", NOW, 30)), ok)

    def test_the_oldest_leaves(self):
        """Passando do limite, sai a resposta mais antiga, e não a mais nova."""
        state = {"cache": {"novo": {"em": "2026-11-03T10:00:00"}, "velho": {"em": "2026-01-01T10:00:00"}, "torto": None}}
        with mock.patch.object(web_search, "CACHE_MAX", 2):
            web_search.stash(state, "agora", {}, "correria", NOW)
        self.assertEqual(sorted(state["cache"]), ["agora", "novo"])


class Cars(unittest.TestCase):
    def test_the_kilometers(self):
        """De 1 a 9.999.999 km; fora disso, não se sabe."""
        self.assertEqual([cronologia._car({"nome": "Carro", "km": v})["km"] for v in (1, 9_999_999, 0, 10_000_000, True, "5")], [1, 9_999_999, None, None, None, None])


if __name__ == "__main__":
    unittest.main()
