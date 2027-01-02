"""O que vai e vem do CorrerIA e do GerencIA, a nota no e-mail, o sensor do Uso da IA e o parecer dos consumíveis, no limite de cada regra. Casa de
teste, hoje 04/11/2026; nenhum pedido sai do computador."""
import io
import json
import unittest
import urllib.error
import urllib.request
from unittest import mock

from _boot import UnitBase

from ai import usage
from data import files
from integrations import apps, correria_browser, gerencia, home_assistant
from services import email_receipt, opinion
import settings

PDF = b"%PDF-1.4\n% nota inventada\n%%EOF\n"
MUTED = "O CorrerIA não respondeu"


class _Answer(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def http_error(code, body=b""):
    return urllib.error.HTTPError("http://casa", code, "erro", {}, io.BytesIO(body))


class Correria(UnitBase):
    def setUp(self):
        super().setUp()
        self.log = []
        for p in (mock.patch.object(apps, "correria_enabled", lambda: True), mock.patch.object(settings.log, "warning", lambda t, *a: self.log.append(t % a)),
                  mock.patch.object(apps.CORRERIA, "key", lambda: "chave")):
            p.start()
            self.addCleanup(p.stop)

    def info(self, d):
        with mock.patch.object(files, "read_json_ok", lambda *a: d):
            return correria_browser.correria_chrome_info()

    def call(self, *answers, method="GET"):
        self.log.clear()
        with mock.patch.object(correria_browser, "correria_chrome_info", lambda: {"url": "http://a", "ip_url": "http://b"}), \
                mock.patch.object(urllib.request, "urlopen", side_effect=answers):
            return correria_browser.correria_chrome_call(method, "/x")

    def refused(self, *answers, **k):
        with self.assertRaises(settings.ApiError) as e:
            self.call(*answers, **k)
        return e.exception

    def test_the_file_of_the_correria(self):
        """Sem o arquivo, com ele torto ou sem endereço nenhum, não há CorrerIA; um dos dois endereços basta."""
        self.assertEqual([self.info(d) for d in (None, [1], "x", {}, {"tela": "/y"})], [None] * 5)
        self.assertEqual([bool(self.info(d)) for d in ({"url": "http://a"}, {"ip_url": "http://b"})], [True, True])

    def test_what_the_correria_refused(self):
        """A recusa (400 a 499) passa como veio; um erro dele (500) vira 502. Sem dizer por quê, fica no Registro."""
        for code, want in ((400, 400), (499, 499), (500, 502), (399, 502)):
            e = self.refused(http_error(code, '{"erro": "Não achei."}'.encode()))
            self.assertEqual((e.status, e.msg, self.log), (want, "Não achei.", []))
        self.assertEqual(self.refused(http_error(404)).msg, "O CorrerIA recusou o pedido. Tente de novo.")
        self.assertEqual(self.log, ["CorrerIA: respondeu 404 em /x"])

    def test_why_it_did_not_answer(self):
        """Os dois endereços sem resposta: o motivo do último fica no erro técnico, só para o Registro."""
        e = self.refused(urllib.error.URLError("um"), urllib.error.URLError("dois"))
        self.assertEqual((e.status, e.technical), (503, "dois"))
        self.assertIn(MUTED, e.msg)
        self.assertEqual(self.log, ["CorrerIA: não atendeu em /x (dois)"])


class Gerencia(UnitBase):
    def options(self, answer, info=True):
        with mock.patch.object(correria_browser, "correria_chrome_info", lambda: {"url": "http://a"} if info else None), \
                mock.patch.object(correria_browser, "correria_chrome_call", lambda *a, **k: answer):
            return gerencia._gerencia_options()

    def test_the_accounts_for_the_expense(self):
        """As contas e as categorias só com o GerencIA ligado."""
        off = {"ligado": False, "contas": [], "categorias": []}
        on = {"ligado": True, "contas": [{"id": "1"}], "categorias": ["Casa"]}
        self.assertEqual(self.options(on), on)
        self.assertEqual([self.options({**on, "ligado": False}), self.options([1]), self.options(on, info=False)], [off] * 3)

    def test_the_money_of_a_sale(self):
        """O recebimento só entrou se o GerencIA disse ok; guarda o número que ele deu."""
        link = {"recebimentos": "/r", "chave": "k", "url": "http://a"}
        sold = {"name": "TV", "soldValue": 10, "soldAt": "2026-11-01"}
        send = lambda *answers: mock.patch.object(urllib.request, "build_opener", lambda *a: mock.Mock(open=mock.Mock(  # noqa: E731
            side_effect=[_Answer(json.dumps(x).encode()) for x in answers])))
        with mock.patch.object(gerencia, "gerencia_receives", lambda: link):
            with send({"ok": True, "id": "r-7"}):
                self.assertEqual(gerencia.gerencia_receive(sold), "r-7")
            with send({"ok": True}):
                self.assertEqual(gerencia.gerencia_receive(sold), "")
            for bad in ({"ok": False}, [1]):
                with send(bad):
                    self.assertApiError(502, gerencia.gerencia_receive, sold)


class Email(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings["anexos"] = True
        self.sent, self.read = [], []

    def grab(self, email="m1", pdfs=(), xml=()):
        found = {"pdf": [("nota.pdf", x) for x in pdfs], "xml": [("nota.xml", x) for x in xml]}
        call = lambda _m, _r, body, _w: self.sent.append(body) or {"texto": "Total R$ 10"}  # noqa: E731
        with mock.patch.object(email_receipt, "_invoice_item", lambda iid: dict(self.store.item(iid))), mock.patch.object(email_receipt.requests, "ai_enabled", lambda: True), \
                mock.patch.object(email_receipt.receipt_mail, "files", lambda r, kind: found[kind]), mock.patch.object(correria_browser, "correria_chrome_call", call), \
                mock.patch.object(email_receipt.receipt_mail, "do_xml", lambda *a: {"valor": 50}), \
                mock.patch.object(email_receipt, "invoice_read_text", lambda it, text: self.read.append(text) or {"valor": 10}):
            return email_receipt.invoice_grab("sal-007", "person.ana", email)

    def test_which_email(self):
        """O pedido leva o e-mail escolhido."""
        self.grab("m1")
        self.grab(None)
        self.assertEqual([b["email"] for b in self.sent], ["m1", ""])

    def test_when_the_ai_reads_the_email(self):
        """A IA só lê o texto do e-mail quando ele não traz nem o PDF nem o valor na nota em XML."""
        for k, times, value in (({}, 1, 10), ({"pdfs": [PDF]}, 0, None), ({"xml": [b"<x/>"]}, 0, 50)):
            self.read.clear()
            out = self.grab(**k)
            self.assertEqual((len(self.read), out["sugestoes"].get("valor")), (times, value), k)


class Usage(UnitBase):
    def test_the_register_says_it_once_a_day(self):
        """O sensor do Uso da IA que não vai é dito no Registro uma vez por dia."""
        log = []
        with mock.patch.object(settings, "SUPERVISOR_TOKEN", "x"), mock.patch.object(usage.enabled, "sensors_enabled", lambda: True), \
                mock.patch.object(usage.requests, "ai_enabled", lambda: True), mock.patch.object(settings.log, "info", lambda t, *a: log.append(t % a)), \
                mock.patch.object(home_assistant, "ha_request", side_effect=settings.ApiError(502, "fora do ar")):
            usage.publish_usage_sensor()
            first = len(log)
            usage.publish_usage_sensor()
        self.assertEqual((first, len(log)), (1, 1))


class Opinion(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(consumiveis=True, ai=True)
        area = self.store.create_room({"kind": "consumiveis"})["id"]
        self.cat, self.other = self.store.create_items([{"room": area, "name": "Sabão Lua", "cat": "c-limpeza"}, {"room": area, "name": "Vela"}], "Ana")

    def test_the_category_in_the_request(self):
        """O pedido diz a categoria, menos quando é Outros ou não há."""
        name = self.store.cons_cat_map()["c-limpeza"]
        self.assertIn(f"\nCategoria: {name}\n", opinion.par_prompt(self.cat))
        for it in (self.other, {"name": "Vela", "cat": "sumiu"}):
            self.assertNotIn("Categoria:", opinion.par_prompt(it))

    def test_the_note_goes_from_one_to_five(self):
        """O 1 e o 5 valem; fora deles, sem nota."""
        self.assertEqual([opinion.par_clean({"nota": n})["nota"] for n in (1, 5, 0.5, 5.5)], [1, 5, None, None])

    def test_with_the_home_assistant(self):
        """Com o Home Assistant, avalia; sem ele, diz por quê."""
        with mock.patch.object(opinion, "ai_find_pair", lambda it, e: {"nota": 4, "resumo": "Bom.", "fortes": []}):
            self.assertApiError(503, opinion.rate, self.cat["id"])
            with mock.patch.object(settings, "SUPERVISOR_TOKEN", "x"):
                self.assertEqual(opinion.rate(self.cat["id"])["nota"], 4)

    def test_the_batch_on_the_way(self):
        """A tela mostra só a avaliação de vários que está andando: nem a de um, nem a que acabou, nem a que foi parada."""
        job = {"kind": "par-lote", "stage": "busy", "msg": "1 de 2"}
        for change, want in (({}, "j"), ({"kind": "parecer"}, None), ({"stage": "done"}, None), ({"cancelled": True}, None)):
            with mock.patch.object(opinion.web_pages, "web_jobs", lambda c=change: [("j", {**job, **c})]):
                out = opinion.par_overview()["job"]
            self.assertEqual(out and out["id"], want, change)

    def test_what_left_in_the_middle(self):
        """No meio de vários, o que foi apagado ou saiu dos consumíveis não é avaliado."""
        seen = {}
        with mock.patch.object(settings, "SUPERVISOR_TOKEN", "x"), \
                mock.patch.object(opinion.jobs, "batch", lambda kind, ids, do, *a: seen.update(ids=ids, alive=a[-1]) or {}):
            opinion.par_batch_start({})
        self.assertEqual([bool(seen["alive"](i)) for i in (self.cat["id"], "sumiu", "sal-007")], [True, False, False])


if __name__ == "__main__":
    unittest.main()
