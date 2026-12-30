"""A ordem dos cartões do Relatório e os escondidos, guardados à parte dos Gráficos, e o PDF na mesma ordem. E as Novidades da versão, no Sobre.
Números e pessoas inventados."""
import json
import unittest
from datetime import datetime
import unittest.mock as mock

from shared.card_order import in_saved_order
from tests.test_rounds import Base, S
from tests.test_server import request_url
from reports import report_correria as report

NOW = datetime(2026, 12, 25, 10, 0)
HOME = [{"id": "saude_da_casa", "titulo": "Saúde da casa", "sinal": "ruim", "frase": "Uma coisa pede atenção.", "nota": 90, "apps": [{"nome": "GerencIA", "total": 5, "ruins": 1}],
         "linhas": [{"titulo": "Contas atrasadas", "nome": "GerencIA", "valor": "1"}]},
        {"id": "acaba_14_dias", "titulo": "O que acaba em 14 dias", "sinal": "neutro", "frase": "Uma coisa acaba.", "linhas": [{"titulo": "Arroz", "nome": "EconomIA", "valor": "em 2 dias"}]}]
ALWAYS = ["Rondas feitas", "Rondas atrasadas", "Por ronda", "Por cômodo", "Por pessoa", "Gráficos da casa", "Saúde da casa", "O que acaba em 14 dias", "Histórico"]


def data(**more):
    hist = [{"ronda": "casa", "onde": "Sala", "em": "2026-12-24T18:30:00", "pessoa": "Ana", "perguntas": 3},
            {"ronda": "semana", "onde": "", "em": "2026-12-23T19:00:00", "pessoa": "Beto", "perguntas": 2}]
    due_date = [{"ronda": "casa", "nome": "Ronda da casa", "onde": "Quarto", "dias": 40, "prazo": 30, "atrasada": True}]
    d = report.report_data(hist, [{"id": "casa", "nome": "Ronda da casa"}, {"id": "semana", "nome": "Ronda da semana"}], due_date, due_dates={"casa": 30}, date_range="30d", now=NOW)
    return dict(d, casa=HOME, **more)


def title_list(d, **k):
    """Os títulos das seções do PDF, na ordem em que saem."""
    spoken_list, orig = [], report.pdf.Document.text
    with mock.patch.object(report.pdf.Document, "text", lambda doc, x, y, s, *a, **kw: (spoken_list.append(s), orig(doc, x, y, s, *a, **kw))[1]):
        report.generate_pdf(d, now=NOW, **k)
    return [s if s in ALWAYS else "Histórico" for s in spoken_list if s in ALWAYS or s.startswith("Histórico (")], spoken_list


class NoPdf(unittest.TestCase):
    def test_em_ordem(self):
        ids = ["a", "b", "c", "d"]
        for order, leaves in (([], ids), (["d", "a"], ["d", "b", "c", "a"]), (["c"], ["a", "b", "c", "d"]), (["d", "c", "b", "a"], ["d", "c", "b", "a"]),
                           (["x", "b"], ["a", "b", "c", "d"]), (["b", "a"], ["b", "a", "c", "d"]), (None, ids)):
            self.assertEqual(in_saved_order(ids, order), leaves, order)

    def test_a_ordem_de_sempre(self):
        self.assertEqual(title_list(data())[0], ALWAYS)

    def test_a_ordem_guardada_e_os_escondidos(self):
        order = ["historico", "casa:acaba_14_dias", "resumo", "pessoas", "casa:saude_da_casa", "rondas", "comodos", "atrasadas"]
        self.assertEqual(title_list(data(), order=order)[0], ["Histórico", "Gráficos da casa", "O que acaba em 14 dias", "Rondas feitas", "Por pessoa",
                                                            "Gráficos da casa", "Saúde da casa", "Por ronda", "Por cômodo", "Rondas atrasadas"],
                         "os da casa que não ficam juntos têm, cada um, o título deles em cima")
        self.assertEqual(title_list(data(), hidden_items=["resumo", "casa:saude_da_casa", "atrasadas", "historico"])[0], ["Por ronda", "Por cômodo", "Por pessoa", "Gráficos da casa", "O que acaba em 14 dias"])
        self.assertEqual(title_list(data(), order=["casa:que_nao_existe_mais"], hidden_items=["casa:outro"])[0], ALWAYS, "um gráfico que saiu não atrapalha")

    def test_tudo_escondido(self):
        t, spoken_list = title_list(data(), hidden_items=[*report.CARDS, "casa:saude_da_casa", "casa:acaba_14_dias"])
        self.assertEqual((t, report.NO_CARDS in spoken_list), ([], True))
        self.assertNotIn(report.NO_CARDS, title_list(data())[1])

    def test_sem_nada_no_periodo_os_numeros_continuam(self):
        d = dict(report.report_data([], [], [], now=NOW), casa=[])
        self.assertEqual(title_list(d, order=["comodos", "resumo"])[0], ["Rondas feitas"])


class InServer(Base):
    def test_guardada_a_parte_dos_graficos(self):
        self.assertEqual(S.app_state()["relatorio"], {"ordem": [], "ocultos": []}, "de início, a ordem de sempre")
        S.save_config({"relatorio_ordem": ["historico", "casa:saude_da_casa"], "relatorio_ocultos": ["comodos"]})
        self.assertEqual(S.app_state()["relatorio"], {"ordem": ["historico", "casa:saude_da_casa"], "ocultos": ["comodos"]})
        self.assertEqual(S.app_state()["graficos"], {"ordem": [], "ocultos": []}, "a dos Gráficos não muda junto")
        for bad in ("resumo", ["resumo", "resumo"], ["hoje"], ["q:placar"], ["casa:"], [1], ["resumo"] * (S.MAX_CARDS + 1)):
            for key in ("relatorio_ordem", "relatorio_ocultos"):
                with self.assertRaisesRegex(ValueError, "Essa ordem dos cartões não vale", msg=bad):
                    S.save_config({key: bad})
        S.write_config({**S.load_config(), "relatorio_ordem": ["resumo", "x", 3, "resumo"]})
        self.assertEqual(S.load_config()["relatorio_ordem"], ["resumo"], "do arquivo, só o que vale")
        S.save_config({"relatorio_ordem": [], "relatorio_ocultos": []})
        self.assertEqual(S.app_state()["relatorio"], {"ordem": [], "ocultos": []}, "o Voltar à ordem de sempre")

    def test_o_pdf_baixado_segue_a_ordem_da_casa(self):
        S.save_config({"relatorio_ordem": ["historico", "resumo"], "relatorio_ocultos": ["pessoas"]})
        seen = {}
        with mock.patch.object(S.report, "generate_pdf", side_effect=lambda d, **k: seen.update(k) or b"%PDF-1.4"):
            st, r = self.uncooked("/api/relatorio.pdf?periodo=30d")
        self.assertEqual((st, r[:4]), (200, b"%PDF"))
        self.assertEqual((seen["order"], seen["hidden_items"]), (["historico", "resumo"], ["pessoas"]))

    def uncooked(self, full_path):
        return request_url(self.url + full_path, "GET", None, self.HDR)

    def test_as_novidades(self):
        """A versão que está rodando e as cinco de antes, do CHANGELOG.md (a leitura dele é a do tests/test_news.py)."""
        st, r = self.j("/api/novidades")
        self.assertEqual(st, 200)
        self.assertEqual(r["versoes"][0]["versao"], S.VERSION)
        self.assertEqual(len(r["versoes"]), 6)
        self.assertTrue(all(v["itens"] for v in r["versoes"]), json.dumps(r)[:200])


if __name__ == "__main__":
    unittest.main()
