"""A compra separada por categoria, que o InventarIA manda da nota do mercado: o lançar tudo ou nada (separada.py), a soma para quem compara com o
banco (calc.juntar_compra), as ferramentas do CorrerIA e as rotas. Lojas, contas e valores inventados."""
import json
import os
import random
import unittest
from datetime import date

from tests.base import Servidor, importar_servidor
S = importar_servidor()
from services import calc  # noqa: E402
from ai import ferramentas as T  # noqa: E402
from services import graficos  # noqa: E402
from services import imposto  # noqa: E402
from integrations import integracao  # noqa: E402
from services import separada as P  # noqa: E402
from assistant import analysis  # noqa: E402
from assistant import email_bills  # noqa: E402
from assistant import entries  # noqa: E402

HOJE = date(2026, 12, 20)
BANCOS = [{"id": "b-azul", "nome": "Banco Azul", "cor": "#56AEFF", "contas": [{"id": "k-ana", "pessoa": "Ana", "cartao": True, "fechamento": 25, "vencimento": 5}, {"id": "k-beto", "pessoa": "Beto", "cartao": False}]}]
PARTES = [{"categoria": "c-mercado", "valor": 318}, {"categoria": "c-pets", "valor": 64.1}, {"categoria": "c-moradia", "valor": 29.9}]
NOTA = {"compra": "nota-1234", "descricao": "Mercado Lume", "data": "2026-12-19", "valor": 412, "conta": "k-beto", "obs": "NFC-e", "partes": PARTES}


def casa(*lancs):
    d = S.vazio()
    d.update(bancos=json.loads(json.dumps(BANCOS)), lancamentos=json.loads(json.dumps(lancs)))
    if not any(c["id"] == "c-pets" for c in d["categorias"]):
        d["categorias"].append({"id": "c-pets", "nome": "Pets", "tipo": "despesa", "cor": "#4CD3A5"})
    return S.normalizar(d)


def lancada(**mais):
    d = casa()
    P.nova(d, dict(NOTA, **mais), HOJE)
    return d


def linha(**mais):
    """Uma linha do extrato, da fatura ou do e-mail, como as que se conferem."""
    return {"tipo": "despesa", "descricao": "MERCADO LUME LTDA", "valor": 412.0, "data": "2026-12-20", "cartao": False, "id_banco": "", "parcela_atual": 0, "parcelas_total": 0, **mais}


class Lancar(unittest.TestCase):
    def test_uma_parte_para_cada_categoria(self):
        d = casa()
        r = P.nova(d, NOTA, HOJE)
        self.assertEqual(r, {"id": "compra:nota-1234", "ja": False, "partes": PARTES})
        ls = d["lancamentos"]
        self.assertEqual([(l["categoria"], l["valor"], l["descricao"], l["conta"], l["cartao"], l["pago"], l["data"], l["obs"], l["compra"]) for l in ls],
                         [(p["categoria"], p["valor"], "Mercado Lume", "k-beto", False, True, "2026-12-19", "NFC-e", "nota-1234") for p in PARTES])
        self.assertEqual(len({l["id"] for l in ls}), 3)
        self.assertNotIn("parcela", ls[0])

    def test_o_mesmo_pedido_de_novo_nao_lanca_outra_vez(self):
        d = lancada()
        r = P.nova(d, dict(NOTA, partes=[{"categoria": "c-mercado", "valor": 412}]), HOJE)
        self.assertEqual((r["ja"], r["partes"], len(d["lancamentos"])), (True, PARTES, 3), "vale o que já está lá")

    def test_uma_categoria_so(self):
        d = casa()
        r = P.nova(d, dict(NOTA, partes=[{"categoria": "c-mercado", "valor": 400}, {"categoria": "c-mercado", "valor": 12}]), HOJE)
        self.assertEqual((r["partes"], [l["valor"] for l in d["lancamentos"]]), ([{"categoria": "c-mercado", "valor": 412}], [412]))
        self.assertEqual(calc.juntar_compra(d["lancamentos"]), d["lancamentos"], "um lançamento comum")

    def test_tudo_ou_nada(self):
        ruins = (({"compra": ""}, "Falta o número da compra."), ({"compra": "a b"}, "Falta o número da compra."), ({"descricao": " "}, "Coloque o nome da compra."),
                 ({"data": "19/12"}, "Data da compra inválida."), ({"partes": []}, "Faltam as partes da compra."), ({"partes": [3]}, "Faltam as partes da compra."),
                 ({"partes": PARTES * 14}, "Faltam as partes da compra."), ({"partes": [{"categoria": "c-nada", "valor": 412}]}, "Uma das categorias não existe mais no GerencIA. Escolha outra."),
                 ({"partes": [{"categoria": "c-investimentos", "valor": 412}]}, "Uma das categorias não existe mais no GerencIA. Escolha outra."),
                 ({"partes": [{"categoria": "c-salario", "valor": 412}]}, "Uma das categorias não existe mais no GerencIA. Escolha outra."),
                 ({"partes": [*PARTES, {"categoria": "", "valor": 0}]}, "Uma das partes está sem valor."), ({"partes": [{"valor": True}]}, "Uma das partes está sem valor."),
                 ({"partes": [{"valor": "nan"}]}, "Uma das partes está sem valor."), ({"valor": 411.99}, "A soma das partes não dá o valor da compra."),
                 ({"valor": None}, "Coloque o valor."), ({"conta": "k-fora"}, "A conta não existe mais no GerencIA. Escolha outra."),
                 ({"cartao": True}, "Essa conta não tem cartão de crédito."), ({"cartao": True, "conta": ""}, "Diga a conta do cartão de crédito."),
                 ({"parcelas": 121}, "As parcelas vão de 2 a 120."), ({"parcelas": True}, "As parcelas vão de 2 a 120."), ({"parcelas": "3"}, "As parcelas vão de 2 a 120."))
        for ruim, erro in ruins:
            with self.subTest(ruim):
                d = casa()
                with self.assertRaises(ValueError) as e:
                    P.nova(d, dict(NOTA, **ruim), HOJE)
                self.assertEqual((str(e.exception), d["lancamentos"]), (erro, []))

    def test_sem_categoria_e_sem_o_valor(self):
        d = casa()
        P.nova(d, {k: v for k, v in dict(NOTA, conta="", partes=[{"valor": 10}, {"categoria": "c-mercado", "valor": 5}]).items() if k != "valor"}, HOJE)
        self.assertEqual([(l["categoria"], l["valor"], l["conta"]) for l in d["lancamentos"]], [("", 10, ""), ("c-mercado", 5, "")])

    def test_parcelado_no_cartao(self):
        d = casa()
        P.nova(d, dict(NOTA, conta="k-ana", cartao=True, parcelas=3), HOJE)
        ls = d["lancamentos"]
        self.assertEqual([(l["parcela"], l["data"]) for l in ls[::3]], [("1/3", "2026-12-19"), ("2/3", "2027-01-19"), ("3/3", "2027-02-19")])
        self.assertEqual([round(sum(l["valor"] for l in ls if l["parcela"] == p), 2) for p in ("1/3", "2/3", "3/3")], [137.33, 137.33, 137.34], "como no Lançar: a sobra na última")
        for p in PARTES:
            suas = [l for l in ls if l["categoria"] == p["categoria"]]
            self.assertEqual((round(sum(l["valor"] for l in suas), 2), len({l["grupo"] for l in suas}), len(suas)), (p["valor"], 1, 3), "cada parte é uma compra parcelada")
        self.assertEqual(len({l["grupo"] for l in ls}), 3)
        self.assertTrue(all(not l["pago"] for l in ls), "quem paga é a fatura")

    def test_a_fatura_que_ja_venceu_entra_paga(self):
        d = casa()
        P.nova(d, dict(NOTA, data="2026-10-10", conta="k-ana", cartao=True, parcelas=2), HOJE)
        self.assertEqual([l["pago"] for l in d["lancamentos"]], [True] * 3 + [False] * 3)

    def test_repartir_centavos(self):
        """A soma de cada mês é a parcela da compra e a de cada parte não muda, em qualquer divisão."""
        sorte = random.Random(12)
        for _ in range(1500):
            cs, n = [sorte.randint(1, sorte.choice((40, 40000))) for _ in range(sorte.randint(1, 9))], sorte.randint(1, 24)
            meses, total = P.repartir(cs, n), sum(cs)
            self.assertEqual([sum(m) for m in meses], [total // n] * (n - 1) + [total - total // n * (n - 1)], (cs, n))
            self.assertEqual([sum(c) for c in zip(*meses)], cs)
            self.assertGreaterEqual(min(map(min, meses)), 0)

    def test_parte_de_centavos_em_muitas_vezes(self):
        d = casa()
        P.nova(d, dict(NOTA, valor=100.02, conta="k-ana", cartao=True, parcelas=10, partes=[{"categoria": "c-mercado", "valor": 100}, {"categoria": "c-pets", "valor": 0.02}]), HOJE)
        self.assertTrue(all(l["valor"] > 0 for l in d["lancamentos"]))
        self.assertEqual(round(sum(l["valor"] for l in d["lancamentos"]), 2), 100.02)

    def test_tirar_leva_todas_as_partes(self):
        d = lancada(conta="k-ana", cartao=True, parcelas=3)
        outro = {"id": "x", "tipo": "despesa", "descricao": "Padaria", "valor": 9, "data": "2026-12-19", "categoria": "c-mercado"}
        d["lancamentos"].append(outro)
        self.assertEqual((P.tirar(d, "nota-1234"), d["lancamentos"], P.tirar(d, "nota-1234"), P.tirar(d, "")), (9, [outro], 0, 0))


class Comparar(unittest.TestCase):
    def test_juntar(self):
        d = lancada()
        solto = {"id": "x", "tipo": "despesa", "descricao": "Padaria", "valor": 9, "data": "2026-12-19", "categoria": "c-mercado"}
        ls = [d["lancamentos"][1], solto, d["lancamentos"][0], d["lancamentos"][2]]
        j = calc.juntar_compra(ls)
        self.assertEqual([(l["descricao"], l["valor"], l.get("categoria"), len(l.get("_partes") or [])) for l in j], [("Mercado Lume", 412, "c-mercado", 3), ("Padaria", 9, "c-mercado", 0)])
        self.assertIs(j[1], solto)
        ls[0]["pago"] = False
        self.assertIs(calc.juntar_compra(ls)[0]["pago"], False)

    def test_o_extrato_e_a_fatura_reconhecem_pela_soma(self):
        d = lancada()
        its = email_bills.linhas_email(d, {"lancamentos": [linha(), linha(valor=318), linha(valor=64.1), linha(data="2026-12-28")]}, hoje=HOJE)
        self.assertEqual([i["dup"] for i in its], [True, False, False, False], "no banco é uma linha só: a parte sozinha é outra compra")
        self.assertIs(email_bills.ja_lancado(d["lancamentos"], linha())["_partes"][0], d["lancamentos"][0])
        self.assertIsNone(email_bills.ja_lancado(d["lancamentos"], linha(valor=64.1)))
        self.assertIsNone(email_bills.ja_lancado(d["lancamentos"], linha(), {"k-ana"}), "noutro banco")

    def test_a_parcela_da_fatura(self):
        d = lancada(conta="k-ana", cartao=True, parcelas=3)
        its = email_bills.linhas_email(d, {"lancamentos": [linha(valor=137.33, cartao=True, data="2027-01-15", parcela_atual=2, parcelas_total=3),
                                                 linha(valor=106, cartao=True, data="2027-01-15", parcela_atual=2, parcelas_total=3)]}, hoje=HOJE)
        self.assertEqual([i["dup"] for i in its], [True, False])

    def test_a_pagar_leva_a_baixa(self):
        d = lancada()
        for l in d["lancamentos"]:
            l["pago"] = False
        self.assertEqual(email_bills.a_baixar(d, linha(descricao="PAG BOLETO"), HOJE)["valor"], 412)
        self.assertIsNone(email_bills.a_baixar(d, linha(valor=64.1), HOJE))

    def test_o_costume_da_casa_e_a_categoria_da_maior(self):
        d = lancada()
        self.assertEqual(calc.categoria_aprendida(d, "despesa", "Mercado Lume"), "c-mercado", "as partes menores não ensinam outra")

    def test_fora_do_padrao(self):
        iguais = [{"categoria": "c-mercado", "valor": 150}, {"categoria": "c-pets", "valor": 150}]
        self.assertNotIn("Parece repetido", analysis._fora_do_padrao(lancada(valor=300, partes=iguais), HOJE))
        d = lancada(valor=300, partes=iguais)
        P.nova(d, dict(NOTA, compra="nota-9999", valor=300, partes=iguais), HOJE)
        self.assertIn("Mercado Lume: 2 vezes de R$ 300,00 em 19/12", analysis._fora_do_padrao(d, HOJE), "a mesma nota lançada duas vezes")

    def test_a_fatura_conta_a_compra_uma_vez(self):
        d = lancada(conta="k-ana", cartao=True)
        d["lancamentos"].append({"id": "x", "tipo": "despesa", "descricao": "Padaria", "valor": 9, "data": "2026-12-19", "categoria": "c-mercado", "conta": "k-ana", "cartao": True, "pago": False})
        f = next(c for c in integracao.listar(d, date(2026, 12, 20), date(2027, 1, 20), HOJE)["contas"] if c["tipo"] == "fatura")
        self.assertEqual((f["valor"], f["itens"]), (421, 2))
        self.assertIn("(2 compras)", entries._marcar_pago(d, {"id": f["id"]}, HOJE))

    def test_o_total_do_mes_nao_muda(self):
        """Separada ou num lançamento só: o mesmo gasto no mês; por categoria, cada parte na sua."""
        junta, sep = casa(), lancada()
        junta["lancamentos"] = [dict(calc.juntar_compra(sep["lancamentos"])[0], id="x")]
        soma = lambda d: round(sum(l["valor"] for l in calc.ocorrencias_da_data(d, "2026-12")), 2)  # noqa: E731
        self.assertEqual((soma(junta), soma(sep)), (412, 412))
        cats = {c["nome"]: c for c in sep["categorias"]}
        cats["Pets"]["limite"] = 100
        lim = integracao.limites(sep, HOJE)
        self.assertEqual([(x["nome"], x["gasto"]) for x in lim["limites"] if x["limite"]], [("Pets", 64.1)])

    def test_os_graficos_e_o_relatorio_somam_igual(self):
        """A sobra, a renda e o gasto do mês não mudam com a separação; o mercado conta só a parte dele."""
        junta, sep = casa(), lancada()
        junta["lancamentos"] = [dict(calc.juntar_compra(sep["lancamentos"])[0], id="x")]
        seguinte = date(2027, 1, 20)  # dezembro já fechou: entra nos gráficos dos meses
        gj, gs = graficos.dados(junta, seguinte), graficos.dados(sep, seguinte)
        self.assertTrue(gs["sobra"])
        self.assertEqual((gj["sobra"], gj["renda"]), (gs["sobra"], gs["renda"]))
        ij, js = graficos.gastos_indicadores(junta, "2026-12"), graficos.gastos_indicadores(sep, "2026-12")
        self.assertEqual((ij["gasto_total"], js["gasto_total"]), (412, 412))
        self.assertEqual((ij["mercado"], js["mercado"]), (412, 318))

    def test_o_imposto_de_renda_conta_so_a_parte_que_abate(self):
        """A parte de Saúde com o «de quem é» entra pelo valor dela; as outras partes da compra, não."""
        d = lancada(partes=[{"categoria": "c-mercado", "valor": 312}, {"categoria": "c-saude", "valor": 100}])
        self.assertIsNone(imposto.resumo(d, HOJE))  # sem o «de quem é», nada abate
        next(l for l in d["lancamentos"] if l["categoria"] == "c-saude")["ir"] = {"quem": "Ana", "doc": "", "volta": 0}
        self.assertEqual(imposto.resumo(d, HOJE)["abate"], 100)


class Mudar(unittest.TestCase):
    def test_o_dia_a_conta_e_o_pago_valem_para_todas(self):
        d = lancada()
        x, y, z = d["lancamentos"]
        entries._editar(d, {"id": y["id"], "data": "2026-12-18", "conta": "k-ana", "cartao": True, "valor": 60}, HOJE)
        self.assertEqual([(l["data"], l["conta"], l["cartao"], l["valor"]) for l in (x, y, z)], [("2026-12-18", "k-ana", True, 318), ("2026-12-18", "k-ana", True, 60), ("2026-12-18", "k-ana", True, 29.9)])
        entries._editar(d, {"id": x["id"], "cartao": False, "pago": False}, HOJE)
        self.assertEqual({l["pago"] for l in (x, y, z)}, {False})
        integracao.pagar(d, z["id"], hoje=HOJE)
        self.assertEqual([l["pago"] for l in (x, y, z)], [True] * 3)
        entries._alterar_lote(d, {"ids": [x["id"]], "pago": False}, HOJE)
        self.assertEqual({l["pago"] for l in (x, y, z)}, {False})

    def test_a_fatura_marcada_sai_com_a_mudanca(self):
        d = lancada(conta="k-ana", cartao=True)
        x, y, z = d["lancamentos"]
        for l in (x, y, z):
            l.update(pago=True, fatura="2027-01-05", pago_em="2026-12-20")
        entries._editar(d, {"id": x["id"], "data": "2026-12-26"}, HOJE)
        self.assertEqual([(l.get("fatura"), l.get("pago_em")) for l in (y, z)], [(None, "2026-12-20")] * 2)
        del x["pago_em"]
        calc.igualar_compra(d, x)
        self.assertNotIn("pago_em", y)

    def test_so_a_mesma_parcela(self):
        d = lancada(conta="k-ana", cartao=True, parcelas=2)
        entries._editar(d, {"id": d["lancamentos"][0]["id"], "data": "2026-12-18"}, HOJE)
        self.assertEqual([l["data"] for l in d["lancamentos"]], ["2026-12-18"] * 3 + ["2027-01-19"] * 3)

    def test_a_linha_diz_que_e_parte(self):
        d = lancada()
        x = d["lancamentos"][1]
        self.assertIn("parte de uma compra de R$ 412,00", entries._descrever(d, x))
        t = entries._apagar(d, {"id": x["id"]}, HOJE)
        self.assertIn("Pets", t)
        self.assertIn("O resto da compra continua", t)
        self.assertEqual(len(d["lancamentos"]), 2)
        self.assertIn("compra de R$ 347,90", entries._descrever(d, d["lancamentos"][0]), "o total é o das que ficaram")
        t = entries._apagar(d, {"id": d["lancamentos"][0]["id"], "compra_inteira": True}, HOJE)
        self.assertTrue(t.startswith("Apagada a compra inteira (2 lançamentos)"), t)
        self.assertEqual(d["lancamentos"], [])

    def test_a_ultima_parte_e_um_lancamento_comum(self):
        d = lancada(partes=[{"categoria": "c-mercado", "valor": 412}])
        self.assertNotIn("parte de", entries._descrever(d, d["lancamentos"][0]))
        self.assertNotIn("resto", entries._apagar(d, {"id": d["lancamentos"][0]["id"], "compra_inteira": True}, HOJE))

    def test_lancar_de_novo_avisa(self):
        d = lancada()
        t = entries._lancar(d, {"tipo": "despesa", "descricao": "Mercado Lume", "valor": 412, "data": "2026-12-19"}, HOJE)
        self.assertIn("Atenção: já havia um lançamento igual", t)

    def test_normalizar(self):
        d = lancada()
        for ruim in ("a b", "", 3, None, "x" * 41):
            d["lancamentos"][0]["compra"] = ruim
            self.assertNotIn("compra", S.normalizar(d)["lancamentos"][0])
        self.assertEqual(S.normalizar(d)["lancamentos"][1]["compra"], "nota-1234")


class PelaRede(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = Servidor()
        cls.arq = os.path.join(cls.s.dirs["share"], "integracao.json")
        with open(cls.arq, encoding="utf-8") as f:
            cls.pub = json.load(f)
        cls.auth = {"Authorization": "Bearer " + cls.pub["chave"], "X-App": "InventarIA"}

    @classmethod
    def tearDownClass(cls):
        cls.s.parar()

    def test_lanca_repete_e_desfaz(self):
        self.assertIs(self.pub["partes"], True, "o InventarIA só manda separada a quem diz que sabe")
        d = self.s.get("/api/state")[2]
        cats = [c["id"] for c in d["categorias"] if c["tipo"] == "despesa" and c["id"] != "c-investimentos"][:2]
        nota = {"compra": "nota-abcd", "descricao": "Mercado Lume", "data": date.today().isoformat(), "valor": 50, "partes": [{"categoria": cats[0], "valor": 30}, {"categoria": cats[1], "valor": 20}]}
        minhas = lambda: [l for l in self.s.get("/api/state")[2]["lancamentos"] if l.get("compra") == "nota-abcd"]  # noqa: E731
        st, _, r = self.s.post("/api/integracao/nova", nota, cabecalhos=self.auth)
        self.assertEqual((st, r["ok"], r["id"], r["ja"], r["partes"]), (200, True, "compra:nota-abcd", False, nota["partes"]))
        st, _, r = self.s.post("/api/integracao/nova", nota, cabecalhos=self.auth)
        self.assertEqual((st, r["ja"], len(minhas())), (200, True, 2))
        st, _, r = self.s.post("/api/integracao/nova", dict(nota, compra="nota-ruim", valor=51), cabecalhos=self.auth)
        self.assertEqual((st, r["erro"]), (400, "A soma das partes não dá o valor da compra."))
        self.assertEqual(self.s.post("/api/integracao/nova", nota)[0], 401, "sem a chave")
        for _ in range(2):
            st, _, r = self.s.post("/api/integracao/desfazer", {"id": "compra:nota-abcd"}, cabecalhos=self.auth)
            self.assertEqual((st, r["id"], minhas()), (200, "compra:nota-abcd", []))


class PeloBanco(unittest.TestCase):
    def test_o_numero_do_banco_vai_em_todas_as_partes(self):
        d = S.ler()
        d.update(bancos=json.loads(json.dumps(BANCOS)), lancamentos=[])
        hoje = date.today()
        P.nova(d, dict(NOTA, data=hoje.isoformat(), partes=[{"categoria": "c-mercado", "valor": 400}, {"categoria": "c-moradia", "valor": 12}]), hoje)
        S.salvar(d)
        x = {"id": "tx-0001", "data": hoje.isoformat(), "nome": "MERCADO LUME LTDA", "valor": -412, "parcela_atual": 0, "parcelas_total": 0}
        conta = {"id": "c1", "nome": "Conta", "final": "", "cartao": False, "dono": "Beto"}
        self.assertEqual(S.extrato_chegou("Banco Azul", conta, [x]), {"tx-0001"})
        self.assertEqual([l.get("id_banco") for l in S.ler()["lancamentos"]], ["tx-0001"] * 2)
        self.assertEqual([i for i in S.emails_ler()["itens"] if i.get("origem") == "banco"], [], "nada para conferir")


if __name__ == "__main__":
    unittest.main()
