"""O que se lê de um aviso do banco e de uma página de benefícios, no limite: a parcela, a loja, o número que não está escrito e a tabela torta. Bancos e lojas
inventados."""
import copy
import re
import unittest
from unittest import mock

from tests.base import import_server
S = import_server()
from datetime import date  # noqa: E402
from data import tables  # noqa: E402
from services import benefit_reading as B, notice_table, purchase_notices as P, unread_notices  # noqa: E402
from shared.live_tables import bundled  # noqa: E402

TODAY = date(2026, 6, 20)


def table(**change):
    data = copy.deepcopy(bundled(tables.NOTICES))
    for k, v in change.items():
        data[k] = {**data[k], **v} if isinstance(v, dict) else v
    return data


class TheNotice(unittest.TestCase):
    def test_the_installments(self):
        """O valor depois de «3x de» é o de cada uma; antes, ou sem o «de», é o da compra toda."""
        read = lambda text: {k: P.ler_compra(text)[k] for k in ("valor", "total", "vezes")}  # noqa: E731
        self.assertEqual([read(t) for t in ("Compra de R$ 120,00 em 3x", "Compra em 3x de R$ 40,00", "Compra em 3x: R$ 120,00", "Compra de R$ 120,00 em 2x", "Compra de R$ 120,00")],
                         [{"valor": 40, "total": 120, "vezes": 3}] * 3 + [{"valor": 60, "total": 120, "vezes": 2}, {"valor": 120, "total": 120, "vezes": 0}])

    def test_the_cents_of_the_last_installment(self):
        self.assertEqual([P.last_installment(v, 3, 100) for v in (33.33, 33, 40)], [33.34, 33, 40], "o valor mudado à mão vale para todas")
        self.assertEqual(P.last_installment(33.33, 3, None), 33.33)

    def test_what_is_not_a_store(self):
        found = lambda text: list(P.lojas_do_aviso(text))  # noqa: E731
        self.assertEqual(found("Compra de R$ 10,00 em PADARIA LUME")[0], "Padaria Lume")
        self.assertEqual(found("Compra de R$ 10,00 em BR")[0], "Br")
        self.assertEqual(found("Compra de R$ 10,00 em X"), [])
        word = sorted(w for w in P._rules.not_a_store if len(w) > 3)[0]
        self.assertNotIn(word, [f.lower() for f in found(f"Compra de R$ 10,00 em {word.upper()}")])

    def test_the_rules_of_a_new_table(self):
        """A tabela nova é conferida com as regras dela, e não com as de agora."""
        old = bundled(tables.NOTICES)
        new = notice_table.Rules(table(vezes=[*old["vezes"], "fatias"], loja={"nao_e_loja": [*old["loja"]["nao_e_loja"], "lume"]}))
        text = "Compra de R$ 30,00 em 3 fatias em LUME"
        self.assertEqual((P.ler_compra(text)["vezes"], P.ler_compra(text, new)["vezes"]), (0, 3))
        self.assertEqual(("Lume" in P.lojas_do_aviso("Compra de R$ 30,00 em LUME"), "Lume" in P.lojas_do_aviso("Compra de R$ 30,00 em LUME", new)), (True, False))

    def test_how_a_phrase_is_written(self):
        self.assertTrue(all(re.fullmatch(notice_table.phrase_pattern("compra : {valor}"), t) for t in ("compra:§", "compra : §", "compra: §")))
        self.assertIsNone(re.fullmatch(notice_table.phrase_pattern("compra feita"), "comprafeita"))

    def test_a_torn_table_is_refused(self):
        notice_table.Rules(table())
        notice_table.Rules(table(loja={"jeitos": bundled(tables.NOTICES)["loja"]["jeitos"][:1]}))
        for change in ({"vezes": ["parc*"]}, {"vezes": [""]}, {"loja": {"jeitos": []}}):
            with self.assertRaises(ValueError):
                notice_table.Rules(table(**change))

    def test_how_long_the_worst_texts_take(self):
        rules = notice_table.Rules(table())
        with mock.patch.object(notice_table.time, "thread_time", side_effect=[100, 100.5]):
            self.assertEqual(rules.slowest(), 0.5, "o tempo gasto, e não a hora do processador")

    def test_three_figures_are_private(self):
        hide = lambda word: unread_notices._hide({"keep": "", "hide": "", "word": word})  # noqa: E731
        self.assertEqual([hide(w) for w in ("12.", "123.", "a1b2c3")], ["12.", unread_notices.MASK + ".", unread_notices.MASK])


class TheBenefits(unittest.TestCase):
    def home(self):
        d = S.empty()
        d["bancos"] = [{"nome": "Sol", "contas": [{"pessoa": "Davi"}, {"id": "k", "pessoa": "Ana"}]}]
        d["recorrencias"] = [{"id": "r1", "tipo": "despesa", "descricao": "Lume", "fim": "2026-06"}, {"id": "r2", "tipo": "despesa", "descricao": "Velho", "fim": "2026-05"}]
        return d

    def test_where_it_may_come_from(self):
        self.assertEqual(B.origins(self.home(), TODAY), [("conta:k", "Sol · Ana"), ("fixo:r1", "Lume")], "o que acaba neste mês ainda vale")
        self.assertEqual([B.source_by_name(self.home(), t, TODAY) for t in ("Prêmio do Lume", "Cartão Sol", "Nada")], ["fixo:r1", "conta:k", ""])

    def test_the_number_has_to_be_written(self):
        self.assertEqual([B.has_number("até 10 usos", v) for v in (10, 9, 11)], [True, False, False])
        self.assertEqual([B.has_value("com R$ 50 mil investidos", v) for v in (50000, 50001)], [True, False])

    def test_an_access_without_a_quantity_is_an_advantage(self):
        r = B.clear({"beneficios": [{"nome": "Sala VIP", "tipo": "contagem", "total": 0, "renova": "ano"}, {"nome": "Lavagem", "tipo": "contagem", "total": 1, "renova": "ano"}]})[0]
        self.assertEqual([(x["nome"], x["tipo"], x["renova"], x.get("total")) for x in r], [("Sala VIP", "vantagem", "nunca", None), ("Lavagem", "contagem", "ano", 1)])

    def test_only_a_plan_has_a_plan(self):
        goal = {"ganha": "Cashback", "valor": 100, "plano": "Lume Mais"}
        r = B.clear_goals({"oportunidades": [{**goal, "tipo": "investido"}, {**goal, "tipo": "plano"}, {**goal, "tipo": "plano", "plano": "", "valor": 90}]})[0]
        self.assertEqual([x.get("plano") for x in r], [None, "Lume Mais", None])

    def test_what_the_ai_is_told(self):
        self.assertNotIn("paga hoje", B.prompt("Lume", text="x"))
        self.assertIn("A pessoa paga hoje R$ 29,90 por mês", B.prompt("Lume", text="x", price=29.9))
        self.assertIn("Sala VIP", B.explain_prompt("Sala VIP", do_research=False))
        self.assertNotIn("None", B.explain_prompt(None, do_research=False))
