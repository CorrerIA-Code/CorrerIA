"""O contrato «Adicionar pelo CorrerIA», na tela: o OdisseIA num quadro da mesma origem (como o CorrerIA abre), com ?novo=<tipo>&janela=1, mostra só
a janela do + naquele tipo, avisa a página em volta ({novo: pronto | salvo | fechou, tipo}), obedece à ordem {novo: fechar} e não põe nenhuma
entrada no histórico; o caminho /novo/<tipo> (o link do painel do Home Assistant) abre o app com o Adicionar daquele tipo. A página em volta é de
mentira (servida pelo route do Playwright, na origem do servidor de teste); o servidor, o TMDB e o IGDB de mentira (títulos inventados) são os do
tests/test_screen.py, em portas livres."""
import unittest

from tests import test_screen as T
from tests.support import S

# a página em volta: o quadro, a lista dos avisos (só os do quadro, da mesma origem) e o Home Assistant no alto (o tema)
FRAME = """<!doctype html><html><body style="margin:0"><home-assistant></home-assistant>
<iframe id="q" src="SRC" style="width:600px;height:700px;border:0"></iframe>
<script>document.querySelector('home-assistant').hass = { themes: { darkMode: false } };
window.avisos = [];
addEventListener('message', e => { if (e.origin === location.origin && e.source === document.querySelector('#q').contentWindow) avisos.push(e.data); });
window.ordem = d => document.querySelector('#q').contentWindow.postMessage(d, location.origin);</script></body></html>"""


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class AddViaCorrerIA(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    setUp = T.TestScreen.setUp

    def frame(self, src, before=None, wait="pronto"):
        """A página em volta com o OdisseIA no quadro; devolve (a página, o quadro) depois do primeiro aviso."""
        pg = self.nav.new_page(viewport={"width": 1100, "height": 820}, color_scheme="dark")
        pg.set_default_timeout(8000)
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        self.ready_items = []  # os pedidos que já voltaram
        pg.on("requestfinished", lambda r: self.ready_items.append(r.url))
        self.addCleanup(pg.close)
        self.addCleanup(lambda: self.assertEqual(self.errors, [], "nenhum erro na página"))
        pg.route("**/correria-falso.html", lambda r: r.fulfill(body=FRAME.replace("SRC", src), content_type="text/html"))
        if before:
            before(pg)
        pg.goto(self.base + "/correria-falso.html", wait_until="domcontentloaded")  # o quadro abre depois (o aviso diz)
        self.history_log = pg.evaluate("history.length")
        q = next(f for f in pg.frames if f != pg.main_frame)
        if wait:
            self.notice(pg, wait, duration=20000)  # a primeira página da turma também abre o Chromium
        return pg, q

    def app_ran(self, pg):
        """O app.js do quadro rodou até o fim (o __tecladoCalmo é a última coisa dele): as mensagens já são ouvidas."""
        pg.wait_for_function("() => (document.querySelector('#q').contentWindow || {}).__tecladoCalmo === true", timeout=20000)

    def notices(self, pg):
        return pg.evaluate("avisos")

    def notice(self, pg, new_item, n=None, duration=None):
        """Espera o aviso (o n-ésimo da lista, ou qualquer um) e o devolve."""
        pg.wait_for_function("([novo, n]) => n == null ? avisos.some(a => a.novo === novo) : avisos.length > n && avisos[n].novo === novo", arg=[new_item, n], timeout=duration)
        return next(a for a in self.notices(pg) if a["novo"] == new_item)

    def no_history(self, pg, q):
        # o histórico do quadro é o mesmo da página em volta (o do navegador): nem uma entrada a mais
        self.assertEqual([pg.evaluate("history.length"), q.evaluate("history.length")], [self.history_log] * 2, "nenhuma entrada no histórico")

    def test_so_a_janela_e_quero_ver_salva(self):
        """A página é a janela do + (Filmes escolhido): sem o resto do app, o fundo do cartão, o tema do Home Assistant;
        o Quero ver numa capa grava de verdade e avisa salvo com o nome."""
        pg, q = self.frame("/?novo=filme&janela=1")
        self.assertEqual(self.notices(pg), [{"novo": "pronto", "tipo": "filme"}])
        self.assertEqual(q.inner_text(".dialog-tt"), "Adicionar")
        self.assertEqual(q.get_attribute("[data-a=add-tipo].on", "data-v"), "filme", "já no tipo pedido")
        for outside in ("#app", "#nav", "#sidebar", "#window .veil"):
            self.assertFalse(q.is_visible(outside), outside + ": só a janela")
        box = q.evaluate("(() => { const r = document.querySelector('.page-sheet').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })()")
        self.assertEqual([round(x) for x in box], [0, 0, 600, 700], "a janela ocupa a página toda")
        background, sheet, shadow_el = q.evaluate("""[getComputedStyle(document.body).backgroundColor, getComputedStyle(document.querySelector('.page-sheet')).backgroundColor,
            getComputedStyle(document.querySelector('.page-sheet')).boxShadow]""")
        self.assertEqual((background, shadow_el), (sheet, "none"), "o fundo da página é o do cartão, sem a sombra da janela")
        self.assertEqual(q.evaluate("document.documentElement.dataset.theme"), "light", "o tema do Home Assistant (a página do alto)")
        q.wait_for_selector(".posters .poster")
        q.click("[aria-label='Quero ver A Grande Viagem']")
        self.assertEqual(self.notice(pg, "salvo", 1), {"novo": "salvo", "tipo": "filme", "nome": "A Grande Viagem"})
        self.assertEqual([(t["nome"], t["situacao"]) for t in S.read()["titulos"]], [("A Grande Viagem", "quero")])
        self.no_history(pg, q)

    def test_ja_vi_e_as_colecoes_salvam(self):
        """O Já vi, a coleção inteira na capa e a da janela da coleção (aberta por cima) também avisam salvo."""
        pg, q = self.frame("/?novo=serie&janela=1")
        q.click("[aria-label='Já vi Mar de Estrelas']")
        self.assertEqual(self.notice(pg, "salvo", 1), {"novo": "salvo", "tipo": "serie", "nome": "Mar de Estrelas"})
        self.assertEqual(S.read()["titulos"][0]["situacao"], "visto")
        pg, q = self.frame("/?novo=filme&janela=1")
        q.click("[data-a=add-lista][data-v=colecoes]")
        q.click(".poster:has-text('Coleção A Grande Viagem') [data-a=cz-col-todos][data-v=quero]")
        self.assertEqual(self.notice(pg, "salvo", 1)["nome"], "Coleção A Grande Viagem")
        pg, q = self.frame("/?novo=filme&janela=1")
        q.click("[data-a=add-lista][data-v=colecoes]")
        q.click(".poster:has-text('Coleção A Grande Viagem') .poster-cover")
        q.click(".page-sheet [data-a=col-todos][data-v=visto]")
        self.assertEqual(self.notice(pg, "salvo", 1)["nome"], "Coleção A Grande Viagem")
        self.assertEqual(sorted((t["nome"], t["situacao"]) for t in S.read()["titulos"]),
                         [("A Grande Viagem", "visto"), ("A Grande Viagem 2", "visto"), ("A Grande Viagem 3", "quero"), ("Mar de Estrelas", "visto")],
                         "a coleção em Quero ver, depois Já vi todos nos que saíram, e a série vista")
        self.no_history(pg, q)

    def test_a_ficha_criada_ali_salva_ao_fechar(self):
        """O toque na capa põe em Quero ver e abre a ficha por cima: ainda sem aviso; a caixa da temporada (o selectsheet)
        abre e fecha sem entrada no histórico; a ordem fechar fecha a ficha, e aí vem o salvo."""
        pg, q = self.frame("/?novo=serie&janela=1")
        # o que ainda chega (a lista, a IA) desenha a janela de novo: com a caixa aberta, ela ficaria com a caixa de antes
        q.wait_for_selector(".posters .poster")
        while not any("/api/ia" in u for u in self.ready_items):
            pg.wait_for_timeout(50)
        q.click(".poster:has-text('Mar de Estrelas') .poster-cover")
        q.wait_for_selector(".page-sheet .top-heading")
        self.assertEqual(q.inner_text(".dialog-tt"), "Mar de Estrelas")
        self.assertEqual(S.read()["titulos"][0]["situacao"], "quero")
        q.click("#f-temp", force=True)  # a caixa deixa o toque passar (pointer-events: none) e o select-sheet.js abre a dele
        q.click(".ss-opt:has-text('Temporada 2')")
        q.wait_for_selector(".ss-wrap", state="detached")
        q.wait_for_function("() => document.querySelector('#f-temp').value === '2'")
        self.assertEqual(q.inner_text(".dialog-tt"), "Mar de Estrelas", "a caixa fechou e a ficha ficou")
        self.no_history(pg, q)
        self.assertEqual([a["novo"] for a in self.notices(pg)], ["pronto"], "a ficha aberta ainda não é o fim")
        pg.evaluate("ordem({novo: 'fechar'})")
        self.assertEqual(self.notice(pg, "salvo", 1), {"novo": "salvo", "tipo": "serie", "nome": "Mar de Estrelas"})
        q.wait_for_selector(".page-sheet #add-q")
        self.no_history(pg, q)

    def test_a_ficha_apagada_ali_nao_salva(self):
        """Criou pelo toque na capa e apagou na ficha: nada foi criado; fechar o Adicionar avisa fechou."""
        pg, q = self.frame("/?novo=filme&janela=1")
        q.click(".poster-cover[aria-label^='A Grande Viagem 2']")
        q.wait_for_selector(".page-sheet .top-heading")
        q.click(".dialog-footer [data-a=conf]")
        q.click(".dialog-footer [data-a=apagar]")
        q.wait_for_selector(".page-sheet #add-q")
        self.assertEqual(S.read()["titulos"], [])
        q.click(".page-sheet .close")
        self.assertEqual(self.notice(pg, "fechou", 1), {"novo": "fechou", "tipo": "filme"})
        self.assertNotIn("salvo", [a["novo"] for a in self.notices(pg)])

    def test_fechar_sem_salvar(self):
        """O X avisa fechou; a ordem fechar também; uma mensagem que não é a ordem, ou que não vem da página em volta, não
        fecha; e o fechou vem uma vez só."""
        pg, q = self.frame("/?novo=filme&janela=1")
        q.click(".page-sheet .close")
        self.assertEqual(self.notice(pg, "fechou", 1), {"novo": "fechou", "tipo": "filme"})
        q.wait_for_selector(".page-sheet", state="detached")
        pg, q = self.frame("/?novo=serie&janela=1")
        pg.evaluate("ordem({novo: 'outra'})")
        q.evaluate("window.postMessage({novo: 'fechar'}, location.origin)")
        q.evaluate("history.forward()")  # sem nada à frente na pilha da memória: não leva a página em volta a lugar nenhum
        q.wait_for_timeout(300)
        self.assertTrue(q.is_visible(".page-sheet"), "só a página em volta manda")
        pg.evaluate("ordem({novo: 'fechar'})")
        self.assertEqual(self.notice(pg, "fechou", 1), {"novo": "fechou", "tipo": "serie"})
        pg.evaluate("ordem({novo: 'fechar'})")
        q.wait_for_timeout(300)
        self.assertEqual([a["novo"] for a in self.notices(pg)], ["pronto", "fechou"])
        self.assertEqual(S.read()["titulos"], [])
        self.no_history(pg, q)

    def test_aberta_sozinha(self):
        """O endereço da janela aberto direto, sem a página em volta: a janela abre, salva e fecha sem erro (sem a quem
        avisar), e sem entrada no histórico."""
        pg = self.nav.new_page(viewport={"width": 390, "height": 800})
        pg.set_default_timeout(8000)
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        self.addCleanup(pg.close)
        pg.goto(self.base + "/?novo=serie&janela=1")
        n = pg.evaluate("history.length")
        pg.click("[aria-label='Quero ver Casa no Morro']")
        pg.wait_for_selector(".poster:has-text('Casa no Morro') .poster-status")
        self.assertEqual([t["nome"] for t in S.read()["titulos"]], ["Casa no Morro"])
        pg.click(".page-sheet .close")
        pg.wait_for_selector(".page-sheet", state="detached")
        self.assertEqual(pg.evaluate("history.length"), n)
        self.assertEqual(self.errors, [])

    def test_tipo_que_nao_ha(self):
        """Um tipo desligado (os livros começam desligados), sem a conta (os jogos sem o IGDB) ou que o app não tem: fechou,
        com o erro, e nada de janela."""
        for kind in ("livro", "jogo", "nada"):
            pg, q = self.frame(f"/?novo={kind}&janela=1", wait="fechou")
            self.assertEqual(self.notices(pg), [{"novo": "fechou", "tipo": kind, "erro": "tipo"}], kind)
            self.assertEqual(q.locator(".page-sheet").count(), 0, kind)

    def test_a_ordem_antes_de_abrir(self):
        """A ordem fechar enquanto a janela ainda abre (o estado não chegou): fechou, e a janela não abre depois."""
        stuck = []
        pg, q = self.frame("/?novo=filme&janela=1", before=lambda p: p.route("**/api/estado", lambda r: stuck.append(r)), wait=None)
        self.app_ran(pg)
        pg.evaluate("ordem({novo: 'fechar'})")
        self.assertEqual(self.notice(pg, "fechou", 0), {"novo": "fechou", "tipo": "filme"})
        while not stuck:
            pg.wait_for_timeout(50)
        stuck[0].continue_()
        q.wait_for_function("() => document.body.dataset.screen === 'agora'")
        self.assertEqual(q.locator(".page-sheet").count(), 0)
        self.assertEqual([a["novo"] for a in self.notices(pg)], ["fechou"])

    def test_o_caminho_novo_no_painel(self):
        """No painel do Home Assistant (home-assistant/properties), /novo/<tipo> abre o app com o Adicionar daquele tipo e a
        entrada no histórico de sempre; também quando o caminho chega antes do estado; um tipo desligado abre em Tudo."""
        stuck = []
        pg, q = self.frame("/", before=lambda p: p.route("**/api/estado", lambda r: stuck.append(r) if not stuck else r.continue_()), wait=None)
        self.app_ran(pg)
        do_send = lambda p: pg.evaluate("p => document.querySelector('#q').contentWindow.postMessage({type: 'home-assistant/properties', route: {path: p}}, '*')", p)
        do_send("/novo/serie")
        while not stuck:
            pg.wait_for_timeout(50)
        stuck[0].continue_()
        q.wait_for_selector(".page-sheet #add-q")
        self.assertEqual(q.get_attribute("[data-a=add-tipo].on", "data-v"), "serie")
        self.assertTrue(q.is_visible("#app"), "o app inteiro, não só a janela")
        self.assertEqual(q.evaluate("history.state.folha"), 1, "a entrada no histórico de sempre")
        self.assertEqual(self.notices(pg), [{"type": "home-assistant/subscribe-properties"}], "fora do modo janela, só o pedido de sempre ao painel")
        q.click(".page-sheet .close")
        q.wait_for_selector(".page-sheet", state="detached")
        do_send("/novo/livro")
        q.wait_for_selector(".page-sheet #add-q")
        self.assertEqual(q.get_attribute("[data-a=add-tipo].on", "data-v"), "", "os livros desligados: Tudo")
        do_send("/novo/filme/")
        q.wait_for_function("() => document.querySelector('[data-a=add-tipo].on').dataset.v === 'filme'")
        self.assertEqual(q.locator(".page-sheet").count(), 1, "com o app já aberto, a mesma janela, no tipo novo")


if __name__ == "__main__":
    unittest.main()
