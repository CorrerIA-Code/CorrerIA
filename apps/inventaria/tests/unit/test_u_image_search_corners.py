"""O preço de usado pelos anúncios, as fotos pelo Google e as cotas das chaves, no limite de cada regra. As contas são feitas à mão. Anúncios, marcas e chaves inventados."""
import contextlib
import io
import json
import unittest
import unittest.mock as mock
import urllib.error

from _boot import UnitBase, server as S

from data import files
from integrations import image_search as I
import settings

TEN = "alfa beta gama delta epsilon zeta teta iota kapa lambda"  # um produto inventado, de dez palavras


def title(n, more=""):
    """Um anúncio com n das dez palavras do produto no título."""
    return " ".join([*TEN.split()[:n], more]).strip()


def priced(*prices, part=False):
    return [{"preco": p, "peca": part} for p in prices]


class Range(unittest.TestCase):
    def range(self, *prices):
        base, middle = I._serp_range(priced(*prices))
        return [a["preco"] for a in base], middle

    def test_three_ads(self):
        """A mediana é 200: valem de 90 a 370, e o de 500 sai."""
        self.assertEqual(self.range(500, 100, 200), ([100, 200], 150))

    def test_from_four_on_the_quarters_count(self):
        """O quarto de baixo é 100 e a faixa mínima é 20: o de 50 sai (100 - 1,5 x 20 = 70)."""
        self.assertEqual(self.range(50, 100, 100, 102), ([100, 100, 102], 100))
        self.assertEqual(self.range(*[100] * 7, 140), ([100] * 7, 100), "em cima, até 130")
        self.assertEqual(self.range(*[100] * 6, 130, 140), ([100] * 6 + [130, 140], 100), "o quarto de cima é 130: até 175")
        self.assertEqual(self.range(50, 100, 102), ([50, 100, 102], 100), "com três, só a faixa em volta do meio")

    def test_one_alone_does_not_decide(self):
        """Entre 100 e 1000 só o de 1000 fica na faixa (de 247,50 a 1017,50): um só não decide."""
        self.assertEqual(self.range(100, 1000), ([100, 1000], 550))

    def test_the_spare_parts(self):
        """A peça sai quando o aparelho custa mais que o dobro dela; no dobro justo, fica."""
        kept = lambda whole, part: len(I._serp_without_parts(priced(whole) + priced(part, part=True)))  # noqa: E731
        self.assertEqual([kept(200, 100), kept(201, 100), kept(250, 100)], [2, 1, 1])


class Ads(unittest.TestCase):
    def ads(self, search, *titles, where="Amazon", name=""):
        return I._serp_ads([{"title": t, "extracted_price": 100, "link": "https://loja.exemplo/a"} for t in titles], search, where, name=name)

    def test_the_words_that_count(self):
        self.assertEqual(I._serp_tokens("Jogo de TV 4 K preto"), ["jogo", "tv"])

    def test_how_much_of_the_name_is_there(self):
        """Das três palavras, o título com duas acerta dois terços; o código do modelo precisa estar lá, e um número de duas letras não é código."""
        same, other = self.ads("Celular Orion S24", "Celular Orion S24 128 GB", "Celular Orion S23")
        self.assertEqual((same["acerto"], same["codigo"]), (1, True))
        self.assertAlmostEqual(other["acerto"], 2 / 3)
        self.assertFalse(other["codigo"])
        self.assertTrue(self.ads("Mesa 12", "Mesa redonda")[0]["codigo"])

    def test_the_term_of_the_search(self):
        """A marca e o modelo, quando tem os dois; senão, o nome."""
        self.assertEqual([I._serp_term(x) for x in ({"brand": " Orion ", "model": "S24", "name": "Celular"}, {"brand": "Orion", "name": "Celular"}, {"model": "S24", "name": " Celular "}, {})],
                         ["Orion S24", "Celular", "Celular", ""])

    def test_the_address_of_the_ad(self):
        """O anúncio no site do Mercado Livre vale como está; o de propaganda vira a página do produto ou nada."""
        link = lambda url, pid="": I._ml_link({"link": url, "product_id": pid})  # noqa: E731
        for url in ("https://mercadolivre.com.br/MLB-1", "https://produto.mercadolivre.com.br/MLB-1"):
            self.assertEqual(link(url), url)
        self.assertEqual(link("https://click1.mercadolivre.com.br/x", "mlb12345"), "https://www.mercadolivre.com.br/p/MLB12345")
        self.assertEqual([link("https://click1.mercadolivre.com.br/x"), link("https://mercadolivre.com.br.exemplo/x"), I._ml_link({})], ["", "", ""])


class Price(UnitBase):
    def price(self, ads, name=TEN):
        """O que sai dos anúncios do Google Shopping: (preço, título, usado?)."""
        rows = {"shopping_results": [{"title": title_, "extracted_price": price, "source": "Loja Lua", "link": "https://loja.exemplo/" + str(k), **({"second_hand_condition": "usado"} if used else {})}
                                     for k, (price, title_, used) in enumerate(ads)]}
        with mock.patch.object(I, "serpapi_search", lambda params: rows if params["engine"] == "google_shopping" else {}), mock.patch.object(I.ML_CONDITIONS, "ask", lambda *a: {}):
            return I.serpapi_find_grocery({"name": name})

    def test_the_ads_that_say_the_product(self):
        """Dois que acertam 60% bastam, e o de 50% não entra; com um só, entram os de 50%; sem isso, todos."""
        self.assertEqual(self.price([(100, title(6), True), (110, title(6), True), (120, title(5), True)])["preco_medio"], 105)
        self.assertEqual(self.price([(100, title(6), True), (120, title(5), True), (140, title(4), True)])["preco_medio"], 110)
        self.assertEqual(self.price([(100, title(5), True), (120, title(4), True), (140, title(4), True)])["preco_medio"], 120)

    def test_the_model_of_another(self):
        """O título com quase tudo e outro código é outro aparelho."""
        r = self.price([(100, "Celular Orion Plus S24", True), (110, "Celular Orion Plus S24", True), (900, "Celular Orion Plus S23", True)], name="Celular Orion Plus S24")
        self.assertEqual(r["preco_medio"], 105)

    def test_the_used_that_is_too_cheap(self):
        """Com o novo a R$ 1.000, o usado vale a partir de um quinto, R$ 200."""
        new = [(1000, title(10), False), (1000, title(10, "x"), False)]
        self.assertEqual(self.price([*new, (200, title(10), True), (210, title(10), True)])["preco_medio"], 205)
        self.assertEqual(self.price([*new, (190, title(10), True), (210, title(10), True), (220, title(10), True)])["preco_medio"], 215)
        r = self.price([*new, (199, title(10), True), (210, title(10), True)])
        self.assertEqual((r["preco_medio"], r["preco_novo"]), (700, 1000), "um usado só não faz o preço: 70% do novo")

    def test_the_photos(self):
        """De cada foto, a página dela; sem a página, vazio."""
        rows = {"images_results": [{"original": "https://loja.exemplo/a.jpg", "link": "https://loja.exemplo/a"}, {"thumbnail": "https://loja.exemplo/b.jpg"}]}
        with mock.patch.object(I, "serpapi_search", lambda params: rows):
            self.assertEqual(I.serpapi_find_images("Cafeteira")["pairs"], [("https://loja.exemplo/a.jpg", "https://loja.exemplo/a"), ("https://loja.exemplo/b.jpg", "")])


class Keys(UnitBase):
    def setUp(self):
        super().setUp()
        I.write_secrets({"si5": {"key": "k"}, "vision": {"key": "k"}, "serpapi": {"key": "k"}})

    def cache(self, **more):
        files.write_json_atomic(settings.APIS_CACHE_FILE, more)

    def test_the_quota_of_the_barcode(self):
        for limit, quota in ((1, {"usadas": 1, "limite": 1, "restam": 0}), (0, None), (-5, None), ("25", None), (True, None)):
            self.cache(si5={"dia": I._current_day(), "limite": limit, "restam": 0})
            self.assertEqual(I.si5_quota(), quota, limit)

    def test_testing_the_barcode_key(self):
        """A chave que respondeu vale, com ou sem o produto de exemplo."""
        for found, sentence in (({"nome": "Biscoito"}, "Pronta (Biscoito)."), ({}, "Pronta."), (None, "Pronta.")):
            with mock.patch.object(S.barcodes, "query_si5", lambda *a, found=found, **k: found):
                self.assertEqual(I.testar_si5(), {"ok": True, "msg": sentence})

    @contextlib.contextmanager
    def answer(self, body=None, code=None):
        """O serviço que responde o corpo ou recusa com o código."""
        def opened(_who, req, timeout):
            if code:
                raise urllib.error.HTTPError("https://x.exemplo", code, "x", {}, io.BytesIO(b'{"error": {"message": "quota"}}'))
            return contextlib.closing(io.BytesIO(json.dumps(body).encode()))
        with mock.patch.object(I.key_domains, "open_with_key", opened):
            yield

    def test_what_google_answers(self):
        """Cada recusa do Google diz o que fazer, e a resposta torta é uma foto sem nada."""
        for code, status, part in ((429, 429, "Acabou o limite"), (403, 502, "recusou a chave"), (500, 502, "falhou"), (430, 502, "falhou")):
            with self.answer(code=code):
                self.assertApiError(status, I.vision_analyze, b"x", msg_part=part)
        for responses in ([], {"0": {}}, ["torto"], None):
            with self.answer({"responses": responses}):
                self.assertEqual(I.vision_analyze(b"x"), {}, responses)
        with self.answer({"responses": [{"error": {"message": "Bad image data."}}]}), mock.patch.object(settings.log, "info") as log:
            self.assertApiError(502, I.vision_analyze, b"x", msg_part="ler esta foto")
            self.assertEqual(log.call_args[0][-1], "Bad image data.", "o motivo fica no Registro")

    FOUND = {"logoAnnotations": ["torto", {}, {"description": "Orion"}],
             "webDetection": {"bestGuessLabels": ["torto", {}, {"label": "cafeteira"}],
                              "webEntities": ["torto", {"score": 0.9}, {"description": "Café", "score": 0.4}, {"description": "Copo", "score": 0.39}, {"description": "Mesa"}, {"description": "Inox", "score": 1.2}],
                              "pagesWithMatchingImages": ["torto", {}, {"pageTitle": "<b>Cafeteira</b> Orion"}]}}

    def test_what_the_photo_says(self):
        """A marca, o nome e o que aparece junto com 40% de certeza ou mais; o pedaço torto não derruba."""
        with mock.patch.object(I, "vision_analyze", lambda b: self.FOUND):
            self.assertEqual(I.vision_clues(b"x"), "logos: Orion · páginas parecidas: Cafeteira Orion")
            r = I.vision_identify(b"x")
            self.assertEqual((r["name"], r["resumo"]), ("Orion cafeteira", "Marca provável: Orion · Relacionados: Café, Inox · Páginas parecidas: Cafeteira Orion"))
        for found, name in (({"webDetection": {"bestGuessLabels": [{"label": "cafeteira"}]}}, "cafeteira"), ({"logoAnnotations": [{"description": "Orion"}]}, "Orion")):
            with mock.patch.object(I, "vision_analyze", lambda b, found=found: found):
                self.assertEqual(I.vision_identify(b"x")["name"], name)
                self.assertNotIn("None", I.vision_clues(b"x"))
        with mock.patch.object(I, "vision_analyze", lambda b: {"webDetection": {"bestGuessLabels": [{"label": "cafeteira"}]}}):
            self.assertEqual(I.vision_identify(b"x")["resumo"], "Identificado pelo Google Cloud Vision como cafeteira.")

    def test_what_the_searches_refuse(self):
        for error, status in (("Your account has run out of searches.", 429), ("You have exceeded your plan.", 429), ("Hourly limit.", 429), ("Something else.", 502), ("Google hasn't returned any results.", 404)):
            with self.answer({"error": error}):
                self.assertApiError(status, I.serpapi_ask, "https://x.exemplo", {})

    def test_the_account_of_the_searches(self):
        """Quantas já usou: o que ele diz ou, sem dizer, o do plano menos as que restam. As cotas dos outros ficam."""
        self.cache(vision={"mes": "2026-11", "usadas": 3})
        for answer, used in (({"total_searches_left": 30, "searches_per_month": 100}, 70), ({"total_searches_left": 30, "searches_per_month": 100, "this_month_usage": 5}, 5), ({"plan_searches_left": 120, "searches_per_month": 100}, 0), ({"searches_per_month": 100}, None),
                             ({"total_searches_left": 30}, None)):
            with mock.patch.object(I, "serpapi_ask", lambda *a, answer=answer: answer):
                self.assertEqual(I.serpapi_account()["usadas"], used, answer)
        self.assertEqual(files.read_json(settings.APIS_CACHE_FILE)["vision"]["usadas"], 3)

    def test_testing_the_searches(self):
        for used, left, month, ok, sentence in ((None, 0, 100, False, "A chave vale, mas acabaram as buscas deste mês (100 de 100)."), (98, 0, 100, False, "A chave vale, mas acabaram as buscas deste mês (98 de 100)."),
                                                (99, 1, 100, True, "Pronta: 99 de 100 buscas usadas neste mês (restam 1)."), (None, 7, 100, True, "Pronta: 0 de 100 buscas usadas neste mês (restam 7)."),
                                                (5, None, 100, True, "Pronta: a chave do SerpApi foi aceita."), (5, 9, None, True, "Pronta: a chave do SerpApi foi aceita.")):
            with mock.patch.object(I, "serpapi_account", lambda used=used, left=left, month=month: {"usadas": used, "restam": left, "mes": month}):
                r = I.testar_serpapi()
                self.assertEqual((r["ok"], r["msg"]), (ok, sentence))


if __name__ == "__main__":
    unittest.main()
