"""O que fica à mão numa resposta (ai/answer.py), a escuta do Telegram (services/telegram_inbox.py) e as leituras da Tela cheia (board/screen.py), no limite. IA, bot e módulos de mentira."""
import contextlib
import unittest
import unittest.mock as mock

from tests.base import import_server

import_server()
from ai import answer as A  # noqa: E402
from board import screen as S  # noqa: E402
from services import telegram_inbox as T  # noqa: E402

NOW = 1_800_000_000.0
JPG = "image/jpeg"


class Base(unittest.TestCase):
    def swap(self, target, name, value):
        p = mock.patch.object(target, name, value)
        p.start()
        self.addCleanup(p.stop)
        return value


class TheFile(Base):
    def setUp(self):
        self.now = NOW
        self.swap(A.time, "time", lambda: self.now)
        self.swap(A, "PHOTOS", {})
        self.context = self.swap(A, "context", mock.Mock())
        self.context.TOOL_DEF.has.return_value = True

    def test_how_long_it_is_at_hand(self):
        """O arquivo e o que já se leu dele ficam à mão meia hora; o Desfazer, dez minutos."""
        photo = {"nome": "a.jpg", "tipo": JPG, "b64": "x"}
        A.store_photo("k", [photo])
        A.read_of("k")["x"] = "um bolo"
        for passed, kept in ((1799, True), (1801, False)):
            self.now = NOW + passed
            self.assertEqual((A.photos_of("k"), A.read_of("k")), ([photo] if kept else [], {"x": "um bolo"} if kept else {}), passed)
        A.store_photo("outra", [photo])
        self.assertEqual(list(A.PHOTOS), ["outra"], "a velha sai da memória")
        self.assertEqual((A.read_of("nenhuma"), A.UNDO_SEC), ({}, 600))

    def test_what_the_ai_knows_of_it(self):
        self.assertEqual([A.photo_txt(p) for p in ([{"nome": "nota.pdf", "tipo": "application/pdf"}], [{"tipo": "x/y"}], [{}], [{"tipo": JPG}] * 3)], ["nota.pdf, PDF", "arquivo, x/y", "arquivo, arquivo", "3 fotos (foto JPG)"])

    def who(self, text, owners, points, tools=(), recents=()):
        """A foto vai para a IA com as ferramentas? points: quanto a frase fala de cada módulo; quem lê sozinho é o GerencIA."""
        self.context.TOOL_DEF.they_receive.return_value = set(owners)
        self.context.TOOL_DEF.every_one.return_value = [{"id": i} for i in tools]
        self.context.APPS.choose.return_value = {"app": "gerencia"}
        self.context.APPS.item_list.return_value = [{"app": a} for a in ("gerencia", "resolvia", "economia")]
        self.context.APPS.point_list.side_effect = lambda a, text: points.get(a["app"], 0)
        return A.photo_for_tool(text, JPG, recents=recents)

    def test_who_gets_the_photo(self):
        """O módulo de que a frase fala mais; com um ponto já basta, e num empate fica quem lê."""
        for points, tools in (({"resolvia": 1}, True), ({"resolvia": 2, "gerencia": 1}, True), ({"resolvia": 1, "gerencia": 1}, False), ({"gerencia": 1}, False)):
            self.assertIs(self.who("12", ["resolvia"], points), tools, points)
        self.assertEqual([self.who("", ["resolvia"], {}), self.who("", ["resolvia"], {}, recents=["resolvia"]), self.who("guarda", ["resolvia"], {})], [False, True, True])
        for text, owner, tool in (("nota fiscal", "economia", "economia_comprei"), ("meu vale", "gerencia", "gerencia_novo_beneficio")):
            self.assertEqual([self.who(text, [owner], {"gerencia": 9}, tools=t) for t in ([tool], ["outra"], [])], [True, False, False], text)

    def test_the_biggest_file(self):
        """O que cabe na IA que lê, em megabytes inteiros, e no máximo 55."""
        self.swap(A, "ai_of", lambda c, usage: ("claude", ""))
        for fits, most in ((20 * 1024 * 1024, 20), (200 * 1024 * 1024, 55), (20 * 1024 * 1024 - 1, 19)):
            self.swap(A.ai_files, "attachments_fit", lambda prov, n=fits: n)
            self.assertEqual(A.file_mb({}), most)

    def test_the_ai_of_each_use(self):
        """A escolhida, se tem a chave; sem ela, a de conversar."""
        self.swap(A, "who_answers", lambda c: "gemini")
        for chosen, key, ai in (("claude", "x", ("claude", "")), ("claude", "", ("gemini", "")), ("", "", ("gemini", "")), ("ai_task.casa", "", ("ha", "ai_task.casa"))):
            self.assertEqual(A.ai_of({"ia_fotos": chosen, "claude_chave": key, "ia_entidade": "ai_task.x"}, "fotos"), ai)


class TheAnswer(Base):
    def test_the_size_of_the_requests(self):
        """A média das letras por rodada, e quatro letras por token."""
        logs = []
        self.swap(A, "AI_REQUESTS", [])
        self.swap(A.settings, "log", logs.append)
        self.assertIsNone(A.usage_request())
        A.note_request({"letras": [800, 1200], "ferramentas": 10, "todas": 30, "apps": ["GerencIA"], "motivo": "x"})
        A.note_request({"letras": [400], "ferramentas": 20, "todas": 30, "motivo": "x"})
        self.assertEqual(logs, ["IA: 2 rodadas, 1000 letras por rodada (≈ 250 tokens), 10 de 30 ferramentas (GerencIA; x)", "IA: 1 rodada, 400 letras por rodada (≈ 100 tokens), 20 de 30 ferramentas (só o núcleo; x)"])
        self.assertEqual(A.usage_request(), {"perguntas": 2, "rodadas": 1.5, "letras": 800, "tokens": 200, "ferramentas": 15, "todas": 30})

    def test_what_can_be_undone(self):
        """Do que foi feito na hora, só o que deu certo."""
        done = [{"ferramenta": "a", "argumentos": {}, "resumo": "A", "resultado": "ok"}, {"ferramenta": "b", "argumentos": {}, "resumo": "B", "resultado": "caiu", "erro": True}]
        self.swap(A, "grab_pending", lambda *a: None)
        self.swap(A, "context", mock.Mock()).TOOL_DEF.has.return_value = True
        for feitos, kept in ((done, ["a"]), (done[1:], None), ([], None)):
            A.settings.CHANNEL.done_list = None
            self.swap(A, "agent_answer", lambda *a, f=feitos, **k: {"resposta": "ok", "apps": [], "pendente": [], "feitos": f})
            A.answer_ai("x", "oi", [], None, "correria", "CorrerIA")
            self.assertEqual(A.settings.CHANNEL.done_list and [x["ferramenta"] for x in A.settings.CHANNEL.done_list], kept)

    def test_what_the_yes_did(self):
        """O resumo que a IA escreveu; sem ele, o título da ferramenta."""
        context = self.swap(A, "context", mock.Mock())
        context.TOOL_DEF.find.return_value = {"id": "a", "titulo": "Criar", "grava": True, "app": {"app": "resolvia", "nome": "ResolvIA"}, "entrada": {}}
        context.TOOL_DEF.use.return_value = ("Criada.", False)
        self.swap(A, "DONE_ONES", {})
        for summary, kept in (("Comprar ração", "Comprar ração"), ("", "Criar")):
            A.settings.CHANNEL.done_list = None
            A.execute([{"ferramenta": "a", "argumentos": {}, "resumo": summary}], None, "CorrerIA", "x")
            self.assertEqual(A.settings.CHANNEL.done_list[0]["resumo"], kept)


class TheTelegram(Base):
    def setUp(self):
        self.box, self.seconds, self.waits, self.offsets, self.sent, self.recorded = T.Inbox(), 0.0, [], [], [], []
        self.swap(T.time, "monotonic", lambda: self.seconds)
        self.swap(T.settings, "log", lambda *a: None)
        self.swap(T.messages, "record", lambda *a, **k: self.recorded.append(a))
        self.c = {"telegram_on": True}
        self.swap(T.config, "load_config", lambda: self.c)
        self.context = self.swap(T, "context", mock.Mock())
        self.context.TELEGRAM.person_of.return_value = "person.ana"
        self.swap(T.home_assistant, "person_by_id", lambda i: {"id": i, "nome": "Ana"})
        self.swap(T.incoming, "submit", lambda bot, address, who, text: self.sent.append(text))
        self.swap(T.incoming, "answer_message", lambda bot, m, *a: self.sent.append(m["text"]["body"]))

    def listen(self, *answers):
        """A escuta com um Telegram que responde isto; cada resposta: (quantos segundos demorou, o que veio)."""
        left = list(answers)

        def updates(offset):
            self.offsets.append(offset)
            if not left:
                self.box._turn += 1
                return []
            took, found = left.pop(0)
            self.seconds += took
            if isinstance(found, Exception):
                raise found
            return found
        self.box._receive_safely = lambda update, bot: None
        self.box.listen(mock.Mock(updates=updates), self.box._turn, mock.Mock(wait=self.waits.append))

    def test_the_next_message(self):
        """O número seguinte ao da última: nenhuma se perde e nenhuma volta."""
        self.listen((1, [{"update_id": 7}, {"update_id": 9}]), (50, []), (1, [{"update_id": 3}]))
        self.assertEqual(self.offsets, [None, 10, None, 4])

    def test_how_long_it_rests(self):
        """Só descansa um segundo quando o Telegram respondeu na hora e sem nada."""
        self.listen((0, []), (1.5, []), (50, []), (0, [{"update_id": 1}]))
        self.assertEqual(self.waits, [1])

    def test_when_it_falls(self):
        """Cinco segundos a mais a cada queda seguida, até um minuto; ou o que o Telegram pediu."""
        fell = lambda wait=0: T.telegram.TelegramError("fora do ar", wait=wait)  # noqa: E731
        self.listen(*[(0, fell())] * 14, (0, fell(7)), (0, [{"update_id": 1}]), (0, fell()))
        self.assertEqual(self.waits, [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 60, 60, 7, 5])

    def receive(self, clock=1000, **k):
        update = {"message": {"message_id": 1, "from": {"id": 42, **k.pop("sender", {})}, "chat": {"type": "private"}, "text": "oi", "date": 1000, **k}}
        self.queued = []
        self.box._queue = lambda address, work: self.queued.append(work)
        self.swap(T.messages, "already_seen", lambda seen: False)
        self.box.receive(update, mock.Mock(token="1:x", clock=clock, typing=lambda a: contextlib.nullcontext()))
        for work in self.queued:
            work()
        return len(self.queued)

    def test_who_writes(self):
        """Uma pessoa, na conversa com o bot: nem outro bot, nem um grupo, nem um remetente torto."""
        self.assertEqual([self.receive(), self.receive(sender={"is_bot": True}), self.receive(sender={"id": "42"}), self.receive(chat={"type": "group"})], [1, 0, 0, 0])
        self.sent.clear()
        for c, person in (({"telegram_on": False}, "person.ana"), ({"telegram_on": True}, "person.ana")):
            self.c = c
            self.receive()
        self.assertEqual(self.sent, ["oi"], "desligado, a da fila não é respondida")

    def test_what_came_late(self):
        """A mensagem velha recebe um aviso só por minuto, e não é um pedido de agora."""
        late = T.LATE_AFTER + 1001
        for clock in (late, late + 60, late + 61):
            self.receive(clock=clock)
        self.assertEqual(self.sent, [T.LATE, T.LATE])
        self.receive(clock=T.LATE_AFTER + 1000)
        self.assertEqual(self.sent[-1], "oi")

    def test_a_stranger(self):
        """A frase vai uma vez por dia a cada conta; e no registro fica o que a pessoa escreveu, ou a legenda."""
        now = [NOW]
        self.swap(T.time, "time", lambda: now[0])
        for passed, answers in ((0, True), (86399, False), (86401, True)):
            now[0] = NOW + passed
            self.assertIs(self.box._may_answer(7, False), answers, passed)
        self.context.TELEGRAM.person_of.return_value = None
        for n, k in enumerate(({"text": "olá"}, {"text": None, "caption": "a foto"}, {"text": None})):
            self.receive(sender={"id": 100 + n}, **k)
        self.assertEqual([r[2] for r in self.recorded], ["olá", "a foto", "[sem texto]"])

    def test_an_audio(self):
        """O áudio gravado ali e o arquivo ogg são fala; o resto é um arquivo, mesmo sem dizer o tipo."""
        kinds = []
        for message in ({"voice": {"file_id": "a"}}, {"audio": {"file_id": "a", "mime_type": "audio/ogg; codecs=opus"}}, {"audio": {"file_id": "a", "mime_type": "audio/mpeg"}}, {"audio": {"file_id": "a"}}):
            m = T.from_message({"message_id": 1, **message}, "tg:42")
            kinds.append(m and m["type"] == "audio")
        self.assertEqual([bool(k) for k in kinds], [True, True, False, False])

    def test_the_card(self):
        self.context.TELEGRAM.read.return_value = {"people": {"person.ana": {"name": "Ana E."}, "person.beto": {}}, "token": "", "bot": {}}
        self.swap(T.home_assistant, "ha_people", lambda: [{"id": "person.ana", "nome": "Ana"}, {"id": "person.beto", "nome": "Beto"}, {"id": "person.davi", "nome": "Davi"}])
        self.assertEqual([p["account"] for p in T.on_screen(self.c, 0)["people"]], ["Ana E.", "", ""])


class TheFullScreen(Base):
    def test_each_reading_keeps_the_others(self):
        """Um quadro a mais não apaga o que os outros leram."""
        for target, name, value in ((S.feeds, "apps_board", lambda: {"gerencia": 1}), (S.feeds, "rounds_board", lambda: "r"), (S.feeds, "quotas_board", lambda: "c"), (S.now, "health_board", lambda: "s")):
            self.swap(target, name, value)
        for kind, key, value in (("rondas", "correria:rondas", "r"), ("cotas", "correria:cotas", "c"), ("saude", "correria:saude", "s")):
            self.assertEqual(S._board_readings(lambda *ps, k=kind: "atencao" in ps or k in ps), {"gerencia": 1, key: value})
            self.assertEqual(S._board_readings(lambda *ps, k=kind: k in ps), {key: value})
        self.assertIsNone(S._board_readings(lambda *ps: False))

    def test_the_boards_of_the_energy(self):
        """O de hoje, o do mês, a água, o gás e o sol: cada um com a leitura dele, todos juntos ou sozinhos."""
        kinds = {"energia_hoje": "energy", "agua_hoje": "water", "gas_hoje": "gas", "energia_mes": "mes", "solar": "sol"}
        self.swap(S.energy, "energy_board_today", lambda dc="energy": dc)
        self.swap(S.energy, "energy_board_month", lambda est: "mes")
        self.swap(S.energy, "solar_board", lambda: "sol")
        self.swap(S, "visit_now", lambda c: False)
        seen = []
        self.swap(S.pages, "board_pages", lambda q, *a, **k: seen.append({x: y for v in (*a, *k.values()) if isinstance(v, dict) for x, y in v.items() if str(x).startswith("casa:")}))
        for chosen in (list(kinds), *([k] for k in kinds)):
            S._board_of({"ligado": True, "listas": [{"id": k, "pronta": k, "ligada": True, "sensores": []} for k in chosen]}, [], {})
            self.assertEqual(seen[-1], {f"casa:{k}": kinds[k] for k in chosen})

    def test_what_is_off(self):
        """O quadro das rondas, das encomendas e dos assuntos some com a parte dele desligada."""
        for kind, target, name in (("rondas", S.config, "enabled_rounds"), ("encomendas", S.parcels, "has_parcels"), ("assuntos", S.leisure, "topics_enabled")):
            for on in (True, False):
                self.swap(target, name, lambda *a, v=on: v)
                self.assertIs(S.board_disabled(kind), not on, kind)

    def test_the_photos(self):
        """Precisa da CronologIA que as mostra; no modo de desenvolver, não."""
        for token, dev, version, ok in (("x", False, (1, 261, 0), True), ("x", False, (1, 260, 9), False), ("", True, (), True), ("x", True, (), False), ("", False, (), False)):
            self.swap(S.settings, "TOKEN", token)
            self.swap(S.settings, "DEV", dev)
            self.swap(S.state, "panel_version", lambda v=version: v)
            self.assertEqual(S.without_photo_panel() == "", ok, (token, dev, version))

    def test_where_the_photos_come_from(self):
        """O endereço do álbum e a pasta são conferidos antes de gravar; as outras mudanças não passam por ali."""
        checked = []
        self.swap(S.config, "load_config", lambda: {"quadros_on": True, "quadro": {}})
        self.swap(S.config, "write_config", lambda c: None)
        self.swap(S.states, "board_states", lambda: ([], {}))
        self.swap(S.board_settings, "do_change", lambda q, args, est: (q, "feito"))
        self.swap(S.photos, "check_source", checked.append)
        for args, sources in (({"album": "https://a.exemplo"}, [{"pronta": "fotos", "album": "https://a.exemplo", "origem": ""}]), ({"fotos_de": S.photos.FROM_FOLDER}, [{"pronta": "fotos", "album": None, "origem": S.photos.FROM_FOLDER}]), ({"ligado": True}, []), ({"fotos_de": "x"}, [])):
            checked.clear()
            self.assertEqual((S.board_change(args), checked), ("feito", sources))

    def test_the_text_for_the_ai(self):
        """O «agora» dos módulos só é lido com um quadro deles; e o que não veio não derruba o texto."""
        asked, seen = [], []
        self.swap(S.feeds, "apps_board", lambda: asked.append(1))
        for target, name, value in ((S, "_board_readings", lambda uses: None), (S, "board_disabled", lambda *a: False), (S.states, "board_states", lambda: ([], {})), (S.states, "energy_board", lambda est: []), (S.states, "weather_forecast", lambda est: []), (S.pages, "text", lambda *a: seen.append(a[5]) or "ok"),
                                    (S, "context", mock.Mock(APPS=mock.Mock(item_list=lambda: [])))):
            self.swap(target, name, value)
        for kind, asks in (("atencao", 1), ("tempo", 0)):
            asked.clear()
            self.swap(S.config, "load_config", lambda k=kind: {"quadros_on": True, "quadro": {"ligado": True, "listas": [{"pronta": k}]}})
            self.assertEqual((S.board_text(), len(asked), seen[-1]), ("ok", asks, None), kind)


if __name__ == "__main__":
    unittest.main()
