"""title_rules.py: as contas de onde a casa parou, feitas à mão: quantos episódios entre dois pontos, o que falta ver, o próximo, o que já saiu e o que
sai em cada dia, as páginas do mês e o que muda quando um título muda de situação. Tudo inventado (Ana e Beto)."""
import unittest

from tests import support  # noqa: F401 (põe o app no caminho)
from services import title_rules as R

ANA, BETO = "person.ana", "person.beto"
NOW = "2026-11-24T10:00:00"
TODAY = NOW[:10]
SEASONS = [{"n": 1, "episodios": 10}, {"n": 2, "episodios": 8}, {"n": 3, "episodios": 12}]


def ep(temp, n, day, minutes=None):
    return {"temp": temp, "ep": n, "data": day, "nome": "", **({"min": minutes} if minutes else {})}


def title(kind="serie", n=1, **more):
    base = {"id": f"t{n:08x}", "tipo": kind, "nome": f"Título {n}"}
    if kind == "serie":
        base.update(temporadas=SEASONS, ultimo=ep(3, 5, "2026-11-17"), proximo=ep(3, 6, "2026-12-01"))
    return R.clean_title({**base, **more})


def change(t, **fields):
    return R.do_change(t, fields, {ANA, BETO}, NOW)


class Episodes(unittest.TestCase):
    def test_quantos_entre_dois_pontos(self):
        # T1 com 10, T2 com 8, T3 com 12
        for a, b, n in (((0, 0), (1, 1), 1), ((0, 0), (2, 3), 13), ((1, 7), (1, 9), 2), ((1, 7), (2, 1), 4), ((1, 7), (3, 2), 13), ((2, 8), (3, 1), 1), ((3, 2), (1, 7), 0), ((2, 2), (2, 2), 0)):
            self.assertEqual(R.eps_between(SEASONS, a, b), n, (a, b))
        self.assertEqual(R.eps_between(None, (1, 7), (2, 3)), 3, "sem o tamanho das temporadas, os da última")
        self.assertEqual(R.eps_between([SEASONS[0], SEASONS[2]], (1, 9), (3, 1)), 2, "uma temporada que a fonte não diz não conta")

    def test_o_que_falta_ver(self):
        for (temp, n), missing in {(0, 0): 23, (1, 10): 13, (2, 8): 5, (3, 4): 1, (3, 5): 0, (3, 7): 0}.items():
            self.assertEqual(R.still_missing(title(temp=temp, ep=n)), missing, (temp, n))
        self.assertIsNone(R.still_missing(title(ultimo=None)))
        self.assertIsNone(R.still_missing(title("filme")))

    def test_o_depois_do_ultimo_visto(self):
        for (temp, n), after in {(0, 0): (1, 1), (1, 9): (1, 10), (1, 10): (2, 1), (2, 8): (3, 1), (3, 12): None}.items():
            self.assertEqual(R.following(title(temp=temp, ep=n)), after, (temp, n))
        self.assertEqual(R.following(title(temporadas=SEASONS[1:])), (2, 1), "a lista começa na segunda")
        self.assertEqual(R.following(title(temporadas=SEASONS[1:], temp=1, ep=4)), (2, 1), "a que a casa via saiu da fonte")
        self.assertEqual(R.following(title(temporadas=[SEASONS[0], SEASONS[2]], temp=1, ep=10)), (3, 1))
        self.assertIsNone(R.following(title(temporadas=[])))

    def test_o_que_ja_saiu(self):
        t = title()
        self.assertEqual([R.is_released(t, 3, n, "2026-11-30") for n in (5, 6)], [True, False])
        self.assertEqual([R.is_released(t, 3, n, "2026-12-01") for n in (6, 7)], [True, False], "no dia, só o de hoje")
        self.assertEqual([R.is_released(t, temp, n, TODAY) for temp, n in ((1, 10), (2, 8), (4, 1))], [True, True, False])
        self.assertTrue(R.is_released(title(ultimo=None, proximo=None), 1, 1, TODAY), "sem saber, vale")

    def test_o_proximo_so_anda_no_que_saiu(self):
        t = title(temp=3, ep=5)
        with self.assertRaisesRegex(R.RuleError, r"o próximo sai em 01/12/2026"):
            R.next_ep(t, NOW)
        self.assertEqual((t["temp"], t["ep"]), (3, 5))
        R.next_ep(t, "2026-12-01T08:00:00")
        self.assertEqual((t["temp"], t["ep"], t["situacao"]), (3, 6, "quero"))
        end = title(temp=3, ep=11, fim=True, ultimo=ep(3, 12, "2026-11-17"), proximo=None)
        R.next_ep(end, NOW)
        self.assertEqual((end["ep"], end["situacao"], end["visto_em"]), (12, "visto", TODAY), "o último de uma série que acabou")
        on = title(temp=3, ep=11, ultimo=ep(3, 12, "2026-11-17"), proximo=None)
        R.next_ep(on, NOW)
        self.assertEqual((on["ep"], on["situacao"]), (12, "quero"), "a que ainda pode voltar fica na lista")


class WhatLeaves(unittest.TestCase):
    def test_o_dia_de_cada_um(self):
        self.assertEqual(R.leaves_on(title(), TODAY), "2026-12-01")
        self.assertEqual(R.leaves_on(title(ultimo=ep(3, 5, TODAY)), TODAY), TODAY, "o de hoje, que a fonte já conta como o último")
        self.assertEqual(R.leaves_on(title(proximo=ep(3, 6, "2026-11-23")), TODAY), "", "ontem já foi")
        for kind in ("filme", "jogo"):
            self.assertEqual([R.leaves_on(title(kind, data=day), TODAY) for day in ("2026-11-23", TODAY, "2026-12-25", "")], ["", TODAY, "2026-12-25", ""], kind)
            self.assertEqual(R.leaves_on(title(kind, data="2026-12-25", situacao="visto"), TODAY), "")
        self.assertEqual(R.leaves_on(title("livro"), TODAY), "")

    def test_a_ordem_e_ate_quando(self):
        d = R.clear_data({"titulos": [title("jogo", 1, nome="Ábaco", data=TODAY), title("filme", 2, nome="Zebra", data=TODAY), title("filme", 3, nome="Água", data=TODAY),
                                      title("serie", 4, nome="Vale", ultimo=ep(3, 5, TODAY)), title("filme", 5, nome="Amanhã", data="2026-11-25"), title("filme", 6, nome="Depois", data="2026-11-26")]})
        names = lambda *a, **k: [t["nome"] for _, t in R.they_leave(d, TODAY, *a, **k)]  # noqa: E731
        self.assertEqual(names(), ["Vale", "Água", "Zebra", "Ábaco"], "a série, o filme e o jogo, cada um pelo nome sem acento")
        self.assertEqual(names("2026-11-25"), ["Vale", "Água", "Zebra", "Ábaco", "Amanhã"])
        self.assertEqual(names("2026-11-26", kinds=("filme",)), ["Água", "Zebra", "Amanhã", "Depois"])

    def test_o_que_cabe_no_tempo(self):
        movie, no_time = title("filme", duracao=120), title("filme")
        self.assertEqual([R.fits(movie, m) for m in (119, 120, 0)], [False, True, True])
        self.assertEqual([R.fits(no_time, 500), R.fits(no_time, 0)], [False, True], "sem saber quanto dura, só quando tudo cabe")
        self.assertEqual([R.fits(title(ultimo=ep(3, 5, "2026-11-17", 45)), m) for m in (44, 45)], [False, True])
        self.assertEqual([R.fits(title(), m) for m in (59, 60)], [False, True], "o episódio sem a duração conta como 1 hora")


class Changes(unittest.TestCase):
    def test_o_dia_em_que_viu(self):
        self.assertEqual([R.watched_date(d, TODAY) for d in (TODAY, "2024-02-29")], [TODAY, "2024-02-29"])
        for wrong in ("2026-11-25", "2026-02-29", "24/11/2026", "", None, 20261124):
            with self.assertRaises(R.RuleError, msg=str(wrong)):
                R.watched_date(wrong, TODAY)
        t = change(title("filme"), situacao="visto", visto_em="2026-10-02")
        self.assertEqual(t["visto_em"], "2026-10-02")
        self.assertEqual(change(t, visto_em="2026-09-30")["visto_em"], "2026-09-30", "corrigir o dia do que já foi visto")
        with self.assertRaisesRegex(R.RuleError, "só do que já foi concluído"):
            change(title("filme"), visto_em="2026-09-30")

    def test_o_livro_as_paginas_e_o_mes(self):
        t = title("livro", pagina=120, paginas=300, paginas_mes={"2026-10": 70})
        change(t, pagina=150)
        self.assertEqual((t["pagina"], t["paginas_mes"]), (150, {"2026-10": 70, "2026-11": 30}))
        change(t, pagina=140)
        self.assertEqual(t["paginas_mes"]["2026-11"], 20, "voltar a página desconta")
        for fields, error in (({"pagina": 301}, "300 páginas"), ({"paginas": 139}, "A página marcada é a 140"), ({"pagina": -1}, "número"), ({"paginas": 0}, "número")):
            with self.assertRaisesRegex(R.RuleError, error):
                change(t, **fields)
        self.assertEqual(change(t, paginas=140)["paginas"], 140, "o total igual à página marcada")
        change(t, paginas=320)
        change(t, situacao="visto", visto_em="2026-10-31")
        self.assertEqual((t["pagina"], t["paginas_mes"]), (0, {"2026-10": 70 + 180, "2026-11": 20}), "o que faltava conta no mês em que acabou")
        change(t, pagina=5)
        self.assertEqual((t["situacao"], t["visto_em"], t["pagina"], t["paginas_mes"]["2026-11"]), ("quero", None, 5, 25), "a página de um Lido: lendo de novo")

    def test_o_jogo_jogando_acompanhando_e_jogado(self):
        state = lambda t: (t["situacao"], t["jogando"], t["acompanhando"], t["visto_em"])  # noqa: E731
        t = title("jogo")
        self.assertEqual((state(change(t, jogando=True)), R.playing(t), R.followed(t)), (("quero", True, False, None), True, False))
        self.assertEqual((state(change(t, acompanhando=True)), R.playing(t), R.followed(t)), (("quero", False, True, None), False, True))
        self.assertEqual((state(change(t, situacao="visto")), R.playing(t), R.followed(t)), (("visto", False, False, TODAY), False, False))
        self.assertEqual(state(change(t, acompanhando=True)), ("quero", False, True, None), "zerado, e de olho nas expansões")
        change(t, situacao="visto")
        self.assertEqual(state(change(t, jogando=True)), ("quero", True, False, None), "jogando de novo")
        self.assertEqual(state(change(t, jogando=False)), ("quero", False, False, None))

    def test_tirar_a_marca_de_um_concluido_nao_o_traz_de_volta(self):
        for kind, fields in (("livro", {"pagina": 0}), ("jogo", {"jogando": False}), ("jogo", {"acompanhando": False})):
            t = change(title(kind), situacao="visto", visto_em="2026-10-02")
            self.assertEqual((change(t, **fields)["situacao"], t["visto_em"]), ("visto", "2026-10-02"), fields)

    def test_cada_campo_so_no_seu_tipo(self):
        for kind, fields in (("filme", {"jogando": True}), ("serie", {"acompanhando": True}), ("filme", {"pagina": 3}), ("jogo", {"paginas": 30}), ("livro", {"temp": 1, "ep": 1}), ("filme", {"cada": True})):
            with self.assertRaises(R.RuleError, msg=(kind, fields)):
                change(title(kind, quem=[ANA, BETO]), **fields)

    def test_o_dia_para_terminar(self):
        t = title()
        for day, error in (("2026-11-23", "de hoje em diante"), ("2026-02-30", "é uma data"), ("amanhã", "é uma data")):
            with self.assertRaisesRegex(R.RuleError, error):
                change(t, terminar=day)
        self.assertEqual(change(t, terminar=TODAY)["terminar"], TODAY)
        self.assertEqual(change(t, situacao="visto")["terminar"], "")
        with self.assertRaisesRegex(R.RuleError, "já foi concluído"):
            change(t, terminar="2026-12-31")
        self.assertEqual(change(t, terminar="2026-12-31", situacao="quero")["terminar"], "2026-12-31")
        with self.assertRaisesRegex(R.RuleError, "só num livro ou numa série"):
            change(title("filme"), terminar="2026-12-31")

    def test_a_serie_marcada_como_vista(self):
        self.assertEqual([(t["temp"], t["ep"]) for t in (change(title(temp=1, ep=2), situacao="visto"), change(title(ultimo=None), situacao="visto"))], [(3, 5), (3, 12)],
                         "vai até o último que saiu; sem ele, até o fim da última temporada")
        t = change(title(temp=1, ep=2), situacao="visto", temp=2, ep=3)
        self.assertEqual((t["temp"], t["ep"], t["situacao"]), (2, 3, "visto"), "o episódio que a pessoa disse vale")

    def test_varios_de_uma_vez(self):
        d = R.clear_data({"titulos": [title("filme", 1, quem=["person.saiu"]), title("jogo", 2)], "categorias": {"filme": [{"id": "c000001", "nome": "Família"}]}})
        one, two = (t["id"] for t in d["titulos"])
        changed = R.batch(d, [{"id": one, "campos": {"categoria": "c000001", "nome": "Outro"}}, {"id": two, "campos": {"situacao": "visto", "visto_em": "2026-11-01"}}], {ANA}, NOW)
        self.assertEqual([(t["nome"], t["categoria"], t["situacao"], t["visto_em"]) for t in changed], [("Título 1", "c000001", "quero", None), ("Título 2", "", "visto", "2026-11-01")])
        R.batch(d, [{"id": one, "campos": {"quem": ["person.saiu", ANA]}}], {ANA}, NOW)
        self.assertEqual(d["titulos"][0]["quem"], ["person.saiu", ANA], "quem já estava e não é mais da casa fica")
        with self.assertRaisesRegex(R.RuleError, "person.saiu"):
            R.batch(d, [{"id": two, "campos": {"quem": ["person.saiu"]}}], {ANA}, NOW)
        with self.assertRaisesRegex(R.RuleError, "não está mais na lista"):
            R.batch(d, [{"id": "t99999999", "campos": {}}], {ANA}, NOW)


class InSight(unittest.TestCase):
    def test_os_tipos_desligados_e_os_concluidos(self):
        d = R.clear_data({"titulos": [title("filme", 1), title("filme", 2, situacao="visto"), title("jogo", 3), title("jogo", 4, situacao="visto"), title("serie", 5)]})
        seen = lambda: [int(t["id"][1:], 16) for t in R.visible(d)]  # noqa: E731
        self.assertEqual(seen(), [1, 2, 3, 4, 5])
        d["ajustes"]["tipos"]["jogo"] = False
        self.assertEqual(seen(), [1, 2, 5])
        d["ajustes"]["historico"] = False
        self.assertEqual(seen(), [1, 5], "sem guardar o que foi concluído, só o que falta ver")
        d["ajustes"]["tipos"]["jogo"] = True
        self.assertEqual(seen(), [1, 3, 5])


if __name__ == "__main__":
    unittest.main()
