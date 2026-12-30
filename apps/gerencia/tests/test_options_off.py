"""Com a opção desligada, o servidor também para: as Dicas de economia sem a IA e o acertar sem o Dividir gastos. Dados inventados."""
import json
import unittest
import unittest.mock as mock
from datetime import date

from tests.base import import_server

S = import_server()
from ai import tools_gerencia as F  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402
from tests.test_who_owes import expense, home as split_home  # noqa: E402

SPOTIFY = {"id": "r-sp", "tipo": "despesa", "descricao": "Spotify", "valor": 23.9, "dia": 22, "inicio": "2026-01"}
CHECKED = {"spotify": {"conferido": "2026-10-01", "status": "ok", "url": "https://exemplo.com.br", "planos": [
    {"plano": "Individual", "mensal": 23.9, "anual": 200.0, "moeda": "BRL", "anual_por_mes": False, "trecho_mensal": "R$ 23,90/mês", "trecho_anual": "R$ 200/ano"}]}}


class TipsWithoutTheAI(unittest.TestCase):
    """O preço de cada plano anual é a IA quem confere: sem ela, nada é aberto na internet nem contado."""

    def setUp(self):
        self.home(ia=True)
        self.addCleanup(lambda: S.save(S.empty(), version=False))
        mock.patch.object(S, "read_tips", return_value={"fontes": CHECKED}).start()
        self.conf = mock.patch.object(S, "start_check").start()
        self.addCleanup(mock.patch.stopall)

    def home(self, **options):
        d = S.empty()
        d["recorrencias"] = [dict(SPOTIFY)]
        d["ajustes"].update(options)
        S.save(d, version=False)
        return S.load()

    def asks(self, name, **a):
        return S.use_tool({"nome": name, "argumentos": a, "cliente": "CorrerIA"})["texto"]

    def test_nenhuma_pagina_e_aberta(self):
        with mock.patch.object(S, "tips_hour", return_value=True):
            S.tips_state(self.home(ia=False))
            self.conf.assert_not_called()
            S.tips_state(self.home(ia=True))
        self.conf.assert_called_once_with()

    def test_o_que_a_ia_achou_antes_nao_conta_e_volta_com_ela(self):
        for options in ({"ia": False}, {"dicas": False}):
            d = self.home(**options)
            self.assertEqual(S.valid_tips(d), [], options)
            self.assertNotIn("Spotify", str(S.chat_extras(d)), options)
            self.assertEqual(S.opportunity_inputs(d)["dicas"], [], options)
            self.assertNotIn("plano", json.loads(self.asks("assinaturas"))["assinaturas"][0], options)
        d = self.home()
        self.assertEqual([x["nome"] for x in S.valid_tips(d)], ["Spotify"])
        self.assertIn("Spotify", str(S.chat_extras(d)))

    def test_a_ferramenta_diz_por_que_e_sai_da_lista(self):
        names = lambda d: [f["nome"] for f in definitions.item_list(S.features(d))]  # noqa: E731
        d = self.home(ia=False)
        self.assertIn("A IA está desligada no GerencIA", self.asks("dicas"))
        self.assertNotIn("dicas", names(d))
        self.home(ia=False, dicas=False)
        self.assertIn("As dicas de economia estão desligadas", self.asks("dicas"))
        d = self.home()
        self.assertIn("Spotify", self.asks("dicas"))
        self.assertIn("dicas", names(d))


class SplitOff(unittest.TestCase):
    def test_o_acertar_recusa_e_nada_muda(self):
        d = split_home(expense("jantar", 120), split=False)
        before = json.dumps(d, sort_keys=True)
        with self.assertRaisesRegex(definitions.ToolError, "Dividir gastos está desligado em Mais › Configurações › Opções"):
            F.call_fn("acertar", {"quem_deve": "Beto", "quem_recebe": "Ana"}, d, date(2026, 11, 2))
        self.assertEqual(json.dumps(d, sort_keys=True), before)
        d["ajustes"]["dividir"] = True
        self.assertIn("Acertado", F.call_fn("acertar", {"quem_deve": "Beto", "quem_recebe": "Ana"}, d, date(2026, 11, 2))[0])

    def test_as_duas_saem_da_lista(self):
        names = lambda split: [f["nome"] for f in definitions.item_list(S.features(split_home(split=split)))]  # noqa: E731
        self.assertFalse({"acerto", "acertar"} & set(names(False)))
        self.assertTrue({"acerto", "acertar"} <= set(names(True)))


if __name__ == "__main__":
    unittest.main()
