"""O barcodes.py: a categoria, a SI5, as bases abertas e a base local dos códigos de barras."""
import importlib
import io
import json
import os
import tempfile
import time
import unittest
import urllib.error
import unittest.mock as mock


importlib.import_module("_boot")  # o caminho do app, também com este arquivo sozinho
from data import tables
from integrations import barcodes
from shared import open_facts

EAN13 = "7891000100103"  # EAN-13 válido
EAN13_B = "7891000053508"  # outro EAN-13 válido


def key(uf="42", model="65"):
    """Uma chave de acesso de 44 dígitos inventada: a UF nos 2 primeiros, o modelo nas posições 21 e 22."""
    c = uf + "2612" + "12345678000190" + model + "002000012345" + "1000123456"
    assert len(c) == 44, len(c)
    return c


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def _http_error(code):
    return urllib.error.HTTPError("https://exemplo.invalid/", code, "erro", {}, io.BytesIO(b""))


def _open_that(*responses):
    """Um abrir que devolve, a cada chamada, a próxima resposta: um dict (vira JSON), bytes, ou uma exceção."""
    queue = list(responses)
    calls = []

    def open_(req, timeout=None):
        calls.append(req.full_url)
        r = queue.pop(0) if queue else {"status": 0}
        if isinstance(r, BaseException):
            raise r
        return _Resp(r if isinstance(r, bytes) else json.dumps(r).encode("utf-8"))
    open_.calls = calls
    return open_


class TestCategories(unittest.TestCase):
    def test_categoria_das_bases_abertas(self):
        C = barcodes._off_category
        self.assertEqual(C([], "Open Beauty Facts"), "c-higiene")
        self.assertEqual(C(["en:dish-cleaners"], "Open Food Facts"), "c-limpeza")
        self.assertEqual(C(["en:shampoos"], "Open Food Facts"), "c-higiene")
        self.assertEqual(C(["en:dog-food"], "Open Food Facts"), "c-pets")
        self.assertEqual(C(["en:vitamins"], "Open Food Facts"), "c-farmacia")
        self.assertEqual(C(None, "Open Food Facts"), "c-despensa")

    def test_categoria_da_si5(self):
        C = barcodes._si5_category
        self.assertEqual(C("Limpeza"), "c-limpeza")
        self.assertEqual(C("", "Sabonete Exemplo"), "c-higiene")
        self.assertEqual(C("Ração para cães"), "c-pets")
        self.assertEqual(C("Farmácia"), "c-farmacia")
        self.assertEqual(C(None, None), "c-despensa")


class TestSi5(unittest.TestCase):
    def test_sem_codigo_ou_sem_chave(self):
        self.assertIsNone(barcodes.query_si5("123", "tok"))
        self.assertIsNone(barcodes.query_si5(EAN13, "  "))

    def test_erros(self):
        self.assertIsNone(barcodes.query_si5(EAN13, "tok", open_=_open_that(_http_error(404))))
        for error, status, msg in ((_http_error(401), 401, "recusou a chave"), (_http_error(403), 403, "recusou a chave"),
                                  (_http_error(429), 429, "limite diário"), (_http_error(500), 500, "A SI5 Global falhou. Tente de novo mais tarde."),
                                  (urllib.error.URLError("sem rede"), 502, "falar com a SI5"),
                                  (TimeoutError(), 502, "falar com a SI5"), (b"{nao e json", 502, "resposta inválida")):
            with self.subTest(status=status, msg=msg), self.assertRaises(barcodes.SI5Error) as cm:
                barcodes.query_si5(EAN13, "tok", open_=_open_that(error))
            self.assertEqual(cm.exception.status, status)
            self.assertIn(msg, cm.exception.msg)

    def test_the_quota_it_tells(self):
        told = []
        answer = _Resp(json.dumps({"produto": "Sabão Exemplo"}).encode())
        answer.headers = {"X-RateLimit-Limit": "30", "X-RateLimit-Remaining": "12"}
        barcodes.query_si5(EAN13, "tok", open_=lambda req, timeout=None: answer, quota=lambda *said: told.append(said))
        barcodes.query_si5(EAN13, "tok", open_=_open_that({"produto": "Sabão Exemplo"}), quota=lambda *said: told.append(said))
        self.assertIsNone(barcodes.query_si5(EAN13, "tok", open_=_open_that(_http_error(404)), quota=lambda *said: told.append(said)))
        ended, hurry = _http_error(429), _http_error(429)
        ended.headers, hurry.headers = {"X-RateLimit-Limit": "30"}, {"X-RateLimit-Limit": "60", "Retry-After": "20"}
        for error in (ended, hurry):
            with self.assertRaises(barcodes.SI5Error):
                barcodes.query_si5(EAN13, "tok", open_=_open_that(error), quota=lambda *said: told.append(said))
        self.assertEqual(told, [(30, 12, False), (None, None, False), (30, 0, True)], "o que ela não tem e o pedido rápido demais não contam")

    def test_respostas(self):
        open_ = _open_that({"data": {"descricao": "Biscoito Exemplo 200g", "marca": "Marca Exemplo", "categoria": "Alimentos",
                                     "ncm": "1905.31.00", "imagem": "https://img.exemplo.invalid/b.jpg"}})
        r = barcodes.query_si5(EAN13, "tok", open_=open_, base_url="https://si5.exemplo.invalid/api/")
        self.assertEqual(open_.calls, [f"https://si5.exemplo.invalid/api/produtos/{EAN13}"])
        self.assertEqual(r, {"nome": "Biscoito Exemplo 200g Marca Exemplo", "marca": "Marca Exemplo", "quantidade": "",
                             "categoria": "c-despensa", "ncm": "19053100", "imagem_url": "https://img.exemplo.invalid/b.jpg",
                             "fonte": "SI5 Global"})
        r = barcodes.query_si5(EAN13, "tok", open_=_open_that({"produto": "Sabão Marca Exemplo", "marca": "Marca Exemplo"}))
        self.assertEqual(r["nome"], "Sabão Marca Exemplo", "a marca que já está no nome não repete")
        self.assertIsNone(barcodes.query_si5(EAN13, "tok", open_=_open_that({"data": {"marca": "Só a marca"}})))
        self.assertIsNone(barcodes.query_si5(EAN13, "tok", open_=_open_that(b"")), "a resposta vazia: nada")


class TestTheTables(unittest.TestCase):
    """Os endereços e o limite por minuto vêm das tabelas; o domínio, do código: a chave da SI5 nunca vai para outro site."""

    def test_the_addresses_and_the_limit_of_now(self):
        self.assertTrue(barcodes.FACTS.address().startswith("https://world.openfoodfacts.org/api/v"))
        now = {"open_food_facts": "https://world.openfoodfacts.org/api/v9", "si5": "https://global.si5.com.br/api/v2"}
        open_ = _open_that({"produto": "Leite Exemplo"})
        with mock.patch.object(tables, "address", now.__getitem__):
            barcodes.query_si5(EAN13, "tok", open_=open_)
            self.assertEqual((open_.calls, barcodes.FACTS.address()), ([f"https://global.si5.com.br/api/v2/produtos/{EAN13}"], now["open_food_facts"]))
        with mock.patch.object(tables.LIMITS.tables, "data", lambda name: {"open_facts": {"por_minuto": 30}}):
            self.assertEqual((tables.barcode_limit(), barcodes.FACTS.per_minute), (30, 20))

    def test_another_site_is_refused(self):
        good, check = tables.LIMITS.tables.data(tables.ADDRESSES), tables.LIMITS.tables.valid[tables.ADDRESSES]
        check(good)
        for name, wrong in (("si5", "https://si5.com.br.exemplo.org/api"), ("si5", "http://global.si5.com.br/api"), ("open_food_facts", "https://openfoodfacts.exemplo.org/api/v3.6"), ("open_food_facts", None)):
            with self.subTest(name=name, wrong=wrong), self.assertRaises(ValueError):
                check({**good, name: wrong})


class TestOpenDatabases(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(barcodes, "FACTS", open_facts.OpenFacts("InventarIA", barcodes.FACTS.address, lambda: 1500))
        p.start()
        self.addCleanup(p.stop)

    def test_nome_montado(self):
        self.assertEqual(barcodes._build_ean_name({"brands": "X"}), "")
        self.assertEqual(barcodes._build_ean_name({"product_name": "Leite Exemplo", "brands": "Exemplo, Outra", "quantity": "1 L"}),
                         "Leite Exemplo 1 L")
        self.assertEqual(barcodes._build_ean_name({"product_name_pt": "Arroz 5kg", "brands": "Marca", "quantity": "5 kg"}), "Arroz 5kg Marca")

    def test_consultar_ean_passa_pelas_bases_e_pela_si5(self):
        self.assertIsNone(barcodes.query_ean("123"))
        # Um pedido só, na v3 (product_type=all). O 429 não insiste (o limite é por minuto): nada fica guardado, e a próxima vez pergunta de novo
        prod = {"status": "success", "product": {"product_type": "beauty", "product_name": "Shampoo Exemplo", "brands": "Marca Exemplo", "quantity": "300 ml"}}
        with self.assertRaises(open_facts.NoAnswer):
            barcodes.query_ean(EAN13, open_=_open_that(_http_error(429)))
        open_ = _open_that(prod)
        r = barcodes.query_ean(EAN13, open_=open_)
        self.assertEqual((r["fonte"], r["categoria"], r["nome"]), ("Open Beauty Facts", "c-higiene", "Shampoo Exemplo Marca Exemplo 300 ml"))
        self.assertEqual(len(open_.calls), 1)
        self.assertTrue(open_.calls[0].startswith(f"https://world.openfoodfacts.org/api/v3.6/product/{EAN13}?product_type=all&fields=product_type,"))
        for kind, source in (("petfood", "Open Pet Food Facts"), ("product", "Open Products Facts"), ("food", "Open Food Facts"), ("novo", "Open Food Facts"), (None, "Open Food Facts")):
            p = {"status": "success_with_warnings", "product": {"product_type": kind, "product_name": "Produto Exemplo"}}
            self.assertEqual(barcodes.query_ean(EAN13, open_=_open_that(p))["fonte"], source)
        # o código que não existe (404), erro 500, sem rede, JSON estragado, falha dita na resposta e um produto sem nome: a SI5 acha
        did_find = {"nome": "Produto Exemplo", "fonte": "SI5 Global"}
        for bad in (_http_error(404), _http_error(500), urllib.error.URLError("x"), b"{", b"[]", {"status": "failure", "product": {"product_name": "X"}},
                     {"status": "success", "product": {"brands": "X"}}, {"status": "success", "product": None}):
            si5 = mock.Mock(return_value=dict(did_find))
            open_ = _open_that(bad)
            self.assertEqual(barcodes.query_ean(EAN13, open_=open_, si5_fn=si5), did_find)
            self.assertEqual(len(open_.calls), 1)
            si5.assert_called_once_with(EAN13)
        self.assertIsNone(barcodes.query_ean(EAN13, open_=_open_that(), si5_fn=mock.Mock(side_effect=barcodes.SI5Error(429, "cota"))))
        self.assertIsNone(barcodes.query_ean(EAN13, open_=_open_that(), si5_fn=lambda c: {"nome": ""}))
        self.assertIsNone(barcodes.query_ean(EAN13, open_=_open_that()))


class TestLimiteDoMinuto(unittest.TestCase):
    def test_a_nota_com_muitos_produtos_diz_quantos_ainda_faltam(self):
        """Uma compra do mês tem mais de 40 códigos: os que não cabem nesta vez são contados, e o Identificar de novo segue deles."""
        def code(n):
            d = f"789{n:09d}"
            return d + str(-sum(int(c) * (3 if k % 2 else 1) for k, c in enumerate(d)) % 10)
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(barcodes, "query_ean", side_effect=lambda c, *_a: {"nome": f"Produto {c}"}):
            file, items, faltaram = os.path.join(folder, "ean_cache.json"), [{"ean": code(n)} for n in range(45)], []
            self.assertEqual((barcodes.enrich_by_ean(items, file, si5_fn=lambda c: None, faltaram=faltaram), len(faltaram)), (40, 5))
            faltaram.clear()
            self.assertEqual((barcodes.enrich_by_ean(items, file, si5_fn=lambda c: None, faltaram=faltaram), faltaram), (45, []))

    def test_o_que_nao_deu_para_perguntar_fica_para_a_proxima_vez(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(barcodes, "FACTS", open_facts.OpenFacts("InventarIA", barcodes.FACTS.address, lambda: 1)):
            file, items, faltaram = os.path.join(folder, "ean_cache.json"), [{"ean": EAN13}, {"ean": EAN13_B}], []
            open_ = _open_that({"status": "success", "product": {"product_type": "food", "product_name": "Café Exemplo"}})
            self.assertEqual(barcodes.enrich_by_ean(items, file, open_=open_, faltaram=faltaram), 1)
            with open(file, encoding="utf-8") as f:
                stored = json.load(f)
            self.assertEqual((len(open_.calls), len(faltaram), faltaram[0] in stored), (1, 1, False), "sem resposta não é «não está lá»")
            self.assertIsNone(barcodes.fetch_ean_cached(faltaram[0], file, open_=open_))
            with open(file, encoding="utf-8") as f:
                self.assertEqual(json.load(f), stored)


class TestBaseLocal(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.file = os.path.join(self.dir, "sub", "ean_cache.json")

    def write(self, d):
        os.makedirs(os.path.dirname(self.file), exist_ok=True)
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump(d, f)

    def read(self):
        with open(self.file, encoding="utf-8") as f:
            return json.load(f)

    def test_ler_e_gravar(self):
        self.assertEqual(barcodes._read_cache(None), {})
        self.assertEqual(barcodes._read_cache(self.file), {}, "sem o arquivo")
        self.write([1, 2])
        self.assertEqual(barcodes._read_cache(self.file), {}, "não é um dicionário")
        with open(self.file, "w", encoding="utf-8") as f:
            f.write("{estragado")
        self.assertEqual(barcodes._read_cache(self.file), {})
        barcodes._write_cache(None, {"a": 1})  # sem arquivo: nada
        many = {str(i): {"em": i, "info": None} for i in range(2005)}
        barcodes._write_cache(self.file, many)
        d = self.read()
        self.assertEqual(len(d), 2000, "só os 2000 mais recentes")
        self.assertNotIn("0", d)
        self.assertIn("2004", d)
        blocking = os.path.join(self.dir, "um-arquivo")
        open(blocking, "w").close()
        barcodes._write_cache(os.path.join(blocking, "ean_cache.json"), {"a": 1})  # a pasta é um arquivo: segue sem erro

    def test_buscar_com_cache(self):
        self.assertIsNone(barcodes.fetch_ean_cached("123", self.file))
        now = time.time()
        info = {"nome": "Café Exemplo", "fonte": "Open Food Facts"}
        self.write({EAN13: {"em": now, "info": info}, EAN13_B: {"em": now, "info": None}})
        with mock.patch.object(barcodes, "query_ean") as c:
            self.assertEqual(barcodes.fetch_ean_cached(EAN13, self.file), info)
            self.assertIsNone(barcodes.fetch_ean_cached(EAN13_B, self.file), "o não achado de hoje, sem a SI5: não pergunta de novo")
        c.assert_not_called()
        # com a SI5 ligada, o não achado sem ela pergunta de novo, e fica marcado
        with mock.patch.object(barcodes, "query_ean", return_value={"nome": "Achado Exemplo"}) as c:
            self.assertEqual(barcodes.fetch_ean_cached(EAN13_B, self.file, si5_fn=lambda code_id: None), {"nome": "Achado Exemplo"})
        c.assert_called_once()
        self.assertEqual(self.read()[EAN13_B]["si5"], True)
        # vencido: pergunta de novo
        self.write({EAN13: {"em": now - barcodes.EAN_CACHE_TTL - 10, "info": info}})
        with mock.patch.object(barcodes, "query_ean", return_value=None) as c:
            self.assertIsNone(barcodes.fetch_ean_cached(EAN13, self.file))
        c.assert_called_once()
        self.assertIsNone(self.read()[EAN13]["info"])

    def test_aplicar_cache(self):
        self.assertEqual(barcodes.apply_ean_cache([{"ean": EAN13}], None), 0)
        self.assertEqual(barcodes.apply_ean_cache([], self.file), 0)
        now = time.time()
        self.write({EAN13: {"em": now, "info": {"nome": "Detergente Exemplo", "marca": "Marca Exemplo", "categoria": "c-limpeza"}},
                     EAN13_B: {"em": now - barcodes.EAN_CACHE_TTL - 10, "info": {"nome": "Vencido"}}})
        items = [{"ean": "0" + EAN13, "destino": "consumivel"}, {"codigo": EAN13, "destino": "item"}, {"ean": EAN13_B},
                 {"ean": "123"}, {"ean": EAN13, "ean_achado": True, "nome": "já achado"}, "não é item"]
        self.assertEqual(barcodes.apply_ean_cache(items, self.file), 2)
        self.assertEqual(items[0], {"ean": EAN13, "destino": "consumivel", "nome": "Detergente Exemplo", "ean_achado": True,
                                    "ean_fonte": "Open Food Facts", "marca": "Marca Exemplo", "cat": "c-limpeza"})
        self.assertNotIn("cat", items[1], "o item da casa não ganha a categoria de consumível")
        self.assertNotIn("ean_achado", items[2], "o vencido não vale")
        self.assertEqual(items[4]["nome"], "já achado")

    def test_150_dias_que_se_renovam_a_cada_uso(self):
        self.assertEqual(barcodes.EAN_CACHE_TTL, 150 * 86400)
        now = time.time()
        stale = now - 149 * 86400
        info = {"nome": "Sabonete Exemplo"}
        self.write({EAN13: {"em": stale, "info": info}, EAN13_B: {"em": stale, "info": None}})
        with mock.patch.object(barcodes, "query_ean") as c:
            self.assertEqual(barcodes.fetch_ean_cached(EAN13, self.file), info, "com 149 dias, ainda vale")
        c.assert_not_called()
        self.assertGreaterEqual(self.read()[EAN13]["em"], round(now), "o uso conta os 150 dias de novo")
        self.write({EAN13: {"em": stale, "info": info}})
        self.assertEqual(barcodes.apply_ean_cache([{"ean": EAN13}], self.file), 1)
        self.assertGreaterEqual(self.read()[EAN13]["em"], round(now), "pela nota fiscal também")
        self.write({EAN13: {"em": stale, "info": info}})
        with mock.patch.object(barcodes, "query_ean") as c:
            self.assertEqual(barcodes.enrich_by_ean([{"ean": EAN13}], self.file), 1)
        c.assert_not_called()
        self.assertGreaterEqual(self.read()[EAN13]["em"], round(now), "e no Completar nomes")
        barcodes._renew(None, [EAN13], now)  # sem arquivo: nada
        barcodes._renew(self.file, [EAN13_B], now)  # nada a renovar: segue

    def test_enriquecer(self):
        now = time.time()
        self.write({EAN13: {"em": now, "info": {"nome": "Do Cache Exemplo", "fonte": "SI5 Global"}}})

        def query(code_id, open_, timeout, si5_fn):
            if code_id == EAN13_B:
                raise RuntimeError("caiu")
            return {"nome": "Novo Exemplo", "marca": "Marca", "categoria": "c-despensa"}
        items = [{"ean": EAN13, "destino": "consumivel"}, {"ean": EAN13_B}, {"codigo": "96385074", "destino": "item"}, {"ean": "x"}]
        with mock.patch.object(barcodes, "query_ean", side_effect=query) as c:
            n = barcodes.enrich_by_ean(items, self.file, si5_fn=lambda code_id: None)
        self.assertEqual(sorted(a.args[0] for a in c.call_args_list), sorted([EAN13_B, "96385074"]),
                         "o do cache não pergunta; com a SI5 ligada, o achado do cache vale")
        self.assertEqual(n, 2)
        self.assertEqual((items[0]["nome"], items[0]["ean_fonte"]), ("Do Cache Exemplo", "SI5 Global"))
        self.assertNotIn("ean_achado", items[1], "o que caiu fica sem nome")
        self.assertEqual((items[2]["nome"], items[2]["marca"]), ("Novo Exemplo", "Marca"))
        self.assertNotIn("cat", items[2])
        d = self.read()
        self.assertIsNone(d[EAN13_B]["info"])
        self.assertTrue(d["96385074"]["si5"])
