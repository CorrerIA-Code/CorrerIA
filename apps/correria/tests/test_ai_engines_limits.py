"""Os motores das IAs, no limite: o pedido torto do modelo, o tempo que levou, o valor num cabeçalho e a caixa do volume. Nada de rede."""
import unittest
import unittest.mock as mock

from tests.base import import_server
import_server()
from ai import openrouter_chat as O, provider_apis as P, radio_tools  # noqa: E402
from integrations import mcp_protocol  # noqa: E402


class OpenRouter(unittest.TestCase):
    def setUp(self):
        self.record = []
        self.o = O.OpenRouter("inventada", "modelo/x", record=lambda *a: self.record.append(a), log=lambda *a: None)
        self.o.msgs, self.o.tools, self.o.of_name, self.o.iterations = [], [], {}, 0

    def test_how_long_it_took(self):
        """O tempo de cada resposta vai para o Uso da IA, também o da que falhou."""
        for answer, error in (({}, None), (P.ProviderError("caiu", "500"), "500")):
            clock = iter((100.0, 103.0))
            with mock.patch.object(O, "time", mock.Mock(time=lambda: next(clock))), mock.patch.object(O.openrouter, "chat", mock.Mock(side_effect=[answer])), \
                    mock.patch.object(O.openrouter, "usage", lambda a, m: {"modelo": m, "entrada": 1, "cache_lida": 0, "saida": 1}):
                try:
                    self.o._ask_for()
                except P.ProviderError:
                    self.assertIsNotNone(error)
            self.assertEqual(self.record[-1][3], 3)

    def test_the_torn_request(self):
        """O que a segunda chance diz ao modelo: o nome da ferramenta que veio torta."""
        def why(name, args):
            with mock.patch.object(O.openrouter, "read_answer", lambda a: ("", [{"function": {"name": name, "arguments": args}}], "")):
                return self.o._read_answer({})[1]
        self.assertEqual([why("gerencia__resumo", "{torto"), why("", "{}"), why("gerencia__resumo", "{}")], ["os argumentos da ferramenta gerencia__resumo não abrem", "os argumentos da ferramenta sem nome não abrem", ""])

    def test_the_arguments(self):
        self.assertEqual([self.o._arguments(a) for a in ('{"a": 1}', {"a": 1}, "", " ", None, "[1]", 5)], [{"a": 1}, {"a": 1}, {}, None, {}, None, None])


class TheOthers(unittest.TestCase):
    def test_the_value_in_a_header(self):
        """O texto comum vai como é, também o que só começa ou só acaba como um codificado; o que parece codificado inteiro, não."""
        for text in ("Luz", "=?base64?Luz", "Luz?="):
            self.assertEqual((mcp_protocol.encode_header(text), mcp_protocol.decode_header(text)), (text, text))
        for text in ("=?base64?Luz?=", "Luz da área", " Luz"):
            coded = mcp_protocol.encode_header(text)
            self.assertEqual((coded[:9], coded[-2:], mcp_protocol.decode_header(coded)), ("=?base64?", "?=", text))

    def test_the_volume_of_which_box(self):
        """Sem dizer onde, a caixa que está tocando, se é uma só; dizendo, a que a pessoa disse."""
        box = lambda i, name, station=None: {"id": i, "name": name, "station": station}  # noqa: E731
        living, bedroom = box("a", "Sala", "Rádio Maré"), box("b", "Quarto")
        done = []
        with mock.patch.object(radio_tools.context, "RADIO", mock.Mock(volume=lambda i, v: done.append((i, v)), is_screen_open=lambda: True, ask_screen=lambda volume: done.append(("tela", volume)))):
            says = [radio_tools._volume({"volume": 20, "onde": where}, [living, bedroom]) for where in (None, "quarto", "sala")]
            with self.assertRaisesRegex(radio_tools.radio.RadioError, "Pergunte onde tocar"):
                radio_tools._volume({"volume": 20}, [living, {**bedroom, "station": "Rádio Sol"}])
        self.assertEqual((done, says[1]), ([("a", 20), ("b", 20), ("a", 20)], "Volume de Quarto em 20%."))
