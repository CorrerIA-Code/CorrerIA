"""A categoria do GerencIA de cada produto (o que a pessoa escolheu antes, o NCM, a de sempre), a soma sempre igual ao que foi pago, o gasto que vai
direto ao GerencIA numa compra só, o de novo sem repetir depois de uma resposta perdida, o Desfazer e a chave desligada. Loja, produtos, códigos e
valores inventados."""
import os
import random
import sys
import tempfile
import unittest
import unittest.mock as mock

from _boot import UnitBase, server as S

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "integration"))
from expense_house import CATEGORIES, Home, turns_on  # noqa: E402

from data import tables  # noqa: E402
from services import product_codes as C  # noqa: E402
from services import split_receipt as P  # noqa: E402

KEY = "42261212345678000190650020000123451000123456"
EAN = "7891000200308"
OF_GERENCIA = [{"id": "c-" + n, "nome": name} for n, name in (
    ("moradia", "Moradia"), ("mercado", "Mercado"), ("contas", "Contas da casa"), ("saude", "Saúde"), ("educacao", "Educação"), ("lazer", "Lazer"),
    ("compras", "Compras"), ("pets", "Pets"), ("transporte", "Transporte"))]


class Category(unittest.TestCase):
    def test_o_tipo_pelo_ncm(self):
        for ncm, kind in (("23091000", "pets"), ("2309.10.00", "pets"), ("34022000", "limpeza"), ("34011190", "higiene"), ("73239300", "casa"), ("69111010", "casa"),
                          ("96032100", "higiene"), ("96031000", "limpeza"), ("39232190", ""), ("39241000", "casa"), ("04012010", ""), ("99", ""), ("2", ""), ("", ""), (None, "")):
            self.assertEqual(C.kind_of(ncm), kind, ncm)

    def test_the_table_of_now(self):
        data = tables.LIMITS.tables.data(C.TABLE)
        self.assertLessEqual(set(data["tipos"]), set(P.NAMES), "todo tipo da tabela tem uma categoria para onde ir")
        self.addCleanup(C.use_table, data)
        C.use_table({"tipos": {"casa": {"2309": "x"}, "novo": {"2203": "x"}}})
        self.assertEqual([C.kind_of(n) for n in ("23091000", "22030000", "42010010")], ["casa", "novo", ""])
        self.assertEqual(P.suggest([{"nome": "Cerveja Lume", "ncm": "22030000"}], OF_GERENCIA, "c-mercado", {}), ["c-mercado"], "um tipo que o módulo não conhece fica na de sempre")

    def test_a_bad_table_is_refused(self):
        good = tables.LIMITS.tables.data(C.TABLE)
        C.check_table(good)
        kinds = good["tipos"]
        for bad in (None, {}, {"tipos": []}, {"tipos": {}}, {"tipos": {"pets": kinds["pets"]}}, {"tipos": {**kinds, "Pets!": {"99": "x"}}}, {"tipos": {**kinds, "novo": {}}}, {"tipos": {**kinds, "novo": ["99"]}},
                    {"tipos": {**kinds, "novo": {"2309": "repetido"}}}, *({"tipos": {**kinds, "novo": {code: name}}} for code, name in (("9", "x"), ("999999999", "x"), ("23.09", "x"), ("99", ""), ("99", 1), ("99", "x" * 5000)))):
            with self.subTest(bad=str(bad)[-60:]), self.assertRaises(ValueError):
                C.check_table(bad)

    def test_as_categorias_de_fabrica_do_gerencia(self):
        src = {t: P.kind_category(t, OF_GERENCIA) for t in P.NAMES}
        self.assertEqual({t: v for t, v in src.items() if v}, {"pets": "c-pets", "saude": "c-saude", "casa": "c-compras", "eletro": "c-compras", "obra": "c-compras", "roupa": "c-compras",
                                                             "escola": "c-educacao", "livro": "c-educacao", "brinquedo": "c-lazer", "carro": "c-transporte"})

    def test_o_nome_mais_proximo_ganha(self):
        cats = [{"id": "1", "nome": "Contas da casa"}, {"id": "2", "nome": "Casa e jardim"}, {"id": "3", "nome": "Higiene e beleza"}, {"id": "4", "nome": "Aluguel da casa"}]
        self.assertEqual([P.kind_category(t, cats) for t in ("casa", "limpeza", "higiene", "pets", "", "nada")], ["2", "3", "3", "", "", ""])
        self.assertEqual(P.kind_category("limpeza", [*cats, {"id": "5", "nome": "Limpeza"}]), "5")
        self.assertEqual([P.kind_category("pets", [{"id": "x", "nome": n}]) for n in ("Gastos", "Gatos", "Cão", "Animais")], ["", "x", "x", "x"])

    def test_primeiro_o_que_a_pessoa_escolheu(self):
        pet_food, cloth, bread = {"nome": "Ração Lume", "nome_original": "RACAO LUME 1KG", "ncm": "23091000"}, {"nome": "Pano", "ean": EAN, "ncm": "6307"}, {"nome": "Pão"}
        self.assertEqual(P.suggest([pet_food, cloth, bread], CATEGORIES, "c-mercado", {}), ["c-pets", "c-casa", "c-mercado"])
        remembers = P.remember({}, [(pet_food, "c-casa"), ({**cloth, "nome": "Outro nome"}, "c-lazer"), (bread, "")])
        self.assertEqual(remembers, {"n:racao lume 1kg": "c-casa", "e:" + EAN: "c-lazer", "n:outro nome": "c-lazer"})
        self.assertEqual(P.suggest([pet_food, cloth, bread], CATEGORIES, "c-mercado", remembers), ["c-casa", "c-lazer", "c-mercado"])
        self.assertEqual(P.suggest([pet_food], [c for c in CATEGORIES if c["id"] != "c-casa"], "c-mercado", remembers), ["c-pets"], "a categoria que saiu do GerencIA não vale")
        self.assertEqual(P.suggest([bread], ["x", {"nome": "sem id"}, None], "", {}), [""], "sem categorias")

    def test_a_memoria_nao_esquece(self):
        full_screen = {f"n:{i}": "c" for i in range(2000)}
        new_one = P.remember(full_screen, [({"nome": "1"}, "c-pets"), ({"nome": "novo"}, "c-pets")])
        self.assertEqual((len(new_one), list(new_one)[0], list(new_one)[-2:]), (2001, "n:0", ["n:1", "n:novo"]))


class Sum(unittest.TestCase):
    def test_o_que_sobra_vai_para_a_maior(self):
        rows = [("m", 100), ("m", 218.4), ("p", 64), ("c", 30.1)]
        wants = lambda m: [{"categoria": "m", "valor": m}, {"categoria": "p", "valor": 64.0}, {"categoria": "c", "valor": 30.1}]  # noqa: E731
        self.assertEqual(P.sum_(rows, 412.5), wants(318.4))
        self.assertEqual(P.sum_(rows, 400), wants(305.9), "desconto")
        self.assertEqual(P.sum_(rows, 420), wants(325.9), "acréscimo")
        self.assertEqual(P.sum_([("m", 10)], 9.99), [{"categoria": "m", "valor": 9.99}])

    def test_sem_os_valores(self):
        self.assertEqual(P.sum_([("m", 0), ("p", None), ("m", "x"), ("p", float("nan")), ("p", -5)], 50), [{"categoria": "m", "valor": 50.0}])
        self.assertEqual((P.sum_([], 50), P.sum_([("m", 5)], 0)), ([], []))

    def test_a_soma_e_sempre_o_que_foi_pago(self):
        luck = random.Random(7)
        for _ in range(4000):
            rows = [(luck.choice("abcd"), round(luck.uniform(0, 90), 2)) for _ in range(luck.randint(1, 25))]
            paid = round(luck.uniform(0.01, sum(v for _, v in rows) * 1.3 + 1), 2)
            parts = P.sum_(rows, paid)
            self.assertEqual(sum(round(p["valor"] * 100) for p in parts), round(paid * 100), (rows, paid))
            self.assertTrue(all(p["valor"] > 0 for p in parts), parts)
            self.assertEqual([p["valor"] for p in parts], sorted((p["valor"] for p in parts), reverse=True))


class _H:
    headers = {}
    def __init__(self, body=None):
        self._c, self.code, self.data = body or {}, None, None

    def read_body(self):
        return self._c

    def user(self):
        return "Ana"

    def send_json(self, d, code=200):
        self.code, self.data = code, d


ITEMS = [{"nome": "Arroz Lume 5 kg", "nome_original": "ARROZ LUME 5KG", "valor": 30, "ncm": "10063021"}, {"nome": "Ração Lume 10 kg", "nome_original": "RACAO LUME 10KG", "valor": 64, "ncm": "23091000"},
         {"nome": "Panela Lume", "nome_original": "PANELA LUME", "valor": 20, "ncm": "73239300"}]


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        srv, ger, color, self.publishes = turns_on(folder.name)
        self.addCleanup(lambda: (srv.shutdown(), srv.server_close()))
        for target, name, v in ((S, "GERENCIA_FILE", ger), (S, "CORRERIA_CHROME_FILE", color), (S, "NFCE_CACHE_FILE", os.path.join(folder.name, "notas.json")),
                              (S, "_ger", dict(S._ger, mtime=None)), (S, "correria_enabled", lambda: True), (S.CORRERIA, "key", lambda: "chave-de-teste")):
            p = mock.patch.object(target, name, v)
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(lambda: [self.store.settings.pop(k, None) for k in ("nota_separada", "nota_categorias")])
        self.store.settings.update(nota_separada=True, itens=True, consumiveis=True)
        self.living_room = next(r for r in self.store.data["rooms"] if not r.get("kind"))["id"]
        S._nfce_cache_write({"chave": KEY, "modelo": "65", "emitente": "Mercado Exemplo", "data": "16/12/2026", "total": 114, "itens": [dict(i, preco_total=i["valor"]) for i in ITEMS]})

    def calls(self, fn, body=None):
        h = _H(body)
        fn(h, {})
        return h.data

    def parts(self, *cats, choice=()):
        return [{"nome": i["nome"], "nome_original": i["nome_original"], "ean": "", "valor": i["valor"], "categoria": c, "escolha": k in choice} for k, (i, c) in enumerate(zip(ITEMS, cats))]

    def ger(self, **more):
        return {"ativo": True, "descricao": "Mercado Exemplo", "valor": 110, "conta": "k-sol", "categoria": "c-mercado", "cartao": True, "parcelas": 3,
                "partes": self.parts("c-mercado", "c-pets", "c-casa"), **more}

    def saves(self, **more):
        return self.calls(S.r_nfce_save, {"emitente": "Mercado Exemplo", "data": "16/12/2026", "modelo": "65", "chave": KEY, "room": self.living_room,
                                            "itens": [{"nome": "Panela Lume", "nome_original": "PANELA LUME", "valor": 20, "destino": "item"}], "gerencia": self.ger(**more)})

    def note(self):
        return S._nfce_cache_read(KEY)


class PostEntry(Base):
    def test_uma_compra_com_tres_partes(self):
        r = self.saves()
        self.assertTrue(r["gerencia_ok"], r)
        (purchase, was_done), = Home.purchases.items()
        self.assertEqual({k: v for k, v in was_done.items() if k not in ("compra", "obs")}, {
            "descricao": "Mercado Exemplo", "data": "2026-12-16", "valor": 110, "conta": "k-sol", "cartao": True, "parcelas": 3,
            "partes": [{"categoria": "c-pets", "valor": 60.0}, {"categoria": "c-mercado", "valor": 30.0}, {"categoria": "c-casa", "valor": 20.0}]}, "o desconto de R$ 4,00 sai da maior")
        self.assertEqual((was_done["obs"], was_done["compra"]), (f"NFC-e · Chave {KEY}", purchase))
        self.assertEqual((r["gerencia_compra"], r["gerencia_partes"], r["gerencia_resumo"]), (purchase, was_done["partes"], "R$ 110,00 · Cartão de crédito (3x)"))
        self.assertEqual([p for p, _ in Home.requests], ["/api/integracao/nova"], "pela ponte do CorrerIA não vai nada")
        n = self.note()
        self.assertEqual((n["lancado_gerencia"]["compra"], "compra" in n, "falta_gasto" in n, r["pendentes"]), (purchase, False, False, []))

    def test_uma_categoria_so(self):
        self.saves(partes=self.parts(*["c-mercado"] * 3), cartao=False)
        self.assertEqual([(c["partes"], c["parcelas"], c["cartao"]) for c in Home.purchases.values()], [([{"categoria": "c-mercado", "valor": 110.0}], 1, False)])

    def test_sem_as_partes_ou_sem_a_data(self):
        with mock.patch.object(S, "news_today", return_value=S.date(2026, 12, 20)):
            r = S._nfce_post_expense(self.ger(partes="x", conta=""), "", "", "55", "")
        self.assertEqual([(c["partes"], c["data"], c["conta"], c["obs"]) for c in Home.purchases.values()], [([{"categoria": "c-mercado", "valor": 110.0}], "2026-12-20", "", "NF-e")], r)

    def test_como_antes_com_a_chave_desligada_ou_um_gerencia_antigo(self):
        for prepares in (lambda: self.store.settings.update(nota_separada=False), lambda: (self.store.settings.update(nota_separada=True), self.publishes(partes=None))):
            prepares()
            Home.requests.clear()
            r = S._nfce_post_expense(self.ger(), "", "16/12/2026", "65", KEY)
            self.assertEqual(([p for p, _ in Home.requests], r["gerencia_ok"], "gerencia_compra" in r), (["/api/central/gerencia/lancar"], True, False))
            self.assertEqual(Home.requests[0][1]["categoria"], "c-mercado")

    def test_ele_recusou(self):
        Home.mode = "recusa"
        r = self.saves()
        self.assertEqual((r["gerencia_ok"], r["gerencia_erro"], "gerencia_duvida" in r), (False, Home.says, False))
        n = self.note()
        self.assertEqual((n.get("falta_gasto"), "gasto_duvida" in n, "compra" in n, self.store.settings.get("nota_categorias")), (True, False, False, None))
        Home.mode = ""
        r = self.calls(S.r_nfce_expense, {"chave": KEY, "gerencia": self.ger()})
        self.assertEqual((r["gerencia_ok"], len(Home.purchases), [p for p, _ in Home.requests]), (True, 1, ["/api/integracao/nova"] * 2))

    def test_a_resposta_que_se_perdeu_nao_repete(self):
        Home.mode = "mudo"
        r = self.saves()
        self.assertEqual((r["gerencia_ok"], r["gerencia_duvida"], r["gerencia_erro"], len(Home.purchases)), (False, True, S.EXPENSE_AGAIN, 1))
        n, p = self.note(), S._nfce_pending()[0]
        self.assertEqual((n["falta_gasto"], "gasto_duvida" in n, "gasto_duvida" in p, list(Home.purchases)), (True, False, False, [n["compra"]]))
        S._nfce_cache_write({k: v for k, v in n.items() if k in ("chave", "itens", "emitente", "data", "total", "modelo")})  # lida de novo
        self.assertEqual(self.note()["compra"], n["compra"])
        # sem conseguir tirar a de antes, continua esperando, com o mesmo número
        r = self.calls(S.r_nfce_expense, {"chave": KEY, "gerencia": self.ger()})
        self.assertEqual((r["gerencia_ok"], self.note()["compra"]), (False, n["compra"]))
        # de novo, com outra divisão e a chave desligada no meio: vale a de agora, uma vez só
        Home.mode = ""
        self.store.settings["nota_separada"] = False
        r = self.calls(S.r_nfce_expense, {"chave": KEY, "gerencia": self.ger(partes=self.parts("c-mercado", "c-mercado", "c-casa"))})
        self.assertTrue(r["gerencia_ok"], r)
        self.assertEqual([c["partes"] for c in Home.purchases.values()], [[{"categoria": "c-mercado", "valor": 90.0}, {"categoria": "c-casa", "valor": 20.0}]])
        self.assertEqual((list(Home.purchases), "compra" in self.note()), ([n["compra"]], False))

    def test_a_de_antes_saiu_e_a_nova_foi_recusada(self):
        Home.mode, Home.only_in_the = "mudo", "/api/integracao/nova"
        self.saves()
        Home.mode = "recusa"
        self.calls(S.r_nfce_expense, {"chave": KEY, "gerencia": self.ger()})
        self.assertEqual((Home.purchases, "compra" in self.note(), self.note()["falta_gasto"]), ({}, False, True))

    def test_sem_a_nota_guardada_manda_conferir(self):
        Home.mode = "mudo"
        r = S._nfce_post_expense(self.ger(), "", "16/12/2026", "65", "")
        self.assertEqual(r["gerencia_erro"], S.DOUBT_EXPENSE)

    def test_o_gerencia_parou_de_compartilhar(self):
        with mock.patch.object(S, "gerencia_receives", side_effect=[{"partes": True}, None]):
            r = S._nfce_post_expense(self.ger(), "", "16/12/2026", "65", KEY)
        self.assertEqual(r["gerencia_erro"], S.GERENCIA_NOT_SHARED)


class Remember(Base):
    def test_o_que_a_pessoa_escolheu_volta_na_proxima(self):
        asks = {"base": "c-mercado", "categorias": CATEGORIES, "itens": ITEMS}
        self.assertEqual(self.calls(S.r_nfce_separate, asks), {"cats": ["c-mercado", "c-pets", "c-casa"]})
        parts = self.parts("c-lazer", "c-pets", "c-mercado", choice=(0, 2))
        parts[2]["nome_original"] = "PANELA LUME IMEI 352099001761481"
        self.saves(partes=parts)
        self.assertEqual(self.store.settings["nota_categorias"], {"n:arroz lume 5kg": "c-lazer", "n:panela lume": "c-mercado"}, "só o que ela escolheu, sem o IMEI")
        self.assertEqual(self.calls(S.r_nfce_separate, asks)["cats"], ["c-lazer", "c-pets", "c-mercado"])
        self.assertNotIn("nota_categorias", S.json.dumps(self.calls(S.r_nfce_state)))

    def test_um_pedido_que_nao_serve(self):
        for body in ({}, {"itens": []}, {"itens": ["x"], "categorias": []}, {"itens": [{}] * 501, "categorias": []}):
            with self.assertRaises(S.ApiError) as cm:
                self.calls(S.r_nfce_separate, body)
            self.assertEqual(cm.exception.status, 400)
        self.store.settings["nota_categorias"] = ["ruim"]
        self.assertEqual(S.invoice_categories(), {})


class Undo(Base):
    def test_tira_todas_as_partes(self):
        purchase = self.saves()["gerencia_compra"]
        r = self.calls(S.r_nfce_expense_undo, {"chave": KEY, "compra": purchase})
        self.assertEqual((r["ok"], r["falta"], Home.purchases, [p["chave"] for p in r["pendentes"]]), (True, True, {}, [KEY]))
        n = self.note()
        self.assertEqual((n["falta_gasto"], "lancado_gerencia" in n, "gasto_duvida" in n), (True, False, False))
        r = self.calls(S.r_nfce_expense, {"chave": KEY, "gerencia": self.ger()})
        self.assertEqual((r["gerencia_ok"], len(Home.purchases), r["gerencia_compra"] == purchase), (True, 1, False), "de novo, outra compra")
        self.assertFalse(self.calls(S.r_nfce_expense_undo, {"chave": KEY, "compra": purchase})["falta"], "a de antes não mexe na nota")
        self.assertIn("lancado_gerencia", self.note())

    def test_quando_nao_da(self):
        for body, status in (({}, 400), ({"compra": "x"}, 400)):
            with self.assertRaises(S.ApiError) as cm:
                self.calls(S.r_nfce_expense_undo, body)
            self.assertEqual(cm.exception.status, status)
        purchase = self.saves()["gerencia_compra"]
        Home.mode = "surdo"
        with self.assertRaises(S.ApiError) as cm:
            self.calls(S.r_nfce_expense_undo, {"chave": KEY, "compra": purchase})
        self.assertIn("Toque em Desfazer de novo", cm.exception.msg)
        self.assertIn("lancado_gerencia", self.note())
        os.unlink(S.GERENCIA_FILE)
        with self.assertRaises(S.ApiError) as cm:
            self.calls(S.r_nfce_expense_undo, {"chave": KEY, "compra": purchase})
        self.assertEqual(cm.exception.status, 409)


class Key(Base):
    def test_o_que_a_tela_sabe(self):
        self.assertEqual((S.gerencia_splits(), self.calls(S.r_nfce_state)["separa"]), (True, True))
        for more in ({"partes": None}, {"chave": None}, {"partes": "sim"}):
            self.publishes(**more)
            self.assertIs(S.gerencia_splits(), False, more)
        self.assertIs(self.calls(S.r_nfce_state)["separa"], False)
        with open(S.GERENCIA_FILE, "w", encoding="utf-8") as f:
            f.write("{estragado")
        os.utime(S.GERENCIA_FILE, (1_600_000_000, 1_600_000_000))
        self.assertIs(S.gerencia_splits(), False)
        os.unlink(S.GERENCIA_FILE)
        self.assertIsNone(S.gerencia_splits())
        self.publishes()
        S.apply_settings({"nota_separada": False})
        self.assertEqual((S.split_on(), self.calls(S.r_nfce_state)["separa"]), (False, False))


if __name__ == "__main__":
    unittest.main()
