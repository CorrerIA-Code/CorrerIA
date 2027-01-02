"""O Resumo do mês que vai ao Gemini Notebook (integrations/notebooks.py): só o mês que passou, de cada módulo ligado, e só quando há para onde mandar. Módulos de mentira."""
import json
import unittest
import unittest.mock as mock
from datetime import datetime

from tests.base import import_server

import_server()
from integrations import notebooks as N  # noqa: E402

TODAY = datetime(2026, 12, 1, 6, 0)


class TheSummary(unittest.TestCase):
    def setUp(self):
        self.context = mock.Mock()
        self.swap(N, "context", self.context)
        self.swap(N.settings, "log", lambda *a: None)

    def swap(self, target, name, value):
        p = mock.patch.object(target, name, value)
        p.start()
        self.addCleanup(p.stop)

    def summary(self, app=None, tool="indicadores", usage=(), rounds=(), raw=False):
        """As linhas do resumo, com um módulo que responde isto, este uso da IA e estas rondas."""
        self.context.APPS.item_list.return_value = [{"app": "resolvia", "nome": "ResolvIA"}] if app is not None else []
        self.context.APPS.tools.return_value = {"ferramentas": [{"nome": tool}]}
        self.context.APPS.use.return_value = app if raw else json.dumps(app)
        with mock.patch.object(N.config, "load_config", lambda: {"ia_on": True}), mock.patch.object(N.config, "enabled_rounds", lambda c: True), \
                mock.patch.object(N.round_steps, "rounds_history", lambda: rounds), mock.patch.object(N.store, "USAGE", mock.Mock(read=lambda: {"dias": dict(usage)})):
            return N.month_summary(TODAY).split("\n")

    def test_only_the_month_that_passed(self):
        """O uso da IA e as rondas de novembro, no resumo feito em 1º de dezembro; um dia estragado não conta."""
        usage = {"2026-10-31": {"chamadas": 100, "tokens": 100}, "2026-11-01": {"chamadas": 2, "tokens": 30}, "2026-11-30": {"chamadas": 3, "tokens": 50}, "2026-11-15": {}, "2026-11-16": 5, "2026-12-01": {"chamadas": 9}}
        kind, r = next(iter(N.rounds.ROUNDS.items()))
        name = r["nome"]
        rounds = [{"ronda": kind, "em": "2026-11-02T10:00"}, {"ronda": kind, "em": "2026-11-30T10:00"}, {"ronda": "antiga", "em": "2026-11-05"}, {"ronda": kind, "em": "2026-12-01"}, {"ronda": kind, "em": "2026-10-31"}, {"ronda": kind}]
        rows = self.summary(usage=usage, rounds=rounds)
        self.assertIn("- Uso da IA: 5 chamadas, cerca de 80 tokens", rows)
        self.assertIn("- Rondas feitas: " + ", ".join(sorted([f"{name} (2)", "antiga (1)"])), rows)
        self.assertIn("- Rondas feitas: nenhuma", self.summary())

    def test_what_a_module_answers(self):
        """Os números viram frases com um só dos dois pedaços; o que não é o formato dos indicadores vai como veio."""
        item = {"id": "atrasadas", "titulo": "Atrasadas", "valor": 3, "unidade": "", "sinal": "ruim"}
        for app, line in (({"itens": [item]}, "- Atrasadas: 3"), ({"mensal": [{"mes": "2026-11", "atrasadas": 4}]}, "- Atrasadas: 4")):
            rows = self.summary({"app": "resolvia", **app})
            self.assertIn("## ResolvIA", rows)
            self.assertIn(line, rows)
        self.assertTrue(any("sobra" in row for row in self.summary({"outro": "sobra"})))
        self.assertIn("Nenhuma tarefa atrasada.", self.summary("Nenhuma tarefa atrasada.", raw=True))

    def test_when_it_is_sent(self):
        """Só com a opção ligada, conectado e com o notebook escolhido; e só quando é a hora do resumo."""
        send = self.context.NB.do_send
        self.swap(N, "month_summary", lambda *a: "texto")
        self.swap(N, "notebook_apps", lambda: [])
        for on, connected, ready, title, sent in ((True, True, True, "Resumo", 1), (False, True, True, "Resumo", 0), (True, False, True, "Resumo", 0), (True, True, False, "Resumo", 0), (True, True, True, "", 0)):
            send.reset_mock()
            self.context.NB.is_connected.return_value, self.context.NB.is_ready.return_value, self.context.NB.summary_right_away.return_value = connected, ready, title
            with mock.patch.object(N.config, "load_config", lambda o=on: {"notebook_on": o}):
                N.notebook_iteration(TODAY)
                self.assertEqual(bool(N.is_notebook_enabled()), on and ready)
            self.assertEqual(send.call_count, sent, (on, connected, ready, title))


if __name__ == "__main__":
    unittest.main()
