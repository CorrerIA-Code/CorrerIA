"""O que o GerencIA procura sozinho: os benefícios de cada conta e as ofertas dos bancos, no limite. Casa inventada (Banco Sol, Banco Lua), hoje 20/06/2026."""
import unittest
from datetime import date, datetime, timedelta
from unittest import mock

from tests.base import import_server
S = import_server()
from services import benefits as B, investment_offers as O, promotions as M, rate_opportunities as R  # noqa: E402
import settings  # noqa: E402

NOW = datetime(2026, 6, 20, 9, 30)


class Benefits(unittest.TestCase):
    def test_what_is_really_new(self):
        """O mesmo nome (sem acento nem maiúscula) e a mesma oportunidade, na mesma conta ou já esperando a pessoa, não contam de novo."""
        d = {"beneficios": ["torto", {"nome": "Sala VIP", "origem": "conta:a"}, {"nome": "Seguro", "origem": "conta:b"}, {"nome": "Sem conta"}],
             "metas": ["torta", {"tipo": "gasto", "valor": 100, "origem": "conta:a"}, {"tipo": "gasto", "valor": 200, "origem": "conta:b"}, {"tipo": "gasto", "valor": 300}]}
        found = {"beneficios": ["torto", {"nome": "sala vip"}, {"nome": "Seguro"}, {"nome": "Seguro"}, {"nome": ""}, {"nome": "Cashback"}],
                 "oportunidades": ["torta", {"tipo": "gasto", "valor": 100, "ganha": "Anuidade"}, {"tipo": "gasto", "valor": 200, "ganha": "Pontos"}, {"tipo": "investido", "valor": 5}]}
        self.assertEqual(B.ben_new(d, "conta:a", found), ["Seguro", "Cashback", "Pontos", "investido"])
        before = {"beneficios": ["torto", {"nome": "CASHBACK"}, {"nome": None}], "oportunidades": ["torta", {"tipo": "gasto", "valor": 200}]}
        self.assertEqual(B.ben_new(d, "conta:a", found, before), ["Seguro", "investido"])
        self.assertEqual(B.ben_new({}, "conta:a", found, {})[:2], ["sala vip", "Seguro"])
        self.assertEqual(B.ben_new(d, "conta:a", {}), [])
        self.assertEqual(B.ben_new(d, "", {"beneficios": [{"nome": "Sem conta"}, {"nome": "Seguro"}], "oportunidades": [{"tipo": "gasto", "valor": 300}]}), ["Seguro"], "o que não tem conta é de ninguém")

    def run_batch(self, auto, new):
        with mock.patch.object(B, "benefits_read", lambda b: {"beneficios": [{"nome": "Sala"}]}), mock.patch.object(B, "ben_new", lambda *a, **k: new), mock.patch.object(B.store, "load", S.empty), mock.patch.object(settings, "log"), \
                mock.patch.object(B, "read_finds", dict), mock.patch.object(B, "_change_finds", lambda change: None), mock.patch.object(B, "ben_auto_end", lambda new: 0), mock.patch.object(B.usage, "is_ai_enabled", lambda d=None: True), mock.patch.dict(B.BENEFIT_BATCH, {"andando": True, "feitos": 0, "total": 1, "achou": 0, "iguais": 0, "erros": 0, "nada": 0}):
            B._run_benefit_batch([("conta:a", "Banco Sol")], auto)
            return B.BENEFIT_BATCH["iguais"], B.BENEFIT_BATCH["achou"]

    def test_alone_it_does_not_repeat(self):
        """A busca sozinha que só achou o já cadastrado não pede a conferência; a que a pessoa pediu, sim."""
        self.assertEqual([self.run_batch(auto, new) for auto, new in ((True, []), (True, ["Sala"]), (False, []))], [(1, 0), (0, 1), (0, 1)])

    def turn(self, now=NOW, day="2026-06-13", ai=True, cards=(("conta:a", "Banco Sol"),), others=(("fixo:b", "Clube"),), **settings_):
        started = []
        d = {"ajustes": {"ben_auto": True, "ben_hora": "09:30", "ben_dias": 7, **settings_}}
        with mock.patch.object(B.usage, "is_ai_enabled", lambda d: ai), mock.patch.object(B, "ben_auto_read", lambda: {"dia": day}), mock.patch.object(B, "batch_sources", lambda d, g: list(cards) if g == "cartoes" else list(others)), \
                mock.patch.object(B.threading, "Thread", lambda target=None, args=(), **k: started.append(args[0]) or mock.Mock()), mock.patch.dict(B.BENEFIT_BATCH, clear=True), mock.patch.object(B.safe_files, "write", lambda *a, **k: None), mock.patch.object(settings, "log"):
            return bool(B.ben_auto_turn(d, now)), started

    def test_when_it_looks_alone(self):
        """Às 9h30, a cada sete dias, com a IA ligada: os cartões e o resto."""
        self.assertEqual(self.turn(), (True, [[("conta:a", "Banco Sol"), ("fixo:b", "Clube")]]))
        self.assertTrue(self.turn(day=None)[0], "nunca procurou: hoje")
        for no in ({"now": NOW - timedelta(minutes=1)}, {"day": "2026-06-14"}, {"ai": False}, {"ben_auto": False}, {"cards": (), "others": ()}):
            self.assertEqual(self.turn(**no), (False, []), no)
        midnight = self.turn(now=None, ben_hora="00:00")
        self.assertTrue(midnight[0], "sem dizer a hora, a de agora")


class Offers(unittest.TestCase):
    def test_once_a_day_or_after_an_hour(self):
        """O que deu certo vale o dia; o que falhou, uma hora."""
        ago = lambda s: (datetime.now() - timedelta(seconds=s)).isoformat()  # noqa: E731
        page = lambda status, em: O._stale_page({"status": status, "em": em}, False)  # noqa: E731
        search = lambda status, em: O._stale_search({"status": status, "em": em, "bancos": ["Banco Sol"]}, ["Banco Sol"], False)  # noqa: E731
        for stale in (page, search):
            self.assertEqual([stale("erro_ia", ago(s)) for s in (3500, 3700)], [False, True])
            self.assertEqual([stale("ok", em) for em in (date.today().isoformat() + "T00:00:01", (date.today() - timedelta(days=1)).isoformat() + "T23:59:00")], [False, True])

    def parts(self, *status):
        calls = iter(status)
        with mock.patch.object(R, "BANKS_PER_SEARCH", 2), mock.patch.object(O, "_search_some", lambda d, banks, stale: {"status": next(calls), "bancos": banks, "ofertas": [{"banco": b} for b in banks]}):
            return O.search_offers({}, ["a", "b", "c", "d", "e"][:2 * len(status) - 1] if status != ("vazio",) else [], None)

    def test_the_banks_in_parts(self):
        """De dois em dois: juntas as ofertas de todos, com a situação da que deu certo; sem banco nenhum, a resposta da busca vazia."""
        r = self.parts("erro_ia", "ok", "erro_ia")
        self.assertEqual((r["status"], r["bancos"], [o["banco"] for o in r["ofertas"]]), ("ok", ["a", "b", "c", "d", "e"], ["a", "b", "c", "d", "e"]))
        self.assertEqual(self.parts("erro_ia", "sem_ofertas")["status"], "erro_ia")
        self.assertEqual(self.parts("vazio")["status"], "vazio")

    def test_the_ai_that_says_nothing(self):
        """A resposta vazia da IA é um erro dito, e não uma falha do programa."""
        for answer in (None, {}, {"service_response": None}, {"service_response": {}}):
            with mock.patch.object(settings, "IA_MOCK", False), mock.patch.object(O.savings_tips, "is_ai_available", lambda d: True), mock.patch.object(O.requests, "ai_entity", lambda *a: ""), mock.patch.object(O.requests, "ai_call", lambda *a, answer=answer, **k: answer), \
                    mock.patch.object(O, "_open_url", lambda *a, **k: Page("<p>CDB rende 110% do CDI no Banco Sol</p>" * 9)), mock.patch.object(R, "rate_excerpts", lambda *a, **k: ["CDB 110% do CDI"]), mock.patch.object(settings, "log") as log:
                r = O.fetch_offers_page("https://sol.exemplo.com", S.empty())
            self.assertEqual(r["status"], "erro_ia")
            self.assertTrue(any("não devolveu resposta" in str(c) for c in log.call_args_list), log.call_args_list)

    def test_the_open_data(self):
        """Sem a data do vencimento ou a do dia, a linha não entra."""
        head = b"Tipo Titulo;Data Vencimento;Data Base;Taxa Compra Manha;Taxa Venda Manha;PU Compra Manha"
        line = lambda due, base, rate=b"6,10": b"Tesouro IPCA+;%s;%s;%s;6,2;3000" % (due, base, rate)  # noqa: E731
        read = lambda *lines: [t.get("vencimento") for t in next(x for x in R.read_transparent([head, *lines]) if isinstance(x, list))]  # noqa: E731
        self.assertEqual(read(line(b"15/05/2035", b"19/06/2026"), line(b"", b"19/06/2026"), line(b"15/05/2045", b""), line(b"15/05/2045", b"18/06/2026"), line(b"15/05/2055", b"19/06/2026", b"0")), ["2035-05-15"])

    def test_the_page_goes_to_its_bank(self):
        """A página posta à mão vai para o banco que está no endereço dela, com três letras ou mais."""
        d = {"bancos": ["torto", {"nome": "Banco Ot"}, {"nome": "Banco Lua"}, {"nome": "Banco Sol"}], "ajustes": {}}
        R.migrate_pages(d, ["https://www.sol.exemplo.com/ofertas", "https://ot.exemplo.com/x"])
        self.assertEqual([b.get("ofertas") for b in d["bancos"][1:]], [None, None, "https://www.sol.exemplo.com/ofertas"])
        with mock.patch.object(R, "ready_page", lambda name: {"Banco Sol": "https://sol.exemplo.com/a"}.get(name, "")):
            self.assertEqual([R._same_ready({"nome": n}, u) for n, u in (("Banco Sol", "https://sol.exemplo.com/b"), ("Banco Sol", "https://lua.exemplo.com"), ("Banco Lua", ""), ("Banco Lua", "https://lua.exemplo.com"))], [True, False, False, False])

    def test_how_many_of_each_bank(self):
        cache = {"busca": {"status": "ok", "bancos": ["Banco Sol", "Banco Lua"], "ofertas": [{"banco": "Banco Sol"}, {"banco": "Banco Sol"}, "torta", {"banco": "Banco Lua"}]}}
        with mock.patch.object(O, "oport_read", lambda: cache), mock.patch.object(R, "banks_for_search", lambda d, pages: ["Banco Sol", "Banco Lua"]), mock.patch.object(R, "pages_of_banks", lambda d: ([], [])), \
                mock.patch.object(O.usage, "is_ai_enabled", lambda d: True), mock.patch.object(O.savings_tips, "is_ai_available", lambda d: True):
            search = O.oport_state({**S.empty()}, fire=False)["busca"]
        self.assertEqual((search["status"], search["bancos"]), ("ok", [{"banco": "Banco Sol", "ofertas": 2}, {"banco": "Banco Lua", "ofertas": 1}]))

    def test_the_partners_only_when_it_is_time(self):
        """As promoções de parceiros são lidas quando a casa tem uma assinatura conhecida e já passou o tempo delas."""
        for services, old, reads in (([{"id": "s", "nome": "Filmes"}], True, 1), ([{"id": "s", "nome": "Filmes"}], False, 0), ([], True, 0)):
            read = []
            with mock.patch.object(M, "promos_on", lambda d: True), mock.patch.object(M.store, "load", S.empty), mock.patch.object(M.promotion_search, "service_list", lambda *a, s=services: (s, [])), mock.patch.object(M, "promos_read", dict), \
                    mock.patch.object(M, "_old_promo", lambda *a: False), mock.patch.object(M, "_old_partners", lambda *a, old=old: old), mock.patch.object(M, "partner_promo", lambda *a: read.append(1) or {"status": "ok", "promocoes": []}), \
                    mock.patch.object(M, "promos_write", lambda c: None), mock.patch.object(settings, "log"):
                M._check_promos()
            self.assertEqual(len(read), reads, (services, old))

    def test_all_the_offers_there_are(self):
        cache = {"paginas": {"u1": {"ofertas": [{"nome": "a"}, "torta"]}, "u2": {"ofertas": None}, "u3": {"ofertas": [{"nome": "fora"}]}}, "busca": {"ofertas": [{"nome": "b", "banco": "Banco Sol"}, {"nome": "c", "banco": "Banco Lua"}]}}
        self.assertEqual([o["nome"] for o in R.every_one(cache, ["u1", "u2", "u9"], ["Banco Sol"])], ["a", "b"])
        self.assertEqual(R.every_one({}, ["u1"], ["Banco Sol"]), [])


class Page:
    """Uma página que abre, sem a rede."""

    def __init__(self, text):
        self.text, self.headers = text.encode(), mock.Mock(get_content_charset=lambda: "utf-8")

    def read(self, n=-1):
        return self.text

    def geturl(self):
        return "https://sol.exemplo.com"

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


if __name__ == "__main__":
    unittest.main()
