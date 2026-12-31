"""CorrerIA: o Rastreio de encomendas pelo código: o que é um código, o que a resposta muda, de quanto em quanto tempo pergunta, a junção com os
e-mails, a chave e o CPF, a cota, os avisos, as ferramentas, o backup e o Começar do zero. Com um PacoteVício de mentira."""
import io
import json
import os
import unittest
import unittest.mock as mock
import zipfile
from datetime import date, datetime, timedelta

from tests.base import via_panel
from tests.fake_tracking import CPF, CREDIT, DOG_FOOD, JT_CODE, KEY, LAMP, OTHER_KEY, SHOES, SHOPEE_CODE, error, event, package, serve
from tests.test_email_server import ANA, BETO_HDR, S
from tests.test_parcels import Base, says
from data import tables
from integrations import pacotevicio
from services import parcel_rules as E
from services import tracking as T
from services import tracking_codes as C

TODAY = date(2027, 1, 12)
NOW = datetime(2027, 1, 12, 9, 0)


def tracked(status=None, **k):
    p = T.new("r1", SHOES, "Tênis da Ana", TODAY.isoformat())
    if status:
        T.apply(p, package(SHOES, status), NOW)
    return {**p, **k}


class TheCodes(unittest.TestCase):
    def test_the_correios_digit(self):
        for code in (SHOES, DOG_FOOD, LAMP):
            self.assertTrue(C.is_correios(code), code)
        for code in ("AA123456789BR", "AA123456785CN", "A1234567855BR", "123456785", ""):
            self.assertFalse(C.is_correios(code), code)

    def test_what_a_person_writes(self):
        self.assertEqual(C.clean(" aa 123 456 785 br\n"), SHOES)
        self.assertEqual(C.clean("888-0001"), "888-0001")
        for text, said in (("", "Escreva o código"), (None, "Escreva o código"), ("9" * 41, "comprido demais"), ("AA123456785BR?", "só tem letras"), ("tenis", "só tem letras"), ("AA123456789BR", "trocado")):
            with self.assertRaisesRegex(ValueError, said):
                C.clean(text)

    def test_only_the_sure_one_comes_from_an_email(self):
        self.assertEqual(C.find("Pedido 102030. Código de rastreio: AA 123 456 785 BR."), SHOES)
        self.assertEqual(C.find("Rastreie qb987654326br aqui"), DOG_FOOD)
        for text in ("Pedido AA123456789BR", "CNPJ 12345678000190", "XAA123456785BR", "Pedido 888000000000001", ""):
            self.assertEqual(C.find(text), "", text)


class TheAnswer(unittest.TestCase):
    def test_each_status(self):
        for status, group, phrase in (("pending", "caminho", "Falta a loja enviar"), ("collected", "caminho", "A caminho"), ("in_transit", "caminho", "A caminho"),
                                      ("available_for_pickup", "hoje", "Esperando você retirar"), ("tax", "atrasada", "Tem imposto a pagar"), ("exception", "atrasada", "A entrega não deu certo"),
                                      ("returned", "atrasada", "Voltou para quem enviou"), ("delivered", "hoje", "Entregue em 11/01/2027"), ("algo_novo", "caminho", "A caminho")):
            p = tracked(status)
            self.assertEqual((E.group(p, TODAY), E.sentence(p, TODAY)), (group, phrase), status)
        p = tracked()
        T.apply(p, package(SHOES, "out_for_delivery", event("out_for_delivery", "Objeto saiu para entrega", "2027-01-12T12:00:00Z")), NOW)
        self.assertEqual((E.group(p, TODAY), E.sentence(p, TODAY)), ("hoje", "Saiu para entrega hoje"))

    def test_the_credit_stays_as_it_came(self):
        p = tracked("in_transit")
        self.assertEqual((p["eventos"][0]["texto"], p["eventos"][0]["credito"]), (CREDIT["description"], True))
        self.assertEqual([e["texto"] for e in T.moves(p)], ["Objeto postado", "Objeto em trânsito"])
        self.assertEqual(T.moves(p)[-1]["onde"], "Unidade de Distribuição · Curitiba, PR")
        paid = tracked()
        T.apply(paid, package(SHOES, "unknown", event("unknown", "Evento sem tradução", city=""), free=False), NOW)
        self.assertEqual(len(T.moves(paid)), 1, "o evento da transportadora que eles não traduziram não é o crédito")
        many = [event("in_transit", f"Passo {i}") for i in range(100)]
        T.apply(p, package(SHOES, "in_transit", *many), NOW)
        self.assertEqual((len(p["eventos"]), p["eventos"][0]["texto"], p["eventos"][-1]["texto"]), (101, CREDIT["description"], "Passo 99"), "todos os passos")

    def test_the_forecast(self):
        p = tracked()
        T.apply(p, package(SHOES, estimated_delivery={"type": "range", "from_date": "2027-01-15", "to_date": "2027-01-18"}, estimated_delivery_date="2027-01-15"), NOW)
        self.assertEqual(E.sentence(p, TODAY), "Chega entre 15/01/2027 e 18/01/2027")
        T.apply(p, package(SHOES, estimated_delivery={"type": "fixed", "from_date": "2027-01-13", "to_date": "2027-01-13"}), NOW)
        self.assertEqual(E.sentence(p, TODAY), "Chega amanhã")
        T.apply(p, package(SHOES, estimated_delivery_date="2027-01-10"), NOW)
        self.assertEqual((E.group(p, TODAY), E.sentence(p, TODAY)), ("atrasada", "Era para chegar até 10/01/2027"))
        T.apply(p, package(SHOES, estimated_delivery={"from_date": "logo"}), NOW)
        self.assertEqual((p["data"], p["ate"]), ("", ""))

    def test_what_is_broken_does_not_break(self):
        p = tracked()
        T.apply(p, {"status": "in_transit", "events": [{"description": "  Objeto \n postado ", "timestamp": "ontem", "location": "x"}, "x", {}], "courier": None, "estimated_delivery": 3}, NOW)
        self.assertEqual(p["eventos"], [{"quando": "", "texto": "Objeto postado", "onde": "", "situacao": ""}])
        T.apply(p, {"events": "x"}, NOW)
        self.assertEqual(p["situacao"], "a_caminho")

    def test_a_change_warns_once(self):
        p = tracked("in_transit")
        self.assertEqual(p["avisar"], "", "na primeira resposta, quem pediu está na tela")
        out = package(SHOES, "out_for_delivery", event("out_for_delivery", "Saiu", "2027-01-12T12:00:00Z"))
        self.assertTrue(T.apply(p, out, NOW))
        self.assertEqual(p["avisar"], "saiu")
        p["avisar"] = ""
        self.assertFalse(T.apply(p, out, NOW))
        self.assertEqual(p["avisar"], "")
        T.apply(p, package(SHOES, "out_for_delivery", event("out_for_delivery", "Saiu de novo", "2027-01-13T12:00:00Z")), NOW + timedelta(days=1))
        self.assertEqual(p["avisar"], "saiu", "saiu outra vez, no outro dia")
        T.apply(p, package(SHOES), NOW)
        self.assertEqual(p["avisar"], "", "o aviso que não saiu a tempo não conta mais")

    def test_the_first_news_after_a_miss_is_a_change(self):
        p = tracked()
        T.miss(p, "tracking_not_found")
        self.assertEqual(E.sentence(p, TODAY), "Sem notícia da transportadora")
        T.apply(p, package(SHOES, "available_for_pickup"), NOW)
        self.assertEqual((p["avisar"], p["falta"]), ("retirar", ""))

    def test_the_person_says_it_did_not_arrive(self):
        p = tracked("delivered", chegou="", entregue="")
        self.assertEqual((E.group(p, TODAY), E.sentence(p, TODAY)), ("atrasada", "A transportadora diz que entregou"))
        T.apply(p, package(SHOES, "delivered", delivered_at="2027-01-11T15:00:00Z"), NOW)
        self.assertEqual(p["entregue"], "")

    def test_the_messages(self):
        self.assertEqual(T.explain("multiple_shipments", ["1", "2"]), "Esse código vale por várias encomendas. Acompanhe cada uma pelo código dela: 1, 2.")
        self.assertEqual(T.explain("multiple_shipments"), "Esse código vale por várias encomendas. Acompanhe cada uma pelo código dela.")
        self.assertEqual(T.explain("codigo_que_nao_existe"), "O PacoteVício não respondeu. Tente de novo daqui a pouco.")
        for code in E.NO_NEWS:
            self.assertNotEqual(T.explain(code), T.explain("codigo_que_nao_existe"), code)


class TheHours(unittest.TestCase):
    def test_four_times_a_day(self):
        moment, hours = datetime(2027, 1, 12, 7, 0), []
        for _ in range(5):
            hours.append(moment.hour)
            moment = T.next_time(tracked("in_transit"), moment)
        self.assertEqual(hours, [7, 11, 15, 19, 7])
        self.assertEqual(moment.date(), date(2027, 1, 13))

    def test_the_one_that_left_for_delivery(self):
        p = tracked(situacao="saiu", saiu=TODAY.isoformat())
        self.assertEqual(T.next_time(p, NOW), NOW + timedelta(hours=1))
        self.assertEqual(T.next_time(p, NOW.replace(hour=21, minute=30)).date(), date(2027, 1, 13), "de noite, não")
        self.assertEqual(T.next_time(p, NOW.replace(hour=2)).hour, 7)
        self.assertEqual(T.next_time({**p, "saiu": "2027-01-11"}, NOW), NOW + timedelta(hours=4))

    def test_what_is_no_longer_asked(self):
        for k in ({"chegou": "2027-01-12"}, {"tirada": True}, {"situacao": "entregue"}, {"situacao": "devolvida"}, {"dia": "2026-12-12"}, {"falta": "document_required", "proxima": 9}):
            self.assertFalse(T.is_followed(tracked("in_transit", **k), TODAY), k)
        for k in ({}, {"dia": "2026-12-14"}, {"falta": "tracking_not_found"}, {"falta": "document_required", "proxima": 0}):
            self.assertTrue(T.is_followed(tracked("in_transit", **k), TODAY), k)
        self.assertEqual(len(T.tidy([tracked(dia="2026-12-01", desde="2026-12-01")], TODAY)), 1, "parada, mas à vista")
        self.assertEqual(T.tidy([tracked(dia="2026-10-01", desde="2026-10-01")], TODAY), [])

    def test_the_quota_lasts_until_the_end(self):
        month = 30 * 86400
        quota = {"limite": 1000, "resta": 1000, "volta": month}
        self.assertEqual((T.hours_between(5, None, 0), T.hours_between(5, quota, 0), T.hours_between(5, quota, month)), (4, 4, 4))
        self.assertEqual(T.hours_between(12, quota, 0), 6, "encomendas demais: menos vezes por dia")
        self.assertEqual(T.hours_between(40, {**quota, "resta": 110}, 0), 24, "pelo menos uma vez por dia")
        self.assertFalse(T.has_ended({**quota, "resta": 101}, 0))
        self.assertTrue(T.has_ended({**quota, "resta": 100}, 0), "a reserva do Atualizar agora")
        self.assertFalse(T.has_ended({**quota, "resta": 0}, month), "o mês virou")
        self.assertFalse(T.has_ended(None, 0))
        self.assertEqual(T.reserve_of({"limite": 200}), 20)


class TheJoin(unittest.TestCase):
    def mail(self, **k):
        return {"id": "m1", "de": "Loja Sol", "site": "lojasol.exemplo", "produto": "Tênis azul", "numero": "102030", "situacao": "a_caminho", "data": "", "ate": "", "hora": "", "saiu": "", "entregue": "",
                "chegou": "", "tirada": False, "avisou": "", "dia": "2027-01-11", **k}

    def test_the_same_parcel_is_one(self):
        for mail in (self.mail(rastreio=SHOES), self.mail(numero=SHOES)):
            joined = T.join([mail, self.mail(id="m2")], [tracked("tax", produto="")])
            self.assertEqual([p["id"] for p in joined], ["m2", "r1"])
            self.assertEqual((joined[1]["produto"], joined[1]["de"], E.sentence(joined[1], TODAY)), ("Tênis azul", "Loja Sol", "Tem imposto a pagar"))
        self.assertEqual(len(T.join([self.mail()], [tracked()])), 2)

    def test_the_store_speaks_while_the_courier_does_not(self):
        p = tracked()
        T.miss(p, "tracking_not_found")
        joined = T.join([self.mail(rastreio=SHOES, data="2027-01-13")], [p])[0]
        self.assertEqual((E.sentence(joined, TODAY), joined["produto"]), ("Chega amanhã", "Tênis da Ana"))
        joined = T.join([self.mail(rastreio=SHOES, entregue="2027-01-12", situacao="entregue")], [p])[0]
        self.assertEqual(E.sentence(joined, TODAY), "A loja diz que entregou hoje")
        joined = T.join([self.mail(rastreio=SHOES, data="2027-01-13")], [tracked("in_transit")])[0]
        self.assertEqual(E.sentence(joined, TODAY), "Chega amanhã", "o dia que só a loja disse")

    def test_the_notice_of_the_store_is_enough(self):
        joined = T.join([self.mail(rastreio=SHOES, saiu="2027-01-12", avisou="2027-01-12")], [tracked("in_transit", avisar="saiu")])
        self.assertEqual(T.notices(joined, TODAY), [{"titulo": "📦 Saiu para entrega", "texto": "", "ids": ["r1"]}])
        both = [tracked("available_for_pickup", avisar="retirar"), tracked(id="r2", produto="", avisar="retirar"), tracked(id="r3", avisar="entregue", chegou="2027-01-12")]
        self.assertEqual(T.notices(both, TODAY), [{"titulo": "📦 Esperando você retirar", "texto": "Tênis da Ana, em Unidade de Distribuição · Curitiba, PR. Encomenda.", "ids": ["r1", "r2"]}])


class TheApi(unittest.TestCase):
    def setUp(self):
        self.api = serve(self)

    def fails(self, *args, **k):
        with self.assertRaises(pacotevicio.TrackingError) as c:
            pacotevicio.track(*args, **k)
        return c.exception

    def test_the_request(self):
        self.api.packages[SHOES] = package(SHOES)
        answer, quota = pacotevicio.track(KEY, SHOES)
        self.assertEqual(answer["courier"], "correios")
        self.assertEqual((quota["limite"], quota["resta"]), (1000, 999))
        method, path, headers, _ = self.api.requests[-1]
        self.assertEqual((method, path, headers["X-Api-Key"], headers["User-Agent"]), ("GET", f"/v1/track/{SHOES}", KEY, "CorrerIA"))
        self.assertNotIn("X-Tracking-Document", {k.title() for k in headers})
        pacotevicio.track(KEY, SHOES, "correios", CPF)
        self.assertEqual(self.api.asked[-1], (f"correios/{SHOES}", CPF))
        names, asks, _ = pacotevicio.couriers(KEY)
        self.assertEqual((names, asks), ({"correios": "Correios", "jtexpress": "J&T Express", "nova": "Transportadora Nova"}, ["jtexpress"]))
        self.api.couriers = [{"id": "nova", "required_headers": "X-Tracking-Document"}, {"id": "outra", "name": "Outra", "required_headers": ["x-tracking-document", 1]}, "x"]
        self.assertEqual(pacotevicio.couriers(KEY)[:2], ({"nova": "nova", "outra": "Outra"}, ["outra"]), "um catálogo torto não derruba nada")

    def test_the_address_comes_from_the_table(self):
        with mock.patch.object(pacotevicio, "API", ""), mock.patch.object(tables, "address", {"pacotevicio": self.api.url + "/v9"}.__getitem__):
            self.assertEqual(self.fails(KEY, SHOES).code, "tracking_not_found")
        self.assertEqual(self.api.requests[-1][1], f"/v9/track/{SHOES}")
        for wrong in ("https://pacotevicio.dev.exemplo.org/v1", "http://api.pacotevicio.dev/v1", "https://api.pacotevicio.dev/v1/"):
            with self.assertRaises(ValueError, msg="a chave da casa nunca vai para outro site"):
                tables.check_services({"pacotevicio": wrong})

    def test_each_refusal(self):
        for answer, code, wait in ((error(429, "rate_limit_exceeded", {"Retry-After": "7"}), "rate_limit_exceeded", 7), (error(503, "service_unavailable", {"Retry-After": "amanhã"}), "service_unavailable", 0),
                                   ((502, "<html>fora do ar</html>"), "service_unavailable", 0), ((429, "x"), "rate_limit_exceeded", 0), ((403, "{}"), "subscription_inactive", 0), ((418, "[]"), "invalid_request", 0)):
            self.api.down = answer
            e = self.fails(KEY, SHOES)
            self.assertEqual((e.code, e.wait), (code, wait))
        self.api.down = None
        self.api.packages["12345678000190"] = error(422, "multiple_shipments", courier="jadlog", shipments=["10000000000003", "10000000000001"])
        e = self.fails(KEY, "12345678000190")
        self.assertEqual((e.courier, e.shipments), ("jadlog", ["10000000000003", "10000000000001"]))
        self.assertEqual(self.fails(OTHER_KEY, SHOES).code, "invalid_api_key")

    def test_nothing_is_followed_nor_too_big(self):
        self.api.down = (302, "", {"Location": self.api.url + "/v1/couriers"})
        n = len(self.api.requests)
        self.assertEqual(self.fails(KEY, SHOES).code, "service_unavailable")
        self.assertEqual(len(self.api.requests), n + 1, "a chave não vai atrás do desvio")
        for body in ("[]", "não é json", json.dumps({"x": "a" * pacotevicio.MAX_BODY})):
            self.api.down = (200, body)
            self.assertEqual(self.fails(KEY, SHOES).code, "offline")
        self.api.down = (200, "{}")
        with mock.patch.object(pacotevicio.time, "monotonic", side_effect=[0, 99]):
            self.assertEqual(self.fails(KEY, SHOES).code, "offline", "lento demais")
        with mock.patch.object(pacotevicio, "API", "http://127.0.0.1:9/v1"):
            self.assertEqual(self.fails(KEY, SHOES).code, "offline")
        with mock.patch.object(pacotevicio.internet, "LOCAL_TEST_NETWORK", False):
            self.assertEqual(self.fails(KEY, SHOES).code, "offline", "nunca um endereço da rede de casa")

    def test_no_quota_header(self):
        self.api.quota_header, self.api.packages[SHOES] = False, package(SHOES)
        self.assertIsNone(pacotevicio.track(KEY, SHOES)[1])
        self.assertEqual(pacotevicio.quota_of({"RateLimit": '"quota";r=5'}), {"limite": 5, "resta": 5, "segundos": 86400})


class ServerBase(Base):
    def setUp(self):
        super().setUp()
        self.api, self.t = serve(self), S.TRACKED
        for k, v in (("now", lambda: self.clock[0]), ("log", lambda *a: self.log.append(" ".join(map(str, a))))):
            p = mock.patch.object(self.t, k, v)
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(S._remove_datum, S.TRACKED_ARQ)
        self.addCleanup(self.t.forget)
        S._notice["again"] = 0.0
        self.api.packages.update({SHOES: package(SHOES), DOG_FOOD: package(DOG_FOOD), LAMP: package(LAMP), JT_CODE: package(JT_CODE, courier="jtexpress"),
                                  SHOPEE_CODE: package(SHOPEE_CODE, courier="shopee")})

    def on(self, key=True):
        r = self.correct("/api/rastreio/mudar", {"ligado": True})
        return self.correct("/api/rastreio/chave", {"chave": f" {KEY}\n"})["rastreio"] if key else r["rastreio"]

    def follow(self, code=SHOES, name="Tênis da Ana"):
        r = self.correct("/api/encomendas/acompanhar", {"codigo": code, "nome": name})
        return next(x for x in r["itens"] if x["id"] == r["nova"])

    def later(self, **k):
        self.clock[0] += timedelta(**k).total_seconds()

    def moment(self):
        return datetime.fromtimestamp(self.clock[0])


class OnTheServer(ServerBase):
    def test_off_at_first(self):
        self.the_apps(S, "cronologia")
        e = self.correct("/api/estado")["rastreio"]
        self.assertEqual(e, {"ligado": False, "avisos": True, "chave": "", "documento": "", "erro": "", "transportadoras": [], "pedem_cpf": None, "cota": None, "parou": ""})
        self.assertIsNone(S.TOOL_DEF.find("correria_acompanhar_encomenda"))
        self.assertTrue(S.board_disabled("encomendas"))
        S.tick()
        self.assertEqual(self.j("/api/encomendas/acompanhar", {"codigo": SHOES})[1]["erro"], f"O Rastreio de encomendas está desligado. Ligue em {T.WHERE}.")
        self.on(key=False)
        self.assertEqual(S.EMAILS.choices()["recebe"], ["person.ana"], "recebe quem ligou")
        self.assertEqual(self.j("/api/encomendas/acompanhar", {"codigo": SHOES})[1]["erro"], f"Falta a chave do PacoteVício. Cole em {T.WHERE}.")
        self.assertEqual(self.api.requests, [])
        self.assertTrue(self.correct("/api/encomendas")["ligado"], "sem a leitura de e-mails")

    def test_the_key(self):
        self.assertEqual(self.j("/api/rastreio/chave", {"chave": "tvly-inventada"})[1]["erro"], "Essa chave é do Tavily. Cole a do PacoteVício.")
        self.assertEqual(self.j("/api/rastreio/chave", {"chave": OTHER_KEY})[1]["erro"], T.explain("invalid_api_key"))
        r = self.on()
        self.assertEqual((r["chave"], r["cota"]), ("••••" + KEY[-4:], {"limite": 1000, "usado": 0, "volta": "26/01/2027"}))
        self.assertEqual([p[1] for p in self.api.requests], ["/v1/couriers"] * 2, "testar não gasta consulta")
        self.correct("/api/rastreio/documento", {"documento": "529.982.247-25"})
        everything = str(self.correct("/api/estado")) + str(self.correct("/api/encomendas")) + "".join(self.log)
        self.assertNotIn(KEY, everything)
        self.assertNotIn(CPF, everything)
        self.assertIn("••••4725", everything)
        if os.name != "nt":
            self.assertEqual(os.stat(self.t.account_path).st_mode & 0o777, 0o600)
        self.assertEqual(self.j("/api/rastreio/documento", {"documento": "52998224726"})[1]["erro"], "Esse CPF tem um número trocado. Confira e escreva de novo.")
        self.assertEqual(self.correct("/api/rastreio/documento", {"documento": ""})["rastreio"]["documento"], "")
        self.assertEqual(self.correct("/api/rastreio/chave", {"chave": ""})["rastreio"]["chave"], "")
        self.assertFalse(os.path.exists(self.t.account_path))
        self.assertEqual(self.j("/api/rastreio/outra", {})[0], 400)

    def test_only_who_manages_the_house(self):
        with via_panel(S), self.how(BETO_HDR):
            for route in ("chave", "documento"):
                self.assertEqual(self.j("/api/rastreio/" + route, {route: ""})[0], 403, route)
            self.assertEqual(self.j("/api/rastreio/mudar", {"avisos": False})[0], 200)

    def test_follow_and_see(self):
        self.on()
        x = self.follow(" aa123456785br ")
        self.assertEqual((x["nome"], x["frase"], x["grupo"], x["de"]), ("Tênis da Ana", "A caminho", "caminho", ""))
        r = x["rastreio"]
        self.assertEqual((r["codigo"], r["transportadora"], r["ultima"]["texto"], r["ultima"]["onde"], r["porque"]), (SHOES, "Correios", "Objeto em trânsito", "Unidade de Distribuição · Curitiba, PR", ""))
        self.assertEqual(r["eventos"][0]["texto"], "Rastreio fornecido por PacoteVicio.dev", "o crédito fica no histórico")
        self.assertEqual(self.api.asked, [(SHOES, None)])
        self.assertEqual(self.correct("/api/estado")["rastreio"]["cota"]["usado"], 1)
        self.assertEqual(self.j("/api/encomendas/acompanhar", {"codigo": SHOES})[1]["erro"], "Essa encomenda já está na lista.")
        change = lambda what: self.correct("/api/encomendas/mudar", {"id": x["id"], "acao": what})["itens"]  # noqa: E731
        self.assertEqual([p["frase"] for p in change("chegou")], ["Chegou hoje"])
        self.assertEqual([p["frase"] for p in change("nao_chegou")], ["A caminho"])
        self.assertEqual(change("tirar"), [])
        self.assertEqual(len(change("trazer_de_volta")), 1)
        change("tirar")
        self.assertEqual(self.follow(name="")["nome"], "Encomenda", "a que saiu da lista entra de novo")
        self.assertEqual(self.j("/api/encomendas/mudar", {"id": "nada", "acao": "chegou"})[1]["erro"], "Essa encomenda não está mais na lista.")

    def test_what_does_not_get_in(self):
        self.on()
        self.api.packages.update({"9": error(422, "courier_not_detected"), "123456789": error(422, "multiple_shipments", shipments=["1", "2"])})
        for code, said in (("9", "Nenhuma transportadora conhece esse código. Confira e cole de novo."), ("123456789", "Acompanhe cada uma pelo código dela: 1, 2."), ("AA123456789BR", "trocado")):
            st, r = self.j("/api/encomendas/acompanhar", {"codigo": code})
            self.assertEqual(st, 400)
            self.assertIn(said, r["erro"])
        self.assertEqual(self.screen(), [])

    def test_as_many_as_the_person_wants(self):
        """Com muitas, a pergunta de cada uma espaça para as consultas do mês darem até o fim."""
        self.on()
        t = S.TRACKED
        d = t._data()
        d["encomendas"] = [T.new(f"r{n}", f"AA{n:09d}BR", f"Caixa {n}", self.today().isoformat() if hasattr(self, "today") else t.today().isoformat()) for n in range(60)]
        t._write(d)
        self.follow()
        self.assertEqual(len(self.screen()), 61)
        quota = {"limite": 1000, "usado": 0, "resta": 1000, "volta": int(t.now()) + 30 * 86400}
        self.assertGreater(T.hours_between(61, quota, t.now()), T.hours_between(2, quota, t.now()))

    def test_the_courier_that_does_not_know_it_yet(self):
        self.on()
        self.api.packages[SHOES] = None
        x = self.follow()
        self.assertEqual((x["frase"], x["rastreio"]["porque"]), ("Sem notícia da transportadora", T.explain("tracking_not_found")))
        self.api.packages[SHOES] = package(SHOES)
        self.later(hours=4)
        self.assertEqual(self.t.round(), 1)
        self.assertEqual(self.screen()[0]["frase"], "A caminho")

    def test_no_answer_now(self):
        self.on()
        self.api.packages[SHOES] = error(504, "courier_timeout")
        x = self.follow()
        self.assertEqual((x["frase"], x["rastreio"]["porque"]), ("Sem resposta da transportadora", "O CorrerIA pergunta de novo sozinho."))
        self.assertEqual(self.j("/api/encomendas/atualizar", {"id": x["id"]})[1]["erro"], "A transportadora não respondeu. Tente de novo mais tarde.")
        self.api.packages[SHOES] = package(SHOES)
        self.later(hours=1)
        self.t.round()
        self.assertEqual(self.screen()[0]["rastreio"]["porque"], "")
        self.api.down = (500, "x")
        self.later(hours=4)
        self.assertEqual(self.t.round(), 0)
        n = len(self.api.requests)
        self.later(minutes=10)
        self.assertEqual(self.t.round(), 0)
        self.assertEqual(len(self.api.requests), n, "o PacoteVício fora do ar: espera 15 minutos")
        self.assertEqual(self.screen()[0]["frase"], "A caminho", "o que já se sabia fica")

    def test_the_cpf_goes_only_to_jt(self):
        self.on()
        x = self.follow(JT_CODE)
        self.assertEqual((x["frase"], x["rastreio"]["transportadora"]), ("Falta o CPF de quem recebe", "J&T Express"))
        self.assertIn("Escreva o CPF em " + T.WHERE, x["rastreio"]["porque"])
        self.later(hours=4)
        self.assertEqual(self.t.round(), 0, "sem o CPF, não adianta perguntar")
        self.correct("/api/rastreio/documento", {"documento": CPF})
        self.assertEqual(self.t.round(), 1)
        self.assertEqual(self.screen()[0]["frase"], "A caminho")
        self.later(hours=4)
        self.t.round()
        self.follow(SHOES)
        self.assertEqual(self.api.asked, [(JT_CODE, None), (JT_CODE, CPF), (f"jtexpress/{JT_CODE}", CPF), (SHOES, None)])
        self.api.asked.clear()
        self.api.packages[JT_CODE] = None
        self.later(minutes=2)
        self.correct("/api/encomendas/atualizar", {"id": x["id"]})
        self.assertIn("Nessa transportadora, o CPF tem de ser o de quem comprou.", next(p for p in self.screen() if p["id"] == x["id"])["rastreio"]["porque"])
        self.api.packages[JT_CODE] = package(JT_CODE, courier="jtexpress")
        self.api.asked.clear()
        self.correct("/api/encomendas/mudar", {"id": x["id"], "acao": "tirar"})
        self.follow(JT_CODE)
        self.assertEqual(self.api.asked, [(JT_CODE, None), (JT_CODE, CPF)], "só depois que o PacoteVício diz que é da J&T")

    def test_the_catalog_says_who_asks_for_the_cpf(self):
        self.on()
        e = self.correct("/api/rastreio/documento", {"documento": CPF})["rastreio"]
        self.assertEqual((e["transportadoras"], e["pedem_cpf"]), (["Correios", "J&T Express", "Transportadora Nova"], ["J&T Express"]))
        self.api.couriers = [{"id": "correios", "name": "Correios", "required_headers": ["X-Tracking-Document"]}, {"id": "jtexpress", "name": "J&T Express", "required_headers": []}]
        self.follow(SHOES)
        self.assertEqual(self.api.asked[-1], (SHOES, None))
        self.t.read_catalog()
        self.assertEqual(self.t.account()["pedem_cpf"], ["jtexpress"], "lido há pouco")
        self.later(days=8)
        self.t.read_catalog()
        self.assertEqual((self.t.account()["pedem_cpf"], sorted(self.t.account()["nomes"])), (["correios"], ["correios", "jtexpress"]))
        self.t.refresh(self.screen()[0]["id"])
        self.assertEqual(self.api.asked[-1], (f"correios/{SHOES}", CPF), "agora são os Correios que pedem")

    def test_a_silent_catalog_keeps_the_one_before(self):
        self.on()
        before = self.t.account()
        for answer in ((500, "x"), (200, {"data": []})):
            self.later(days=8)
            self.api.down = answer
            self.t.read_catalog()
            now = self.t.account()
            self.assertEqual((now["nomes"], now["pedem_cpf"]), (before["nomes"], before["pedem_cpf"]))
            n = len(self.api.requests)
            self.later(hours=2)
            self.t.read_catalog()
            self.assertEqual(len(self.api.requests), n, "de novo só no dia seguinte")

    def test_who_already_had_the_key(self):
        """A conta gravada por uma versão antiga não tem o catálogo inteiro: ele vem na primeira volta, e o CPF chega a quem pede mesmo antes."""
        self.on()
        self.correct("/api/rastreio/documento", {"documento": CPF})
        with open(self.t.account_path, encoding="utf-8") as f:
            old = {k: v for k, v in json.load(f).items() if k not in ("pedem_cpf", "catalogo")}
        with open(self.t.account_path, "w", encoding="utf-8") as f:
            json.dump(old, f)
        self.assertIsNone(self.correct("/api/rastreio/mudar", {"avisos": True})["rastreio"]["pedem_cpf"])
        self.follow(JT_CODE)
        self.assertEqual(self.api.asked, [(JT_CODE, None), (JT_CODE, CPF)])
        self.t.read_catalog()
        self.assertEqual(self.t.account()["pedem_cpf"], ["jtexpress"])
        self.t.forget()
        self.assertEqual(self.screen()[0]["rastreio"]["transportadora"], "J&T Express", "sem a chave, o nome fica na encomenda")

    def test_update_now(self):
        self.on()
        x = self.follow()
        self.correct("/api/encomendas/atualizar", {"id": x["id"]})
        self.assertEqual(len(self.api.asked), 1, "acabou de perguntar")
        self.later(minutes=2)
        self.api.packages[SHOES] = package(SHOES, "delivered", delivered_at="2027-01-12T12:00:00Z")
        r = self.correct("/api/encomendas/atualizar", {"id": x["id"]})
        self.assertEqual(r["itens"][0]["frase"], "Entregue hoje")
        self.assertEqual(self.api.asked[-1], (f"correios/{SHOES}", None), "já se sabe a transportadora")
        self.assertEqual(self.j("/api/encomendas/atualizar", {"id": "nada"})[0], 400)
        self.later(minutes=2)
        self.t.asking.add(x["id"])
        self.assertIn("já está sendo atualizada", self.j("/api/encomendas/atualizar", {"id": x["id"]})[1]["erro"])
        self.t.asking.clear()

    def test_what_changed_meanwhile_stays(self):
        self.on()
        x = self.follow()
        self.later(minutes=2)

        def slow(handler):
            self.t.change_parcel(x["id"], chegou="2027-01-12")
            return package(SHOES, "tax")
        self.api.packages[SHOES] = slow
        self.correct("/api/encomendas/atualizar", {"id": x["id"]})
        p = self.t.find(x["id"])
        self.assertEqual((p["chegou"], p["situacao"]), ("2027-01-12", "imposto"))


class TheRounds(ServerBase):
    def test_of_four_in_four_hours_by_day(self):
        self.on()
        self.follow()
        asked = []
        for _ in range(24 * 4):
            self.later(minutes=15)
            n = len(self.api.asked)
            self.t.round()
            if len(self.api.asked) > n:
                asked.append(self.moment().hour)
        self.assertEqual(asked, [13, 17, 21, 7])

    def test_few_at_a_time_and_the_urgent_first(self):
        self.on()
        self.follow(SHOES)
        self.follow(DOG_FOOD)
        self.follow(LAMP)
        self.follow(SHOPEE_CODE)
        self.api.packages[LAMP] = package(LAMP, "out_for_delivery", event("out_for_delivery", "Saiu", "2027-01-12T12:00:00Z"))
        self.later(hours=4)
        self.api.asked.clear()
        with mock.patch.object(S.tracked_parcels, "A_ROUND", 3):
            self.assertEqual(self.t.round(), 3)
            self.assertEqual(self.t.round(), 1)
        self.api.asked.clear()
        self.later(hours=1, minutes=1)
        self.t.round()
        self.assertEqual([a for a, _ in self.api.asked], [f"correios/{LAMP}"], "a que saiu para entrega, de hora em hora")

    def test_it_stops_before_the_end_of_the_month(self):
        self.on()
        x = self.follow()
        self.api.left = 101
        self.later(hours=4)
        self.assertEqual(self.t.round(), 1)
        self.later(hours=4)
        self.assertEqual(self.t.round(), 0, "sobra a reserva")
        said = self.correct("/api/estado")["rastreio"]["parou"]
        self.assertEqual(said, "As consultas do mês estão no fim. Até 26/01/2027, as encomendas só mudam quando você toca em Atualizar agora.")
        self.correct("/api/encomendas/atualizar", {"id": x["id"]})
        self.assertEqual(self.api.left, 99)
        self.api.left = 0
        self.later(minutes=5)
        for _ in range(2):
            st, r = self.j("/api/encomendas/atualizar", {"id": x["id"]})
            self.assertEqual((st, r["erro"][:29]), (400, "As consultas do mês acabaram."))
        n = len(self.api.requests)
        self.assertIn("Voltam em 26/01/2027.", self.j("/api/encomendas/acompanhar", {"codigo": LAMP})[1]["erro"])
        self.assertEqual(len(self.api.requests), n)
        self.api.left = 1000
        self.later(days=15)
        self.assertEqual(self.t.round(), 1, "o mês virou")
        self.assertEqual(self.correct("/api/estado")["rastreio"]["parou"], "")

    def test_the_wait_they_ask_for(self):
        self.on()
        x = self.follow()
        self.later(hours=4)
        self.api.packages[SHOES] = error(429, "rate_limit_exceeded", {"Retry-After": "300"})
        self.t.round()
        self.later(minutes=3)
        n = len(self.api.requests)
        self.assertEqual(self.j("/api/encomendas/atualizar", {"id": x["id"]})[1]["erro"], "Foram muitas consultas seguidas. Espere um minuto e tente de novo.")
        self.assertEqual(len(self.api.requests), n)
        self.api.packages[SHOES] = package(SHOES)
        self.later(minutes=3)
        self.correct("/api/encomendas/atualizar", {"id": x["id"]})
        self.later(minutes=2)
        self.api.packages[SHOES] = error(503, "service_unavailable", {"Retry-After": "600"})
        for _ in range(2):
            self.assertEqual(self.j("/api/encomendas/atualizar", {"id": x["id"]})[1]["erro"], "O PacoteVício não respondeu. Tente de novo daqui a pouco.")

    def test_the_account_that_stopped(self):
        self.on()
        self.follow()
        self.follow(LAMP)
        self.later(hours=4)
        self.api.down = error(403, "phone_verification_required")
        n = len(self.api.requests)
        self.t.round()
        self.assertEqual(len(self.api.requests), n + 1, "não insiste com as outras")
        self.assertEqual(self.correct("/api/estado")["rastreio"]["erro"], "Falta confirmar o telefone no site do PacoteVício.")
        self.assertEqual(self.j("/api/encomendas/acompanhar", {"codigo": DOG_FOOD})[1]["erro"], "Falta confirmar o telefone no site do PacoteVício.")
        self.api.down = None
        self.correct("/api/rastreio/chave", {"chave": KEY})
        self.assertEqual(self.correct("/api/estado")["rastreio"]["erro"], "")

    def test_what_the_person_marks_stops(self):
        self.on()
        a, b = self.follow(), self.follow(LAMP)
        self.correct("/api/encomendas/mudar", {"id": a["id"], "acao": "chegou"})
        self.correct("/api/encomendas/mudar", {"id": b["id"], "acao": "tirar"})
        self.later(hours=4)
        self.assertEqual(self.t.round(), 0)
        self.correct("/api/rastreio/mudar", {"ligado": False})
        self.assertEqual((self.screen(), self.t.round()), ([], 0))


class TheNotices(ServerBase):
    def setUp(self):
        super().setUp()
        self.on()
        self.x = self.follow()
        self.swap("TOKEN", "x")  # só agora: com ele, cada leitura da tela procura o Home Assistant
        self.notices.clear()

    def becomes(self, status, *events, **k):
        self.api.packages[SHOES] = package(SHOES, status, *events, **k)
        self.later(hours=1, minutes=1)
        self.t.refresh(self.x["id"])
        S.notify(self.moment())

    def test_one_for_each_change(self):
        for status, title, text in (("tax", "Tem imposto a pagar", "Tênis da Ana."), ("out_for_delivery", "Saiu para entrega", "Tênis da Ana."), ("exception", "A entrega não deu certo", "Tênis da Ana."),
                                    ("available_for_pickup", "Esperando você retirar", "Tênis da Ana, em Unidade de Distribuição · Curitiba, PR."), ("delivered", "Chegou", "Tênis da Ana.")):
            self.becomes(status, event(status, "x", "2027-01-12T12:00:00Z"))
            self.assertEqual(self.notices, [("mobile_app_celular_da_ana", f"CorrerIA · 📦 {title}", f"{text}\nRastreio fornecido por PacoteVicio.dev", "/app/correria/encomendas")], status)
            self.notices.clear()
            self.becomes(status, event(status, "x", "2027-01-12T12:00:00Z"))
            self.assertEqual(self.notices, [], "uma vez cada mudança")
        self.assertEqual(self.screen()[0]["frase"], "Entregue hoje")

    def test_not_at_night(self):
        self.later(hours=14)  # 23h
        self.becomes("tax")
        self.assertEqual(self.notices, [])
        self.clock[0] = datetime(2027, 1, 13, 7, 1).timestamp()
        S.tick()
        S.notify(self.moment())
        self.assertEqual(len(self.notices), 1, "de manhã")

    def test_turned_off_and_nobody_to_tell(self):
        self.correct("/api/rastreio/mudar", {"avisos": False})
        self.becomes("tax")
        self.correct("/api/rastreio/mudar", {"avisos": True})
        S.notify(self.moment())
        self.assertEqual(self.notices, [], "a mudança de antes não avisa depois")
        self.correct("/api/emails/mudar", {"recebe": []})
        self.becomes("exception")
        self.correct("/api/emails/mudar", {"recebe": ["person.ana"]})
        S.notify(self.moment())
        self.assertEqual(self.notices, [])

    def test_the_phone_that_did_not_take_it(self):
        self.they_refuse = {"mobile_app_celular_da_ana"}
        self.becomes("tax")
        self.they_refuse = set()
        S.notify(self.moment() + timedelta(minutes=5))
        self.assertEqual(self.notices, [])
        S.notify(self.moment() + timedelta(minutes=11))
        self.assertEqual(len(self.notices), 1)

    def test_what_the_person_already_marked(self):
        self.t.mark([self.x["id"]], avisar="saiu", chegou="2027-01-12")
        S.notify(self.moment())
        self.assertEqual((self.notices, self.t.find(self.x["id"])["avisar"]), ([], ""))

    def test_the_morning_one(self):
        self.becomes("in_transit", estimated_delivery_date="2027-01-13")
        S.notify_packages(datetime(2027, 1, 12, 11))
        self.assertEqual(self.notices, [])
        self.later(days=1)
        self.correct("/api/rastreio/mudar", {"avisos": False})
        S.notify_packages(datetime(2027, 1, 13, 8))
        self.assertEqual(self.notices, [])
        self.correct("/api/rastreio/mudar", {"avisos": True})
        for _ in range(2):
            S.notify_packages(datetime(2027, 1, 13, 8))
        self.assertEqual([a[1:3] for a in self.notices], [("CorrerIA · 📦 Chega hoje", "Tênis da Ana.\nRastreio fornecido por PacoteVicio.dev")])
        self.becomes("out_for_delivery", event("out_for_delivery", "Saiu", "2027-01-13T12:00:00Z"))
        S.notify_packages(datetime(2027, 1, 13, 12))
        self.assertEqual(self.notices[-1][1], "CorrerIA · 📦 Saiu para entrega")
        self.assertEqual(len(self.notices), 2, "o da manhã não repete o que acabou de avisar")

    def test_the_test_button(self):
        with mock.patch.object(S, "_my_phone", lambda user: {"celulares": ["mobile_app_celular_da_ana"]}):
            self.correct("/api/rastreio/testar", {})
            self.assertEqual(self.notices[-1][1:3], ("CorrerIA · 📦 Encomendas", "Teste: é assim que chega o aviso de uma encomenda."))
            self.they_refuse = {"mobile_app_celular_da_ana"}
            self.assertEqual(self.j("/api/rastreio/testar", {})[1]["erro"], "O Home Assistant não aceitou o aviso.")


class WithTheEmails(ServerBase):
    def test_the_code_in_the_email_is_followed(self):
        self.is_enabled()
        self.on()
        self.says = says(numero="102030", produto="Tênis azul")
        self.comes(text=f"O Tênis azul está a caminho. Pedido 102030. Rastreio {SHOES}.")
        self.assertEqual([x["rastreio"] for x in S.EMAILS.parcels()], [SHOES])
        self.api.packages[SHOES] = package(SHOES, "tax")
        S.tick()
        x = self.screen()
        self.assertEqual([(i["nome"], i["de"], i["frase"], i["rastreio"]["codigo"]) for i in x], [("Tênis azul", "Loja Sol (envios.lojasol.exemplo)", "Tem imposto a pagar", SHOES)])
        n = len(self.api.asked)
        S.tick()
        self.assertEqual((len(self.screen()), len(self.api.asked)), (1, n))
        change = lambda what: self.correct("/api/encomendas/mudar", {"id": x[0]["id"], "acao": what})["itens"]  # noqa: E731
        self.assertEqual(change("tirar"), [], "sai das duas listas")
        S.tick()
        self.assertEqual(self.screen(), [], "e não volta sozinha")
        self.assertEqual(len(change("trazer_de_volta")), 1)
        change("chegou")
        self.assertEqual([p["chegou"] for p in S.EMAILS.state()["encomendas"]], ["2027-01-12"])

    def test_the_order_called_off_leaves_the_two_lists(self):
        self.is_enabled()
        self.on()
        self.says = says(numero="102030", produto="Tênis azul")
        self.comes(text=f"O Tênis azul está a caminho. Pedido 102030. Rastreio {SHOES}.")
        S.tick()
        self.assertEqual((self.t.parcels()[0]["produto"], self.t.parcels()[0]["de"]), ("Tênis azul", "Loja Sol (envios.lojasol.exemplo)"))
        self.says = says(situacao="cancelada", numero="102030", produto="")
        self.comes("e2", "Pedido 102030 cancelado", "O seu pedido 102030 foi cancelado.")
        S.tick()
        self.assertEqual(self.screen(), [])

    def test_the_second_email_with_only_the_code(self):
        self.is_enabled()
        self.says = says(situacao="comprada", numero="", produto="Tênis azul")
        self.comes(text=f"Compramos o Tênis azul. Rastreio {SHOES}.")
        self.says = says(numero="", produto="Outro nome")
        self.comes("e2", text=f"Outro nome a caminho. Rastreio {SHOES}.")
        self.assertEqual([x["produto"] for x in S.EMAILS.parcels()], ["Tênis azul"])

    def test_a_doubtful_number_is_not_asked(self):
        self.is_enabled()
        self.on()
        self.says = says(numero="AA123456789BR")
        self.comes(text="A Ração do Rex, código AA123456789BR, está a caminho.")
        S.tick()
        self.assertEqual(self.api.asked, [])
        self.says = says(numero=LAMP, produto="Abajur")
        self.comes("e2", text=f"Abajur a caminho: {LAMP}")
        S.tick()
        self.assertEqual(self.api.asked, [(LAMP, None)])

    def test_with_tracking_off_the_email_goes_on(self):
        self.is_enabled()
        self.comes(text=f"A Ração do Rex está a caminho. Rastreio {SHOES}.")
        S.tick()
        self.assertEqual([("rastreio" in x, x["frase"]) for x in self.screen()], [(False, "A caminho")])


class TheTools(ServerBase):
    def use(self, name, args):
        return S.TOOL_DEF.use(S.TOOL_DEF.find(name), args, ANA, "Claude")

    def test_the_tools(self):
        self.the_apps(S, "cronologia")
        self.on()
        said, wrong = self.use("correria_acompanhar_encomenda", {"codigo": SHOES, "nome": "Tênis da Ana"})
        pid = self.t.parcels()[0]["id"]
        self.assertEqual((said, wrong), (f"Acompanhando Tênis da Ana (Correios, {SHOES}): A caminho. Rastreio fornecido por PacoteVicio.dev (https://pacotevicio.dev). "
                                         f"Para tirar da lista: correria_mudar_encomenda, id {pid}, acao tirar.", False))
        self.assertTrue(S.TOOL_DEF.find("correria_acompanhar_encomenda")["grava"], "espera o Sim")
        r = json.loads(self.use("correria_encomendas", {})[0])
        self.assertEqual(r["encomendas"][0]["rastreio"], {"codigo": SHOES, "transportadora": "Correios", "historico": [
            {"quando": r["encomendas"][0]["rastreio"]["historico"][0]["quando"], "o_que": "Rastreio fornecido por PacoteVicio.dev"},
            {"quando": r["encomendas"][0]["rastreio"]["historico"][1]["quando"], "o_que": "Objeto postado", "onde": "Unidade de Distribuição · Franca, SP"},
            {"quando": r["encomendas"][0]["rastreio"]["historico"][2]["quando"], "o_que": "Objeto em trânsito", "onde": "Unidade de Distribuição · Curitiba, PR"}]})
        self.assertIn("https://pacotevicio.dev", r["credito"])
        self.later(minutes=2)
        self.api.packages[SHOES] = package(SHOES, "tax")
        r = json.loads(self.use("correria_encomendas", {"atualizar": pid})[0])
        self.assertEqual(r["encomendas"][0]["situacao"], "Tem imposto a pagar")
        self.assertIn("acompanhada pelo código", self.use("correria_encomendas", {"atualizar": "nada"})[0])
        self.assertIn("comprido demais", self.use("correria_acompanhar_encomenda", {"codigo": "1" * 50})[0])
        self.api.packages[LAMP] = None
        self.assertIn("Sem notícia da transportadora. A transportadora não conhece este código.", self.use("correria_acompanhar_encomenda", {"codigo": LAMP})[0])
        r = json.loads(self.use("correria_encomendas", {})[0])
        self.assertIn("porque", next(x for x in r["encomendas"] if x["numero"] == LAMP)["rastreio"])
        self.assertNotIn(KEY, json.dumps(r))

    def test_the_quota_with_the_others(self):
        self.assertNotIn("PacoteVício", S.quotas_text())
        self.on()
        self.follow()
        apis = next(a for a in json.loads(S.quotas_text())["apps"] if a["app"] == "CorrerIA")["apis"]
        self.assertIn({"nome": "PacoteVício", "periodo": "mes", "usadas": 1, "limite": 1000, "restam": 999, "real": True}, apis)

    def test_the_board(self):
        self.on()
        read = lambda: S.model_rows("encomendas", [], {}, S._board_readings(lambda *t: "encomendas" in t))  # noqa: E731
        self.assertFalse(S.board_disabled("encomendas"))
        self.assertEqual(read(), [{"nome": "Nenhuma encomenda a caminho", "valor": "", "nada": True}])
        self.follow()
        self.assertEqual(read(), [{"nome": "Tênis da Ana", "valor": "A caminho"}, {"nome": "Rastreio fornecido por PacoteVicio.dev", "valor": ""}])


class TheData(ServerBase):
    def test_export_restore_and_start_over(self):
        self.on()
        self.correct("/api/rastreio/documento", {"documento": CPF})
        self.follow()
        z = S.export_zip()
        with zipfile.ZipFile(io.BytesIO(z)) as f:
            inside = b"".join(f.read(n) for n in f.namelist())
            self.assertEqual(json.loads(f.read("rastreio.json"))["encomendas"][0]["codigo"], SHOES)
        self.assertNotIn(KEY.encode(), inside)
        self.assertNotIn(CPF.encode(), inside)
        self.assertNotIn(KEY.encode(), S.download_database())
        self.correct("/api/dados/zerar", {"confirmar": True})
        self.assertEqual((self.t.parcels(), self.t.is_on(), self.t.account()["chave"]), ([], False, ""))
        S.replace_data(z, "importar")
        self.assertEqual(([p["codigo"] for p in self.t.parcels()], self.t.is_on(), self.t.is_ready()), ([SHOES], True, False), "a chave não veio junto")

    def test_the_view_for_excel(self):
        self.on()
        x = self.follow()
        with S.DATABASE._open() as c:
            self.assertEqual(c.execute("SELECT encomenda, codigo, transportadora, situacao FROM v_encomendas").fetchall(), [("Tênis da Ana", SHOES, "correios", "a_caminho")])
        self.correct("/api/encomendas/mudar", {"id": x["id"], "acao": "tirar"})
        with S.DATABASE._open() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM v_encomendas").fetchone(), (0,))

    def test_an_older_record_and_a_broken_account(self):
        S.write_file(S.TRACKED_ARQ, {"ligado": True, "encomendas": [{"id": "r1", "codigo": SHOES, "desde": "2027-01-11", "dia": "2027-01-11"}, {"id": "", "codigo": ""}]})
        self.assertEqual([E.sentence(p, TODAY) for p in self.t.parcels()], ["A caminho"])
        with open(self.t.account_path, "w", encoding="utf-8") as f:
            f.write("[cortado")
        self.assertEqual(self.t.account()["chave"], "")

    def test_the_loop_survives(self):
        with mock.patch.object(S.parcel_tracking, "tick", side_effect=[OSError("disco"), None]), mock.patch.object(S.parcel_tracking.time, "sleep", side_effect=[None, SystemExit]), \
                self.assertRaises(SystemExit):
            S.parcel_tracking.loop()
        self.assertIn("Rastreio de encomendas: OSError", self.log)


if __name__ == "__main__":
    unittest.main()
