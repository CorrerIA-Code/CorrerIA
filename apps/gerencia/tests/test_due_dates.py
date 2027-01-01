"""Os avisos no celular da conta que vence e do investimento que vence (due_notices.py e o due_time do server.py): os ajustes limpos, o que entra em
cada mensagem, o texto, uma por dia de cada assunto, nada duas vezes (também depois de reiniciar), Quem recebe, o Testar e a ferramenta do
CorrerIA. O Home Assistant é de mentira; pessoas, contas e investimentos inventados (Ana, Beto, Banco Azul)."""
import os
import unittest
from datetime import date, datetime, timedelta
import unittest.mock as mock

from tests.test_notices import S, A, Replacing, fake_ha, fake_ws
from services import calc  # noqa: E402
from ai import tools_gerencia as F  # noqa: E402
from services import due_notices as V  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

TODAY = date(2026, 12, 24)  # quinta-feira
AS_9 = datetime(2026, 12, 24, 9, 0)


def account(id, description, value, data, **more):
    return dict({"id": id, "tipo": "despesa", "descricao": description, "valor": value, "data": data, "pago": False}, **more)


def home(*entries, investments=(), recurrences=(), **settings):
    d = S.normalize({"lancamentos": list(entries), "investimentos": list(investments), "recorrencias": list(recurrences),
                      "bancos": [{"id": "b1", "nome": "Banco Azul", "contas": [{"id": "cc", "pessoa": "Ana", "cartao": True, "fechamento": 5, "vencimento": 26}]}]})
    d["ajustes"].update({"conta_aviso": True, "conta_aviso_para": ["person.ana"], "inv_aviso": True, "inv_aviso_para": ["person.ana"]}, **settings)
    return d


def cdb(id="i1", name="CDB Azul", due_d="2026-12-31", value=5000, **more):
    return dict({"id": id, "nome": name, "tipo": "cdb", "valor": value, "data_valor": "2026-12-24", "indexador": "pre", "taxa": 0, "vencimento": due_d}, **more)


class TestSettings(unittest.TestCase):
    def test_de_inicio_desligados(self):
        aj = S.normalize({})["ajustes"]
        self.assertEqual({k: aj[k] for k in V.SETTINGS}, {"conta_aviso": False, "conta_aviso_para": [], "conta_aviso_hora": "09:00", "conta_aviso_dias": 1,
                                                         "inv_aviso": False, "inv_aviso_para": [], "inv_aviso_hora": "09:00"})

    def test_limpos(self):
        cleaned = lambda **aj: S.normalize({"ajustes": aj})["ajustes"]  # noqa: E731
        aj = cleaned(conta_aviso="sim", conta_aviso_para=["person.ana", "person.ana", "x y", 3], conta_aviso_hora="25:00", conta_aviso_dias=31, inv_aviso=True, inv_aviso_para="person.ana")
        self.assertEqual([aj[k] for k in V.SETTINGS], [False, ["person.ana"], "09:00", 1, True, [], "09:00"])
        aj = cleaned(conta_aviso=True, conta_aviso_hora="18:30", conta_aviso_dias=0)
        self.assertEqual((aj["conta_aviso"], aj["conta_aviso_hora"], aj["conta_aviso_dias"]), (True, "18:30", 0), "0: no dia")
        for v, stays in ((30, 30), (5.0, 5), (2.5, 1), (-1, 1), (True, 1), ("3", 1), (None, 1), (float("nan"), 1)):
            with self.subTest(dias=v):
                self.assertEqual(cleaned(conta_aviso_dias=v)["conta_aviso_dias"], stays)


class TestBills(unittest.TestCase):
    def view(self, d, today=TODAY, done_list=None):
        o = V.what_to_notify("contas", d, today, done_list)
        return (o[0]["title"], o[0]["message"]) if o else None

    def test_uma_conta(self):
        self.assertEqual(self.view(home(account("a", "Aluguel", 1500, "2026-12-25"))), ("💸 Conta a pagar", "Amanhã: Aluguel, R$ 1.500,00"))
        self.assertEqual(self.view(home(account("a", "Aluguel", 1500, "2026-12-24")))[1], "Hoje: Aluguel, R$ 1.500,00")
        self.assertEqual(self.view(home(account("a", "Luz", 180, "2026-12-20"))), ("💸 Conta atrasada", "Atrasada desde 20/12: Luz, R$ 180,00"))

    def test_varias_com_o_total_e_as_atrasadas_no_fim(self):
        d = home(account("a", "Aluguel", 1500, "2026-12-25"), account("b", "Luz", 180, "2026-12-20"), account("c", "Água", 90.5, "2026-12-24"), account("e", "Gás", 60, "2026-12-28"),
                 account("f", "Escola", 400, "2026-12-22"), conta_aviso_dias=5)
        self.assertEqual(self.view(d), ("💸 Contas a pagar: 5", "\n".join([
            "• Hoje: Água, R$ 90,50", "• Amanhã: Aluguel, R$ 1.500,00", "• Seg, 28/12: Gás, R$ 60,00", "Total: R$ 1.650,50",
            "• Atrasada desde 20/12: Luz, R$ 180,00", "• Atrasada desde 22/12: Escola, R$ 400,00"])))
        d["lancamentos"] = [x for x in d["lancamentos"] if x["id"] in "ab"]
        self.assertEqual(self.view(d), ("💸 Contas a pagar: 2", "• Amanhã: Aluguel, R$ 1.500,00\n• Atrasada desde 20/12: Luz, R$ 180,00"), "uma só que vence: sem o total")
        d["lancamentos"] = [account(f"x{k}", f"Conta {k}", 10, "2026-12-21") for k in range(7)]
        t, m = self.view(d)
        self.assertEqual((t, m.split("\n")[-2:]), ("💸 Contas atrasadas: 7", ["• Atrasada desde 21/12: Conta 4, R$ 10,00", "e mais 2"]))

    def test_quantos_dias_antes(self):
        d = home(*[account(f"d{k}", f"Dia {k}", 10, f"2026-12-{24 + k}") for k in range(7)])
        which_ones = lambda n: [x["id"] for x in d["lancamentos"] if f"{x['id']}|" in " ".join(V.what_to_notify("contas", dict(d, ajustes={"conta_aviso_dias": n}), TODAY)[1]) + " "]  # noqa: E731
        self.assertEqual([len(which_ones(n)) for n in (0, 1, 3, 5)], [1, 2, 4, 6], "no dia, só as de hoje")

    def test_o_que_ja_foi_pago_nao_entra(self):
        card = {"conta": "cc", "cartao": True}
        d = home(account("a", "Paga", 10, "2026-12-24", pago=True), account("b", "Salário", 5000, "2026-12-24", tipo="receita"), account("c", "Ajuste", 1, "2026-12-24", ajuste=True),
                 account("e", "Pulada", 9, "2026-12-24", pulado=True), account("k1", "Feira", 100, "2026-11-20", pago=True, **card), account("k2", "Farmácia", 40, "2026-11-21", pago=True, **card),
                 recurrences=[{"id": "r", "tipo": "despesa", "descricao": "Internet", "valor": 120, "dia": 24, "inicio": "2026-12"}], conta_aviso_dias=5)
        self.assertEqual(self.view(d), ("💸 Conta a pagar", "Hoje: Internet, R$ 120,00"), "o fixo do mês que falta pagar; a fatura paga, não")
        d["lancamentos"][-1]["pago"] = False
        self.assertEqual(self.view(d)[1], "• Hoje: Internet, R$ 120,00\n• Sáb, 26/12: Fatura Banco Azul · Ana, R$ 140,00\nTotal: R$ 260,00")
        d["lancamentos"].append(dict(d["lancamentos"][0], id="n", recorrencia="r", competencia="2026-12", descricao="Internet", valor=120))
        self.assertEqual(self.view(d)[1], "Sáb, 26/12: Fatura Banco Azul · Ana, R$ 140,00", "o fixo foi pago")
        self.assertIsNone(self.view(home()), "nada a pagar, nenhuma mensagem")

    def test_cada_conta_avisa_uma_vez_e_de_novo_ao_atrasar(self):
        d, done_list = home(account("a", "Aluguel", 1500, "2026-12-26"), account("b", "Luz", 180, "2026-12-28"), conta_aviso_dias=3), {}
        def day(n, month=12):
            o = V.what_to_notify("contas", d, date(2026, month, n), done_list)
            done_list.update(o[1] if o else {})
            return o and o[0]["message"].split("\n")
        self.assertEqual(day(22), None, "falta mais de 3 dias")
        self.assertEqual(day(23), ["Sáb, 26/12: Aluguel, R$ 1.500,00"])
        self.assertEqual(day(24), None, "a mesma conta não avisa de novo")
        self.assertEqual(day(25), ["Seg, 28/12: Luz, R$ 180,00"], "só a nova")
        self.assertEqual(day(26), None)
        self.assertEqual(day(27), ["Atrasada desde 26/12: Aluguel, R$ 1.500,00"], "atrasou")
        self.assertEqual(day(28), None, "a atrasada também avisa uma vez só")
        d["lancamentos"].append(account("c", "Gás", 60, "2026-12-30"))
        self.assertEqual(day(28), ["• Qua, 30/12: Gás, R$ 60,00", "• Atrasada desde 26/12: Aluguel, R$ 1.500,00"], "a atrasada vai junto no fim")
        d["lancamentos"][-1]["data"] = "2026-12-31"
        self.assertEqual(day(29)[0], "• Qui, 31/12: Gás, R$ 60,00", "mudou o vencimento: é outro aviso")

    def test_so_guarda_o_que_pode_voltar(self):
        self.assertEqual(V.stash({"f:cc|2026-12-26|2026-12-26": 1, "a|2026-08-25": 2, "b|2026-08-26": 2}, TODAY), {"f:cc|2026-12-26|2026-12-26": 1, "b|2026-08-26": 2})


class TestInvestments(unittest.TestCase):
    def test_7_dias_antes_e_no_dia(self):
        d, done_list = home(investments=[cdb(), cdb("i2", "LCI Verde", "2027-01-03", 2000), cdb("i3", "Poupança", ""), "lixo"]), {}
        def day(n, month=12, year=2026):
            o = V.what_to_notify("investimentos", d, date(year, month, n), done_list)
            done_list.update(o[1] if o else {})
            return o and (o[0]["title"], o[0]["message"])
        self.assertIsNone(day(23), "faltam 8 dias")
        self.assertEqual(day(24), ("🏦 Investimento que vence", "Qui, 31/12: CDB Azul, R$ 5.000,00"))
        self.assertIsNone(day(25))
        self.assertEqual(day(29), ("🏦 Investimento que vence", "Dom, 03/01: LCI Verde, R$ 2.000,00"), "o app ficou fora do ar no dia 27: avisa quando volta")
        self.assertEqual(day(31)[1], "Hoje: CDB Azul, R$ 5.000,00", "e no dia")
        self.assertIsNone(day(1, 1, 2027), "o que já venceu fica nos Avisos do Agora")
        self.assertIsNone(day(3, 2, 2027))

    def test_varios_numa_mensagem_so_com_o_valor_de_hoje(self):
        d = home(investments=[cdb("i2", "LCI Verde", "2026-12-31", 2000), cdb("i1", "CDB Azul", "2026-12-24", 1000, indexador="pre", taxa=10, data_valor="2025-12-24")])
        v = calc.today_value(d["investimentos"][1], d["indices"], True, TODAY)
        self.assertGreater(v, 1090)
        self.assertEqual(V.what_to_notify("investimentos", d, TODAY)[0], {"title": "🏦 Investimentos que vencem: 2", "message": f"• Hoje: CDB Azul, {calc.fmt_brl(v)}\n• Qui, 31/12: LCI Verde, R$ 2.000,00"})
        d["ajustes"]["corrigir"] = False
        self.assertIn("Hoje: CDB Azul, R$ 1.000,00", V.what_to_notify("investimentos", d, TODAY)[0]["message"], "sem o Corrigir valores, o que a pessoa pôs")


class TestSend(unittest.TestCase):
    def setUp(self):
        self.sent, self.logs = [], []
        self.file = os.path.join(os.path.dirname(os.environ["GERENCIA_DATA"]), "vence_aviso_teste.json")
        Replacing(self, TIP_NOTICES=A.Notices(fake_ha(self.sent), fake_ws, lambda *a: None), TOKEN="t", DUE_PATH=self.file, log=lambda *a: self.logs.append(" ".join(map(str, a))))
        self.addCleanup(lambda: os.path.exists(self.file) and os.remove(self.file))
        self.d = home(account("a", "Aluguel", 1500, "2026-12-25"), investments=[cdb()])

    def test_uma_mensagem_de_cada_assunto(self):
        self.assertEqual(S.due_time(self.d, AS_9), 4, "duas mensagens, nos dois celulares da Ana")
        self.assertEqual([(c, x["title"], x["message"], x["data"]["tag"], x["data"]["channel"]) for c, x in self.sent[::2]], [
            ("mobile_app_celular_da_ana", "GerencIA · 💸 Conta a pagar", "Amanhã: Aluguel, R$ 1.500,00", "gerencia-contas", "Contas que vencem"),
            ("mobile_app_celular_da_ana", "GerencIA · 🏦 Investimento que vence", "Qui, 31/12: CDB Azul, R$ 5.000,00", "gerencia-investimentos", "Investimentos que vencem")])
        self.d["lancamentos"].append(account("b", "Luz", 180, "2026-12-24"))
        self.assertEqual(S.due_time(self.d, AS_9.replace(hour=20)), 0, "uma vez por dia")
        self.assertEqual(S.due_time(self.d, AS_9.replace(day=25)), 2, "no outro dia, só o que é novo")
        self.assertEqual(self.sent[-1][1]["message"], "Atrasada desde 24/12: Luz, R$ 180,00", "o Aluguel e o CDB já foram")
        self.assertEqual(S.due_time(self.d, AS_9.replace(day=26)), 2)
        self.assertEqual(self.sent[-1][1]["message"], "• Atrasada desde 24/12: Luz, R$ 180,00\n• Atrasada desde 25/12: Aluguel, R$ 1.500,00")
        self.assertEqual(S.due_time(self.d, AS_9.replace(day=27)), 0)

    def test_o_toque_abre_a_tela(self):
        with mock.patch.object(S.TIP_NOTICES, "submit", return_value=1) as env:
            S.due_time(self.d, AS_9)
        self.assertEqual([x.kwargs["full_path"] for x in env.call_args_list], ["/caixa", "/investimentos"])

    def test_no_horario_e_so_ligado_com_alguem(self):
        for aj, now in (({"conta_aviso": False, "inv_aviso": False}, AS_9), ({"conta_aviso_para": [], "inv_aviso_para": []}, AS_9), ({}, AS_9.replace(hour=8, minute=59))):
            with self.subTest(aj=aj):
                self.assertEqual(S.due_time(dict(self.d, ajustes=dict(self.d["ajustes"], **aj)), now), 0)
        self.assertEqual((self.sent, os.path.exists(self.file)), ([], False), "nada anotado: avisa quando chegar a hora")
        self.d["ajustes"]["conta_aviso_hora"] = "18:30"
        self.assertEqual(S.due_time(self.d, AS_9), 2, "o do investimento, às 9h")
        self.assertEqual(S.due_time(self.d, AS_9.replace(hour=18, minute=30)), 2, "o das contas, no horário escolhido")

    def test_o_que_nao_chegou_tenta_de_10_em_10_minutos(self):
        self.d["investimentos"] = [cdb(due_d="2026-12-24")]
        Replacing(self, TIP_NOTICES=A.Notices(fake_ha(failure={"mobile_app_celular_da_ana", "mobile_app_relogio_da_ana"}), fake_ws, lambda *a: None))
        self.assertEqual(S.due_time(self.d, AS_9), 0)
        Replacing(self, TIP_NOTICES=A.Notices(fake_ha(self.sent), fake_ws, lambda *a: None))
        self.assertEqual(S.due_time(self.d, AS_9.replace(minute=9)), 0, "espera 10 minutos antes de tentar de novo")
        self.assertEqual(S.due_time(self.d, AS_9.replace(minute=10)), 4, "10 minutos depois, tenta de novo")
        self.assertEqual(self.sent[0][1]["message"], "Amanhã: Aluguel, R$ 1.500,00")
        self.assertEqual(self.sent[2][1]["message"], "Hoje: CDB Azul, R$ 5.000,00")
        self.assertEqual(S.due_time(self.d, AS_9.replace(hour=10)), 0, "entregue, não repete no mesmo dia")
        # Quem recebe sem celular: espera o dia seguinte
        d = home(account("z", "Gás", 60, "2026-12-26"), conta_aviso_para=["person.beto"], inv_aviso=False)
        self.assertEqual(S.due_time(d, AS_9.replace(day=26)), 0)
        d["ajustes"]["conta_aviso_para"] = ["person.beto", "person.ana"]
        self.assertEqual(S.due_time(d, AS_9.replace(day=26, minute=10)), 0, "sem celular, fica para o dia seguinte")
        self.assertEqual(S.due_time(d, AS_9.replace(day=27)), 2)

    def test_sem_ver_as_pessoas_da_casa_tenta_de_novo(self):
        with mock.patch.object(S, "_phones_of", side_effect=RuntimeError("caiu")):
            self.assertEqual(S.due_time(self.d, AS_9), 0)
        self.assertEqual(self.logs, ["Aviso (Contas que vencem): caiu", "Aviso (Investimentos que vencem): caiu"])
        self.assertEqual(list(S.read_json(self.file)), ["testes"], "só o assunto sem nada a dizer fica visto (1.212.0)")
        self.assertEqual(S.due_time(self.d, AS_9.replace(minute=1)), 4, "na volta seguinte")

    def test_sem_gravar_nao_manda(self):
        """Com o disco cheio, a mensagem sairia de novo a cada minuto."""
        with mock.patch.object(S.safe_files, "write", side_effect=OSError("disco cheio")):
            self.assertEqual(S.due_time(self.d, AS_9), 0)
        self.assertEqual(self.sent, [])

    def test_arquivo_estragado_e_nada_para_avisar(self):
        for bad in ("{", "[]", '{"contas": 3, "investimentos": {"dia": "2026-12-23", "feitas": null}}'):
            with self.subTest(arquivo=bad):
                with open(self.file, "w", encoding="utf-8") as g:
                    g.write(bad)
                self.assertEqual(S.due_time(self.d, AS_9), 4)
        self.assertEqual(S.due_time(home(), AS_9.replace(day=30)), 0)
        self.assertEqual(S.read_json(self.file)["contas"]["dia"], "2026-12-30", "o dia sem nada a pagar também fica anotado")

    def test_comecar_do_zero_esquece(self):
        S.due_time(self.d, AS_9)
        self.assertTrue(os.path.exists(self.file))
        S.reset_extras()
        self.assertFalse(os.path.exists(self.file))

    def test_a_rotina_de_minuto_em_minuto_confere(self):
        class End(BaseException):
            pass
        with mock.patch.object(S, "read_correctly", return_value=self.d), mock.patch.object(S, "due_time") as occasion, mock.patch.object(S.time, "sleep", side_effect=End), \
                mock.patch.multiple(S, promos_turn=mock.Mock(), ben_auto_turn=mock.Mock(), notice_hours_turn=mock.Mock()):
            with self.assertRaises(End):
                S.oport_routine()
        occasion.assert_called_once_with(self.d)

    def test_testar(self):
        with mock.patch.object(S, "load", return_value=home()):
            self.assertEqual(S.testar_aviso("u-ana", "contas"), {"enviados": 2})
            S.testar_aviso("u-ana", "investimentos")
        self.assertEqual([(x["title"], x["message"], x["data"]["tag"]) for _, x in self.sent[::2]], [
            ("GerencIA · 💸 Contas a pagar", "Nenhuma conta para avisar agora. Quando uma for vencer, o aviso vem assim.", "gerencia-contas-teste"),
            ("GerencIA · 🏦 Investimentos que vencem", "Nenhum investimento vence nos próximos dias. Quando um for vencer, o aviso vem assim.", "gerencia-investimentos-teste")])
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        with mock.patch.object(S, "load", return_value=home(account("a", "Luz", 180, yesterday))):
            S.testar_aviso("u-ana", "contas")
        self.assertEqual(self.sent[-1][1]["title"], "GerencIA · 💸 Conta atrasada", "com conta para avisar, a própria")
        self.assertFalse(os.path.exists(self.file), "o Testar não conta como avisada")
        Replacing(self, TIP_NOTICES=A.Notices(fake_ha(failure={"mobile_app_celular_da_ana", "mobile_app_relogio_da_ana"}), fake_ws, lambda *a: None))
        with mock.patch.object(S, "load", return_value=home()), self.assertRaisesRegex(ValueError, "não chegou"):
            S.testar_aviso("u-ana", "contas")


class TestTool(unittest.TestCase):
    """O CorrerIA liga, ajusta e diz como estão os avisos do que vence."""

    def use(self, d, **a):
        return F.call_fn("avisos_do_que_vence", a, d, TODAY)

    def test_ler_e_mudar(self):
        d = {"ajustes": {}}
        self.assertEqual(self.use(d), ("Contas que vencem: desligado.\nInvestimentos que vencem: desligado.", False), "sem nada, só diz como está")
        t, changed = self.use(d, assunto="contas", ligado=True, horario="18:30", dias_antes=3)
        self.assertEqual((t, changed), ("Contas que vencem: ligado, às 18:30, 3 dias antes. Ninguém recebe: escolha quem na tela, em Configurações › Opções.", True))
        self.assertEqual(d["ajustes"], {"conta_aviso": True, "conta_aviso_hora": "18:30", "conta_aviso_dias": 3})
        d["ajustes"].update(conta_aviso_para=["person.ana"], inv_aviso_para=["person.ana"])
        self.assertEqual(self.use(d, assunto="contas", dias_antes=1)[0], "Contas que vencem: ligado, às 18:30, 1 dia antes.")
        self.assertEqual(self.use(d, assunto="contas", dias_antes=0)[0], "Contas que vencem: ligado, às 18:30, no dia.")
        self.assertEqual(self.use(d, assunto="investimentos", ligado=True)[0], "Investimentos que vencem: ligado, às 09:00, 7 dias antes e no dia.")
        self.assertEqual(self.use(d, assunto="investimentos"), ("Investimentos que vencem: ligado, às 09:00, 7 dias antes e no dia.", False))
        self.assertEqual(self.use(d, assunto="contas", ligado=False)[0], "Contas que vencem: desligado.")

    def test_o_que_nao_vale(self):
        d = {"ajustes": {}}
        for a, error in (({"ligado": True}, "Diga o assunto"), ({"assunto": "bens"}, "contas ou investimentos"), ({"assunto": "investimentos", "horario": "10h"}, "HH:MM"),
                        ({"assunto": "investimentos", "dias_antes": 0}, "de 1 a 90 dias"), ({"assunto": "contas", "horario": "9h"}, "HH:MM"),
                        ({"assunto": "contas", "dias_antes": 31}, "de 0 a 30"), ({"assunto": "contas", "dias_antes": "3"}, "de 0 a 30")):
            with self.subTest(a=a), self.assertRaisesRegex(definitions.ToolError, error):
                self.use(d, **a)
        self.assertEqual(d["ajustes"], {}, "com o erro, nada muda")

    def test_o_investimento_com_o_prazo_da_casa(self):
        d = {"ajustes": {"inv_aviso": True, "inv_aviso_para": ["person.ana"]}, "investimentos": [cdb(due_d="2027-01-08")]}
        self.assertIsNone(V.what_to_notify("investimentos", d, TODAY), "faltam 15 dias, e o aviso de início é de 7")
        self.assertIn("ligado, às 10:30, 15 dias antes e no dia", self.use(d, assunto="investimentos", dias_antes=15, horario="10:30")[0])
        self.assertEqual(V.what_to_notify("investimentos", d, TODAY)[1], {"i1|2027-01-08": V.BEFORE})
        self.assertEqual([V.immediately("investimentos", d["ajustes"], datetime(2026, 12, 24, 10, m)) for m in (0, 30)], [False, True])


if __name__ == "__main__":
    unittest.main()
