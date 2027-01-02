"""Este nome é aquele item? A tabela dos pares certos, com as três respostas, e a tela dando a mesma que o servidor (matching/same_item.py e
web/helpers/same-item.js). Nomes inventados."""
import itertools
import json
import random
import sys
import unittest

from page_functions import HAS_NODE, on_screen
from support import APP

if APP not in sys.path:
    sys.path.insert(0, APP)
from matching import same_item  # noqa: E402
from matching.same_item import MAYBE, OTHER, SAME  # noqa: E402

PAIRS = {
    SAME: (
        ("Leite", "leite"), ("Leite 1L", "Leite 1 L"), ("Leite", "Leite integral 1 L"), ("Arroz 5 kg", "Arroz 1 kg"), ("Arroz tipo 1", "Arroz"), ("Creme de mãos", "creme para a mão 50 g"),
        ("Limões 1 kg", "Limão"), ("Pães", "Pão"), ("Pincéis", "Pincel"), ("Bananas", "Banana"), ("Ovos", "Ovo"), ("Papéis higiênicos", "Papel higiênico"), ("Vinagres", "Vinagre"),
        ("Pães franceses", "Pão francês"), ("Caracóis", "Caracol"), ("Abacaxis", "Abacaxi"), ("Caixa d’água", "Caixa d'água"), ("Caixa d’agua", "Caixa dagua"),
        ("Sabonete", "Sabonete Lume"), ("Sabão em pó", "Sabão"), ("Café em grãos", "Café"), ("Óleo", "Óleo de soja 900 ml"), ("Sal", "Sal de cozinha"), ("Vitamina C", "Vitamina C Lume 1 g"),
        ("Fralda", "Fralda P"), ("Fralda Lume P 80 unidades", "Fralda P"), ("Dipirona", "Dipirona 500 mg"), ("Vitamina D 1.000 UI", "Vitamina D 1000 UI"), ("Leite", "Leite sem lactose"),
        ("Bolo c/ cobertura", "Bolo com cobertura"), ("Manteiga s/ sal", "Manteiga sem sal"), ("Lápis de cor 24", "Lápis de cor"), ("Fita crepe 18 mm x 50 m", "Fita crepe"),
        ("Papel higiênico 12 rolos", "Papel higiênico"), ("Leite zero lactose", "Leite sem lactose"), ("Shampoo 3 em 1 Aurora", "Shampoo Aurora")),
    MAYBE: (
        ("Leite", "Leite de coco"), ("Leite", "Leite condensado"), ("Leite", "Leite em pó"), ("Pão", "Pão de queijo"), ("Água", "Água sanitária"), ("Óleo", "Óleo de motor"),
        ("Alho", "Alho poró"), ("Creme", "Creme de leite"), ("Vitamina", "Vitamina D"), ("Papel", "Papel toalha"), ("Batata", "Batata palha"), ("Álcool", "Álcool em gel"),
        ("Caneta para lousa", "Caneta"), ("Filtro", "Filtro de papel"), ("Filtro de papel 103", "Filtro de papel 102"), ("Café", "Café com leite"), ("Sabão líquido", "Sabão líquido de coco"),
        ("Arroz", "Arroz e feijão"), ("Vitamina A", "Vitamina A e D"), ("Lume detergente", "Detergente Lume")),
    OTHER: (
        ("Vitamina C", "Vitamina D"), ("Vitamina E", "Vitamina C 1 g"), ("Vitamina A", "Vitamina E"), ("Fralda P", "Fralda G"), ("Fralda Lume P", "Fralda Lume G 80 un"), ("Fralda XG", "Fralda G"),
        ("Sal", "Salame"), ("Sal", "Salsicha"), ("Leite", "Leiteira"), ("Café", "Moedor de café"), ("Queijo", "Pão de queijo"), ("Leite de coco", "Leite integral"), ("Creme dental", "Creme de leite"),
        ("Dipirona 500 mg", "Dipirona 1000 mg"), ("Dipirona 7,5 mg", "Dipirona 75 mg"), ("Manteiga com sal", "Manteiga sem sal"), ("Leite sem lactose", "Leite com lactose"),
        ("Vitamina B12", "Vitamina B6"), ("Pilha AA", "Pilha AAA"), ("Pilha C", "Pilha D"), ("500 g", "Arroz 500 g"), ("de", "Pão de queijo"), ("", "Leite"), ("", "")),
}


class SameItem(unittest.TestCase):
    def test_a_tabela_dos_pares_certos(self):
        for answer, pairs in PAIRS.items():
            for a, b in pairs:
                self.assertEqual(same_item.compare(a, b), answer, (a, b))
                self.assertEqual(same_item.compare(b, a), answer, (b, a, "na outra ordem"))

    def test_entre_varios(self):
        names = ["Leite de coco", "Leite integral 1 L", "Leite", "Pão de queijo", "Vitamina D"]
        self.assertEqual(same_item.closest("leites", names), "Leite")
        self.assertEqual(same_item.closest("Leite integral Lume", names), "Leite integral 1 L")
        self.assertIsNone(same_item.closest("Vitamina C", names))
        self.assertIsNone(same_item.closest("Pão", names))
        self.assertEqual(same_item.resembling("Pão", names), "Pão de queijo", "para perguntar, o que só pode ser também serve")
        self.assertEqual(same_item.find("queijo", names), (MAYBE, [3]), "um pedaço do nome só serve para perguntar")
        self.assertEqual(same_item.find("Sal", ["Salame"]), (OTHER, []))

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_a_tela_responde_igual_ao_servidor(self):
        drawn = random.Random(7)
        kinds = ["Leite", "Pães", "Vitamina", "Fraldas", "Óleo", "Sabão", "Água", "Papéis", "Pilha", "Café", "Creme", "Manteiga", "Limões", "молоко", "牛乳", "🍕"]
        more = ["de coco", "integral", "C", "D", "E", "e", "a", "P", "G", "XG", "AA", "em pó", "em gel", "c/ sal", "s/ sal", "sem sal", "zero", "zero lactose", "p/ mãos", "para a mão", "1 L", "1,5L",
                "500 mg", "1.000 UI", "12x350ml", "18 mm x 50 m", "nº 8", "nº8", "103", "9V", "3 em 1", "d’água", "d'água", "higiênicos", "franceses", "Lume", "LUME®", "tipo 1", "condensado", "de soja", "ou chá",
                "c", "x", "n", "– promoção", "50% cacau", "½ kg", "5 л"]
        names = [n for pairs in PAIRS.values() for pair in pairs for n in pair]
        names += [" ".join([drawn.choice(kinds), *drawn.sample(more, drawn.randint(0, 3))]) for _ in range(500)]
        pairs = [p for group in PAIRS.values() for p in group] + [(drawn.choice(names), drawn.choice(names)) for _ in range(1500)]
        pairs += list(itertools.product(names[-14:], names[-14:]))
        lists = [(drawn.choice(names), drawn.sample(names, 12)) for _ in range(150)]
        house = {"cfg": {"lista": []}}
        run = lambda what: on_screen({**house, "run": what})[0]  # noqa: E731
        screen = run(f"{json.dumps(pairs)}.map(function(p){{ return compareNames(p[0], p[1]); }})")
        for (a, b), answer in zip(pairs, screen, strict=True):
            self.assertEqual(answer, same_item.compare(a, b), (a, b))
        near = run(f"{json.dumps(lists)}.map(function(x){{ return [closestName(x[0], x[1]), resemblingName(x[0], x[1])]; }})")
        for (name, among), answer in zip(lists, near, strict=True):
            self.assertEqual(answer, [same_item.closest(name, among), same_item.resembling(name, among)], (name, among))


if __name__ == "__main__":
    unittest.main()
