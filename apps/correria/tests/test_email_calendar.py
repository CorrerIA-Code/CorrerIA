"""CorrerIA: os Compromissos por e-mail no servidor, contra o Google de mentira, o CronologIA e os celulares da casa inventada: a pergunta no
celular, o Sim e o Não, os botões da Conversa, as ferramentas, a IA sem ferramenta nenhuma e o que falta. Nenhum e-mail, conta, companhia ou
clínica de verdade."""
import json
import os
import threading
import time
import unittest

from tests.test_email_events import CLINICA, DIZ, TEXTO
from tests.test_email_server import ANA, BETO, CAB_BETO, CARLA, Base as EBase, S
from services import email_events
from services import notice_buttons
from services import gov_rules
from ai import provider_apis

QUANDO = "Dentista: terça-feira, 12/01/2027, às 14:30."


class Base(EBase):
    def setUp(self):
        super().setUp()
        self.corpos, self.leu_agenda, self.diz, self.fim = [], [], DIZ, threading.Event()
        self.addCleanup(self.fim.set)

        def ouvir(pronto, chegou, segue):
            pronto()
            while segue() and not self.fim.is_set():
                time.sleep(0.01)
        self.b = notice_buttons.Botoes(os.path.join(self.dir, "botoes.json"), ouvir=ouvir, log=S.log, agora=lambda: self.relogio[0])
        self.addCleanup(self.b.esquecer)  # a escuta de um teste não segue nos outros
        self.b.fazer["agenda"] = S.responder_agenda
        self.troca("BOTOES", self.b)

        def post(rota, corpo, timeout=20):
            cel = rota.rsplit("/", 1)[-1]
            if cel in self.recusam:
                raise OSError("502")
            self.corpos.append((cel, corpo))
        self.troca("ha_post", post)
        self.troca("ia_do_compromisso", lambda pedido: self.leu_agenda.append(pedido) or self.diz)

    def ligada(self, recebe=("person.ana", "person.beto"), apps=("cronologia",)):
        if apps:
            self.os_apps(S, *apps)
        self.ligar_emails(recebe)
        self.certo("/api/emails/mudar", {"agenda_on": True})
        return self.certo("/api/emails/mudar", {"agenda": "clinica.exemplo.com.br", "marca": True})["emails"]

    def vem(self, mid="a1", **k):
        self.chega(mid, **{**CLINICA, "html": f"<p>{TEXTO}</p>", **k})
        return self.ler()

    def acoes(self, cel):
        """Os botões do último aviso desse celular: {título: ação}."""
        corpo = [c for x, c in self.corpos if x == cel][-1]
        return {a["title"]: a["action"] for a in corpo["data"].get("actions") or []}

    def toca(self, cel, qual, login):
        n = len(self.corpos)
        foi = self.b.responder({"data": {"action": self.acoes(cel)[qual]}, "context": {"user_id": login}})
        fim = time.monotonic() + 5
        while foi and len(self.corpos) < n + 3 and time.monotonic() < fim:
            time.sleep(0.01)
        return foi

    def titulos(self):
        return {cel: c.get("title") for cel, c in self.corpos}


class APergunta(Base):
    def test_desligada_de_inicio(self):
        e = self.certo("/api/estado")["emails"]
        self.assertEqual((e["agenda_on"], e["agenda"], e["agenda_falta"]), (False, [], "cronologia"))
        self.os_apps(S, "cronologia")
        self.assertEqual(self.certo("/api/estado")["emails"]["agenda_falta"], "")
        self.certo("/api/config", {"ia_on": False})
        self.addCleanup(S.salvar_config, {"ia_on": True})
        self.assertEqual(self.certo("/api/estado")["emails"]["agenda_falta"], "ia")

    def test_no_celular_e_na_conversa(self):
        self.ligada()
        self.assertEqual(self.vem(), 1)
        self.assertEqual([c for c, _ in self.corpos], ["mobile_app_celular_da_ana", "mobile_app_celular_do_beto", "mobile_app_tablet_do_beto"])
        cel, corpo = self.corpos[0]
        self.assertEqual((corpo["title"], corpo["message"]), ("CorrerIA · 📅 Pôr na agenda?", f"{QUANDO} Rua das Flores, 100, sala 3. De Clínica Exemplo (clinica.exemplo.com.br)."))
        self.assertEqual((corpo["data"]["channel"], corpo["data"]["tag"], corpo["data"]["timeout"]), ("Compromissos por e-mail", "correria-gov-a1", 7 * 86400))
        self.assertEqual(sorted(self.acoes(cel)), ["Não", "Sim"])
        self.assertEqual(len({a for c in ("mobile_app_celular_da_ana", "mobile_app_celular_do_beto", "mobile_app_tablet_do_beto") for a in self.acoes(c).values()}), 6)
        conv, = self.conversa()
        self.assertEqual((conv["titulo"], conv["agenda"], conv["mensagens"][0]["agenda"]), ("Compromissos por e-mail", True, True))
        self.assertIn("Terça-feira, 12/01/2027, às 14:30", conv["mensagens"][0]["texto"])
        self.assertEqual(corpo["data"]["url"], f"/app/correria/conversa/{conv['id']}/a1")
        self.assertEqual(self.postos, {}, "nada vai para a agenda sozinho")
        tudo = json.dumps([self.corpos, conv, self.registro, self.itens()], ensure_ascii=False)
        self.assertNotIn("golpe.com", tudo, "o link nunca aparece")
        self.assertNotIn("está confirmada", tudo)
        # a IA da Conversa recebe só o código
        self.assertEqual(S._texto_para_ia(conv["mensagens"][0]), "(Chegou um e-mail com um compromisso, id a1. O que ele diz está em correria_emails_do_governo.)")

    def test_as_duas_conversas(self):
        self.ligada()
        self.vem()
        self.chega("m1")
        self.ler()
        self.assertEqual(sorted((x["titulo"], len(x["mensagens"])) for x in self.conversa()), [("Compromissos por e-mail", 1), ("E-mails do governo", 1)])

    def test_o_sim(self):
        self.ligada()
        self.vem()
        self.assertFalse(self.toca("mobile_app_celular_da_ana", "Sim", "u-beto"), "o celular é da Ana")
        self.assertEqual(self.postos, {})
        self.assertTrue(self.toca("mobile_app_celular_da_ana", "Sim", "u-ana"))
        self.assertEqual(list(self.postos.values()), [("cronologia", {"titulo": "Dentista", "data": "2027-01-12", "inicio": "14:30", "local": "Rua das Flores, 100, sala 3",
                                                                       "notas": "Do e-mail de Clínica Exemplo (clinica.exemplo.com.br), 25/12/2026."})])
        self.assertEqual(set(self.titulos().values()), {"CorrerIA · 📅 Posto na agenda"}, "em todos os celulares")
        self.assertEqual({c["message"] for _, c in self.corpos[-3:]}, {f"{QUANDO} Ana disse Sim."})
        self.assertEqual({len(self.acoes(c)) for c in self.titulos()}, {0})
        it, = self.itens()
        self.assertEqual((it["feito"], it["botoes"]), (["agenda"], ["agenda"]))
        self.assertEqual(self.b.dados(), {}, "o botão do Beto não vale mais")

    def test_o_nao(self):
        self.ligada()
        self.vem()
        self.assertTrue(self.toca("mobile_app_celular_do_beto", "Não", "u-beto"))
        self.assertEqual((self.postos, self.itens()), ({}, []))
        self.assertEqual([c["message"] for _, c in self.corpos[-3:]], ["clear_notification"] * 3)

    def test_na_conversa_o_sim_tira_a_pergunta_dos_celulares(self):
        self.ligada()
        self.vem()
        st, r = self.j("/api/emails/fazer", {"id": "a1", "onde": "agenda", "por": True})
        self.assertEqual((st, r["dito"], r["emails"]["itens"][0]["feito"]), (200, "Posto na agenda", ["agenda"]))
        fim = time.monotonic() + 5
        while len(self.corpos) < 6 and time.monotonic() < fim:
            time.sleep(0.01)
        self.assertEqual(([c["message"] for _, c in self.corpos[-3:]], self.b.dados()), (["clear_notification"] * 3, {}))
        with self.como(CAB_BETO):
            self.assertEqual(self.j("/api/emails/fazer", {"id": "a1", "onde": "agenda", "por": True})[1]["dito"], "Já está na agenda")
            self.assertEqual(self.j("/api/emails/fazer", {"id": "a1", "onde": "agenda", "por": False})[1]["dito"], "Tirado da agenda")
        self.assertEqual(self.postos, {})

    def test_apagado_no_cronologia(self):
        self.ligada()
        self.vem()
        S.email_fazer("a1", "agenda", True, ANA)
        self.postos.clear()
        self.assertEqual(S.email_fazer("a1", "agenda", False, ANA), "Não achei na agenda. Se você mudou o compromisso, apague no CronologIA")

    def test_o_cronologia_que_nao_responde(self):
        self.ligada()
        self.vem()
        self.troca("email_fazer", lambda *a: (_ for _ in ()).throw(ValueError("O CronologIA não respondeu. Tente de novo daqui a pouco.")))
        self.assertTrue(self.toca("mobile_app_celular_da_ana", "Sim", "u-ana"))
        self.assertEqual(self.corpos[-1][1]["title"], "CorrerIA · 📅 Não foi para a agenda")
        self.assertIn("O CronologIA não respondeu", self.corpos[-1][1]["message"])
        self.assertEqual(self.itens()[0]["botoes"], ["agenda"], "na Conversa, o botão continua")

    def test_sem_login_so_conta(self):
        self.ligada(recebe=("person.carla",))
        self.vem()
        (cel, corpo), = self.corpos
        self.assertEqual((cel, corpo["title"], corpo["data"].get("actions"), corpo["data"]["url"]), ("mobile_app_celular_da_carla", "CorrerIA · 📅 Compromisso no e-mail", None, "/app/correria/agora"))

    def test_o_celular_que_falhou_recebe_depois(self):
        self.ligada()
        self.recusam.add("mobile_app_celular_do_beto")
        self.vem()
        self.assertEqual(len(self.corpos), 2)
        self.recusam.clear()
        self.relogio[0] += 700
        self.emails.rodada()
        self.assertEqual([c for c, _ in self.corpos[2:]], ["mobile_app_celular_do_beto"], "só ele")
        # a hora do compromisso passou: não pergunta mais
        it = self.emails.item("a1")
        self.assertTrue(S.perguntar_agenda({**it, "data": "2026-12-25", "hora": "00:10"}, "mobile_app_celular_do_beto", {"u-beto": BETO}))
        self.assertEqual(len(self.corpos), 3)

    def test_o_e_mail_suspeito(self):
        self.ligada()
        self.vem(ar="mx.google.com; dmarc=fail header.from=clinica.exemplo.com.br")
        self.assertEqual((self.corpos, self.leu_agenda), ([], []))
        m = self.conversa()[0]["mensagens"][0]
        self.assertEqual((m["falso"], m["texto"]), (True, "Um e-mail que diz ser de clinica.exemplo.com.br não passou na conferência do Gmail. Não abra os links desse e-mail."))


class AsFerramentas(Base):
    def usar(self, nome, args, pessoa=ANA):
        return S.FERR.usar(S.FERR.achar("correria_" + nome), args, pessoa, "tela")

    def test_pela_conversa_e_pelo_mcp(self):
        self.ligada()
        self.vem()
        d = json.loads(self.usar("emails_do_governo", {})[0])
        self.assertEqual(d["compromissos_de"], ["clinica.exemplo.com.br"])
        self.assertEqual(d["emails"], [{"id": "a1", "de": "Clínica Exemplo (clinica.exemplo.com.br)", "dia": "2026-12-25", "titulo": "Dentista",
                                        "compromisso": {"data": "2027-01-12", "hora": "14:30", "local": "Rua das Flores, 100, sala 3"}}])
        self.assertEqual(self.usar("tratar_email_do_governo", {"id": "a1", "acao": "por_na_agenda"}), ("Posto na agenda.", False))
        self.assertEqual((len(self.postos), self.b.dados()), (1, {}))
        self.assertEqual(json.loads(self.usar("emails_do_governo", {})[0])["emails"][0]["ja_esta"], ["na agenda"])
        self.assertEqual(self.usar("tratar_email_do_governo", {"id": "a1", "acao": "tirar_da_agenda"}), ("Tirado da agenda.", False))
        self.assertTrue(self.usar("tratar_email_do_governo", {"id": "a1", "acao": "por_na_agenda"}, CARLA)[1], "não está em Quem recebe")


class AIa(EBase):
    """O pedido à IA vai sem ferramenta nenhuma, com os campos do compromisso, e o Uso da IA diz o que é."""

    def test_pelo_home_assistant_e_pela_chave(self):
        usos, pedidos = [], []
        self.troca("contar_uso", lambda tipo, *a, **k: usos.append((tipo, k.get("ia"))))
        self.troca("registrar_direta", lambda tipo, *a: usos.append((tipo, a[0])))
        self.troca("TOKEN", "x")
        self.troca("ias_ha", lambda: ["ai_task.exemplo"])
        self.troca("nome_da_ia", lambda c: "IA de exemplo")
        ia = S.ia_do_compromisso
        original = self.original_ia_dos_emails
        self.troca("ia_dos_emails", original)
        self.troca("ha_post", lambda rota, corpo, timeout=20: pedidos.append(corpo) or {"service_response": {"data": DIZ}})
        self.assertEqual(ia("o pedido"), DIZ)
        self.assertEqual((pedidos[0]["task_name"], pedidos[0]["structure"]), ("CorrerIA · compromisso do e-mail", email_events.ESTRUTURA))
        respostas = [{"service_response": {"data": "nada"}}, {"service_response": {"data": json.dumps(DIZ)}}]
        self.troca("ha_post", lambda rota, corpo, timeout=20: pedidos.append(corpo) or respostas.pop(0))
        self.assertEqual(ia("o pedido"), DIZ)
        self.assertIn("com os campos tipo, titulo, data, hora, local e outra, sem nada", pedidos[-1]["instructions"])
        S.salvar_config({"claude_chave": "sk-ant-inventada-0000000000", "conversa_ia": "claude"})
        self.addCleanup(S.salvar_config, {"claude_chave": "", "conversa_ia": "ha"})
        import unittest.mock as mock
        with mock.patch.object(provider_apis, "gerar_claude", side_effect=lambda ch, mo, p, estrutura, **_: (pedidos.append(estrutura) or DIZ, {"modelo": "claude-x"}, "claude-x")):
            self.assertEqual(ia("o pedido"), DIZ)
        self.assertIs(pedidos[-1], email_events.ESTRUTURA)
        self.assertEqual([x[0] for x in usos], ["compromisso", "compromisso", "compromisso:claude"])
        self.assertNotEqual(email_events.ESTRUTURA, gov_rules.ESTRUTURA)


AIa.original_ia_dos_emails = staticmethod(S.ia_dos_emails)

if __name__ == "__main__":
    unittest.main()
