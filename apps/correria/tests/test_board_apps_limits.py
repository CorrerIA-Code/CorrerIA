"""Os quadros prontos dos módulos, no limite: oito linhas em ponto, a nona que vira «E mais», a ordem pelo dia e pela hora, e a linha torta que não derruba o quadro. Casa inventada (Ana, Beto)."""
import datetime
import json
import unittest

from board import apps as Q, leisure, lines

DAY = datetime.date(2026, 11, 9)  # uma segunda-feira
NOW = datetime.datetime(2026, 11, 9, 12, 0, tzinfo=datetime.timezone.utc)


def names(rows):
    return [r["nome"] for r in rows]


def values(rows):
    return {r["nome"]: r["valor"] for r in rows}


def late(rows):
    return [r["nome"] for r in rows if r.get("tom") == "atrasado"]


class EightLines(unittest.TestCase):
    def app(self, n, total, tone="atrasado", **more):
        return {"resolvia": {"nome": "ResolvIA", "linhas": [{"texto": f"Tarefa {k}", "tom": tone, "tipo": "tarefa"} for k in range(n)], "total": total, **more}}

    def test_the_lines_of_one_module(self):
        """Oito cabem inteiras; da nona em diante, a última diz quantas faltam."""
        last = lambda *a, **k: names(Q._do_app("resolvia", *a, **k))[-1]  # noqa: E731
        every = lambda l: True  # noqa: E731
        self.assertEqual([last(self.app(8, 8)), last(self.app(8, 9)), last(self.app(9, 9)), last(self.app(3, 3))], ["Tarefa 7", "E mais 2", "E mais 2", "Tarefa 2"])
        self.assertEqual(last(self.app(3, 4), filter_sel=every, by_total=True), "E mais 1")

    def test_a_module_that_sent_only_a_part(self):
        """O filtro com a lista cortada: «Pode haver mais», sem passar de oito linhas; quando o «E mais» já disse, não repete."""
        every = lambda l: True  # noqa: E731
        rows = Q._do_app("resolvia", self.app(8, 13), filter_sel=every)
        self.assertEqual(names(rows), [f"Tarefa {k}" for k in range(7)] + ["Pode haver mais: veja no ResolvIA"])
        self.assertEqual(names(Q._do_app("resolvia", self.app(9, 20), filter_sel=every))[-1], "E mais 2")

    def test_the_ninth_line(self):
        """Nove linhas viram sete e «E mais 2»; uma a menos que o módulo disse ter já é uma lista cortada; zero reais não é negativo."""
        rows = [{"nome": str(n)} for n in range(9)]
        self.assertEqual((names(lines._with_more(rows[:8])), names(lines._with_more(rows))), (list("01234567"), [*"0123456", "E mais 2"]))
        self.assertEqual([lines._did_cut({"linhas": [{"texto": "a"}], "total": n}) for n in (1, 2)], [False, True])
        self.assertEqual([lines._brl(v) for v in (0, -.5, 1234.5)], ["R$ 0,00", "-R$ 0,50", "R$ 1.234,50"])

    def test_the_news_of_the_topics(self):
        """Oito novidades cabem inteiras; com nove, sete e o «E mais 2», e cada assunto com ao menos uma."""
        rows = lambda *counts: names(leisure.topic_rows([(f"Assunto {k}", [f"{k}.{n}" for n in range(many)]) for k, many in enumerate(counts)]))  # noqa: E731
        self.assertEqual(rows(7, 1), [f"0.{n}" for n in range(7)] + ["1.0"])
        self.assertEqual(rows(8, 1), [f"0.{n}" for n in range(6)] + ["1.0", "E mais 2"])

    def test_who_is_home(self):
        people = [{"entity_id": f"person.p{n}", "state": "home" if n < 3 else "not_home", "attributes": {"friendly_name": f"Pessoa {n}"}} for n in range(8)]
        rows = Q._presence(people, {})
        self.assertEqual((rows[0]["valor"], len(rows), names(rows)[-1]), ("3 de 8", 8, "Pessoa 6"))

    def test_the_health_of_the_house(self):
        rows = Q._home_health({"nota": 70, "linhas": [{"titulo": "Contas", "nome": n, "valor": 1} for n in range(9)]})
        self.assertEqual((len(rows), names(rows)[-1]), (8, "Contas · 6"))

    def test_what_went_up(self):
        text = "Gastos de novembro: R$ 900,00; de outubro: R$ 800,00, +12%.\n" + "\n".join(f"- Grupo {n}: R$ 20,00 (antes R$ 10,00; +R$ 10,00, +100%)" for n in range(9))
        self.assertEqual((len(Q._rose_items(text)), names(Q._rose_items(text))[-1]), (8, "Grupo 6"))
        self.assertEqual(names(Q._rose_items("\n".join(text.splitlines()[:2]))), ["Este mês", "Grupo 0"])

    def test_what_asks_for_attention(self):
        """O total e sete linhas: a sétima aparece inteira, e a oitava vira «E mais 2»."""
        rows = lambda n: Q._attention({"resolvia": {"linhas": [5, {"texto": ""}, *[{"texto": f"Tarefa {k}", "tom": "atrasado", "detalhe": "ontem" if k else None} for k in range(n)]], "total": n}})  # noqa: E731
        self.assertEqual((names(rows(7))[-1], names(rows(8))[-1]), ("Tarefa 6", "E mais 2"))
        self.assertEqual([r["valor"] for r in rows(7)[1:3]], ["ResolvIA", "ontem · ResolvIA"])

    def test_loved_and_hated(self):
        """Sete linhas para os dois: quem tem menos deixa o lugar para o outro; com muitos dos dois, quatro e três."""
        def count(loved, hated):
            rows = Q._loved(json.dumps({"amados": [{"nome": f"Bom {n}", "por_que": "dura" if n else None} for n in range(loved)], "odiados": [{"nome": f"Ruim {n}", "por_que": "quebra"} for n in range(hated)]}))
            return len([n for n in names(rows) if n.startswith("Bom")]), len([n for n in names(rows) if n.startswith("Ruim")])
        self.assertEqual([count(*x) for x in ((10, 10), (4, 3), (5, 2), (2, 5), (7, 0), (0, 7), (1, 1))], [(4, 3), (4, 3), (5, 2), (2, 5), (7, 0), (0, 7), (1, 1)])
        rows = Q._loved(json.dumps({"amados": [5, {"nome": "Café", "por_que": "forte"}], "marcas_e_produtos_amados": [7, {"nome": "Lume"}], "odiados": [5, {"nome": "Sabão", "por_que": "seca a mão"}], "marcas_e_produtos_odiados": [7, {"nome": "Breu", "por_que": "falha"}]}))
        self.assertEqual(values(rows), {"Gostos da casa": "2 amados · 2 odiados", "Café": "Amado · forte", "Lume": "Amado", "Sabão": "Odiado · seca a mão", "Breu": "Odiado · falha"})


class InOrder(unittest.TestCase):
    def test_since_when(self):
        at = lambda s: Q._since({"last_changed": (NOW - datetime.timedelta(seconds=s)).isoformat()}, NOW)  # noqa: E731
        self.assertEqual([at(s) for s in (59, 60, 119, 3599, 3600, 7200)], ["agora", "há 1 min", "há 1 min", "há 59 min", "há 1 h", "há 2 h"])

    def test_the_late_bills_by_the_day(self):
        bill = lambda name, day, state="atrasada": {"descricao": name, "vencimento": day, "situacao": state, "valor": 10}  # noqa: E731
        rows = Q._bills_today(json.dumps({"hoje": "2026-11-09", "contas": [bill("Água", "2026-11-10", "pendente"), bill("Luz", "2026-11-05"), bill("Gás", "2026-11-02"), bill("Net", "2026-11-09", "pendente")]}))
        self.assertEqual(names(rows), ["Gás", "Luz", "Net", "Água"])

    def test_the_events_by_the_hour(self):
        event = lambda name, day, **more: {"titulo": name, "data": day, **more}  # noqa: E731
        text = json.dumps({"eventos": [event("Jantar", "2026-11-10", inicio="20:00"), event("Dentista", "2026-11-10", inicio="09:00"), event("Feira", "2026-11-10", dia_todo=True), event("Aula", "2026-11-11"), event("Cinema", "2026-11-09", inicio="21:00")]})
        self.assertEqual(names(Q._tomorrow(text, DAY)), ["Feira", "Dentista", "Jantar"])
        self.assertEqual([(r["nome"], r["valor"]) for r in Q._week(text, DAY)], [("Feira", "amanhã"), ("Dentista", "amanhã · 09:00"), ("Jantar", "amanhã · 20:00"), ("Aula", "qua 11/11")])

    def test_the_reminders_by_the_hour(self):
        rows = Q._reminders(json.dumps({"hoje": [{"bloco": "Noite", "hora": "20:00"}, {"bloco": "Manhã", "hora": "07:00", "passou": True}, {"bloco": "Tarde", "hora": "15:00"}]}))
        self.assertEqual([(r["nome"], r["valor"]) for r in rows], [("Tarde", "15:00"), ("Noite", "20:00"), ("Manhã", "07:00 · passou")])

    def test_what_to_buy_this_week(self):
        """Até sete dias à frente; a loja de cima diz quanto economiza, também por pouco."""
        restock = "- Café: a cada 20 dias; volta em 16/11/2026\n- Ração: a cada 30 dias; volta em 17/11/2026\n- Sabão: a cada 9 dias; na hora de repor"
        rows = Q._week_purchases(restock, "- Mercado Sol: 3 itens, R$ 30,00\n- Mercado Lua: 3 itens, R$ 30,50\n- Feira: 2 itens, R$ 90,00", DAY)
        self.assertEqual([(r["nome"], r["valor"]) for r in rows], [("Mais barato: Mercado Sol", "R$ 30,00 · economiza R$ 0,50"), ("Sabão", "na hora de repor"), ("Café", "volta 16/11")])


class TheNumbers(unittest.TestCase):
    def test_the_miles(self):
        """Só os programas da parte das Milhas: ela acaba na linha em branco."""
        text = "Milhas (programa | de quem | saldo | nível | vencem):\nVoa | Ana | 12.000 | - | 2026-12-01\ntorta | só dois\nPlana | - | 300 | ouro | -\n\nCartão | Beto | 1 | 2 | 3"
        self.assertEqual(values(Q._miles(text)), {"Voa · Ana": "12.000 milhas · vencem 01/12", "Plana": "300 milhas"})
        self.assertEqual(names(Q._miles(text.replace("\n\n", "\nDicas:\n"))), ["Voa · Ana", "Plana"])

    def test_the_total_of_the_sales(self):
        self.assertEqual(Q._on_sale(json.dumps({"a_venda": [{"nome": "Mesa"}], "total_a_venda": 12}))[0]["valor"], "12")
        self.assertEqual(Q._on_sale(json.dumps({"a_venda": [{"nome": "Mesa"}]}))[0]["valor"], "1")

    def test_the_limit_of_a_category(self):
        rows = Q._expenses_month(json.dumps({"categorias": [{"nome": "Balas", "valor": 2, "limite": 1}, {"nome": "Mercado", "valor": 50, "limite": 50}, {"nome": "Casa", "valor": 9, "limite": 0}]}))
        self.assertEqual((values(rows), late(rows)), ({"Balas": "R$ 2 de R$ 1", "Mercado": "R$ 50 de R$ 50", "Casa": "R$ 9,00"}, ["Balas"]))

    def test_how_much_it_fell(self):
        rows = Q._promotions(json.dumps({"itens": [{"produto": n, "preco": p, "preco_normal": a} for n, p, a in (("Café", 10, 40), ("Arroz", 10, 10), ("Óleo", 10, 8), ("Sal", 10, None))]}))
        self.assertEqual(values(rows), {"Café": "R$ 10,00 · era R$ 40,00 (−75%)", "Arroz": "R$ 10,00 · era R$ 10,00", "Óleo": "R$ 10,00 · era R$ 8,00", "Sal": "R$ 10,00"})

    def test_the_prices_without_the_first_line(self):
        text = "- Café: R$ 10,00, 20% abaixo da média de 9 dias (x)\n- Arroz: R$ 5,00, 10% acima da média de 9 dias (x)\n- Óleo: R$ 7,00, 30% acima da média de 9 dias (x)\n- Sal: R$ 2,00, na média de 9 dias (x)"
        self.assertEqual(Q._prices(text)[0]["valor"], "1 de 4")

    def test_what_runs_out_and_the_numbers_of_a_module(self):
        item = {"id": "x", "titulo": "Horas", "valor": 7, "unidade": "R$", "sinal": "ruim"}
        rows = Q._items({"apps": [{"app": "gerencia", "itens": [5, item, {"id": "y", "titulo": "Notas", "valor": 3}]}]}, "gerencia", ("x", "y"), "nada")
        self.assertEqual((rows[0]["valor"], rows[1]["valor"], late(rows)), ("R$ 7", "3", ["Horas"]))

    def test_the_cash_that_ends(self):
        """O caixa que fica negativo sai em vermelho; o que só vence, não."""
        item = {"id": "contas_14_dias", "titulo": "Contas", "valor": 2, "unidade": "", "detalhe": "", "sinal": "neutro"}
        rows = Q._runs_out({"apps": [{"app": "gerencia", "nome": "GerencIA", "itens": [item], "saldo_previsto": [{"dia": "2026-11-15", "saldo": -5}]}]})
        self.assertEqual(late(rows), ["Caixa negativo · GerencIA"])

    def test_what_was_skipped(self):
        rows = Q._skipped(json.dumps({"mais_puladas": [{"nome": "Lixo", "taxa": "40%"}, {"nome": "Louça", "puladas": 2, "vezes": 5}]}))
        self.assertEqual(values(rows), {"Lixo": "40%", "Louça": "pulada 2 de 5"})

    def test_the_lists_of_odisseia(self):
        """A linha curta, a sem título e a de outra coisa não derrubam o quadro."""
        text = "- f1 | Aurora (1999) · filme\n- solta\nf2 | Sem traço (2000) · filme\n- s1 | Farol · série\n- l1 | Mar · livro · quero ler\n- l2 | Rio · livro · quero ler · Davi Lima\n- f3 | Lua (2001) · filme · quero ver · nota 8\n- x | só o nome"
        self.assertEqual(values(Q._want_to_see(text)), {"Aurora": "filme · 1999", "Farol": "série", "Lua": "filme · 2001"})
        self.assertEqual(values(Q._i_want("livro", "nada")(text)), {"Mar": "", "Rio": "Davi Lima"})
        self.assertEqual(values(Q._i_want("filme", "nada")(text)), {"Aurora": "1999", "Lua": "2001"})
        self.assertEqual(names(Q._game_news("  · [nova] v9: sem jogo\n- Aurora (PC)\n  · v2: Mapa novo. Mais")), ["Aurora · Mapa novo"])


class TornLines(unittest.TestCase):
    def test_what_is_not_a_line_is_left_out(self):
        """Um número solto no meio da resposta de um módulo não esvazia o quadro."""
        good = {"titulo": "Certo", "nome": "Certo", "produto": "Certo", "bloco": "Certo", "data": DAY.isoformat(), "valor": 1, "valor_mes": 1, "preco": 1, "pendentes": 1, "dias": 3}
        for board, key in ((Q._birthdays, "eventos"), (Q._on_sale, "a_venda"), (Q._expenses_month, "categorias"), (Q._subscriptions, "assinaturas"), (Q._promotions, "itens"), (Q._per_person, "pessoas"), (Q._reminders, "hoje")):
            self.assertIn("Certo", str(board(json.dumps({key: [5, good, "x"]}))), key)
        self.assertEqual(names(Q._rounds([5, good])), ["Certo"])
        self.assertEqual(names(Q._per_person(json.dumps({"pessoas": [good], "da_casa": 4}))), ["Certo"])
        self.assertIn("Seg", str(Q._week_menu(json.dumps({"blocos": [{"dias": [5, {"dia": "2026-11-09", "nome": "Seg, 09", "escolha": "Sopa"}]}]}))))
