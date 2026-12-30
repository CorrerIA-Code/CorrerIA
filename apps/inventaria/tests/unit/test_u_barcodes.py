"""O barcodes.py: a categoria, a SI5, as bases abertas e a base local dos códigos de barras."""
import io
import json
import os
import tempfile
import time
import unittest
import urllib.error
import unittest.mock as mock


from data import tables
from integrations import barcodes
from shared import open_facts

EAN13 = "7891000100103"  # EAN-13 válido
EAN13_B = "7891000053508"  # outro EAN-13 válido


def chave(uf="42", modelo="65"):
    """Uma chave de acesso de 44 dígitos inventada: a UF nos 2 primeiros, o modelo nas posições 21 e 22."""
    c = uf + "2612" + "12345678000190" + modelo + "002000012345" + "1000123456"
    assert len(c) == 44, len(c)
    return c


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def _erro_http(code):
    return urllib.error.HTTPError("https://exemplo.invalid/", code, "erro", {}, io.BytesIO(b""))


def _abrir_que(*respostas):
    """Um abrir que devolve, a cada chamada, a próxima resposta: um dict (vira JSON), bytes, ou uma exceção."""
    fila = list(respostas)
    chamadas = []

    def abrir(req, timeout=None):
        chamadas.append(req.full_url)
        r = fila.pop(0) if fila else {"status": 0}
        if isinstance(r, BaseException):
            raise r
        return _Resp(r if isinstance(r, bytes) else json.dumps(r).encode("utf-8"))
    abrir.chamadas = chamadas
    return abrir


class TestCategorias(unittest.TestCase):
    def test_categoria_das_bases_abertas(self):
        C = barcodes._categoria_off
        self.assertEqual(C([], "Open Beauty Facts"), "c-higiene")
        self.assertEqual(C(["en:dish-cleaners"], "Open Food Facts"), "c-limpeza")
        self.assertEqual(C(["en:shampoos"], "Open Food Facts"), "c-higiene")
        self.assertEqual(C(["en:dog-food"], "Open Food Facts"), "c-pets")
        self.assertEqual(C(["en:vitamins"], "Open Food Facts"), "c-farmacia")
        self.assertEqual(C(None, "Open Food Facts"), "c-despensa")

    def test_categoria_da_si5(self):
        C = barcodes._categoria_si5
        self.assertEqual(C("Limpeza"), "c-limpeza")
        self.assertEqual(C("", "Sabonete Exemplo"), "c-higiene")
        self.assertEqual(C("Ração para cães"), "c-pets")
        self.assertEqual(C("Farmácia"), "c-farmacia")
        self.assertEqual(C(None, None), "c-despensa")


class TestSi5(unittest.TestCase):
    def test_sem_codigo_ou_sem_chave(self):
        self.assertIsNone(barcodes.consultar_si5("123", "tok"))
        self.assertIsNone(barcodes.consultar_si5(EAN13, "  "))

    def test_erros(self):
        self.assertIsNone(barcodes.consultar_si5(EAN13, "tok", abrir=_abrir_que(_erro_http(404))))
        for erro, status, msg in ((_erro_http(401), 401, "recusou a chave"), (_erro_http(403), 403, "recusou a chave"),
                                  (_erro_http(429), 429, "limite diário"), (_erro_http(500), 500, "A SI5 Global falhou. Tente de novo mais tarde."),
                                  (urllib.error.URLError("sem rede"), 502, "falar com a SI5"),
                                  (TimeoutError(), 502, "falar com a SI5"), (b"{nao e json", 502, "resposta inválida")):
            with self.subTest(status=status, msg=msg), self.assertRaises(barcodes.SI5Error) as cm:
                barcodes.consultar_si5(EAN13, "tok", abrir=_abrir_que(erro))
            self.assertEqual(cm.exception.status, status)
            self.assertIn(msg, cm.exception.msg)

    def test_the_quota_it_tells(self):
        told = []
        answer = _Resp(json.dumps({"produto": "Sabão Exemplo"}).encode())
        answer.headers = {"X-RateLimit-Limit": "30", "X-RateLimit-Remaining": "12"}
        barcodes.consultar_si5(EAN13, "tok", abrir=lambda req, timeout=None: answer, quota=lambda *said: told.append(said))
        barcodes.consultar_si5(EAN13, "tok", abrir=_abrir_que({"produto": "Sabão Exemplo"}), quota=lambda *said: told.append(said))
        self.assertIsNone(barcodes.consultar_si5(EAN13, "tok", abrir=_abrir_que(_erro_http(404)), quota=lambda *said: told.append(said)))
        ended, hurry = _erro_http(429), _erro_http(429)
        ended.headers, hurry.headers = {"X-RateLimit-Limit": "30"}, {"X-RateLimit-Limit": "60", "Retry-After": "20"}
        for error in (ended, hurry):
            with self.assertRaises(barcodes.SI5Error):
                barcodes.consultar_si5(EAN13, "tok", abrir=_abrir_que(error), quota=lambda *said: told.append(said))
        self.assertEqual(told, [(30, 12, False), (None, None, False), (30, 0, True)], "o que ela não tem e o pedido rápido demais não contam")

    def test_respostas(self):
        abrir = _abrir_que({"data": {"descricao": "Biscoito Exemplo 200g", "marca": "Marca Exemplo", "categoria": "Alimentos",
                                     "ncm": "1905.31.00", "imagem": "https://img.exemplo.invalid/b.jpg"}})
        r = barcodes.consultar_si5(EAN13, "tok", abrir=abrir, base_url="https://si5.exemplo.invalid/api/")
        self.assertEqual(abrir.chamadas, [f"https://si5.exemplo.invalid/api/produtos/{EAN13}"])
        self.assertEqual(r, {"nome": "Biscoito Exemplo 200g Marca Exemplo", "marca": "Marca Exemplo", "quantidade": "",
                             "categoria": "c-despensa", "ncm": "19053100", "imagem_url": "https://img.exemplo.invalid/b.jpg",
                             "fonte": "SI5 Global"})
        r = barcodes.consultar_si5(EAN13, "tok", abrir=_abrir_que({"produto": "Sabão Marca Exemplo", "marca": "Marca Exemplo"}))
        self.assertEqual(r["nome"], "Sabão Marca Exemplo", "a marca que já está no nome não repete")
        self.assertIsNone(barcodes.consultar_si5(EAN13, "tok", abrir=_abrir_que({"data": {"marca": "Só a marca"}})))
        self.assertIsNone(barcodes.consultar_si5(EAN13, "tok", abrir=_abrir_que(b"")), "a resposta vazia: nada")


class TestTheTables(unittest.TestCase):
    """Os endereços e o limite por minuto vêm das tabelas; o domínio, do código: a chave da SI5 nunca vai para outro site."""

    def test_the_addresses_and_the_limit_of_now(self):
        self.assertTrue(barcodes.FACTS.address().startswith("https://world.openfoodfacts.org/api/v"))
        now = {"open_food_facts": "https://world.openfoodfacts.org/api/v9", "si5": "https://global.si5.com.br/api/v2"}
        abrir = _abrir_que({"produto": "Leite Exemplo"})
        with mock.patch.object(tables, "address", now.__getitem__):
            barcodes.consultar_si5(EAN13, "tok", abrir=abrir)
            self.assertEqual((abrir.chamadas, barcodes.FACTS.address()), ([f"https://global.si5.com.br/api/v2/produtos/{EAN13}"], now["open_food_facts"]))
        with mock.patch.object(tables.LIMITS.tables, "data", lambda name: {"open_facts": {"por_minuto": 30}}):
            self.assertEqual((tables.barcode_limit(), barcodes.FACTS.per_minute), (30, 20))

    def test_another_site_is_refused(self):
        good, check = tables.LIMITS.tables.data(tables.ADDRESSES), tables.LIMITS.tables.valid[tables.ADDRESSES]
        check(good)
        for name, wrong in (("si5", "https://si5.com.br.exemplo.org/api"), ("si5", "http://global.si5.com.br/api"), ("open_food_facts", "https://openfoodfacts.exemplo.org/api/v3.6"), ("open_food_facts", None)):
            with self.subTest(name=name, wrong=wrong), self.assertRaises(ValueError):
                check({**good, name: wrong})


class TestBasesAbertas(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(barcodes, "FACTS", open_facts.OpenFacts("InventarIA", barcodes.FACTS.address, lambda: 1500))
        p.start()
        self.addCleanup(p.stop)

    def test_nome_montado(self):
        self.assertEqual(barcodes._montar_nome_ean({"brands": "X"}), "")
        self.assertEqual(barcodes._montar_nome_ean({"product_name": "Leite Exemplo", "brands": "Exemplo, Outra", "quantity": "1 L"}),
                         "Leite Exemplo 1 L")
        self.assertEqual(barcodes._montar_nome_ean({"product_name_pt": "Arroz 5kg", "brands": "Marca", "quantity": "5 kg"}), "Arroz 5kg Marca")

    def test_consultar_ean_passa_pelas_bases_e_pela_si5(self):
        self.assertIsNone(barcodes.consultar_ean("123"))
        # Um pedido só, na v3 (product_type=all). O 429 não insiste (o limite é por minuto): nada fica guardado, e a próxima vez pergunta de novo
        prod = {"status": "success", "product": {"product_type": "beauty", "product_name": "Shampoo Exemplo", "brands": "Marca Exemplo", "quantity": "300 ml"}}
        with self.assertRaises(open_facts.NoAnswer):
            barcodes.consultar_ean(EAN13, abrir=_abrir_que(_erro_http(429)))
        abrir = _abrir_que(prod)
        r = barcodes.consultar_ean(EAN13, abrir=abrir)
        self.assertEqual((r["fonte"], r["categoria"], r["nome"]), ("Open Beauty Facts", "c-higiene", "Shampoo Exemplo Marca Exemplo 300 ml"))
        self.assertEqual(len(abrir.chamadas), 1)
        self.assertTrue(abrir.chamadas[0].startswith(f"https://world.openfoodfacts.org/api/v3.6/product/{EAN13}?product_type=all&fields=product_type,"))
        for tipo, fonte in (("petfood", "Open Pet Food Facts"), ("product", "Open Products Facts"), ("food", "Open Food Facts"), ("novo", "Open Food Facts"), (None, "Open Food Facts")):
            p = {"status": "success_with_warnings", "product": {"product_type": tipo, "product_name": "Produto Exemplo"}}
            self.assertEqual(barcodes.consultar_ean(EAN13, abrir=_abrir_que(p))["fonte"], fonte)
        # o código que não existe (404), erro 500, sem rede, JSON estragado, falha dita na resposta e um produto sem nome: a SI5 acha
        achou = {"nome": "Produto Exemplo", "fonte": "SI5 Global"}
        for ruim in (_erro_http(404), _erro_http(500), urllib.error.URLError("x"), b"{", b"[]", {"status": "failure", "product": {"product_name": "X"}},
                     {"status": "success", "product": {"brands": "X"}}, {"status": "success", "product": None}):
            si5 = mock.Mock(return_value=dict(achou))
            abrir = _abrir_que(ruim)
            self.assertEqual(barcodes.consultar_ean(EAN13, abrir=abrir, si5_fn=si5), achou)
            self.assertEqual(len(abrir.chamadas), 1)
            si5.assert_called_once_with(EAN13)
        self.assertIsNone(barcodes.consultar_ean(EAN13, abrir=_abrir_que(), si5_fn=mock.Mock(side_effect=barcodes.SI5Error(429, "cota"))))
        self.assertIsNone(barcodes.consultar_ean(EAN13, abrir=_abrir_que(), si5_fn=lambda c: {"nome": ""}))
        self.assertIsNone(barcodes.consultar_ean(EAN13, abrir=_abrir_que()))


class TestLimiteDoMinuto(unittest.TestCase):
    def test_o_que_nao_deu_para_perguntar_fica_para_a_proxima_vez(self):
        with tempfile.TemporaryDirectory() as pasta, mock.patch.object(barcodes, "FACTS", open_facts.OpenFacts("InventarIA", barcodes.FACTS.address, lambda: 1)):
            arq, itens, faltaram = os.path.join(pasta, "ean_cache.json"), [{"ean": EAN13}, {"ean": EAN13_B}], []
            abrir = _abrir_que({"status": "success", "product": {"product_type": "food", "product_name": "Café Exemplo"}})
            self.assertEqual(barcodes.enriquecer_por_ean(itens, arq, abrir=abrir, faltaram=faltaram), 1)
            with open(arq, encoding="utf-8") as f:
                guardados = json.load(f)
            self.assertEqual((len(abrir.chamadas), len(faltaram), faltaram[0] in guardados), (1, 1, False), "sem resposta não é «não está lá»")
            self.assertIsNone(barcodes.buscar_ean_com_cache(faltaram[0], arq, abrir=abrir))
            with open(arq, encoding="utf-8") as f:
                self.assertEqual(json.load(f), guardados)


class TestBaseLocal(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.arq = os.path.join(self.dir, "sub", "ean_cache.json")

    def gravar(self, d):
        os.makedirs(os.path.dirname(self.arq), exist_ok=True)
        with open(self.arq, "w", encoding="utf-8") as f:
            json.dump(d, f)

    def ler(self):
        with open(self.arq, encoding="utf-8") as f:
            return json.load(f)

    def test_ler_e_gravar(self):
        self.assertEqual(barcodes._ler_cache(None), {})
        self.assertEqual(barcodes._ler_cache(self.arq), {}, "sem o arquivo")
        self.gravar([1, 2])
        self.assertEqual(barcodes._ler_cache(self.arq), {}, "não é um dicionário")
        with open(self.arq, "w", encoding="utf-8") as f:
            f.write("{estragado")
        self.assertEqual(barcodes._ler_cache(self.arq), {})
        barcodes._gravar_cache(None, {"a": 1})  # sem arquivo: nada
        muitos = {str(i): {"em": i, "info": None} for i in range(2005)}
        barcodes._gravar_cache(self.arq, muitos)
        d = self.ler()
        self.assertEqual(len(d), 2000, "só os 2000 mais recentes")
        self.assertNotIn("0", d)
        self.assertIn("2004", d)
        bloqueio = os.path.join(self.dir, "um-arquivo")
        open(bloqueio, "w").close()
        barcodes._gravar_cache(os.path.join(bloqueio, "ean_cache.json"), {"a": 1})  # a pasta é um arquivo: segue sem erro

    def test_buscar_com_cache(self):
        self.assertIsNone(barcodes.buscar_ean_com_cache("123", self.arq))
        agora = time.time()
        info = {"nome": "Café Exemplo", "fonte": "Open Food Facts"}
        self.gravar({EAN13: {"em": agora, "info": info}, EAN13_B: {"em": agora, "info": None}})
        with mock.patch.object(barcodes, "consultar_ean") as c:
            self.assertEqual(barcodes.buscar_ean_com_cache(EAN13, self.arq), info)
            self.assertIsNone(barcodes.buscar_ean_com_cache(EAN13_B, self.arq), "o não achado de hoje, sem a SI5: não pergunta de novo")
        c.assert_not_called()
        # com a SI5 ligada, o não achado sem ela pergunta de novo, e fica marcado
        with mock.patch.object(barcodes, "consultar_ean", return_value={"nome": "Achado Exemplo"}) as c:
            self.assertEqual(barcodes.buscar_ean_com_cache(EAN13_B, self.arq, si5_fn=lambda cod: None), {"nome": "Achado Exemplo"})
        c.assert_called_once()
        self.assertEqual(self.ler()[EAN13_B]["si5"], True)
        # vencido: pergunta de novo
        self.gravar({EAN13: {"em": agora - barcodes.EAN_CACHE_TTL - 10, "info": info}})
        with mock.patch.object(barcodes, "consultar_ean", return_value=None) as c:
            self.assertIsNone(barcodes.buscar_ean_com_cache(EAN13, self.arq))
        c.assert_called_once()
        self.assertIsNone(self.ler()[EAN13]["info"])

    def test_aplicar_cache(self):
        self.assertEqual(barcodes.aplicar_cache_ean([{"ean": EAN13}], None), 0)
        self.assertEqual(barcodes.aplicar_cache_ean([], self.arq), 0)
        agora = time.time()
        self.gravar({EAN13: {"em": agora, "info": {"nome": "Detergente Exemplo", "marca": "Marca Exemplo", "categoria": "c-limpeza"}},
                     EAN13_B: {"em": agora - barcodes.EAN_CACHE_TTL - 10, "info": {"nome": "Vencido"}}})
        itens = [{"ean": "0" + EAN13, "destino": "consumivel"}, {"codigo": EAN13, "destino": "item"}, {"ean": EAN13_B},
                 {"ean": "123"}, {"ean": EAN13, "ean_achado": True, "nome": "já achado"}, "não é item"]
        self.assertEqual(barcodes.aplicar_cache_ean(itens, self.arq), 2)
        self.assertEqual(itens[0], {"ean": EAN13, "destino": "consumivel", "nome": "Detergente Exemplo", "ean_achado": True,
                                    "ean_fonte": "Open Food Facts", "marca": "Marca Exemplo", "cat": "c-limpeza"})
        self.assertNotIn("cat", itens[1], "o item da casa não ganha a categoria de consumível")
        self.assertNotIn("ean_achado", itens[2], "o vencido não vale")
        self.assertEqual(itens[4]["nome"], "já achado")

    def test_150_dias_que_se_renovam_a_cada_uso(self):
        self.assertEqual(barcodes.EAN_CACHE_TTL, 150 * 86400)
        agora = time.time()
        velho = agora - 149 * 86400
        info = {"nome": "Sabonete Exemplo"}
        self.gravar({EAN13: {"em": velho, "info": info}, EAN13_B: {"em": velho, "info": None}})
        with mock.patch.object(barcodes, "consultar_ean") as c:
            self.assertEqual(barcodes.buscar_ean_com_cache(EAN13, self.arq), info, "com 149 dias, ainda vale")
        c.assert_not_called()
        self.assertGreaterEqual(self.ler()[EAN13]["em"], round(agora), "o uso conta os 150 dias de novo")
        self.gravar({EAN13: {"em": velho, "info": info}})
        self.assertEqual(barcodes.aplicar_cache_ean([{"ean": EAN13}], self.arq), 1)
        self.assertGreaterEqual(self.ler()[EAN13]["em"], round(agora), "pela nota fiscal também")
        self.gravar({EAN13: {"em": velho, "info": info}})
        with mock.patch.object(barcodes, "consultar_ean") as c:
            self.assertEqual(barcodes.enriquecer_por_ean([{"ean": EAN13}], self.arq), 1)
        c.assert_not_called()
        self.assertGreaterEqual(self.ler()[EAN13]["em"], round(agora), "e no Completar nomes")
        barcodes._renovar(None, [EAN13], agora)  # sem arquivo: nada
        barcodes._renovar(self.arq, [EAN13_B], agora)  # nada a renovar: segue

    def test_enriquecer(self):
        agora = time.time()
        self.gravar({EAN13: {"em": agora, "info": {"nome": "Do Cache Exemplo", "fonte": "SI5 Global"}}})

        def consultar(cod, abrir, timeout, si5_fn):
            if cod == EAN13_B:
                raise RuntimeError("caiu")
            return {"nome": "Novo Exemplo", "marca": "Marca", "categoria": "c-despensa"}
        itens = [{"ean": EAN13, "destino": "consumivel"}, {"ean": EAN13_B}, {"codigo": "96385074", "destino": "item"}, {"ean": "x"}]
        with mock.patch.object(barcodes, "consultar_ean", side_effect=consultar) as c:
            n = barcodes.enriquecer_por_ean(itens, self.arq, si5_fn=lambda cod: None)
        self.assertEqual(sorted(a.args[0] for a in c.call_args_list), sorted([EAN13_B, "96385074"]),
                         "o do cache não pergunta; com a SI5 ligada, o achado do cache vale")
        self.assertEqual(n, 2)
        self.assertEqual((itens[0]["nome"], itens[0]["ean_fonte"]), ("Do Cache Exemplo", "SI5 Global"))
        self.assertNotIn("ean_achado", itens[1], "o que caiu fica sem nome")
        self.assertEqual((itens[2]["nome"], itens[2]["marca"]), ("Novo Exemplo", "Marca"))
        self.assertNotIn("cat", itens[2])
        d = self.ler()
        self.assertIsNone(d[EAN13_B]["info"])
        self.assertTrue(d["96385074"]["si5"])
