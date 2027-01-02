"""Qual produto da loja é o item da lista, nos cantos: a busca solta, as palavras que as lojas usam e o limite de cada conta. Os nomes vistos são
inventados, e cada teste diz os seus."""
import importlib
import unittest
from unittest import mock

from support import clean, server


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        for short, name in (("L", "loose"), ("V", "vocabulary"), ("I", "item_name"), ("M", "match")):
            setattr(cls, short, importlib.import_module("matching." + name))

    def setUp(self):
        self.seen()

    def seen(self, *names, brands=()):
        """Os nomes que as lojas já mostraram: («nome», vezes)."""
        names = [n for name, times in names for n in [name] * times]
        self.V._vocab.update(nomes=names, set=set(names), marcas=set(brands), formas={}, mudou=False, assoc={}, stats=None)

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)


class Looser(Base):
    """O item que nada achou pelo nome inteiro."""

    def test_the_big_package_is_bigger(self):
        found = [{"nome": n, "busca_em": n, "tam": size} for n, size in (("pequeno", (.5, "L")), ("médio", (2, "L")), ("galão", (5, "L")), ("saco", (5, "kg")), ("sem tamanho", None))]
        asked = []
        self.swap(self.L.stores_direct, "search_vtex", lambda key, what, reg, n: asked.append(what) or found)
        self.swap(self.L.match, "home_list", lambda name, texts, **k: [True] * len(texts))
        have = [{"tam": (.5, "L"), "secao": "limpeza"}, {"tam": None}, {"tam": (12, "un")}, {"tam": (24, "un")}]
        self.assertEqual([c["nome"] for c in self.L._largest_items("sol", "Desinfetante Sol 500 ml", None, have)], ["médio", "galão"])
        self.assertEqual(asked, ["Desinfetante Sol 5 L"])

    def test_the_kind_goes_up_to_the_shape(self):
        self.assertEqual(self.L.core_kind("Sabão lava roupas em pó Sol 1 kg"), "Sabão lava roupas em pó")
        self.assertEqual(self.L.core_kind("Lava roupas concentrado azul em pó"), "Lava", "com quatro palavras antes, a forma já não é do tipo")

    def test_what_it_is_for(self):
        for item, words in (("Sabão em pó para lava louças", ["po", "lava", "loucas"]), ("Sabão em pó para louças", ["po", "loucas"]), ("Sabão em pó para", ["sabao", "po"])):
            self.assertEqual(self.L.kind_words(item), words)

    def test_the_brand_in_front(self):
        self.seen(brands=["omo"])
        self.assertEqual(self.L.relaxed_terms("Omo lavagem 1 kg")[0], ("Omo lavagem", ["omo"]))

    def test_up_to_two_letters_apart(self):
        for a, b, yes in (("lava", "lavar", True), ("lavar", "lava", True), ("lava", "lavado", True), ("lavado", "lava", True), ("lava", "lavagem", False), ("sol", "sola", False), ("sola", "sol", False)):
            self.assertEqual(self.L._near_match(a, [b]), yes, (a, b))

    def test_an_extract_of_something_else(self):
        self.swap(self.I, "is_kind", lambda w: w in ("tomate", "propolis"))
        self.assertTrue(self.L._other_of(["extrato", "de", "propolis"], ("extrato", "tomate")))
        self.assertFalse(self.L._other_of(["extrato", "de", "tomate"], ("extrato", "tomate")))

    def test_another_one_that_the_stores_know(self):
        """A partir de três vezes cada um; a palavra de três letras também diz qual é."""
        item = ["fralda", "geriatrica", "grande"]
        for pair, ours, others, yes in (("fralda pet", 3, 3, True), ("fralda infantil", 3, 3, True), ("fralda infantil", 2, 3, False), ("fralda infantil", 3, 2, False)):
            self.seen(("fralda geriatrica sol", ours), (pair + " lua", others))
            self.assertEqual(self.L._other_specific(item, pair.split()), yes, (pair, ours, others))
        self.assertFalse(self.L._other_specific(item, ["fralda", "de"]))

    def test_another_variety_known_five_times(self):
        for times, yes in ((5, True), (4, False)):
            self.seen(("racao pet sol", times))
            self.assertEqual(self.L._other_subtype(["racao", "umida"], ["racao", "pet", "lua"]), yes)

    def test_one_in_five_still_goes_together(self):
        item = ["macarrao", "espaguete"]
        self.seen(("macarrao instantaneo espaguete", 1), ("macarrao instantaneo sol", 4))
        self.assertFalse(self.L._other_variety(item, ["macarrao", "instantaneo"]))
        self.seen(("macarrao instantaneo espaguete", 1), ("macarrao instantaneo sol", 5))
        self.assertTrue(self.L._other_variety(item, ["macarrao", "instantaneo"]))
        self.assertFalse(self.L._other_variety(item, ["massa", "macarrao"]))

    def test_the_whole_looser_match(self):
        self.swap(self.L.match, "_without_others", lambda item, words, toks, out, names: out)
        self.assertEqual(self.L.home_loose("Sabão lava roupas", ["Sol lava roupas azul", "Sabão lava tudo"]), [True, False], "de três palavras, a primeira pode faltar")
        self.assertEqual(self.L.home_loose("Sabão roupas", ["Sol roupas"]), [False])
        for times, yes in ((5, False), (4, True)):
            self.seen(("macarrao espaguete sol", times), ("macarrao instantaneo sol", 5))
            self.assertEqual(self.L.home_loose("macarrao espaguete", ["Macarrão instantâneo espaguete"], item="Macarrão espaguete"), [yes])


class Seen(Base):
    """O que os nomes vistos ensinam: a conta só vale a partir de 200 deles, e cada limite é inclusive."""

    def many(self, total, *names, brands=()):
        """Os nomes dados e, até `total`, outros que não têm nada com eles."""
        used = sum(times for _, times in names)
        self.seen(*names, *((f"coisa{i} outra{i}", 1) for i in range(total - used)), brands=brands)

    def paper(self, total=200, others=4):
        """Três papéis macios (macia, macio, macias), todos de folha dupla, e a palavra parecida que é comprida demais para ser a mesma."""
        soft = [(f"papel {w} dupla seda mel", 1) for w in ("macia", "macio", "macias")]
        self.many(total, *soft, ("creme macieza", 20), ("dupla camada", 3), ("toalha dupla", others))
        return self.I.linked("macia")

    def test_words_that_go_together(self):
        self.assertEqual(self.paper(), {"dupla", "seda"}, "«mel» tem três letras, e «papel» é o tipo")
        self.assertEqual(self.paper(total=199), set(), "ainda são poucos nomes")
        self.assertEqual(self.paper(others=5), {"seda"}, "«dupla» passou de 1 em cada 20 nomes")

    def test_four_times_more_than_the_rest(self):
        """«Lisa» está em 10 de 200 nomes (5%) e em 3 de 15 dos de seda (20%)."""
        for silk, got in ((12, {"lisa"}), (13, set())):
            self.many(200, ("pano seda lisa", 3), ("pano seda", silk), ("toalha lisa", 7))
            self.assertEqual(self.I.linked("seda"), got)

    def test_what_opens_the_name(self):
        """«Pão» é um tipo: abre 5 nomes ou mais, e metade dos que o têm."""
        for total, first, inside, yes in ((200, 5, 5, True), (199, 5, 5, False), (200, 4, 0, False), (200, 5, 6, False)):
            self.many(total, ("pao sol", first), ("lua pao", inside))
            self.assertEqual(self.I.is_kind("pao"), yes, (total, first, inside))
        self.seen()
        self.assertFalse(self.I.is_kind("pao"))

    def test_the_word_of_the_family(self):
        """«Pão bisnaguinha» é a bisnaguinha: três vezes ou mais, e metade das vezes em que ela aparece."""
        for together, alone, yes in ((3, 3, True), (2, 0, False), (3, 4, False)):
            self.seen(("pao bisnaguinha", together), ("sol bisnaguinha", alone))
            self.assertEqual(self.I.before_of("bisnaguinha").get("pao"), together)
            self.assertEqual(self.I._family("pao", "bisnaguinha", ["padaria"]), yes, (together, alone))
        self.assertTrue(self.I._family("pao", "bisnaguinha", ["bisnaguinhas"]), "a seção da loja fala dela")

    def test_where_the_kind_is(self):
        self.swap(self.I, "is_kind", lambda w: w in ("pao", "leite"))
        for item, product, more, yes in (("bisnaguinha", ["pao", "bisnaguinhas"], {"monday": True}, True), ("bisnaguinha", ["pao", "bisnaguinhas"], {"monday": None}, False), ("leite", ["pao"], {"monday": True}, False),
                                         ("queijo", ["pao", "sol", "queijo"], {}, False), ("queijo", ["pao", "sol", "queijo"], {"items_of_kind": {"pao"}}, True)):
            self.assertEqual(self.I.head_matches(item, product, **more), yes, (item, product, more))


if __name__ == "__main__":
    unittest.main()
