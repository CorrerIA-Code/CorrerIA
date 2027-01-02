"""O que a tela recebe de uma vez (services/state.py) e as conversas guardadas (data/conversation_store.py): as contas de cada cartão, o título cortado e o pedaço de antes. Tudo inventado."""
import contextlib
import unittest
import unittest.mock as mock

from tests.base import import_server

import_server()
from data import conversation_store as C  # noqa: E402
from data import store  # noqa: E402
from services import state as T  # noqa: E402


class TheScreen(unittest.TestCase):
    def state(self, config=None, kept=None, **context):
        """O estado, com estas escolhas, este STATE e estas partes do context trocadas."""
        real = T.config.load_config
        with contextlib.ExitStack() as s:
            s.enter_context(mock.patch.object(T.config, "load_config", lambda *a: {**real(), **(config or {})}))
            s.enter_context(mock.patch.dict(T.settings.STATE, kept or {}))
            for name, value in context.items():
                target, _, attribute = name.partition("__")
                s.enter_context(mock.patch.object(getattr(T.context, target) if attribute else T, attribute or target, value))
            return T.app_state()

    def test_what_each_module_does(self):
        """Quantas ferramentas são daquele módulo (o perguntar não conta), quantas gravam e o que recebem."""
        tool = lambda app, name, writes=False, **k: {"app": {"app": app}, "nome": name, "grava": writes, **k}  # noqa: E731
        every = [tool("gerencia", "resumo"), tool("gerencia", "lancar", True, anexo=["foto", "pdf"]), tool("gerencia", T.tools.ASK), tool("resolvia", "criar", True, anexo=["foto"]), tool("resolvia", "apagar", True)]
        st = self.state(APPS__public_items=lambda: [{"app": a, "nome": a} for a in ("gerencia", "resolvia", "memoria")], TOOL_DEF__every_one=lambda *a: every)
        self.assertEqual([(a["ferramentas"], a["gravam"], a["guarda"]) for a in st["apps"]], [(2, 1, ["foto", "pdf"]), (2, 2, ["foto"]), (0, 0, [])])

    def test_the_price_of_the_kwh(self):
        """Só com o GerencIA ligado o preço da luz é o dele."""
        for apps, has in ((["gerencia", "resolvia"], True), (["resolvia"], False), ([], False)):
            with mock.patch.object(T.home_assistant, "add_with_screen", lambda: []):
                self.assertIs(self.state(APPS__public_items=lambda: [], TOOL_DEF__every_one=lambda *a: [], APPS__item_list=lambda a=apps, **k: [{"app": x, "nome": x, "ferramentas": []} for x in a])["casa"]["kwh_gerencia"], has)

    def test_the_ai_that_answered_last(self):
        kept = {"ok": False, "erro": "sem crédito", "em": "2026-12-25T10:00", "simulada": False, "nome": "Claude"}
        self.assertEqual(self.state(kept={"ia": kept})["ia"], kept)
        st = self.state(kept={"ia": None})["ia"]
        self.assertEqual((st["ok"], st["erro"], st["em"]), (None, "", None))

    def test_who_read_pages_today(self):
        """No cartão do leitor, só as páginas lidas hoje: nem as perguntas, nem quem não leu nenhuma."""
        used = [{"nome": "EconomIA", "servico": "pagina", "hoje": 3}, {"nome": "GerencIA", "servico": "gerar", "hoje": 9}, {"nome": "MemorIA", "servico": "pagina", "hoje": 0}]
        self.assertEqual(self.state(CENTRAL__used=lambda: used)["leitor"]["hoje"], [{"nome": "EconomIA", "hoje": 3}])

    def test_the_rounds_that_were_done(self):
        """Da mais nova para a mais velha, com a pessoa, o cômodo e quantas perguntas; o que falta fica vazio."""
        name = next(iter(T.rounds.ROUNDS))
        rows = [{"ronda": name, "em": "2026-12-01", "onde": "Sala", "pessoa": "Ana", "perguntas": 4}, {"ronda": name, "em": "2026-12-02"}]
        with mock.patch.object(T.round_steps, "rounds_history", lambda: rows):
            got = [(x["em"], x["onde"], x["pessoa"], x["perguntas"]) for x in self.state()["rondas"]["historico"]]
        self.assertEqual(got, [("2026-12-02", "", "", 0), ("2026-12-01", "Sala", "Ana", 4)])

    def test_when_whatsapp_is_ready(self):
        """O WhatsApp só está pronto com o número, o token e a chave secreta."""
        full = {"numero_id": "100", "token": "token-inventado", "segredo": "segredo-inventado"}
        self.assertEqual([self.state({**full, **{k: "" for k in out}})["pronto"] for out in ((), ("numero_id",), ("token",), ("segredo",))], [True, False, False, False])

    def test_the_visit_button(self):
        """É da CronologIA a partir da 1.252.0, e só com o painel dela na Tela cheia."""
        for panel, version, can in (("http://x/?painel=1", (1, 252, 0), True), ("http://x/?painel=1", (1, 251, 9), False), (None, (1, 252, 0), False)):
            self.assertIs(self.state(dashboard=lambda p=panel: p, panel_version=lambda v=version: v)["visita"]["pode"], can)


class TheConversations(unittest.TestCase):
    def setUp(self):
        C.remove_all("u-ana")
        self.addCleanup(C.remove_all, "u-ana")

    def test_the_title_that_fits(self):
        """Sessenta letras cabem inteiras; com uma a mais, o corte também tem sessenta."""
        self.assertEqual([C.title_of([{"papel": "eu", "texto": "a" * n}]) for n in (59, 60, 61)], ["a" * 59, "a" * 60, "a" * 59 + "…"])

    def test_the_messages_before_one(self):
        """As de antes da posição: antes da primeira não há nenhuma, e antes da segunda há uma."""
        C.put("u-ana", [{"id": "c1", "titulo": "x", "atualizada": "2026-12-01", "mensagens": [{"texto": t} for t in "abc"]}])
        self.assertEqual(["".join(m["texto"] for m in C.messages("u-ana", "c1", until=n)) for n in (0, 1, 2, 3, None)], ["", "a", "ab", "abc", "abc"])

    def test_what_changed_since(self):
        """A que mudou no mesmo instante da última leitura também vem: a tela não pode perder nenhuma."""
        C.put("u-ana", [{"id": f"c{n}", "titulo": "x", "atualizada": f"2026-12-0{n}", "mensagens": []} for n in (1, 2, 3)])
        self.assertEqual([h["id"] for h in C.heads("u-ana", "2026-12-02")], ["c3", "c2"])

    def test_the_list_is_read_once(self):
        """A tela pergunta a cada poucos segundos: sem mudança, o banco não é lido de novo."""
        C.put("u-ana", [{"id": "c1", "titulo": "x", "atualizada": "2026-12-01", "mensagens": []}])
        C._HEADS.clear()
        with mock.patch.object(C.store, "read_rows", mock.Mock(wraps=store.read_rows)) as read:
            self.assertEqual([len(C.heads("u-ana")) for _ in range(3)], [1, 1, 1])
            self.assertEqual(read.call_count, 1)

    def test_the_old_file(self):
        """As conversas do arquivo de antes: a data da primeira mensagem, e sem as linhas tortas."""
        (got,), current = C._from_before([{"papel": "eu", "texto": "Oi", "em": "2025-01-01"}, {"texto": "Olá", "em": "2025-01-02"}])
        self.assertEqual((got["criada"], got["atualizada"], got["titulo"], current), ("2025-01-01", "2025-01-02", "Oi", "c0"))
        rows, current = C._from_before({"atual": "a", "lista": [5, {"id": "a", "mensagens": []}, {"mensagens": []}, {"id": "b", "mensagens": 5}]})
        self.assertEqual(([x["id"] for x in rows], current), (["a"], "a"))


if __name__ == "__main__":
    unittest.main()
