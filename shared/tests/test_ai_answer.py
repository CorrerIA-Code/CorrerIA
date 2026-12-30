"""A resposta da IA em JSON (python/ai_answer.py): com texto em volta, com defeito e com os argumentos dentro de um texto."""
import unittest

from shared.ai_answer import arguments_of, extract_json


class AiAnswerTest(unittest.TestCase):
    def test_the_json_wherever_it_is(self):
        for said, expected in (({"a": 1}, {"a": 1}), ('{"resposta": "oi"}', {"resposta": "oi"}), ('```json\n{"resposta": "oi"}\n```', {"resposta": "oi"}), ('Claro! {"resposta": "oi"} Até mais', {"resposta": "oi"}),
                               ('{"resposta": "uma\nduas"}', {"resposta": "uma\nduas"}), ("só texto", {"resposta": "só texto"}), ("[1, 2]", {"resposta": "[1, 2]"}), (None, {"resposta": ""})):
            with self.subTest(said=said):
                self.assertEqual(extract_json(said), expected)

    def test_a_broken_json_still_gives_a_clean_answer(self):
        self.assertEqual(extract_json('{"resposta": "Disse \\"oi\\" e\\nfoi "embora", "chamar": []}'), {"resposta": 'Disse "oi" e\nfoi "embora'})
        self.assertEqual(extract_json('{"chamar": [], "resposta": "Tem 1 tarefa'), {"resposta": "Tem 1 tarefa"})

    def test_the_arguments_as_an_object(self):
        for said, expected in (({"a": 1}, {"a": 1}), ('{"a": 1}', {"a": 1}), ({"json": '{"a": 1}'}, {"a": 1}), ('{"json": {"a": 1}}', {"a": 1}), ({"json": 5}, {"json": 5}), ("", {}), ("{", {}), ("[1]", {}), (None, {})):
            with self.subTest(said=said):
                self.assertEqual(arguments_of(said), expected)


if __name__ == "__main__":
    unittest.main()
