"""OdisseIA 0.84.0, as ideias aprovadas em 25/12 para as listas, no servidor: a data em que viu, a Situação de vários com o Desfazer, a
planilha e a foto do Escrever à mão. A casa é inventada (Ana e Beto) e o hoje é 24/11/2026."""
import base64
import io
import os
import re
import unittest
import zipfile

from tests import support
from tests.support import S, ask_for

ANA = "person.ana"
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")


class Lists(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = support.Server.do_upload()

    def setUp(self):
        support.clear()
        support.pin_today(self)
        d = S.read()
        d["ajustes"]["tipos"] = {"filme": True, "serie": True, "jogo": True, "livro": True}
        d["categorias"]["filme"] = [{"id": "c000001", "nome": "Sessão da tarde", "cor": "azul"}]
        d["titulos"] = [dict({"situacao": "quero", "quem": []}, **t) for t in (
            {"id": "t0000f001", "tipo": "filme", "nome": "Rio & Lua", "quem": [ANA], "categoria": "c000001"}, {"id": "t0000f002", "tipo": "filme", "nome": "Alto Mar", "situacao": "visto", "visto_em": "2026-10-02"},
            {"id": "t0000a001", "tipo": "serie", "nome": "Torre", "temporadas": [{"n": 1, "episodios": 6}], "temp": 1, "ep": 2},
            {"id": "t0000c001", "tipo": "livro", "nome": "Farol", "pagina": 20, "paginas": 200})]
        S.save_titles(d)

    def do_send(self, **c):
        return ask_for(self.base, "POST", "/api/titulo", c)

    def title(self, i):
        return next(t for t in S.read()["titulos"] if t["id"] == i)

    def test_a_data_em_que_viu(self):
        st, r = self.do_send(acao="mudar", id="t0000f002", campos={"visto_em": "2026-11-20"})
        self.assertEqual((st, r["titulo"]["visto_em"], r["antes"]["visto_em"]), (200, "2026-11-20", "2026-10-02"))
        self.do_send(acao="desfazer", id="t0000f002", antes=r["antes"])
        self.assertEqual(self.title("t0000f002")["visto_em"], "2026-10-02")
        for fields, error in (({"visto_em": "2026-11-25"}, "até hoje"), ({"visto_em": "2026-02-30"}, "AAAA-MM-DD"), ({"visto_em": 20}, "AAAA-MM-DD"), ({"visto_em": None}, "AAAA-MM-DD")):
            with self.subTest(campos=fields):
                st, r = self.do_send(acao="mudar", id="t0000f002", campos=fields)
                self.assertEqual(st, 400)
                self.assertIn(error, r["erro"])
        st, r = self.do_send(acao="mudar", id="t0000f001", campos={"visto_em": "2026-11-20"})
        self.assertEqual((st, "concluído" in r["erro"]), (400, True), "a data é só do que já foi concluído")
        # junto com o Visto; e as páginas que faltavam do livro contam no mês da data
        self.assertEqual(self.do_send(acao="mudar", id="t0000c001", campos={"situacao": "visto", "visto_em": "2026-09-30"})[1]["titulo"]["visto_em"], "2026-09-30")
        self.assertEqual(self.title("t0000c001")["paginas_mes"], {"2026-09": 180})

    def test_varios_de_uma_vez_e_o_desfazer(self):
        items = [{"id": "t0000a001", "campos": {"situacao": "visto", "visto_em": "2026-11-10"}}, {"id": "t0000f002", "campos": {"visto_em": "2026-11-10"}}, {"id": "t0000f001", "campos": {"categoria": ""}}]
        st, r = self.do_send(acao="lote", itens=items)
        self.assertEqual((st, sorted(r["antes"])), (200, ["t0000a001", "t0000f002"]), "o andamento de antes só de quem mudou")
        self.assertEqual([(self.title(i)["situacao"], self.title(i)["visto_em"], self.title(i).get("ep")) for i in ("t0000a001", "t0000f002")], [("visto", "2026-11-10", 6), ("visto", "2026-11-10", None)])
        st, _ = self.do_send(acao="lote", itens=[{"id": i, "campos": {}, "antes": r["antes"][i]} for i in r["antes"]])
        t = self.title("t0000a001")
        self.assertEqual((st, t["situacao"], t["visto_em"], t["temp"], t["ep"]), (200, "quero", None, 1, 2), "a série volta ao episódio em que estava")
        self.assertEqual(self.title("t0000f002")["visto_em"], "2026-10-02")
        self.assertEqual(self.do_send(acao="lote", itens=[{"id": "t0000a001", "campos": {}, "antes": 5}])[0], 400)

    def test_a_ferramenta_marcar(self):
        d, people_list = S.read(), S.people_list()
        use = lambda name, **a: S.tool_list.call_fn(name, a, d, people_list, now="2026-11-24T09:00:00")[0]  # noqa: E731
        self.assertIn("visto em 23/11/2026", use("marcar", titulo="Rio & Lua", situacao="visto", data="2026-11-23"))
        self.assertIn("visto em 01/11/2026", use("marcar", titulo="Alto Mar", data="2026-11-01"))
        self.assertIn("lido em 24/11/2026", use("marcar_varios", titulos=["Farol"], situacao="visto"))
        self.assertEqual(use("marcar_varios", titulos=["Farol", "Alto Mar"], data="2026-05-04").count("em 04/05/2026"), 2)
        with self.assertRaises(ValueError):
            use("marcar", titulo="Torre", data="2026-11-01")
        d["ajustes"]["historico"] = False
        fs = {f["nome"]: f["entrada"]["properties"] for f in S.tool_list.item_list(d)}
        self.assertFalse({"data", "situacao"} & set(fs["marcar"]) or {"data", "situacao"} & set(fs["marcar_varios"]), "sem guardar o que foi concluído, sem a data")

    def spreadsheet(self):
        st, b = ask_for(self.base, "GET", "/api/dados/planilha")
        self.assertEqual(st, 200)
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            x = z.read("xl/worksheets/sheet1.xml").decode()
        return [re.findall(r'<c r="([A-Z])\d+"[^>]*>(?:<is><t[^>]*>|<v>)([^<]*)', n) for n in re.findall(r"<row .*?</row>", x)]

    def test_a_planilha(self):
        ls = self.spreadsheet()
        self.assertEqual([v for _, v in ls[0]], ["Nome", "Tipo", "Situação", "Quem", "Categoria", "Concluído em"])
        self.assertEqual(ls[1], [("A", "Alto Mar"), ("B", "Filme"), ("C", "Visto"), ("F", "46297")], "a data como o Excel guarda: 02/10/2026")
        self.assertEqual(ls[2], [("A", "Rio &amp; Lua"), ("B", "Filme"), ("C", "Quero ver"), ("D", "Ana"), ("E", "Sessão da tarde")])
        self.assertEqual([[v for _, v in x][:3] for x in ls[3:]], [["Torre", "Série", "Vendo"], ["Farol", "Livro", "Lendo"]])
        # o que está desligado some daqui também
        d = S.read()
        d["ajustes"].update(quem=False, historico=False, tipos=dict(d["ajustes"]["tipos"], livro=False))
        S.save_titles(d)
        ls = self.spreadsheet()
        self.assertEqual([v for _, v in ls[0]], ["Nome", "Tipo", "Situação", "Categoria"])
        self.assertEqual([x[0][1] for x in ls[1:]], ["Rio &amp; Lua", "Torre"])

    def test_a_foto_do_escrito_a_mao(self):
        b64 = base64.b64encode(PNG).decode()
        st, r = self.do_send(acao="escrever", tipo="filme", nome="Filme da casa", foto=b64)
        t = r["titulo"]
        self.assertEqual((st, t["capa"]), (200, t["id"] + ".png"))
        st, datum = ask_for(self.base, "GET", "/api/capa/" + t["capa"])
        self.assertEqual((st, datum), (200, PNG))
        # mudar o nome não mexe na foto; o Tirar a foto apaga o arquivo
        self.assertEqual(self.do_send(acao="escrever", id=t["id"], nome="Filme de casa")[1]["titulo"]["capa"], t["capa"])
        self.assertEqual(self.do_send(acao="escrever", id=t["id"], nome="Filme de casa", sem_foto=True)[1]["titulo"]["capa"], "")
        self.assertFalse(os.path.exists(S.cover_path(t["capa"])))
        for bad in ("não é base64", base64.b64encode(b"GIF89a").decode()):
            st, r = self.do_send(acao="escrever", tipo="filme", nome="Outro", foto=bad)
            self.assertEqual((st, "foto" in r["erro"]), (400, True))
        self.assertNotIn("Outro", [t["nome"] for t in S.read()["titulos"]], "a foto que não abre não põe nada na lista")


if __name__ == "__main__":
    unittest.main()
