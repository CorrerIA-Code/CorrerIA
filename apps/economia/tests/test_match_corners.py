"""O produto da loja é o item da lista?, no limite: a palavra que a loja usa, quantas podem faltar, o «<item> de <x>» e o «para <uso>» que os nomes vistos
decidem. Nomes inventados (Sol, Lua)."""
import unittest

from support import OneServer


class Base(OneServer):
    def setUp(self):
        self.M, self.V, self.I = self.S.match, self.S.vocabulary, self.S.item_name
        self.seen([])

    def seen(self, names, brands=("sol", "lua")):
        """Os nomes que as lojas já mostraram, e as marcas."""
        self.V._vocab.update(nomes=list(names), marcas=set(brands), stats=None, assoc={}, formas={}, set=set(names), mudou=False)
        self.V._vocab.pop("formas_de", None)


class TheItem(Base):
    def test_a_word_the_store_uses_is_asked(self):
        """«Perfumado» vale como «lavanda» só na loja em que nenhum álcool diz perfumado."""
        self.V._vocab["assoc"] = {"floral": {"lavanda"}}
        self.assertEqual(self.M.home_list("Álcool floral", ["Álcool Floral Sol", "Álcool Lavanda Lua"]), [True, False])
        self.assertEqual(self.M.home_list("Álcool floral", ["Álcool Comum Sol", "Álcool Lavanda Lua"]), [False, True])

    def test_another_variety(self):
        """O macarrão fino não é o instantâneo fino, quando os nomes vistos (cinco ou mais) dizem que o fino é um tipo; com quatro, ainda não se sabe."""
        self.swap(self.M.loose, _other_subtype=lambda its, pp: "instantaneo" in pp, _other_variety=lambda its, pp: "instantaneo" in pp)
        for times, want in ((5, False), (4, True)):
            self.swap(self.I, before_of=lambda w, times=times: {"macarrao": times})
            self.assertEqual(self.M.home_list("Macarrão fino", ["Macarrão Instantâneo Fino Sol"]), [want], times)

    def test_how_many_words_may_be_missing(self):
        """De quatro em diante pode faltar uma em quatro, e com uma só faltando, que nenhuma loja usa, é parecido. Com duas em cinco, não é."""
        find = lambda item, *names: self.M.home_list(item, list(names))
        self.assertEqual(find("Bolacha recheada chocolate crocante", "Bolacha Recheada Chocolate Sol"), [True])
        self.assertEqual(find("Bolacha recheada chocolate crocante", "Bolacha Recheada Sol"), [False])
        self.assertEqual(find("Bolacha recheada chocolate crocante dourada", "Bolacha Recheada Chocolate Sol"), [False])
        self.assertEqual(find("Bolacha recheada crocante", "Bolacha Recheada Sol", "Bolacha Salgada"), ["parecido", False])
        self.assertEqual(find("Bolacha crocante", "Bolacha Recheada Sol"), [False])
        self.assertEqual(find("Leite integral sol", "Leite Sol Desnatado"), [False], "integral muda o que a pessoa bebe")

    def test_without_something_it_has(self):
        """«Biscoito de leite sem leite condensado» tem leite; o «Biscoito sem leite», não."""
        self.assertFalse(self.M._only_denied(["biscoito", "leite"], "biscoito leite sem leite condensado".split(), set()))
        self.assertTrue(self.M._only_denied(["biscoito", "leite"], "biscoito sem leite".split(), set()))

    def test_the_plural(self):
        """«Pães» é pão; «Cafeteira» não é café."""
        self.assertFalse(self.M._something_else(" pao ", ["pao"], ["paos", "sol"]))
        self.assertTrue(self.M._something_else(" cafe ", ["cafe"], ["cafeteira", "sol"]))


class Compound(Base):
    def test_x_of_the_item(self):
        """«Bolo de cenoura» não é cenoura; «5 kg de arroz» ainda é arroz, e o que a pessoa escreveu vale."""
        for item, kind, product, want in ((" cenoura ", "cenoura", "bolo de cenoura sol", "bolo de cenoura"), (" arroz ", "arroz", "5kg de arroz sol", ""), (" creme de leite ", "leite", "creme de leite sol", ""),
                                          (" po lava loucas ", "po", "detergente em po lava loucas sol", ""), (" po lava loucas ", "po", "detergente em po limpa loucas sol", "detergente de po")):
            self.assertEqual(self.M._compound(item, kind, product.split()), ("", want), product)

    def test_the_words_to_search_again(self):
        """O tipo inteiro já é tudo o que se escreveu: não há busca mais curta a fazer."""
        self.assertIsNone(self.M.core_term("Lava-louças em pó"))
        self.assertEqual(self.M.core_term("Álcool perfumado Sol"), "Álcool Sol")


class Shapes(Base):
    def test_counting_the_names(self):
        """Quantos nomes começam por café, quantos são o café sozinho, e os «de <x>» e «para <uso>», com ou sem a forma no meio."""
        self.seen(["cafe", "cafe em", "cafe de", "cafe em po", "cafe em po forte", "cafe soluvel para", "cafe de cevada", "cafe po de cevada", "cafe em po de cevada", "cafe para gato", "leite sol"])
        self.assertEqual(self.M._kind_shapes("cafe"), (10, 6, {("de", "cevada"): 3, ("para", "gato"): 1}))

    def judge(self, product, n=20, alone=10, item="cafe", **shapes):
        self.swap(self.M, _kind_shapes=lambda w: (n, alone, {tuple(k.split("_")): v for k, v in shapes.items()}))
        return self.M._qualified([item], [item], product.split(), 0)

    def test_for_another_use(self):
        """«Shampoo para gato»: sai quando é o jeito raro; na dúvida, outra loja decide; quando é o jeito comum, fica."""
        for n, alone, times, want in ((20, 10, 3, "sai"), (20, 10, 2, ""), (10, 5, 4, "sai"), (9, 5, 4, ""), (16, 5, 9, "empate"), (16, 5, 10, ""), (12, 6, 6, "empate"), (16, 5, 5, "sai")):
            self.assertEqual(self.judge("cafe para gato", n, alone, para_gato=times), want, (n, alone, times))
        self.assertEqual(self.judge("cafe sol para gato lua", para_gato=3), "sai")

    def test_of_something(self):
        """«Café de cevada», com a forma no meio ou não."""
        for product in ("cafe de cevada", "cafe em cevada", "cafe em po de cevada", "cafe po de cevada", "cafe em po de cevada sol"):
            self.assertEqual(self.judge(product, de_cevada=3), "sai", product)
        for product in ("cafe", "cafe em", "cafe de", "cafe em po", "cafe po", "cafe cevada"):
            self.assertEqual(self.judge(product, de_cevada=3, de_po=3), "", product)
        for n, alone, times, want in ((20, 10, 2, ""), (10, 5, 4, "empate"), (20, 5, 4, "sai"), (20, 5, 5, "empate"), (10, 6, 5, "empate"), (20, 4, 7, "empate"), (20, 4, 8, "")):
            self.assertEqual(self.judge("cafe de cevada", n, alone, de_cevada=times), want, (n, alone, times))

    def test_what_counts_as_something(self):
        """Uma palavra de três letras conta; um número, um tamanho ou uma marca, não."""
        self.assertEqual([self.judge(f"cafe de {x}", **{f"de_{x}": 3}) for x in ("mel", "b12", "sol", "xy")], ["sai", "", "", ""])

    def test_the_kind_in_the_middle(self):
        """A marca na frente não esconde o tipo: «Sol Abacaxi em calda» ainda espera outra loja."""
        self.swap(self.M, _kind_shapes=lambda w: (20, 5, {("de", "calda"): 6}) if w == "abacaxi" else (0, 0, {}))
        self.assertTrue(self.M.over_qualified("Abacaxi", {"nome": "Sol Abacaxi em calda"}))
        self.assertFalse(self.M.over_qualified("Abacaxi", {"nome": "Sol Abacaxi"}))
        self.assertFalse(self.M.over_qualified("", {"nome": "Sol Abacaxi em calda"}))


if __name__ == "__main__":
    unittest.main()
