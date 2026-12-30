"""A tabela dos sites de folhetos: a boa entra, cada tipo de ruim é recusado, e uma lista nova vale sem reiniciar."""
import copy
import unittest

from support import servidor

S, _, _ = servidor()
F = S.flyer_sites


class FlyerSites(unittest.TestCase):
    def setUp(self):
        self.data = copy.deepcopy(S.TABLES.data(F.TABLE))
        self.addCleanup(F.use_table, S.TABLES.data(F.TABLE))

    def test_the_bundled_one(self):
        F.check_table(self.data)
        self.assertEqual({a["leitor"] for a in F.AGREGADORES}, F.READERS)
        self.assertTrue(all(set(s) == {"nome", "site"} for s in F.for_screen()))

    def test_what_is_refused(self):
        for bad in (None, {}, {"sites": []}, {"sites": "x"}, {"sites": ["x"]}, {"sites": [self.data["sites"][0]] * 2}):
            with self.subTest(bad), self.assertRaises(ValueError):
                F.check_table(bad)
        for change in ({"site": "http://www.exemplo.com"}, {"site": "https://www.exemplo.com/pasta"}, {"site": "https://ana@www.exemplo.com"}, {"loja": "/{}/{}/"}, {"loja": "sem-barra-{}"}, {"loja": "/loja/"}, {"loja": "/../{}"},
                       {"nomes": []}, {"nomes": ["loja"]}, {"nomes": ["{}?x=1"]}, {"imagens": []}, {"imagens": ["https://img.exemplo.com"]}, {"imagens": ["*.exemplo.com"]}, {"pasta": "imagens"}, {"pasta": "/a/../b/"},
                       {"tamanhos": ["1/2"]}, {"exemplo": ""}, {"exemplo": "../sair"}, {"leitor": ""}, {"nome": " "}, {"id": "Não"}):
            with self.subTest(change), self.assertRaises(ValueError):
                F.check_table({"sites": [{**self.data["sites"][0], **change}]})

    def test_a_new_list_without_restarting(self):
        new = {**self.data["sites"][0], "id": "exemplo", "nome": "Exemplo", "site": "https://www.exemplo.com.br"}
        later = {**new, "id": "futuro", "leitor": "leitordofuturo"}
        F.check_table({"sites": [new, later]})
        F.use_table({"sites": [new, later]})
        self.assertEqual(F.for_screen(), [{"nome": "Exemplo", "site": "https://www.exemplo.com.br"}], "o leitor que este módulo não conhece fica de fora")

    def test_only_links_of_the_same_site(self):
        site, page = F.AGREGADORES[0], "https://www.kimbino.com.br/solaris/"
        text = '<a href="/solaris/ofertas-1234567/">x</a><a href="https://outro.exemplo/solaris/ofertas-7654321/">y</a>'
        self.assertEqual([f["id"] for f in S.folhetos_da_pagina(site, page, text)], ["kimbino:1234567"])
        self.assertTrue(F.is_image_host("https://na.leafletscdn.com/data/1/2/3.jpg", site))
        for bad in ("https://leafletscdn.com.exemplo.org/data/1/2/3.jpg", "https://exemplo.org/leafletscdn.com/data/1/2/3.jpg", "https://meuleafletscdn.com/data/1/2/3.jpg"):
            self.assertFalse(F.is_image_host(bad, site), bad)


if __name__ == "__main__":
    unittest.main()
