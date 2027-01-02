"""O CPF na nota: o programa do estado da casa no alto do Comprar agora, o toque que esconde de vez, e a tabela conferida."""
import copy
import unittest

from page_functions import WRITTEN, on_screen
from support import Scenario, category

CEP = "01001-000"


class InvoicePrograms(Scenario):
    def setUp(self):
        super().setUp()
        self.S.write_json(self.S.DATA + "/cep.json", {"01001000": {"cep": CEP, "cidade": "Exemplópolis", "uf": "PR", "em": self.S.now()}})

    def note(self, api, **options):
        return on_screen({"cfg": {"opcoes": options}, "api": api, "run": f"(setMODE('addon'), ({WRITTEN})(invoiceNote()))"})[0]

    def test_o_programa_do_estado_da_casa(self):
        cfg = self.config(cep=CEP)
        here = self.S.invoice_programs.of_house(cfg)
        self.assertEqual((here["uf"], here["nome"]), ("PR", "Nota Paraná"))
        said = self.note({"cpf_na_nota": here})
        for t in ("Peça o CPF na nota: aqui, volta parte do imposto", "Nota Paraná", here["pagina"], "Não mostrar mais"):
            self.assertIn(t, said)

    def test_sem_programa_sem_cep_ou_escondido_nao_ha_linha(self):
        self.assertEqual(self.note({}), "")
        here = self.S.invoice_programs.of_house({"cep": CEP})
        self.assertEqual(self.note({"cpf_na_nota": here}, sem_cpf_nota=True), "")
        self.assertIsNone(self.S.invoice_programs.of_house({"cep": CEP, "opcoes": {"sem_cpf_nota": True}}))
        self.assertIsNone(self.S.invoice_programs.of_house({}))
        self.S.write_json(self.S.DATA + "/cep.json", {"01001000": {"cep": CEP, "uf": "SC", "em": self.S.now()}})
        self.assertIsNone(self.S.invoice_programs.of_house({"cep": CEP}), "o estado que a tabela não tem")
        self.assertEqual(on_screen({"cfg": {"opcoes": {"sem_cpf_nota": True}}, "run": "state.opcoes.sem_cpf_nota"})[0], True)

    def test_a_ia_lembra_no_roteiro(self):
        self.config(cep=CEP, lista=[{"produto": "Café"}], categorias=["mercados"], correria=True)
        self.offers({"versao": 2, "categorias": [category("mercados", [("merc-sol", "Mercado Sol", 0.8)])], "lista": [{"produto": "Café", "precos": {"merc-sol": 10}}]})
        said = self.S.use_tool("roteiro", {"como_vai": "a pé"})
        self.assertIn("Peça o CPF na nota: no estado da casa, volta parte do imposto", said)
        self.assertNotIn("01001", said)

    def test_a_tabela(self):
        data = self.S.TABLES.data("invoice-programs")
        check = self.S.invoice_programs.check_table
        check(data)
        for field, bad in (("uf", "XX"), ("nome", ""), ("volta", "<b>tudo</b>"), ("pagina", "https://exemplo.com/nota"), ("pagina", "http://www.pr.gov.br/"), ("uf", data["programas"][1]["uf"])):
            other = copy.deepcopy(data)
            other["programas"][0][field] = bad
            with self.assertRaises(ValueError, msg=(field, bad)):
                check(other)
        with self.assertRaises(ValueError):
            check({"programas": []})


if __name__ == "__main__":
    unittest.main()
