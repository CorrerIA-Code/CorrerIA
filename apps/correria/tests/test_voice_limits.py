"""Os limites da voz do Home Assistant: quando a ligação caiu, onde a descrição de uma ferramenta é cortada e quem fica anotado. Dados inventados."""
import os
import unittest
import unittest.mock as mock
from types import SimpleNamespace

from tests.base import import_server, temp_folder
import_server()
from ai import house_voice as V  # noqa: E402

NOW = 1_800_000_000.0
ANA = {"id": "person.ana", "nome": "Ana"}


class TestVoice(unittest.TestCase):
    def tools(self, answer=("Duas tarefas.", False), notices=(), has_read=None):
        self.used = []
        f = {"id": "resolvia_usar_ferramenta", "nome": V.USE["nome"], "app": {"app": "resolvia", "nome": "ResolvIA"}, "grava": False, "apaga": False, "entrada": {"type": "object", "properties": {}}}
        t = V.Tools(SimpleNamespace(every_one=lambda: [f], use=lambda f, args, person, client: self.used.append(f["id"]) or answer), lambda: {"voz_fora": [], "voz_muda": False}, has_read=has_read)
        p = mock.patch.object(V.F, "check", lambda f, args, change: (args, [], list(notices)))
        p.start()
        self.addCleanup(p.stop)
        return t, f

    def test_when_the_connection_fell(self):
        now = [NOW]
        c = V.Connection(os.path.join(temp_folder(self), "voz.json"), "", "", 1, now=lambda: now[0])
        c.saw()
        for seconds, fell in ((10_800, False), (10_801, True)):  # três horas
            now[0] = NOW + seconds
            self.assertEqual((c.public_item()["ligada"], c.public_item()["caiu"]), (True, fell), seconds)

    def test_where_a_description_is_cut(self):
        for size, whole in ((10, False), (11, True)):  # a frase que não chega a um terço do teto é pouco
            first = "a" * size
            self.assertEqual(V.is_short(f"{first}. bbb bbb bbb bbb bbb bbb", 30) == first + ".", whole, size)

    def test_a_tool_of_a_module_with_the_same_name(self):
        t, f = self.tools()
        self.assertEqual(t.use(f, {"ferramenta": "outra"}, ANA, "Voz"), ("Duas tarefas.", False))
        self.assertEqual(self.used, ["resolvia_usar_ferramenta"])

    def test_who_read_it(self):
        who = []
        for person, kept in ((ANA, ANA), (None, {})):
            t, f = self.tools(has_read=lambda w, g: who.append(w["pessoa"]))
            t._use_another(f["id"], "{}", person, "Voz")
            self.assertEqual(who.pop(), kept)
        t, f = self.tools(answer=("caiu", True), has_read=lambda w, g: who.append(w))
        t._use_another(f["id"], "{}", ANA, "Voz")
        self.assertEqual(who, [], "o que não veio ninguém leu")
        t, f = self.tools()
        self.assertEqual(t._use_another(f["id"], "{}", ANA, "Voz"), ("Duas tarefas.", False), "sem quem anote")

    def test_the_warning_goes_only_with_an_answer(self):
        for answer, says in ((("Duas tarefas.", False), "Atenção: um campo sobrou.\n\nDuas tarefas."), (("caiu", True), "caiu")):
            t, f = self.tools(answer=answer, notices=["um campo sobrou"])
            self.assertEqual(t._use_another(f["id"], "{}", ANA, "Voz"), (says, answer[1]))


if __name__ == "__main__":
    unittest.main()
