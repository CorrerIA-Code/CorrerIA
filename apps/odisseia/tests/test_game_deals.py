"""Os preços dos jogos (game_prices.py e prices.py), com as contas feitas à mão: o que é promoção, o que se pergunta a cada loja e em quantos pedidos, a
oferta mais barata, os grátis da Epic pelo dia e a conferência em voltas. As lojas são de mentira; os jogos e os preços, inventados."""
import json
import unittest
import unittest.mock as mock
import urllib.parse
from datetime import datetime, timezone

from tests import support
from tests.support import S
from tests.test_stores import Base

LJ, PR, R = S.LJ, S.PR, S.R
NOW = "2026-11-24T10:00:00"


def price(value, cut=50, low=None, currency="BRL"):
    return {"atual": {"valor": value, "moeda": currency, "loja": "Loja Sol", "corte": cut}, "menor": None if low is None else {"valor": low, "moeda": currency}}


class Shops(unittest.TestCase):
    """Cada pedido fica anotado; answer(url, corpo) diz o que a loja respondeu."""

    def ask(self, answer):
        self.asked = []

        def shop(_method, url, _headers, body, _timeout):
            body = json.loads(body) if body else None
            self.asked.append((url, body))
            return 200, json.dumps(answer(url, body)).encode()
        p = mock.patch.object(LJ, "ASK_FOR", shop)
        p.start()
        self.addCleanup(p.stop)

    def params(self, n):
        return dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(self.asked[n][0]).query))


class WhatIsADeal(unittest.TestCase):
    def test_ate_dez_por_cento_acima_do_menor_de_todos(self):
        cases = ((price(10.0, low=10.0), True), (price(11.0, low=10.0), True), (price(11.01, low=10.0), False), (price(9.0, low=10.0), True), (price(11.0, 1, 10.0), True), (price(10.0, 0, 10.0), False),
                 (price(0.0, 100, 0.0), True), (price(10.0), False), ({"atual": None, "menor": {"valor": 5.0}}, False), (None, False))
        for p, deal in cases:
            self.assertIs(PR.on_promotion(p), deal, p)

    def test_em_palavras(self):
        self.assertEqual(PR.price_txt(price(10.0, low=10.0)), "R$ 10,00 na Loja Sol (−50%); o menor de todos")
        self.assertEqual(PR.price_txt(price(10.5, 0, 10.0, "USD")), "US$ 10,50 na Loja Sol; o menor de todos: US$ 10,00")
        self.assertEqual(PR.price_txt(price(1999.9)), "R$ 1.999,90 na Loja Sol (−50%)")

    def test_o_aviso_cabe_cinco_e_conta_os_outros(self):
        for n, rows, last in ((1, 1, "• Jogo 1: R$ 10,00 na Loja Sol (−50%); o menor de todos"), (5, 5, None), (6, 6, "• e mais 1")):
            a = PR.promotion_notice([(f"Jogo {i}", price(10.0, low=10.0)) for i in range(1, n + 1)])
            self.assertEqual((a["title"], len(a["message"].split("\n"))), ("Jogo em promoção" if n == 1 else f"{n} jogos em promoção", rows))
            free = PR.free_notice([{"nome": f"Jogo {i}", "ate": "2026-12-20T16:00"} for i in range(1, n + 1)])["message"].split("\n")
            self.assertEqual((len(free), free[0]), (rows, "• Jogo 1, até 20/12"))
            if last:
                self.assertEqual(a["message"].split("\n")[-1], last)

    def test_o_valor_que_veio(self):
        self.assertEqual([PR._value(v) for v in ("19.90", 0, 0.5, 9.999, -1, "grátis", None)], [19.9, 0.0, 0.5, 10.0, None, None, None])


class Itad(Shops):
    def test_pelo_numero_da_steam_e_depois_pelo_nome_so_o_que_falta(self):
        targets = [{"k": "a", "nome": "Farol Distante", "appid": 11}, {"k": "b", "nome": "Rio de Pedra", "appid": 22}, {"k": "c", "nome": "Ventos de Sal", "appid": None}, {"k": "d", "nome": "Torre", "appid": 44}]
        cache = {"a:44": "uuid-torre"}
        self.ask(lambda url, body: {"app/11": "uuid-farol", "app/22": None} if "/shop/" in url else {"Rio de Pedra": "uuid-rio", "Ventos de Sal": None})
        self.assertEqual(PR.itad_ids("chave", targets, cache), {"a": "uuid-farol", "b": "uuid-rio", "c": "", "d": "uuid-torre"})
        self.assertEqual([body for _, body in self.asked], [["app/11", "app/22"], ["Rio de Pedra", "Ventos de Sal"]])
        PR.itad_ids("chave", targets, cache)
        self.assertEqual(len(self.asked), 2, "o que ele não conhece também fica anotado: não pergunta de novo")

    def test_duzentos_por_pedido_e_so_o_que_serve(self):
        row = {"price": {"amount": 19.9, "currency": "BRL"}, "shop": {"name": "Loja Sol"}, "cut": 75, "url": "https://loja.exemplo/a", "timestamp": "2026-11-20T10:00:00Z"}
        self.ask(lambda url, body: {"prices": [3, {"current": row}] + [{"id": u, "current": row, "lowest": {"price": {"amount": 17}, "url": "http://loja.exemplo"}, "urls": {"game": "http://x"}} for u in body]})
        out = PR.itad_prices("chave", {f"k{n}": f"u{n:03d}" for n in range(201)} | {"vazio": "", "igual": "u000"}, NOW)
        self.assertEqual([len(body) for _, body in self.asked], [200, 1])
        self.assertEqual((len(out), "vazio" in out, out["igual"]), (202, False, out["k0"]))
        self.assertEqual(out["k200"], {"fonte": "itad", "atual": {"valor": 19.9, "moeda": "BRL", "loja": "Loja Sol", "corte": 75, "link": "https://loja.exemplo/a", "em": "2026-11-20"},
                                       "menor": {"valor": 17.0, "moeda": "BRL", "loja": "", "corte": 0, "link": "", "em": ""}, "link": "", "em": NOW})


class CheapShark(Shops):
    def test_vinte_jogos_novos_por_vez_e_o_nome_igual(self):
        targets = [{"k": f"k{n}", "nome": f"Jogo {n}", "appid": None} for n in range(21)]
        self.ask(lambda url, body: [{"gameID": "9", "external": "Jogo"}, "x", {"gameID": "7", "external": dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))["title"].upper()}])
        cache = {}
        ids = PR.cs_ids(targets, cache)
        self.assertEqual((len(self.asked), len(cache), ids["k0"], ids["k19"], ids["k20"]), (20, 20, "7", "7", ""))
        self.assertEqual(self.params(0), {"title": "Jogo 0", "limit": "5"})
        self.assertEqual((PR.cs_ids(targets, cache)["k20"], len(self.asked)), ("7", 21), "o que sobrou vai na próxima, e só ele")

    def test_pelo_numero_da_steam_o_nome_pode_ser_outro(self):
        self.ask(lambda url, body: [] if "steamAppID=2" in url else [{"gameID": 5, "external": "Distant Lighthouse"}])
        targets = [{"k": "a", "nome": "Farol Distante", "appid": 1}, {"k": "b", "nome": "Rio de Pedra", "appid": 2}, {"k": "c", "nome": "Farol Distante", "appid": None}]
        self.assertEqual(PR.cs_ids(targets, {}), {"a": "5", "b": "", "c": ""})

    def test_vinte_e_cinco_por_pedido_e_a_oferta_mais_barata(self):
        deals = [{"price": "9.99", "savings": "50", "storeID": "1", "dealID": "caro"}, {"price": "x"}, "x", {"price": "4.99", "savings": "74.6", "storeID": "2", "dealID": "barato"}]
        self.ask(lambda url, body: {g: {"deals": deals if g != "g25" else [], "cheapestPriceEver": {"price": "2.50", "date": 1750000000}} for g in dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))["ids"].split(",")})
        out = PR.cs_prices({f"k{n}": f"g{n:02d}" for n in range(26)}, {"2": "Loja Lua"}, NOW)
        self.assertEqual([len(self.params(n)["ids"].split(",")) for n in range(2)], [25, 1])
        self.assertEqual({k: out["k0"]["atual"][k] for k in ("valor", "moeda", "loja", "corte", "link")},
                         {"valor": 4.99, "moeda": "USD", "loja": "Loja Lua", "corte": 75, "link": "https://www.cheapshark.com/redirect?dealID=barato"})
        self.assertEqual((out["k25"]["atual"], out["k25"]["menor"]["valor"], out["k25"]["menor"]["corte"]), (None, 2.5, 0))


class FreeOnEpic(Shops):
    def offer(self, title, src, until, pct=0, **more):
        return {"id": title.lower(), "title": title, "promotions": {"promotionalOffers": [{"promotionalOffers": [{"startDate": src, "endDate": until, "discountSetting": {"discountPercentage": pct}}]}]}, **more}

    def test_so_os_gratis_de_agora_pelo_que_acaba_antes(self):
        on = "2026-11-24T16:00:00.000Z"
        elements = [self.offer("Depois", "2026-11-20T16:00:00.000Z", "2026-11-30T16:00:00.000Z", productSlug="depois/home"), self.offer("Agora", on, "2026-11-26T16:00:00.000Z", urlSlug="agora-1"),
                    self.offer("Agora", on, "2026-11-28T16:00:00.000Z"), self.offer("Acaba já", "2026-11-17T16:00:00.000Z", on, urlSlug="x-mystery-game"),
                    self.offer("Meio preço", on, "2026-11-26T16:00:00.000Z", 50), self.offer("Amanhã", "2026-11-25T16:00:00.000Z", "2026-11-30T16:00:00.000Z"), self.offer("Sem fim", on, None),
                    self.offer("Sem começo", None, "2026-11-26T16:00:00.000Z"), {"title": "Sem promoção", "promotions": None}]
        self.ask(lambda url, body: {"data": {"Catalog": {"searchStore": {"elements": elements}}}})
        out = PR.epic_free(datetime(2026, 11, 24, 16, 0, tzinfo=timezone.utc))
        self.assertEqual([(g["nome"], g["ate"], g["link"].rsplit("/", 1)[1]) for g in out],
                         [("Acaba já", "2026-11-24T16:00", "free-games"), ("Agora", "2026-11-26T16:00", "agora-1"), ("Depois", "2026-11-30T16:00", "depois")])


class Targets(unittest.TestCase):
    def home(self, *title_list):
        d = R.clear_data({"titulos": [{"id": f"t{n:08x}", "tipo": "jogo", **t} for n, t in enumerate(title_list, 1)], "ajustes": {"loja_steam": True, "loja_gog": True, "precos": True}})
        return d

    def test_o_que_a_casa_quer_e_nao_tem(self):
        library = {"lojas": {"steam": {"jogos": [{"nome": "Rio de Pedra", "appid": 1}, {"nome": "Distant Lighthouse", "appid": 2}], "desejos": [{"nome": "Ventos de Sal", "appid": 3}, {"nome": "Rio de Pedra", "appid": 1},
                                                 {"nome": "Coral", "appid": 4}, {"nome": "Grátis", "appid": 5, "gratis": True}, {"nome": "Torre: Edição Definitiva", "appid": 6}]},
                             "gog": {"jogos": [{"nome": "Coral"}]}, "epic": {"jogos": [{"nome": "Ventos de Sal"}]}}}
        d = self.home({"nome": "Rio de Pedra"}, {"nome": "Torre"}, {"nome": "Jogado", "situacao": "visto"}, {"nome": "Jogando", "jogando": True}, {"nome": "Mar", "original": "Ventos de Sal"})
        self.assertEqual([(a["nome"], a["appid"]) for a in S.target_prices(d, library)], [("Torre", 6), ("Mar", 3), ("Ventos de Sal", 3)],
                         "a Epic está desligada aqui: o que ela tem não conta; o número da Steam vem também pelo nome original")
        self.assertEqual([a["k"] for a in S.target_prices(d, library)][-1], "d:ventos de sal")


class Laps(Base):
    """São muitos jogos para uma vez: a conferência anda em voltas, e quem espera há mais tempo vai primeiro."""

    def setUp(self):
        super().setUp()
        self.adjust(precos=True)
        d = S.read()
        d["titulos"] = [R.clean_title({"id": f"t{n:08x}", "tipo": "jogo", "nome": f"Jogo {n}"}) for n in range(1, 6)]
        S.save_titles(d)
        self.asked, self.at = [], NOW
        for target, name, value in ((S.stores, "PRICES_MAX", 2), (S, "itad_key", lambda: "chave"), (S, "now_iso", lambda: self.at),
                                    (PR, "itad_ids", lambda _key, targets, _cache: self.asked.append([a["nome"] for a in targets]) or {a["k"]: a["nome"] for a in targets}),
                                    (PR, "itad_prices", lambda _key, ids, _now: {k: self.prices(name) for k, name in ids.items()})):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.value = {}

    def prices(self, name):
        return price(self.value.get(name, 30.0), low=10.0)

    def test_dois_por_vez_ate_o_fim_da_volta(self):
        S.prices_check()
        self.assertEqual((S.prices_state()["faltam"], S.prices_state()["ultima"]["jogos"]), (3, 2))
        for self.at in ("2026-11-24T10:30:00", "2026-11-24T11:00:00"):
            S.prices_check(again=True)
        self.assertEqual(self.asked, [["Jogo 1", "Jogo 2"], ["Jogo 3", "Jogo 4"], ["Jogo 5"]], "cada um uma vez")
        self.assertEqual((S.prices_state()["faltam"], S.prices_state()["ultima"]), (0, {"at": NOW, "jogos": 5, "promo": 0}))
        self.at = "2026-11-25T10:00:00"
        S.prices_check()
        self.assertEqual(self.asked[-1], ["Jogo 1", "Jogo 2"], "a volta seguinte começa por quem espera há mais tempo")

    def test_o_aviso_sai_no_fim_da_volta_com_todos(self):
        self.adjust(pre_aviso=True, pre_para=["person.ana"])
        self.value = {"Jogo 1": 10.0, "Jogo 5": 11.0}
        S.prices_check(auto=True)
        S.prices_check(auto=True, again=True)
        self.assertEqual(S.NOTICES.sent, [])
        S.prices_check(auto=True, again=True)
        self.assertEqual([m.split("\n") for _, _, m, _ in S.NOTICES.sent], [["• Jogo 1: R$ 10,00 na Loja Sol (−50%); o menor de todos", "• Jogo 5: R$ 11,00 na Loja Sol (−50%); o menor de todos: R$ 10,00"]])

    def test_centavos_iguais_nao_sao_outra_queda(self):
        self.adjust(pre_aviso=True, pre_para=["person.ana"])
        d = S.read()
        d["titulos"] = d["titulos"][:1]
        S.save_titles(d)
        for self.value, notices in (({"Jogo 1": 11.0}, 1), ({"Jogo 1": 11.0}, 1), ({"Jogo 1": 10.99}, 2), ({"Jogo 1": 30.0}, 2), ({"Jogo 1": 10.99}, 3)):
            S.prices_check(auto=True)
            self.assertEqual(len(S.NOTICES.sent), notices, self.value)

    def test_o_gratis_que_ja_acabou_nao_vai_no_aviso(self):
        support.pin_today(self)
        self.at = "2026-11-24T13:00:00"
        now = datetime.fromisoformat(self.at).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M")
        items = [{"nome": "Ainda vale", "ate": now}, {"nome": "Acabou", "ate": "2026-11-24T12:00"}, {"nome": "Sem prazo", "ate": ""}]
        self.assertIsNone(S.free_text(items), "com o Grátis na Epic desligado")
        self.adjust(gratis=True)
        self.assertEqual([row.split(",")[0] for row in S.free_text(items)["message"].split("\n")], ["• Ainda vale", "• Sem prazo"])


if __name__ == "__main__":
    unittest.main()
