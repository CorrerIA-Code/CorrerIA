"""A lista oficial que vem com o app, a conferência pelo código de barras e pelo nome com a dose, e o que a página, a Conversa e o CorrerIA recebem. A casa
e as lojas são inventadas; os códigos são os da lista oficial. Quem lê o PDF é o robô (shared/tests/test_tables_robot.py)."""
import os
import sys
import unittest

from page_functions import WRITTEN, on_screen
from support import Scenario
from test_api_routes import RouteList

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
from services import farmacia_popular as F, official_tables  # noqa: E402

LOSARTAN, METFORMIN_AP = "7891317425869", "7891721013201"


class Verification(unittest.TestCase):
    def home(self, *names):
        self.assertEqual([n for n in names if not F.checks(n)], [])

    def not_matching(self, *names):
        self.assertEqual([n for n in names if F.checks(n)], [])

    def test_a_lista_de_dentro_do_app(self):
        d = official_tables.TABLES.data("popular-pharmacy")
        codes = [c for r in d["remedios"] for c in r["codigos"]]
        self.assertEqual((d["mes"], len(d["remedios"]), len(codes), len(set(codes))), ("2026-10", 41, 656, 656))
        self.assertEqual(F.list_month(), "outubro de 2026")
        for r in d["remedios"]:  # cada remédio da lista se reconhece pelo próprio nome
            self.assertIn(r["para"], (F.checks(r["nome"]) or {"para": ""})["para"], r["nome"])

    def test_pelo_codigo_de_barras(self):
        self.assertEqual(F.checks("Caixinha azul", LOSARTAN), {"nome": "Losartana potássica 50 mg", "para": "hipertensão", "codigo": True})
        self.assertEqual(F.checks("", "0" + METFORMIN_AP)["nome"], "Cloridrato de metformina 500 mg, ação prolongada")
        self.assertIsNone(F.checks("Losartana 50 mg", "7891000100103"), "o código decide: este não está na lista")
        self.assertTrue(F.checks("Losartana 50 mg", "sem número"))

    def test_pelo_nome_com_a_dose(self):
        self.assertEqual(F.checks("Losartana 50 mg"), {"nome": "Losartana potássica 50 mg", "para": "hipertensão", "codigo": False})
        self.home("LOSARTANA POTÁSSICA 50MG C/30 CP", "Losartana potássica 50 mg 30 comprimidos Lume", "Metformina 850mg", "Metformina 0,5 g",
                  "Cloridrato de metformina 500 mg XR", "Levodopa + benserazida 100/25 mg", "Levodopa 250 mg + Carbidopa 25 mg 30 comp", "Salbutamol 100 mcg/dose",
                  "Salbutamol 100 mcg spray 200 doses", "Beclometasona 50 microgramas", "Levonorgestrel 150 mcg + etinilestradiol 30 mcg", "Metoprolol 25 mg",
                  "Succinato de metoprolol 25 mg", "Alendronato 70 mg", "Timolol 5 mg/ml colírio 5 ml", "Captopril 25mg/30 comprimidos", "Atenolol 25 miligramas")
        self.assertEqual(F.checks("Beclometasona 50 mcg")["para"], "rinite e asma", "a mesma dose, em duas indicações")
        self.assertEqual(F.checks("Insulina humana regular 100 UI/ml 10 ml")["nome"], "Insulina humana regular 100 UI/ml")
        self.assertEqual(F.checks("Insulina humana NPH 100 UI/ml")["nome"], "Insulina humana 100 UI/ml")
        self.assertEqual(F.checks("Etinilestradiol 0,03 mg + Levonorgestrel 0,15 mg")["nome"], "Etinilestradiol 0,03 mg + levonorgestrel 0,15 mg")

    def test_na_duvida_nao_casa(self):
        self.not_matching("", "Losartana", "Losartana 50", "Captopril 25 comprimidos")  # sem a dose
        self.not_matching("Losartana 100 mg", "Metformina 1 g", "Budesonida 200 mcg", "Metformina 1.000 mg")  # outra dose
        self.not_matching("Losartana 50 mg + Hidroclorotiazida 12,5 mg", "Losartana + HCT 50 mg", "Losartana e hidroclorotiazida 50 mg", "Olmesartana e anlodipino 5 mg",
                      "Vildagliptina + Metformina 50/850 mg", "Alendronato 70 mg + colecalciferol 5.600 UI", "Budesonida + Formoterol 50 mcg")  # combinação
        self.not_matching("Carbidopa 25 mg", "Levodopa 250 mg")  # só um dos dois
        self.not_matching("Tartarato de metoprolol 25 mg", "Levanlodipino 5 mg", "Insulina glargina 100 UI/ml", "Insulina 100 UI/ml")  # outro remédio
        self.not_matching("Furosemida 20 mg/2 ml", "Losartana 50 mg/5 ml", "Timolol 0,5%")  # a concentração que não dá para comparar
        self.not_matching("Furosemida 40 mg vet", "Sinvastatina 20 mg manipulada")
        self.not_matching("Leite integral 1 L", "Arroz 5 kg", "Vitamina D 2.000 UI", "Dipirona 500 mg")


class AtHome(Scenario):
    ITEM_LIST = [{"produto": "Losartana 50 mg"}, {"produto": "Caixinha azul", "ean": METFORMIN_AP}, {"produto": "Sinvastatina"},
             {"produto": "Furosemida 40 mg", "setor": "petshops"}, "Café Solar 500 g"]
    REP = [{"id": "aaaa1", "nome": "Captopril 25 mg", "cada": 30, "unidade": "dia", "desde": "2026-12-01"},
           {"id": "aaaa2", "nome": "Vidrinho verde", "cada": 30, "unidade": "dia", "desde": "2026-12-01"},
           {"id": "aaaa3", "nome": "Furosemida 40 mg", "cada": 30, "unidade": "dia", "desde": "2026-12-01"}]
    OFFERS = {"gerado_em": "2026-12-26T08:00:00-03:00", "lista": [{"produto": "Losartana 50 mg", "precos": {}}], "categorias": [
        {"id": "farmacias", "redes": [{"id": "farm-lume", "nome": "Farmácia Lume", "lojas": []}],
         "ofertas": [{"id": "o1", "rede": "farm-lume", "produto": "Atenolol 25 mg 30 comprimidos", "preco_oferta": 8.5, "preco_normal": 14},
                     {"id": "o2", "rede": "farm-lume", "produto": "Sabonete Neblina", "preco_oferta": 2}]},
        {"id": "petshops", "redes": [{"id": "pets-lume", "nome": "Pet Lume", "lojas": []}],
         "ofertas": [{"id": "o3", "rede": "pets-lume", "produto": "Atenolol 25 mg", "preco_oferta": 9}]}, "estragada"]}

    def setUp(self):
        super().setUp()
        self.cfg = self.config(lista=self.ITEM_LIST, reposicao=self.REP, historico=[{"produto": "Vidrinho verde", "compras": [], "ean": LOSARTAN}])

    def test_os_itens_e_as_ofertas(self):
        g = self.S.home_free_stuff(self.S.load_config())
        self.assertEqual({k: (x["nome"], x["codigo"]) for k, x in g.items()}, {
            "losartana 50 mg": ("Losartana potássica 50 mg", False), "caixinha azul": ("Cloridrato de metformina 500 mg, ação prolongada", True),
            "captopril 25 mg": ("Captopril 25 mg", False), "vidrinho verde": ("Losartana potássica 50 mg", True)})
        t = self.S.free_screen(self.S.load_config(), self.OFFERS)
        self.assertEqual((t["lista"], t["farmacias"], list(t["ofertas"])), ("outubro de 2026", self.S.TABLES.data("service-addresses")["popular_pharmacy_search"], ["Atenolol 25 mg 30 comprimidos"]))
        self.assertEqual(self.S.free_screen({}, None)["itens"], {})

    def test_a_conversa_e_o_correria(self):
        S, cfg = self.S, self.S.load_config()
        name = "de graça na Farmácia Popular pela lista de outubro de 2026 (para hipertensão; levar documento com foto e CPF e a receita médica na validade; achado pelo nome e pela dose, confirmar na farmácia)"
        code = "de graça na Farmácia Popular pela lista de outubro de 2026 (para diabetes; levar documento com foto e CPF e a receita médica na validade)"
        for t in (S.chat_context("lista", cfg, self.OFFERS), S._tool_list({}, cfg, self.OFFERS)):
            rows = {ln[2:].split(":")[0].split(";")[0]: ln for ln in t.splitlines() if ln.startswith("- ")}
            self.assertIn(name, rows["Losartana 50 mg"])
            self.assertIn(code, rows["Caixinha azul"])
            self.assertNotIn("de graça", rows["Sinvastatina"] + rows["Furosemida 40 mg"])
        t = S._tool_restocking({}, cfg, self.OFFERS)
        self.assertIn(name, next(ln for ln in t.splitlines() if ln.startswith("- Captopril 25 mg")))
        self.assertNotIn("de graça", next(ln for ln in t.splitlines() if ln.startswith("- Furosemida")))
        self.assertIn(f"Losartana 50 mg: {name}.", S._tool_price({"produto": "Losartana 50 mg"}, cfg, self.OFFERS))
        self.assertNotIn("de graça", S._tool_price({"produto": "Sinvastatina"}, cfg, self.OFFERS))
        base = {"_loja": "Lume", "preco_oferta": 8.5, "produto": "Atenolol 25 mg"}
        self.assertIn(", " + name, S._offer_row(dict(base, _cat="farmacias")))
        self.assertNotIn("de graça", S._offer_row(dict(base, _cat="petshops")))


class OnPage(RouteList):
    def test_o_estado_e_o_gravar(self):
        fp = self.asks("GET", "/api/estado")[1]["farmacia_popular"]
        self.assertEqual((fp["lista"], fp["itens"], fp["ofertas"]), ("outubro de 2026", {}, {}))
        cfg = self.S.load_config()
        st, d = self.asks("PUT", "/api/config", dict(cfg, lista=[{"produto": "Sinvastatina 20 mg"}]))
        self.assertEqual((st, d["de_graca"]), (200, {"sinvastatina 20 mg": {"nome": "Sinvastatina 20 mg", "para": "dislipidemia", "codigo": False}}))


class WhoMayGetIt(Scenario):
    """A fralda geriátrica e o absorvente dependem de quem usa: a etiqueta não promete."""
    DIAPER, PAD = "Fralda geriátrica Aurora G 8 unidades", "Absorvente Aurora noturno 32 unidades"

    def test_quem_entra_e_quem_nao(self):
        found = {n: (self.S.farmacia_popular.checks(n) or {}).get("nome") for n in (self.DIAPER, self.PAD, "Fraldas Aurora geriátricas M", "Fralda infantil Aurora XG", "Absorvente interno Aurora", "Absorvente para seios Aurora", "Tapete higiênico absorvente para cães", "Losartana 50 mg")}
        self.assertEqual(found, {self.DIAPER: "Fralda geriátrica", self.PAD: "Absorvente", "Fraldas Aurora geriátricas M": "Fralda geriátrica", "Fralda infantil Aurora XG": None, "Absorvente interno Aurora": None,
                                 "Absorvente para seios Aurora": None, "Tapete higiênico absorvente para cães": None, "Losartana 50 mg": "Losartana potássica 50 mg"})

    def test_a_tela_e_a_ia_dizem_para_quem(self):
        cfg = self.config(lista=[{"produto": self.DIAPER}, {"produto": "Losartana 50 mg"}], correria=True)
        self.offers({"versao": 2, "categorias": [], "lista": []})
        said = self.S.use_tool("lista", {})
        self.assertIn("pode ser de graça na Farmácia Popular, para quem tem 60 anos ou mais, ou uma deficiência", said)
        self.assertEqual(self.S.recipe_row(cfg, {}, [self.DIAPER]), [], "a fralda pede laudo, e não receita")
        run = f"[freeOf('{self.DIAPER}').talvez, ({WRITTEN})(freeChip(freeOf('{self.DIAPER}'))), ({WRITTEN})(freeChip(freeOf('Losartana 50 mg'))), ({WRITTEN})(htmlFree(freeOf('{self.DIAPER}'), 'btn')), asksRecipe('{self.DIAPER}'), asksRecipe('Losartana 50 mg')]"
        page = on_screen({"cfg": cfg, "api": {"farmacia_popular": self.S.free_screen(cfg, None)}, "run": run})[0]
        self.assertEqual((page[0], page[4], page[5]), (True, False, True))
        self.assertIn("Pode ser de graça", page[1])
        self.assertIn(">De graça<", page[2])
        for t in ("60 anos ou mais", "com o CID", "https://www.gov.br/saude/"):
            self.assertIn(t, page[3])

    def test_a_tabela_de_antes_e_a_errada(self):
        data = self.S.TABLES.data("popular-pharmacy")
        old = {k: v for k, v in data.items() if k != "outros"}
        self.S.official_tables.check_popular_pharmacy(old)
        for bad in ({"pagina": "https://exemplo.com/x"}, {"levar": []}, {"levar": ["<b>x</b>"]}, {"quem": ""}):
            with self.assertRaises(ValueError):
                self.S.official_tables.check_popular_pharmacy(dict(old, outros=[dict(data["outros"][0], **bad)]))


if __name__ == "__main__":
    unittest.main()
