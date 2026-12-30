"""Os códigos de erro do WhatsApp, da Microsoft e do Google: a frase da tabela e, no que ela não conhece, a mensagem do serviço com o número."""
import importlib
import unittest
import unittest.mock as mock

importlib.import_module("tests.test_server")  # abre o servidor de teste, com o app no caminho

from data import tables
from integrations import whatsapp
from services import service_errors as E


class TestTable(unittest.TestCase):
    def setUp(self):
        self.good = tables.OTHERS.data(E.TABLE)
        self.addCleanup(E.use_table, self.good)

    def test_a_new_table_is_used_at_once(self):
        new = {**self.good, "whatsapp": {**self.good["whatsapp"], "131051": "O WhatsApp não aceita este tipo de mensagem."}, "google": {**self.good["google"], "limite": ["novoLimite"]}}
        with mock.patch.object(tables.OTHERS, "data", lambda name: new):
            tables.OTHERS.changed(E.TABLE)
        self.assertEqual((whatsapp.ERRORS[131051], E.of_whatsapp({"code": 131051}), E.GOOGLE["limite"]), ("O WhatsApp não aceita este tipo de mensagem.",) * 2 + ({"novoLimite"},))

    def test_a_bad_table_does_not_enter(self):
        good, phrase = self.good, "Uma frase que serve para a tela."
        for bad in ([], {}, {**good, "whatsapp": {}}, {**good, "whatsapp": {"abc": phrase}}, {**good, "whatsapp": {"190": "curta"}}, {**good, "whatsapp": {"190": "<b>negrito na frase</b>"}}, {**good, "microsoft": {"AADSTS1": phrase}},
                    {**good, "microsoft": None}, {**good, "google": {**good["google"], "cheio": []}}, {**good, "google": {**good["google"], "cheio": ["rateLimitExceeded"]}}, {**good, "google": {**good["google"], "cheio": [3]}}):
            with self.assertRaises(ValueError):
                tables.OTHERS.valid[E.TABLE](bad)


class TestPhrases(unittest.TestCase):
    def test_whatsapp(self):
        for error, phrase in (({"code": 190, "message": "Error validating access token"}, E.WHATSAPP[190]), ({"code": 1, "error_subcode": 131047}, E.WHATSAPP[131047]),
                              ({"code": 131051, "message": "Unsupported message type"}, "O WhatsApp recusou. Resposta dele: «Unsupported message type» (erro 131051)."), ({"code": 131051, "message": "(#131051) Unsupported"}, "O WhatsApp recusou. Resposta dele: «(#131051) Unsupported»."),
                              ({"code": 5, "message": "Invalid parameter", "error_user_msg": "Escolha outro número."}, "O WhatsApp recusou. Resposta dele: «Escolha outro número.» (erro 5)."), ({"code": 5, "message": "x y", "error_data": {"details": "Recipient is blocked"}}, "O WhatsApp recusou. Resposta dele: «Recipient is blocked» (erro 5)."),
                              ({"title": "Outro erro"}, "O WhatsApp recusou. Resposta dele: «Outro erro»."), ({"code": 5}, ""), ({}, ""), (None, "")):
            self.assertEqual(E.of_whatsapp(error), phrase, error)

    def test_microsoft(self):
        say = lambda code, text="": E.of_microsoft({"error": code, "error_description": text})  # noqa: E731
        self.assertEqual(say("invalid_client", "AADSTS7000218: The request body must contain…"), E.MICROSOFT["AADSTS7000218"])
        self.assertEqual(say("unauthorized_client"), E.MICROSOFT["unauthorized_client"])
        self.assertEqual(say("invalid_request", "AADSTS90002: Tenant 'x' not found. Check it. Trace ID: abc-123 Correlation ID: def Timestamp: 2026-12-29 10:00:00Z"),
                         "A Microsoft recusou o login. Resposta dela: «Tenant 'x' not found. Check it.» (erro AADSTS90002).", "sem os números do pedido")
        for empty in ({}, None, {"error": "outra"}, {"error_description": "AADSTS90002:"}):
            self.assertEqual(E.of_microsoft(empty), "A Microsoft recusou o login. Confira o ID do aplicativo na Conta do Outlook e tente de novo.")

    def test_a_secret_never_shows(self):
        self.assertNotIn("EAAGabcdef", E.of_whatsapp({"code": 5, "message": "Bearer EAAGabcdef is invalid"}))


if __name__ == "__main__":
    unittest.main()
