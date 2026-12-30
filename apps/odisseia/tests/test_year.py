"""O ano da casa: o que a casa concluiu num ano (o ano.py) e a ferramenta indicadores com o ano. Títulos inventados."""
import json
import unittest
from datetime import date
import unittest.mock as mock

from tests import support
from tests.support import S, ask_for

year = S.home_year

PEOPLE_LIST = [{"id": "person.ana", "nome": "Ana Exemplo"}, {"id": "person.beto", "nome": "Beto Exemplo"}]
TODAY = date(2026, 11, 24)


def title(n, kind="filme", situation="visto", seen="", **k):
    return {"id": f"t{n:08d}", "nome": f"Título {n}", "tipo": kind, "situacao": situation, "visto_em": seen, "criado": "2026-03-02T10:00:00", "quem": [], "generos": [], **k}


def home(*title_list, **aj):
    d = S.R.clear_data({"titulos": [], "ajustes": {"tipos": {"livro": True}}})
    d["titulos"] = list(title_list)
    d["ajustes"].update(quem=True, correria=True, **aj)
    return d


class TestYear(unittest.TestCase):
    def test_o_ano(self):
        d = home(title(1, seen="2026-07-04", quem=["person.ana", "person.beto"], generos=["Comédia"]),
                 title(2, seen="2026-07-20", quem=["person.ana"], generos=["Comédia", "Drama"]), title(3, "livro", seen="2026-04-01", paginas_mes={"2026-03": 1200, "2025-12": 9}),
                 title(4, seen="2025-12-31", criado="2025-12-01T10:00:00"), title(5, "serie", "quero"))
        r = year.of_home(d, 2026, PEOPLE_LIST, {"dias": {"2026-05-01": {"ep": {"t00000005": 3}}, "2025-05-01": {"ep": {"t00000005": 8}}}}, TODAY)
        self.assertEqual(r, {"app": "odisseia", "ano": 2026, "desde": "2026-01-01", "ate": "2026-11-24", "pessoas": {"Ana": 2, "Beto": 1},
                             "feito": {"n": 3, "um": "título concluído", "muitos": "títulos concluídos"}, "meses": {"2026-07": 2, "2026-04": 1},
                             "mais": ["2 filmes, 1 livro.", "3 episódios vistos.", "1.200 páginas lidas.", "O gênero do ano foi Comédia, com 2 títulos."]})
        r = year.of_home(d, 2025, PEOPLE_LIST, None, TODAY)
        self.assertEqual((r["feito"]["n"], r["desde"], r["ate"], r["mais"]), (1, "2025-12-01", "2025-12-31", ["9 páginas lidas."]))

    def test_sem_nada_e_sem_o_quem(self):
        r = year.of_home(home(), 2026, PEOPLE_LIST, None, TODAY)
        self.assertEqual((r["feito"]["n"], r["desde"], r["meses"], r["mais"]), (0, "2026-11-24", {}, []))
        d = home(title(1, seen="2026-07-04", quem=["person.ana"]))
        d["ajustes"]["quem"] = False
        self.assertEqual(year.of_home(d, 2026, PEOPLE_LIST, None, TODAY)["pessoas"], {})


class TestTool(unittest.TestCase):
    def test_com_o_ano(self):
        support.clear()
        support.pin_today(self)
        base = support.Server.do_upload()
        S.store_key(support.KEY)
        ask_for(base, "POST", "/api/ajustes", {"correria": True})
        S.save_titles(home(title(1, seen="2026-07-04")))
        hdr = {"Authorization": "Bearer " + S.CORRERIA.key()}
        with mock.patch.object(S, "people_list", return_value=PEOPLE_LIST):
            st, r = ask_for(base, "POST", "/api/integracao/ferramentas", {"nome": "indicadores", "argumentos": {"ano": 2026}}, hdr=hdr)
            self.assertEqual((st, json.loads(r["texto"])["feito"]["n"]), (200, 1), r)
            for x, error in ((26, "ano: use 4 números, como 2026."), ("2026", "ano é um número inteiro."), (True, "ano é um número inteiro.")):
                st, r = ask_for(base, "POST", "/api/integracao/ferramentas", {"nome": "indicadores", "argumentos": {"ano": x}}, hdr=hdr)
                self.assertEqual((st, r["erro"]), (400, error))


if __name__ == "__main__":
    unittest.main()
