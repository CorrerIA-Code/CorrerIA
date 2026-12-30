"""Gráficos › Ordem dos cartões: a ordem e os escondidos ficam nos ajustes do servidor (graficos_ordem, graficos_ocultos), os mesmos no celular e no
computador; a conta é a do graficos.py (o app.js espelha, conferido no e2e_card_order). Também no Relatório, da tela e do PDF."""
import unittest

from _boot import UnitBase, server as S

from services import charts_inventaria as G
from shared.card_order import chart_cards, charts_order

IDS = list(G.CARD_GRAPHS)


class CardsOrder(UnitBase):
    def test_o_padrao_e_a_ordem_de_hoje_com_todos_a_vista(self):
        self.assertEqual(IDS, ["kpis", "acaba", "garantias", "valiosos", "luz", "deprec", "time", "valor", "cotas", "uso_ia"],
                         "a ordem de hoje da tela (1.197.0: com Limites das integrações; 1.207.0: com o Uso da IA)")
        self.assertNotIn("graficos_ordem", S.STORE.settings, "uma casa nova não grava nada")
        for aj in ({}, None, {"graficos_ordem": [], "graficos_ocultos": []}, S.STORE.settings):
            self.assertEqual(G.charts_to_show(aj), IDS, aj)
        self.assertEqual(charts_order([], G.CARD_GRAPHS), IDS)

    def test_a_ordem_e_os_escondidos_salvos(self):
        out = S.apply_settings({"graficos_ordem": ["valor", "kpis"], "graficos_ocultos": ["valiosos"]})
        self.assertEqual((out["graficos_ordem"], out["graficos_ocultos"]), (["valor", "kpis"], ["valiosos"]))
        S.STORE = S.Store()
        S.STORE.load()  # de novo do disco, como ao abrir o app noutro aparelho
        st = S.STORE.settings
        self.assertEqual((st["graficos_ordem"], st["graficos_ocultos"]), (["valor", "kpis"], ["valiosos"]))
        self.assertEqual(G.charts_to_show(st), ["valor", "kpis", "acaba", "garantias", "luz", "deprec", "time", "cotas", "uso_ia"],
                         "os guardados primeiro, os outros na ordem de sempre, sem o escondido")

    def test_esconder_nao_muda_a_ordem(self):
        S.apply_settings({"graficos_ocultos": ["acaba", "time"]})
        self.assertEqual(G.charts_to_show(S.STORE.settings), ["kpis", "garantias", "valiosos", "luz", "deprec", "valor", "cotas", "uso_ia"])
        self.assertEqual(charts_order(S.STORE.settings.get("graficos_ordem"), G.CARD_GRAPHS), IDS)

    def test_ids_desconhecidos_e_repetidos_saem(self):
        out = S.apply_settings({"graficos_ordem": ["valor", "nao-existe", "valor", 3, None, "kpis"], "graficos_ocultos": ["x", "time", "time"]})
        self.assertEqual((out["graficos_ordem"], out["graficos_ocultos"]), (["valor", "kpis"], ["time"]))
        # o que ficou gravado de uma versão com outro cartão (o gostos, o Amados × odiados que saiu): a leitura também tira
        S.STORE.settings.update(graficos_ordem=["gostos", "deprec"], graficos_ocultos=["gostos", "acaba"])
        self.assertEqual(chart_cards(S.STORE.settings["graficos_ordem"], G.CARD_GRAPHS), ["deprec"])
        self.assertEqual(G.charts_to_show(S.STORE.settings), ["deprec", "kpis", "garantias", "valiosos", "luz", "time", "valor", "cotas", "uso_ia"])
        for bad in (None, "kpis", {"kpis": 1}, 5, ["kpis"] * 51):
            self.assertApiError(400, S.apply_settings, {"graficos_ordem": bad})
            self.assertApiError(400, S.apply_settings, {"graficos_ocultos": bad})

    def test_a_ordem_de_sempre_fica_vazia(self):
        for order in (IDS, IDS[:3], ["kpis"], []):
            self.assertEqual(S.apply_settings({"graficos_ordem": order})["graficos_ordem"], [], order)

    def test_um_cartao_novo_vai_para_o_fim_ligado(self):
        all_items = IDS + ["novo"]
        aj = {"graficos_ordem": ["valor", "kpis"], "graficos_ocultos": ["acaba"]}
        self.assertEqual(charts_order(aj["graficos_ordem"], all_items), ["valor", "kpis", "acaba", "garantias", "valiosos", "luz", "deprec", "time", "cotas", "uso_ia", "novo"])
        self.assertEqual(G.charts_to_show(aj, all_items)[-1], "novo", "no fim e à vista")
        self.assertNotIn("acaba", G.charts_to_show(aj, all_items))
        self.assertEqual(G.charts_to_show({}, all_items), all_items, "na ordem de sempre, o novo fica no lugar dele")


class NowOrder(UnitBase):
    """Os cartões de baixo do Agora, em agora_ordem e agora_ocultos, com as mesmas contas; os dos Gráficos não mudam."""

    def test_os_cartoes_do_agora(self):
        self.assertEqual(list(G.NOW_CARDS), ["cons", "pilhas", "notas", "novas", "bilhetes", "devolver", "garantias", "comodos", "bens", "recentes"],
                         "primeiro o que pede ação; "
                         "1.224.0: as garantias que vencem, que só informam, logo depois; 1.227.0: as pilhas fracas, com os consumíveis; 1.230.0: o que dá para devolver; 1.235.0: os bilhetes para emitir, com o que pede ação")
        self.assertEqual(G.charts_to_show({}, G.NOW_CARDS), list(G.NOW_CARDS))

    def test_a_ordem_e_os_escondidos_do_agora(self):
        out = S.apply_settings({"agora_ordem": ["recentes", "x", "recentes", "comodos"], "agora_ocultos": ["bens", "kpis"]})
        self.assertEqual((out["agora_ordem"], out["agora_ocultos"]), (["recentes", "comodos"], ["bens"]), "só os do Agora, sem repetir")
        self.assertNotIn("graficos_ordem", S.STORE.settings, "a ordem dos Gráficos não muda")
        self.assertEqual(S.apply_settings({"agora_ordem": list(G.NOW_CARDS)})["agora_ordem"], [], "a ordem de sempre fica vazia")
        self.assertEqual(S.apply_settings({"graficos_ordem": ["valor", "kpis"]})["agora_ocultos"], ["bens"], "e a dos Gráficos não mexe na do Agora")
        for bad in (None, "comodos", 5, ["comodos"] * 51):
            self.assertApiError(400, S.apply_settings, {"agora_ordem": bad})
            self.assertApiError(400, S.apply_settings, {"agora_ocultos": bad})


class ReportOrder(UnitBase):
    """Relatorio_ordem e relatorio_ocultos, com as mesmas contas; os números, cada gráfico, onde está o valor e cada lista."""

    def test_os_cartoes_do_relatorio(self):
        self.assertEqual(list(G.REL_CARDS), ["kpis", "acaba", "garantias", "valiosos", "deprec", "valor", "comodos", "bens", "cons"])
        self.assertEqual(G.charts_to_show({}, G.REL_CARDS, "relatorio"), list(G.REL_CARDS))
        self.assertEqual(G.SORT_ORDERS, {"graficos": G.CARD_GRAPHS, "agora": G.NOW_CARDS, "relatorio": G.REL_CARDS})

    def test_a_ordem_e_os_escondidos_do_relatorio(self):
        out = S.apply_settings({"relatorio_ordem": ["comodos", "x", "comodos", "kpis"], "relatorio_ocultos": ["bens", "time"]})
        self.assertEqual((out["relatorio_ordem"], out["relatorio_ocultos"]), (["comodos", "kpis"], ["bens"]), "só os do Relatório, sem repetir")
        self.assertEqual(G.charts_to_show(S.STORE.settings, G.REL_CARDS, "relatorio"),
                         ["comodos", "kpis", "acaba", "garantias", "valiosos", "deprec", "valor", "cons"])
        self.assertFalse({"graficos_ordem", "graficos_ocultos", "agora_ordem", "agora_ocultos"} & set(S.STORE.settings), "as outras telas não mudam")
        S.apply_settings({"graficos_ordem": ["valor"], "graficos_ocultos": ["kpis"]})
        self.assertEqual(G.charts_to_show(S.STORE.settings, G.REL_CARDS, "relatorio")[:2], ["comodos", "kpis"], "nem os Gráficos mexem no Relatório")
        self.assertEqual(S.apply_settings({"relatorio_ordem": list(G.REL_CARDS)})["relatorio_ordem"], [], "a ordem de sempre fica vazia")
        for bad in (None, "comodos", 5, ["comodos"] * 51):
            self.assertApiError(400, S.apply_settings, {"relatorio_ordem": bad})
            self.assertApiError(400, S.apply_settings, {"relatorio_ocultos": bad})


class PreviouslyStoredOrder(unittest.TestCase):
    """Quem já tinha arrastado os cartões do Agora continua com a ordem dele, com os Consumíveis antes dos Cômodos e os dois novos logo depois deles;
    a partir daí, vale o que a pessoa arrastar."""

    def test_a_de_sempre_continua_vazia(self):
        for saves in ([], None, "x", ["comodos", "bens", "cons", "recentes"]):
            self.assertEqual(G.order_now(saves), [], saves)

    def test_os_consumiveis_vao_para_antes_dos_comodos(self):
        self.assertEqual(G.order_now(["recentes", "comodos", "bens", "cons"]), ["recentes", "cons", "pilhas", "notas", "novas", "bilhetes", "devolver", "garantias", "comodos", "bens"])
        self.assertEqual(G.order_now(["bens", "cons", "recentes", "comodos"]), ["bens", "cons", "pilhas", "notas", "novas", "bilhetes", "devolver", "garantias", "recentes", "comodos"], "já estavam antes: ficam onde ele pôs")
        self.assertEqual(G.order_now(["recentes"]), ["recentes", "cons", "pilhas", "notas", "novas", "bilhetes", "devolver", "garantias", "comodos", "bens"], "um que faltava entra na ordem de antes")

    def test_a_arrastada_depois_vale_como_esta(self):
        new_one = ["comodos", "novas", "bilhetes", "notas", "cons", "pilhas", "bens", "recentes"]
        self.assertEqual(G.order_now(new_one), new_one)

    def test_as_pilhas_entram_depois_dos_consumiveis(self):
        """Quem arrastou os cartões antes de existir o das Pilhas fracas continua com a ordem dele."""
        self.assertEqual(G.order_now(["comodos", "novas", "notas", "cons", "bens", "recentes"]), ["comodos", "novas", "bilhetes", "notas", "cons", "pilhas", "bens", "recentes"])
        self.assertEqual(G.order_now(["novas", "comodos"]), ["pilhas", "novas", "bilhetes", "comodos"], "sem os consumíveis na ordem: no começo")

    def test_o_que_da_para_devolver_entra_antes_das_garantias(self):
        """O cartão novo numa ordem já guardada."""
        before = ["novas", "pilhas", "comodos", "garantias", "cons"]
        self.assertEqual(G.order_now(before), ["novas", "bilhetes", "pilhas", "comodos", "devolver", "garantias", "cons"])  # e o da 1.235.0, depois das novidades


if __name__ == "__main__":
    unittest.main()
