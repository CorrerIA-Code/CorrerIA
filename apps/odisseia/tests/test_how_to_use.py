"""A pergunta de como usar o app leva à IA os trechos do manual (o DOCS.md), a resposta traz as telas de que fala, com o Abrir, a ferramenta
como_usar diz o mesmo ao CorrerIA e todo caminho escrito no manual existe na tela. A busca no manual está em test_manual.py. A casa é inventada.
Com ODISSEIA_FOTOS, as capturas vão para a pasta."""
import json
import os
import unittest
import unittest.mock as mock

from tests import test_ia as TI, test_screen as T, test_screen_ticket as I, test_screen_more as M
from tests.support import S

IA = S.IA
LEAVES = ["Mais", "Configurações", "Opções", "O que sai"]
QUESTION = "Como faço para receber um aviso do que sai?"


class InConversation(TI.Base):
    def agent(self, *responses):
        self.requests, queue = [], list(responses)

        def call_fn(instr, photo):
            self.requests.append(instr)
            return json.dumps(queue.pop(0))
        return IA.Agent(S.tool_list.item_list(S.read()), lambda n, a: ("{}", False), call_fn, is_enabled=lambda: '{"avisar_o_que_sai": false}')

    def test_so_a_pergunta_de_como_usar_leva_o_manual(self):
        a = self.agent({"resposta": "Ligue em Mais › Configurações › Opções › O que sai."}, {"resposta": "Dois filmes."})
        r = a.answer([{"papel": "eu", "texto": QUESTION}], {"nome": "Ana"})
        self.assertEqual([list(c) for c in r["caminhos"]], [LEAVES])
        self.assertIn("Manual do OdisseIA:\n[O que sai", self.requests[0])
        self.assertIn('O que está ligado agora: {"avisar_o_que_sai": false}', self.requests[0])
        r = a.answer([{"papel": "eu", "texto": QUESTION}, {"papel": "ia", "texto": "Ligue lá."}, {"papel": "eu", "texto": "Quais filmes eu quero ver?"}], {"nome": "Ana"})
        self.assertNotIn("caminhos", r)
        self.assertNotIn("Manual do OdisseIA", self.requests[1], "a pergunta da lista não gasta nada a mais")

    def test_a_conversa_guarda_as_telas(self):
        r = self.speak(QUESTION)
        self.assertEqual(r["mensagens"][-1]["texto"], "Fica em Mais › Configurações › Opções › O que sai.")
        self.assertEqual(self.ask_for("GET", "/api/conversa")[1]["mensagens"][-1]["caminhos"], [LEAVES])
        self.assertEqual(self.speak("Como faço para montar um submarino?")["mensagens"][-1]["texto"], "Não achei isso no manual do OdisseIA.")

    def test_a_ferramenta(self):
        txt = S.use_tool({"nome": "como_usar", "argumentos": {"pergunta": "receber um aviso do que sai"}})["texto"]
        self.assertIn("\nTelas: Mais › Configurações › Opções › O que sai", txt)
        self.assertIn('O que está ligado agora: {"filmes": true', txt)
        with self.assertRaises(S.tool_list.ToolError) as e:
            S.use_tool({"nome": "como_usar", "argumentos": {"pergunta": " "}})
        self.assertEqual(str(e.exception), "pergunta: o que a pessoa quer saber fazer no OdisseIA.")


# as telas do próprio Home Assistant, que o manual também escreve
OF_HA = {"Dispositivos e serviços", "Aplicativos", "Pessoas", "Assistentes de voz", "Sistema"}
OPENS = """async (nomes) => { const mapa = abreCaminho.mapa(), sabe = abreCaminho.sabe(nomes, mapa); if (!sabe) return 'sem tela';
  const el = await abreCaminho.ir(nomes, Object.assign(mapa, { espera: 600 })), d = t => t.normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toLowerCase();
  return !sabe.resto.length || (el && d(el.textContent).includes(d(nomes[nomes.length - 1]))) ? '' : 'não achei'; }"""


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class OnScreen(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    home = I.Ticket.home
    setUp = I.Ticket.setUp
    open_ = M.More.open_
    default_value = T.TestScreen.default_value

    def photo(self, pg, name):
        if os.environ.get("ODISSEIA_FOTOS"):
            pg.wait_for_timeout(250)
            pg.screenshot(path=os.path.join(os.environ["ODISSEIA_FOTOS"], f"como-usar-{name}.png"))

    def test_a_resposta_com_o_abrir(self):
        for width, theme_name in ((390, "dark"), (320, "light"), (1280, "light")):
            with self.subTest(largura=width):
                S.new_conversation()
                self.home(I.movie(1, "Farol Distante", tmdb=101))
                pg = self.open_(width, theme_name)
                pg.click("#app .chat-top")
                pg.wait_for_selector("#conv-text")
                pg.fill("#conv-text", QUESTION)
                pg.click(".page-sheet [data-a=conv-enviar]:not([disabled])")
                pg.wait_for_selector(".msg-screen")
                self.assertEqual(pg.inner_text(".msg-screen").split("\n"), ["O que sai", "Mais › Configurações › Opções", "Abrir"])
                self.assertTrue(pg.evaluate("(() => { const m = document.querySelector('.msg.ai-mark:last-child').getBoundingClientRect(), t = document.querySelector('.msg-screen').getBoundingClientRect(), b = document.querySelector('.msg-screen .btn').getBoundingClientRect(); return t.right <= m.right && b.right <= t.right && b.height >= 44; })()"), "nada passa da largura")
                self.default_value(pg, "a resposta com o Abrir")
                self.photo(pg, f"resposta-{width}")
                pg.click(".msg-screen [data-a=abre-caminho]")
                pg.wait_for_selector(".page-sheet", state="detached")
                pg.wait_for_selector("#sai")
                pg.wait_for_function("() => { const r = document.querySelector('#sai h2').getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; }")
                self.assertEqual(pg.inner_text("[data-a=aba].on"), "Opções")
                self.photo(pg, f"abriu-{width}")

    def test_pelo_endereco_do_home_assistant(self):
        """O Abrir da Conversa do CorrerIA: /ir/Mais/Configurações/Opções/O que sai, que o Home Assistant passa para a página."""
        self.home(I.movie(1, "Farol Distante", tmdb=101))
        pg = self.nav.new_page(viewport={"width": 1280, "height": 800})
        self.addCleanup(pg.close)
        pg.route("**/casa-falsa.html", lambda r: r.fulfill(content_type="text/html", body="<iframe id='app' src='/' style='width:1200px;height:760px'></iframe>"))
        pg.goto(self.base + "/casa-falsa.html")
        q = pg.frame_locator("#app")
        q.locator("#app .card").first.wait_for()
        for p in ("/ir/%", "/ir/Mais/Configura%C3%A7%C3%B5es/Op%C3%A7%C3%B5es/O%20que%20sai"):  # um endereço quebrado não faz nada
            pg.evaluate("(p) => document.querySelector('#app').contentWindow.postMessage({ type: 'home-assistant/properties', route: { path: p } }, '*')", p)
        q.locator("#sai h2").wait_for()

    def test_todo_caminho_do_manual_existe_na_tela(self):
        self.home(I.movie(1, "Farol Distante", tmdb=101), I.game(1, "Torre do Relógio", "2021-06-15", igdb=701), ia=True, novidades=True, precos=True, gratis=True, correria=True, loja_steam=True)
        with mock.patch.dict(os.environ, {"ODISSEIA_HOST": "a1b2c3d4-odisseia"}):  # o Atalho no celular só aparece no Home Assistant
            pg = self.open_(390)
        bad = []
        for names in S.tool_list.MANUAL.known_items():
            r = pg.evaluate(OPENS, list(names))
            if r and not (r == "sem tela" and names[2:3] and names[2] in OF_HA):
                bad.append(f"{' › '.join(names)}: {r}")
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
