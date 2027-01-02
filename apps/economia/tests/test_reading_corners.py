"""O que se lê de uma foto ou de um texto colado, nos cantos: o texto comprido em pedaços, a foto grande e o nome de duas letras. E a tabela das lojas com um
erro. Casa inventada (Ana, Beto)."""
import base64
import copy
import importlib
import unittest
from unittest import mock

from support import category, clean, server


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.R, cls.T = importlib.import_module("ai.reading"), importlib.import_module("stores.store_list")

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)


class Reading(Base):
    def parts(self, text, chars=10, lines=3):
        self.swap(self.R, "PART_CHARS", chars)
        self.swap(self.R, "PART_LINES", lines)
        return self.R.text_parts(text)

    def test_in_whole_lines(self):
        """Num pedaço de 10 letras cabem «abcd» e «efghi», com a quebra entre elas; mais uma letra, e vão separadas."""
        for text, got in (("abcd\nefghi", ["abcd\nefghi"]), ("abcd\nefghij", ["abcd", "efghij"]), ("ab\ncd\nefg\nh", ["ab\ncd\nefg", "h"]), ("a\nb\nc\nd", ["a\nb\nc", "d"]), ("\n \n", [])):
            self.assertEqual(self.parts(text), got, text)

    def test_a_line_that_does_not_fit(self):
        for text, got in (("abcd efghi", ["abcd efghi"]), ("abcd efghij", ["abcd", "efghij"]), ("a bcdefghijklm", ["a", "bcdefghijk", "lm"])):
            self.assertEqual(self.parts(text), got, text)

    def test_the_text_between_quotes(self):
        said = self.R.reading_instructions("Leite e pão", 0, {"lista": [{"produto": "Café"}]})
        self.assertIn('\nTexto:\n"""Leite e pão"""\n', said)
        self.assertNotIn('""""', said)
        self.assertIn("Itens que já estão na lista: Café.", said)
        self.assertTrue(self.R.invoice_instructions(n=1).startswith("A imagem em anexo é uma nota"))
        self.assertTrue(self.R.invoice_instructions(n=2).startswith("As 2 imagens em anexo são partes"))

    def read(self, answer, kind="lista", count=1):
        job = self.R.assistant_files._new_reading()
        self.swap(self.R.requests, "call_ai_task", lambda *a, **k: answer)
        self.R.read_list(job, [(b"x", "image/jpeg")] * count, "", kind)
        return self.R.state.READINGS[job]

    def test_what_was_read(self):
        self.S.write_config({"lista": []})
        got = self.read({"itens": [{"produto": "Pó"}, {"produto": "x"}, "torto", {"produto": "pó"}, {"produto": "Leite", "quantidade": "2"}]})
        self.assertEqual([i["produto"] for i in got["itens"]], ["Pó", "Leite"])
        self.assertTrue(self.log[-1].endswith(": 2 item(ns)"))

    def test_the_coupons(self):
        cat = category("mercados", [("merc-sol", "Mercado Sol", 1)])
        cat["redes"].append("estragada")
        self.S.write_json(self.S.OFFERS, {"categorias": [cat]})
        got = self.read({"cupons": [{"loja": "Mercado Sol", "beneficio": "R$ 10"}]}, "cupons")
        self.assertEqual((got["status"], got["cupons"]), ("pronto", [{"loja": "Mercado Sol", "beneficio": "R$ 10", "rede": "merc-sol"}]))
        self.assertTrue(self.log[-1].endswith(": 1 cupom(ns)"))

    def test_up_to_six_megabytes(self):
        """A foto maior não vai para a IA; sem nenhuma que sirva, nada começa."""
        began = []
        self.swap(self.R.threading, "Thread", lambda target, args, daemon: mock.Mock(start=lambda: began.append(len(args[1]))))
        photo = lambda size: "data:image/jpeg;base64," + base64.b64encode(b"x" * size).decode()  # noqa: E731
        most = 6 * 1024 * 1024
        for start, more in ((self.R.reading_starts, {}), (self.R.flyer_starts, {"loja": "Sol"})):
            self.assertTrue(start({"imagens": [photo(most), photo(most + 1)], **more}))
            self.assertEqual(began.pop(), 1)
            self.assertIsNone(start({"imagens": [photo(most + 1)], **more}))

    def test_a_flyer_in_many_photos(self):
        """Sete fotos vão em dois pedidos, e a tela conta até as sete."""
        seen, blended = [], []
        job = self.R.assistant_files._new_reading()
        self.swap(self.R.requests, "call_ai_task", lambda *a, files, **k: seen.append((len(files), self.R.state.READINGS[job].get("partes"))) or {"ofertas": [{"produto": "Café", "preco": 10}]})
        self.swap(self.R.store_site, "flyer_instructions", lambda *a: "")
        self.swap(self.R.merge, "blend_result", lambda result, cfg, **k: blended.extend(result))
        real = self.R.store_site.flyer_raw
        self.swap(self.R.store_site, "flyer_raw", lambda store, r: {**real(store, r), "lojas": [{"rede": "Sol", "fontes": ["Site"], "distancia_km": 1}]})
        most = self.R.PHOTOS_A_REQUEST
        self.R.read_flyer_photos(job, [(b"x", "image/jpeg")] * (most + 1), {"nome": "Sol", "site": None, "categoria": "mercados"})
        self.assertEqual(seen, [(most, None), (1, [most, most + 1])])
        self.assertEqual(self.R.state.READINGS[job]["partes"], [most + 1, most + 1])
        self.assertEqual(blended[0][0]["lojas"][0]["fontes"], ["Encarte", "Site"])


class StoreTable(Base):
    """A tabela das lojas que o robô mantém: a errada não entra, e a mínima vale."""

    def check(self, change=None):
        data = copy.deepcopy(self.T.bundled("stores"))
        data["lojas"] = [s for s in data["lojas"] if s["id"] in self.T.IN_CODE]
        data["clubes"] = []
        if change:
            change(data)
        self.T.check_table(data)

    def test_what_is_enough(self):
        """Só as lojas que o código cita, um nome de uma letra, um apelido de 40 e todas as redes que cabem."""
        most, name = self.T.MAX_ROWS, "a" * self.T.MAX_NAME
        chain = lambda i, **more: {"nome": f"Rede {i}", "site": "https://rede.example", **more}  # noqa: E731
        self.check()
        self.check(lambda d: d["lojas"][0].update(nome="X", apelidos=[name]))
        self.check(lambda d: d.update(clubes=[{"id": f"clube{i}", "nome": "Clube", "loja": d["lojas"][0]["id"]} for i in range(most)]))
        self.check(lambda d: d.update(redes=[chain(i) for i in range(self.T.MAX_CHAINS)]))
        self.check(lambda d: d.update(redes=[{"nome": "X", "site": "https://rede.example", "apelidos": [name]}]))

    def test_what_is_refused(self):
        good = {"nome": "Rede", "site": "https://rede.example"}
        for error, change in (("as redes: a forma", {"redes": 5}), ("as redes: None", {"redes": [{**good, "nome": None}]}), ("as redes: Rede", {"redes": [{**good, "apelidos": ["Sol!"]}]}), ("as redes: Rede", {"redes": [{**good, "apelidos": [5]}]}),
                              ("as lojas: laboratorios", {"laboratorios": {"sol": "Sol!"}}), ("as lojas: laboratorios", {"laboratorios": {"sol": 5}})):
            with self.assertRaisesRegex(ValueError, "^" + error):
                self.check(lambda d, change=change: d.update(change))


if __name__ == "__main__":
    unittest.main()
