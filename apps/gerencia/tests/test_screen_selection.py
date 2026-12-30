"""As caixas de seleção: www/select-sheet.js, o mesmo arquivo dos outros apps da família.

Uma caixa (<select>) não abre a janela padrão do celular: abre uma janela no visual do app, de baixo para cima, com as opções em linhas e a atual
marcada na cor do app. Escolher entra na própria caixa (o app ouve o change de sempre); o Voltar do celular, o X e tocar fora fecham só ela, e o
Voltar seguinte é o do app. No computador, no meio da tela. Dados sempre inventados (Ana, Beto, Banco Azul)."""
import unittest

from tests.screen_base import Screen, base, sync_playwright

AIS = "{pronta: true, selecionada: '', entidades: [{id: 'ai_task.google_ai_task', nome: 'Google AI Task', imagens: true}, {id: 'ai_task.ollama_ai_task', nome: 'Ollama AI Task', imagens: false}]}"


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class Selection(Screen):
    def setUp(self):
        self.open_(base())
        self.go_to_more("config", "integracoes")
        self.js(f"(T.S.ia = {AIS}, T.render(), true)")
        self.wait()

    def tearDown(self):
        # nenhuma janela de caixa aberta para o próximo teste
        self.pg.evaluate("() => window.__selectSheet && window.__selectSheet.isOpen() && window.__selectSheet.close()")
        self.pg.wait_for_timeout(500)
        super().tearDown()

    def play(self, sel):
        loc = self.pg.locator(sel).first
        loc.scroll_into_view_if_needed()
        bx = loc.bounding_box()
        self.pg.mouse.click(bx["x"] + bx["width"] / 2, bx["y"] + bx["height"] / 2)
        self.pg.wait_for_timeout(350)
        self.wait()

    def opened(self):
        return self.account(".ss-wrap.in .ss-sheet") == 1

    def test_abre_a_janela_do_app(self):
        box = self.pg.locator("#ai-incoming")
        self.assertEqual(box.evaluate("s => getComputedStyle(s).pointerEvents"), "none", "a caixa nunca recebe o toque")
        self.play("#ai-incoming")
        self.assertTrue(self.opened())
        self.assertEqual(self.text(".ss-head b"), "IA para conversar", "o título vem do nome da caixa")
        # O título com o ícone, como as seções (aqui, o do rótulo da caixa)
        self.assertEqual(self.js("document.querySelector('.ss-head .ss-ic svg').innerHTML"), self.js("document.querySelector('label[for=ai-incoming] svg').innerHTML.replace(/<!--.*?-->/g, '')"))
        self.assertEqual(self.texts(".ss-opt"), ["Padrão do Home Assistant", "Google AI Task", "Ollama AI Task"])
        self.assertEqual(self.texts(".ss-opt.on"), ["Padrão do Home Assistant"], "a atual marcada")
        colors = self.js("""(() => { const s = document.querySelector('.ss-sheet'), c = getComputedStyle(document.documentElement);
          return [getComputedStyle(s).backgroundColor, getComputedStyle(s.querySelector('.ss-opt.on svg')).color,
                  c.getPropertyValue('--card').trim(), c.getPropertyValue('--accent-text').trim()]; })()""")
        hexa = lambda h: "rgb(%d, %d, %d)" % tuple(int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
        self.assertEqual(colors[0], hexa(colors[2]), "o fundo das janelas do app")
        self.assertEqual(colors[1], hexa(colors[3]), "a marca na cor da letra do app, que se lê no claro (1.192.0)")
        bx = self.pg.locator(".ss-sheet").bounding_box()
        self.assertLess(abs(bx["y"] + bx["height"] - self.HEIGHT), 2, "de baixo para cima")

    def test_escolher_entra_na_caixa_e_o_app_salva(self):
        self.play("#ai-incoming")
        self.click(".ss-opt >> text=Ollama AI Task")
        self.pg.wait_for_timeout(400)
        self.wait()
        self.assertEqual(self.account(".ss-wrap"), 0, "escolher fecha")
        self.assertEqual(self.data()["ajustes"]["ia_entidade"], "ai_task.ollama_ai_task", "o change de sempre: o app salva")
        self.assertIn("IA para conversar escolhida", self.notice() or "")

    def test_voltar_x_e_tocar_fora_fecham_so_ela(self):
        screen = self.js("T.S.ui.maisTela")
        for how in ("voltar", "x", "fora"):
            self.play("#ai-incoming")
            self.assertTrue(self.opened(), how)
            if how == "voltar":
                self.go_back()
                self.pg.wait_for_timeout(300)
            elif how == "x":
                self.play(".ss-x")
            else:
                self.pg.mouse.click(195, 40)
                self.pg.wait_for_timeout(350)
            self.assertEqual(self.account(".ss-wrap"), 0, f"{how}: fechou")
            self.assertEqual(self.js("T.S.ui.maisTela"), screen, f"{how}: continua na mesma tela")
            self.assertEqual(self.data()["ajustes"].get("ia_entidade", ""), "", f"{how}: nada mudou")
        self.go_back()
        self.assertEqual(self.js("T.S.ui.maisTela"), "", "o Voltar seguinte é o do app: o menu do Mais")

    def test_dentro_de_uma_janela_do_app(self):
        """Uma caixa numa janela do app (Descontado de, na Nova despesa): o Voltar fecha só a caixa, e o seguinte, a janela."""
        salt = dict(id="r-sal", tipo="receita", descricao="Salário", valor=5000, dia=5, inicio="2026-01")
        self.open_(base(recorrencias=[salt]), ui={"tab": "caixa"})
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.account("#lf-linked"), 1, "Descontado de, com o salário")
        title = self.sheet()
        self.play("#lf-linked")
        self.assertTrue(self.opened())
        self.go_back()
        self.pg.wait_for_timeout(300)
        self.assertEqual(self.account(".ss-wrap"), 0)
        self.assertEqual(self.sheet(), title, "a janela do app continua aberta")
        self.play("#lf-linked")
        self.click(".ss-opt >> text=Salário (dia 5)")
        self.pg.wait_for_timeout(400)
        self.wait()
        self.assertEqual(self.pg.locator("#lf-linked").input_value(), "r-sal", "a escolha entra na caixa da janela")
        self.assertIn("Fica pago junto com Salário", self.sheet_text(), "e o app ouve o change")
        # Com a escolha feita, o Voltar pergunta; O Voltar de novo, com a pergunta aberta, fecha a janela do app sem salvar
        self.go_back()
        self.assertEqual((self.account(".leave-backdrop"), self.sheet()), (1, title), "Salvar as mudanças?")
        self.go_back()
        self.assertIsNone(self.sheet(), "o Voltar seguinte fecha a janela do app")


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class ComputerSelection(Screen):
    def tearDown(self):
        self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT})
        super().tearDown()

    def test_no_meio_e_pelo_teclado(self):
        self.open_(base())
        self.go_to_more("config", "integracoes")
        self.pg.set_viewport_size({"width": 1200, "height": 800})
        self.pg.wait_for_timeout(300)
        self.js(f"(T.S.ia = {AIS}, T.render(), true)")
        self.wait()
        box = self.pg.locator("#ai-incoming")
        box.scroll_into_view_if_needed()
        bx = box.bounding_box()
        self.pg.mouse.click(bx["x"] + bx["width"] / 2, bx["y"] + bx["height"] / 2)
        self.pg.wait_for_timeout(350)
        sb = self.pg.locator(".ss-wrap.in .ss-sheet").bounding_box()
        self.assertLess(abs(sb["x"] + sb["width"] / 2 - 600), 2)
        self.assertLess(abs(sb["y"] + sb["height"] / 2 - 400), 2)
        self.assertLessEqual(sb["width"], 440)
        self.pg.keyboard.press("Escape")
        self.pg.wait_for_timeout(400)
        self.assertEqual(self.account(".ss-wrap"), 0)
        self.assertTrue(box.evaluate("s => document.activeElement === s"), "o foco volta para a caixa")
        self.pg.keyboard.press("Enter")
        self.pg.wait_for_timeout(300)
        self.pg.keyboard.press("ArrowDown")
        self.pg.keyboard.press("Enter")
        self.pg.wait_for_timeout(600)
        self.wait()
        self.assertEqual(self.data()["ajustes"]["ia_entidade"], "ai_task.google_ai_task")


if __name__ == "__main__":
    unittest.main()


METERS = [{"id": f"sensor.m{i}", "nome": n} for i, n in enumerate((
    "Consumo total · Geladeira · Cozinha", "Consumo total · Máquina de lavar · Lavanderia", "Consumo total · Televisão · Sala",
    "Consumo total · Forno elétrico · Cozinha", "Energia · Chuveiro · Banheiro", "Consumo total · Ar-condicionado · Quarto",
    "Consumo total · Computador · Escritório", "Consumo total · Micro-ondas · Cozinha", "Energia da casa"))]


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class DoSearch(Screen):
    """Com 8 opções ou mais, a janela da caixa tem o Procurar."""

    def tearDown(self):
        self.pg.evaluate("() => window.__selectSheet && window.__selectSheet.isOpen() && window.__selectSheet.close()")
        self.pg.wait_for_timeout(500)
        super().tearDown()

    def open_meter(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.pg.wait_for_selector("#energia #energy-sensor")
        self.pg.wait_for_function("!window.GERENCIA_TESTE.S.energiaPedido && window.GERENCIA_TESTE.S.energia")
        self.js(f"(T.S.energia = Object.assign({{}}, T.S.energia, {{medidores: {METERS!r}}}), T.render(), true)".replace("'", '"'))
        self.wait()
        loc = self.pg.locator("#energy-sensor")
        loc.scroll_into_view_if_needed()
        bx = loc.bounding_box()
        self.pg.mouse.click(bx["x"] + bx["width"] / 2, bx["y"] + bx["height"] / 2)
        self.pg.wait_for_selector(".ss-wrap.in .ss-search input")
        self.pg.wait_for_timeout(300)
        return self.pg.locator(".ss-search input")

    def visible(self):
        return self.pg.eval_on_selector_all(".ss-opt:not([hidden])", "l => l.map((b) => b.textContent.trim())")

    def test_procurar_no_medidor_de_energia(self):
        field = self.open_meter()
        self.assertEqual([field.get_attribute("placeholder"), field.get_attribute("aria-label"), field.get_attribute("type")],
                         ["Procurar", "Procurar em Medidor de energia", "search"])
        self.assertNotEqual(self.js("document.activeElement.type"), "search", "o teclado do celular não abre sozinho")
        height = self.pg.locator(".ss-sheet").bounding_box()["height"]
        field.fill("COZINHA")
        self.assertEqual(self.visible(), ["Consumo total · Geladeira · Cozinha", "Consumo total · Forno elétrico · Cozinha",
                                           "Consumo total · Micro-ondas · Cozinha"], "sem maiúscula")
        field.fill("escritorio computador")
        self.assertEqual(self.visible(), ["Consumo total · Computador · Escritório"], "sem acento, as palavras em outra ordem")
        self.assertLess(abs(self.pg.locator(".ss-sheet").bounding_box()["height"] - height), 1, "a janela não pula")
        self.assertTrue(self.pg.locator(".ss-clear").is_visible(), "o X com algo escrito")
        field.fill("piscina")
        self.assertEqual(self.visible(), [])
        self.assertEqual(self.text(".ss-nothing"), "Nada com esse nome. Tente outra palavra.")
        self.pg.locator(".ss-clear").click()
        self.assertEqual(len(self.visible()), 10, "o X limpa e a lista volta inteira (com o Escolha)")
        self.assertFalse(self.pg.locator(".ss-clear").is_visible())
        # o app guarda o escolhido (e desenha de novo com os medidores do servidor): o que vale é o change da caixa
        self.js("(document.querySelector('#energy-sensor').addEventListener('change', (e) => { window.__escolhido = e.target.value; }), true)")
        field.fill("chuveiro")
        field.press("Enter")
        self.pg.wait_for_selector(".ss-wrap", state="detached")
        self.assertEqual(self.js("window.__escolhido"), "sensor.m4", "o Enter escolhe a primeira que sobrou")

    def test_lista_curta_sem_o_procurar(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.pg.wait_for_selector("#energia #energy-sensor")
        self.pg.wait_for_function("!window.GERENCIA_TESTE.S.energiaPedido && window.GERENCIA_TESTE.S.energia")
        self.wait()
        loc = self.pg.locator("#energy-sensor")
        loc.scroll_into_view_if_needed()
        bx = loc.bounding_box()
        self.pg.mouse.click(bx["x"] + bx["width"] / 2, bx["y"] + bx["height"] / 2)
        self.pg.wait_for_selector(".ss-wrap.in .ss-sheet")
        self.assertLess(self.account(".ss-opt"), 8)
        self.assertEqual(self.account(".ss-search"), 0, "com menos de 8 opções, sem o Procurar")
