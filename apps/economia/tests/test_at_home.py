"""A comparação do que a lista pede com os itens do InventarIA 1.231.0, o que é pedido lá (só com a chave ligada, uma vez a cada 5 minutos), a lista
da escola e o que as ferramentas dizem. Dados inventados."""
import json
import os
import sys
import unittest

from support import APP
from test_api_routes import RouteList
from test_restocking import InventariaFalso

if APP not in sys.path:
    sys.path.insert(0, APP)
from services import at_home_rules  # noqa: E402

ROOMS = {"comodos": [{"id": "esc", "nome": "Escritório"}, {"id": "coz", "nome": "Cozinha"}, {"id": "gar", "nome": "Garagem"}]}
ITEMS = {"itens": [{"id": "1", "nome": "Fita crepe", "comodo": "esc", "quantidade": 2}, {"id": "2", "nome": "Moedor de café", "comodo": "coz", "quantidade": 1},
                   {"id": "3", "nome": "Tesoura Lume", "comodo": "esc", "quantidade": 1}, {"id": "4", "nome": "Tesoura de jardim", "comodo": "gar", "quantidade": 1}, {"nome": " "}, "torto"]}


class InventariaInteiro(InventariaFalso):
    """As três rotas: os cômodos, os itens e os consumíveis (que o outro teste já traz)."""

    def __init__(self):
        super().__init__()
        self.route_list = {"/api/integracao/comodos": ROOMS, "/api/integracao/itens": ITEMS}
        base, owner = self.srv.RequestHandlerClass.do_GET, self

        def do_GET(h):
            owner.response = (200, owner.route_list[h.path]) if h.path in owner.route_list else None
            base(h)
        self.srv.RequestHandlerClass.do_GET = do_GET


class Names(unittest.TestCase):
    def test_e_o_mesmo_item(self):
        for request, name in (("Fita crepe", "Fita crepe Lume 18 mm"), ("fitas CREPE 50 m", "Fita crepe"), ("Pincéis", "Pincel nº 8"), ("Lápis de cor 24", "Lápis de cor"),
                             ("Botões", "Botão"), ("Pilhas AA", "Pilha AA Solaris"), ("2 pacotes papel sulfite", "Papel sulfite A4")):
            self.assertTrue(at_home_rules.matches(request, name), (request, name))

    def test_e_outra_coisa(self):
        for request, name in (("Café", "Moedor de café"), ("Pão", "Faca de pão"), ("Leite", "Leiteira"), ("Caneta para lousa", "Caneta"), ("Tesoura sem ponta", "Tesoura de jardim"),
                             ("500 g", "Balança"), ("", "Mesa"), ("Mesa", "")):
            self.assertFalse(at_home_rules.matches(request, name), (request, name))

    def test_a_frase(self):
        a = lambda p, its, cs=(), d="": at_home_rules.finds(p, its, cs, d)  # noqa: E731
        one = {"nome": "Fita crepe", "onde": "Escritório", "q": 2}
        self.assertEqual(a("fita crepe", [one]), {"txt": "Tem 2, no Escritório", "quais": ""})
        self.assertEqual(a("Fita crepe", [one, {"nome": "Fita crepe Lume", "onde": "Garagem", "q": 1}]), {"txt": "Tem 3, no Escritório e na Garagem", "quais": "Fita crepe Lume"})
        self.assertEqual(a("Fita", [one, {"nome": "Fita métrica", "onde": "Sala", "q": 1}, {"nome": "Fita LED", "onde": "Área de serviço"}]),
                         {"txt": "Tem em casa, no Escritório e em mais 2 cômodos", "quais": "Fita crepe, Fita métrica e mais 1"})
        self.assertEqual(a("Fita crepe", [{"nome": "Fita crepe", "onde": ""}]), {"txt": "Tem em casa", "quais": ""})
        self.assertIsNone(a("Cola", [one]))
        cs = [{"nome": "Cola branca", "comodo": "Lavanderia", "dura_ate": "2026-12-20"}, {"nome": "Cola bastão", "dura_ate": "2026-11-05"}, {"nome": "Cola", "dura_ate": None}]
        self.assertEqual(a("Cola", [], cs, "2026-11-10"), {"txt": "Tem em casa, na Lavanderia, e dura até 20/12", "quais": "Cola branca"})
        self.assertEqual(a("Cola", [], cs[1:], "2026-11-01"), {"txt": "Tem em casa e dura até 05/11", "quais": "Cola bastão"})
        self.assertIsNone(a("Cola", [], cs, "2027-01-01"), "o que acaba logo é para comprar")
        self.assertIsNone(a("Cola", [], cs), "sem o dia, nenhum")
        self.assertEqual(at_home_rules.no("Bens"), "em Bens")

    def test_a_escola(self):
        for yes in ("Papel higiênico", "Álcool 70%", "Copos descartáveis", "Caneta para quadro branco", "Fita crepe", "Toner", "2 rolos de papel toalha", "Sacos de lixo", "Algodão"):
            self.assertTrue(at_home_rules.school(yes), yes)
        for no in ("Caderno", "Cola branca", "Giz de cera", "Papel sulfite", "Fita de cetim", "Caneta azul", "Pincel nº 8", "Tesoura sem ponta"):
            self.assertFalse(at_home_rules.school(no), no)
        self.assertTrue(at_home_rules.school_list("Lista de material 2027, 3º ano") and at_home_rules.school_list("MATERIAL ESCOLAR") and not at_home_rules.school_list("lista do mercado"))


class DoInventaria(RouteList):
    def setUp(self):
        super().setUp()
        self.S._HOME.update(t=0.0, d=None, falhou=0.0)
        self.S._STORED_CONS.update(t=0.0, itens=None)
        self.inv = InventariaInteiro()

    def tearDown(self):
        self.inv.closes()
        super().tearDown()

    def writes(self, **more):
        os.makedirs(os.path.join(self.S.SHARE_HOME, "inventario"), exist_ok=True)
        with open(os.path.join(self.S.SHARE_HOME, "inventario", "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"url": self.inv.url, "chave": "chave-inv", "consumiveis": "/api/integracao/consumiveis", **more}, f)

    IS_ENABLED = {"lista": ["Fita crepe", "Café"], "repor": {"casa": True}}

    def test_desligado_ou_sem_o_inventaria(self):
        self.writes()
        self.assertEqual(self.S.at_home(["Fita crepe"], {"repor": {"sem_casa": True}}), {"tem": True, "ligado": False, "aviso": "", "total": 0, "itens": {}})
        self.assertEqual(self.inv.requests, [])
        os.remove(os.path.join(self.S.SHARE_HOME, "inventario", "integracao.json"))
        self.assertEqual(self.S.at_home(["Fita crepe"], self.IS_ENABLED)["aviso"], "O InventarIA não está nesta casa.")

    def test_a_casa_grande_vem_em_partes(self):
        self.writes()
        every = [{"id": str(k), "nome": f"Livro {k}", "comodo": "esc", "quantidade": 1} for k in range(4999)] + [{"id": "z", "nome": "Fita crepe Lume", "comodo": "esc", "quantidade": 3}]
        part = lambda src: {"itens": every[src:src + 2000], "total": len(every)}  # noqa: E731
        self.inv.route_list.update({"/api/integracao/itens": part(0), "/api/integracao/itens?de=2000": part(2000), "/api/integracao/itens?de=4000": part(4000)})
        r = self.S.at_home(["Fita crepe"], self.IS_ENABLED)
        self.assertEqual(r["itens"]["Fita crepe"]["txt"], "Tem 3, no Escritório", "o item 5.000 também está em casa")

    def test_o_que_tem(self):
        self.writes()
        r = self.S.at_home(["Fita crepe", "Café", "Tesoura"], self.IS_ENABLED)
        self.assertEqual((r["total"], r["aviso"], sorted(r["itens"])), (4, "", ["Fita crepe", "Tesoura"]))
        self.assertEqual(r["itens"]["Fita crepe"], {"txt": "Tem 2, no Escritório", "quais": ""})
        self.assertEqual(r["itens"]["Tesoura"], {"txt": "Tem 2, no Escritório e na Garagem", "quais": "Tesoura Lume e Tesoura de jardim"})
        n = len(self.inv.requests)
        self.S.at_home(["Fita crepe"], self.IS_ENABLED)
        self.assertEqual(len([p for p in self.inv.requests[n:] if p[0].endswith("itens")]), 0, "por 5 minutos, a mesma resposta")
        self.assertIn(("/api/integracao/itens", "Bearer chave-inv", "EconomIA"), self.inv.requests)

    def test_o_inventaria_de_antes_e_o_fora_do_ar(self):
        self.writes()
        self.inv.route_list["/api/integracao/itens"] = {"itens": [{"id": "1", "nome": "Fita crepe", "comodo": "x"}, {"id": "2", "nome": "Cola", "comodo": "coz", "quantidade": True}]}
        r = self.S.at_home(["Fita crepe", "Cola"], self.IS_ENABLED)["itens"]
        self.assertEqual((r["Fita crepe"]["txt"], r["Cola"]["txt"]), ("Tem em casa", "Tem em casa, na Cozinha"), "sem a quantidade e sem o cômodo")
        self.S._HOME["t"] = 0.0
        self.inv.route_list["/api/integracao/itens"] = {"erro": "x"}
        r = self.S.at_home(["Fita crepe"], self.IS_ENABLED)
        self.assertEqual((r["aviso"], r["itens"]["Fita crepe"]["txt"]), (self.S.INV_OUTSIDE, "Tem em casa"), "vale a última resposta, com o aviso")
        n = len([p for p in self.inv.requests if p[0].endswith("itens")])
        self.assertEqual(self.S.at_home(["Fita crepe"], self.IS_ENABLED)["aviso"], self.S.INV_OUTSIDE)
        self.assertEqual(len([p for p in self.inv.requests if p[0].endswith("itens")]), n, "não insiste por 30 segundos")
        self.S._HOME.update(d=None, falhou=0.0)
        self.writes(url="ftp://x", ip_url=self.inv.url + "9")
        self.assertEqual(self.S.at_home(["Fita crepe"], self.IS_ENABLED)["itens"], {})

    def test_nas_ferramentas(self):
        self.writes()
        self.assertIn("a casa já tem 2, no Escritório", self.S._tool_list({}, dict(self.IS_ENABLED), {}))
        self.assertNotIn("a casa já tem", self.S._tool_list({}, dict(self.IS_ENABLED, repor={"sem_casa": True}), {}))
        cfg = {"lista": [], "repor": {"casa": True}}
        self.assertIn(" Avise a pessoa: a casa já tem 2, no Escritório e na Garagem (Tesoura Lume e Tesoura de jardim).", self.S._tool_put({"produto": "Tesoura"}, cfg, {})[0])
        self.assertNotIn("Avise", self.S._tool_put({"produto": "Leite"}, cfg, {})[0])

    def test_a_rota(self):
        self.writes()
        self.S.write_config(dict(self.S.load_config(), **self.IS_ENABLED))
        st, j = self.asks("POST", "/api/em-casa", {"nomes": ["Fita crepe", 3, " "]})
        self.assertEqual((st, j["itens"]), (200, {"Fita crepe": {"txt": "Tem 2, no Escritório", "quais": ""}}))
        self.assertEqual(self.asks("POST", "/api/em-casa", {"nomes": "x"})[0], 400)

    def test_a_lista_da_escola(self):
        self.writes()
        self.S.write_config(dict(self.S.load_config(), lista=["Caderno"], repor={"casa": True}))
        names = ["Caderno", "Fita crepe", "Papel higiênico", "Cola branca"] + [f"Item {n}" for n in range(60)]
        response = {"escola": True, "itens": [{"produto": n} for n in names]}
        self.S.call_ai_task = lambda *a, **k: response
        def le(text=""):
            self.S.READINGS["t"] = {"status": "lendo"}
            self.S.read_list("t", [], text)
            return self.S.READINGS["t"]["itens"]
        its = le()
        self.assertEqual(len(its), 64)
        self.assertEqual([(i.get("ja_na_lista"), bool(i.get("em_casa")), bool(i.get("escola"))) for i in its[:4]], [(True, False, False), (False, True, True), (False, False, True), (False, False, False)])
        response.pop("escola")
        self.assertEqual((len(le()), any(i.get("escola") for i in le())), (64, False), "a lista do mercado pode pedir papel higiênico")
        self.assertTrue(any(i.get("escola") for i in le("Lista de material escolar do Davi")))
        response["escola"] = True
        self.S.correria_photos = lambda a, b: [(b"x", "image/jpeg")]
        t = self.S.read_correria_file({}, None)
        self.assertIn("- Fita crepe [a casa já tem 2, no Escritório] [a escola não pode pedir]", t)
        self.assertIn("(Lei 12.886/2013)", t)


if __name__ == "__main__":
    unittest.main()
