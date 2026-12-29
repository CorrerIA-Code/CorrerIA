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
SAI = ["Mais", "Configurações", "Opções", "O que sai"]
PERGUNTA = "Como faço para receber um aviso do que sai?"


class NaConversa(TI.Base):
    def agente(self, *respostas):
        self.pedidos, fila = [], list(respostas)

        def chamar(instr, foto):
            self.pedidos.append(instr)
            return json.dumps(fila.pop(0))
        return IA.Agente(S.ferramentas.lista(S.ler()), lambda n, a: ("{}", False), chamar, ligado=lambda: '{"avisar_o_que_sai": false}')

    def test_so_a_pergunta_de_como_usar_leva_o_manual(self):
        a = self.agente({"resposta": "Ligue em Mais › Configurações › Opções › O que sai."}, {"resposta": "Dois filmes."})
        r = a.responder([{"papel": "eu", "texto": PERGUNTA}], {"nome": "Ana"})
        self.assertEqual([list(c) for c in r["caminhos"]], [SAI])
        self.assertIn("Manual do OdisseIA:\n[O que sai", self.pedidos[0])
        self.assertIn('O que está ligado agora: {"avisar_o_que_sai": false}', self.pedidos[0])
        r = a.responder([{"papel": "eu", "texto": PERGUNTA}, {"papel": "ia", "texto": "Ligue lá."}, {"papel": "eu", "texto": "Quais filmes eu quero ver?"}], {"nome": "Ana"})
        self.assertNotIn("caminhos", r)
        self.assertNotIn("Manual do OdisseIA", self.pedidos[1], "a pergunta da lista não gasta nada a mais")

    def test_a_conversa_guarda_as_telas(self):
        r = self.falar(PERGUNTA)
        self.assertEqual(r["mensagens"][-1]["texto"], "Fica em Mais › Configurações › Opções › O que sai.")
        self.assertEqual(self.pedir("GET", "/api/conversa")[1]["mensagens"][-1]["caminhos"], [SAI])
        self.assertEqual(self.falar("Como faço para montar um submarino?")["mensagens"][-1]["texto"], "Não achei isso no manual do OdisseIA.")

    def test_a_ferramenta(self):
        txt = S.usar_ferramenta({"nome": "como_usar", "argumentos": {"pergunta": "receber um aviso do que sai"}})["texto"]
        self.assertIn("\nTelas: Mais › Configurações › Opções › O que sai", txt)
        self.assertIn('O que está ligado agora: {"filmes": true', txt)
        with self.assertRaises(S.ferramentas.ErroFerramenta) as e:
            S.usar_ferramenta({"nome": "como_usar", "argumentos": {"pergunta": " "}})
        self.assertEqual(str(e.exception), "pergunta: o que a pessoa quer saber fazer no OdisseIA.")


# as telas do próprio Home Assistant, que o manual também escreve
DO_HA = {"Dispositivos e serviços", "Aplicativos", "Pessoas", "Assistentes de voz", "Sistema"}
ABRE = """async (nomes) => { const mapa = abreCaminho.mapa(), sabe = abreCaminho.sabe(nomes, mapa); if (!sabe) return 'sem tela';
  const el = await abreCaminho.ir(nomes, Object.assign(mapa, { espera: 600 })), d = t => t.normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toLowerCase();
  return !sabe.resto.length || (el && d(el.textContent).includes(d(nomes[nomes.length - 1]))) ? '' : 'não achei'; }"""


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class NaTela(unittest.TestCase):
    setUpClass = classmethod(T.TestTela.setUpClass.__func__)
    tearDownClass = classmethod(T.TestTela.tearDownClass.__func__)
    casa = I.Ingresso.casa
    setUp = I.Ingresso.setUp
    abrir = M.Mais.abrir
    padrao = T.TestTela.padrao

    def foto(self, pg, nome):
        if os.environ.get("ODISSEIA_FOTOS"):
            pg.wait_for_timeout(250)
            pg.screenshot(path=os.path.join(os.environ["ODISSEIA_FOTOS"], f"como-usar-{nome}.png"))

    def test_a_resposta_com_o_abrir(self):
        for largura, tema in ((390, "dark"), (320, "light"), (1280, "light")):
            with self.subTest(largura=largura):
                S.nova_conversa()
                self.casa(I.filme(1, "Farol Distante", tmdb=101))
                pg = self.abrir(largura, tema)
                pg.click("#app .chat-top")
                pg.wait_for_selector("#conv-texto")
                pg.fill("#conv-texto", PERGUNTA)
                pg.click(".folha [data-a=conv-enviar]:not([disabled])")
                pg.wait_for_selector(".msg-tela")
                self.assertEqual(pg.inner_text(".msg-tela").split("\n"), ["O que sai", "Mais › Configurações › Opções", "Abrir"])
                self.assertTrue(pg.evaluate("(() => { const m = document.querySelector('.msg.ia:last-child').getBoundingClientRect(), t = document.querySelector('.msg-tela').getBoundingClientRect(), b = document.querySelector('.msg-tela .btn').getBoundingClientRect(); return t.right <= m.right && b.right <= t.right && b.height >= 44; })()"), "nada passa da largura")
                self.padrao(pg, "a resposta com o Abrir")
                self.foto(pg, f"resposta-{largura}")
                pg.click(".msg-tela [data-a=abre-caminho]")
                pg.wait_for_selector(".folha", state="detached")
                pg.wait_for_selector("#sai")
                pg.wait_for_function("() => { const r = document.querySelector('#sai h2').getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; }")
                self.assertEqual(pg.inner_text("[data-a=aba].on"), "Opções")
                self.foto(pg, f"abriu-{largura}")

    def test_pelo_endereco_do_home_assistant(self):
        """O Abrir da Conversa do CorrerIA: /ir/Mais/Configurações/Opções/O que sai, que o Home Assistant passa para a página."""
        self.casa(I.filme(1, "Farol Distante", tmdb=101))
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
        self.casa(I.filme(1, "Farol Distante", tmdb=101), I.jogo(1, "Torre do Relógio", "2021-06-15", igdb=701), ia=True, novidades=True, precos=True, gratis=True, correria=True, loja_steam=True)
        with mock.patch.dict(os.environ, {"ODISSEIA_HOST": "a1b2c3d4-odisseia"}):  # o Atalho no celular só aparece no Home Assistant
            pg = self.abrir(390)
        ruins = []
        for nomes in S.ferramentas.MANUAL.conhecidos():
            r = pg.evaluate(ABRE, list(nomes))
            if r and not (r == "sem tela" and nomes[2:3] and nomes[2] in DO_HA):
                ruins.append(f"{' › '.join(nomes)}: {r}")
        self.assertEqual(ruins, [])


if __name__ == "__main__":
    unittest.main()
