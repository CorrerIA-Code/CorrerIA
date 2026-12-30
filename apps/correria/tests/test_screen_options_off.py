"""Uma opção desligada some de tudo: o que a tela diz com a IA, os canais, as Rondas e os Quadros desligados, e a volta de cada coisa ao religar."""
import unittest

from tests.screen_states import Drawings
from tests.test_screen_cov_full_screen import FullScreen

OFF, ON = "e.ia_on = false; ", "e.ia_on = true; "
APPS = """e.apps = [{ app: 'gerencia', nome: 'GerencIA', assunto: 'o dinheiro', ferramentas: 5, gravam: 2, anexos: ['image/jpeg'] },
  { app: 'odisseia', nome: 'OdisseIA', assunto: 'os filmes', ferramentas: 3, gravam: 0 }]; """
SETTINGS = "S.tela = 'opcoes'; S.aba = 'apps'; "
CHANNELS = "e.config.whatsapp = true; e.telegram = { on: true, people: [], messages: [] }; "


class WithoutAi(Drawings):
    def test_what_only_the_ai_uses_leaves_the_integrations_and_comes_back(self):
        for card in ("#telegram", "#service-tavily"):
            self.assertIsNotNone(self.drawing(SETTINGS + APPS + ON, card), card)
            self.assertIsNone(self.drawing(SETTINGS + APPS + OFF, card), card)
        tabs = "=[...document.querySelectorAll('.tab-row [role=tab]')].map(b => b.textContent.trim()).join()"
        self.assertIn("WhatsApp", self.drawing(SETTINGS + ON, tabs))
        self.assertNotIn("WhatsApp", self.drawing(SETTINGS + OFF, tabs))
        self.assertIsNotNone(self.drawing("S.tela = 'opcoes'; S.aba = 'whatsapp'; " + APPS + OFF, "#apps"), "um endereço guardado da aba abre as Integrações")

    def test_the_key_says_what_comes_back_and_what_is_in_use(self):
        everything = "Você conversa com os módulos aqui, no WhatsApp e no Telegram, e usa o Resumo e as Rondas."
        self.table("#ai-key", [
            (OFF, [everything]),
            (OFF + "e.apps = []; e.ias = {};", [everything]),
            (ON + CHANNELS + "e.resumo = { dia: true }; e.rondas = { ligado: true };", [everything]),
            (ON + "e.config.whatsapp = false; e.telegram = {}; e.resumo = {}; e.rondas = {};", ["Você conversa com os módulos aqui."], ["WhatsApp", "Resumo", "Rondas"]),
            (ON + "e.config.whatsapp = false; e.telegram = {}; e.resumo = { semana: true }; e.rondas = {};", ["com os módulos aqui e usa o Resumo."]),
        ], SETTINGS + APPS)

    def test_the_keys_of_the_other_modules_stay_without_the_chat(self):
        for card, who in (("#ch-gemini", "o Gemini"), ("#ch-claude", "o Claude"), ("#ch-chatgpt", "o ChatGPT")):
            self.table(card, [(ON, [f"Com a chave, {who} pode responder na Conversa."]), (OFF, [f"Com a chave, os módulos podem usar {who}."], ["Conversa"])], SETTINGS + APPS)

    def test_what_a_connected_ai_does_in_each_module(self):
        self.table("#apps", [
            (ON, ["A Conversa consulta, muda e manda fotos.", "A Conversa só consulta."]),
            (OFF + "e.mcp = { ...e.mcp, ligado: true };", ["Uma IA conectada consulta e muda.", "Uma IA conectada só consulta."], ["Conversa"]),
            (OFF + "e.mcp = { ...e.mcp, ligado: false };", ["O dinheiro"], ["Conversa", "conectada"]),
        ], SETTINGS + APPS)

    def test_the_house_moves_by_any_ai(self):
        home = SETTINGS + APPS + "window.appsDoSite.casa = () => ({ ...window.__casa(), aparelhos: true }); e.casa = { ligado: true, disponivel: true }; "
        self.table("#casa", [
            (ON + CHANNELS, ["Peça pela Conversa, pelo WhatsApp ou pelo Telegram, como"]),
            (ON + "e.config.whatsapp = false; e.telegram = {};", ["Peça pela Conversa, como"], ["WhatsApp", "Telegram"]),
            (OFF + "e.mcp = { ...e.mcp, ligado: true };", ["Peça a uma IA conectada, como"], ["Conversa"]),
            (OFF + "e.mcp = { ...e.mcp, ligado: false };", None),
        ], home)

    def test_the_name_of_the_module_in_more_and_in_the_reports(self):
        self.table("#app", [(ON, ["aqui ou no WhatsApp", "Integrações, WhatsApp, MCP"]), (OFF, ["Os módulos num lugar só.", "Integrações, MCP"], ["WhatsApp", "Pergunte"])], "S.tela = 'mais'; " + APPS)
        year = "S.tela = 'ano'; S.ano.lendo = false; S.ano.dados = { ano: 2026, apps: [], vazios: [], faltam: [] }; "
        self.table(".report-app", [(ON, ["CorrerIA · os módulos na Conversa, no WhatsApp e em outras IAs"]), (OFF, ["CorrerIA · os módulos num lugar só"], ["Conversa"])], year)

    def test_where_the_data_is_only_talks_of_the_memory_with_the_ai(self):
        data = "S.tela = 'opcoes'; S.aba = 'dados'; S.dados = { backups: [], versoes: [], tables: [] }; "
        self.table("#onde", [(ON, ["Dentro do CorrerIA.", "A Memória da IA é de todos os módulos"]), (OFF, ["Dentro do CorrerIA."], ["Memória da IA", "memoria_ia"]), (ON, ["A Memória da IA é de todos os módulos"])], data)

    def test_the_channels_that_are_off_leave_the_sentences(self):
        off, whatsapp = "e.config.whatsapp = false; e.telegram = {}; ", "e.config.whatsapp = true; e.telegram = {}; "
        self.table("#falar", [(ON + CHANNELS, ["no microfone da Conversa e nos áudios do WhatsApp e do Telegram."]), (ON + whatsapp, ["e nos áudios do WhatsApp."], ["Telegram"]), (ON + off, ["no microfone da Conversa."], ["WhatsApp", "Telegram"])], SETTINGS)
        self.table("#conversas-velhas", [(ON + CHANNELS, ["paradas, da tela, do WhatsApp e do Telegram."]), (ON + off, ["Apaga sozinho as conversas paradas."], ["WhatsApp", "Telegram"])], "S.tela = 'opcoes'; S.aba = 'opcoes'; ")

    def test_the_full_screen_off_leaves_the_boards_and_the_radio(self):
        panel, boards, radio = "e.painel = 'https://casa.exemplo/cronologia/?painel=1'; ", "#boards-key", "e.radio = { on: false }; "
        for full, sentence in (("e.cheia = true; e.quadro.ligado = true; ", "acompanha nos Gráficos e na Tela cheia."), ("e.cheia = false; e.quadro.ligado = true; ", "acompanha nos Gráficos."), ("e.cheia = true; e.quadro.ligado = false; ", "acompanha nos Gráficos.")):
            self.table(boards, [(panel + full, [sentence])], "S.tela = 'opcoes'; S.aba = 'opcoes'; ")
        self.table("#radio", [(panel + radio + "e.cheia = true; ", ["em Mais › Rádio, na Tela cheia e nas caixas de som."]), (panel + radio + "e.cheia = false; ", ["em Mais › Rádio e nas caixas de som."], ["Tela cheia"])], SETTINGS)

    def test_the_photos_are_only_for_the_full_screen(self):
        lists = """e.painel = 'https://casa.exemplo/cronologia/?painel=1'; Object.assign(e.quadro, { usar: true, disponivel: true, ligado: true });
          e.quadro.listas = [{ id: 'f', nome: 'As fotos', pronta: 'fotos', bloco: 'esq_cima', ligada: true, sensores: [] }, { id: 'n', nome: 'O espaço', pronta: 'nasa', bloco: 'esq_cima', ligada: true, sensores: [] },
            { id: 's', nome: 'Meus sensores', bloco: 'esq_cima', ligada: true, sensores: [] }]; """
        self.table("#board-lists", [(lists + "e.cheia = true;", ["As fotos", "O espaço", "Meus sensores"]), (lists + "e.cheia = false;", ["Meus sensores"], ["As fotos", "O espaço"])], "S.tela = 'quadros'; ")

    def test_the_channel_that_is_off_is_not_offered(self):
        self.table("#rounds-key", [
            (CHANNELS, ["na Conversa, no WhatsApp e no Telegram."]),
            ("e.config.whatsapp = false; e.telegram = { on: true, people: [], messages: [] };", ["na Conversa e no Telegram."], ["WhatsApp"]),
            ("e.config.whatsapp = false; e.telegram = {};", ["da casa, na Conversa."], ["Telegram"]),
        ], "S.tela = 'opcoes'; S.aba = 'opcoes'; " + APPS + ON)


class WithoutBoards(Drawings):
    def test_add_offers_a_board_only_with_the_boards_on(self):
        names = "=[...document.querySelectorAll('.add-menu-list button')].map(b => b.innerText.trim()).join(' | ')"
        menu = "S.tela = 'mais'; S.add = {}; " + APPS + "e.adicionar = []; e.rondas = { ligado: true }; e.quadro = { ...e.quadro, disponivel: true, listas: [], max_listas: 20, "
        self.assertIn("Quadro", self.drawing(menu + "usar: true };", names))
        self.assertNotIn("Quadro", self.drawing(menu + "usar: false };", names))

    def test_the_photos_of_a_board_that_is_off_are_not_being_copied(self):
        photos = "S.tela = 'quadros'; " + APPS + "e.painel = e.cheia = true; e.quadro = { ...e.quadro, disponivel: true, usar: true, listas: [{ id: 'fotos', nome: 'Fotos', pronta: 'fotos', bloco: 'dir_meio', sensores: [], ligada: false }], modelos: [{ tipo: 'fotos', nome: 'Fotos', sub: 'As fotos de um álbum.', disponivel: true }], "
        self.table("[data-qd='fotos']", [
            ("e.quadro.fotos = { n: 0, parado: true };", ["As fotos de um álbum."], ["Copiando"]),
            ("e.quadro.fotos = { n: 0, parado: false };", ["Copiando as fotos do álbum."]),
            ("e.quadro.fotos = { n: 3, parado: true };", ["3 fotos do álbum"]),
        ], photos + "}; ")


class FullScreenWithoutAi(FullScreen):
    def without_ai(self, header=True, **k):
        self.enter(lambda e: e.update(ia_on=False, painel_cabecalho=header, radio={"on": True}), waits="body[data-screen='agora'] .header h1", **k)

    def test_only_the_board_and_the_way_out(self):
        self.without_ai(header=False)
        self.pg.wait_for_selector(".rail")
        self.assertEqual(self.pg.eval_on_selector_all(".rail button", "bs => bs.map(b => b.getAttribute('aria-label'))"), ["Sair da tela cheia"])
        self.assertNotIn("Conversa", self.pg.inner_text(".rail"))

    def test_the_board_hears_that_there_is_no_chat(self):
        self.without_ai()
        self.dashboard.wait_for_function("window.__m.some(m => m.conversa)")
        said = self.dashboard.evaluate("window.__m.filter(m => m.conversa).pop().conversa")
        self.assertEqual((said["conversar"], said["pedir"], said["aberta"]), (False, False, False))
        # um CronologIA de antes ainda tem o Conversar: o toque não abre nada
        self.says(painel="conversa")
        self.pg.wait_for_timeout(300)
        self.assertTrue(self.pg.evaluate("document.body.classList.contains('collapsed') && !window.CORRERIA_TESTE.S.aberta"))

    def test_the_pinned_chat_does_not_open_and_comes_back_with_the_ai(self):
        self.without_ai(before=lambda pg: pg.add_init_script("localStorage.setItem('correria-conversa-fixa', '1')"))
        self.assertFalse(self.pg.evaluate("window.CORRERIA_TESTE.S.aberta"))
        self.enter(before=lambda pg: pg.add_init_script("localStorage.setItem('correria-conversa-fixa', '1')"))
        self.pg.wait_for_function("window.CORRERIA_TESTE.S.aberta === true")

    def test_the_radio_still_opens_beside_the_board_and_closes(self):
        self.without_ai()
        self.says(painel="radio")
        self.pg.wait_for_function("window.CORRERIA_TESTE.S.aberta && window.CORRERIA_TESTE.S.tela === 'radio'")
        self.assertFalse(self.pg.evaluate("document.body.classList.contains('collapsed')"))
        self.pg.go_back()
        self.pg.wait_for_function("!window.CORRERIA_TESTE.S.aberta && document.body.classList.contains('collapsed')")
        self.assertEqual(self.errors, [])


if __name__ == "__main__":
    unittest.main()
