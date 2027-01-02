"""O rádio da casa (services/radio.py) e as chamadas pelas chaves (ai/providers.py) no limite: a estação pelo nome, a que ainda toca, o volume, as letras que viram tokens e a lista de modelos relida. Sem rede."""
import contextlib
import json
import os
import unittest
import unittest.mock as mock

from tests.base import import_server, temp_folder

import_server()
from ai import providers as P  # noqa: E402
from services import radio as R  # noqa: E402

NOW = 1_800_000_000.0
BOX = "media_player.sala"


def station(n, name):
    return {"id": f"00000000-0000-0000-0000-{n:012d}", "name": name, "url": f"http://radio.exemplo/{n}"}


class TheRadio(unittest.TestCase):
    def setUp(self):
        self.path, self.now, self.sent = os.path.join(temp_folder(self), "radio.json"), NOW, []
        self.browser = mock.Mock(search=lambda text: [station(9, "Outra")] if text.strip() else [])
        self.box = {"entity_id": BOX, "state": "playing", "attributes": {"friendly_name": "Sala", "supported_features": 512 | R.VOLUME, "volume_level": 0.8}}
        self.r = R.Radio(self.browser, self.path, lambda: [5, {"state": "x"}, self.box], lambda: [], lambda service, data: self.sent.append((service, data)), lambda *a: None, now=lambda: self.now)

    def save(self, *stations):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"favoritas": list(stations)}, f)

    def test_by_its_name(self):
        """A favorita de nome mais parecido com o que a pessoa disse; sem dizer nada, nenhuma favorita serve."""
        self.save(5, {"name": "sem id"}, station(1, "Exemplo"), station(2, "Rádio Exemplo de Notícias"), station(3, "Jazz"))
        self.assertEqual(len(self.r.favorites()), 3)
        for said, name in (("exemplo de notícias", "Rádio Exemplo de Notícias"), ("exemplo", "Exemplo"), ("a rádio Exemplo", "Exemplo"), ("toca jazz aí", "Jazz"), ("clássicos", "Outra")):
            self.assertEqual(self.r.by_name(said)["name"], name, said)
        self.assertRaises(R.RadioError, self.r.by_name, "")

    def test_the_one_that_still_plays(self):
        """Nos primeiros 20 segundos a caixa ainda está começando; depois, só vale se ela toca, e toca esta."""
        mine = station(1, "Exemplo")
        for passed, state, media, plays in ((0, "idle", None, True), (20, "idle", None, True), (22, "idle", None, False), (22, "playing", mine["url"], True), (22, "playing", "http://outra.exemplo", False), (22, "playing", None, True), (22, "playing", "library://x", True)):
            self.r.playing = {BOX: (mine, NOW)}
            self.now = NOW + passed
            self.assertEqual(self.r._still(BOX, {"state": state, "attributes": {"media_content_id": media}}) is not None, plays, (passed, state, media))

    def test_the_volume(self):
        """Em cem partes, de 0 a 100; a caixa que não muda o volume diz isso."""
        self.assertEqual(self.r.speakers()[0]["volume"], 80)
        for percent in (0, 1, 100):
            self.r.volume(BOX, percent)
        self.assertEqual([d["volume_level"] for _, d in self.sent], [0, 0.01, 1])
        for percent in (-1, 101, True, "5"):
            self.assertRaises(R.RadioError, self.r.volume, BOX, percent)


class TheKeys(unittest.TestCase):
    def setUp(self):
        self.used, self.costs, self.threads, self.now = [], [], [], NOW
        for target, name, value in ((P.store, "USAGE", mock.Mock(record=lambda *a, **k: self.used.append(a))), (P.context, "COSTS", mock.Mock(record=lambda *a: self.costs.append(a))), (P.time, "time", lambda: self.now), (P, "_REREAD_AT", {}),
                                    (P.threading, "Thread", lambda target, args, daemon: self.threads.append(args) or mock.Mock())):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)

    def test_the_use_and_the_cost(self):
        """O Uso da IA conta letras: quatro por token, com o que veio do cache. O que deu errado depois de cobrado também custa."""
        P.record_direct("x", "m", {"entrada": 1, "cache_lida": 10, "cache_gravada": 100, "saida": 7}, 3, None)
        self.assertEqual(self.used, [("x", 444, 28, 3, None)])
        for usage, error, cost in (({}, None, 1), (None, None, 1), ({}, "caiu", 0), ({"entrada": 5}, "caiu", 1), ({"saida": 5}, "caiu", 1)):
            self.costs.clear()
            P.record_direct("x", "m", usage, 3, error)
            self.assertEqual(len(self.costs), cost, (usage, error))

    def test_how_long_the_test_took(self):
        error = P.provider_apis.ProviderError(500, "caiu")
        error.usage = {}
        for answer in ({"entrada": 1}, error):
            def ask(*a, answer=answer):
                self.now += 3
                if isinstance(answer, Exception):
                    raise answer
                return answer
            with mock.patch.object(P.provider_apis, "testar_modelo", ask), contextlib.suppress(P.provider_apis.ProviderError):
                P.testar_modelo("claude", "chave", "m")
        self.assertEqual([u[3] for u in self.used], [3, 3])

    def test_the_list_is_read_again(self):
        """Quando o modelo some, a lista é relida no máximo uma vez por minuto."""
        for passed, reads in ((0, 1), (59, 1), (60, 2), (119, 2)):
            self.now = NOW + passed
            P.model_gone("claude")
            self.assertEqual(len(self.threads), reads, passed)

    def test_the_other_ai_of_openrouter(self):
        """As outras IAs com chave, e a da casa quando há; nunca o próprio OpenRouter."""
        c = {**{f"{q}_chave": "" for q in P.settings.KEY_RE}, "openrouter_chave": "x", "claude_chave": "x", "openrouter_pagos": False, "openrouter_reserva": ""}
        for home, ids in (([], ["claude"]), ([{"id": "ai_task.casa"}], ["claude", "ha"])):
            with mock.patch.object(P, "refresh_day_usage", lambda c: None), mock.patch.object(P.home_assistant, "ha_ais", lambda h=home: h), mock.patch.object(P.openrouter.DAY, "show", lambda: None):
                self.assertEqual(sorted(x["id"] for x in P.openrouter_state(c)["reservas"]), ids)


if __name__ == "__main__":
    unittest.main()
