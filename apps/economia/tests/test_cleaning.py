"""Os produtos de limpeza que faltam (o cleaning_products.py), a cleanup_missing com o InventarIA, a Reposição e a lista, e a rota /api/integracao/limpeza, que
só o CronologIA usa, com a chave ligada. Dados inventados."""
import json
import sys
import unittest

from support import APP, Scenario
from test_purchases import TODAY, PurchasesViaAPI, _read

if APP not in sys.path:
    sys.path.insert(0, APP)
from services import cleaning_products  # noqa: E402


class Names(unittest.TestCase):
    def test_o_que_e_de_limpeza(self):
        for n in ("Água sanitária 2 L", "Detergente neutro", "Desinfetante lavanda", "Sabão em pó 1,6 kg", "Sabão líquido 3 L", "Amaciante", "Limpador multiuso", "Limpa-vidros",
                  "Esponja de aço", "Esponja", "Saco de lixo 50 L", "Pano de chão", "Vassoura", "Luva de borracha M", "Lava-louças em pó", "Álcool 70%", "Lustra-móveis", "Refil de mop", "Pá de lixo"):
            self.assertTrue(cleaning_products.is_cleaning(n), n)
        for n in ("Sabonete líquido", "Limpador facial", "Esponja de banho", "Escova de dentes", "Álcool em gel", "Pano de prato", "Leite", "Bolo de esponja", "Sacola", "Luva de silicone para forno",
                  "Limpador de para-brisa automotivo", "", None):
            self.assertFalse(cleaning_products.is_cleaning(n), n)

    def test_junta_sem_repetir_e_para_em_12(self):
        cons = [{"nome": "Pastilha para o vaso", "detalhe": "Limpeza", "dura_ate": "2026-11-05"}, {"nome": "Detergente", "dura_ate": "2026-11-20"}, {"nome": "Amaciante", "detalhe": "Limpeza"},
                {"nome": "Ração", "detalhe": "Pets", "dura_ate": "2026-11-01"}]
        is_equal = lambda n, l: next((x for x in l if x.lower() == n.lower()), None)  # noqa: E731
        self.assertEqual(cleaning_products.still_missing(cons, ["Esponja", "Café"], ["esponja", "Vassoura", "Leite"], "2026-11-09", is_equal), ["Pastilha para o vaso", "Esponja", "Vassoura"])
        self.assertEqual(len(cleaning_products.still_missing([], [], [f"Pano de chão {i}" for i in range(20)], "2026-11-09", is_equal)), 12)


class Missing(Scenario):
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY

    def test_o_inventaria_a_reposicao_e_a_lista(self):
        self.S.consumiveis_inventaria = lambda: {"itens": [{"nome": "Desinfetante", "detalhe": "Limpeza", "dura_ate": "2026-11-09"}, {"nome": "Cloro", "detalhe": "Limpeza", "dura_ate": "2026-11-10"}], "aviso": ""}
        cfg = {"lista": ["Leite integral", {"produto": "Água sanitária 2 L"}, "Detergente neutro 500 ml"],
               "reposicao": [{"id": "r1", "nome": "Detergente", "cada": 1, "unidade": "mes", "desde": "2026-10-01"}, {"id": "r2", "nome": "Amaciante", "cada": 1, "unidade": "mes", "desde": "2026-10-28"}],
               "repor": {"inventario": True, "cronologia": True}}
        self.assertEqual(self.S.cleanup_missing(cfg), ["Desinfetante", "Detergente", "Água sanitária 2 L"])
        cfg["repor"] = {"cronologia": True}
        self.assertEqual(self.S.cleanup_missing(cfg), ["Detergente", "Água sanitária 2 L"], "sem os consumíveis ligados, o InventarIA não entra")


class Route(PurchasesViaAPI):
    # só os testes daqui
    for _n in [n for n in dir(PurchasesViaAPI) if n.startswith("test_")]:
        locals()[_n] = None
    del _n

    def test_so_o_cronologia_com_a_chave_ligada(self):
        route = "/api/integracao/limpeza"
        no = (401, {"erro": "O EconomIA recusou. Lá, ligue Mais › Configurações › Opções › Reposição › Remédios e limpeza do CronologIA."})

        def turns_on(**restock):
            cfg = self.asks("GET", "/api/estado")[1]["config"]
            self.assertEqual(self.asks("PUT", "/api/config", dict(cfg, repor=restock, reposicao=[], lista=["Leite", "Água sanitária 2 L"]))[0], 200)
        self.addCleanup(turns_on, inventario=True)
        turns_on(inventario=True)
        self.assertNotIn("limpeza", json.loads(_read(self.S.INTEGRATION_FILE)))
        self.assertEqual(self.ask_for(full_path=route, app="CronologIA"), no)
        turns_on(cronologia=True)
        self.assertEqual(json.loads(_read(self.S.INTEGRATION_FILE))["limpeza"], route)
        self.assertEqual(self.ask_for(full_path=route, app="CronologIA"), (200, {"versao": self.S.VERSION, "produtos": ["Água sanitária 2 L"]}))
        for k in ({"app": "InventarIA"}, {}, {"app": "CronologIA", "key": "errada"}):
            self.assertEqual(self.ask_for(full_path=route, **k), no, k)


del PurchasesViaAPI

if __name__ == "__main__":
    unittest.main()
