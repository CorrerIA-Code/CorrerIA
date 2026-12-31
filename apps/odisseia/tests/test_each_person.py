"""OdisseIA: o que sai nos próximos 30 dias, para a agenda da casa (o share/odisseia/integracao.json que a CronologIA lê), e o «Cada um no seu»: cada
pessoa de Quem com o episódio em que parou. Tudo inventado (Ana e Beto); o hoje é 24/11/2026."""
import json
import os
import unittest
import unittest.mock as mock

from tests import support, test_leaving_soon as SA
from tests.support import S

R, F, TODAY, ANA, BETO = SA.R, SA.F, SA.TODAY, SA.ANA, SA.BETO


def mar(**more):  # uma temporada de 8, com 5 no ar
    return SA.series(1, "Mar Alto", "2026-12-01", "2026-11-17", **dict({"quem": [ANA, BETO], "temp": 1, "ep": 3}, **more))


def at(n):
    return {"temp": 1 if n else 0, "ep": n}


class Rules(unittest.TestCase):
    def t(self, **more):
        return R.clean_title(mar(**more))

    def change(self, t, **fields):
        return R.do_change(t, fields, {ANA, BETO, "person.davi"}, support.TODAY)

    def test_cada_um_comeca_onde_a_casa_parou(self):
        t = self.t()
        self.assertNotIn("cada", t, "desligado de início")
        self.assertEqual((R.each_one(t), R.where_stopped(t, ANA)), ([], (1, 3)))
        self.change(t, cada=True)
        self.assertEqual(t["cada"], {ANA: at(3), BETO: at(3)})
        self.change(t, temp=1, ep=5, pessoa=ANA)
        self.assertEqual([R.where_stopped(t, p) for p in (ANA, BETO, None, "person.davi")], [(1, 5), (1, 3), (1, 5), (1, 5)], "a casa: quem está mais à frente")
        self.assertEqual((R.still_missing(R.sight(t, ANA)), R.still_missing(R.sight(t, BETO)), R.following(R.sight(t, BETO))), (0, 2, (1, 4)))
        self.change(t, cada=True)
        self.assertEqual(t["cada"], {ANA: at(5), BETO: at(3)}, "ligar de novo não apaga")
        self.change(t, temp=0, pessoa=ANA)
        self.assertEqual((t["temp"], t["ep"], t["cada"][ANA]), (1, 3, at(0)))
        self.change(t, ep=4)
        self.assertEqual(t["cada"], {ANA: at(4), BETO: at(4)}, "sem dizer de quem: o de todos")
        self.assertEqual(R.clean_title(json.loads(json.dumps(t)))["cada"], t["cada"])
        d = {"ajustes": {"quem": False}}
        self.assertEqual((R.each_one(t), R.each_one(t, d)), ([ANA, BETO], []), "sem o Marcar quem vê, não vale")
        self.change(t, cada=False)
        self.assertEqual(("cada" in t, t["temp"], t["ep"]), (False, 1, 4))

    def test_quem_entra_e_quem_sai(self):
        t = self.change(self.change(self.t(), cada=True), temp=1, ep=5, pessoa=ANA)
        self.change(t, quem_tira=[ANA])
        self.assertEqual((R.each_one(t), R.where_stopped(t, BETO)), ([], (1, 3)), "uma pessoa só: o Parou em é o dela")
        self.change(t, ep=4)
        self.change(t, quem_poe=[ANA])
        self.assertEqual([R.where_stopped(t, p) for p in (ANA, BETO)], [(1, 5), (1, 4)], "quem volta segue de onde parou")
        self.change(t, quem_poe=["person.davi"])
        self.assertEqual((R.where_stopped(t, "person.davi"), t["ep"]), ((0, 0), 5), "quem chega começa do início")
        self.change(t, quem=[])
        self.assertEqual((t["temp"], t["ep"]), (1, 5))
        t["cada"] = {ANA: at(5)}
        self.change(t, quem=[BETO, "person.davi"])
        self.assertEqual([R.where_stopped(t, p) for p in t["quem"]], [(1, 5), (1, 5)], "ninguém de antes: de onde a casa parou")

    def test_o_que_nao_vale(self):
        t = self.t(quem=[ANA])
        for fields in ({"cada": True}, {"temp": 1, "ep": 2, "pessoa": ANA}, {"temp": 1, "ep": 9}):
            with self.assertRaises(R.RuleError):
                self.change(t, **fields)
        with self.assertRaises(R.RuleError):
            self.change(R.clean_title(SA.tit(2, "filme", "Rio Lua", quem=[ANA, BETO])), cada=True)
        crooked = R.clean_title(mar(cada={ANA: {"temp": 1}, BETO: 7, "beto": at(2), "person.davi": at(2)}))
        self.assertEqual(crooked["cada"], {ANA: at(0), BETO: at(0), "person.davi": at(2)})
        self.assertNotIn("cada", R.clean_title(mar(cada=[1])))

    def test_o_proximo_de_cada_um_e_o_fim(self):
        t = self.change(dict(self.t(fim=True), proximo=None), cada=True)
        R.next_ep(t, support.TODAY, ANA)
        R.next_ep(t, support.TODAY, ANA)
        self.assertEqual((t["cada"], t["situacao"]), ({ANA: at(5), BETO: at(3)}, "quero"), "o fim de uma pessoa não é o da casa")
        with self.assertRaises(R.RuleError):
            R.next_ep(t, support.TODAY, ANA)
        R.next_ep(t, support.TODAY, BETO)
        R.next_ep(t, support.TODAY, BETO)
        self.assertEqual((t["situacao"], t["visto_em"]), ("visto", TODAY), "todos chegaram")
        t = self.change(self.t(), cada=True)
        self.change(t, situacao="visto")
        self.assertEqual(t["cada"], {ANA: at(5), BETO: at(5)})

    def test_escrito_a_mao_com_menos_episodios(self):
        t = dict(self.t(), cada={ANA: at(7), BETO: at(2)}, ep=7)
        d = {"titulos": [t], "ajustes": {"tipos": {"serie": True}}, "categorias": {"serie": []}}
        R.write_out(d, {"id": t["id"], "nome": "Mar Alto", "temporadas": 1, "episodios": 4}, [], support.TODAY)
        self.assertEqual((t["cada"], t["temp"], t["ep"]), ({ANA: at(0), BETO: at(2)}, 1, 2))


    def test_duas_pessoas_com_o_mesmo_primeiro_nome(self):
        """«Ana» com a Ana Lua e a Ana Sol em casa: o título ia para a primeira da lista, sem avisar."""
        house = [{"id": "person.ana_lua", "nome": "Ana Lua"}, {"id": "person.ana_sol", "nome": "Ana Sol"}, {"id": BETO, "nome": "Beto Rio"}]
        self.assertEqual(F.ids_of(["ana sol", "beto"], house), ["person.ana_sol", BETO])
        with self.assertRaisesRegex(F.ToolError, "Há mais de uma pessoa com o nome Ana: Ana Lua, Ana Sol. Diga qual, com o nome inteiro."):
            F.ids_of(["Ana"], house)
        self.assertEqual(F.ids_of(["Ana"], [*house, {"id": ANA, "nome": "Ana"}]), [ANA], "o nome inteiro vale antes do primeiro nome")


class Home(SA.Base):
    def title(self):
        return S.read()["titulos"][0]

    def seen_items(self):
        return sum((S.progress_read()["dias"].get(TODAY) or {}).get("ep", {}).values())

    def test_o_toque_o_desfazer_e_o_andamento(self):
        self.home(mar(), quem=True)
        tid = self.title()["id"]
        before = self.seen_items()
        r = S.change_title({"acao": "mudar", "id": tid, "campos": {"cada": True}})
        self.assertNotIn("cada", r["antes"])
        S.change_title({"acao": "proximo", "id": tid, "ep": [1, 4], "pessoa": ANA})
        r = S.change_title({"acao": "proximo", "id": tid, "ep": [1, 4], "pessoa": ANA})
        self.assertIsNone(r["antes"], "o segundo toque de um toque duplo não anda")
        r = S.change_title({"acao": "proximo", "id": tid, "ep": [1, 4], "pessoa": BETO})
        self.assertEqual((self.title()["cada"], r["antes"]["cada"][BETO]), ({ANA: at(4), BETO: at(4)}, at(3)))
        self.assertEqual(self.seen_items() - before, 1, "o episódio que a casa viu conta uma vez")
        S.change_title({"acao": "desfazer", "id": tid, "antes": r["antes"]})
        self.assertEqual((self.title()["cada"], self.title()["ep"]), ({ANA: at(4), BETO: at(3)}, 4))
        for fields in ({"quem_tira": [ANA]}, {"quem_poe": [ANA]}):
            S.change_title({"acao": "mudar", "id": tid, "campos": fields})
        self.assertEqual((self.title()["ep"], self.seen_items() - before), (4, 1), "entrar e sair de Quem não é ver episódio")
        S.change_title({"acao": "desfazer", "id": tid, "antes": {"temp": 1, "ep": 3}})
        self.assertEqual(("cada" in self.title(), self.title()["ep"]), (False, 3))

    def calls(self, name, person=None, **a):
        d = S.read()
        text, wrote = F.call_fn(name, a, d, S.people_list(), person=person, now=support.TODAY)
        if wrote:
            S.save_titles(d)
        return text

    def test_as_ferramentas(self):
        self.home(mar(), quem=True)
        with self.assertRaises(F.ToolError):
            self.calls("proximo_episodio", titulo="Mar Alto", de_quem="Beto")
        self.assertIn("Ana parou em T1 E3 (faltam 2), Beto parou em T1 E3 (faltam 2)", self.calls("marcar", titulo="Mar Alto", cada_um=True))
        self.assertIn("T1 E4 visto por Ana.", self.calls("proximo_episodio", ANA, titulo="Mar Alto"))
        self.assertIn("T1 E4 visto por Beto.", self.calls("proximo_episodio", ANA, titulo="Mar Alto", de_quem="Beto"))
        self.assertIn("Ana parou em T1 E4 (faltam 1), Beto não começou", self.calls("marcar", titulo="Mar Alto", temporada=0, de_quem="Beto"))
        with self.assertRaisesRegex(F.ToolError, "Diga de quem é o episódio .de_quem.: Ana ou Beto."):
            self.calls("proximo_episodio", titulo="Mar Alto")
        with self.assertRaisesRegex(F.ToolError, "episódio da temporada 1"):
            self.calls("marcar", BETO, titulo="Mar Alto", temporada=1)
        self.assertIn("em andamento, parou em T1 E4", self.calls("sugerir", quem=["Ana"]))
        self.assertNotIn("em andamento", self.calls("sugerir", quem=["Beto"]))
        self.assertIn("Beto parou em T1 E2", self.calls("marcar", titulo="Mar Alto", temporada=1, episodio=2, de_quem="todos"))
        self.assertIn(" · parou em T1 E2 · faltam 3", self.calls("marcar", titulo="Mar Alto", cada_um=False))
        self.assertIn("Beto parou em T1 E5", self.calls("marcar", BETO, titulo="Mar Alto", cada_um=True, episodio=5))
        self.home(mar(cada={ANA: at(1), BETO: at(3)}), quem=False)
        self.assertIn("T1 E4 visto.", self.calls("proximo_episodio", titulo="Mar Alto"))
        with self.assertRaisesRegex(F.ToolError, "Marcar quem vê"):
            self.calls("marcar", titulo="Mar Alto", cada_um=True)

    def calendar(self):
        with open(S.INTEGRATION_FILE, encoding="utf-8") as f:
            return json.load(f)

    def test_a_agenda_da_casa(self):
        S._calendar["corpo"] = None
        self.home(mar(quem=[BETO]), SA.tit(2, "filme", "Rio Lua", data=TODAY), SA.tit(3, "jogo", "Ilha Azul", data="2026-12-24", quem=[ANA, "person.sumiu"]),
                  SA.tit(4, "filme", "Vale Cinza", data="2026-12-25"), SA.tit(5, "filme", "Já visto", data=TODAY, situacao="visto"), quem=True)
        with mock.patch.dict(os.environ, {"ODISSEIA_HOST": "a1b2c3d4-odisseia"}):
            S.publish_calendar()
            j = self.calendar()
            self.assertEqual((j["app"], j["versao"], j["painel"]), ("odisseia", S.VERSION, "/app/a1b2c3d4_odisseia/"))
            self.assertEqual([(x["dia"], x["tipo"], x["titulo"], x["episodio"], x["quem"]) for x in j["saem"]],
                             [(TODAY, "filme", "Rio Lua", "", []), ("2026-12-01", "serie", "Mar Alto", "T1 E6", ["Beto"]), ("2026-12-24", "jogo", "Ilha Azul", "", ["Ana"])])
            with mock.patch.object(S.safe_files, "write") as g:
                S.publish_calendar()
            g.assert_not_called()
            self.home(SA.tit(2, "filme", "Rio Lua", data=TODAY, quem=[ANA]), quem=False)
            S.publish_calendar()
            self.assertEqual([(x["titulo"], x["quem"]) for x in self.calendar()["saem"]], [("Rio Lua", [])], "sem o Marcar quem vê, sem nomes")
        with mock.patch.dict(os.environ, {"ODISSEIA_HOST": "meu-pc"}):
            S.publish_calendar()
        self.assertIsNone(self.calendar()["painel"])
        os.remove(S.INTEGRATION_FILE)
        with mock.patch.object(S, "read", return_value=S._DidNotOpen()):
            S.publish_calendar()
        self.assertFalse(os.path.exists(S.INTEGRATION_FILE), "a lista que não abriu não vai")

    def test_o_laco_grava_e_nao_para(self):
        class Stop(BaseException):
            pass
        with mock.patch.object(S.time, "sleep", side_effect=[None, Stop()]), mock.patch.object(S, "sensors_iteration"), \
                mock.patch.object(S, "publish_calendar", side_effect=[OSError("cheio"), None]) as g, mock.patch.object(S, "log") as log:
            with self.assertRaises(Stop):
                S.sensors_loop()
        self.assertEqual((g.call_count, log.call_count), (2, 1))


if __name__ == "__main__":
    unittest.main()
