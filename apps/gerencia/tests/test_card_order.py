"""Gráficos › Ordem dos cartões: a ordem e os escondidos ficam nos ajustes do servidor (graficos_ordem, graficos_ocultos), os mesmos no celular e no
computador."""
import unittest
from datetime import date

from tests.base import import_server
from shared.card_order import charts_order
from services import calc, chosen_cards

S = import_server()
IDS = list(calc.CARD_GRAPHS)


class TestCardOrder(unittest.TestCase):
    def test_o_padrao_e_a_ordem_de_sempre_com_todos_a_vista(self):
        aj = S.empty()["ajustes"]
        self.assertEqual((aj["graficos_ordem"], aj["graficos_ocultos"]), ([], []))
        self.assertEqual(charts_order(aj["graficos_ordem"], calc.CARD_GRAPHS), IDS)
        self.assertEqual(chosen_cards.charts_to_show(aj), IDS)
        self.assertEqual(chosen_cards.charts_to_show(None), IDS, "sem ajustes, a ordem de sempre")
        self.assertEqual(IDS, ["resumo", "renda", "subiu", "subiu3", "sobra", "horas", "cartoes", "fluxo", "saldo", "evolucao", "cotas", "uso_ia"], "a ordem de hoje da aba (1.180.0: com o cotas; 1.185.0: com o uso_ia)")
        self.assertEqual(S.new_home()["ajustes"]["graficos_ordem"], [], "uma casa nova também")

    def test_a_ordem_e_os_escondidos_salvos(self):
        d = S.empty()
        d["ajustes"].update(graficos_ordem=["fluxo", "resumo"], graficos_ocultos=["subiu"])
        S.save(S.normalize(d))
        aj = S.load()["ajustes"]
        self.assertEqual((aj["graficos_ordem"], aj["graficos_ocultos"]), (["fluxo", "resumo"], ["subiu"]))
        self.assertEqual(chosen_cards.charts_to_show(aj), ["fluxo", "resumo", "renda", "subiu3", "sobra", "horas", "cartoes", "saldo", "evolucao", "cotas", "uso_ia"],
                         "os guardados primeiro, os outros na ordem de sempre, sem o escondido")

    def test_ids_desconhecidos_e_repetidos_saem(self):
        d = S.empty()
        d["ajustes"].update(graficos_ordem=["saldo", "nao-existe", "saldo", 3, None, "renda"], graficos_ocultos=["x", "fluxo", "fluxo"])
        aj = S.normalize(d)["ajustes"]
        self.assertEqual((aj["graficos_ordem"], aj["graficos_ocultos"]), (["saldo", "renda"], ["fluxo"]))
        for bad in (None, "fluxo", {"fluxo": 1}, 5):
            d["ajustes"].update(graficos_ordem=bad, graficos_ocultos=bad)
            aj = S.normalize(d)["ajustes"]
            self.assertEqual((aj["graficos_ordem"], aj["graficos_ocultos"]), ([], []), bad)

    def test_a_ordem_de_sempre_fica_vazia(self):
        d = S.empty()
        for order in (IDS, IDS[:3], ["resumo"]):
            d["ajustes"]["graficos_ordem"] = order
            self.assertEqual(S.normalize(d)["ajustes"]["graficos_ordem"], [], order)

    def test_um_cartao_novo_vai_para_o_fim_ligado(self):
        all_items = IDS + ["novo"]
        aj = {"graficos_ordem": ["saldo", "resumo"], "graficos_ocultos": ["renda"]}
        self.assertEqual(charts_order(aj["graficos_ordem"], all_items), ["saldo", "resumo", "renda", "subiu", "subiu3", "sobra", "horas", "cartoes", "fluxo", "evolucao", "cotas", "uso_ia", "novo"])
        self.assertEqual(chosen_cards.charts_to_show(aj, all_items)[-1], "novo", "no fim e à vista")
        self.assertNotIn("renda", chosen_cards.charts_to_show(aj, all_items))


class TestNowOrder(unittest.TestCase):
    """Os cartões de baixo do Agora, em agora_ordem e agora_ocultos, com as mesmas regras."""
    AG = list(calc.NOW_CARDS)

    def test_o_padrao_e_a_ordem_de_sempre(self):
        self.assertEqual(self.AG, ["horas", "fim", "caixa", "dicas", "avisos"], "a ordem de hoje do Agora (o placar, o Procurar e o Resumo ficam fixos)")
        for d in (S.empty(), S.new_home()):
            aj = d["ajustes"]
            self.assertEqual((aj["agora_ordem"], aj["agora_ocultos"]), ([], []))
            self.assertEqual(chosen_cards.charts_to_show({"graficos_ordem": aj["agora_ordem"], "graficos_ocultos": aj["agora_ocultos"]}, calc.NOW_CARDS), self.AG)

    def test_salva_limpa_e_nao_mexe_na_dos_graficos(self):
        d = S.empty()
        d["ajustes"].update(agora_ordem=["avisos", "x", "avisos", 3, "caixa"], agora_ocultos=["fim", "resumo", "fim"], graficos_ordem=["fluxo"])
        S.save(S.normalize(d))
        aj = S.load()["ajustes"]
        self.assertEqual((aj["agora_ordem"], aj["agora_ocultos"]), (["avisos", "caixa"], ["fim"]), "o resumo dos Gráficos não é do Agora")
        self.assertEqual(aj["graficos_ordem"], ["fluxo"])
        for bad in (None, "fim", {"fim": 1}, 5):
            d["ajustes"].update(agora_ordem=bad, agora_ocultos=bad)
            aj = S.normalize(d)["ajustes"]
            self.assertEqual((aj["agora_ordem"], aj["agora_ocultos"]), ([], []), bad)
        for order in (self.AG, self.AG[:2]):
            d["ajustes"]["agora_ordem"] = order
            self.assertEqual(S.normalize(d)["ajustes"]["agora_ordem"], [], "a ordem de sempre fica vazia")


class TestReportOrder(unittest.TestCase):
    """Os cartões de cada aba do Relatório, os das três numa lista só (relatorio_ordem, relatorio_ocultos); a página e o PDF na mesma ordem, sem os
    escondidos."""

    def test_as_listas(self):
        self.assertEqual(sorted(calc.REL_ALL), sorted(set(calc.REL_ALL)), "um id não repete entre as abas")
        self.assertEqual([ids[0] for ids in calc.REL_CARDS.values()], ["p_resumo", "g_resumo", "o_resumo"], "os números primeiro")
        for tab, ids in calc.REL_CARDS.items():
            self.assertEqual(calc.report_to_show({}, tab), list(ids), "de início, todos na ordem de sempre")
            self.assertEqual(calc.report_to_show(None, tab), list(ids))
        aj = {"relatorio_ordem": ["bancos", "fluxo", "dicas", "p_resumo"], "relatorio_ocultos": ["bens", "renda"]}
        self.assertEqual(calc.report_to_show(aj, "patrimonio"), ["bancos", "p_resumo", "dinheiro", "terceiros"], "cada aba só com os dela")
        self.assertEqual(calc.report_to_show(aj, "graficos")[:3], ["fluxo", "g_resumo", "subiu"])
        self.assertEqual(calc.report_to_show(aj, "ob")[:2], ["dicas", "o_resumo"])

    def test_o_que_fica_guardado(self):
        def aj(**do_change):
            d = S.empty()
            d["ajustes"].update(do_change)
            a = S.normalize(d)["ajustes"]
            return a["relatorio_ordem"], a["relatorio_ocultos"]
        self.assertEqual(aj(), ([], []))
        self.assertEqual(aj(relatorio_ordem=["fluxo", "x", "fluxo", 3, "p_resumo"], relatorio_ocultos=["dicas", "subiu", "dicas", None, "uso_ia"]),
                         (["fluxo", "p_resumo"], ["dicas", "subiu"]))
        for bad in ("fluxo", 7, {"a": 1}, None, True):
            self.assertEqual(aj(relatorio_ordem=bad, relatorio_ocultos=bad), ([], []), bad)
        for always in (list(calc.REL_ALL), ["g_resumo", "p_resumo", "o_resumo"], [*calc.REL_CARDS["ob"], *calc.REL_CARDS["patrimonio"]]):
            self.assertEqual(aj(relatorio_ordem=always)[0], [], "cada aba na ordem de sempre: vazia")

    # ---- a página, a parte da tela e o PDF
    def home(self, order=(), hidden_items=()):
        from tests import test_server_more as T
        d = T.with_assets(T.wallet())
        d["ajustes"].update(relatorio_ordem=list(order), relatorio_ocultos=list(hidden_items))
        return d, T.HOME

    def on_page(self, page):
        """Os cartões da página, na ordem em que aparecem («overview»: os números)."""
        import re
        return [a or b for a, b in re.findall(r'<section><h2><span><span class=hic>.*?</span>([^<]+)</span>|<div class="(overview)">', page.decode())]

    def no_pdf(self, b, names):
        """Os nomes que saem no PDF, na ordem do papel (a página, de cima para baixo)."""
        from tests.base import read_pdf
        return list(dict.fromkeys(t for p in read_pdf(b) for t in p if t in names))

    def test_o_patrimonio_na_ordem_e_sem_os_escondidos(self):
        d, home = self.home()
        always = ["overview", "Seu dinheiro", "Bens e imóveis", "De Beto", "De Carla", "Por banco"]
        self.assertEqual(self.on_page(S.generate_report(d, inventaria=home)), always)
        d, home = self.home(["bancos", "terceiros", "p_resumo"], ["dinheiro"])
        new_item = ["Por banco", "De Beto", "De Carla", "overview", "Bens e imóveis"]
        self.assertEqual(self.on_page(S.generate_report(d, inventaria=home)), new_item, "as pessoas andam juntas")
        self.assertEqual(self.on_page(S.generate_report(d, inventaria=home, part=True)), new_item, "na tela também")
        names = [*always[1:], "Patrimônio"]
        self.assertEqual(self.no_pdf(S.generate_report_pdf(d, home), names), ["Por banco", "De Beto", "De Carla", "Patrimônio", "Bens e imóveis"])
        r = S.report_data(d, inventaria=home)
        self.assertEqual(r["cartoes"], ["p_resumo", "dinheiro", "bens", "terceiros", "bancos"], "a janela tem todos, na ordem de sempre")
        self.assertEqual(r["ordem"], ["bancos", "terceiros", "p_resumo", "bens"])
        self.assertIn("&quot;cartoes&quot;: [&quot;p_resumo&quot;, &quot;dinheiro&quot;", S.generate_report(d, inventaria=home, part=True).decode())

    def test_a_grade_do_computador_quebra_nos_numeros(self):
        d, home = self.home(["dinheiro", "bens", "p_resumo"])
        h = S.generate_report(d, inventaria=home).decode()
        h = h[h.index("</header>"):]
        self.assertEqual(h.count('<div class="secoes">'), 2, "uma grade antes e outra depois dos números")
        a, b = h.index('<div class="secoes">'), h.index('<div class="overview">')
        self.assertLess(a, b)
        self.assertGreater(h.index('<div class="secoes">', b), b)

    def test_as_notas_saem_com_o_cartao_dela(self):
        _d, home = self.home()
        note = lambda **k: S.report_notes(S.report_data(self.home(**k)[0], inventaria=home), True)  # noqa: E731
        self.assertEqual([n.split(":")[0].split(" estimados")[0] for n in note()], ["Por mês, em 1 ano e em 5 anos", "Bens", "Valores de hoje"])
        self.assertEqual([n.split(":")[0] for n in note(hidden_items=["bens", "p_resumo"])][:1], ["Por mês, em 1 ano e em 5 anos"])
        self.assertEqual(len(note(hidden_items=["bens", "p_resumo"])), 2, "sem os Bens, sem a nota deles")
        self.assertEqual(len(note(hidden_items=["dinheiro", "bens", "terceiros", "p_resumo"])), 1)
        self.assertEqual(note(hidden_items=calc.REL_CARDS["patrimonio"]), [])

    def test_o_aviso_do_inventaria_fica_sem_os_numeros(self):
        d, home = self.home(hidden_items=["p_resumo"])
        home = dict(home, aviso="O InventarIA não respondeu: os bens de lá ficaram de fora.")
        h = S.generate_report(d, inventaria=home).decode()
        self.assertLess(h.index('<p class="notice">O InventarIA não respondeu'), h.index("<section>"), "no alto")
        self.assertEqual(self.no_pdf(S.generate_report_pdf(d, home), [home["aviso"], "Seu dinheiro"]), [home["aviso"], "Seu dinheiro"])
        with_ = S.generate_report(self.home()[0], inventaria=home).decode()
        self.assertLess(with_.index('<div class="overview">'), with_.index('<p class="notice">'), "com eles, embaixo, como sempre")

    def test_os_beneficios_e_oportunidades(self):
        from tests.test_report_goals import home
        d, ins = home()
        title_list = ["Benefícios", "Milhas", "Para ganhar mais", "Pós-fixado", "Prefixado", "IPCA+", "Assinaturas em promoção", "Dicas de economia"]
        self.assertEqual(self.on_page(S.generate_ob_report(d, inputs_data=ins)), ["overview", *title_list])
        d["ajustes"].update(relatorio_ordem=["dicas", "milhas", "o_resumo"], relatorio_ocultos=["pos", "ipca", "promos", "beneficios"])
        new_item = ["Dicas de economia", "Milhas", "overview", "Para ganhar mais", "Prefixado"]
        self.assertEqual(self.on_page(S.generate_ob_report(d, inputs_data=ins)), new_item)
        self.assertEqual(self.on_page(S.generate_ob_report(d, inputs_data=ins, part=True)), new_item)
        r = S.ob_report_data(d, inputs_data=ins)
        self.assertEqual([n.split(":")[0].split(" ")[0] for n in r["notas"]], ["1", "Em", "Dicas"], "sem a dos Benefícios, que estão escondidos")
        self.assertEqual(self.no_pdf(S.generate_ob_report_pdf(d, inputs_data=ins), [t for t in title_list if t not in ("Milhas", "Benefícios")] + ["Voa Mais · Ana", "Sobra com as dicas"]),
                         ["Dicas de economia", "Voa Mais · Ana", "Sobra com as dicas", "Para ganhar mais", "Prefixado"])
        self.assertEqual(S.ob_report_data(d, "beneficios", inputs_data=ins)["cartoes"], ["o_resumo", "beneficios", "milhas", "metas"], "só os da escolha do Mostrar")

    def test_o_financeiro(self):
        from tests import test_charts as G
        d = G.data()
        always = [t for t in self.on_page(S.generate_charts_report(d)) if t]
        self.assertEqual(always[:3] + always[-3:], ["overview", "Renda comprometida", "O que mais subiu no mês", "Fluxo de caixa mensal", "Saldo em caixa", "Evolução do patrimônio"])
        d["ajustes"].update(relatorio_ordem=["fluxo", "saldo", "sobra", "g_resumo"], relatorio_ocultos=["renda", "subiu3", "cartoes"])
        new_item = ["Fluxo de caixa mensal", "Saldo em caixa", "Quanto sobrou", "overview"]
        self.assertEqual(self.on_page(S.generate_charts_report(d))[:4], new_item)
        self.assertFalse({"Renda comprometida", "O que mais subiu em 3 meses", "Cartões"} & set(self.on_page(S.generate_charts_report(d, part=True))))
        names = [t for t in always if t != "overview"] + ["Saiu em " + S.chart_list.LONG_MONTHS[date.today().month - 1]]
        role = self.no_pdf(S.generate_charts_report_pdf(d), [n for n in names if n != "Saldo em caixa"])
        self.assertEqual(role[:3], ["Fluxo de caixa mensal", "Quanto sobrou", names[-1]], "os números, na largura toda, depois dos dois pares")
        self.assertFalse({"Renda comprometida", "Cartões"} & set(role[:3]))

    def test_os_sinais_contam_os_que_aparecem(self):
        from tests import test_charts as G
        d = G.data()
        d["lancamentos"].append(G.l("big", "despesa", "Reforma da casa", 10 ** 6, date.today().isoformat(), "c-moradia", paid=False))
        n = lambda: int(S.report_charts_data(d)["contagem"].split()[0])  # noqa: E731
        before = n()
        d["ajustes"]["relatorio_ocultos"] = ["saldo"]
        self.assertEqual(n(), before - 1, "o caixa negativo está escondido")

    def test_as_horas_sao_um_cartao_so(self):
        from tests import test_charts as G
        d = G.data()
        d["ajustes"]["hora_on"] = True
        h = date.today()
        d["horas"] = [{"id": "ha", "data": h.isoformat(), "horas": 9, "ini": "07:30", "fim": "17:30", "pausa": 60}]
        self.assertNotIn("apontamento", S.report_charts_data(d)["cartoes"], "só com a chave do Filtros")
        self.assertEqual(S.report_charts_data(d, with_hours=True)["cartoes"][-1], "apontamento")
        d["ajustes"]["relatorio_ordem"] = ["apontamento"]
        self.assertTrue(self.on_page(S.generate_charts_report(d, with_hours=True))[0].startswith("Horas de "))

    def test_todos_escondidos(self):
        """A frase dos Gráficos, na página e no PDF, sem as notas."""
        from tests.test_report_goals import home, NOTHING
        from tests.base import read_pdf
        sentence = "Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões."
        d, inv = self.home(hidden_items=calc.REL_ALL)
        ob, ins = home()
        ob["ajustes"]["relatorio_ocultos"] = list(calc.REL_ALL)
        for name, page, role in (("patrimonio", S.generate_report(d, inventaria=inv), S.generate_report_pdf(d, inv)),
                                    ("ob", S.generate_ob_report(ob, inputs_data=ins), S.generate_ob_report_pdf(ob, inputs_data=ins)),
                                    ("graficos", S.generate_charts_report(d), S.generate_charts_report_pdf(d))):
            with self.subTest(name):
                self.assertEqual(self.on_page(page), [])
                self.assertIn(f'<p class="empty-text">{sentence}</p>', page.decode())
                self.assertNotIn("Nenhum", page.decode().split("</header>")[1])
                tx = [t for p in read_pdf(role) for t in p]
                self.assertIn(sentence, tx)
                self.assertFalse([t for t in tx if t.startswith(("Por mês, em", "Em 1 ano:", "Valores de hoje"))])
        # sem nada cadastrado não é «escondido»: a frase de sempre
        empty = S.generate_ob_report(S.empty(), inputs_data=NOTHING).decode()
        self.assertIn("Nenhum benefício nem oportunidade.", empty)
        self.assertNotIn(sentence, empty)


if __name__ == "__main__":
    unittest.main()
