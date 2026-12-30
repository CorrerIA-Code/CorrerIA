"""Novas etapas de rondas (voos, preco_mercado, cotas, gostos) e novos quadros (atencao, amados)."""
import json
import os
import sys
import unittest

APP = os.path.join(os.path.dirname(__file__), "..", "app")
if APP not in sys.path:
    sys.path.insert(0, APP)

from tests.base import BOARD as board  # noqa: E402
from services import rounds  # noqa: E402


class TestRounds146(unittest.TestCase):
    def test_quatro_etapas_novas_no_catalogo_e_nas_rondas(self):
        by_id = {e["id"]: e for e in rounds.MORE["mais"]["etapas"]}
        for eid in ("voos", "preco_mercado", "cotas", "gostos"):
            self.assertIn(eid, by_id)
            self.assertIn(by_id[eid]["grupo"], rounds.EMPTY)
        self.assertEqual(rounds.needs_all(by_id["voos"]), ("cronologia_voos",))
        self.assertEqual(rounds.needs_all(by_id["preco_mercado"]), ("inventario_preco_mercado", "inventario_vendas", "inventario_buscar_itens"))
        self.assertEqual(rounds.needs_all(by_id["cotas"]), ("correria_cotas",))
        self.assertEqual(rounds.needs_all(by_id["gostos"]), ("inventario_gosto_consumivel", "inventario_amados_e_odiados"))

        p = {rid: [e["id"] for e in r["etapas"]] for rid, r in rounds.DEFAULT.items()}
        self.assertEqual(p["viagem"][p["viagem"].index("ferias") + 1:][:2], ["documentos", "voos"])
        self.assertEqual(p["patrimonio"][p["patrimonio"].index("a_venda") + 1], "preco_mercado")
        self.assertEqual(p["revisao"][-1], "cotas")
        self.assertEqual(p["chegada"][p["chegada"].index("consumivel") + 1], "gostos")

        self.assertEqual(rounds.empty("revisao", "cotas", 0), "Todos os limites estão folgados.")
        self.assertEqual(rounds.empty("viagem", "voos", 0), "Nenhum voo acompanhado.")
        self.assertEqual(rounds.empty("chegada", "gostos", 0), "Nenhum item amado ou odiado ainda.")
        self.assertEqual(rounds.empty("patrimonio", "preco_mercado", 0), "Nenhum item para pesquisar preço de mercado.")


class TestBoards146(unittest.TestCase):
    def test_catalogo_vis_ic_e_so_com(self):
        self.assertIn("atencao", board.MODEL)
        self.assertIn("amados", board.MODEL)
        self.assertEqual(board.VIS["atencao"], "lista")
        self.assertEqual(board.VIS["amados"], "estado")
        self.assertEqual(board.IC_PAGE["atencao"], "aviso")
        self.assertEqual(board.IC_PAGE["amados"], "consumivel")
        self.assertEqual(board.ONLY_WITH["amados"], "inventario.consumiveis")
        self.assertEqual(board.EXTRAS["amados"], (("inventario", "amados_e_odiados", {}),))
        self.assertLessEqual(len(board.BOARD_MODELS) + len(board.READY_LIST), board.MAX_LIST_COUNT)

    def test_as_etapas_de_filmes_e_series_saem_sem_os_dois(self):
        stages = {e["id"]: e for r in (*rounds.MORE.values(), *rounds.DEFAULT.values()) for e in r["etapas"]}
        for films, series, there in ((True, True, True), (False, True, True), (True, False, True), (False, False, False)):
            item_list = [{"app": "odisseia", "recursos": {"filmes": films, "series": series}}]
            for stage in ("quero_ver", "novo_titulo"):
                self.assertIs(rounds.is_valid(stages[stage]["so_com"], set(), item_list), there, (stage, films, series))
        self.assertTrue(rounds.is_valid(stages["quero_ver"]["so_com"], set(), [{"app": "odisseia"}]), "o OdisseIA que não diz")

    def test_as_etapas_do_que_esta_desligado_saem(self):
        """O E2 da passada das rondas: cada etapa depende da opção certa do módulo."""
        stages = {e["id"]: e.get("so_com") for r in (*rounds.MORE.values(), *rounds.DEFAULT.values()) for e in r["etapas"]}
        want = {"sem_categoria": "memoria.categorias", "hoje": "resolvia.prazos", "semana": "resolvia.prazos", "sem_prazo": "resolvia.prazos", "paradas": "resolvia.prazos", "tarefas": "resolvia.prazos",
                "quero_jogar": "odisseia.jogos", "jogos_alta": "odisseia.jogos", "quero_ler": "odisseia.livros", "quem_viu": "odisseia.historico", "externos": "resolvia.externos"}
        self.assertEqual({k: stages[k] for k in want}, want)
        self.assertEqual((board.ONLY_WITH["garantias"], board.ONLY_WITH["atrasadas"]), ("inventario.garantia", "resolvia.prazos"))

    def test_atencao_agrega_atrasados_dos_apps(self):
        self.assertEqual(board._attention({}), [])
        apps_ok = {
            "cronologia": {"linhas": [{"texto": "Vitamina D", "detalhe": "20:00", "tom": "hoje", "tipo": "remedio"}], "total": 1},
            "resolvia": {"linhas": [], "total": 0},
        }
        self.assertEqual(board._attention(apps_ok), [board._nothing("Tudo em dia agora")])

        apps_behind = {
            "cronologia": {"linhas": [
                {"texto": "Lecitina", "detalhe": "08:00", "tom": "atrasado", "tipo": "remedio"},
                {"texto": "Regar plantas", "detalhe": "ontem", "tom": "atrasado", "tipo": "rotina"},
                {"texto": "Dentista", "detalhe": "16:00", "tom": "hoje", "tipo": "evento"},
            ], "total": 3},
            "gerencia": {"linhas": [{"texto": "Conta de água", "detalhe": "venceu há 2 dias", "tom": "atrasado", "tipo": "conta"}], "total": 1},
            "resolvia": {"linhas": [{"texto": "Trocar filtro", "detalhe": "há 3 dias", "tom": "atrasado", "tipo": "tarefa"}], "total": 1},
        }
        ls = board._attention(apps_behind)
        self.assertTrue(ls[0]["destaque"])
        self.assertEqual(ls[0]["valor"], "4 atrasados")
        self.assertEqual(ls[0]["tom"], "atrasado")
        self.assertEqual([x["nome"] for x in ls[1:]], ["Lecitina", "Regar plantas", "Conta de água", "Trocar filtro"])
        self.assertEqual(ls[1]["cartao"]["ic"], "remedio")
        self.assertIn("CronologIA", ls[1]["valor"])

    def test_amados_e_odiados(self):
        self.assertEqual(board._loved(None), [])
        self.assertEqual(board._loved(json.dumps({"amados": [], "odiados": []})), [board._nothing("Nenhum item amado ou odiado ainda")])
        raw = json.dumps({
            "amados": [
                {"nome": "Café Especial", "por_que": "aroma forte"},
                {"nome": "Sabão Antigo", "arquivado": True},
            ],
            "odiados": [{"nome": "Detergente X", "por_que": "muito ralo"}],
            "marcas_e_produtos_amados": [{"tipo": "marca", "nome": "Marca Boa"}],
            "marcas_e_produtos_odiados": [{"tipo": "marca", "nome": "Marca Ruim"}],
        })
        ls = board._loved(raw)
        self.assertEqual(ls[0], {"nome": "Gostos da casa", "valor": "2 amados · 2 odiados", "destaque": True})
        names = [x["nome"] for x in ls[1:]]
        self.assertEqual(names, ["Café Especial", "Marca Boa", "Detergente X", "Marca Ruim"])
        self.assertEqual(ls[1]["tom"], "hoje")
        self.assertEqual(ls[3]["tom"], "atrasado")

    def test_paginas_renderiza_atencao_e_amados(self):
        q = {"ligado": True, "listas": [
            {"id": "atencao", "nome": "Atenção agora", "pronta": "atencao", "bloco": "esq_baixo", "ligada": True, "sensores": []},
            {"id": "amados", "nome": "Amados e odiados", "pronta": "amados", "bloco": "dir_baixo", "ligada": True, "sensores": []},
        ]}
        apps = {
            "cronologia": {"linhas": [{"texto": "Lecitina", "detalhe": "08:00", "tom": "atrasado", "tipo": "remedio"}], "total": 1},
            "inventario:amados_e_odiados": json.dumps({"amados": [{"nome": "Café"}], "odiados": [{"nome": "Sabão"}]}),
        }
        pgs = {p["id"]: p for p in board.board_pages(q, [], apps=apps)}
        self.assertEqual((pgs["atencao"]["vis"], pgs["atencao"]["ic"]), ("lista", "aviso"))
        self.assertEqual((pgs["amados"]["vis"], pgs["amados"]["ic"]), ("estado", "consumivel"))

    def test_cotas_notebook_periodo_total(self):
        ls = board._quotas([{"app": "CorrerIA", "apis": [
            {"nome": "Gemini Notebook", "periodo": "total", "usadas": 42, "limite": 50, "restam": 8, "real": False},
            {"nome": "Chaves · Pesquisas (EconomIA)", "periodo": "dia", "usadas": 12, "limite": 30, "restam": 18, "real": True},
        ]}])
        self.assertEqual(ls[1]["nome"], "Gemini Notebook · CorrerIA")
        self.assertEqual(ls[1]["valor"], "42 de 50 fontes · restam 8")
        self.assertEqual(ls[1]["tom"], "atrasado")
        self.assertEqual(ls[2]["nome"], "Chaves · Pesquisas (EconomIA) · CorrerIA")
        self.assertEqual(ls[2]["valor"], "12 de 30 · restam 18 hoje")


if __name__ == "__main__":
    unittest.main()
