"""As contas pequenas, no limite: o texto que cabe certo, o pedido comprido do dia anterior, a escolha que não mudou, os limites do OpenRouter e a ordem das etapas prontas."""
import json
import os
import unittest
import unittest.mock as mock

from tests.base import import_server, temp_folder
S = import_server()
from ai import openrouter_limits, page_tool  # noqa: E402
from helpers.cut import cut, cut_lines  # noqa: E402
from integrations import coding_texts  # noqa: E402
from services import number_options, outside_keys, round_catalog, tracking_codes, voice  # noqa: E402


class TheTexts(unittest.TestCase):
    def test_what_fits_stays_whole(self):
        for f in (cut, cut_lines, coding_texts.cleaned):
            self.assertEqual([f("a" * 30, 30), f("a" * 31, 30)[-1]], ["a" * 30, "…"])

    def test_the_lines_that_fit(self):
        """Com a nota no fim, o texto inteiro dá o tamanho pedido; a quebra de linha vale como corte só na segunda metade."""
        self.assertEqual(cut_lines("x" * 90, 30, "veja mais"), "x" * 19 + "…\nveja mais")
        self.assertEqual(len(cut_lines("x" * 90, 30, "veja mais")), 30)
        self.assertEqual(cut_lines("a" * 12 + "\n" + "b" * 9 + " " + "c" * 40, 30), "a" * 12 + "\n" + "b" * 9 + "…")
        self.assertEqual(cut_lines("a" * 16 + "\n" + "b" * 5 + " " + "c" * 40, 30), "a" * 16 + "…")

    def test_the_tracking_code(self):
        self.assertEqual(tracking_codes.clean("1" * 40), "1" * 40)
        with self.assertRaisesRegex(ValueError, "comprido demais"):
            tracking_codes.clean("1" * 41)

    def test_the_long_order_of_yesterday(self):
        """O arquivo de um pedido comprido sai depois de um dia."""
        home = temp_folder()
        with mock.patch.object(coding_texts.time, "time", lambda: 1_800_000_000):
            for name, age in (("novo", 86_400), ("velho", 86_401)):
                file = coding_texts.long_order(home, name, "x")
                os.utime(file, (1_800_000_000 - age,) * 2)
            coding_texts.long_order(home, "hoje", "y")
        self.assertEqual(sorted(os.listdir(os.path.join(home, "pedidos"))), ["hoje.txt", "novo.txt"])


class TheChoices(unittest.TestCase):
    def test_what_did_not_change_is_not_written_again(self):
        c = {"numeros": {k: 20 for k in number_options.SHARED}, "quieto_de": "22:00", "quieto_ate": "07:00"}
        file = os.path.join(S.SHARE_DIR, "correria", "casa.json")
        number_options.publish(c)
        self.addCleanup(os.remove, file)
        with mock.patch.object(number_options.safe_files, "write", mock.Mock()) as write:
            number_options.publish(c)
            write.assert_not_called()
            number_options.publish({**c, "quieto_ate": "08:00"})
            write.assert_called_once()
        with open(file, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["nao_avisar"], {"de": "22:00", "ate": "07:00"})

    def test_the_limits_of_openrouter(self):
        def check(*numbers):
            try:
                openrouter_limits.check_table({**dict(zip(openrouter_limits.NUMBERS, numbers)), "automatico": "openrouter/free"})
                return True
            except ValueError:
                return False
        self.assertEqual([check(*n) for n in ((20, 50, 1000, 10), (1, 50, 50, 1), (20, 51, 50, 10), (20, 50, 1_000_000, 10), (20, 50, 1_000_001, 10), (0, 50, 60, 10), (20, 50, 60, True))], [True, True, False, True, False, False, False])

    def test_a_service_that_stopped(self):
        """Só o que tem chave e saiu do ar diz que parou."""
        (a, (fa, _)), (b, (fb, _)), (c, (fc, _)) = list(outside_keys.SERVICES.items())[:3]
        config = {field: "" for field, _ in outside_keys.SERVICES.values()} | {fa: "inventada-1234", fb: "inventada-5678"}
        got = outside_keys.card(config, stopped=(b, c))
        self.assertEqual([got[k] for k in (a, b, c)], [{"key": "••••1234"}, {"key": "••••5678", "stopped": True}, {"key": ""}])

    def test_the_order_of_the_steps(self):
        """A etapa que entra numa ronda pronta vem logo depois da que ela completa, ou no começo."""
        ids = lambda r: [e["id"] for e in round_catalog.DEFAULT[r]["etapas"]]  # noqa: E731
        after = lambda r, first: ids(r)[ids(r).index(first) + 1]  # noqa: E731
        self.assertEqual([after("compras", "roteiro"), after("mes", "repete"), after("financas", "atrasadas"), ids("chegada")[0]], ["carrinho", "por_pessoa", "boleto", "encomendas"])


class HowLongItTook(unittest.TestCase):
    def test_the_seconds_of_a_page(self):
        clock = iter((100.0, 102.34))
        with mock.patch.object(page_tool, "time", mock.Mock(monotonic=lambda: next(clock))), mock.patch.object(page_tool, "_read", lambda link: {"titulo": "Receita", "url": "u", "texto": "pão", "nome": "n"}):
            self.assertEqual(page_tool.try_page("x")["segundos"], 2.3)

    def test_the_seconds_of_a_speech(self):
        clock, kept = iter((100.0, 104.0)), []
        with mock.patch.object(voice, "time", mock.Mock(time=lambda: next(clock))), mock.patch.object(voice.config, "load_config", lambda: {"gemini_chave": "inventada"}), \
                mock.patch.object(voice.provider_apis, "transcribe", lambda *a: ("oi", {})), mock.patch.object(voice.providers, "record_direct", lambda *a: kept.append(a)):
            self.assertEqual(voice.direct_speech("gemini")[1](b"x", "wav"), "oi")
        self.assertEqual(kept[0][3], 4)
