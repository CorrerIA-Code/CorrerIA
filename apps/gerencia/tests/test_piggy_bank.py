"""O cofrinho de cada criança (piggy_bank.py), a mesada que o CronologIA manda e as ferramentas do CorrerIA. Pessoas e valores inventados."""
import json
import os
import unittest
from datetime import date

from tests.base import Server, import_server
S = import_server()
from ai import chat  # noqa: E402
from services import piggy_bank as C  # noqa: E402
from ai import tools_gerencia as F  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

TODAY = date(2026, 11, 2)


def safe_box(name="Davi", *mov, wants=None):
    return {"id": "co-" + name.lower(), "nome": name, "mov": [{"id": f"cm-{k}", "data": m[0], "nome": m[1], "valor": m[2]} for k, m in enumerate(mov)],
            **({"quer": {"nome": wants[0], "valor": wants[1]}} if wants else {})}


DAVI = safe_box("Davi", ("2026-10-12", "Mesada", 20), ("2026-10-19", "Mesada", 25.5), ("2026-10-20", "Figurinhas", -12.3), wants=("Patins", 180))


def home(*cs):
    d = S.empty()
    d["cofrinhos"] = json.loads(json.dumps(cs))
    return d


class Accounts(unittest.TestCase):
    def test_o_saldo_e_o_que_falta(self):
        self.assertEqual(C.summary(home(DAVI, safe_box("Carla", ("2026-10-12", "Mesada", 200), wants=("Livro", 90)), safe_box("Beto"))),
                         [{"nome": "Davi", "saldo": 33.2, "quer": "Patins", "custa": 180, "falta": 146.8}, {"nome": "Carla", "saldo": 200, "quer": "Livro", "custa": 90, "falta": 0},
                          {"nome": "Beto", "saldo": 0}])

    def test_a_mesada_nao_soma_duas_vezes(self):
        d, body = home(), {"pessoa": "Davi", "valor": 12.5, "nome": "Mesada de 5 a 11 de out", "data": "2026-10-12", "ref": "2026-10-05|Davi"}
        C.receive(d, body, TODAY, lambda: "x")
        C.receive(d, dict(body, pessoa="davi", valor=99), TODAY, lambda: "y")
        self.assertEqual(d["cofrinhos"], [{"id": "co-x", "nome": "Davi", "mov": [{"id": "cm-x", "data": "2026-10-12", "nome": "Mesada de 5 a 11 de out", "valor": 12.5, "ref": "2026-10-05|Davi"}]}])
        C.receive(d, dict(body, ref="2026-10-12|Davi", data="2027-01-01", nome=""), TODAY, lambda: "z")
        self.assertEqual((C.balance(d["cofrinhos"][0]), d["cofrinhos"][0]["mov"][1]["data"], d["cofrinhos"][0]["mov"][1]["nome"]), (25, "2026-11-02", "Mesada"))
        C.receive(d, {"pessoa": "Carla", "valor": 0}, TODAY, lambda: "w")
        self.assertEqual(d["cofrinhos"][1], {"id": "co-w", "nome": "Carla", "mov": []}, "o valor 0 só abre o cofrinho")
        for bad in ({"pessoa": "", "valor": 1}, {"pessoa": "Davi", "valor": -1}, {"pessoa": "Davi", "valor": 1e9}):
            with self.assertRaises(ValueError):
                C.receive(d, bad, TODAY, lambda: "q")
        d = {"cofrinhos": [safe_box(f"P{k}") for k in range(40)]}
        C.open_(d, "Davi", lambda: "q")
        self.assertEqual(len(d["cofrinhos"]), 41, "um para cada um, quantos forem")

    def test_o_que_vem_estragado(self):
        bom = safe_box("Davi", ("2026-10-12", "Mesada", 20))
        self.assertEqual(C.clear([bom, dict(bom, nome="DAVI"), {"id": "x"}, {"nome": "Sem id"}, {"id": "co-c", "nome": " Carla ", "mov": [7, {"data": "ontem", "valor": 3}, {"data": "2026-10-01", "valor": "4"}], "quer": {"nome": "Nada", "valor": 0}},
                                   {"id": "co-b", "nome": "Beto", "mov": "x", "quer": 3}]),
                         [bom, {"id": "co-c", "nome": "Carla", "mov": [{"id": "cm-2", "data": "2026-10-01", "nome": "", "valor": 4}]}, {"id": "co-b", "nome": "Beto", "mov": []}])
        self.assertEqual(S.normalize({"cofrinhos": [bom, 3]})["cofrinhos"], [bom])

    def test_a_conversa_sabe(self):
        self.assertIn("Davi | R$ 33,20 | Patins (R$ 180,00, faltam R$ 146,80)", "\n".join([str(chat.summary(home(DAVI), TODAY))] + chat.benefit_rows(home(DAVI), TODAY)).replace("\u00a0", " "))


class Route(unittest.TestCase):
    def test_o_cronologia_manda_e_le(self):
        s = Server()
        self.addCleanup(s.stop)
        with open(os.path.join(s.dirs["share"], "integracao.json"), encoding="utf-8") as f:
            hdr = {"Authorization": f"Bearer {json.load(f)['chave']}"}
        body = {"pessoa": "Davi", "valor": 12.5, "nome": "Mesada", "data": "2026-10-12", "ref": "2026-10-05|Davi"}
        for _ in range(2):  # a mesma mesada mandada de novo não soma duas vezes
            self.assertEqual(s.post("/api/integracao/cofrinho", body, header_map=hdr)[0], 200)
        self.assertEqual(s.get("/api/integracao/contas", header_map=hdr)[2]["cofrinhos"], [{"nome": "Davi", "saldo": 12.5}])
        self.assertEqual(s.post("/api/integracao/cofrinho", {"pessoa": "", "valor": 1}, header_map=hdr)[0], 400)


class Tools(unittest.TestCase):
    def asks(self, which, d, **a):
        t, changed = F.call_fn(which, a, d, TODAY)
        return t.replace("\u00a0", " "), changed

    def test_ler(self):
        t, changed = self.asks("cofrinhos", home(DAVI, safe_box("Beto")))
        self.assertFalse(changed)
        r = json.loads(t)["cofrinhos"]
        self.assertEqual((r[0]["saldo"], r[0]["falta"], r[0]["entrou_e_saiu"][0]), (33.2, 146.8, {"data": "2026-10-20", "nome": "Figurinhas", "valor": -12.3}))
        self.assertEqual([x["nome"] for x in json.loads(self.asks("cofrinhos", home(DAVI, safe_box("Beto")), pessoa="beto")[0])["cofrinhos"]], ["Beto"])
        self.assertEqual(json.loads(self.asks("cofrinhos", home())[0]), {"cofrinhos": [], "aviso": "Nenhum cofrinho."})
        with self.assertRaises(definitions.ToolError):
            self.asks("cofrinhos", home(DAVI), pessoa="Carla")

    def test_mudar(self):
        d = home()
        self.assertEqual(self.asks("mudar_cofrinho", d, pessoa="Davi", acao="pôr", valor=50, nome="Presente da avó"), ("Davi tem R$ 50,00.", True))
        self.assertEqual(self.asks("mudar_cofrinho", d, pessoa="davi", acao="quer", valor=80, nome="Patins")[0], "Davi tem R$ 50,00. Faltam R$ 30,00 para Patins.")
        self.assertEqual(self.asks("mudar_cofrinho", d, pessoa="Davi", acao="pôr", valor=40, data="ontem")[0], "Davi tem R$ 90,00. Já dá para Patins.")
        self.assertEqual(self.asks("mudar_cofrinho", d, pessoa="Davi", acao="gastar", valor=80, nome="Patins")[0], "Davi tem R$ 10,00. Faltam R$ 70,00 para Patins.")
        self.assertEqual(self.asks("mudar_cofrinho", d, pessoa="Davi", acao="quer", valor=0)[0], "Davi tem R$ 10,00.")
        self.assertEqual([(m["data"], m["nome"], m["valor"]) for m in d["cofrinhos"][0]["mov"]], [("2026-11-02", "Presente da avó", 50), ("2026-11-01", "Entrou", 40), ("2026-11-02", "Patins", -80)])
        for a in ({"pessoa": "Carla", "acao": "gastar", "valor": 1}, {"pessoa": "Davi", "acao": "quer", "valor": 9}, {"pessoa": "Davi", "acao": "dobrar", "valor": 9}, {"pessoa": "", "acao": "pôr", "valor": 9},
                  {"pessoa": "Davi", "acao": "pôr", "valor": 9, "data": "2026-11-03"}, {"pessoa": "Davi", "acao": "pôr", "valor": 0}):
            with self.assertRaises(definitions.ToolError):
                self.asks("mudar_cofrinho", d, **a)


if __name__ == "__main__":
    unittest.main()
