"""O extrato que chega sozinho, pelo Open Finance: a leitura da Pluggy (pluggy.py), o que é novo, a fila do Para conferir, o que já estava lançado,
as ferramentas do CorrerIA e o cartão das Configurações. A Pluggy é de mentira; bancos, pessoas, números e valores inventados."""
import json
import os
import stat
import tempfile
import unittest
from datetime import date, datetime, timedelta
import unittest.mock as mock
from urllib.parse import parse_qs, urlsplit

from tests.base import FakeServer, import_server
S = import_server()
from shared import safe_files  # noqa: E402
from tests.test_integration import data as dados_base  # noqa: E402
from integrations import pluggy as P  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

ID, SECRET = "11111111-1111-4111-8111-111111111111", "pluggy_sk_de_mentira_lume"
MOON, SUN = "aaaaaaaa-0000-4000-8000-000000000001", "aaaaaaaa-0000-4000-8000-000000000002"
ACCOUNT, CARD_ITEM = "cccccccc-0000-4000-8000-000000000001", "cccccccc-0000-4000-8000-000000000002"


def num(n):
    return f"dddddddd-0000-4000-8000-{n:012d}"


def ha(days, time="T00:00:00.000Z"):
    return (date.today() - timedelta(days=days)).isoformat() + time


def tx(n, name, value, days=1, **k):
    return {"id": num(n), "description": name, "amount": value, "date": ha(days), "type": "DEBIT" if value < 0 else "CREDIT", "status": "POSTED", **k}


class FakePluggy(unittest.TestCase):
    def setUp(self):
        self.auth, self.error, self.items, self.tx = 0, {}, {MOON: {"id": MOON, "connector": {"name": "Banco Lua"}, "status": "UPDATED", "executionStatus": "SUCCESS"}}, {}
        self.accounts = {MOON: [{"id": ACCOUNT, "type": "BANK", "subtype": "CHECKING_ACCOUNT", "name": "Conta Lua", "number": "0001/54321-0", "owner": "ANA MARIA"},
                             {"id": CARD_ITEM, "type": "CREDIT", "subtype": "CREDIT_CARD", "name": "Cartão Lua", "number": "1234", "owner": "ANA MARIA"}]}
        self.srv = FakeServer({"/auth": self._auth, "/accounts": self._accounts, "/v2/transactions": self._tx, **{"/items/" + i: self._item for i in (MOON, SUN)}})
        self.addCleanup(self.srv.close)
        p = mock.patch.object(P, "API", self.srv.url)
        p.start()
        self.addCleanup(p.stop)

    def _auth(self, h, body):
        self.auth += 1
        c = json.loads(body)
        if "auth" in self.error:
            return self.error["auth"]
        return (200, {"apiKey": f"k{self.auth}"}) if c == {"clientId": ID, "clientSecret": SECRET} else (401, {"code": 401, "codeDescription": "CLIENT_KEYS_UNAUTHORIZED"})

    def _ok(self, h, which):
        if h.headers.get("X-API-KEY") != f"k{self.auth}":
            return 401, {"code": 401}
        return self.error.get(which)

    def _item(self, h, body):
        i = h.path.split("/")[-1]
        return self._ok(h, "item") or self.error.get(i) or ((200, self.items[i]) if i in self.items else (404, {"code": 404, "codeDescription": "ITEM_NOT_FOUND"}))

    def _accounts(self, h, body):
        return self._ok(h, "contas") or (200, {"results": self.accounts.get(parse_qs(urlsplit(h.path).query)["itemId"][0], [])})

    def _tx(self, h, body):
        q = parse_qs(urlsplit(h.path).query)
        if set(q) - {"accountId", "dateFrom", "dateTo", "after"}:
            return 400, {"code": 400, "codeDescription": "INVALID_PARAMETERS"}
        item_list = [x for x in self.tx.get(q["accountId"][0], []) if q["dateFrom"][0] <= x["date"][:10] <= q["dateTo"][0]]
        n = int((q.get("after") or ["0"])[0])
        return self._ok(h, "tx") or (200, {"results": item_list[n:n + 2], "next": f"?accountId={q['accountId'][0]}&dateFrom={q['dateFrom'][0]}&dateTo={q['dateTo'][0]}&after={n + 2}" if item_list[n + 2:] else None})


class Read(FakePluggy):
    def test_o_dia_no_horario_daqui(self):
        self.assertEqual([P.day(x) for x in ("2026-11-10T00:00:00.000Z", "2026-11-10T01:30:00.000Z", "2026-11-10T03:00:00.000Z", "2026-11-10T22:00:00-03:00", "x", None)],
                         ["2026-11-10", "2026-11-09", "2026-11-10", "2026-11-10", "", ""])

    def row(self, card=False, **t):
        x = P.row({**tx(1, "Padaria Lume", -25.9), **t}, {"cartao": card}, date.today().isoformat())
        return x and (x["nome"], x["valor"])

    def test_o_sinal_da_conta_e_do_cartao(self):
        self.assertEqual(self.row(), ("Padaria Lume", -25.9))
        self.assertEqual(self.row(amount=25.9, type="DEBIT"), ("Padaria Lume", -25.9), "na conta, quem diz é o tipo")
        self.assertEqual(self.row(amount=300, type="CREDIT"), ("Padaria Lume", 300))
        self.assertEqual(self.row(amount=-7, type=None), ("Padaria Lume", -7))
        self.assertEqual(self.row(True, amount=25.9, type="CREDIT"), ("Padaria Lume", -25.9), "no cartão, o gasto vem positivo")
        self.assertEqual(self.row(True, amount=-25.9), ("Padaria Lume", 25.9), "e o estorno, negativo")
        self.assertEqual(self.row(True, amount=10, amountInAccountCurrency=55.5), ("Padaria Lume", -55.5), "a compra de fora, em reais")

    def test_o_que_nao_vem(self):
        for x in ({"amount": 0}, {"date": ha(-3)}, {"date": ""}, {"status": "PENDING"}):
            self.assertIsNone(self.row(**x), x)
        self.assertTrue(self.row(True, status="PENDING"), "no cartão, pendente é a fatura aberta")

    def test_o_nome_e_a_parcela(self):
        page_no = {"payer": {"name": "ANA MARIA", "documentNumber": {"value": "000"}}, "receiver": {"name": "BETO SILVA"}}
        self.assertEqual(self.row(description="Pix enviado", paymentData=page_no), ("Pix enviado · Beto Silva", -25.9))
        self.assertEqual(self.row(description="Transferência recebida|ANA MARIA", type="CREDIT", paymentData=page_no), ("Transferência recebida · ANA MARIA", 25.9), "sem repetir")
        self.assertEqual(self.row(description="", descriptionRaw="PAG BOLETO")[0], "PAG BOLETO")
        self.assertEqual(self.row(description="", paymentData={"receiver": {"name": "Loja Lume"}})[0], "Loja Lume")
        t = tx(1, "Loja Sol", 50, creditCardMetadata={"installmentNumber": 2, "totalInstallments": 6})
        x = P.row(t, {"cartao": True}, date.today().isoformat())
        self.assertEqual((x["parcela_atual"], x["parcelas_total"]), (2, 6))
        t["creditCardMetadata"] = {"installmentNumber": 1, "totalInstallments": 1}
        self.assertEqual(P.row(t, {"cartao": True}, date.today().isoformat())["parcelas_total"], 0)

    def test_as_paginas(self):
        self.tx[ACCOUNT] = [tx(n, f"Loja {n}", -n) for n in range(1, 6)]
        c = P.Client(ID, SECRET)
        self.assertEqual(len(c.entries(ACCOUNT, ha(5)[:10], ha(0)[:10])), 5)
        self.assertEqual((self.auth, len([p for p in self.srv.requests if p[1].startswith("/v2/")])), (1, 3), "uma chave para tudo")
        with mock.patch.object(P, "_http", side_effect=[{"results": [{"id": 1}], "next": "abc="}, {"results": [], "next": ""}]) as h:
            c.entries(ACCOUNT, "2026-11-01", "2026-11-02")
        self.assertIn("after=abc%3D", h.call_args[0][0], "só o cursor")

    def test_a_chave_que_caiu_antes_da_hora(self):
        c = P.Client(ID, SECRET)
        c.connection(MOON)
        self.auth += 5
        self.assertEqual(c.connection(MOON)["id"], MOON)
        self.error["item"] = (403, {"code": 403})
        with self.assertRaises(P.Err) as cm:
            c.connection(MOON)
        self.assertEqual((str(cm.exception), cm.exception.kind), ("A Pluggy não deixou ler.", ""))

    def test_a_chave_vale_o_tempo_que_a_pluggy_quiser(self):
        """Sem um prazo nosso: a mesma chave serve até ela recusar, e aí o GerencIA entra de novo e o pedido sai."""
        c = P.Client(ID, SECRET)
        with mock.patch("time.time", side_effect=lambda t=iter(range(0, 10 ** 9, 86400)): next(t)):
            for _ in range(3):
                c.connection(MOON)
        self.assertEqual(self.auth, 1, "dias depois, a mesma")
        self.auth = 5  # a Pluggy passou a recusar a de antes
        self.assertEqual(c.connection(MOON)["id"], MOON)
        self.assertEqual(self.auth, 6)

    def test_os_erros(self):
        c = P.Client(ID, SECRET)
        for r, sentence, kind in (((401, {"codeDescription": "CLIENT_SECRET_EXPIRED"}), "venceu", "chaves"), ((401, "nada"), "não aceitou", "chaves"),
                               ((429, {"code": 429}), "esperar", ""), ((500, {}), "erro 500", "esta"), ((200, "lixo"), "Sem resposta", ""), ((200, []), "não entendi", ""),
                               ((200, {}), "não aceitou", "chaves")):
            self.error["auth"] = r
            with self.assertRaises(P.Err) as cm:
                c.enter()
            self.assertIn(sentence, str(cm.exception))
            self.assertEqual(cm.exception.kind, kind, r)
        with mock.patch.object(P, "API", "http://127.0.0.1:9"), self.assertRaisesRegex(P.Err, "Sem resposta"):
            c.enter()

    def test_a_conexao_que_parou(self):
        now = datetime(2026, 11, 10)
        for x, to in (({"status": "UPDATED"}, False), ({"status": "LOGIN_ERROR"}, True), ({"status": "WAITING_USER_ACTION"}, True),
                        ({"status": "UPDATED", "executionStatus": "USER_AUTHORIZATION_REVOKED"}, True), ({"consentExpiresAt": "2026-11-09T00:00:00.000Z"}, True),
                        ({"consentExpiresAt": "2027-11-09T00:00:00.000Z", "executionStatus": "SUCCESS"}, False)):
            self.assertEqual(P.needs_sign_in(x, now), to, x)

    def test_o_nome_do_banco(self):
        my_one = {"connector": {"name": "MeuPluggy"}}
        self.assertEqual(P.bank_name({"connector": {"name": "Banco Zeta"}}, []), "Banco Zeta")
        self.assertEqual(P.bank_name(my_one, [{}, {"bankData": {"transferNumber": "341/0001/12345-6"}}]), "Itaú")
        self.assertEqual(P.bank_name(my_one, [{"bankData": {"transferNumber": "x"}}]), "Meu Pluggy")
        self.assertEqual([P.read_account({"id": "1", **x})["nome"] for x in ({"type": "CREDIT"}, {"subtype": "SAVINGS_ACCOUNT"}, {}, {"name": "A", "marketingName": "Lume Ouro"})],
                         ["Cartão", "Poupança", "Conta corrente", "Lume Ouro"])


class NewOnes(unittest.TestCase):
    def x(self, i, value=-10.0, name="Loja Lume", d="2026-11-10"):
        return {"id": i, "data": d, "valor": value, "nome": name}

    def test_so_o_que_nao_veio(self):
        a, b = self.x("a"), self.x("b")
        out, stays = P.new_ones([a, b], {})
        self.assertEqual(([x["id"] for x in out], stays), (["a", "b"], {}), "duas iguais no mesmo dia são duas")
        seen_items = {"a": P.brand(a), "b": P.brand(b)}
        self.assertEqual(P.new_ones([a, b], seen_items), ([], seen_items))
        out, stays = P.new_ones([a, b, self.x("c")], seen_items)
        self.assertEqual([x["id"] for x in out], ["c"])

    def test_o_que_trocou_de_numero(self):
        a = self.x("a")
        out, stays = P.new_ones([self.x("a2")], {"a": P.brand(a)})
        self.assertEqual((out, stays), ([], {"a2": P.brand(a)}), "saiu de pendente")
        out, stays = P.new_ones([self.x("n", -99)], {"a": P.brand(a)})
        self.assertEqual(([x["id"] for x in out], stays), (["n"], {"a": P.brand(a)}), "o que sumiu continua visto")


class Server(FakePluggy):
    def setUp(self):
        super().setUp()
        if os.path.exists(S.BANKS_OPEN_FINANCE.file):
            os.remove(S.BANKS_OPEN_FINANCE.file)
        self.addCleanup(lambda: os.path.exists(S.BANKS_OPEN_FINANCE.file) and os.remove(S.BANKS_OPEN_FINANCE.file))
        S.DATABASE.delete("faturas")
        self.addCleanup(S.DATABASE.delete, "faturas")
        S.BANKS_OPEN_FINANCE._cli = None
        d = S.normalize(dados_base())
        d["bancos"] = [{"id": "b-lua", "nome": "Banco Lua", "cor": "#3366cc", "contas": [{"id": "c-beto", "pessoa": "Beto", "cartao": True, "fecha": 1, "vence": 10},
                                                                                       {"id": "c-ana", "pessoa": "Ana", "cartao": True, "fecha": 1, "vence": 10}]}]
        d["lancamentos"], d["recorrencias"] = [], []
        d["ajustes"].update(openfinance=True, ia=False)
        S.save(d)

    def enable(self, **k):
        return S.banks_change({"id": ID, "segredo": SECRET, "item": MOON, **k})

    def post_entry(self, **k):
        d = S.load()
        d["lancamentos"].append({"id": "l-" + str(len(d["lancamentos"])), "tipo": "despesa", "descricao": "Padaria Lume", "valor": 25.9, "categoria": "c-outros-gastos", "conta": "c-ana",
                                 "cartao": False, "data": ha(1)[:10], "pago": True, "obs": "", **k})
        S.save(d)

    def queue(self):
        return [(x["de"], x["assunto"], [(y["descricao"], y["valor"], y["tipo"]) for y in x["resultado"]["lancamentos"]]) for x in S.read_emails()["itens"] if x["estado"] == "conferir"]

    def test_until_when_each_bank_is_authorized(self):
        self.items[MOON]["consentExpiresAt"] = "2099-03-12T15:00:00.000Z"
        self.assertEqual(self.enable()["bancos"]["bancos"][0]["ate"], "2099-03-12", "a data de verdade, que a Pluggy diz")
        for days, warns in ((40, False), (P.WARNS_BEFORE, True), (1, True)):
            day = (S.BANKS_OPEN_FINANCE.now() + timedelta(days=days)).date()
            self.items[MOON]["consentExpiresAt"] = f"{day}T15:00:00.000Z"
            S.banks_change({"atualizar": True})
            found = S.stalled_banks({"ajustes": {"openfinance": True}})
            with self.subTest(days):
                self.assertEqual([(x["de"], x["erro"], x["vence"]) for x in found], [("Banco Lua", f"A autorização vence em {day:%d/%m/%Y}. Entre de novo no Meu Pluggy.", True)] if warns else [])
        self.items[MOON]["consentExpiresAt"] = None
        S.banks_change({"atualizar": True})
        self.assertEqual(S.BANKS_OPEN_FINANCE.state()["bancos"][0]["ate"], "", "a que não vence não tem data")

    def test_ligar_um_banco(self):
        # do dia 1 em diante, para o teste valer em qualquer dia do mês
        self.tx = {ACCOUNT: [tx(1, "Padaria Lume", -25.9, 0), tx(2, "Salário Aurora", 3000, 0)], CARD_ITEM: [tx(3, "Farmácia Sol", 40, 0), tx(4, "Pagamento recebido", -500, 0)]}
        r = self.enable()
        self.assertEqual((r["bancos"]["tem"], r["bancos"]["fim"]), (True, "••••lume"))
        self.assertNotIn(SECRET, json.dumps(r))
        self.assertEqual([(b["nome"], b["situacao"], [(c["nome"], c["final"], c["cartao"], c["on"]) for c in b["contas"]]) for b in r["bancos"]["bancos"]],
                         [("Banco Lua", "ok", [("Conta Lua", "3210", False, True), ("Cartão Lua", "1234", True, True)])])
        self.assertEqual(sorted(self.queue()), [("Banco Lua", "Cartão Lua final 1234", [("Farmácia Sol", 40, "despesa")]),
                                               ("Banco Lua", "Conta Lua final 3210", [("Padaria Lume", 25.9, "despesa"), ("Salário Aurora", 3000, "receita")])],
                         "o pagamento da própria fatura não vem")
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(os.stat(S.BANKS_OPEN_FINANCE.file).st_mode), 0o600)
        S.banks_change({"atualizar": True})
        self.assertEqual(sum(len(x[2]) for x in self.queue()), 3, "sem repetir")
        self.tx[ACCOUNT].append(tx(5, "Mercado Lume", -80, 0))
        S.banks_change({"atualizar": True})
        self.assertEqual([len(x[2]) for x in self.queue()], [3, 1], "a nova entra no mesmo aviso, que sobe")
        d, pend = S.load(), S.pending_emails(S.load())
        av = S.shared_data.notices(d, pend)
        self.assertEqual([(a["tipo"], a["titulo"], a["texto"], a.get("valor")) for a in av[:2]],
                         [("banco", "Extrato Banco Lua", "Conta Lua final 3210 · 3 lançamentos", None), ("banco", "Extrato Banco Lua", "Cartão Lua final 1234 · 1 lançamento", 40)])
        eid = pend[0]["id"]
        self.tx[ACCOUNT].append(tx(6, "Loja Sol", -9, 0))
        S.banks_change({"atualizar": True})
        S.email_close(eid, "ignorado", 3)
        self.assertEqual(self.queue()[0][2], [("Loja Sol", 9, "despesa")], "a que entrou com a janela aberta fica")
        S.email_close(eid, "ignorado", 1)
        S.banks_change({"atualizar": True})
        self.assertEqual(len(self.queue()), 1, "o ignorado não volta")

    def test_o_que_ja_estava_lancado(self):
        self.post_entry(), self.post_entry(descricao="Mercado", valor=50, conta=""), self.post_entry(descricao="Internet", valor=100, pago=False)
        self.post_entry(descricao="Farmácia Sol", valor=40, cartao=True)
        self.tx = {ACCOUNT: [tx(1, "PADARIA LUME", -25.9), tx(2, "PADARIA LUME", -25.9), tx(3, "MERCADO", -50), tx(4, "INTERNET", -100)], CARD_ITEM: [tx(5, "Farmacia Sol", 40)]}
        with mock.patch.object(P.Banks, "_view", autospec=True, side_effect=self._since_before(P.Banks._view)):
            rev = S.load()["rev"]
            self.enable()
            self.assertEqual(self.queue(), [("Banco Lua", "Conta Lua final 3210", [("PADARIA LUME", 25.9, "despesa"), ("INTERNET", 100, "despesa")])],
                             "cada lançamento explica uma linha só; o que está a pagar vai para a conferência, para dar baixa")
            d = S.load()
            self.assertEqual([l.get("id_banco") for l in d["lancamentos"]], [num(1), num(3), None, num(5)])
            self.assertEqual(d["rev"], rev + 2)
            S.banks_change({"atualizar": True})
            self.assertEqual(S.load()["rev"], rev + 2, "nada mudou")

    @staticmethod
    def _since_before(view):
        def f(me, *a, **k):
            i = view(me, *a, **k)
            for c in i["contas"]:
                c["desde"] = ha(20)[:10]
            return i
        return f

    def test_a_conta_de_outro_banco_nao_explica(self):
        d = S.load()
        d["bancos"].append({"id": "b-sol", "nome": "Banco Sol", "cor": "#3366cc", "contas": [{"id": "c-sol", "pessoa": "Ana"}]})
        S.save(d)
        self.post_entry(conta="c-sol")
        x = {"id": num(1), "data": ha(1)[:10], "nome": "Padaria Lume", "valor": -25.9, "parcela_atual": 0, "parcelas_total": 0}
        self.assertEqual(S.bank_statement_arrived("Banco Lua", {"id": ACCOUNT, "nome": "Conta", "final": "", "cartao": False, "dono": "Ana"}, [x]), {num(1)})
        self.assertEqual(self.queue()[0][:2], ("Banco Lua", "Conta"))

    def test_a_compra_que_espera_pelo_aviso_do_celular(self):
        c = {"id": CARD_ITEM, "nome": "Cartão", "final": "1234", "cartao": True, "dono": "Ana"}
        y = {"tipo": "despesa", "descricao": "Padaria Lume", "valor": 25.9, "data": ha(1)[:10], "categoria": "", "cartao": True, "banco": "Banco Lua"}
        S._write_emails({"itens": [{"id": "e00000000001", "origem": "celular", "estado": "conferir", "de": "Compras do cartão", "resultado": {"lancamentos": [y], "investimentos": []}}], "vistos": []})
        x = {"id": num(1), "data": ha(0)[:10], "nome": "PADARIA LUME SAO", "valor": -25.9, "parcela_atual": 0, "parcelas_total": 0}
        self.assertEqual(S.bank_statement_arrived("Banco Lua", c, [x]), set(), "volta na próxima")
        self.assertEqual(S.bank_statement_arrived("Banco Lua", c, [x, dict(x, id=num(2))]), {num(2)}, "e a segunda, igual, é outra")
        S.email_close("e00000000001", "ignorado", 1)
        self.assertEqual(S.bank_statement_arrived("Banco Lua", c, [x]), {num(1)})

    def test_a_conferencia_cheia_abre_outra(self):
        c = {"id": ACCOUNT, "nome": "Conta", "final": "", "cartao": False, "dono": "Ana"}
        with mock.patch.object(S, "PURCHASES_MAX", 2):
            r = [S.bank_statement_arrived("Banco Lua", c, [{"id": num(n), "data": ha(n)[:10], "nome": f"Loja {n}", "valor": -n, "parcela_atual": 0, "parcelas_total": 0} for n in ns]) for ns in ((1, 2), (3,), (4,))]
        self.assertEqual(r, [{num(1), num(2)}, {num(3)}, {num(4)}], "nenhum lançamento fica de fora")
        self.assertEqual([len(x["resultado"]["lancamentos"]) for x in S.read_emails()["itens"]], [2, 2])

    def test_pelo_correria(self):
        self.post_entry(descricao="Internet", valor=100, pago=False)
        self.tx = {ACCOUNT: [tx(1, "Loja Sol", -30, 0), tx(2, "PAG BOLETO NET", -100, 0)], CARD_ITEM: [tx(3, "Loja Lume", 50, 0, creditCardMetadata={"installmentNumber": 1, "totalInstallments": 3})]}
        self.enable()
        t, _ = S.email_tool("faturas_do_email", {})
        self.assertIn("Banco Lua (o extrato, pelo Open Finance), «Conta Lua final 3210»", t)
        self.assertIn("parece a conta «Internet», que está em aberto", t)
        by = {x["assunto"]: x["id"] for x in S.pending_emails(S.load())}
        t, _ = S.email_tool("lancar_fatura_do_email", {"id": by["Conta Lua final 3210"]})
        self.assertIn("Lançado do extrato de Banco Lua", t)
        l = S.load()["lancamentos"][-1]
        self.assertEqual((l["descricao"], l["conta"], l["cartao"], l["pago"], l["id_banco"]), ("Loja Sol", "c-ana", False, True, num(1)), "na conta de quem é dona")
        self.assertEqual([x[2] for x in self.queue() if x[1].startswith("Conta")], [[("PAG BOLETO NET", 100, "despesa")]], "a conta em aberto fica para a pessoa")
        S.email_tool("lancar_fatura_do_email", {"id": by["Cartão Lua final 1234"]})
        self.assertEqual([(x["parcela"], x.get("id_banco")) for x in S.load()["lancamentos"] if x.get("parcela")], [("1/3", num(3)), ("2/3", None), ("3/3", None)])
        t, _ = S.email_tool("ignorar_fatura_do_email", {"id": by["Conta Lua final 3210"]})
        self.assertEqual(t, "Ignorado: o extrato de Banco Lua saiu da conferência, sem lançar nada.")

    def test_o_banco_que_parou(self):
        self.enable()
        self.assertEqual(S.stalled_banks(S.load()), [])
        self.items[MOON]["status"], self.accounts[MOON] = "LOGIN_ERROR", []
        r = S.banks_change({"atualizar": True})
        self.assertEqual((r["bancos"]["bancos"][0]["situacao"], len(r["bancos"]["bancos"][0]["contas"])), ("entrar", 2), "as contas de antes ficam")
        d = S.load()
        self.assertEqual([(x["de"], x["erro"], x["origem"]) for x in S.pending_emails(d)], [("Banco Lua", "Entre de novo no Meu Pluggy", "banco")])
        a = S.shared_data.notices(d, S.pending_emails(d))[0]
        self.assertEqual((a["tipo"], a["titulo"], a["texto"]), ("erro", "Banco Lua parou", "Entre de novo no Meu Pluggy"))
        del self.items[MOON]
        S.banks_change({"atualizar": True})
        self.assertEqual(S.stalled_banks(S.load())[0]["erro"], "A conexão saiu do Meu Pluggy")
        self.error["auth"] = (401, {"codeDescription": "CLIENT_SECRET_EXPIRED"})
        S.BANKS_OPEN_FINANCE._cli = None
        r = S.banks_change({"atualizar": True})
        self.assertTrue(r["bancos"]["trocar"])
        self.assertEqual([x["de"] for x in S.stalled_banks(S.load())], ["Open Finance"])
        d["ajustes"]["openfinance"] = False
        self.assertEqual((S.stalled_banks(d), S.pending_emails(d)), ([], []))

    def test_um_banco_com_erro_nao_segura_os_outros(self):
        """Com a Pluggy recusando a primeira conexão, os bancos seguintes nunca eram lidos, e a tela não dizia quais."""
        self.enable()
        self.items[SUN] = {**self.items[MOON], "id": SUN, "connector": {"name": "Banco Sol"}}
        self.accounts[SUN] = [{**self.accounts[MOON][0], "id": num(77), "name": "Conta Sol"}]
        S.banks_change({"item": SUN})
        self.tx = {num(77): [tx(9, "Mercado Sol", -30, 0)]}
        self.error[MOON] = (500, {"code": 500})
        r = S.banks_change({"atualizar": True})
        self.assertEqual(self.queue(), [("Banco Sol", "Conta Sol final 3210", [("Mercado Sol", 30, "despesa")])])
        self.assertEqual((r["bancos"]["erro"], r["bancos"]["trocar"]), ("Banco Lua: A Pluggy respondeu com erro 500.", False))
        self.assertEqual([b["situacao"] for b in r["bancos"]["bancos"]], ["ok", "ok"], "volta sozinho na próxima")

    def test_mudar(self):
        for c, sentence in (({"id": "x", "segredo": SECRET}, "Client ID"), ({"id": ID, "segredo": "a b c d e f g h"}, "Client Secret"), ({"id": ID, "segredo": "outro_segredo"}, "não aceitou"),
                         ({"id": ID, "segredo": SECRET, "item": "x"}, "itemId"), ({"id": ID, "segredo": SECRET, "item": SUN}, "não achou"), ({"item": MOON}, "Ponha as chaves")):
            with self.assertRaisesRegex(ValueError, sentence):
                S.banks_change(c)
        self.assertEqual(S.BANKS_OPEN_FINANCE.read(), {}, "nada fica pela metade")
        self.enable()
        with self.assertRaisesRegex(ValueError, "já está aqui"):
            S.banks_change({"item": MOON})
        self.items[SUN] = {"id": SUN, "connector": {"name": "Banco Sol"}, "status": "UPDATED"}
        self.assertEqual([b["nome"] for b in S.banks_change({"item": SUN})["bancos"]["bancos"]], ["Banco Lua", "Banco Sol"])
        r = S.banks_change({"conta": ACCOUNT, "on": False})
        self.assertFalse(r["bancos"]["bancos"][0]["contas"][0]["on"])
        self.tx = {ACCOUNT: [tx(1, "Loja Sol", -30, 0)]}
        S.banks_change({"atualizar": True})
        self.assertEqual(self.queue(), [], "a conta deixada de fora não vem")
        S.banks_change({"conta": ACCOUNT, "on": True})
        self.assertEqual(len(self.queue()), 1, "ligada, já busca")
        self.assertIn(ACCOUNT, S.BANKS_OPEN_FINANCE.read()["vistos"])
        r = S.banks_change({"tirar": MOON})
        self.assertEqual([b["nome"] for b in r["bancos"]["bancos"]], ["Banco Sol"])
        self.assertNotIn(ACCOUNT, S.BANKS_OPEN_FINANCE.read()["vistos"])
        r = S.banks_change({"segredo": SECRET})
        self.assertEqual(len(r["bancos"]["bancos"]), 1, "trocar a chave não tira os bancos")
        r = S.banks_change({"apagar": True})
        self.assertEqual((r["bancos"]["tem"], r["bancos"]["bancos"]), (False, []))
        self.assertEqual(S.BANKS_OPEN_FINANCE.fetch(None), 0)

    def test_de_seis_em_seis_horas(self):
        with tempfile.TemporaryDirectory() as t:
            now = [datetime(2026, 11, 10, 12)]
            b = P.Banks(os.path.join(t, "b.json"), lambda x: safe_files.write(b.file, x), lambda *a: None, lambda: now[0])
            self.assertFalse(b.immediately())
            b._store({"id": ID, "segredo": SECRET, "itens": []})
            self.assertFalse(b.immediately(), "sem banco, nada")
            b.do_change({"item": MOON})
            self.assertTrue(b.immediately())
            self.assertEqual(b.read()["itens"][0]["contas"][0]["desde"], "2026-11-01", "do começo do mês")
            b.fetch(lambda *a: [])
            self.assertFalse(b.immediately())
            now[0] += timedelta(hours=6)
            self.assertTrue(b.immediately())
            self.error["contas"] = (500, {})
            b.fetch(lambda *a: [])
            self.assertEqual((b.state()["erro"], b.state()["atualizado_em"]), ("Banco Lua: A Pluggy respondeu com erro 500.", "2026-11-10T12:00:00"))
            self.assertFalse(b.immediately(), "deu erro: na próxima vez")
            safe_files.write(b.file, "[]")
            self.assertEqual(b.read(), {})

    def test_o_conferir_agora(self):
        with self.assertRaisesRegex(ValueError, "Nenhum banco ligado"):
            S.check_now("bancos")
        self.enable()
        with mock.patch.object(S.threading, "Thread") as th:
            self.assertIn("Buscando o extrato", S.check_now("bancos"))
        self.assertIs(th.call_args[1]["target"], S.banks_without_error)
        with mock.patch.object(S, "banks_fetch", side_effect=RuntimeError("x")):
            S.banks_without_error()
        ops = lambda rec: next(f for f in definitions.item_list(rec) if f["nome"] == "conferir_agora")["entrada"]["properties"]["o_que"]["enum"]  # noqa: E731
        self.assertIn("bancos", ops(S.features(S.load())))
        self.assertNotIn("bancos", ops({"openfinance": False}))


del FakePluggy

if __name__ == "__main__":
    unittest.main()
