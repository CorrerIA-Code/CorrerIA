"""As caixas da casa (integrations/house_speakers.py) e o Procurar na casa toda (services/search_apps.py) no limite: o silêncio, a manhã e a tarde, quem fala, quantas vezes tenta e o ano que não respondeu."""
import contextlib
import unittest
import unittest.mock as mock
from datetime import date, datetime, timedelta

from integrations import house_speakers as H
from services import search_apps as P
from tests.base import temp_folder

NOW = datetime(2026, 12, 25, 10, 0)


def entity(i, **k):
    return {"entity_id": i, "state": "ok", "attributes": {"friendly_name": "Sala", **k}}


def entry(i, device="d1", **k):
    return {"entity_id": i, "device_id": device, **k}


class TheRules(unittest.TestCase):
    def test_the_silence(self):
        at = lambda h: datetime(2026, 12, 25, *map(int, h.split(":")))  # noqa: E731
        for hour, src, until, quiet in (("21:59", "22:00", "07:00", False), ("22:00", "22:00", "07:00", True), ("06:59", "22:00", "07:00", True), ("07:00", "22:00", "07:00", False), ("13:00", "13:00", "14:00", True), ("14:00", "13:00", "14:00", False),
                                        ("06:00", "", "07:00", False), ("23:00", "22:00", "", False), ("10:00", "08:00", "08:00", False)):
            self.assertEqual(H.in_silence(at(hour), src, until), quiet, (hour, src, until))

    def test_the_part_of_the_day(self):
        self.assertEqual([H.date_range(NOW.replace(hour=h)) for h in (3, 4, 11, 12, 17, 18)], ["noite", "manhã", "manhã", "tarde", "tarde", "noite"])

    def test_which_medicine(self):
        """Só a linha de um remédio, e só a atrasada."""
        row = {"tipo": "remedio", "tom": "atrasado", "detalhe": "atrasado 5 min · Ana", "texto": "x"}
        self.assertEqual([len(H.overdue([{**row, **k}], NOW)) for k in ({}, {"tipo": "conta"}, {"tom": "hoje"}, {"detalhe": "atrasado 2 h"}, {"detalhe": "atrasado 119 min"})], [1, 0, 0, 0, 1])

    def test_what_is_still_late(self):
        """Até cinco cômodos pelo nome; do sexto em diante, a conta."""
        names = ["Sala", "Quarto", "Cozinha", "Área", "Banho", "Porão"]
        for n, end in ((5, "Sala, Quarto, Cozinha, Área e Banho."), (6, "Sala, Quarto, Cozinha, Área, Banho e mais 1."), (1, "Sala.")):
            self.assertEqual(H.round_sentence("Ronda da casa", "", "", names[:n]), "Ronda da casa concluída. Ainda atrasadas: " + end)

    def test_the_voice(self):
        """A de texto para fala de um serviço próprio vem antes; a que vai sair, por último."""
        one = lambda i, **k: {"engine_id": i, "supported_languages": ["pt-BR"], **k}  # noqa: E731
        self.assertEqual(H.speech_voice([one("antigo"), one("tts.novo")]), ("tts.novo", "pt-BR"))
        self.assertEqual(H.speech_voice([one("tts.velho", deprecated=True), one("antigo")]), ("antigo", "pt-BR"))

    def boxes(self, states, registry, voice=True, **k):
        return [(x["id"], x.get("sino"), "outra" in x) for x in H.list_items(states, registry, voice, **k)]

    def test_the_bell(self):
        """A entidade que aceita um título toca o sininho; num Home Assistant antigo, quem diz é o nome."""
        for state, r, rings in ((entity("notify.a", supported_features=1), {}, True), (entity("notify.a", supported_features=2), {"translation_key": "announce"}, False), (entity("notify.a"), {"translation_key": "announce"}, True),
                                (entity("notify.a", supported_features=0), {"unique_id": "x-sino"}, True), (entity("notify.a", supported_features="1"), {}, False), (entity("notify.a"), {}, False), ({"entity_id": "notify.a"}, {"translation_key": "speak"}, False)):
            self.assertEqual(H._toca_o_sino(state, r), rings, (state.get("attributes"), r))

    def test_what_is_a_box(self):
        """Com o sininho ou com um tocador no mesmo aparelho, é uma caixa; só com a voz, talvez não. Um tocador só fala se aceita um anúncio."""
        talk, bell = entry("notify.fala"), entry("notify.sino", translation_key="announce")
        self.assertEqual(self.boxes([entity("notify.fala"), entity("notify.sino")], [talk, bell]), [("notify.fala", "notify.sino", False)])
        self.assertEqual(self.boxes([entity("notify.fala"), entity("media_player.a")], [talk, entry("media_player.a")]), [("notify.fala", None, False)])
        self.assertEqual(self.boxes([entity("notify.fala"), entity("switch.a")], [talk, entry("switch.a")]), [("notify.fala", None, True)])
        play, announce = 512, 1 << 20
        for features, other in ((play | announce, False), (play, True), (play | 1 << 21, True)):
            self.assertEqual(self.boxes([entity("media_player.b", supported_features=features)], []), [("media_player.b", None, other)], features)


class TheSpeech(unittest.TestCase):
    def setUp(self):
        self.c = {"falar_on": True, "falar_onde": ["notify.fala"], "falar_que": list(H.KINDS), "falar_de": "", "falar_ate": "", "falar_sino": False}
        self.now, self.seconds, self.called, self.works = NOW, 1000.0, [], True
        self.states = mock.Mock(return_value=[entity("notify.fala"), entity("media_player.a")])
        self.s = H.Speakers(temp_folder(self) + "/falas.json", options=lambda: self.c, states=self.states, registry=lambda: [entry("notify.fala"), entry("media_player.a")], engines=lambda: [], call_fn=self.call,
                            log=lambda *a: None, now=lambda: self.now, clock=lambda: self.seconds)

    def call(self, service, body):
        if not self.works:
            raise OSError("fora do ar")
        self.called.append(body["message"])

    def test_the_boxes_are_read_once(self):
        """Com todas as escolhidas à vista, as caixas guardadas bastam; com uma que sumiu, olha de novo."""
        self.assertEqual(self.s.speak("oi"), ["Sala"])
        self.s.speak("oi")
        self.assertEqual(self.states.call_count, 1)
        self.c["falar_onde"] = ["notify.fala", "notify.sumiu"]
        self.s.speak("oi")
        self.assertEqual(self.states.call_count, 2)

    def test_a_box_chosen_by_hand(self):
        """O tocador que a pessoa já usa fica na lista, mesmo sem dizer que serve."""
        self.states.return_value = [entity("media_player.b")]
        self.s.registry, self.s.engines = lambda: [], lambda: [{"engine_id": "tts.a", "supported_languages": ["pt-BR"]}]
        for chosen, shown in (([], []), (None, []), (["media_player.b"], ["media_player.b"])):
            self.c["falar_onde"] = chosen
            self.assertEqual([x["id"] for x in self.s.view(True)["caixas"]], shown)

    def test_each_medicine_once(self):
        """Dois remédios iguais são falados juntos uma vez; um terceiro fala de novo."""
        row = {"tipo": "remedio", "tom": "atrasado", "detalhe": "atrasado 5 min · Ana", "texto": "x"}
        self.assertEqual([len(self.s.medicines([row] * n)) for n in (2, 2, 3, 3, 1, 2)], [2, 0, 1, 0, 0, 1])

    def test_the_late_round(self):
        """Na hora certa do aviso; sem nenhuma caixa, tenta por duas horas, e depois só no dia seguinte."""
        self.now = NOW.replace(hour=8, minute=59)
        say = lambda: self.s.late_round("09:00", lambda: "Atrasada: Sala.")  # noqa: E731
        self.assertEqual(say(), [])
        self.now, self.works = NOW.replace(hour=9), False
        tries = mock.Mock(return_value="Atrasada: Sala.")
        for passed, tried in ((0, 1), (7199, 2), (7200, 3), (7300, 3)):
            self.seconds = 1000.0 + passed
            self.s.late_round("09:00", tries)
            self.assertEqual(tries.call_count, tried, passed)
        self.now, self.works = self.now + timedelta(days=1), True
        self.assertEqual((say(), say(), self.called), (["Sala"], [], ["Atrasada: Sala."]))


class TheSearch(unittest.TestCase):
    TODAY = date(2026, 12, 27)

    def test_a_year_that_did_not_answer(self):
        """O ano de agora tem de responder; um de longe que falha não apaga o que já veio."""
        for fails_at, got in ((0, None), (1, None), (2, 2), (3, 3)):
            calls, missed = [], []

            def use(name, args, calls=calls, fails_at=fails_at):
                calls.append(args)
                if len(calls) > fails_at:
                    raise P.apps_calls.AppError("fora do ar")
                return {"eventos": [{"id": len(calls)}]}
            with contextlib.suppress(P.apps_calls.AppError):
                out = P._by_year(use, "agenda", "eventos", "x", self.TODAY, True, missed)
                self.assertEqual((len(out), len(missed)), (got, 1))
                continue
            self.assertIsNone(got, fails_at)

    def test_what_repeats(self):
        """Do que se repete, a próxima vez; a de hoje ainda é a próxima. Nenhum sai duas vezes."""
        ev = lambda i, day: {"id": f"calendar.casa|{i}|{day}", "titulo": i, "data": day}  # noqa: E731
        events = [ev("a", "2026-12-20"), ev("a", "2026-12-27"), ev("a", "2027-01-03"), ev("b", "2026-12-01"), ev("b", "2026-12-20")]
        with mock.patch.object(P, "_by_year", lambda *a: events):
            self.assertEqual([(e["titulo"], e["data"]) for e, _ in P._cronologia(None, "x", self.TODAY)], [("a", "2026-12-27"), ("b", "2026-12-20")])

    def test_the_piece_of_the_note(self):
        for n, text in ((90, "a" * 90), (91, "a" * 89 + "…")):
            self.assertEqual(P._memoria_app(lambda *a, n=n: {"folhas": [{"titulo": "Nota", "trecho": "a" * n}]}, "x", self.TODAY)[0][1]["diz"], text)

    def test_the_warranty(self):
        """No último dia ainda vale; no seguinte, acabou."""
        for left, day, text in ((0, "2026-12-27", "garantia até hoje"), (1, "2026-12-28", "garantia até amanhã"), (-1, "2026-12-26", "garantia acabou ontem"), (-5, "2026-12-22", "garantia acabou em 22/12/2026"), (None, "2027-12-22", "garantia até 22/12/2027")):
            self.assertEqual(P._inventaria(lambda *a: {"itens": [{"nome": "TV", "garantia_ate": day, "garantia_dias": left}]}, "x", self.TODAY)[0][1]["diz"], text)


if __name__ == "__main__":
    unittest.main()
