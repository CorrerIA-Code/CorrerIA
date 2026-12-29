"""A comparação do que a lista pede com os itens do InventarIA 1.231.0, o que é pedido lá (só com a chave ligada, uma vez a cada 5 minutos), a lista
da escola e o que as ferramentas dizem. Dados inventados."""
import json
import os
import sys
import unittest

from support import APP
from test_api_routes import Rotas
from test_restocking import InventariaFalso

if APP not in sys.path:
    sys.path.insert(0, APP)
from services import at_home_rules  # noqa: E402

COMODOS = {"comodos": [{"id": "esc", "nome": "Escritório"}, {"id": "coz", "nome": "Cozinha"}, {"id": "gar", "nome": "Garagem"}]}
ITENS = {"itens": [{"id": "1", "nome": "Fita crepe", "comodo": "esc", "quantidade": 2}, {"id": "2", "nome": "Moedor de café", "comodo": "coz", "quantidade": 1},
                   {"id": "3", "nome": "Tesoura Lume", "comodo": "esc", "quantidade": 1}, {"id": "4", "nome": "Tesoura de jardim", "comodo": "gar", "quantidade": 1}, {"nome": " "}, "torto"]}


class InventariaInteiro(InventariaFalso):
    """As três rotas: os cômodos, os itens e os consumíveis (que o outro teste já traz)."""

    def __init__(self):
        super().__init__()
        self.rotas = {"/api/integracao/comodos": COMODOS, "/api/integracao/itens": ITENS}
        base, dono = self.srv.RequestHandlerClass.do_GET, self

        def do_GET(h):
            dono.resposta = (200, dono.rotas[h.path]) if h.path in dono.rotas else None
            base(h)
        self.srv.RequestHandlerClass.do_GET = do_GET


class Nomes(unittest.TestCase):
    def test_e_o_mesmo_item(self):
        for pedido, nome in (("Fita crepe", "Fita crepe Lume 18 mm"), ("fitas CREPE 50 m", "Fita crepe"), ("Pincéis", "Pincel nº 8"), ("Lápis de cor 24", "Lápis de cor"),
                             ("Botões", "Botão"), ("Pilhas AA", "Pilha AA Solaris"), ("2 pacotes papel sulfite", "Papel sulfite A4")):
            self.assertTrue(at_home_rules.bate(pedido, nome), (pedido, nome))

    def test_e_outra_coisa(self):
        for pedido, nome in (("Café", "Moedor de café"), ("Pão", "Faca de pão"), ("Leite", "Leiteira"), ("Caneta para lousa", "Caneta"), ("Tesoura sem ponta", "Tesoura de jardim"),
                             ("500 g", "Balança"), ("", "Mesa"), ("Mesa", "")):
            self.assertFalse(at_home_rules.bate(pedido, nome), (pedido, nome))

    def test_a_frase(self):
        a = lambda p, its, cs=(), d="": at_home_rules.acha(p, its, cs, d)  # noqa: E731
        um = {"nome": "Fita crepe", "onde": "Escritório", "q": 2}
        self.assertEqual(a("fita crepe", [um]), {"txt": "Tem 2, no Escritório", "quais": ""})
        self.assertEqual(a("Fita crepe", [um, {"nome": "Fita crepe Lume", "onde": "Garagem", "q": 1}]), {"txt": "Tem 3, no Escritório e na Garagem", "quais": "Fita crepe Lume"})
        self.assertEqual(a("Fita", [um, {"nome": "Fita métrica", "onde": "Sala", "q": 1}, {"nome": "Fita LED", "onde": "Área de serviço"}]),
                         {"txt": "Tem em casa, no Escritório e em mais 2 cômodos", "quais": "Fita crepe, Fita métrica e mais 1"})
        self.assertEqual(a("Fita crepe", [{"nome": "Fita crepe", "onde": ""}]), {"txt": "Tem em casa", "quais": ""})
        self.assertIsNone(a("Cola", [um]))
        cs = [{"nome": "Cola branca", "comodo": "Lavanderia", "dura_ate": "2026-12-20"}, {"nome": "Cola bastão", "dura_ate": "2026-11-05"}, {"nome": "Cola", "dura_ate": None}]
        self.assertEqual(a("Cola", [], cs, "2026-11-10"), {"txt": "Tem em casa, na Lavanderia, e dura até 20/12", "quais": "Cola branca"})
        self.assertEqual(a("Cola", [], cs[1:], "2026-11-01"), {"txt": "Tem em casa e dura até 05/11", "quais": "Cola bastão"})
        self.assertIsNone(a("Cola", [], cs, "2027-01-01"), "o que acaba logo é para comprar")
        self.assertIsNone(a("Cola", [], cs), "sem o dia, nenhum")
        self.assertEqual(at_home_rules.no("Bens"), "em Bens")

    def test_a_escola(self):
        for sim in ("Papel higiênico", "Álcool 70%", "Copos descartáveis", "Caneta para quadro branco", "Fita crepe", "Toner", "2 rolos de papel toalha", "Sacos de lixo", "Algodão"):
            self.assertTrue(at_home_rules.escola(sim), sim)
        for nao in ("Caderno", "Cola branca", "Giz de cera", "Papel sulfite", "Fita de cetim", "Caneta azul", "Pincel nº 8", "Tesoura sem ponta"):
            self.assertFalse(at_home_rules.escola(nao), nao)
        self.assertTrue(at_home_rules.lista_escolar("Lista de material 2027, 3º ano") and at_home_rules.lista_escolar("MATERIAL ESCOLAR") and not at_home_rules.lista_escolar("lista do mercado"))


class DoInventaria(Rotas):
    def setUp(self):
        super().setUp()
        self.S._CASA.update(t=0.0, d=None, falhou=0.0)
        self.S._CONS_GUARDADOS.update(t=0.0, itens=None)
        self.inv = InventariaInteiro()

    def tearDown(self):
        self.inv.fecha()
        super().tearDown()

    def grava(self, **mais):
        os.makedirs(os.path.join(self.S.SHARE_CASA, "inventario"), exist_ok=True)
        with open(os.path.join(self.S.SHARE_CASA, "inventario", "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"url": self.inv.url, "chave": "chave-inv", "consumiveis": "/api/integracao/consumiveis", **mais}, f)

    LIGADO = {"lista": ["Fita crepe", "Café"], "repor": {"casa": True}}

    def test_desligado_ou_sem_o_inventaria(self):
        self.grava()
        self.assertEqual(self.S.em_casa(["Fita crepe"], {"repor": {}}), {"tem": True, "ligado": False, "aviso": "", "total": 0, "itens": {}})
        self.assertEqual(self.inv.pedidos, [])
        os.remove(os.path.join(self.S.SHARE_CASA, "inventario", "integracao.json"))
        self.assertEqual(self.S.em_casa(["Fita crepe"], self.LIGADO)["aviso"], "O InventarIA não está neste Home Assistant.")

    def test_o_que_tem(self):
        self.grava()
        r = self.S.em_casa(["Fita crepe", "Café", "Tesoura"], self.LIGADO)
        self.assertEqual((r["total"], r["aviso"], sorted(r["itens"])), (4, "", ["Fita crepe", "Tesoura"]))
        self.assertEqual(r["itens"]["Fita crepe"], {"txt": "Tem 2, no Escritório", "quais": ""})
        self.assertEqual(r["itens"]["Tesoura"], {"txt": "Tem 2, no Escritório e na Garagem", "quais": "Tesoura Lume e Tesoura de jardim"})
        n = len(self.inv.pedidos)
        self.S.em_casa(["Fita crepe"], self.LIGADO)
        self.assertEqual(len([p for p in self.inv.pedidos[n:] if p[0].endswith("itens")]), 0, "por 5 minutos, a mesma resposta")
        self.assertIn(("/api/integracao/itens", "Bearer chave-inv", "EconomIA"), self.inv.pedidos)

    def test_o_inventaria_de_antes_e_o_fora_do_ar(self):
        self.grava()
        self.inv.rotas["/api/integracao/itens"] = {"itens": [{"id": "1", "nome": "Fita crepe", "comodo": "x"}, {"id": "2", "nome": "Cola", "comodo": "coz", "quantidade": True}]}
        r = self.S.em_casa(["Fita crepe", "Cola"], self.LIGADO)["itens"]
        self.assertEqual((r["Fita crepe"]["txt"], r["Cola"]["txt"]), ("Tem em casa", "Tem em casa, na Cozinha"), "sem a quantidade e sem o cômodo")
        self.S._CASA["t"] = 0.0
        self.inv.rotas["/api/integracao/itens"] = {"erro": "x"}
        r = self.S.em_casa(["Fita crepe"], self.LIGADO)
        self.assertEqual((r["aviso"], r["itens"]["Fita crepe"]["txt"]), (self.S.INV_FORA, "Tem em casa"), "vale a última resposta, com o aviso")
        n = len([p for p in self.inv.pedidos if p[0].endswith("itens")])
        self.assertEqual(self.S.em_casa(["Fita crepe"], self.LIGADO)["aviso"], self.S.INV_FORA)
        self.assertEqual(len([p for p in self.inv.pedidos if p[0].endswith("itens")]), n, "não insiste por 30 segundos")
        self.S._CASA.update(d=None, falhou=0.0)
        self.grava(url="ftp://x", ip_url=self.inv.url + "9")
        self.assertEqual(self.S.em_casa(["Fita crepe"], self.LIGADO)["itens"], {})

    def test_nas_ferramentas(self):
        self.grava()
        self.assertIn("a casa já tem 2, no Escritório", self.S._ferr_lista({}, dict(self.LIGADO), {}))
        self.assertNotIn("a casa já tem", self.S._ferr_lista({}, dict(self.LIGADO, repor={}), {}))
        cfg = {"lista": [], "repor": {"casa": True}}
        self.assertIn(" Avise a pessoa: a casa já tem 2, no Escritório e na Garagem (Tesoura Lume e Tesoura de jardim).", self.S._ferr_por({"produto": "Tesoura"}, cfg, {})[0])
        self.assertNotIn("Avise", self.S._ferr_por({"produto": "Leite"}, cfg, {})[0])

    def test_a_rota(self):
        self.grava()
        self.S.gravar_config(dict(self.S.ler_config(), **self.LIGADO))
        st, j = self.pede("POST", "/api/em-casa", {"nomes": ["Fita crepe", 3, " "]})
        self.assertEqual((st, j["itens"]), (200, {"Fita crepe": {"txt": "Tem 2, no Escritório", "quais": ""}}))
        self.assertEqual(self.pede("POST", "/api/em-casa", {"nomes": "x"})[0], 400)

    def test_a_lista_da_escola(self):
        self.grava()
        self.S.gravar_config(dict(self.S.ler_config(), lista=["Caderno"], repor={"casa": True}))
        nomes = ["Caderno", "Fita crepe", "Papel higiênico", "Cola branca"] + [f"Item {n}" for n in range(60)]
        resposta = {"escola": True, "itens": [{"produto": n} for n in nomes]}
        self.S.chamar_ai_task = lambda *a, **k: resposta
        def le(texto=""):
            self.S.LEITURAS["t"] = {"status": "lendo"}
            self.S.ler_lista("t", [], texto)
            return self.S.LEITURAS["t"]["itens"]
        its = le()
        self.assertEqual(len(its), 60)
        self.assertEqual([(i.get("ja_na_lista"), bool(i.get("em_casa")), bool(i.get("escola"))) for i in its[:4]], [(True, False, False), (False, True, True), (False, False, True), (False, False, False)])
        resposta.pop("escola")
        self.assertEqual((len(le()), any(i.get("escola") for i in le())), (40, False), "a lista do mercado pode pedir papel higiênico")
        self.assertTrue(any(i.get("escola") for i in le("Lista de material escolar do Davi")))
        resposta["escola"] = True
        self.S.fotos_correria = lambda a, b: [(b"x", "image/jpeg")]
        t = self.S.ler_arquivo_correria({}, None)
        self.assertIn("- Fita crepe [a casa já tem 2, no Escritório] [a escola não pode pedir]", t)
        self.assertIn("(Lei 12.886/2013)", t)


if __name__ == "__main__":
    unittest.main()
