"""A Reposição dentro de cada item (92): a linha Volta a cada, o nome que se corrige, o ritmo da casa (76), o que entra na lista sozinho (16), a última vez e as
sugestões do que a casa compra sempre. Casa inventada."""
import random
import unittest
from datetime import datetime, timedelta

from page_functions import HAS_NODE, on_screen
from support import Scenario

TODAY = "2026-11-02"


def day(n, start=TODAY):
    return (datetime.strptime(start, "%Y-%m-%d") + timedelta(days=n)).strftime("%Y-%m-%d")


class InServer(Scenario):
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY

    def house(self, items, entries=(), **kw):
        self.config(**{"lista": items, "reposicao": list(entries), "correria": True, **kw})

    def uses(self, tool, **a):
        return self.S.use_tool(tool, a, "Claude")

    def entry(self):
        return self.S.load_config()["reposicao"][0]

    def test_o_valor_do_meio_e_nao_a_media(self):
        """Uma compra fora do comum não puxa a conta, e a que levou 2 conta pela metade."""
        measured = self.S.measured
        self.assertEqual(measured({"compras": [day(-120), day(-100), day(-20), day(0)]}), 20, "20, 80 e 20 dias")
        self.assertEqual(measured({"compras": [day(-60), day(-20), day(0)], "levou": {day(-60): {"n": 2}}}), 20)
        self.assertIsNone(measured({"compras": [day(-30), day(0)]}), "duas compras ainda não dizem")
        self.assertEqual(measured({"compras": [day(-2000), day(-1000), day(0)]}), 365)

    def test_depois_de_tres_compras_vale_o_tempo_de_verdade(self):
        self.house([{"produto": "Sabão em pó", "compras": [day(-38), day(-19)]}], [{"id": "aaaa1", "nome": "Sabão em pó", "cada": 30, "unidade": "dia", "desde": day(-19), "ritmo": True}])
        self.assertIn(f"volta em {self.S.br_date(day(19))}", self.uses("comprei", produto="Sabão em pó"))
        self.assertEqual({k: self.entry()[k] for k in ("cada", "unidade", "medido")}, {"cada": 19, "unidade": "dia", "medido": True})
        self.assertIn("a cada 19 dias, pelas últimas compras", self.uses("reposicao"))
        self.uses("comprei", produto="Sabão em pó", desfazer=True)
        self.assertEqual((self.entry()["cada"], self.entry().get("medido")), (30, None), "o Desfazer devolve o A cada")

    def test_o_prazo_certo_e_o_de_antes_ficam_com_o_numero(self):
        self.house([{"produto": "Filtro de água", "compras": [day(-38), day(-19)]}], [{"id": "aaaa1", "nome": "Filtro de água", "cada": 90, "unidade": "dia", "desde": day(-19)}])
        self.uses("comprei", produto="Filtro de água")
        self.assertEqual(self.entry()["cada"], 90, "o que já estava na Reposição continua com os mesmos dias")

    def test_a_linha_volta_a_cada_pela_ia(self):
        self.house([{"produto": "Ração Rex", "compras": []}])
        self.assertEqual(self.uses("mudar_item", produto="Ração Rex", volta_a_cada=40), f"Ração Rex: volta a cada 40 dias, a próxima em {self.S.br_date(day(40))}.")
        self.uses("mudar_item", produto="Ração Rex", volta_a_cada=2, unidade="meses")
        self.assertEqual([(r["nome"], r["cada"], r["unidade"]) for r in self.S.load_config()["reposicao"]], [("Ração Rex", 2, "mes")], "uma só, e não outra com os dias novos")
        self.assertEqual(self.uses("mudar_item", produto="Ração Rex", volta_a_cada=0), "Ração Rex: não volta mais sozinho.")
        self.assertEqual(self.S.load_config()["reposicao"], [])

    def test_mudar_o_nome_leva_as_compras_e_a_reposicao(self):
        """Erro 89 e a 17 das outras telas."""
        self.house([{"produto": "Leite", "compras": [day(-9), day(-2)], "qtd": 3}, {"produto": "Café"}],
                   [{"id": "aaaa1", "nome": "Leite da casa", "item": "Leite", "cada": 7, "unidade": "dia", "desde": day(-2)}])
        self.assertEqual(self.uses("mudar_item", produto="Leite", novo_nome="Leite Lume 1 L"), "Leite: agora é Leite Lume 1 L, com as mesmas compras.")
        item = self.S.load_config()["lista"][0]
        self.assertEqual((item["produto"], item["compras"], item["qtd"]), ("Leite Lume 1 L", [day(-9), day(-2)], 3))
        self.assertEqual(self.entry()["item"], "Leite Lume 1 L")
        with self.assertRaisesRegex(self.S.ToolError, "já está na lista"):
            self.uses("mudar_item", produto="Leite Lume 1 L", novo_nome="café")

    def test_o_ligado_com_outro_nome_recomeca_na_compra(self):
        self.house([{"produto": "Omo 1 kg", "compras": []}], [{"id": "aaaa1", "nome": "Sabão em pó", "item": "Omo 1 kg", "cada": 30, "unidade": "dia", "desde": day(-31)}])
        self.uses("comprei", produto="Omo 1 kg")
        self.assertEqual(self.entry()["desde"], TODAY)

    def test_a_ultima_vez(self):
        self.house([])
        self.assertIn(f"volta em {self.S.br_date(day(87))}", self.uses("repor", item="Filtro de água", a_cada=90, ultima_vez=day(-3), no_ritmo_da_casa=False))
        with self.assertRaisesRegex(self.S.ToolError, "ultima_vez"):
            self.uses("repor", item="Filtro de água", a_cada=90, ultima_vez=day(3))

    def test_entra_na_lista_sozinho_uma_vez(self):
        entries = [{"id": "aaaa1", "nome": "Café Lume", "cada": 10, "unidade": "dia", "desde": day(-10), "entra": True},
                   {"id": "bbbb2", "nome": "Ração Rex", "cada": 10, "unidade": "dia", "desde": day(-12)}]
        self.house([], entries)
        self.S.due_on_the_spot()
        cfg = self.S.load_config()
        self.assertEqual([(i["produto"], i["origem"]) for i in cfg["lista"]], [("Café Lume", "auto")], "só o que a casa marcou")
        self.uses("tirar_da_lista", produto="Café Lume")
        rev = self.S.load_config()["rev"]
        self.S.due_on_the_spot()
        self.assertEqual((self.S.load_config()["lista"], self.S.load_config()["rev"]), ([], rev), "quem tirou não o vê voltar no minuto seguinte")
        self.uses("mudar_opcoes", reposicao_entra_sozinha=True)
        self.S.due_on_the_spot()
        self.assertEqual([i["produto"] for i in self.S.load_config()["lista"]], ["Ração Rex"])
        self.uses("comprei", produto="Ração Rex")
        self.assertNotIn("origem", self.S.load_config()["lista"][0], "o «entrou sozinho» era daquela vez")

    def test_desligado_nada_entra(self):
        self.house([], [{"id": "aaaa1", "nome": "Café Lume", "cada": 10, "unidade": "dia", "desde": day(-10)}])
        rev = self.S.load_config()["rev"]
        self.S.due_on_the_spot()
        self.assertEqual(self.S.load_config()["rev"], rev)


@unittest.skipUnless(HAS_NODE, "sem o Node")
class OnScreen(Scenario):
    def setUp(self):
        super().setUp()
        self.today = self.S.today_br()

    def test_o_ritmo_medido_e_o_mesmo(self):
        rnd, items = random.Random(76), []
        for k in range(120):
            days = sorted({day(-rnd.randint(0, 200), self.today) for _ in range(rnd.randint(1, 9))})
            items.append({"produto": f"Coisa {chr(65 + k // 26)}{chr(97 + k % 26)}x", "compras": days, "levou": {d: {"n": rnd.randint(2, 4)} for d in days if rnd.random() < 0.3}})
        cfg = self.config(lista=items)
        measured = on_screen({"cfg": cfg, "run": "state.lista.map(measuredDays)"})[0]
        self.assertEqual(measured, [self.S.measured(i) or 0 for i in items])
        self.assertGreater(sum(map(bool, measured)), 60)

    def test_a_tela_guarda_os_campos_e_liga_o_item(self):
        entry = {"id": "aaaa1", "nome": "Sabão em pó", "item": "Omo 1 kg", "cada": 30, "unidade": "dia", "desde": day(-40, self.today), "ritmo": True, "entra": True, "entrou": day(-10, self.today)}
        cfg = self.config(lista=[{"produto": "Omo 1 kg", "origem": "auto", "compras": [day(-60, self.today), day(-40, self.today), day(-20, self.today)]}], reposicao=[entry], repor={"entra": True})
        run = """(function(){ var it = state.lista[0], r = repFromName('Omo 1 kg', null), kept = backup(state.reposicao[0]), auto = it.origem; renameItem(it, 'Omo 2 kg');
          purchaseToday([it]); return [kept, r.id, auto, state.repor.entra, r.item, r.cada, r.medido, it.origem || null]; })()"""
        kept, found, auto, every, linked, each, measured, origin = on_screen({"cfg": cfg, "run": run})[0]
        self.assertEqual(kept, entry)
        self.assertEqual((found, auto, every, linked, each, measured, origin), ("aaaa1", "auto", True, "Omo 2 kg", 20, True, None))

    def test_as_sugestoes_do_que_a_casa_compra(self):
        days = [day(-n, self.today) for n in (40, 30, 20)]
        cfg = self.config(lista=[{"produto": "Sabão em pó", "compras": days}, {"produto": "Café", "compras": days[:2]}], historico=[{"produto": "Ração Rex", "compras": [*days, self.today], "saiu": self.today}],
                          reposicao=[])
        run = "(function(){ var before = suggestions(); takeSuggestion('Sabão em pó'); return [before, suggestions().length, backup(state.reposicao[0])]; })()"
        before, left, entry = on_screen({"cfg": cfg, "run": run})[0]
        self.assertEqual([(x["nome"], x["dias"]) for x in before], [("Ração Rex", 10), ("Sabão em pó", 10)], "a mais comprada primeiro; o café só tem duas compras")
        self.assertEqual((left, entry["cada"], entry["desde"], entry["ritmo"]), (1, 10, days[2], True))

    def test_a_data_da_ultima_vez(self):
        run = "['5/12/2026', '05/12', '31/02/2026', '01/01/2999', 'ontem', ''].map(readDate)"
        got = on_screen({"cfg": self.config(), "run": run})[0]
        self.assertEqual([got[0], got[2:]], ["2026-12-05", ["", "", "", ""]])
        self.assertTrue(got[1].endswith("-12-05") and got[1] <= self.today)


if __name__ == "__main__":
    unittest.main()
