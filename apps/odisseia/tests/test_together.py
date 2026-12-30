"""OdisseIA: a escolha (choose_together.py) e a rota dela, sem navegador. A casa é inventada (Ana, Beto e Carla)."""
import unittest
import unittest.mock as mock

from tests import test_server as TS
from tests.support import S

J = S.choose_together
ANA, BETO, CARLA = "person.ana", "person.beto", "person.carla"
THEY_CAN = [ANA, BETO, CARLA]
A, B, C = "t0000f001", "t0000f002", "t0000f003"


class Choice(unittest.TestCase):
    def setUp(self):
        self.t = 1000
        self.j, self.are_valid = J.TogetherSession(lambda: self.t), {A, B, C}

    def starts(self, who=(BETO,), ids=(A, B, C)):
        return self.j.start(ANA, list(who), list(ids), THEY_CAN, self.are_valid)

    def votes(self, who, *vote_list):
        for t, yes in vote_list:
            self.j.vote(who, t, yes, self.are_valid)

    def sees(self, who=ANA):
        return self.j.view(who, self.are_valid)

    def test_o_primeiro_que_todos_querem(self):
        self.assertIsNone(self.sees())
        self.assertEqual(self.starts((BETO, CARLA)), [BETO, CARLA])
        self.votes(ANA, (A, True), (B, True), (C, True))
        self.votes(BETO, (A, False), (B, True))
        self.assertIsNone(self.sees()["achou"], "falta a Carla")
        self.assertEqual(self.sees(BETO)["meus"], {A: False, B: True})
        self.assertEqual(self.sees()["quem"], [{"id": ANA, "n": 3}, {"id": BETO, "n": 2}, {"id": CARLA, "n": 0}])
        self.votes(CARLA, (A, True), (B, True))
        self.assertEqual(self.sees(CARLA)["achou"], {"id": B, "todos": True, "sims": 3})
        self.votes(CARLA, (C, True))
        self.assertNotIn(C, self.sees(CARLA)["meus"], "o resultado já saiu")

    def test_continuar_tira_o_que_ja_saiu(self):
        self.starts()
        self.votes(ANA, (A, True), (B, True), (C, False))
        self.votes(BETO, (A, True))
        self.assertEqual(self.sees()["achou"]["id"], A)
        self.j.follow(BETO, self.are_valid)
        self.assertEqual((self.sees()["ids"], self.sees()["achou"]), ([B, C], None))
        self.votes(BETO, (B, False), (C, False))
        self.assertEqual(self.sees()["achou"], {"id": B, "todos": False, "sims": 1}, "sem acordo, o mais votado")

    def test_ninguem_quis_e_ver_o_mais_votado_antes(self):
        self.starts(ids=(A, B))
        self.j.close(ANA, self.are_valid)
        self.assertEqual(self.sees()["achou"], {"id": "", "todos": False, "sims": 0})
        self.j.follow(ANA, self.are_valid)
        self.assertEqual((self.sees()["ids"], self.sees()["achou"]), ([A, B], None), "nada saiu: segue com os mesmos")
        self.votes(ANA, (A, False), (B, True))
        self.j.close(BETO, self.are_valid)
        self.assertEqual(self.sees(BETO)["achou"], {"id": B, "todos": False, "sims": 1})

    def test_mudar_a_resposta(self):
        self.starts()
        self.votes(ANA, (A, False), (A, None))
        self.assertEqual(self.sees()["meus"], {})
        self.votes(ANA, (B, None), ("t9", True))
        self.assertEqual(self.sees()["meus"], {})
        with self.assertRaises(ValueError):
            self.j.vote(ANA, A, "sim", self.are_valid)

    def test_sair_e_o_ja_vi(self):
        self.starts((BETO, CARLA))
        self.votes(ANA, (A, True))
        self.votes(BETO, (A, True))
        self.j.leave(CARLA, self.are_valid)
        self.assertEqual(self.sees()["achou"]["id"], A, "sem a Carla, os dois já concordam")
        self.assertIsNone(self.sees(CARLA))
        self.j.leave(ANA, self.are_valid)
        self.assertIsNone(self.sees(), "já viu")
        self.assertIsNotNone(self.sees(BETO))
        self.j.leave(BETO, self.are_valid)
        self.assertIsNone(self.j.s, "todos viram: acabou")
        self.j.leave(BETO, self.are_valid)
        self.starts()
        self.j.leave(BETO, self.are_valid)
        self.assertIsNone(self.j.s, "com um só, não há o que escolher")
        with self.assertRaisesRegex(ValueError, "terminou"):
            self.votes(ANA, (A, True))

    def test_o_titulo_que_saiu_da_lista_e_o_fim_depois_de_3_horas(self):
        self.starts()
        self.votes(ANA, (B, True), (C, False))
        self.votes(BETO, (B, False), (C, True))
        self.are_valid = {B, C}
        self.assertEqual((self.sees()["ids"], self.sees()["achou"]), ([B, C], {"id": B, "todos": False, "sims": 1}), "só faltava o que saiu")
        self.t += J.VALID_S + 1
        self.assertIsNone(self.sees())

    def test_comecar_recusa(self):
        for me, who, ids, sentence in (("", [BETO], [A, B], "login"), (ANA, [], [A, B], "com quem"), (ANA, "x", [A, B], "com quem"), (ANA, ["person.eva"], [A, B], "com quem"), (ANA, [BETO], [A], "mudaram"),
                                     (ANA, [BETO], [A, "t9"], "mudaram"), (ANA, [BETO], [[], A], "mudaram"), (ANA, [BETO], None, "mudaram")):
            with self.assertRaisesRegex(ValueError, sentence):
                self.j.start(me, who, ids, THEY_CAN, self.are_valid)
        self.starts()
        self.assertEqual(self.j.start(BETO, [ANA], [A, B], THEY_CAN, self.are_valid), [], "o Beto entra na escolha da Ana")
        self.assertEqual(self.sees(BETO)["de"], ANA)
        with self.assertRaisesRegex(ValueError, "Espere"):
            self.j.start(CARLA, [ANA], [A, B], THEY_CAN, self.are_valid)
        self.j.close(ANA, self.are_valid)
        self.assertEqual(self.j.start(CARLA, [ANA], [A, B], THEY_CAN, self.are_valid), [ANA], "com o resultado na tela, começa outra")


class Route(unittest.TestCase):
    """POST /api/juntos, com o login de cada um (o X-Remote-User-Id do Home Assistant), e o aviso no celular."""
    setUp = TS.TestServer.setUp

    def home(self):
        S.TOGETHER.s = None
        self.addCleanup(setattr, S.TOGETHER, "s", None)
        d = S.read()
        d["titulos"] = [{"id": A, "tipo": "filme", "nome": "Rio Lua", "situacao": "quero"}, {"id": B, "tipo": "serie", "nome": "Mar Alto", "situacao": "quero"},
                        {"id": C, "tipo": "filme", "nome": "Já visto", "situacao": "visto"}, {"id": "t0000b001", "tipo": "jogo", "nome": "Ilha", "situacao": "quero"}]
        S.save_titles(d)

    def asks(self, login="", /, **body):
        return TS.ask_for(self.base, "POST", "/api/juntos", body, {"X-Remote-User-Id": login} if login else None)

    def sees(self, who=None, route="juntos"):
        r = TS.ask_for(self.base, "GET", "/api/" + route, hdr={"X-Remote-User-Id": who} if who else None)[1]
        return r if route == "juntos" else r["juntos"]

    def test_ana_chama_e_beto_responde(self):
        self.home()
        self.assertEqual(self.sees(), {"pode": [ANA, BETO], "agora": None})
        for ids in ([A, C], [A, "t0000b001"]):
            self.assertEqual(self.asks(acao="comecar", quem=[BETO], ids=ids)[0], 400, "só filme e série do Quero ver")
        with mock.patch.object(S, "together_call") as call_fn:
            st, r = self.asks(acao="comecar", quem=[BETO], ids=[B, A])
            self.assertEqual((st, r["agora"]["ids"], r["agora"]["de"]), (200, [B, A], ANA))
            self.asks("u-beto", acao="comecar", quem=[ANA], ids=[A, B])
        call_fn.assert_called_once_with(ANA, [BETO])
        self.asks(acao="votar", id=B, sim=True)
        for route in ("juntos", "estado", "rev"):
            self.assertEqual(self.sees("u-beto", route)["agora"]["quem"], [{"id": ANA, "n": 1}, {"id": BETO, "n": 0}], route)
        self.assertIsNone(self.sees("u-visita")["agora"], "quem não foi chamado não vê")
        self.assertEqual(self.asks("u-beto", acao="votar", id=B, sim=True)[1]["agora"]["achou"], {"id": B, "todos": True, "sims": 2})
        self.assertEqual(self.asks(acao="seguir")[1]["agora"]["ids"], [A])
        self.assertEqual(self.asks(acao="fechar")[1]["agora"]["achou"]["id"], "")
        self.assertIsNone(self.asks(acao="sair")[1]["agora"])
        self.assertEqual(self.asks(acao="dançar")[0], 400)
        self.assertEqual(self.asks("u-visita", acao="comecar", quem=[ANA], ids=[A, B])[0], 400)

    def test_who_only_looks_does_not_read_the_house_again(self):
        self.home()
        read = S.DATABASE.read
        with mock.patch.object(S, "together_call"), mock.patch.object(S.DATABASE, "read", side_effect=read) as reads:
            self.asks(acao="comecar", quem=[BETO], ids=[A, B])
            first = TS.ask_for(self.base, "GET", "/api/rev")[1]
            reads.reset_mock()
            self.assertEqual([TS.ask_for(self.base, "GET", "/api/rev")[1] for _ in range(3)], [first] * 3)
            S.TOGETHER.vote(BETO, A, True, {A, B})  # a resposta do outro não passa pelo banco
            self.assertEqual(self.sees()["agora"]["quem"], [{"id": ANA, "n": 0}, {"id": BETO, "n": 1}])
            self.assertEqual(reads.call_count, 0, "o banco é o mesmo")
            d = S.read()
            d["titulos"][0]["situacao"] = "visto"  # quem lê para gravar mexe no que leu
            self.assertEqual(self.sees()["agora"]["ids"], [A, B], "e isso não muda o que os outros veem")
            S.save_titles(d)
            reads.reset_mock()
            self.assertEqual((self.sees()["agora"]["ids"], self.sees("u-beto")["agora"]["ids"], reads.call_count), ([B], [B], 1), "gravou: lê uma vez")
            self.assertEqual(TS.ask_for(self.base, "GET", "/api/rev")[1]["rev"], first["rev"] + 1)

    def test_nobody_changes_what_everyone_looks_at(self):
        self.home()
        seen = S.glance()
        self.assertEqual((seen["rev"], [dict(t) for t in seen["titulos"]][0], sorted(seen)), (S.read()["rev"], {"id": A, "tipo": "filme", "situacao": "quero"}, ["ajustes", "rev", "titulos"]))
        self.assertIs(S.glance(), seen)
        for change in (lambda: seen.update(rev=1), lambda: seen["ajustes"].update(ia=False), lambda: seen["ajustes"]["tipos"].pop("jogo"), lambda: seen["titulos"].clear(),
                       lambda: seen["titulos"][0].update(situacao="visto")):
            with self.assertRaises(AttributeError):
                change()

    def test_the_file_that_did_not_open_is_told_every_time(self):
        self.home()
        self.addCleanup(S.save_titles, S.read(), on_top=True)
        before = TS.ask_for(self.base, "GET", "/api/rev")[1]["rev"]
        self.assertGreater(before, 0)
        with mock.patch.object(S.DATABASE, "read", side_effect=OSError("o cartão não leu")) as reads:
            self.assertEqual(TS.ask_for(self.base, "GET", "/api/rev")[1]["rev"], before, "o mesmo arquivo: nada foi lido")
            self.assertTrue(TS.ask_for(self.base, "GET", "/api/estado")[1]["nao_abriu"])
            tried = reads.call_count
            self.assertEqual([TS.ask_for(self.base, "GET", "/api/rev")[1]["rev"] for _ in range(2)], [0, 0], "quem leu e não conseguiu avisa a tela dos outros")
            self.assertEqual(reads.call_count, tried + 2)
        self.assertEqual(TS.ask_for(self.base, "GET", "/api/rev")[1]["rev"], before)

    def test_o_aviso_no_celular(self):
        self.home()
        with mock.patch.object(S.NOTICES, "mocked", S.notices.SAMPLE), mock.patch.object(S.NOTICES, "sent", []), mock.patch.dict("os.environ", {"ODISSEIA_HOST": "a1b2c3d4-odisseia"}):
            self.assertEqual(S.together_call(BETO, [ANA]), 1)
            (target, title, text, data), = S.NOTICES.sent
            self.assertEqual((target, title, text), ("mobile_app_celular_da_ana", "OdisseIA · Escolher juntos", "Beto chamou você para escolher o que ver."))
            self.assertEqual((data["url"], data["channel"]), ("/app/a1b2c3d4_odisseia/juntos", "Escolher juntos"))
            self.assertEqual(S.together_call(ANA, [BETO]), 0, "o Beto não tem celular")
        with mock.patch.object(S.NOTICES, "people_list", side_effect=S.IA.AiError("fora")):
            self.assertEqual(S.together_call(ANA, [BETO]), 0)


if __name__ == "__main__":
    unittest.main()
