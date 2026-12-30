"""O fim dos modelos de IA na casa: o aviso 30 dias antes, na tela e uma vez no celular; quem entra no lugar; e os modelos de fala e de sentido, que ninguém escolhe e
trocam sozinhos. Sem rede: o Google, a Anthropic e a OpenAI de mentira do test_central.py. O dia de cada modelo é dito pelo teste."""
import copy
import unittest
from datetime import date, datetime, timedelta

from tests.test_central import vector
from tests.test_model_list import P, S
from tests.test_new_models import TODAY, ItemList, TestAtHome as House

from ai import central as C
from data import tables
from shared import model_lifecycle as life

DAY = datetime.fromtimestamp(TODAY).date()


def leave(test, **models):
    """A tabela com estes modelos saindo: {id: (dia, trocas)}."""
    before = tables.OTHERS.data(life.TABLE)
    data = copy.deepcopy(before)
    data["saem"] = {name.replace("__", ".").replace("_", "-"): {"empresa": "gemini", "dia": day, "trocas": list(options)} for name, (day, *options) in models.items()}
    test.addCleanup(life.use_table, before)
    test.addCleanup(life._gone.clear)
    life.use_table(data)


def on(days, today=DAY):
    return (today + timedelta(days=days)).isoformat()


def own_tests(cls):
    """Os testes da classe de cima não rodam de novo aqui."""
    for name in dir(cls):
        if name.startswith("test") and name not in vars(cls):
            setattr(cls, name, None)
    return cls


class Warning30Days(ItemList):
    def test_the_line_until_someone_sees_it(self):
        self.le("claude")
        leave(self, claude_opus_5_5=(on(30), "claude-opus-5-6"))
        text = f"O Claude Opus 5.5 sai do ar em {'/'.join(reversed(on(30).split('-')))}. No lugar entra o Claude Opus 5.6."
        lines = lambda **k: self.sentences("claude", "claude-opus-5-5", **k)  # noqa: E731
        self.assertEqual((lines(), lines(to_be_notified=True)), ([text], [text]))
        self.m.did_notify("claude", "claude-opus-5-5")
        self.assertEqual((lines(), lines(to_be_notified=True)), ([text], []), "o celular já contou, e a tela segue")
        self.m.saw("claude", "claude-opus-5-5")
        self.assertEqual((self.new_one().rows("claude", "claude-opus-5-5"), self.m.leaving("claude", "claude-opus-5-5")["dia"]), ([], on(30)), "vista; o campo Modelo continua dizendo")
        leave(self, claude_opus_5_5=(on(20), "claude-opus-5-6"))
        self.assertEqual((len(lines()), len(lines(to_be_notified=True))), (1, 1), "o dia mudou: conta de novo")

    def test_when_there_is_nothing_to_say(self):
        self.le("gemini")
        for day in (31, 0, -5):
            leave(self, gemini_3__8_flash=(on(day),))
            with self.subTest(day):
                self.assertIsNone(self.m.leaving("gemini", "gemini-3.8-flash"))
        self.assertIsNone(self.m.leaving("gemini", "gemini-helium"))
        self.assertIsNone(self.m.leaving("openrouter", "a/b:free"))
        leave(self, claude_opus_5_5_20260922=(on(3), "claude-modelo-que-a-chave-nao-tem"))
        self.assertEqual(self.m.leaving("claude", "claude-opus-5-5")["para"], "", "sem lista, ninguém entra")
        self.assertIn("Escolha outro modelo.", self.sentences("claude", "claude-opus-5-5")[0])

    def test_who_takes_the_place(self):
        self.le("gemini")
        self.assertEqual(self.m.successor("gemini", "gemini-3.6-flash"), "gemini-helium", "sem a empresa dizer, o padrão")
        leave(self, gemini_3__6_flash=(on(3), "gemini-9-flash", "gemini-3.8-flash"))
        self.assertEqual(self.m.successor("gemini", "gemini-3.6-flash"), "gemini-3.8-flash", "o primeiro que a empresa manda usar e a chave tem")


@own_tests
class AtHome(House):
    def test_the_card_the_line_and_the_phone(self):
        self.ha()
        leave(self, claude_opus_5_5=(on(10, date.today()), "claude-opus-5-6"))
        self.home(claude="claude-opus-5-5", modelo_aviso=True, modelo_para=["person.ana"])
        text = f"O Claude Opus 5.5 sai do ar em {'/'.join(reversed(on(10, date.today()).split('-')))}. No lugar entra o Claude Opus 5.6."
        self.assertEqual((self.card("claude")["vai_sair"], self.rows("claude")), (text, [text]))
        self.assertEqual([x[:3] for x in self.sent_posts], [("mobile_app_aparelho_exemplo", "CorrerIA · ⏳ Um modelo de IA vai sair do ar", text)])
        S.check_models(on_enable=True)
        self.assertEqual(len(self.sent_posts), 1, "uma vez só")
        e = self.post("central/vistos", {"provedor": "claude"})[1]["central"]["claude"]
        self.assertEqual(("linhas" in e, e["vai_sair"]), (False, text))
        self.assertEqual(self.post("central/modelo", {"provedor": "claude", "modelo": "claude-opus-5-6"})[0], 200)
        self.assertNotIn("vai_sair", self.card("claude"))


@own_tests
class NobodyChooses(House):
    """A fala em texto e o sentido."""

    def ask_vectors(self, kind="SEMANTIC_SIMILARITY"):
        return P.vectors(S.load_config()["gemini_chave"], ["Leite"], kind)

    def new_vectors(self):
        asked = []

        def embed(h, c):
            asked.append(c["requests"][0])
            return 200, {"embeddings": [{"values": vector("Leite")} for _ in c["requests"]]}
        self.f.google.route_list["/models/gemini-embedding-2:batchEmbedContents"] = embed
        return asked

    def test_the_change_of_the_day(self):
        self.home()
        S.publish_central()
        asked = self.new_vectors()
        self.assertEqual(self.public_item["embeddings"]["modelo"], "gemini-embedding-001")
        leave(self, gemini_embedding_001=(date.today().isoformat(), "gemini-embedding-2"))
        S.check_models()
        self.assertEqual(self.public_item["embeddings"]["modelo"], "gemini-embedding-2", "os outros módulos ficam sabendo")
        self.ask_vectors("RETRIEVAL_DOCUMENT")
        self.assertEqual(asked, [{"model": "models/gemini-embedding-2", "content": {"parts": [{"text": "title: none | text: Leite"}]}, "outputDimensionality": 768}], "a tarefa vai no texto")

    def test_gone_before_the_day(self):
        self.home()
        asked = self.new_vectors()
        old = [r for r in self.f.google.route_list if "embedding-001" in r][0]
        self.f.google.route_list[old] = lambda h, c: (404, {"error": {"status": "NOT_FOUND"}})
        with self.assertRaises(P.ProviderError):
            leave(self)
            self.ask_vectors()
        life._gone.clear()
        leave(self, gemini_embedding_001=("2099-01-01", "gemini-embedding-2"))
        self.ask_vectors()
        self.ask_vectors()
        self.assertEqual((len(asked), P.embedding_model()), (2, "gemini-embedding-2"), "a segunda já vai direto")

    def test_the_speech(self):
        self.home()
        leave(self, gemini_transcribe_1=(date.today().isoformat(), "gemini-transcribe-live-2", "gemini-transcribe-2"), gpt_transcribe=(date.today().isoformat(), "gpt-transcribe-2"))
        P.transcribe(S.load_config()["gemini_chave"], b"\0" * 3200)
        self.assertEqual(self.f.requests("google", "/interactions")[-1][3]["model"], "gemini-transcribe-2", "o ao vivo se pede de outro jeito")
        self.assertEqual((P.speech_model("chatgpt"), C.Central.info(S.load_config(), "", "")["transcrever"]["modelo"]), ("gpt-transcribe-2", "gemini-transcribe-2"))


del House, ItemList

if __name__ == "__main__":
    unittest.main()
