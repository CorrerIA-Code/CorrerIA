"""A ferramenta identificar_beneficios do CorrerIA (o cartão da tela, no test_screen_benefits). Bancos e pessoas inventados."""
import unittest
import unittest.mock as mock

from tests.base import import_server

S = import_server()


class Tool(unittest.TestCase):
    def setUp(self):
        with S.LOCK:
            d = S.load()
            self.before = {k: d.get(k) for k in ("bancos", "ajustes")}
            d["bancos"] = [{"id": "b-azul", "nome": "Banco Azul", "cor": "#2563EB", "contas": [
                               {"id": "c-ana", "pessoa": "Ana", "cartao": True, "cartao_nivel": "Platinum"},
                               {"id": "c-beto", "pessoa": "Beto", "cartao": False}]},
                           {"id": "b-verde", "nome": "Banco Verde", "contas": [{"id": "c-verde", "pessoa": "", "cartao": True}]}]
            d["ajustes"]["ia"] = True
            S.save(d, version=False)
        self.addCleanup(self.go_back)

    def go_back(self):
        with S.LOCK:
            d = S.load()
            d.update({k: v for k, v in self.before.items() if v is not None})
            S.save(d, version=False)

    def use(self, **a):
        return S.use_tool({"nome": "identificar_beneficios", "argumentos": a, "cliente": "CorrerIA"})["texto"]

    def test_no_catalogo_e_so_pelo_servidor(self):
        f = next(x for x in S.TOOLS if x["nome"] == "identificar_beneficios")
        self.assertFalse(f["grava"])
        self.assertEqual(f["entrada"]["required"], ["conta"])
        with self.assertRaises(LookupError):
            S.toolbox.call_fn("identificar_beneficios", {"conta": "Banco Verde"}, S.load())

    def test_identifica_pela_conta_sem_gravar(self):
        rev = S.load()["rev"]
        t = self.use(conta="banco verde")
        self.assertTrue(t.startswith("Benefícios de Banco Verde, pelo que a IA sabe (confira)"), t)
        self.assertIn("origem: conta:c-verde (Banco Verde)", t)
        self.assertIn("- Sala VIP: 2 (contagem)", t)
        t = self.use(conta="Azul · Ana")
        self.assertIn("origem: conta:c-ana (Banco Azul · Ana)", t)
        self.assertEqual((S.load()["rev"], S.CORRERIA_USAGE["ultimo"]["nome"]), (rev, "identificar_beneficios"), "nada gravado")

    def test_os_erros_dizem_as_contas(self):
        for account, part in (("", "Diga a conta"), ("Banco Roxo", "Conta não encontrada: Banco Roxo"), ("Azul", "Mais de uma conta com «Azul»")):
            with self.assertRaises(ValueError) as cm:
                self.use(conta=account)
            self.assertIn(part, str(cm.exception))
            self.assertIn("As contas: Banco Azul · Ana, Banco Azul · Beto, Banco Verde.", str(cm.exception))
        with S.LOCK:
            d = S.load()
            d["ajustes"]["ia"] = False
            S.save(d, version=False)
        with self.assertRaisesRegex(ValueError, "A IA está desligada"):
            self.use(conta="Banco Verde")

    def test_o_erro_da_ia_passa(self):
        with mock.patch.object(S, "benefits_read", side_effect=ValueError("A IA não sabe os benefícios de Banco Verde.")):
            with self.assertRaisesRegex(ValueError, "não sabe"):
                self.use(conta="Banco Verde")


if __name__ == "__main__":
    unittest.main()
