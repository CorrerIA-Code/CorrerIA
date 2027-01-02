"""Busca de preços e Lojas com uma pergunta só cada (O que sobra H; O que dá para simplificar 100 e 102): quanto a IA lê, a busca direta sempre valendo e o
Manter as lojas em dia. O que a casa já tinha escolhido continua valendo."""
import os
import unittest

from page_functions import HAS_NODE, on_screen
from support import Scenario


class OneQuestion(Scenario):
    def uses(self, tool, **a):
        return self.S.use_tool(tool, a, "Claude")

    def test_os_niveis(self):
        S = self.S
        for cfg, level in (({}, "normal"), ({"opcoes": {"folhetos": False, "encartes_auto": False, "itens_sem_preco": False}}, "nada"), ({"opcoes": {"itens_sem_preco": False}}, "pouco"),
                           ({"opcoes": {"folheto_paginas": 0, "folhetos_busca": 0, "encartes_busca": 0}}, "tudo"), ({"opcoes": {"folhetos_busca": 6}}, "seu")):
            self.assertEqual(S.reading_level(cfg), level)

    @unittest.skipUnless(HAS_NODE, "sem o Node para rodar a página")
    def test_a_tela_tem_os_mesmos(self):
        self.assertEqual(on_screen({"cfg": {}, "run": "READ_LEVELS"})[0], self.S.READING)
        for o in ({}, {"folhetos_busca": 6}, {"itens_sem_preco": False}, {"folheto_paginas": 0, "folhetos_busca": 0, "encartes_busca": 0}):
            self.assertEqual(on_screen({"cfg": {"opcoes": o}, "run": "readingLevel(state.opcoes)"})[0], self.S.reading_level({"opcoes": o}), o)

    def test_a_ferramenta_muda_tudo_junto(self):
        self.config(correria=True, opcoes={"folhetos_busca": 6})
        self.assertIn("a IA lê nada", self.uses("mudar_opcoes", leitura_da_ia="nada"))
        cfg = self.S.load_config()
        self.assertEqual((self.S.reading_level(cfg), self.S.option("folhetos", cfg), self.S.read_limit("folhetos_busca", cfg)), ("nada", False, 3))
        with self.assertRaisesRegex(self.S.ToolError, "nada, pouco, normal ou tudo"):
            self.uses("mudar_opcoes", leitura_da_ia="muito")

    def test_a_busca_direta_vale_sempre(self):
        """O desligado de antes não deixa mais a casa sem a maior parte dos preços."""
        self.config(correria=True, opcoes={"lojas_diretas": False})
        self.assertTrue(self.S.option("lojas_diretas", self.S.load_config()))
        with self.assertRaisesRegex(self.S.ToolError, "vale sempre"):
            self.uses("mudar_opcoes", lojas_diretas=False)

    def test_as_lojas_em_dia(self):
        """Ligado de início, uma vez por mês; o Nunca de antes era o de início; os dias que a casa pôs valem; desligado, só pelo botão."""
        S = self.S
        for cfg, days in (({"cep": "01001-000"}, (30, 30)), ({"lojas_cada": 0, "ben_cada": 0}, (30, 30)), ({"lojas_cada": 7, "ben_cada": 90}, (7, 90)), ({"lojas_em_dia": False, "lojas_cada": 7}, (0, 0))):
            self.assertEqual((S.each_store(cfg), S.ben_each(cfg)), days, cfg)
        self.config(correria=True)
        self.assertIn("só quando pedido", self.uses("mudar_opcoes", encontrar_lojas_a_cada_dias=0))
        self.assertEqual(S.each_store(S.load_config()), 0)
        self.uses("mudar_opcoes", encontrar_lojas_a_cada_dias=15)
        self.assertEqual((S.each_store(S.load_config()), S.load_config()["lojas_em_dia"]), (15, True))

    @unittest.skipUnless(HAS_NODE, "sem o Node para rodar a página")
    def test_um_aviso_so(self):
        """Quem recebia só o aviso dos benefícios continua recebendo."""
        got = on_screen({"cfg": {"ben_aviso": True, "ben_para": ["person.ana"]}, "run": "[state.lojas_em_dia, state.lojas_cada, state.lojas_aviso, state.ben_aviso, state.lojas_para, state.ben_para]"})[0]
        self.assertEqual(got, [True, 30, True, True, ["person.ana"], ["person.ana"]])


@unittest.skipUnless(HAS_NODE, "sem o Node para rodar a página")
class AskedOnce(Scenario):
    """O que dá para simplificar 101: o Dura quanto tempo? só na primeira compra; depois, o aviso diz quando volta, com o Mudar. E o CorrerIA, sobra I."""

    def after(self, cfg, more=""):
        run = "(function(){ %s changeList(function(){ purchaseToday([state.lista[0]]); return 'Comprado: Sabão'; }); return [!!RESTOCK_COMP, TOAST_MORE.map(function(x){ return x.rot; })]; })()" % more
        return on_screen({"cfg": cfg, "run": run})[0]

    def test_o_que_ja_tem_os_dias_nao_pergunta(self):
        known = {"lista": [{"produto": "Sabão"}], "reposicao": [{"id": "a1", "nome": "Sabão", "cada": 30, "unidade": "dia", "desde": "2026-01-01"}]}
        self.assertEqual(self.after(known), [False, ["Mudar"]])
        self.assertEqual(self.after({"lista": [{"produto": "Sabão"}]}), [False, []])

    def test_o_correria_liga_sozinho_na_casa_nova(self):
        """Sem escolha, vale o que há na casa; o desligado à mão fica desligado."""
        S = self.S
        self.assertFalse(S.correria_is_enabled({}))
        folder = os.path.join(S.SHARE_HOME, "correria")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "central.json"), "w", encoding="utf-8") as f:
            f.write("{}")
        self.assertEqual([S.correria_is_enabled(c) for c in ({}, {"correria": False}, {"correria": True})], [True, False, True])


class TurnsOnAlone(Scenario):
    """O que sobra G: o Já tem em casa e O mesmo remédio ligam sozinhos quando há o que mostrar; o desligado à mão fica desligado."""

    def test_so_com_o_que_mostrar(self):
        S = self.S
        on = lambda cfg: (S.restock_enabled(cfg, "casa"), S.restock_enabled(cfg, "generico"))  # noqa: E731
        medicine = {"lista": [{"produto": "Losartana 50 mg"}], "repor": {"casa": False, "generico": False}}
        self.assertEqual(on({"lista": [{"produto": "Arroz 5 kg"}]}), (False, False))
        self.assertEqual(on(medicine), (False, True))
        folder = os.path.join(S.SHARE_HOME, "inventario")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "integracao.json"), "w", encoding="utf-8") as f:
            f.write('{"app": "inventario"}')
        self.assertEqual(on(medicine), (True, True))
        self.config(correria=True, **medicine)
        S.use_tool("mudar_opcoes", {"ja_tem_em_casa": False, "remedio_mais_barato": False}, "Claude")
        self.assertEqual(on(S.load_config()), (False, False))


if __name__ == "__main__":
    unittest.main()
