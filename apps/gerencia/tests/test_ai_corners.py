"""O que a IA recebe e o que se aproveita do que ela devolve, no limite: o JSON torto, a parcela 600, a lista que passou do que cabe, o pedido certo para cada leitura e
as ferramentas que gravam. Casa inventada (Ana, Beto, Banco Sol), hoje 20/06/2026."""
import base64
import contextlib
import json
import unittest
from datetime import date
from unittest import mock

from tests.base import import_server
S = import_server()
from ai import chat as C, prompts as P, reading as R, tools as T  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402
from data import store  # noqa: E402
import settings  # noqa: E402

TODAY = date(2026, 6, 20)
JPG = base64.b64encode(b"\xff\xd8\xff\xe0" + b"0" * 40).decode()
PDF = base64.b64encode(b"%PDF-1.4 torto").decode()


def l(id, value, day="2026-06-10", /, **more):
    return {"id": id, "tipo": "despesa", "descricao": id, "valor": value, "data": day, "pago": True, "conta": "", "categoria": "", "cartao": False, **more}


def home(ls=(), recs=(), **more):
    d = S.empty()
    d["bancos"] = [{"id": "b1", "nome": "Banco Sol", "contas": [{"id": "k-ana", "pessoa": "Ana"}]}]
    d["ajustes"] |= more.pop("ajustes", {})
    return {**d, "lancamentos": list(ls), "recorrencias": list(recs), **more}


class Answer(unittest.TestCase):
    """O que a IA devolveu, limpo."""

    def test_the_json_in_the_middle_of_the_text(self):
        for text, want in (('[1] e pronto', [1]), ('x{"a": 1} fim', {"a": 1}), ('{"a": 1} fim', {"a": 1}), ('x[1]', [1]), ('x{"a": [1]} ] fim', {"a": [1]})):
            self.assertEqual(P.extract_json(text), want, text)
        with self.assertRaises(ValueError):
            P.extract_json("nada aqui")

    def test_the_installments_it_can_be(self):
        """Até 600 parcelas, e a da vez entre a primeira e a última."""
        d = home()
        got = P.ai_clean_cash({"itens": [{"tipo": "despesa", "descricao": "x", "valor": 1, "parcela_atual": a, "parcelas_total": t} for a, t in ((1, 600), (1, 601), (0, 3), (4, 3), (1, 3))]}, d)
        self.assertEqual([(i["parcela_atual"], i["parcelas_total"]) for i in got], [(1, 600), (0, 0), (0, 0), (0, 0), (1, 3)])

    def test_which_list_it_sent(self):
        d = home()
        r = P.ai_clean_auto([{"descricao": "Pão", "valor": 5, "tipo": "despesa"}, {"nome": "CDB", "valor": 100}, {"indexador": "selic", "valor": 100}, {"nome": "Ana", "descricao": "Ovo", "valor": 6, "tipo": "despesa"}], d)
        self.assertEqual(([x["descricao"] for x in r["lancamentos"]], [x["nome"] for x in r["investimentos"]]), (["Pão", "Ovo"], ["CDB", "Investimento"]))

    def test_an_investment_without_an_index_is_by_the_cdi(self):
        self.assertEqual([i["indexador"] for i in P.ai_clean([{"nome": "CDB", "valor": 1}, {"nome": "Tesouro", "valor": 1, "indexador": "selic_mais"}], home())], ["cdi_pct", "selic_mais"])

    def test_the_payslip_keeps_what_is_under_one_real(self):
        r = P.ai_clean_payslip({"creditos": [{"descricao": "Salário", "valor": 5000}, {"valor": 0.5}, {"valor": 0}], "debitos": [{"valor": 0.5}]})
        self.assertEqual(([x["valor"] for x in r["creditos"]], [x["descricao"] for x in r["debitos"]]), ([5000, 0.5], ["Desconto"]))

    def test_the_balances_of_one_person(self):
        """«Tudo dinheiro do Beto» vale para as outras linhas; a linha com número não muda o dono."""
        inv = lambda id, bank, **more: {"id": id, "nome": None if id == "i0" else id, "banco": bank, "tipo": "cdb", "valor": 10, **more}  # noqa: E731
        d = home(investimentos=[inv("i0", "b9"), inv("iana", "b1"), inv("ibeto", "b1", titular="terceiros", terceiro="Beto")])
        got = lambda text: [x.get("existente") for x in P.simulated_ai_balances(text, d)["investimentos"]]  # noqa: E731
        self.assertEqual([got("Banco Sol 100\nTudo dinheiro do Beto"), got("Banco Sol 100"), got("Banco Sol 100\nBanco Lua 5 do Beto")[:1]], [["ibeto"], ["iana"], ["iana"]])

    def test_the_text_of_a_pdf_has_to_say_something(self):
        for n, kept in ((60, False), (61, True)):
            with mock.patch.object(P.locked_pdf, "text", lambda raw, n=n: "a" * n + "  !"):
                self.assertEqual(bool(P.pdf_text(b"")), kept)

    def test_for_whom_the_balances_are(self):
        ask = lambda person: P.ia_prompt(home(), "auto", False, "x", balances=True, person=person)  # noqa: E731
        self.assertIn(' dos investimentos da própria pessoa (dono "meu")', ask("meu"))
        self.assertIn('; prefira os do dono "meu"', ask("meu"))
        self.assertIn(' dos investimentos de Beto (dono "Beto")', ask("Beto"))
        self.assertIn('; prefira os do dono "Beto"', ask("Beto"))
        self.assertNotIn("prefira os do dono", ask(None))


class Asking(unittest.TestCase):
    """O pedido de cada leitura: o uso que conta, o nome, e o que volta."""

    def setUp(self):
        for thing, name, new in ((settings, "IA_MOCK", False), (store, "load", lambda: home(ajustes={"ia": True})), (R.usage, "is_ai_enabled", lambda d: True), (R.requests, "ai_entity", lambda d, kind: "")):
            p = mock.patch.object(thing, name, new)
            p.start()
            self.addCleanup(p.stop)
        self.asked = []

    def read(self, answer, **body):
        def call(kind, payload, n, **more):
            self.asked.append((kind, payload))
            return {"service_response": {"data": answer}}
        with mock.patch.object(R.requests, "ai_call", call):
            return R.ai_read(body)

    def test_each_way_of_reading(self):
        both = {"lancamentos": [{"descricao": "Pão", "valor": 5, "tipo": "despesa"}], "investimentos": [{"nome": "CDB", "valor": 100}]}
        r = self.read(both, texto="x")
        self.assertEqual((self.asked[-1][0], len(r["lancamentos"]), len(r["investimentos"]), r["entidade"]), ("ler", 1, 1, "padrão do Home Assistant"))
        r = self.read(both, texto="x", so_invest=True)
        self.assertEqual((self.asked[-1][0], r["lancamentos"], len(r["investimentos"])), ("ler", [], 1))
        r = self.read(both, texto="x", saldos=True, so_invest=True, pessoa=" Beto ")
        self.assertEqual((self.asked[-1][0], self.asked[-1][1]["task_name"]), ("saldos", "GerencIA: atualizar investimentos"))
        self.assertIn('(dono "Beto")', self.asked[-1][1]["instructions"])
        for mode, field in (("caixa", "parcela_atual"), ("invest", "indexador")):
            r = self.read({"itens": [{"descricao": "Pão", "nome": "CDB", "valor": 5, "tipo": "despesa"}]}, texto="x", modo=mode, saldos=True, so_invest=True)
            self.assertEqual((self.asked[-1][0], field in r["itens"][0], r["entidade"]), (mode, True, "padrão do Home Assistant"))
            self.assertNotIn("atualizar", self.asked[-1][1]["task_name"])

    def test_what_was_spoken(self):
        both = {"lancamentos": [], "investimentos": []}
        for body, kind in (({"texto": "x", "fala": True}, "fala"), ({"texto": "x", "fala": True, "modo": "caixa"}, "fala"), ({"texto": "x", "fala": True, "modo": "holerite"}, "holerite"), ({"texto": "x", "fala": True, "anexo": {"b64": JPG}}, "ler"), ({"texto": "x", "modo": "caixa"}, "caixa")):
            self.read(both, **body)
            self.assertEqual(self.asked[-1][0], kind, body)

    def test_the_pages_of_a_document(self):
        """Duas fotos vão juntas, com o aviso de que são páginas; duas com um PDF no meio, não."""
        two = [{"b64": JPG}, {"b64": JPG}]
        self.read({"lancamentos": []}, anexos=two)
        self.assertIn("são páginas do mesmo documento", self.asked[-1][1]["instructions"])
        self.read({"lancamentos": []}, anexos=two[:1])
        self.assertNotIn("são páginas", self.asked[-1][1]["instructions"])
        with self.assertRaisesRegex(ValueError, "um PDF por vez"):
            self.read({}, anexos=[two[0], {"b64": PDF}])

    def test_what_kind_of_file_it_is(self):
        self.assertEqual([R.attachment_mime(b) for b in (b"RIFF0000WEBP", b"RIFF0000WAVE", b"0000000WEBPx", b"xxxx0000WEBP")], ["image/webp", None, None, None])

    def test_only_the_pdf_looks_for_a_password(self):
        with mock.patch.object(R.pdf_passwords, "open_pdf", lambda b: b"aberto"):
            self.assertEqual(R._attachments({"anexos": [{"b64": JPG}, {"b64": PDF}]}, several_pdf=True), [(base64.b64decode(JPG), "image/jpeg"), (b"aberto", "application/pdf")])

    def test_the_ai_of_each_use(self):
        seen = []
        with mock.patch.object(R.requests, "ai_entity", lambda d, kind: seen.append(kind) or ""), mock.patch.object(R.requests, "ai_call", lambda *a, **k: {"service_response": {"data": 1}}):
            for files, usage in (((), None), (((b"", "image/jpeg"),), None), ((), "resumo")):
                R.ai_task({}, "x", "x", "x", files, usage_info=usage)
        self.assertEqual(seen, ["conversa", "fotos", "resumo"])

    def test_a_page_that_says_nothing(self):
        with mock.patch.object(R.page_browser, "needs_browser", lambda page: False):
            self.assertEqual(R._texto_da_pagina("https://x", "a" * 40), "a" * 40)
            with self.assertRaisesRegex(ValueError, "não mostrou o texto"):
                R._texto_da_pagina("https://x", "a" * 39)

    def test_the_end_of_the_limit_even_without_a_technical_name(self):
        with mock.patch.object(R.ai_errors, "kind", lambda e: R.ai_errors.ANSWER if "max_tokens" in str(e) else ""):
            self.assertEqual([R.is_output_limit(e) for e in (ValueError("max_tokens"), mock.Mock(technical="max_tokens"), mock.Mock(technical="fila"))], [True, True, False])

    def test_the_answer_of_the_demonstration(self):
        """Sem IA de verdade: o saldo de uma linha, a aplicação dita, e só os investimentos quando foi só isso que se pediu."""
        with mock.patch.object(settings, "IA_MOCK", True), mock.patch.object(R.time, "sleep"):
            self.assertIn("parcela_atual", R.ai_read({"modo": "caixa", "texto": "x"})["itens"][0])
            self.assertIn("indexador", R.ai_read({"modo": "invest", "texto": "x"})["itens"][0])
            balance = lambda **b: [x["nome"] for x in R.ai_read({"so_invest": True, **b})["investimentos"]]  # noqa: E731
            self.assertEqual(balance(texto="banco sol 1234"), ["Banco sol"])
            with mock.patch.object(R.prompts, "simulated_ai_auto", lambda text, hint, d: {"lancamentos": [], "investimentos": [{"nome": f"pela {hint}", "valor": 1}]}):
                self.assertEqual([balance(texto="apliquei 1234 no banco sol"), balance(texto="banco sol"), R.ai_read({"texto": "banco sol 12", "dica": "dica"})["investimentos"][0]["nome"]], [["pela invest"], ["pela invest"], "pela dica"])


class Saying(unittest.TestCase):
    """O que a IA recebe da casa, na Conversa."""

    def of(self, d, start):
        text = C.summary(d, TODAY)
        part = text[text.index(start):].split("\n\n")[0]
        return part.split("\n")[1:]

    def test_how_the_month_goes(self):
        for before, now, how in ((100, 101, "R$ 1 a mais que"), (101, 100, "R$ 1 a menos que"), (100, 100, "o mesmo que")):
            d = home([l("a", before, "2026-05-10"), l("b", now, "2026-06-10")])
            self.assertIn(f"{now},00, {how} em maio", C.summary(d, TODAY))

    def test_the_months(self):
        """Junho: entrou R$ 1.000, saiu R$ 300 com o estorno, sobrou R$ 700. O ajuste do saldo e o pulado não contam."""
        d = home([l("Salário", 1000, tipo="receita"), l("Mercado", 400, conta="k-ana", cartao=True), l("Estorno", 100, tipo="receita", conta="k-ana", cartao=True), l("Ajuste", 50, ajuste=True), l("Pulado", 70, pulado=True)])
        d["bancos"][0]["contas"][0].update(cartao=True, fechamento=25, vencimento=5)
        self.assertEqual(self.of(d, "Meses, do mais novo"), ["06/2026 | R$ 1.000,00 | R$ 300,00 | R$ 700,00"])

    def test_the_last_forty_five_days(self):
        """De 06/05 em diante, do mais novo ao mais antigo."""
        d = home([l("dia 5", 1, "2026-05-05"), l("dia 6", 1, "2026-05-06"), l("hoje", 1, "2026-06-20"), l("pulado", 1, "2026-06-20", pulado=True)])
        self.assertEqual([x.split(" | ")[2] for x in self.of(d, "Lançamentos dos últimos 45")], ["hoje", "dia 6"])

    def test_the_fixed_ones_that_still_go(self):
        rec = lambda id, end: {"id": id, "tipo": "despesa", "descricao": id, "valor": 1, "dia": 10, "inicio": "2026-01", "fim": end}  # noqa: E731
        d = home(recs=[rec("sem fim", None), rec("acabou", "2026-05"), rec("acaba agora", "2026-06"), rec("adiante", "2026-07")])
        self.assertEqual([x.split(" | ")[0] for x in self.of(d, "Fixos (descrição")], ["sem fim", "acaba agora", "adiante"])

    def test_what_did_not_fit_is_said(self):
        for n, said in ((40, False), (41, True)):
            d = home(recs=[{"id": f"r{k}", "tipo": "despesa", "descricao": f"F{k}", "valor": 1, "dia": 10, "inicio": "2026-06"} for k in range(n)])
            part = self.of(d, "Fixos (descrição")
            self.assertEqual((len(part), "… e mais 1 fixos" in part[-1]), (41 if said else 40, said))

    def test_the_overdue_that_did_not_fit(self):
        for n, said in ((40, False), (41, True)):
            d = home([l(f"c{k}", 2, f"2026-05-{1 + k % 28:02d}", pago=False) for k in range(n)])
            text = C.summary(d, TODAY)
            self.assertEqual(("atrasadas, mais velhas" in text, text.count("| ATRASADA")), (said, 40))

    def test_the_benefits_and_the_miles(self):
        d = home(beneficios=[{"id": "a", "nome": "Sala", "tipo": "contagem", "total": 2, "renova": "nunca", "desde": "2026-01-01", "usos": [{"id": "u", "data": "2026-06-01", "qtd": 2}]},
                             {"id": "b", "nome": "Crédito", "tipo": "saldo", "total": 50, "renova": "nunca", "desde": "2026-01-01", "usos": [{"id": "u", "data": "2026-06-01", "qtd": 50}]}, {"id": "m", "nome": "Milhas Sol", "tipo": "milhas", "saldo": 10, "saldo_em": "2026-06-01"}])
        rows = C.benefit_rows(d, TODAY)
        self.assertEqual([x.split(" | ")[0] for x in rows if " | " in x and "(" not in x.split(" | ")[0]], ["Sala", "Crédito", "Milhas Sol"])
        self.assertTrue(rows[1].endswith("sobram 0 de 2") and rows[2].endswith("sobra R$ 0,00 de R$ 50,00"), rows)

    def test_the_notice_of_the_goods(self):
        notice = {"ok": True, "n": 1, "hoje": 5, "aviso": "Os bens são os de ontem."}
        for on, said in ((True, True), (False, False)):
            with mock.patch.object(C, "notice_sentence", lambda a: "Os bens são os de ontem."):
                self.assertEqual("de ontem" in C.summary(home([], [], ajustes={"bens": on}, investimentos=[{"id": "i", "nome": "CDB", "valor": 1, "tipo": "cdb", "indexador": "nenhum"}]), TODAY, notice), said)

    def test_the_conversation(self):
        history = [{"id": "1", "papel": "eu", "texto": "a" * C.MAX_TEXT}, {"id": "2", "papel": "eu", "texto": "b" * (C.MAX_TEXT + 1)}, {"id": "3", "papel": "eu", "texto": "oi"}]
        self.assertEqual([C._said(m, False).endswith("[…]") for m in history], [False, True, False])
        text = C.instructions(home(), history[2:], screen="o Caixa", tab="aba-nova")
        self.assertIn("A pessoa está na tela aba-nova.", text)
        self.assertIn("A pessoa está na tela do GerencIA.", C.instructions(home(), history[2:], screen="o Caixa"))
        self.assertIn(f"{date.today():%d/%m/%Y}", text)
        self.assertEqual(len(C.message("a" * C.MESSAGE)), C.MESSAGE)
        with self.assertRaises(ValueError):
            C.message("a" * (C.MESSAGE + 1))

    def test_what_is_shown_of_the_conversation(self):
        msgs = [{"id": str(k), "papel": "eu", "texto": "x"} for k in range(3)]
        chat = object.__new__(next(v for v in vars(C).values() if isinstance(v, type) and hasattr(v, "view")))
        self.assertEqual([chat.view(msgs, n).get("antigas") for n in (2, 3, 4)], [1, None, None])

    def test_the_manual_only_for_the_last_question(self):
        ask = lambda *m: C.of_manual([{"papel": p, "texto": t} for p, t in m], lambda: {})  # noqa: E731
        how = "como faço para cadastrar um banco?"
        self.assertEqual([bool(ask(*m)) for m in ((), (("eu", how),), (("eu", how), ("ia", "assim")), (("eu", how), ("eu", "obrigada")), (("ia", how),))], [False, True, True, False, False])

    def test_the_bills_it_proposes_to_pay(self):
        d = home([l("luz", 90, "2026-06-25", pago=False)])
        self.assertEqual([C.clear_payable([{"id": "luz", "valor": v}], d, TODAY)[0]["valor"] for v in (0, 0.5, 80)], [90, 0.5, 80])

    def test_the_demonstration_answers(self):
        self.assertIn("resposta", C.mocked("como faço para cadastrar um banco?", home(), TODAY))
        self.assertNotIn("manual", C.mocked("como faço para cadastrar um banco?", home(), TODAY, 1)["resposta"].lower())
        self.assertNotEqual(C.mocked("como faço para cadastrar um banco?", home(), TODAY), C.mocked("como faço para cadastrar um banco?", home(), TODAY, 1))
        self.assertFalse(C.mocked("gastei demais", home(), TODAY).get("lancamentos"))
        self.assertTrue(C.mocked("gastei 10 na padaria", home(), TODAY).get("lancamentos"))
        self.assertFalse(C.mocked("faltam 10 dias", home(), TODAY).get("lancamentos"))


class Tools(unittest.TestCase):
    """As ferramentas que o CorrerIA chama: a revisão sobe de um em um, e o que não gravou não mexe em nada."""

    def setUp(self):
        self.d = home()
        self.saved, self.started, self.logs = [], [], []
        thread = lambda target=None, **k: mock.Mock(start=lambda: self.started.append(target))  # noqa: E731
        for thing, name, new in ((store, "load", lambda: self.d), (store, "save", lambda d, **k: self.saved.append(d["rev"])), (T.threading, "Thread", thread), (settings, "log", lambda *a: self.logs.append(a)),
                                 (T.quotes, "_brapi_read", lambda: {"token": "x"}), (T.stock_quotes, "papers", lambda d: ["SOLA3"]), (T.fund_quotas, "is_due", lambda: True), (T.apps, "publish_if_changed", lambda *a: None)):
            p = mock.patch.object(thing, name, new)
            p.start()
            self.addCleanup(p.stop)
        self.d["rev"] = 7

    def use(self, name, who="Ana", **args):
        return T.use_tool({"nome": name, "argumentos": args, **({"pessoa": {"nome": who}} if who is not None else {})})["texto"]

    def test_the_revision_and_who_did_it(self):
        self.use("lancar", tipo="despesa", descricao="Pão", valor=5, data="2026-06-20")
        self.assertEqual((self.saved, self.started), ([8], []))
        self.assertEqual(self.logs[-1][1], "CorrerIA (Ana)", "quem chamou, e quem pediu")
        self.use("gastos_mes")
        self.assertEqual((self.saved, self.started), ([8], []), "ler não grava nem busca cotação")

    def test_a_new_share_looks_for_its_price(self):
        self.use("novo_investimento", nome="CDB", tipo="cdb", valor=100)
        self.assertEqual(self.started, [T.quotes.quotes_without_error, T.fund_quotas.quietly])
        self.assertEqual(self.saved, [8])

    def test_the_year_of_the_house(self):
        for year, ok in ((1999, False), (2000, True), (2100, True), (2101, False), (True, False)):
            with contextlib.nullcontext() if ok else self.assertRaises(definitions.ToolError):
                self.assertTrue(json.loads(self.use("indicadores", ano=year)))

    def test_the_bills_of_the_email(self):
        it = lambda **more: {"id": "e1", "de": "Banco Sol", "origem": "email", "estado": "conferir", "resultado": {"lancamentos": [{"descricao": "Pão", "valor": 5, "data": "2026-06-10", "tipo": "despesa"}] * 2}, **more}  # noqa: E731
        closed, left = [], []
        for item, name in ((it(), "ignorar_fatura_do_email"), (it(resultado=None), "ignorar_fatura_do_email"), (it(), "lancar_fatura_do_email")):
            with mock.patch.object(T.bill_emails, "pending_emails", lambda d, item=item: [item]), mock.patch.object(T.bill_emails, "email_close", lambda *a: closed.append(a)), mock.patch.object(T.bill_emails, "email_rest", lambda *a: left.append(a)):
                self.use(name, id="e1", **({"linhas": [1]} if name.startswith("lancar") else {}))
        self.assertEqual(closed, [("e1", "ignorado", 2), ("e1", "ignorado", 0)])
        self.assertEqual((left[0][0], left[0][1], left[0][4], self.saved), ("e1", [1], 2, [8]))

    def test_the_tips_and_the_plans(self):
        """Com as dicas desligadas, nenhuma; ligadas, as que valem. O plano só onde se sabe de qual fixo é."""
        with mock.patch.object(T.usage, "is_ai_enabled", lambda d: True), mock.patch.object(T.savings_tips, "valid_tips", lambda d, e: ["dica"]), mock.patch.object(T.entries, "tips_text", lambda tips, subs, off: f"{len(tips)} {off}"):
            for off, want in ((False, "1 False"), (True, "0 True")):
                with mock.patch.object(T.savings_tips, "tips_state", lambda d, off=off, **k: {"desligadas": off}):
                    self.assertEqual(self.use("dicas"), want)
        seen = []
        with mock.patch.object(T.savings_tips, "yearly_tips_on", lambda d: True), mock.patch.object(T.savings_tips, "tips_state", lambda d, **k: {"assinaturas": [{"rid": "a", "plano": "p"}, {"rid": "b"}, {"plano": "x"}]}), \
                mock.patch.object(T.registers, "subscriptions_text", lambda d, today, plans: seen.append(plans) or "ok"):
            with contextlib.suppress(KeyError):
                self.use("assinaturas")
        self.assertEqual(seen, [{"a": "p"}])


if __name__ == "__main__":
    unittest.main()
