"""Cada endereço do servidor leva o pedido certo para a parte certa, sem abrir uma porta: o que a tela pede, o que os outros módulos mandam, e a gravação da casa. Casa
inventada (Ana, Banco Sol), hoje 20/06/2026."""
import os
import unittest
from datetime import date, timedelta
from unittest import mock

from tests.base import import_server
S = import_server()
import server  # noqa: E402
from helpers import pdf_passwords  # noqa: E402
from reports import charts  # noqa: E402
import settings  # noqa: E402


class Asked(unittest.TestCase):
    def setUp(self):
        self.home = {**S.empty(), "rev": 7}
        self.saved, self.started, self.seen = [], [], []
        for thing, name, new in ((server.store, "load", lambda: self.home), (server.store, "read_correctly", lambda: self.home), (server.store, "save", lambda d, **k: self.saved.append(d["rev"])), (server.store, "with_notice", lambda d: d),
                                 (server.store, "store_version", lambda *a, **k: None), (server.apps, "publish_if_changed", lambda *a: None), (server.apps, "published_before", lambda d: None), (settings, "log", lambda *a: None),
                                 (server.threading, "Thread", lambda target=None, **k: mock.Mock(start=lambda: self.started.append(target)))):
            self.put(thing, name, new)

    def put(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def watch(self, thing, name, answer=None):
        """A parte que recebe o pedido: anota o que chegou a ela."""
        self.put(thing, name, lambda *a, **k: self.seen.append((name, *a, *k.values())) or answer)

    def ask(self, method, path, body=None, refuses=(), headers=None):
        """A resposta (o código e o corpo) e, nos arquivos, o nome."""
        sent = []
        r = object.__new__(server.Handler)
        r.path, r.headers, r.client_address, r.command = path, headers or {}, ("127.0.0.1", 1), method
        r.is_allowed, r.json_body, r.who_uses = lambda: True, lambda: body, lambda: self.who
        r.body = lambda n=0, **k: self.seen.append(("body", n)) or b"bytes"
        r.submit = lambda code, body, kind="", extra=None: sent.append((code, body))
        r.download = lambda raw, kind, name: sent.append((200, name))
        r.refused = lambda action, read_body=False: action in refuses and not sent.append((403, action))
        getattr(r, "do_" + method)()
        return sent[0]

    who = "Ana"


class Screen(Asked):
    def test_who_is_using_it(self):
        for who in ("Ana", ""):
            self.who = who
            self.assertEqual(self.ask("GET", "/api/state")[1]["usuario"], who or None)
            self.watch(server.conversation, "chat_send", {})
            self.ask("POST", "/api/chat", {"texto": "oi"})
            self.assertEqual(self.seen.pop()[2], who or None)

    def test_the_period_of_the_bills(self):
        """Sem dizer: de 31 dias atrás a 62 dias adiante."""
        self.watch(server.shared_data, "list_items", {"contas": []})
        self.ask("GET", "/api/integracao/contas")
        self.ask("GET", "/api/integracao/contas?de=2026-06-01&ate=2026-06-30")
        today = date.today()
        self.assertEqual([x[2:4] for x in self.seen], [(today - timedelta(days=31), today + timedelta(days=62)), (date(2026, 6, 1), date(2026, 6, 30))])

    def test_a_photo(self):
        os.makedirs(settings.PHOTOS, exist_ok=True)
        name = "20260620-101010-abcdef.jpg"
        for file, there in ((name, True), ("torta.jpg", True), ("20260620-101010-aaaaaa.jpg", False)):
            path = os.path.join(settings.PHOTOS, file)
            if there:
                with open(path, "wb") as f:
                    f.write(b"foto")
                self.addCleanup(os.remove, path)
            self.assertEqual(self.ask("GET", "/fotos/" + file)[0], 200 if file == name else 404, file)

    def test_the_official_banks(self):
        self.put(server.brasilapi, "ITEM_LIST", [{"codigo": "998", "nome": "Banco Sol", "compe": True}])
        bank = self.ask("GET", "/api/bancos/lista")[1]["bancos"][0]
        self.assertEqual((bank["codigo"], bank["nome"], bank["ispb"]), ("998", "Banco Sol", ""))

    def test_the_bill_of_an_email(self):
        self.watch(server.bill_emails, "email_pdf_b64", {})
        self.watch(server.bill_emails, "email_pdf_file", (b"", "", ""))
        for address in ("/api/emails/pdf", "/api/emails/arquivo"):
            self.ask("GET", address + "?id=abc")
            self.ask("GET", address)
        self.assertEqual([x[1] for x in self.seen], ["abc", "", "abc", ""])

    def test_what_each_report_is_asked(self):
        """O tema, a parte, o detalhe, as horas, a largura e o que mostrar chegam ao Relatório; sem eles, o de sempre."""
        for module, name in ((server.wealth, "generate_report_pdf"), (server.wealth, "generate_report"), (server.opportunities, "generate_ob_report_pdf"), (server.opportunities, "generate_ob_report"), (charts, "generate_charts_report_pdf"), (charts, "generate_charts_report")):
            self.watch(module, name, b"")
        self.put(server.wealth, "assets_report", lambda d: "bens")
        self.put(server.card_limit, "read_usage", lambda: "uso")
        self.put(charts, "_tax_year", lambda q: "ano")
        for path, plain, asked, full in (
                ("/relatorio.pdf", ("bens", False, "Ana"), "detalhar=1", ("bens", True, "Ana")),
                ("/relatorio", (None, "bens", False, "Ana", False), "tema=escuro&detalhar=1&parte=1", ("escuro", "bens", True, "Ana", True)),
                ("/relatorio-oportunidades.pdf", ("tudo",), "mostrar=beneficios", ("beneficios",)),
                ("/relatorio-oportunidades", (None, "tudo", False), "tema=escuro&mostrar=beneficios&parte=1", ("escuro", "beneficios", True)),
                ("/relatorio-graficos.pdf", ("uso", False, "ano"), "horas=1", ("uso", True, "ano")),
                ("/relatorio-graficos", (None, False, "uso", False, None, "ano"), "tema=escuro&parte=1&horas=1&larg=900", ("escuro", True, "uso", True, "900", "ano"))):
            for query, want in (("", plain), ("?" + asked, full)):
                self.assertEqual(self.ask("GET", path + query)[0], 200)
                self.assertEqual(self.seen.pop()[2:], want, path + query)


class Changes(Asked):
    def test_only_what_changes_a_key_asks_who_it_is(self):
        """Usar o que já está guardado é de todos; um campo a mais, o pedido inteiro é de quem administra."""
        for module, name in ((server.bill_emails, "box_change"), (server.quotes, "change_quotes"), (server.fund_quotas, "change"), (server.open_finance, "banks_change")):
            self.watch(module, name, {})
        for path, body, free in (("/api/cotacoes", {"atualizar": True}, True), ("/api/cotacoes", {"chave": "x"}, False), ("/api/cotacoes", {"atualizar": True, "chave": "x"}, False), ("/api/cotacoes", {}, False),
                                 ("/api/fundos", {"procurar": "x"}, True), ("/api/bancos", {"atualizar": True, "conta": "c", "on": True}, True), ("/api/emails/conta", {"senha": "x"}, False)):
            self.assertEqual(self.ask("POST", path, body, refuses=("chaves",))[0], 200 if free else 403, (path, body))
            self.assertEqual(self.ask("POST", path, body)[0], 200, "quem administra muda tudo")
        self.assertFalse(server.touches_keys("/api/pix", {"chave": "x"}), "o que não é chave da casa")

    def test_starting_over_asks_who_it_is(self):
        self.put(server.backup, "reset_extras", lambda: None)
        for body, code in (({"rev": 7, "zerar": True}, 403), ({"rev": 7}, 200)):
            self.assertEqual(self.ask("PUT", "/api/state", body, refuses=("zerar",))[0], code)
        self.assertEqual(self.ask("PUT", "/api/state", {"rev": 7, "zerar": True})[0], 200)

    def test_what_is_told_by_its_number(self):
        for module, name in ((server.bill_emails, "email_read_later"), (server.bill_emails, "email_rest"), (pdf_passwords, "delete_password")):
            self.watch(module, name)
        self.put(server.bill_emails, "emails_state", lambda **k: {})
        self.put(server.conversation, "CHAT", mock.Mock(mark=lambda id, *a: self.seen.append(("mark", id)), view=lambda m: {}))
        for path in ("/api/emails/ler", "/api/emails/resto", "/api/senhas/apagar", "/api/chat/acao"):
            self.ask("POST", path, {"id": "abc"})
            self.ask("POST", path, {})
        self.assertEqual([x[1] for x in self.seen], ["abc", ""] * 4)

    def test_the_offers_when_they_are_off(self):
        self.watch(server.investment_offers, "start_opportunities", True)
        for on in (True, False):
            self.put(server.investment_offers, "oport_on", lambda d=None, on=on: on)
            self.put(server.investment_offers, "oport_state", lambda *a, **k: {})
            self.assertEqual(self.ask("POST", "/api/oportunidades/conferir", {})[0], 200 if on else 400)

    def test_the_file_that_comes_in_parts(self):
        self.watch(server.imports, "in_parts", {"ok": True})
        self.watch(server.store, "with_notice", {"aviso": True})
        self.ask("POST", "/api/importar/parte?id=u1&de=5")
        self.ask("POST", "/api/importar/parte?id=u1&de=x")
        self.assertEqual(self.seen, [("body", 16 * 1024 * 1024), ("in_parts", "parte", {"id": "u1", "de": "5"}, b"bytes"), ("body", 16 * 1024 * 1024), ("in_parts", "parte", {"id": "u1", "de": -1}, b"bytes")])
        self.seen.clear()
        for action in ("comecar", "fim", "desistir"):
            answer = self.ask("POST", "/api/importar/" + action, {"id": "u1"})[1]
            self.assertEqual(answer, {"aviso": True} if action == "fim" else {"ok": True}, action)

    def test_each_address_has_its_own_part(self):
        self.watch(server.whatsapp, "correria_conversation", {"de": "conversa"})
        self.watch(server.tools, "use_tool", {"de": "ferramenta"})
        self.put(server.Handler, "restore", lambda r, name: r.submit(200, {"de": "versão", "nome": name}))
        self.assertEqual([self.ask("POST", p, {"nome": "v"})[1].get("de") for p in ("/api/integracao/conversa", "/api/integracao/ferramentas", "/api/versoes/restaurar", "/api/nada")], ["conversa", "ferramenta", "versão", None])

    def test_the_indexes_by_hand(self):
        for body, ok in (({"cdi": 199.5}, True), ({"cdi": -49.5}, True), ({"cdi": 200}, False), ({"cdi": -50}, False)):
            self.assertEqual(self.ask("PUT", "/api/indices", body)[0], 200 if ok else 400, body)
        self.home["indices"].update(cdi=10.5, fonte="bcb", auto=True)
        self.ask("PUT", "/api/indices", {"cdi": 10.5})
        self.assertEqual((self.home["indices"]["fonte"], self.home["indices"]["auto"]), ("bcb", True), "o mesmo número não vira o da pessoa")
        self.ask("PUT", "/api/indices", {"cdi": 11})
        self.assertEqual((self.home["indices"]["fonte"], self.home["indices"]["auto"], self.home["indices"]["cdi"]), ("manual", False, 11))


class Saving(Asked):
    """A gravação da casa: o número dela sobe de um em um, e o mesmo pedido não grava duas vezes."""

    def test_the_number_of_each_save(self):
        self.assertEqual(self.ask("PUT", "/api/state", {"rev": 7})[1]["rev"], 8)
        for rev, code in ((6, 409), (8, 409), (None, 400), (True, 400), ([7], 400), ("x", 400), ("7", 200), (7.0, 200)):
            self.assertEqual(self.ask("PUT", "/api/state", {"rev": rev})[0], code, rev)
        self.assertEqual(self.saved, [8, 8, 8])

    def test_the_same_request_twice(self):
        answer = self.ask("PUT", "/api/state", {"rev": 7, "pedido": "p2"})[1]
        self.assertEqual(answer["pedidos"], ["p2"])
        self.home["pedidos"] = ["p1"]
        answer = self.ask("PUT", "/api/state", {"rev": 7, "pedido": "p2"})[1]
        self.assertEqual(answer["pedidos"], ["p1", "p2"])
        self.home["pedidos"] = ["p1"]
        self.saved.clear()
        self.assertEqual(self.ask("PUT", "/api/state", {"rev": 3, "pedido": "p1"})[0], 200, "já tinha gravado: não é conflito")
        self.assertEqual(self.ask("PUT", "/api/state", {"rev": 3, "pedido": ["p1"]})[0], 409)
        self.assertEqual(self.saved, [])

    def test_the_history_only_when_asked(self):
        point = {"d": "2026-06-01", "meu": 5}
        for body, kept in (({"historico": [point]}, []), ({"historico": [point], "substituir_historico": True}, ["2026-06-01"]), ({"historico": "torto", "substituir_historico": True}, [])):
            self.home["historico"] = []
            self.assertEqual([h["d"] for h in self.ask("PUT", "/api/state", {"rev": 7, **body})[1]["historico"] if h["d"] != date.today().isoformat()], kept)

    def test_the_backup_that_was_turned_on(self):
        on = lambda v: {**S.empty()["ajustes"], "backup_auto": v}  # noqa: E731
        for before, after, runs in ((False, True, 1), (True, True, 0), (False, False, 0), (True, False, 0)):
            self.home["ajustes"], self.started[:] = on(before), []
            self.ask("PUT", "/api/state", {"rev": 7, "ajustes": on(after)})
            self.assertEqual(len(self.started), runs, (before, after))


class OtherModules(Asked):
    """O que o CronologIA e o InventarIA mandam."""

    def test_what_each_action_does(self):
        self.put(server.apps.CONNECTION, "last", {"app": "CronologIA"})
        for module, name, answer in ((server.split_purchase, "new_one", {"id": "compra:1"}), (server.split_purchase, "remove", None), (server.shared_data, "new_one", "n1"), (server.piggy_bank, "receive", {"id": "p1"}), (server.shared_data, "pay", None)):
            self.put(module, name, lambda *a, tag=(module.__name__.split(".")[-1], name), answer=answer, **k: self.seen.append((*tag, *a[1:2], k.get("paid"))) or answer)
        for action, body, want in (("nova", {"partes": []}, ("split_purchase", "new_one", {"partes": []}, None)), ("nova", {"valor": 5}, ("shared_data", "new_one", {"valor": 5}, None)), ("desfazer", {"id": "compra:77"}, ("split_purchase", "remove", "77", None)),
                                   ("desfazer", {"id": "a"}, ("shared_data", "pay", "a", False)), ("desfazer", {}, ("shared_data", "pay", None, False)), ("pagar", {"id": "compra:77"}, ("shared_data", "pay", "compra:77", True)), ("pagar", {"id": "a", "partes": []}, ("shared_data", "pay", "a", True)),
                                   ("cofrinho", {"valor": 5}, ("piggy_bank", "receive", {"valor": 5}, None))):
            self.home["rev"] = 7
            self.ask("POST", "/api/integracao/" + action, body)
            self.assertEqual((self.seen.pop(), self.saved.pop()), (want, 8), (action, body))

    def test_the_key_and_the_option_at_once(self):
        """Com a opção desligada ou com a chave errada, não entra."""
        for path, connection in (("/api/integracao/ferramentas", server.apps.CORRERIA), ("/api/integracao/conversa", server.apps.CORRERIA), ("/api/integracao/contas", server.apps.CONNECTION)):
            for on, key in ((True, True), (True, False), (False, True)):
                r, codes = object.__new__(server.Handler), []
                r.path, r.headers, r.client_address, r.submit = path, {}, ("10.0.0.9", 1), lambda code, body, codes=codes: codes.append(code)
                with mock.patch.object(server.apps, "is_enabled", lambda c, option, on=on: on), mock.patch.object(connection, "authorized", lambda headers, key=key, **k: key):
                    self.assertEqual((bool(r.is_allowed()), codes), (on and key, [] if on and key else [401]), (path, on, key))


if __name__ == "__main__":
    unittest.main()
