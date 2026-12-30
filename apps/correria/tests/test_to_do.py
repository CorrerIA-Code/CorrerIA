"""CorrerIA: o quadro pronto «InventarIA: por fazer», com as notas por lançar e as novidades para ler (os dois números que o agora do InventarIA
manda desde a 1.215.0 dele). Sem eles, o quadro não aparece para escolher. Tudo inventado."""
import json
import os
import unittest
import unittest.mock as mock

from tests import base

S = base.import_server()
from tests.base import BOARD as Q  # noqa: E402

NOW_F = [{"nome": "agora", "titulo": "Agora", "descricao": "O que precisa de atenção.", "grava": False, "apaga": False,
            "entrada": {"type": "object", "properties": {}, "additionalProperties": False}}]


def now(notes_list=0, new_list=0, recall=False, cons=0):
    """A resposta do agora do InventarIA, na ordem dele: os recalls, os consumíveis (até 40), as notas (até 4) e as novidades (até 4)."""
    read = [{"texto": n, "detalhe": "novidade: som novo", "tipo": "novidade"} for n in ("Televisão", "Aspirador", "Geladeira", "Notebook")][:new_list]
    if recall:
        read[0] = {"texto": "Televisão", "detalhe": "Recall da fonte", "tom": "atrasado", "tipo": "recall"}
    role = [{"texto": n, "detalhe": "nota por lançar · 24/12/2026", "tipo": "nota"} for n in ("Mercado Sol", "Farmácia Lua", "Padaria Exemplo", "Posto Exemplo")][:notes_list]
    rows = read[:1] * recall + [{"texto": f"Consumível {i}", "detalhe": "acaba amanhã", "tipo": "consumivel"} for i in range(min(40, cons))]
    return {"linhas": rows + role + read[recall:], "total": cons + notes_list + new_list, **({"notas_por_lancar": notes_list} if notes_list else {}),
            **({"novidades_para_ler": new_list} if new_list else {})}


def rows(**k):
    return Q.model_rows("por_fazer", [], {}, {"inventario": S.clear_now(now(**k))})


class TestPending(unittest.TestCase):
    def test_no_catalogo_no_fim_e_com_o_icone(self):
        self.assertIn(("por_fazer", "InventarIA: por fazer", "As notas por lançar e as novidades para ler.", "inventario"), Q.BOARD_MODELS)
        self.assertEqual((Q.VIS["por_fazer"], Q.IC_PAGE["por_fazer"]), ("numeros", "tarefa"))
        self.assertLessEqual(len(Q.BOARD_MODELS) + len(Q.READY_LIST), Q.MAX_LIST_COUNT)
        self.assertIn("por_fazer: 'list-checks'", base.screen_source())

    def test_os_dois_numeros_com_os_nomes(self):
        self.assertEqual(rows(notes_list=2, new_list=1), [
            {"nome": "Notas por lançar", "valor": "2 · Mercado Sol e Farmácia Lua",
             "cartao": {"ic": "nota", "grande": "2", "pequeno": "Mercado Sol e Farmácia Lua"}},
            {"nome": "Novidades", "valor": "1 · Televisão", "cartao": {"ic": "novidade", "grande": "1", "pequeno": "Televisão"}}])
        self.assertEqual([l["valor"] for l in rows(notes_list=3)], ["3 · Mercado Sol, Farmácia Lua e mais\u00a01"], "sem novidades, só as notas")
        self.assertEqual(rows(), [{"nome": "Notas e novidades", "valor": "Em dia", "nada": True}], "o InventarIA em dia")
        self.assertEqual(Q.model_rows("por_fazer", [], {}, {}), [], "o InventarIA fora: sem o quadro")

    def test_o_recall_em_vermelho(self):
        l = rows(new_list=2, recall=True)[0]
        self.assertEqual((l["tom"], l["cartao"]["ic"], l["valor"]), ("atrasado", "recall", "2 · Televisão e Aspirador"))

    def test_os_nomes_vem_tambem_das_linhas_que_nao_cabem(self):
        """Com muitos consumíveis na frente, as notas e as novidades podem passar das NOW_ROWS que o CorrerIA guarda (eram 8)."""
        with mock.patch.object(S, "NOW_ROWS", 8):
            v = S.clear_now(now(notes_list=2, new_list=2, cons=12))
        self.assertEqual({l["tipo"] for l in v["linhas"]}, {"consumivel"})
        self.assertEqual([l["valor"] for l in Q.model_rows("por_fazer", [], {}, {"inventario": v})],
                         ["2 · Mercado Sol e Farmácia Lua", "2 · Televisão e Aspirador"])
        just_the_number = S.clear_now({"linhas": [{"tipo": "nota"}, "lixo"], "total": 3, "notas_por_lancar": 3})
        self.assertEqual(Q._to_do(just_the_number), [{"nome": "Notas por lançar", "valor": "3", "cartao": {"ic": "nota", "grande": "3"}}], "sem os nomes, só o número")

    def test_a_pagina_no_desenho_dos_numeros(self):
        q = {"ligado": True, "listas": [{"id": "por_fazer", "pronta": "por_fazer", "bloco": "dir_baixo", "ligada": True}]}
        p = next(x for x in Q.board_pages(q, [], {}, apps={"inventario": S.clear_now(now(notes_list=1))}) if x["id"] == "por_fazer")
        self.assertEqual((p["titulo"], p["bloco"], p["estilo"], p["vis"], p["ic"]), ("InventarIA: por fazer", "dir_baixo", "proprio", "numeros", "tarefa"))


class TestWithApp(unittest.TestCase):
    """O InventarIA de mentira, com a versão e o que está ligado nele."""
    def setUp(self):
        self.app = base.FakeApp("InventarIA", NOW_F)
        self.addCleanup(self.app.close)
        self.app.route_list["/api/integracao/ferramentas"] = lambda h, c: (200, {"instrucoes": "", "ferramentas": NOW_F}) if h.command == "GET" else \
            (200, {"texto": json.dumps(self.says)})
        self.says = now(notes_list=2, new_list=3, cons=9)
        self.share = base.temp_folder(self)
        for p in (mock.patch.object(S.APPS, "share_dir", self.share), mock.patch.object(S, "TOKEN", "x"), mock.patch.dict(S.APPS._tool_def, clear=True),
                  mock.patch.dict(S.APPS._failures, clear=True), mock.patch.dict(S._apps_cache, t=0.0, v=None, indo=False)):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(lambda: S.APPS.item_list(force=True))

    def publish(self, version="1.215.0", **features):
        self.app.publish(self.share, "inventario", features=features or None)
        file = os.path.join(self.share, "inventario", "correria.json")
        with open(file, encoding="utf-8") as f:
            d = json.load(f)
        with open(file, "w", encoding="utf-8") as f:
            json.dump(dict(d, versao=version), f)
        S.APPS.item_list(force=True)

    def model(self):
        return next(m for m in S.board_models() if m["tipo"] == "por_fazer")

    def test_aparece_para_escolher_so_com_os_numeros(self):
        S.APPS.item_list(force=True)
        self.assertEqual((self.model()["disponivel"], self.model()["fora"]), (False, True), "sem o InventarIA")
        self.publish()
        m = self.model()
        self.assertEqual((m["disponivel"], m["porque"], "fora" in m), (True, "", False))
        self.assertFalse(S.board_disabled("por_fazer"))
        self.publish(version="1.214.3")
        self.assertEqual((self.model()["porque"], self.model()["fora"]), ("Atualize o InventarIA.", True), "a versão de antes não manda os números")
        self.publish(version="1.222.3", areas=False, consumiveis=False, novidades=False)
        self.assertEqual((self.model()["porque"], self.model()["fora"]), ("Desligado no InventarIA.", True))
        for turns_on in ("areas", "consumiveis", "novidades"):  # as notas são dos itens da casa e dos consumíveis; as novidades, delas
            self.publish(**{k: k == turns_on for k in ("areas", "consumiveis", "novidades")})
            self.assertTrue(self.model()["disponivel"], turns_on)
        # os outros quadros prontos do InventarIA seguem à vista, com o porquê, como sempre
        self.assertNotIn("fora", next(x for x in S.board_models() if x["tipo"] == "garantias"))

    def test_o_quadro_de_ponta_a_ponta(self):
        """O outros se perdia no guardado, e o «E mais» do Consumíveis e garantias contava as notas e as novidades."""
        self.publish()
        q = S.clear({"ligado": True, "listas": [{"id": t, "pronta": t, "ligada": True} for t in ("por_fazer", "estoque")]})
        pgs = {p["id"]: [l["nome"] + ": " + l["valor"] for l in p["linhas"]] for p in S._board_of(q, [], {}) if "linhas" in p}
        self.assertEqual(pgs["por_fazer"], ["Notas por lançar: 2 · Mercado Sol e Farmácia Lua", "Novidades: 3 · Televisão, Aspirador e mais\u00a01"])
        self.assertEqual(pgs["estoque"][-1], "E mais 2: ", "9 consumíveis: 7 e mais 2, sem as 2 notas e as 3 novidades na conta")
        self.publish(version="1.200.0")
        self.assertNotIn("por_fazer", {p["id"] for p in S._board_of(q, [], {})}, "um InventarIA de antes: sem a página")

    def test_a_ia_so_oferece_com_os_numeros(self):
        with mock.patch.object(S, "board_states", lambda: ([], {})), mock.patch.object(S, "exposed_assist", lambda: None), \
                mock.patch.object(S, "energy_board", lambda est: []), mock.patch.object(S, "weather_forecast", lambda est: None), \
                mock.patch.object(S, "load_config", lambda: dict(S._config_of({}), quadros_on=True)):
            self.publish()
            self.assertIn("InventarIA: por fazer (As notas por lançar", S.board_text())
            self.publish(version="1.200.0")
            self.assertNotIn("InventarIA: por fazer", S.board_text())


class TestPreview(unittest.TestCase):
    def test_sem_nada_mostra_o_exemplo(self):
        p = S.board_sample({"id": "por_fazer", "pronta": "por_fazer", "ligada": True}, "por_fazer")
        self.assertEqual([(l["nome"], l["valor"]) for l in p["linhas"]], [("Notas por lançar", "2 · Mercado Exemplo e Farmácia Exemplo"),
                                                                       ("Novidades", "4 · Televisão, Aspirador e mais\u00a02")])
        self.assertTrue(p["exemplo"])


if __name__ == "__main__":
    unittest.main()
