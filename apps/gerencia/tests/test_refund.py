"""O reembolso que falta cair, as contas (refund.py) e as ferramentas do CorrerIA. Pessoas, contas e valores inventados."""
import json
import unittest
import unittest.mock as mock
from datetime import date

from tests.base import import_server
S = import_server()
from ai import chat  # noqa: E402
from ai import tools_gerencia as T  # noqa: E402
from data import tables  # noqa: E402
from services import income_tax  # noqa: E402
from integrations import shared_data  # noqa: E402
from services import refund as R  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

TODAY = date(2026, 11, 30)
BANKS = [{"id": "b-azul", "nome": "Banco Azul", "contas": [{"id": "k-ana", "pessoa": "Ana", "cartao": {"fecha": 25, "vence": 5}}, {"id": "k-beto", "pessoa": "Beto"}]}]
PLAN_DATA = {"a": "plano"}
COMPANY = {"a": "empresa", "prazo": 30}


def expense(id, value=400, refund_payment=PLAN_DATA, data="2026-11-10", **more):
    return {"id": id, "tipo": "despesa", "descricao": id.capitalize(), "valor": value, "categoria": "c-saude", "conta": "k-ana", "cartao": False, "data": data, "pago": True,
            **({"reembolso": refund_payment} if refund_payment is not False else {}), **more}


def input_data(id, value, data="2026-11-20", name="Depósito", **more):
    return {"id": id, "tipo": "receita", "descricao": name, "valor": value, "categoria": "", "conta": "k-ana", "cartao": False, "data": data, "pago": True, **more}


def recurring(**more):
    return {"id": "r-tel", "tipo": "despesa", "descricao": "Telefone", "valor": 60, "dia": 10, "inicio": "2026-01", "fim": None, "categoria": "", "conta": "k-ana", "cartao": False,
            "reembolso": {"a": "empresa", "prazo": 15, "desde": "2026-10"}, **more}


def home(*entry_list, recurrings=(), is_enabled=True):
    d = S.empty()
    d.update(bancos=json.loads(json.dumps(BANKS)), lancamentos=json.loads(json.dumps(entry_list)), recorrencias=json.loads(json.dumps(recurrings)))
    d["ajustes"]["reembolsos"] = is_enabled
    return S.normalize(d)


def short(d, today=TODAY):
    return [(i["id"], R.written_state(i), i["espera"], i["passou"]) for i in R.items(d, today)]


def did_close(e, came_back=None, a="plano", ok="2026-11-21"):
    return {"a": a, "entrada": e, "ok": ok, **({"prazo": 30} if a != "plano" else {}), **({"voltou": came_back} if came_back else {})}


class Status(unittest.TestCase):
    def test_as_situacoes_e_a_ordem(self):
        d = home(expense("dentista", 300), expense("consulta", 400, {"a": "plano", "pedido": "2026-10-25"}, "2026-10-20"), expense("hotel", 900, dict(COMPANY, espera=700), "2026-11-30"),
                 expense("taxi", 80, dict(COMPANY, pedido="2026-11-29"), "2026-11-28"), expense("passagem", 500, COMPANY, "2026-12-15", pago=False),
                 expense("exame", 200, did_close("e-1")), expense("vacina", 90, {"a": "plano", "desistiu": "2026-11-22"}), input_data("e-1", 150), expense("mercado", 50, False))
        self.assertEqual(short(d), [("consulta", "Pedido há 36 dias", 400, True), ("dentista", "Falta pedir", 300, False), ("hotel", "Falta pedir", 700, False),
                                    ("taxi", "Pedido ontem", 80, False), ("passagem", "Falta pagar o gasto", 500, False),
                                    ("vacina", "Não vai voltar", 90, False), ("exame", "Voltou R$ 150,00", 200, False)])
        self.assertEqual([i["dias"] for i in R.open_items(d, TODAY)], [36, 20, 0, 1, 0])
        self.assertEqual(R.text(d, TODAY)["falta_cair"], 1980)

    def test_o_prazo(self):
        """O do plano é o da ANS, contado do pedido, ou o do contrato; o dos outros, o que a pessoa diz; 0 não avisa."""
        for x, passed in (({"a": "plano", "pedido": "2026-10-31"}, False), ({"a": "plano", "pedido": "2026-10-30"}, True), ({"a": "plano", "pedido": "2026-10-30", "prazo": 90}, False), ({"a": "plano", "pedido": "2026-11-14", "prazo": 15}, True), ({"a": "empresa", "prazo": 15, "pedido": "2026-11-14"}, True),
                          ({"a": "empresa", "prazo": 60, "pedido": "2026-10-30"}, False), ({"a": "empresa", "prazo": 0, "pedido": "2026-01-30"}, False)):
            with self.subTest(x):
                self.assertIs(R.items(home(expense("g", 10, x, "2026-01-02")), TODAY)[0]["passou"], passed)

    def test_the_deadline_of_the_plan_comes_from_the_table(self):
        self.addCleanup(R.use_table, tables.TABLES.data(tables.HEALTH_PLAN))
        with mock.patch.object(tables.TABLES, "data", lambda name: {"reembolso": 10}):
            tables.TABLES.changed(tables.HEALTH_PLAN)
        d = home(expense("consulta", 400, {"a": "plano", "pedido": "2026-11-15"}, "2026-11-10"), expense("exame", 100, {"a": "plano", "pedido": "2026-11-15", "prazo": 20}, "2026-11-10"))
        self.assertEqual([(i["prazo"], i["passou"]) for i in R.items(d, TODAY)], [(10, True), (20, False)])
        for bad in ({}, [], {"reembolso": 0}, {"reembolso": 9999}, {"reembolso": "30"}, {"reembolso": True}):
            with self.assertRaises(ValueError):
                tables.TABLES.valid[tables.HEALTH_PLAN](bad)

    def test_quem(self):
        for x, name in ((PLAN_DATA, "Plano de saúde"), (COMPANY, "Empresa"), ({"a": "pessoa", "nome": "  Beto  "}, "Beto"), ({"a": "outro"}, "Outro")):
            self.assertEqual(R.items(home(expense("g", 10, x)), TODAY)[0]["quem"], name)

    def test_a_compra_em_parcelas_e_uma_so(self):
        p = {"a": "empresa", "prazo": 30}
        ps = [expense(f"p{n}", 100, p, f"2026-{9 + n}-05", cartao=True, pago=False, grupo="g-1", parcela=f"{n}/3") for n in (1, 2, 3)]
        d = home(*ps)
        i, = R.items(d, TODAY)
        self.assertEqual((i["id"], i["ids"], i["valor"], i["data"], i["estado"], i["dias"]), ("p1", ["p1", "p2", "p3"], 300, "2026-10-05", "pedir", 56))
        d = home(*[dict(x, cartao=False) for x in ps])
        self.assertEqual(R.items(d, TODAY)[0]["estado"], "pagar")

    def test_no_cartao_conta_o_dia_da_compra(self):
        d = home(expense("remedio", 80, data="2026-11-26", cartao=True, pago=False), expense("prevista", 80, data="2026-12-02", cartao=True, pago=False))
        self.assertEqual([(i["id"], i["estado"], i["dias"]) for i in R.items(d, TODAY)], [("remedio", "pedir", 4), ("prevista", "pagar", 0)])

    def test_o_fixo_vale_do_mes_em_diante(self):
        months = [{"id": f"l-{ym}", "tipo": "despesa", "descricao": "Telefone", "valor": 60, "data": f"{ym}-10", "pago": paid, "conta": "k-ana", "recorrencia": "r-tel", "competencia": ym}
                 for ym, paid in (("2026-09", True), ("2026-10", True), ("2026-11", False))]
        self.assertEqual([i["id"] for i in R.items(home(*months, recurrings=[recurring()]), TODAY)], ["l-2026-10"], "o mês sem pagar não entra")
        months[1]["reembolso"] = None
        months[2]["pago"] = True
        d = home(*months, recurrings=[recurring()])
        self.assertEqual([i["id"] for i in R.items(d, TODAY)], ["l-2026-11"], "o mês que não pede vale por si")
        self.assertEqual([(i["id"], i["estado"]) for i in R.items(home(recurrings=[recurring(cartao=True)]), TODAY)], [("v:r-tel:2026-10", "pedir"), ("v:r-tel:2026-11", "pedir")])

    def test_ha(self):
        self.assertEqual([R.ha(n) for n in (-1, 0, 1, 2)], ["hoje", "hoje", "ontem", "há 2 dias"])


class Stash(unittest.TestCase):
    def test_o_que_nao_serve_sai(self):
        for x, correct in (("plano", None), ({"a": "vizinho"}, None), ({"a": "plano", "nome": "Unimed", "prazo": 0, "espera": -3, "pedido": "ontem"}, {"a": "plano"}), ({"a": "plano", "prazo": 90}, {"a": "plano", "prazo": 90}),
                         ({"a": "pessoa", "nome": "Beto", "prazo": 9999, "espera": True}, {"a": "pessoa", "nome": "Beto", "prazo": 30}),
                         ({"a": "empresa", "prazo": 0, "espera": 10.456, "pedido": "2026-11-01", "desistiu": "2026-11-02", "entrada": "e-1", "ok": "2026-11-02"},
                          {"a": "empresa", "prazo": 0, "espera": 10.46, "pedido": "2026-11-01", "desistiu": "2026-11-02"}),
                         ({"a": "plano", "entrada": "e-1"}, {"a": "plano"}), ({"a": "plano", "entrada": "e-1", "ok": "2026-11-02", "voltou": 5}, {"a": "plano", "entrada": "e-1", "ok": "2026-11-02", "voltou": 5})):
            with self.subTest(x):
                self.assertEqual(R.clear_one(x), correct)
        self.assertEqual(R.clear_one({"a": "plano", "pedido": "2026-11-01", "desde": "2026-13"}, True), {"a": "plano"})
        self.assertEqual(R.clear_one({"a": "plano", "desde": "2026-11"}, True), {"a": "plano", "desde": "2026-11"})

    def test_so_em_despesa(self):
        d = home(input_data("e-1", 10, reembolso=PLAN_DATA), expense("a", 10, aporte=True), expense("b", 10, None), expense("c", 10, None, recorrencia="r-tel", competencia="2026-11"), recurrings=[recurring(tipo="receita")])
        self.assertEqual([x.get("reembolso", "sem") for x in d["lancamentos"]], ["sem", "sem", "sem", None])
        self.assertNotIn("reembolso", d["recorrencias"][0])

    def test_apagar_a_entrada_reabre(self):
        x = dict(did_close("e-1", 100), pedido="2026-11-12")
        d = home(expense("consulta", 400, x), input_data("e-1", 150))
        self.assertEqual(short(d)[0][1], "Voltou R$ 100,00")
        for touches in (lambda d: d["lancamentos"].pop(1), lambda d: d["lancamentos"][1].update(pulado=True), lambda d: d["lancamentos"][1].update(tipo="despesa")):
            n = json.loads(json.dumps(d))
            touches(n)
            n = S.normalize(n)
            self.assertEqual(n["lancamentos"][0]["reembolso"], {"a": "plano", "pedido": "2026-11-12"})
            self.assertEqual(short(n)[0][1], "Pedido há 18 dias")
        d["lancamentos"][1]["valor"] = 70
        self.assertEqual(R.items(d, TODAY)[0]["voltou"], 70, "nunca mais do que a entrada")

    def test_a_chave(self):
        d = S.normalize({"ajustes": {"reembolsos": "sim"}})
        self.assertIs(d["ajustes"]["reembolsos"], False)
        self.assertIs(S.features(d)["reembolsos"], False)
        self.assertNotIn("reembolsos", [f["nome"] for f in definitions.item_list(S.features(d))])
        self.assertIn("mudar_reembolso", [f["nome"] for f in definitions.item_list(S.features(home()))])


class Inputs(unittest.TestCase):
    def ids(self, d, k=0):
        return [e["id"] for e in R.inputs(d, R.items(d, TODAY)[k], TODAY)]

    def test_da_mais_parecida_para_a_menos(self):
        d = home(expense("consulta", 400), input_data("longe", 5000), input_data("perto", 390), input_data("nome", 200, name="REEMBOLSO UNIMED"), input_data("categoria", 100, categoria="c-reembolso"),
                 input_data("quem", 250, name="Plano de saude"), input_data("nova", 5000, "2026-11-25"))
        self.assertEqual(self.ids(d), ["perto", "quem", "nome", "categoria", "nova", "longe"])

    def test_as_que_nao_servem(self):
        d = home(expense("consulta", 400), input_data("antes", 400, "2026-11-09"), input_data("depois", 400, "2026-12-01"), input_data("prevista", 400, pago=False), input_data("ajuste", 400, ajuste=True),
                 input_data("fatura", 400, dif_fatura=True), input_data("pulada", 400, pulado=True), expense("outro", 400, False), input_data("zero", 0), input_data("estorno", 400, cartao=True, pago=False))
        self.assertEqual(self.ids(d), ["estorno"])

    def test_um_deposito_fecha_varios(self):
        d = home(expense("consulta", 400, did_close("e-1", 300)), expense("exame", 200), input_data("e-1", 450))
        exam = next(i for i in R.items(d, TODAY) if i["id"] == "exame")
        e, = R.inputs(d, exam, TODAY)
        self.assertEqual((e["valor"], e["livre"], e["sugere"]), (450, 150, 150))
        query = next(i for i in R.items(d, TODAY) if i["id"] == "consulta")
        self.assertEqual(R.inputs(d, query, TODAY)[0]["sugere"], 400, "a dele mesma não conta, e nunca mais do que o gasto")
        d["lancamentos"][0]["reembolso"].pop("voltou")
        self.assertEqual(R.inputs(d, exam, TODAY), [])


class NoApp(unittest.TestCase):
    """Os avisos, a Conversa, o Imposto de renda e as ferramentas do CorrerIA."""

    def uses(self, d, tool, **a):
        t, changed = T.call_fn(tool, a, d, TODAY)
        d.update(S.normalize(d))
        return t if changed else json.loads(t)

    def deny(self, d, tool, says, **a):
        with self.assertRaisesRegex(definitions.ToolError, says):
            T.call_fn(tool, a, d, TODAY)

    def test_os_avisos(self):
        d = home(expense("consulta", 400, {"a": "plano", "pedido": "2026-10-25"}, "2026-10-20"), expense("exame", 100, data="2026-11-23"), expense("novo", 100, data="2026-11-24"))
        self.assertEqual([(x["id"], x["tipo"], x["n"], x["valor"], x["titulo"], x["texto"]) for x in shared_data.notices(d, today=TODAY)], [
            ("reembolso:prazo", "venceu", 1, 400, "Um reembolso passou do prazo", "Consulta · Plano de saúde · pedido há 36 dias"),
            ("reembolso:pedir", "vence", 1, 100, "Falta pedir um reembolso", "Exame · Plano de saúde · gasto há 7 dias")])
        d = home(*[expense(f"g{n}", 100, {"a": "plano", "pedido": "2026-10-25"} if n < 2 else PLAN_DATA, "2026-10-20") for n in range(5)])
        self.assertEqual([(x["titulo"], x["texto"], x["valor"]) for x in R.notices(d, TODAY)], [("2 reembolsos passaram do prazo", "G0, G1", 200), ("Falta pedir 3 reembolsos", "G2, G3, G4", 300)])
        self.assertEqual(R.notices(home(expense("consulta"), is_enabled=False), TODAY), [])
        # depois de quantos dias lembrar, quem escolhe é a casa
        d = home(expense("exame", 100, data="2026-11-27"))
        self.assertEqual(R.notices(d, TODAY), [], "gasto há 3 dias")
        d["ajustes"]["reembolso_dias"] = 3
        self.assertEqual([x["titulo"] for x in R.notices(d, TODAY)], ["Falta pedir um reembolso"])

    def test_a_conversa(self):
        d = home(expense("consulta", 400, {"a": "plano", "pedido": "2026-10-25"}, "2026-10-20"), expense("hotel", 100, {"a": "empresa", "prazo": 0}))
        t = chat.summary(d, TODAY)
        self.assertIn("Reembolsos que faltam cair, R$ 500,00", t)
        self.assertIn("Consulta | 2026-10-20 | R$ 400,00 | Plano de saúde | Pedido há 36 dias (passou do prazo) | 30 dias", t)
        self.assertIn("Hotel | 2026-11-10 | R$ 100,00 | Empresa | Falta pedir | sem", t)
        d["ajustes"]["reembolsos"] = False
        self.assertNotIn("Reembolsos", chat.summary(d, TODAY))

    def test_o_que_voltou_sai_do_imposto(self):
        go_to = {"quem": "Ana", "doc": ""}
        d = home(expense("consulta", 400, did_close("e-1", 250), ir=dict(go_to, volta=99)), expense("exame", 100, ir=dict(go_to, volta=30)), input_data("e-1", 300))
        self.assertEqual({g["nome"]: g["valor"] for g in income_tax.expenses(d, TODAY)}, {"Consulta": 150, "Exame": 70}, "o reembolso que caiu vale no lugar do campo")
        ps = [expense(f"p{n}", 100, did_close("e-1", 100), f"2026-0{n}-05", grupo="g-1", parcela=f"{n}/3", ir=go_to) for n in (1, 2, 3)]
        d = home(*ps, input_data("e-1", 300))
        self.assertEqual([g["valor"] for g in income_tax.expenses(d, TODAY)], [66.67, 66.66, 66.67], "cada parcela com a parte dela, e a soma é o que voltou")

    def test_ver_pelo_correria(self):
        d = home(expense("consulta", 400, {"a": "plano", "pedido": "2026-11-12"}), expense("exame", 100, did_close("e-1", 60)), expense("vacina", 50, {"a": "plano", "desistiu": "2026-11-30"}),
                 expense("curso", 70, dict(COMPANY, prazo=0), "2026-12-09", pago=False), input_data("e-1", 300))
        r = self.uses(d, "reembolsos")
        self.assertEqual(r["falta_cair"], 470)
        self.assertNotIn("fechados", r)
        self.assertEqual(r["reembolsos"][0], {"id": "consulta", "gasto": "Consulta", "data": "2026-11-10", "valor": 400, "de_quem": "Plano de saúde", "situacao": "Pedido há 18 dias", "espera": 400,
                                              "pedido_em": "2026-11-12", "passou_do_prazo": False, "prazo_dias": 30,
                                              "entradas_que_podem_ser": [{"id": "e-1", "data": "2026-11-20", "nome": "Depósito", "valor": 300, "livre": 240}]})
        self.assertEqual(r["reembolsos"][1]["situacao"], "Falta pagar o gasto")
        self.assertEqual([(x["situacao"], x.get("voltou")) for x in self.uses(d, "reembolsos", fechados=True)["fechados"]], [("Não vai voltar", None), ("Voltou R$ 60,00", 60)])
        self.assertEqual(self.uses(home(), "reembolsos")["aviso"], "Nenhum reembolso falta cair.")
        self.assertIn("desligado", self.uses(home(is_enabled=False), "reembolsos")["aviso"])
        self.assertEqual(self.uses(home(expense("a")), "reembolsos")["reembolsos"][0]["dias_desde_o_gasto"], 20)

    def test_do_marcar_ao_caiu(self):
        d = home(expense("consulta", 400, False), input_data("e-1", 300, categoria="c-outros-receb"), input_data("e-2", 50, categoria="c-salario"))
        self.assertEqual(self.uses(d, "mudar_reembolso", acao="marcar", id="consulta", a_quem="plano", espera=280), "Consulta: Falta pedir. Quem devolve: Plano de saúde. id: consulta")
        self.assertEqual(d["lancamentos"][0]["reembolso"], {"a": "plano", "espera": 280})
        self.assertIn("Pedido há 15 dias", self.uses(d, "mudar_reembolso", acao="pedi", id="consulta", data="2026-11-15"))
        self.assertIn("Voltou R$ 300,00", self.uses(d, "mudar_reembolso", acao="caiu", id="consulta", entrada="e-1"))
        self.assertEqual(d["lancamentos"][0]["reembolso"], {"a": "plano", "espera": 280, "pedido": "2026-11-15", "entrada": "e-1", "ok": "2026-11-30"})
        self.assertEqual(d["lancamentos"][1]["categoria"], "c-reembolso", "a entrada sem categoria passa a Reembolso")
        self.assertIn("Pedido há 15 dias", self.uses(d, "mudar_reembolso", acao="reabrir", id="consulta"))
        self.assertIn("Voltou R$ 20,00", self.uses(d, "mudar_reembolso", acao="caiu", id="consulta", entrada="e-2", valor=20))
        self.assertEqual((d["lancamentos"][2]["categoria"], d["lancamentos"][0]["reembolso"]["voltou"]), ("c-salario", 20))
        self.assertIn("Não vai voltar", self.uses(d, "mudar_reembolso", acao="nao_volta", id="consulta"))
        self.assertEqual(self.uses(d, "mudar_reembolso", acao="tirar", id="consulta"), "Tirado dos reembolsos: Consulta.")
        self.assertNotIn("reembolso", d["lancamentos"][0])

    def test_the_plan_does_not_inherit_the_deadline_of_the_company(self):
        d = home(expense("consulta", 400, dict(COMPANY, prazo=60)))
        self.uses(d, "mudar_reembolso", acao="marcar", id="consulta", a_quem="plano")
        self.assertEqual(d["lancamentos"][0]["reembolso"], {"a": "plano"})
        self.uses(d, "mudar_reembolso", acao="marcar", id="consulta", prazo_dias=45)
        self.assertEqual(d["lancamentos"][0]["reembolso"], {"a": "plano", "prazo": 45}, "o do contrato")

    def test_lancar_a_entrada(self):
        d = home(expense("viagem", 900, COMPANY))
        self.assertIn("Voltou R$ 850,00", self.uses(d, "mudar_reembolso", acao="caiu", id="viagem", valor=850, data="2026-11-28", conta="k-ana"))
        e = d["lancamentos"][1]
        self.assertEqual((e["tipo"], e["descricao"], e["valor"], e["categoria"], e["data"], e["pago"], e["conta"]), ("receita", "Reembolso: Viagem", 850, "c-reembolso", "2026-11-28", True, "k-ana"))
        d = home(expense("viagem", 900, COMPANY))
        d["categorias"] = [c for c in d["categorias"] if c["id"] != "c-reembolso"]
        self.uses(d, "mudar_reembolso", acao="caiu", id="viagem", valor=850)
        self.assertEqual(d["lancamentos"][1]["categoria"], "", "sem a categoria, a entrada fica sem")

    def test_as_parcelas_e_o_fixo(self):
        d = home(*[expense(f"p{n}", 100, False, f"2026-{9 + n}-05", grupo="g-1", parcela=f"{n}/3", pago=n < 3) for n in (1, 2, 3)])
        self.uses(d, "mudar_reembolso", acao="marcar", id="p2", a_quem="pessoa", nome="Beto", prazo_dias=15)
        self.assertEqual({json.dumps(l["reembolso"]) for l in d["lancamentos"]}, {json.dumps({"a": "pessoa", "nome": "Beto", "prazo": 15})})
        self.assertIn("id: p1", self.uses(d, "mudar_reembolso", acao="pedi", id="p3"))
        self.uses(d, "mudar_reembolso", acao="tirar", id="p1")
        self.assertEqual(R.items(d, TODAY), [])
        d = home(recurrings=[recurring(cartao=True)])
        self.assertIn("Telefone: Pedido hoje", self.uses(d, "mudar_reembolso", acao="pedi", id="v:r-tel:2026-11"))
        self.assertEqual((d["lancamentos"][0]["competencia"], d["lancamentos"][0]["reembolso"]["pedido"]), ("2026-11", "2026-11-30"), "o mês do fixo no cartão passa a estar lançado")
        self.uses(d, "mudar_reembolso", acao="tirar", id="v:r-tel:2026-10")
        self.assertEqual([i["data"] for i in R.items(d, TODAY)], ["2026-11-10"], "só o mês pedido sai")

    def test_o_que_nao_vale(self):
        d = home(expense("consulta", 400), expense("mercado", 100, False), input_data("e-1", 100), input_data("e-0", 100, "2026-10-01"))
        for says, a in (("acao: marcar, pedi", {"acao": "pagar", "id": "consulta"}), ("Falta o id", {"acao": "pedi"}), ("não está marcado", {"acao": "pedi", "id": "mercado"}),
                       ("Só uma despesa", {"acao": "marcar", "id": "e-1", "a_quem": "plano"}), ("Diga quem devolve", {"acao": "marcar", "id": "mercado"}),
                       ("Diga o nome", {"acao": "marcar", "id": "mercado", "a_quem": "pessoa"}), ("do dia do gasto até hoje", {"acao": "pedi", "id": "consulta", "data": "2026-11-01"}),
                       ("Essa entrada não serve", {"acao": "caiu", "id": "consulta", "entrada": "e-0"}), ("só sobram R\\$ 100,00", {"acao": "caiu", "id": "consulta", "entrada": "e-1", "valor": 130}),
                       ("qual entrada", {"acao": "caiu", "id": "consulta"}), ("do dia do gasto até hoje", {"acao": "caiu", "id": "consulta", "valor": 10, "data": "2026-12-01"})):
            with self.subTest(says):
                self.deny(d, "mudar_reembolso", says, **a)
        self.deny(home(is_enabled=False), "mudar_reembolso", "desligados", acao="pedi", id="x")


if __name__ == "__main__":
    unittest.main()
