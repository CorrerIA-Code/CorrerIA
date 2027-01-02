"""O que se pede ao GerencIA pelo CorrerIA e pela tela, e o que fica guardado do aviso do banco: qual conta é, quem se procura, a hora escrita de qualquer jeito, o prazo do
aviso. Casa inventada (Ana, Beto, Banco Sol, Mercado Sol), hoje 20/06/2026."""
import contextlib
import json
import threading
import unittest
from datetime import date, datetime, timedelta
from unittest import mock

from tests.base import import_server
S = import_server()
from ai import tools as T  # noqa: E402
from assistant import analysis, definitions_gerencia as definitions, email_bills as E  # noqa: E402
from data import bank_notices as N, store  # noqa: E402
from services import hourly_salary as H  # noqa: E402

TODAY = date(2026, 6, 20)
ToolError = definitions.ToolError


def home(**more):
    d = S.empty()
    d["bancos"] = [{"id": "b1", "nome": "Banco Sol", "contas": [{"id": "k-ana", "pessoa": "Ana", "cartao": True, "fechamento": 3, "vencimento": 10}, {"id": "k-anabela", "pessoa": "Anabela"}, {"id": "k-beto", "pessoa": "Beto"}]}]
    d["ajustes"] |= more.pop("ajustes", {})
    return {**d, **more}


class WhoItIs(unittest.TestCase):
    """O Identificar e o Procurar benefícios pedidos pelo nome."""

    def setUp(self):
        self.d, self.asked, self.on = home(), [], True
        for thing, name, new in ((store, "load", lambda: self.d), (T.usage, "is_ai_enabled", lambda d: self.on), (T.benefits, "benefits_read", lambda b: self.asked.append(b["origem"]) or self.answer),
                                 (T.benefits, "start_benefit_batch", lambda r: self.asked.append(r["origens"]) or {"lote": {"total": 2, "feitos": 1}}), (T.benefits, "_benefit_batch_lock", threading.Lock())):
            p = mock.patch.object(thing, name, new)
            p.start()
            self.addCleanup(p.stop)
        self.answer = {"beneficios": [{"nome": "Sala"}]}

    def use(self, name, **args):
        return T.use_tool({"nome": name, "argumentos": args})["texto"]

    def test_the_account_by_its_name(self):
        """O nome inteiro vale antes de um pedaço; «Ana» está em duas, e a IA pergunta qual."""
        for said, origin in (("Banco Sol · Ana", "conta:k-ana"), ("anabela", "conta:k-anabela"), ("beto", "conta:k-beto")):
            text = self.use("identificar_beneficios", conta=said)
            self.assertEqual(self.asked.pop(), origin, said)
            self.assertIn("Sala", text)
        names = r"As contas: Banco Sol · Ana, Banco Sol · Anabela, Banco Sol · Beto\."
        for said, error in (("", "Diga a conta. " + names), (None, "Diga a conta. " + names), ("davi", "Conta não encontrada: davi. " + names), ("ana", "Mais de uma conta com «ana». " + names)):
            with self.assertRaisesRegex(ValueError, error):
                self.use("identificar_beneficios", conta=said)
        self.d["bancos"] = []
        with self.assertRaisesRegex(ValueError, "As contas: nenhuma."):
            self.use("identificar_beneficios", conta="ana")
        self.assertEqual(self.asked, [])

    def test_nothing_was_found(self):
        self.answer = {"beneficios": None}
        self.assertTrue(self.use("identificar_beneficios", conta="beto"))

    def test_with_the_ai_off(self):
        self.on = False
        for name, args in (("identificar_beneficios", {"conta": "beto"}), ("procurar_beneficios", {"grupo": "cartoes"})):
            with self.assertRaisesRegex(ValueError, "A IA está desligada"):
                self.use(name, **args)

    def test_whose_benefits_to_look_for(self):
        every = [("o1", "Banco Sol"), ("o2", "Banco Sol Black"), ("o3", "Clube do Beto")]
        with mock.patch.object(T.benefits, "batch_sources", lambda d, group: every):
            self.use("procurar_beneficios", grupo="cartoes", quais=["banco sol", "beto"])
            self.use("procurar_beneficios", grupo="cartoes", quais="black")
            self.assertEqual(self.asked, [["o1", "o3"], ["o2"]])
            names = r"Os que valem: Banco Sol, Banco Sol Black, Clube do Beto\."
            for said, error in ((["davi"], "^Não achei «davi». " + names), (["ban"], "^Mais de um com «ban». " + names), ([""], "^Não achei «». ")):
                with self.assertRaisesRegex(ValueError, error):
                    self.use("procurar_beneficios", grupo="cartoes", quais=said)
        with mock.patch.object(T.benefits, "batch_sources", lambda d, group: []), self.assertRaisesRegex(ValueError, "Os que valem: nenhum."):
            self.use("procurar_beneficios", grupo="cartoes", quais=["davi"])

    def test_how_to_use_it(self):
        with mock.patch.object(T.apps, "what_is_enabled", lambda d: {}):
            self.assertTrue(self.use("como_usar", pergunta="como cadastrar um banco?"))
            for empty in ("", "  ", None):
                with self.assertRaisesRegex(ToolError, "^pergunta: "):
                    self.use("como_usar", pergunta=empty)


class Hours(unittest.TestCase):
    def test_written_any_way(self):
        self.assertEqual([H.hours_of(v) for v in ("6", "6h", "6:30", "6h30", "7h59", "0:30", "6,5", 6.5)], [6, 6, 6.5, 6.5, 7.98, 0.5, 6.5, 6.5])
        self.assertEqual([H.hours_of(v) for v in ("6:60", "6h75", "x", None, True)], [None] * 5)

    def test_one_day_or_two(self):
        self.assertEqual([H._days(n) for n in (0, 1, 2)], ["0 dias úteis", "1 dia útil", "2 dias úteis"])

    def test_the_salary_that_follows_the_hours(self):
        """Preso às horas: o deste mês e os de adiante, enquanto não recebidos."""
        d = home(ajustes={"hora_on": True, "hora_fixo": "s"})
        entry = lambda **more: {"recorrencia": "s", "tipo": "receita", "competencia": "2026-06", "pago": False, **more}  # noqa: E731
        self.assertEqual([H.stuck(d, entry(**m), TODAY) for m in ({}, {"competencia": "2026-07"}, {"competencia": "2026-05"}, {"pago": True}, {"recorrencia": "x"}, {"tipo": "despesa"})], [True, True, False, False, False, False])
        self.assertEqual([H.stuck(d, entry(competencia=f"{y}-01")) for y in (date.today().year - 1, date.today().year + 1)], [False, True], "sem dizer o dia, o de hoje")


class KeptNotices(unittest.TestCase):
    """O aviso do banco que espera a pessoa, e a forma que ela ensinou."""
    GOOD = {"id": "1", "app": "sol", "banco": "Banco Sol", "pessoa": "Ana", "quando": "2026-06-18T10:00:00", "texto": "Compra", "loja": "Mercado Sol", "valor": 0.5, "total": 0.5, "vezes": 0}
    FORM = {"id": "1", "app": "sol", "banco": "Banco Sol", "forma": "compra de R$ …", "compra": True}

    def test_what_is_read_back(self):
        self.assertTrue(N._is_text(self.GOOD))
        for bad in ({"valor": 0}, {"total": 0}, {"valor": -1}, {"vezes": "2"}, {"loja": None}, {"texto": 5}, {"quando": "ontem"}, {"valor": None}):
            self.assertFalse(N._is_text({**self.GOOD, **bad}), bad)
        self.assertTrue(N._is_form(self.FORM))
        for bad in ({"id": ""}, {"forma": ""}, {"banco": None}, {"compra": 1}, {"compra": None}):
            self.assertFalse(N._is_form({**self.FORM, **bad}), bad)
        with mock.patch.object(N.safe_files, "read_json", lambda path: {"avisos": [self.GOOD, "torto", None, 5]}):
            self.assertEqual(N._items("x", "avisos", N._is_text, None), [self.GOOD])

    def test_until_when_it_waits(self):
        """Com sete dias de prazo: o de há sete dias e um segundo sai, e sai do disco também; o mais novo vem antes."""
        now = datetime(2026, 6, 20, 12)
        at = lambda id, **ago: {**self.GOOD, "id": id, "quando": (now - timedelta(**ago)).isoformat()}  # noqa: E731
        items, saved = [at("velho", days=7, seconds=1), at("quase", days=6, hours=23), at("novo", hours=1)], []
        with mock.patch.object(N, "keep_days", lambda: 7), mock.patch.object(N, "_items", lambda path, key, valid, broken: list(items)), mock.patch.object(N, "save_pending", lambda left: saved.append([x["id"] for x in left])):
            self.assertEqual([x["id"] for x in N.pending(now)], ["novo", "quase"])
            N.drop_expired(now)
            self.assertEqual(saved, [["novo", "quase"]])
            items.pop(0)
            N.drop_expired(now)
        self.assertEqual(saved, [["novo", "quase"]], "só grava quando algum saiu")


class Month(unittest.TestCase):
    def test_the_days_in_a_line(self):
        days = [f"2026-06-{k:02d}" for k in range(1, 8)]
        self.assertEqual([analysis._day_list(days[:n]).count(" · ") for n in (1, 5, 6, 7)], [0, 4, 5, 5])
        self.assertEqual([analysis._day_list(days[:n]).split(" · ")[-1] for n in (6, 7)], ["mais 1", "mais 2"])

    def test_the_code_of_the_bill_never_goes(self):
        d = home(lancamentos=[{"id": "a", "tipo": "despesa", "descricao": "Luz", "valor": 9, "data": "2026-06-25", "pago": False, "conta": "", "categoria": ""}])
        for warns, said in ((None, "Guardado: copie nas Contas"), ("O código não traz o valor.", "O código não traz o valor.")):
            bills = {"contas": [{"id": "a", "descricao": "Luz", "valor": 9, "vencimento": "2026-06-25", "pago": False, "atrasada": False, "tipo": "conta", "codigo": "123456", **({"codigo_aviso": warns} if warns else {})}]}
            with mock.patch.object(analysis.shared_data, "list_items", lambda *a, bills=bills, **k: bills):
                text = analysis._bills_to_pay(d, {}, TODAY)
            self.assertIn(said, text)
            self.assertNotIn("123456", text)

    def test_the_day_the_month_closes(self):
        d = home(recorrencias=[{"id": "s", "tipo": "receita", "descricao": "Salário", "valor": 5000, "dia": 5, "inicio": "2026-01"}, {"id": "l", "tipo": "despesa", "descricao": "Luz", "valor": 90, "dia": 5, "inicio": "2026-01"}])
        for day in (1, 28):
            self.assertIn(f"fecha no dia {day}.", analysis._month_close(d, {"modo": "dia", "dia": day}, TODAY))
        for day in (0, 29):
            with self.assertRaises(ToolError):
                analysis._month_close(d, {"modo": "dia", "dia": day}, TODAY)
        self.assertEqual(analysis._month_close(d, {"modo": "ultimo"}, TODAY), "O mês do caixa fecha no último dia. O mês de agora (junho) vai de 01/06/2026 a 30/06/2026.")
        analysis._month_close(d, {"modo": "salario", "recebimento": "salário"}, TODAY)
        self.assertEqual(d["ajustes"]["mes_fixo"], "s")
        with self.assertRaisesRegex(ToolError, "Luz é um gasto"):
            analysis._month_close(d, {"modo": "salario", "recebimento": "luz"}, TODAY)


class BillRows(unittest.TestCase):
    def test_the_sensors_that_bring_the_purchases(self):
        """Quais trazem, quais podem trazer, ligar um pelo nome ou pelo número, e de quem ele é."""
        house = [{"ent": "sensor.a", "nome": "Celular da Ana", "pessoa": "Ana"}, {"ent": "sensor.b", "nome": "Celular do Beto", "pessoa": ""}, {"ent": "sensor.c", "nome": "Tablet", "pessoa": ""}]
        d = home(ajustes={"compras_sensores": {"sensor.b": "Beto"}})
        use = lambda **a: E._bank_notice_sensors(d, a, TODAY)  # noqa: E731
        with mock.patch.object(E.card_purchases, "notice_sensors_of_house", lambda: found[0]), mock.patch.object(E.card_purchases, "chosen_sensors", lambda d: d["ajustes"]["compras_sensores"]), \
                mock.patch.object(E.notice_sensors, "clean_choices", lambda c: dict(c)):
            found = [house]
            self.assertIn("Trazem as compras: Celular do Beto (sensor.b), de Beto. Outros que podem trazer: Celular da Ana (sensor.a), de Ana; Tablet (sensor.c)", use())
            self.assertIn("Celular da Ana: traz ", use(sensor="celular da ana", de_quem="Davi"))
            self.assertEqual(d["ajustes"]["compras_sensores"], {"sensor.b": "Beto", "sensor.a": "Davi"})
            use(sensor="SENSOR.A")
            use(sensor="tablet")
            self.assertEqual(d["ajustes"]["compras_sensores"], {"sensor.b": "Beto", "sensor.a": "Davi", "sensor.c": ""}, "sem dizer de quem, o que já estava")
            self.assertIn("não traz mais", use(sensor="sensor.b", usar=False))
            self.assertNotIn("sensor.b", d["ajustes"]["compras_sensores"])
            for args in ({"sensor": "sensor.b", "usar": False}, {"sensor": "celular da aurora"}):
                with self.assertRaises(ToolError):
                    use(**args)
            found[0] = None
            d["ajustes"]["compras_sensores"] = {}
            self.assertTrue(use().startswith("Nenhum sensor traz as compras"))

    def test_the_number_of_the_bank(self):
        """O mesmo número do banco: é a mesma, com o mesmo valor ou até cinco dias depois."""
        it = {"tipo": "despesa", "valor": 50, "data": "2026-06-10", "id_banco": "n1", "parcela_atual": 0, "parcelas_total": 0, "descricao": "Mercado Sol"}
        here = lambda value, day: E.looks_entered([{"tipo": "despesa", "valor": value, "data": day, "id_banco": "n1", "descricao": "Outra"}], it, TODAY)  # noqa: E731
        self.assertEqual([bool(here(50, "2026-07-30")), bool(here(50.5, "2026-06-15")), bool(here(50.5, "2026-06-16")), bool(here(50.02, "2026-06-16"))], [True, True, False, False])

    def test_the_words_for_one(self):
        bill = lambda n: {"id": "e", "de": "Banco Sol", "estado": "conferir", "resultado": {"lancamentos": [], "investimentos": [{}] * n}}  # noqa: E731
        said = [E.email_statements_text(home(), [bill(n)], {}, TODAY, n) for n in (1, 2)]
        self.assertEqual([("1 investimento (" in t, "2 investimentos (" in t, "1 aviso do banco" in t, "2 avisos do banco" in t) for t in said], [(True, False, True, False), (False, True, False, True)])

    def test_the_fixed_bill_of_the_sender_on_the_card(self):
        """Do fixo, o cartão vale só se a conta dele tem um; e, ao lançar noutra conta, a compra no cartão sai dele se ela não tem."""
        line = {"descricao": "Conta", "valor": 90, "data": "2026-06-10", "tipo": "despesa", "categoria": "c-x"}
        for account, card, want in (("k-ana", True, True), ("k-beto", True, False), ("k-ana", False, False)):
            d = home(recorrencias=[{"id": "r", "tipo": "despesa", "descricao": "Luz", "valor": 90, "dia": 10, "inicio": "2026-01", "conta": account, "cartao": card}])
            self.assertEqual(E.email_rows(d, {"lancamentos": [line]}, "r", TODAY)[0]["no_cartao"], want, (account, card))
        buy = dict(line, cartao=True, banco="Banco Sol", pessoa="Ana")
        for account, row, want in (("k-beto", buy, False), ("k-ana", buy, True), ("k-ana", line, False)):
            d = home()
            E.post_email(d, {"id": "e", "de": "x", "estado": "conferir", "resultado": {"lancamentos": [row]}}, {"conta": account}, "", TODAY)
            self.assertEqual(d["lancamentos"][0]["cartao"], want, (account, row))

    def test_the_month_already_posted_keeps_what_the_bill_does_not_say(self):
        for paid, day in ((True, "2026-06-05"), (False, "2026-06-10")):
            d = home(recorrencias=[{"id": "r", "tipo": "despesa", "descricao": "Luz", "valor": 80, "dia": 10, "inicio": "2026-01", "categoria": "c-moradia"}],
                     lancamentos=[{"id": "m", "tipo": "despesa", "descricao": "Luz", "valor": 80, "data": "2026-06-05", "pago": paid, "conta": "k-beto", "categoria": "c-mercado", "recorrencia": "r", "competencia": "2026-06"}])
            d["bancos"].append({"id": "b2", "nome": "Banco Lua", "contas": [{"id": "k-lua", "pessoa": "Ana"}]})
            E.post_email(d, {"id": "e", "de": "x", "estado": "conferir", "resultado": {"lancamentos": [{"descricao": "Conta", "valor": 90, "data": "2026-06-10", "tipo": "despesa", "categoria": "c-moradia", "banco": "Banco Mar"}]}}, {"linhas": [1]}, "r", TODAY)
            m = d["lancamentos"][0]
            self.assertEqual((m["valor"], m["conta"], m["categoria"], m["data"]), (90, "k-beto", "c-moradia", day), "a conta de antes fica quando a fatura não diz")
        d["lancamentos"][0].update(pago=False)
        E.post_email(d, {"id": "e", "de": "x", "estado": "conferir", "resultado": {"lancamentos": [{"descricao": "Conta", "valor": 95, "data": "2026-06-10", "tipo": "despesa", "categoria": "c-moradia", "banco": "Banco Lua"}]}}, {}, "r", TODAY)
        self.assertEqual(d["lancamentos"][0]["conta"], "k-lua", "e muda quando ela diz")


if __name__ == "__main__":
    unittest.main()
