"""As frases, o que se guarda, a volta de minuto em minuto (chegou, ainda não chegou, já estava lá), o descanso do feriado e das férias, quem pode
mudar e o aviso a quem é acompanhado. Tudo inventado: Ana, Beto, Davi e a Escola."""
import json
import os
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
import unittest.mock as mock

from tests.base import AppFalso, diz_quem_administra
from tests.test_rounds import Base, S
from tests.test_last_one_out import est

C = S.arrival_rules
BRT = timezone(timedelta(hours=-3))
SEGUNDA = datetime(2026, 11, 2, 12, 40, tzinfo=BRT)
DAVI = {"id": "aaaa0001", "pessoa": "person.davi", "lugar": "zone.home", "ate": "12:40", "dias": [0, 1, 2, 3, 4], "para": ["person.ana"], "descansa": True}
TRACKER = ["device_tracker.celular_davi"]


def h(hora, dia=2):
    a, b = map(int, hora.split(":"))
    return datetime(2026, 11, dia, a, b, tzinfo=BRT)


def casa(onde="not_home", desde="07:05", trackers=TRACKER, naescola=()):
    return {"gente": [["person.ana", "Ana", "home", h("06:00").timestamp(), ["device_tracker.celular_ana"]], ["person.davi", "Davi", onde, h(desde).timestamp(), trackers],
                      ["person.carla", "Carla", "unknown", 0, []]],
            "lugares": [["zone.home", "Casa", ["person.ana"]], ["zone.escola", "Escola", list(naescola)]]}


class AsRegras(unittest.TestCase):
    def test_o_que_se_guarda(self):
        x = C.uma({**DAVI, "id": "", "dias": [4, 0, 0, 9, True], "para": ["person.davi", "person.ana", "person.ana", 3], "a_mais": 1})
        self.assertRegex(x["id"], r"^[0-9a-f]{8}$")
        self.assertEqual({k: x[k] for k in x if k != "id"}, {"pessoa": "person.davi", "lugar": "zone.home", "ate": "12:40", "dias": [0, 4], "para": ["person.ana"], "descansa": True})
        for ruim, erro in (({"pessoa": "davi"}, "Escolha a pessoa."), ({"lugar": ""}, "Escolha o lugar."), ({"ate": "24:00"}, "Escreva até que horas, como 12:40."), ({"dias": []}, "Escolha ao menos um dia."),
                           ({"dias": "x"}, "Escolha ao menos um dia."), ({"para": ["person.davi"]}, "Escolha quem recebe o aviso."), ({"para": None}, "Escolha quem recebe o aviso.")):
            with self.assertRaisesRegex(ValueError, erro):
                C.uma({**DAVI, **ruim})
        self.assertEqual(C.limpa([DAVI, {"x": 1}, None]), [DAVI])
        self.assertEqual(C.limpa("x"), [])

    def test_as_frases(self):
        self.assertEqual([C.dias(d) for d in ([0, 1, 2, 3, 4], [5, 6], [0, 2, 4], [1], list(range(7)))], ["de segunda a sexta", "sábado e domingo", "segunda, quarta e sexta", "terça", "todos os dias"])
        self.assertEqual(C.chegou("Davi", "Em casa", "12:22"), ("🏠 Davi chegou", "Em casa, às 12:22."))
        cel = lambda t, b=None: {"noticia": t, "bateria": b}  # noqa: E731
        diz = lambda onde, c: C.atrasou("Davi", "Em casa", DAVI, onde, c, SEGUNDA)[1]  # noqa: E731
        self.assertEqual(C.atrasou("Davi", "Em casa", DAVI, "", cel(None), SEGUNDA), ("🕒 Davi ainda não chegou", "Em casa, até 12:40. O celular não manda a localização."))
        self.assertEqual(diz("Escola", cel(h("12:37"))), "Em casa, até 12:40. Agora: Escola. O celular deu notícia há 3 minutos.")
        self.assertEqual(diz("", cel(h("12:40"), 60)), "Em casa, até 12:40. O celular deu notícia agora.")
        self.assertEqual(diz("", cel(h("10:05"), 4)), "Em casa, até 12:40. O celular está sem notícia há 2 horas e 35 minutos. A bateria estava em 4%.")
        self.assertEqual(C.acompanhada(DAVI, "Em casa", "Ana"), ("🏠 Sua chegada avisa", "Ana recebe um aviso quando você chegar em casa: de segunda a sexta, até 12:40."))
        self.assertEqual(C.acompanhada({**DAVI, "lugar": "zone.escola", "para": ["person.ana", "person.beto"]}, "Escola", "Ana e Beto")[1],
                         "Ana e Beto recebem um aviso quando você chegar a este lugar: Escola, de segunda a sexta, até 12:40.")

    def test_onde_a_pessoa_esta(self):
        g = lambda *a, **k: C.gente(json.dumps(casa(*a, **k)))  # noqa: E731
        escola = {**DAVI, "lugar": "zone.escola"}
        self.assertEqual([C.esta(DAVI, g(o)) for o in ("home", "not_home", "Escola", "unknown")], [True, False, False, None])
        self.assertEqual([C.esta(escola, x) for x in (g("Escola"), g("home"), g("not_home", naescola=["person.davi"]))], [True, False, True])
        self.assertIsNone(C.esta({**DAVI, "pessoa": "person.x"}, g()))
        diz = lambda x, gg: C.situacao(x, gg, SEGUNDA)  # noqa: E731
        self.assertEqual(diz(DAVI, g("home", "12:22")), {"tem": True, "texto": "Em casa agora, desde 12:22"})
        self.assertEqual([diz(DAVI, g(o))["texto"] for o in ("not_home", "Escola", "unknown")], ["Fora agora", "Agora: Escola", "Sem notícia agora"])
        self.assertEqual(diz(escola, g("home"))["texto"], "Agora: em casa")
        self.assertEqual(diz({**DAVI, "pessoa": "person.carla"}, g()), {"tem": False, "texto": "Sem localização"})
        for ruim in ("", "[]", None, '{"gente": [[1]], "lugares": []}'):
            self.assertIsNone(C.gente(ruim))

    def test_a_ultima_noticia_do_celular(self):
        def s(eid, estado, quando, campo="last_updated"):
            return {**est(eid, estado), campo: quando}
        est_ = [s("device_tracker.celular_davi", "not_home", "2026-11-02T15:00:00+00:00"), s("sensor.celular_davi_battery_level", "14", "2026-11-02T15:20:00Z", "last_reported"),
                s("sensor.celular_davi_steps", "9", "ruim"), s("sensor.celular_ana_battery_level", "80", "2026-11-02T15:39:00Z")]
        self.assertEqual(C.celular(TRACKER, est_, SEGUNDA), {"noticia": h("12:20"), "bateria": 14})
        self.assertEqual(C.celular([], est_, SEGUNDA), {"noticia": None, "bateria": None})

    def test_o_dia_sem_aula(self):
        ev = lambda t, **k: {"titulo": t, "dia_todo": True, "de": "Davi", **k}  # noqa: E731
        sim = [ev("Férias da escola"), ev("Recesso", de="casa"), ev("Sem aula"), ev("Não tem aula")]
        nao = [ev("Férias", de="Beto"), ev("Férias", dia_todo=False), ev("Aula de férias", modelo="rotina"), ev("Prova de matemática"), "x"]
        self.assertEqual([C.descanso([e], "davi") for e in sim + nao], [True] * 4 + [False] * 5)


class AVolta(unittest.TestCase):
    def setUp(self):
        self.mem, self.idos, self.xs, self.casa, self.aceita, self.folga, self.perguntas = {}, [], [dict(DAVI)], casa(), True, False, 0
        self.estados = [{**est("device_tracker.celular_davi", "not_home"), "last_updated": h("12:35").isoformat()}]
        self.c = C.Chegadas("x", lambda: self.xs, lambda _: json.loads(json.dumps(self.mem)), self.guarda, lambda: json.dumps(self.casa), lambda: self.estados, self.manda, self.descansa, lambda *a: None)

    def guarda(self, _, txt):
        self.mem = json.loads(txt)

    def manda(self, x, titulo, texto):
        if self.aceita:
            self.idos.append((titulo, texto))
        return int(self.aceita)

    def descansa(self, nome, dia):
        self.perguntas += 1
        return self.folga

    def vai(self, *horas, dia=2):
        for x in horas:
            self.c.volta(h(x, dia))
        idos, self.idos = self.idos, []
        return idos

    def test_chegou_na_hora(self):
        self.assertEqual(self.vai("08:39"), [])
        self.assertEqual(self.mem, {}, "antes das 4 horas, nada se olha")
        self.assertEqual(self.vai("08:40", "12:00", "12:21"), [])
        self.casa = casa("home", "12:22")
        self.assertEqual(self.vai("12:23"), [("🏠 Davi chegou", "Em casa, às 12:22.")])
        self.casa = casa("not_home", "12:30")
        self.assertEqual(self.vai("12:31", "12:41", "13:00"), [], "uma chegada por dia")
        self.casa = casa("home", "13:05")
        self.assertEqual(self.vai("13:06"), [])
        self.assertEqual(self.perguntas, 1, "a agenda, uma vez por dia")
        self.casa = casa()
        self.assertEqual(self.vai("12:00", "12:40", dia=3)[0][0], "🕒 Davi ainda não chegou", "no outro dia, tudo de novo")
        self.assertEqual(self.vai("12:00", "12:40", dia=7), [], "sábado não conta")

    def test_ainda_nao_chegou(self):
        self.casa = casa("Escola")
        self.assertEqual(self.vai("12:39"), [])
        self.assertEqual(self.vai("12:40"), [("🕒 Davi ainda não chegou", "Em casa, até 12:40. Agora: Escola. O celular deu notícia há 5 minutos.")])
        self.assertEqual(self.vai("12:41", "13:30"), [], "uma vez só")
        self.casa = casa("home", "13:41")
        self.assertEqual(self.vai("13:42"), [("🏠 Davi chegou", "Em casa, às 13:41.")], "e a chegada, mesmo atrasada")
        self.assertEqual(self.vai("13:43"), [])

    def test_ja_estava_la(self):
        self.casa = casa("home", "06:00")
        self.assertEqual(self.vai("09:00", "12:39", "12:40", "13:00"), [], "não saiu: nada a dizer")
        self.assertTrue(self.mem["aaaa0001"]["fim"])

    def test_a_hora_que_nao_cabe(self):
        self.vai("12:00")
        self.casa = casa("home", "06:00")  # o Home Assistant devolveu a hora de antes
        self.assertEqual(self.vai("12:10"), [("🏠 Davi chegou", "Em casa, às 12:10.")])

    def test_sem_noticia(self):
        self.casa = casa("unknown")
        self.assertEqual(self.vai("12:40", "12:44"), [], "o Home Assistant pode estar reiniciando")
        self.estados = []
        self.assertEqual(self.vai("12:45"), [("🕒 Davi ainda não chegou", "Em casa, até 12:40. O celular não manda a localização.")])

    def test_o_aviso_que_nao_foi(self):
        self.aceita = False
        self.assertEqual(self.vai("12:39", "12:40"), [])
        self.aceita = True
        self.assertEqual(len(self.vai("12:41")), 1, "tenta de novo")
        self.casa, self.aceita = casa("home", "12:50"), False
        self.assertEqual(self.vai("12:51"), [])
        self.aceita = True
        self.assertEqual(self.vai("12:52"), [("🏠 Davi chegou", "Em casa, às 12:50.")], "com a hora de verdade")
        self.assertEqual(self.vai("12:53"), [])
        self.mem, self.casa, self.aceita = {}, casa(), False
        self.vai("12:39", "13:11")
        self.aceita = True
        self.assertEqual(self.vai("13:12"), [], "meia hora depois, desiste")

    def test_o_descanso(self):
        self.folga = None
        self.vai("12:00", "12:01", "12:04")
        self.assertEqual(self.perguntas, 1, "sem resposta, pergunta de novo em 5 minutos")
        self.folga = True
        self.vai("12:05")
        self.assertEqual((self.perguntas, self.vai("12:40", "13:00")), (2, []), "feriado")
        self.mem, self.folga = {}, None
        self.assertEqual(len(self.vai("12:40")), 1, "sem a resposta do CronologIA, avisa")
        self.mem, self.xs[0]["descansa"], self.folga = {}, False, True
        self.assertEqual(len(self.vai("12:40")), 1, "sem a escolha, feriado é dia comum")

    def test_de_noite_e_o_que_mudou(self):
        self.xs[0]["ate"] = "23:30"
        self.assertEqual(self.vai("23:00", "23:30")[0][0], "🕒 Davi ainda não chegou")
        self.casa["gente"][1][2:4] = ["home", h("00:20", 3).timestamp()]
        self.assertEqual(self.vai("00:21", dia=3), [("🏠 Davi chegou", "Em casa, às 00:20.")], "depois da meia-noite, ainda é a de ontem")
        self.casa = casa()
        self.xs[0]["ate"] = "23:45"
        self.assertEqual(self.vai("23:45")[0][0], "🕒 Davi ainda não chegou", "mudou a hora: a conta recomeça")
        self.xs = []
        self.assertEqual(self.c.volta(h("23:46")), 0)

    def test_o_que_nao_responde(self):
        self.xs.append({**DAVI, "id": "aaaa0002", "lugar": "zone.sumiu"})
        self.assertEqual(len(self.vai("12:40")), 1, "o lugar que saiu do Home Assistant não segura os outros")
        self.mem, self.casa = {}, None
        self.assertEqual(self.vai("12:40"), [])
        self.casa, self.estados = casa(), None  # uma falha no meio
        self.assertEqual(self.vai("12:40"), [])
        with self.c.trava:
            self.assertEqual(self.c.volta(h("12:41")), 0, "uma volta por vez")


class NoServidor(Base):
    GENTE = [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana", "celulares": ["mobile_app_ana"]}, {"id": "person.davi", "nome": "Davi", "usuario": "u-davi", "celulares": ["mobile_app_davi"]}]

    def setUp(self):
        super().setUp()
        self.idos, self.casa = [], casa("home", "12:22")
        self.addCleanup(lambda: os.path.exists(S.CHEGADAS.arquivo) and os.remove(S.CHEGADAS.arquivo))
        self.fio = mock.Mock(side_effect=lambda target, args=(), daemon=True: mock.Mock(start=lambda: target(*args)))
        for onde, nome, v in ((S, "TOKEN", "t"), (S, "pessoas_com_celular", lambda forcar=False: self.GENTE), (S, "atalho", lambda: "/app/abc"), (S, "ha_get", lambda c, *a: []),
                              (S, "ha_post", lambda c, corpo, timeout=0: self.idos.append((c.rsplit("/", 1)[1], corpo["title"], corpo["message"], corpo["data"]["tag"])) or {}),
                              (S, "ha_texto", lambda c, corpo, timeout=0: json.dumps(self.casa))):
            p = mock.patch.object(onde, nome, v)
            p.start()
            self.addCleanup(p.stop)
        diz_quem_administra(self, S)

    def muda(self, rota, corpo):
        with mock.patch.object(S.threading, "Thread", self.fio):
            return S.chegadas_post("/api/chegadas/" + rota, corpo)

    def test_salvar_mudar_e_apagar(self):
        c = S.ler_config()
        self.assertEqual((c["chegada_on"], c["chegadas"]), (False, []), "de início, desligado")
        st, r = self.j("/api/chegadas/salvar", {**DAVI, "id": ""})
        self.assertEqual((st, r["on"], r["agenda"], len(r["lista"])), (200, False, False, 1))
        self.assertEqual(self.idos, [], "com a chave desligada, ninguém recebe nada")
        x = r["lista"][0]
        self.assertEqual({k: x[k] for k in ("nome", "onde", "quando", "recebe")}, {"nome": "Davi", "onde": "Em casa", "quando": "Até 12:40, de segunda a sexta", "recebe": ["Ana"]})
        self.assertEqual([(p["nome"], p["tem"]) for p in r["pessoas"]], [("Ana", True), ("Carla", False), ("Davi", True)])
        self.assertEqual([z["nome"] for z in r["lugares"]], ["Em casa", "Escola"])
        self.muda("ligar", {"on": True})
        self.assertEqual(self.idos.pop(), ("mobile_app_davi", "CorrerIA · 🏠 Sua chegada avisa", "Ana recebe um aviso quando você chegar em casa: de segunda a sexta, até 12:40.", f"correria-chegada-{x['id']}-sabe"))
        guardada = S.ler_config()["chegadas"][0]
        self.muda("salvar", guardada)
        self.assertEqual(self.idos, [], "salvar sem mudar não avisa de novo")
        self.muda("salvar", {**guardada, "ate": "13:00"})
        self.assertIn("até 13:00", self.idos.pop()[2])
        self.assertEqual(self.j("/api/chegadas")[1]["lista"][0]["ate"], "13:00")
        self.assertEqual(self.j("/api/chegadas/salvar", {**DAVI, "dias": []}), (400, {"erro": "Escolha ao menos um dia."}))
        self.assertEqual(self.j("/api/chegadas/apagar", {"id": x["id"]})[1]["lista"], [])
        self.assertEqual(self.j("/api/chegadas/nada", {})[0], 404)
        S.gravar_config(dict(S.ler_config(), chegadas=[{**DAVI, "id": f"{n:08x}"} for n in range(25)]))
        self.assertEqual(len(S.ler_config()["chegadas"]), 20)
        self.assertEqual(self.j("/api/chegadas/salvar", {**DAVI, "id": ""}), (400, {"erro": "São até 20 chegadas. Apague uma para pôr outra."}))

    def test_so_quem_administra_muda(self):
        self.CAB = {"X-Remote-User-Id": "u-beto", "X-Remote-User-Display-Name": "Beto Exemplo"}
        for rota, corpo in (("ligar", {"on": True}), ("salvar", DAVI), ("apagar", {"id": "x"})):
            st, r = self.j("/api/chegadas/" + rota, corpo)
            self.assertEqual((st, r["erro"]), (403, "Só quem administra escolhe quem é acompanhado."))
        self.assertEqual(self.j("/api/chegadas")[0], 200, "mas todos veem")
        S.salvar_config({"chegada_on": True, "chegadas": [DAVI]})
        self.assertEqual((S.ler_config()["chegada_on"], S.ler_config()["chegadas"]), (False, []), "nem pelas opções")
        self.assertIs(json.loads(S.texto_opcoes())["aviso_chegou_em_casa"], False)

    def test_o_home_assistant_que_nao_responde(self):
        self.casa = None
        fora = {"erro": "O Home Assistant não respondeu. Espere um pouco e tente de novo."}
        self.assertEqual(self.j("/api/chegadas"), (502, fora))
        with mock.patch.object(S, "ha_texto", side_effect=OSError("fora")):
            self.assertEqual(self.j("/api/chegadas"), (502, fora))
            S._contar_a_quem_e_acompanhado([DAVI])  # não derruba o Salvar
            st, r = self.j("/api/chegadas/salvar", DAVI)
            self.assertEqual((st, r["lista"][0]["nome"], r["lista"][0]["onde"], r["pessoas"]), (200, "Davi", "Em casa", []), "gravou: a resposta não é um erro")
        with mock.patch.object(S, "TOKEN", ""):
            with mock.patch.object(S, "DEV", False):
                self.assertEqual(S.chegadas_tela()["pessoas"], [])
            with mock.patch.object(S, "DEV", True):
                self.assertEqual([p["nome"] for p in S.chegadas_tela()["pessoas"]], ["Ana", "Beto", "Davi"])

    def test_testar_no_meu_celular(self):
        S.gravar_config(dict(S.ler_config(), chegadas=[DAVI]))
        self.casa = casa("Escola")
        self.assertEqual(self.j("/api/chegadas/testar", {}), (200, {"ok": True, "celulares": 1}))
        self.assertEqual(self.idos.pop()[:3], ("mobile_app_ana", "CorrerIA · 🏠 Chegou em casa", "Davi: agora: Escola."))
        with mock.patch.object(S, "mandar_aviso", lambda *a, **k: 0):
            self.assertEqual(self.j("/api/chegadas/testar", {}), (400, {"erro": "O Home Assistant não aceitou o aviso."}))

    def test_a_volta_de_verdade(self):
        S.gravar_config(dict(S.ler_config(), chegada_on=True, chegadas=[DAVI]))
        self.casa = casa()
        S.CHEGADAS.volta(h("12:00"))
        self.casa = casa("home", "12:22")
        S.CHEGADAS.volta(h("12:23"))
        self.assertEqual(self.idos, [("mobile_app_ana", "CorrerIA · 🏠 Davi chegou", "Em casa, às 12:22.", "correria-chegada-aaaa0001")])
        self.assertTrue(S.ler_json(S.CHEGADAS.arquivo)["aaaa0001"]["fim"])

    def test_o_descanso_pela_agenda(self):
        self.assertIs(S._descansa_hoje("Davi", "2026-11-02"), False, "sem o CronologIA")
        a = AppFalso("CronologIA", [{"nome": "agenda", "titulo": "Agenda", "descricao": "A agenda", "entrada": {"type": "object"}, "grava": False, "apaga": False}])
        self.addCleanup(a.fechar)
        a.publicar(S.SHARE_DIR, "cronologia")
        dado = {"resumo": {}, "agenda": {"eventos": []}, "feriados": "Nenhum feriado nacional nesse período."}

        def usar(app, nome, args, *r, **k):
            v = dado[nome]
            if isinstance(v, Exception):
                raise v
            return v if isinstance(v, str) else json.dumps(v)
        with mock.patch.object(S.APPS, "usar", usar):
            diz = lambda: S._descansa_hoje("Davi", "2026-11-02")  # noqa: E731
            self.assertIs(diz(), False)
            dado["feriados"] = "2026-11-02 (segunda): Finados"
            self.assertIs(diz(), True)
            dado["feriados"] = S.apps.ErroFerramenta("Os feriados estão desligados no CronologIA")
            self.assertIs(diz(), False)
            dado["feriados"] = OSError("fora")
            self.assertIsNone(diz())
            dado["agenda"] = {"eventos": [{"titulo": "Recesso da escola", "dia_todo": True, "de": "Davi"}]}
            self.assertIs(diz(), True)
            dado["resumo"] = {"ferias": {"de": "2026-10-30", "ate": "2026-11-05"}}
            self.assertIs(diz(), True)
            dado["resumo"] = OSError("fora")
            self.assertIsNone(diz())


del Base


class NoSiteProprio(unittest.TestCase):
    """O site do CorrerIA não responde a modelos; as pessoas e os lugares saem dos estados."""
    ESTADOS = [{"entity_id": "person.ana", "state": "home", "last_changed": "2026-11-02T10:05:00+00:00", "attributes": {"friendly_name": "Ana", "device_trackers": ["device_tracker.site_a1"]}},
               {"entity_id": "person.davi", "state": "Escola", "last_changed": None, "attributes": {"friendly_name": "Davi"}},
               {"entity_id": "zone.home", "state": "1", "attributes": {"friendly_name": "Casa", "persons": ["person.ana"]}},
               {"entity_id": "zone.site_escola", "state": "1", "attributes": {"friendly_name": "Escola"}}, {"entity_id": "light.sala", "state": "on"}]

    def recusa(self, codigo):
        return mock.patch.object(S, "ha_texto", side_effect=urllib.error.HTTPError("http://supervisor/core/api/template", codigo, "x", {}, None))

    def test_o_mesmo_do_modelo(self):
        with self.recusa(404), mock.patch.object(S, "ha_get", lambda c: self.ESTADOS):
            g = C.gente(S.pelo_modelo(C.MODELO, C.dos_estados))
            self.assertEqual(g["pessoas"]["person.ana"], {"nome": "Ana", "onde": "home", "desde": h("07:05").timestamp(), "celulares": ["device_tracker.site_a1"]})
            self.assertEqual(g["pessoas"]["person.davi"]["desde"], 0)
            self.assertEqual(g["lugares"], {"zone.home": {"nome": "Em casa", "tem": ["person.ana"]}, "zone.site_escola": {"nome": "Escola", "tem": []}})
            self.assertEqual(S.last_one_out.quem(S.pelo_modelo(S.last_one_out.GENTE, S.last_one_out.dos_estados)), {"em": ["Ana"], "fora": [], "mudas": [], "sem": ["Davi"]})

    def test_o_home_assistant_que_responde_ou_falha_continua_igual(self):
        with mock.patch.object(S, "ha_texto", lambda c, corpo: corpo["template"]):
            self.assertEqual(S.pelo_modelo("oi", None), "oi")
        with self.recusa(502), self.assertRaises(urllib.error.HTTPError):
            S.pelo_modelo("oi", None)


if __name__ == "__main__":
    unittest.main()
