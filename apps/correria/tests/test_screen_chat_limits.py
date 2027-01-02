"""A Conversa da tela (ai/screen_chat.py), com a IA e os módulos de mentira: o arquivo que passa do tamanho, as fotos sem legenda, o Desfazer, a etapa da ronda com foto, as mensagens de antes e a procura."""
import unittest
import unittest.mock as mock

from tests.base import import_server

import_server()
from ai import screen_chat as C  # noqa: E402
from data import conversation_store as K  # noqa: E402

KEY = "u-ana"
ANA = {"id": "person.ana", "nome": "Ana"}
JPG, PDF = "image/jpeg", "application/pdf"


def photo(kind=JPG, name="", size=12, **k):
    return {"nome": name, "tipo": kind, "b64": "A" * size, **k}


class Base(unittest.TestCase):
    def setUp(self):
        K.remove_all(KEY)
        self.addCleanup(K.remove_all, KEY)
        self.asked, self.to_apps, self.told, self.scam, self.says, self.receive = [], [], [], [], ("ok", ["ResolvIA"], False), set()
        self.apps = [{"app": a, "nome": n, "anexos": [JPG]} for a, n in (("gerencia", "GerencIA"), ("resolvia", "ResolvIA"), ("inventario", "InventarIA"))]
        context = mock.Mock()
        context.APPS.item_list.side_effect = lambda: self.apps
        context.APPS.choose.side_effect = lambda text, last, kind=None: self.apps[0] if self.apps and kind else None
        context.APPS.ask.side_effect = lambda app, text, hist, *a, **k: self.to_apps.append(app["app"]) or self.told.append(hist[-1]["texto"] if hist else "") or "li"
        context.TOOL_DEF.has.return_value = True
        context.TOOL_DEF.they_receive.side_effect = lambda kind: self.receive if kind else set()
        for target, name, value in ((C, "context", context), (C.config, "load_config", lambda c={**C.config.load_config(), "ia_on": True}: c), (C.answer, "answer_ai", self.ai), (C.answer, "file_mb", lambda c: 1), (C.answer, "photo_for_tool", lambda *a, **k: False),
                                    (C.answer, "store_photo", mock.Mock()), (C.answer, "store_pending", mock.Mock()), (C.scam_check, "is_scam", lambda *a, before="": self.scam.append(before)), (C.round_steps, "ACTIVE_ROUNDS", {}), (C.settings, "log", lambda *a: None),
                                    (C.answer, "DONE_ONES", {})):
            self.swap(target, name, value)

    def swap(self, target, name, value):
        p = mock.patch.object(target, name, value)
        p.start()
        self.addCleanup(p.stop)

    def ai(self, key, text, hist, person, *a, **k):
        self.asked.append((text, [m["texto"] for m in hist]))
        for name, value in getattr(self, "channel", {}).items():
            setattr(C.settings.CHANNEL, name, value)
        return self.says

    def talk(self, text="", *photos, **k):
        """(o que a pessoa mandou, o que voltou), como a tela recebe."""
        return C.talk({"texto": text, "anexos": list(photos), **k}, ANA, KEY)["mensagens"][-2:]


class TheFiles(Base):
    def test_the_biggest(self):
        """O de um megabyte passa; o pouco maior diz quantos cabem."""
        self.talk("", photo(size=4 * 1024 * 1024 // 3))
        with self.assertRaises(ValueError) as e:
            self.talk("", photo(size=4 * 1024 * 1024 // 3 + 8))
        self.assertEqual(str(e.exception), "O arquivo passa de 1 MB: mande um menor.")

    def test_its_name(self):
        """O nome que veio; sem nome, o que é; com mais de um, quantos são."""
        for photos, name in (((photo(name="nota.jpg"),), "nota.jpg"), ((photo(),), "Foto"), ((photo(PDF),), "PDF"), ((photo(), photo()), "2 fotos"), ((photo(), photo(PDF)), "2 arquivos")):
            self.assertEqual(self.talk("", *photos)[0]["anexo"], name)

    def test_the_thumbnails(self):
        mini = "data:image/jpeg;base64,AAAA"
        self.swap(C.answer, "MINI_RE", mock.Mock(match=lambda text: text == mini))
        for photos, got in (((photo(mini=mini),), (mini, None)), ((photo(mini=mini), photo(mini=mini)), (mini, [mini] * 2)), ((photo(), photo(mini="x")), (None, None))):
            me = self.talk("", *photos)[0]
            self.assertEqual((me.get("mini"), me.get("minis")), got)

    def test_who_reads_it(self):
        """Uma foto só, ou com legenda, vai para o módulo que lê; várias sem legenda, para a IA com as ferramentas."""
        self.receive = {"resolvia"}
        for text, n, ai in (("", 1, []), ("", 2, ["Mandei 2 fotos."]), ("", 3, ["Mandei 3 fotos."]), ("leia", 2, [])):
            self.asked.clear()
            self.to_apps.clear()
            self.talk(text, *[photo()] * n)
            self.assertEqual(([t for t, _ in self.asked], self.to_apps), (ai, [] if ai else ["gerencia"]), (text, n))
        self.swap(C.answer, "photo_for_tool", lambda *a, **k: True)
        for text, said in (("", "Mandei uma foto."), ("guarda", "guarda")):
            self.talk(text, photo())
            self.assertEqual(self.asked[-1][0], said)

    def test_where_else_it_goes(self):
        """Depois de um módulo ler, a resposta diz de qual arquivo veio e quais outros o recebem; numa pergunta sem arquivo, nada disso."""
        self.receive = {"gerencia", "resolvia"}
        answer = self.talk("leia", photo(name="nota.jpg"))[1]
        self.assertEqual((answer["arquivo"], answer["outros"]), ("nota.jpg", [{"app": "resolvia", "nome": "ResolvIA"}]))
        answer = self.talk("e agora?")[1]
        self.assertEqual(("arquivo" in answer, "outros" in answer), (False, False))
        self.channel = {"file": True}
        self.assertEqual(self.talk("e o total?")[1]["arquivo"], "nota.jpg", "a IA releu o arquivo de antes")

    def test_nobody_to_read(self):
        """Sem nenhum módulo; ou com módulos, e nenhum que leia aquilo."""
        self.says = None
        for apps, photos, says in ([], (), C.app_tools.NO_APP), ([], (photo(),), C.app_tools.NO_APP), (self.apps, (), C.app_tools.NO_APP), (self.apps, (photo(),), C.app_tools.CANNOT_READ):
            self.apps = apps
            self.swap(C.context.APPS, "choose", lambda *a, **k: None)
            self.assertEqual(self.talk("" if photos else "oi", *photos)[1]["texto"], C.whatsapp.to_whatsapp(says))


class TheAnswer(Base):
    def test_what_goes_with_it(self):
        """As ferramentas e as fontes só quando há, e só as desta resposta."""
        answer = self.talk("oi")[1]
        self.assertEqual(("usou" in answer, "fontes" in answer), (False, False))
        used, sources = [{"ferramenta": "x"}], [{"url": "https://a.exemplo"}]
        self.channel = {"did_use": used, "sources": sources}
        answer = self.talk("oi")[1]
        self.assertEqual((answer["usou"], answer["fontes"]), (used, sources))
        self.says = None
        answer = self.talk("oi")[1]
        self.assertEqual(("usou" in answer, "fontes" in answer), (False, False), "a IA não respondeu: as dela não valem")

    def test_undo(self):
        """O Desfazer leva à IA o que foi feito; e o que se confere de golpe é a mensagem de antes da pessoa, nunca num desfazer."""
        done = {"em": C.time.time(), "acoes": [{"ferramenta": "resolvia_criar", "argumentos": {"nome": "a"}, "resultado": "Criada, id t1"}]}
        self.talk("primeira mensagem")
        self.scam.clear()
        C.answer.DONE_ONES["tela:" + KEY] = done
        self.talk("desfaz", desfazer=True)
        self.assertEqual(self.scam, [])
        self.assertIn('resolvia_criar({"nome": "a"}) → Criada, id t1', self.asked[-1][1][-1])
        self.talk("é golpe?")
        self.assertEqual(self.scam, ["desfaz"])
        with self.assertRaises(ValueError):
            self.talk("desfaz", desfazer=True)

    def test_the_photo_of_a_round(self):
        """No meio de uma ronda, a foto é da etapa: para a ferramenta dela; para o módulo dela que lê; ou a resposta diz que ali não dá."""
        C.round_steps.ACTIVE_ROUNDS[KEY] = {"id": "casa", "etapas": ["x"], "i": 0, "onde": "Sala"}
        for name, value in (("stage_of", lambda *a: {"app": "resolvia", "nome_app": "ResolvIA"}), ("context", lambda *a: "(etapa)"), ("attachment_context", lambda *a: "(a foto é da etapa)"), ("without_attachment", lambda *a: "aqui não dá")):
            self.swap(C.rounds, name, value)
        for receives, reads, asked, to_apps, says in (({"resolvia"}, [], [["(etapa)", "(a foto é da etapa)"]], [], "ok"), (set(), [JPG], [], ["resolvia"], "li"), (set(), [], [], [], "aqui não dá")):
            self.asked.clear()
            self.to_apps.clear()
            self.receive, self.apps[1]["anexos"] = receives, reads
            answer = self.talk("", photo())[1]
            self.assertEqual(([h[-2:] for _, h in self.asked], self.to_apps, answer["texto"]), (asked, to_apps, says), (receives, reads))
        self.assertEqual(self.told, ["(etapa)"], "o módulo que lê não recebe o recado das ferramentas")
        self.talk("pronto")
        self.assertNotIn("(a foto é da etapa)", self.asked[-1][1])


class TheConversation(Base):
    def put(self, **texts):
        K.put(KEY, [{"id": i, "titulo": f"Conversa {i}", "atualizada": f"2099-01-0{n}", "mensagens": [{"papel": "eu", "texto": t} for t in rows]} for n, (i, rows) in enumerate(texts.items(), 1)], current=next(iter(texts)))

    def test_the_page(self):
        """As últimas 40, e quantas ficaram antes."""
        self.put(a=[str(n) for n in range(45)])
        for seen, start, count in (("", 0, 40), ("a", 2, 43), ("b", 2, 40)):
            page = C.conversation_page(KEY, seen, start)
            self.assertEqual((len(page["mensagens"]), page["anteriores"]), (count, 45 - count))

    def test_the_search(self):
        """Sem acento acha o que tem acento; as palavras em qualquer ordem; e só nas mensagens que têm todas."""
        self.put(a=["A ração do Rex acabou", None], b=["nada", "O Rex comeu ração"], c=["Ração só"])
        found = lambda text: {c["id"]: c.get("trecho") for c in C.conversations_screen(KEY, text)["conversas"]}  # noqa: E731
        self.assertEqual(found("racao rex"), {"a": "A ração do Rex acabou", "b": "O Rex comeu ração"})
        self.assertEqual(found("rex racao"), found("racao rex"))
        self.assertEqual(list(found("RAÇÃO")), ["c", "b", "a"])

    def test_the_piece_around_it(self):
        """O corte cai entre duas palavras, com «…» dos lados em que cortou."""
        text = "um dois três quatro cinco seis sete"
        self.assertEqual([C._excerpt(text, q, 5, 6) for q in ("quatro", "um", "sete", "oito")], ["…quatro cinco…", "um dois…", "…sete", ""])
        self.assertEqual(C._excerpt("chave da casa", "chave casa"), "chave da casa", "as duas palavras, a primeira bem no começo")
        self.assertEqual(C._excerpt("chave da rua", "chave casa"), "")

    def test_the_apps_of_the_last_answer(self):
        rows = [{"papel": "ia", "app": "GerencIA"}, {"papel": "ia", "app": "InventarIA, ResolvIA"}, {"papel": "eu", "app": "GerencIA"}, {"papel": "ia"}]
        self.assertEqual(C.last_apps(rows), {"inventario", "resolvia"})
        self.assertEqual(C.last_apps([]), set())

    def test_how_many_left(self):
        """As conversas da tela, as mensagens do WhatsApp e as do registro, somadas."""
        for name, value in (("_stale_limit", lambda: "2026-12-01"),):
            self.swap(C, name, value)
        self.swap(C.conversation_store, "stale", lambda lim: {KEY: ["a", "b"]})
        self.swap(C.store, "read_json", lambda f: {"conversas": {"55": [{"em": "2026-11-01"}, {"em": "2026-12-02"}]}})
        self.swap(C.messages, "_write_conversations", lambda c: None)
        self.swap(C.message_log, "remove_old", lambda lim: 4)
        self.assertEqual(C.clear_stale_conversations(), 7)

    def test_who_is_there(self):
        self.swap(C.home_assistant, "ha_people", lambda: [{"id": "person.ana", "nome": "Ana", "usuario": "u1"}])
        self.swap(C, "user_name", lambda hdr: hdr.get("nome", ""))
        for hdr, name in (({"X-Remote-User-Id": "u1", "nome": "x"}, "Ana"), ({"X-Remote-User-Id": "u2", "nome": "Visita"}, "Visita"), ({}, "Você")):
            self.assertEqual(C.screen_person(hdr)[0]["nome"], name)


if __name__ == "__main__":
    unittest.main()
