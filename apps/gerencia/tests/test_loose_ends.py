"""Os cantos que nenhum outro teste percorria: o número que veio de fora, o mês pedido, o extrato sem o nome do banco, o PDF que a IA não aceita, o aviso de teste e o erro
de um banco só. Casa inventada (Ana, Banco Sol), hoje 20/06/2026."""
import base64
import contextlib
import json
import os
import tempfile
import threading
import unittest
from datetime import date, datetime
from unittest import mock

from tests.base import import_server
S = import_server()
from ai import reading, requests_gerencia, whatsapp  # noqa: E402
from assistant import definitions_gerencia as definitions, fixed, registers, statement_rows, values_gerencia  # noqa: E402
from data import house, store  # noqa: E402
from integrations import bill_emails, pluggy  # noqa: E402
from services import investment_compare, promotion_search, savings_tips, work_hours  # noqa: E402
import settings  # noqa: E402

TODAY = date(2026, 6, 20)
ToolError = definitions.ToolError


class Numbers(unittest.TestCase):
    def test_a_number_from_outside(self):
        self.assertEqual([house.outside_number(v) for v in (5, 0.5, "7", "-1.5", 0)], [5, 0.5, 7, -1.5, 0])
        for bad in (True, False, None, [1], {}, "x", "nan", float("inf"), 10 ** 400):
            with self.assertRaisesRegex(ValueError, "^Valor inválido"):
                house.outside_number(bad)

    def test_the_month_asked(self):
        self.assertEqual([values_gerencia._ym_month(v, TODAY) for v in (None, "", "2026-01", "2026-12", "2026-03-15")], ["2026-06", "2026-06", "2026-01", "2026-12", "2026-03"])
        for bad in ("2026-00", "2026-13", "março", "26-03", "2026/03"):
            with self.assertRaises(ToolError, msg=bad):
                values_gerencia._ym_month(bad, TODAY)

    def test_when_the_limit_warns(self):
        for v in (1, 80, 100):
            c = {"limite": 500}
            registers._limit_warns(c, v)
            self.assertEqual(c["limite_avisa"], v)
        for c, v in (({"limite": 500}, 0), ({"limite": 500}, 101), ({"limite": 500}, True), ({"limite": 500}, "80"), ({}, 80)):
            with self.assertRaises(ToolError, msg=v):
                registers._limit_warns(c, v)

    def test_the_target_exactly(self):
        with mock.patch.object(investment_compare, "equivalent", lambda *a, **k: {"grupo": "cdi", "valor": 110.0}), \
                mock.patch.object(investment_compare, "target_of", lambda group, settings: target[0]):
            target = [110.0]
            x = {"tipo": "cdb", "indexador": "cdi_pct", "taxa": 110, "nome": "CDB"}
            got = []
            for t in (109.0, 110.0, 111.0):
                target[0] = t
                got.append(investment_compare.passes_target(x, {}, {"cdi": 10, "selic": 10, "ipca": 4}, TODAY))
        self.assertEqual(got, ["alvo", "alvo", ""])


class Statement(unittest.TestCase):
    def rows(self, name, *banks):
        d = S.empty()
        d["bancos"] = [{"id": str(k), "nome": n, "contas": []} for k, n in enumerate(banks)]
        raw = "Data;Descrição;Valor\n10/06/2026;Mercado Sol;-50,00\n".encode()
        with mock.patch.object(store, "load", lambda: d):
            return [x["banco"] for x in reading.read_bank_statement({"b64": base64.b64encode(raw).decode(), "nome": name})["lancamentos"]]

    def test_the_bank_by_the_name_of_the_file(self):
        """O CSV não diz de que banco é: vale o cadastrado que aparece no nome do arquivo, com três letras ou mais."""
        self.assertEqual([self.rows("extrato-sol-junho.csv", "Banco Lua", "Banco Sol"), self.rows("extrato.csv", "Banco Lua", "Banco Sol"), self.rows("extrato-zz.csv", "Banco ZZ")], [["Banco Sol"], [""], [""]])
        with self.assertRaises(ValueError):
            reading.read_bank_statement({"b64": None})

    def test_the_same_number_of_the_bank(self):
        """O mesmo número: é ele com o mesmo valor em qualquer dia, ou com outro valor até cinco dias depois."""
        it = {"tipo": "despesa", "valor": 50, "data": "2026-06-10", "id_banco": "n1", "parcela_atual": 0, "parcelas_total": 0, "descricao": "x"}
        here = lambda value, day, **more: statement_rows._same_entry({"tipo": "despesa", "valor": value, "data": day, "id_banco": "n1", "descricao": "outra", **more}, it, 2)  # noqa: E731
        self.assertEqual([here(50, "2026-07-30"), here(50.5, "2026-06-15"), here(50.5, "2026-06-16"), here(50.02, "2026-06-16"), here(50, "2026-06-10", tipo="receita")], [True, True, False, False, False])

    def test_the_line_with_a_piece_around(self):
        """O trecho que passa de uma linha leva 120 letras de cada lado; o que não está na página volta como veio."""
        text = "a" * 200 + "\nblack\nfriday\n" + "b" * 200
        self.assertEqual(promotion_search._near("black friday", text), "a" * 119 + " black friday " + "b" * 119)
        self.assertEqual(promotion_search._near("black friday", "black\nfriday e mais"), "black friday e mais", "no começo da página")
        self.assertEqual(promotion_search._near("de graça", text), "de graça")

    def test_the_simulated_mailbox(self):
        box = [{"subject": "um"}, {"subject": "dois"}]
        with mock.patch.object(bill_emails, "_simulated_email", lambda: True), mock.patch.object(bill_emails, "SIMULATED_INBOX", box):
            self.assertEqual([(bill_emails._imap_fetch("imap-simulado", n) or {}).get("subject") for n in (0, 1, 2, 3)], [None, "um", "dois", None])
            self.assertIsNone(bill_emails._imap_fetch("outra", 1))


class Reading(unittest.TestCase):
    def test_the_payslip_in_a_pdf_the_ai_refuses(self):
        """A IA que não aceita PDF recebe de novo, só com o texto dele; a foto, e o PDF sem texto, dizem o erro."""
        asked = []

        def ai(kind, payload, n, files=(), **k):
            asked.append((len(files), payload["instructions"]))
            if files:
                raise reading.home_assistant.HaError("não aceita", "unsupported")
            return {"service_response": {"data": {"creditos": [{"descricao": "Salário", "valor": 5000}]}}}
        pdf, jpg = (base64.b64encode(b).decode() for b in (b"%PDF-1.4 x", b"\xff\xd8\xff\xe0" + b"0" * 40))
        with mock.patch.object(settings, "IA_MOCK", False), mock.patch.object(store, "load", S.empty), mock.patch.object(reading.usage, "is_ai_enabled", lambda d: True), mock.patch.object(reading.requests, "ai_entity", lambda d, kind: ""), \
                mock.patch.object(reading.requests, "ai_call", ai), mock.patch.object(reading.pdf_passwords, "open_pdf", lambda b, *a: b), mock.patch.object(settings, "log"):
            with mock.patch.object(reading.prompts, "pdf_text", lambda raw: "RECIBO DO PDF"):
                r = reading.ai_read({"modo": "holerite", "texto": "de junho", "anexo": {"b64": pdf}})
                self.assertEqual((r["holerite"]["creditos"][0]["valor"], r["entidade"]), (5000, "padrão do Home Assistant"))
                self.assertEqual([n for n, _ in asked], [1, 0])
                self.assertIn("de junho\nRECIBO DO PDF", asked[1][1])
                with self.assertRaisesRegex(ValueError, "não aceita"):
                    reading.ai_read({"modo": "holerite", "anexo": {"b64": jpg}})
            with mock.patch.object(reading.prompts, "pdf_text", lambda raw: ""), self.assertRaisesRegex(ValueError, "não aceita"):
                reading.ai_read({"modo": "holerite", "anexo": {"b64": pdf}})

    def test_an_error_with_no_words(self):
        kept = []
        with mock.patch.object(requests_gerencia, "home_memories", lambda: ""), mock.patch.object(requests_gerencia.central_ai, "is_central", lambda ent: False), mock.patch.object(requests_gerencia.home_assistant, "ha_request", side_effect=TimeoutError), \
                mock.patch.object(requests_gerencia.usage, "record_usage", lambda *a, **k: kept.append(a[-1])), self.assertRaises(TimeoutError):
            requests_gerencia._ai_ask("ler", {"instructions": "x"}, 0, 5, [])
        self.assertEqual(kept, ["TimeoutError"], "sem texto, o nome do erro")

    def test_what_did_not_fit_in_the_message(self):
        entry = [{"descricao": f"g{k}", "valor": 1} for k in range(11)]
        self.assertEqual([whatsapp._read_lines(entry[:n], []).split("\n")[-1] for n in (8, 9, 11)], ["- g7: R$ 1,00", "- e mais 1", "- e mais 3"])


class Keeping(unittest.TestCase):
    def test_a_version_of_something_else(self):
        with tempfile.TemporaryDirectory() as folder:
            for content, ok in (({"rev": 1}, True), ([1], False)):
                path = os.path.join(folder, "v.json")
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(content, f)
                with contextlib.nullcontext() if ok else self.assertRaisesRegex(ValueError, "não tem os dados do GerencIA"):
                    self.assertEqual(store._open_version(path), content)

    def test_the_hours_that_changed_the_salary(self):
        saved = []
        with mock.patch.object(work_hours.hourly_salary, "apply", lambda d, today, uid: True), mock.patch.object(store, "load", lambda: {**S.empty(), "rev": 7}), mock.patch.object(store, "save", lambda d, **k: saved.append(d["rev"])):
            work_hours.hours_on_the_spot(TODAY)
        self.assertEqual(saved, [8], "a tela aberta percebe a mudança")

    def test_only_an_expense_goes_on_the_card(self):
        for kind, want in (("despesa", True), ("receita", False)):
            d = S.empty()
            d["bancos"] = [{"id": "b", "nome": "Banco Sol", "contas": [{"id": "k", "pessoa": "Ana", "cartao": True}]}]
            d["recorrencias"] = [{"id": "r", "tipo": kind, "descricao": "Luz", "valor": 9, "dia": 10, "inicio": "2026-01", "conta": "k"}]
            fixed._edit_recurring(d, {"id": "r", "cartao": True}, TODAY)
            self.assertEqual(d["recorrencias"][0]["cartao"], want)

    def test_the_program_of_a_goal(self):
        d = S.empty()
        d["beneficios"] = [{"id": "m", "nome": "Milhas Sol", "tipo": "milhas", "saldo": 10, "saldo_em": "2026-06-01"}]
        d["metas"] = [{"id": "g", "tipo": "milhas", "milhas": "m", "valor": 100, "ganha": "Passagem"}]
        self.assertEqual([x.get("programa") for x in json.loads(registers._goals(d, TODAY))["metas"] if x["id"] == "g"], ["Milhas Sol"])

    def test_one_bank_that_fails(self):
        """O erro de um banco fica guardado com o nome dele, e o outro é lido do mesmo jeito; com dois erros, o primeiro."""
        account = lambda n: {"id": n, "on": True, "desde": "2026-06-01"}  # noqa: E731
        for failing, want in ((("a",), "Banco Sol: fora"), (("a", "b"), "Banco Sol: fora"), (("b",), "Banco Lua: fora"), ((), "")):
            b = {"itens": [{"item": n, "nome": name, "situacao": "ok", "contas": [account(n)]} for n, name in (("a", "Banco Sol"), ("b", "Banco Lua"))]}
            p = object.__new__(pluggy.Banks)
            p.lock, p.now, p.log, kept = threading.Lock(), lambda: datetime(2026, 6, 20, 9), lambda *a: None, []
            p.read, p._client, p._view, p._store = lambda b=b: b, lambda b: None, lambda cli, item, i: i, kept.append

            def account_of(cli, b, i, c, today, receive, failing=failing):
                if c["id"] in failing:
                    raise pluggy.Err("fora", "esta")
                return 2
            p._account = account_of
            self.assertEqual((p.fetch(None), kept[0]["erro"], "em" in kept[0]), (2 * (2 - len(failing)), want, not failing))

    def test_the_notice_of_the_benefits(self):
        """O de teste leva o que está para conferir, com o nome de onde veio, ou um exemplo; e diz quando não chegou."""
        found = {"a": {"nome": "Banco Sol", "beneficios": [{"nome": "Sala VIP"}, "torto", {"nome": ""}]}, "b": {"beneficios": [{"nome": "Cashback"}]}, "c": {"nome": "Banco Lua"}}
        sent = []
        with mock.patch.object(settings, "TOKEN", "t"), mock.patch.object(savings_tips.TIP_NOTICES, "people_list", lambda force: [{"user_id": "u", "celulares": ["c1"]}]), mock.patch.object(savings_tips.benefits, "read_finds", lambda: finds[0]), \
                mock.patch.object(savings_tips.TIP_NOTICES, "submit", lambda phones, text, *a, **k: sent.append(text) or arrives[0]):
            finds, arrives = [found], [True]
            self.assertEqual(savings_tips.testar_aviso("u", "beneficios"), {"enviados": 1})
            finds[0] = {}
            savings_tips.testar_aviso("u", "beneficios")
            arrives[0] = False
            with self.assertRaisesRegex(ValueError, "não chegou"):
                savings_tips.testar_aviso("u", "beneficios")
        said = json.dumps(sent[0], ensure_ascii=False)
        self.assertEqual([x in said for x in ("Banco Sol", "Sala VIP", "Sem nome", "Cashback", "Banco Lua", "None")], [True, True, True, True, False, False])
        self.assertIn("Nada novo para conferir agora", sent[1]["message"])


if __name__ == "__main__":
    unittest.main()
