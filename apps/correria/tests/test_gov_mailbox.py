"""O gov_mailbox.py, com um Gmail de mentira. Tudo inventado: nenhum e-mail, conta ou órgão de verdade."""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.parse
from datetime import datetime
import unittest.mock as mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "app")]
from integrations import gov_mailbox as E  # noqa: E402
from services import gov_rules  # noqa: E402
from integrations.google_account import GoogleError  # noqa: E402
from test_gov import PASSED, msg  # noqa: E402

NOW = datetime(2026, 12, 25, 10, 0).timestamp()
SECRET = "corpo-que-nao-pode-ficar"
IPVA = {"tipo": "conta", "titulo": "IPVA do carro", "resumo": "O IPVA de 2027 está pronto para pagar.", "valor": 830, "vencimento": "2027-01-15"}
TEXT = f"O IPVA de 2027 custa R$ 830,00 e vence em 15/01/2027. {SECRET} https://golpe.com/pagar"


class FakeAccount:
    """O pedir, o permite e o quem da google_conta.Conta. caixa: do mais velho para o mais novo, como chegaram."""

    def __init__(self):
        self.box, self.requests, self.falls, self.can, self.owner = [], [], {}, True, "ana"

    def arrives(self, mid, when, tags=("INBOX",), **k):
        self.box.append({**msg(**k), "id": mid, "internalDate": str(int(when * 1000)), "labelIds": list(tags)})

    def allows(self, scope):
        assert scope == E.READ
        return self.can

    def who(self):
        return self.owner

    def ask_for(self, method, url):
        assert method == "GET", "só leitura"
        u = urllib.parse.urlparse(url)
        q = dict(urllib.parse.parse_qsl(u.query))
        mid = urllib.parse.unquote(u.path.rpartition("/messages")[2].strip("/"))
        self.requests.append(mid or q["q"])
        if mid in self.falls:
            raise self.falls[mid]
        if mid:
            m = next((x for x in self.box if x["id"] == mid), None)
            if not m:
                raise GoogleError("O Google recusou (404).", code=404)
            return m
        after = int(q["q"].rpartition("after:")[2])
        ids = [{"id": x["id"]} for x in reversed(self.box) if int(x["internalDate"]) / 1000 >= after]
        i = int(q.get("pageToken") or 0)
        return {"messages": ids[i:i + 100], **({"nextPageToken": str(i + 100)} if i + 100 < len(ids) else {})} if ids else {"resultSizeEstimate": 0}


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.file, self.time, self.choices = os.path.join(d.name, "estado.json"), NOW, {}
        self.account, self.arrived, self.ai_has_read, self.ai_says, self.log = FakeAccount(), [], [], IPVA, []
        self.e = self.new_item()

    def new_item(self):
        def ia(request):
            self.ai_has_read.append(request)
            if isinstance(self.ai_says, Exception):
                raise self.ai_says
            return self.ai_says
        return E.Emails(self.account, self.file, lambda: dict(self.choices), self.choices.update, ia, self.arrived.append, self.log.append, lambda: self.time)

    def enable(self, **k):
        self.e.do_change({"on": True, **k})

    def passes(self, minutes_count):
        self.time += minutes_count * 60

    def ipva(self, mid="m1", **k):
        self.passes(1)
        self.account.arrives(mid, self.time, **{"subject": "IPVA 2027", "pure": TEXT, **k})
        self.passes(1)

    def read_set(self):
        return [p for p in self.account.requests if "after:" not in p]


class TheReading(Base):
    def test_desligado_nao_pede_nada(self):
        self.ipva()
        self.assertEqual(self.e.check(), 0)
        self.e.iteration()
        self.assertEqual(self.account.requests, [])

    def test_o_que_chega_depois_de_ligar(self):
        self.ipva("antes")
        self.enable()
        self.ipva("m1")
        self.ipva("m2", subject="Aviso", pure="Sem valor nenhum.")
        self.assertEqual(self.e.check(), 2)
        self.assertEqual([i["id"] for i in self.arrived], ["m1", "m2"])  # do mais velho para o mais novo
        self.assertEqual([i["id"] for i in self.e.items()], ["m2", "m1"])
        it = self.e.item("m1")
        self.assertEqual((it["tipo"], it["titulo"], it["valor"], it["vencimento"], it["de"], it["dia"]),
                         ("conta", "IPVA do carro", 830, "2027-01-15", "Órgão Exemplo (exemplo.gov.br)", "2026-12-25"))
        self.assertEqual(E.message(it), "**IPVA do carro**\nÓrgão Exemplo (exemplo.gov.br), 25/12/2026\nO IPVA de 2027 está pronto para pagar.\n"
                                         "R$ 830,00, vence em 15/01/2027\nConfira no site ou no aplicativo do órgão.")
        self.assertEqual(E.notice(it), ("IPVA do carro", "De Órgão Exemplo (exemplo.gov.br). R$ 830,00, vence em 15/01/2027."))

    def test_cada_um_e_lido_uma_vez(self):
        self.enable()
        self.ipva()
        self.e.check()
        self.passes(60)
        self.new_item().check()  # também depois de o app reiniciar
        self.assertEqual(self.read_set(), ["m1"])
        self.assertEqual((len(self.arrived), len(self.ai_has_read)), (1, 1))

    def test_a_hora_marcada(self):
        self.enable()
        self.assertTrue(self.e.immediately())
        self.e.iteration()
        self.assertFalse(self.e.immediately())
        self.passes(59)
        self.assertFalse(self.e.immediately())
        self.passes(1)
        self.assertTrue(self.e.immediately())
        self.e.iteration()
        self.time -= 7200  # o relógio do computador voltou
        self.assertTrue(self.e.immediately())

    def test_muitos_de_uma_vez(self):
        self.enable()
        for n in range(130):
            self.ipva(f"m{n:03}")
        self.assertEqual(self.e.check(), E.PER_TIME)
        self.assertTrue(self.e.immediately())  # o resto não espera uma hora
        while self.e.immediately():
            self.passes(1)
            self.e.iteration()
        self.assertEqual([i["id"] for i in self.arrived], [f"m{n:03}" for n in range(130)])
        self.assertEqual(len(self.read_set()), 130)

    def test_a_rede_cai_no_meio(self):
        self.enable()
        for n in range(3):
            self.ipva(f"m{n}")
        self.account.falls["m1"] = GoogleError("Não consegui falar com o Google agora.", after=True)
        with self.assertRaises(GoogleError):
            self.e.check()
        self.assertEqual([i["id"] for i in self.arrived], ["m0"])
        self.assertEqual(self.e.public_item()["erro"]["texto"], "Não consegui falar com o Google agora.")
        self.assertFalse(self.e.immediately())
        for minutes_count in E.WAITS[:2]:  # cada vez espera mais
            self.passes(minutes_count - 1)
            self.assertFalse(self.e.immediately())
            self.passes(1)
            self.assertTrue(self.e.immediately())
            self.e.iteration()
        self.account.falls.clear()
        self.passes(60)
        self.e.iteration()
        self.assertEqual([i["id"] for i in self.arrived], ["m0", "m1", "m2"])
        self.assertIsNone(self.e.public_item()["erro"])

    def test_uma_recusa_espera_a_proxima_volta(self):
        self.enable()
        self.ipva()
        self.account.falls["m1"] = GoogleError("Falta ativar a API do Gmail.", link=("Ativar a API", "https://exemplo.com"), code=403)
        self.e.iteration()
        self.assertEqual(self.e.public_item()["erro"]["link"], ["Ativar a API", "https://exemplo.com"])
        self.assertFalse(self.e.immediately())
        self.passes(60)
        self.assertTrue(self.e.immediately())

    def test_sem_a_permissao_do_gmail(self):
        self.account.can = False
        self.enable()
        self.assertFalse(self.e.immediately())
        with self.assertRaisesRegex(GoogleError, "Falta permitir o Gmail"):
            self.e.check()
        self.assertEqual((self.account.requests, self.e.public_item()["permitido"], self.e.public_item()["erro"]["login"]), ([], False, True))

    def test_apagado_entre_a_procura_e_a_leitura(self):
        self.enable()
        self.ipva()
        self.account.falls["m1"] = GoogleError("O Google recusou (404).", code=404)
        self.assertEqual(self.e.check(), 0)
        self.e.check()
        self.assertEqual(self.read_set(), ["m1"])

    def test_o_que_a_propria_pessoa_mandou_fica_de_fora(self):
        self.enable()
        self.ipva(tags=("SENT",))
        self.assertEqual((self.e.check(), self.arrived), (0, []))

    def test_so_um_le_de_cada_vez(self):
        self.enable()
        self.ipva()
        with self.e.is_reading:
            self.assertEqual(self.e.check(), 0)
            self.assertTrue(self.e.public_item()["lendo"])
        self.assertEqual(self.e.check(), 1)

    def test_a_leitura_que_acaba_no_meio_ainda_aparece(self):
        """A tela só pergunta de novo enquanto está lendo: sem isso, o e-mail achado só aparecia ao reabrir."""
        self.enable()
        state = self.e.state

        def ends_now():
            d = state()
            if self.e.is_reading.locked():
                self.e.is_reading.release()
            return d
        self.e.is_reading.acquire()
        with mock.patch.object(self.e, "state", ends_now):
            self.assertTrue(self.e.public_item()["lendo"], "o que foi lido é o de antes")
        self.assertFalse(self.e.public_item()["lendo"])

    def test_a_tela_le_enquanto_o_app_grava(self):
        """O Windows nega a troca de um arquivo que outra parte do app está lendo: a leitura e a gravação esperam uma a outra."""
        self.enable()
        end, errors = threading.Event(), []

        def screen():
            while not end.is_set():
                self.e.public_item()
        readers = [threading.Thread(target=screen) for _ in range(3)]
        for t in readers:
            t.start()
        try:
            for _ in range(40):
                self.passes(1)
                try:
                    self.e.check()
                except OSError as e:
                    errors.append(type(e).__name__)
        finally:
            end.set()
            for t in readers:
                t.join(10)
        self.assertEqual(errors, [])

    def test_a_resposta_estranha_do_gmail(self):
        self.enable()
        self.account.ask_for = lambda *a: {"messages": "nada", "nextPageToken": ""}
        self.assertEqual(self.e.check(), 0)


class WhoCounts(Base):
    def test_o_que_nao_passou_vira_uma_linha_por_dia(self):
        fake = {"air": PASSED.replace("dmarc=pass", "dmarc=fail"), "subject": "Multa: pague já"}
        self.enable()
        self.ipva("f1", **fake)
        self.ipva("f2", **fake)
        self.e.check()
        self.assertEqual([E.message(i) for i in self.arrived],
                         ["Um e-mail que se diz do governo não passou na conferência do Gmail. Não abra os links desse e-mail."])
        self.assertIsNone(E.notice(self.arrived[0]))
        self.assertEqual((self.e.items(), self.ai_has_read), ([], []))
        with open(self.file, encoding="utf-8") as f:
            self.assertNotIn("Multa", f.read())
        self.passes(1440)
        self.ipva("f3", **fake)
        self.e.check()
        self.assertEqual(len(self.arrived), 2)

    def test_o_falso_de_um_remetente_da_pessoa(self):
        self.enable(remetente="pedagio.example.com")
        self.ipva(src="Pedágio <avisos@pedagio.example.com>", air="mx.google.com; dmarc=fail header.from=pedagio.example.com")
        self.e.check()
        self.assertEqual(E.message(self.arrived[0]), "Um e-mail que diz ser de pedagio.example.com não passou na conferência do Gmail. Não abra os links desse e-mail.")

    def test_um_remetente_novo_vale_dali_em_diante(self):
        of_toll = {"src": "Pedágio <avisos@pedagio.example.com>", "air": "mx.google.com; dmarc=pass header.from=pedagio.example.com"}
        self.enable()
        self.ipva("velho", **of_toll)
        self.e.do_change({"remetente": "pedagio.example.com"})
        self.ipva("novo", **of_toll)
        self.e.check()
        self.assertEqual([i["id"] for i in self.arrived], ["novo"])
        self.assertEqual(self.e.public_item()["outros"], ["pedagio.example.com"])
        self.e.do_change({"remetente": "pedagio.example.com", "marca": False})
        self.ipva("depois", **of_toll)
        self.assertEqual(self.e.check(), 0)

    def test_ligar_de_novo_nao_traz_o_do_meio(self):
        self.enable()
        self.e.check()
        self.e.do_change({"on": False})
        self.ipva("no meio")
        self.enable()
        self.ipva("depois")
        self.e.check()
        self.assertEqual([i["id"] for i in self.arrived], ["depois"])

    def test_o_backup_de_quando_estava_ligado(self):
        """Ligar por um backup não passa pela chave: também vale dali em diante, sem trazer os do tempo desligado."""
        self.enable()
        self.e.check()
        self.e.do_change({"on": False})
        self.ipva("no meio")
        self.choices["on"] = True
        self.passes(60)
        self.e.iteration()
        self.ipva("depois")
        self.passes(60)
        self.e.iteration()
        self.assertEqual([i["id"] for i in self.arrived], ["depois"])

    def test_outra_conta_do_google_recomeca(self):
        self.enable()
        self.ipva("da ana")
        self.e.check()
        self.account.owner = "beto"
        self.ipva("de antes")
        self.assertEqual(self.e.items(), [])
        self.e.check()
        self.ipva("de agora")
        self.passes(60)
        self.e.check()
        self.assertEqual([i["id"] for i in self.arrived], ["da ana", "de agora"])

    def test_ligar_antes_de_entrar(self):
        self.account.owner, self.account.can = "", False
        self.enable()
        self.ipva()
        self.account.owner, self.account.can = "ana", True
        self.assertEqual(self.e.check(), 1)


class AIa(Base):
    def test_sem_a_ia_vai_o_assunto(self):
        for says in (None, "não entendi", {}, {"titulo": "", "resumo": ""}):
            with self.subTest(diz=says):
                self.setUp()
                self.ai_says = says
                self.enable()
                self.ipva()
                self.assertEqual(self.e.check(), 1)
                self.assertEqual(E.message(self.arrived[0]), "**IPVA 2027**\nÓrgão Exemplo (exemplo.gov.br), 25/12/2026\nConfira no site ou no aplicativo do órgão.")
                self.assertEqual(E.notice(self.arrived[0]), ("IPVA 2027", "De Órgão Exemplo (exemplo.gov.br)."))
                self.assertNotIn(SECRET, " ".join(self.log))

    def test_a_ia_fora_do_ar_tenta_de_novo(self):
        """Sem a resposta dela, o valor e a data se perderiam: o e-mail espera, e só depois de três vezes vai com o assunto."""
        self.ai_says = RuntimeError(SECRET)
        self.enable()
        self.ipva()
        self.ipva("m2", subject="Outro")
        for minutes_count in E.WAITS[:E.NO_AI_AFTER]:
            with self.assertRaisesRegex(GoogleError, "A IA não respondeu agora. O CorrerIA tenta de novo sozinho."):
                self.e.check()
            self.assertEqual((self.arrived, self.e.public_item()["erro"]["texto"]), ([], "A IA não respondeu agora. O CorrerIA tenta de novo sozinho."))
            self.assertFalse(self.e.immediately())
            self.passes(minutes_count)
        self.e.iteration()
        self.assertEqual([(i["id"], i["titulo"], i["valor"]) for i in self.arrived], [("m1", "IPVA 2027", None), ("m2", "Outro", None)])
        self.assertIsNone(self.e.public_item()["erro"])
        # a que falhou no Conferir agora, no meio da hora, também volta antes da hora marcada; voltou: o resumo inteiro
        self.passes(20)
        self.assertFalse(self.e.immediately())
        self.ipva("m3")
        with self.assertRaises(GoogleError):
            self.e.check()
        self.ai_says = IPVA
        self.passes(E.WAITS[0])
        self.e.iteration()
        self.assertEqual((self.arrived[-1]["id"], self.arrived[-1]["valor"]), ("m3", 830.0))
        self.assertNotIn(SECRET, " ".join(self.log))

    def test_o_email_que_a_ia_nao_le_nao_segura_os_outros(self):
        self.enable()
        self.ipva("m1", subject="RUIM")
        self.ipva("m2")
        read_set = []
        self.e.ia = lambda request: read_set.append(1) or (IPVA if "RUIM" not in request else 1 / 0)
        self.e.iteration()
        self.assertEqual(([i["id"] for i in self.arrived], self.e.public_item()["erro"]["texto"]), (["m2"], "A IA não respondeu agora. O CorrerIA tenta de novo sozinho."))
        for minutes_count in E.WAITS[:E.NO_AI_AFTER]:
            self.passes(minutes_count)
            self.e.iteration()
        self.assertEqual([(i["id"], i["valor"]) for i in self.arrived], [("m2", 830.0), ("m1", None)])
        # ela fora do ar: dois seguidos, e a volta para
        read_set.clear()
        for m in ("m4", "m5", "m6"):
            self.ipva(m, subject="RUIM")
        self.passes(60)
        self.e.iteration()
        self.assertEqual((len(read_set), len(self.arrived)), (2, 2))

    def test_o_corpo_que_nao_abre_vai_com_o_assunto(self):
        self.enable()
        self.ipva()
        self.ai_says = {}
        with mock.patch.object(gov_rules, "text", side_effect=ValueError(SECRET)):
            self.assertEqual(self.e.check(), 1)
        self.assertEqual((self.arrived[0]["titulo"], self.log), ("IPVA 2027", ["E-mails do governo: o texto de um e-mail não abriu (ValueError)"]))

    def test_uma_recusa_depois_de_uma_falha_espera_a_proxima_volta(self):
        """Sem isso, cada minuto seria uma pergunta ao Google, que já disse não."""
        self.enable()
        self.ipva()
        self.account.falls["m1"] = GoogleError("Fora do ar.", after=True)
        self.e.iteration()
        self.account.falls["m1"] = GoogleError("O login do Google venceu.", login=True)
        self.passes(E.WAITS[0])
        self.e.iteration()
        self.assertEqual(self.e.public_item()["erro"]["texto"], "O login do Google venceu.")
        self.passes(59)
        self.assertFalse(self.e.immediately())
        self.passes(1)
        self.assertTrue(self.e.immediately())

    def test_um_email_malfeito_nao_segura_os_outros(self):
        self.enable()
        self.ipva("m1")
        self.ipva("m2", subject="Estragado")
        self.ipva("m3")
        for_real = gov_rules.subject

        def subject(m):
            if m["id"] == "m2":
                raise RecursionError(SECRET)
            return for_real(m)
        with mock.patch.object(gov_rules, "subject", subject):
            self.assertEqual(self.e.check(), 2)
        self.assertEqual([i["id"] for i in self.arrived], ["m1", "m3"])
        self.assertEqual(self.log, ["E-mails do governo: um e-mail não abriu (RecursionError)"])
        self.passes(60)
        self.assertEqual((self.e.check(), self.read_set()), (0, ["m1", "m2", "m3"]), "cada um uma vez")

    def test_de_quem(self):
        """O nome, cada um escreve o que quer: o domínio, que o Gmail conferiu, vai sempre junto."""
        for name, address, correct in (("Detran", "x@detran.exemplo.gov.br", "Detran (detran.exemplo.gov.br)"), ("", "x@exemplo.gov.br", "x@exemplo.gov.br"),
                                      ("Receita Federal", "x@loja.com", "Receita Federal (loja.com)")):
            self.assertEqual(E.whose(name, address), correct)

    def test_o_corpo_nunca_fica_guardado(self):
        self.enable()
        self.ipva()
        self.e.check()
        with open(self.file, encoding="utf-8") as f:
            kept = f.read()
        for t in (kept, json.dumps(self.e.public_item()), " ".join(self.log), json.dumps(self.arrived)):
            self.assertNotIn(SECRET, t)
            self.assertNotIn("golpe.com", t)
        self.assertIn(SECRET, self.ai_has_read[0])
        self.assertNotIn("golpe.com", self.ai_has_read[0])

    def test_os_sinais_de_fora_nao_viram_link_nem_titulo(self):
        self.ai_says = {**IPVA, "titulo": "# [IPVA](/api/apagar) *já*", "resumo": "![x](/api/x) <b>Pague</b> `hoje`"}
        self.enable()
        self.ipva(src='"[Clique](/api/x)" <avisos@exemplo.gov.br>')
        self.e.check()
        t = E.message(self.arrived[0]).replace("**", "")
        for signal in "[]<>*`#":
            self.assertNotIn(signal, t)

    def test_o_prazo(self):
        self.ai_says = {"tipo": "prazo", "titulo": "Recadastramento", "resumo": "Faça o recadastramento.", "valor": 0, "vencimento": "2027-01-15"}
        self.enable()
        self.ipva()
        self.e.check()
        self.assertEqual(E.notice(self.arrived[0]), ("Recadastramento", "De Órgão Exemplo (exemplo.gov.br). Até 15/01/2027."))
        self.assertIn("\nAté 15/01/2027\n", E.message(self.arrived[0]))

    def test_sem_valor_nem_data_o_aviso_leva_o_resumo(self):
        self.ai_says = {"tipo": "aviso", "titulo": "Vacina", "resumo": "O posto abre no sábado.", "valor": 0, "vencimento": ""}
        self.enable()
        self.ipva(subject="", pure="")
        self.e.check()
        self.assertEqual(E.notice(self.arrived[0]), ("Vacina", "De Órgão Exemplo (exemplo.gov.br). O posto abre no sábado."))
        self.ai_says = None
        self.ipva("m2", subject="", pure="")
        self.e.check()
        self.assertEqual(self.arrived[1]["titulo"], "Sem assunto")


class TheNotice(Base):
    def test_o_que_nao_saiu_vai_na_volta_seguinte(self):
        self.enable()
        self.ipva()
        was_done, self.e.arrived = self.e.arrived, lambda it: 1 / 0
        self.assertEqual(self.e.check(), 1)
        self.e.arrived = was_done
        self.passes(60)
        self.e.check()
        self.passes(60)
        self.e.check()
        self.assertEqual([i["id"] for i in self.arrived], ["m1"])
        self.assertIn("ZeroDivisionError", self.log[0])

    def test_o_que_nao_saiu_nao_espera_a_proxima_procura(self):
        self.enable(minutos=10080)
        self.ipva()
        did_try, fell = [], [True]

        def arrived(it):
            did_try.append((round((self.time - NOW) / 60), list(it.get("foram") or [])))
            it.setdefault("foram", []).append("person.ana")
            if fell[0]:
                raise OSError("o Home Assistant reiniciando")
        self.e.arrived = arrived
        self.e.iteration()
        for _ in range(12):  # doze minutos: uma vez só, aos dez, e quem já recebeu está guardado
            self.passes(1)
            self.e.iteration()
        self.assertEqual(did_try, [(2, []), (12, ["person.ana"])])
        fell[0] = False
        self.passes(10)
        self.e.iteration()
        self.passes(10)
        self.e.iteration()
        self.assertEqual((len(did_try), self.read_set(), self.e.state()["itens"][0]["avisado"]), (3, ["m1"], True))

    def test_o_aviso_que_nunca_sai_para_de_tentar(self):
        self.enable(minutos=10080)
        self.ipva()
        times = []
        self.e.arrived = lambda it: times.append(1) or 1 / 0
        for _ in range(300):
            self.e.iteration()
            self.passes(1)
        self.assertEqual(len(times), 13)  # duas horas, de 10 em 10 minutos
        self.e.do_change({"on": False})
        self.passes(10080)
        self.e.iteration()
        self.assertEqual(len(times), 13)

    def test_desligar_no_meio_nao_le_mais_nada(self):
        self.enable()
        for mid in ("m0", "m1", "m2"):
            self.ipva(mid)
        self.e.ia = lambda request: self.e.do_change({"on": False}) and None
        self.assertEqual(self.e.check(), 0)
        self.assertEqual((self.read_set(), self.arrived, self.e.state()["itens"]), (["m0"], [], []))

    def test_quantos_chegaram_na_ultima_procura(self):
        self.enable()
        self.assertEqual(self.e.public_item()["novos"], 0)
        with mock.patch.object(E, "PER_TIME", 2):
            for n in range(5):
                self.ipva(f"m{n}")
            for awaited in (2, 4, 5):  # os que não couberam numa volta vão na seguinte, e a conta é uma só
                self.e.iteration()
                self.assertEqual(self.e.public_item()["novos"], awaited)
                self.passes(1)
        self.passes(60)
        self.e.iteration()
        self.assertEqual(self.e.public_item()["novos"], 0)

    def test_dispensar_e_desfazer(self):
        self.enable()
        self.ipva()
        self.e.check()
        self.e.dismiss("m1")
        self.assertEqual(self.e.public_item()["itens"], [])
        self.e.dismiss("m1", False)
        self.assertEqual(len(self.e.public_item()["itens"]), 1)
        with self.assertRaisesRegex(ValueError, "não está mais guardado"):
            self.e.dismiss("outro")

    def test_o_que_nao_passou_na_tela_sem_a_conversa(self):
        """Com a IA desligada, o cartão dos Gráficos é o único lugar do alerta: sem o assunto, sem botão, e também se dispensa."""
        self.enable()
        self.ipva(air=PASSED.replace("dmarc=pass", "dmarc=fail"), subject="Multa vencida: pague hoje")
        self.e.check()
        self.assertEqual(self.e.public_item()["itens"], [])
        (x,) = self.e.public_item(fakes=True)["itens"]
        self.assertEqual((x["tipo"], x["titulo"], x["resumo"], x["de"], x["valor"], x["feito"]),
                         ("falso", "E-mail suspeito", "Um e-mail que se diz do governo não passou na conferência do Gmail. Não abra os links desse e-mail.", "", None, []))
        self.e.dismiss("m1")
        self.assertEqual(self.e.public_item(fakes=True)["itens"], [])
        with self.assertRaisesRegex(ValueError, "não está mais guardado"):
            self.e.request("m1", "contas")

    def test_por_nas_contas_e_tirar(self):
        self.enable()
        self.ipva()
        self.e.check()
        self.assertEqual(self.e.request("m1", "contas"), ("gerencia", "lancar", {
            "tipo": "despesa", "descricao": "IPVA do carro", "valor": 830, "pago": False, "data": "2027-01-15", "obs": "Do e-mail de Órgão Exemplo (exemplo.gov.br), 25/12/2026."}))
        self.assertTrue(self.e.did("m1", "contas", "Lançado: IPVA do carro, R$ 830,00. id: l-123.\nAtenção: já havia um lançamento igual."))
        self.assertEqual(self.e.public_item()["itens"][0]["feito"], ["contas"])
        self.assertEqual(self.e.request("m1", "contas"), ("gerencia", "apagar_lancamento", {"id": "l-123"}))  # o mesmo e-mail não vira duas contas
        self.assertFalse(self.e.did("m1", "contas"))
        self.assertEqual(self.e.request("m1", "contas")[1], "lancar")

    def test_o_id_do_que_foi_posto(self):
        self.enable()
        self.ipva()
        self.e.check()
        # o título vem do e-mail: um «id: …» nele não vale
        self.e.did("m1", "contas", "Lançado: Multa id: l-alheio, pague · R$ 830,00 · 15/01/2027 · a pagar. id: l-certo\nAtenção: já havia um igual (id l-1).")
        self.assertEqual(self.e.request("m1", "contas")[2], {"id": "l-certo"})
        # o calendário que não dá um código ao evento usa o nome dele, com espaços
        self.e.did("m1", "calendario", "Criado: 15/01/2027, dia todo: IPVA do carro. id: calendar.casa|IPVA do carro|2027-01-15")
        self.assertEqual(self.e.request("m1", "calendario")[2], {"id": "calendar.casa|IPVA do carro|2027-01-15"})

    def test_posto_sem_o_id_nao_vira_dois(self):
        self.enable()
        self.ipva()
        self.e.check()
        for where, response, sentence in (("contas", "Lançado.", "Já está nas contas. Para tirar, apague o lançamento no GerencIA."),
                                      ("calendario", "Criado: IPVA. O id aparece em cronologia_agenda.", "Já está no calendário. Para tirar, apague o compromisso no CronologIA.")):
            self.assertFalse(self.e.did("m1", where, response))
            with self.assertRaises(ValueError) as err:
                self.e.request("m1", where)
            self.assertEqual(str(err.exception), sentence)
        self.assertEqual(self.e.public_item()["itens"][0]["feito"], ["calendario", "contas"])

    def test_por_no_calendario_e_tirar(self):
        self.enable()
        self.ipva()
        self.e.check()
        app, tool, args = self.e.request("m1", "calendario")
        self.assertEqual((app, tool, args["titulo"], args["data"]), ("cronologia", "criar_compromisso", "IPVA do carro", "2027-01-15"))
        self.assertEqual(args["notas"], "O IPVA de 2027 está pronto para pagar.\nDo e-mail de Órgão Exemplo (exemplo.gov.br), 25/12/2026.")
        self.e.did("m1", "calendario", "Criado: 15/01/2027, IPVA do carro. id: casa/abc-1@x")
        self.assertEqual(self.e.request("m1", "calendario"), ("cronologia", "apagar_compromisso", {"id": "casa/abc-1@x"}))

    def test_sem_valor_ou_sem_data_nao_ha_o_que_por(self):
        self.ai_says = None
        self.enable()
        self.ipva()
        self.e.check()
        for where, sentence in (("contas", "não tem um valor"), ("calendario", "não tem uma data"), ("lixo", "Escolha")):
            with self.assertRaisesRegex(ValueError, sentence):
                self.e.request("m1", where)

    def test_a_conta_sem_vencimento_vai_para_hoje(self):
        self.ai_says = {**IPVA, "vencimento": ""}
        self.enable()
        self.ipva()
        self.e.check()
        self.assertEqual(self.e.request("m1", "contas")[2]["data"], "2026-12-25")

    def test_trinta_dias(self):
        self.enable()
        self.ipva()
        self.e.check()
        self.passes(31 * 1440)
        self.assertEqual(self.e.items(), [])
        self.passes(2 * 1440)
        self.e.check()
        self.assertEqual((self.e.state()["itens"], self.e.state()["vistos"]), ([], {}))
        self.assertEqual(self.read_set(), ["m1"])


class TheChoices(Base):
    def test_de_inicio(self):
        p = self.e.public_item()
        self.assertEqual((p["on"], p["gov"], p["outros"], p["minutos"], p["recebe"], p["ultima"], p["erro"], p["itens"]), (False, True, [], 60, [], "", None, []))

    def test_o_que_a_pessoa_muda(self):
        self.enable(minutos=180, recebe=["person.ana", "", 3])
        self.e.do_change({"remetente": "@Exemplo.com.br"})
        self.e.do_change({"remetente": "exemplo.com.br"})
        self.assertEqual(self.choices, {"on": True, "remetentes": ["gov.br", "exemplo.com.br"], "minutos": 180, "recebe": ["person.ana"], "agenda_on": False, "agenda": [], "entregas_on": False, "entregas": [], "entregas_hora": "08:00"})
        for bad, sentence in (({"remetente": "gmail.com"}, "endereço inteiro"), ({"minutos": 5}, "15 minutos a 7 dias"), ({"minutos": "60"}, "15 minutos"),
                            ({"minutos": True}, "15 minutos")):
            with self.assertRaisesRegex(ValueError, sentence):
                self.e.do_change(bad)
        for n in range(10):
            self.e.do_change({"remetente": f"a{n}@exemplo.com"})
        with self.assertRaisesRegex(ValueError, "até 12"):
            self.e.do_change({"remetente": "mais@exemplo.com"})
        self.e.do_change({"recebe": "ana"})
        self.assertEqual(self.choices["recebe"], [])

    def test_sem_ninguem_marcado_nao_procura(self):
        self.enable()
        self.e.do_change({"remetente": "gov.br", "marca": False})
        self.assertEqual((self.e.public_item()["gov"], self.e.immediately(), self.e.check(), self.account.requests), (False, False, 0, []))

    def test_arquivos_estragados(self):
        self.choices.update(on="sim", remetentes=["com.br", 3, "gov.br", "gov.br"], minutos="x", recebe="ana")
        self.assertEqual(self.e.choices(), {"on": False, "remetentes": ["gov.br"], "minutos": 60, "recebe": [], "agenda_on": False, "agenda": [], "entregas_on": False, "entregas": [], "entregas_hora": "08:00"})
        for t in ("", "[]", '{"conta": "ana", "desde": [], "itens": [1, {"id": "x"}], "vistos": 3, "falhas": "x", "ultima": null}'):
            with open(self.file, "w", encoding="utf-8") as f:
                f.write(t)
            self.assertEqual((self.e.state()["itens"], self.e.state()["desde"], self.e.public_item()["ultima"]), ([], {}, ""))
        self.e.forget()
        self.e.forget()
        self.assertFalse(os.path.exists(self.file))

    def test_os_numeros(self):
        self.assertEqual((E.brl(1234.5), E.br_day("2027-01-15"), E.detail({"valor": 10})), ("R$ 1.234,50", "15/01/2027", "R$ 10,00"))
        self.assertEqual(gov_rules.of_which("a@b.gov.br", ["gov.br", "a@b.gov.br", "c.gov.br"]), ["gov.br", "a@b.gov.br"])


if __name__ == "__main__":
    unittest.main()
