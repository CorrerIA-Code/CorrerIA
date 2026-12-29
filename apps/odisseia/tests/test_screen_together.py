"""OdisseIA 0.94.0, no navegador: a Ana e o Beto, cada um no seu celular, com os mesmos títulos na mesma ordem, até o primeiro que os dois querem. A
casa é inventada e o hoje é 24/11/2026."""
import unittest
import unittest.mock as mock

from tests import test_screen as T, test_screen_ticket as I, test_screen_more as M
from tests.support import S

ANA, BETO, CARLA = "person.ana", "person.beto", "person.carla"
GENTE = [{"id": ANA, "nome": "Ana Souza", "usuario": "u-ana", "em_casa": True}, {"id": BETO, "nome": "Beto", "usuario": "u-beto", "em_casa": True},
         {"id": CARLA, "nome": "Carla", "usuario": "u-carla", "em_casa": False}, {"id": "person.davi", "nome": "Davi", "usuario": "", "em_casa": True}]
CORTA = """() => { const f = document.querySelector('.folha') || document.querySelector('#juntos'); return [f.scrollWidth - f.clientWidth,
  [...f.querySelectorAll('button, .juntos-diz *')].filter(b => b.offsetWidth && b.scrollWidth > b.clientWidth + 1).map(b => b.textContent.trim())]; }"""


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Juntos(unittest.TestCase):
    setUpClass = classmethod(T.TestTela.setUpClass.__func__)
    tearDownClass = classmethod(T.TestTela.tearDownClass.__func__)
    setUp = I.Ingresso.setUp
    casa = I.Ingresso.casa
    abrir_ = M.Mais.abrir
    viu = M.Mais.viu
    padrao = T.TestTela.padrao

    def abrir(self, quem, largura=390, tema="light"):
        return self.abrir_(largura, tema, lambda pg: pg.set_extra_http_headers({"X-Remote-User-Id": "u-" + quem}))

    def lista(self, gente=GENTE, n=4, **mais):
        S.JUNTOS.s = None
        self.addCleanup(setattr, S.JUNTOS, "s", None)
        p = mock.patch.object(S, "pessoas", return_value=gente)
        p.start()
        self.addCleanup(p.stop)
        nomes = ["Rio Lua", "Vale Cinza", "O barco que ninguém viu chegar no inverno passado", "Farol"]
        self.casa(*[I.filme(i + 1, nomes[i], duracao=100 + i, ano=2020 + i, generos=["Drama", "Aventura"], quem=[], onde={"assinatura": ["Lume Vídeo"]},
                            sinopse="Uma família inventada passa o verão numa ilha e descobre um farol que ninguém acende há vinte anos.") for i in range(n)], quem=True, **mais)

    def nome(self, pg):
        return pg.inner_text(".folha .sorte-nome")

    def cabe(self, pg, onde):
        for _ in range(20):  # num computador lento, os botões se ajeitam um pouco depois
            if pg.evaluate(CORTA) == [0, []]:
                return
            pg.wait_for_timeout(100)
        self.assertEqual(pg.evaluate(CORTA), [0, []], onde)

    def test_ana_e_beto_ate_o_primeiro_que_os_dois_querem(self):
        for largura, tema in ((390, "light"), (320, "dark"), (1280, "light")):
            with self.subTest(largura=largura):
                self.lista()
                ana = self.abrir("ana", largura, tema)
                self.assertEqual(ana.locator("#juntos").count(), 0)
                ana.click("#quero [data-a=sorteio]")
                ana.locator(".folha [data-a=juntos]").scroll_into_view_if_needed()
                self.foto(ana, f"sorteio-{largura}")
                ana.click(".folha [data-a=juntos]")
                ana.wait_for_selector(".folha [data-a=juntos-comecar]")
                self.assertEqual(ana.evaluate("() => [...document.querySelectorAll('.folha .escolha')].map(b => [b.innerText.trim(), b.classList.contains('on')])"), [["Beto", True], ["Carla", False]], "só quem tem login; de início, quem está em casa")
                self.assertEqual(ana.inner_text(".folha .ajuda"), "4 títulos do Quero ver, um por vez. Beto recebe um aviso no celular.")
                self.padrao(ana, "Escolher juntos, com quem")
                self.foto(ana, f"quem-{largura}")
                with mock.patch.object(S, "juntos_chamar") as chamar:
                    ana.click("[data-a=juntos-comecar]")
                    ana.wait_for_selector("[data-a=juntos-voto]")
                chamar.assert_called_once_with(ANA, [BETO])
                self.assertEqual(ana.inner_text(".folha .juntos-diz").replace("\n", " "), "1 de 4 Beto: não começou")
                self.padrao(ana, "Escolher juntos, votando")
                self.cabe(ana, "votando")
                self.foto(ana, f"voto-{largura}")

                beto = self.abrir("beto", largura, tema)
                beto.wait_for_selector("#juntos")
                self.assertEqual(beto.inner_text("#juntos .lead"), "Ana chamou você para escolher o que ver.")
                self.assertEqual(beto.inner_text(".side-badge >> visible=true"), "1")
                self.cabe(beto, "o cartão do Agora")
                self.foto(beto, f"agora-{largura}")
                beto.click("#juntos [data-a=juntos]")
                ordem = [self.nome(ana)]
                self.assertEqual(self.nome(beto), ordem[0], "os mesmos, na mesma ordem")
                # Ana: não, sim, sim, não. Beto: sim, não, sim
                for v in ("nao", "sim", "sim", "nao"):
                    ana.click(f"[data-a=juntos-voto][data-v={v}]")
                    ana.wait_for_function("a => { const n = document.querySelector('.folha .sorte-nome'); return !n || n.innerText !== a; }", arg=ordem[-1])
                    if ana.locator(".folha .sorte-nome").count():
                        ordem.append(self.nome(ana))
                self.assertEqual(ana.inner_text(".folha .juntos-diz"), "Falta quem não terminou")
                self.assertEqual(ana.inner_text(".folha .juntos-outros"), "Beto: não começou")
                self.foto(ana, f"espera-{largura}")
                self.assertEqual(ana.locator(".side-badge >> visible=true").count(), 0, "nada espera a Ana")
                for i, v in enumerate(("sim", "nao", "sim")):
                    beto.wait_for_function("n => document.querySelector('.folha .sorte-nome').innerText === n", arg=ordem[i])
                    beto.click(f"[data-a=juntos-voto][data-v={v}]")
                for pg in (beto, ana):  # na Ana, sozinho, pela conferência de 2 em 2 segundos
                    pg.wait_for_selector(".folha .juntos-diz:has-text('Todos querem ver')")
                    self.assertEqual(self.nome(pg), ordem[2])
                self.padrao(ana, "o resultado")
                self.cabe(ana, "o resultado")
                self.foto(ana, f"achou-{largura}")
                ana.click(".folha [data-a=abrir-sorteado]")
                ana.wait_for_selector(".folha [data-a=sit]")
                ana.keyboard.press("Escape")
                ana.wait_for_selector(".folha .juntos-diz")
                ana.keyboard.press("Escape")
                ana.wait_for_selector(".folha .sorte-nome")  # a do O que ver hoje, embaixo
                ana.keyboard.press("Escape")
                ana.wait_for_selector("#juntos .lead")
                self.assertEqual(ana.inner_text("#juntos .lead"), f"Todos querem ver {ordem[2]}.")
                self.assertEqual(ana.locator(".side-badge >> visible=true").count(), 0, "o resultado já foi visto aqui")
                ana.click("#juntos [data-a=juntos-sair]")
                ana.wait_for_selector("#juntos", state="detached")
                beto.click("[data-a=juntos-seguir]")
                beto.wait_for_selector("[data-a=juntos-voto]")
                self.assertEqual((self.nome(beto), beto.inner_text(".folha .juntos-diz span")), (ordem[3], "3 de 3"))

    def foto(self, pg, nome):
        import os
        if os.environ.get("ODISSEIA_FOTOS"):
            pg.wait_for_timeout(350)
            pg.screenshot(path=os.path.join(os.environ["ODISSEIA_FOTOS"], f"juntos-{nome}.png"))

    def test_mudar_a_resposta_o_mais_votado_e_o_fim(self):
        self.lista(n=2)
        S.JUNTOS.comecar(BETO, [ANA], ["t0000f001", "t0000f002"], [ANA, BETO], {"t0000f001", "t0000f002"})
        ana = self.abrir("ana")
        ana.click("#juntos [data-a=juntos]")
        ana.click("[data-a=juntos-voto][data-v=nao]")
        ana.wait_for_selector(".folha .sorte-nome:has-text('Vale Cinza')")
        ana.click("[data-a=juntos-voltar]")
        ana.wait_for_selector(".folha .sorte-nome:has-text('Rio Lua')")
        self.assertEqual(ana.locator("[data-a=juntos-voltar]").count(), 0)
        ana.click("[data-a=juntos-voto][data-v=sim]")
        ana.wait_for_selector(".folha .sorte-nome:has-text('Vale Cinza')")
        ana.click("[data-a=juntos-voto][data-v=nao]")
        ana.click("[data-a=juntos-fechar]")
        ana.wait_for_selector(".folha .juntos-diz:has-text('O mais votado: 1 de 2 quer ver')")
        self.assertEqual(self.nome(ana), "Rio Lua")
        ana.click("[data-a=juntos-seguir]")
        ana.wait_for_selector("[data-a=juntos-fechar]")
        S.JUNTOS.votar(BETO, "t0000f001", False, {"t0000f001", "t0000f002"})
        ana.wait_for_selector(".folha .juntos-outros:has-text('Beto: 1 de 2')")
        S.JUNTOS.sair(BETO, {"t0000f001", "t0000f002"})
        ana.wait_for_selector(".folha .vazio:has-text('A escolha terminou.')")
        ana.keyboard.press("Escape")
        ana.wait_for_selector("#juntos", state="detached")

    def test_ninguem_quis_e_o_cartao_no_meio(self):
        self.lista(n=2)
        ids = ["t0000f001", "t0000f002"]
        S.JUNTOS.comecar(ANA, [BETO], ids, [ANA, BETO], set(ids))
        ana = self.abrir("ana")
        self.assertEqual(ana.inner_text("#juntos .lead"), "A sua escolha está aberta.")
        S.JUNTOS.votar(ANA, ids[0], False, set(ids))
        ana.reload()
        self.assertEqual(ana.inner_text("#juntos .lead"), "Falta 1 título para você.")
        S.JUNTOS.votar(ANA, ids[1], False, set(ids))
        ana.reload()
        self.assertEqual(ana.inner_text("#juntos .lead"), "Você respondeu tudo. Falta quem não terminou.")
        for i in ids:
            S.JUNTOS.votar(BETO, i, False, set(ids))
        ana.reload()
        self.assertEqual(ana.inner_text("#juntos .lead"), "Ninguém quis ver nenhum deles.")
        ana.click("#juntos [data-a=juntos]")
        self.assertEqual(ana.inner_text(".folha .juntos-diz"), "Ninguém quis ver nenhum deles")
        self.assertEqual(ana.locator(".folha-pe button").count(), 0)

    def test_quem_pode_e_o_que_serve(self):
        self.lista(gente=[dict(GENTE[0]), dict(GENTE[1], usuario="")])
        pg = self.abrir("ana")
        pg.click("#quero [data-a=sorteio]")
        pg.wait_for_selector(".folha .sorte-nome")
        self.assertEqual(pg.locator(".folha [data-a=juntos]").count(), 0, "só a Ana tem login")
        self.lista(gente=GENTE[:3])
        d = S.ler()
        for t in d["titulos"][:3]:
            t["quem"] = [ANA, BETO]
        S.salvar_titulos(d)
        pg = self.abrir("ana")
        pg.click("#quero [data-a=sorteio]")
        pg.click(".folha [data-a=juntos]")
        pg.click("[data-a=juntos-quem]:has-text('Carla')")
        self.assertEqual(pg.inner_text(".folha .vazio"), "Poucos títulos servem a todos. Volte e mude o tempo, a idade ou quem vai ver.")
        self.assertTrue(pg.is_disabled("[data-a=juntos-comecar]"))
        pg.click("[data-a=juntos-quem]:has-text('Carla')")
        pg.click("[data-a=juntos-quem]:has-text('Beto')")
        self.assertEqual(pg.inner_text(".folha .vazio"), "Escolha com quem você vai escolher.")
        pg.click("[data-a=juntos-quem]:has-text('Beto')")
        S.JUNTOS.comecar(CARLA, [BETO], ["t0000f001", "t0000f002"], [CARLA, BETO], {"t0000f001", "t0000f002"})
        pg.click("[data-a=juntos-comecar]")
        self.viu(pg, "Outras pessoas estão escolhendo agora. Espere elas terminarem.")
        self.assertTrue(pg.is_visible("[data-a=juntos-comecar]"), "a janela fica")

    def test_o_toque_no_aviso(self):
        """O Home Assistant diz /juntos na mensagem de sempre: o app abre a escolha, ou diz que terminou."""
        self.lista()
        ids = ["t0000f001", "t0000f002"]
        S.JUNTOS.comecar(BETO, [ANA], ids, [ANA, BETO], set(ids))
        pg = self.abrir("ana")
        pg.route("**/capa-de-fora", lambda r: r.fulfill(content_type="text/html", body=f'<iframe src="{self.base}/" style="width:390px;height:760px"></iframe>'))
        pg.goto(self.base + "/capa-de-fora")
        fr = pg.frame_locator("iframe")
        fr.locator("#juntos").wait_for()
        manda = lambda p: pg.evaluate("p => frames[0].postMessage({ type: 'home-assistant/properties', route: { path: p } }, '*')", p)
        manda("/juntos")
        fr.locator(".folha [data-a=juntos-voto]").first.wait_for()
        S.JUNTOS.s = None
        manda("/mais")
        manda("/juntos")
        fr.locator("#toast:has-text('A escolha terminou.')").wait_for()


if __name__ == "__main__":
    unittest.main()
