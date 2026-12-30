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
from expense_house import CATEGORIAS, Casa, liga  # noqa: E402

from data import tables  # noqa: E402
from services import product_codes as C  # noqa: E402
from services import split_receipt as P  # noqa: E402

CHAVE = "42261212345678000190650020000123451000123456"
EAN = "7891000200308"
DO_GERENCIA = [{"id": "c-" + n, "nome": nome} for n, nome in (
    ("moradia", "Moradia"), ("mercado", "Mercado"), ("contas", "Contas da casa"), ("saude", "Saúde"), ("educacao", "Educação"), ("lazer", "Lazer"),
    ("compras", "Compras"), ("pets", "Pets"), ("transporte", "Transporte"))]


class Categoria(unittest.TestCase):
    def test_o_tipo_pelo_ncm(self):
        for ncm, tipo in (("23091000", "pets"), ("2309.10.00", "pets"), ("34022000", "limpeza"), ("34011190", "higiene"), ("73239300", "casa"), ("69111010", "casa"),
                          ("96032100", "higiene"), ("96031000", "limpeza"), ("39232190", ""), ("39241000", "casa"), ("04012010", ""), ("99", ""), ("2", ""), ("", ""), (None, "")):
            self.assertEqual(C.kind_of(ncm), tipo, ncm)

    def test_the_table_of_now(self):
        data = tables.LIMITS.tables.data(C.TABLE)
        self.assertLessEqual(set(data["tipos"]), set(P.NOMES), "todo tipo da tabela tem uma categoria para onde ir")
        self.addCleanup(C.use_table, data)
        C.use_table({"tipos": {"casa": {"2309": "x"}, "novo": {"2203": "x"}}})
        self.assertEqual([C.kind_of(n) for n in ("23091000", "22030000", "42010010")], ["casa", "novo", ""])
        self.assertEqual(P.sugerir([{"nome": "Cerveja Lume", "ncm": "22030000"}], DO_GERENCIA, "c-mercado", {}), ["c-mercado"], "um tipo que o módulo não conhece fica na de sempre")

    def test_a_bad_table_is_refused(self):
        good = tables.LIMITS.tables.data(C.TABLE)
        C.check_table(good)
        kinds = good["tipos"]
        for bad in (None, {}, {"tipos": []}, {"tipos": {}}, {"tipos": {"pets": kinds["pets"]}}, {"tipos": {**kinds, "Pets!": {"99": "x"}}}, {"tipos": {**kinds, "novo": {}}}, {"tipos": {**kinds, "novo": ["99"]}},
                    {"tipos": {**kinds, "novo": {"2309": "repetido"}}}, *({"tipos": {**kinds, "novo": {code: name}}} for code, name in (("9", "x"), ("999999999", "x"), ("23.09", "x"), ("99", ""), ("99", 1), ("99", "x" * 5000)))):
            with self.subTest(bad=str(bad)[-60:]), self.assertRaises(ValueError):
                C.check_table(bad)

    def test_as_categorias_de_fabrica_do_gerencia(self):
        de = {t: P.categoria_do_tipo(t, DO_GERENCIA) for t in P.NOMES}
        self.assertEqual({t: v for t, v in de.items() if v}, {"pets": "c-pets", "saude": "c-saude", "casa": "c-compras", "eletro": "c-compras", "obra": "c-compras", "roupa": "c-compras",
                                                             "escola": "c-educacao", "livro": "c-educacao", "brinquedo": "c-lazer", "carro": "c-transporte"})

    def test_o_nome_mais_proximo_ganha(self):
        cats = [{"id": "1", "nome": "Contas da casa"}, {"id": "2", "nome": "Casa e jardim"}, {"id": "3", "nome": "Higiene e beleza"}, {"id": "4", "nome": "Aluguel da casa"}]
        self.assertEqual([P.categoria_do_tipo(t, cats) for t in ("casa", "limpeza", "higiene", "pets", "", "nada")], ["2", "3", "3", "", "", ""])
        self.assertEqual(P.categoria_do_tipo("limpeza", [*cats, {"id": "5", "nome": "Limpeza"}]), "5")
        self.assertEqual([P.categoria_do_tipo("pets", [{"id": "x", "nome": n}]) for n in ("Gastos", "Gatos", "Cão", "Animais")], ["", "x", "x", "x"])

    def test_primeiro_o_que_a_pessoa_escolheu(self):
        racao, pano, pao = {"nome": "Ração Lume", "nome_original": "RACAO LUME 1KG", "ncm": "23091000"}, {"nome": "Pano", "ean": EAN, "ncm": "6307"}, {"nome": "Pão"}
        self.assertEqual(P.sugerir([racao, pano, pao], CATEGORIAS, "c-mercado", {}), ["c-pets", "c-casa", "c-mercado"])
        lembra = P.lembrar({}, [(racao, "c-casa"), ({**pano, "nome": "Outro nome"}, "c-lazer"), (pao, "")])
        self.assertEqual(lembra, {"n:racao lume 1kg": "c-casa", "e:" + EAN: "c-lazer", "n:outro nome": "c-lazer"})
        self.assertEqual(P.sugerir([racao, pano, pao], CATEGORIAS, "c-mercado", lembra), ["c-casa", "c-lazer", "c-mercado"])
        self.assertEqual(P.sugerir([racao], [c for c in CATEGORIAS if c["id"] != "c-casa"], "c-mercado", lembra), ["c-pets"], "a categoria que saiu do GerencIA não vale")
        self.assertEqual(P.sugerir([pao], ["x", {"nome": "sem id"}, None], "", {}), [""], "sem categorias")

    def test_a_memoria_tem_fim(self):
        cheia = {f"n:{i}": "c" for i in range(P.LEMBRA_MAX)}
        nova = P.lembrar(cheia, [({"nome": "1"}, "c-pets"), ({"nome": "novo"}, "c-pets")])
        self.assertEqual((len(nova), list(nova)[0], list(nova)[-2:]), (P.LEMBRA_MAX, "n:2", ["n:1", "n:novo"]))


class Soma(unittest.TestCase):
    def test_o_que_sobra_vai_para_a_maior(self):
        linhas = [("m", 100), ("m", 218.4), ("p", 64), ("c", 30.1)]
        quer = lambda m: [{"categoria": "m", "valor": m}, {"categoria": "p", "valor": 64.0}, {"categoria": "c", "valor": 30.1}]  # noqa: E731
        self.assertEqual(P.somar(linhas, 412.5), quer(318.4))
        self.assertEqual(P.somar(linhas, 400), quer(305.9), "desconto")
        self.assertEqual(P.somar(linhas, 420), quer(325.9), "acréscimo")
        self.assertEqual(P.somar([("m", 10)], 9.99), [{"categoria": "m", "valor": 9.99}])

    def test_sem_os_valores(self):
        self.assertEqual(P.somar([("m", 0), ("p", None), ("m", "x"), ("p", float("nan")), ("p", -5)], 50), [{"categoria": "m", "valor": 50.0}])
        self.assertEqual((P.somar([], 50), P.somar([("m", 5)], 0)), ([], []))

    def test_a_soma_e_sempre_o_que_foi_pago(self):
        sorte = random.Random(7)
        for _ in range(4000):
            linhas = [(sorte.choice("abcd"), round(sorte.uniform(0, 90), 2)) for _ in range(sorte.randint(1, 25))]
            pago = round(sorte.uniform(0.01, sum(v for _, v in linhas) * 1.3 + 1), 2)
            partes = P.somar(linhas, pago)
            self.assertEqual(sum(round(p["valor"] * 100) for p in partes), round(pago * 100), (linhas, pago))
            self.assertTrue(all(p["valor"] > 0 for p in partes), partes)
            self.assertEqual([p["valor"] for p in partes], sorted((p["valor"] for p in partes), reverse=True))


class _H:
    def __init__(self, corpo=None):
        self._c, self.code, self.data = corpo or {}, None, None

    def read_body(self):
        return self._c

    def user(self):
        return "Ana"

    def send_json(self, d, code=200):
        self.code, self.data = code, d


ITENS = [{"nome": "Arroz Lume 5 kg", "nome_original": "ARROZ LUME 5KG", "valor": 30, "ncm": "10063021"}, {"nome": "Ração Lume 10 kg", "nome_original": "RACAO LUME 10KG", "valor": 64, "ncm": "23091000"},
         {"nome": "Panela Lume", "nome_original": "PANELA LUME", "valor": 20, "ncm": "73239300"}]


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        srv, ger, cor, self.publica = liga(pasta.name)
        self.addCleanup(lambda: (srv.shutdown(), srv.server_close()))
        for alvo, nome, v in ((S, "GERENCIA_ARQ", ger), (S, "CHROME_CORRERIA_ARQ", cor), (S, "NFCE_CACHE_FILE", os.path.join(pasta.name, "notas.json")),
                              (S, "_ger", dict(S._ger, mtime=None)), (S, "correria_enabled", lambda: True), (S.CORRERIA, "chave", lambda: "chave-de-teste")):
            p = mock.patch.object(alvo, nome, v)
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(lambda: [self.store.settings.pop(k, None) for k in ("nota_separada", "nota_categorias")])
        self.store.settings.update(nota_separada=True, itens=True, consumiveis=True)
        self.sala = next(r for r in self.store.data["rooms"] if not r.get("kind"))["id"]
        S._nfce_cache_gravar({"chave": CHAVE, "modelo": "65", "emitente": "Mercado Exemplo", "data": "16/12/2026", "total": 114, "itens": [dict(i, preco_total=i["valor"]) for i in ITENS]})

    def chama(self, fn, corpo=None):
        h = _H(corpo)
        fn(h, {})
        return h.data

    def partes(self, *cats, escolha=()):
        return [{"nome": i["nome"], "nome_original": i["nome_original"], "ean": "", "valor": i["valor"], "categoria": c, "escolha": k in escolha} for k, (i, c) in enumerate(zip(ITENS, cats))]

    def ger(self, **mais):
        return {"ativo": True, "descricao": "Mercado Exemplo", "valor": 110, "conta": "k-sol", "categoria": "c-mercado", "cartao": True, "parcelas": 3,
                "partes": self.partes("c-mercado", "c-pets", "c-casa"), **mais}

    def salva(self, **mais):
        return self.chama(S.r_nfce_salvar, {"emitente": "Mercado Exemplo", "data": "16/12/2026", "modelo": "65", "chave": CHAVE, "room": self.sala,
                                            "itens": [{"nome": "Panela Lume", "nome_original": "PANELA LUME", "valor": 20, "destino": "item"}], "gerencia": self.ger(**mais)})

    def nota(self):
        return S._nfce_cache_ler(CHAVE)


class Lancar(Base):
    def test_uma_compra_com_tres_partes(self):
        r = self.salva()
        self.assertTrue(r["gerencia_ok"], r)
        (compra, foi), = Casa.compras.items()
        self.assertEqual({k: v for k, v in foi.items() if k not in ("compra", "obs")}, {
            "descricao": "Mercado Exemplo", "data": "2026-12-16", "valor": 110, "conta": "k-sol", "cartao": True, "parcelas": 3,
            "partes": [{"categoria": "c-pets", "valor": 60.0}, {"categoria": "c-mercado", "valor": 30.0}, {"categoria": "c-casa", "valor": 20.0}]}, "o desconto de R$ 4,00 sai da maior")
        self.assertEqual((foi["obs"], foi["compra"]), (f"NFC-e · Chave {CHAVE}", compra))
        self.assertEqual((r["gerencia_compra"], r["gerencia_partes"], r["gerencia_resumo"]), (compra, foi["partes"], "R$ 110,00 · Cartão de crédito (3x)"))
        self.assertEqual([p for p, _ in Casa.pedidos], ["/api/integracao/nova"], "pela ponte do CorrerIA não vai nada")
        n = self.nota()
        self.assertEqual((n["lancado_gerencia"]["compra"], "compra" in n, "falta_gasto" in n, r["pendentes"]), (compra, False, False, []))

    def test_uma_categoria_so(self):
        self.salva(partes=self.partes(*["c-mercado"] * 3), cartao=False)
        self.assertEqual([(c["partes"], c["parcelas"], c["cartao"]) for c in Casa.compras.values()], [([{"categoria": "c-mercado", "valor": 110.0}], 1, False)])

    def test_sem_as_partes_ou_sem_a_data(self):
        with mock.patch.object(S, "news_today", return_value=S.date(2026, 12, 20)):
            r = S._nfce_lancar_gasto(self.ger(partes="x", conta=""), "", "", "55", "")
        self.assertEqual([(c["partes"], c["data"], c["conta"], c["obs"]) for c in Casa.compras.values()], [([{"categoria": "c-mercado", "valor": 110.0}], "2026-12-20", "", "NF-e")], r)

    def test_como_antes_com_a_chave_desligada_ou_um_gerencia_antigo(self):
        for prepara in (lambda: self.store.settings.update(nota_separada=False), lambda: (self.store.settings.update(nota_separada=True), self.publica(partes=None))):
            prepara()
            Casa.pedidos.clear()
            r = S._nfce_lancar_gasto(self.ger(), "", "16/12/2026", "65", CHAVE)
            self.assertEqual(([p for p, _ in Casa.pedidos], r["gerencia_ok"], "gerencia_compra" in r), (["/api/central/gerencia/lancar"], True, False))
            self.assertEqual(Casa.pedidos[0][1]["categoria"], "c-mercado")

    def test_ele_recusou(self):
        Casa.modo = "recusa"
        r = self.salva()
        self.assertEqual((r["gerencia_ok"], r["gerencia_erro"], "gerencia_duvida" in r), (False, Casa.diz, False))
        n = self.nota()
        self.assertEqual((n.get("falta_gasto"), "gasto_duvida" in n, "compra" in n, self.store.settings.get("nota_categorias")), (True, False, False, None))
        Casa.modo = ""
        r = self.chama(S.r_nfce_gasto, {"chave": CHAVE, "gerencia": self.ger()})
        self.assertEqual((r["gerencia_ok"], len(Casa.compras), [p for p, _ in Casa.pedidos]), (True, 1, ["/api/integracao/nova"] * 2))

    def test_a_resposta_que_se_perdeu_nao_repete(self):
        Casa.modo = "mudo"
        r = self.salva()
        self.assertEqual((r["gerencia_ok"], r["gerencia_duvida"], r["gerencia_erro"], len(Casa.compras)), (False, True, S.GASTO_DE_NOVO, 1))
        n, p = self.nota(), S._nfce_pendentes()[0]
        self.assertEqual((n["falta_gasto"], "gasto_duvida" in n, "gasto_duvida" in p, list(Casa.compras)), (True, False, False, [n["compra"]]))
        S._nfce_cache_gravar({k: v for k, v in n.items() if k in ("chave", "itens", "emitente", "data", "total", "modelo")})  # lida de novo
        self.assertEqual(self.nota()["compra"], n["compra"])
        # sem conseguir tirar a de antes, continua esperando, com o mesmo número
        r = self.chama(S.r_nfce_gasto, {"chave": CHAVE, "gerencia": self.ger()})
        self.assertEqual((r["gerencia_ok"], self.nota()["compra"]), (False, n["compra"]))
        # de novo, com outra divisão e a chave desligada no meio: vale a de agora, uma vez só
        Casa.modo = ""
        self.store.settings["nota_separada"] = False
        r = self.chama(S.r_nfce_gasto, {"chave": CHAVE, "gerencia": self.ger(partes=self.partes("c-mercado", "c-mercado", "c-casa"))})
        self.assertTrue(r["gerencia_ok"], r)
        self.assertEqual([c["partes"] for c in Casa.compras.values()], [[{"categoria": "c-mercado", "valor": 90.0}, {"categoria": "c-casa", "valor": 20.0}]])
        self.assertEqual((list(Casa.compras), "compra" in self.nota()), ([n["compra"]], False))

    def test_a_de_antes_saiu_e_a_nova_foi_recusada(self):
        Casa.modo, Casa.so_na = "mudo", "/api/integracao/nova"
        self.salva()
        Casa.modo = "recusa"
        self.chama(S.r_nfce_gasto, {"chave": CHAVE, "gerencia": self.ger()})
        self.assertEqual((Casa.compras, "compra" in self.nota(), self.nota()["falta_gasto"]), ({}, False, True))

    def test_sem_a_nota_guardada_manda_conferir(self):
        Casa.modo = "mudo"
        r = S._nfce_lancar_gasto(self.ger(), "", "16/12/2026", "65", "")
        self.assertEqual(r["gerencia_erro"], S.GASTO_DUVIDA)

    def test_o_gerencia_parou_de_compartilhar(self):
        with mock.patch.object(S, "gerencia_recebe", side_effect=[{"partes": True}, None]):
            r = S._nfce_lancar_gasto(self.ger(), "", "16/12/2026", "65", CHAVE)
        self.assertEqual(r["gerencia_erro"], S.GERENCIA_NAO_COMPARTILHA)


class Lembrar(Base):
    def test_o_que_a_pessoa_escolheu_volta_na_proxima(self):
        pede = {"base": "c-mercado", "categorias": CATEGORIAS, "itens": ITENS}
        self.assertEqual(self.chama(S.r_nfce_separar, pede), {"cats": ["c-mercado", "c-pets", "c-casa"]})
        partes = self.partes("c-lazer", "c-pets", "c-mercado", escolha=(0, 2))
        partes[2]["nome_original"] = "PANELA LUME IMEI 352099001761481"
        self.salva(partes=partes)
        self.assertEqual(self.store.settings["nota_categorias"], {"n:arroz lume 5kg": "c-lazer", "n:panela lume": "c-mercado"}, "só o que ela escolheu, sem o IMEI")
        self.assertEqual(self.chama(S.r_nfce_separar, pede)["cats"], ["c-lazer", "c-pets", "c-mercado"])
        self.assertNotIn("nota_categorias", S.json.dumps(self.chama(S.r_nfce_estado)))

    def test_um_pedido_que_nao_serve(self):
        for corpo in ({}, {"itens": []}, {"itens": ["x"], "categorias": []}, {"itens": [{}] * 501, "categorias": []}):
            with self.assertRaises(S.ApiError) as cm:
                self.chama(S.r_nfce_separar, corpo)
            self.assertEqual(cm.exception.status, 400)
        self.store.settings["nota_categorias"] = ["ruim"]
        self.assertEqual(S.nota_categorias(), {})


class Desfazer(Base):
    def test_tira_todas_as_partes(self):
        compra = self.salva()["gerencia_compra"]
        r = self.chama(S.r_nfce_gasto_desfazer, {"chave": CHAVE, "compra": compra})
        self.assertEqual((r["ok"], r["falta"], Casa.compras, [p["chave"] for p in r["pendentes"]]), (True, True, {}, [CHAVE]))
        n = self.nota()
        self.assertEqual((n["falta_gasto"], "lancado_gerencia" in n, "gasto_duvida" in n), (True, False, False))
        r = self.chama(S.r_nfce_gasto, {"chave": CHAVE, "gerencia": self.ger()})
        self.assertEqual((r["gerencia_ok"], len(Casa.compras), r["gerencia_compra"] == compra), (True, 1, False), "de novo, outra compra")
        self.assertFalse(self.chama(S.r_nfce_gasto_desfazer, {"chave": CHAVE, "compra": compra})["falta"], "a de antes não mexe na nota")
        self.assertIn("lancado_gerencia", self.nota())

    def test_quando_nao_da(self):
        for corpo, status in (({}, 400), ({"compra": "x"}, 400)):
            with self.assertRaises(S.ApiError) as cm:
                self.chama(S.r_nfce_gasto_desfazer, corpo)
            self.assertEqual(cm.exception.status, status)
        compra = self.salva()["gerencia_compra"]
        Casa.modo = "surdo"
        with self.assertRaises(S.ApiError) as cm:
            self.chama(S.r_nfce_gasto_desfazer, {"chave": CHAVE, "compra": compra})
        self.assertIn("Toque em Desfazer de novo", cm.exception.msg)
        self.assertIn("lancado_gerencia", self.nota())
        os.unlink(S.GERENCIA_ARQ)
        with self.assertRaises(S.ApiError) as cm:
            self.chama(S.r_nfce_gasto_desfazer, {"chave": CHAVE, "compra": compra})
        self.assertEqual(cm.exception.status, 409)


class Chave(Base):
    def test_o_que_a_tela_sabe(self):
        self.assertEqual((S.gerencia_separa(), self.chama(S.r_nfce_estado)["separa"]), (True, True))
        for mais in ({"partes": None}, {"chave": None}, {"partes": "sim"}):
            self.publica(**mais)
            self.assertIs(S.gerencia_separa(), False, mais)
        self.assertIs(self.chama(S.r_nfce_estado)["separa"], False)
        with open(S.GERENCIA_ARQ, "w", encoding="utf-8") as f:
            f.write("{estragado")
        os.utime(S.GERENCIA_ARQ, (1_600_000_000, 1_600_000_000))
        self.assertIs(S.gerencia_separa(), False)
        os.unlink(S.GERENCIA_ARQ)
        self.assertIsNone(S.gerencia_separa())
        self.publica()
        S.aplicar_ajustes({"nota_separada": False})
        self.assertEqual((S.separada_on(), self.chama(S.r_nfce_estado)["separa"]), (False, False))


if __name__ == "__main__":
    unittest.main()
