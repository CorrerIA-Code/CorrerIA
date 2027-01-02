"""Como o CorrerIA fala com os módulos (integrations/apps.py), com o Home Assistant (integrations/home_assistant.py) e com o «agora» de cada um (board/now.py): a escolha do módulo, as fotos, o que fica guardado e o erro. Sem rede."""
import io
import json
import os
import unittest
import unittest.mock as mock
import urllib.error

from tests.base import import_server, temp_folder

import_server()
from board import now as W  # noqa: E402
from integrations import apps as A  # noqa: E402
from integrations import home_assistant as H  # noqa: E402

NOW = 1_800_000_000.0


class Base(unittest.TestCase):
    def setUp(self):
        self.asked, self.logs, self.answers, self.now = [], [], {}, NOW
        self.swap(A.urllib.request, "urlopen", self.open)
        for module in (A, H):
            self.swap(module.time, "time", lambda: self.now)
        self.swap(H.settings, "log", self.log)
        self.apps = A.Apps(temp_folder(self), self.log)

    def log(self, *a):
        self.logs.append(" ".join(map(str, a)))

    def swap(self, target, name, value):
        p = mock.patch.object(target, name, value)
        p.start()
        self.addCleanup(p.stop)
        return value

    def open(self, req, timeout):
        """Responde pelo fim do endereço: um texto ou JSON, um erro, ou (status, corpo)."""
        self.asked.append((req.full_url, json.loads(req.data or b"null"), timeout))
        a = next(v for k, v in self.answers.items() if req.full_url.endswith(k))
        if isinstance(a, Exception):
            raise a
        if isinstance(a, tuple):
            raise urllib.error.HTTPError(req.full_url, a[0], "x", {}, io.BytesIO(json.dumps(a[1]).encode()))
        return io.BytesIO(a.encode() if isinstance(a, str) else json.dumps(a).encode())


def app(i="gerencia", **k):
    return {"app": i, "nome": dict((a, n) for a, n, _ in A.FAMILY).get(i, i), "assunto": "", "rota": "/perguntar", "url": "http://modulo", "ip_url": "", "ferramentas": "/ferramentas", "chave": "chave-inventada", "anexos": [], **k}


class TheFile(Base):
    def put(self, name, data):
        folder = os.path.join(self.apps.share_dir, name)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, A.ARCHIVE_FILE), "w", encoding="utf-8") as f:
            json.dump(data, f)

    def test_what_each_module_says(self):
        """O arquivo torto fica de fora e os outros entram; o preço do kWh só vale em número."""
        good = {"url": "http://modulo", "chave": "chave-inventada"}
        self.put("economia", [1])
        self.put("memoria", {"url": "http://modulo"})
        for name, price, got in (("gerencia", 0.95, 0.95), ("inventario", True, 0), ("resolvia", "0,95", 0), ("odisseia", 1, 1)):
            self.put(name, {**good, "kwh_preco": price})
        self.assertEqual({a["app"]: a["kwh_preco"] for a in self.apps.item_list()}, {"gerencia": 0.95, "inventario": 0, "resolvia": 0, "odisseia": 1})

    def test_where_it_opens(self):
        for a, panel in (({"painel": "/app/a1b2c3d4_inventario"}, "/app/a1b2c3d4_inventario"), ({"url": "http://a1b2c3d4-inventario:8099/"}, "/app/a1b2c3d4_inventario"), ({"url": "http://192.168.0.9:8099"}, None), ({}, None)):
            self.assertEqual(A.panel_of(a), panel)


class TheChoice(Base):
    def choose(self, text, *apps, last=None):
        with mock.patch.object(self.apps, "item_list", lambda: list(apps)):
            return self.apps.choose(text, last)["app"]

    def test_the_module_of_the_question(self):
        """Quem tem mais palavras do assunto; no empate ou sem nenhuma, o da última pergunta; sem ela, o primeiro."""
        apps = [app("aaa", assunto="jardim piscina"), app("bbb", assunto="piscina garagem")]
        for text, last, chosen in (("limpar o jardim", "bbb", "aaa"), ("ver a garagem", "aaa", "bbb"), ("a piscina", "bbb", "bbb"), ("a piscina", "aaa", "aaa"), ("bom dia", "bbb", "bbb"), ("bom dia", None, "aaa"), ("a piscina", "ccc", "aaa")):
            self.assertEqual(self.choose(text, *apps, last=last), chosen, (text, last))
        self.assertEqual(self.choose("a piscina", *apps, app("ccc", assunto="piscina"), last="ccc"), "ccc")

    def test_the_name_in_the_sentence(self):
        """O nome do módulo vale três palavras, também com a última letra trocada; num de fora com duas palavras, as duas juntas."""
        points = A.Apps.point_list
        plain = lambda **k: app("zzz", **k)  # noqa: E731
        for a, text, score in ((plain(nome="Portão"), "abre o portao", A.VALID_NAME), (plain(nome="Memoria"), "no memorio", A.VALID_NAME), (plain(nome="Mesada"), "no mesado", 0), (plain(nome="Memoria"), "na memorial", 0), (plain(nome=""), "abre o zzz", A.VALID_NAME),
                               (plain(nome="Home Assistant", mcp=True), "no home assistant", A.VALID_NAME), (plain(nome="Home Assistant"), "no home assistant", 0), (plain(nome="Home Assistant", mcp=True), "no assistant home", 0)):
            self.assertEqual(points(a, text), score, (a["nome"], text))


class TheTalk(Base):
    def test_the_error_of_the_ai(self):
        """O erro cru do provedor não é uma resposta: com o código, ou só com a palavra; um texto comprido que fala dele é uma resposta."""
        crude = json.dumps({"error": {"code": 503, "status": "UNAVAILABLE", "message": "x" * 500}})
        for text, error in ((crude, True), ('{"error": {"code": 429, "status": "RESOURCE_EXHAUSTED"}}', True), ("UNAVAILABLE", True), ("O serviço ficou UNAVAILABLE ontem. " + "a" * 400, False), ("Gastou R$ 503 em maio.", False), (None, False), ("", False)):
            self.assertIs(A.raw_error(text), error, str(text)[:40])
        only = [t for t in ("503", "error 503", '{"code": 503}', "The model is overloaded", "high demand") if A.ai_errors.has_code(t) != (A.ai_errors.kind(t) == A.ai_errors.DOWN)]
        self.assertTrue(only)
        for text in only:
            self.assertTrue(A.raw_error(text), text)

    def test_the_photos(self):
        """Duas fotos vão juntas a quem lê mais de uma; uma só vai sozinha."""
        self.answers = {"/perguntar": {"resposta": "ok"}, "/ferramentas": {"texto": "ok"}}
        for several, most, sent in ((["a", "b"], 3, 2), (["a", "b"], None, 0), (["a"], 3, 0), (["a", "b", "c", "d"], 3, 3)):
            self.apps.ask(app(anexos_max=most), "oi", [], None, attachment="a", attachments=several)
            self.assertEqual(len(self.asked[-1][1].get("anexos", [])), sent)
        for several, sent, wait in ((["a", "b"], 2, 150), (["a"], 0, 60), (None, 0, 60)):
            self.apps.use(app(), "ver", {}, None, "CorrerIA", attachment="a", attachments=several)
            self.assertEqual((len(self.asked[-1][1].get("anexos", [])), self.asked[-1][2]), (sent, wait))

    def test_the_biggest_text(self):
        for n, cut in ((10, False), (11, True)):
            self.answers = {"/ferramentas": {"texto": "a" * n}}
            text = self.apps.use(app(), "ver", {}, None, "CorrerIA", maximum=10)
            self.assertEqual((text[:10], text.endswith(A.TOO_LONG)), ("a" * 10, cut))

    def test_why_it_did_not_answer(self):
        """A frase do módulo chega à pessoa; sem ela, a de sempre, e o registro diz o código ou o motivo."""
        for answer, says, log in (((500, {"erro": "Falta a categoria."}), "Falta a categoria.", None), ((500, {}), "O GerencIA não respondeu agora.", "GerencIA: respondeu 500 em /ferramentas"),
                                  (urllib.error.URLError("sem rota"), "O GerencIA não respondeu agora.", "GerencIA: sem resposta de http://modulo/ferramentas (sem rota)"),
                                  (urllib.error.URLError(""), "O GerencIA não respondeu agora.", "GerencIA: sem resposta de http://modulo/ferramentas (URLError)")):
            self.logs.clear()
            self.answers = {"/ferramentas": answer}
            with self.assertRaises(A.AppError) as e:
                self.apps.use(app(), "ver", {}, None, "CorrerIA")
            self.assertEqual((str(e.exception), self.logs), (says, [log] if log else []))

    def test_the_tools_are_kept(self):
        """Por um minuto: o que ele respondeu, e também o «não respondeu»."""
        for answer, error in (({"ferramentas": []}, False), (urllib.error.URLError("x"), True)):
            self.apps = A.Apps(self.apps.share_dir, self.log)
            self.asked.clear()
            self.answers = {"/ferramentas": answer}
            for passed, asks in ((0, 1), (59, 1), (2, 2)):
                self.now += passed
                if error:
                    self.assertRaises(A.NoResponse, self.apps.tools, app())
                else:
                    self.apps.tools(app())
                self.assertEqual(len(self.asked), asks, (error, passed))

    def test_the_tool_with_a_photo(self):
        """Opcional só quando o módulo diz e a ferramenta recebe um arquivo."""
        tool = lambda i, **k: {"nome": i, "titulo": "x", "descricao": "x", **k}  # noqa: E731
        self.answers = {"/ferramentas": {"ferramentas": [tool("a", anexo=["image/jpeg"], anexo_opcional=True), tool("b", anexo=["image/jpeg"]), tool("c", anexo_opcional=True), tool("d", anexo=[], anexo_opcional=True)]}}
        self.assertEqual([f["anexo_opcional"] for f in self.apps.tools(app())["ferramentas"]], [True, False, False, False])


class TheHome(Base):
    def setUp(self):
        super().setUp()
        self.swap(H.settings, "TOKEN", "x")

    def test_the_screen_of_a_module(self):
        """A tela pelo Supervisor, só do módulo ligado que não disse a dele; a resposta torta não derruba o menu."""
        self.swap(H, "_sup_screens", {})
        self.swap(H.context, "APPS", mock.Mock(add=lambda: [dict(a) for a in rows]))
        rows = [{"ligado": on, "tela": screen, "painel": panel} for on, screen, panel in ((True, "", "/app/a"), (True, "/ja", "/app/b"), (False, "", "/app/c"), (True, "", ""))]
        self.answers = {"/a/info": {"data": {"ingress_url": "/api/hassio_ingress/abc/"}}}
        self.assertEqual([a["tela"] for a in H.add_with_screen()], ["/api/hassio_ingress/abc", "/ja", "", ""])
        for bad in ([1], {"data": [1]}, "texto"):
            self.swap(H, "_sup_screens", {})
            self.answers = {"/a/info": bad}
            self.assertEqual(H.supervisor_screen("/app/a"), "")

    def test_the_ais_of_the_house(self):
        """A lista vale um minuto."""
        self.swap(H, "_ais_cache", {"t": 0.0, "v": None})
        read = self.swap(H, "STATES", mock.Mock(read=mock.Mock(return_value=([{"entity_id": "ai_task.casa", "attributes": {"friendly_name": "Casa", "supported_features": 2}}, 5], NOW)))).read
        for passed, asks in ((0, 1), (59, 1), (2, 2)):
            self.now += passed
            self.assertEqual((H.ha_ais(), read.call_count), ([{"id": "ai_task.casa", "nome": "Casa", "imagens": True}], asks))

    def test_the_name_of_a_person(self):
        self.swap(H, "ha_people", lambda: [{"id": "person.ana", "nome": "Ana Exemplo"}])
        self.assertEqual([H.person_by_id(i)["nome"] for i in ("person.ana", "person.davi_neto")], ["Ana Exemplo", "Davi Neto"])

    def test_a_template(self):
        self.swap(H.settings, "HA_API", "http://casa/api")
        self.answers = {"http://casa/api/template": "21 °C"}
        self.assertEqual((H.ha_text("/template", {"template": "x"}), self.asked[0][:2]), ("21 °C", ("http://casa/api/template", {"template": "x"})))


class TheNow(Base):
    def ask(self, i, tools, **k):
        """(o que foi pedido ao módulo, o placar) com estas ferramentas."""
        asked = []
        self.swap(W.context, "APPS", mock.Mock(item_list=lambda: [app(i)], tools=lambda a: {"ferramentas": tools}, use=lambda a, name, args, *b, **c: asked.append((name, args)) or json.dumps({"linhas": []})))
        W.now_apps(None, **k)
        return asked

    def test_what_it_asks(self):
        """As vacinas e os documentos só à CronologIA que os entende; o placar só quando há quem o mostre."""
        family = {"nome": "agora", "entrada": {"properties": {"familia": {}}}}
        for i, tools, k, asked in (("cronologia", [family], {}, [("agora", {"familia": True})]), ("gerencia", [family], {}, [("agora", {})]), ("cronologia", [{"nome": "agora", "entrada": {}}], {}, [("agora", {})]), ("cronologia", [{"nome": "agora"}], {}, [("agora", {})]),
                                   ("cronologia", [{"nome": "placar"}], {"scoreboard": True}, [("placar", {"limite": 1})]), ("cronologia", [{"nome": "placar"}], {}, []), ("gerencia", [{"nome": "placar"}], {"scoreboard": True}, [])):
            self.assertEqual(self.ask(i, tools, **k), asked)

    def test_the_card_of_the_limits(self):
        """Aparece com uma cota lida, mesmo sem nenhum módulo ligado (as do próprio CorrerIA), ou com um módulo ligado, mesmo sem cota."""
        quotas = [{"app": "CorrerIA", "apis": [{"nome": "YouTube", "periodo": "dia", "usadas": 1, "limite": 100, "restam": 99, "real": False}]}]
        self.swap(W.config, "load_config", lambda: {"quadro": {}, "quadros_on": False})
        self.swap(W.screen, "visit_now", lambda c: False)
        self.swap(W.feeds, "_store_apps", lambda *a: None)
        for found, apps, items, shown in ((quotas, [], [], True), ([], [], [], False), ([], [], [app()], True), ([], [{"app": "gerencia", "nome": "GerencIA", "linhas": []}], [], True)):
            self.swap(W, "now_apps", lambda *a, r=apps, **k: (r, None))
            self.swap(W.feeds, "quotas_board", lambda force, q=found: q)
            self.swap(W.context, "APPS", mock.Mock(item_list=lambda i=items: i))
            self.assertEqual("cotas" in W.now_data(None, force=True), shown, (bool(found), len(apps), len(items)))


if __name__ == "__main__":
    unittest.main()
