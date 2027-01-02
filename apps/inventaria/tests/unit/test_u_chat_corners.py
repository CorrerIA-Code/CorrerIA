"""O Conversar no limite: o que a IA fica sabendo de cada tela, o que se manda (o tamanho, os arquivos), o manual e a casa sem Home Assistant. Casa de
teste, hoje 04/11/2026; a IA é imitada."""
import base64
import unittest
from unittest import mock

from _boot import UnitBase

from ai import conversation as chat
import settings

JPG, PDF = b"\xff\xd8\xff\xe0" + b"\0" * 40, b"%PDF-1.4 inventado"
TV, SOUND = "sal-007", "sal-009"


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(ai=True, consumiveis=True)
        self.prompts = []

    def line(self, start, screen=None):
        """A primeira linha do contexto que começa assim; None sem nenhuma."""
        return next((x for x in chat.chat_context(screen or {}).split("\n") if x.startswith(start)), None)

    def has(self, part, screen=None):
        return part in chat.chat_context(screen or {})

    def consumables(self, *names):
        area = self.store.create_room({"kind": "consumiveis"})["id"]
        return [it["id"] for it in self.store.create_items([{"room": area, "name": n} for n in names], "Ana")]


class Context(Base):
    def test_the_item_on_the_screen(self):
        """A quantidade, as fotos e o dia do cadastro são os do item; sem quantidade, uma."""
        self.store.item(TV).update(qty="3", createdAt="2026-10-18T10:00:00-03:00", photos=[{"file": "a.jpg"}, {"file": "b.jpg"}])
        self.assertIn("| qtd 3 |", self.line("Item na tela", {"item": TV}))
        self.assertEqual(self.line("Fotos", {"item": TV}), "Fotos: 2. Cadastrado em 2026-10-18.")
        for k in ("qty", "photos", "createdAt"):
            self.store.item(TV).pop(k)
        self.assertIn("| qtd 1 |", self.line("Item na tela", {"item": TV}))
        self.assertEqual(self.line("Fotos", {"item": TV}), "Fotos: 0. Cadastrado em .")

    def test_a_room_with_eighty_items(self):
        """De um cômodo vão 80 itens; do 81º em diante, a conta do que não coube."""
        room = self.store.create_room({"name": "Depósito", "code": "DEP"})["id"]
        self.store.create_items([{"room": room, "name": f"Caixa {n}"} for n in range(80)], "Ana")
        self.assertFalse(self.has("não couberam", {"room": room}))
        self.store.create_items([{"room": room, "name": "Mala"}], "Ana")
        self.assertTrue(self.has("- … e mais 1 que não couberam aqui (são 81 ao todo).", {"room": room}))

    def test_the_search_on_the_screen(self):
        """Com todos os achados no pedido, nada ficou de fora."""
        for total, left in ((2, False), (3, True)):
            self.assertEqual(self.has(f"- … e mais 1 que não couberam aqui (são {total} ao todo).", {"view": "search", "ids": [TV, SOUND], "total": total}), left)
            self.assertEqual(self.has("não couberam", {"view": "search", "ids": [TV, SOUND], "total": total}), left)

    def test_all_the_items_of_the_house(self):
        """Os itens de cada cômodo vêm pelo número, até o limite justo."""
        rows = [i for i in self.store.data["items"] if i["id"] in (TV, SOUND)]
        for it in rows:
            self.store.data["items"].remove(it)
        self.store.data["items"][:0] = [self.by(rows, SOUND), self.by(rows, TV)]
        text = chat.chat_context({})
        self.assertLess(text.index("- SAL-007 "), text.index("- SAL-009 "))
        for limit, left in ((38, False), (37, True)):
            with mock.patch.object(chat, "MAX_CHAT_ITEMS", limit):
                self.assertEqual(self.has("não couberam"), left)

    @staticmethod
    def by(rows, iid):
        return next(i for i in rows if i["id"] == iid)

    def test_the_consumables_by_their_number(self):
        """Os consumíveis também vêm pelo número, e não pela ordem em que estão gravados."""
        self.consumables("Café", "Arroz")
        self.store.data["items"].reverse()
        text = chat.chat_context({})
        self.assertLess(text.index(" Café"), text.index(" Arroz"))

    def test_the_news_screen(self):
        """As novidades e os pareceres só vão quando a tela é a Novidades."""
        for screen, goes in (({"view": "news"}, True), ({"view": "data", "tab": "novidades"}, True), ({"view": "data", "tab": "backup"}, False), ({"view": "home", "tab": "novidades"}, False)):
            self.assertEqual(self.has("Tela Pesquisas da IA › Novidades:", screen), goes, screen)

    def test_the_opinions(self):
        """Os pareceres, a maior nota primeiro; vale o que tem o resumo ou só os pontos fortes."""
        a, b, c = self.consumables("Café", "Arroz", "Vela")
        said = {a: {"nota": 3, "resumo": "Amargo."}, b: {"nota": 4.5, "fortes": ["Rende"]}, c: {}}
        with mock.patch.object(chat.opinion, "par_of", lambda i: said[i]):
            text = chat.chat_context({"view": "news"})
        self.assertIn("Pareceres: 2 de 3 consumíveis avaliados.\n- Arroz: nota 4,5; \n- Café: nota 3; Amargo.\n", text)

    def test_the_tastes_when_the_consumables_are_off(self):
        """Com Usar consumíveis desligado, as marcas amadas e odiadas não vão para a IA."""
        loved, hated = "Marcas e produtos amados", "Marcas e produtos odiados"
        with mock.patch.object(type(self.store), "loved", lambda s: [{"tipo": "marca", "nome": "Lua"}]), mock.patch.object(type(self.store), "disliked", lambda s: [{"tipo": "marca", "nome": "Sol"}]):
            self.assertEqual([self.has(x) for x in (loved, hated)], [True, True])
            self.store.settings["consumiveis"] = False
            self.assertEqual([self.has(x) for x in (loved, hated)], [False, False])


class Files(unittest.TestCase):
    def read(self, datum, name=None):
        return chat.chat_attachments({"anexos": [{"b64": base64.b64encode(datum).decode(), "nome": name}]})[0][1:]

    def test_the_name_of_the_file(self):
        """Sem nome, o PDF é «arquivo.pdf» e a foto, «foto.jpg»."""
        self.assertEqual([self.read(PDF), self.read(JPG), self.read(PDF, " nota  da TV.pdf")],
                         [("application/pdf", "arquivo.pdf"), ("image/jpeg", "foto.jpg"), ("application/pdf", "nota da TV.pdf")])

    def test_fifteen_megabytes(self):
        """15 MB justos entram; um byte a mais, não."""
        size = 15 * 1024 * 1024
        self.assertEqual(self.read(PDF + b"0" * (size - len(PDF)))[0], "application/pdf")
        with self.assertRaises(settings.ApiError):
            self.read(PDF + b"0" * (size - len(PDF) + 1))


class Talk(Base):
    def talk(self, *messages, **body):
        ai = lambda _task, prompt, *a, **k: self.prompts.append(prompt) or "Sim."  # noqa: E731
        with mock.patch.object(settings, "SUPERVISOR_TOKEN", "x"), mock.patch.object(chat.requests, "ai_call_text", ai):
            return chat.ai_chat({"messages": [{"role": r, "text": t, **(x[0] if x else {})} for r, t, *x in messages], **body}, "Ana")

    def spoken(self, *messages):
        self.talk(*messages)
        return self.prompts[-1].split("Conversa até agora:\n")[1].split("\n\nResponda à última")[0]

    def test_what_was_said(self):
        """O que a pessoa escreveu vai numa linha; a resposta da IA guarda os parágrafos. Só a pessoa manda arquivos."""
        said = self.spoken(("user", "Oi\n tudo", {"anexos": ["nota.pdf"]}), ("assistant", "Um\n\nDois", {"anexos": ["x.pdf"]}), ("user", "Certo?", {"anexos": "abc"}))
        self.assertEqual(said, "Pessoa: [mandou nota.pdf] Oi tudo\nAssistente: Um\n\nDois\nPessoa: Certo?")

    def test_the_longest_message(self):
        """A mensagem de agora vai inteira até 60.000 letras; uma de antes é cortada depois do tamanho que a IA relê."""
        self.assertEqual(self.talk(("user", "a" * 60_000))["reply"], "Sim.")
        self.assertApiError(400, self.talk, ("user", "a" * 60_001), msg_part="comprida demais")
        for n, cut in ((chat.CHAT_MAX_CHARS, False), (chat.CHAT_MAX_CHARS + 1, True)):
            self.assertEqual("[…]" in self.spoken(("user", "b" * n), ("user", "E então?")), cut)

    def test_what_is_not_a_conversation(self):
        """Uma conversa que não é uma lista é recusada com a mesma frase da vazia."""
        for raw in (None, [], 5, "abc", {"a": 1}):
            self.assertApiError(400, chat.ai_chat, {"messages": raw}, "Ana", msg_part="Escreva uma mensagem")

    def test_the_manual_only_when_asked(self):
        """O manual entra quando a última mensagem da pessoa pergunta como usar o app."""
        how = {"role": "user", "text": "Como faço para cadastrar um item?"}
        value = {"role": "user", "text": "Quanto vale a TV?"}
        reply = {"role": "assistant", "text": how["text"]}
        self.assertEqual([bool(chat.manual_chat(m)) for m in ([how], [value, reply, how], [value], [how, value], [value, reply], [reply])], [True, True, False, False, False, False])

    def test_the_example_of_the_demonstration(self):
        """Na demonstração, com um arquivo, o exemplo é o do arquivo, mesmo perguntando como usar."""
        message = {"messages": [{"role": "user", "text": "Como faço para cadastrar um item?"}]}
        with mock.patch.object(settings, "AI_MOCK", True), mock.patch.object(chat.time, "sleep"):
            self.assertIn("Fica em ", chat.ai_chat(message, "Ana")["reply"])
            self.assertEqual(chat.ai_chat({**message, "anexos": [{"b64": base64.b64encode(JPG).decode()}]}, "Ana")["reply"], chat.MOCK_CHAT_FILE)

    def test_the_house_without_home_assistant(self):
        """Sem o Home Assistant e sem a pasta media, a IA da Central responde e lê os arquivos; sem ela, diz por quê."""
        body = {"messages": [{"role": "user", "text": "Oi"}]}
        for central in (True, False):
            with mock.patch.object(chat.central_ai, "is_central", lambda e, c=central: c), mock.patch.object(chat.requests, "need_ai_on"), \
                    mock.patch.object(chat.requests, "ai_call_text", lambda *a, **k: "Oi!"), mock.patch.object(chat.requests, "ai_generate", lambda *a, **k: "Li."), \
                    mock.patch.object(settings, "MEDIA_ROOT", "/nao/existe"):
                if central:
                    self.assertEqual([chat.ai_chat(body, None)["reply"], chat.chat_with_files("p", "central.ia", [(PDF, "application/pdf", "n")])], ["Oi!", "Li."])
                else:
                    self.assertApiError(503, chat.ai_chat, body, None)
                    self.assertApiError(500, chat.chat_with_files, "p", "ai_task.x", [])


if __name__ == "__main__":
    unittest.main()
