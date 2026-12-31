"""CorrerIA: os Compromissos por e-mail no servidor, contra o Google de mentira, o CronologIA e os celulares da casa inventada: a pergunta no
celular, o Sim e o Não, os botões da Conversa, as ferramentas, a IA sem ferramenta nenhuma e o que falta. Nenhum e-mail, conta, companhia ou
clínica de verdade."""
import json
import os
import threading
import time
import unittest
import unittest.mock as mock

from tests.test_email_server import ANA, BETO, BETO_HDR, CARLA, Base as EBase, S  # antes do test_email_events: é ele que abre o servidor de teste
from tests.test_email_events import CLINIC, SAYS, TEXT
from services import email_events
from services import government_emails
from services import notice_buttons
from services import gov_rules
from ai import provider_apis

WHEN = "Dentista: terça-feira, 12/01/2027, às 14:30."


class Base(EBase):
    def setUp(self):
        super().setUp()
        self.bodies, self.has_read_calendar, self.says, self.end = [], [], SAYS, threading.Event()
        self.addCleanup(self.end.set)

        def listen(is_ready, arrived, follows):
            is_ready()
            while follows() and not self.end.is_set():
                time.sleep(0.01)
        self.b = notice_buttons.Buttons(os.path.join(self.dir, "botoes.json"), listen=listen, log=S.log, now=lambda: self.clock[0])
        self.addCleanup(self.b.forget)  # a escuta de um teste não segue nos outros
        self.b.make["agenda"] = S.answer_calendar
        self.swap("BUTTONS", self.b)

        def post(route, body, timeout=20):
            cel = route.rsplit("/", 1)[-1]
            if cel in self.they_refuse:
                raise OSError("502")
            self.bodies.append((cel, body))
        self.swap("ha_post", post)
        self.swap("appointment_ai", lambda request: self.has_read_calendar.append(request) or self.says)

    def is_enabled(self, receives=("person.ana", "person.beto"), apps=("cronologia",)):
        if apps:
            self.the_apps(S, *apps)
        self.enable_emails(receives)
        self.correct("/api/emails/mudar", {"agenda_on": True})
        return self.correct("/api/emails/mudar", {"agenda": "clinica.exemplo.com.br", "marca": True})["emails"]

    def comes(self, mid="a1", **k):
        self.arrives(mid, **{**CLINIC, "html": f"<p>{TEXT}</p>", **k})
        return self.read()

    def actions(self, cel):
        """Os botões do último aviso desse celular: {título: ação}."""
        body = [c for x, c in self.bodies if x == cel][-1]
        return {a["title"]: a["action"] for a in body["data"].get("actions") or []}

    def plays(self, cel, which, login):
        n = len(self.bodies)
        was_done = self.b.answer({"data": {"action": self.actions(cel)[which]}, "context": {"user_id": login}})
        end = time.monotonic() + 5
        while was_done and len(self.bodies) < n + 3 and time.monotonic() < end:
            time.sleep(0.01)
        return was_done

    def title_list(self):
        return {cel: c.get("title") for cel, c in self.bodies}


class TheQuestion(Base):
    def test_desligada_de_inicio(self):
        e = self.correct("/api/estado")["emails"]
        self.assertEqual((e["agenda_on"], e["agenda"], e["agenda_falta"]), (False, [], "cronologia"))
        self.the_apps(S, "cronologia")
        self.assertEqual(self.correct("/api/estado")["emails"]["agenda_falta"], "")
        self.correct("/api/config", {"ia_on": False})
        self.addCleanup(S.save_config, {"ia_on": True})
        self.assertEqual(self.correct("/api/estado")["emails"]["agenda_falta"], "ia")

    def test_no_celular_e_na_conversa(self):
        self.is_enabled()
        self.assertEqual(self.comes(), 1)
        self.assertEqual([c for c, _ in self.bodies], ["mobile_app_celular_da_ana", "mobile_app_celular_do_beto", "mobile_app_tablet_do_beto"])
        cel, body = self.bodies[0]
        self.assertEqual((body["title"], body["message"]), ("CorrerIA · 📅 Pôr na agenda?", f"{WHEN} Rua das Flores, 100, sala 3. De Clínica Exemplo (clinica.exemplo.com.br)."))
        self.assertEqual((body["data"]["channel"], body["data"]["tag"], body["data"]["timeout"]), ("Compromissos por e-mail", "correria-gov-a1", 7 * 86400))
        self.assertEqual(sorted(self.actions(cel)), ["Não", "Sim"])
        self.assertEqual(len({a for c in ("mobile_app_celular_da_ana", "mobile_app_celular_do_beto", "mobile_app_tablet_do_beto") for a in self.actions(c).values()}), 6)
        conv, = self.conversation()
        self.assertEqual((conv["titulo"], conv["agenda"], conv["mensagens"][0]["agenda"]), ("Compromissos por e-mail", True, True))
        self.assertIn("Terça-feira, 12/01/2027, às 14:30", conv["mensagens"][0]["texto"])
        self.assertEqual(body["data"]["url"], f"/app/correria/conversa/{conv['id']}/a1")
        self.assertEqual(self.gas_stations, {}, "nada vai para a agenda sozinho")
        everything = json.dumps([self.bodies, conv, self.log, self.items()], ensure_ascii=False)
        self.assertNotIn("golpe.com", everything, "o link nunca aparece")
        self.assertNotIn("está confirmada", everything)
        # a IA da Conversa recebe só o código
        self.assertEqual(S._ai_text(conv["mensagens"][0]), "(Chegou um e-mail com um compromisso, id a1. O que ele diz está em correria_emails_do_governo.)")

    def test_as_duas_conversas(self):
        self.is_enabled()
        self.comes()
        self.arrives("m1")
        self.read()
        self.assertEqual(sorted((x["titulo"], len(x["mensagens"])) for x in self.conversation()), [("Compromissos por e-mail", 1), ("E-mails do governo", 1)])

    def test_o_sim(self):
        self.is_enabled()
        self.comes()
        self.assertFalse(self.plays("mobile_app_celular_da_ana", "Sim", "u-beto"), "o celular é da Ana")
        self.assertEqual(self.gas_stations, {})
        self.assertTrue(self.plays("mobile_app_celular_da_ana", "Sim", "u-ana"))
        self.assertEqual(list(self.gas_stations.values()), [("cronologia", {"titulo": "Dentista", "data": "2027-01-12", "inicio": "14:30", "local": "Rua das Flores, 100, sala 3",
                                                                       "notas": "Do e-mail de Clínica Exemplo (clinica.exemplo.com.br), 25/12/2026."})])
        self.assertEqual(set(self.title_list().values()), {"CorrerIA · 📅 Posto na agenda"}, "em todos os celulares")
        self.assertEqual({c["message"] for _, c in self.bodies[-3:]}, {f"{WHEN} Ana disse Sim."})
        self.assertEqual({len(self.actions(c)) for c in self.title_list()}, {0})
        it, = self.items()
        self.assertEqual((it["feito"], it["botoes"]), (["agenda"], ["agenda"]))
        self.assertEqual(self.b.data(), {}, "o botão do Beto não vale mais")

    def test_o_sim_com_o_local_e_observacoes_desligado_no_cronologia(self):
        """O CronologIA recusa os dois num compromisso: o pedido vai sem eles, e com eles quando a opção volta. Sem dizer (o de antes), vão os dois."""
        asked = {"titulo": "Dentista", "data": "2027-01-12", "local": "Rua das Flores, 100", "notas": "Do e-mail de Clínica Exemplo."}
        for features, kept in (({"local": False, "observacoes": False}, {"titulo", "data"}), ({"local": True, "observacoes": False}, {"titulo", "data", "local"}),
                               ({"local": True, "observacoes": True}, set(asked)), ({}, set(asked))):
            self.assertEqual(set(S.accepted_by_calendar(asked, [{"app": "cronologia", "recursos": features}])), kept, features)
        self.is_enabled()
        self.comes()
        item_list = S.APPS.item_list
        with mock.patch.object(S.APPS, "item_list", lambda *a, **k: [{**a_, "recursos": {"local": False, "observacoes": False}} for a_ in item_list(*a, **k)]):
            self.assertTrue(self.plays("mobile_app_celular_da_ana", "Sim", "u-ana"))
        self.assertEqual(list(self.gas_stations.values()), [("cronologia", {"titulo": "Dentista", "data": "2027-01-12", "inicio": "14:30"})])

    def test_o_nao(self):
        self.is_enabled()
        self.comes()
        self.assertTrue(self.plays("mobile_app_celular_do_beto", "Não", "u-beto"))
        self.assertEqual((self.gas_stations, self.items()), ({}, []))
        self.assertEqual([c["message"] for _, c in self.bodies[-3:]], ["clear_notification"] * 3)

    def test_na_conversa_o_sim_tira_a_pergunta_dos_celulares(self):
        self.is_enabled()
        self.comes()
        st, r = self.j("/api/emails/fazer", {"id": "a1", "onde": "agenda", "por": True})
        self.assertEqual((st, r["dito"], r["emails"]["itens"][0]["feito"]), (200, "Posto na agenda", ["agenda"]))
        end = time.monotonic() + 5
        while len(self.bodies) < 6 and time.monotonic() < end:
            time.sleep(0.01)
        self.assertEqual(([c["message"] for _, c in self.bodies[-3:]], self.b.data()), (["clear_notification"] * 3, {}))
        with self.how(BETO_HDR):
            self.assertEqual(self.j("/api/emails/fazer", {"id": "a1", "onde": "agenda", "por": True})[1]["dito"], "Já está na agenda")
            self.assertEqual(self.j("/api/emails/fazer", {"id": "a1", "onde": "agenda", "por": False})[1]["dito"], "Tirado da agenda")
        self.assertEqual(self.gas_stations, {})

    def test_apagado_no_cronologia(self):
        self.is_enabled()
        self.comes()
        S.email_do("a1", "agenda", True, ANA)
        self.gas_stations.clear()
        self.assertEqual(S.email_do("a1", "agenda", False, ANA), "Não achei na agenda. Se você mudou o compromisso, apague no CronologIA")

    def test_o_cronologia_que_nao_responde(self):
        self.is_enabled()
        self.comes()
        self.swap("email_do", lambda *a: (_ for _ in ()).throw(ValueError("O CronologIA não respondeu. Tente de novo daqui a pouco.")))
        self.assertTrue(self.plays("mobile_app_celular_da_ana", "Sim", "u-ana"))
        self.assertEqual(self.bodies[-1][1]["title"], "CorrerIA · 📅 Não foi para a agenda")
        self.assertIn("O CronologIA não respondeu", self.bodies[-1][1]["message"])
        self.assertEqual(self.items()[0]["botoes"], ["agenda"], "na Conversa, o botão continua")

    def test_sem_login_so_conta(self):
        self.is_enabled(receives=("person.carla",))
        self.comes()
        (cel, body), = self.bodies
        self.assertEqual((cel, body["title"], body["data"].get("actions"), body["data"]["url"]), ("mobile_app_celular_da_carla", "CorrerIA · 📅 Compromisso no e-mail", None, "/app/correria/agora"))

    def test_o_celular_que_falhou_recebe_depois(self):
        self.is_enabled()
        self.they_refuse.add("mobile_app_celular_do_beto")
        self.comes()
        self.assertEqual(len(self.bodies), 2)
        self.they_refuse.clear()
        self.clock[0] += 700
        self.emails.iteration()
        self.assertEqual([c for c, _ in self.bodies[2:]], ["mobile_app_celular_do_beto"], "só ele")
        # a hora do compromisso passou: não pergunta mais
        it = self.emails.item("a1")
        self.assertTrue(S.ask_calendar({**it, "data": "2026-12-25", "hora": "00:10"}, "mobile_app_celular_do_beto", {"u-beto": BETO}))
        self.assertEqual(len(self.bodies), 3)

    def test_o_e_mail_suspeito(self):
        self.is_enabled()
        self.comes(air="mx.google.com; dmarc=fail header.from=clinica.exemplo.com.br")
        self.assertEqual((self.bodies, self.has_read_calendar), ([], []))
        m = self.conversation()[0]["mensagens"][0]
        self.assertEqual((m["falso"], m["texto"]), (True, "Um e-mail que diz ser de clinica.exemplo.com.br não passou na conferência do Gmail. Não abra os links desse e-mail."))


class TheTools(Base):
    def use(self, name, args, person=ANA):
        return S.TOOL_DEF.use(S.TOOL_DEF.find("correria_" + name), args, person, "tela")

    def test_pela_conversa_e_pelo_mcp(self):
        self.is_enabled()
        self.comes()
        d = json.loads(self.use("emails_do_governo", {})[0])
        self.assertEqual(d["compromissos_de"], ["clinica.exemplo.com.br"])
        self.assertEqual(d["emails"], [{"id": "a1", "de": "Clínica Exemplo (clinica.exemplo.com.br)", "dia": "2026-12-25", "titulo": "Dentista",
                                        "compromisso": {"data": "2027-01-12", "hora": "14:30", "local": "Rua das Flores, 100, sala 3"}}])
        self.assertEqual(self.use("tratar_email_do_governo", {"id": "a1", "acao": "por_na_agenda"}), ("Posto na agenda.", False))
        self.assertEqual((len(self.gas_stations), self.b.data()), (1, {}))
        self.assertEqual(json.loads(self.use("emails_do_governo", {})[0])["emails"][0]["ja_esta"], ["na agenda"])
        self.assertEqual(self.use("tratar_email_do_governo", {"id": "a1", "acao": "tirar_da_agenda"}), ("Tirado da agenda.", False))
        self.assertTrue(self.use("tratar_email_do_governo", {"id": "a1", "acao": "por_na_agenda"}, CARLA)[1], "não está em Quem recebe")


    def test_o_que_ja_apagaram_no_cronologia_sai_daqui_tambem(self):
        """O CronologIA diz «Compromisso não encontrado»; até a 1.282.1, «Evento não encontrado». Os módulos não se atualizam juntos."""
        self.is_enabled()
        self.comes()
        for said in ("Compromisso não encontrado: x. Busque de novo com cronologia_agenda.", "Evento não encontrado: x. Busque de novo com cronologia_agenda."):
            self.assertEqual(self.use("tratar_email_do_governo", {"id": "a1", "acao": "por_na_agenda"}), ("Posto na agenda.", False))
            with mock.patch.object(S.TOOL_DEF, "use", return_value=(said, True)):
                sentence = government_emails.email_do("a1", "agenda", False, ANA)
            self.assertIn("Se você mudou o compromisso, apague no CronologIA", sentence)
        self.assertFalse(government_emails.GONE_RE.match("O CronologIA não respondeu."))


class AIa(EBase):
    """O pedido à IA vai sem ferramenta nenhuma, com os campos do compromisso, e o Uso da IA diz o que é."""

    def test_pelo_home_assistant_e_pela_chave(self):
        usages, requests = [], []
        self.swap("count_usage", lambda kind, *a, **k: usages.append((kind, k.get("ia"))))
        self.swap("record_direct", lambda kind, *a: usages.append((kind, a[0])))
        self.swap("TOKEN", "x")
        self.swap("ha_ais", lambda: ["ai_task.exemplo"])
        self.swap("ai_name", lambda c: "IA de exemplo")
        ia = S.appointment_ai
        original = self.original_email_ai
        self.swap("emails_ai", original)
        self.swap("ha_post", lambda route, body, timeout=20: requests.append(body) or {"service_response": {"data": SAYS}})
        self.assertEqual(ia("o pedido"), SAYS)
        self.assertEqual((requests[0]["task_name"], requests[0]["structure"]), ("CorrerIA · compromisso do e-mail", email_events.STRUCTURE))
        responses = [{"service_response": {"data": "nada"}}, {"service_response": {"data": json.dumps(SAYS)}}]
        self.swap("ha_post", lambda route, body, timeout=20: requests.append(body) or responses.pop(0))
        self.assertEqual(ia("o pedido"), SAYS)
        self.assertIn("com os campos tipo, titulo, data, hora, local e outra, sem nada", requests[-1]["instructions"])
        S.save_config({"claude_chave": "sk-ant-inventada-0000000000", "conversa_ia": "claude"})
        self.addCleanup(S.save_config, {"claude_chave": "", "conversa_ia": "ha"})
        with mock.patch.object(provider_apis, "generate_claude", side_effect=lambda ch, mo, p, structure, **_: (requests.append(structure) or SAYS, {"modelo": "claude-x"}, "claude-x")):
            self.assertEqual(ia("o pedido"), SAYS)
        self.assertIs(requests[-1], email_events.STRUCTURE)
        self.assertEqual([x[0] for x in usages], ["compromisso", "compromisso", "compromisso:claude"])
        self.assertNotEqual(email_events.STRUCTURE, gov_rules.STRUCTURE)


AIa.original_email_ai = staticmethod(S.emails_ai)

if __name__ == "__main__":
    unittest.main()
