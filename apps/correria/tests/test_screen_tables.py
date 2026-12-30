"""O cartão Tabelas de Configurações › Dados, na tela de verdade: uma linha por empresa, com o dia e a página oficial, e o Atualizar agora."""
from datetime import date, timedelta
import unittest
import unittest.mock as mock

from tests.test_screen_report_filters_and_order import Base
from data import tables
from services import config
from shared import model_lifecycle

ROWS = "() => [...document.querySelectorAll('#tabelas .export-line')].map((l) => [l.querySelector('b').textContent, l.querySelector('small').textContent, l.querySelector('a').href])"
BUTTON = """() => { const b = document.querySelector('#tabelas .btn'), r = b.getBoundingClientRect(), v = document.querySelector('#versoes .btn, #backup .btn.out').getBoundingClientRect(), c = document.getElementById('tabelas').getBoundingClientRect();
  const [first, second] = [...document.querySelectorAll('#tabelas .export-line')].map((l) => l.getBoundingClientRect()), last = [...document.querySelectorAll('#tabelas .export-line')].pop().getBoundingClientRect();
  return {gaps: [Math.round(second.top - first.bottom), Math.round(r.top - last.bottom)], same: Math.round(r.height) === Math.round(v.height), inside: r.left >= c.left && r.right <= c.right, wide: document.documentElement.scrollWidth > innerWidth}; }"""


class TestTables(Base):
    def card(self, waits="#ch-txt"):
        self.open_(waits, width=390, height=844)
        self.tab("dados")
        self.pg.wait_for_selector("#tabelas .export-line")

    def test_what_it_shows(self):
        shown = [[t["nome"], f"Conferida em {'/'.join(reversed(t['conferida'].split('-')))}. Ver a fonte", t["fonte"]] for t in tables.for_screen()]
        self.card()
        for width in (390, 320, 1280):
            with self.subTest(width):
                self.pg.set_viewport_size({"width": width, "height": 844})
                self.pg.wait_for_timeout(300)  # os botões se ajeitam depois que a largura muda
                self.assertEqual(self.pg.evaluate(ROWS), shown)
                self.assertEqual(self.pg.evaluate(BUTTON), {"gaps": [14, 18], "same": True, "inside": True, "wide": False})
        self.assertEqual([t[0] for t in shown], ["Preços do Claude", "Preços do Gemini", "Preços do ChatGPT", "Cidades dos aeroportos", "Limites do ar e da terra", "Sites oficiais, para o É golpe?", "Preço do WhatsApp",
                                                   "Entrada na Amazon, para a Alexa", "Álbum do Google Fotos", "Consulta da nota em cada estado", "Formas de pagamento da nota", "Para onde vai o áudio do Falar", "Limites do OpenRouter", "Frases dos e-mails de encomenda", "Limites do Google", "Fim dos modelos de IA"])

    def test_without_the_ai(self):
        """Sem o Usar IA, saem o Fim dos modelos de IA e o Preço do WhatsApp; os preços das chaves, que os outros módulos usam, ficam. Religado, tudo volta."""
        names = lambda **k: [row["nome"] for row in tables.for_screen(**k)]  # noqa: E731
        self.assertEqual(set(names()) - set(names(ai=False)), {"Fim dos modelos de IA", "Preço do WhatsApp"})
        self.addCleanup(config.save_config, {"ia_on": True})
        for on in (False, True):
            config.save_config({"ia_on": on})
            self.card("#ch-txt" if on else "#app .header")
            self.assertEqual([row[0] for row in self.pg.evaluate(ROWS)], names(ai=on))
        with mock.patch.object(tables.OTHERS, "refresh", return_value={"changed": ["whatsapp-price", "airports"], "failed": []}), mock.patch.object(tables.TABLES, "refresh", return_value={"changed": [], "failed": []}):
            self.assertEqual((tables.refresh_now(False)["changed"], tables.refresh_now()["changed"]), (["Cidades dos aeroportos"], ["Preço do WhatsApp", "Cidades dos aeroportos"]))

    def test_update_now(self):
        self.card()
        for answer, said in (({"changed": [], "failed": 0}, "As tabelas já estão em dia"), ({"changed": [], "failed": 1}, "Não consegui buscar agora. Continua valendo a tabela que está aqui."),
                             ({"changed": ["Preços das IAs"], "failed": 0}, "Tabela nova: Preços das IAs")):
            with self.subTest(said), mock.patch.object(tables, "refresh_now", lambda ai, answer=answer: {**answer, "tables": [dict(t, conferida="2027-01-02") for t in tables.for_screen()]}):
                self.pg.click('[data-a="tables-refresh"]')
                self.saw(said)
                self.pg.wait_for_function("() => document.querySelector('[data-a=tables-refresh]').textContent.trim() === 'Atualizar agora' && !document.querySelector('[data-a=tables-refresh]').disabled")
        self.assertIn("Conferida em 02/01/2027.", self.pg.inner_text("#tabelas"))

    def test_the_model_that_will_leave(self):
        day = date.today() + timedelta(days=10)
        before = tables.OTHERS.data("ai-models")
        self.addCleanup(model_lifecycle.use_table, before)
        model_lifecycle.use_table({**before, "saem": {"claude-opus-5-6": {"empresa": "claude", "dia": day.isoformat(), "trocas": []}}})
        config.save_config({"claude_chave": "sk-ant-" + "x" * 40, "claude_modelo": "claude-opus-5-6"})
        self.addCleanup(config.save_config, {"claude_chave": ""})
        self.open_(width=390, height=844)
        said = f"O Claude Opus 5.6 sai do ar em {day:%d/%m/%Y}."
        self.pg.wait_for_selector(".notice-top.is-new")
        self.assertIn(said, self.pg.inner_text(".notice-top.is-new"))
        self.pg.click(".notice-top.is-new")
        self.pg.wait_for_selector("#ch-claude .tip-text")
        self.assertIn(said, self.pg.inner_text("#ch-claude .form-field .tip-text"))
        self.assertEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)

    def test_the_youtube_limit(self):
        config.save_config({"cheia": True, "youtube_on": True, "youtube_chave": "AIza" + "x" * 35})
        self.addCleanup(config.save_config, {"youtube_chave": "", "youtube_limite": None})
        self.open_(width=390, height=844)
        self.tab("apps")
        field = self.pg.wait_for_selector("#f-yt-limit")
        self.assertEqual((field.get_attribute("placeholder"), round(field.bounding_box()["height"])), ("100", 50))
        self.pg.fill("#f-yt-limit", "500")
        self.pg.press("#f-yt-limit", "Tab")
        self.saw("Até 500 buscas por dia")
        self.assertIn("0 de 500 buscas", " ".join(self.pg.inner_text("#youtube .yt-quota").split()))
        self.assertEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
        self.pg.fill("#f-yt-limit", "")
        self.pg.press("#f-yt-limit", "Tab")
        self.saw("Voltou ao limite da tabela")
        self.assertIsNone(config.load_config()["youtube_limite"])


if __name__ == "__main__":
    unittest.main()
