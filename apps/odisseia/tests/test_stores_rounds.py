"""As lojas de jogos de hora em hora: o que o laço lê e o que espera, a promoção que já não é da casa, o que a tela diz que falta, o jogo que aparece em duas lojas e o que vai no aviso.
As lojas são as de mentira do fake_stores.py; jogos e pessoas inventados; o agora é 24/11/2026, 10h."""
import unittest
from datetime import datetime
from unittest import mock

from tests import support  # noqa: F401 (a pasta do app no caminho, e nada fora dela)
from tests import fake_stores as F, test_stores as TS
from tests.support import S
from integrations import game_prices as PR, gamerpower as GP, steam_prices
from services import free_games, game_library as LIBRARY, prices, stores

NOW = datetime(2026, 11, 24, 10)


class Loop(TS.Base):
    """O laço das lojas: cada uma uma vez por dia, e a comprida continua."""

    def round(self, **library):
        with mock.patch.object(stores, "store_refresh") as read:
            b = stores.library_read()
            b["lojas"]["steam"] = library
            S.DATABASE.write("biblioteca", b)
            stores.stores_round(NOW)
            return read.call_count

    def test_a_biblioteca_comprida_continua_na_volta_seguinte(self):
        self.adjust(loja_steam=True)
        stores._write_json(stores.STORES_FILE, {"steam": {"ok": True}})
        self.assertEqual(self.round(em="2026-11-24T09:50:00", jogos=[], faltam=40), 1, "ainda faltam 40 nomes")
        self.assertEqual(self.round(em="2026-11-24T09:50:00", jogos=[], faltam=40, erro="A Steam não respondeu."), 0, "com erro, só amanhã")
        self.assertEqual(self.round(em="2026-11-24T09:50:00", jogos=[]), 0, "lida agora há pouco")
        self.assertEqual(self.round(em="2026-11-23T09:00:00", jogos=[]), 1)
        self.assertEqual(self.round(), 1, "nunca lida")

    def test_a_tela_diz_quantos_faltam(self):
        b = stores.library_read()
        b["lojas"]["xbox"] = {"jogos": [{"nome": "Coral"}], "faltam": 7, "so": 1000}
        S.DATABASE.write("biblioteca", b)
        xbox = next(x for x in stores.stores_state()["lojas"] if x["id"] == "xbox")
        self.assertEqual((xbox["jogos"], xbox["faltam"], xbox["so"]), (1, 7, 1000))

    def test_o_gratis_da_epic_de_6_em_6_horas(self):
        self.adjust(gratis=True)
        self.wait()
        for state, times in (({"em": "2026-11-24T09:00:00"}, 0), ({"em": "2026-11-20T09:00:00", "tentativa": "2026-11-24T09:00:00"}, 0), ({"em": "2026-11-24T03:00:00"}, 1), ({}, 1)):
            stores._write_json(stores.PRICES_FILE, {"gratis": state})
            with mock.patch.object(prices, "free_refresh") as look:
                stores.stores_round(NOW)
            self.assertEqual(look.call_count, times, state)

    def test_com_o_menor_preco_desligado_nada_sai(self):
        with mock.patch.object(prices, "safe_prices") as check:
            stores.stores_round(NOW)
            self.assertEqual(check.call_count, 0)
            self.adjust(precos=True)
            self.wait()
            stores.PRICES_JOB["ativo"] = True
            stores._write_json(stores.PRICES_FILE, {})
            stores.stores_round(NOW)
            stores.PRICES_JOB["ativo"] = False
            self.assertEqual(check.call_count, 0, "a que a pessoa pediu ainda está andando")


class Move(TS.Base):
    """Pôr na lista um jogo da Biblioteca: o do IGDB com o mesmo nome."""

    def move(self, name, *found):
        game = {"k": "k", "nome": name, "tid": ""}
        with mock.patch.object(stores, "library_state", lambda d: {"jogos": [game], "desejos": []}), mock.patch.object(stores.search, "fetch", lambda *a: [dict(r, tipo="jogo") for r in found]), \
                mock.patch.object(stores.titles, "add", lambda body, me: {"titulo": {"id": body["igdb"]}}), mock.patch.object(stores.titles, "change_title", lambda body: body["id"]):
            return stores.library_move({"k": "k", "para": "quero"})

    def test_qual_dos_achados(self):
        tower, other, third = {"igdb": 1, "nome": "Torre do Relógio"}, {"igdb": 2, "nome": "Torre do Relógio 2"}, {"igdb": 3, "nome": "Torre Alta", "original": "Mar"}
        self.assertEqual(self.move("Torre do Relógio™", other, tower), 1, "o do mesmo nome, entre vários")
        self.assertEqual(self.move("Mar", tower, third), 3, "pelo nome original")
        self.assertEqual(self.move("Torre", other), 2, "um só: é ele")
        for found in ((), (tower, other)):
            with self.assertRaisesRegex(ValueError, "Não achei «Torre» no IGDB"):
                self.move("Torre", *found)


class Prices(TS.Base):
    def setUp(self):
        super().setUp()
        S.add({"tipo": "jogo", "igdb": 703, "situacao": "quero"}, "person.ana")
        self.connect()
        self.adjust(precos=True)
        self.wait()

    def test_o_nome_das_lojas_uma_vez_por_mes(self):
        asked = lambda: sum(u.endswith("/stores") for _, u in self.f.calls)  # noqa: E731
        S.prices_check()
        before = asked()
        S.prices_check()
        self.assertEqual(asked(), before)
        for p in (dict(stores.prices_read(), cs_lojas_em="2026-10-30T10:00:00"), dict(stores.prices_read(), cs_lojas={}), {k: v for k, v in stores.prices_read().items() if k != "cs_lojas_em"}):
            stores._write_json(stores.PRICES_FILE, p)
            before = asked()
            S.prices_check()
            self.assertEqual(asked(), before + 1)
        self.assertEqual(stores.prices_read()["cs_lojas"], {"1": "Steam", "7": "GOG"})

    def test_a_promocao_do_jogo_que_saiu_da_lista(self):
        self.adjust(pre_aviso=True, pre_para=["person.ana"])
        S.prices_check()  # a pessoa conferiu: a promoção espera o aviso da próxima
        p = stores.prices_read()
        stores._write_json(stores.PRICES_FILE, dict(p, entraram=[*p["entraram"], "t0000gone"], avisados=dict(p["avisados"], t0000gone=1.0)))
        S.prices_check(auto=True)
        self.assertEqual(len(S.NOTICES.sent), 1, self.logs)
        self.assertEqual(stores.prices_read()["erro"], "")

    def test_a_ferramenta_com_o_nome_do_jogo(self):
        S.prices_check()
        text = stores.prices_text({"jogo": "ilha"})
        self.assertIn("- Ilha dos Ventos: US$ 3,99 na GOG (−80%)", text)
        self.assertNotIn("Farol Distante", text)
        self.assertIn("nenhum jogo com «mar» com preço ainda", stores.prices_text({"jogo": "mar"}))
        self.assertIn("Farol Distante", stores.prices_text({}))

    def test_quem_recebe_sem_as_novidades(self):
        self.adjust(ia=False, novidades=False)
        with mock.patch.object(prices.news, "news_needs", side_effect=ValueError("as Novidades")) as needs:
            prices.notices_needed(S.read())
            self.assertEqual(needs.call_count, 0, "o Menor preço basta")
            self.adjust(precos=False)
            self.assertRaisesRegex(ValueError, "as Novidades", prices.notices_needed, S.read())

    def test_testar_o_aviso_de_cada_um(self):
        self.adjust(gratis=True)
        self.wait()
        for which, title, channel, text in (("pre", "Jogo em promoção", "Promoções dos jogos", "R$ 9,90 na Loja de exemplo"), ("gra", "Grátis na Epic", "Grátis na Epic", "Jogo de exemplo, até 24/11")):
            with mock.patch.object(prices.releases, "me_with_phone", lambda _: {"id": "person.ana", "celulares": ["x"]}), mock.patch.object(prices, "notify_to", return_value=1) as sent:
                prices.prices_test(which, "u-ana")
            self.assertEqual((sent.call_args[0][0], sent.call_args[0][2]["title"], sent.call_args[0][5]), (which + "_para", title, channel))
            self.assertIn(text, sent.call_args[0][2]["message"])


class Free(TS.Base):
    """Os Jogos grátis das outras lojas."""

    def game(self, n, name="Coral", until="2026-11-30", stores_of=("steam",)):
        return {"id": n, "nome": name, "lojas": list(stores_of), "ate": until, "link": "https://www.gamerpower.com/x"}

    def test_o_que_acaba_hoje_ainda_vale(self):
        d = S.read()
        d["ajustes"].update(free_games=True, free_stores=["steam"], novidades=True)
        shown = free_games._shown(d, [self.game(1, until="2026-11-24"), self.game(2, until="2026-11-23"), self.game(3, until=""), self.game(4, stores_of=["gog"])])
        self.assertEqual([g["id"] for g in shown], [1, 3])

    def test_o_aviso_so_com_as_duas_chaves(self):
        for on, news_on, sent in ((True, True, True), (True, False, False), (False, True, False)):
            with mock.patch.object(free_games.store, "read", lambda on=on, news_on=news_on: {"ajustes": {"free_games": on, "free_stores": ["steam"], "tipos": {"jogo": True}, "novidades": news_on, "gratis": False}}):
                self.assertEqual(bool(free_games.notice_text([self.game(1)])), sent, (on, news_on))

    def test_as_frases(self):
        two = self.game(1, stores_of=["steam", "epic"])
        self.assertEqual([GP.label(two, s) for s in (["steam", "epic"], ["epic"])], ["Steam e Epic, até 30/11", "Epic, até 30/11"])
        for n, last in ((5, "• Jogo 4: Steam, até 30/11"), (6, "• e mais 1")):
            x = GP.notice([self.game(k, f"Jogo {k}") for k in range(n)], ["steam"])
            self.assertEqual((x["title"], x["message"].split("\n")[-1]), (f"{n} jogos grátis", last))

    def test_a_tabela_torta_nao_vale(self):
        good = {"lojas": [{"id": k, "nome": k.title(), "busca": k} for k in ("steam", "gog", "epic")], "nao_lojas": ["pc"]}
        GP.check_table(good)
        for bad in (dict(good, nao_lojas=["<b>"]), dict(good, nao_lojas=[7]), dict(good, lojas=[*good["lojas"], "torta"]), dict(good, lojas=[*good["lojas"], {"id": "ea", "busca": "ea"}])):
            self.assertRaises(ValueError, GP.check_table, bad)


class Rules(unittest.TestCase):
    """As contas dos preços e da Biblioteca, sem loja nenhuma."""

    def ask(self, *answers):
        left = list(answers)
        p = mock.patch.object(PR.LJ, "ask_for", lambda *a, **k: left.pop(0))
        p.start()
        self.addCleanup(p.stop)

    def test_o_endereco_do_preco(self):
        one = lambda n, **x: dict({"id": n, "current": {"price": {"amount": 9.9, "currency": "BRL"}}}, **x)  # noqa: E731
        self.ask({"prices": [one("a", urls={"game": "https://isthereanydeal.com/game/a/"}), one("b", urls={"game": "javascript:x"}), one("c")]})
        got = PR.itad_prices("k", {"1": "a", "2": "b", "3": "c"}, "agora")
        self.assertEqual([got[k]["link"] for k in "123"], ["https://isthereanydeal.com/game/a/", "", ""])

    def test_o_gratis_da_epic_pelo_numero_e_pela_pagina_do_jogo(self):
        offer = [{"promotionalOffers": [{"startDate": "2026-11-20T16:00:00.000Z", "endDate": "2026-11-27T16:00:00.000Z", "discountSetting": {"discountPercentage": 0}}]}]
        elements = [{"id": "e1", "title": "Coral Runner", "promotions": {"promotionalOffers": offer}, "catalogNs": {"mappings": [{"pageType": "addon", "pageSlug": "coral-trajes"}, {"pageType": "productHome", "pageSlug": "coral-runner"}]}},
                    {"id": "e2", "title": "Coral Runner", "promotions": {"promotionalOffers": offer}, "catalogNs": {"mappings": [{"pageType": "productHome"}]}, "productSlug": "coral/home"}]
        self.ask({"data": {"Catalog": {"searchStore": {"elements": elements}}}})
        got = PR.epic_free(datetime.fromisoformat("2026-11-24T10:00:00+00:00"))
        self.assertEqual([(g["id"], g["link"].rsplit("/", 1)[-1]) for g in got], [("e1", "coral-runner"), ("e2", "coral")], "dois jogos de mesmo nome são dois")

    def test_o_desconto_que_a_steam_nao_diz(self):
        price = lambda **x: steam_prices.price(dict({"formatted_final_price": "R$ 1"}, **x))["corte"]  # noqa: E731
        self.assertEqual([price(final_price_in_cents=5391, original_price_in_cents=5990), price(final_price_in_cents=5990, original_price_in_cents=5990), price(final_price_in_cents=5990),
                          price(final_price_in_cents=1999, original_price_in_cents=7996, discount_pct=75)], [10, 0, 0, 75])

    def test_as_horas_jogadas(self):
        self.assertEqual([LIBRARY.hours_txt(m) for m in (None, 0, 59, 60, 96, 594, 600, 754)], ["", "não jogou", "59 min", "1,0 h", "1,6 h", "9,9 h", "10 h", "13 h"])

    def test_o_mesmo_jogo_em_duas_lojas(self):
        g = LIBRARY.do_merge({"steam": [{"nome": "Coral", "min": 60, "ult": "2026-10-02", "conq": [3, 10]}], "gog": [{"nome": "Coral™", "min": 30, "ult": "2026-11-02", "conq": [9, 9]}], "xbox": [{"nome": "Coral", "min": None}]}, [])[0]
        self.assertEqual((g["lojas"], g["min"], g["ult"], g["conq"]), (["steam", "gog", "xbox"], 90, "2026-11-02", [3, 10]))
        self.assertEqual(g["por"], {"steam": {"min": 60, "ult": "2026-10-02", "conq": [3, 10]}, "gog": {"min": 30, "ult": "2026-11-02", "conq": [9, 9]}, "xbox": {"min": None, "ult": "", "conq": None}})


if __name__ == "__main__":
    unittest.main()
