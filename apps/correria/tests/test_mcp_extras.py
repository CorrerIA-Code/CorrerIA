"""Os extras (mcp_extras.py): o MCP Brasil ligado na casa vira uma linha com o Ligar em Outros MCPs. O extra daqui é de mentira e roda nesta máquina."""
import json
import os
import shutil
import unittest
import unittest.mock as mock

from tests import test_screen_read_only_connections
from tests.test_mcp_client import Server
from tests.test_board import Base, S, request_url
from tests.test_screen_last_backup import HomeUpToDate
from integrations import apps
from integrations import mcp_extras as X
from integrations import mcp_client as M

CEP = {"name": "encontracep_consultar_cep_detalhado", "title": "CEP", "description": "Consulta um CEP", "annotations": {"readOnlyHint": True},
       "inputSchema": {"type": "object", "properties": {"cep": {"type": "string"}}, "required": ["cep"]}}
DOLAR = {"name": "brasilapi_consultar_cotacao", "title": "Dólar", "description": "Cotação", "annotations": {"readOnlyHint": True}, "inputSchema": {"type": "object", "properties": {}}}


class Extra(Server):
    """O MCP de mentira com o /health do extra."""

    def __init__(self, app="mcp_brasil"):
        super().__init__(tools=(CEP, DOLAR))
        self.app, self.asked, extra = app, 0, self

        def do_GET(handler):
            extra.asked += 1
            body = json.dumps({"app": extra.app}).encode()
            handler.send_response(200 if handler.path == "/health" else 404)
            handler.send_header("Content-Length", str(len(body)))
            handler.end_headers()
            handler.wfile.write(body)
        self.http.RequestHandlerClass.do_GET = do_GET
        self.base = f"http://127.0.0.1:{self.http.server_address[1]}"


GONE = "http://127.0.0.1:1"


class WithExtra:
    """Um extra ligado e o arquivo dele na pasta share do teste."""

    def turn_on(self):
        self.extra = Extra()
        self.addCleanup(self.extra.close)
        self.extra_folder = os.path.join(S.SHARE_DIR, "mcp_brasil")
        self.addCleanup(shutil.rmtree, self.extra_folder, ignore_errors=True)
        self.write_extra()

    def write_extra(self, **changes):
        os.makedirs(self.extra_folder, exist_ok=True)
        with open(os.path.join(self.extra_folder, "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"app": "mcp_brasil", "nome": "MCP Brasil", "assunto": "dados públicos: feriados e inflação", "resumo": "CEP, dólar e feriados", "url": self.extra.base, "ip_url": None, **changes}, f)


class TheCard(WithExtra, unittest.TestCase):
    def setUp(self):
        self.turn_on()

    def available(self, registered=()):
        return X.available(S.SHARE_DIR, list(registered))

    def test_answers_and_is_not_registered(self):
        self.write_extra(url=GONE, ip_url=self.extra.base)
        self.assertEqual([(x["nome"], x["url"]) for x in self.available()], [("MCP Brasil", self.extra.base + "/mcp")], "o nome da máquina não respondeu; o número, sim")
        self.assertEqual(X.for_screen(S.SHARE_DIR, []), [{"app": "mcp_brasil", "nome": "MCP Brasil", "resumo": "CEP, dólar e feriados"}], "o endereço não vai para a tela")
        asked = self.extra.asked
        self.assertEqual(self.available([{"url": self.extra.base + "/mcp"}]), [])
        self.assertEqual(self.extra.asked, asked, "já ligado: nem pergunta")

    def test_gone_or_somebody_else(self):
        self.extra.app = "outro"
        self.assertEqual(self.available(), [], "outro programa no mesmo endereço")
        self.extra.app = "mcp_brasil"
        self.write_extra(url=GONE)
        self.assertEqual(self.available(), [], "o arquivo ficou, e ele saiu")
        with self.assertRaises(ValueError) as e:
            X.registration(S.SHARE_DIR, [], "mcp_brasil")
        self.assertEqual(str(e.exception), X.OFF)
        shutil.rmtree(self.extra_folder)
        self.assertEqual(self.available(), [])

    def test_only_an_address_inside_the_house(self):
        for bad in ("https://exemplo.com", "http://exemplo.com:8099", "http://8.8.8.8:8099", "http://127.0.0.1", "http://ana:senha@127.0.0.1:80", "http://127.0.0.1:80/outro", "http://127.0.0.1:80?x=1", "file:///etc", "http://[", 3):
            self.write_extra(url=bad)
            self.assertIsNone(X.read_card(S.SHARE_DIR, "mcp_brasil"), bad)
        self.write_extra(app="gerencia")
        self.assertIsNone(X.read_card(S.SHARE_DIR, "mcp_brasil"), "o arquivo de outro")
        for text in ("[]", "{", ""):
            with open(os.path.join(self.extra_folder, "integracao.json"), "w", encoding="utf-8") as f:
                f.write(text)
            self.assertIsNone(X.read_card(S.SHARE_DIR, "mcp_brasil"), text)

    def test_the_words_that_bring_it(self):
        app = {"app": M.build({"nome": "MCP Brasil", "url": self.extra.base}, [])["id"], "nome": "MCP Brasil", "assunto": "", "mcp": True}
        for question in ("qual o CEP da Avenida Paulista?", "quanto está o dólar?", "que dia cai o próximo feriado?", "tem UPA perto?", "usa o MCP Brasil"):
            self.assertGreater(apps.Apps.point_list(app, question), 0, question)
        self.assertEqual(apps.Apps.point_list(app, "marca a tarefa como feita"), 0)


class OnTheServer(WithExtra, Base):
    def setUp(self):
        super().setUp()
        self.turn_on()
        self.addCleanup(S._admin_of.clear)
        S._admin_of.clear()
        p = mock.patch.object(S.admin_only, "manages", return_value=True)
        p.start()
        self.addCleanup(p.stop)

    def post(self, route, body):
        status, reply = request_url(self.url + "/api/mcps/" + route, "POST", body, self.HDR)
        return status, json.loads(reply)

    def test_connects_with_one_touch(self):
        screen = json.loads(request_url(self.url + "/api/mcps", hdr=self.HDR)[1])
        self.assertEqual((screen["mcps"], [x["app"] for x in screen["extras"]]), ([], ["mcp_brasil"]), "desligado de início")
        self.assertNotIn(self.extra.base, json.dumps(screen))
        status, r = self.post("extra", {"app": "mcp_brasil", "url": "http://10.9.9.9/mcp", "nome": "Outro", "todos": True})
        self.assertEqual((status, r["extras"], r["mcps"][0]["nome"], r["mcps"][0]["todos"], len(r["mcps"][0]["ferramentas"])), (200, [], "MCP Brasil", False, 2))
        saved = S.load_config()["mcps"][0]
        self.assertEqual((saved["id"], saved["url"], saved["assunto"], saved["token"]), ("mcpbrasil", self.extra.base + "/mcp", "dados públicos: feriados e inflação", ""), "o endereço é o do arquivo, nunca o da tela")
        tool = S.TOOL_DEF.find("mcpbrasil_encontracep_consultar_cep_detalhado")
        self.assertEqual((tool["grava"], tool["de_fora"]), (False, True), "lê sem o Sim, e o que volta é de fora")
        self.assertEqual(self.post("extra", {"app": "mcp_brasil"}), (400, {"erro": X.OFF}), "já está ligado")
        self.assertEqual([x["app"] for x in self.post("apagar", {"id": "mcpbrasil"})[1]["extras"]], ["mcp_brasil"], "apagado, dá para ligar de novo")

    def test_what_is_not_an_extra(self):
        for app in ("gerencia", "", None, "../correria"):
            self.assertEqual(self.post("extra", {"app": app})[0], 400, app)
        self.assertEqual(S.load_config()["mcps"], [])

    def test_only_who_manages_the_house(self):
        with mock.patch.object(S.admin_only, "manages", return_value=False):
            self.assertEqual(self.post("extra", {"app": "mcp_brasil"}), (403, {"erro": "Só quem administra mexe nos outros MCPs."}))
        self.assertEqual(S.load_config()["mcps"], [])


class OnTheScreen(WithExtra, test_screen_read_only_connections.Screen166):
    photo, fits = HomeUpToDate.photo, HomeUpToDate.fits

    def test_the_line_and_the_button(self):
        self.turn_on()
        self.open_(width=1440, height=900)
        self.pg.evaluate("CORRERIA_TESTE.S.aba = 'mcp'")
        self.go_to("opcoes")
        line = '#mcps li[data-extra="mcp_brasil"]'
        self.pg.wait_for_selector(line)
        self.assertEqual(self.pg.inner_text(line).split("\n"), ["MCP Brasil", "CEP, dólar e feriados", "Ligar"])
        self.assertEqual(self.pg.locator("#mcps .empty-text").count(), 0)
        for width, theme in ((1440, "dark"), (390, "light"), (320, "dark")):
            self.pg.set_viewport_size({"width": width, "height": 900})
            self.pg.emulate_media(color_scheme=theme)
            self.pg.wait_for_timeout(150)
            self.fits()
            self.photo(f"extra-{width}")
        self.extra.slow = 0.4
        self.pg.click(f'{line} [data-a="mc-extra"]')
        self.pg.wait_for_selector(f'{line} button[disabled] >> text=Ligando…')
        self.pg.wait_for_selector('#mcps li[data-mcp="mcpbrasil"]')
        self.assertIn("2 ferramentas · só quem administra usa", self.pg.inner_text('#mcps li[data-mcp="mcpbrasil"]'))
        self.assertIn("MCP Brasil ligado: 2 ferramentas", self.pg.inner_text("#toast"))
        self.assertEqual(self.pg.locator(line).count(), 0)

    def test_it_leaves_while_the_screen_is_open(self):
        self.turn_on()
        self.open_(width=390, height=844)
        self.pg.evaluate("CORRERIA_TESTE.S.aba = 'mcp'")
        self.go_to("opcoes")
        line = '#mcps li[data-extra="mcp_brasil"]'
        self.pg.wait_for_selector(line)
        self.write_extra(url=GONE)
        self.pg.click(f'{line} [data-a="mc-extra"]')
        self.pg.wait_for_function("(t) => document.querySelector('#toast').textContent.includes(t)", arg=X.OFF)
        self.assertFalse(self.pg.locator(f"{line} button").is_disabled())
        self.pg.click('[data-a="aba"][data-v="dados"]')
        self.pg.click('[data-a="aba"][data-v="mcp"]')  # a aba lê de novo
        self.pg.wait_for_selector("#mcps .empty-text >> text=Nenhum MCP.")


for name in [n for n in dir(test_screen_read_only_connections.Screen166) if n.startswith("test")]:  # os testes da classe emprestada já rodam no arquivo dela
    setattr(OnTheScreen, name, None)


if __name__ == "__main__":
    unittest.main()
