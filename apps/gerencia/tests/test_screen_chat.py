"""A tela do chat com a IA (o balão ao lado do microfone): abrir, conversar, ditar, as ações com Confirmar e Editar,
o Voltar do celular, apagar a conversa e o interruptor Usar IA. Na prévia (apiDemo), com respostas de exemplo;
onde precisa, a api é trocada por uma falsa que guarda o que foi enviado. Dados inventados."""
import unittest

from tests.screen_base import Screen, base, BANKS

JPG = bytes.fromhex("ffd8ffe000104a46494600010100000100010000ffdb004300080606070605080707070909080a0c140d0c0b0b0c1912130f141d1a1f1e1d1a1c1c20242e2720222c231c1c2837292c30313434341f27393d38323c2e333432ffc0000b080001000101011100ffc4001f0000010501010101010100000000000000000102030405060708090a0bffc400b5100002010303020403050504040000017d01020300041105122131410613516107227114328191a1082342b1c11552d1f02433627282090a161718191a25262728292a3435363738393a434445464748494a535455565758595a636465666768696a737475767778797a838485868788898a92939495969798999aa2a3a4a5a6a7a8a9aab2b3b4b5b6b7b8b9bac2c3c4c5c6c7c8c9cad2d3d4d5d6d7d8d9dae1e2e3e4e5e6e7e8e9eaf1f2f3f4f5f6f7f8f9faffda0008010100003f00fbd3ffd9")
LIGHT = {"id": "l-luz", "tipo": "despesa", "descricao": "Luz", "valor": 180, "data": "2026-11-20", "categoria": "c-contas"}
CDB = {"id": "i1", "nome": "CDB Azul", "banco": "b-azul", "valor": 1000, "indexador": "parado", "taxa": 0, "tipo": "cdb", "data_valor": "2026-11-02"}


def data(**more):
    return base(bancos=BANKS, lancamentos=[dict(LIGHT)], investimentos=[dict(CDB)], **more)


class ChatScreen(Screen):
    def open_(self, d=None, ui=None, assets=None, conversation=()):
        super().open_(d if d is not None else data(), ui, assets)
        self.js("(T.CHAT_DEMO.length = 0, T.CHAT_DEMO.push(...a), true)", list(conversation))

    def open_chat(self, where=".header-top"):
        self.click(f'{where} [data-a="chat"]')
        self.pg.wait_for_function("window.GERENCIA_TESTE.CH && window.GERENCIA_TESTE.CH.msgs")
        self.wait()

    def submit(self, text, enter=False):
        self.fill_in("#ch-txt", text)
        if enter:
            self.pg.press("#ch-txt", "Enter")
        else:
            self.click('[data-a="ch-enviar"]')
        self.pg.wait_for_function("!window.GERENCIA_TESTE.CH || !window.GERENCIA_TESTE.CH.enviando")
        self.wait()

    def bubbles(self):
        return [t.strip() for t in self.texts(".ch-msg .ch-bubble")]

    def confirm(self, n=-1):
        self.pg.locator('[data-a="ch-ok"]').nth(n).click()
        self.wait()
        self.pg.wait_for_function("!document.querySelector('.ch-action [data-a=\"ch-ok\"]') || true")
        self.wait()

    def fake(self, method, js):
        """Troca um método da api por uma função (texto JS); o original volta no fim do teste."""
        self.js(f"(window.__orig_{method} = window.__orig_{method} || T.api.{method}, T.api.{method} = {js}, true)")
        self.addCleanup(lambda: self.js(f"(T.api.{method} = window.__orig_{method}, true)"))


# ---------------------------------------------------------------------------------------------------------------
class TestButton(ChatScreen):
    def test_ao_lado_do_microfone(self):
        self.open_()
        self.assertEqual([b.get_attribute("data-a") for b in self.pg.locator(".header-top button:not(.brand-mark)").all()], ["chat", "falar"])  # A marca do alto é um botão

    def test_em_todas_as_abas(self):
        self.open_()
        for tab in ("inicio", "caixa", "investimentos", "mais"):
            self.go_to(tab)
            self.assertEqual(self.account('.header-top [data-a="chat"]'), 1, tab)

    def test_some_com_a_ia_desligada(self):
        self.open_(data(ajustes={"ia": False}))
        self.assertEqual(self.account('[data-a="chat"]'), 0)

    def test_no_computador_nas_acoes_do_topo(self):
        self.open_()
        self.assertEqual(self.account('.top-acts [data-a="chat"]'), 1)


class TestEnterOnPhone(ChatScreen):
    """No celular (o teclado da tela), o Enter da Conversa é uma linha nova e quem envia é o botão."""

    def test_o_enter_vai_para_a_proxima_linha(self):
        self.open_()
        self.pg.evaluate('() => { window.__mm = window.__mm || window.matchMedia.bind(window); window.matchMedia = (q) => (q === "(hover: none) and (pointer: coarse)" ? { matches: true } : window.__mm(q)); }')
        self.open_chat()
        self.assertEqual(self.pg.get_attribute("#ch-txt", "enterkeyhint"), "enter")
        before = self.pg.locator(".ch-msg").count()
        self.pg.fill("#ch-txt", "linha um")
        self.pg.press("#ch-txt", "Enter")
        self.pg.wait_for_timeout(200)
        self.assertEqual(self.pg.input_value("#ch-txt"), "linha um\n")
        self.assertEqual(self.pg.locator(".ch-msg").count(), before, "nada foi enviado")
        self.pg.evaluate('() => { window.matchMedia = window.__mm; }')


class TestComputer(ChatScreen):
    WIDTH, HEIGHT = 1280, 800

    def test_abre_pelo_alto_a_direita(self):
        self.open_()
        self.open_chat(".top-acts")
        self.assertEqual(self.sheet(), "Conversa")
        box = self.pg.locator("#sheets .page-sheet").bounding_box()
        self.assertLess(box["width"], 1280 - 200, "janela no meio, não a tela toda")


# ---------------------------------------------------------------------------------------------------------------
SIX = ["Como estão minhas finanças este mês?", "Quais contas vencem esta semana?", "Onde eu mais gastei este mês?", "Quanto sobrou este mês?", "Qual é o meu patrimônio hoje?", "Quanto tenho em caixa hoje?"]  # As 6 da aba Agora


class TestConverse(ChatScreen):
    def test_abre_vazia_com_sugestoes_da_aba(self):
        self.open_(ui={"tab": "investimentos"})
        self.open_chat()
        self.assertEqual(self.sheet(), "Conversa")
        self.assertIn("Quanto rende a carteira por mês?", self.texts(".ch-sug .chip"))
        self.assertEqual(self.account('[data-a="ch-nova"]'), 0, "sem conversa, sem Nova conversa")

    def test_sugestao_vira_pergunta(self):
        self.open_()
        self.open_chat()
        self.fill_in("#ch-txt", "e o aluguel?")
        self.click('.ch-sug .chip:has-text("Quais contas vencem esta semana?")')
        self.pg.wait_for_function("!window.GERENCIA_TESTE.CH.enviando")
        self.wait()
        b = self.bubbles()
        self.assertEqual(b[0], "Quais contas vencem esta semana?")
        self.assertIn("Luz: R$ 180,00, 20/11", b[1])
        self.assertEqual(self.pg.input_value("#ch-txt"), "e o aluguel?", "o que estava escrito fica")

    def test_enviar_com_o_botao_e_com_enter(self):
        self.open_()
        self.open_chat()
        self.submit("qual o saldo do caixa?")
        self.submit("e as contas?", enter=True)
        self.assertEqual(self.bubbles()[0::2], ["qual o saldo do caixa?", "e as contas?"])
        self.assertEqual(self.pg.input_value("#ch-txt"), "", "o campo limpa")

    def test_botao_enviar_so_com_texto(self):
        """O botão redondo da direita: com a caixa vazia, o microfone; com texto, o Enviar (como no WhatsApp)."""
        self.open_()
        self.open_chat()
        self.assertEqual(self.pg.get_attribute(".ch-pri", "data-a"), "ch-mic")
        self.fill_in("#ch-txt", "  ")
        self.assertEqual(self.pg.get_attribute(".ch-pri", "data-a"), "ch-mic", "só espaços: ainda o microfone")
        self.fill_in("#ch-txt", "oi")
        self.assertEqual(self.pg.get_attribute(".ch-pri", "data-a"), "ch-enviar")
        self.assertFalse(self.pg.locator('[data-a="ch-enviar"]').is_disabled())
        self.fill_in("#ch-txt", "")
        self.assertEqual(self.pg.get_attribute(".ch-pri", "data-a"), "ch-mic", "apagou: o microfone de novo")
        # sem a fala para texto, o Enviar fica, inativo até ter texto
        self.js("(T.S.voz = { pronta: false }, T.renderSheet(), true)")
        self.assertTrue(self.pg.locator('[data-a="ch-enviar"]').is_disabled())
        self.fill_in("#ch-txt", "oi")
        self.assertFalse(self.pg.locator('[data-a="ch-enviar"]').is_disabled())

    def test_perguntas_prontas(self):
        """As perguntas da conversa vazia viram da pessoa (Editar perguntas, no aparelho) e o ✨ abre a qualquer momento."""
        self.open_()
        self.open_chat()
        self.click('[data-a="ch-ed-abrir"]')
        self.assertEqual(self.js("[...document.querySelectorAll('.ch-ed-line:not(.ch-ed-template) > .ch-ed-txt')].map(e => e.value)"), SIX)
        # Mais 20 modelos, que um toque põe na lista (e sai dos modelos)
        model_list = self.texts(".ch-ed-template > span:first-child")
        self.assertEqual(len(model_list), 20)
        self.assertFalse(set(model_list) & set(SIX))
        self.assertEqual(self.text(".ch-ed-more"), "Mais perguntas (20)")
        self.click(f'.ch-ed-template[data-v="{model_list[0]}"]')
        self.assertEqual(self.js("[...document.querySelectorAll('.ch-ed-line:not(.ch-ed-template) > .ch-ed-txt')].map(e => e.value)")[-1], model_list[0])
        self.assertEqual(self.account(".ch-ed-template"), 19)
        self.click('[data-a="ch-ed-tirar"] >> nth=6')
        self.click('[data-a="ch-ed-tirar"] >> nth=0')
        self.fill_in("#ch-ed-txt", "Quanto sobrou no mês?")
        self.click('[data-a="ch-ed-add"]')
        self.assertEqual(self.pg.input_value("#ch-ed-txt"), "", "Adicionar limpa a caixa")
        self.fill_in("#ch-ed-txt", "Qual a maior despesa?")
        self.pg.press("#ch-ed-txt", "Enter")
        self.wait()
        wid = self.js("[...document.querySelectorAll('.ch-ed-bts .btn')].map(b => Math.round(b.getBoundingClientRect().width))")
        self.assertEqual(len(set(wid)), 1, f"Padrão e Pronto do mesmo tamanho ({wid})")
        self.click('[data-a="ch-ed-pronto"]')
        awaited = SIX[1:] + ["Quanto sobrou no mês?", "Qual a maior despesa?"]
        self.assertEqual(self.texts(".ch-sug .chip"), awaited)
        self.assertEqual(self.js("JSON.parse(localStorage.getItem('gerencia.perguntas'))"), awaited, "guardadas no aparelho")
        self.assertEqual(self.account('[data-a="ch-rapidas"]'), 0, "vazia: as perguntas já estão à vista")
        self.click('.ch-sug .chip:has-text("Quais contas vencem esta semana?")')
        self.pg.wait_for_function("!window.GERENCIA_TESTE.CH.enviando")
        self.wait()
        self.click('[data-a="ch-rapidas"]')
        self.assertEqual(self.texts(".ch-quick .chip"), awaited, "o ✨ abre as mesmas")
        self.assertEqual(self.pg.get_attribute('[data-a="ch-rapidas"]', "aria-expanded"), "true")
        self.click('.ch-quick .chip:has-text("Quanto tenho em caixa hoje?")')
        self.pg.wait_for_function("!window.GERENCIA_TESTE.CH.enviando")
        self.wait()
        self.assertEqual(self.account(".ch-quick"), 0, "perguntar fecha as perguntas")
        self.assertEqual(self.bubbles()[2], "Quanto tenho em caixa hoje?")
        # Padrão: as da aba de novo, nada guardado
        self.click('[data-a="ch-rapidas"]')
        self.click('.ch-quick [data-a="ch-ed-abrir"]')
        self.click('[data-a="ch-ed-padrao"]')
        self.click('[data-a="ch-ed-pronto"]')
        self.assertEqual(self.texts(".ch-quick .chip"), SIX)
        self.assertIsNone(self.js("localStorage.getItem('gerencia.perguntas')"))

    def test_mudar_e_recolher_as_perguntas(self):
        """Em Editar perguntas, um toque numa pergunta muda o texto dela (o Enter só termina; vazia, sai), e Perguntas prontas e Mais perguntas
        fecham pelo título, com a seta; o aparelho lembra."""
        self.open_()
        self.open_chat()
        self.click('[data-a="ch-ed-abrir"]')
        self.assertEqual([t.strip() for t in self.texts('[data-a="ch-ed-dobra"]')], ["Perguntas prontas (6)", "Mais perguntas (20)"])
        q = ".ch-ed-line:not(.ch-ed-template) > .ch-ed-txt"
        self.pg.locator(q).nth(1).fill(SIX[1] + " Hoje")
        self.pg.locator(q).nth(1).press("Enter")
        self.assertEqual(self.pg.locator(q).nth(1).input_value(), SIX[1] + " Hoje", "o Enter não quebra a linha")
        self.pg.locator(q).nth(2).fill("")
        self.click('[data-a="ch-ed-dobra"][data-v="mais"]')
        self.assertEqual((self.account(".ch-ed-template"), self.pg.get_attribute('[data-v="mais"].ch-ed-fold', "aria-expanded")), (0, "false"))
        self.click('[data-a="ch-ed-dobra"][data-v="prontas"]')
        self.assertEqual((self.account(".ch-ed-txt"), self.account("#ch-ed-txt")), (0, 0), "as duas fechadas")
        self.assertEqual(sorted(self.js("JSON.parse(localStorage.getItem('gerencia.perguntas-fechadas'))")), ["mais", "prontas"])
        self.click('[data-a="ch-ed-dobra"][data-v="prontas"]')
        self.assertEqual(self.pg.locator(q).nth(1).input_value(), SIX[1] + " Hoje", "fechar e abrir não perde o que mudou")
        self.click('[data-a="ch-ed-pronto"]')
        self.assertEqual(self.texts(".ch-sug .chip"), [SIX[0], SIX[1] + " Hoje"] + SIX[3:])
        self.click('[data-a="ch-ed-abrir"]')
        self.assertEqual(self.pg.get_attribute('[data-v="mais"].ch-ed-fold', "aria-expanded"), "false", "o aparelho lembra")
        self.click('[data-a="ch-ed-dobra"][data-v="mais"]')
        self.assertEqual(self.account(".ch-ed-template"), 20)
        self.js("(localStorage.removeItem('gerencia.perguntas'), localStorage.removeItem('gerencia.perguntas-fechadas'), true)")

    def test_anexar_foto_e_arquivo(self):
        """O clipe: Tirar foto, Escolher fotos (a galeria, várias) e Escolher arquivo (foto ou PDF); vão junto com a mensagem."""
        self.open_()
        self.open_chat()
        self.click('[data-a="ch-menu"]')
        self.assertEqual([t.strip() for t in self.texts(".ch-menu .ch-op")], ["Tirar foto", "Escolher fotos", "Escolher arquivo"])
        self.assertEqual(self.account(".ch-menu .ch-op svg"), 3, "cada opção com o seu ícone")
        jpg = {"mimeType": "image/jpeg", "buffer": JPG}
        with self.pg.expect_file_chooser() as fc:
            self.click('[data-a="ch-galeria"]')
        self.assertTrue(fc.value.is_multiple(), "a galeria deixa escolher várias")
        # No app do Home Assistant no Android (que perde o que se escolhe com multiple), uma de cada vez
        self.assertEqual(self.js("""(() => { const T = window.GERENCIA_TESTE, antes = T.haAndroid();
          Object.defineProperty(navigator, 'userAgent', { value: 'Mozilla/5.0 (Linux; Android 14) Home Assistant/2026.10.1', configurable: true });
          const no = T.haAndroid(); delete navigator.userAgent; return [antes, no]; })()"""), [False, True])
        self.assertEqual(self.account(".ch-menu"), 0, "escolher fecha o menu")
        fc.value.set_files(files=[dict(jpg, name="nota.jpg"), dict(jpg, name="nota2.jpg")])
        self.pg.wait_for_function("document.querySelectorAll('.ch-prev').length === 2")
        self.assertEqual(self.pg.get_attribute(".ch-pri", "data-a"), "ch-enviar", "com arquivo, o Enviar")
        self.click('[data-a="ch-anexo-rm"] >> nth=1')
        self.assertEqual(self.texts(".ch-prev > span:not(.ai-pdf)"), ["nota.jpg"])
        self.assertFalse(self.js("document.documentElement.scrollWidth > innerWidth"))
        self.click('[data-a="ch-enviar"]')
        self.pg.wait_for_function("!window.GERENCIA_TESTE.CH.enviando")
        self.wait()
        self.assertEqual(self.texts(".ch-msg.from-me .ch-attachment"), ["nota.jpg"], "o nome do arquivo na bolha")
        self.assertIn("Li o arquivo", self.bubbles()[1])
        self.assertEqual(self.account('.ch-action [data-a="ch-ok"]'), 1, "e o lançamento para confirmar")
        self.assertEqual(self.account(".ch-prev"), 0, "o arquivo foi junto")
        # Escolher arquivo, vários; os PDFs junto com as fotos; o Adicionar mais abre o mesmo de novo
        self.click('[data-a="ch-menu"]')
        with self.pg.expect_file_chooser() as fc:
            self.click('[data-a="ch-arquivo"]')
        self.assertTrue(fc.value.is_multiple(), "Escolher arquivo: vários de uma vez")
        fc.value.set_files(files=[{"name": "fatura.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4 x"},
                                  {"name": "boleto.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4 y"}])
        self.pg.wait_for_function("document.querySelectorAll('.ch-prev .ai-pdf').length === 2")
        self.assertEqual(self.texts(".ch-prev > span:not(.ai-pdf)"), ["fatura.pdf", "boleto.pdf"])
        self.assertEqual(self.text(".ch-more"), "Adicionar mais")
        with self.pg.expect_file_chooser() as fc:
            self.click('[data-a="ch-mais"]')
        self.assertTrue(fc.value.is_multiple())
        self.assertEqual(fc.value.element.get_attribute("accept"), "image/*,application/pdf", "o mesmo de antes")
        fc.value.set_files(files=[dict(jpg, name="nota.jpg")])
        self.pg.wait_for_function("document.querySelectorAll('.ch-prev').length === 3")
        self.assertEqual(self.account(".ch-qbt"), 0, "com arquivo, sem as perguntas prontas")
        # quantos a pessoa quiser
        with self.pg.expect_file_chooser() as fc:
            self.click('[data-a="ch-mais"]')
        fc.value.set_files(files=[dict(jpg, name=f"f{i}.jpg") for i in range(9)])
        self.pg.wait_for_function("document.querySelectorAll('.ch-prev').length === 12")
        self.assertEqual(self.account(".ch-more"), 1, "e dá para adicionar mais")
        self.fake("chatSend", "c => (window.__corpo = c, Promise.resolve({ mensagens: [] }))")
        self.click('[data-a="ch-enviar"]')
        self.pg.wait_for_function("window.__corpo")
        self.assertEqual([a["nome"] for a in self.js("window.__corpo.anexos")], ["fatura.pdf", "boleto.pdf", "nota.jpg", *(f"f{i}.jpg" for i in range(9))])

    def test_1_144_colar_a_foto(self):
        """O Ctrl+V com uma foto ou um PDF na área de transferência anexa como o clipe; o texto colado continua indo para a caixa."""
        self.open_()
        self.open_chat()
        paste = """async tipos => {
          const c = document.createElement('canvas'); c.width = c.height = 8; c.getContext('2d').fillRect(0, 0, 8, 8);
          const jpg = await new Promise(r => c.toBlob(r, 'image/jpeg'));
          const dt = new DataTransfer();
          for (const t of tipos) {
            if (t === 'texto') dt.setData('text/plain', 'oi');
            else dt.items.add(t === 'pdf' ? new File(['%PDF-1.4 x'], 'fatura.pdf', {type: 'application/pdf'}) : new File([jpg], 'image.jpg', {type: 'image/jpeg'}));
          }
          const ev = new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true});
          (document.querySelector('#ch-txt') || document.body).dispatchEvent(ev);
          return ev.defaultPrevented;
        }"""
        self.assertFalse(self.pg.evaluate(paste, ["texto"]), "só texto: a caixa recebe")
        self.assertFalse(self.pg.evaluate(paste, ["texto", "foto"]), "as células de uma planilha vêm também como imagem: vale o texto")
        self.assertEqual(self.account(".ch-prev"), 0)
        self.assertTrue(self.pg.evaluate(paste, ["foto"]))
        self.pg.wait_for_function("document.querySelectorAll('.ch-prev').length === 1")
        self.assertTrue(self.pg.evaluate(paste, ["foto", "pdf"]), "uma foto e um PDF de uma vez")
        self.pg.wait_for_function("document.querySelectorAll('.ch-prev').length === 3")
        self.assertEqual(self.account(".ch-prev .ai-pdf"), 1)
        self.assertEqual(self.pg.get_attribute(".ch-pri", "data-a"), "ch-enviar", "com arquivo, o Enviar")
        self.assertEqual(self.account(".ch-more"), 1, "o Adicionar mais continua")
        self.assertEqual(self.js("T.CH.fonte"), "arquivo")
        self.click('[data-a="ch-enviar"]')
        self.pg.wait_for_function("!window.GERENCIA_TESTE.CH.enviando")
        self.assertEqual(self.account(".ch-msg.from-me .ch-attachment"), 3, "foram junto com a mensagem")

    def test_falar_junto_com_o_arquivo(self):
        """Com arquivo e a caixa vazia, o Falar ao lado do Enviar; o que se fala vai junto com os arquivos."""
        self.open_()
        self.js("(T.S.voz = { pronta: true }, true)")
        self.open_chat()
        self.fake("spokenText", "() => Promise.resolve({ texto: 'lança essas duas' })")
        self.fake("chatSend", "c => (window.__corpo = c, Promise.resolve({ mensagens: [] }))")
        self.js("""(window.__G = T.Recorder, T.Recorder = class { async start() {} seconds() { return 2; } stop() { return new Int16Array(32000); } cancel() {} }, true)""")
        self.addCleanup(lambda: self.js("(T.Recorder = window.__G, true)"))
        self.assertEqual(self.account(".ch-speak-2"), 0, "sem arquivo, o microfone de sempre")
        self.click('[data-a="ch-menu"]')
        with self.pg.expect_file_chooser() as fc:
            self.click('[data-a="ch-galeria"]')
        fc.value.set_files(files=[{"name": "a.jpg", "mimeType": "image/jpeg", "buffer": JPG}, {"name": "b.jpg", "mimeType": "image/jpeg", "buffer": JPG}])
        self.pg.wait_for_function("document.querySelectorAll('.ch-prev').length === 2")
        self.assertEqual((self.account(".ch-speak-2"), self.pg.get_attribute(".ch-pri", "data-a")), (1, "ch-enviar"), "o Falar ao lado do Enviar")
        self.assertEqual(self.pg.get_attribute(".ch-speak-2", "aria-label"), "Falar: junto com os arquivos")
        self.fill_in("#ch-txt", "oi")
        self.assertEqual(self.account(".ch-speak-2"), 0, "escrevendo, só o Enviar")
        self.fill_in("#ch-txt", "")
        self.assertEqual(self.account(".ch-speak-2"), 1, "a caixa vazia, o Falar de novo")
        self.click(".ch-speak-2")
        self.pg.wait_for_function("window.GERENCIA_TESTE.CH.rec === 'on'")
        self.assertEqual((self.account(".ch-speak-2"), self.account(".ch-prev")), (0, 2), "ouvindo: os arquivos ficam")
        self.click('[data-a="ch-mic"]')
        self.pg.wait_for_function("window.__corpo")
        c = self.js("window.__corpo")
        self.assertEqual((c["texto"], c["fala"], [a["nome"] for a in c["anexos"]]), ("lança essas duas", True, ["a.jpg", "b.jpg"]))

    def test_shift_enter_quebra_a_linha(self):
        self.open_()
        self.open_chat()
        self.pg.click("#ch-txt")
        self.pg.keyboard.type("linha 1")
        self.pg.keyboard.press("Shift+Enter")
        self.pg.keyboard.type("linha 2")
        self.assertEqual(self.pg.input_value("#ch-txt"), "linha 1\nlinha 2")
        self.assertEqual(self.account(".ch-msg"), 0, "não enviou")

    def test_mostra_pensando_enquanto_espera(self):
        self.open_()
        self.open_chat()
        self.fake("chatSend", "() => new Promise(r => { window.__soltar = () => r({ mensagens: [] }); })")
        self.fill_in("#ch-txt", "oi")
        self.click('[data-a="ch-enviar"]')
        self.assertEqual(self.account(".ch-thinking"), 1)
        self.assertEqual(self.bubbles()[0], "oi", "a pergunta aparece na hora")
        self.assertTrue(self.pg.locator("#ch-txt").is_enabled())
        self.js("(window.__soltar(), true)")
        self.pg.wait_for_function("!window.GERENCIA_TESTE.CH.enviando")
        self.wait()
        self.assertEqual(self.account(".ch-thinking"), 0)

    def test_manda_a_tela_e_a_aba(self):
        self.open_(ui={"tab": "caixa"})
        self.open_chat()
        self.fake("chatSend", "c => (window.__corpo = c, Promise.resolve({ mensagens: [] }))")
        self.submit("o que é isso?")
        c = self.js("window.__corpo")
        self.assertEqual((c["texto"], c["aba"], c["fala"]), ("o que é isso?", "caixa", False))
        self.assertIn("Caixa", c["tela"])
        self.assertLessEqual(len(c["tela"]), 3000)

    def test_erro_devolve_o_texto_para_o_campo(self):
        self.open_()
        self.open_chat()
        self.fake("chatSend", "() => Promise.reject(new Error('A IA não respondeu.'))")
        self.submit("quanto gastei?")
        self.assertEqual(self.text(".ch-footer .msg-error"), "A IA não respondeu.")
        self.assertEqual(self.pg.input_value("#ch-txt"), "quanto gastei?")
        self.assertEqual(self.account(".ch-msg"), 0, "a pergunta que não foi sai da conversa")

    def test_erro_nao_apaga_o_que_foi_escrito_enquanto_esperava(self):
        self.open_()
        self.open_chat()
        self.fake("chatSend", "() => new Promise((ok, no) => { window.__fail = () => no(new Error('A IA não respondeu.')); })")
        self.fill_in("#ch-txt", "quanto gastei?")
        self.click('[data-a="ch-enviar"]')
        self.fill_in("#ch-txt", "e no mês passado?")
        self.js("(window.__fail(), true)")
        self.pg.wait_for_function("!window.GERENCIA_TESTE.CH.enviando")
        self.wait()
        self.assertEqual(self.pg.input_value("#ch-txt"), "quanto gastei?\ne no mês passado?")

    def test_conversa_guardada_abre_de_onde_parou(self):
        self.open_(conversation=[{"id": "m1", "papel": "eu", "texto": "oi"}, {"id": "m2", "papel": "ia", "texto": "Olá, Ana!"}])
        self.open_chat()
        self.assertEqual(self.bubbles(), ["oi", "Olá, Ana!"])
        self.assertEqual(self.account(".ch-sug"), 0)
        body = self.pg.locator("#sheets .dialog-body")
        self.assertGreaterEqual(body.evaluate("e => e.scrollTop + e.clientHeight"), body.evaluate("e => e.scrollHeight") - 2, "rola até a última mensagem")

    def test_as_mensagens_anteriores(self):
        """A janela abre nas últimas; as de antes vêm quando a pessoa pede, e a que estava à vista não sai do lugar."""
        self.open_()
        self.fake("chat", """n => { const all = Array.from({ length: 190 }, (_, i) => ({ id: 'm' + i, papel: i % 2 ? 'ia' : 'eu', texto: 'Mensagem ' + i })), last = all.slice(-(n || 60));
            return Promise.resolve({ mensagens: last, ...(all.length > last.length ? { antigas: all.length - last.length } : {}) }); }""")
        self.open_chat()
        self.assertEqual((len(self.bubbles()), self.text('[data-a="ch-antigas"]')), (60, "Ver as anteriores (130)"))
        body = self.pg.locator("#sheets .dialog-body")
        self.pg.wait_for_function("document.querySelector('#sheets .page-sheet').getAnimations().every(a => a.playState !== 'running')")
        body.evaluate("e => { e.scrollTop = 0; }")
        top = ("() => Math.round([...document.querySelectorAll('.ch-bubble')].find(b => b.textContent.trim() === 'Mensagem 130')"
                ".getBoundingClientRect().top - document.querySelector('#sheets .dialog-body').getBoundingClientRect().top)")
        before = self.pg.evaluate(top)
        self.click('[data-a="ch-antigas"]')
        self.pg.wait_for_function("document.querySelectorAll('.ch-bubble').length === 160")
        self.assertAlmostEqual(self.pg.evaluate(top), before, delta=2)
        self.assertEqual(self.text('[data-a="ch-antigas"]'), "Ver as anteriores (30)")
        self.click('[data-a="ch-antigas"]')
        self.pg.wait_for_function("document.querySelectorAll('.ch-bubble').length === 190")
        self.assertEqual((self.bubbles()[0], self.account('[data-a="ch-antigas"]')), ("Mensagem 0", 0))
        # a resposta seguinte traz as últimas, e as de antes que já estavam aqui continuam
        self.fake("chatSend", "c => Promise.resolve({ mensagens: Array.from({ length: 60 }, (_, i) => ({ id: 'm' + (i + 132), papel: i % 2 ? 'ia' : 'eu', texto: 'Mensagem ' + (i + 132) })), antigas: 132 })")
        self.submit("oi")
        self.assertEqual((len(self.bubbles()), self.bubbles()[0], self.bubbles()[-1], self.account('[data-a="ch-antigas"]')), (192, "Mensagem 0", "Mensagem 191", 0))

    def test_erro_ao_abrir(self):
        self.open_()
        self.fake("chat", "() => Promise.reject(new Error('fora do ar'))")
        self.click('.header-top [data-a="chat"]')
        self.pg.wait_for_selector('#sheets [data-a="falta-de-novo"]')
        self.assertIn("Não consegui abrir a conversa. fora do ar", self.text("#sheets .empty-text"))
        # O que se escreve vai mesmo assim; se também não for, a frase continua no lugar das mensagens de antes
        self.fake("chatSend", "() => Promise.reject(new Error('A IA não respondeu.'))")
        self.submit("quanto gastei?")
        self.assertEqual(self.text(".ch-footer .msg-error"), "A IA não respondeu.")
        self.assertIn("Não consegui abrir a conversa.", self.text("#sheets .empty-text"))
        self.assertEqual(self.pg.input_value("#ch-txt"), "quanto gastei?")
        # o Tentar de novo traz as mensagens de antes e não apaga o que está escrito
        self.fake("chat", "async () => ({ mensagens: [{ id: 'm1', papel: 'eu', texto: 'oi' }, { id: 'm2', papel: 'ia', texto: 'Olá, Ana!' }] })")
        self.click('#sheets [data-a="falta-de-novo"]')
        self.pg.wait_for_selector("#sheets .ch-msg.ai-mark")
        self.assertEqual(self.bubbles(), ["oi", "Olá, Ana!"])
        self.assertEqual((self.account("#sheets .empty-text"), self.pg.input_value("#ch-txt")), (0, "quanto gastei?"))

    def test_falada_tem_o_microfone_na_bolha(self):
        self.open_(conversation=[{"id": "m1", "papel": "eu", "texto": "oi", "fala": True}, {"id": "m2", "papel": "eu", "texto": "tchau"}])
        self.open_chat()
        self.assertEqual([self.pg.locator(".ch-msg.from-me").nth(i).locator(".ic-s").count() for i in range(2)], [1, 0])


class TestAIText(ChatScreen):
    def fmt(self, t):
        return self.js("T.fmtIA(a)", t)

    def test_negrito_lista_e_paragrafos(self):
        self.open_()
        self.assertEqual(self.fmt("Seu saldo é **R$ 10**.\n\nContas:\n- Luz\n- Água\nFim"),
                         "<p>Seu saldo é <b>R$ 10</b>.</p><p>Contas:</p><ul><li>Luz</li><li>Água</li></ul><p>Fim</p>")

    def test_html_da_ia_nao_entra(self):
        self.open_()
        self.assertEqual(self.fmt('<img src=x onerror="alert(1)"> **<b>oi</b>**'), "<p>&lt;img src=x onerror=\"alert(1)\"&gt; <b>&lt;b&gt;oi&lt;/b&gt;</b></p>")

    def test_texto_da_pessoa_escapado(self):
        self.open_(conversation=[{"id": "m1", "papel": "eu", "texto": "<i>oi</i>\nlinha"}])
        self.open_chat()
        self.assertEqual(self.markup_of(".ch-msg.from-me .ch-bubble"), "&lt;i&gt;oi&lt;/i&gt;<br>linha")


# ---------------------------------------------------------------------------------------------------------------
class TestActions(ChatScreen):
    def test_lancar_confirmar(self):
        self.open_()
        self.open_chat()
        self.submit("gastei 45 no mercado")
        self.assertEqual(self.text(".ch-action-t"), "Lançar", "o título do cartão")
        # O título de um grupo, como se escreve, sem as maiúsculas espaçadas
        self.assertEqual(self.js("(s => [s.textTransform, s.letterSpacing, s.fontSize, s.fontWeight])(getComputedStyle(document.querySelector('.ch-action-t')))"),
                         ["none", "normal", "14px", "500"])
        self.assertIn("Mercado", self.text(".ch-action"))
        self.assertIn("hoje · Mercado", self.text(".ch-action"))
        self.confirm()
        l = [x for x in self.data()["lancamentos"] if x["descricao"] == "Mercado"]
        self.assertEqual([(x["valor"], x["data"], x["pago"], x["categoria"], x["conta"]) for x in l], [(45, "2026-11-02", True, "c-mercado", "k-ana")])
        self.assertEqual(self.texts(".ch-completed"), ["Lançado"])
        self.assertEqual(self.notice(), "Lançado")
        self.assertEqual(self.account('[data-a="ch-ok"]'), 0, "confirmado não confirma de novo")

    def test_lancar_no_cartao(self):
        self.open_()
        self.open_chat()
        self.submit("gastei 80 no mercado no cartão")
        self.assertIn("no cartão", self.text(".ch-action"))
        self.confirm()
        l = next(x for x in self.data()["lancamentos"] if x["descricao"] == "Mercado")
        self.assertEqual((l["cartao"], l["conta"], l["pago"]), (True, "k-ana", False), "no cartão fica para a fatura")

    def test_lancar_editar_abre_a_conferencia_por_cima_e_volta(self):
        self.open_()
        self.open_chat()
        self.submit("gastei 45 no mercado")
        self.click('[data-a="ch-editar"]')
        self.assertEqual((self.sheet(), self.levels_list()), ("Conferir lançamentos", 2))
        self.click('[data-a="ia-salvar"]')
        self.pg.wait_for_timeout(50)
        self.wait()
        self.assertEqual((self.sheet(), self.levels_list()), ("Conversa", 1), "salvar volta para a conversa")
        self.assertEqual(self.texts(".ch-completed"), ["Lançado"])
        self.assertEqual(len([x for x in self.data()["lancamentos"] if x["descricao"] == "Mercado"]), 1)

    def test_editar_e_voltar_sem_salvar(self):
        self.open_()
        self.open_chat()
        self.submit("gastei 45 no mercado")
        self.click('[data-a="ch-editar"]')
        self.go_back()
        self.assertEqual((self.sheet(), self.levels_list()), ("Conversa", 1))
        self.assertEqual(self.account('[data-a="ch-ok"]'), 1, "a ação continua esperando")
        self.assertFalse(any(x["descricao"] == "Mercado" for x in self.data()["lancamentos"]))

    def test_repetido_abre_a_conferencia_em_vez_de_lancar(self):
        d = data()
        d["lancamentos"].append({"id": "m0", "tipo": "despesa", "descricao": "Mercado", "valor": 45, "data": "2026-11-02", "pago": True, "categoria": "c-mercado"})
        self.open_(d)
        self.open_chat()
        self.submit("gastei 45 no mercado")
        self.confirm()
        self.assertEqual(self.sheet(), "Conferir lançamentos", "parece repetido: mostra para conferir")
        self.assertEqual(len([x for x in self.data()["lancamentos"] if x["descricao"] == "Mercado"]), 1, "não lançou de novo")

    def test_dois_toques_em_confirmar_dizem_que_deu_certo(self):
        """O lançamento entrava uma vez só, mas o aviso virava «Já foi salvo em outro aparelho.»."""
        self.open_()
        self.open_chat()
        self.submit("gastei 45 no mercado")
        self.js("((b) => (b.click(), b.click(), true))(document.querySelector('[data-a=\"ch-ok\"]'))")
        self.wait()
        self.assertEqual((self.notice(), self.texts(".ch-completed")), ("Lançado", ["Lançado"]))
        self.assertEqual(sum(x["descricao"] == "Mercado" for x in self.data()["lancamentos"]), 1)

    def test_pagar_confirmar_com_outro_valor(self):
        self.open_()
        self.open_chat()
        self.submit("paguei a luz, 190 reais")
        card = self.text(".ch-action")
        self.assertIn("vence 20/11 · conta de R$ 180,00", card)
        self.assertIn("R$ 190,00", card)
        self.confirm()
        light_power = next(x for x in self.data()["lancamentos"] if x["id"] == "l-luz")
        self.assertEqual((light_power["pago"], light_power["valor"]), (True, 190))
        self.assertEqual((self.texts(".ch-completed"), self.notice()), (["Pago"], "Pagamento confirmado"))

    def test_pagar_a_conta_sem_valor_pergunta_quanto(self):
        """O Confirmar da Conversa gravava R$ 0,00."""
        d = data()
        next(x for x in d["lancamentos"] if x["id"] == "l-luz")["valor"] = 0
        self.open_(d)
        self.open_chat()
        self.submit("paguei a luz")
        self.confirm()
        self.assertEqual(self.sheet(), "Confirmar pagamento")
        self.assertFalse(next(x for x in self.data()["lancamentos"] if x["id"] == "l-luz").get("pago"))

    def test_pagar_editar_abre_confirmar_pagamento(self):
        self.open_()
        self.open_chat()
        self.submit("paguei a luz")
        self.click('[data-a="ch-editar"]')
        self.assertEqual((self.sheet(), self.levels_list(), self.pg.input_value("#pay-v")), ("Confirmar pagamento", 2, "180,00"))
        self.click('[data-a="pg-ok"]')
        self.pg.wait_for_timeout(50)
        self.wait()
        self.assertEqual((self.sheet(), self.texts(".ch-completed")), ("Conversa", ["Pago"]))

    def test_pagar_fixo_do_mes_ainda_nao_lancado(self):
        d = base(bancos=BANKS, recorrencias=[{"id": "r-net", "tipo": "despesa", "descricao": "Internet", "valor": 120, "dia": 25, "inicio": "2026-11", "categoria": "c-contas"}])
        self.open_(d)
        self.open_chat()
        self.submit("paguei a internet")
        self.confirm()
        l = [x for x in self.data()["lancamentos"] if x.get("recorrencia") == "r-net"]
        self.assertEqual([(x["competencia"], x["pago"], x["valor"]) for x in l], [("2026-11", True, 120)])

    def test_pagar_conta_ja_paga_avisa(self):
        self.open_()
        self.open_chat()
        self.submit("paguei a luz")
        self.js("(T.S.d.lancamentos.find(l => l.id === 'l-luz').pago = true, true)")
        self.confirm()
        self.assertEqual(self.notice(), "Essa conta não está mais em aberto.")
        self.assertEqual(self.account('[data-a="ch-ok"]'), 1)

    def test_pagar_fatura(self):
        d = data()
        d["lancamentos"].append({"id": "k1", "tipo": "despesa", "descricao": "Farmácia", "valor": 60, "data": "2026-10-28", "conta": "k-ana", "cartao": True})
        self.open_(d)
        self.open_chat()
        self.js("""(T.api.__c = T.api.chatSend, T.api.chatSend = async c => {
            T.CHAT_DEMO.push({ id: 'e1', papel: 'eu', texto: c.texto }, { id: 'a1', papel: 'ia', texto: 'Marco a fatura.',
              acoes: { pagar: [{ id: 'f:k-ana|2026-11-12', descricao: 'Fatura Banco Azul · Ana', vencimento: '2026-11-12', valor_conta: 60, valor: 60, tipo: 'fatura' }] } });
            return { mensagens: JSON.parse(JSON.stringify(T.CHAT_DEMO)) }; }, true)""")
        self.addCleanup(lambda: self.js("(T.api.chatSend = T.api.__c, true)"))
        self.submit("paguei a fatura do azul")
        self.assertEqual(self.text(".ch-action-t"), "Pagar fatura")
        self.confirm()
        self.assertTrue(next(x for x in self.data()["lancamentos"] if x["id"] == "k1")["pago"])
        self.assertEqual(self.notice(), "Fatura paga")

    def test_pagar_fatura_com_outro_valor(self):
        """A pessoa disse o total do banco, e ele não é o do app: a janela mostra a diferença antes. O Editar abre a mesma."""
        d = data()
        d["lancamentos"].append({"id": "k1", "tipo": "despesa", "descricao": "Farmácia", "valor": 60, "data": "2026-10-28", "conta": "k-ana", "cartao": True})
        self.open_(d)
        self.js("""(T.CHAT_DEMO.push({ id: 'a1', papel: 'ia', texto: 'Marco a fatura.', acoes: { pagar: [{ id: 'f:k-ana|2026-11-12',
            descricao: 'Fatura Banco Azul · Ana', vencimento: '2026-11-12', valor_conta: 60, valor: 75.5, tipo: 'fatura' }] } }), true)""")
        self.open_chat()
        self.assertIn("conta de R$ 60,00", self.text(".ch-action"))
        self.confirm()
        self.assertEqual((self.sheet(), self.pg.input_value("#pf-v")), ("Pagar fatura", "75,50"))
        self.assertIn("Faltam R$ 15,50 aqui.", self.sheet_text())
        self.click('.dialog-header [data-a="fechar"]')
        self.assertEqual(self.sheet(), "Conversa", "volta para a conversa, nada pago")
        self.click('[data-a="ch-editar"]')
        self.assertEqual(self.sheet(), "Pagar fatura")
        self.click('.dialog-footer [data-a="pf-ok"]')
        self.assertEqual((self.sheet(), self.notice()), ("Conversa", "Fatura paga"))
        self.assertEqual(sorted((l["descricao"], l["valor"]) for l in self.data()["lancamentos"] if l.get("fatura") == "2026-11-12"),
                         [("Diferença da fatura", 15.5), ("Farmácia", 60)])
        self.assertEqual(self.js("T.CHAT_DEMO[0].estado"), {"pagar.0": "feito"})

    def test_um_cartao_por_conta(self):
        self.open_()
        self.js("""(T.CHAT_DEMO.push({ id: 'a1', papel: 'ia', texto: 'Marco as duas.', acoes: { pagar: [
            { id: 'l-luz', descricao: 'Luz', vencimento: '2026-11-20', valor_conta: 180, valor: 180, tipo: 'conta' },
            { id: 'l-agua', descricao: 'Água', vencimento: '2026-11-21', valor_conta: 90, valor: 90, tipo: 'conta' }] } }), true)""")
        self.open_chat()
        self.assertEqual(self.account(".ch-action"), 2)
        self.pg.locator('[data-a="ch-ok"]').nth(0).click()
        self.wait()
        self.pg.wait_for_timeout(50)
        self.assertEqual(self.js("T.CHAT_DEMO[0].estado"), {"pagar.0": "feito"}, "só o primeiro cartão fica pago")
        self.assertEqual(self.account('[data-a="ch-ok"]'), 1)

    def test_aplicar_no_investimento(self):
        self.open_()
        self.open_chat()
        self.submit("apliquei 300 no cdb azul")
        self.assertIn("Aplicar em CDB Azul", self.text(".ch-action"))
        self.assertIn("R$ 1.000,00 → R$ 1.300,00", self.text(".ch-action"))
        self.confirm()
        self.assertEqual(self.data()["investimentos"][0]["valor"], 1300)
        self.assertEqual(self.notice(), "Aporte aplicado")
        self.assertNotIn("→", self.text(".ch-action"), "confirmado não recalcula o antes → depois")

    def test_investimento_editar_abre_conferir_investimentos(self):
        self.open_()
        self.open_chat()
        self.submit("apliquei 300 no cdb azul")
        self.click('[data-a="ch-editar"]')
        self.assertEqual((self.sheet(), self.levels_list()), ("Conferir investimentos", 2))
        self.click('[data-a="ia-salvar"]')
        self.pg.wait_for_timeout(50)
        self.wait()
        self.assertEqual((self.sheet(), self.texts(".ch-completed")), ("Conversa", ["Atualizado"]))
        self.assertEqual(self.data()["investimentos"][0]["valor"], 1300)

    def test_saldo_novo(self):
        self.open_()
        self.js("""(T.CHAT_DEMO.push({ id: 'a1', papel: 'ia', texto: 'Atualizo.', acoes: { investimentos: [
            { existente: 'i1', nome: 'CDB Azul', banco: '', tipo: 'cdb', valor: 1500, aporte: 0, indexador: 'parado', taxa: 0, vencimento: '', liquidez: 'vencimento', dono: '', confianca: 'alta' }] } }), true)""")
        self.open_chat()
        self.assertIn("Saldo de CDB Azul", self.text(".ch-action"))
        self.confirm()
        self.assertEqual((self.data()["investimentos"][0]["valor"], self.notice()), (1500, "Investimento atualizado"))

    def test_cartao_feito_ou_deixado_de_lado_vindo_guardado(self):
        action = {"lancamentos": [{"tipo": "despesa", "descricao": "Feira", "valor": 30, "data": "2026-11-01", "categoria": "c-mercado"}]}
        self.open_(conversation=[{"id": "a1", "papel": "ia", "texto": "x", "acoes": action, "estado": {"lancamentos": "feito"}},
                             {"id": "a2", "papel": "ia", "texto": "y", "acoes": action, "estado": {"lancamentos": "dispensado"}}])
        self.open_chat()
        self.assertEqual(self.texts(".ch-completed"), ["Lançado", "Deixado de lado"])
        self.assertEqual(self.account('[data-a="ch-ok"]'), 0)

    def test_falha_ao_marcar_nao_desfaz_o_que_foi_feito(self):
        self.open_()
        self.open_chat()
        self.submit("gastei 45 no mercado")
        self.fake("chatDoAction", "() => Promise.reject(new Error('fora'))")
        self.confirm()
        self.assertEqual(self.texts(".ch-completed"), ["Lançado"], "o cartão fica marcado aqui")
        self.assertTrue(any(x["descricao"] == "Mercado" for x in self.data()["lancamentos"]))


# ---------------------------------------------------------------------------------------------------------------
class TestDialog(ChatScreen):
    def test_voltar_do_celular_fecha(self):
        self.open_()
        self.open_chat()
        self.go_back()
        self.assertEqual(self.levels_list(), 0)

    def test_x_fecha_e_reabrir_mantem_a_conversa(self):
        self.open_()
        self.open_chat()
        self.submit("oi")
        self.click('.dialog-header [data-a="fechar"]')
        self.assertEqual(self.levels_list(), 0)
        self.open_chat()
        self.assertEqual(self.bubbles()[0], "oi")

    def test_texto_digitado_sobrevive_ao_redesenho(self):
        self.open_()
        self.open_chat()
        self.fill_in("#ch-txt", "metade da pergunta")
        self.js("(T.render(), true)")
        self.assertEqual(self.pg.input_value("#ch-txt"), "metade da pergunta")

    def test_nova_conversa_recomeca(self):
        self.open_(conversation=[{"id": "m1", "papel": "eu", "texto": "oi"}])
        self.open_chat()
        self.assertEqual(self.js("document.querySelector('[data-a=\"ch-nova\"]').getAttribute('aria-label')"), "Nova conversa")
        self.click('[data-a="ch-nova"]')
        self.pg.wait_for_timeout(30)
        self.wait()
        self.assertEqual((self.account(".ch-msg"), self.account(".ch-sug .chip"), self.js("T.CHAT_DEMO.length")), (0, 6, 0), "as 6 perguntas de novo")
        self.assertEqual(self.sheet(), "Conversa", "continua aberto, vazio")

    def test_nova_conversa_espera_a_resposta(self):
        """Tocada com a IA respondendo, a resposta da conversa de antes caía na nova."""
        self.open_(conversation=[{"id": "m1", "papel": "eu", "texto": "oi"}])
        self.open_chat()
        is_off = "document.querySelector('[data-a=\"ch-nova\"]').disabled"
        self.assertFalse(self.js(is_off))
        self.fake("chatSend", "b => new Promise(ok => { window._responde = () => ok(window.__orig_chatSend(b)); })")
        self.fill_in("#ch-txt", "quanto gastei?")
        self.click('[data-a="ch-enviar"]')
        self.pg.wait_for_function("!!window._responde")
        self.assertTrue(self.js(is_off))
        self.js("(window._responde(), true)")
        self.pg.wait_for_function("!window.GERENCIA_TESTE.CH.enviando")
        self.wait()
        self.assertFalse(self.js(is_off))

    def test_sem_mensagens_sem_nova_conversa(self):
        self.open_()
        self.open_chat()
        self.assertEqual(self.account('[data-a="ch-nova"]'), 0)

    def test_nova_conversa_com_erro_avisa(self):
        self.open_(conversation=[{"id": "m1", "papel": "eu", "texto": "oi"}])
        self.open_chat()
        self.js("(window._limpar = T.api.chatClear, T.api.chatClear = () => Promise.reject(new Error('sem rede')), true)")
        self.addCleanup(lambda: self.js("(T.api.chatClear = window._limpar, true)"))
        self.click('[data-a="ch-nova"]')
        self.assertIn("Não consegui começar uma nova conversa. sem rede", self.notice())
        self.assertEqual(self.bubbles(), ["oi"], "a conversa fica")

    def test_fechar_conversa_guarda_rascunho_e_envio_em_andamento(self):
        self.open_()
        self.open_chat()
        self.fill_in("#ch-txt", "quanto gastei no mercado?")
        self.click('.dialog-header [data-a="fechar"]')
        self.wait()
        self.open_chat()
        self.assertEqual(self.pg.input_value("#ch-txt"), "quanto gastei no mercado?", "o rascunho volta ao abrir de novo")
        # pergunta já enviada e ainda sem resposta: fechar e reabrir mantém esperando e, se falhar fechada, volta para a caixa
        self.fake("chatSend", "b => new Promise((ok, fail) => { window._falha = () => fail(new Error('sem rede')); window._ok = () => ok(window.__orig_chatSend(b)); })")
        self.click('[data-a="ch-enviar"]')
        self.pg.wait_for_function("!!window._falha")
        self.click('.dialog-header [data-a="fechar"]')
        self.wait()
        self.open_chat()
        self.assertTrue(self.js("window.GERENCIA_TESTE.CH.enviando"), "continua esperando a resposta")
        self.assertIn("quanto gastei no mercado?", self.bubbles())
        self.click('.dialog-header [data-a="fechar"]')
        self.wait()
        self.js("(window._falha(), true)")
        self.pg.wait_for_timeout(40)
        self.open_chat()
        self.assertEqual(self.pg.input_value("#ch-txt"), "quanto gastei no mercado?", "falhou fechada: a pergunta volta para a caixa")
        self.fill_in("#ch-txt", "")
        self.click('.dialog-header [data-a="fechar"]')
        self.wait()


class TestDictate(ChatScreen):
    def test_sem_voz_sem_microfone(self):
        self.open_()
        self.js("(T.S.voz = { pronta: false }, true)")
        self.addCleanup(lambda: self.js("(T.S.voz = { pronta: true }, true)"))
        self.open_chat()
        self.assertEqual(self.account('[data-a="ch-mic"]'), 0)

    def test_ditar_manda_como_fala(self):
        self.open_()
        self.js("(T.S.voz = { pronta: true }, true)")
        self.open_chat()
        self.fake("spokenText", "() => Promise.resolve({ texto: 'gastei 45 no mercado' })")
        self.js("""(window.__G = T.Recorder, T.Recorder = class { async start() {} seconds() { return 2; } stop() { return new Int16Array(32000); } cancel() {} }, true)""")
        self.addCleanup(lambda: self.js("(T.Recorder = window.__G, true)"))
        self.click('[data-a="ch-mic"]')
        self.pg.wait_for_function("window.GERENCIA_TESTE.CH.rec === 'on'")
        self.wait()
        self.assertTrue(self.pg.locator("#ch-txt").is_disabled(), "enquanto ouve, o campo espera")
        self.assertIn("Ouvindo", self.pg.get_attribute("#ch-txt", "placeholder"))
        self.click('[data-a="ch-mic"]')
        self.pg.wait_for_function("window.GERENCIA_TESTE.CH.msgs.length >= 2 && !window.GERENCIA_TESTE.CH.enviando")
        self.wait()
        self.assertEqual(self.bubbles()[0], "gastei 45 no mercado")
        self.assertEqual(self.js("T.CHAT_DEMO[0].fala"), True)

    def test_microfone_bloqueado_explica(self):
        self.open_()
        self.js("(T.S.voz = { pronta: true }, true)")
        self.open_chat()
        self.js("""(window.__G = T.Recorder, window.__D = T.DEMO, T.Recorder = class { async start() { throw Object.assign(new Error('x'), { name: 'NotAllowedError' }); } cancel() {} }, true)""")
        self.addCleanup(lambda: self.js("(T.Recorder = window.__G, true)"))
        # na prévia ele seguiria com o simulado; aqui vale a mensagem do app (DEMO não muda; só confere o texto do erro)
        self.assertIn("O microfone está bloqueado", self.js("T.micError({ name: 'NotAllowedError' })"))

    def test_nada_ouvido(self):
        self.open_()
        self.js("(T.S.voz = { pronta: true }, true)")
        self.open_chat()
        self.js("""(window.__G = T.Recorder, T.Recorder = class { async start() {} seconds() { return 0; } stop() { return new Int16Array(10); } cancel() {} }, true)""")
        self.addCleanup(lambda: self.js("(T.Recorder = window.__G, true)"))
        self.click('[data-a="ch-mic"]')
        self.pg.wait_for_function("window.GERENCIA_TESTE.CH.rec === 'on'")
        self.click('[data-a="ch-mic"]')
        self.assertEqual(self.text(".ch-footer .msg-error"), "Não ouvi nada. Toque no microfone e fale.")
        self.assertEqual(self.account(".ch-msg"), 0)

    def test_cancelar_enquanto_ouve_nao_manda_nada(self):
        """Ouvindo, o clipe dá lugar ao Cancelar: o microfone para, nada é transcrito nem enviado."""
        self.open_()
        self.js("(T.S.voz = { pronta: true }, window.__cancelou = 0, window.__ouviu = 0, true)")
        self.open_chat()
        self.fake("spokenText", "() => (window.__ouviu++, Promise.resolve({ texto: 'não era para ir' }))")
        self.js("""(window.__G = T.Recorder, T.Recorder = class { async start() {} seconds() { return 2; } stop() { return new Int16Array(32000); } cancel() { window.__cancelou++; } }, true)""")
        self.addCleanup(lambda: self.js("(T.Recorder = window.__G, true)"))
        self.assertEqual((self.account('[data-a="ch-mic-cancelar"]'), self.account(".ch-clip")), (0, 1), "sem ouvir: o clipe, sem o Cancelar")
        self.click('[data-a="ch-mic"]')
        self.pg.wait_for_function("window.GERENCIA_TESTE.CH.rec === 'on'")
        self.wait()
        self.assertEqual((self.account('[data-a="ch-mic-cancelar"]'), self.account(".ch-clip")), (1, 0), "ouvindo: o Cancelar no lugar do clipe")
        self.assertEqual(self.pg.get_attribute('[data-a="ch-mic-cancelar"]', "aria-label"), "Cancelar: não enviar o que falei")
        sides = self.js("['[data-a=\"ch-mic-cancelar\"]', '[data-a=\"ch-mic\"]'].map(s => { const b = document.querySelector(s).getBoundingClientRect(); return [Math.round(b.width), Math.round(b.height)]; })")
        self.assertEqual(sides[0], sides[1], "o Cancelar e o Pronto do mesmo tamanho")
        self.click('[data-a="ch-mic-cancelar"]')
        self.wait()
        self.assertEqual((self.js("T.CH.rec"), self.js("T.CHG"), self.js("window.__cancelou"), self.js("window.__ouviu")), ("off", None, 1, 0))
        self.assertEqual((self.account(".ch-msg"), self.account(".ch-footer .msg-error")), (0, 0), "nada foi enviado, e sem aviso de erro")
        self.assertEqual((self.account('[data-a="ch-mic-cancelar"]'), self.account(".ch-clip"), self.pg.get_attribute(".ch-pri", "data-a")), (0, 1, "ch-mic"), "a caixa volta ao normal")
        self.assertFalse(self.pg.locator("#ch-txt").is_disabled())
        self.click('[data-a="ch-mic"]')
        self.pg.wait_for_function("window.GERENCIA_TESTE.CH.rec === 'on'")
        self.pg.go_back()
        self.pg.wait_for_function("window.GERENCIA_TESTE.CH && window.GERENCIA_TESTE.CH.rec === 'off'")
        self.assertEqual((self.js("window.__cancelou"), self.js("window.__ouviu"), self.account(".ch-clip")), (2, 0, 1), "o Voltar para a gravação; a Conversa continua")
        self.click('[data-a="ch-menu"]')
        self.assertEqual(self.account(".ch-menu"), 1)
        self.pg.go_back()
        self.pg.wait_for_function("!document.querySelector('.ch-menu')")
        self.assertTrue(self.js("!!window.GERENCIA_TESTE.CH"), "o Voltar fecha o menu do clipe; a Conversa continua")
        self.js("(document.querySelector('[data-a=\"ch-mic-cancelar\"]') || { click() {} }).click()")  # sem ouvir, nada acontece
        self.assertEqual(self.js("T.CH.rec"), "off")

    def test_fechar_enquanto_ouve_desliga_o_microfone(self):
        self.open_()
        self.js("(T.S.voz = { pronta: true }, window.__cancelou = 0, true)")
        self.open_chat()
        self.js("""(window.__G = T.Recorder, T.Recorder = class { async start() {} seconds() { return 1; } stop() { return new Int16Array(0); } cancel() { window.__cancelou++; } }, true)""")
        self.addCleanup(lambda: self.js("(T.Recorder = window.__G, true)"))
        self.click('[data-a="ch-mic"]')
        self.pg.wait_for_function("window.GERENCIA_TESTE.CH.rec === 'on'")
        # O Voltar desliga o microfone e a Conversa continua; o Voltar seguinte fecha
        self.go_back()
        self.assertEqual((self.levels_list(), self.js("window.__cancelou"), self.js("T.CHG")), (1, 1, None))
        self.go_back()
        self.assertEqual(self.levels_list(), 0)


if __name__ == "__main__":
    unittest.main()
