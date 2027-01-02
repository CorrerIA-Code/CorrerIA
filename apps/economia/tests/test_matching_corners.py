"""Qual produto da loja é o item da lista, nos cantos: a busca solta, as palavras que as lojas usam e o limite de cada conta. Os nomes vistos são
inventados, e cada teste diz os seus."""
import importlib
import os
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


class Suggested(Base):
    """O que aparece ao digitar: só o que se viu duas vezes, sem marca, e a lista pronta depois."""

    def setUp(self):
        super().setUp()
        self.G, self.ready = importlib.import_module("matching.suggestions"), []
        self.real = self.G.common_items
        self.swap(self.G, "common_items", lambda: self.ready)

    def typed(self, q, *names, brands=()):
        self.seen(*names, brands=brands)
        return self.G.name_suggestions(q)

    def test_in_the_middle_of_the_name(self):
        """Uma palavra de quatro letras já procura no meio; a marca, na frente ou no caminho, não deixa."""
        self.assertEqual(self.typed("coco", ("doce de coco", 2), ("bala coco", 1), ("rex doce coco", 2), ("bolo rex coco", 2), brands=["rex"]), ["Doce de coco"])
        self.assertEqual(self.typed("coc", ("doce de coco", 2)), [])

    def test_a_brand_of_many_words(self):
        line = ["arroz", "casa", "da", "ana", "branco"]
        for brand, yes in (("casa", True), ("casa da", True), ("casa da ana", True), ("arroz casa", False), ("ana", False)):
            self.assertEqual(self.G._brand_in(line, 1, {brand}), yes, brand)

    def test_with_words_skipped(self):
        """«Sem» e «zero» dizem o mesmo; o leite com lactose não serve."""
        self.assertEqual(self.typed("leite sem lac", ("leite uht integral zero lactose", 2), ("leite uht com lactase", 2)), ["Leite sem lactose"])
        self.assertEqual(self.typed("leite sem lac", ("leite uht zero lactose", 1)), [], "visto uma vez só")

    def test_completing_what_is_typed(self):
        self.assertEqual(self.typed("sabao p", ("sabao po", 2), ("sabao pasta", 1)), ["Sabao pó"])
        self.assertEqual(self.typed("sabao po ros", ("sabao po", 2), ("sabao po rosa", 2), ("sabao gel rosa", 2)), ["Sabao pó rosa"])
        self.assertEqual(self.typed("pe", ("pe porco", 2)), ["Pé porco"])
        self.assertEqual(self.typed("p", ("pe porco", 2)), [])

    def test_a_word_that_does_not_close(self):
        """Uma palavra de ligação no fim não fecha o nome, nem três delas seguidas."""
        self.assertEqual(self.typed("arroz", ("arroz tipo", 2)), [])
        self.assertEqual(self.typed("doce", ("doce de do da leite", 2)), [])
        self.assertEqual(self.typed("doce", ("doce de leite sol", 2)), ["Doce de leite"])

    def test_the_ready_list(self):
        """Com duas letras, só o que começa por elas; com duas palavras, também o que as tem no meio."""
        self.ready = [("creme dental", "Creme dental", False), ("denis", "Denis", True), ("dente de alho", "Dente de alho", False), ("sal", "Sal", False)]
        for q, got in (("de", ["Dente de alho", "Denis"]), ("den", ["Dente de alho", "Denis", "Creme dental"]), ("cr d", ["Creme dental"]), ("al", [])):
            self.assertEqual(self.G.name_suggestions(q), got, q)

    def test_the_file_of_the_ready_list(self):
        file = os.path.join(self.S.DATA, "prontos.txt")
        with open(file, "w", encoding="utf-8") as f:
            f.write("# Mercearia\nCafé\n\n---\n# Marcas · Café\nRex café\n")
        with mock.patch.object(self.G, "ITEMS_FILE", file), mock.patch.object(self.G, "_items", {"arq": None, "lista": []}):
            self.assertEqual(self.real(), [("cafe", "Café", False), ("rex cafe", "Rex café", True)])


class Words(Base):
    """O vocabulário das lojas e a correção do que se digitou errado."""

    def test_two_sides_of_the_or(self):
        self.assertEqual(self.V.alternatives("Coxinha da asa ou asinha"), ["Coxinha da asa", "asinha"])
        self.assertEqual(self.V.alternatives("de ou Café"), ["de ou Café"])

    def test_what_is_learned(self):
        self.seen()
        self.V.learn_names(["Café Sol 500 g", "Arroz", "cafe lua"], ["OK", "x", "Casa da Ana", "Casa da Ana Beto"])
        self.assertEqual((self.V._vocab["nomes"], self.V._vocab["marcas"], self.V._vocab["formas"]), (["cafe sol", "cafe lua"], {"ok", "casa da ana"}, {"cafe": "café"}))
        self.assertEqual(self.V.stats_vocab(), ({"cafe": 2, "sol": 1, "lua": 1}, {"cafe": 2}))
        self.V.write_vocab()
        self.V._vocab.update(nomes=None, formas={})
        self.assertEqual(self.V.vocab()["formas"], {"cafe": "café"}, "com o acento, também depois de abrir de novo")

    def test_how_far_apart(self):
        for a, b, n in (("", "ab", 2), ("cafee", "cafe", 1), ("cafe", "cafee", 1), ("limpeza", "lompeza", 1), ("acfe", "cafe", 1), ("caef", "cafe", 1), ("arroz", "arroz", 0)):
            self.assertEqual(self.V._distance(a, b), n, (a, b))
        self.assertEqual(self.V._distance("abcd", "wxyz", 4), 4)

    def fixed(self, word, *names, total=150):
        used = sum(n for _, n in names)
        self.seen(*names, *((f"{'abcdefghij'[i // 10 % 10]}{'klmnopqrst'[i % 10]}{i // 100}x zz{i}", 1) for i in range(total - used)))
        return self.V.fix_word(word)

    def test_a_word_typed_wrong(self):
        """A partir de 150 nomes vistos, palavra de quatro letras ou mais, e só para uma que duas lojas usam."""
        self.assertEqual(self.fixed("cafw", ("cafe sol", 2)), "cafe")
        self.assertIsNone(self.fixed("cafw", ("cafe sol", 2), total=149))
        self.assertIsNone(self.fixed("caf", ("cafe sol", 2)))
        self.assertIsNone(self.fixed("cafw", ("cafe sol", 1)))
        self.assertEqual(self.fixed("soll", ("cafe sol", 2)), "sol")
        self.assertIsNone(self.fixed("aroxz", ("arroz sol", 2)), "com cinco letras, um erro só")
        self.assertEqual(self.fixed("fejxao", ("feijao sol", 2)), "feijao", "com seis, dois")

    def test_the_small_words_stay(self):
        self.fixed("x", ("pano sol", 2), ("parar mesa", 2))
        self.assertIsNone(self.V.fix_text("Pano para mesa"))
        self.assertEqual(self.V.fix_text("Pano para masa"), "Pano para mesa")


class NameSize(Base):
    """O tamanho escrito no nome: o Leve só multiplica o que ainda não foi multiplicado, e a conta de um não é conta."""

    def test_the_size_in_the_name(self):
        size = importlib.import_module("matching.size").name_size
        for name, total in (("Café 500g Leve 2 Pague 1", (1, "kg")), ("Caixa com 1 un 500g Leve 3 Pague 2", (1.5, "kg")), ("Café 1x500g Leve 3 Pague 2", (1.5, "kg")), ("Café 500g c/ 1 Leve 3 Pague 2", (1.5, "kg")),
                            ("Caixa com 2 un 500g Leve 3 Pague 2", (1, "kg")), ("Papel 30m 1 rolo Leve 3 Pague 2", (90, "m")), ("Papel 30m 2 rolos", (60, "m")), ("Caixa de Leite Integral 1 L Tampa 12 Unidades", (12, "L")), ("Café 0 g", None)):
            self.assertEqual(size(name), total, name)


class Sections(Base):
    """A seção onde a loja põe o produto: a do item, a de bicho e a que mais se repete."""

    def setUp(self):
        super().setUp()
        self.C = importlib.import_module("matching.sections")

    def test_the_section_speaks_of_it(self):
        for item, section, yes in (("Carne bovina", "acougue/bovinos", True), ("Cereais", "frutas/cerejas", False), ("Cereais", "mercearia/cereal", True), ("Sal", "sal grosso", False)):
            self.assertEqual(self.C.related_section(item, section), yes, (item, section))

    def test_without_knowing_what_the_item_is(self):
        pet = sorted(self.C.PET_SECTIONS)[0]
        for kind, section, out in ((None, pet, False), ("mercados", pet, True), ("petshops", pet, False), ("mercados", "", False)):
            self.assertEqual(self.C.outside_section(section, kind, "mercados"), out)
        self.assertEqual(self.C.item_category("Ração", {}, {"mercados": ["sol"]}, [pet, "mercearia"]), "petshops", "metade dos achados já diz")
        self.assertEqual(self.C.item_category("Ração", {}, {"mercados": ["sol"]}, [pet, "mercearia", "mercearia"]), "mercados")

    def test_only_the_same_section(self):
        """O casado com certeza e o do código de barras ficam, estejam onde estiverem."""
        row = lambda n, section, ean="": {"nome": n, "busca_em": n, "secao": section, "ean": ean}  # noqa: E731
        sure, known, other, loose = row("Café Sol", "bebidas/cafes"), row("Torrado", "ofertas/x", "1"), row("Cafeteira", "casa/eletro"), row("Café solto", "")
        self.swap(self.C, "item_sections", lambda item, store, firm: {"mercearia/cafes"})
        self.swap(self.I, "combines", lambda item, product: product == "Café Sol")
        self.log.clear()
        ok, _ = self.C.filter_section("Café", "sol", [sure, known, other, loose], {"1"})
        self.assertEqual(ok, [sure, known, loose])
        self.assertIn("seção da loja: 1 produto(s) de outra seção fora de 'Café' (casa/eletro)", self.log[-1])
        self.log.clear()
        self.assertEqual(self.C.filter_section("Café", "sol", [sure, loose], set())[0], [sure, loose])
        self.assertEqual(self.log, [])

    def test_the_likes_of_it(self):
        """A seção e a medida que mais se repetem; quando o caminho dela não abre, a busca é pelo nome dela."""
        row = lambda link, section, name, size: {"link": link, "secao": section, "secao_nome": name, "tam": size, "nome": link, "preco": 5}  # noqa: E731
        cand = [row("a", "ofertas/hoje", "Hoje", (1, "un")), row("b", "acougue/aves", "Aves", (1, "kg")), row("c", "acougue/aves", "Aves", (2, "kg"))]
        asked = []
        self.swap(self.C.stores_direct, "search_vtex", lambda key, what, region, n, facets=None: asked.append((what, facets)) or ([] if facets else [row("d", "acougue/aves", "Aves", (1, "kg")), row("e", "acougue/aves", "Aves", (1, "L"))]))
        self.assertEqual([p["link"] for p in self.C.vtex_similar("sol", None, "Frango", cand)], ["d"], "só o que também é por quilo")
        self.assertEqual(asked, [("", "category-1/acougue/category-2/aves"), ("Aves", None)])


if __name__ == "__main__":
    unittest.main()
