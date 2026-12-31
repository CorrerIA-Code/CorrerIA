"""A Memória da IA pelo HTTP, com o servidor de verdade: GET e POST /api/memoria-ia leem e escrevem a lista da casa, que fica na pasta share
(share/familia/memoria_ia.json), fora do app, para todos os apps da família."""
import json
import os
import unittest

from test_api_flows import Server


class AiMemory(Server):
    def test_guardar_listar_e_apagar(self):
        self.assertEqual(self.asks("GET", "/api/memoria-ia"), (200, {"lista": [], "max": 1000}))
        st, r = self.asks("POST", "/api/memoria-ia", {"acao": "nova", "texto": "  O café é   sempre o da marca azul "}, hdr={"X-Remote-User-Display-Name": "Ana"})
        self.assertEqual((st, [(x["texto"], x["app"], x["quem"]) for x in r["lista"]]), (200, [("O café é sempre o da marca azul", "EconomIA", "Ana")]))
        file = os.path.join(self.folder, "familia", "memoria_ia.json")
        self.assertTrue(os.path.exists(file), "na pasta share da casa, ao lado da pasta do app")
        with open(file, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["lista"][0]["texto"], "O café é sempre o da marca azul")
        self.assertEqual(self.asks("POST", "/api/memoria-ia", {"acao": "nova", "texto": " a "}), (400, {"erro": "Escreva o que é para lembrar."}))
        self.assertEqual(self.asks("POST", "/api/memoria-ia", raw=b"")[0], 400, "1.94.13: o corpo vazio é 400")
        st, r = self.asks("POST", "/api/memoria-ia", {"acao": "apagar", "id": r["lista"][0]["id"]})
        self.assertEqual((st, r["lista"]), (200, []))


if __name__ == "__main__":
    unittest.main()
