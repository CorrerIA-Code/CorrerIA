"""A compra separada por categoria, que o InventarIA manda da nota do mercado: o lançar tudo ou nada (split_purchase.py), a soma para quem compara com o
banco (calc.juntar_compra), as ferramentas do CorrerIA e as rotas. Lojas, contas e valores inventados."""
import json
import os
import random
import unittest
from datetime import date

from tests.base import Server, import_server
S = import_server()
from services import calc  # noqa: E402
from services import charts_gerencia as charts  # noqa: E402
from services import income_tax  # noqa: E402
from integrations import shared_data  # noqa: E402
from services import split_purchase as P  # noqa: E402
from assistant import analysis  # noqa: E402
from assistant import email_bills  # noqa: E402
from assistant import entries  # noqa: E402

TODAY = date(2026, 12, 20)
BANKS = [{"id": "b-azul", "nome": "Banco Azul", "cor": "#56AEFF", "contas": [{"id": "k-ana", "pessoa": "Ana", "cartao": True, "fechamento": 25, "vencimento": 5}, {"id": "k-beto", "pessoa": "Beto", "cartao": False}]}]
PARTS = [{"categoria": "c-mercado", "valor": 318}, {"categoria": "c-pets", "valor": 64.1}, {"categoria": "c-moradia", "valor": 29.9}]
NOTE = {"compra": "nota-1234", "descricao": "Mercado Lume", "data": "2026-12-19", "valor": 412, "conta": "k-beto", "obs": "NFC-e", "partes": PARTS}


def home(*entry_list):
    d = S.empty()
    d.update(bancos=json.loads(json.dumps(BANKS)), lancamentos=json.loads(json.dumps(entry_list)))
    if not any(c["id"] == "c-pets" for c in d["categorias"]):
        d["categorias"].append({"id": "c-pets", "nome": "Pets", "tipo": "despesa", "cor": "#4CD3A5"})
    return S.normalize(d)


def posted(**more):
    d = home()
    P.new_one(d, dict(NOTE, **more), TODAY)
    return d


def row(**more):
    """Uma linha do extrato, da fatura ou do e-mail, como as que se conferem."""
    return {"tipo": "despesa", "descricao": "MERCADO LUME LTDA", "valor": 412.0, "data": "2026-12-20", "cartao": False, "id_banco": "", "parcela_atual": 0, "parcelas_total": 0, **more}


class PostEntry(unittest.TestCase):
    def test_uma_parte_para_cada_categoria(self):
        d = home()
        r = P.new_one(d, NOTE, TODAY)
        self.assertEqual(r, {"id": "compra:nota-1234", "ja": False, "partes": PARTS})
        ls = d["lancamentos"]
        self.assertEqual([(l["categoria"], l["valor"], l["descricao"], l["conta"], l["cartao"], l["pago"], l["data"], l["obs"], l["compra"]) for l in ls],
                         [(p["categoria"], p["valor"], "Mercado Lume", "k-beto", False, True, "2026-12-19", "NFC-e", "nota-1234") for p in PARTS])
        self.assertEqual(len({l["id"] for l in ls}), 3)
        self.assertNotIn("parcela", ls[0])

    def test_o_mesmo_pedido_de_novo_nao_lanca_outra_vez(self):
        d = posted()
        r = P.new_one(d, dict(NOTE, partes=[{"categoria": "c-mercado", "valor": 412}]), TODAY)
        self.assertEqual((r["ja"], r["partes"], len(d["lancamentos"])), (True, PARTS, 3), "vale o que já está lá")

    def test_uma_categoria_so(self):
        d = home()
        r = P.new_one(d, dict(NOTE, partes=[{"categoria": "c-mercado", "valor": 400}, {"categoria": "c-mercado", "valor": 12}]), TODAY)
        self.assertEqual((r["partes"], [l["valor"] for l in d["lancamentos"]]), ([{"categoria": "c-mercado", "valor": 412}], [412]))
        self.assertEqual(calc.merge_purchase(d["lancamentos"]), d["lancamentos"], "um lançamento comum")

    def test_tudo_ou_nada(self):
        bad = (({"compra": ""}, "Falta o número da compra."), ({"compra": "a b"}, "Falta o número da compra."), ({"descricao": " "}, "Coloque o nome da compra."),
                 ({"data": "19/12"}, "Data da compra inválida."), ({"partes": []}, "Faltam as partes da compra."), ({"partes": [3]}, "Faltam as partes da compra."),
                 ({"partes": PARTS * 14}, "Faltam as partes da compra."), ({"partes": [{"categoria": "c-nada", "valor": 412}]}, "Uma das categorias não existe mais no GerencIA. Escolha outra."),
                 ({"partes": [{"categoria": "c-investimentos", "valor": 412}]}, "Uma das categorias não existe mais no GerencIA. Escolha outra."),
                 ({"partes": [{"categoria": "c-salario", "valor": 412}]}, "Uma das categorias não existe mais no GerencIA. Escolha outra."),
                 ({"partes": [*PARTS, {"categoria": "", "valor": 0}]}, "Uma das partes está sem valor."), ({"partes": [{"valor": True}]}, "Uma das partes está sem valor."),
                 ({"partes": [{"valor": "nan"}]}, "Uma das partes está sem valor."), ({"valor": 411.99}, "A soma das partes não dá o valor da compra."),
                 ({"valor": None}, "Coloque o valor."), ({"conta": "k-fora"}, "A conta não existe mais no GerencIA. Escolha outra."),
                 ({"cartao": True}, "Essa conta não tem cartão de crédito."), ({"cartao": True, "conta": ""}, "Diga a conta do cartão de crédito."),
                 ({"parcelas": 121}, "As parcelas vão de 2 a 120."), ({"parcelas": True}, "As parcelas vão de 2 a 120."), ({"parcelas": "3"}, "As parcelas vão de 2 a 120."))
        for bad_value, error in bad:
            with self.subTest(bad_value):
                d = home()
                with self.assertRaises(ValueError) as e:
                    P.new_one(d, dict(NOTE, **bad_value), TODAY)
                self.assertEqual((str(e.exception), d["lancamentos"]), (error, []))

    def test_sem_categoria_e_sem_o_valor(self):
        d = home()
        P.new_one(d, {k: v for k, v in dict(NOTE, conta="", partes=[{"valor": 10}, {"categoria": "c-mercado", "valor": 5}]).items() if k != "valor"}, TODAY)
        self.assertEqual([(l["categoria"], l["valor"], l["conta"]) for l in d["lancamentos"]], [("", 10, ""), ("c-mercado", 5, "")])

    def test_parcelado_no_cartao(self):
        d = home()
        P.new_one(d, dict(NOTE, conta="k-ana", cartao=True, parcelas=3), TODAY)
        ls = d["lancamentos"]
        self.assertEqual([(l["parcela"], l["data"]) for l in ls[::3]], [("1/3", "2026-12-19"), ("2/3", "2027-01-19"), ("3/3", "2027-02-19")])
        self.assertEqual([round(sum(l["valor"] for l in ls if l["parcela"] == p), 2) for p in ("1/3", "2/3", "3/3")], [137.33, 137.33, 137.34], "como no Lançar: a sobra na última")
        for p in PARTS:
            their_own = [l for l in ls if l["categoria"] == p["categoria"]]
            self.assertEqual((round(sum(l["valor"] for l in their_own), 2), len({l["grupo"] for l in their_own}), len(their_own)), (p["valor"], 1, 3), "cada parte é uma compra parcelada")
        self.assertEqual(len({l["grupo"] for l in ls}), 3)
        self.assertTrue(all(not l["pago"] for l in ls), "quem paga é a fatura")

    def test_a_fatura_que_ja_venceu_entra_paga(self):
        d = home()
        P.new_one(d, dict(NOTE, data="2026-10-10", conta="k-ana", cartao=True, parcelas=2), TODAY)
        self.assertEqual([l["pago"] for l in d["lancamentos"]], [True] * 3 + [False] * 3)

    def test_repartir_centavos(self):
        """A soma de cada mês é a parcela da compra e a de cada parte não muda, em qualquer divisão."""
        luck = random.Random(12)
        for _ in range(1500):
            cs, n = [luck.randint(1, luck.choice((40, 40000))) for _ in range(luck.randint(1, 9))], luck.randint(1, 24)
            months, total = P.distribute(cs, n), sum(cs)
            self.assertEqual([sum(m) for m in months], [total // n] * (n - 1) + [total - total // n * (n - 1)], (cs, n))
            self.assertEqual([sum(c) for c in zip(*months)], cs)
            self.assertGreaterEqual(min(map(min, months)), 0)

    def test_parte_de_centavos_em_muitas_vezes(self):
        d = home()
        P.new_one(d, dict(NOTE, valor=100.02, conta="k-ana", cartao=True, parcelas=10, partes=[{"categoria": "c-mercado", "valor": 100}, {"categoria": "c-pets", "valor": 0.02}]), TODAY)
        self.assertTrue(all(l["valor"] > 0 for l in d["lancamentos"]))
        self.assertEqual(round(sum(l["valor"] for l in d["lancamentos"]), 2), 100.02)

    def test_tirar_leva_todas_as_partes(self):
        d = posted(conta="k-ana", cartao=True, parcelas=3)
        other = {"id": "x", "tipo": "despesa", "descricao": "Padaria", "valor": 9, "data": "2026-12-19", "categoria": "c-mercado"}
        d["lancamentos"].append(other)
        self.assertEqual((P.remove(d, "nota-1234"), d["lancamentos"], P.remove(d, "nota-1234"), P.remove(d, "")), (9, [other], 0, 0))


class Compare(unittest.TestCase):
    def test_juntar(self):
        d = posted()
        loose = {"id": "x", "tipo": "despesa", "descricao": "Padaria", "valor": 9, "data": "2026-12-19", "categoria": "c-mercado"}
        ls = [d["lancamentos"][1], loose, d["lancamentos"][0], d["lancamentos"][2]]
        j = calc.merge_purchase(ls)
        self.assertEqual([(l["descricao"], l["valor"], l.get("categoria"), len(l.get("_partes") or [])) for l in j], [("Mercado Lume", 412, "c-mercado", 3), ("Padaria", 9, "c-mercado", 0)])
        self.assertIs(j[1], loose)
        ls[0]["pago"] = False
        self.assertIs(calc.merge_purchase(ls)[0]["pago"], False)

    def test_o_extrato_e_a_fatura_reconhecem_pela_soma(self):
        d = posted()
        its = email_bills.email_rows(d, {"lancamentos": [row(), row(valor=318), row(valor=64.1), row(data="2026-12-28")]}, today=TODAY)
        self.assertEqual([i["dup"] for i in its], [True, False, False, False], "no banco é uma linha só: a parte sozinha é outra compra")
        self.assertIs(email_bills.already_posted(d["lancamentos"], row())["_partes"][0], d["lancamentos"][0])
        self.assertIsNone(email_bills.already_posted(d["lancamentos"], row(valor=64.1)))
        self.assertIsNone(email_bills.already_posted(d["lancamentos"], row(), {"k-ana"}), "noutro banco")

    def test_a_parcela_da_fatura(self):
        d = posted(conta="k-ana", cartao=True, parcelas=3)
        its = email_bills.email_rows(d, {"lancamentos": [row(valor=137.33, cartao=True, data="2027-01-15", parcela_atual=2, parcelas_total=3),
                                                 row(valor=106, cartao=True, data="2027-01-15", parcela_atual=2, parcelas_total=3)]}, today=TODAY)
        self.assertEqual([i["dup"] for i in its], [True, False])

    def test_a_pagar_leva_a_baixa(self):
        d = posted()
        for l in d["lancamentos"]:
            l["pago"] = False
        self.assertEqual(email_bills.to_download(d, row(descricao="PAG BOLETO"), TODAY)["valor"], 412)
        self.assertIsNone(email_bills.to_download(d, row(valor=64.1), TODAY))

    def test_o_costume_da_casa_e_a_categoria_da_maior(self):
        d = posted()
        self.assertEqual(calc.learned_category(d, "despesa", "Mercado Lume"), "c-mercado", "as partes menores não ensinam outra")

    def test_fora_do_padrao(self):
        equal = [{"categoria": "c-mercado", "valor": 150}, {"categoria": "c-pets", "valor": 150}]
        self.assertNotIn("Parece repetido", analysis._off_pattern(posted(valor=300, partes=equal), TODAY))
        d = posted(valor=300, partes=equal)
        P.new_one(d, dict(NOTE, compra="nota-9999", valor=300, partes=equal), TODAY)
        self.assertIn("Mercado Lume: 2 vezes de R$ 300,00 em 19/12", analysis._off_pattern(d, TODAY), "a mesma nota lançada duas vezes")

    def test_a_fatura_conta_a_compra_uma_vez(self):
        d = posted(conta="k-ana", cartao=True)
        d["lancamentos"].append({"id": "x", "tipo": "despesa", "descricao": "Padaria", "valor": 9, "data": "2026-12-19", "categoria": "c-mercado", "conta": "k-ana", "cartao": True, "pago": False})
        f = next(c for c in shared_data.list_items(d, date(2026, 12, 20), date(2027, 1, 20), TODAY)["contas"] if c["tipo"] == "fatura")
        self.assertEqual((f["valor"], f["itens"]), (421, 2))
        self.assertIn("(2 compras)", entries._mark_paid(d, {"id": f["id"]}, TODAY))

    def test_o_total_do_mes_nao_muda(self):
        """Separada ou num lançamento só: o mesmo gasto no mês; por categoria, cada parte na sua."""
        merge, sep = home(), posted()
        merge["lancamentos"] = [dict(calc.merge_purchase(sep["lancamentos"])[0], id="x")]
        total = lambda d: round(sum(l["valor"] for l in calc.date_instances(d, "2026-12")), 2)  # noqa: E731
        self.assertEqual((total(merge), total(sep)), (412, 412))
        cats = {c["nome"]: c for c in sep["categorias"]}
        cats["Pets"]["limite"] = 100
        lim = shared_data.limits(sep, TODAY)
        self.assertEqual([(x["nome"], x["gasto"]) for x in lim["limites"] if x["limite"]], [("Pets", 64.1)])

    def test_os_graficos_e_o_relatorio_somam_igual(self):
        """A sobra, a renda e o gasto do mês não mudam com a separação; o mercado conta só a parte dele."""
        merge, sep = home(), posted()
        merge["lancamentos"] = [dict(calc.merge_purchase(sep["lancamentos"])[0], id="x")]
        following = date(2027, 1, 20)  # dezembro já fechou: entra nos gráficos dos meses
        gj, gs = charts.data(merge, following), charts.data(sep, following)
        self.assertTrue(gs["sobra"])
        self.assertEqual((gj["sobra"], gj["renda"]), (gs["sobra"], gs["renda"]))
        ij, js = charts.expenses_indices(merge, "2026-12"), charts.expenses_indices(sep, "2026-12")
        self.assertEqual((ij["gasto_total"], js["gasto_total"]), (412, 412))
        self.assertEqual((ij["mercado"], js["mercado"]), (412, 318))

    def test_o_imposto_de_renda_conta_so_a_parte_que_abate(self):
        """A parte de Saúde com o «de quem é» entra pelo valor dela; as outras partes da compra, não."""
        d = posted(partes=[{"categoria": "c-mercado", "valor": 312}, {"categoria": "c-saude", "valor": 100}])
        self.assertIsNone(income_tax.summary(d, TODAY))  # sem o «de quem é», nada abate
        next(l for l in d["lancamentos"] if l["categoria"] == "c-saude")["ir"] = {"quem": "Ana", "doc": "", "volta": 0}
        self.assertEqual(income_tax.summary(d, TODAY)["abate"], 100)


class Change(unittest.TestCase):
    def test_o_dia_a_conta_e_o_pago_valem_para_todas(self):
        d = posted()
        x, y, z = d["lancamentos"]
        entries._edit(d, {"id": y["id"], "data": "2026-12-18", "conta": "k-ana", "cartao": True, "valor": 60}, TODAY)
        self.assertEqual([(l["data"], l["conta"], l["cartao"], l["valor"]) for l in (x, y, z)], [("2026-12-18", "k-ana", True, 318), ("2026-12-18", "k-ana", True, 60), ("2026-12-18", "k-ana", True, 29.9)])
        entries._edit(d, {"id": x["id"], "cartao": False, "pago": False}, TODAY)
        self.assertEqual({l["pago"] for l in (x, y, z)}, {False})
        shared_data.pay(d, z["id"], today=TODAY)
        self.assertEqual([l["pago"] for l in (x, y, z)], [True] * 3)
        entries._update_batch(d, {"ids": [x["id"]], "pago": False}, TODAY)
        self.assertEqual({l["pago"] for l in (x, y, z)}, {False})

    def test_a_fatura_marcada_sai_com_a_mudanca(self):
        d = posted(conta="k-ana", cartao=True)
        x, y, z = d["lancamentos"]
        for l in (x, y, z):
            l.update(pago=True, fatura="2027-01-05", pago_em="2026-12-20")
        entries._edit(d, {"id": x["id"], "data": "2026-12-26"}, TODAY)
        self.assertEqual([(l.get("fatura"), l.get("pago_em")) for l in (y, z)], [(None, "2026-12-20")] * 2)
        del x["pago_em"]
        calc.match_purchase(d, x)
        self.assertNotIn("pago_em", y)

    def test_so_a_mesma_parcela(self):
        d = posted(conta="k-ana", cartao=True, parcelas=2)
        entries._edit(d, {"id": d["lancamentos"][0]["id"], "data": "2026-12-18"}, TODAY)
        self.assertEqual([l["data"] for l in d["lancamentos"]], ["2026-12-18"] * 3 + ["2027-01-19"] * 3)

    def test_a_linha_diz_que_e_parte(self):
        d = posted()
        x = d["lancamentos"][1]
        self.assertIn("parte de uma compra de R$ 412,00", entries._describe(d, x))
        t = entries._delete(d, {"id": x["id"]}, TODAY)
        self.assertIn("Pets", t)
        self.assertIn("O resto da compra continua", t)
        self.assertEqual(len(d["lancamentos"]), 2)
        self.assertIn("compra de R$ 347,90", entries._describe(d, d["lancamentos"][0]), "o total é o das que ficaram")
        t = entries._delete(d, {"id": d["lancamentos"][0]["id"], "compra_inteira": True}, TODAY)
        self.assertTrue(t.startswith("Apagada a compra inteira (2 lançamentos)"), t)
        self.assertEqual(d["lancamentos"], [])

    def test_a_ultima_parte_e_um_lancamento_comum(self):
        d = posted(partes=[{"categoria": "c-mercado", "valor": 412}])
        self.assertNotIn("parte de", entries._describe(d, d["lancamentos"][0]))
        self.assertNotIn("resto", entries._delete(d, {"id": d["lancamentos"][0]["id"], "compra_inteira": True}, TODAY))

    def test_lancar_de_novo_avisa(self):
        d = posted()
        t = entries._post(d, {"tipo": "despesa", "descricao": "Mercado Lume", "valor": 412, "data": "2026-12-19"}, TODAY)
        self.assertIn("Atenção: já havia um lançamento igual", t)

    def test_normalizar(self):
        d = posted()
        for bad in ("a b", "", 3, None, "x" * 41):
            d["lancamentos"][0]["compra"] = bad
            self.assertNotIn("compra", S.normalize(d)["lancamentos"][0])
        self.assertEqual(S.normalize(d)["lancamentos"][1]["compra"], "nota-1234")


class ViaNetwork(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = Server()
        cls.file = os.path.join(cls.s.dirs["share"], "integracao.json")
        with open(cls.file, encoding="utf-8") as f:
            cls.pub = json.load(f)
        cls.auth = {"Authorization": "Bearer " + cls.pub["chave"], "X-App": "InventarIA"}

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()

    def test_lanca_repete_e_desfaz(self):
        self.assertIs(self.pub["partes"], True, "o InventarIA só manda separada a quem diz que sabe")
        d = self.s.get("/api/state")[2]
        cats = [c["id"] for c in d["categorias"] if c["tipo"] == "despesa" and c["id"] != "c-investimentos"][:2]
        note = {"compra": "nota-abcd", "descricao": "Mercado Lume", "data": date.today().isoformat(), "valor": 50, "partes": [{"categoria": cats[0], "valor": 30}, {"categoria": cats[1], "valor": 20}]}
        my_list = lambda: [l for l in self.s.get("/api/state")[2]["lancamentos"] if l.get("compra") == "nota-abcd"]  # noqa: E731
        st, _, r = self.s.post("/api/integracao/nova", note, header_map=self.auth)
        self.assertEqual((st, r["ok"], r["id"], r["ja"], r["partes"]), (200, True, "compra:nota-abcd", False, note["partes"]))
        st, _, r = self.s.post("/api/integracao/nova", note, header_map=self.auth)
        self.assertEqual((st, r["ja"], len(my_list())), (200, True, 2))
        st, _, r = self.s.post("/api/integracao/nova", dict(note, compra="nota-ruim", valor=51), header_map=self.auth)
        self.assertEqual((st, r["erro"]), (400, "A soma das partes não dá o valor da compra."))
        self.assertEqual(self.s.post("/api/integracao/nova", note)[0], 401, "sem a chave")
        for _ in range(2):
            st, _, r = self.s.post("/api/integracao/desfazer", {"id": "compra:nota-abcd"}, header_map=self.auth)
            self.assertEqual((st, r["id"], my_list()), (200, "compra:nota-abcd", []))


class ViaBank(unittest.TestCase):
    def test_o_numero_do_banco_vai_em_todas_as_partes(self):
        d = S.load()
        d.update(bancos=json.loads(json.dumps(BANKS)), lancamentos=[], categorias=S.empty()["categorias"])  # outro teste pode ter deixado só as dele
        today = date.today()
        P.new_one(d, dict(NOTE, data=today.isoformat(), partes=[{"categoria": "c-mercado", "valor": 400}, {"categoria": "c-moradia", "valor": 12}]), today)
        S.save(d)
        x = {"id": "tx-0001", "data": today.isoformat(), "nome": "MERCADO LUME LTDA", "valor": -412, "parcela_atual": 0, "parcelas_total": 0}
        account = {"id": "c1", "nome": "Conta", "final": "", "cartao": False, "dono": "Beto"}
        self.assertEqual(S.bank_statement_arrived("Banco Azul", account, [x]), {"tx-0001"})
        self.assertEqual([l.get("id_banco") for l in S.load()["lancamentos"]], ["tx-0001"] * 2)
        self.assertEqual([i for i in S.read_emails()["itens"] if i.get("origem") == "banco"], [], "nada para conferir")


if __name__ == "__main__":
    unittest.main()
