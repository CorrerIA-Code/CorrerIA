"""O reembolso que falta cair, as contas (refund.py) e as ferramentas do CorrerIA. Pessoas, contas e valores inventados."""
import json
import unittest
import unittest.mock as mock
from datetime import date

from tests.base import importar_servidor
S = importar_servidor()
from ai import chat  # noqa: E402
from ai import tools_gerencia as T  # noqa: E402
from data import tables  # noqa: E402
from services import income_tax  # noqa: E402
from integrations import shared_data  # noqa: E402
from services import refund as R  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

HOJE = date(2026, 11, 30)
BANCOS = [{"id": "b-azul", "nome": "Banco Azul", "contas": [{"id": "k-ana", "pessoa": "Ana", "cartao": {"fecha": 25, "vence": 5}}, {"id": "k-beto", "pessoa": "Beto"}]}]
PLANO = {"a": "plano"}
EMPRESA = {"a": "empresa", "prazo": 30}


def gasto(id, valor=400, reembolso=PLANO, data="2026-11-10", **mais):
    return {"id": id, "tipo": "despesa", "descricao": id.capitalize(), "valor": valor, "categoria": "c-saude", "conta": "k-ana", "cartao": False, "data": data, "pago": True,
            **({"reembolso": reembolso} if reembolso is not False else {}), **mais}


def entrada(id, valor, data="2026-11-20", nome="Depósito", **mais):
    return {"id": id, "tipo": "receita", "descricao": nome, "valor": valor, "categoria": "", "conta": "k-ana", "cartao": False, "data": data, "pago": True, **mais}


def fixo(**mais):
    return {"id": "r-tel", "tipo": "despesa", "descricao": "Telefone", "valor": 60, "dia": 10, "inicio": "2026-01", "fim": None, "categoria": "", "conta": "k-ana", "cartao": False,
            "reembolso": {"a": "empresa", "prazo": 15, "desde": "2026-10"}, **mais}


def casa(*lancs, fixos=(), ligado=True):
    d = S.vazio()
    d.update(bancos=json.loads(json.dumps(BANCOS)), lancamentos=json.loads(json.dumps(lancs)), recorrencias=json.loads(json.dumps(fixos)))
    d["ajustes"]["reembolsos"] = ligado
    return S.normalizar(d)


def curto(d, hoje=HOJE):
    return [(i["id"], R.estado_escrito(i), i["espera"], i["passou"]) for i in R.itens(d, hoje)]


def fechou(e, voltou=None, a="plano", ok="2026-11-21"):
    return {"a": a, "entrada": e, "ok": ok, **({"prazo": 30} if a != "plano" else {}), **({"voltou": voltou} if voltou else {})}


class Situacao(unittest.TestCase):
    def test_as_situacoes_e_a_ordem(self):
        d = casa(gasto("dentista", 300), gasto("consulta", 400, {"a": "plano", "pedido": "2026-10-25"}, "2026-10-20"), gasto("hotel", 900, dict(EMPRESA, espera=700), "2026-11-30"),
                 gasto("taxi", 80, dict(EMPRESA, pedido="2026-11-29"), "2026-11-28"), gasto("passagem", 500, EMPRESA, "2026-12-15", pago=False),
                 gasto("exame", 200, fechou("e-1")), gasto("vacina", 90, {"a": "plano", "desistiu": "2026-11-22"}), entrada("e-1", 150), gasto("mercado", 50, False))
        self.assertEqual(curto(d), [("consulta", "Pedido há 36 dias", 400, True), ("dentista", "Falta pedir", 300, False), ("hotel", "Falta pedir", 700, False),
                                    ("taxi", "Pedido ontem", 80, False), ("passagem", "Falta pagar o gasto", 500, False),
                                    ("vacina", "Não vai voltar", 90, False), ("exame", "Voltou R$ 150,00", 200, False)])
        self.assertEqual([i["dias"] for i in R.abertos(d, HOJE)], [36, 20, 0, 1, 0])
        self.assertEqual(R.texto(d, HOJE)["falta_cair"], 1980)

    def test_o_prazo(self):
        """O do plano é o da ANS, contado do pedido, ou o do contrato; o dos outros, o que a pessoa diz; 0 não avisa."""
        for x, passou in (({"a": "plano", "pedido": "2026-10-31"}, False), ({"a": "plano", "pedido": "2026-10-30"}, True), ({"a": "plano", "pedido": "2026-10-30", "prazo": 90}, False), ({"a": "plano", "pedido": "2026-11-14", "prazo": 15}, True), ({"a": "empresa", "prazo": 15, "pedido": "2026-11-14"}, True),
                          ({"a": "empresa", "prazo": 60, "pedido": "2026-10-30"}, False), ({"a": "empresa", "prazo": 0, "pedido": "2026-01-30"}, False)):
            with self.subTest(x):
                self.assertIs(R.itens(casa(gasto("g", 10, x, "2026-01-02")), HOJE)[0]["passou"], passou)

    def test_the_deadline_of_the_plan_comes_from_the_table(self):
        self.addCleanup(R.use_table, tables.TABLES.data(tables.HEALTH_PLAN))
        with mock.patch.object(tables.TABLES, "data", lambda name: {"reembolso": 10}):
            tables.TABLES.changed(tables.HEALTH_PLAN)
        d = casa(gasto("consulta", 400, {"a": "plano", "pedido": "2026-11-15"}, "2026-11-10"), gasto("exame", 100, {"a": "plano", "pedido": "2026-11-15", "prazo": 20}, "2026-11-10"))
        self.assertEqual([(i["prazo"], i["passou"]) for i in R.itens(d, HOJE)], [(10, True), (20, False)])
        for bad in ({}, [], {"reembolso": 0}, {"reembolso": 400}, {"reembolso": "30"}, {"reembolso": True}):
            with self.assertRaises(ValueError):
                tables.TABLES.valid[tables.HEALTH_PLAN](bad)

    def test_quem(self):
        for x, nome in ((PLANO, "Plano de saúde"), (EMPRESA, "Empresa"), ({"a": "pessoa", "nome": "  Beto  "}, "Beto"), ({"a": "outro"}, "Outro")):
            self.assertEqual(R.itens(casa(gasto("g", 10, x)), HOJE)[0]["quem"], nome)

    def test_a_compra_em_parcelas_e_uma_so(self):
        p = {"a": "empresa", "prazo": 30}
        ps = [gasto(f"p{n}", 100, p, f"2026-{9 + n}-05", cartao=True, pago=False, grupo="g-1", parcela=f"{n}/3") for n in (1, 2, 3)]
        d = casa(*ps)
        i, = R.itens(d, HOJE)
        self.assertEqual((i["id"], i["ids"], i["valor"], i["data"], i["estado"], i["dias"]), ("p1", ["p1", "p2", "p3"], 300, "2026-10-05", "pedir", 56))
        d = casa(*[dict(x, cartao=False) for x in ps])
        self.assertEqual(R.itens(d, HOJE)[0]["estado"], "pagar")

    def test_no_cartao_conta_o_dia_da_compra(self):
        d = casa(gasto("remedio", 80, data="2026-11-26", cartao=True, pago=False), gasto("prevista", 80, data="2026-12-02", cartao=True, pago=False))
        self.assertEqual([(i["id"], i["estado"], i["dias"]) for i in R.itens(d, HOJE)], [("remedio", "pedir", 4), ("prevista", "pagar", 0)])

    def test_o_fixo_vale_do_mes_em_diante(self):
        meses = [{"id": f"l-{ym}", "tipo": "despesa", "descricao": "Telefone", "valor": 60, "data": f"{ym}-10", "pago": pago, "conta": "k-ana", "recorrencia": "r-tel", "competencia": ym}
                 for ym, pago in (("2026-09", True), ("2026-10", True), ("2026-11", False))]
        self.assertEqual([i["id"] for i in R.itens(casa(*meses, fixos=[fixo()]), HOJE)], ["l-2026-10"], "o mês sem pagar não entra")
        meses[1]["reembolso"] = None
        meses[2]["pago"] = True
        d = casa(*meses, fixos=[fixo()])
        self.assertEqual([i["id"] for i in R.itens(d, HOJE)], ["l-2026-11"], "o mês que não pede vale por si")
        self.assertEqual([(i["id"], i["estado"]) for i in R.itens(casa(fixos=[fixo(cartao=True)]), HOJE)], [("v:r-tel:2026-10", "pedir"), ("v:r-tel:2026-11", "pedir")])

    def test_ha(self):
        self.assertEqual([R.ha(n) for n in (-1, 0, 1, 2)], ["hoje", "hoje", "ontem", "há 2 dias"])


class Guardar(unittest.TestCase):
    def test_o_que_nao_serve_sai(self):
        for x, certo in (("plano", None), ({"a": "vizinho"}, None), ({"a": "plano", "nome": "Unimed", "prazo": 0, "espera": -3, "pedido": "ontem"}, {"a": "plano"}), ({"a": "plano", "prazo": 90}, {"a": "plano", "prazo": 90}),
                         ({"a": "pessoa", "nome": "Beto", "prazo": 999, "espera": True}, {"a": "pessoa", "nome": "Beto", "prazo": 30}),
                         ({"a": "empresa", "prazo": 0, "espera": 10.456, "pedido": "2026-11-01", "desistiu": "2026-11-02", "entrada": "e-1", "ok": "2026-11-02"},
                          {"a": "empresa", "prazo": 0, "espera": 10.46, "pedido": "2026-11-01", "desistiu": "2026-11-02"}),
                         ({"a": "plano", "entrada": "e-1"}, {"a": "plano"}), ({"a": "plano", "entrada": "e-1", "ok": "2026-11-02", "voltou": 5}, {"a": "plano", "entrada": "e-1", "ok": "2026-11-02", "voltou": 5})):
            with self.subTest(x):
                self.assertEqual(R.limpar_um(x), certo)
        self.assertEqual(R.limpar_um({"a": "plano", "pedido": "2026-11-01", "desde": "2026-13"}, True), {"a": "plano"})
        self.assertEqual(R.limpar_um({"a": "plano", "desde": "2026-11"}, True), {"a": "plano", "desde": "2026-11"})

    def test_so_em_despesa(self):
        d = casa(entrada("e-1", 10, reembolso=PLANO), gasto("a", 10, aporte=True), gasto("b", 10, None), gasto("c", 10, None, recorrencia="r-tel", competencia="2026-11"), fixos=[fixo(tipo="receita")])
        self.assertEqual([x.get("reembolso", "sem") for x in d["lancamentos"]], ["sem", "sem", "sem", None])
        self.assertNotIn("reembolso", d["recorrencias"][0])

    def test_apagar_a_entrada_reabre(self):
        x = dict(fechou("e-1", 100), pedido="2026-11-12")
        d = casa(gasto("consulta", 400, x), entrada("e-1", 150))
        self.assertEqual(curto(d)[0][1], "Voltou R$ 100,00")
        for mexe in (lambda d: d["lancamentos"].pop(1), lambda d: d["lancamentos"][1].update(pulado=True), lambda d: d["lancamentos"][1].update(tipo="despesa")):
            n = json.loads(json.dumps(d))
            mexe(n)
            n = S.normalizar(n)
            self.assertEqual(n["lancamentos"][0]["reembolso"], {"a": "plano", "pedido": "2026-11-12"})
            self.assertEqual(curto(n)[0][1], "Pedido há 18 dias")
        d["lancamentos"][1]["valor"] = 70
        self.assertEqual(R.itens(d, HOJE)[0]["voltou"], 70, "nunca mais do que a entrada")

    def test_a_chave(self):
        d = S.normalizar({"ajustes": {"reembolsos": "sim"}})
        self.assertIs(d["ajustes"]["reembolsos"], False)
        self.assertIs(S.recursos(d)["reembolsos"], False)
        self.assertNotIn("reembolsos", [f["nome"] for f in definitions.lista(S.recursos(d))])
        self.assertIn("mudar_reembolso", [f["nome"] for f in definitions.lista(S.recursos(casa()))])


class Entradas(unittest.TestCase):
    def ids(self, d, k=0):
        return [e["id"] for e in R.entradas(d, R.itens(d, HOJE)[k], HOJE)]

    def test_da_mais_parecida_para_a_menos(self):
        d = casa(gasto("consulta", 400), entrada("longe", 5000), entrada("perto", 390), entrada("nome", 200, nome="REEMBOLSO UNIMED"), entrada("categoria", 100, categoria="c-reembolso"),
                 entrada("quem", 250, nome="Plano de saude"), entrada("nova", 5000, "2026-11-25"))
        self.assertEqual(self.ids(d), ["perto", "quem", "nome", "categoria", "nova", "longe"])

    def test_as_que_nao_servem(self):
        d = casa(gasto("consulta", 400), entrada("antes", 400, "2026-11-09"), entrada("depois", 400, "2026-12-01"), entrada("prevista", 400, pago=False), entrada("ajuste", 400, ajuste=True),
                 entrada("fatura", 400, dif_fatura=True), entrada("pulada", 400, pulado=True), gasto("outro", 400, False), entrada("zero", 0), entrada("estorno", 400, cartao=True, pago=False))
        self.assertEqual(self.ids(d), ["estorno"])

    def test_um_deposito_fecha_varios(self):
        d = casa(gasto("consulta", 400, fechou("e-1", 300)), gasto("exame", 200), entrada("e-1", 450))
        exame = next(i for i in R.itens(d, HOJE) if i["id"] == "exame")
        e, = R.entradas(d, exame, HOJE)
        self.assertEqual((e["valor"], e["livre"], e["sugere"]), (450, 150, 150))
        consulta = next(i for i in R.itens(d, HOJE) if i["id"] == "consulta")
        self.assertEqual(R.entradas(d, consulta, HOJE)[0]["sugere"], 400, "a dele mesma não conta, e nunca mais do que o gasto")
        d["lancamentos"][0]["reembolso"].pop("voltou")
        self.assertEqual(R.entradas(d, exame, HOJE), [])


class NoApp(unittest.TestCase):
    """Os avisos, a Conversa, o Imposto de renda e as ferramentas do CorrerIA."""

    def usa(self, d, ferramenta, **a):
        t, mudou = T.chamar(ferramenta, a, d, HOJE)
        d.update(S.normalizar(d))
        return t if mudou else json.loads(t)

    def nega(self, d, ferramenta, diz, **a):
        with self.assertRaisesRegex(definitions.ErroFerramenta, diz):
            T.chamar(ferramenta, a, d, HOJE)

    def test_os_avisos(self):
        d = casa(gasto("consulta", 400, {"a": "plano", "pedido": "2026-10-25"}, "2026-10-20"), gasto("exame", 100, data="2026-11-23"), gasto("novo", 100, data="2026-11-24"))
        self.assertEqual([(x["id"], x["tipo"], x["n"], x["valor"], x["titulo"], x["texto"]) for x in shared_data.avisos(d, hoje=HOJE)], [
            ("reembolso:prazo", "venceu", 1, 400, "Um reembolso passou do prazo", "Consulta · Plano de saúde · pedido há 36 dias"),
            ("reembolso:pedir", "vence", 1, 100, "Falta pedir um reembolso", "Exame · Plano de saúde · gasto há 7 dias")])
        d = casa(*[gasto(f"g{n}", 100, {"a": "plano", "pedido": "2026-10-25"} if n < 2 else PLANO, "2026-10-20") for n in range(5)])
        self.assertEqual([(x["titulo"], x["texto"], x["valor"]) for x in R.avisos(d, HOJE)], [("2 reembolsos passaram do prazo", "G0, G1", 200), ("Falta pedir 3 reembolsos", "G2, G3, G4", 300)])
        self.assertEqual(R.avisos(casa(gasto("consulta"), ligado=False), HOJE), [])

    def test_a_conversa(self):
        d = casa(gasto("consulta", 400, {"a": "plano", "pedido": "2026-10-25"}, "2026-10-20"), gasto("hotel", 100, {"a": "empresa", "prazo": 0}))
        t = chat.resumo(d, HOJE)
        self.assertIn("Reembolsos que faltam cair, R$ 500,00", t)
        self.assertIn("Consulta | 2026-10-20 | R$ 400,00 | Plano de saúde | Pedido há 36 dias (passou do prazo) | 30 dias", t)
        self.assertIn("Hotel | 2026-11-10 | R$ 100,00 | Empresa | Falta pedir | sem", t)
        d["ajustes"]["reembolsos"] = False
        self.assertNotIn("Reembolsos", chat.resumo(d, HOJE))

    def test_o_que_voltou_sai_do_imposto(self):
        ir = {"quem": "Ana", "doc": ""}
        d = casa(gasto("consulta", 400, fechou("e-1", 250), ir=dict(ir, volta=99)), gasto("exame", 100, ir=dict(ir, volta=30)), entrada("e-1", 300))
        self.assertEqual({g["nome"]: g["valor"] for g in income_tax.gastos(d, HOJE)}, {"Consulta": 150, "Exame": 70}, "o reembolso que caiu vale no lugar do campo")
        ps = [gasto(f"p{n}", 100, fechou("e-1", 100), f"2026-0{n}-05", grupo="g-1", parcela=f"{n}/3", ir=ir) for n in (1, 2, 3)]
        d = casa(*ps, entrada("e-1", 300))
        self.assertEqual([g["valor"] for g in income_tax.gastos(d, HOJE)], [66.67, 66.66, 66.67], "cada parcela com a parte dela, e a soma é o que voltou")

    def test_ver_pelo_correria(self):
        d = casa(gasto("consulta", 400, {"a": "plano", "pedido": "2026-11-12"}), gasto("exame", 100, fechou("e-1", 60)), gasto("vacina", 50, {"a": "plano", "desistiu": "2026-11-30"}),
                 gasto("curso", 70, dict(EMPRESA, prazo=0), "2026-12-09", pago=False), entrada("e-1", 300))
        r = self.usa(d, "reembolsos")
        self.assertEqual(r["falta_cair"], 470)
        self.assertNotIn("fechados", r)
        self.assertEqual(r["reembolsos"][0], {"id": "consulta", "gasto": "Consulta", "data": "2026-11-10", "valor": 400, "de_quem": "Plano de saúde", "situacao": "Pedido há 18 dias", "espera": 400,
                                              "pedido_em": "2026-11-12", "passou_do_prazo": False, "prazo_dias": 30,
                                              "entradas_que_podem_ser": [{"id": "e-1", "data": "2026-11-20", "nome": "Depósito", "valor": 300, "livre": 240}]})
        self.assertEqual(r["reembolsos"][1]["situacao"], "Falta pagar o gasto")
        self.assertEqual([(x["situacao"], x.get("voltou")) for x in self.usa(d, "reembolsos", fechados=True)["fechados"]], [("Não vai voltar", None), ("Voltou R$ 60,00", 60)])
        self.assertEqual(self.usa(casa(), "reembolsos")["aviso"], "Nenhum reembolso falta cair.")
        self.assertIn("desligado", self.usa(casa(ligado=False), "reembolsos")["aviso"])
        self.assertEqual(self.usa(casa(gasto("a")), "reembolsos")["reembolsos"][0]["dias_desde_o_gasto"], 20)

    def test_do_marcar_ao_caiu(self):
        d = casa(gasto("consulta", 400, False), entrada("e-1", 300, categoria="c-outros-receb"), entrada("e-2", 50, categoria="c-salario"))
        self.assertEqual(self.usa(d, "mudar_reembolso", acao="marcar", id="consulta", a_quem="plano", espera=280), "Consulta: Falta pedir. Quem devolve: Plano de saúde. id: consulta")
        self.assertEqual(d["lancamentos"][0]["reembolso"], {"a": "plano", "espera": 280})
        self.assertIn("Pedido há 15 dias", self.usa(d, "mudar_reembolso", acao="pedi", id="consulta", data="2026-11-15"))
        self.assertIn("Voltou R$ 300,00", self.usa(d, "mudar_reembolso", acao="caiu", id="consulta", entrada="e-1"))
        self.assertEqual(d["lancamentos"][0]["reembolso"], {"a": "plano", "espera": 280, "pedido": "2026-11-15", "entrada": "e-1", "ok": "2026-11-30"})
        self.assertEqual(d["lancamentos"][1]["categoria"], "c-reembolso", "a entrada sem categoria passa a Reembolso")
        self.assertIn("Pedido há 15 dias", self.usa(d, "mudar_reembolso", acao="reabrir", id="consulta"))
        self.assertIn("Voltou R$ 20,00", self.usa(d, "mudar_reembolso", acao="caiu", id="consulta", entrada="e-2", valor=20))
        self.assertEqual((d["lancamentos"][2]["categoria"], d["lancamentos"][0]["reembolso"]["voltou"]), ("c-salario", 20))
        self.assertIn("Não vai voltar", self.usa(d, "mudar_reembolso", acao="nao_volta", id="consulta"))
        self.assertEqual(self.usa(d, "mudar_reembolso", acao="tirar", id="consulta"), "Tirado dos reembolsos: Consulta.")
        self.assertNotIn("reembolso", d["lancamentos"][0])

    def test_the_plan_does_not_inherit_the_deadline_of_the_company(self):
        d = casa(gasto("consulta", 400, dict(EMPRESA, prazo=60)))
        self.usa(d, "mudar_reembolso", acao="marcar", id="consulta", a_quem="plano")
        self.assertEqual(d["lancamentos"][0]["reembolso"], {"a": "plano"})
        self.usa(d, "mudar_reembolso", acao="marcar", id="consulta", prazo_dias=45)
        self.assertEqual(d["lancamentos"][0]["reembolso"], {"a": "plano", "prazo": 45}, "o do contrato")

    def test_lancar_a_entrada(self):
        d = casa(gasto("viagem", 900, EMPRESA))
        self.assertIn("Voltou R$ 850,00", self.usa(d, "mudar_reembolso", acao="caiu", id="viagem", valor=850, data="2026-11-28", conta="k-ana"))
        e = d["lancamentos"][1]
        self.assertEqual((e["tipo"], e["descricao"], e["valor"], e["categoria"], e["data"], e["pago"], e["conta"]), ("receita", "Reembolso: Viagem", 850, "c-reembolso", "2026-11-28", True, "k-ana"))
        d = casa(gasto("viagem", 900, EMPRESA))
        d["categorias"] = [c for c in d["categorias"] if c["id"] != "c-reembolso"]
        self.usa(d, "mudar_reembolso", acao="caiu", id="viagem", valor=850)
        self.assertEqual(d["lancamentos"][1]["categoria"], "", "sem a categoria, a entrada fica sem")

    def test_as_parcelas_e_o_fixo(self):
        d = casa(*[gasto(f"p{n}", 100, False, f"2026-{9 + n}-05", grupo="g-1", parcela=f"{n}/3", pago=n < 3) for n in (1, 2, 3)])
        self.usa(d, "mudar_reembolso", acao="marcar", id="p2", a_quem="pessoa", nome="Beto", prazo_dias=15)
        self.assertEqual({json.dumps(l["reembolso"]) for l in d["lancamentos"]}, {json.dumps({"a": "pessoa", "nome": "Beto", "prazo": 15})})
        self.assertIn("id: p1", self.usa(d, "mudar_reembolso", acao="pedi", id="p3"))
        self.usa(d, "mudar_reembolso", acao="tirar", id="p1")
        self.assertEqual(R.itens(d, HOJE), [])
        d = casa(fixos=[fixo(cartao=True)])
        self.assertIn("Telefone: Pedido hoje", self.usa(d, "mudar_reembolso", acao="pedi", id="v:r-tel:2026-11"))
        self.assertEqual((d["lancamentos"][0]["competencia"], d["lancamentos"][0]["reembolso"]["pedido"]), ("2026-11", "2026-11-30"), "o mês do fixo no cartão passa a estar lançado")
        self.usa(d, "mudar_reembolso", acao="tirar", id="v:r-tel:2026-10")
        self.assertEqual([i["data"] for i in R.itens(d, HOJE)], ["2026-11-10"], "só o mês pedido sai")

    def test_o_que_nao_vale(self):
        d = casa(gasto("consulta", 400), gasto("mercado", 100, False), entrada("e-1", 100), entrada("e-0", 100, "2026-10-01"))
        for diz, a in (("acao: marcar, pedi", {"acao": "pagar", "id": "consulta"}), ("Falta o id", {"acao": "pedi"}), ("não está marcado", {"acao": "pedi", "id": "mercado"}),
                       ("Só uma despesa", {"acao": "marcar", "id": "e-1", "a_quem": "plano"}), ("Diga quem devolve", {"acao": "marcar", "id": "mercado"}),
                       ("Diga o nome", {"acao": "marcar", "id": "mercado", "a_quem": "pessoa"}), ("do dia do gasto até hoje", {"acao": "pedi", "id": "consulta", "data": "2026-11-01"}),
                       ("Essa entrada não serve", {"acao": "caiu", "id": "consulta", "entrada": "e-0"}), ("só sobram R\\$ 100,00", {"acao": "caiu", "id": "consulta", "entrada": "e-1", "valor": 130}),
                       ("qual entrada", {"acao": "caiu", "id": "consulta"}), ("do dia do gasto até hoje", {"acao": "caiu", "id": "consulta", "valor": 10, "data": "2026-12-01"})):
            with self.subTest(diz):
                self.nega(d, "mudar_reembolso", diz, **a)
        self.nega(casa(ligado=False), "mudar_reembolso", "desligados", acao="pedi", id="x")


if __name__ == "__main__":
    unittest.main()
