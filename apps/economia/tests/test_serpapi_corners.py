"""O SerpApi no limite: a conta do mês, o que fica guardado, a nota 4, o preço de antes e as lojas do bairro. Lojas inventadas (Mercado Lua, Farmácia Luz)."""
import os
import unittest
from unittest import mock

from support import CEP, OneServer

CFG = {"cep": CEP, "online": {"marketplaces": ["amazon", "mercadolivre"]}, "lista": [{"produto": "Café"}]}


class Base(OneServer):
    def setUp(self):
        S = self.S
        self.P, self.A = S.serpapi, S.serpapi_answers
        S.write_secrets({"serpapi": {"key": "k"}})
        self.P.forget_answers()


class Account(Base):
    def test_one_number_gives_the_other(self):
        """O SerpApi diz só quantas restam, ou só quantas se usaram: a outra é a diferença, nunca abaixo de zero."""
        for got, want in (({"restam": 30}, (70, 30)), ({"usadas": 30}, (30, 70)), ({"restam": 130}, (0, 130)), ({"usadas": 130}, (130, 0))):
            c = self.P._serpapi_complete({"mes": 100, **got})
            self.assertEqual((c["usadas"], c["restam"]), want)

    def test_what_testing_the_key_says(self):
        for used, remain, want in ((105, 0, "acabaram as buscas deste mês (105 de 100)"), (None, 0, "(100 de 100)"), (99, 1, "99 de 100 buscas usadas neste mês (resta 1)"), (98, 2, "(restam 2)")):
            self.swap(self.P, serpapi_account=lambda used=used, remain=remain: {"usadas": used, "restam": remain, "mes": 100})
            self.assertIn(want, self.P.testar_serpapi()["msg"])

    def test_testing_keeps_what_was_kept(self):
        """O Testar grava a conta do mês e não apaga os preços já guardados."""
        S = self.S
        self.A.store("amazon|cafe|", {"x": 1})
        self.swap(self.P, serpapi_ask=lambda url, params: {"total_searches_left": 30, "searches_per_month": 100})
        self.assertEqual(self.P.serpapi_account()["usadas"], 70)
        kept = S.read_json(self.P.SERPAPI_CACHE)
        self.assertEqual((self.A.read("amazon|cafe|"), kept["_conta"]["restam"]), ({"x": 1}, 30))

    def test_the_answers(self):
        """Sem resultados não é erro; a frase que fala da chave é a da chave recusada."""
        said = {}
        self.swap(self.P.web, _read_it=lambda r, n: said["d"])
        self.swap(self.P.key_domains, open_with_key=mock.MagicMock())
        said["d"] = b'{"error": "Google hasn\'t returned any results for this query.", "search_information": {"a": 1}}'
        self.assertEqual(self.P.serpapi_ask("https://exemplo.com", {}), {"search_information": {"a": 1}})
        for error, want in (("Your API key was disabled", "recusou a chave"), ("Your account has run out of searches", "Acabou o limite"), ("Unsupported value", "recusou a consulta")):
            said["d"] = ('{"error": "%s"}' % error).encode()
            with self.assertRaisesRegex(self.P.SerpApiError, want):
                self.P.serpapi_ask("https://exemplo.com", {})

    def test_the_kept_answer(self):
        """Na mesma meia jornada, o preço guardado vale sem gastar outra busca; passou, pergunta de novo. E outro CEP é outra pergunta."""
        S, asked = self.S, []
        now = self.A.time.time()
        S.write_json(self.P.SERPAPI_CACHE, {"_conta": {"mes": 100, "usadas": 7}, "velha": {"em": now - 13 * 3600, "dados": {}}, "torta": 3, "amazon|cafe|01001-000": {"em": now - 3600, "dados": {"organic_results": [{"title": "Café Sol"}]}}})
        self.swap(self.P, serpapi_ask=lambda url, params: asked.append(params.get("delivery_zip")) or {"organic_results": []})
        self.assertEqual(self.P.serpapi_amazon_products("Café", "01001-000"), [{"title": "Café Sol"}])
        self.assertEqual(asked, [])
        self.assertEqual(self.P.serpapi_amazon_products("Café", "01000-000"), [])
        self.assertEqual(self.P.serpapi_amazon_products("Café"), [])
        self.assertEqual(asked, ["01000-000", None])
        self.assertEqual(len(os.listdir(self.A.ANSWERS)), 3)
        self.assertEqual(S.read_json(self.P.SERPAPI_CACHE), {"_conta": {"mes": 100, "usadas": 9}}, "no arquivo de antes, que tinha tudo, fica só a conta do mês")

    def test_the_oldest_goes_out(self):
        """Cheio, sai o guardado há mais tempo, esteja onde estiver."""
        self.swap(self.A, MOST=3)
        now = self.A.time.time()
        for key, age in (("b", 20), ("c", 10), ("a", 30)):
            self.A.store(key, {"de": key}, now - age)
        self.A.store("d", {})
        self.assertEqual([self.A.read(k) for k in "abcd"], [None, {"de": "b"}, {"de": "c"}, {}])

    def test_what_is_no_longer_good_goes_out(self):
        """Depois de meio dia ninguém lê a resposta: ela não fica ocupando a casa."""
        now = self.A.time.time()
        self.A.store("b", {}, now - self.A.KEPT_FOR - 1)
        self.assertEqual(os.listdir(self.A.ANSWERS), [])
        self.A.store("c", {})
        self.assertEqual(len(os.listdir(self.A.ANSWERS)), 1)

    def test_who_is_without_an_answer(self):
        """A consulta que só um item teve recusada não marca os outros; a chave recusada marca os que faltavam."""
        for error, want in (("SerpApi recusou a consulta. x", ["b"]), ("O SerpApi recusou a chave.", ["b", "c", "d"])):
            failed = []
            self.swap(self.P.store_apis.silent_stores, _searched=lambda n, s, r, failed=failed: failed.append(n))
            error = error if "consulta" not in error else self.P.keys.SERVICE_LIST["serpapi"] + " recusou a consulta. x"
            self.P.store_apis._api_stopped(self.P.SerpApiError(error), ["a", "b", "c", "d"], 1, "Amazon")
            self.assertEqual(failed, want)


class Prices(Base):
    def setUp(self):
        super().setUp()
        self.built = []
        def build(name, by_store, shipping=None):
            self.built.append((by_store, shipping))
            return {"produto": name}, []
        self.swap(self.P.store_apis.search_direct, build_item=build)
        self.swap(self.P.store_apis.results, normalize=lambda cid, raw, cfg: (cid, raw))

    def find(self, **kw):
        return {"nome": "Café Sol 500 g", "preco": 20.0, "de": None, "link": None, "frete": 0, "nota": None, **kw}

    def test_one_store(self):
        """A nota 4 entra, a 3,9 não; e o preço de antes igual ao de agora não é desconto."""
        for row, want in ((self.find(nota=4.0), (20.0, None)), (self.find(nota=3.9), None), (self.find(de=20.0), (20.0, None)), (self.find(de=25.0), (20.0, 25.0)), (self.find(nome=None), None), (self.find(preco=None), None)):
            self.built.clear()
            self.P.store_apis.search_items(CFG, ["Café"], "Amazon", lambda cfg, name, row=row: [row])
            got = [(c["preco"], c["de"]) for by, _ in self.built for c in by["Amazon"]]
            self.assertEqual(got, [want] if want else [], row)

    def test_the_link(self):
        """O endereço limpo; sem ele, o do código do produto; sem os dois, o que veio."""
        rows = [{"title": "a", "asin": "B0AAAAAAA1", "link_clean": "https://www.amazon.com.br/limpo", "link": "https://www.amazon.com.br/sujo"}, {"title": "b", "asin": "B0AAAAAAA1", "link": "https://www.amazon.com.br/sujo"},
                {"title": "c", "asin": "B0", "link": "https://www.amazon.com.br/sujo"}, {"title": "d", "link": "https://www.amazon.com.br/sujo"}]
        self.swap(self.P, serpapi_amazon_products=lambda name, cep: rows)
        self.assertEqual([x["link"].split("com.br/")[1].strip("/") for x in self.P._amazon_finds(CFG, "Café")], ["limpo", "dp/B0AAAAAAA1", "sujo", "sujo"])

    def test_the_price_before_in_mercado_livre(self):
        rows = [{"title": "a", "product_id": "MLB1234567", "price": {"extracted": 20}, "old_price": {"extracted": 25}}, {"title": "b", "product_id": "MLB1234567", "price": {"raw": "R$ 20,00"}, "old_price": {"raw": "R$ 30,00"}}]
        self.swap(self.P, serpapi_ml_products=lambda name: rows)
        self.assertEqual([(x["preco"], x["de"]) for x in self.P._ml_finds(CFG, "Café")], [(20, 25), (20, 30)])

    def test_off_asks_nothing(self):
        """Desligado, nenhuma consulta é gasta."""
        def gone(*a, **k):
            raise AssertionError("perguntou")
        self.swap(self.P, SERPAPI_STORES={"mercadolivre": ("Mercado Livre", "o", lambda cfg: False, gone)}, serpapi_shopping_products=gone, serpapi_shopping_enabled=lambda cfg=None: False)
        self.assertEqual((self.P.search_serpapi_store("mercadolivre", CFG), self.P.search_serpapi_shopping(CFG, ["online"])), ([], []))

    def near(self):
        S = self.S
        S.write_json(S.OFFERS, {"categorias": [{"id": "online", "redes": [{"nome": "Loja da Internet"}]}, {"id": "petshops", "redes": [{"nome": "Pet Mar"}]},
            {"id": "mercados", "redes": [{"id": "lua", "nome": "Mercado Lua"}, {"id": "sol", "nome": "Mercado Sol"}, {"id": "x"}, {"id": "ceu", "nome": "Mercado Céu"}],
             "lojas": [{"rede": r, "distancia_km": 1.0} for r in ("lua", "sol", "ceu")]}]})
        return {**CFG, "lojas": {"ignorar": ["ceu"], "adicionar": [{"categoria": "farmacias", "nome": "Farmácia Luz"}, {"categoria": "mercados"}, {"categoria": "online", "nome": "Outra da Internet"}, {"categoria": "petshops", "nome": "Pet Rio"}]}}

    def test_the_stores_nearby(self):
        """As do bairro nas categorias pedidas, menos a que já veio do site e a que a pessoa desmarcou. A que só veio na internet não conta como já vinda."""
        got = self.P._physical_shopping(self.near(), ["mercados", "farmacias", "online"], {"mercados": ["Mercado Sol"], "online": ["Mercado Lua"]})
        self.assertEqual(sorted(got.values()), [("farmacias", "Farmácia Luz"), ("mercados", "Mercado Lua")])

    def test_google_shopping(self):
        """As mesmas regras da nota e do preço de antes, com o endereço do produto; o frete «no carrinho» é só das lojas da internet."""
        row = {"title": "Café Sol 500 g", "extracted_price": 20.0, "source": "Mercado Lua", "product_link": "https://lua.exemplo.com/p", "link": "https://lua.exemplo.com/outro"}
        rows = [{**row, "rating": 4.0}, {**row, "rating": 3.9, "title": "Café Ruim 500 g"}, {**row, "title": ""}, {**row, "extracted_old_price": 20.0}, {**row, "extracted_old_price": 25.0}, {**row, "source": "Amazon.com.br"}]
        self.swap(self.P, serpapi_shopping_products=lambda term: rows)
        self.swap(self.P.search_prompts, marked_mkts=lambda cfg: ["amazon"])
        self.P.search_serpapi_shopping(self.near(), ["mercados", "online"])
        got = {store: ([(c["nome"], c["de"], c["link"]) for c in cands], shipping) for by, shipping in self.built for store, cands in by.items()}
        cand = ("Café Sol 500 g", None, "https://lua.exemplo.com/p")
        self.assertEqual(got, {"Mercado Lua": ([cand, cand, (cand[0], 25.0, cand[2])], None), "Amazon": ([cand], "carrinho")})


if __name__ == "__main__":
    unittest.main()
