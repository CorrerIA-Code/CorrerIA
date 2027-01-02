"""As dicas de assinatura no limite: o preço que a página não confirma, o plano mais perto do que a pessoa paga e a cobrança que se repete. Serviços e preços
inventados; os nomes reconhecidos são os do catálogo."""
import json
import unittest
from datetime import date, datetime
from unittest import mock

from tests.base import import_server
S = import_server()
from services import savings_tips, subscription_tips as A  # noqa: E402

TODAY = date(2026, 6, 20)


def plan(**x):
    return {"plano": "Padrão", "moeda": "BRL", "mensal": 0, "trecho_mensal": "", "anual_total": 0, "anual_por_mes": 0, "trecho_anual": "", **x}


def clear(text, *plans):
    return A.clear_plans({"planos": list(plans)}, text)


class ThePage(unittest.TestCase):
    TEXT = "Padrão R$ 20,00 por mês\nPadrão R$ 200,00 por ano\nEuropa € 8,00 por mês\nFora $9.00 per month\nAnual $ 90.00 per year"

    def one(self, *plans):
        return clear(self.TEXT, *plans)

    def test_the_currency_by_the_sign(self):
        """Sem a moeda, quem diz é o sinal do trecho; com ela, vale a que a IA leu."""
        rows = [plan(moeda="", mensal=20, trecho_mensal="R$ 20,00 por mês"), plan(moeda="", anual_total=90, trecho_anual="$ 90.00 per year", mensal=9, trecho_mensal="9.00 per month"),
                plan(moeda="", mensal=9, trecho_mensal="$9.00 per month"), plan(moeda="EUR", mensal=8, trecho_mensal="€ 8,00 por mês"), plan(moeda="eur", mensal=8, trecho_mensal="€ 8,00 por mês")]
        self.assertEqual([p["moeda"] for p in self.one(*rows)[0]], ["BRL", "USD", "USD", "EUR", "EUR"])

    def test_what_the_page_does_not_confirm(self):
        month = {"mensal": 20, "trecho_mensal": "R$ 20,00 por mês"}
        full, refused = self.one(plan(**month, anual_total=200, trecho_anual="R$ 200,00 por ano"))
        self.assertEqual(({k: full[0][k] for k in ("mensal", "anual", "anual_por_mes", "trecho_mensal", "trecho_anual", "anual_recusado")}, refused),
                         ({"mensal": 20, "anual": 200, "anual_por_mes": False, "trecho_mensal": "R$ 20,00 por mês", "trecho_anual": "R$ 200,00 por ano", "anual_recusado": False}, 0))
        for wrong in ({"anual_total": 150}, {"anual_por_mes": 15}):
            p, refused = self.one(plan(**month, **wrong, trecho_anual="R$ 200,00 por ano"))
            self.assertEqual((p[0]["anual"], p[0]["anual_recusado"], refused), (0, True, 1), wrong)
        self.assertEqual([(p["anual"], p["anual_recusado"]) for p in self.one(plan(**month))[0]], [(0, False)], "sem anual nenhum, nada foi recusado")

    def test_two_cards_of_the_same_plan(self):
        """O cartão só do anual se junta ao só do mensal; o de um mensal que a página não confirma, não."""
        month = plan(mensal=20, trecho_mensal="R$ 20,00 por mês")
        year = plan(anual_total=200, trecho_anual="R$ 200,00 por ano")
        self.assertEqual([(p["anual"], p["trecho_anual"]) for p in self.one(month, year)[0]], [(200, "R$ 200,00 por ano")])
        self.assertEqual([p["anual"] for p in self.one(month, {**year, "mensal": 55, "trecho_mensal": "R$ 55,00"})[0]], [0])
        self.assertEqual([p["anual_recusado"] for p in self.one({**month, "anual_total": 999, "trecho_anual": "R$ 999,00"}, plan())[0]], [True], "um cartão vazio não apaga o recusado")

    def test_the_limit_counts_what_already_went(self):
        text = "R$ 1,00 " + "a" * 400 + "\n" + "z" * 900 + "\n" + "\n".join(f"Plano {k} R$ {k},00" for k in range(10, 60))
        self.assertLess(len(A.price_excerpts(text, limit=500, margin=200)), 560)


class TheMatch(unittest.TestCase):
    def plans(self, *pairs, moeda="BRL"):
        return [{"plano": f"P{m}", "moeda": moeda, "mensal": m, "anual": a} for m, a in pairs]

    def test_the_nearest_plan(self):
        self.assertEqual(A.match(30, self.plans((31, 250), (30.5, 260), (30, 300)), None)[0]["mensal"], 30)
        self.assertEqual(A.match(30, self.plans((30, 300), (30, 250)), None), (None, "ambiguo"), "o mesmo preço com dois anuais")
        self.assertEqual(A.match(30, self.plans((30, 300), (30, 300)), None)[0]["anual"], 300)

    def test_an_ai_of_correria_that_left(self):
        with mock.patch.object(savings_tips.settings, "IA_MOCK", False), mock.patch.object(savings_tips.requests, "ai_entity", lambda d: "claude"), mock.patch.object(savings_tips.central_ai, "is_central", lambda e: True):
            for hubs, there in (([{"id": "gemini"}], False), ([{"id": "gemini"}, {"id": "claude"}], True), ([], False)):
                with mock.patch.object(savings_tips.requests, "ai_hubs", lambda d, hubs=hubs: hubs):
                    self.assertEqual(savings_tips.is_ai_available({}), there)


class WhatTheHomeHas(unittest.TestCase):
    def subs(self, ls=(), recs=()):
        d = S.empty()
        d["lancamentos"] = [{"id": f"l{k}", "tipo": "despesa", "descricao": "Spotify", "conta": "k", "pago": True, "data": day, "valor": v, **more} for k, (day, v, more) in enumerate(ls)]
        d["recorrencias"] = [{"id": f"r{k}", "tipo": "despesa", "descricao": "Deezer", "dia": 7, "inicio": "2026-01", **r} for k, r in enumerate(recs)]
        return [(x["origem"], x["valor"], x["freq_anual"], x["dia"]) for x in savings_tips.user_subscriptions(d, TODAY)]

    def test_the_yearly_one_is_worth_by_year(self):
        for r, want in (({"valor": 240, "freq": "anual"}, (240, True)), ({"valor": 480, "freq": "meses", "cada": 24}, (240, True)), ({"valor": 60, "freq": "meses", "cada": 3}, (20, False)), ({"valor": 20}, (20, False))):
            self.assertEqual(self.subs(recs=[r]), [("fixo", *want, 7)], r)

    def test_what_repeats_in_two_months(self):
        two = lambda a, b, **more: self.subs([("2026-05-12", a, more), ("2026-06-14", b, more)])  # noqa: E731
        self.assertEqual(two(20, 22), [("lancamentos", 22, False, 14)])
        self.assertEqual([two(20, 25), two(0, 0), two(20, 20, tipo="receita"), two(20, 20, pulado=True), self.subs([("2026-06-01", 20, {}), ("2026-06-14", 20, {})])], [[]] * 5,
                         "o que mudou muito, o zerado, o que entrou, o pulado e o que só apareceu num mês")

    def test_the_dollar_only_when_a_page_is_in_dollars(self):
        for coin, asked in (("USD", 1), ("BRL", 0)):
            kept = []
            with mock.patch.object(savings_tips.store, "load", lambda: S.empty()), mock.patch.object(savings_tips, "user_subscriptions", lambda d: [{"servico": "spotify", "freq_anual": False}]), \
                    mock.patch.object(savings_tips, "read_tips", lambda: {}), mock.patch.object(savings_tips, "check_source", lambda *a, coin=coin: {"status": "ok", "planos": [{"moeda": coin}]}), \
                    mock.patch.object(savings_tips, "notify_tips"), mock.patch.object(savings_tips, "current_dollar", return_value={"valor": 5}) as dollar, mock.patch.object(savings_tips.safe_files, "write", lambda path, text, *a: kept.append(json.loads(text))):
                savings_tips._check(True)
            self.assertEqual((dollar.call_count, kept[0].get("dolar")), (asked, {"valor": 5} if asked else None))

    def test_looking_twice_in_a_day_writes_once(self):
        d = S.empty()
        d["ajustes"]["dicas"] = True
        for day, times in ((datetime.now().isoformat(timespec="seconds"), 0), ("2026-01-01T10:00:00", 1), (None, 1)):
            with mock.patch.object(savings_tips, "read_tips", lambda day=day: {"atualizado": day, "dolar": {"valor": 5.5, "data": "2026-06-19"}}), mock.patch.object(savings_tips, "tips_hour", lambda d: True), mock.patch.object(savings_tips.safe_files, "write") as write, \
                    mock.patch.object(savings_tips, "FIXED_DOLLAR", None), mock.patch.object(savings_tips, "start_check"):
                r = savings_tips.tips_state(d)
            self.assertEqual(r["dolar"], {"valor": 5.5, "data": "2026-06-19"})
            self.assertEqual(write.call_count, times, day)

    def test_ten_reais_a_year_are_worth_a_tip(self):
        tip = {"id": "t", "valor": 20, "preco_anual": 200}
        for real, n in ((10, 1), (9.99, 0)):
            with mock.patch.object(savings_tips.calc, "actual_economia", lambda *a, real=real: {"real": real}):
                self.assertEqual(len(savings_tips.valid_tips(S.empty(), {"dicas": [tip]})), n)
