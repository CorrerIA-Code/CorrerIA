"""Os produtos de limpeza que faltam (o cleaning_products.py), a limpeza_falta com o InventarIA, a Reposição e a lista, e a rota /api/integracao/limpeza, que
só o CronologIA usa, com a chave ligada. Dados inventados."""
import json
import sys
import unittest

from support import APP, Cenario
from test_purchases import HOJE, ComprasPelaAPI, _ler

if APP not in sys.path:
    sys.path.insert(0, APP)
from services import cleaning_products  # noqa: E402


class Nomes(unittest.TestCase):
    def test_o_que_e_de_limpeza(self):
        for n in ("Água sanitária 2 L", "Detergente neutro", "Desinfetante lavanda", "Sabão em pó 1,6 kg", "Sabão líquido 3 L", "Amaciante", "Limpador multiuso", "Limpa-vidros",
                  "Esponja de aço", "Esponja", "Saco de lixo 50 L", "Pano de chão", "Vassoura", "Luva de borracha M", "Lava-louças em pó", "Álcool 70%", "Lustra-móveis", "Refil de mop", "Pá de lixo"):
            self.assertTrue(cleaning_products.e_de_limpeza(n), n)
        for n in ("Sabonete líquido", "Limpador facial", "Esponja de banho", "Escova de dentes", "Álcool em gel", "Pano de prato", "Leite", "Bolo de esponja", "Sacola", "Luva de silicone para forno",
                  "Limpador de para-brisa automotivo", "", None):
            self.assertFalse(cleaning_products.e_de_limpeza(n), n)

    def test_junta_sem_repetir_e_para_em_12(self):
        cons = [{"nome": "Pastilha para o vaso", "detalhe": "Limpeza", "dura_ate": "2026-11-05"}, {"nome": "Detergente", "dura_ate": "2026-11-20"}, {"nome": "Amaciante", "detalhe": "Limpeza"},
                {"nome": "Ração", "detalhe": "Pets", "dura_ate": "2026-11-01"}]
        igual = lambda n, l: next((x for x in l if x.lower() == n.lower()), None)  # noqa: E731
        self.assertEqual(cleaning_products.faltam(cons, ["Esponja", "Café"], ["esponja", "Vassoura", "Leite"], "2026-11-09", igual), ["Pastilha para o vaso", "Esponja", "Vassoura"])
        self.assertEqual(len(cleaning_products.faltam([], [], [f"Pano de chão {i}" for i in range(20)], "2026-11-09", igual)), 12)


class Falta(Cenario):
    def setUp(self):
        super().setUp()
        self.S.hoje_br = lambda: HOJE

    def test_o_inventaria_a_reposicao_e_a_lista(self):
        self.S.consumiveis_inventaria = lambda: {"itens": [{"nome": "Desinfetante", "detalhe": "Limpeza", "dura_ate": "2026-11-09"}, {"nome": "Cloro", "detalhe": "Limpeza", "dura_ate": "2026-11-10"}], "aviso": ""}
        cfg = {"lista": ["Leite integral", {"produto": "Água sanitária 2 L"}, "Detergente neutro 500 ml"],
               "reposicao": [{"id": "r1", "nome": "Detergente", "cada": 1, "unidade": "mes", "desde": "2026-10-01"}, {"id": "r2", "nome": "Amaciante", "cada": 1, "unidade": "mes", "desde": "2026-10-28"}],
               "repor": {"inventario": True, "cronologia": True}}
        self.assertEqual(self.S.limpeza_falta(cfg), ["Desinfetante", "Detergente", "Água sanitária 2 L"])
        cfg["repor"] = {"cronologia": True}
        self.assertEqual(self.S.limpeza_falta(cfg), ["Detergente", "Água sanitária 2 L"], "sem os consumíveis ligados, o InventarIA não entra")


class Rota(ComprasPelaAPI):
    # só os testes daqui
    for _n in [n for n in dir(ComprasPelaAPI) if n.startswith("test_")]:
        locals()[_n] = None
    del _n

    def test_so_o_cronologia_com_a_chave_ligada(self):
        rota = "/api/integracao/limpeza"
        nao = (401, {"erro": "O EconomIA recusou. Lá, ligue Mais › Configurações › Opções › Reposição › Remédios do CronologIA."})

        def liga(**repor):
            cfg = self.pede("GET", "/api/estado")[1]["config"]
            self.assertEqual(self.pede("PUT", "/api/config", dict(cfg, repor=repor, reposicao=[], lista=["Leite", "Água sanitária 2 L"]))[0], 200)
        self.addCleanup(liga, inventario=True)
        liga(inventario=True)
        self.assertNotIn("limpeza", json.loads(_ler(self.S.INTEGRACAO_ARQ)))
        self.assertEqual(self.pedir(caminho=rota, app="CronologIA"), nao)
        liga(cronologia=True)
        self.assertEqual(json.loads(_ler(self.S.INTEGRACAO_ARQ))["limpeza"], rota)
        self.assertEqual(self.pedir(caminho=rota, app="CronologIA"), (200, {"versao": self.S.VERSAO, "produtos": ["Água sanitária 2 L"]}))
        for k in ({"app": "InventarIA"}, {}, {"app": "CronologIA", "chave": "errada"}):
            self.assertEqual(self.pedir(caminho=rota, **k), nao, k)


del ComprasPelaAPI

if __name__ == "__main__":
    unittest.main()
