"""Os Gráficos e o Relatório no limite de cada conta: o primeiro dia do período, a diferença de um só, o dia em que uma espera vira 6 meses, os meses que as datas cortam."""
import unittest
from datetime import date, timedelta

from tests import support  # noqa: F401 (a pasta do app no caminho, e nada fora dela)
from reports import report_odisseia as REL
from services import title_rules as R

TODAY = date(2026, 11, 24)
PEOPLE_LIST = [{"id": "person.ana", "nome": "Ana Silva"}, {"id": "person.beto", "nome": "Beto Lima"}]


def ago(n):
    return (TODAY - timedelta(days=n)).isoformat()


def title(i, kind, name, created=ago(3), **x):
    return dict({"id": f"t{i:08x}", "tipo": kind, "nome": name, "situacao": "quero", "criado": created + "T10:00:00"}, **x)


def house(*titles, kinds=("filme", "serie", "jogo", "livro"), **settings):
    return R.clear_data({"titulos": list(titles), "ajustes": dict({"tipos": {k: k in kinds for k in R.KINDS}}, **settings)})


def series(i, name, **x):
    """Uma série em andamento, com três episódios que já saíram e ninguém viu."""
    return title(i, "serie", name, **dict({"temp": 1, "ep": 2, "temporadas": [{"n": 1, "episodios": 5}], "ultimo": {"temp": 1, "ep": 5, "data": "2026-01-10"}}, **x))


def charts(r):
    return {g["k"]: g for g in r["graficos"]}


class Waiting(unittest.TestCase):
    def test_o_tempo_por_extenso(self):
        self.assertEqual([REL.time_txt(n) for n in (1, 59, 60, 89, 90, 364, 365, 729, 730)],
                         ["1 dia", "59 dias", "2 meses", "2 meses", "3 meses", "12 meses", "1 ano", "1 ano", "2 anos"])

    def test_em_que_faixa_cai_cada_espera(self):
        films = [title(i, "filme", f"Filme {n}", ago(n)) for i, n in enumerate((30, 31, 91, 92, 183, 184, 365, 366), 1)]
        g = REL.age(house(*films, title(20, "filme", "Sai hoje", ago(0), data=TODAY.isoformat()), title(21, "filme", "Sai amanhã", ago(400), data=ago(-1)))["titulos"], TODAY)
        self.assertEqual([x["n"] for x in g["linhas"]], [2, 2, 2, 2, 1], "30 dias é até 1 mês; 183, até 6 meses; o que sai amanhã não espera pela casa")
        self.assertEqual((g["total"], g["velhos"], g["frase"]), (9, 3, "3 de 9 esperam há mais de 6 meses."))

    def test_parada_ha_um_mes(self):
        d = house(series(1, "Rio Lua", atualizado=ago(30)), series(2, "Mar Alto", atualizado=ago(29)))
        g = REL.stopped(d["titulos"], None, TODAY)
        self.assertEqual([(x["nome"], x["dias"], x["ha"], x["onde"]) for x in g["parados"]], [("Rio Lua", 30, "30 dias", "T1 E2")])
        self.assertEqual(g["frase"], "1 de 2 em andamento não anda há mais de um mês: continue ou largue.")


class OneMore(unittest.TestCase):
    """A diferença de um só já é subir, e já é a fila crescer."""

    def test_um_episodio_a_mais(self):
        prog = {"dias": {"2026-09-10": {"ep": {"t00000001": 2}}, "2026-10-05": {"ep": {"t00000001": 3}}, "2026-11-02": {"ep": {"t00000001": 1}}}}
        g = charts(REL.data(house(series(1, "Rio Lua")), "12m", today=TODAY, prog=prog))["episodios"]
        self.assertEqual((g["frase"], g["sinal"], g["total"]), ("Em outubro, 3 episódios: 1 a mais que no mês antes.", "bom", 6))
        self.assertEqual([f"{c['rotulo']}/{c['ano']}" for c in g["colunas"]], ["dez/2025", "jan/2026", "fev/2026", "mar/2026", "abr/2026", "mai/2026", "jun/2026", "jul/2026", "ago/2026",
                                                                               "set/2026", "out/2026", "nov/2026"])
        self.assertEqual([c["n"] for c in g["colunas"]][-3:], [2, 3, 1])

    def test_a_fila_cresceu_um(self):
        d = house(title(1, "filme", "Cidade Sol"))
        g = charts(REL.data(d, "mes", today=TODAY))["fila"]
        self.assertEqual((g["frase"], g["sinal"]), ("1 entrou e 0 foram concluídos: a fila cresceu 1.", "ruim"))
        month = next(x for x in REL.indicators(d, today=TODAY)["itens"] if x["id"] == "fila_mes")
        self.assertEqual((month["valor"], month["sinal"], month["detalhe"]), (1, "ruim", "1 entrou e 0 foram concluídos"))

    def test_jogar_um_jogo_nao_diminui_o_em_andamento(self):
        ongoing = lambda *ts: next(n["valor"] for n in REL.data(house(*ts), today=TODAY)["numeros"] if n["k"] == "andamento")  # noqa: E731
        self.assertEqual(ongoing(series(1, "Rio Lua")), 1)
        self.assertGreaterEqual(ongoing(series(1, "Rio Lua"), title(2, "jogo", "Jogo Coral", jogando=True)), 1)


class Periods(unittest.TestCase):
    def test_o_primeiro_dia_do_mes_conta(self):
        d = house(title(1, "filme", "Cidade Sol", "2026-10-31"), title(2, "filme", "Noite Clara", "2026-11-01"))
        self.assertEqual([t["nome"] for g in REL.data(d, "mes", today=TODAY, items=True)["itens"] for t in g["titulos"]], ["Noite Clara"])

    def test_um_dia_so(self):
        self.assertEqual(REL.limits("outro", TODAY, "2026-11-10", "2026-11-10"), ("2026-11-10", "2026-11-10"))
        r = REL.data(house(title(1, "filme", "Cidade Sol", "2026-11-10")), "outro", today=TODAY, src="2026-11-10", until="2026-11-10")
        self.assertEqual((r["contagem"], r["periodo_nome"]), ("1 título · 10 de nov", "10 de nov"))

    def test_mais_de_um_ano_fica_com_os_12_ultimos_meses(self):
        months = [c["mes"] for c in charts(REL.data(house(title(1, "filme", "Cidade Sol", "2026-11-10")), "outro", today=TODAY, src="2025-09-01"))["fila"]["colunas"]]
        self.assertEqual((len(months), months[0], months[-1]), (12, "2025-12", "2026-11"))

    def test_os_meses_que_as_datas_cortam(self):
        self.assertEqual(REL.clipped(("2026-08-02", "2026-10-01"), TODAY), {"2026-08", "2026-10"}, "do dia 2 em diante e até o dia 1º, os dois ficam pela metade")
        self.assertEqual(REL.clipped(("2026-08-01", "2026-09-30"), TODAY), set())
        self.assertEqual(REL.clipped(("2026-11-01", "2026-11-24"), TODAY), set(), "até hoje, o de agora já fica de fora por ser o de agora")

    def test_sem_nada_no_periodo(self):
        d = house(title(1, "filme", "Cidade Sol", "2026-01-10"))
        self.assertEqual(charts(REL.data(d, "outro", today=TODAY, src="2026-11-20", until="2026-11-24"))["fila"]["vazio"], "O gráfico aparece quando um título entrar na lista ou for concluído.")
        self.assertEqual(charts(REL.data(d, "outro", today=TODAY, src="2026-10-20", until="2026-11-23"))["fila"]["vazio"], "Nada nesse período.")


class House(unittest.TestCase):
    def test_com_dois_tipos_ligados(self):
        d = house(title(1, "filme", "Cidade Sol"), series(2, "Rio Lua"), series(3, "Mar Alto"), kinds=("filme", "serie"))
        self.assertEqual([(x["nome"], x["n"]) for x in charts(REL.data(d, today=TODAY))["tipos"]["linhas"]], [("Filmes", 1), ("Séries", 2)])

    def test_os_itens_primeiro_o_que_a_casa_quer(self):
        d = house(title(1, "filme", "Aurora", situacao="visto", visto_em="2026-11-05", ano=2001), title(2, "filme", "Zebra", ano=2020), title(3, "filme", "Lua"))
        self.assertEqual([(t["nome"], t["ano"], t["visto"]) for t in REL.data(d, today=TODAY, items=True)["itens"][0]["titulos"]], [("Lua", "", False), ("Zebra", 2020, False), ("Aurora", 2001, True)])

    def test_quem_so_com_duas_pessoas(self):
        d = house(title(1, "filme", "Aurora", situacao="visto", visto_em="2026-11-05", quem=["person.ana"]))
        self.assertIn("quem_filme", charts(REL.data(d, people_list=PEOPLE_LIST, today=TODAY)))
        self.assertNotIn("quem_filme", charts(REL.data(d, people_list=PEOPLE_LIST[:1], today=TODAY)), "morando só, não há placar")

    def test_os_numeros_de_cada_pessoa_para_o_correria(self):
        films = [title(1, "filme", "Aurora", situacao="visto", visto_em="2026-11-05", quem=["person.ana"]), title(2, "filme", "Lua", quem=["person.ana", "person.beto"])]
        people = lambda who, **settings: REL.indicators(house(*films, **settings), who, TODAY).get("pessoas")  # noqa: E731
        self.assertEqual(people(PEOPLE_LIST), {"Ana": {"fila": 1, "em_andamento": 0, "parados": 0, "feitas_30_dias": 1}, "Beto": {"fila": 1, "em_andamento": 0, "parados": 0, "feitas_30_dias": 0}})
        self.assertIsNone(people(PEOPLE_LIST, quem=False), "com o Marcar quem vê desligado, nada por pessoa")
        self.assertIsNone(people(PEOPLE_LIST[:1]))

    def test_a_cor_que_uma_pessoa_ja_tem_nao_vai_para_outra(self):
        self.assertEqual(REL.people_colors([{"id": "person.ana", "cor": "azul"}, {"id": "person.beto"}, {"id": "person.davi"}]), {"person.ana": "azul", "person.beto": "rosa", "person.davi": "verde"})

    def test_os_jogos_sem_plataforma_nos_numeros_do_correria(self):
        d = house(title(1, "jogo", "Jogo Coral", plataformas=["PC", "Switch"]), title(2, "jogo", "Mar Alto", plataformas=["PC"]))
        x = next(x for x in REL.indicators(d, today=TODAY)["itens"] if x["id"] == "sem_plataforma")
        self.assertEqual((x["valor"], x["sinal"], x["detalhe"]), (1, "ruim", "Jogo Coral"))


if __name__ == "__main__":
    unittest.main()
