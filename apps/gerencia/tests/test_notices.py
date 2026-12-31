"""Dicas de economia sozinhas e o aviso no celular (phone_notices.py e as partes do server.py), como o aviso de prazos do
ResolvIA: conferir no horário escolhido, os celulares de cada pessoa da casa (pelo aparelho do app Home Assistant,
não pelo nome do rastreador), quem recebe, cada dica avisada uma vez, Testar e o que muda com tudo desligado.
O Home Assistant é de mentira; pessoas, aparelhos e valores inventados (Ana, Beto)."""
import json
import os
import unittest
from datetime import date, datetime
import unittest.mock as mock

from tests.base import import_server, INDICES
S = import_server()
from shared import safe_files  # noqa: E402
from integrations import notify_gerencia as A  # noqa: E402  (o import_server põe app no caminho)
from services import calc  # noqa: E402
from shared import phone_notice

SOURCES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "e2e", "fixtures", "fonts")

# o Home Assistant: a Ana tem um Pixel (rastreador com outro nome) e um relógio; o Beto, só o rastreador do roteador
STATES = [
    {"entity_id": "person.ana", "attributes": {"friendly_name": "Ana", "user_id": "u-ana", "device_trackers": ["device_tracker.meu_celular", "device_tracker.relogio"]}},
    {"entity_id": "person.beto", "attributes": {"friendly_name": "Beto", "user_id": "u-beto", "device_trackers": ["device_tracker.roteador_beto"]}},
    {"entity_id": "sensor.qualquer", "attributes": {}},
]
SERVICE_LIST = [{"domain": "light", "services": {"turn_on": {}}},
            {"domain": "notify", "services": {"mobile_app_celular_da_ana": {}, "mobile_app_relogio_da_ana": {}, "notify": {}, "mobile_app_outro": {}}}]
ENTITIES = {"entities": [{"ei": "device_tracker.meu_celular", "di": "d1"}, {"ei": "device_tracker.relogio", "di": "d2"},
                          {"ei": "device_tracker.roteador_beto", "di": "d3"}, {"ei": "light.sala", "di": "d4"}]}
DEVICES = [{"id": "d1", "name": "Celular da Ana", "identifiers": [["mobile_app", "abc"]]},
             {"id": "d2", "name": "Relógio da Ana", "identifiers": [["mobile_app", "def"]]},
             {"id": "d3", "name": "Roteador", "identifiers": [["unifi", "x"]]}]


class Replacing:
    def __init__(self, case_item, **do_change):
        self.before = {k: getattr(S, k) for k in do_change}
        for k, v in do_change.items():
            setattr(S, k, v)
        case_item.addCleanup(lambda: [setattr(S, k, v) for k, v in self.before.items()])


def fake_ha(sent=None, failure=()):
    """O rest(metodo, caminho, corpo) de um Home Assistant de mentira; os avisos mandados vão para a lista enviados."""
    def rest(method, full_path, body=None):
        if full_path == "/states":
            return STATES
        if full_path == "/services":
            return SERVICE_LIST
        if full_path.startswith("/services/notify/"):
            target = full_path.rsplit("/", 1)[1]
            if target in failure:
                raise S.HaError("recusado")
            if sent is not None:
                sent.append((target, body))
            return []
        raise AssertionError(full_path)
    return rest


def fake_ws(command):
    return {"config/entity_registry/list_for_display": ENTITIES, "config/device_registry/list": DEVICES}[command["type"]]


# ---------------------------------------------------------------------------------------------------------------
class TestPhones(unittest.TestCase):
    def test_slug_como_o_home_assistant(self):
        self.assertEqual(phone_notice.slug("Relógio da Ana"), "relogio_da_ana")
        self.assertEqual(phone_notice.slug("  Celular-2 (Ana) "), "celular_2_ana")
        self.assertEqual(phone_notice.slug(None), "")

    def test_aparelho_de_cada_rastreador(self):
        ap = phone_notice.devices(ENTITIES, DEVICES)
        self.assertEqual(ap["device_tracker.meu_celular"], {"nome": "Celular da Ana", "app": True})
        self.assertEqual(ap["device_tracker.roteador_beto"], {"nome": "Roteador", "app": False})
        self.assertNotIn("light.sala", ap)
        self.assertIsNone(phone_notice.devices(None, DEVICES), "sem os registros")
        self.assertEqual(phone_notice.devices({"entities": [{"ei": "device_tracker.x"}]}, []), {"device_tracker.x": None})

    def test_o_celular_pelo_aparelho_nao_pelo_rastreador(self):
        service_list = {"mobile_app_celular_da_ana", "mobile_app_relogio_da_ana", "mobile_app_meu_celular"}
        ap = phone_notice.devices(ENTITIES, DEVICES)
        self.assertEqual(phone_notice.phones(["device_tracker.meu_celular", "device_tracker.relogio"], service_list, ap),
                         ["mobile_app_celular_da_ana", "mobile_app_relogio_da_ana"])
        self.assertEqual(phone_notice.phones(["device_tracker.roteador_beto"], service_list | {"mobile_app_roteador_beto"}, ap), [],
                         "o rastreador do roteador não é celular")

    def test_sem_os_registros_pelo_id_do_rastreador(self):
        self.assertEqual(phone_notice.phones(["device_tracker.celular_da_ana", "device_tracker.celular_da_ana"], {"mobile_app_celular_da_ana"}), ["mobile_app_celular_da_ana"])
        self.assertEqual(phone_notice.phones(["device_tracker.nao_tem"], {"mobile_app_celular_da_ana"}), [])
        self.assertEqual(phone_notice.phones(None, {"mobile_app_celular_da_ana"}), [])

    def test_endereco_do_app_para_o_toque(self):
        self.assertEqual(A.app_address("a1b2c3d4-gerencia"), "/app/a1b2c3d4_gerencia")
        self.assertIsNone(A.app_address("meu-computador"))
        with mock.patch.dict(os.environ, {"GERENCIA_HOST": "e5f6a7b8-gerencia"}):
            self.assertEqual(A.app_address(), "/app/e5f6a7b8_gerencia", "o mesmo caminho do Atalho no celular (GERENCIA_HOST nos testes)")
        # Sem o GERENCIA_HOST, o nome da máquina pelo socket.gethostname (o os.uname não existe no Windows)
        without = {k: v for k, v in os.environ.items() if k != "GERENCIA_HOST"}
        with mock.patch.dict(os.environ, without, clear=True), mock.patch.object(phone_notice.socket, "gethostname", return_value="c9d0e1f2-gerencia"):
            self.assertEqual(A.app_address(), "/app/c9d0e1f2_gerencia")

    def test_1_158_texto_do_preco_da_luz(self):
        self.assertEqual(A.kwh_text(0.95, 0.9812, "Luz Exemplo"), {"title": "⚡ Preço da luz subiu",
                         "message": "O kWh foi de R$ 0,95 para R$ 0,9812 (Luz Exemplo). A conta de luz já usa o novo."})
        self.assertEqual(A.kwh_text(1.0, 0.8)["title"], "⚡ Preço da luz baixou")
        self.assertIn("de R$ 1,00 para R$ 0,80.", A.kwh_text(1.0, 0.8)["message"])

    def test_texto_do_aviso(self):
        one = A.tips_text([{"nome": "Spotify", "real": 31.4}])
        self.assertEqual(one, {"title": "💡 Dica de economia", "message": "• Spotify: R$ 31 por ano no plano anual"})
        several = A.tips_text([{"nome": f"S{k}", "real": 100 - k} for k in range(7)])
        self.assertEqual(several["title"], "💡 Dicas de economia: 7")
        self.assertEqual(several["message"].splitlines()[-1], "e mais 2")
        self.assertEqual(len(several["message"].splitlines()), 6)


class TestPeople(unittest.TestCase):
    def test_pessoas_e_celulares(self):
        av = A.Notices(fake_ha(), fake_ws, lambda *a: None)
        p = av.people_list()
        self.assertEqual([(x["id"], x["nome"], x["user_id"], x["celulares"]) for x in p], [
            ("person.ana", "Ana", "u-ana", ["mobile_app_celular_da_ana", "mobile_app_relogio_da_ana"]),
            ("person.beto", "Beto", "u-beto", [])])

    def test_guarda_por_um_minuto(self):
        calls = []
        rest = fake_ha()
        av = A.Notices(lambda m, c, b=None: (calls.append(c), rest(m, c, b))[1], fake_ws, lambda *a: None)
        av.people_list()
        av.people_list()
        self.assertEqual(calls.count("/states"), 1)
        av.people_list(force=True)
        self.assertEqual(calls.count("/states"), 2)

    def test_sem_os_registros_segue_pelo_rastreador(self):
        def broken_ws(command):
            raise OSError("fora")
        log = []
        av = A.Notices(fake_ha(), broken_ws, lambda *a: log.append(a))
        self.assertEqual(av.people_list()[0]["celulares"], [], "meu_celular não tem mobile_app_meu_celular")
        self.assertTrue(log)

    def test_enviar(self):
        sent = []
        av = A.Notices(fake_ha(sent, failure={"mobile_app_relogio_da_ana"}), fake_ws, lambda *a: None)
        with mock.patch.object(phone_notice, "app_address", return_value="/app/x_gerencia"):
            n = av.submit(["mobile_app_celular_da_ana", "mobile_app_relogio_da_ana"], {"title": "T", "message": "M"}, "gerencia-dicas")
        self.assertEqual(n, 1, "só o que o Home Assistant aceitou")
        target, body = sent[0]
        self.assertEqual(target, "mobile_app_celular_da_ana")
        self.assertEqual(body["title"], "GerencIA · T", "o nome do app na frente, como em todos os apps da família")
        self.assertEqual(body["data"], {"tag": "gerencia-dicas", "group": "gerencia-dicas", "channel": "Dicas de economia", "notification_icon": "mdi:wallet-outline",
                                         "url": "/app/x_gerencia", "clickAction": "/app/x_gerencia"})
        self.assertEqual((A.app_title("GerencIA · T"), A.app_title("")), ("GerencIA · T", "GerencIA"), "uma vez só")


# ---------------------------------------------------------------------------------------------------------------
class TestSettings(unittest.TestCase):
    def test_padrao(self):
        a = S.empty()["ajustes"]
        self.assertEqual((a["dicas_auto"], a["dicas_hora"], a["dicas_aviso"], a["dicas_para"]), (True, "08:00", False, []))
        self.assertEqual(a["dicas_freq"], "mes", "todo mês, como antes")

    def test_frequencia(self):
        d = S.empty()
        for f, days in (("semana", 7), ("quinzena", 15), ("mes", 30)):
            d["ajustes"]["dicas_freq"] = f
            self.assertEqual(S.tip_days(S.normalize(d)), days)
        # O Outro guarda os dias; o número de uma das prontas volta a ser ela
        for f, stays, days in ((10, 10, 10), (3650, 3650, 3650), (7, "semana", 7), (30, "mes", 30), ("ano", "mes", 30), (3651, "mes", 30), ("10", "mes", 30), (True, "mes", 30)):
            with self.subTest(freq=f):
                d["ajustes"]["dicas_freq"] = f
                self.assertEqual((S.normalize(d)["ajustes"]["dicas_freq"], S.tip_days(d)), (stays, days))

    def test_limpa_o_que_chega(self):
        d = S.empty()
        d["ajustes"].update(dicas_auto=0, dicas_hora="25:00", dicas_aviso="sim", dicas_para=["person.ana", "person.ana", "luz.sala", 3, "person.beto"])
        a = S.normalize(d)["ajustes"]
        self.assertEqual((a["dicas_auto"], a["dicas_hora"], a["dicas_aviso"], a["dicas_para"]), (True, "08:00", False, ["person.ana", "person.beto"]))
        d["ajustes"].update(dicas_auto=False, dicas_hora="21:30", dicas_aviso=True, dicas_para="person.ana")
        a = S.normalize(d)["ajustes"]
        self.assertEqual((a["dicas_auto"], a["dicas_hora"], a["dicas_aviso"], a["dicas_para"]), (False, "21:30", True, []))

    def test_hora_das_dicas(self):
        d = S.empty()
        d["ajustes"]["dicas_hora"] = "08:30"
        self.assertFalse(S.tips_hour(d, datetime(2026, 11, 2, 8, 29)))
        self.assertTrue(S.tips_hour(d, datetime(2026, 11, 2, 8, 30)))
        self.assertTrue(S.tips_hour(d, datetime(2026, 11, 2, 23, 0)))


class TestAutoCheck(unittest.TestCase):
    """Uma assinatura nova é conferida logo; o preço mais velho que a frequência (toda semana, a cada 15 dias ou todo
    mês), a partir das 8h; desligado, só no Conferir agora."""

    def setUp(self):
        Replacing(self, SOURCES_MOCK=SOURCES, IA_MOCK=True, FIXED_DOLLAR="5.04")
        self.d = S.empty()
        self.d["recorrencias"] = [{"id": "r-sp", "tipo": "despesa", "descricao": "Spotify", "valor": 23.9, "dia": 22}]
        if os.path.exists(S.TIPS_FILE):
            os.remove(S.TIPS_FILE)
        self.conf = mock.patch.object(S, "start_check").start()
        self.addCleanup(mock.patch.stopall)

    def stale(self):
        safe_files.write(S.TIPS_FILE, S.json.dumps({"fontes": {"spotify": {"conferido": "2026-01-01", "status": "ok", "planos": []}}, "atualizado": "2026-01-01T08:00:00"}))

    def test_assinatura_nova_confere_logo(self):
        with mock.patch.object(S, "tips_hour", return_value=False):
            S.tips_state(self.d)
        self.conf.assert_called_once_with()

    def test_mais_de_30_dias_espera_o_horario(self):
        self.stale()
        with mock.patch.object(S, "tips_hour", return_value=False):
            S.tips_state(self.d)
        self.conf.assert_not_called()
        self.assertEqual(S.read_tips()["atualizado"], "2026-01-01T08:00:00", "a procura do dia também espera")
        with mock.patch.object(S, "tips_hour", return_value=True):
            S.tips_state(self.d)
        self.conf.assert_called_once_with()

    def test_preco_vale_o_tempo_escolhido(self):
        """Conferido há 10 dias: toda semana e a cada 10 dias confere de novo; a cada 11, a cada 15 e todo mês, ainda não."""
        from datetime import timedelta
        ten = (date.today() - timedelta(days=10)).isoformat()
        for freq, checks in (("semana", True), (10, True), (11, False), ("quinzena", False), ("mes", False)):
            with self.subTest(freq=freq):
                self.conf.reset_mock()
                safe_files.write(S.TIPS_FILE, S.json.dumps({"fontes": {"spotify": {"conferido": ten, "status": "ok", "planos": []}},
                                                            "atualizado": date.today().isoformat() + "T08:00:00"}))
                self.d["ajustes"]["dicas_freq"] = freq
                with mock.patch.object(S, "tips_hour", return_value=True):
                    S.tips_state(self.d)
                self.assertEqual(self.conf.called, checks)

    def test_velha(self):
        ok = lambda days: {"conferido": (date.today() - __import__("datetime").timedelta(days=days)).isoformat(), "status": "ok"}
        self.assertTrue(S._stale(ok(7), days_ok=7))
        self.assertFalse(S._stale(ok(6), days_ok=7))
        self.assertFalse(S._stale(ok(29)), "sem dizer: 30 dias")
        self.assertTrue(S._stale({"conferido": ok(1)["conferido"], "status": "erro"}, days_ok=30), "um erro tenta de novo no dia seguinte")

    def test_desligado_so_no_conferir_agora(self):
        self.d["ajustes"]["dicas_auto"] = False
        with mock.patch.object(S, "tips_hour", return_value=True):
            r = S.tips_state(self.d)
        self.conf.assert_not_called()
        self.assertEqual((r["auto"], r["freq"]), (False, "mes"))

    def test_procura_do_dia_no_horario(self):
        safe_files.write(S.TIPS_FILE, S.json.dumps({"fontes": {"spotify": {"conferido": date.today().isoformat(), "status": "ok", "planos": []}},
                                                    "atualizado": "2026-01-01T08:00:00"}))
        with mock.patch.object(S, "tips_hour", return_value=True):
            S.tips_state(self.d)
        self.conf.assert_not_called()
        self.assertEqual(S.read_tips()["atualizado"][:10], date.today().isoformat())


# ---------------------------------------------------------------------------------------------------------------
HINT_SP = {"id": "anual:r:r-sp", "nome": "Spotify", "servico": "spotify", "valor": 23.9, "preco_anual": 239.0, "economia_ano": 47.8}
HINT_NB = {"id": "anual:r:r-nb", "nome": "Nabu Casa", "servico": "nabucasa", "valor": 35.1, "preco_anual": 330.0, "economia_ano": 91.2}


class TestThatAreValid(unittest.TestCase):
    def test_so_as_que_economizam_de_verdade(self):
        d = S.empty()
        d["indices"] = dict(INDICES)
        bad = {**HINT_SP, "id": "anual:x", "preco_anual": 23.9 * 12 - 5}  # R$ 5 de desconto: o dinheiro rendendo daria mais
        with mock.patch.object(S, "tips_state", return_value={"dicas": [HINT_SP, bad, HINT_NB]}):
            r = S.valid_tips(d)
        self.assertEqual([x["id"] for x in r], ["anual:r:r-nb", "anual:r:r-sp"], "a maior primeiro, sem a que não vale")
        reserve = calc.income_reserve(d)
        self.assertAlmostEqual(r[1]["real"], calc.actual_economia(23.9, 239.0, reserve)["real"])

    def test_dispensadas_ficam_fora(self):
        d = S.empty()
        d["ajustes"]["dicas_fora"] = ["anual:r:r-sp"]
        with mock.patch.object(S, "tips_state", return_value={"dicas": [HINT_SP, HINT_NB]}):
            self.assertEqual([x["id"] for x in S.valid_tips(d)], ["anual:r:r-nb"])


class TestNotifyTips(unittest.TestCase):
    def setUp(self):
        if os.path.exists(S.TIPS_FILE):
            os.remove(S.TIPS_FILE)
        self.sent = []
        Replacing(self, TIP_NOTICES=A.Notices(fake_ha(self.sent), fake_ws, lambda *a: None), IA_MOCK=True)
        self.d = S.empty()
        self.d["ajustes"].update(dicas_aviso=True, dicas_para=["person.ana"])
        self.tips = [dict(HINT_SP, real=40.0)]
        mock.patch.object(S, "valid_tips", side_effect=lambda d, est=None: list(self.tips)).start()
        self.addCleanup(mock.patch.stopall)

    def test_dica_nova_vai_para_os_celulares_de_quem_foi_escolhido(self):
        self.assertEqual(S.notify_tips(self.d), 2, "os dois celulares da Ana")
        self.assertEqual([a for a, _ in self.sent], ["mobile_app_celular_da_ana", "mobile_app_relogio_da_ana"])
        self.assertEqual(self.sent[0][1]["title"], "GerencIA · 💡 Dica de economia")
        self.assertIn("Spotify: R$ 40 por ano no plano anual", self.sent[0][1]["message"])
        self.assertEqual(S.read_tips()["avisadas"], {"anual:r:r-sp": date.today().isoformat()})

    def test_cada_dica_uma_vez(self):
        S.notify_tips(self.d)
        self.assertEqual(S.notify_tips(self.d), 0)
        self.tips.append(dict(HINT_NB, real=80.0))
        S.notify_tips(self.d)
        self.assertIn("Nabu Casa", self.sent[-1][1]["message"])
        self.assertNotIn("Spotify", self.sent[-1][1]["message"], "só a nova")

    def test_dica_que_some_e_volta_avisa_de_novo(self):
        S.notify_tips(self.d)
        self.tips.clear()
        S.notify_tips(self.d)
        self.assertEqual(S.read_tips()["avisadas"], {})
        self.tips.append(dict(HINT_SP, real=40.0))
        self.assertEqual(S.notify_tips(self.d), 2)

    def test_conferir_agora_so_anota(self):
        self.assertEqual(S.notify_tips(self.d, quiet=True), 0)
        self.assertEqual(self.sent, [])
        self.assertEqual(S.notify_tips(self.d), 0, "já anotada: não avisa depois")

    def test_aviso_desligado_anota_sem_mandar(self):
        """Ligar o aviso depois não manda as dicas antigas de uma vez."""
        self.d["ajustes"]["dicas_aviso"] = False
        self.assertEqual(S.notify_tips(self.d), 0)
        self.assertIn("anual:r:r-sp", S.read_tips()["avisadas"])

    def test_ninguem_ou_sem_celular(self):
        self.d["ajustes"]["dicas_para"] = ["person.beto"]
        self.assertEqual(S.notify_tips(self.d), 0)
        self.assertEqual(self.sent, [])

    def test_dicas_ou_ia_desligadas_nem_olha(self):
        for k in ("dicas", "ia"):
            with self.subTest(k=k):
                d = S.empty()
                d["ajustes"].update(dicas_aviso=True, dicas_para=["person.ana"], **{k: False})
                self.assertEqual(S.notify_tips(d), 0)
        self.assertFalse(os.path.exists(S.TIPS_FILE))

    def test_conferindo_espera(self):
        S._verifying.set()
        try:
            self.assertEqual(S.notify_tips(self.d), 0)
        finally:
            S._verifying.clear()
        self.assertEqual(self.sent, [])

    def test_home_assistant_fora_tenta_de_novo_depois(self):
        def line_break(force=False):
            raise S.HaError("fora")
        S.TIP_NOTICES.people_list = line_break
        self.assertEqual(S.notify_tips(self.d), 0)
        self.assertNotIn("avisadas", S.read_tips(), "não anota: avisa quando voltar")


class TestWhoReceivesAndTest(unittest.TestCase):
    def setUp(self):
        self.sent = []
        Replacing(self, TIP_NOTICES=A.Notices(fake_ha(self.sent), fake_ws, lambda *a: None), TOKEN="t")

    def test_pessoas_para_a_tela(self):
        self.assertEqual(S.notice_people("u-ana"), [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True},
                                                    {"id": "person.beto", "nome": "Beto", "celular": False, "eu": False}])
        self.assertFalse(any(p["eu"] for p in S.notice_people(None)))

    def test_pessoas_com_a_cor_da_cronologia(self):
        """A `cor` de cada pessoa vem do `pessoas` do integracao.json da CronologIA, achada pelo nome (o inteiro ou, senão, o primeiro nome que só
        uma tem); sem achar, sem cor."""
        file = os.path.join(os.path.dirname(os.environ["GERENCIA_DATA"]), "cronologia-avisos.json")
        with open(file, "w", encoding="utf-8") as f:
            json.dump({"app": "cronologia", "pessoas": [{"nome": "Ana Souza", "pet": False, "cor": "rosa"}, {"nome": "Rex", "pet": True, "cor": "ouro"}]}, f)
        self.addCleanup(os.remove, file)
        Replacing(self, CRONOLOGIA_FILE=file)
        self.assertEqual([p.get("cor") for p in S.notice_people("u-ana")], ["rosa", None])

    def test_fora_do_home_assistant(self):
        Replacing(self, TOKEN=None)
        with self.assertRaises(S.HaError):
            S.notice_people("u-ana")
        with self.assertRaisesRegex(ValueError, "Fora do Home Assistant"):
            S.testar_aviso("u-ana")

    def test_testar_no_meu_celular(self):
        with mock.patch.object(S, "valid_tips", return_value=[]):
            self.assertEqual(S.testar_aviso("u-ana"), {"enviados": 2})
        self.assertEqual(self.sent[0][1]["message"], "Nenhuma dica agora. Quando aparecer, o aviso vem assim.")
        self.assertEqual(self.sent[0][1]["data"]["tag"], "gerencia-dicas-teste")
        with mock.patch.object(S, "valid_tips", return_value=[dict(HINT_SP, real=40.0)]):
            S.testar_aviso("u-ana")
        self.assertIn("Spotify", self.sent[-1][1]["message"], "com as dicas de agora")

    def test_testar_o_aviso_das_faturas(self):
        with mock.patch.object(S, "read_emails", return_value={"itens": [], "vistos": []}):
            self.assertEqual(S.testar_aviso("u-ana", "email"), {"enviados": 2})
        env = self.sent[0][1]
        self.assertEqual((env["data"]["tag"], env["data"]["group"]), ("gerencia-email-teste", "gerencia-email"), "no grupo das faturas do e-mail")
        self.assertIn("Nenhuma fatura para conferir agora", env["message"])
        fat = {"id": "e1", "estado": "conferir", "de": "Banco Azul <fatura@bancoazul.exemplo>",
               "resultado": {"lancamentos": [{"tipo": "despesa", "valor": 45.5, "descricao": "Feira"}], "investimentos": []}}
        with mock.patch.object(S, "read_emails", return_value={"itens": [fat], "vistos": []}):
            S.testar_aviso("u-ana", "email")
        self.assertIn("1 lançamento", self.sent[-1][1]["message"], "com a última fatura para conferir")

    def test_1_158_testar_o_aviso_do_preco_da_luz(self):
        with mock.patch.object(S, "_energy_read", return_value={"preco": 0.9, "tarifa": {"distribuidora": "Luz Exemplo"}}):
            self.assertEqual(S.testar_aviso("u-ana", "energia"), {"enviados": 2})
        env = self.sent[-1][1]
        self.assertEqual((env["data"]["tag"], env["data"]["group"], env["title"]), ("gerencia-kwh-teste", "gerencia-kwh", "GerencIA · ⚡ Preço da luz subiu"))
        self.assertEqual(env["message"], "Exemplo: O kWh foi de R$ 0,90 para R$ 0,945 (Luz Exemplo). A conta de luz já usa o novo.")
        Replacing(self, TIP_NOTICES=A.Notices(fake_ha(failure={"mobile_app_celular_da_ana", "mobile_app_relogio_da_ana"}), fake_ws, lambda *a: None))
        with mock.patch.object(S, "_energy_read", return_value={}), self.assertRaisesRegex(ValueError, "não chegou"):
            S.testar_aviso("u-ana", "energia")

    def test_testar_sem_ser_pessoa_ou_sem_celular(self):
        with self.assertRaisesRegex(ValueError, "^Sua conta não está ligada a uma pessoa no Home Assistant"):
            S.testar_aviso("u-outro")
        with self.assertRaisesRegex(ValueError, r"^Nenhum celular ligado a você\.$"):
            S.testar_aviso("u-beto")

    def test_home_assistant_nao_entrega(self):
        Replacing(self, TIP_NOTICES=A.Notices(fake_ha(failure={"mobile_app_celular_da_ana", "mobile_app_relogio_da_ana"}), fake_ws, lambda *a: None))
        with mock.patch.object(S, "valid_tips", return_value=[]), self.assertRaisesRegex(ValueError, "não chegou"):
            S.testar_aviso("u-ana")


class TestRoutes(unittest.TestCase):
    """As rotas, com o servidor de verdade (sem Home Assistant)."""

    @classmethod
    def setUpClass(cls):
        from tests.base import Server
        cls.s = Server()

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()

    def test_pessoas_fora_do_home_assistant(self):
        st, _, r = self.s.get("/api/avisos/pessoas")
        self.assertEqual((st, r), (200, {"pessoas": None, "erro": "Fora do Home Assistant não dá para avisar no celular."}))

    def test_testar_fora_do_home_assistant(self):
        st, _, r = self.s.post("/api/avisos/testar", {})
        self.assertEqual((st, r["erro"]), (400, "Fora do Home Assistant não dá para avisar no celular."))

    def test_state_com_as_cores_das_pessoas(self):
        """O state leva o `pessoas` da CronologIA (nome e cor), para a tela achar o dono de um investimento pelo nome; sem o arquivo, a lista vazia."""
        file = os.path.join(self.s.root, "cronologia.json")
        self.assertEqual(self.s.get("/api/state")[2]["pessoas_cor"], [])
        with open(file, "w", encoding="utf-8") as f:
            json.dump({"app": "cronologia", "pessoas": [{"nome": "Beto Souza", "pet": False, "cor": "azul"}, {"nome": "Rex", "pet": True, "cor": "ouro"}]}, f)
        self.addCleanup(os.remove, file)
        self.assertEqual(self.s.get("/api/state")[2]["pessoas_cor"], [{"nome": "Beto Souza", "cor": "azul"}, {"nome": "Rex", "cor": "ouro"}])


if __name__ == "__main__":
    unittest.main()
