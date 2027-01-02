"""O Esqueceu alguma coisa? e a lista no papel (A lista 11, 20 e 62): o que a casa costuma levar e não está na lista, no servidor e na tela; a folha para
riscar; e o texto de uma parada só. Casa inventada."""
import unittest
from datetime import datetime, timedelta

from page_functions import HAS_NODE, on_screen
from support import Scenario, category
from test_charts import read_pdf

EGG, BREAD, RICE, SOAP = "Ovos Serra 12 un", "Pão Sol 500 g", "Arroz Vale 5 kg", "Sabão Flor 1 kg"


class Forgotten(Scenario):
    def ago(self, *days):
        now = datetime.strptime(self.S.today_br(), "%Y-%m-%d")
        return [(now - timedelta(days=n)).strftime("%Y-%m-%d") for n in days]

    def house(self, **kw):
        cfg = {"lista": [{"produto": RICE, "compras": self.ago(40), "falta": self.S.today_br(), "recado": "o da embalagem azul"}], "categorias": ["mercados"], "correria": True,
               "historico": [{"produto": EGG, "compras": self.ago(28, 21, 14, 7)}, {"produto": BREAD, "compras": self.ago(16, 8, 1)}, {"produto": SOAP, "compras": self.ago(60, 30)},
                             {"produto": "Panetone Lua", "compras": self.ago(900, 890, 880)}, {"produto": "Leite Serra 1 L", "compras": self.ago(15, 10, 5)}], **kw}
        self.config(**cfg)
        return cfg

    def test_so_o_costume_que_ja_acabou(self):
        """Duas compras não são costume, o pão de ontem ainda dura, e o que a casa largou há anos não volta."""
        cfg = self.house()
        self.assertEqual(self.S.usual_and_missing(cfg), [EGG, "Leite Serra 1 L"])
        cfg["lista"].append({"produto": EGG})
        self.assertEqual(self.S.usual_and_missing(cfg), ["Leite Serra 1 L"])

    @unittest.skipUnless(HAS_NODE, "sem o Node para rodar a página")
    def test_a_tela_acha_os_mesmos(self):
        cfg = self.house()
        self.assertEqual(on_screen({"cfg": cfg, "run": "usualAndMissing()"})[0], self.S.usual_and_missing(cfg))

    def test_a_ferramenta_da_lista_diz(self):
        self.house()
        self.assertIn(f"Costumam levar e não está na lista: {EGG}, Leite Serra 1 L.", self.S.use_tool("lista", {}, "Claude"))

    def priced(self):
        cfg = self.house()
        cfg["lista"] += [{"produto": SOAP, "falta": self.S.today_br()}, {"produto": "Tomate", "setor": "feira", "falta": self.S.today_br()}, {"produto": "Pilha Norte", "falta": self.S.today_br()}]
        of = {"versao": 2, "gerado_em": self.S.now(), "categorias": [category("mercados", [("sol", "Mercado Sol", 0.8)])],
              "lista": [{"produto": n, "precos": {"sol": v}, "vistos": {"sol": {"em": self.S.now()}}} for n, v in ((RICE, 31.6), (SOAP, 18.9))]}
        self.config(**cfg)
        self.offers(of)
        return cfg, of

    def test_a_folha_por_loja_com_o_recado(self):
        cfg, of = self.priced()
        found = self.S.groups(cfg, of)
        self.assertEqual([(g[0], [i[0] for i in g[2]]) for g in found], [("Mercado Sol", [RICE, SOAP]), ("Sem preço", ["Pilha Norte"]), ("Feira", ["Tomate"])])
        words = " ".join(w for page in read_pdf(self.S.list_sheet.sheet(found, "Lista de compras", "02/11/2026")) for w in page)
        for said in ("Mercado Sol", RICE, "o da embalagem azul", "Tomate"):
            self.assertIn(said, words)

    def test_uma_lista_comprida_ocupa_outra_folha(self):
        found = [("Mercado Sol", 0, [(f"Item número {n}", "", None) for n in range(90)])]
        pages = read_pdf(self.S.list_sheet.sheet(found, "Lista", ""))
        self.assertEqual(len(pages), 2)
        self.assertIn("Item número 89", " ".join(pages[1]))

    @unittest.skipUnless(HAS_NODE, "sem o Node para rodar a página")
    def test_mandar_so_uma_parada(self):
        cfg, of = self.priced()
        of["categorias"][0]["lojas"][0]["endereco"] = "Rua das Flores, 10"
        text = on_screen({"cfg": cfg, "of": of, "run": "(renderItinerary(), stopText('sol'))"})[0]
        self.assertEqual(text, f"Mercado Sol\nRua das Flores, 10\n\n- {RICE} (o da embalagem azul): R$ 31,60\n- {SOAP}: R$ 18,90\n\nTotal: R$ 50,50")


if __name__ == "__main__":
    unittest.main()
