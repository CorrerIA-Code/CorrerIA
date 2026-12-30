"""O ano da casa: o cartão de cada app, as rondas daqui, quem precisa de atualização e o PDF (o ano.py). Os apps são falsos; nomes, listas e valores
inventados."""
import json
import re
import unittest
import zlib
from datetime import date, datetime


from services import year_correria as N
from integrations import apps as A
from services import indicators as I

TODAY = date(2026, 12, 26)
FIELDS = {"graficos": {"type": "boolean"}, "ano": {"type": "integer"}}


def of_year(n=312, **k):
    return {"ano": 2026, "desde": "2026-01-01", "ate": "2026-12-26", "feito": {"n": n, "um": "tarefa feita", "muitos": "tarefas feitas"},
            "pessoas": {"Beto": 120, "Ana": 148}, "meses": {"2026-06": 30, "2026-07": 41, "2025-07": 9, "x": 1}, "mais": ["A lista que mais andou foi Casa, com 90 tarefas."], **k}


class Apps:
    """Os apps de mentira: {app: (campos da ferramenta, resposta)}."""
    def __init__(self, **apps):
        self.apps, self.requests = apps, []

    def item_list(self):
        return [{"app": a, "nome": {"resolvia": "ResolvIA", "gerencia": "GerencIA", "memoria": "MemorIA", "odisseia": "OdisseIA"}[a], "ferramentas": True} for a in self.apps]

    def tools(self, a):
        fields = self.apps[a["app"]][0]
        if fields is None:
            raise A.NoResponse("fora do ar")
        return {"ferramentas": [{"nome": "indicadores", "entrada": {"type": "object", "properties": fields}}]}

    def use(self, a, name, args, who, client, timeout=None):
        self.requests.append((a["app"], name, args))
        r = self.apps[a["app"]][1]
        if isinstance(r, Exception):
            raise r
        return r if isinstance(r, str) else json.dumps(r)


def the_year(**apps):
    f = Apps(**apps)
    return f, N.YearInReview(I.Indicators(f, lambda *a: None), lambda *a: None)


class TestCard(unittest.TestCase):
    def test_limpar(self):
        c = N.clear(of_year(), {"app": "resolvia", "nome": "ResolvIA"}, 2026)
        self.assertEqual((c["n"], c["unidade"], c["campeao"], c["pessoas"], c["desde"]), (312, "tarefas feitas", ["julho", 41], [["Ana", 148], ["Beto", 120]], "2026-01-01"))
        self.assertEqual((sum(c["meses"]), len(c["meses"])), (71, 12), "o mês de outro ano fica de fora")
        self.assertEqual(N.clear(of_year(1), {"app": "x", "nome": "X"}, 2026)["unidade"], "tarefa feita")
        self.assertNotIn("campeao", N.clear(of_year(meses={"2026-01": 3, "2026-02": 3}), {"app": "x", "nome": "X"}, 2026), "num empate, ninguém")
        self.assertNotIn("campeao", N.clear(of_year(meses={"2026-01": 3}), {"app": "x", "nome": "X"}, 2026), "com um mês só, também não")
        for bad in (None, [], {}, of_year(-1), of_year(True), dict(of_year(), ano=2025), {"app": "x", "itens": []}):
            self.assertIsNone(N.clear(bad, {"app": "x", "nome": "X"}, 2026))
        c = N.clear(of_year(mais="x", pessoas=[1], meses=None, dinheiro=["Entraram R$ 10.", 3, None], desde="ontem"), {"app": "x", "nome": "X"}, 2026)
        self.assertEqual((c["mais"], c["pessoas"], c["dinheiro"], c["desde"]), ([], [], ["Entraram R$ 10.", "3"], ""))

    def test_conferir(self):
        self.assertEqual([N.check(x, TODAY) for x in ("", None, "2026", 2024)], [2026, 2026, 2026, 2024])
        for x in ("2027", "26", "abcd", "1999"):
            with self.assertRaisesRegex(ValueError, "até 2026"):
                N.check(x, TODAY)

    def test_as_rondas_daqui(self):
        h = [{"ronda": "a", "em": "2026-03-02T10:00:00", "pessoa": "Ana"}, {"ronda": "a", "em": "2026-07-02T10:00:00", "pessoa": "Beto"},
             {"ronda": "b", "em": "2026-07-03T10:00:00"}, {"ronda": "b", "em": "2025-07-03T10:00:00", "pessoa": "Ana"}]
        r = N.own(h, {"a": "Semanal"}, 2026, TODAY)
        self.assertEqual(r, {"ano": 2026, "desde": "2026-01-01", "feito": {"n": 3, "um": "ronda feita", "muitos": "rondas feitas"}, "pessoas": {"Ana": 1, "Beto": 1},
                             "meses": {"2026-03": 1, "2026-07": 2}, "mais": ["A ronda do ano foi Semanal: 2 vezes."]})
        self.assertEqual(N.own([], {}, 2026, TODAY)["desde"], "2026-12-26")


class TestAll(unittest.TestCase):
    def test_todos(self):
        f, o = the_year(resolvia=(FIELDS, of_year()), gerencia=({**FIELDS, "dinheiro": {}}, of_year(3, desde="2026-03-01", dinheiro=["Entraram R$ 10."])),
                    odisseia=(FIELDS, of_year(0, mais=[], meses={}, pessoas={}, desde="2026-12-26")))
        r = o.all_items(2026, False, N.own([], {}, 2026, TODAY))
        self.assertEqual(([c["app"] for c in r["apps"]], r["vazios"], r["faltam"], r["antes"]), (["resolvia", "gerencia"], ["OdisseIA", "CorrerIA"], [], True))
        self.assertTrue(all(p[2] == {"ano": 2026} for p in f.requests), "sem a chave, ninguém recebe o pedido dos valores")
        n = len(f.requests)
        o.all_items(2026)
        self.assertEqual(len(f.requests), n, "guardado por 10 minutos")
        o.all_items(2026, True)
        self.assertEqual(f.requests[n:], [("gerencia", "indicadores", {"ano": 2026, "dinheiro": True})], "só quem tem valores é perguntado de novo")

    def test_quem_falta(self):
        stale = {"graficos": {}}
        _f, o = the_year(resolvia=(stale, {}), gerencia=(stale, {}), memoria=(FIELDS, A.NoResponse("fora")), odisseia=(FIELDS, "[]"))
        r = o.all_items(2026)
        self.assertEqual((r["apps"], r["antes"]), ([], False))
        self.assertEqual(r["faltam"], ["Atualize ResolvIA e GerencIA para ver o ano deles.", "O MemorIA não respondeu agora.", "O OdisseIA mandou o ano num formato que não conheço."])
        _f, o = the_year(resolvia=(stale, {}), gerencia=(None, {}), odisseia=(FIELDS, "{"))
        self.assertEqual(o.all_items(2026)["faltam"], ["O GerencIA não respondeu agora.", "Atualize o ResolvIA para ver o ano dele.", "O OdisseIA mandou o ano num formato que não conheço."])


def texts(data):
    out = []
    for m in re.finditer(rb"/Length (\d+) /Filter /FlateDecode >>\nstream\n", data):
        ops = zlib.decompress(data[m.end():m.end() + int(m.group(1))])
        out.append(" ".join(re.sub(rb"\\(.)", rb"\1", t).decode("cp1252") for t in re.findall(rb"\(((?:\\.|[^\\)])*)\) Tj", ops)))
    return out


class TestPdf(unittest.TestCase):
    def test_o_pdf(self):
        c = N.clear(of_year(12345, dinheiro=["Entraram R$ 10 e saíram R$ 7."], desde="2026-03-10"), {"app": "gerencia", "nome": "GerencIA"}, 2026)
        d = {"ano": 2026, "apps": [dict(c, app=a) for a in ("gerencia", "resolvia", "correria", "outro")]}
        t = " ".join(texts(N.generate_pdf(d, "#FF5A4F", datetime(2026, 12, 26, 20, 0))))
        for x in ("O ano da casa · 2026", "26/12/2026 às 20:00", "12.345", "tarefas feitas", "O mês campeão foi julho, com 41.", "Entraram R$ 10 e saíram R$ 7.", "Ana 148 · Beto 120",
                  "Contado desde 10/03/2026."):
            self.assertIn(x, t)
        self.assertIn("os módulos na Conversa, no WhatsApp e em outras IAs", t)
        self.assertIn("os módulos num lugar só", " ".join(texts(N.generate_pdf(d, with_ai=False))))
        many = N.generate_pdf({"ano": 2026, "apps": [c] * 14}, "vermelho")
        self.assertGreater(len(texts(many)), 1, "o que não cabe vai para outra folha")
        self.assertIn("Nada registrado em 2025.", " ".join(texts(N.generate_pdf({"ano": 2025, "apps": []}))))


if __name__ == "__main__":
    unittest.main()
