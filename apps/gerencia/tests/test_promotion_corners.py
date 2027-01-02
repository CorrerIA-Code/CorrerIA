"""As promoções de assinatura e as ofertas de investimento no limite: o preço de outro plano, a data de hoje, o plano de dois meses e a oferta que não está
na página. Serviços, bancos e preços inventados."""
import unittest
from datetime import date, datetime, timedelta
from unittest import mock

from tests.base import import_server
S = import_server()
from services import investment_offers, promotion_search as P, promotions, rate_opportunities  # noqa: E402

TODAY = date(2026, 11, 2)


def clear(text, promos=(), plans=(), before=None):
    return P.clear({"planos": list(plans), "promocoes": list(promos)}, text, TODAY, before)


def found(text, before=None, **promo):
    """(preço, meses, normal, até) das promoções que ficam, com uma que a IA leu."""
    return [(x["preco"], x["meses"], x["normal"], x["ate"]) for x in clear(text, [{"plano": "Padrão", **promo}], before=before)[0]["promocoes"]]


class ThePage(unittest.TestCase):
    def test_the_price_of_the_right_currency_and_plan(self):
        """No JSON da página: o preço mais perto do «BRL», também o de R$ 0,99, e só quando a página ainda não escreveu aquele plano."""
        def page(body, *offers):
            return f"<p>{body}</p><script>{{" + ", ".join(f'"{k}": {v}' for k, v in offers) + "}</script>"
        dollars = '{"planName": "Padrão", "amount": "99.90", "currencyCode": "USD"}, "b": {"planName": "Premium", "amount": "19.90", "currencyCode": "BRL"}'
        self.assertEqual(P.text_page(page("Planos", ("a", dollars))).splitlines()[1:], ["Premium R$ 19,90"])
        one = lambda value: '{"planName": "Premium", "amount": "%s", "currencyCode": "BRL", "billingPeriod": "month"}' % value  # noqa: E731
        self.assertIn("Premium R$ 0,99", P.text_page(page("Planos", ("a", one("0.99")))))
        self.assertIn("Premium R$ 19,90", P.text_page(page("Básico R$ 19,90", ("a", one("19.90")))), "o preço escrito é o do outro plano")
        self.assertIn("Premium R$ 20,50", P.text_page(page("Premium R$ 19,90", ("a", one("20.50")))))
        self.assertEqual(P.text_page(page("Premium R$ 19,90", ("a", one("19.90")))).count("19,90"), 1)

    def test_whose_site_it_is(self):
        sites = {"https://www.sol.com/pt-br": "sol.com", "https://sol.com": "sol.com", "https://sol.com.br/ofertas": "sol.com.br", "https://loja.sol.com.br": "sol.com.br", "https://play.sol.com": "sol.com", "nada": ""}
        self.assertEqual({u: P._domain(u) for u in sites}, sites)

    def test_every_phone_runs_what_has_both_apps(self):
        self.assertTrue(P.fits({"onde": ["android", "ios"]}, {"roku": ["Roku"]}))
        self.assertFalse(P.fits({"onde": ["android"]}, {"roku": ["Roku"]}))

    def test_the_line_above_counts_and_the_one_before_it_does_not(self):
        rows = "Black Friday\nPlano\nPadrão por R$ 15,00"
        self.assertNotIn("friday", P._near(P.subscription_tips.to_compare("Padrão por R$ 15,00"), rows))
        self.assertIn("plano", P._near(P.subscription_tips.to_compare("Padrão por R$ 15,00"), rows))
        self.assertTrue(P._written_date(date(2026, 11, 30), "até 30 de novembro"))
        self.assertFalse(P._written_date(date(2026, 11, 30), "até 30 de outubro"))

    def test_the_price_with_its_period(self):
        self.assertIn((100, 2, "2x de R$ 50,00"), P.date_ranges("2x de R$ 50,00"))
        self.assertEqual(P._price_excerpt(9.9, "Hoje por R$ 10,50"), "", "dez e cinquenta não são nove e noventa")
        self.assertEqual(P._pct_near("R$ 50,00 / 2 meses", "Plano de 2 meses: economize 10%", 2), 10)


class ThePlans(unittest.TestCase):
    def test_what_confirms_a_plan_of_many_months(self):
        year, two = [(200.0, 12, "R$ 200,00 / ano")], [(100.0, 2, "R$ 100,00 / 2 meses")]
        self.assertEqual(P._period_plan(0, 100, 2, two), two[0])
        self.assertEqual(P._period_plan(16.67, 0, 0, year), year[0], "12 × R$ 16,67 são R$ 200,04: o arredondamento")
        self.assertIsNone(P._period_plan(17.5, 0, 0, year), "R$ 210,00 já é outro preço")
        self.assertIsNone(P._period_plan(0, 199.5, 12, year))

    def test_a_plan_of_two_months(self):
        text = "Padrão R$ 40,00 por mês\nEconomize 38% no plano de 2 meses\nR$ 25,00 por mês, R$ 50,00 / 2 meses"
        plans = [{"plano": "Padrão", "mensal": 40, "trecho": "Padrão R$ 40,00 por mês"}, {"plano": "Padrão de dois", "mensal": 25, "meses": 2, "trecho": "R$ 25,00 por mês, R$ 50,00 / 2 meses"}]
        r = clear(text, plans=plans)[0]
        self.assertEqual([(y["plano"], y["mensal"], y.get("total"), y.get("meses")) for y in r["planos"]], [("Padrão", 40, None, None), ("Padrão de dois", 25, 50, 2)])
        self.assertEqual([(y["preco"], y["meses"], y["normal"], y["pct"]) for y in r["promocoes"]], [(25, 2, 40, 38)])

    def test_the_written_discount_is_worth_from_eight_percent(self):
        for pct, n in ((8, 1), (5, 0)):
            r = clear(f"Anual R$ 240,00 / ano, economize {pct}%", plans=[{"plano": "Anual", "total": 240, "meses": 12}])[0]
            self.assertEqual((len(r["planos"]), len(r["promocoes"])), (1, n), f"{pct}%")


class TheOffers(unittest.TestCase):
    OFFER = "Oferta: Padrão por R$ 9,90 por mês nos 3 primeiros meses, depois R$ 29,90, até 02/11/2026"

    def test_the_last_day_still_counts(self):
        self.assertEqual(found(self.OFFER, preco=9.9, meses=3, depois=29.9, ate="2026-11-02", trecho=self.OFFER), [(9.9, 3, 29.9, "2026-11-02")])
        kept = [{"ate": "2026-11-02"}, {"ate": "2026-11-01"}, {"ate": ""}]
        self.assertEqual(P.counting({"promocoes": kept}, TODAY), [kept[0], kept[2]])

    def test_the_months_are_the_ones_written(self):
        self.assertEqual(found(self.OFFER, preco=9.9, meses=4, depois=29.9, trecho=self.OFFER)[0][1], 0, "a página diz três")
        self.assertEqual(found("Oferta: 1 mês por R$ 9,90", preco=9.9, meses=1, trecho="Oferta: 1 mês por R$ 9,90")[0][1], 1)

    def test_the_price_the_ai_got_wrong_is_refused(self):
        self.assertEqual(found(self.OFFER, preco=10.5, trecho=self.OFFER), [])
        self.assertEqual(found(self.OFFER, preco=9.9, depois=30.5, trecho=self.OFFER)[0][2], 0, "o preço de depois não é esse")

    def test_the_price_by_month_wins_over_the_total(self):
        r = clear(self.OFFER, [{"plano": "Padrão", "preco": 9.9, "total": 30, "meses": 3, "depois": 29.9, "trecho": self.OFFER}])[0]["promocoes"][0]
        self.assertEqual((r["preco"], "total" in r), (9.9, False))

    def test_one_real_in_the_first_month(self):
        self.assertEqual(found("Promoção: R$ 1,00 no primeiro mês do Padrão", preco=1, trecho="um real"), [(1, 0, 0, "")], "a IA não copiou o trecho: vale o pedaço da página")
        plan = clear("Padrão R$ 1,00 por mês", plans=[{"plano": "Padrão", "mensal": 1, "trecho": "Padrão R$ 1,00 por mês"}])[0]["planos"]
        self.assertEqual(plan, [{"plano": "Padrão", "mensal": 1}])

    def test_a_number_that_is_not_money_does_not_make_an_offer(self):
        text = "Padrão R$ 9,90 por mês ou R$ 29,90 com filmes. Cancele em 30 dias"
        self.assertEqual(found(text, preco=9.9, depois=30, trecho=text), [])

    def test_the_usual_price_only_when_there_is_no_doubt(self):
        text = "Oferta: R$ 9,90 por mês"
        self.assertEqual(found(text, {"basico": 29.9}, preco=9.9, trecho=text)[0][2], 29.9)
        self.assertEqual(found(text, {"basico": 29.9, "premium": 49.9}, preco=9.9, trecho=text)[0][2], 0, "com dois planos, não dá para saber de qual é")

    def test_three_and_six_months_are_two_offers(self):
        offer = {"plano": "Padrão", "preco": 9.9}
        self.assertEqual(len({P.promo_id("sol", {**offer, "meses": m}) for m in (0, 3, 6)}), 3)


def home(*banks, **settings):
    d = S.empty()
    d["bancos"] = [{"id": f"b{k}", "nome": n, **({"ofertas": u} if u else {}), "contas": []} for k, (n, u) in enumerate(banks)]
    d["ajustes"] |= {"oportunidades": True, **settings}
    return d


def ago(**delta):
    return (datetime.now() - timedelta(**delta)).isoformat(timespec="seconds")


class TheListOfOffers(unittest.TestCase):
    """A lista das assinaturas em promoção que a casa vê, sem abrir página nenhuma."""

    def offers(self, *seen, **read):
        """(o que o promos_state diz) com uma promoção vista em cada um destes dias, de serviços diferentes."""
        services = [{"id": f"s{k}", "nome": f"Cine {k}", "tipo": "video", "url": "https://exemplo.com", "onde": ["android", "ios"]} for k in range(len(seen))]
        offer = {"plano": "Padrão", "preco": 9.9, "meses": 0, "ate": ""}
        cache = {"servicos": {s["id"]: {"status": "ok", "em": ago(hours=0), "promocoes": [offer]} for s in services}, "vistas": {P.promo_id(s["id"], offer): day for s, day in zip(services, seen) if day}, **read}
        for target, name, value in ((promotions, "promos_on", lambda d: True), (promotions, "device_promos", lambda d: ({}, True)), (promotions.promotion_search, "service_list", lambda has: (services, [])),
                                    (promotions, "promos_read", lambda: cache), (promotions.promotion_search, "whose_payer", lambda d: {}), (promotions, "_old_partners", lambda *a, **k: False)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        return cache

    def test_the_newest_comes_first(self):
        self.offers("2026-10-20", "2026-11-01", None, "2026-10-28")
        self.assertEqual([x["visto"] for x in promotions.promos_state(home(), fire=False)["promocoes"]], ["2026-11-01", "2026-10-28", "2026-10-20", ""])

    def test_new_for_seven_days(self):
        self.offers("2026-11-02", "2026-10-27", "2026-10-26", None)
        self.assertEqual([x["visto"] for x in promotions.recent_promos(home(), TODAY)], ["2026-11-02", "2026-10-27"])

    def test_looking_does_not_start_a_search(self):
        cache = self.offers("2026-11-02")
        cache["servicos"]["s0"]["em"] = ago(days=40)
        with mock.patch.object(promotions, "start_promos", return_value=True) as start:
            self.assertFalse(promotions.promos_state(home(), fire=False)["conferindo"])
            start.assert_not_called()
            self.assertTrue(promotions.promos_state(home())["conferindo"])
        with mock.patch.object(promotions.promotion_search, "service_list", lambda has: ([], [])), mock.patch.object(promotions, "_old_partners", lambda *a, **k: True), mock.patch.object(promotions, "start_promos") as start:
            promotions.promos_state(home())
            start.assert_not_called()

    def test_when_a_browser_would_help(self):
        cache = self.offers("2026-11-02")
        for needs, on, says in ((True, False, True), (True, True, False), (False, False, False), (False, True, False)):
            cache["servicos"]["s0"]["navegador"] = needs
            with mock.patch.object(promotions.page_browser, "is_on", lambda on=on: on):
                self.assertEqual(promotions.promos_state(home(), fire=False)["navegador"], says)

    def test_the_day_of_the_first_notice_stays(self):
        cache = self.offers("2026-11-01", "2026-11-02")
        first, second = (P.promo_id(k, {"plano": "Padrão", "preco": 9.9, "meses": 0}) for k in ("s0", "s1"))
        cache["avisadas"] = {first: "2026-11-01", "promo:que:saiu": "2026-10-01"}
        kept = []
        with mock.patch.object(promotions, "promos_write", kept.append):
            promotions.notify_promos(home(), quiet=True)
        self.assertEqual(kept[0]["avisadas"], {first: "2026-11-01", second: date.today().isoformat()})

    def test_how_often_it_reads_again(self):
        self.assertEqual([promotions.promos_days(home(**x)) for x in ({}, {"op_dias": 3})], [1, 3])
        old = lambda status, **delta: promotions._old_promo({"status": status, "em": ago(**delta)})  # noqa: E731
        self.assertEqual([old("sem_acesso", hours=6.5), old("sem_acesso", hours=5.5), old("ok", days=2)], [True, False, True])

    def test_a_page_read_halfway_is_still_read(self):
        """Uma linha recusada com outra boa: a leitura vale. Só quando não sobra nada é que não confere."""
        service = {"id": "s0", "nome": "Cine", "tipo": "video", "url": "https://exemplo.com"}
        plan, offer = {"plano": "Padrão", "mensal": 29.9}, {"plano": "Padrão", "preco": 9.9}
        for plans, offers, refused, status in (([plan], [], 1, "ok"), ([], [offer], 1, "ok"), ([], [], 1, "nao_confere"), ([], [], 0, "ok"), ([plan], [offer], 0, "ok")):
            page = mock.MagicMock()
            page.__enter__.return_value = mock.Mock(read=lambda n: b"<p>Plano por R$ 29,90 por m\xc3\xaas</p>", headers=mock.Mock(get_content_charset=lambda: None))
            with mock.patch.object(promotions.investment_offers, "_open_url", lambda *a, **k: page), mock.patch.object(promotions.savings_tips, "is_ai_available", lambda d: True), \
                    mock.patch.object(promotions.promotion_search, "clear", lambda *a, plans=plans, offers=offers, refused=refused, **k: ({"planos": plans, "promocoes": offers}, refused)):
                self.assertEqual(promotions.read_promo_page(service, home())["status"], status, (plans, offers, refused))

    def test_the_old_plans_stay_when_the_site_is_down(self):
        plans = [{"plano": "Padrão", "mensal": 29.9}]
        with mock.patch.object(promotions.investment_offers, "_open_url", side_effect=OSError("fora")):
            kept = [promotions.promo_search({"id": "s0", "nome": "Cine", "url": "https://exemplo.com"}, home(), {}, {"planos": plans}, reason)["planos"] for reason in ("sem_acesso", "sem_precos")]
        self.assertEqual(kept, [plans, []])


class TheRates(unittest.TestCase):
    """As ofertas de investimento: o que abre, o que conta e o que a linha torta não derruba."""
    PAGE = b"<p>CDB Banco Sol 110% do CDI</p>"

    def page(self, raw):
        page = mock.MagicMock()
        page.__enter__.return_value = mock.Mock(read=lambda n: raw, headers=mock.Mock(get_content_charset=lambda: None))
        return mock.patch.object(investment_offers, "_open_url", lambda *a, **k: page)

    def test_the_browser_only_when_the_rates_are_not_there(self):
        for raw, ai, times in ((self.PAGE, True, 0), (b"<p>Abra sua conta</p>", True, 1), (b"<p>Abra sua conta</p>", False, 0)):
            with self.page(raw), mock.patch.object(investment_offers.page_browser, "read_ready", return_value=("", {})) as browser, mock.patch.object(investment_offers.usage, "is_ai_enabled", lambda d, ai=ai: ai):
                investment_offers.fetch_offers_page("https://sol.exemplo.com", home())
            self.assertEqual(browser.call_count, times, raw)

    def check(self, d, cache, **options):
        """Uma conferência inteira, com as páginas de mentira: (o progresso de cada passo, o que ficou guardado, os avisos)."""
        steps, kept = [], []
        page = lambda url, d: steps.append(dict(investment_offers._oport_prog)) or {"status": "ok", "ofertas": [], "em": ago(hours=0)}  # noqa: E731
        with mock.patch.object(investment_offers.store, "load", lambda: d), mock.patch.object(investment_offers, "oport_read", lambda: dict(cache)), mock.patch.object(investment_offers, "oport_write", kept.append), \
                mock.patch.object(investment_offers, "refresh_treasury", lambda c: c), mock.patch.object(investment_offers, "fetch_offers_page", page), mock.patch.object(investment_offers, "search_offers", lambda *a: {"status": "ok", "ofertas": []}), \
                mock.patch.object(investment_offers, "notify_opportunity") as notify:
            investment_offers._check_opportunities(**options)
        return steps, kept[0], [c.kwargs for c in notify.call_args_list]

    def test_the_progress_and_what_was_already_told(self):
        d = home(("Banco Sol", "https://sol.exemplo.com/ofertas"), ("Banco Lua", "https://lua.exemplo.com/ofertas"))
        steps, kept, told = self.check(d, {"avisadas": {"of:1": 110}}, manual=True, force=True)
        self.assertEqual([(s["atual"], s["feitos"], s["total"]) for s in steps], [("Banco Sol", 1, 4), ("Banco Lua", 2, 4)], "o Tesouro foi o primeiro dos quatro")
        self.assertEqual((kept["avisadas"], told), ({"of:1": 110}, [{"quiet": True}]), "no Conferir agora, só anota")
        self.assertEqual(self.check(d, {}, notify=True)[2], [{"quiet": False}])
        self.assertEqual(self.check(d, {})[2], [])

    def test_only_the_banks_the_home_still_has(self):
        search = {"status": "ok", "em": ago(hours=0), "bancos": ["Banco Sol"], "ofertas": [{"id": "1", "banco": "Banco Sol"}, {"id": "2", "banco": "Banco Que Saiu"}]}
        with mock.patch.object(investment_offers, "oport_read", lambda: {"busca": search, "tesouro": {"em": ago(hours=0)}}), mock.patch.object(investment_offers.usage, "is_ai_enabled", lambda d: True):
            r = investment_offers.oport_state(home(("Banco Sol", "")), fire=False)
        self.assertEqual(([o["id"] for o in r["ofertas"]], r["busca"]["bancos"]), (["1"], [{"banco": "Banco Sol", "ofertas": 1}]))

    def test_the_turn_of_the_minute_without_the_opportunities(self):
        for on, times in ((False, 0), (True, 1)):
            d = home(op_aviso=True, oportunidades=on)
            names = [(investment_offers.due_dates, "due_time"), (investment_offers.promotions, "promos_turn"), (investment_offers, "notify_again"), (investment_offers.pending_notices, "retry_waiting"),
                     (investment_offers.benefits, "ben_auto_turn"), (investment_offers.work_hours, "notice_hours_turn")]
            patches = [mock.patch.object(target, name) for target, name in names] + [
                mock.patch.object(investment_offers.store, "read_correctly", lambda d=d: d), mock.patch.object(investment_offers, "is_opportunity_notice_time", lambda d: True),
                mock.patch.object(investment_offers, "opportunity_notice_day", lambda *a: True), mock.patch.object(investment_offers.time, "sleep", side_effect=KeyboardInterrupt)]
            for patch in patches:
                patch.start()
            with mock.patch.object(investment_offers, "start_opportunities") as start, self.assertRaises(KeyboardInterrupt):
                investment_offers.oport_routine()
            for patch in patches:
                patch.stop()
            self.assertEqual(start.call_count, times)

    def test_a_torn_line_of_the_treasury(self):
        head = "Título;Rendimento anual do título;Investimento mínimo;Preço unitário do título;Vencimento do Título"
        rows = ["Tesouro Selic 2031;SELIC + 0,11%;R$ 180,00;R$ 18.000,00;01/03/2031", "Tesouro pela metade;SELIC + 0,11%", "Tesouro sem taxa;;R$ 1,00;R$ 1,00;01/03/2031", "Tesouro sem dia;SELIC + 0,11%;R$ 1,00;R$ 1,00;", ";SELIC + 0,11%;R$ 1,00;R$ 1,00;01/03/2031"]
        self.assertEqual([x["nome"] for x in rate_opportunities.read_invest("\n".join([head, *rows]).encode())], ["Tesouro Selic 2031"])
        self.assertEqual(rate_opportunities.every_one({}, None), [])

    def test_the_offer_that_is_due_today(self):
        text = "CDB de 110% do CDI"
        offer = {"produto": "cdb", "indexador": "cdi_pct", "taxa": 110, "emissor": "Banco Sol", "trecho": text}
        due = lambda day: rate_opportunities.clear_offers({"ofertas": [{**offer, "vencimento": day}]}, text, "https://sol.exemplo.com", TODAY)[0][0]["vencimento"]  # noqa: E731
        self.assertEqual([due("2026-11-02"), due("2026-11-03")], ["", "2026-11-03"])
