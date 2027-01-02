"""Achar um item pelo nome (web/helpers/find-item.js): o índice responde o mesmo que percorrer a lista, com ela mudando no próprio lugar."""
import unittest

from page_functions import HAS_NODE, on_screen

CFG = {"lista": [{"produto": "Café Torrado 500 g"}, {"produto": "Leite Integral"}, {"produto": "Pão"}]}


@unittest.skipUnless(HAS_NODE, "precisa do Node")
class FindItem(unittest.TestCase):
    def test_the_list_changes_in_place(self):
        steps = ("""(() => { const at = (n) => itemFromList(n), out = [at('cafe torrado 500 G'), at('Arroz')];
          state.lista.push({produto: 'Arroz'}); out.push(at('arroz'));
          state.lista[0].produto = 'Chá'; out.push(at('Café Torrado 500 g'), at('chá'));
          state.lista.splice(1, 1); out.push(at('pao'), at('Leite Integral'));
          state.lista.reverse(); out.push(at('Chá')); state.lista = [{produto: 'Leite Integral'}]; out.push(at('leite integral'), at('Chá'));
          return out; })()""")
        self.assertEqual(on_screen({"cfg": CFG, "run": steps})[0], [0, -1, 3, -1, 0, 1, -1, 2, 0, -1])

    def test_the_same_answer_as_going_through_the_list(self):
        walk = ("""(() => { let seed = 7, wrong = 0; const draw = (n) => (seed = (seed * 16807) % 2147483647) % n, names = ['Café', 'cafe', 'Leite', 'PÃO', 'Arroz', '米', '🍎', ''];
          const list = []; for (let t = 0; t < 4000; t++) { const what = draw(5), i = draw(list.length || 1);
            if (what === 0) list.push({produto: names[draw(8)]}); else if (what === 1) list.splice(i, 1); else if (what === 2 && list.length) list[i].produto = names[draw(8)]; else if (what === 3 && list.length) list.splice(i, 1, {produto: names[draw(8)]});
            const name = names[draw(8)], at = list.findIndex((x) => norm(x.produto) === norm(name)), got = positionOf(list, name);
            if (got < 0 ? at >= 0 : norm(list[got].produto) !== norm(name)) wrong++; }
          return [wrong, byName(null, 'Café') === undefined]; })()""")
        self.assertEqual(on_screen({"cfg": CFG, "run": walk})[0], [0, True])


if __name__ == "__main__":
    unittest.main()
