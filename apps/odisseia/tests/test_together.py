"""OdisseIA: a escolha (choose_together.py) e a rota dela, sem navegador. A casa é inventada (Ana, Beto e Carla)."""
import unittest
import unittest.mock as mock

from tests import test_server as TS
from tests.support import S

J = S.choose_together
ANA, BETO, CARLA = "person.ana", "person.beto", "person.carla"
PODEM = [ANA, BETO, CARLA]
A, B, C = "t0000f001", "t0000f002", "t0000f003"


class Escolha(unittest.TestCase):
    def setUp(self):
        self.t = 1000
        self.j, self.valem = J.Juntos(lambda: self.t), {A, B, C}

    def comeca(self, quem=(BETO,), ids=(A, B, C)):
        return self.j.comecar(ANA, list(quem), list(ids), PODEM, self.valem)

    def vota(self, quem, *votos):
        for t, sim in votos:
            self.j.votar(quem, t, sim, self.valem)

    def ve(self, quem=ANA):
        return self.j.ver(quem, self.valem)

    def test_o_primeiro_que_todos_querem(self):
        self.assertIsNone(self.ve())
        self.assertEqual(self.comeca((BETO, CARLA)), [BETO, CARLA])
        self.vota(ANA, (A, True), (B, True), (C, True))
        self.vota(BETO, (A, False), (B, True))
        self.assertIsNone(self.ve()["achou"], "falta a Carla")
        self.assertEqual(self.ve(BETO)["meus"], {A: False, B: True})
        self.assertEqual(self.ve()["quem"], [{"id": ANA, "n": 3}, {"id": BETO, "n": 2}, {"id": CARLA, "n": 0}])
        self.vota(CARLA, (A, True), (B, True))
        self.assertEqual(self.ve(CARLA)["achou"], {"id": B, "todos": True, "sims": 3})
        self.vota(CARLA, (C, True))
        self.assertNotIn(C, self.ve(CARLA)["meus"], "o resultado já saiu")

    def test_continuar_tira_o_que_ja_saiu(self):
        self.comeca()
        self.vota(ANA, (A, True), (B, True), (C, False))
        self.vota(BETO, (A, True))
        self.assertEqual(self.ve()["achou"]["id"], A)
        self.j.seguir(BETO, self.valem)
        self.assertEqual((self.ve()["ids"], self.ve()["achou"]), ([B, C], None))
        self.vota(BETO, (B, False), (C, False))
        self.assertEqual(self.ve()["achou"], {"id": B, "todos": False, "sims": 1}, "sem acordo, o mais votado")

    def test_ninguem_quis_e_ver_o_mais_votado_antes(self):
        self.comeca(ids=(A, B))
        self.j.fechar(ANA, self.valem)
        self.assertEqual(self.ve()["achou"], {"id": "", "todos": False, "sims": 0})
        self.j.seguir(ANA, self.valem)
        self.assertEqual((self.ve()["ids"], self.ve()["achou"]), ([A, B], None), "nada saiu: segue com os mesmos")
        self.vota(ANA, (A, False), (B, True))
        self.j.fechar(BETO, self.valem)
        self.assertEqual(self.ve(BETO)["achou"], {"id": B, "todos": False, "sims": 1})

    def test_mudar_a_resposta(self):
        self.comeca()
        self.vota(ANA, (A, False), (A, None))
        self.assertEqual(self.ve()["meus"], {})
        self.vota(ANA, (B, None), ("t9", True))
        self.assertEqual(self.ve()["meus"], {})
        with self.assertRaises(ValueError):
            self.j.votar(ANA, A, "sim", self.valem)

    def test_sair_e_o_ja_vi(self):
        self.comeca((BETO, CARLA))
        self.vota(ANA, (A, True))
        self.vota(BETO, (A, True))
        self.j.sair(CARLA, self.valem)
        self.assertEqual(self.ve()["achou"]["id"], A, "sem a Carla, os dois já concordam")
        self.assertIsNone(self.ve(CARLA))
        self.j.sair(ANA, self.valem)
        self.assertIsNone(self.ve(), "já viu")
        self.assertIsNotNone(self.ve(BETO))
        self.j.sair(BETO, self.valem)
        self.assertIsNone(self.j.s, "todos viram: acabou")
        self.j.sair(BETO, self.valem)
        self.comeca()
        self.j.sair(BETO, self.valem)
        self.assertIsNone(self.j.s, "com um só, não há o que escolher")
        with self.assertRaisesRegex(ValueError, "terminou"):
            self.vota(ANA, (A, True))

    def test_o_titulo_que_saiu_da_lista_e_o_fim_depois_de_3_horas(self):
        self.comeca()
        self.vota(ANA, (B, True), (C, False))
        self.vota(BETO, (B, False), (C, True))
        self.valem = {B, C}
        self.assertEqual((self.ve()["ids"], self.ve()["achou"]), ([B, C], {"id": B, "todos": False, "sims": 1}), "só faltava o que saiu")
        self.t += J.VALE_S + 1
        self.assertIsNone(self.ve())

    def test_comecar_recusa(self):
        for eu, quem, ids, frase in (("", [BETO], [A, B], "login"), (ANA, [], [A, B], "com quem"), (ANA, "x", [A, B], "com quem"), (ANA, ["person.eva"], [A, B], "com quem"), (ANA, [BETO], [A], "mudaram"),
                                     (ANA, [BETO], [A, "t9"], "mudaram"), (ANA, [BETO], [[], A], "mudaram"), (ANA, [BETO], None, "mudaram")):
            with self.assertRaisesRegex(ValueError, frase):
                self.j.comecar(eu, quem, ids, PODEM, self.valem)
        self.comeca()
        self.assertEqual(self.j.comecar(BETO, [ANA], [A, B], PODEM, self.valem), [], "o Beto entra na escolha da Ana")
        self.assertEqual(self.ve(BETO)["de"], ANA)
        with self.assertRaisesRegex(ValueError, "Espere"):
            self.j.comecar(CARLA, [ANA], [A, B], PODEM, self.valem)
        self.j.fechar(ANA, self.valem)
        self.assertEqual(self.j.comecar(CARLA, [ANA], [A, B], PODEM, self.valem), [ANA], "com o resultado na tela, começa outra")


class Rota(unittest.TestCase):
    """POST /api/juntos, com o login de cada um (o X-Remote-User-Id do Home Assistant), e o aviso no celular."""
    setUp = TS.TestServidor.setUp

    def casa(self):
        S.JUNTOS.s = None
        self.addCleanup(setattr, S.JUNTOS, "s", None)
        d = S.ler()
        d["titulos"] = [{"id": A, "tipo": "filme", "nome": "Rio Lua", "situacao": "quero"}, {"id": B, "tipo": "serie", "nome": "Mar Alto", "situacao": "quero"},
                        {"id": C, "tipo": "filme", "nome": "Já visto", "situacao": "visto"}, {"id": "t0000b001", "tipo": "jogo", "nome": "Ilha", "situacao": "quero"}]
        S.salvar_titulos(d)

    def pede(self, login="", /, **corpo):
        return TS.pedir(self.base, "POST", "/api/juntos", corpo, {"X-Remote-User-Id": login} if login else None)

    def ve(self, quem=None, rota="juntos"):
        r = TS.pedir(self.base, "GET", "/api/" + rota, cab={"X-Remote-User-Id": quem} if quem else None)[1]
        return r if rota == "juntos" else r["juntos"]

    def test_ana_chama_e_beto_responde(self):
        self.casa()
        self.assertEqual(self.ve(), {"pode": [ANA, BETO], "agora": None})
        for ids in ([A, C], [A, "t0000b001"]):
            self.assertEqual(self.pede(acao="comecar", quem=[BETO], ids=ids)[0], 400, "só filme e série do Quero ver")
        with mock.patch.object(S, "juntos_chamar") as chamar:
            st, r = self.pede(acao="comecar", quem=[BETO], ids=[B, A])
            self.assertEqual((st, r["agora"]["ids"], r["agora"]["de"]), (200, [B, A], ANA))
            self.pede("u-beto", acao="comecar", quem=[ANA], ids=[A, B])
        chamar.assert_called_once_with(ANA, [BETO])
        self.pede(acao="votar", id=B, sim=True)
        for rota in ("juntos", "estado", "rev"):
            self.assertEqual(self.ve("u-beto", rota)["agora"]["quem"], [{"id": ANA, "n": 1}, {"id": BETO, "n": 0}], rota)
        self.assertIsNone(self.ve("u-visita")["agora"], "quem não foi chamado não vê")
        self.assertEqual(self.pede("u-beto", acao="votar", id=B, sim=True)[1]["agora"]["achou"], {"id": B, "todos": True, "sims": 2})
        self.assertEqual(self.pede(acao="seguir")[1]["agora"]["ids"], [A])
        self.assertEqual(self.pede(acao="fechar")[1]["agora"]["achou"]["id"], "")
        self.assertIsNone(self.pede(acao="sair")[1]["agora"])
        self.assertEqual(self.pede(acao="dançar")[0], 400)
        self.assertEqual(self.pede("u-visita", acao="comecar", quem=[ANA], ids=[A, B])[0], 400)

    def test_o_aviso_no_celular(self):
        self.casa()
        with mock.patch.object(S.AVISOS, "simulado", S.avisos.EXEMPLO), mock.patch.object(S.AVISOS, "enviados", []), mock.patch.dict("os.environ", {"ODISSEIA_HOST": "a1b2c3d4-odisseia"}):
            self.assertEqual(S.juntos_chamar(BETO, [ANA]), 1)
            (alvo, titulo, texto, dados), = S.AVISOS.enviados
            self.assertEqual((alvo, titulo, texto), ("mobile_app_celular_da_ana", "OdisseIA · Escolher juntos", "Beto chamou você para escolher o que ver."))
            self.assertEqual((dados["url"], dados["channel"]), ("/app/a1b2c3d4_odisseia/juntos", "Escolher juntos"))
            self.assertEqual(S.juntos_chamar(ANA, [BETO]), 0, "o Beto não tem celular")
        with mock.patch.object(S.AVISOS, "pessoas", side_effect=S.IA.ErroIA("fora")):
            self.assertEqual(S.juntos_chamar(ANA, [BETO]), 0)


if __name__ == "__main__":
    unittest.main()
