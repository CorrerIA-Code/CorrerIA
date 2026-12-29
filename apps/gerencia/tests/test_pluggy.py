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

from tests.base import ServidorFalso, importar_servidor
S = importar_servidor()
from shared import safe_files  # noqa: E402
from tests.test_integration import dados as dados_base  # noqa: E402
from integrations import pluggy as P  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

ID, SEGREDO = "11111111-1111-4111-8111-111111111111", "pluggy_sk_de_mentira_lume"
LUA, SOL = "aaaaaaaa-0000-4000-8000-000000000001", "aaaaaaaa-0000-4000-8000-000000000002"
CONTA, CARTAO = "cccccccc-0000-4000-8000-000000000001", "cccccccc-0000-4000-8000-000000000002"


def num(n):
    return f"dddddddd-0000-4000-8000-{n:012d}"


def ha(dias, hora="T00:00:00.000Z"):
    return (date.today() - timedelta(days=dias)).isoformat() + hora


def tx(n, nome, valor, dias=1, **k):
    return {"id": num(n), "description": nome, "amount": valor, "date": ha(dias), "type": "DEBIT" if valor < 0 else "CREDIT", "status": "POSTED", **k}


class PluggyFalsa(unittest.TestCase):
    def setUp(self):
        self.auth, self.erro, self.itens, self.tx = 0, {}, {LUA: {"id": LUA, "connector": {"name": "Banco Lua"}, "status": "UPDATED", "executionStatus": "SUCCESS"}}, {}
        self.contas = {LUA: [{"id": CONTA, "type": "BANK", "subtype": "CHECKING_ACCOUNT", "name": "Conta Lua", "number": "0001/54321-0", "owner": "ANA MARIA"},
                             {"id": CARTAO, "type": "CREDIT", "subtype": "CREDIT_CARD", "name": "Cartão Lua", "number": "1234", "owner": "ANA MARIA"}]}
        self.srv = ServidorFalso({"/auth": self._auth, "/accounts": self._contas, "/v2/transactions": self._tx, **{"/items/" + i: self._item for i in (LUA, SOL)}})
        self.addCleanup(self.srv.fechar)
        p = mock.patch.object(P, "API", self.srv.url)
        p.start()
        self.addCleanup(p.stop)

    def _auth(self, h, corpo):
        self.auth += 1
        c = json.loads(corpo)
        if "auth" in self.erro:
            return self.erro["auth"]
        return (200, {"apiKey": f"k{self.auth}"}) if c == {"clientId": ID, "clientSecret": SEGREDO} else (401, {"code": 401, "codeDescription": "CLIENT_KEYS_UNAUTHORIZED"})

    def _ok(self, h, qual):
        if h.headers.get("X-API-KEY") != f"k{self.auth}":
            return 401, {"code": 401}
        return self.erro.get(qual)

    def _item(self, h, corpo):
        i = h.path.split("/")[-1]
        return self._ok(h, "item") or ((200, self.itens[i]) if i in self.itens else (404, {"code": 404, "codeDescription": "ITEM_NOT_FOUND"}))

    def _contas(self, h, corpo):
        return self._ok(h, "contas") or (200, {"results": self.contas.get(parse_qs(urlsplit(h.path).query)["itemId"][0], [])})

    def _tx(self, h, corpo):
        q = parse_qs(urlsplit(h.path).query)
        if set(q) - {"accountId", "dateFrom", "dateTo", "after"}:
            return 400, {"code": 400, "codeDescription": "INVALID_PARAMETERS"}
        lista = [x for x in self.tx.get(q["accountId"][0], []) if q["dateFrom"][0] <= x["date"][:10] <= q["dateTo"][0]]
        n = int((q.get("after") or ["0"])[0])
        return self._ok(h, "tx") or (200, {"results": lista[n:n + 2], "next": f"?accountId={q['accountId'][0]}&dateFrom={q['dateFrom'][0]}&dateTo={q['dateTo'][0]}&after={n + 2}" if lista[n + 2:] else None})


class Ler(PluggyFalsa):
    def test_o_dia_no_horario_daqui(self):
        self.assertEqual([P.dia(x) for x in ("2026-11-10T00:00:00.000Z", "2026-11-10T01:30:00.000Z", "2026-11-10T03:00:00.000Z", "2026-11-10T22:00:00-03:00", "x", None)],
                         ["2026-11-10", "2026-11-09", "2026-11-10", "2026-11-10", "", ""])

    def linha(self, cartao=False, **t):
        x = P.linha({**tx(1, "Padaria Lume", -25.9), **t}, {"cartao": cartao}, date.today().isoformat())
        return x and (x["nome"], x["valor"])

    def test_o_sinal_da_conta_e_do_cartao(self):
        self.assertEqual(self.linha(), ("Padaria Lume", -25.9))
        self.assertEqual(self.linha(amount=25.9, type="DEBIT"), ("Padaria Lume", -25.9), "na conta, quem diz é o tipo")
        self.assertEqual(self.linha(amount=300, type="CREDIT"), ("Padaria Lume", 300))
        self.assertEqual(self.linha(amount=-7, type=None), ("Padaria Lume", -7))
        self.assertEqual(self.linha(True, amount=25.9, type="CREDIT"), ("Padaria Lume", -25.9), "no cartão, o gasto vem positivo")
        self.assertEqual(self.linha(True, amount=-25.9), ("Padaria Lume", 25.9), "e o estorno, negativo")
        self.assertEqual(self.linha(True, amount=10, amountInAccountCurrency=55.5), ("Padaria Lume", -55.5), "a compra de fora, em reais")

    def test_o_que_nao_vem(self):
        for x in ({"amount": 0}, {"date": ha(-3)}, {"date": ""}, {"status": "PENDING"}):
            self.assertIsNone(self.linha(**x), x)
        self.assertTrue(self.linha(True, status="PENDING"), "no cartão, pendente é a fatura aberta")

    def test_o_nome_e_a_parcela(self):
        pag = {"payer": {"name": "ANA MARIA", "documentNumber": {"value": "000"}}, "receiver": {"name": "BETO SILVA"}}
        self.assertEqual(self.linha(description="Pix enviado", paymentData=pag), ("Pix enviado · Beto Silva", -25.9))
        self.assertEqual(self.linha(description="Transferência recebida|ANA MARIA", type="CREDIT", paymentData=pag), ("Transferência recebida · ANA MARIA", 25.9), "sem repetir")
        self.assertEqual(self.linha(description="", descriptionRaw="PAG BOLETO")[0], "PAG BOLETO")
        self.assertEqual(self.linha(description="", paymentData={"receiver": {"name": "Loja Lume"}})[0], "Loja Lume")
        t = tx(1, "Loja Sol", 50, creditCardMetadata={"installmentNumber": 2, "totalInstallments": 6})
        x = P.linha(t, {"cartao": True}, date.today().isoformat())
        self.assertEqual((x["parcela_atual"], x["parcelas_total"]), (2, 6))
        t["creditCardMetadata"] = {"installmentNumber": 1, "totalInstallments": 1}
        self.assertEqual(P.linha(t, {"cartao": True}, date.today().isoformat())["parcelas_total"], 0)

    def test_as_paginas(self):
        self.tx[CONTA] = [tx(n, f"Loja {n}", -n) for n in range(1, 6)]
        c = P.Cliente(ID, SEGREDO)
        self.assertEqual(len(c.lancamentos(CONTA, ha(5)[:10], ha(0)[:10])), 5)
        self.assertEqual((self.auth, len([p for p in self.srv.pedidos if p[1].startswith("/v2/")])), (1, 3), "uma chave para tudo")
        with mock.patch.object(P, "_http", side_effect=[{"results": [{"id": 1}], "next": "abc="}, {"results": [], "next": ""}]) as h:
            c.lancamentos(CONTA, "2026-11-01", "2026-11-02")
        self.assertIn("after=abc%3D", h.call_args[0][0], "só o cursor")

    def test_a_chave_que_caiu_antes_da_hora(self):
        c = P.Cliente(ID, SEGREDO)
        c.conexao(LUA)
        self.auth += 5
        self.assertEqual(c.conexao(LUA)["id"], LUA)
        self.erro["item"] = (403, {"code": 403})
        with self.assertRaises(P.Erro) as cm:
            c.conexao(LUA)
        self.assertEqual((str(cm.exception), cm.exception.tipo), ("A Pluggy não deixou ler.", ""))

    def test_os_erros(self):
        c = P.Cliente(ID, SEGREDO)
        for r, frase, tipo in (((401, {"codeDescription": "CLIENT_SECRET_EXPIRED"}), "venceu", "chaves"), ((401, "nada"), "não aceitou", "chaves"),
                               ((429, {"code": 429}), "esperar", ""), ((500, {}), "erro 500", ""), ((200, "lixo"), "Sem resposta", ""), ((200, []), "não entendi", ""),
                               ((200, {}), "não aceitou", "chaves")):
            self.erro["auth"] = r
            with self.assertRaises(P.Erro) as cm:
                c.entrar()
            self.assertIn(frase, str(cm.exception))
            self.assertEqual(cm.exception.tipo, tipo, r)
        with mock.patch.object(P, "API", "http://127.0.0.1:9"), self.assertRaisesRegex(P.Erro, "Sem resposta"):
            c.entrar()

    def test_a_conexao_que_parou(self):
        agora = datetime(2026, 11, 10)
        for x, para in (({"status": "UPDATED"}, False), ({"status": "LOGIN_ERROR"}, True), ({"status": "WAITING_USER_ACTION"}, True),
                        ({"status": "UPDATED", "executionStatus": "USER_AUTHORIZATION_REVOKED"}, True), ({"consentExpiresAt": "2026-11-09T00:00:00.000Z"}, True),
                        ({"consentExpiresAt": "2027-11-09T00:00:00.000Z", "executionStatus": "SUCCESS"}, False)):
            self.assertEqual(P.precisa_entrar(x, agora), para, x)

    def test_o_nome_do_banco(self):
        meu = {"connector": {"name": "MeuPluggy"}}
        self.assertEqual(P.nome_banco({"connector": {"name": "Banco Zeta"}}, []), "Banco Zeta")
        self.assertEqual(P.nome_banco(meu, [{}, {"bankData": {"transferNumber": "341/0001/12345-6"}}]), "Itaú")
        self.assertEqual(P.nome_banco(meu, [{"bankData": {"transferNumber": "x"}}]), "Meu Pluggy")
        self.assertEqual([P.ler_conta({"id": "1", **x})["nome"] for x in ({"type": "CREDIT"}, {"subtype": "SAVINGS_ACCOUNT"}, {}, {"name": "A", "marketingName": "Lume Ouro"})],
                         ["Cartão", "Poupança", "Conta corrente", "Lume Ouro"])


class Novos(unittest.TestCase):
    def x(self, i, valor=-10.0, nome="Loja Lume", d="2026-11-10"):
        return {"id": i, "data": d, "valor": valor, "nome": nome}

    def test_so_o_que_nao_veio(self):
        a, b = self.x("a"), self.x("b")
        out, fica = P.novos([a, b], {})
        self.assertEqual(([x["id"] for x in out], fica), (["a", "b"], {}), "duas iguais no mesmo dia são duas")
        vistos = {"a": P.marca(a), "b": P.marca(b)}
        self.assertEqual(P.novos([a, b], vistos), ([], vistos))
        out, fica = P.novos([a, b, self.x("c")], vistos)
        self.assertEqual([x["id"] for x in out], ["c"])

    def test_o_que_trocou_de_numero(self):
        a = self.x("a")
        out, fica = P.novos([self.x("a2")], {"a": P.marca(a)})
        self.assertEqual((out, fica), ([], {"a2": P.marca(a)}), "saiu de pendente")
        out, fica = P.novos([self.x("n", -99)], {"a": P.marca(a)})
        self.assertEqual(([x["id"] for x in out], fica), (["n"], {"a": P.marca(a)}), "o que sumiu continua visto")


class Servidor(PluggyFalsa):
    def setUp(self):
        super().setUp()
        if os.path.exists(S.BANCOS.arq):
            os.remove(S.BANCOS.arq)
        self.addCleanup(lambda: os.path.exists(S.BANCOS.arq) and os.remove(S.BANCOS.arq))
        S.BANCO.apagar("faturas")
        self.addCleanup(S.BANCO.apagar, "faturas")
        S.BANCOS._cli = None
        d = S.normalizar(dados_base())
        d["bancos"] = [{"id": "b-lua", "nome": "Banco Lua", "cor": "#3366cc", "contas": [{"id": "c-beto", "pessoa": "Beto", "cartao": True, "fecha": 1, "vence": 10},
                                                                                       {"id": "c-ana", "pessoa": "Ana", "cartao": True, "fecha": 1, "vence": 10}]}]
        d["lancamentos"], d["recorrencias"] = [], []
        d["ajustes"].update(openfinance=True, ia=False)
        S.salvar(d)

    def ligar(self, **k):
        return S.bancos_mudar({"id": ID, "segredo": SEGREDO, "item": LUA, **k})

    def lancar(self, **k):
        d = S.ler()
        d["lancamentos"].append({"id": "l-" + str(len(d["lancamentos"])), "tipo": "despesa", "descricao": "Padaria Lume", "valor": 25.9, "categoria": "c-outros-gastos", "conta": "c-ana",
                                 "cartao": False, "data": ha(1)[:10], "pago": True, "obs": "", **k})
        S.salvar(d)

    def fila(self):
        return [(x["de"], x["assunto"], [(y["descricao"], y["valor"], y["tipo"]) for y in x["resultado"]["lancamentos"]]) for x in S.emails_ler()["itens"] if x["estado"] == "conferir"]

    def test_until_when_each_bank_is_authorized(self):
        self.itens[LUA]["consentExpiresAt"] = "2099-03-12T15:00:00.000Z"
        self.assertEqual(self.ligar()["bancos"]["bancos"][0]["ate"], "2099-03-12", "a data de verdade, que a Pluggy diz")
        for days, warns in ((40, False), (P.WARNS_BEFORE, True), (1, True)):
            day = (S.BANCOS.agora() + timedelta(days=days)).date()
            self.itens[LUA]["consentExpiresAt"] = f"{day}T15:00:00.000Z"
            S.bancos_mudar({"atualizar": True})
            found = S.bancos_parados({"ajustes": {"openfinance": True}})
            with self.subTest(days):
                self.assertEqual([(x["de"], x["erro"], x["vence"]) for x in found], [("Banco Lua", f"A autorização vence em {day:%d/%m/%Y}. Entre de novo no Meu Pluggy.", True)] if warns else [])
        self.itens[LUA]["consentExpiresAt"] = None
        S.bancos_mudar({"atualizar": True})
        self.assertEqual(S.BANCOS.estado()["bancos"][0]["ate"], "", "a que não vence não tem data")

    def test_ligar_um_banco(self):
        # do dia 1 em diante, para o teste valer em qualquer dia do mês
        self.tx = {CONTA: [tx(1, "Padaria Lume", -25.9, 0), tx(2, "Salário Aurora", 3000, 0)], CARTAO: [tx(3, "Farmácia Sol", 40, 0), tx(4, "Pagamento recebido", -500, 0)]}
        r = self.ligar()
        self.assertEqual((r["bancos"]["tem"], r["bancos"]["fim"]), (True, "••••lume"))
        self.assertNotIn(SEGREDO, json.dumps(r))
        self.assertEqual([(b["nome"], b["situacao"], [(c["nome"], c["final"], c["cartao"], c["on"]) for c in b["contas"]]) for b in r["bancos"]["bancos"]],
                         [("Banco Lua", "ok", [("Conta Lua", "3210", False, True), ("Cartão Lua", "1234", True, True)])])
        self.assertEqual(sorted(self.fila()), [("Banco Lua", "Cartão Lua final 1234", [("Farmácia Sol", 40, "despesa")]),
                                               ("Banco Lua", "Conta Lua final 3210", [("Padaria Lume", 25.9, "despesa"), ("Salário Aurora", 3000, "receita")])],
                         "o pagamento da própria fatura não vem")
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(os.stat(S.BANCOS.arq).st_mode), 0o600)
        S.bancos_mudar({"atualizar": True})
        self.assertEqual(sum(len(x[2]) for x in self.fila()), 3, "sem repetir")
        self.tx[CONTA].append(tx(5, "Mercado Lume", -80, 0))
        S.bancos_mudar({"atualizar": True})
        self.assertEqual([len(x[2]) for x in self.fila()], [3, 1], "a nova entra no mesmo aviso, que sobe")
        d, pend = S.ler(), S.emails_pendentes(S.ler())
        av = S.shared_data.avisos(d, pend)
        self.assertEqual([(a["tipo"], a["titulo"], a["texto"], a.get("valor")) for a in av[:2]],
                         [("banco", "Extrato Banco Lua", "Conta Lua final 3210 · 3 lançamentos", None), ("banco", "Extrato Banco Lua", "Cartão Lua final 1234 · 1 lançamento", 40)])
        eid = pend[0]["id"]
        self.tx[CONTA].append(tx(6, "Loja Sol", -9, 0))
        S.bancos_mudar({"atualizar": True})
        S.email_fecha(eid, "ignorado", 3)
        self.assertEqual(self.fila()[0][2], [("Loja Sol", 9, "despesa")], "a que entrou com a janela aberta fica")
        S.email_fecha(eid, "ignorado", 1)
        S.bancos_mudar({"atualizar": True})
        self.assertEqual(len(self.fila()), 1, "o ignorado não volta")

    def test_o_que_ja_estava_lancado(self):
        self.lancar(), self.lancar(descricao="Mercado", valor=50, conta=""), self.lancar(descricao="Internet", valor=100, pago=False)
        self.lancar(descricao="Farmácia Sol", valor=40, cartao=True)
        self.tx = {CONTA: [tx(1, "PADARIA LUME", -25.9), tx(2, "PADARIA LUME", -25.9), tx(3, "MERCADO", -50), tx(4, "INTERNET", -100)], CARTAO: [tx(5, "Farmacia Sol", 40)]}
        with mock.patch.object(P.Bancos, "_ver", autospec=True, side_effect=self._desde_antes(P.Bancos._ver)):
            rev = S.ler()["rev"]
            self.ligar()
            self.assertEqual(self.fila(), [("Banco Lua", "Conta Lua final 3210", [("PADARIA LUME", 25.9, "despesa"), ("INTERNET", 100, "despesa")])],
                             "cada lançamento explica uma linha só; o que está a pagar vai para a conferência, para dar baixa")
            d = S.ler()
            self.assertEqual([l.get("id_banco") for l in d["lancamentos"]], [num(1), num(3), None, num(5)])
            self.assertEqual(d["rev"], rev + 2)
            S.bancos_mudar({"atualizar": True})
            self.assertEqual(S.ler()["rev"], rev + 2, "nada mudou")

    @staticmethod
    def _desde_antes(ver):
        def f(eu, *a, **k):
            i = ver(eu, *a, **k)
            for c in i["contas"]:
                c["desde"] = ha(20)[:10]
            return i
        return f

    def test_a_conta_de_outro_banco_nao_explica(self):
        d = S.ler()
        d["bancos"].append({"id": "b-sol", "nome": "Banco Sol", "cor": "#3366cc", "contas": [{"id": "c-sol", "pessoa": "Ana"}]})
        S.salvar(d)
        self.lancar(conta="c-sol")
        x = {"id": num(1), "data": ha(1)[:10], "nome": "Padaria Lume", "valor": -25.9, "parcela_atual": 0, "parcelas_total": 0}
        self.assertEqual(S.extrato_chegou("Banco Lua", {"id": CONTA, "nome": "Conta", "final": "", "cartao": False, "dono": "Ana"}, [x]), {num(1)})
        self.assertEqual(self.fila()[0][:2], ("Banco Lua", "Conta"))

    def test_a_compra_que_espera_pelo_aviso_do_celular(self):
        c = {"id": CARTAO, "nome": "Cartão", "final": "1234", "cartao": True, "dono": "Ana"}
        y = {"tipo": "despesa", "descricao": "Padaria Lume", "valor": 25.9, "data": ha(1)[:10], "categoria": "", "cartao": True, "banco": "Banco Lua"}
        S._emails_gravar({"itens": [{"id": "e00000000001", "origem": "celular", "estado": "conferir", "de": "Compras do cartão", "resultado": {"lancamentos": [y], "investimentos": []}}], "vistos": []})
        x = {"id": num(1), "data": ha(0)[:10], "nome": "PADARIA LUME SAO", "valor": -25.9, "parcela_atual": 0, "parcelas_total": 0}
        self.assertEqual(S.extrato_chegou("Banco Lua", c, [x]), set(), "volta na próxima")
        self.assertEqual(S.extrato_chegou("Banco Lua", c, [x, dict(x, id=num(2))]), {num(2)}, "e a segunda, igual, é outra")
        S.email_fecha("e00000000001", "ignorado", 1)
        self.assertEqual(S.extrato_chegou("Banco Lua", c, [x]), {num(1)})

    def test_o_limite_da_fila(self):
        c = {"id": CONTA, "nome": "Conta", "final": "", "cartao": False, "dono": "Ana"}
        with mock.patch.object(S, "COMPRAS_MAX", 2):
            r = S.extrato_chegou("Banco Lua", c, [{"id": num(n), "data": ha(n)[:10], "nome": f"Loja {n}", "valor": -n, "parcela_atual": 0, "parcelas_total": 0} for n in (1, 2, 3)])
        self.assertEqual(r, {num(3), num(2)}, "as mais velhas primeiro; o resto volta na próxima")

    def test_pelo_correria(self):
        self.lancar(descricao="Internet", valor=100, pago=False)
        self.tx = {CONTA: [tx(1, "Loja Sol", -30, 0), tx(2, "PAG BOLETO NET", -100, 0)], CARTAO: [tx(3, "Loja Lume", 50, 0, creditCardMetadata={"installmentNumber": 1, "totalInstallments": 3})]}
        self.ligar()
        t, _ = S.ferramenta_email("faturas_do_email", {})
        self.assertIn("Banco Lua (o extrato, pelo Open Finance), «Conta Lua final 3210»", t)
        self.assertIn("parece a conta «Internet», que está em aberto", t)
        por = {x["assunto"]: x["id"] for x in S.emails_pendentes(S.ler())}
        t, _ = S.ferramenta_email("lancar_fatura_do_email", {"id": por["Conta Lua final 3210"]})
        self.assertIn("Lançado do extrato de Banco Lua", t)
        l = S.ler()["lancamentos"][-1]
        self.assertEqual((l["descricao"], l["conta"], l["cartao"], l["pago"], l["id_banco"]), ("Loja Sol", "c-ana", False, True, num(1)), "na conta de quem é dona")
        self.assertEqual([x[2] for x in self.fila() if x[1].startswith("Conta")], [[("PAG BOLETO NET", 100, "despesa")]], "a conta em aberto fica para a pessoa")
        S.ferramenta_email("lancar_fatura_do_email", {"id": por["Cartão Lua final 1234"]})
        self.assertEqual([(x["parcela"], x.get("id_banco")) for x in S.ler()["lancamentos"] if x.get("parcela")], [("1/3", num(3)), ("2/3", None), ("3/3", None)])
        t, _ = S.ferramenta_email("ignorar_fatura_do_email", {"id": por["Conta Lua final 3210"]})
        self.assertEqual(t, "Ignorado: o extrato de Banco Lua saiu da conferência, sem lançar nada.")

    def test_o_banco_que_parou(self):
        self.ligar()
        self.assertEqual(S.bancos_parados(S.ler()), [])
        self.itens[LUA]["status"], self.contas[LUA] = "LOGIN_ERROR", []
        r = S.bancos_mudar({"atualizar": True})
        self.assertEqual((r["bancos"]["bancos"][0]["situacao"], len(r["bancos"]["bancos"][0]["contas"])), ("entrar", 2), "as contas de antes ficam")
        d = S.ler()
        self.assertEqual([(x["de"], x["erro"], x["origem"]) for x in S.emails_pendentes(d)], [("Banco Lua", "Entre de novo no Meu Pluggy", "banco")])
        a = S.shared_data.avisos(d, S.emails_pendentes(d))[0]
        self.assertEqual((a["tipo"], a["titulo"], a["texto"]), ("erro", "Banco Lua parou", "Entre de novo no Meu Pluggy"))
        del self.itens[LUA]
        S.bancos_mudar({"atualizar": True})
        self.assertEqual(S.bancos_parados(S.ler())[0]["erro"], "A conexão saiu do Meu Pluggy")
        self.erro["auth"] = (401, {"codeDescription": "CLIENT_SECRET_EXPIRED"})
        S.BANCOS._cli = None
        r = S.bancos_mudar({"atualizar": True})
        self.assertTrue(r["bancos"]["trocar"])
        self.assertEqual([x["de"] for x in S.bancos_parados(S.ler())], ["Open Finance"])
        d["ajustes"]["openfinance"] = False
        self.assertEqual((S.bancos_parados(d), S.emails_pendentes(d)), ([], []))

    def test_mudar(self):
        for c, frase in (({"id": "x", "segredo": SEGREDO}, "Client ID"), ({"id": ID, "segredo": "a b c d e f g h"}, "Client Secret"), ({"id": ID, "segredo": "outro_segredo"}, "não aceitou"),
                         ({"id": ID, "segredo": SEGREDO, "item": "x"}, "itemId"), ({"id": ID, "segredo": SEGREDO, "item": SOL}, "não achou"), ({"item": LUA}, "Ponha as chaves")):
            with self.assertRaisesRegex(ValueError, frase):
                S.bancos_mudar(c)
        self.assertEqual(S.BANCOS.ler(), {}, "nada fica pela metade")
        self.ligar()
        with self.assertRaisesRegex(ValueError, "já está aqui"):
            S.bancos_mudar({"item": LUA})
        with mock.patch.object(P, "MAX_CONEXOES", 1), self.assertRaisesRegex(ValueError, "limite é de 1"):
            S.bancos_mudar({"item": SOL})
        self.itens[SOL] = {"id": SOL, "connector": {"name": "Banco Sol"}, "status": "UPDATED"}
        self.assertEqual([b["nome"] for b in S.bancos_mudar({"item": SOL})["bancos"]["bancos"]], ["Banco Lua", "Banco Sol"])
        r = S.bancos_mudar({"conta": CONTA, "on": False})
        self.assertFalse(r["bancos"]["bancos"][0]["contas"][0]["on"])
        self.tx = {CONTA: [tx(1, "Loja Sol", -30, 0)]}
        S.bancos_mudar({"atualizar": True})
        self.assertEqual(self.fila(), [], "a conta deixada de fora não vem")
        S.bancos_mudar({"conta": CONTA, "on": True})
        self.assertEqual(len(self.fila()), 1, "ligada, já busca")
        self.assertIn(CONTA, S.BANCOS.ler()["vistos"])
        r = S.bancos_mudar({"tirar": LUA})
        self.assertEqual([b["nome"] for b in r["bancos"]["bancos"]], ["Banco Sol"])
        self.assertNotIn(CONTA, S.BANCOS.ler()["vistos"])
        r = S.bancos_mudar({"segredo": SEGREDO})
        self.assertEqual(len(r["bancos"]["bancos"]), 1, "trocar a chave não tira os bancos")
        r = S.bancos_mudar({"apagar": True})
        self.assertEqual((r["bancos"]["tem"], r["bancos"]["bancos"]), (False, []))
        self.assertEqual(S.BANCOS.buscar(None), 0)

    def test_de_seis_em_seis_horas(self):
        with tempfile.TemporaryDirectory() as t:
            agora = [datetime(2026, 11, 10, 12)]
            b = P.Bancos(os.path.join(t, "b.json"), lambda x: safe_files.gravar(b.arq, x), lambda *a: None, lambda: agora[0])
            self.assertFalse(b.na_hora())
            b._guardar({"id": ID, "segredo": SEGREDO, "itens": []})
            self.assertFalse(b.na_hora(), "sem banco, nada")
            b.mudar({"item": LUA})
            self.assertTrue(b.na_hora())
            self.assertEqual(b.ler()["itens"][0]["contas"][0]["desde"], "2026-11-01", "do começo do mês")
            b.buscar(lambda *a: [])
            self.assertFalse(b.na_hora())
            agora[0] += timedelta(hours=6)
            self.assertTrue(b.na_hora())
            self.erro["contas"] = (500, {})
            b.buscar(lambda *a: [])
            self.assertEqual((b.estado()["erro"], b.estado()["atualizado_em"]), ("A Pluggy respondeu com erro 500.", "2026-11-10T12:00:00"))
            self.assertFalse(b.na_hora(), "deu erro: na próxima vez")
            safe_files.gravar(b.arq, "[]")
            self.assertEqual(b.ler(), {})

    def test_o_conferir_agora(self):
        with self.assertRaisesRegex(ValueError, "Nenhum banco ligado"):
            S.conferir_agora("bancos")
        self.ligar()
        with mock.patch.object(S.threading, "Thread") as th:
            self.assertIn("Buscando o extrato", S.conferir_agora("bancos"))
        self.assertIs(th.call_args[1]["target"], S.bancos_sem_erro)
        with mock.patch.object(S, "bancos_buscar", side_effect=RuntimeError("x")):
            S.bancos_sem_erro()
        ops = lambda rec: next(f for f in definitions.lista(rec) if f["nome"] == "conferir_agora")["entrada"]["properties"]["o_que"]["enum"]  # noqa: E731
        self.assertIn("bancos", ops(S.recursos(S.ler())))
        self.assertNotIn("bancos", ops({"openfinance": False}))


del PluggyFalsa

if __name__ == "__main__":
    unittest.main()
