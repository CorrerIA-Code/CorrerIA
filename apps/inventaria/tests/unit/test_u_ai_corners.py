"""O que vai para a IA e o que se faz com a resposta, no limite de cada regra: os pedidos, a central do CorrerIA, a Conversa e as fotos. Casa de teste, hoje 04/11/2026."""
import os
import unittest
import unittest.mock as mock

from _boot import UnitBase

from ai import photo_items as photos, requests_inventaria as requests, usage
import settings


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(ai=True, consumiveis=True, garantia=True)


class Asking(Base):
    def test_where_the_memory_lives(self):
        """A Memória da IA é uma só, na pasta que os módulos dividem."""
        self.assertEqual(requests.MEMORY_FILE, os.path.join(os.path.dirname(settings.SHARE_DIR.rstrip("/")), "familia", "memoria_ia.json"))

    def test_the_json_in_the_middle(self):
        """O objeto no meio da frase é lido, com o ponto colado ou não."""
        for text in ('Aqui: {"a": 1}. Pronto', 'Aqui: {"a": 1}', '{"a": 1} e fim', '```json\n{"a": 1}\n```'):
            self.assertEqual(requests.extract_json(text), {"a": 1}, text)
        self.assertEqual(requests.extract_json("Lista: [1, 2]; fim"), [1, 2])

    def central(self, kind=None, error=None):
        """Um pedido à central do CorrerIA: (o nome do pedido, como ficou no Uso da IA)."""
        sent = []

        def generate(_file, _entity, _key, _app, payload, *a, **k):
            sent.append(payload["task_name"])
            if error:
                raise requests.central_ai.Err(error, "Não deu.")
            return {"data": "ok", "uso": {"tokens": 7}}
        call = usage.AiCall(kind, "", "") if kind else None
        with mock.patch.object(requests.central_ai, "is_central", lambda e: True), mock.patch.object(requests.central_ai, "generate", generate), mock.patch.object(usage._AI_NOW, "call", call, create=True):
            try:
                self.assertEqual(requests.ai_generate("InventarIA: tarefa", "x", "correria.claude"), "ok")
                status = 200
            except settings.ApiError as e:
                status = e.status
        return sent[0], status, call and (call.result, call.usage)

    def test_the_central_of_the_correria(self):
        """O pedido vai com o nome do Uso da IA; a cota fica marcada nele, e sem ninguém medindo também funciona."""
        self.assertEqual(self.central("chat"), ("InventarIA: Conversa por chat", 200, (None, {"tokens": 7})))
        self.assertEqual(self.central("desconhecido"), ("InventarIA: tarefa", 200, (None, {"tokens": 7})))
        self.assertEqual(self.central(), ("InventarIA: tarefa", 200, None))
        self.assertEqual(self.central("chat", "cota"), ("InventarIA: Conversa por chat", 429, ("cota", None)))
        self.assertEqual(self.central("chat", "central_fora"), ("InventarIA: Conversa por chat", 502, (None, None)))
        self.assertEqual(self.central(None, "cota"), ("InventarIA: tarefa", 429, None))


class Photos(Base):
    def asked(self, fn, body, answer=None):
        """(o que o pedido levou: modo, cômodo e se é consumível; os nomes dos itens que voltaram), com a IA de mentira."""
        seen = []
        real = photos.ai_prompt
        with mock.patch.object(settings, "AI_MOCK", True), mock.patch.object(photos.time, "sleep"), \
                mock.patch.object(photos, "ai_prompt", lambda mode, room, *a, consumable=False, **k: seen.append((mode, room and room["id"], consumable)) or real(mode, room, *a, consumable=consumable, **k)):
            r = fn(body)
        return seen[0], [i["name"] for i in r["items"]]

    def test_a_consumable_only_when_it_says(self):
        """Com os consumíveis ligados, a foto de um item da casa continua sendo a de um item da casa."""
        file = self.item("sal-007")["photos"][0]
        identify = lambda **b: self.asked(photos.ai_identify, {"file": file, "room": "sala", **b})  # noqa: E731
        self.assertEqual(identify(mode="single"), (("single", "sala", False), ["Luminária de mesa articulada preta"]))
        self.assertEqual(identify(mode="single", consumivel=True), (("single", "sala", True), ["Pasta de polir"]))
        self.assertEqual(identify(consumivel=True)[0], ("multi", None, True), "vários consumíveis não têm um cômodo")
        self.assertEqual(identify()[0], ("multi", "sala", False))
        self.assertEqual(self.asked(photos.ai_from_message, {"text": "Comprei uma cafeteira"}), (("lido", None, False), ["Cafeteira elétrica"]))
        self.assertEqual(self.asked(photos.ai_from_message, {"text": "Comprei pasta", "consumivel": True})[0], ("lido", None, True))

    def test_what_it_tells_about_the_item(self):
        """O que já está cadastrado vai no pedido: os detalhes e o cômodo da casa; de um bem ou sem cômodo, o tipo dele."""
        it = {"name": "TV", "details": "Tela de 55"}
        living, assets, cons = {"name": "Sala"}, {"name": "Bens", "kind": "bens"}, {"name": "Consumíveis", "kind": "consumiveis"}
        for room, kind, where in ((living, "item da casa", True), (None, "item da casa", False), (assets, "bem de patrimônio", False), (cons, "consumível (produto", False)):
            p = photos.identify_prompt(it, room)
            self.assertIn(f"foto(s) de um {kind}", p)
            self.assertIn("detalhes «Tela de 55»", p)
            self.assertEqual("; cômodo «Sala»" in p, where, room)
            self.assertEqual("; cômodo «" in p, where, room)

    def test_what_it_saw(self):
        """Basta o nome, os detalhes ou a explicação; um faz as vezes do outro, e sem nada pede outra foto."""
        said = lambda **d: (lambda r: (r["name"], r["details"], r["resumo"]))(photos.identify_clean(d))  # noqa: E731
        self.assertEqual(said(name="TV"), ("TV", "", ""))
        self.assertEqual(said(details="Tela"), ("", "Tela", "Tela"))
        self.assertEqual(said(resumo="Uma TV"), ("", "Uma TV", "Uma TV"))
        self.assertEqual(said(details="Tela\r\n\r\n\r\nPés", resumo="Uma TV"), ("", "Tela\n\nPés", "Uma TV"))
        self.assertApiError(422, photos.identify_clean, {})

    def test_the_hint_and_the_folder(self):
        """A dica da pessoa vai no pedido; sem a pasta das mídias, só a IA do CorrerIA recebe a foto."""
        sent = []
        for central, ok in ((True, True), (False, False)):
            with mock.patch.object(settings, "MEDIA_ROOT", "/nao/existe"), mock.patch.object(photos.central_ai, "is_central", lambda e, central=central: central), \
                    mock.patch.object(photos.requests, "photo_entity", lambda: "x"), mock.patch.object(photos.requests, "ai_generate", lambda _t, prompt, *a: sent.append(prompt) or {"name": "TV"}):
                if ok:
                    self.assertEqual(photos.ai_identify_item({"item": "sal-007", "hint": "É a da sala?"})["item"]["name"], "TV")
                else:
                    self.assertApiError(500, photos.ai_identify_item, {"item": "sal-007"})
        self.assertIn("É a da sala?", sent[0])


if __name__ == "__main__":
    unittest.main()
