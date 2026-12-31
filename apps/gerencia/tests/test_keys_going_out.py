"""A chave da Pluggy e a da brapi só saem para o domínio do dono delas (shared/keys/key-domains.json): com um endereço trocado, nada sai, e a tela diz o de sempre."""
import unittest
import unittest.mock as mock

from tests.base import import_server
import_server()
from integrations import pluggy, stock_quotes  # noqa: E402

AWAY, KEY = "https://exemplo.com", "segredo-inventado"


class TestKeysGoingOut(unittest.TestCase):
    def test_no_key_goes_to_another_site(self):
        with mock.patch.object(pluggy, "API", AWAY), mock.patch("urllib.request.OpenerDirector.open", side_effect=AssertionError("a chave saiu")):
            for call, error, said in ((lambda: pluggy._http("/auth", {"clientSecret": KEY}), pluggy.Err, "Sem resposta da Pluggy."), (lambda: stock_quotes.quote("PETR4", KEY, base=AWAY), stock_quotes.Err, "Sem resposta da brapi.")):
                with self.subTest(said), self.assertRaises(error) as e:
                    call()
                self.assertEqual(str(e.exception), said)


if __name__ == "__main__":
    unittest.main()
