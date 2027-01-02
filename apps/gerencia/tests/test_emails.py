"""Faturas por e-mail (emails.py e a parte do server.py): o evento imap_content do Home Assistant, o PDF anexado
(imap.fetch_part), as senhas dos PDFs, a leitura pela IA (simulada) e o que a tela vê. Faturas e remetentes inventados
(Banco Azul, Banco Verde, ana@exemplo.com)."""
import base64
import io
import json
import os
import shutil
import threading
import time
import unittest
import zipfile
import unittest.mock as mock

from tests.base import import_server, Server
from tests.fakes import FakeWS
S = import_server()
from integrations import emails as E  # noqa: E402  (o import_server põe app no caminho)
from shared import voice_input, ws_ha  # noqa: E402

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "locked_pdf")


def file(name):
    with open(os.path.join(FIX, name), "rb") as f:
        return f.read()


def event(uid="101", src="Banco Azul <fatura@bancoazul.com.br>", subject="Sua fatura de novembro", file="fatura-nov.pdf", pdf=True, entry="imap-ana"):
    parts = {"0": {"content_type": "text/plain"}}
    if pdf:
        parts["1"] = {"content_type": "application/pdf", "filename": file, "content_transfer_encoding": "base64"}
    return {"entry_id": entry, "uid": uid, "sender": src, "subject": subject, "date": "2026-11-07T08:30:00-03:00", "initial": True,
            "server": "imap.gmail.com", "username": "ana@exemplo.com", "search": "UnSeen UnDeleted", "folder": "INBOX", "parts": parts}


def response_fetch_part(pdf, cte="base64"):
    data = base64.encodebytes(pdf).decode() if cte == "base64" else pdf.decode("latin-1")
    return {"changed_states": [], "service_response": {"part_data": data, "content_type": "application/pdf", "content_transfer_encoding": cte,
                                                       "filename": "fatura-nov.pdf", "part": "1", "uid": "101"}}


def wait(cond, s=10):
    end = time.time() + s
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


# ---------------------------------------------------------------------------------------------------------------
class TestModule(unittest.TestCase):
    def test_anexo_pdf(self):
        self.assertEqual(E.pdf_attachment(event()["parts"]), ("1", "fatura-nov.pdf"))
        self.assertEqual(E.pdf_attachment({"0,1": {"content_type": "application/octet-stream", "filename": "Fatura.PDF"}}), ("0,1", "Fatura.PDF"),
                         "pelo nome, mesmo sem o tipo certo (e dentro de outra parte)")
        self.assertEqual(E.pdf_attachment({"1": {"content_type": "application/pdf"}}), ("1", "fatura.pdf"), "sem nome")
        self.assertEqual(E.pdf_attachment(event(pdf=False)["parts"]), (None, None))
        self.assertEqual(E.pdf_attachment({"1": "x", "2": {"content_type": "image/png", "filename": "logo.png"}}), (None, None))
        self.assertEqual(E.pdf_attachment(None), (None, None))

    def test_decodificar(self):
        pdf = file("fatura-azul.pdf")
        self.assertEqual(E.decode(base64.encodebytes(pdf).decode(), "base64"), pdf, "com as quebras de linha do e-mail")
        self.assertEqual(E.decode("%PDF-1.4 =C3=A9", "quoted-printable"), "%PDF-1.4 é".encode())
        self.assertEqual(E.decode("%PDF-1.4 abc", "7bit"), b"%PDF-1.4 abc")
        self.assertEqual(E.decode("%PDF", None), b"%PDF")
        with self.assertRaisesRegex(ValueError, "O anexo do e-mail veio estragado."):
            E.decode("isto não é base64!!", "base64")

    def test_remetente(self):
        self.assertEqual(E.address("Banco Azul <Fatura@BancoAzul.com.br>"), "fatura@bancoazul.com.br")
        self.assertEqual(E.address("fatura@bancoazul.com.br"), "fatura@bancoazul.com.br")
        self.assertEqual(E.sender_name('"Banco Azul" <fatura@bancoazul.com.br>'), "Banco Azul")
        self.assertEqual(E.sender_name("fatura@bancoazul.com.br"), "fatura@bancoazul.com.br")
        self.assertEqual(E.clean_sender(" @BancoAzul.com.br "), "bancoazul.com.br")
        self.assertEqual(E.clean_sender("Banco Azul <fatura@bancoazul.com.br>"), "fatura@bancoazul.com.br")
        self.assertEqual(len(E.clean_sender("a" * 200)), 80)

    def test_e_fatura(self):
        src = "Banco Azul <fatura@bancoazul.com.br>"
        self.assertTrue(E.is_statement(src, "Qualquer", "x.pdf", ["bancoazul.com.br"]))
        self.assertTrue(E.is_statement(src, "Qualquer", "x.pdf", ["fatura@bancoazul.com.br"]))
        self.assertTrue(E.is_statement("x <a@mail.bancoazul.com.br>", "", "", ["bancoazul.com.br"]), "subdomínio")
        self.assertFalse(E.is_statement("x <a@outrobancoazul.com.br>", "Fatura", "", ["bancoazul.com.br"]), "só o domínio inteiro")
        self.assertFalse(E.is_statement("Banco Verde <fatura@bancoverde.com.br>", "Fatura", "fatura.pdf", ["bancoazul.com.br"]),
                         "com remetentes, só eles (nem o assunto vale)")
        self.assertTrue(E.is_statement("Banco Verde <x@bancoverde.com.br>", "Sua FATURA chegou", "doc.pdf", []))
        self.assertTrue(E.is_statement("x@y.com", "Documento", "Fatura-Novembro.pdf", None), "pelo nome do PDF")
        self.assertFalse(E.is_statement("x@y.com", "Promoção imperdível", "folheto.pdf", ["  "]), "remetente em branco não conta")
        self.assertTrue(E.is_statement("Imobiliária Sol <boletos@imobsol.com.br>", "Boleto de aluguel - novembro", "doc.pdf", []), "boleto também vale")
        self.assertTrue(E.is_statement("x@condominio.com.br", "Cobrança", "Boleto_Condominio.pdf", []))

    def test_recibos_e_assinaturas_tambem_contam(self):
        for subject in ("Home Assistant Cloud subscription receipt", "Recibo de pagamento", "Your invoice #123", "Cobrança de novembro",
                        "Nota fiscal eletrônica", "Renovação da sua assinatura", "Mensalidade de dezembro", "Your renewal"):
            with self.subTest(assunto=subject):
                self.assertTrue(E.is_statement("Nuvem <suporte@nuvem.exemplo>", subject, "doc.pdf", []))
        self.assertFalse(E.is_statement("Aérea <noreply@checkin.aerea.exemplo>", "Seu cartão de embarque está pronto!", "embarque.pdf", []))

    def test_regras_por_remetente(self):
        rule_list = [{"de": "nuvem.exemplo", "acao": "fixo", "fixo": "r1"}, {"de": "promo@nuvem.exemplo", "acao": "nunca"}, {"de": "lojalua.exemplo", "acao": "nunca"}]
        self.assertEqual(E.rule_def("Nuvem <suporte@nuvem.exemplo>", rule_list)["acao"], "fixo")
        self.assertEqual(E.rule_def("promo@nuvem.exemplo", rule_list)["acao"], "nunca", "o endereço inteiro vale sobre o domínio")
        self.assertIsNone(E.rule_def("x@outranuvem.exemplo", rule_list))
        self.assertTrue(E.is_statement("suporte@nuvem.exemplo", "Olá", "doc.pdf", ["bancoazul.com.br"], rule_list), "um fixo é lido sempre, mesmo fora do De quem")
        self.assertFalse(E.is_statement("Loja Lua <boleto@lojalua.exemplo>", "Seu boleto", "boleto.pdf", [], rule_list), "nunca, mesmo com boleto")

    def test_chave(self):
        self.assertEqual(E.key(event()), "imap-ana|101|Sua fatura de novembro")

    def test_chave_pelo_conteudo(self):
        """O mesmo e-mail com outro número (o aviso e o Procurar faturas agora numeram diferente) tem a mesma chave."""
        k = E.content_key("imap-ana", "Banco Azul <Fatura@BancoAzul.com.br>", "2026-11-07T08:30:00-03:00", "Sua Fatura de Novembro", "fatura-nov.pdf")
        self.assertEqual(k, "c|imap-ana|fatura@bancoazul.com.br|2026-11-07T08:30:00|sua fatura de novembro")
        for data in ("Sat, 07 Nov 2026 08:30:00 -0300", "2026-11-07T08:30:00.123456-03:00"[:25], "Sat, 07 Nov 2026 08:30:00 -0300"[:25]):
            with self.subTest(data=data):
                self.assertEqual(E.content_key("imap-ana", "fatura@bancoazul.com.br", data, "Sua fatura de novembro"), k, "a data em outro jeito, ou cortada")
        self.assertNotEqual(E.content_key("imap-ana", "fatura@bancoazul.com.br", "2026-12-07T08:30:00", "Sua fatura de novembro"), k, "outro e-mail")
        self.assertEqual(E.content_key("imap-ana", "x@y.com", "", "Fatura", "a.pdf"), "c|imap-ana|x@y.com|a:a.pdf|fatura", "sem a data, o anexo")
        self.assertEqual(E.content_key("imap-ana", "x@y.com", "lixo", "Fatura"), "c|imap-ana|x@y.com|lixo|fatura")
        self.assertEqual(E.content_key("", "x@y.com", "2026-11-07", "Fatura"), "", "sem a conta, não há como saber")


# ---------------------------------------------------------------------------------------------------------------
class TestListening(unittest.TestCase):
    """O WebSocket do Home Assistant de mentira (WSFalso): assina o evento, recebe e para quando desliga."""

    def setUp(self):
        self.received_items, self.log = [], []
        self.is_enabled = {"on": True}

    def listening(self, url, **kw):
        e = E.Listener(url, "token-teste", self.received_items.append, lambda: self.is_enabled["on"], lambda *a: self.log.append(" ".join(map(str, a))),
                     waits=kw.pop("espera", 0.2), delay=kw.pop("atraso", 0.05), **kw)
        self.addCleanup(e.stop)
        return e

    def test_assina_o_evento_e_recebe_cada_email(self):
        def answer(cmd):
            self.assertEqual(cmd, {"id": 1, "type": "subscribe_events", "event_type": "imap_content"})
            return [{"id": 1, "type": "result", "success": True, "result": None},
                    {"id": 1, "type": "event", "event": {"event_type": "imap_content", "data": event("1")}},
                    {"id": 1, "type": "event", "event": {"event_type": "imap_content", "data": event("2")}},
                    {"id": 7, "type": "event", "event": {"data": event("x")}}]  # de outra assinatura: fica fora
        ws = FakeWS(answer)
        self.addCleanup(ws.close)
        e = self.listening(ws.url)
        e.begin()
        self.assertTrue(wait(lambda: len(self.received_items) == 2))
        self.assertTrue(e.is_connected)
        self.assertEqual(sorted(x["uid"] for x in self.received_items), ["1", "2"])
        self.is_enabled["on"] = False
        self.assertTrue(wait(lambda: not e.is_connected), "desligou: fecha a conexão")
        self.assertTrue(wait(lambda: any(op == 8 for op, _, _ in ws.received)), "com o fechamento educado")

    def test_desligada_nem_conecta_e_acordar_conecta_logo(self):
        connections = []
        self.is_enabled["on"] = False
        ws = FakeWS(lambda c: connections.append(c) or [{"id": 1, "type": "result", "success": True}])
        self.addCleanup(ws.close)
        e = self.listening(ws.url, espera=30)
        e.begin()
        time.sleep(0.3)
        self.assertEqual(connections, [])
        self.is_enabled["on"] = True
        e.wake_up()
        self.assertTrue(wait(lambda: len(connections) == 1, 3), "conecta sem esperar os 30 s")

    def test_caiu_reconecta_e_avisa_o_erro_uma_vez(self):
        times = []

        def answer(cmd):
            times.append(1)
            if len(times) < 3:
                return [("cortar",)]
            return [{"id": 1, "type": "result", "success": True}, {"id": 1, "type": "event", "event": {"data": event("9")}}]
        ws = FakeWS(answer)
        self.addCleanup(ws.close)
        e = self.listening(ws.url)
        e.begin()
        self.assertTrue(wait(lambda: self.received_items))
        self.assertEqual(len(times), 3)
        self.assertEqual(len([r for r in self.log if "sem a conexão" in r]), 1, "o mesmo erro, uma vez só no registro")

    def test_assinatura_recusada(self):
        ws = FakeWS(lambda c: [{"id": 1, "type": "result", "success": False, "error": {"message": "Sem permissão"}}])
        self.addCleanup(ws.close)
        e = self.listening(ws.url, atraso=10)
        e.begin()
        self.assertTrue(wait(lambda: e.error == "Sem permissão"))
        self.assertFalse(e.is_connected)

    def test_sem_resposta_da_assinatura(self):
        ws = FakeWS(lambda c: [])
        self.addCleanup(ws.close)
        e = self.listening(ws.url, atraso=10)
        e.begin()
        self.assertTrue(wait(lambda: e.error in ("O Home Assistant não respondeu.", "O Home Assistant fechou a conexão.")))

    def test_ping_quando_fica_calado(self):
        connections = []
        ws = FakeWS(lambda c: connections.append(c) or [{"id": 1, "type": "result", "success": True}])
        self.addCleanup(ws.close)
        e = self.listening(ws.url, espera=0.2)
        e.begin()
        self.assertTrue(wait(lambda: any(op == 1 and b'"ping"' in d for op, _, d in ws.received), 5), "manda um ping")
        self.assertTrue(wait(lambda: len(connections) >= 2, 5), "sem resposta, reconecta")

    def test_erro_ao_tratar_o_evento_vai_para_o_registro(self):
        ws = FakeWS(lambda c: [{"id": 1, "type": "result", "success": True}, {"id": 1, "type": "event", "event": {"data": event("3")}}])
        self.addCleanup(ws.close)
        e = E.Listener(ws.url, "token-teste", lambda d: 1 / 0, lambda: True, lambda *a: self.log.append(" ".join(map(str, a))), waits=0.2, delay=10)
        self.addCleanup(e.stop)
        e.begin()
        self.assertTrue(wait(lambda: any("division" in r for r in self.log)))

    def test_ligada_que_falha_conta_como_desligada(self):
        e = E.Listener("ws://127.0.0.1:9/x", "t", print, lambda: 1 / 0, print)
        self.assertFalse(e._is_on())

    def test_iniciar_duas_vezes_nao_abre_outra(self):
        self.is_enabled["on"] = False
        e = self.listening("ws://127.0.0.1:9/x", espera=5)
        e.begin()
        t = e._thread
        e.begin()
        self.assertIs(e._thread, t)


class TestWSConnection(unittest.TestCase):
    def test_ler_com_espera_devolve_none_sem_nada(self):
        ws = FakeWS(lambda c: [])
        self.addCleanup(ws.close)
        with ws_ha.WsConnection(ws.url, "token-teste", timeout=3) as c:
            c.submit({"id": 1, "type": "x"})
            t0 = time.time()
            self.assertIsNone(c.read(0.2))
            self.assertLess(time.time() - t0, 2)

    def test_token_errado(self):
        ws = FakeWS(lambda c: [], token="outro")
        self.addCleanup(ws.close)
        with self.assertRaisesRegex(voice_input.ErroVoz, "recusou o acesso"):
            ws_ha.WsConnection(ws.url, "token-teste", timeout=3)


# ---------------------------------------------------------------------------------------------------------------
class WithServer(unittest.TestCase):
    def setUp(self):
        S.DATABASE.delete("faturas")
        if os.path.exists(S.PASSWORDS_PATH):
            os.remove(S.PASSWORDS_PATH)
        shutil.rmtree(S.EMAILS_PDF, ignore_errors=True)
        S.SIMULATED_EMAIL.clear()
        self.adjust(email=True, email_de=["bancoazul.com.br"], ia=True, email_aviso=False, email_para=[])
        self.requests = []
        self.response = response_fetch_part(file("fatura-azul.pdf"))
        p = mock.patch.object(S, "ha_request", self.ha)
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(S.time, "sleep")  # a IA simulada espera 1,2 s
        p.start()
        self.addCleanup(p.stop)

    def ha(self, method, full_path, body=None, timeout=20):
        self.requests.append((method, full_path, body))
        if isinstance(self.response, Exception):
            raise self.response
        return self.response

    def adjust(self, **aj):
        with S.LOCK:
            d = S.load()
            d["ajustes"].update(aj)
            S.save(d, version=False)

    def items(self):
        return S.read_emails()["itens"]


class TestEmailArrived(WithServer):
    def test_fatura_do_remetente_e_lida_e_espera_a_conferencia(self):
        eid = S.email_arrived(event())
        self.assertEqual(self.requests, [("POST", "/services/imap/fetch_part?return_response", {"entry": "imap-ana", "uid": "101", "part": "1"})])
        it = self.items()[0]
        self.assertEqual((it["id"], it["estado"], it["erro"], it["arquivo"]), (eid, "conferir", "", "fatura-nov.pdf"))
        self.assertTrue(it["resultado"]["lancamentos"], "o que a IA leu fica guardado")
        self.assertTrue(os.path.isfile(S._email_pdf(eid)), "uma cópia do PDF")
        pub = S.public_email(it)
        self.assertEqual((pub["de"], pub["endereco"], pub["assunto"]), ("Banco Azul", "fatura@bancoazul.com.br", "Sua fatura de novembro"))
        for k in ("entry", "uid", "parte", "chave"):
            self.assertNotIn(k, pub, "a tela não vê os ids da conta e da mensagem")
        self.assertEqual(pub["resultado"], it["resultado"])

    def test_o_mesmo_email_de_novo_nao_entra_duas_vezes(self):
        S.email_arrived(event())
        self.assertIsNone(S.email_arrived(dict(event(), initial=False)), "o Home Assistant manda o último de novo quando reinicia")
        self.assertEqual(len(self.items()), 1)
        self.assertEqual(len(self.requests), 1)

    def test_o_mesmo_email_com_outro_numero_nao_entra_duas_vezes(self):
        """O aviso do Home Assistant e o Procurar faturas agora davam números diferentes ao mesmo e-mail, e ele entrava duas vezes (e o PDF de um
        deles não abria)."""
        S.email_arrived(event("9001"))
        self.assertIsNone(S.email_arrived(dict(event("40"), date="Sat, 07 Nov 2026 08:30:00 -0300")), "o mesmo, achado pelo Procurar")
        self.assertEqual((len(self.items()), len(self.requests)), (1, 1))
        self.assertIsNotNone(S.email_arrived(event("41", subject="Sua fatura de dezembro")), "outro e-mail do mesmo remetente entra")

    def test_o_que_nao_abriu_por_um_numero_tenta_pelo_outro(self):
        """Se o PDF não abriu pelo número de um jeito (o anexo vinha de outro e-mail), o mesmo e-mail com o outro número
        lê de novo no mesmo lugar, sem criar outro."""
        bad, self.response = self.response, {"service_response": {"part_data": "", "content_transfer_encoding": "base64"}}
        eid = S.email_arrived(event("9001"))
        self.assertEqual((self.items()[0]["estado"], self.items()[0]["erro"]), ("erro", "O anexo do e-mail não é um PDF."))
        self.response = bad
        self.assertEqual(S.email_arrived(event("40")), eid, "o mesmo, pelo número do Procurar")
        it = self.items()
        self.assertEqual((len(it), it[0]["estado"], it[0]["uid"]), (1, "conferir", "40"))
        self.assertIsNone(S.email_arrived(event("40")), "e não lê uma terceira vez")

    def test_os_repetidos_de_antes_viram_um(self):
        """Os que já tinham entrado duas vezes ficam um só (o que andou mais, como o que espera a conferência), e o PDF
        do outro sai. Os do WhatsApp não têm conta nem data: ficam todos."""
        base = {"entry": "imap-ana", "de": "Banco Azul <fatura@bancoazul.com.br>", "assunto": "Sua fatura de novembro", "data": "2026-11-07T08:30:00-03:00",
                "arquivo": "fatura-nov.pdf", "parte": "1", "erro": "", "recebido_em": "2026-11-07T09:00:00"}
        items = [dict(base, id="aaaaaaaaaaaa", uid="40", estado="erro", erro="O anexo do e-mail não é um PDF."),
                 dict(base, id="bbbbbbbbbbbb", uid="9001", estado="conferir"),
                 dict(base, id="cccccccccccc", uid="39", estado="erro", erro="O anexo do e-mail não é um PDF."),
                 dict(base, id="dddddddddddd", uid="12", estado="fora", assunto="Outro"),
                 {"id": "eeeeeeeeeeee", "origem": "whatsapp", "chave": "", "de": "Ana", "assunto": "foto", "estado": "conferir"},
                 {"id": "ffffffffffff", "origem": "whatsapp", "chave": "", "de": "Ana", "assunto": "foto", "estado": "conferir"}]
        os.makedirs(S.EMAILS_PDF, exist_ok=True)
        for x in items:
            with open(S._email_pdf(x["id"]), "wb") as f:
                f.write(b"%PDF-1.4")
        S._write_emails({"itens": items, "vistos": []})
        self.assertEqual([x["id"] for x in self.items()], ["bbbbbbbbbbbb", "dddddddddddd", "eeeeeeeeeeee", "ffffffffffff"])
        self.assertFalse(os.path.exists(S._email_pdf("aaaaaaaaaaaa")) or os.path.exists(S._email_pdf("cccccccccccc")), "os PDFs dos repetidos saem")
        self.assertTrue(os.path.exists(S._email_pdf("bbbbbbbbbbbb")))
        self.assertIsNone(S.email_arrived(event("38")), "e o mesmo e-mail de novo não volta")

    def test_de_outro_remetente_fica_guardado_sem_ler(self):
        S.email_arrived(event(src="Loja <ofertas@lojaexemplo.com>", subject="Fatura da loja"))
        self.assertEqual((self.items()[0]["estado"], self.requests), ("fora", []))

    def test_sem_remetentes_le_pelo_assunto(self):
        self.adjust(email_de=[])
        S.email_arrived(event("1", src="Banco Verde <x@bancoverde.com.br>", subject="Promoção", file="folheto.pdf"))
        S.email_arrived(event("2", src="Banco Verde <x@bancoverde.com.br>", subject="Sua fatura chegou"))
        self.assertEqual([x["estado"] for x in self.items()], ["conferir", "fora"], "o mais novo primeiro")

    def test_regras_do_remetente(self):
        self.adjust(email_remetentes=[{"de": "lojalua.exemplo", "acao": "nunca"}, {"de": "nuvem.exemplo", "acao": "fixo", "fixo": "r-nuvem"}])
        self.assertIsNone(S.email_arrived(event("1", src="Loja Lua <boleto@lojalua.exemplo>", subject="Seu boleto")))
        self.assertEqual(self.items(), [], "nunca considerar: nem entra")
        self.assertIsNone(S.email_arrived(event("1", src="Loja Lua <boleto@lojalua.exemplo>", subject="Seu boleto")), "e não volta")
        S.email_arrived(event("2", src="Nuvem <suporte@nuvem.exemplo>", subject="Olá", file="doc.pdf"))
        self.assertEqual(self.items()[0]["estado"], "conferir", "sempre é um fixo: lido mesmo fora do De quem e sem fatura no assunto")
        # os que chegaram antes da regra somem da lista
        S.email_arrived(event("3", src="Loja Sol <x@lojasol.exemplo>", subject="Fatura"))
        self.assertEqual(len(S.emails_state()["itens"]), 2)
        self.adjust(email_remetentes=[{"de": "lojasol.exemplo", "acao": "nunca"}])
        self.assertEqual([x["endereco"] for x in S.emails_state()["itens"]], ["suporte@nuvem.exemplo"])

    def test_regras_limpas(self):
        d = S.load()
        d["ajustes"]["email_remetentes"] = [{"de": "Nuvem <Suporte@Nuvem.exemplo>", "acao": "fixo", "fixo": "r1"}, {"de": "x.exemplo", "acao": "outra"},
                                            {"de": "y.exemplo", "acao": "fixo"}, {"de": "", "acao": "nunca"}, "lixo",
                                            {"de": "suporte@nuvem.exemplo", "acao": "nunca"}]
        self.assertEqual(S.normalize(d)["ajustes"]["email_remetentes"], [{"de": "suporte@nuvem.exemplo", "acao": "nunca"}],
                         "a última regra do mesmo remetente vale; sem fixo ou com ação desconhecida, sai")

    def test_sem_pdf_desligado_ou_sem_ia_nao_faz_nada(self):
        self.assertIsNone(S.email_arrived(event(pdf=False)))
        self.assertIsNone(S.email_arrived(dict(event(), uid="")))
        self.adjust(email=False)
        self.assertIsNone(S.email_arrived(event()))
        self.adjust(email=True, ia=False)
        self.assertIsNone(S.email_arrived(event()))
        self.assertEqual((self.items(), self.requests), ([], []))

    def test_pdf_com_senha_espera_a_senha_e_uma_senha_nova_abre(self):
        self.response = response_fetch_part(file("fatura-aes256.pdf"))
        eid = S.email_arrived(event())
        it = self.items()[0]
        self.assertEqual((it["estado"], it["erro"]), ("senha", "Este PDF tem senha."))
        self.assertTrue(S.email_pdf_b64(eid)["b64"].startswith("data:application/pdf;base64,"), "o PDF fica para digitar a senha na tela")
        self.assertEqual(S.email_pdf_b64(eid)["nome"], "fatura-nov.pdf")
        self.assertEqual(S.email_pdf_file(eid)[1:], ("application/pdf", "fatura-nov.pdf"))
        S.new_password("CPF da Ana", "12345")
        S.reread_emails_with_password()
        # o AES de 256 bits em Python puro leva uns segundos por abertura (no Windows, perto de 4 s)
        self.assertTrue(wait(lambda: self.items()[0]["estado"] == "conferir", s=60))
        self.assertEqual(len(self.requests), 1, "lê da cópia guardada, sem baixar de novo")

    def test_senha_guardada_no_ler_com_ia_reabre_as_outras_faturas(self):
        # duas faturas esperando a senha; a pessoa digita a senha numa delas no Ler com IA (guardar ligado)
        self.response = response_fetch_part(file("fatura-aes256.pdf"))
        S.email_arrived(event("101"))
        S.email_arrived(event("102", subject="Sua fatura de outubro"))
        self.assertEqual([x["estado"] for x in self.items()], ["senha", "senha"])
        S.open_pdf(file("fatura-aes256.pdf"), "12345", stash=True, file_name="fatura-nov.pdf")
        self.assertEqual([x["nome"] for x in S.list_passwords()], ["Da fatura fatura-nov"])
        # cada fatura abre duas vezes (conferir a senha e ler): no Windows, perto de 4 s cada
        self.assertTrue(wait(lambda: [x["estado"] for x in self.items()] == ["conferir", "conferir"], s=60), self.items())

    def test_reler_so_as_que_alguma_senha_abre(self):
        self.response = response_fetch_part(file("fatura-aes256.pdf"))
        S.email_arrived(event("101"))
        S.new_password("Outra", "99999")  # não abre esta fatura
        with mock.patch.object(S, "email_read_later") as read:
            S.reread_emails_with_password()
        read.assert_not_called()
        self.assertEqual(self.items()[0]["estado"], "senha", "continua esperando, sem passar por lendo")
        S.new_password("CPF da Ana", "12345")
        self.adjust(ia=False)
        with mock.patch.object(S, "email_read_later") as read:
            S.reread_emails_with_password()
        read.assert_not_called()  # com a IA desligada, nada
        self.adjust(ia=True)
        with mock.patch.object(S, "email_read_later") as read:
            S.reread_emails_with_password()
        read.assert_called_once_with(self.items()[0]["id"], se="senha")
        self.adjust(email=False)
        with mock.patch.object(S, "email_read_later") as read:
            S.reread_emails_with_password()
        read.assert_not_called()  # com as Faturas por e-mail desligadas, a que esperava fica esperando
        self.assertEqual(self.items()[0]["estado"], "senha")

    def test_a_que_voce_lancou_enquanto_a_senha_era_testada_nao_volta(self):
        """A senha guardada no Ler com IA testa as faturas que esperavam; a que foi lançada (ou ignorada) nesse meio-tempo voltava para «lendo»,
        baixava o PDF de novo e aparecia outra vez para conferir."""
        self.response = response_fetch_part(file("fatura-aes256.pdf"))
        ids = {"feito": S.email_arrived(event("101")), "ignorado": S.email_arrived(event("102", subject="Sua fatura de outubro"))}
        S.new_password("CPF da Ana", "12345")
        self.assertEqual([x["estado"] for x in self.items()], ["senha", "senha"])

        def open_(_gross, _passwords):  # enquanto a senha é testada, a pessoa lança uma e ignora a outra
            for state, eid in ids.items():
                S._email_change(eid, estado=state, erro="")
            return b"%PDF-1.4"
        with mock.patch.object(S.locked_pdf, "open_", open_), mock.patch.object(S, "ai_read") as ia:
            S.reread_emails_with_password()
            for state, eid in ids.items():
                self.assertEqual(S.email_read(eid, se="lendo")["estado"], state, "nem a leitura que já ia começar")
        ia.assert_not_called()
        self.assertEqual({x["id"]: x["estado"] for x in self.items()}, {eid: state for state, eid in ids.items()})

    def test_com_a_senha_cadastrada_abre_direto(self):
        S.new_password("CPF da Ana", "12345")
        self.response = response_fetch_part(file("fatura-rc4-128.pdf"))
        S.email_arrived(event())
        self.assertEqual(self.items()[0]["estado"], "conferir")

    def test_erro_do_home_assistant_e_ler_de_novo(self):
        self.response = S.HaError("Sem resposta do Home Assistant (timed out).")
        eid = S.email_arrived(event())
        it = self.items()[0]
        self.assertEqual((it["estado"], it["erro"]), ("erro", "Sem resposta do Home Assistant (timed out)."))
        self.response = response_fetch_part(file("fatura-azul.pdf"))
        S.email_read(eid)
        self.assertEqual(self.items()[0]["estado"], "conferir")

    def test_anexo_que_nao_e_pdf(self):
        self.response = {"service_response": {"part_data": base64.b64encode(b"GIF89a").decode(), "content_transfer_encoding": "base64"}}
        S.email_arrived(event())
        self.assertEqual(self.items()[0]["erro"], "O anexo do e-mail não é um PDF.")

    def test_erro_inesperado_tambem_termina_em_erro(self):
        with mock.patch.object(S, "ai_read", side_effect=KeyError("x")):
            S.email_arrived(event())
        self.assertEqual((self.items()[0]["estado"], self.items()[0]["erro"]), ("erro", "Não consegui ler."))

    def test_ia_que_nao_acha_nada(self):
        with mock.patch.object(S, "ai_read", return_value={"lancamentos": [], "investimentos": []}):
            S.email_arrived(event())
        self.assertEqual(self.items()[0]["erro"], "A IA não encontrou lançamentos neste PDF.")

    def test_quoted_printable(self):
        self.response = response_fetch_part(file("fatura-azul.pdf"), cte="8bit")
        S.email_arrived(event())
        self.assertEqual(self.items()[0]["estado"], "conferir")

    def test_lancada_ou_ignorada_tira_o_pdf_e_o_que_a_ia_leu(self):
        a = S.email_arrived(event("1"))
        b = S.email_arrived(event("2", subject="Outra fatura"))
        S._email_change(a, estado="feito")
        S._email_change(b, estado="ignorado")
        for it in self.items():
            self.assertNotIn("resultado", it)
            self.assertFalse(os.path.exists(S._email_pdf(it["id"])))
        with self.assertRaisesRegex(ValueError, "O PDF desse e-mail não está mais aqui."):
            S.email_pdf_b64(a)
        with self.assertRaisesRegex(ValueError, "Esse e-mail não está mais aqui."):
            S._email_change("000000000000", estado="feito")

    def test_lancou_parte_fica_para_conferir_com_o_resto(self):
        """Lançou só algumas linhas; a fatura continua para conferir só com as que ficaram (o PDF também fica)."""
        eid = S.email_arrived(event())
        r = self.items()[0]["resultado"]
        r["lancamentos"] = [{"descricao": d, "valor": v} for d, v in (("Mercado Bom", 10), ("Farmácia Sol", 20), ("Padaria Pão", 30))]
        r["investimentos"] = [{"nome": "CDB Banco Azul"}]
        S._email_change(eid, resultado=r)
        S.email_rest(eid, [0, 2, "x", True, 9], [], no_recurring=True)
        it = self.items()[0]
        self.assertEqual(it["estado"], "conferir")
        self.assertEqual([x["descricao"] for x in it["resultado"]["lancamentos"]], ["Mercado Bom", "Padaria Pão"], "só os números que valem")
        self.assertEqual((it["resultado"]["investimentos"], it["resultado"]["sem_fixo"]), ([], True))
        self.assertTrue(os.path.isfile(S._email_pdf(eid)))
        S.email_rest(eid, [1], None)
        self.assertEqual([x["descricao"] for x in self.items()[0]["resultado"]["lancamentos"]], ["Padaria Pão"])
        self.assertTrue(self.items()[0]["resultado"]["sem_fixo"], "o fixo lançado antes continua lançado")
        S.email_rest(eid, [], [])
        it = self.items()[0]
        self.assertEqual(it["estado"], "feito", "sem nada sobrando, está lançada")
        self.assertNotIn("resultado", it)
        self.assertFalse(os.path.exists(S._email_pdf(eid)))
        with self.assertRaisesRegex(ValueError, "Esse e-mail não está mais aqui."):
            S.email_rest(eid, [0], [])
        with self.assertRaisesRegex(ValueError, "Esse e-mail não está mais aqui."):
            S.email_rest("000000000000", [0], [])

    def test_o_resto_le_e_grava_com_a_trava(self):
        """O email_rest lia a lista fora da trava dos e-mails: outra mudança no meio (outro Lançar, a leitura que termina)
        se perdia ou voltava. Agora a leitura e a gravação vão juntas, com a trava."""
        import threading
        eid = S.email_arrived(event())
        r = self.items()[0]["resultado"]
        r["lancamentos"] = [{"descricao": "Mercado Bom", "valor": 10}, {"descricao": "Padaria Pão", "valor": 30}]
        S._email_change(eid, resultado=r)
        read, stuck = S.read_emails, []

        def read_while_watching():
            t = threading.Thread(target=lambda: stuck.append(not S._emails_lock.acquire(timeout=0) or S._emails_lock.release()))
            t.start()
            t.join()
            return read()
        with mock.patch.object(S, "read_emails", read_while_watching):
            S.email_rest(eid, [1], [])
        self.assertTrue(stuck and all(stuck), "cada leitura com a trava")
        self.assertEqual([x["descricao"] for x in self.items()[0]["resultado"]["lancamentos"]], ["Padaria Pão"])

    def test_leitura_que_termina_depois_nao_volta_para_conferir(self):
        eid = S.email_arrived(event())
        S._email_change(eid, estado="feito")
        self.assertEqual(S._email_change(eid, se="lendo", estado="conferir")["estado"], "feito")
        self.assertEqual(self.items()[0]["estado"], "feito")

    def keep(self, n):
        d = S.load()
        d["ajustes"]["email_guardar"] = n
        S.save(d, version=False)

    def test_o_que_espera_conferencia_nunca_sai(self):
        self.keep(5)
        ids = [S.email_arrived(event(str(n), subject=f"Fatura {n}")) for n in range(40)]
        self.assertEqual([x["id"] for x in self.items()], ids[::-1], "um mês sem abrir: as 40 faturas esperam, e nenhuma sai")
        self.assertTrue(all(os.path.exists(S._email_pdf(i)) for i in ids), "com o PDF de cada uma")
        S._email_change(ids[1], estado="senha")
        S._email_change(ids[2], estado="erro")
        for i in ids[3:20]:
            S._email_change(i, estado="feito")
        new = S.email_arrived(event("90", subject="Fatura nova"))
        kept = [x["id"] for x in self.items()]
        self.assertEqual(kept, [new, *ids[20:][::-1], *ids[15:20][::-1], ids[2], ids[1], ids[0]], "das resolvidas, as 5 mais novas; a com senha e a com erro também esperam")
        self.assertFalse(os.path.exists(S._email_pdf(ids[3])), "o PDF das que saíram também sai")
        self.assertEqual(len(S.read_emails()["vistos"]), 82, "mas continuam vistas (pelo número e pelo conteúdo)")

    def test_sem_limite_guarda_todas(self):
        self.keep(0)
        for n in range(40):
            S._email_change(S.email_arrived(event(str(n), subject=f"Fatura {n}")), estado="feito")
        self.assertEqual(len(self.items()), 40)

    def test_guardado_estragado(self):
        S.DATABASE.write("faturas", {"itens": None, "vistos": None})
        self.assertEqual(S.read_emails(), {"itens": [], "vistos": []})
        S.DATABASE.write("faturas", dict({"itens": [{"id": "x"}, {"id": "abcdef012345", "estado": "voando"}, {"id": "abcdef012345", "estado": "fora"}], "vistos": ["a", 3]}))
        self.assertEqual(S.read_emails(), {"itens": [{"id": "abcdef012345", "estado": "fora"}], "vistos": ["a"]})
        with mock.patch.object(S.DATABASE, "read", side_effect=ValueError("estragou")):
            self.assertEqual(S.read_emails()["itens"], [])

    def test_ler_depois_em_segundo_plano(self):
        eid = S.email_arrived(event(src="Loja <ofertas@lojaexemplo.com>"))
        S.email_read_later(eid)
        self.assertTrue(wait(lambda: self.items()[0]["estado"] == "conferir"))

    def test_carimbo_muda_quando_muda(self):
        c0 = S.emails_stamp()
        time.sleep(0.02)
        S.email_arrived(event())
        self.assertNotEqual(S.emails_stamp(), c0)


class TestSearchFor(WithServer):
    """Procurar faturas agora: abre os e-mails mais novos pela ação imap.fetch (o "uid" da integração IMAP é o número
    da mensagem na pasta) e o que tiver PDF segue como um e-mail que chegou."""

    def setUp(self):
        super().setUp()
        self.box = {}  # número -> {sender, subject, date, parts}
        for n in range(1, 41):
            self.box[n] = {"sender": f"Loja {n} <oi@loja{n}.com>", "subject": f"Novidades {n}", "date": "2026-11-0%dT08:00:00" % (n % 9 + 1),
                             "parts": {"0": {"content_type": "text/plain"}}}
        pdf = lambda name: {"0": {"content_type": "text/plain"}, "1": {"content_type": "application/pdf", "filename": name}}  # noqa: E731
        self.box[40].update(sender="Banco Azul <fatura@bancoazul.com.br>", subject="Sua fatura de novembro", parts=pdf("fatura-nov.pdf"))
        self.box[38].update(parts=pdf("catalogo.pdf"))
        self.box[5].update(sender="Banco Azul <fatura@bancoazul.com.br>", subject="Fatura de março", parts=pdf("fatura-mar.pdf"))
        for target, value in (("_simulated_email", lambda: False), ("imap_accounts", lambda force=False: [{"id": "imap-ana", "nome": "ana@exemplo.com", "ok": True}])):
            p = mock.patch.object(S, target, value)
            p.start()
            self.addCleanup(p.stop)
        S.SEARCH.update(rodando=False, fim=None)

    def ha(self, method, full_path, body=None, timeout=20):
        if full_path == "/services/imap/fetch?return_response":
            self.requests.append(("fetch", body["uid"]))
            n = int(body["uid"])
            if n not in self.box:
                raise S.HaError("O Home Assistant recusou o pedido: Fetch failed", said="Fetch failed")
            return {"service_response": dict(self.box[n], uid=body["uid"], text="...")}
        return super().ha(method, full_path, body, timeout)

    def searches(self):
        return [x for x in self.requests if x[0] == "fetch"]

    def test_acha_o_ultimo_email_em_poucos_passos(self):
        self.assertEqual(S._last_email("imap-ana"), 40)
        self.assertLessEqual(len(self.searches()), 14, "dobra e divide ao meio")
        self.requests.clear()
        self.assertEqual(S._last_email("imap-ana", 38), 40, "do palpite (o último que chegou) para a frente")
        self.assertLessEqual(len(self.searches()), 8)
        self.assertEqual(S._last_email("imap-ana", 300), 40, "palpite depois do fim (e-mails apagados)")
        self.box.clear()
        self.assertEqual(S._last_email("imap-ana"), 0, "pasta vazia")

    def test_procurar_le_as_faturas_dos_mais_novos(self):
        self.adjust(email_aviso=True, email_para=["person.ana"])
        with mock.patch.object(S, "notify_statement") as notice:
            S.SEARCH.update(rodando=True, vistos=0, total=30, pdfs=0, achados=0, erro="")
            S._search_for([{"id": "imap-ana", "nome": "ana@exemplo.com"}])
        self.assertEqual({k: S.SEARCH[k] for k in ("rodando", "vistos", "pdfs", "achados", "erro")},
                         {"rodando": False, "vistos": 30, "pdfs": 2, "achados": 1, "erro": ""})
        self.assertTrue(S.SEARCH["fim"])
        it = {x["assunto"]: x for x in self.items()}
        self.assertEqual(sorted(it), ["Novidades 38", "Sua fatura de novembro"], "os 30 mais novos: o de março (5) fica de fora")
        self.assertEqual((it["Sua fatura de novembro"]["estado"], it["Sua fatura de novembro"]["uid"]), ("conferir", "40"))
        self.assertEqual(it["Novidades 38"]["estado"], "fora", "PDF de outro remetente fica em Recebidos, sem ler")
        self.assertEqual([x for x in self.requests if x[0] == "POST"], [("POST", "/services/imap/fetch_part?return_response", {"entry": "imap-ana", "uid": "40", "part": "1"})])
        notice.assert_not_called()  # procurar não manda aviso no celular
        S.SEARCH.update(rodando=True, vistos=0, pdfs=0, achados=0)
        S._search_for([{"id": "imap-ana", "nome": "ana@exemplo.com"}])
        self.assertEqual((S.SEARCH["pdfs"], S.SEARCH["achados"], len(self.items())), (2, 0, 2), "de novo: nada repetido")
        # Um e-mail apagado na pasta muda os números: a fatura vira a 39, e continua uma só
        del self.box[1]
        self.box = {n - 1: v for n, v in self.box.items()}
        S.SEARCH.update(rodando=True, vistos=0, pdfs=0, achados=0)
        S._search_for([{"id": "imap-ana", "nome": "ana@exemplo.com"}])
        self.assertEqual((S.SEARCH["achados"], len(self.items())), (0, 2), "com outro número, é o mesmo e-mail")

    def test_validacoes_e_em_segundo_plano(self):
        self.adjust(email=False)
        with self.assertRaisesRegex(ValueError, "Ligue Ler as faturas do e-mail"):
            S.email_search()
        self.adjust(email=True)
        with mock.patch.object(S, "imap_accounts", lambda force=False: [{"id": "x", "nome": "x", "ok": False}]):
            with self.assertRaisesRegex(ValueError, "Nenhuma conta de e-mail funcionando"):
                S.email_search()
        r = S.email_search()
        self.assertEqual((r["procura"]["rodando"], r["procura"]["total"]), (True, 30))
        self.assertTrue(wait(lambda: not S.SEARCH["rodando"], s=60))
        self.assertEqual(S.emails_state()["procura"]["achados"], 1)

    def test_erro_aparece(self):
        S.SEARCH.update(rodando=True)
        with mock.patch.object(S, "_last_email", side_effect=S.HaError("Sem resposta do Home Assistant (timeout).")):
            S._search_for([{"id": "imap-ana", "nome": "ana@exemplo.com"}])
        self.assertEqual((S.SEARCH["rodando"], S.SEARCH["erro"]), (False, "Sem resposta do Home Assistant (timeout)."))

    def test_o_home_assistant_que_nao_responde_nao_e_uma_pasta_vazia(self):
        """A procura acabava com 0 e-mails e sem erro nenhum; e uma conta com problema segurava a seguinte."""
        for n in [n for n in self.box if n > 3]:
            del self.box[n]

        def muted(method, full_path, body=None, timeout=20):
            if (body or {}).get("entry") == "imap-beto":
                raise S.HaError("O Home Assistant não respondeu.", is_muted=True)
            return self.ha(method, full_path, body, timeout)
        S.SEARCH.update(rodando=True, erro="", vistos=0)
        with mock.patch.object(S, "ha_request", side_effect=muted):
            S._search_for([{"id": "imap-beto", "nome": "beto@exemplo.com"}, {"id": "imap-ana", "nome": "ana@exemplo.com"}])
        self.assertEqual((S.SEARCH["erro"], S.SEARCH["vistos"]), ("beto@exemplo.com: O Home Assistant não respondeu.", 3))


class TestNoticeAndBills(WithServer):
    def test_aviso_no_celular_de_quem_foi_escolhido(self):
        self.adjust(email_aviso=True, email_para=["person.ana"])
        sent = []
        with mock.patch.object(S.TIP_NOTICES, "people_list", return_value=[{"id": "person.ana", "celulares": ["mobile_app_celular_da_ana"]}, {"id": "person.beto", "celulares": ["mobile_app_beto"]}]), \
                mock.patch.object(S.TIP_NOTICES, "submit", side_effect=lambda *a, **k: sent.append((a, k)) or 1):
            eid = S.email_arrived(event())
        self.assertEqual(len(sent), 1)
        (targets, text, tag), k = sent[0]
        self.assertEqual((targets, tag, k), (["mobile_app_celular_da_ana"], "gerencia-email-" + eid, {"group": "gerencia-email", "channel": "Faturas do e-mail"}))
        self.assertEqual(text["title"], "📧 Fatura do e-mail para conferir")
        self.assertRegex(text["message"], r"^• Banco Azul: \d+ lançamentos · R\$ ")

    def test_sem_aviso_quando_desligado_ou_sem_ninguem(self):
        with mock.patch.object(S.TIP_NOTICES, "submit") as env:
            S.email_arrived(event("1"))
            self.adjust(email_aviso=True, email_para=[])
            S.email_arrived(event("2", subject="b"))
        env.assert_not_called()

    def test_aviso_sem_as_pessoas_da_casa(self):
        self.adjust(email_aviso=True, email_para=["person.ana"])
        with mock.patch.object(S.TIP_NOTICES, "people_list", side_effect=S.HaError("x")):
            self.assertEqual(S.notify_statement({"id": "a", "de": "x", "resultado": {}}), 0)

    def test_resumo(self):
        self.assertEqual(S._statement_summary({"resultado": {"lancamentos": [{"tipo": "despesa", "valor": 100}, {"tipo": "receita", "valor": 30}]}}), "2 lançamentos · R$ 70,00")
        self.assertEqual(S._statement_summary({"resultado": {"lancamentos": [{"tipo": "despesa", "valor": 9.9}]}}), "1 lançamento · R$ 9,90")
        self.assertEqual(S._statement_summary({"resultado": {"investimentos": [{}]}}), "1 investimento")
        # (era bug na 1.47.0: o pagamento da própria fatura descontava do total no aviso)
        statement = [{"tipo": "despesa", "valor": 100, "cartao": True}, {"tipo": "despesa", "valor": 50, "cartao": True},
                  {"tipo": "receita", "descricao": "Pagamento online", "valor": 1200, "cartao": False}]
        self.assertEqual(S._statement_summary({"resultado": {"lancamentos": statement}}), "2 lançamentos · R$ 150,00")

    def test_contas_de_email_do_home_assistant(self):
        S._imap_accounts.update(t=0, v=None)
        inputs = [{"entry_id": "e1", "domain": "imap", "title": "ana@exemplo.com", "state": "loaded"},
                    {"entry_id": "e2", "domain": "imap", "title": "beto@exemplo.com", "state": "setup_error"}]
        with mock.patch.object(S, "_simulated_email", return_value=False), mock.patch.object(S, "TOKEN", "t"), \
                mock.patch.object(S.ws_ha, "ask", return_value=inputs) as ws:
            self.assertEqual(S.imap_accounts(), [{"id": "e1", "nome": "ana@exemplo.com", "ok": True}, {"id": "e2", "nome": "beto@exemplo.com", "ok": False}])
            S.imap_accounts()
            self.assertEqual(ws.call_count, 1, "guardado por 5 minutos")
            self.assertEqual(ws.call_args[0][2], {"type": "config_entries/get", "domain": "imap"})
            S.imap_accounts(force=True)
            self.assertEqual(ws.call_count, 2)
        with mock.patch.object(S, "_simulated_email", return_value=False), mock.patch.object(S, "TOKEN", "t"), \
                mock.patch.object(S.ws_ha, "ask", side_effect=voice_input.ErroVoz("x")):
            self.assertIsNone(S.imap_accounts(force=True))
        with mock.patch.object(S, "_simulated_email", return_value=False), mock.patch.object(S, "TOKEN", None):
            self.assertIsNone(S.imap_accounts(force=True), "fora do Home Assistant")
        self.assertEqual(S.imap_accounts()[0]["nome"], "ana@exemplo.com", "simulada nos testes e na prévia")

    def test_estado_para_a_tela(self):
        S.email_arrived(event())
        e = S.emails_state()
        self.assertEqual((e["ligado"], e["conectada"], len(e["itens"]), e["contas"][0]["id"]), (True, True, 1, "imap-simulado"))
        self.adjust(email=False)
        e = S.emails_state()
        self.assertEqual((e["ligado"], e["conectada"], e["contas"]), (False, False, None))
        self.assertEqual(len(e["itens"]), 1, "os recebidos continuam")

    def test_estado_acorda_a_escuta(self):
        esc = mock.Mock(is_connected=False)
        with mock.patch.object(S, "LISTENING", esc):
            S.emails_state()
        esc.wake_up.assert_called_once()

    def test_ajustes_normalizados(self):
        d = S.normalize({"ajustes": {"email": "sim", "email_aviso": 1, "email_de": ["Banco <fatura@bancoazul.com.br>", "@BancoVerde.com.br", 5, "", "bancoverde.com.br"],
                                      "email_para": ["person.ana", "nada", 3, "person.ana"]}})["ajustes"]
        self.assertEqual((d["email"], d["email_aviso"], d["email_de"], d["email_para"]),
                         (False, False, ["fatura@bancoazul.com.br", "bancoverde.com.br"], ["person.ana"]))
        d = S.normalize({})["ajustes"]
        self.assertEqual((d["email"], d["email_aviso"], d["email_de"], d["email_para"]), (False, False, [], []), "vem desligado")

    def test_simular_so_com_a_ia_simulada(self):
        with mock.patch.object(S, "IA_MOCK", False):
            with self.assertRaisesRegex(ValueError, "Só nos testes."):
                S.simulate_email({})
        with self.assertRaisesRegex(ValueError, "Arquivo inválido."):
            S.simulate_email({"b64": "!!"})
        S.simulate_email({"de": "Banco Azul <fatura@bancoazul.com.br>", "assunto": "Fatura", "arquivo": "f.pdf", "b64": base64.b64encode(file("fatura-azul.pdf")).decode()})
        self.assertTrue(wait(lambda: self.items() and self.items()[0]["estado"] == "conferir"))
        self.assertEqual(self.requests, [], "o PDF simulado não passa pelo Home Assistant")

    def test_escuta_liga_pelo_ajuste(self):
        self.assertTrue(S._email_enabled())
        self.adjust(email=False)
        self.assertFalse(S._email_enabled())


# ---------------------------------------------------------------------------------------------------------------
class TestRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = Server()

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()

    def enable(self):
        _st, _, d = self.s.get("/api/state")
        d["ajustes"].update(email=True, email_de=["bancoazul.com.br"])
        self.s.put("/api/state", d)

    def arrive(self, name="fatura-azul.pdf", subject="Sua fatura"):
        st, _, r = self.s.post("/api/emails/simular", {"de": "Banco Azul <fatura@bancoazul.com.br>", "assunto": subject, "arquivo": name,
                                                      "b64": base64.b64encode(file(name)).decode()})
        self.assertEqual((st, r), (200, {"ok": True}))

    def items(self):
        return self.s.get("/api/emails")[2]["itens"]

    def test_fluxo_pela_api(self):
        self.enable()
        st, _, rev0 = self.s.get("/api/rev")
        self.assertIn("emails", rev0)
        self.arrive(subject="Fatura A")
        self.assertTrue(wait(lambda: any(x["assunto"] == "Fatura A" and x["estado"] == "conferir" for x in self.items()), 15))
        self.assertNotEqual(self.s.get("/api/rev")[2]["emails"], rev0["emails"], "o /api/rev avisa a tela")
        it = next(x for x in self.items() if x["assunto"] == "Fatura A")
        st, _, r = self.s.post("/api/emails/feito", {"id": it["id"]})
        self.assertEqual(next(x for x in r["itens"] if x["id"] == it["id"])["estado"], "feito")
        st, _, r = self.s.post("/api/emails/feito", {"id": "000000000000"})
        self.assertEqual((st, r["erro"]), (400, "Esse e-mail não está mais aqui."))
        # Lançou parte, fica o resto
        self.arrive(subject="Fatura D")
        self.assertTrue(wait(lambda: any(x["assunto"] == "Fatura D" and x["estado"] == "conferir" for x in self.items()), 15))
        it = next(x for x in self.items() if x["assunto"] == "Fatura D")
        n = len(it["resultado"]["lancamentos"])
        st, _, r = self.s.post("/api/emails/resto", {"id": it["id"], "lancamentos": [0], "investimentos": []})
        it2 = next(x for x in r["itens"] if x["id"] == it["id"])
        self.assertEqual((st, it2["estado"], it2["resultado"]["lancamentos"]), (200, "conferir", it["resultado"]["lancamentos"][:1]), n)
        st, _, r = self.s.post("/api/emails/resto", {"id": it["id"], "lancamentos": [], "investimentos": []})
        self.assertEqual(next(x for x in r["itens"] if x["id"] == it["id"])["estado"], "feito")
        st, _, r = self.s.post("/api/emails/resto", {"id": it["id"], "lancamentos": [0]})
        self.assertEqual((st, r["erro"]), (400, "Esse e-mail não está mais aqui."))

    def test_procurar_na_caixa_de_entrada(self):
        self.enable()
        for subject, name in (("Fatura na caixa 1", "fatura-azul.pdf"), ("Fatura na caixa 2", "fatura-azul.pdf")):
            st, _, r = self.s.post("/api/emails/simular", {"de": "Banco Azul <fatura@bancoazul.com.br>", "assunto": subject, "arquivo": name,
                                                          "b64": base64.b64encode(file(name)).decode(), "caixa": True})
            self.assertEqual(st, 200)
        self.assertFalse(any(x["assunto"].startswith("Fatura na caixa") for x in self.items()), "na caixa, ainda não chegou para o app")
        st, _, r = self.s.post("/api/emails/procurar", {})
        self.assertEqual(st, 200, r)
        self.assertTrue(wait(lambda: not self.s.get("/api/emails")[2]["procura"]["rodando"], 20))
        p = self.s.get("/api/emails")[2]["procura"]
        self.assertEqual((p["achados"], p["erro"]), (2, ""))
        self.assertTrue(wait(lambda: {x["assunto"] for x in self.items() if x["estado"] == "conferir"} >= {"Fatura na caixa 1", "Fatura na caixa 2"}, 15))

    def test_senha_pdf_e_ignorar(self):
        self.enable()
        self.arrive("fatura-aes128-objstm.pdf", subject="Fatura B")
        self.assertTrue(wait(lambda: any(x["assunto"] == "Fatura B" and x["estado"] == "senha" for x in self.items()), 15))
        it = next(x for x in self.items() if x["assunto"] == "Fatura B")
        st, _, r = self.s.get("/api/emails/pdf?id=" + it["id"])
        self.assertEqual((st, r["nome"]), (200, "fatura-aes128-objstm.pdf"))
        self.assertEqual(base64.b64decode(r["b64"].split(",", 1)[1]), file("fatura-aes128-objstm.pdf"), "o PDF como chegou (com a senha)")
        st, _, r = self.s.get("/api/emails/pdf?id=../../x")
        self.assertEqual(st, 400)
        # Recebidos › ⋯ › Abrir o PDF: o arquivo, para baixar
        st, hdr, body = self.s.get("/api/emails/arquivo?id=" + it["id"])
        self.assertEqual((st, hdr["Content-Type"], hdr["Content-Disposition"]), (200, "application/pdf", 'attachment; filename="fatura-aes128-objstm.pdf"'))
        self.assertEqual(body, file("fatura-aes128-objstm.pdf"))
        st, _, r = self.s.get("/api/emails/arquivo?id=../../x")
        self.assertEqual((st, r["erro"]), (400, "O PDF desse e-mail não está mais aqui."))
        st, _, r = self.s.post("/api/emails/ignorar", {"id": it["id"]})
        self.assertEqual(next(x for x in r["itens"] if x["id"] == it["id"])["estado"], "ignorado")
        # com a senha certa, a IA de mentira leva 1,2 s: dá para pegar o «lendo» (sem ela, a leitura acaba antes de a resposta sair)
        password = self.s.post("/api/senhas", {"nome": "CPF da Ana", "senha": "12345"})[2]["senhas"][-1]["id"]
        self.addCleanup(self.s.post, "/api/senhas/apagar", {"id": password})
        st, _, r = self.s.post("/api/emails/ler", {"id": it["id"]})
        self.assertEqual(next(x for x in r["itens"] if x["id"] == it["id"])["estado"], "lendo", "ler de novo (em segundo plano)")
        self.assertTrue(wait(lambda: next(x for x in self.items() if x["id"] == it["id"])["estado"] == "conferir", 15), "e, lida, volta para conferir")

    def test_fora_das_exportacoes(self):
        self.enable()
        self.arrive(subject="Fatura C")
        self.assertTrue(wait(lambda: any(x["assunto"] == "Fatura C" and x["estado"] == "conferir" for x in self.items()), 15))
        _st, _, body = self.s.get("/api/export/zip", uncooked=True)
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            self.assertFalse(any("Fatura C" in z.read(n).decode("utf-8", "replace") for n in z.namelist()))


if __name__ == "__main__":
    unittest.main()


class TestResponseLimit(WithServer):
    """A resposta da IA passou do limite (no Claude: "reached the output token limit"): tenta de novo pedindo curta; não
    deu, explica onde aumentar o limite."""
    def read(self, responses):
        requests = []

        def ia(kind, payload, image_list=0, timeout=180, files=()):
            requests.append(payload["instructions"])
            r = responses.pop(0)
            if isinstance(r, Exception):
                raise r
            return {"service_response": {"data": r}}
        with mock.patch.object(S, "IA_MOCK", False), mock.patch.object(S, "ai_call", ia):
            return S.ai_read({"modo": "caixa", "texto": "Mercado Bom 45,90 em 01/11/2026"}), requests

    def test_de_novo_mais_curta(self):
        lim = S.HaError("O Home Assistant recusou o pedido: Claude reached the output token limit before completing the response")
        ok = '{"lancamentos":[{"tipo":"despesa","descricao":"Mercado Bom","valor":45.9,"data":"2026-11-01","categoria":"Mercado"}]}'
        r, requests = self.read([lim, ok])
        self.assertEqual(len(requests), 2)
        self.assertNotIn(S.SHORT_REQUEST, requests[0])
        self.assertTrue(requests[1].endswith(S.SHORT_REQUEST))
        self.assertIn("itens", r, "a segunda resposta vale")
        with self.assertRaises(ValueError) as c:
            self.read([lim, lim])
        self.assertEqual(str(c.exception), S.MSG_LIMIT)
        self.assertIn("aumente o máximo de tokens da resposta", S.MSG_LIMIT)
        with self.assertRaisesRegex(ValueError, "^Outro erro$"):
            self.read([S.HaError("Outro erro")])


class TestStatementPayment(unittest.TestCase):
    def test_a_ia_marca_e_o_servidor_guarda_so_no_recebimento(self):
        d = S.load()
        r = S.ai_clean_cash({"itens": [{"tipo": "receita", "descricao": "Pagamento online", "valor": 1200, "pagamento_fatura": True},
                                         {"tipo": "despesa", "descricao": "Mercado", "valor": 10, "pagamento_fatura": True},
                                         {"tipo": "receita", "descricao": "Pix", "valor": 5, "pagamento_fatura": "sim"}]}, d)
        self.assertEqual([x.get("pagamento_fatura") for x in r], [True, None, None])
        self.assertIn('"pagamento online"', S.ia_prompt(d, "caixa", False, "x"))
        self.assertIn('"pagamento_fatura": true', S.ia_prompt(d, "auto", False, "x"))


class TestEmailTools(WithServer):
    """As faturas do e-mail que esperam a conferência, pelas ferramentas do CorrerIA: ver, lançar (como o Conferir lançamentos da tela) e ignorar."""

    def setUp(self):
        super().setUp()
        with S.LOCK:
            d = S.load()
            d["lancamentos"], d["recorrencias"] = [], []
            d["bancos"] = [{"id": "b-lua", "nome": "Banco Lua", "contas": [{"id": "k-lua", "pessoa": "Ana", "cartao": True, "fechamento": 3, "vencimento": 10}]}]
            S.save(d, version=False)

    def use(self, name, **a):
        return S.use_tool({"nome": name, "argumentos": a, "cliente": "CorrerIA"})["texto"]

    def test_ver_lancar_algumas_linhas_e_o_resto_fica(self):
        self.assertIn("Nenhuma fatura do e-mail", self.use("faturas_do_email"))
        eid = S.email_arrived(event())
        txt = self.use("faturas_do_email")
        self.assertIn(f"id {eid}: Banco Azul, «Sua fatura de novembro»", txt)
        self.assertIn("1. − iFood · R$ 64,90", txt)
        self.assertIn("Banco Lua · Ana (cartão de crédito)", txt, "a conta pelo banco que a IA viu, no cartão")
        self.assertIn("parcela 2/6", txt)
        self.assertIn("Faturas do e-mail esperando a conferência: 1 (Banco Azul)", self.use("resumo"))
        r = self.use("lancar_fatura_do_email", id=eid, linhas=[1, 3])
        self.assertIn("iFood · R$ 64,90", r)
        self.assertIn("Ficam para conferir 2 linhas.", r)
        ls = S.load()["lancamentos"]
        self.assertEqual(sorted((l["descricao"], l.get("parcela", "")) for l in ls),
                         [("Magazine Luiza", f"{p}/6") for p in range(2, 7)] + [("iFood", "")], "as próximas parcelas também, como na tela")
        self.assertTrue(all(l["conta"] == "k-lua" and l["cartao"] for l in ls if l["tipo"] == "despesa"))
        it = self.items()[0]
        self.assertEqual((it["estado"], [x["descricao"] for x in it["resultado"]["lancamentos"]]), ("conferir", ["Posto Shell", "Pix do João"]))
        # o resto, sem dizer as linhas: as que valem; a fatura sai da conferência
        r = self.use("lancar_fatura_do_email", id=eid)
        self.assertIn("A fatura saiu da conferência.", r)
        self.assertEqual(self.items()[0]["estado"], "feito")
        self.assertIn("Nenhuma fatura do e-mail", self.use("faturas_do_email"))
        with self.assertRaisesRegex(ValueError, "não está mais para conferir"):
            self.use("lancar_fatura_do_email", id=eid)

    def test_ignorar_linhas_erradas_ja_lancado_e_o_fixo_do_remetente(self):
        eid = S.email_arrived(event())
        with self.assertRaisesRegex(ValueError, "não tem a linha 9"):
            self.use("lancar_fatura_do_email", id=eid, linhas=[9])
        with self.assertRaisesRegex(ValueError, "linhas: uma lista"):
            self.use("lancar_fatura_do_email", id=eid, linhas="1")
        self.assertIn("Ignorada", self.use("ignorar_fatura_do_email", id=eid))
        self.assertEqual(self.items()[0]["estado"], "ignorado")
        self.assertEqual(S.load()["lancamentos"], [], "ignorar não lança nada")
        # um remetente que é um fixo: a primeira despesa vai para o fixo do mês, na conta e na categoria dele
        with S.LOCK:
            d = S.load()
            ym = S.date.today().isoformat()[:7]
            d["recorrencias"] = [{"id": "r-luz", "tipo": "despesa", "descricao": "Luz", "valor": 150, "dia": 10, "inicio": "2026-01", "categoria": "c-contas", "conta": "", "cartao": False}]
            d["ajustes"]["email_remetentes"] = [{"de": "bancoazul.com.br", "acao": "fixo", "fixo": "r-luz"}]
            d["lancamentos"] = [{"id": "l-pix", "tipo": "receita", "descricao": "Pix do João", "valor": 150, "data": S.date.today().isoformat(), "pago": True, "categoria": "c-reembolso"}]
            S.save(d, version=False)
        eid = S.email_arrived(event("202", subject="Conta de dezembro"))
        txt = self.use("faturas_do_email")
        self.assertIn(f"vai para o fixo Luz de {ym[5:]}/{ym[:4]}", txt)
        self.assertIn("Pix do João · R$ 150,00", txt)
        self.assertIn("parece já lançado", txt)
        self.use("lancar_fatura_do_email", id=eid, linhas=[1], pago=True)
        light_power = next(l for l in S.load()["lancamentos"] if l.get("recorrencia") == "r-luz")
        self.assertEqual((light_power["valor"], light_power["competencia"], light_power["categoria"], light_power["pago"]), (64.9, ym, "c-contas", True))
        it = next(x for x in self.items() if x["id"] == eid)
        self.assertTrue(it["resultado"].get("sem_fixo"), "o resto não vai mais para o fixo")
        txt = self.use("faturas_do_email")
        self.assertNotIn("vai para o fixo", txt)
        self.assertIn("1. − Posto Shell", txt, "as que ficam, de novo numeradas; a que parecia já lançada sai, como na tela")
        self.assertNotIn("Pix do João", txt)
        # sem nenhuma que valha (todas parecem já lançadas), o erro diz o que fazer
        with S.LOCK:
            d = S.load()
            hj = S.date.today().isoformat()
            d["lancamentos"] += [{"id": "l-p", "tipo": "despesa", "descricao": "Posto Shell", "valor": 210, "data": hj, "pago": True},
                                 {"id": "l-m", "tipo": "despesa", "descricao": "Magazine Luiza", "valor": 189.9, "data": hj, "pago": True}]
            S.save(d, version=False)
        with self.assertRaisesRegex(ValueError, "Nenhuma linha para lançar"):
            self.use("lancar_fatura_do_email", id=eid)


class TestStartFromScratch1107(WithServer):
    """O Apagar tudo leva também a conversa com a IA e as faturas do e-mail para conferir (com os PDFs); os já recebidos ficam anotados."""

    def test_zerar_extras(self):
        os.makedirs(S.EMAILS_PDF, exist_ok=True)
        with open(os.path.join(S.EMAILS_PDF, "abcdef123456.pdf"), "wb") as f:
            f.write(b"%PDF-1.4")
        S._write_emails({"itens": [{"id": "abcdef123456", "estado": "conferir", "de": "x@y.com"}], "vistos": ["visto-1"]})
        S.CHAT.append({"papel": "eu", "texto": "Quanto gastei?"})
        self.assertTrue(S.CHAT.read())
        S.reset_extras()
        self.assertEqual((S.read_emails(), S.CHAT.read()), ({"itens": [], "vistos": ["visto-1"]}, []))
        self.assertFalse(os.path.exists(os.path.join(S.EMAILS_PDF, "abcdef123456.pdf")))


class TestOpportunitiesViaCorrerIA(WithServer):
    """A ferramenta oportunidades lê o que a tela Oportunidades mostra (as taxas do Tesouro já lidas e as promoções)."""

    def test_1_118_assinaturas_com_o_plano_das_dicas(self):
        with S.LOCK:
            d = S.load()
            d["recorrencias"] = [
                {"id": "r-sp", "tipo": "despesa", "descricao": "Spotify", "valor": 34.9, "dia": 12, "inicio": "2026-01", "categoria": "c-assinaturas"},
                {"id": "r-luz", "tipo": "despesa", "descricao": "Luz", "valor": 200, "dia": 10, "inicio": "2026-01", "categoria": "c-contas"}]
            S.save(d, version=False)
        est = {"assinaturas": [{"rid": "r-sp", "plano": "Duo"}, {"rid": None, "plano": "Solo"}]}
        with mock.patch.object(S, "tips_state", return_value=est) as src, mock.patch.object(S, "start_check", side_effect=AssertionError("não confere")):
            r = json.loads(S.use_tool({"nome": "assinaturas", "argumentos": {}, "cliente": "CorrerIA"})["texto"])
        self.assertEqual(src.call_args.kwargs, {"fire": False})
        self.assertEqual(r, {"total_mes": 34.9, "assinaturas": [{"nome": "Spotify", "valor_mes": 34.9, "dia": 12, "plano": "Duo"}]})
        self.assertEqual(S.CORRERIA_USAGE["ultimo"]["nome"], "assinaturas")
        r = json.loads(S.use_tool({"nome": "gastos_mes", "argumentos": {}, "cliente": "CorrerIA"})["texto"])
        self.assertEqual(sorted(r), ["categorias", "mes", "total"])

    def test_1_106_agora_nao_conta_como_uso(self):
        S.CORRERIA_USAGE["ultimo"] = None
        r = json.loads(S.use_tool({"nome": "agora", "argumentos": {}, "cliente": "CorrerIA"})["texto"])
        self.assertEqual((sorted(r), S.CORRERIA_USAGE["ultimo"]), (["linhas", "total"], None), "o Agora do CorrerIA pede a cada minuto")

    def test_1_105_dispensar_dica(self):
        use = lambda **a: S.use_tool({"nome": "dispensar_dica", "argumentos": a, "cliente": "CorrerIA"})["texto"]  # noqa: E731
        are_valid = [{"id": "anual:filmes", "nome": "Filmes Mais", "real": 50}, {"id": "anual:musica", "nome": "Música Já", "real": 30}]
        with mock.patch.object(S, "valid_tips", return_value=are_valid):
            for args, part in (({}, "Diga a assinatura da dica. As dicas: Filmes Mais, Música Já."), ({"assinatura": "Jogos"}, "Dica não encontrada: Jogos"),
                                ({"voltar_todas": True}, "Nenhuma dica foi dispensada")):
                with self.assertRaises(ValueError) as cm:
                    use(**args)
                self.assertIn(part, str(cm.exception))
            rev = S.load()["rev"]
            self.assertEqual(use(assinatura="filmes"), "Dica dispensada: Filmes Mais.")
            self.assertEqual(use(assinatura="Música Já"), "Dica dispensada: Música Já.")
        d = S.load()
        self.assertEqual((d["ajustes"]["dicas_fora"], d["rev"]), (["anual:filmes", "anual:musica"], rev + 2))
        self.assertEqual(use(voltar_todas=True), "2 dicas voltaram.")
        self.assertEqual((S.load()["ajustes"]["dicas_fora"], S.CORRERIA_USAGE["ultimo"]["nome"]), ([], "dispensar_dica"))

    def test_1_104_conferir_agora_e_backup(self):
        use = lambda name, **a: S.use_tool({"nome": name, "argumentos": a, "cliente": "CorrerIA"})["texto"]  # noqa: E731
        t = use("fazer_backup")
        self.assertRegex(t, r"^Backup salvo em share/gerencia/gerencia-[\w\-]+\.zip\.$")
        self.assertTrue(os.path.isfile(os.path.join(S.SHARE_DIR, t.split("/")[-1][:-1])))
        self.assertEqual(S.CORRERIA_USAGE["ultimo"]["nome"], "fazer_backup")
        # A chave Criar backup sozinho, sem fazer um agora
        with mock.patch.object(S.threading, "Thread"):
            self.assertEqual(use("fazer_backup", sozinho=False), "Criar backup sozinho: desligado.")
            self.assertFalse(S.load()["ajustes"]["backup_auto"])
            self.assertIn("ligado. Um por semana", use("fazer_backup", sozinho=True))
        self.assertTrue(S.load()["ajustes"]["backup_auto"])
        for the_what, part in (("tudo", "o_que: dicas"), ("cotacoes", "não estão ligadas")):
            with self.assertRaises(ValueError) as cm:
                use("conferir_agora", o_que=the_what)
            self.assertIn(part, str(cm.exception))
        calls = []
        with mock.patch.object(S, "is_ai_enabled", return_value=True), mock.patch.object(S, "promos_on", return_value=True), \
                mock.patch.object(S, "start_check", side_effect=lambda **k: calls.append(("dicas", k))), \
                mock.patch.object(S, "start_opportunities", side_effect=lambda **k: calls.append(("oport", k)) or False), \
                mock.patch.object(S, "start_promos", side_effect=lambda **k: calls.append(("promos", k))):
            self.assertEqual(use("conferir_agora", o_que="dicas"), "Conferindo os preços das assinaturas agora. Depois, veja em gerencia_dicas.")
            self.assertEqual(use("conferir_agora", o_que="oportunidades"), "Já está conferindo as oportunidades. Depois, veja em gerencia_oportunidades.")
            self.assertIn("Conferindo as promoções", use("conferir_agora", o_que="promocoes"))
        self.assertEqual(calls, [("dicas", {"force": True, "manual": True}), ("oport", {"force": True, "manual": True}), ("promos", {"force": True})])
        self.assertEqual(S.CORRERIA_USAGE["ultimo"]["nome"], "conferir_agora")
        with mock.patch.object(S, "is_ai_enabled", return_value=False):
            with self.assertRaises(ValueError) as cm:
                use("conferir_agora", o_que="dicas")
            self.assertIn("A IA está desligada", str(cm.exception))
        with mock.patch.object(S, "is_ai_enabled", return_value=True), mock.patch.object(S, "yearly_tips_on", return_value=False), mock.patch.object(S, "start_check") as check:
            with self.assertRaisesRegex(ValueError, "As dicas de economia estão desligadas"):  # como o botão da tela: nem chama a IA
                use("conferir_agora", o_que="dicas")
            check.assert_not_called()
        with mock.patch.object(S, "is_ai_enabled", return_value=True), mock.patch.object(S, "promos_on", return_value=False):
            with self.assertRaises(ValueError) as cm:
                use("conferir_agora", o_que="promocoes")
            self.assertIn("estão desligadas", str(cm.exception))
        with mock.patch.object(S, "_brapi_read", return_value={"token": "abc"}):
            with self.assertRaises(ValueError) as cm:
                use("conferir_agora", o_que="cotacoes")
            self.assertIn("Nenhum investimento tem código", str(cm.exception))
            done = threading.Event()
            with mock.patch.object(S.stock_quotes, "papers", return_value=["ABCD3"]), mock.patch.object(S, "quotes_without_error", side_effect=done.set):
                self.assertIn("Buscando as cotações agora", use("conferir_agora", o_que="cotacoes"))
                self.assertTrue(done.wait(5))
        with mock.patch.object(S, "email_search", return_value={}) as ep:
            self.assertIn("Procurando faturas no e-mail agora", use("conferir_agora", o_que="faturas"))
            ep.assert_called_once()

    def test_o_pdf_com_senha_nao_leva_junto_a_foto_lida(self):
        """A foto e o PDF na mesma mensagem: com o PDF trancado, o que a IA já tinha lido da foto se perdia, sem ninguém dizer."""
        photo, pdf = ({"nome": name, "b64": base64.b64encode(b).decode()} for name, b in (("nota.png", b"\x89PNG\r\n\x1a\n" + b"0" * 64), ("fatura.pdf", b"%PDF-1.4 x")))

        def read(c):
            if "anexo" in c:
                raise S.PdfPasswordError("Este PDF tem senha.")
            return {"lancamentos": [{"descricao": "Feira", "valor": 30, "tipo": "despesa"}], "investimentos": []}
        locked = "Não li fatura.pdf: ele tem senha, e nenhuma das senhas cadastradas abre."
        with mock.patch.object(S, "ai_read", side_effect=read):
            t = S.use_tool({"nome": "ler_arquivo", "argumentos": {}, "anexos": [photo, pdf]})["texto"]
            self.assertIn("Feira", t)
            self.assertIn(locked, t)
            t = S.correria_conversation({"texto": "", "anexos": [photo, pdf], "pessoa": {"nome": "Ana"}})["resposta"]
        self.assertIn("- Feira: R$ 30,00", t)
        self.assertIn(locked, t)
        it = next(x for x in S.read_emails()["itens"] if x["origem"] == "whatsapp")
        self.assertEqual([x["descricao"] for x in it["resultado"]["lancamentos"]], ["Feira"])
        self.assertIn(locked, it["resultado"]["faltou"])
        with mock.patch.object(S, "ai_read", return_value={"lancamentos": [{"descricao": "Feira", "valor": 30}], "faltou": "A IA não conseguiu ler tudo."}):
            self.assertIn("A IA não conseguiu ler tudo.", S.correria_conversation({"texto": "", "anexos": [photo]})["resposta"])

    def test_o_tesouro_lido_e_sem_ler(self):
        S.oport_write({})
        t = S.use_tool({"nome": "oportunidades", "argumentos": {}, "cliente": "CorrerIA"})["texto"]
        self.assertIn("O Tesouro Direto ainda não foi lido", t)
        S.oport_write({"tesouro": {"titulos": [S.rate_opportunities.title("Tesouro Prefixado 2031", "pre", 14.2, "2031-01-01", 30)], "em": S.now_iso()}})
        t = S.use_tool({"nome": "oportunidades", "argumentos": {"so_as_que_passam": False}, "cliente": "CorrerIA"})["texto"]
        self.assertIn("Tesouro Prefixado 2031: 14,20% ao ano", t)
        self.assertNotIn("ainda não foi lido", t)
        self.assertEqual(S.CORRERIA_USAGE["ultimo"]["nome"], "oportunidades")
        # A foto da conversa lida pela IA daqui (simulada), sem gravar: os lançamentos ou os benefícios
        photo = {"tipo": "image/png", "nome": "print.png", "b64": base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 64).decode()}
        rev = S.load()["rev"]
        t = S.use_tool({"nome": "ler_arquivo", "argumentos": {"o_que": "beneficios"}, "anexo": photo, "cliente": "CorrerIA"})["texto"]
        self.assertIn("Benefícios lidos do arquivo (nada foi cadastrado", t)
        self.assertIn("[tipo ", t)
        t = S.use_tool({"nome": "ler_arquivo", "argumentos": {}, "anexo": photo, "cliente": "CorrerIA"})["texto"]
        self.assertTrue(t.startswith("Lido do arquivo") or t.startswith("Não há gastos"), t)
        self.assertEqual((S.load()["rev"], S.CORRERIA_USAGE["ultimo"]["nome"]), (rev, "ler_arquivo"), "nada gravado")
        for body, part in (({"argumentos": {}}, "Não veio arquivo"), ({"argumentos": {"o_que": "tudo"}, "anexo": photo}, "o_que"),
                             ({"argumentos": {}, "anexo": {"b64": "@@"}}, "inválido")):
            with self.assertRaises(ValueError) as cm:
                S.use_tool(dict(body, nome="ler_arquivo", cliente="CorrerIA"))
            self.assertIn(part, str(cm.exception))
        with mock.patch.object(S, "benefits_read", side_effect=ValueError("A IA não achou benefícios nem oportunidades aqui.")):
            self.assertEqual(S.use_tool({"nome": "ler_arquivo", "argumentos": {"o_que": "beneficios"}, "anexo": photo})["texto"], "A IA não achou benefícios no arquivo.")
        with mock.patch.object(S, "benefits_read", side_effect=ValueError("A IA está desligada.")), self.assertRaisesRegex(ValueError, "desligada"):
            S.use_tool({"nome": "ler_arquivo", "argumentos": {"o_que": "beneficios"}, "anexo": photo})
        with mock.patch.object(S, "ai_read", side_effect=S.PdfPasswordError("x")), self.assertRaisesRegex(ValueError, "tem senha"):
            S.use_tool({"nome": "ler_arquivo", "argumentos": {}, "anexo": photo})
        # Todas as fotos e os PDFs da mensagem; as fotos numa leitura, cada PDF na dele, e o que a IA achou somado
        pdf = {"tipo": "application/pdf", "nome": "fatura.pdf", "b64": base64.b64encode(b"%PDF-1.4 x").decode()}
        read_set = iter([{"lancamentos": [{"descricao": "Padaria", "valor": 12}, {"descricao": "Feira", "valor": 30}], "modo": "caixa"},
                      {"lancamentos": [{"descricao": "Luz", "valor": 150}], "investimentos": [], "modo": "caixa"}])
        with mock.patch.object(S, "ai_read", side_effect=lambda c: next(read_set)) as il:
            t = S.use_tool({"nome": "ler_arquivo", "argumentos": {}, "anexo": pdf, "anexos": [photo, photo, pdf, {"b64": ""}]})["texto"]
        self.assertEqual([(len(c.args[0].get("anexos") or []), "anexo" in c.args[0]) for c in il.call_args_list], [(2, False), (0, True)])
        self.assertEqual(il.call_args_list[1].args[0]["nome_arquivo"], "fatura.pdf")
        for name in ("Padaria", "Feira", "Luz"):
            self.assertIn(name, t)
        with mock.patch.object(S, "benefits_read", side_effect=[{"beneficios": [{"nome": "Vale", "tipo": "saldo", "total": 27}]}, ValueError("A IA inventou benefícios que não estão no texto, e o GerencIA não aceitou.")]):
            t = S.use_tool({"nome": "ler_arquivo", "argumentos": {"o_que": "beneficios"}, "anexos": [photo, pdf]})["texto"]
        self.assertIn("- Vale: R$ 27,00", t)
        self.assertNotIn("Não li", t, "um PDF sem benefícios não é um PDF que não abriu")
        # As dicas de economia, sem conferir nada agora
        with mock.patch.object(S, "start_check", side_effect=AssertionError("não confere")):
            t = S.use_tool({"nome": "dicas", "argumentos": {}, "cliente": "CorrerIA"})["texto"]
        self.assertTrue("não achou assinaturas" in t or "dica" in t, t)
        self.assertEqual(S.CORRERIA_USAGE["ultimo"]["nome"], "dicas")
