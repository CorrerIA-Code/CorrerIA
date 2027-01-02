"""A comparação pelo sentido nos cantos: quem passa para ela, as medidas no limite e a espera depois de uma recusa. Nomes inventados, e as distâncias
também."""
import importlib
import unittest
from unittest import mock

from support import clean, server

LIMITS = {"aceita": .8, "recusa": .5, "margem": .125}


class Meaning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.M = importlib.import_module("ai.meaning")

    def setUp(self):
        self.swap(self.M, "measures", lambda: LIMITS)
        self.swap(self.M.embeddings, "cosine", lambda a, b: self.near.get((a, b), self.near.get((b, a), 0)))
        self.swap(self.M, "_SEMANTIC", {"espera_ate": 0.0, "erro": None, "medidas": None})

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def compare(self, item, names, matches, near, rivals=(), without=()):
        """O vetor de cada nome é o próprio nome, e `near` diz o quanto dois se parecem."""
        self.near, self.asked = {tuple(self.M.embeddings.clean_text(x) for x in k): v for k, v in near.items()}, []

        def vectors(texts):
            self.asked.extend(texts)
            return {self.M.embeddings.clean_text(t): self.M.embeddings.clean_text(t) for t in texts if t not in without}
        return self.M._by_meaning(item, names, matches, vectors, rivals)

    def test_who_is_compared(self):
        """Todas as palavras do tipo no nome, ou as letras já batendo; o resto nem vai para a pergunta."""
        names = ["Sabão em pó Sol", "Sabão líquido Sol", "Omo lavagem", "Lava tudo", "Detergente"]
        got = self.compare("Sabão em pó", names, [False, False, True, "parecido", False], {("Sabão em pó", "Sabão em pó Sol"): .9})
        self.assertEqual(self.asked, ["Sabão em pó", "Sabão em pó Sol", "Omo lavagem", "Lava tudo"])
        self.assertEqual(got, [True, False, False, False, False])

    def test_right_on_the_measure(self):
        """A medida certa já é certeza; a margem também; e no limite da recusa as letras ainda valem."""
        item, names = "Café", ["Café A", "Café B", "Café C", "Café D"]
        near = {(item, "Café A"): .8, (item, "Café B"): .5, (item, "Café C"): .49, (item, "Café D"): .79}
        self.assertEqual(self.compare(item, names, ["x", "x", "x", "x"], near), [True, "x", False, "x"])
        near = {(item, "Café A"): .875, ("Chá", "Café A"): .75, (item, "Café B"): .875, ("Chá", "Café B"): .76}
        self.assertEqual(self.compare(item, names[:2], ["x", "x"], near, rivals=["Chá", "café"]), [True, "x"])

    def test_a_name_without_its_vector(self):
        near = {("Café", "Café A"): .9}
        self.assertEqual(self.compare("Café", ["Café A", "Café B"], ["x", "x"], near, without=["Café B"]), [True, "x"])
        self.assertEqual(self.compare("Café", ["Café A"], ["x"], near, without=["Café"]), ["x"])

    def best(self, *near):
        names = [f"Café {i}" for i in range(len(near))]
        clean_text = self.M.embeddings.clean_text
        self.near = {(clean_text("Café"), clean_text(n)): v for n, v in zip(names, near)}
        self.swap(self.M, "semantic_mode", lambda cfg: "correria")
        self.swap(self.M, "semantic_vectors", lambda cfg, texts: {clean_text(t): clean_text(t) for t in texts})
        return self.M._best_by_meaning({}, "Café", list(enumerate(names)))

    def test_the_best_of_them(self):
        for near, chosen in (((.8,), 0), ((.79,), None), ((.75, .875), 1), ((.76, .875), None), ((), None)):
            self.assertEqual(self.best(*near), chosen, near)

    def ask(self, answer, mode="correria"):
        used, asked = [], []
        self.swap(self.M.usage, "records_usage", lambda *a: used.append((a[2], a[5] >= 0 and a[5] < 60, a[6])))
        self.swap(self.M, "hub_semantic", lambda: {"embeddings": {}})

        def vectors(texts, ask_for, cache, model, size):
            asked.append(texts)
            return ask_for(texts)[1]
        self.swap(self.M.embeddings, "vectors", vectors)
        self.swap(self.M.embeddings, "via_correria", answer)
        self.swap(self.M.model_lifecycle, "measures", lambda model: LIMITS)
        return self.M.semantic_vectors({}, ["Café", "Chá"], mode), used, asked

    def test_what_is_counted(self):
        self.assertEqual(self.ask(lambda *a: ("modelo", {"cafe": 1})), ({"cafe": 1}, [(7, True, "ok")], [["Café", "Chá"]]))
        for code, how in ((429, "cota"), (500, "erro")):
            error = self.M.embeddings.SemanticError("caiu")
            error.code, error.waits = code, 0
            self.assertEqual(self.ask(mock.Mock(side_effect=error))[:2], (None, [(7, True, how)]))

    def test_waiting_after_a_refusal(self):
        now = [1000.0]
        self.swap(self.M.time, "time", lambda: now[0])
        error = self.M.embeddings.SemanticError("espere")
        error.code, error.waits = 429, 600
        self.ask(mock.Mock(side_effect=error))
        for later, asks in ((1, 0), (599, 0), (601, 1)):
            now[0] = 1000.0 + later
            self.assertEqual(len(self.ask(lambda *a: ("modelo", {}))[2]), asks)
        self.swap(self.M, "semantic_mode", lambda cfg: "")
        self.assertEqual(self.ask(lambda *a: ("modelo", {}), mode=None)[2], [], "desligado, ninguém pergunta")

    def test_what_to_turn_on(self):
        """Falta ligar o CorrerIA aqui, ou ele não está instalado; com ele, falta dividir a chave lá."""
        for enabled, there, central, said in ((True, True, {}, self.M.ENABLE_IN_CORRERIA), (False, True, {}, self.M.ENABLE_CORRERIA_HERE), (True, False, {}, self.M.ENABLE_CORRERIA_HERE), (True, True, {"x": 1}, "")):
            self.swap(self.M.correria, "correria_is_enabled", lambda cfg, enabled=enabled: enabled)
            self.swap(self.M.settings, "CORRERIA_FILE", self.S.DATA if there else self.S.DATA + "/nao-existe")
            self.assertEqual(self.M._hub_reason({}, central), said)


if __name__ == "__main__":
    unittest.main()
