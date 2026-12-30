"""A lista oficial que vem com o app, a conferência pelo código de barras e pelo nome com a dose, e o que a página, a Conversa e o CorrerIA recebem. A casa
e as lojas são inventadas; os códigos são os da lista oficial. Quem lê o PDF é o robô (shared/tests/test_tables_robot.py)."""
import os
import sys
import unittest

from support import Cenario
from test_api_routes import Rotas

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "app"))
from services import farmacia_popular as F, official_tables  # noqa: E402

LOSARTANA, METFORMINA_AP = "7891317425869", "7891721013201"


class Conferencia(unittest.TestCase):
    def casa(self, *nomes):
        self.assertEqual([n for n in nomes if not F.confere(n)], [])

    def nao_casa(self, *nomes):
        self.assertEqual([n for n in nomes if F.confere(n)], [])

    def test_a_lista_de_dentro_do_app(self):
        d = official_tables.TABLES.data("popular-pharmacy")
        codigos = [c for r in d["remedios"] for c in r["codigos"]]
        self.assertEqual((d["mes"], len(d["remedios"]), len(codigos), len(set(codigos))), ("2026-10", 41, 656, 656))
        self.assertEqual(F.mes_da_lista(), "outubro de 2026")
        for r in d["remedios"]:  # cada remédio da lista se reconhece pelo próprio nome
            self.assertIn(r["para"], (F.confere(r["nome"]) or {"para": ""})["para"], r["nome"])

    def test_pelo_codigo_de_barras(self):
        self.assertEqual(F.confere("Caixinha azul", LOSARTANA), {"nome": "Losartana potássica 50 mg", "para": "hipertensão", "codigo": True})
        self.assertEqual(F.confere("", "0" + METFORMINA_AP)["nome"], "Cloridrato de metformina 500 mg, ação prolongada")
        self.assertIsNone(F.confere("Losartana 50 mg", "7891000100103"), "o código decide: este não está na lista")
        self.assertTrue(F.confere("Losartana 50 mg", "sem número"))

    def test_pelo_nome_com_a_dose(self):
        self.assertEqual(F.confere("Losartana 50 mg"), {"nome": "Losartana potássica 50 mg", "para": "hipertensão", "codigo": False})
        self.casa("LOSARTANA POTÁSSICA 50MG C/30 CP", "Losartana potássica 50 mg 30 comprimidos Lume", "Metformina 850mg", "Metformina 0,5 g",
                  "Cloridrato de metformina 500 mg XR", "Levodopa + benserazida 100/25 mg", "Levodopa 250 mg + Carbidopa 25 mg 30 comp", "Salbutamol 100 mcg/dose",
                  "Salbutamol 100 mcg spray 200 doses", "Beclometasona 50 microgramas", "Levonorgestrel 150 mcg + etinilestradiol 30 mcg", "Metoprolol 25 mg",
                  "Succinato de metoprolol 25 mg", "Alendronato 70 mg", "Timolol 5 mg/ml colírio 5 ml", "Captopril 25mg/30 comprimidos", "Atenolol 25 miligramas")
        self.assertEqual(F.confere("Beclometasona 50 mcg")["para"], "rinite e asma", "a mesma dose, em duas indicações")
        self.assertEqual(F.confere("Insulina humana regular 100 UI/ml 10 ml")["nome"], "Insulina humana regular 100 UI/ml")
        self.assertEqual(F.confere("Insulina humana NPH 100 UI/ml")["nome"], "Insulina humana 100 UI/ml")
        self.assertEqual(F.confere("Etinilestradiol 0,03 mg + Levonorgestrel 0,15 mg")["nome"], "Etinilestradiol 0,03 mg + levonorgestrel 0,15 mg")

    def test_na_duvida_nao_casa(self):
        self.nao_casa("", "Losartana", "Losartana 50", "Captopril 25 comprimidos")  # sem a dose
        self.nao_casa("Losartana 100 mg", "Metformina 1 g", "Budesonida 200 mcg", "Metformina 1.000 mg")  # outra dose
        self.nao_casa("Losartana 50 mg + Hidroclorotiazida 12,5 mg", "Losartana + HCT 50 mg", "Losartana e hidroclorotiazida 50 mg", "Olmesartana e anlodipino 5 mg",
                      "Vildagliptina + Metformina 50/850 mg", "Alendronato 70 mg + colecalciferol 5.600 UI", "Budesonida + Formoterol 50 mcg")  # combinação
        self.nao_casa("Carbidopa 25 mg", "Levodopa 250 mg")  # só um dos dois
        self.nao_casa("Tartarato de metoprolol 25 mg", "Levanlodipino 5 mg", "Insulina glargina 100 UI/ml", "Insulina 100 UI/ml")  # outro remédio
        self.nao_casa("Furosemida 20 mg/2 ml", "Losartana 50 mg/5 ml", "Timolol 0,5%")  # a concentração que não dá para comparar
        self.nao_casa("Furosemida 40 mg vet", "Sinvastatina 20 mg manipulada")
        self.nao_casa("Leite integral 1 L", "Arroz 5 kg", "Vitamina D 2.000 UI", "Dipirona 500 mg")


class NaCasa(Cenario):
    LISTA = [{"produto": "Losartana 50 mg"}, {"produto": "Caixinha azul", "ean": METFORMINA_AP}, {"produto": "Sinvastatina"},
             {"produto": "Furosemida 40 mg", "setor": "petshops"}, "Café Solar 500 g"]
    REP = [{"id": "aaaa1", "nome": "Captopril 25 mg", "cada": 30, "unidade": "dia", "desde": "2026-12-01"},
           {"id": "aaaa2", "nome": "Vidrinho verde", "cada": 30, "unidade": "dia", "desde": "2026-12-01"},
           {"id": "aaaa3", "nome": "Furosemida 40 mg", "cada": 30, "unidade": "dia", "desde": "2026-12-01"}]
    OFERTAS = {"gerado_em": "2026-12-26T08:00:00-03:00", "lista": [{"produto": "Losartana 50 mg", "precos": {}}], "categorias": [
        {"id": "farmacias", "redes": [{"id": "farm-lume", "nome": "Farmácia Lume", "lojas": []}],
         "ofertas": [{"id": "o1", "rede": "farm-lume", "produto": "Atenolol 25 mg 30 comprimidos", "preco_oferta": 8.5, "preco_normal": 14},
                     {"id": "o2", "rede": "farm-lume", "produto": "Sabonete Neblina", "preco_oferta": 2}]},
        {"id": "petshops", "redes": [{"id": "pets-lume", "nome": "Pet Lume", "lojas": []}],
         "ofertas": [{"id": "o3", "rede": "pets-lume", "produto": "Atenolol 25 mg", "preco_oferta": 9}]}, "estragada"]}

    def setUp(self):
        super().setUp()
        self.cfg = self.config(lista=self.LISTA, reposicao=self.REP, historico=[{"produto": "Vidrinho verde", "compras": [], "ean": LOSARTANA}])

    def test_os_itens_e_as_ofertas(self):
        g = self.S.de_graca_da_casa(self.S.ler_config())
        self.assertEqual({k: (x["nome"], x["codigo"]) for k, x in g.items()}, {
            "losartana 50 mg": ("Losartana potássica 50 mg", False), "caixinha azul": ("Cloridrato de metformina 500 mg, ação prolongada", True),
            "captopril 25 mg": ("Captopril 25 mg", False), "vidrinho verde": ("Losartana potássica 50 mg", True)})
        t = self.S.de_graca_tela(self.S.ler_config(), self.OFERTAS)
        self.assertEqual((t["lista"], t["farmacias"], list(t["ofertas"])), ("outubro de 2026", self.S.TABLES.data("service-addresses")["popular_pharmacy_search"], ["Atenolol 25 mg 30 comprimidos"]))
        self.assertEqual(self.S.de_graca_tela({}, None)["itens"], {})

    def test_a_conversa_e_o_correria(self):
        S, cfg = self.S, self.S.ler_config()
        nome = "de graça na Farmácia Popular pela lista de outubro de 2026 (para hipertensão; levar documento com foto e CPF e a receita médica na validade; achado pelo nome e pela dose, confirmar na farmácia)"
        codigo = "de graça na Farmácia Popular pela lista de outubro de 2026 (para diabetes; levar documento com foto e CPF e a receita médica na validade)"
        for t in (S.contexto_chat("lista", cfg, self.OFERTAS), S._ferr_lista({}, cfg, self.OFERTAS)):
            linhas = {ln[2:].split(":")[0].split(";")[0]: ln for ln in t.splitlines() if ln.startswith("- ")}
            self.assertIn(nome, linhas["Losartana 50 mg"])
            self.assertIn(codigo, linhas["Caixinha azul"])
            self.assertNotIn("de graça", linhas["Sinvastatina"] + linhas["Furosemida 40 mg"])
        t = S._ferr_reposicao({}, cfg, self.OFERTAS)
        self.assertIn(nome, next(ln for ln in t.splitlines() if ln.startswith("- Captopril 25 mg")))
        self.assertNotIn("de graça", next(ln for ln in t.splitlines() if ln.startswith("- Furosemida")))
        self.assertIn(f"Losartana 50 mg: {nome}.", S._ferr_preco({"produto": "Losartana 50 mg"}, cfg, self.OFERTAS))
        self.assertNotIn("de graça", S._ferr_preco({"produto": "Sinvastatina"}, cfg, self.OFERTAS))
        base = {"_loja": "Lume", "preco_oferta": 8.5, "produto": "Atenolol 25 mg"}
        self.assertIn(", " + nome, S._linha_oferta(dict(base, _cat="farmacias")))
        self.assertNotIn("de graça", S._linha_oferta(dict(base, _cat="petshops")))


class NaPagina(Rotas):
    def test_o_estado_e_o_gravar(self):
        fp = self.pede("GET", "/api/estado")[1]["farmacia_popular"]
        self.assertEqual((fp["lista"], fp["itens"], fp["ofertas"]), ("outubro de 2026", {}, {}))
        cfg = self.S.ler_config()
        st, d = self.pede("PUT", "/api/config", dict(cfg, lista=[{"produto": "Sinvastatina 20 mg"}]))
        self.assertEqual((st, d["de_graca"]), (200, {"sinvastatina 20 mg": {"nome": "Sinvastatina 20 mg", "para": "dislipidemia", "codigo": False}}))


if __name__ == "__main__":
    unittest.main()
