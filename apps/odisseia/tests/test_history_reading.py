"""Importar o que já vi, o arquivo torto: a planilha sem os nomes das colunas ou com uma linha mais curta, a lista colada com vírgulas, o dia escrito de outro jeito e o filme que
parece série. Só a leitura, sem o TMDB; o hoje é 24/11/2026."""
import datetime
import json
import os
import time
import unittest
from unittest import mock

from tests import support  # noqa: F401 (a pasta do app no caminho, e nada fora dela)
from services import history_columns, watch_history as AS

TODAY = datetime.date(2026, 11, 24)


def read(text, order=None, choice=None):
    return AS.read(text.encode("utf-8"), order, TODAY, choice)


def short(text, order=None):
    """[(nome, série?, dia, {temporada: [episódios]})], na ordem do arquivo"""
    return [(t["nome"], t["serie"], t["dia"], {n: list(e) for n, e in t["temps"].items()}) for t in read(text, order)["itens"]]


def names(text):
    return sorted(t["nome"] for t in read(text)["itens"])


def days(text, order=None):
    return {t["nome"]: t["dia"] for t in read(text, order)["itens"]}


class Pasted(unittest.TestCase):
    """Uma lista colada, um título por linha."""

    def test_um_titulo_so_que_e_um_numero(self):
        self.assertEqual(short("1984"), [("1984", None, None, {})])
        self.assertEqual(names("9\nM"), ["9", "M"])

    def test_a_primeira_linha_com_a_palavra_titulo(self):
        self.assertEqual(names("O Título Perdido na Ilha Distante do Farol das Marés\nRio Lua"), ["O Título Perdido na Ilha Distante do Farol das Marés", "Rio Lua"], "é um filme, não o nome da coluna")
        self.assertEqual(names("Título\nRio Lua\nMar Alto"), ["Mar Alto", "Rio Lua"], "este é o nome da coluna")

    def test_as_virgulas_de_alguns_nomes(self):
        self.assertEqual(names("Pedro, Ana, e o Mar\nRio Lua\nMar Alto\nFarol, Torre, e Vento\nVale Cinza"), ["Farol, Torre, e Vento", "Mar Alto", "Pedro, Ana, e o Mar", "Rio Lua", "Vale Cinza"])

    def test_um_texto_comprido_nao_e_um_titulo(self):
        self.assertEqual(names("Rio Lua\n" + "Uma família cruza o país num ônibus velho " * 6), ["Rio Lua"])


class Sheets(unittest.TestCase):
    """As planilhas, com e sem os nomes das colunas."""

    def test_sem_a_linha_dos_nomes(self):
        self.assertEqual(short('"Mar de Estrelas: Temporada 2: O Farol","25/12/2024"\n"Rio Lua","24/12/2024"\n'), [("Mar de Estrelas", True, "2024-12-25", {2: ["ofarol"]}), ("Rio Lua", None, "2024-12-24", {})])

    def test_sem_os_nomes_e_com_um_dia_so_no_meio(self):
        rows = [f"Farol {k} azul;nada" for k in range(1, 9)]
        rows[4] = "Farol 5 azul;2024-05-03"
        self.assertEqual(len(read("\n".join(rows).replace(";", ";;"))["itens"]), 8, "uma coluna com um dia só não é a do dia, e o primeiro título fica")

    def test_uma_linha_mais_curta(self):
        self.assertEqual(days("Rio Lua;2024-05-03\nMar Alto;2024-05-02\nSem dia\nTorre;2024-05-01\nVale Cinza;2024-04-30"),
                         {"Rio Lua": "2024-05-03", "Mar Alto": "2024-05-02", "Torre": "2024-05-01", "Vale Cinza": "2024-04-30", "Sem dia": None})
        self.assertEqual(days("O que vi\nRio Lua;2024-05-03\nMar Alto;2024-05-02\nTorre;2024-05-01\nVale Cinza;2024-04-30\nFarol;2024-04-29"),
                         {"Rio Lua": "2024-05-03", "Mar Alto": "2024-05-02", "Torre": "2024-05-01", "Vale Cinza": "2024-04-30", "Farol": "2024-04-29"}, "a linha de cima, sem dia, não é um título")
        self.assertEqual(days("Title,Date\nRio Lua,2024-05-03\nMar Alto\n"), {"Rio Lua": "2024-05-03", "Mar Alto": None})

    def test_o_separador_e_o_dos_nomes_das_colunas(self):
        self.assertEqual(days("Título;Data\nAna, a Menina;01/02/2023\nBeto, o Menino;13/02/2023\nRio; Mar, e Lua;14/02/2023\n")["Ana, a Menina"], "2023-02-01", "a vírgula é do nome")

    def test_o_perfil(self):
        self.assertEqual(names("Profile,Title,Date\nAna,Rio Lua,2024-05-03\nAna,Mar Alto,2024-05-02\n"), ["Mar Alto", "Rio Lua"], "um perfil só")
        self.assertEqual(names("Title,Date,Profile\nRio Lua,2024-05-03,Ana\nMar Alto,2024-05-02\n"), ["Mar Alto", "Rio Lua"])
        with self.assertRaisesRegex(ValueError, "mistura os perfis"):
            read("Profile,Title,Date\nAna,Rio Lua,2024-05-03\nBeto,Mar Alto,2024-05-02\n")

    def test_as_colunas_que_ninguem_conhece(self):
        with self.assertRaises(history_columns.Unknown) as e:
            read("Coisa,Aquilo,Isso\n12345,7,8\n")
        self.assertEqual((e.exception.names, e.exception.rows), (["Coisa", "Aquilo", "Isso"], [["12345", "7", "8"]]), "a pessoa escolhe pelos nomes das colunas")
        sheet = "Xis,Ípsilon,Zê\n" + "".join(f"777{k},{k},2024-05-0{k}\n" for k in range(1, 6)) + "7779\n"
        with self.assertRaises(history_columns.Unknown):
            read(sheet)
        got = read(sheet, choice={"nome": 0, "ep": 1, "data": 2})["itens"]
        self.assertEqual([(t["nome"], t["dia"], t["temps"]) for t in got if t["nome"] in ("7773", "7779")], [("7773", "2024-05-03", {0: {3: ("Episódio 3", "2024-05-03")}}), ("7779", None, {})])

    def test_um_json_dentro_de_outros(self):
        deep = lambda rows: json.dumps({"conta": {"dados": {"lista": {"itens": rows}}}})  # noqa: E731
        self.assertEqual(short(deep([{"title": "Rio Lua", "date": "2024-05-03"}])), [("Rio Lua", None, "2024-05-03", {})])
        with self.assertRaises(history_columns.Unknown) as e:
            read(deep([{"xis": "Rio Lua", "zê": 1}]))
        self.assertEqual((e.exception.names, e.exception.rows), (["xis", "zê"], [["Rio Lua", 1]]))


@unittest.skipUnless(hasattr(time, "tzset"), "o Windows não tem o time.tzset")
class Days(unittest.TestCase):
    """O dia, como cada site escreve."""

    def setUp(self):
        p = mock.patch.dict(os.environ, {"TZ": "America/Sao_Paulo"})
        p.start()
        time.tzset()
        self.addCleanup(time.tzset)
        self.addCleanup(p.stop)

    def test_os_segundos_e_os_milissegundos(self):
        noon = 1714734000  # 03/05/2024, 11:00 em Brasília
        self.assertEqual([str(AS._data(v)) for v in (str(noon), str(noon * 1000), float(noon), float(noon * 1000), noon * 1000)], ["2024-05-03"] * 5)
        self.assertEqual(short(json.dumps([{"title": "Rio Lua", "date": noon * 1000.0}])), [("Rio Lua", None, "2024-05-03", {})])

    def test_a_hora_de_londres(self):
        self.assertEqual(days("Title,Date\nRio Lua,2024-05-03T01:00:00Z\nMar Alto,2024-05-03 01:00:00\n"), {"Rio Lua": "2024-05-02", "Mar Alto": "2024-05-03"}, "1h de lá é a véspera aqui")
        self.assertEqual(days("Title,Start Time (UTC)\nRio Lua,2024-05-03 01:00:00\n"), {"Rio Lua": "2024-05-02"}, "quem diz que é de lá é o nome da coluna")

    def test_o_ano_com_dois_numeros(self):
        self.assertEqual(days("Title,Date\nRio Lua,3 mar 24\nMar Alto,12 de maio de 2023\n"), {"Rio Lua": "2024-03-03", "Mar Alto": "2023-05-12"})

    def test_o_dia_13_decide_e_o_12_nao(self):
        self.assertEqual(days("Title,Date\nRio Lua,03/13/2024\nMar Alto,04/05/2024\n"), {"Rio Lua": "2024-03-13", "Mar Alto": "2024-04-05"})
        self.assertEqual(read("Title,Date\nRio Lua,03/12/2023\nMar Alto,04/05/2024\n")["pergunta"]["texto"], "03/12/2023", "dezembro ou março: quem sabe é a pessoa")

    def test_um_dia_que_nao_existe(self):
        self.assertEqual(days("Title,Date\nRio Lua,00/05/2024\n"), {"Rio Lua": None})


class Series(unittest.TestCase):
    """O que é série e o que é filme."""

    def test_a_coluna_do_episodio_diz_que_e_serie(self):
        self.assertEqual(short("Title,Episode Title,Date\nMar de Estrelas,O Farol,2024-05-03\n"), [("Mar de Estrelas", True, "2024-05-03", {0: ["ofarol"]})])

    def test_a_serie_sem_dizer_o_episodio(self):
        self.assertEqual(short("Title,Type,Date\nMar de Estrelas,Series,2024-05-03\n"), [("Mar de Estrelas", True, "2024-05-03", {})])

    def test_o_filme_com_um_x_no_nome(self):
        self.assertEqual(short("Title,Type,Date\nDistrito 4x20,Movie,2024-05-03\n"), [("Distrito 4x20", False, "2024-05-03", {})])

    def test_o_nome_com_dois_pontos(self):
        self.assertEqual(names("Title,Date\nMar Alto,2024-05-03\nMar Alto: O Farol,2024-05-02\nMar Alto: A Volta: Parte Final,2024-05-01\n"), ["Mar Alto", "Mar Alto: A Volta: Parte Final", "Mar Alto: O Farol"],
                         "três filmes: um só com três pedaços não faz uma série")
        self.assertEqual(short("Title,Date\nVale Cinza: Vale Cinza 2: O Farol,2024-05-02\nVale Cinza: Vale Cinza 2: A Ponte,2024-05-01\n"), [("Vale Cinza", True, "2024-05-02", {2: ["ofarol", "aponte"]})])

    def test_o_mesmo_nome_escrito_de_outro_jeito(self):
        self.assertEqual(short("Title,Date\nRio Lua,2024-05-03\nRIO LUA,2024-05-01\n"), [("Rio Lua", None, "2024-05-03", {})])


if __name__ == "__main__":
    unittest.main()
