"""O ano da casa: o que a casa concluiu num ano (o ano.py) e a ferramenta indicadores com o ano. Títulos inventados."""
import json
import unittest
from datetime import date
import unittest.mock as mock

from tests import support
from tests.support import S, pedir

ano = S.ano_da_casa

PESSOAS = [{"id": "person.ana", "nome": "Ana Exemplo"}, {"id": "person.beto", "nome": "Beto Exemplo"}]
HOJE = date(2026, 11, 24)


def titulo(n, tipo="filme", situacao="visto", visto="", **k):
    return {"id": f"t{n:08d}", "nome": f"Título {n}", "tipo": tipo, "situacao": situacao, "visto_em": visto, "criado": "2026-03-02T10:00:00", "quem": [], "generos": [], **k}


def casa(*titulos, **aj):
    d = S.R.limpar_dados({"titulos": [], "ajustes": {"tipos": {"livro": True}}})
    d["titulos"] = list(titulos)
    d["ajustes"].update(quem=True, correria=True, **aj)
    return d


class TestAno(unittest.TestCase):
    def test_o_ano(self):
        d = casa(titulo(1, visto="2026-07-04", quem=["person.ana", "person.beto"], generos=["Comédia"]),
                 titulo(2, visto="2026-07-20", quem=["person.ana"], generos=["Comédia", "Drama"]), titulo(3, "livro", visto="2026-04-01", paginas_mes={"2026-03": 1200, "2025-12": 9}),
                 titulo(4, visto="2025-12-31", criado="2025-12-01T10:00:00"), titulo(5, "serie", "quero"))
        r = ano.da_casa(d, 2026, PESSOAS, {"dias": {"2026-05-01": {"ep": {"t00000005": 3}}, "2025-05-01": {"ep": {"t00000005": 8}}}}, HOJE)
        self.assertEqual(r, {"app": "odisseia", "ano": 2026, "desde": "2026-01-01", "ate": "2026-11-24", "pessoas": {"Ana": 2, "Beto": 1},
                             "feito": {"n": 3, "um": "título concluído", "muitos": "títulos concluídos"}, "meses": {"2026-07": 2, "2026-04": 1},
                             "mais": ["2 filmes, 1 livro.", "3 episódios vistos.", "1.200 páginas lidas.", "O gênero do ano foi Comédia, com 2 títulos."]})
        r = ano.da_casa(d, 2025, PESSOAS, None, HOJE)
        self.assertEqual((r["feito"]["n"], r["desde"], r["ate"], r["mais"]), (1, "2025-12-01", "2025-12-31", ["9 páginas lidas."]))

    def test_sem_nada_e_sem_o_quem(self):
        r = ano.da_casa(casa(), 2026, PESSOAS, None, HOJE)
        self.assertEqual((r["feito"]["n"], r["desde"], r["meses"], r["mais"]), (0, "2026-11-24", {}, []))
        d = casa(titulo(1, visto="2026-07-04", quem=["person.ana"]))
        d["ajustes"]["quem"] = False
        self.assertEqual(ano.da_casa(d, 2026, PESSOAS, None, HOJE)["pessoas"], {})


class TestFerramenta(unittest.TestCase):
    def test_com_o_ano(self):
        support.limpar()
        support.fixar_hoje(self)
        base = support.Servidor.subir()
        S.guardar_chave(support.CHAVE)
        pedir(base, "POST", "/api/ajustes", {"correria": True})
        S.salvar_titulos(casa(titulo(1, visto="2026-07-04")))
        cab = {"Authorization": "Bearer " + S.CORRERIA.chave()}
        with mock.patch.object(S, "pessoas", return_value=PESSOAS):
            st, r = pedir(base, "POST", "/api/integracao/ferramentas", {"nome": "indicadores", "argumentos": {"ano": 2026}}, cab=cab)
            self.assertEqual((st, json.loads(r["texto"])["feito"]["n"]), (200, 1), r)
            for x, erro in ((26, "ano: use 4 números, como 2026."), ("2026", "ano é um número inteiro."), (True, "ano é um número inteiro.")):
                st, r = pedir(base, "POST", "/api/integracao/ferramentas", {"nome": "indicadores", "argumentos": {"ano": x}}, cab=cab)
                self.assertEqual((st, r["erro"]), (400, erro))


if __name__ == "__main__":
    unittest.main()
