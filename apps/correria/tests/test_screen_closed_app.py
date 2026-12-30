"""CorrerIA 1.170.1 na tela, com um app da família fechado: o Hoje nos apps diz quem não respondeu; a janela do Adicionar fecha com o aviso
(ficava em «Abrindo…» para sempre); a Tela cheia, toda em branco, diz que o CronologIA não respondeu, tem o Sair e abre sozinha quando ele
volta. E o Esc na janela de um app que já pôs o foco num campo dele. Apps e casa de mentira, com Ana e Beto."""
import json
import os
import unittest

from tests import test_screen as T
from tests.base import free_port
from tests.test_rounds import RoundApp, tool_def
from tests.test_screen_states import Base, S

NO_CRONOLOGIA = "O CronologIA não respondeu agora. Tentando de novo…"


class FromScreen(Base):
    FAKE_PANEL, FAKE_APP = T.Screen.FAKE_PANEL, T.Screen.FAKE_APP
    panel_frame, open_new = T.Screen.panel_frame, T.Screen.open_new

    def open_with(self, route, width=1440, height=900, **kw):
        """A tela no computador, com o ingress respondido por rota(o pedido) e sem o monitor todo."""
        self.requested_boards, self.questions = [], []  # o que o quadro carregou e as perguntas «responde?», já respondidas

        def note_down(r):
            if "/api/hassio_ingress/" in r.url:
                (self.requested_boards if r.request.resource_type == "document" else self.questions).append(r.status)

        def before(pg):
            pg.route("**/api/hassio_ingress/**", route)
            pg.on("response", note_down)
            pg.add_init_script("Element.prototype.requestFullscreen = function () { return Promise.resolve(); };")
        self.open_(width=width, height=height, before=before, **kw)
        self.pg.clock.install()

    def until(self, done, ms=3000):
        """O relógio da página anda de ms em ms até feito, com um tempo para os pedidos de cada volta. Com ms=0, só espera."""
        for _ in range(40):
            for _ in range(8):
                if done():
                    return
                self.pg.wait_for_timeout(50)
            if ms:
                self.pg.clock.fast_forward(ms)
        self.fail("não aconteceu")

    def ask(self, times, ms):
        """Espera mais tantas perguntas ao app, uma por vez."""
        for _ in range(times):
            before = len(self.questions)
            self.until(lambda: len(self.questions) > before, ms)


class TodayInApps(FromScreen):
    def enable(self, app, name, rows=None):
        a = RoundApp(name, [tool_def("agora")], {"agora": {"linhas": rows or [], "total": len(rows or [])}})
        self.addCleanup(a.close)
        if rows is None:
            a.url = f"http://127.0.0.1:{free_port()}"  # fechado
        a.publish(S.SHARE_DIR, app)

    def on_card(self):
        S.APPS.item_list(force=True)
        S.APPS._tool_def.clear()
        S.APPS._failures.clear()
        S._now_cache.update(t=0.0, v=None)
        self.addCleanup(S._now_cache.update, t=0.0, v=None)
        self.addCleanup(S.APPS._tool_def.clear)
        S.save_config({"ia_on": False})
        self.open_(waits="#ag-apps")
        return self.pg.evaluate("""[...document.querySelectorAll('#ag-apps .now-app')].map(e => e.dataset.app).concat(
            [...document.querySelectorAll('#ag-apps > p')].map(e => e.className + ': ' + e.innerText.trim()))""")

    def test_o_app_que_nao_respondeu(self):
        self.enable("cronologia", "CronologIA", [{"texto": "Tirar o lixo", "tom": "hoje"}])
        self.enable("resolvia", "ResolvIA")
        self.assertEqual(self.on_card(), ["cronologia", "chart-missing: O ResolvIA não respondeu agora."])

    def test_nenhum_respondeu(self):
        self.enable("cronologia", "CronologIA")
        self.enable("resolvia", "ResolvIA")
        self.assertEqual(self.on_card(), ["chart-empty: CronologIA e ResolvIA não responderam agora."], "o cartão não some")


class Add(FromScreen):
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(S.SHARE_DIR, "inventario"), exist_ok=True)
        with open(os.path.join(S.SHARE_DIR, "inventario", "correria.json"), "w", encoding="utf-8") as f:
            json.dump({"app": "inventario", "nome": "InventarIA", "assunto": "as coisas da casa", "url": self.app.url, "chave": "chave-" + "x" * 30, "versao": "9.9.9",
                       "tela": "/api/hassio_ingress/Inv_TOKEN-1", "painel": "/app/a1b2c3d4_inventario",
                       "novos": [{"tipo": "item", "nome": "Item", "ic": "package"}, {"tipo": "consumivel", "nome": "Consumível", "ic": "spray-can"}]}, f)
        S.APPS.item_list(force=True)
        self.their_notice = "O InventarIA não respondeu agora. Espere um pouco e tente de novo."

    def test_o_app_fechado_fecha_a_janela_com_o_aviso(self):
        self.open_with(lambda r: r.fulfill(status=502, body="502: Bad Gateway", content_type="text/plain"))
        self.open_new("inventario", "inventario:item")
        self.assertIn("Abrindo…", self.text("#add-menu-window"))
        self.until(lambda: not self.pg.locator("#add-menu-window").count())
        self.pg.wait_for_function("t => __avisos.includes(t)", arg=self.their_notice)
        self.pg.wait_for_selector("#add-menu-list #add-menu-sub-inventario:not([hidden])")  # fechada sem salvar: volta ao menu de onde saiu
        self.assertEqual(self.pg.evaluate("document.body.classList.contains('with-new')"), False)

    def test_o_que_responde_tem_tempo_para_abrir(self):
        """Um app devagar não é um app fechado: enquanto a página dele não chega, espera; chegou e não abriu em 30 s, o aviso."""
        stuck = []
        self.open_with(lambda r: stuck.append(r) if r.request.resource_type == "document" else r.fulfill(body="ok"))
        self.open_new("inventario", "inventario:consumivel")
        self.until(lambda: stuck, 0)
        self.ask(8, 5000)
        self.assertEqual((self.pg.locator("#add-menu-window").count(), len(stuck)), (1, 1), "a página dele a caminho: a janela espera, sem recomeçar")
        stuck.pop().fulfill(body=self.FAKE_APP, content_type="text/html")  # o consumível é a janela que não diz «pronto»
        self.pg.frame_locator("#add-menu-window iframe").locator("#nome").wait_for(state="attached")
        self.until(lambda: not self.pg.locator("#add-menu-window").count())
        self.pg.wait_for_function("t => __avisos.includes(t)", arg=self.their_notice)

    def test_a_que_abriu_fica(self):
        self.open_with(lambda r: r.fulfill(body=self.FAKE_APP, content_type="text/html"))
        self.open_new("inventario", "inventario:item")
        self.pg.wait_for_selector("#add-menu-window.ready")
        for _ in range(12):
            self.pg.clock.fast_forward(5000)
        self.pg.wait_for_timeout(100)
        self.assertEqual((self.pg.locator("#add-menu-window.ready").count(), self.questions, self.pg.evaluate("__avisos")), (1, [], []))

    def test_o_esc_chega_a_janela_que_ja_pos_o_foco(self):
        """O ResolvIA, o CronologIA e o MemorIA põem o foco num campo e ouvem o Esc na janela deles; o focus no quadro tirava o foco."""
        dialog = """<!doctype html><meta charset="utf-8"><div id="j"><input id="nome"></div><script>
            const diz = (m) => parent.postMessage({tipo: 'item', ...m}, location.origin);
            document.getElementById('j').addEventListener('keydown', (e) => { if (e.key === 'Escape') diz({novo: 'fechou'}); });
            document.getElementById('nome').focus(); diz({novo: 'pronto'});</script>"""
        self.open_with(lambda r: r.fulfill(body=dialog, content_type="text/html"))
        self.open_new("inventario", "inventario:item")
        self.pg.wait_for_selector("#add-menu-window.ready")
        self.pg.keyboard.type("Pá")
        self.assertEqual(self.pg.frame_locator("#add-menu-window iframe").locator("#nome").input_value(), "Pá", "o foco ficou no campo do app")
        self.pg.keyboard.press("Escape")
        self.pg.wait_for_selector("#add-menu-window", state="detached")


    # a janela de um app: o X apaga tudo e não diz nada, como a de um app que caiu depois de abrir
    FELL = """<!doctype html><meta charset="utf-8"><div id="j"><button id="x">X</button><input id="nome"><button id="salvar">Salvar</button></div><script>
        const diz = (m) => parent.postMessage({tipo: 'item', ...m}, location.origin);
        x.onclick = () => { j.hidden = true; }; salvar.onclick = () => diz({novo: 'fechou', erro: 'salvar'});
        diz({novo: 'pronto'});</script>"""

    def test_a_que_nao_salvou(self):
        """A janela de lá fechou antes de gravar, e o app não gravou: o aviso, com o nome dele."""
        self.open_with(lambda r: r.fulfill(body=self.FELL, content_type="text/html"))
        self.open_new("inventario", "inventario:item")
        self.pg.wait_for_selector("#add-menu-window.ready")
        self.pg.frame_locator("#add-menu-window iframe").locator("#salvar").click()
        self.pg.wait_for_selector("#add-menu-window", state="detached")
        self.pg.wait_for_function("t => __avisos.includes(t)", arg="O InventarIA não salvou. Tente de novo.")
        self.pg.wait_for_selector("#add-menu-list #add-menu-sub-inventario:not([hidden])")

    def test_a_que_ficou_em_branco_fecha(self):
        """O app caiu com a janela aberta, e ela ficou em branco por cima do CorrerIA: nada a fechava."""
        ways = {"Esc no quadro": lambda: self.pg.keyboard.press("Escape"),
                  "Esc fora": lambda: (self.pg.evaluate("document.activeElement.blur()"), self.pg.keyboard.press("Escape")),
                  "Voltar": lambda: self.pg.evaluate("history.back()"),
                  "toque nela": lambda: self.pg.locator("#add-menu-window iframe").click(),
                  "toque fora": lambda: self.pg.mouse.click(4, 4)}
        self.open_with(lambda r: r.fulfill(body=self.FELL, content_type="text/html"))
        for manner, does in ways.items():
            with self.subTest(jeito=manner):
                self.pg.evaluate("__avisos.length = 0")
                self.open_new("inventario", "inventario:item")
                self.pg.wait_for_selector("#add-menu-window.ready")
                self.pg.frame_locator("#add-menu-window iframe").locator("#x").click()
                self.pg.frame_locator("#add-menu-window iframe").locator("#j").wait_for(state="hidden")
                does()
                self.until(lambda: not self.pg.locator("#add-menu-window").count(), 1000)
                self.pg.wait_for_function("t => __avisos.includes(t)", arg=self.their_notice)
                self.pg.wait_for_selector("#add-menu-list #add-menu-sub-inventario:not([hidden])")
                self.pg.keyboard.press("Escape")
                self.pg.wait_for_selector("#add-menu-list", state="detached")
                self.pg.wait_for_function("!(history.state && history.state.painel)")

    def test_a_viva_com_texto_nao_fecha(self):
        """A janela que está de pé decide sozinha, por mais que demore: o que a pessoa escreveu fica. Também a que desenha tudo num shadowRoot."""
        body = [""]
        self.open_with(lambda r: r.fulfill(body=body[0], content_type="text/html"))
        for root in ("document.querySelector('app-x')", "document.querySelector('app-x').attachShadow({mode: 'open'})"):
            with self.subTest(raiz=root):
                body[0] = f"""<!doctype html><meta charset="utf-8"><app-x></app-x><script>
                    {root}.innerHTML = '<input id="nome"><button>Salvar</button>';
                    parent.postMessage({{tipo: 'item', novo: 'pronto'}}, location.origin);</script>"""
                self.open_new("inventario", "inventario:item")
                self.pg.wait_for_selector("#add-menu-window.ready")
                name = self.pg.frame_locator("#add-menu-window iframe").locator("#nome")
                name.fill("Furadeira")
                for does in (lambda: name.press("Escape"), lambda: self.pg.evaluate("history.back()"), lambda: self.pg.mouse.click(4, 4)):
                    does()
                    self.pg.wait_for_timeout(100)
                    self.pg.clock.fast_forward(4500)
                    self.pg.wait_for_timeout(100)
                    self.assertEqual((self.pg.locator("#add-menu-window.ready").count(), name.input_value(), self.pg.evaluate("__avisos")), (1, "Furadeira", []))
                self.pg.reload()
                self.pg.wait_for_selector('#app [data-a="adicionar"]')


class FullScreen(FromScreen):
    def setUp(self):
        super().setUp()
        self.publish_app()
        os.makedirs(os.path.join(S.SHARE_DIR, "cronologia"), exist_ok=True)
        with open(os.path.join(S.SHARE_DIR, "cronologia", "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"app": "cronologia", "nome": "CronologIA", "versao": "1.236.0", "tela": "/api/hassio_ingress/AbC123_-xyz"}, f)
        self.closed = True

    def route(self, r):
        if self.closed:
            return r.fulfill(status=502, body="502: Bad Gateway", content_type="text/plain")
        r.fulfill(body=self.FAKE_PANEL, content_type="text/html")
        return None

    def enter(self, **kw):
        self.open_with(self.route, **kw)
        self.pg.click('[data-a="cheia"]')
        self.pg.wait_for_selector("body.full-screen.header-panel #wall-panel", state="attached")

    def no_panel(self):
        self.until(lambda: self.pg.locator("#no-panel").count())

    def test_diz_que_nao_respondeu_e_abre_quando_ele_volta(self):
        self.enter()
        self.no_panel()
        inputs = self.pg.evaluate("history.length")
        self.assertEqual([self.text("#no-panel p"), self.text("#no-panel .btn")], [NO_CRONOLOGIA, "Sair da tela cheia"])
        self.assertTrue(self.pg.evaluate("""(() => { const r = document.querySelector('#no-panel p').getBoundingClientRect();
            return !!document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2).closest('#no-panel'); })()"""), "por cima do quadro em branco")
        self.ask(3, 5000)
        self.assertEqual((self.pg.locator("#no-panel").count(), self.requested_boards), (1, [502]), "fechado, só pergunta: o quadro não recomeça")
        self.closed = False
        self.until(lambda: self.pg.evaluate("document.querySelector('#wall-panel').dataset.pronto === '1'"), 5000)
        self.assertEqual(self.pg.locator("#no-panel").count(), 0)
        self.panel_frame().wait_for_selector("#folha")
        self.pg.frame_locator("#wall-panel").locator("#conv").click()  # o painel de volta, com os botões dele
        self.pg.wait_for_selector("body.full-screen:not(.collapsed) #ch-txt")
        self.assertEqual(self.pg.evaluate("history.length"), inputs, "abrir o quadro de novo não põe uma entrada no histórico")
        self.pg.frame_locator("#wall-panel").locator("#leave").click()
        self.pg.wait_for_function("!document.body.classList.contains('full-screen') && !(history.state && history.state.cheia)")

    def test_o_sair_sai(self):
        self.enter()
        self.no_panel()
        self.pg.click("#no-panel .btn")
        self.pg.wait_for_selector("body:not(.full-screen)")
        self.assertEqual([self.pg.locator(x).count() for x in ("#no-panel", "#wall-panel")], [0, 0])
        self.closed = False
        self.pg.click('[data-a="cheia"]')
        self.panel_frame().wait_for_selector("#folha")
        self.assertEqual(self.pg.locator("#no-panel").count(), 0)

    def test_ao_lado_da_conversa_aberta(self):
        """Na menor largura da Tela cheia, a frase cabe ao lado da Conversa."""
        self.enter(width=1100, height=800)
        self.no_panel()
        self.pg.keyboard.press("Control+Space")
        self.pg.wait_for_selector("body.full-screen:not(.collapsed) #ch-txt")
        end, conversation = self.pg.evaluate("[Math.max(...[...document.querySelectorAll('#no-panel > *')].map(e => e.getBoundingClientRect().right)), document.querySelector('#app').getBoundingClientRect().left]")
        self.assertLessEqual(end, conversation)

    def test_o_que_ainda_carrega_nao_recomeca(self):
        """O CronologIA devagar: enquanto o painel não chega, nem a frase nem outro pedido do quadro."""
        board = []
        self.open_with(lambda r: board.append(r) if r.request.resource_type == "document" else r.fulfill(body="ok"))
        self.pg.click('[data-a="cheia"]')
        self.until(lambda: board, 0)
        self.ask(4, 15000)
        self.assertEqual((len(board), self.pg.locator("#no-panel").count()), (1, 0))
        board[0].fulfill(body=self.FAKE_PANEL, content_type="text/html")
        self.pg.wait_for_function("document.querySelector('#wall-panel').dataset.pronto === '1'")
        self.assertEqual(len(board), 1)

    def test_a_pagina_pela_metade_abre_de_novo(self):
        """O CronologIA fechou no meio da carga (a página veio, o programa dela não): sem o «pronto», o quadro abre outra vez."""
        times = []

        def route(r):
            if r.request.resource_type == "document":
                times.append(1)
            r.fulfill(body="<p>Abrindo a agenda…</p>" if len(times) < 2 else self.FAKE_PANEL, content_type="text/html")
        self.open_with(route)
        self.pg.click('[data-a="cheia"]')
        self.until(lambda: self.pg.evaluate("(document.querySelector('#wall-panel') || { dataset: {} }).dataset.pronto === '1'"))
        self.assertEqual((len(times), self.pg.locator("#no-panel").count()), (2, 0))


if __name__ == "__main__":
    unittest.main()
