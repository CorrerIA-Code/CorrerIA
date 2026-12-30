"""A frase de para onde vai o áudio do Falar: a tabela conferida, a que o CorrerIA manda no central.json e a que veio com o módulo."""
import json
import os
import tempfile
import unittest

from shared import central_ai, speech_privacy


class SpeechPrivacyTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = os.path.join(folder.name, "central.json")

    def options(self, *voices, **more):
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump({"url": "http://127.0.0.1:1", **({"falas": {"rota": "/fala", "ia": list(voices)}} if voices else {}), **more}, f)
        house = [{"id": "stt.casa", "nome": "Fala da casa"}, {"id": "correria.gemini", "nome": "Gemini"}, {"id": "correria.chatgpt", "nome": "ChatGPT"}]
        return [o.get("aviso", "") for o in central_ai.with_notice(self.file, house)]

    def test_the_one_that_the_correria_sends(self):
        bundled = speech_privacy.notice("correria.gemini")
        self.assertTrue(bundled.startswith("O áudio vai para o Google."))
        self.assertEqual(self.options({"id": "correria.gemini", "aviso": "O áudio vai para outro lugar."}, {"id": "correria.chatgpt"}), ["", "O áudio vai para outro lugar.", "O áudio vai para a OpenAI."])
        for bad in ("<img src=x onerror=alert(1)>", 3, "curta", "x" * 300, "com\nquebra de linha"):
            self.assertEqual(self.options({"id": "correria.gemini", "aviso": bad})[1], bundled)
        self.assertEqual(self.options(transcrever={"rota": "/fala"})[1], bundled, "o CorrerIA de antes das falas")
        self.assertEqual(self.options(), ["", "", ""], "sem nenhuma chave lá")

    def test_the_table(self):
        good = {"gemini": "O áudio vai para o Google.", "chatgpt": "O áudio vai para a OpenAI."}
        speech_privacy.check_table(good)
        for bad in ({}, [], {**good, "gemini": ""}, {**good, "chatgpt": None}, {**good, "gemini": "O áudio vai para <b>lá</b>."}):
            with self.assertRaises(ValueError):
                speech_privacy.check_table(bad)


if __name__ == "__main__":
    unittest.main()
