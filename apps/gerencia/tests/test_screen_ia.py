"""A tela da leitura por IA, da câmera (Digitalizar com IA) e do Falar, testada como quem usa: toca, escolhe, confere.

Roda o app.js de verdade num Chromium (base em tests/screen_base.py: prévia, relógio parado em 02/11/2026 10:00, 390 px).
Para ser rápido e exato, cada teste troca por falsos (em setUp) o que depende do Home Assistant e do aparelho:
  - a IA (api.iaLer): guarda o que foi enviado em window.__ia.pedidos e responde window.__ia.resp (ou o erro __ia.erro);
    com __ia.segura, só responde quando o teste chama release_ai, para ver a tela "lendo";
  - a fala para texto (api.vozTexto), do mesmo jeito, em window.__voz;
  - o microfone (a classe Gravador): quantos segundos e quantas amostras "gravou", em window.__grav;
  - a câmera (navigator.mediaDevices.getUserMedia): um vídeo de um canvas, sem permissão ou com erro, em window.__cam;
  - guardar imagem (api.foto), em window.__fotos.
As funções puras da IA (prepare_cash_review, apply_cash_ai, apply_invest_ai, ai_paid, balance_diff, owner_of...) já estão
em tests/test_screen.py; aqui fica o que aparece na tela e o que é gravado depois de tocar nos botões.

Um teste marcado com @unittest.expectedFailure e "BUG:" descreve o comportamento certo (DOCS.md, AGENTS.md) que o app ainda não tem. Dados sempre
inventados (Ana, Beto, Carla, Banco Azul...)."""
import os
import unittest

from tests.base import ROOT, start_playwright
from tests.screen_base import Screen, base, BANKS, INDEX, sync_playwright

JPG = os.path.join(ROOT, "tests", "e2e", "fixtures", "print.jpg")
PDF = os.path.join(ROOT, "tests", "e2e", "fixtures", "recibo-teste.pdf")

AI_DISABLED = {"corrigir": True, "ia": False}

# investimentos sem rendimento (o valor de hoje é o valor informado: as contas da tela ficam exatas)
CDB = {"id": "cdb-azul", "nome": "CDB Azul", "banco": "b-azul", "valor": 1000, "indexador": "parado", "tipo": "cdb", "data_valor": "2026-11-01", "titular": "meu"}
RESERVE = {"id": "res-verde", "nome": "Reserva Verde", "banco": "b-verde", "valor": 2000, "indexador": "parado", "tipo": "caixinha", "data_valor": "2026-11-01", "titular": "meu"}
CARLA = {"id": "poup-carla", "nome": "Poupança da Carla", "banco": "b-verde", "valor": 500, "indexador": "parado", "tipo": "poupanca",
         "data_valor": "2026-10-01", "titular": "terceiros", "terceiro": "Carla"}
BETO = {"id": "cdb-beto", "nome": "CDB do Beto", "banco": "b-azul", "valor": 700, "indexador": "parado", "tipo": "cdb",
        "data_valor": "2026-10-01", "titular": "terceiros", "terceiro": "Beto"}


def expense(description, value, **kw):
    """Um lançamento como a IA devolve."""
    it = {"tipo": "despesa", "descricao": description, "valor": value, "data": "2026-11-01", "categoria": "c-mercado",
          "parcela_atual": 0, "parcelas_total": 0, "cartao": False, "banco": "", "situacao": "feito", "confianca": "alta"}
    it.update(kw)
    return it


def received(description, value, **kw):
    return expense(description, value, **dict({"tipo": "receita", "categoria": "c-reembolso"}, **kw))


def inv(name, value, **kw):
    """Um investimento como a IA devolve."""
    it = {"nome": name, "banco": "", "tipo": "cdb", "valor": value, "aplicado": 0, "data_valor": "2026-11-02", "indexador": "cdi_pct",
          "taxa": 100, "vencimento": "", "liquidez": "vencimento", "existente": "", "confianca": "alta"}
    it.update(kw)
    return it


FAIR = expense("Feira do bairro", 45, data="2026-11-01", categoria="c-mercado")
PIX = received("Pix do Beto", 150, data="2026-11-02", categoria="c-reembolso")

# um recibo de pagamento inventado: bruto 5.000, INSS 11%, IR 6% e um plano de saúde de 250 (líquido 3.900)
PAYSLIP = {"data": "2026-11-05", "creditos": [{"descricao": "Salário base", "valor": 5000}],
            "debitos": [{"descricao": "INSS", "valor": 550, "tipo": "imposto"}, {"descricao": "Imposto de renda", "valor": 300, "tipo": "imposto"},
                        {"descricao": "Plano de saúde", "valor": 250, "tipo": "saude"}],
            "total_creditos": 5000, "total_debitos": 1100, "liquido": 3900}

_FAKES = r"""async () => {
  const T = window.GERENCIA_TESTE;
  if (!window.__apiOrig) window.__apiOrig = Object.assign({}, T.api);
  Object.assign(T.api, window.__apiOrig);
  (window.__camIv || []).forEach(clearInterval); window.__camIv = [];
  // responde no próximo giro ou, com segura, quando o teste chamar soltar()
  const responder = (q, fim) => new Promise((ok, erro) => {
    const ir = () => { try { ok(fim()); } catch (e) { erro(e); } };
    if (q.segura) q.soltar = ir; else setTimeout(ir, 0);
  });
  // erro: a próxima leitura falha com este texto; com codigo, como o servidor manda (ex.: senha_pdf, PDF com senha);
  // erros: uma lista de [texto, codigo], um para cada leitura, em ordem (depois deles, a resposta)
  const ia = window.__ia = { pedidos: [], resp: { lancamentos: [], investimentos: [] }, erro: '', codigo: '', erros: [], segura: false, soltar: null };
  T.api.aiRead = c => { ia.pedidos.push(JSON.parse(JSON.stringify(c))); return responder(ia, () => {
    const [msg, codigo] = ia.erros.length ? ia.erros.shift() : [ia.erro, ia.codigo];
    if (msg) throw Object.assign(new Error(msg), codigo ? { codigo } : {});
    return JSON.parse(JSON.stringify(ia.resp)); }); };
  const voz = window.__voz = { pedidos: [], texto: 'gastei 45 no mercado hoje', erro: '', segura: false, soltar: null };
  T.api.spokenText = pcm => { voz.pedidos.push(pcm.length); return responder(voz, () => { if (voz.erro) throw new Error(voz.erro); return { texto: voz.texto, nome: 'Home Assistant Cloud' }; }); };
  const fotos = window.__fotos = [];
  T.api.foto = async jpg => { fotos.push(jpg); return { arquivo: 'foto-' + fotos.length + '.jpg' }; };
  const grav = window.__grav = { seg: 3, n: 3 * 16000, iniciou: 0, parou: 0, cancelou: 0 };
  T.Recorder = class { constructor(f) { this.f = f; } async start() { grav.iniciou++; } seconds() { return grav.seg; }
    stop() { grav.parou++; return new Int16Array(grav.n); } cancel() { grav.cancelou++; } };
  const cam = window.__cam = { modo: 'ok', luz: false, luzes: [], pedidos: [], trilhas: [] };
  if (navigator.mediaDevices) navigator.mediaDevices.getUserMedia = async c => {
    cam.pedidos.push(JSON.parse(JSON.stringify(c)));
    const erro = n => Object.assign(new Error(n), { name: n });
    if (!c.video) throw erro('NotFoundError');
    if (cam.modo !== 'ok') throw erro(cam.modo);
    const cv = document.createElement('canvas'); cv.width = 64; cv.height = 48;
    const g = cv.getContext('2d'); g.fillStyle = '#2a6'; g.fillRect(0, 0, 64, 48);
    const s = cv.captureStream(25), tr = s.getVideoTracks()[0];
    window.__camIv.push(setInterval(() => { g.fillStyle = '#' + (0x100000 + Math.floor(Math.random() * 0xefffff)).toString(16); g.fillRect(0, 0, 8, 8); }, 40));
    if (cam.luz) { tr.getCapabilities = () => ({ torch: true }); tr.applyConstraints = async k => { cam.luzes.push(k.advanced[0].torch); }; }
    cam.trilhas.push(tr);
    return s;
  };
  T.S.voz = { pronta: true, nome: 'Home Assistant Cloud', selecionada: '', opcoes: [
    { id: 'stt.home_assistant_cloud', nome: 'Home Assistant Cloud', idioma: 'pt-BR', preferido: true },
    { id: 'stt.google_ai_stt', nome: 'Google AI STT', idioma: 'pt-BR', preferido: false }] };
  T.S.usoSel = null;
  return true;
}"""

# uma imagem (feita num canvas) ou um PDF, colados (Ctrl+V) ou soltos (arrastar) na janela de cima
_DROP = r"""async (a) => {
  let f;
  if (a.tipo === 'pdf') f = new File(['%PDF-1.4\n% fatura inventada\n%%EOF\n'], a.nome, { type: 'application/pdf' });
  else {
    const cv = document.createElement('canvas'); cv.width = 40; cv.height = 30;
    const g = cv.getContext('2d'); g.fillStyle = '#c33'; g.fillRect(0, 0, 40, 30);
    f = new File([await new Promise(r => cv.toBlob(r, 'image/png'))], a.nome, { type: 'image/png' });
  }
  const dt = new DataTransfer(); dt.items.add(f);
  if (a.como === 'colar') (document.activeElement || document.body).dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true }));
  else {
    const alvo = document.querySelector('#sheets .page-sheet');
    alvo.dispatchEvent(new DragEvent('dragover', { dataTransfer: dt, bubbles: true, cancelable: true }));
    alvo.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true }));
  }
  return true;
}"""


def _cleaned(t):
    return " ".join(str(t or "").replace("\xa0", " ").split())


# Um Chromium só para o arquivo todo (cada classe abre a sua página, num contexto novo): bem mais rápido que um por classe.
_NAV = {}


def setUpModule():
    if sync_playwright:
        _NAV["pw"] = start_playwright()
        _NAV["b"] = _NAV["pw"].chromium.launch()


def tearDownModule():
    if _NAV:
        _NAV.pop("b").close()
        _NAV.pop("pw").stop()


class AIScreen(Screen):
    """Base desta área: a página como na Tela (tests/screen_base.py), os falsos da IA, da fala, do microfone e da câmera, e ajudantes.
    INICIO: um script a mais que roda antes do app (por exemplo, para fingir que não há https)."""
    START = ""

    @classmethod
    def setUpClass(cls):
        cls.pw, cls.b = _NAV["pw"], _NAV["b"]
        # "reduzir movimento" do aparelho: as janelas abrem sem animação (o app respeita) e os toques não esperam o fim dela
        cls.ctx = cls.b.new_context(timezone_id="America/Sao_Paulo", locale="pt-BR", viewport={"width": cls.WIDTH, "height": cls.HEIGHT}, reduced_motion="reduce")
        cls.pg = cls.ctx.new_page()
        cls.pg.set_default_timeout(5000)
        cls.errors = []
        cls.pg.on("pageerror", lambda e: cls.errors.append(str(e)))
        cls.pg.clock.set_fixed_time("2026-11-02T10:00:00-03:00")
        cls.pg.add_init_script("window.GERENCIA_DEMO = true; window.GERENCIA_TESTE = true;" + cls.START)
        cls.pg.goto(INDEX)
        cls.pg.wait_for_function("window.GERENCIA_TESTE && window.GERENCIA_TESTE.S && window.GERENCIA_TESTE.S.d")
        cls.pg.evaluate("window.__UI0 = JSON.stringify(window.GERENCIA_TESTE.S.ui)")

    @classmethod
    def tearDownClass(cls):
        cls.ctx.close()

    def setUp(self):
        self.pg.evaluate(_FAKES)

    def open_(self, d=None, ui=None, assets=None):
        super().open_(d, ui, assets)
        # a janela do teste anterior some na hora (o app tira o fundo escuro dela 240 ms depois, e ele seguraria o primeiro toque)
        self.js("(T.TOP_SHEET || (document.getElementById('sheets').innerHTML = ''), true)")

    # ---- os falsos
    def answer(self, entry=(), invs=()):
        """O que a IA vai responder na próxima leitura."""
        self.js("(window.__ia.resp = a, true)", {"lancamentos": list(entry), "investimentos": list(invs), "entidade": "simulada"})

    def hold_ai(self):
        self.js("(window.__ia.segura = true)")

    def release_ai(self):
        self.js("(window.__ia.segura = false, window.__ia.soltar(), true)")
        self.wait_ai()

    def requests(self):
        """O que a tela mandou para a IA, em ordem."""
        return self.js("window.__ia.pedidos")

    def wait_ai(self):
        """Espera a IA (ou a fala para texto) responder e a tela se redesenhar."""
        self.pg.wait_for_function("() => { const s = window.GERENCIA_TESTE.AIS; return !s || !['lendo', 'transcrevendo'].includes(s.etapa); }")
        self.wait()

    # ---- caminhos da tela
    def read_with_ai(self):
        """Início › Adicionar › Ler com IA."""
        self.click('#nav [data-a="novo"]')
        self.click('#sheets .op[data-a="ia"]')

    def new_expense(self):
        """Caixa › Adicionar: a Nova despesa, com os quadrinhos da IA no alto."""
        self.go_to("caixa")
        self.click('#nav [data-a="novo"]')

    def new_investment(self):
        self.go_to("investimentos")
        self.click('#nav [data-a="novo"]')

    def paste_and_read(self, text):
        self.fill_in("#ia-txt", text)
        self.click('#sheets [data-a="ia-ler"]')
        self.wait_ai()

    def read(self, entry=(), invs=(), text="mensagem do WhatsApp"):
        """Ler com IA uma mensagem colada, com esta resposta da IA, até a conferência."""
        self.answer(entry, invs)
        self.read_with_ai()
        self.paste_and_read(text)

    def save_ai(self):
        """O botão da conferência (Lançar, Salvar, Atualizar): espera gravar e fechar."""
        self.click('#sheets [data-a="ia-salvar"]')
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.AIS")
        self.wait()

    def gallery(self, sel):
        """Toca num botão que abre a galeria do aparelho; devolve a escolha de arquivo aberta."""
        with self.pg.expect_file_chooser() as fc:
            self.pg.locator(sel).first.click()
        return fc.value

    def choose(self, sel, file):
        self.gallery(sel).set_files(file)

    def drop_file(self, how, kind, name):
        """Cola (como='colar') ou solta (como='soltar') uma imagem ('png') ou um PDF ('pdf') na janela."""
        self.pg.evaluate(_DROP, {"como": how, "tipo": kind, "nome": name})

    def live_camera(self):
        self.pg.wait_for_function("() => { const v = document.querySelector('#camera video'); const C = window.GERENCIA_TESTE.CAM;"
                                  " return v && v.videoWidth > 0 && C && C.status === 'ao-vivo'; }")
        self.wait()

    def take_photo(self, n):
        for _ in range(n):
            self.click('#camera [data-a="cam-foto"]')

    def wait_writing(self):
        self.pg.wait_for_function("() => { const s = window.GERENCIA_TESTE.AIS; return s && s.etapa === 'voz' && s.rec === 'on'; }")
        self.wait()

    # ---- leitura da tela
    def disabled(self, sel):
        return self.js("document.querySelector(a).disabled", sel)

    def little_boards(self):
        return [_cleaned(t) for t in self.texts("#sheets .imp-tile")]

    def names(self):
        return [_cleaned(t) for t in self.texts("#sheets .ai-item-t b")]

    def details(self):
        return [_cleaned(t) for t in self.texts("#sheets .ai-item-t span")]

    def save_button(self):
        return _cleaned(self.text('#sheets [data-a="ia-salvar"]'))

    def entries(self, *fields):
        return [tuple(l.get(c) for c in fields) for l in self.data()["lancamentos"]]


# ---------------------------------------------------------------------------------------------------------------
class TestReadWithAIDialog(AIScreen):
    """Ler com IA (Início › Adicionar): as opções, o que vai para a IA e o que aparece enquanto ela lê."""

    def test_abre_com_arquivo_camera_falar_e_campo_de_texto(self):
        self.open_(base(bancos=BANKS))
        self.read_with_ai()
        self.assertEqual(self.sheet(), "Ler com IA")
        self.assertEqual([_cleaned(b) for b in self.texts("#sheets .ai-file .btn")], ["Fatura, print, foto ou PDF", "Digitalizar com IA", "Falar"])
        self.assertEqual(self.account("#sheets #ia-txt"), 1, "campo para colar o texto")
        self.assertEqual(self.account("#sheets .form-field:has(> #ia-txt) .help-text"), 0, "sem o texto de ajuda embaixo do campo")
        self.assertNotIn("Dá para colar um print aqui", self.text("#sheets"))
        self.assertTrue(self.disabled('#sheets [data-a="ia-ler"]'), "sem texto nem arquivo, Ler com IA fica desligado")

    def test_mensagem_colada_vai_para_a_ia_sem_anexo(self):
        self.open_(base(bancos=BANKS))
        self.read([FAIR], text="gastei 45 na feira")
        self.assertEqual(self.requests(), [{"modo": "auto", "dica": "caixa", "texto": "gastei 45 na feira"}],
                         "a IA separa sozinha (modo auto), só com o texto")

    def test_enquanto_le_mostra_lendo_sem_botoes(self):
        self.open_(base(bancos=BANKS))
        self.answer([FAIR])
        self.hold_ai()
        self.read_with_ai()
        self.fill_in("#ia-txt", "gastei 45 na feira")
        self.click('#sheets [data-a="ia-ler"]')
        self.assertEqual(self.sheet(), "Lendo com IA")
        self.assertIn("Lendo o texto com a IA do Home Assistant…", self.sheet_text())
        self.assertEqual(self.account("#sheets .dialog-footer"), 0, "sem botões enquanto a IA lê")
        self.release_ai()
        self.assertEqual(self.sheet(), "Conferir lançamentos", "quando a IA responde, vem a conferência")

    def test_imagem_escolhida_vai_como_anexo_jpeg(self):
        self.open_(base(bancos=BANKS))
        self.answer([FAIR])
        self.read_with_ai()
        self.choose('#sheets [data-a="ia-arq"]', JPG)
        self.pg.wait_for_selector("#sheets .ai-prev")
        self.assertEqual((self.text("#sheets .ai-prev b"), self.text("#sheets .ai-prev small")), ("print.jpg", "Imagem"))
        self.click('#sheets [data-a="ia-ler"]')
        self.wait_ai()
        p = self.requests()[0]
        self.assertEqual((p["modo"], p["dica"], p["texto"]), ("auto", "caixa", ""))
        self.assertTrue(p["anexo"]["b64"].startswith("data:image/jpeg;base64,"), "a imagem vai em JPEG")
        self.assertNotIn("anexos", p, "uma imagem só: um anexo")

    def test_pdf_escolhido_vai_como_pdf(self):
        self.open_(base(bancos=BANKS))
        self.answer([FAIR])
        self.hold_ai()
        self.read_with_ai()
        self.choose('#sheets [data-a="ia-arq"]', PDF)
        self.pg.wait_for_selector("#sheets .ai-prev")
        self.assertEqual(self.text("#sheets .ai-prev small"), "PDF")
        self.click('#sheets [data-a="ia-ler"]')
        self.assertIn("Lendo o PDF", self.sheet_text())
        self.release_ai()
        self.assertTrue(self.requests()[0]["anexo"]["b64"].startswith("data:application/pdf;base64,"), "o PDF vai como PDF, sem virar imagem")

    def test_erro_da_ia_aparece_e_a_mensagem_continua_la(self):
        self.open_(base(bancos=BANKS))
        self.js("(window.__ia.erro = 'A IA do Home Assistant não respondeu.', true)")
        self.read_with_ai()
        self.paste_and_read("gastei 45 na feira")
        self.assertEqual(self.sheet(), "Ler com IA", "volta para a entrada")
        self.assertEqual(self.text("#sheets .msg-error"), "Não consegui ler. A IA do Home Assistant não respondeu.")
        self.assertEqual(self.pg.input_value("#ia-txt"), "gastei 45 na feira", "o texto não se perde")

    def test_ia_que_nao_acha_nada_explica(self):
        self.open_(base(bancos=BANKS))
        self.read([], [], text="bom dia")
        self.assertEqual(self.sheet(), "Ler com IA")
        self.assertEqual(self.text("#sheets .msg-error"), "A IA não encontrou gasto, recebimento, conta nem investimento. Tente outra imagem ou cole o texto.")

    def test_ia_que_nao_esta_pronta_avisa_onde_ver(self):
        """O aviso leva aonde a IA do Home Assistant fica hoje (até a 1.26 dizia "Mais > IA do Home Assistant", que não existe mais)."""
        self.open_(base(bancos=BANKS))
        self.js("(T.S.ia = { pronta: false, motivo: 'Nenhuma IA configurada no Home Assistant.', entidades: [] }, true)")
        self.read_with_ai()
        self.assertEqual(_cleaned(self.text("#sheets .notice-fixed")), "Nenhuma IA configurada no Home Assistant. Veja em Mais › Configurações › Integrações.")
        self.click('#sheets .dialog-header [data-a="fechar"]')
        self.go_to_more("config", "integracoes")
        self.assertEqual(self.account("#ia .line-sw"), 1, "e lá está a IA do Home Assistant")


# ---------------------------------------------------------------------------------------------------------------
class TestPdfPassword(AIScreen):
    """PDF com senha: quando nenhuma senha cadastrada abre, o servidor responde codigo senha_pdf e a janela pede a
    senha (com o cursor nela) e oferece guardar para as próximas faturas."""

    def pdf_with_password(self, *errors):
        """Escolhe um PDF no Ler com IA e lê; o servidor (falso) responde estes erros, um por leitura, e depois lê."""
        self.open_(base(bancos=BANKS))
        self.answer([FAIR])
        self.js("(window.__ia.erros = a, true)", [list(e) for e in errors])
        self.read_with_ai()
        self.choose('#sheets [data-a="ia-arq"]', PDF)
        self.pg.wait_for_selector("#sheets .ai-prev")
        self.click('#sheets [data-a="ia-ler"]')
        self.wait_ai()

    def test_pede_a_senha_com_o_cursor_nela(self):
        self.pdf_with_password(("Este PDF tem senha.", "senha_pdf"))
        self.assertEqual(self.sheet(), "Ler com IA", "continua na entrada, com o PDF escolhido")
        self.assertEqual(self.text("#sheets .ai-prev b"), "recibo-teste.pdf")
        self.assertEqual(self.text("#sheets .msg-error"), "Este PDF tem senha.", "o aviso do servidor, sem o Não consegui ler")
        self.pg.wait_for_function("document.activeElement && document.activeElement.id === 'ai-password'")
        self.assertEqual(self.text('#sheets label[for="ai-password"]'), "Senha do PDF")
        self.assertIn("Guardar para as próximas faturas", self.sheet_text())
        self.assertEqual(self.js("document.querySelector('#sheets [data-a=\"ias-guardar\"]').classList.contains('on')"), True, "guardar vem ligado")

    def test_a_senha_digitada_vai_junto_com_o_nome_do_arquivo(self):
        self.pdf_with_password(("Este PDF tem senha.", "senha_pdf"))
        self.fill_in("#ai-password", " 12345 ")
        self.click('#sheets [data-a="ia-ler"]')
        self.wait_ai()
        p = self.requests()
        self.assertNotIn("senha", p[0], "a primeira leitura vai sem senha (o servidor tenta as cadastradas)")
        self.assertEqual((p[1]["senha"], p[1]["guardar_senha"], p[1]["nome_arquivo"]), ("12345", True, "recibo-teste.pdf"))
        self.assertTrue(p[1]["anexo"]["b64"].startswith("data:application/pdf;base64,"), "o mesmo PDF de novo")
        self.assertEqual(self.sheet(), "Conferir lançamentos", "com a senha certa, lê")
        self.assertTrue(self.js("T.S.senhas === undefined"), "a lista das senhas é pedida de novo (a nova entrou)")

    def test_sem_guardar_a_senha_vai_so_desta_vez(self):
        self.pdf_with_password(("Este PDF tem senha.", "senha_pdf"))
        self.click('#sheets [data-a="ias-guardar"]')
        self.assertFalse(self.js("document.querySelector('#sheets [data-a=\"ias-guardar\"]').classList.contains('on')"))
        self.fill_in("#ai-password", "12345")
        self.click('#sheets [data-a="ia-ler"]')
        self.wait_ai()
        self.assertEqual(self.requests()[1]["guardar_senha"], False)

    def test_senha_errada_avisa_e_o_aviso_sai_ao_digitar(self):
        self.pdf_with_password(("Este PDF tem senha.", "senha_pdf"), ("Senha errada para este PDF.", "senha_pdf"))
        self.fill_in("#ai-password", "000")
        self.click('#sheets [data-a="ia-ler"]')
        self.wait_ai()
        self.assertEqual(self.text("#sheets .msg-error"), "Senha errada para este PDF.")
        self.assertEqual(self.pg.input_value("#ai-password"), "000", "a senha digitada continua lá para corrigir")
        self.type_in("#ai-password", "1")
        self.assertEqual(self.account("#sheets .msg-error"), 0, "ao digitar, o aviso sai")
        self.assertEqual(self.js("document.activeElement.id"), "ai-password", "sem perder o cursor")

    def test_sem_senha_digitada_le_de_novo_sem_senha(self):
        self.pdf_with_password(("Este PDF tem senha.", "senha_pdf"))
        self.click('#sheets [data-a="ia-ler"]')
        self.wait_ai()
        self.assertNotIn("senha", self.requests()[1], "campo vazio: nada de senha")

    def test_trocar_o_pdf_esquece_a_senha(self):
        self.pdf_with_password(("Este PDF tem senha.", "senha_pdf"))
        self.fill_in("#ai-password", "12345")
        self.click('#sheets [data-a="ia-arq-rm"]')
        self.assertEqual((self.account("#ai-password"), self.account("#sheets .msg-error")), (0, 0), "sem o PDF, some o campo e o aviso")
        self.choose('#sheets [data-a="ia-arq"]', PDF)
        self.pg.wait_for_selector("#sheets .ai-prev")
        self.assertEqual(self.account("#ai-password"), 0, "o PDF novo começa sem pedir a senha")

    def test_outro_erro_continua_como_antes(self):
        self.pdf_with_password(("A IA do Home Assistant não respondeu.", ""))
        self.assertEqual(self.text("#sheets .msg-error"), "Não consegui ler. A IA do Home Assistant não respondeu.")
        self.assertEqual(self.account("#ai-password"), 0, "só o erro de senha pede a senha")

    def test_na_fatura_da_nova_despesa_tambem_pede(self):
        self.open_(base(bancos=BANKS))
        self.answer([FAIR])
        self.js("(window.__ia.erros = [['Nenhuma das senhas cadastradas abre este PDF.', 'senha_pdf']], true)")
        self.new_expense()
        self.choose('#sheets [data-a="ia-de"][data-ini="arquivo"]', PDF)
        self.pg.wait_for_selector("#sheets .ai-prev")
        self.click('#sheets [data-a="ia-ler"]')
        self.wait_ai()
        self.assertEqual(self.sheet(), "Escolher fotos ou PDF")
        self.assertEqual(self.text("#sheets .msg-error"), "Nenhuma das senhas cadastradas abre este PDF.")
        self.fill_in("#ai-password", "12345")
        self.click('#sheets [data-a="ia-ler"]')
        self.wait_ai()
        self.assertEqual(self.requests()[1]["senha"], "12345")
        self.assertEqual(self.sheet(), "Conferir lançamentos")


# ---------------------------------------------------------------------------------------------------------------
class TestSmallBoards(AIScreen):
    """Os quadrinhos do alto da Nova despesa e do Novo investimento: cada um abre só aquilo."""

    def test_nova_despesa_tem_os_quatro_quadrinhos(self):
        self.open_(base(bancos=BANKS))
        self.new_expense()
        self.assertEqual(self.sheet(), "Nova despesa")
        self.assertEqual(self.little_boards(), ["Colar mensagem", "Escolher fotos ou PDF", "Digitalizar com IA", "Falar"],
                         "com https e fala para texto, nenhum aviso nos quadrinhos")

    def test_novo_investimento_tem_imagem_ou_print_e_atualizar_saldos(self):
        self.open_(base(bancos=BANKS, investimentos=[CDB]))
        self.new_investment()
        self.assertEqual(self.sheet(), "Novo investimento")
        self.assertEqual(self.little_boards(), ["Colar mensagem", "Escolher fotos", "Digitalizar com IA", "Falar"])
        self.assertEqual(_cleaned(self.text("#sheets .imp-balances")), "Atualizar vários investimentos")

    def test_colar_mensagem_abre_so_o_campo_da_mensagem(self):
        self.open_(base(bancos=BANKS))
        self.new_expense()
        self.click('#sheets [data-a="ia-de"][data-ini="texto"]')
        self.assertEqual(self.sheet(), "Colar mensagem")
        self.assertEqual(self.account('#sheets [data-a="ia-arq"], #sheets [data-a="ia-cam"], #sheets [data-a="ia-falar"]'), 0, "sem imagem, câmera nem Falar")
        self.pg.wait_for_function("() => document.activeElement && document.activeElement.id === 'ia-txt'")  # o teclado já abre no campo

    def test_do_novo_investimento_so_vem_investimentos_e_nada_vai_para_o_caixa(self):
        self.open_(base(bancos=BANKS, investimentos=[CDB]))
        self.answer([expense("Taxa de custódia", 12)], [inv("LCI Verde", 2000, banco="Banco Verde", tipo="lci", taxa=95)])
        self.new_investment()
        self.click('#sheets [data-a="ia-de"][data-ini="texto"]')
        self.paste_and_read("2.000 na LCI do Banco Verde")
        p = self.requests()[0]
        self.assertEqual((p["dica"], p.get("so_invest")), ("invest", True), "a IA só procura investimentos")
        self.assertEqual(self.sheet(), "Conferir investimentos")
        self.assertEqual(self.account('#sheets [data-a="ia-marca"]'), 0, "nenhum lançamento para conferir")
        self.save_ai()
        d = self.data()
        self.assertEqual(d["lancamentos"], [], "nada vai para o caixa")
        self.assertEqual([i["nome"] for i in d["investimentos"]], ["CDB Azul", "LCI Verde"])

    def test_fatura_print_ou_foto_abre_a_galeria_sem_trocar_a_janela(self):
        self.open_(base(bancos=BANKS))
        self.new_expense()
        choice = self.gallery('#sheets [data-a="ia-de"][data-ini="arquivo"]')
        self.assertEqual((self.sheet(), self.levels_list()), ("Nova despesa", 1), "com a galeria aberta, a Nova despesa continua")
        choice.set_files(JPG)
        self.pg.wait_for_selector("#sheets .ai-prev")
        self.assertEqual((self.sheet(), self.levels_list()), ("Escolher fotos ou PDF", 2), "escolheu: a leitura abre por cima da Nova despesa")

    def test_colar_imagem_na_nova_despesa_abre_a_leitura_com_ela(self):
        self.open_(base(bancos=BANKS))
        self.new_expense()
        self.drop_file("colar", "png", "colada.png")
        self.pg.wait_for_selector("#sheets .ai-prev")
        self.assertEqual((self.sheet(), self.levels_list()), ("Escolher fotos ou PDF", 2))
        self.assertEqual(self.text("#sheets .ai-prev b"), "colada.png")

    def test_soltar_pdf_no_novo_investimento_abre_imagem_ou_print(self):
        """No computador: arrastar o PDF para a janela."""
        self.open_(base(bancos=BANKS, investimentos=[CDB]))
        self.new_investment()
        self.drop_file("soltar", "pdf", "extrato.pdf")
        self.pg.wait_for_selector("#sheets .ai-prev")
        self.assertEqual((self.sheet(), self.levels_list()), ("Escolher fotos", 2))
        self.assertEqual((self.text("#sheets .ai-prev b"), self.text("#sheets .ai-prev small")), ("extrato.pdf", "PDF"))


# ---------------------------------------------------------------------------------------------------------------
class TestBackToNewExpense(AIScreen):
    """Escolher fotos ou PDF e Falar, abertos da Nova despesa (ou do Novo investimento), voltam para ela. O X, o Cancelar,
    o que foi digitado e o salvar que fecha tudo, a partir do Colar mensagem, estão em test_screen_more.py (TestNavigation)."""

    def open_statement(self):
        self.new_expense()
        self.choose('#sheets [data-a="ia-de"][data-ini="arquivo"]', JPG)
        self.pg.wait_for_selector("#sheets .ai-prev")
        self.assertEqual(self.sheet(), "Escolher fotos ou PDF")

    def test_voltar_do_celular_na_fatura_volta_para_a_nova_despesa(self):
        self.open_(base(bancos=BANKS))
        self.open_statement()
        self.go_back()
        self.assertEqual((self.sheet(), self.levels_list()), ("Nova despesa", 1))

    def test_x_no_falar_volta_para_o_novo_investimento_e_para_de_gravar(self):
        self.open_(base(bancos=BANKS))
        self.new_investment()
        self.click('#sheets [data-a="ia-de"][data-ini="voz"]')
        self.wait_writing()
        self.assertEqual(self.sheet(), "Falar")
        self.click('#sheets .dialog-header [data-a="fechar"]')
        self.assertEqual((self.sheet(), self.levels_list()), ("Novo investimento", 1))
        self.assertEqual(self.js("window.__grav.cancelou"), 1, "o microfone para de gravar")


# ---------------------------------------------------------------------------------------------------------------
class TestCamera(AIScreen):
    """Digitalizar com IA: a câmera aqui dentro, até 4 páginas, e o Pronto já lê."""

    def open_camera(self):
        self.new_expense()
        self.click('#sheets [data-a="ia-de"][data-ini="camera"]')

    def test_abre_a_camera_de_tras_ao_vivo(self):
        self.open_(base(bancos=BANKS))
        self.open_camera()
        self.live_camera()
        self.assertEqual(self.text("#camera .cam-heading"), "Digitalizar com IA")
        self.assertEqual(self.text("#camera .cam-tip"), "Enquadre a fatura, a nota ou a lista e toque no botão")
        self.assertTrue(self.disabled('#camera [data-a="cam-pronto"]'), "sem foto, Pronto fica desligado")
        request = self.js("window.__cam.pedidos[0]")
        self.assertEqual((request["audio"], request["video"]["facingMode"]), (False, {"ideal": "environment"}), "a câmera de trás, sem som")

    def test_cada_foto_conta_uma_pagina(self):
        self.open_(base(bancos=BANKS))
        self.open_camera()
        self.live_camera()
        self.take_photo(2)
        self.assertEqual(self.text("#camera .cam-tip"), "2 páginas. Fotografe outra ou toque em Pronto.")
        self.assertEqual(self.text("#camera .cam-ready"), "Pronto (2)")
        self.assertEqual(self.account("#camera .cam-photos img"), 2)

    def test_quantas_paginas_forem(self):
        self.open_(base(bancos=BANKS))
        self.open_camera()
        self.live_camera()
        self.take_photo(9)
        self.assertFalse(self.disabled('#camera [data-a="cam-foto"]'), "dá para continuar")
        self.assertEqual(self.text("#camera .cam-tip"), "9 páginas. Fotografe outra ou toque em Pronto.")
        self.assertEqual((self.account("#camera .cam-photos img"), self.text("#camera .cam-photos span")), (3, "+6"), "as 3 últimas e quantas mais")

    def test_pronto_manda_as_paginas_numa_leitura_so(self):
        self.open_(base(bancos=BANKS))
        self.answer([FAIR])
        self.open_camera()
        self.live_camera()
        self.take_photo(3)
        self.click('#camera [data-a="cam-pronto"]')
        self.wait_ai()
        ps = self.requests()
        self.assertEqual(len(ps), 1, "uma leitura só")
        self.assertEqual(len(ps[0]["anexos"]), 3, "as 3 páginas juntas")
        self.assertTrue(all(a["b64"].startswith("data:image/jpeg;base64,") for a in ps[0]["anexos"]))
        self.assertNotIn("anexo", ps[0])

    def test_pronto_fecha_a_camera_e_mostra_a_conferencia_sobre_a_nova_despesa(self):
        self.open_(base(bancos=BANKS))
        self.answer([FAIR])
        self.open_camera()
        self.live_camera()
        self.take_photo(1)
        self.click('#camera [data-a="cam-pronto"]')
        self.wait_ai()
        self.assertEqual(self.account("#camera"), 0)
        self.assertEqual(self.js("window.__cam.trilhas[0].readyState"), "ended", "a câmera desliga")
        self.assertEqual((self.sheet(), self.levels_list()), ("Conferir lançamentos", 2), "a IA já leu; a Nova despesa fica embaixo")

    def test_voltar_do_celular_fecha_a_camera_e_desliga(self):
        self.open_(base(bancos=BANKS))
        self.open_camera()
        self.live_camera()
        self.go_back()
        self.assertEqual(self.account("#camera"), 0)
        self.assertEqual(self.js("window.__cam.trilhas[0].readyState"), "ended", "a câmera desliga")
        self.assertEqual((self.sheet(), self.levels_list()), ("Nova despesa", 1))

    def test_x_da_camera_fecha_e_volta_para_a_nova_despesa(self):
        self.open_(base(bancos=BANKS))
        self.open_camera()
        self.live_camera()
        self.click('#camera [data-a="cam-fechar"]')
        self.assertEqual(self.account("#camera"), 0)
        self.assertEqual(self.js("window.__cam.trilhas[0].readyState"), "ended")
        self.assertEqual((self.sheet(), self.levels_list()), ("Nova despesa", 1))

    def test_camera_fechada_enquanto_abria_e_aberta_de_novo_desliga_as_duas(self):
        self.open_(base(bancos=BANKS))
        self.js("""(() => { const md = navigator.mediaDevices, real = window.__abreReal = md.getUserMedia; window.__abre = [];
          md.getUserMedia = c => new Promise(ok => window.__abre.push(() => ok(real(c)))); return true; })()""")
        self.addCleanup(lambda: self.js("(navigator.mediaDevices.getUserMedia = window.__abreReal, true)"))
        self.open_camera()
        self.click('#camera [data-a="cam-fechar"]')
        self.click('#sheets [data-a="ia-de"][data-ini="camera"]')
        self.js("(window.__abre.forEach(f => f()), true)")
        self.live_camera()
        self.pg.wait_for_function("window.__cam.trilhas.length === 2")
        self.assertEqual(self.js("window.__cam.trilhas.map(t => t.readyState)"), ["ended", "live"], "a que abriu tarde é solta")
        self.click('#camera [data-a="cam-fechar"]')
        self.assertEqual(self.js("window.__cam.trilhas.map(t => t.readyState)"), ["ended", "ended"], "e ao fechar nenhuma fica ligada")

    def test_voltar_depois_de_ler_volta_para_a_nova_despesa(self):
        self.open_(base(bancos=BANKS))
        self.answer([FAIR])
        self.open_camera()
        self.live_camera()
        self.take_photo(1)
        self.click('#camera [data-a="cam-pronto"]')
        self.wait_ai()
        self.go_back()
        self.assertEqual((self.sheet(), self.levels_list()), ("Nova despesa", 1), "a conferência ficou no lugar da câmera: um Voltar só")

    def test_camera_do_ler_com_ia_volta_para_ele(self):
        self.open_(base(bancos=BANKS))
        self.read_with_ai()
        self.click('#sheets [data-a="ia-cam"]')
        self.live_camera()
        self.go_back()
        self.assertEqual(self.account("#camera"), 0)
        self.assertEqual((self.sheet(), self.levels_list()), ("Ler com IA", 1))

    def test_sem_permissao_explica_e_oferece_escolher_foto(self):
        self.open_(base(bancos=BANKS))
        self.js("(window.__cam.modo = 'NotAllowedError', true)")
        self.open_camera()
        self.pg.wait_for_selector("#camera .cam-msg")
        self.assertEqual(self.text("#camera .cam-msg p"), "Sem permissão para usar a câmera. Libere a câmera para o app do Home Assistant "
                                                           "nas configurações do celular, ou escolha uma foto.")
        self.assertEqual(_cleaned(self.text('#camera [data-a="cam-galeria"]')), "Tirar ou escolher foto")
        self.assertEqual(self.account('#camera [data-a="cam-foto"]'), 0, "sem o botão de fotografar")

    def test_sem_permissao_no_site_libera_no_navegador(self):
        self.open_(base(bancos=BANKS))
        self.js("(window.__cam.modo = 'NotAllowedError', window.parent = { correriaSite: { base: 'site', apps: [], pessoa: 'Ana', conta: '#' } }, true)")
        self.addCleanup(lambda: self.js("(window.parent = window, true)"))
        self.open_camera()
        self.pg.wait_for_selector("#camera .cam-msg")
        self.assertEqual(self.text("#camera .cam-msg p"), "Sem permissão para usar a câmera. Libere a câmera para este site nas permissões do navegador, ou escolha uma foto.")

    def test_tirar_ou_escolher_foto_usa_a_camera_do_celular_e_le(self):
        self.open_(base(bancos=BANKS))
        self.answer([FAIR])
        self.js("(window.__cam.modo = 'NotFoundError', true)")
        self.open_camera()
        self.pg.wait_for_selector("#camera .cam-msg")
        self.assertEqual(self.text("#camera .cam-msg p"), "Não consegui abrir a câmera. Você pode escolher uma foto.")
        choice = self.gallery('#camera [data-a="cam-galeria"]')
        self.assertEqual((choice.element.get_attribute("capture"), choice.element.get_attribute("accept")), ("environment", "image/*"),
                         "abre a câmera do celular (ou a galeria)")
        choice.set_files(JPG)
        self.pg.wait_for_function("() => { const s = window.GERENCIA_TESTE.AIS; return s && s.etapa === 'revisao'; }")
        self.wait()
        self.assertEqual(self.account("#camera"), 0)
        self.assertEqual((self.sheet(), self.levels_list()), ("Conferir lançamentos", 2))
        self.assertTrue(self.requests()[0]["anexo"]["b64"].startswith("data:image/jpeg;base64,"))

    def test_lanterna_liga_e_desliga_quando_o_celular_tem(self):
        self.open_(base(bancos=BANKS))
        self.js("(window.__cam.luz = true)")
        self.open_camera()
        self.live_camera()
        self.click('#camera [data-a="cam-luz"]')
        self.assertEqual(self.pg.get_attribute('#camera [data-a="cam-luz"]', "aria-pressed"), "true")
        self.click('#camera [data-a="cam-luz"]')
        self.assertEqual(self.pg.get_attribute('#camera [data-a="cam-luz"]', "aria-pressed"), "false")
        self.assertEqual(self.js("window.__cam.luzes"), [True, False], "liga e desliga a lanterna do celular")


class TestCameraWithoutHttps(AIScreen):
    """Sem https (http no navegador), não há câmera aqui: o app explica e oferece tirar ou escolher a foto pelo celular."""
    START = ("Object.defineProperty(window, 'isSecureContext', { value: false, configurable: true });"
              "Object.defineProperty(navigator, 'mediaDevices', { value: undefined, configurable: true });")

    def test_quadrinho_da_camera_avisa_que_precisa_de_https(self):
        self.open_(base(bancos=BANKS))
        self.new_expense()
        self.assertEqual(self.little_boards()[2], "Digitalizar com IA Precisa de endereço seguro")

    def test_camera_explica_e_oferece_tirar_a_foto_pelo_celular(self):
        self.open_(base(bancos=BANKS))
        self.answer([FAIR])
        self.new_expense()
        self.click('#sheets [data-a="ia-de"][data-ini="camera"]')
        self.assertEqual(self.text("#camera .cam-msg p"), "A câmera não abre aqui. Escolha uma foto.")
        choice = self.gallery('#camera [data-a="cam-galeria"]')
        self.assertEqual(choice.element.get_attribute("capture"), "environment")
        choice.set_files(JPG)
        self.pg.wait_for_function("() => { const s = window.GERENCIA_TESTE.AIS; return s && s.etapa === 'revisao'; }")
        self.wait()
        self.assertEqual(self.sheet(), "Conferir lançamentos", "a foto escolhida já vai para a IA")


# ---------------------------------------------------------------------------------------------------------------
class TestCheckEntries(AIScreen):
    """A conferência do que a IA leu para o caixa: marcar, categoria, conta, cartão, situação, parcelas e salvar."""

    def test_mostra_cada_lancamento_com_o_valor_e_o_total_no_botao(self):
        self.open_(base(bancos=BANKS))
        self.read([FAIR, PIX])
        self.assertEqual(self.sheet(), "Conferir lançamentos")
        self.assertEqual(_cleaned(self.text("#sheets .dialog-body > p")), "Achei 2 lançamentos. Desmarque o que não quiser.")
        self.assertEqual(self.names(), ["Feira do bairro", "Pix do Beto"])
        self.assertEqual(self.details(), ["01/11", "02/11"])
        self.assertEqual([_cleaned(t) for t in self.texts("#sheets .ai-item > b")], ["− R$ 45,00", "+ R$ 150,00"])
        self.assertEqual(self.save_button(), "Adicionar 2 · R$ 105", "150 que entram menos 45 que saem")

    def test_salvar_lanca_so_o_que_esta_marcado_e_vai_para_o_caixa(self):
        self.open_(base(bancos=BANKS))
        self.read([FAIR, PIX])
        self.click('#sheets [data-a="ia-marca"]', 1)
        self.assertEqual(self.save_button(), "Adicionar 1 · −R$ 45")
        self.save_ai()
        l = self.data()["lancamentos"]
        self.assertEqual(len(l), 1, "o desmarcado não entra")
        self.assertEqual({k: l[0][k] for k in ("tipo", "descricao", "valor", "data", "categoria", "conta", "cartao", "pago")},
                         {"tipo": "despesa", "descricao": "Feira do bairro", "valor": 45, "data": "2026-11-01", "categoria": "c-mercado",
                          "conta": "k-ana", "cartao": False, "pago": True})
        self.assertEqual(self.notice(), "1 lançamento pela IA")
        self.assertEqual((self.sheet(), self.js("T.S.ui.tab")), (None, "caixa"), "fecha e mostra o caixa")

    def test_adicionar_e_abrir_outro(self):
        """Na conferência do que a IA leu, o Adicionar e abrir outro grava e volta para a leitura, limpa, sem fechar; o Voltar fica só com a seta.
        Nos saldos, não aparece."""
        self.open_(base(bancos=BANKS))
        self.read([FAIR, PIX])
        foot = self.js("""[...document.querySelectorAll('#sheets .dialog-footer .btn')].map(b => [b.dataset.a, b.textContent.trim(), !!b.querySelector('svg'),
            Math.round(b.getBoundingClientRect().width)])""")
        self.assertEqual([p[:3] for p in foot], [["ia-voltar", "", True], ["ia-outro", "Adicionar e abrir outro", True], ["ia-salvar", "Adicionar 2 · R$ 105", True]])
        self.assertLessEqual(abs(foot[1][3] - foot[2][3]), 1, f"o outro e o Adicionar do mesmo tamanho ({foot})")
        self.click('#sheets [data-a="ia-outro"]')
        self.pg.wait_for_function("() => document.getElementById('toast').textContent.includes('Adicionado')")
        self.assertEqual(self.notice(), "Adicionado. Pode adicionar o próximo.")
        self.assertEqual(self.js("T.AIS && T.AIS.etapa"), "entrada", "a janela fica, na leitura")
        self.assertEqual(self.pg.input_value("#ia-txt"), "")
        self.assertEqual(sorted(self.entries("descricao")), [("Feira do bairro",), ("Pix do Beto",)])
        self.answer([dict(FAIR, descricao="Padaria da Carla", valor=12)])
        self.paste_and_read("outra mensagem")
        self.assertEqual(self.sheet(), "Conferir lançamentos")
        self.save_ai()
        self.assertEqual(len(self.data()["lancamentos"]), 3)

    def test_parecido_com_um_ja_lancado_vem_desmarcado(self):
        self.open_(base(bancos=BANKS, lancamentos=[{"id": "ja", "tipo": "despesa", "descricao": "FEIRA DO BAIRRO LTDA", "valor": 45,
                                                       "data": "2026-11-02", "categoria": "c-mercado", "pago": True}]))
        self.read([FAIR, PIX])
        self.assertIn("off", self.pg.get_attribute("#sheets .ai-item >> nth=0", "class"), "a Feira vem desmarcada")
        self.assertEqual(self.details()[0], "01/11 · parece já lançado")
        self.assertEqual(self.save_button(), "Adicionar 1 · R$ 150")

    def test_o_mesmo_valor_de_outra_ja_paga_e_salvo(self):
        """Sem fixo na linha lida, um lançamento pago do mesmo valor, em qualquer dia, contava como ela, e o Adicionar recusava com «Já foi salvo em
        outro aparelho.»"""
        self.open_(base(bancos=BANKS, lancamentos=[{"id": "ja", "tipo": "despesa", "descricao": "Padaria da Carla", "valor": 25, "data": "2026-10-20",
                                                     "categoria": "c-mercado", "conta": "k-ana", "cartao": False, "pago": True}]))
        self.read([dict(FAIR, valor=25)])
        self.assertEqual((self.details(), self.save_button()), (["01/11"], "Adicionar 1 · −R$ 25"))
        self.save_ai()
        self.assertEqual((self.notice(), self.sheet()), ("1 lançamento pela IA", None))
        self.assertEqual(sorted(self.entries("descricao", "valor", "data")), [("Feira do bairro", 25, "2026-11-01"), ("Padaria da Carla", 25, "2026-10-20")])

    def test_marcar_todos_e_desmarcar_todos(self):
        self.open_(base(bancos=BANKS, lancamentos=[{"id": "ja", "tipo": "despesa", "descricao": "FEIRA DO BAIRRO LTDA", "valor": 45,
                                                       "data": "2026-11-02", "categoria": "c-mercado", "pago": True}]))
        grocery = dict(FAIR, descricao="Mercado da esquina", valor=80)
        self.read([FAIR, PIX, grocery])
        self.assertEqual(self.texts('#sheets [data-a="ia-todos"]'), ["Marcar todos", "Desmarcar todos"], "lado a lado, antes da lista")
        mark, unmark = '#sheets [data-a="ia-todos"][data-v="1"]', '#sheets [data-a="ia-todos"][data-v=""]'
        self.assertTrue(self.pg.locator(mark).is_disabled(), "tudo o que dá para marcar já está marcado (a Feira parece já lançada)")
        self.click(unmark)
        self.assertEqual(self.save_button(), "Adicionar 0 · R$ 0")
        self.assertEqual(self.account("#sheets .ai-item.off"), 3)
        self.assertTrue(self.pg.locator(unmark).is_disabled(), "nada marcado: Desmarcar todos fica inativo")
        self.click(mark)
        self.assertEqual(self.save_button(), "Adicionar 2 · R$ 70", "marca todos, menos o que parece já lançado")
        self.assertIn("off", self.pg.get_attribute("#sheets .ai-item >> nth=0", "class"))
        self.click('#sheets [data-a="ia-marca"]', 0)  # a pessoa marca o parecido na mão: Marcar todos não desmarca
        self.assertTrue(self.pg.locator(mark).is_disabled())
        self.assertEqual(self.save_button(), "Adicionar 3 · R$ 25")

    def test_uma_linha_sem_marcar_todos(self):
        self.open_(base(bancos=BANKS))
        self.read([FAIR])
        self.assertEqual(self.account('#sheets [data-a="ia-todos"]'), 0)

    def test_trocar_a_categoria_vale_no_lancamento(self):
        self.open_(base(bancos=BANKS))
        self.read([FAIR])
        self.pg.locator('#sheets [data-iai="categoria"]').first.select_option("c-restaurantes")
        self.wait()
        self.save_ai()
        self.assertEqual(self.entries("descricao", "categoria"), [("Feira do bairro", "c-restaurantes")])

    def test_conta_no_credito_vai_para_a_fatura(self):
        self.open_(base(bancos=BANKS))
        self.read([FAIR])
        self.pg.locator('#sheets [data-iai="contasel"]').first.select_option("k-ana|c")
        self.wait()
        self.assertEqual(self.details(), ["01/11 · na fatura"])
        self.save_ai()
        self.assertEqual(self.entries("conta", "cartao", "pago"), [("k-ana", True, False)], "na fatura de 12/11, que ainda vai vencer")

    def test_lancar_todos_em_muda_a_conta_de_todas_as_linhas(self):
        self.open_(base(bancos=BANKS))
        self.read([FAIR, PIX])
        self.click('#sheets [data-a="iac-conta"][data-v="k-verde"]')
        self.assertEqual(self.js("[...document.querySelectorAll('#sheets [data-iai=\"contasel\"]')].map(s => s.value)"), ["k-verde", "k-verde"])
        self.save_ai()
        self.assertEqual(self.entries("descricao", "conta"), [("Feira do bairro", "k-verde"), ("Pix do Beto", "k-verde")])

    def accounts_from_rows(self):
        return self.js("[...document.querySelectorAll('#sheets [data-iai=\"contasel\"]')].map(s => s.value)")

    def test_banco_que_nao_esta_cadastrado_fica_sem_conta(self):
        # a fatura é do Banco Coral, que não está nos bancos: nada de cair no Banco Azul (o primeiro com cartão)
        self.open_(base(bancos=BANKS))
        self.read([expense("Anuidade do cartão", 55, banco="Banco Coral S.A.", cartao=True), expense("Padaria", 20, banco="Banco Coral S.A.", cartao=True)])
        self.assertEqual(self.accounts_from_rows(), ["", ""])
        self.assertEqual(self.text('#sheets [data-a="iac-conta"].on'), "Sem conta")
        self.assertEqual(self.text('#sheets [data-a="iac-banco-novo"]'), "Banco Coral S.A.")
        self.assertEqual(self.text("#sheets .form-field .help-text"), "Banco Coral S.A. não está nos seus bancos.")

    def test_banco_conhecido_pelo_nome_da_lista(self):
        self.open_(base(bancos=BANKS))
        self.read([expense("Anuidade", 55, banco="Banco Bradesco S.A.", cartao=True)])
        self.assertEqual(self.text('#sheets [data-a="iac-banco-novo"]'), "Bradesco", "o nome como na lista dos bancos comuns")

    def test_cadastrar_o_banco_ali_ja_escolhe_a_conta_no_cartao(self):
        self.open_(base(bancos=BANKS))
        self.read([expense("Anuidade do cartão", 55, banco="Banco Coral", cartao=True), expense("Juros do cartão", 9, banco="Banco Coral", cartao=True),
                  expense("Feira", 30)])
        self.click('#sheets [data-a="iac-banco-novo"]')
        self.assertEqual((self.sheet(), self.levels_list()), ("Novo banco", 2))
        self.assertEqual(self.pg.input_value("#b-name"), "Banco Coral")
        self.assertEqual(self.texts('#sheets .bank-account-tabs button.on'), ["Cartões"], "abre nos Cartões: falta o dia que fecha e vence")
        self.assertIn("on", self.pg.get_attribute('#sheets [data-a="bc-cartao"]', "class"), "compras no cartão: já vem com cartão")
        self.fill_in('[data-fbc="fechamento"]', "3")
        self.fill_in('[data-fbc="vencimento"]', "10")
        self.click('#sheets [data-a="b-salvar"]:not([data-mais])')
        self.wait()
        self.assertEqual((self.sheet(), self.levels_list()), ("Conferir lançamentos", 1), "volta para a conferência")
        coral = next(b for b in self.data()["bancos"] if b["nome"] == "Banco Coral")
        k = coral["contas"][0]["id"]
        self.assertEqual(self.accounts_from_rows(), [k + "|c", k + "|c", k], "no cartão; a feira (que a IA viu fora do cartão), no débito")
        self.assertNotIn("não está nos seus bancos", self.text("#sheets .dialog-body"))
        self.assertEqual(self.text('#sheets [data-a="iac-banco-novo"]'), "Banco")
        self.save_ai()
        self.assertEqual(self.entries("descricao", "conta", "cartao"), [("Anuidade do cartão", k, True), ("Juros do cartão", k, True), ("Feira", k, False)])

    def test_banco_novo_sem_compras_no_cartao_vem_sem_cartao(self):
        self.open_(base(bancos=BANKS))
        self.read([expense("Tarifa", 15, banco="Banco Coral")])
        self.click('#sheets [data-a="iac-banco-novo"]')
        self.click('#sheets [data-a="bc-aba"][data-v="cartoes"]')
        self.assertNotIn("on", self.pg.get_attribute('#sheets [data-a="bc-cartao"]', "class"))
        self.click('#sheets [data-a="b-salvar"]:not([data-mais])')
        self.wait()
        k = next(b for b in self.data()["bancos"] if b["nome"] == "Banco Coral")["contas"][0]["id"]
        self.assertEqual(self.accounts_from_rows(), [k])

    def test_cancelar_o_banco_volta_para_a_conferencia(self):
        self.open_(base(bancos=BANKS))
        self.read([FAIR])
        self.assertEqual(self.text('#sheets [data-a="iac-banco-novo"]'), "Banco", "sem banco visto: + Banco")
        self.click('#sheets [data-a="iac-banco-novo"]')
        self.assertEqual(self.pg.input_value("#b-name"), "")
        self.click('#sheets .dialog-header [data-a="fechar"]')  # O X (o pé não tem o Cancelar)
        self.assertEqual((self.sheet(), self.levels_list()), ("Conferir lançamentos", 1))
        self.assertEqual(self.accounts_from_rows(), ["k-ana"], "a conta não mudou")
        self.assertEqual(len(self.data()["bancos"]), 2)

    def test_tudo_pendente_lanca_a_pagar_e_a_receber(self):
        self.open_(base(bancos=BANKS))
        self.read([FAIR, PIX])
        self.click('#sheets [data-a="iac-sit"][data-v="apagar"]')
        self.assertEqual(self.details(), ["01/11 · a pagar", "02/11 · a receber"])
        self.save_ai()
        self.assertEqual(self.entries("descricao", "pago"), [("Feira do bairro", False), ("Pix do Beto", False)])

    def test_parcela_lanca_as_proximas_nos_meses_seguintes(self):
        self.open_(base(bancos=BANKS))
        self.read([expense("Geladeira", 300, data="2026-10-15", categoria="c-compras", parcela_atual=2, parcelas_total=4)])
        self.assertEqual(self.details(), ["15/10 · parcela 2/4"])
        self.assertIn("on", self.pg.get_attribute('#sheets [data-a="iac-futuras"]', "class"), "Lançar as próximas parcelas começa ligado")
        self.save_ai()
        l = self.data()["lancamentos"]
        self.assertEqual([(x["parcela"], x["data"], x["valor"]) for x in l], [("2/4", "2026-10-15", 300), ("3/4", "2026-11-15", 300), ("4/4", "2026-12-15", 300)])
        self.assertEqual(len({x["grupo"] for x in l}), 1, "as parcelas ficam juntas")

    def test_a_parcela_de_uma_compra_perto_do_fechamento_fica_nesta_fatura(self):
        """A mesma regra do email_bills.py: o dia em que o cartão fecha diz se a data da compra é de uma fatura antes desta."""
        self.open_(base(bancos=BANKS))
        for closing, day in ((1, "2026-11-25"), (28, "2026-10-25")):
            its = self.js("(T.installmentDates(a, b), a)".replace("b", f"{{ fechamento: {closing}, vencimento: 10 }}"),
                          [{"data": "2026-10-25", "parcela_atual": 2}, {"data": "2026-11-20", "parcela_atual": 0}])
            self.assertEqual([i["data"] for i in its], [day if closing == 1 else "2026-11-25", "2026-11-20"])
        its = self.js("(T.installmentDates(a, { fechamento: 28, vencimento: 10 }), a)", [{"data": "2026-10-29", "parcela_atual": 2}, {"data": "2026-11-20", "parcela_atual": 0}])
        self.assertEqual(its[0]["data"], "2026-10-29", "depois do fechamento, é desta fatura mesmo")

    def test_o_parcelado_do_aviso_do_banco_fecha_o_preco(self):
        self.open_(base(bancos=BANKS))
        self.read([expense("Loja Lume", 33.33, data="2026-10-15", categoria="c-compras", parcela_atual=1, parcelas_total=3, valor_total=100)])
        self.save_ai()
        self.assertEqual([(x["parcela"], x["valor"]) for x in self.data()["lancamentos"]], [("1/3", 33.33), ("2/3", 33.33), ("3/3", 33.34)])

    def test_lancamentos_e_investimentos_juntos_salvam_de_uma_vez(self):
        self.open_(base(bancos=BANKS))
        self.read([FAIR], [inv("Tesouro Selic 2029", 3000, banco="Banco Verde", tipo="tesouro", indexador="selic_mais", taxa=0.1)])
        self.assertEqual(self.sheet(), "Conferir o que a IA leu")
        self.assertEqual(_cleaned(self.text("#sheets .dialog-body > p")), "Achei 1 lançamento e 1 investimento. Desmarque o que não quiser.")
        self.assertEqual([_cleaned(t) for t in self.texts("#sheets .ai-sec")], ["Lançamentos", "Investimentos"])
        self.assertEqual(self.save_button(), "Adicionar 2")
        self.save_ai()
        d = self.data()
        self.assertEqual(([l["descricao"] for l in d["lancamentos"]], [i["nome"] for i in d["investimentos"]]), (["Feira do bairro"], ["Tesouro Selic 2029"]))
        self.assertEqual(self.notice(), "1 lançamento e 1 investimento pela IA")


# ---------------------------------------------------------------------------------------------------------------
class TestCheckInvestments(AIScreen):
    """A conferência dos investimentos lidos: atualizar um que existe ou criar, aporte, dono, Revisar antes e a imagem."""

    DATA = base(bancos=BANKS, investimentos=[CDB, CARLA])

    def test_existente_mostra_a_diferenca_de_quanto_para_quanto(self):
        self.open_(self.DATA)
        self.read([], [inv("CDB Azul", 1250, banco="Banco Azul", existente="cdb-azul")])
        self.assertEqual(self.sheet(), "Conferir investimentos")
        self.assertEqual(_cleaned(self.text("#sheets .ai-refresh")), "Aporte de R$ 250,00: R$ 1.000,00 → R$ 1.250,00")
        self.assertEqual(_cleaned(self.text("#sheets .ai-item > b")), "+ R$ 250,00")
        self.assertEqual(self.save_button(), "Adicionar 1")

    def test_salvar_grava_o_saldo_novo_no_existente(self):
        self.open_(self.DATA)
        self.read([], [inv("CDB Azul", 1250, banco="Banco Azul", existente="cdb-azul")])
        self.save_ai()
        invs = self.data()["investimentos"]
        self.assertEqual(len(invs), 2, "não cria outro")
        cdb = next(i for i in invs if i["id"] == "cdb-azul")
        self.assertEqual((cdb["valor"], cdb["data_valor"]), (1250, "2026-11-02"))
        self.assertEqual(self.notice(), "1 investimento pela IA")
        self.assertEqual(self.js("T.S.ui.tab"), "investimentos", "mostra os Investimentos")

    def test_novo_cria_o_investimento_e_o_banco_que_faltava(self):
        self.open_(self.DATA)
        self.read([], [inv("Tesouro Selic 2029", 3000, banco="Banco Amarelo", tipo="tesouro", indexador="selic_mais", taxa=0.1,
                          liquidez="diaria", vencimento="2029-03-01", aplicado=2900)])
        self.assertEqual(_cleaned(self.text("#sheets .ai-refresh")), "Novo investimento")
        self.assertEqual(self.details(), ["Banco Amarelo · Tesouro · Selic + 0,1% a.a. · vence 01/03/2029"])
        self.save_ai()
        d = self.data()
        new_item = d["investimentos"][-1]
        bank = next(b for b in d["bancos"] if b["nome"] == "Banco Amarelo")
        self.assertEqual({k: new_item[k] for k in ("nome", "banco", "tipo", "valor", "indexador", "taxa", "liquidez", "vencimento", "titular", "obs")},
                         {"nome": "Tesouro Selic 2029", "banco": bank["id"], "tipo": "tesouro", "valor": 3000, "indexador": "selic_mais", "taxa": 0.1,
                          "liquidez": "diaria", "vencimento": "2029-03-01", "titular": "meu", "obs": "Valor aplicado: R$ 2.900,00"})

    def test_aplicacao_soma_ao_valor_de_hoje(self):
        self.open_(self.DATA)
        self.read([], [inv("CDB Azul", 0, banco="Banco Azul", existente="cdb-azul", aporte=300)])
        self.assertEqual(_cleaned(self.text("#sheets .ai-refresh")), "Aplica R$ 300,00 em CDB Azul: R$ 1.000,00 → R$ 1.300,00")
        self.save_ai()
        self.assertEqual(next(i["valor"] for i in self.data()["investimentos"] if i["id"] == "cdb-azul"), 1300)

    def test_revisar_antes_corrige_sem_sair_da_conferencia(self):
        self.open_(self.DATA)
        self.read([], [inv("LCI Verde", 2000, banco="Banco Verde", tipo="lci", taxa=95)])
        self.click('#sheets [data-a="iai-revisar"]')
        self.assertEqual(self.sheet(), "Revisar investimento novo")
        self.fill_in("#iae-nome", "LCI Verde 2029")
        self.fill_in("#iae-rate", "97")
        self.click('#sheets [data-a="iae-ok"]')
        self.assertEqual(self.sheet(), "Conferir investimentos", "Pronto volta para a lista")
        self.assertEqual(self.names(), ["LCI Verde 2029"])
        self.assertIn("97% do CDI", self.details()[0])

    def test_revisar_antes_nao_aceita_sem_valor(self):
        self.open_(self.DATA)
        self.read([], [inv("CDB Azul", 1250, banco="Banco Azul", existente="cdb-azul")])
        self.click('#sheets [data-a="iai-revisar"]')
        self.assertEqual(self.sheet(), "Revisar CDB Azul")
        self.assertEqual(self.account("#sheets [data-iae]"), 1, "do que já existe, só o saldo")
        self.type_in("#iae-v", "")
        self.click('#sheets [data-a="iae-ok"]')
        self.assertEqual(self.notice(), "Coloque o valor.")
        self.assertEqual(self.sheet(), "Revisar CDB Azul")

    def test_imagem_lida_fica_guardada_no_investimento(self):
        self.open_(self.DATA)
        self.answer([], [inv("LCI Verde", 2000, banco="Banco Verde", tipo="lci", taxa=95)])
        self.read_with_ai()
        self.choose('#sheets [data-a="ia-arq"]', JPG)
        self.pg.wait_for_selector("#sheets .ai-prev")
        self.click('#sheets [data-a="ia-ler"]')
        self.wait_ai()
        self.save_ai()
        self.assertEqual(self.data()["investimentos"][-1]["fotos"], ["foto-1.jpg"])
        self.assertTrue(self.js("window.__fotos.length === 1 && window.__fotos[0].startsWith('data:image/jpeg')"), "a imagem lida é guardada uma vez")

    def test_dois_toques_com_a_imagem_subindo_salvam_uma_vez(self):
        """O investimento entrava uma vez, mas o aviso virava «Já foi salvo em outro aparelho.», e a imagem subia duas vezes."""
        self.open_(self.DATA)
        self.answer([], [inv("LCI Verde", 2000, banco="Banco Verde", tipo="lci", taxa=95)])
        self.read_with_ai()
        self.choose('#sheets [data-a="ia-arq"]', JPG)
        self.pg.wait_for_selector("#sheets .ai-prev")
        self.click('#sheets [data-a="ia-ler"]')
        self.wait_ai()
        self.js("(b => (b.click(), b.click(), true))(document.querySelector('#sheets [data-a=\"ia-salvar\"]'))")
        self.wait()
        self.assertEqual((self.js("window.__fotos.length"), [i["nome"] for i in self.data()["investimentos"]].count("LCI Verde")), (1, 1))
        self.assertNotIn("outro aparelho", self.notice() or "")


# ---------------------------------------------------------------------------------------------------------------
class TestRefreshBalances(AIScreen):
    """Atualizar saldos: a listinha com o valor de agora; o aporte é a diferença para o valor de hoje."""

    DATA = base(bancos=BANKS, investimentos=[CDB, RESERVE, CARLA, BETO])
    BALANCES = [inv("CDB Azul", 1250, banco="Banco Azul", existente="cdb-azul"), inv("Reserva Verde", 1900, banco="Banco Verde", existente="res-verde")]

    def open_balances(self):
        self.click('#nav [data-a="novo"]')
        self.click('#sheets .op[data-a="ia-saldos"]')

    def test_adicionar_abre_com_de_quem_sao_a_escolher(self):
        self.open_(self.DATA)
        self.open_balances()
        self.assertEqual(self.sheet(), "Atualizar investimentos")
        self.assertEqual(self.texts('#sheets [data-a="ias-pessoa"]'), ["Vários", "Meus", "Beto", "Carla"])
        self.assertEqual(self.text('#sheets [data-a="ias-pessoa"].on'), "Vários")
        self.assertEqual(_cleaned(self.text('#sheets [data-a="ia-ler"]')), "Ler os saldos")

    def test_manda_a_lista_como_saldos_da_pessoa_escolhida(self):
        self.open_(self.DATA)
        self.answer([], self.BALANCES)
        self.open_balances()
        self.click('#sheets [data-a="ias-pessoa"][data-v="meu"]')
        self.paste_and_read("Banco Azul, valor atualizado, R$ 1.250")
        self.assertEqual(self.requests(), [{"modo": "auto", "dica": "invest", "texto": "Banco Azul, valor atualizado, R$ 1.250", "saldos": True, "pessoa": "meu"}])

    def test_conferencia_mostra_aporte_resgate_e_os_totais(self):
        self.open_(self.DATA)
        self.answer([], self.BALANCES)
        self.open_balances()
        self.paste_and_read("Banco Azul 1.250\nReserva Verde 1.900")
        self.assertEqual(self.sheet(), "Conferir os saldos")
        self.assertEqual(_cleaned(self.text("#sheets .ai-balances-result")), "Aportes R$ 250,00 Resgates R$ 100,00")
        self.assertEqual([_cleaned(t) for t in self.texts("#sheets .ai-refresh")],
                         ["Aporte de R$ 250,00: R$ 1.000,00 → R$ 1.250,00", "Resgate de R$ 100,00: R$ 2.000,00 → R$ 1.900,00"])
        self.assertEqual(self.save_button(), "Atualizar 2")

    def test_atualizar_grava_os_saldos_e_avisa_os_aportes(self):
        self.open_(self.DATA)
        self.answer([], self.BALANCES)
        self.open_balances()
        self.paste_and_read("Banco Azul 1.250\nReserva Verde 1.900")
        self.save_ai()
        values = {i["id"]: i["valor"] for i in self.data()["investimentos"]}
        self.assertEqual((values["cdb-azul"], values["res-verde"], len(values)), (1250, 1900, 4))
        self.assertEqual(self.notice(), "2 saldos atualizados · aportes R$ 250")

    def test_carteira_de_terceiros_abre_com_a_pessoa_escolhida(self):
        self.open_(self.DATA)
        self.go_to("investimentos")
        self.click('#app [data-a="filtro"][data-v="terc"]')
        self.click('#app [data-a="pessoa-f"][data-v="Carla"]')
        self.assertEqual(_cleaned(self.text("#app .ai-balances-btn")), "Atualizar investimentos de Carla com IA")
        self.click("#app .ai-balances-btn")
        self.assertEqual(self.sheet(), "Atualizar investimentos de Carla")
        self.assertEqual(self.text('#sheets [data-a="ias-pessoa"].on'), "Carla")

    def test_saldo_sem_investimento_igual_vira_novo_da_pessoa(self):
        self.open_(self.DATA)
        self.answer([], [inv("Banco Roxo", 600, banco="Banco Roxo", tipo="outro")])
        self.open_balances()
        self.click('#sheets [data-a="ias-pessoa"][data-v="Carla"]')
        self.paste_and_read("Banco Roxo, valor atualizado, R$ 600")
        self.assertEqual(_cleaned(self.text("#sheets .ai-refresh")), "Novo investimento de Carla, com R$ 600,00")
        self.save_ai()
        new_item = self.data()["investimentos"][-1]
        self.assertEqual((new_item["valor"], new_item["titular"], new_item["terceiro"]), (600, "terceiros", "Carla"))


# ---------------------------------------------------------------------------------------------------------------
class TestPaymentReceipt(AIScreen):
    """Ler recibo com IA (Descontos na fonte do recebimento): bruto, impostos em %, plano ligado e o líquido conferido."""

    def read_receipt(self, payslip=PAYSLIP, recurring=False):
        self.js("(window.__ia.resp = { holerite: a, entidade: 'simulada' }, true)", payslip)
        self.new_expense()
        self.click('#sheets [data-a="lf-tipo"][data-v="receita"]')
        if recurring:
            self.click('#sheets [data-a="lf-set"][data-k="repete"][data-v="mensal"]')
        self.open_discounts()
        choice = self.gallery('#sheets [data-a="lf-ler-recibo"]')
        accept = choice.element.get_attribute("accept")
        choice.set_files(PDF)
        self.pg.wait_for_function("() => window.__ia.pedidos.length > 0 && !window.GERENCIA_TESTE.LF.lendoRecibo")
        self.wait()
        return accept

    def test_manda_o_arquivo_no_modo_recibo(self):
        self.open_(base(bancos=BANKS))
        accept = self.read_receipt()
        self.assertEqual(accept, "application/pdf,image/*")
        p = self.requests()
        self.assertEqual((len(p), sorted(p[0]), p[0]["modo"]), (1, ["anexo", "modo"], "holerite"))
        self.assertTrue(p[0]["anexo"]["b64"].startswith("data:application/pdf;base64,"))
        self.assertEqual(self.notice(), "Recibo lido. Confira antes de salvar.")

    def test_preenche_bruto_descricao_categoria_e_data(self):
        self.open_(base(bancos=BANKS))
        self.read_receipt()
        self.assertEqual((self.pg.input_value("#lf-value"), self.pg.input_value("#lf-desc"), self.pg.input_value("#lf-data")),
                         ("5.000,00", "Salário", "2026-11-05"))
        self.assertEqual(_cleaned(self.text('#sheets [data-a="lf-set"][data-k="categoria"].on')), "Salário")

    def test_o_recibo_que_chega_tarde_nao_muda_o_lancamento_seguinte(self):
        """Fechou a janela com o recibo sendo lido e abriu uma despesa: o bruto e os descontos entravam nela."""
        self.open_(base(bancos=BANKS, lancamentos=[{"id": "l1", "tipo": "despesa", "descricao": "Dentista", "valor": 300, "categoria": "c-saude", "conta": "k-ana",
                                                    "cartao": False, "data": "2026-11-02", "pago": True, "obs": ""}]))
        self.js("(window.__ia.resp = { holerite: a, entidade: 'simulada' }, window.__ia.segura = true)", PAYSLIP)
        self.new_expense()
        self.click('#sheets [data-a="lf-tipo"][data-v="receita"]')
        self.open_discounts()
        self.gallery('#sheets [data-a="lf-ler-recibo"]').set_files(PDF)
        self.pg.wait_for_function("() => window.__ia.pedidos.length > 0")
        self.click('#sheets .dialog-header [data-a="fechar"]')
        if self.account('#sheets [data-a="sair-descartar"]'):
            self.click('#sheets [data-a="sair-descartar"]')
        self.js("(T.openEntry('l1'), true)")
        self.js("(window.__ia.soltar(), true)")
        self.pg.wait_for_timeout(60)
        self.wait()
        self.assertEqual((self.pg.input_value("#lf-value"), self.pg.input_value("#lf-desc")), ("300,00", "Dentista"))
        self.assertNotIn("Recibo", self.notice() or "")

    def test_impostos_viram_porcentagem_do_bruto(self):
        self.open_(base(bancos=BANKS))
        self.read_receipt()
        self.assertEqual(self.js("[...document.querySelectorAll('#sheets [data-lfd=\"descricao\"]')].map(e => e.value)"), ["INSS", "Imposto de renda"])
        self.assertEqual(self.js("[...document.querySelectorAll('#sheets [data-lfd=\"valor\"]')].map(e => e.value)"), ["11", "6"])
        self.assertEqual([_cleaned(t) for t in self.texts("#sheets .desc-v")], ["− R$ 550,00", "− R$ 300,00"])

    def test_confere_com_o_liquido_do_recibo(self):
        self.open_(base(bancos=BANKS))
        self.read_receipt()
        self.assertEqual(_cleaned(self.text("#sheets .desc-result .liq b")), "R$ 3.900,00")
        self.assertEqual(_cleaned(self.text("#sheets .desc-confirm")), "Confere com o líquido do recibo: R$ 3.900,00.")

    def test_liquido_diferente_do_recibo_avisa(self):
        self.open_(base(bancos=BANKS))
        self.read_receipt(dict(PAYSLIP, liquido=4000))
        self.assertEqual(_cleaned(self.text("#sheets .desc-confirm")), "O recibo diz líquido de R$ 4.000,00; aqui deu R$ 3.900,00. Confira os valores.")

    def test_salario_fixo_cria_o_plano_como_despesa_ligada(self):
        self.open_(base(bancos=BANKS))
        self.read_receipt(recurring=True)
        self.assertEqual([_cleaned(t) for t in self.texts("#sheets .link-l")], ["Plano de saúde · nova despesa fixa ligada − R$ 250,00"])
        # O círculo de marcar itens (26 px, a caixa invisível por cima), marcado na cor do app; e os títulos Impostos e Outros descontos ligados com
        # o ícone, sem as maiúsculas espaçadas, como o nome de um campo
        mk = self.js("""(() => { const w = document.querySelector('#sheets .link-l .link-mk'), m = w.querySelector('.mk'), i = w.querySelector('input'), r = m.getBoundingClientRect();
          const t = document.createElement('span'); t.style.color = 'var(--accent)'; w.append(t); const a = getComputedStyle(t).color; t.remove();
          return [Math.round(r.width), Math.round(r.height), getComputedStyle(m).borderTopLeftRadius, getComputedStyle(i).opacity, i.checked, getComputedStyle(m).backgroundColor === a]; })()""")
        self.assertEqual(mk, [26, 26, "50%", "0", True, True])
        self.assertEqual([_cleaned(t) for t in self.texts("#sheets .sub-lbl")], ["Impostos", "Outros descontos ligados"])
        self.assertEqual(self.js("[...document.querySelectorAll('#sheets .sub-lbl')].map(e => (s => [s.textTransform, s.fontSize, s.fontWeight, e.querySelectorAll('svg').length].join(' '))(getComputedStyle(e)))"),
                         ["none 14px 500 1"] * 2)
        self.click('#sheets [data-a="lf-salvar"]:not([data-mais])')
        recs = self.data()["recorrencias"]
        salt = next(r for r in recs if r["tipo"] == "receita")
        self.assertEqual((salt["descricao"], salt["valor"], [(x["descricao"], x["modo"], x["valor"]) for x in salt["descontos"]]),
                         ("Salário", 5000, [("INSS", "pct", 11), ("Imposto de renda", "pct", 6)]))
        plan_data = next(r for r in recs if r["tipo"] == "despesa")
        self.assertEqual((plan_data["descricao"], plan_data["valor"], plan_data["categoria"], plan_data["vinculo"]), ("Plano de saúde", 250, "c-saude", salt["id"]))

    # (era bug: o plano conferido no líquido sumia ao salvar um recebimento de uma vez)
    def test_recibo_avulso_nao_perde_o_plano_que_entrou_no_liquido(self):
        self.open_(base(bancos=BANKS))
        self.read_receipt()
        self.assertEqual(_cleaned(self.text("#sheets .desc-confirm")), "Confere com o líquido do recibo: R$ 3.900,00.")
        self.click('#sheets [data-a="lf-salvar"]:not([data-mais])')
        d = self.data()
        plans = [x for x in d["lancamentos"] + d["recorrencias"] if x.get("descricao") == "Plano de saúde"]
        self.assertEqual([p["valor"] for p in plans], [250], "o plano conferido no líquido também é gravado")
        salt = next(x for x in d["lancamentos"] if x["tipo"] == "receita")
        self.assertEqual((plans[0]["data"], plans[0]["conta"], plans[0]["tipo"]), (salt["data"], salt["conta"], "despesa"), "no mesmo dia e na mesma conta")


# ---------------------------------------------------------------------------------------------------------------
class TestAIDisabled(AIScreen):
    """Usar IA desligado (Mais › Configurações › Integrações): tudo o que usa IA some. O que já está em test_screen_more.py (quadrinhos,
    Ler com IA do Adicionar, microfone, Uso da IA, dicas) e em test_screen_invest.py (Atualizar saldos da Carteira, Ler print)
    não se repete aqui."""

    def visible(self, sel):
        return self.account(sel) > 0 and self.pg.locator(sel).first.is_visible()

    def test_descontos_na_fonte_sem_ler_recibo_com_ia(self):
        self.open_(base(bancos=BANKS, ajustes=AI_DISABLED))
        self.new_expense()
        self.click('#sheets [data-a="lf-tipo"][data-v="receita"]')
        self.open_discounts()
        self.assertTrue(self.visible('#sheets [data-lfd], #sheets [data-a="lf-desc-add"]'), "os impostos na fonte continuam")
        self.assertFalse(self.visible('#sheets [data-a="lf-ler-recibo"]'), "sem Ler recibo com IA")

    def test_colar_imagem_na_nova_despesa_nao_abre_a_leitura(self):
        self.open_(base(bancos=BANKS, ajustes=AI_DISABLED))
        self.new_expense()
        self.drop_file("colar", "png", "colada.png")
        self.wait()
        self.assertEqual((self.sheet(), self.levels_list()), ("Nova despesa", 1))

    # (era bug)
    def test_adicionar_sem_atualizar_saldos(self):
        self.open_(base(bancos=BANKS, investimentos=[CDB], ajustes=AI_DISABLED))
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.sheet(), "Adicionar")
        self.assertFalse(self.visible('#sheets .choices [data-a="ia-saldos"]'))


class TestAIDisabledOnComputer(AIScreen):
    """No computador (1000 px ou mais), o Ler com IA fica no alto à direita; com a IA desligada, some."""
    WIDTH, HEIGHT = 1366, 860

    def test_com_ia_desligada_o_alto_fica_sem_ler_com_ia(self):
        self.open_(base(bancos=BANKS, investimentos=[CDB], ajustes=AI_DISABLED))
        self.assertTrue(self.pg.locator('#app .top-acts [data-a="novo"]').is_visible(), "as ações do alto à direita estão na tela")
        self.assertFalse(self.pg.locator('#app .top-acts [data-a="ia"]').is_visible())

# ---------------------------------------------------------------------------------------------------------------
class TestSpeak(AIScreen):
    """Falar: o microfone do alto grava, a fala para texto transcreve e a IA lê como uma mensagem."""

    def speak(self):
        self.click('#app .header-top [data-a="falar"]')
        self.wait_writing()

    def test_microfone_do_alto_abre_falar_ja_ouvindo(self):
        self.open_(base(bancos=BANKS))
        self.speak()
        self.assertEqual(self.sheet(), "Falar")
        self.assertIn("Ouvindo…", self.text("#sheets .speech-state"))
        self.assertFalse(self.disabled('#sheets [data-a="fala-ok"]'), "Pronto liga enquanto grava")
        self.assertEqual(self.js("window.__grav.iniciou"), 1)
        self.assertNotIn("Você confere", self.text("#sheets"), "1.58.0: sem o aviso que só incha a tela")
        # Só o Pronto embaixo
        self.assertEqual([t.strip() for t in self.texts("#sheets .dialog-footer .btn")], ["Pronto"])

    def test_1_109_1_voltar_so_para_de_gravar(self):
        """O Voltar do celular para a gravação e a janela do Falar continua aberta."""
        self.open_(base(bancos=BANKS))
        self.speak()
        self.assertIn("Ouvindo…", self.text("#sheets .speech-state"))
        self.pg.go_back()
        self.pg.wait_for_function("!document.querySelector('#sheets .speech-state') || !document.querySelector('#sheets .speech-state').textContent.includes('Ouvindo')")
        self.assertEqual(self.sheet(), "Falar", "a janela continua aberta")
        self.assertEqual(self.js("window.__grav.cancelou"), 1, "o microfone para de gravar")
        self.pg.go_back()
        self.pg.wait_for_function("!document.querySelector('#sheets .page-sheet')")

    def test_pronto_mostra_transcrevendo(self):
        self.open_(base(bancos=BANKS))
        self.js("(window.__voz.segura = true)")
        self.speak()
        self.click('#sheets [data-a="fala-ok"]')
        self.assertEqual(self.sheet(), "Falar")
        self.assertEqual(self.text("#sheets .ai-reading p"), "Transcrevendo o que você disse…")
        self.js("(window.__voz.segura = false, window.__voz.soltar(), true)")
        self.wait_ai()

    def test_o_que_foi_ouvido_vai_para_a_ia_como_fala(self):
        self.open_(base(bancos=BANKS))
        self.answer([FAIR])
        self.speak()
        self.click('#sheets [data-a="fala-ok"]')
        self.wait_ai()
        self.assertEqual(self.js("window.__voz.pedidos"), [3 * 16000], "o áudio gravado vai para a fala para texto")
        self.assertEqual(self.requests(), [{"modo": "auto", "dica": "caixa", "texto": "gastei 45 no mercado hoje", "fala": True}])

    def test_conferencia_mostra_o_que_foi_ouvido(self):
        self.open_(base(bancos=BANKS))
        self.answer([FAIR])
        self.speak()
        self.click('#sheets [data-a="fala-ok"]')
        self.wait_ai()
        self.assertEqual(self.sheet(), "Conferir lançamentos")
        self.assertEqual(_cleaned(self.text("#sheets .transcript")), "“gastei 45 no mercado hoje”")

    def late(self, which):
        """O que estava a caminho (__ia ou __voz) chega agora, e a tela se redesenha."""
        self.js(f"(window.{which}.segura = false, window.{which}.soltar(), true)")
        self.pg.wait_for_timeout(60)
        self.wait()

    def test_a_leitura_que_chega_tarde_nao_cai_na_janela_seguinte(self):
        """Fechou o Lendo com IA e abriu outra leitura: a resposta da primeira tomava o lugar do que a pessoa estava escrevendo na segunda."""
        self.open_(base(bancos=BANKS))
        self.answer([FAIR])
        self.hold_ai()
        self.read_with_ai()
        self.fill_in("#ia-txt", "mensagem do WhatsApp")
        self.click('#sheets [data-a="ia-ler"]')
        self.assertEqual(self.sheet(), "Lendo com IA")
        self.click('#sheets .dialog-header [data-a="fechar"]')
        self.read_with_ai()
        self.fill_in("#ia-txt", "outra mensagem")
        self.late("__ia")
        self.assertEqual(self.sheet(), "Ler com IA", "nada de conferir a primeira")
        self.assertEqual(self.pg.input_value("#ia-txt"), "outra mensagem")

    def test_a_fala_que_vira_texto_tarde_nao_cai_na_janela_seguinte(self):
        """O mesmo com o Falar: a transcrição apagava o que estava escrito na outra janela e mandava ler."""
        self.open_(base(bancos=BANKS))
        self.js("(window.__voz.segura = true)")
        self.speak()
        self.click('#sheets [data-a="fala-ok"]')
        self.click('#sheets .dialog-header [data-a="fechar"]')
        self.read_with_ai()
        self.fill_in("#ia-txt", "outra mensagem")
        self.late("__voz")
        self.assertEqual((self.sheet(), self.pg.input_value("#ia-txt"), self.requests()), ("Ler com IA", "outra mensagem", []))

    def test_fala_curta_demais_pede_para_falar_de_novo(self):
        self.open_(base(bancos=BANKS))
        self.js("(window.__grav.n = 4000, true)")  # um quarto de segundo
        self.speak()
        self.click('#sheets [data-a="fala-ok"]')
        self.assertEqual(self.text("#sheets .msg-error"), "Não ouvi nada. Toque no microfone e fale.")
        self.assertEqual(self.text("#sheets .speech-state"), "Toque no microfone e fale")
        self.assertTrue(self.disabled('#sheets [data-a="fala-ok"]'))
        self.assertEqual(self.js("window.__voz.pedidos"), [], "nada vai para a fala para texto")

    def test_erro_ao_transcrever_aparece(self):
        self.open_(base(bancos=BANKS))
        self.js("(window.__voz.erro = 'A fala para texto do Home Assistant não respondeu.', true)")
        self.speak()
        self.click('#sheets [data-a="fala-ok"]')
        self.wait_ai()
        self.assertEqual(self.sheet(), "Falar")
        self.assertEqual(self.text("#sheets .msg-error"), "A fala para texto do Home Assistant não respondeu.")
        self.assertEqual(self.text("#sheets .speech-state"), "Toque no microfone e fale", "dá para tentar de novo")
        self.assertEqual(self.requests(), [], "nada vai para a IA")

    def test_para_sozinho_em_dois_minutos(self):
        self.open_(base(bancos=BANKS))
        self.answer([FAIR])
        self.js("(window.__grav.seg = 120, true)")
        self.click('#app .header-top [data-a="falar"]')
        self.pg.wait_for_function("() => window.__voz.pedidos.length === 1")
        self.wait_ai()
        self.assertEqual(self.js("window.__grav.parou"), 1, "terminou sem tocar em Pronto")
        self.assertEqual(self.sheet(), "Conferir lançamentos")

    def test_sem_fala_para_texto_o_microfone_some(self):
        self.open_(base(bancos=BANKS))
        self.js("(T.S.voz = { pronta: false, motivo: 'Nenhuma fala para texto no Home Assistant.' }, T.render(), true)")
        self.assertEqual(self.account('#app [data-a="falar"]'), 0, "sem o microfone no alto")
        self.new_expense()
        self.assertEqual(self.little_boards(), ["Colar mensagem", "Escolher fotos ou PDF", "Digitalizar com IA"], "sem o quadrinho Falar")

    def test_mensagens_de_erro_do_microfone_explicam_o_que_fazer(self):
        self.open_(base())
        m = self.js("['NotAllowedError', 'NotFoundError', 'NotReadableError', 'NoApi'].map(n => T.micError({ name: n }))")
        self.assertEqual(m[0], "O microfone está bloqueado para o Home Assistant. Libere no cadeado ao lado do endereço ou, no celular, nas permissões do app.")
        self.assertEqual(m[1], "Não achei um microfone neste aparelho.")
        self.assertEqual(m[2], "O microfone está sendo usado por outro app. Feche o outro e tente de novo.")
        self.assertEqual(m[3], "Este navegador não deixa usar o microfone aqui.",
                         "sem https: explica onde abrir")


# ---------------------------------------------------------------------------------------------------------------
class TestAICardsInMore(AIScreen):
    """Mais › Configurações › Integrações: IA do Home Assistant (a chave, a situação, qual IA) e os tipos do Uso da IA (os números e o gráfico por dia
    estão em test_screen_more.py)."""

    def integrations(self):
        self.go_to_more("config", "integracoes")
        self.pg.wait_for_selector("#uso-ia .usage-tiles")
        self.wait()

    def test_leitura_por_ia_mostra_a_chave_ligada_e_a_situacao(self):
        self.open_(base(bancos=BANKS))
        self.integrations()
        self.assertEqual((self.text("#ia .line-sw b"), self.text("#ia .line-sw span")), ("Usar IA", "A IA lê as faturas e os recibos, ouve você, conversa e atualiza os saldos e os preços das dicas."))
        self.assertEqual(self.pg.get_attribute('#ia [data-a="ajuste"][data-k="ia"]', "aria-checked"), "true")
        self.assertEqual(self.texts("#ia .status, #falar .status"), ["Na prévia, a leitura por IA é simulada.", "Pronto para ouvir · Na prévia, a fala é simulada."])
        self.assertEqual(self.account("#app .sync"), 0, "1.111.0: sem a linha «IA simulada na prévia» embaixo do título")

    def test_ia_sem_anexos_aparece_como_so_texto_e_a_escolha_fica_gravada(self):
        self.open_(base(bancos=BANKS))
        self.integrations()
        ia = ("(T.S.ia = { pronta: true, selecionada: '', entidades: [{ id: 'ai_task.ia_azul', nome: 'IA Azul', imagens: true },"
              " { id: 'ai_task.ia_texto', nome: 'IA Texto', imagens: false }] }, T.render(), true)")
        self.js(ia)
        # A IA de cada uso, como nos outros apps; a que não lê fotos não serve para ler fotos e PDFs
        self.assertEqual(self.text("#ia h2"), "IA")
        self.assertEqual(self.texts("#ia .form-field .lbl")[:3], ["Para conversar", "Para ler fotos e PDFs", "Para pesquisar na internet"])
        self.assertEqual(self.texts("#ai-incoming option"), ["Padrão do Home Assistant", "IA Azul", "IA Texto"])
        self.assertEqual(self.texts("#ai-photos option"), ["Igual à de conversar", "IA Azul", "IA Texto (só texto)"])
        self.assertEqual(self.js("[...document.querySelectorAll('#ai-photos option')].map(o => o.disabled)"), [False, False, True])
        self.assertEqual(self.texts("#ai-research option"), ["Igual à de conversar", "IA Azul", "IA Texto"])
        self.pg.select_option("#ai-incoming", "ai_task.ia_texto")
        self.wait()
        self.assertEqual(self.data()["ajustes"]["ia_entidade"], "ai_task.ia_texto")
        self.assertEqual(self.notice(), "IA para conversar escolhida")
        self.js(ia)  # trocar de IA busca o estado de novo
        self.pg.select_option("#ai-photos", "ai_task.ia_azul")
        self.wait()
        self.assertEqual(self.notice(), "IA para ler fotos e PDFs escolhida")
        self.js(ia)
        self.pg.select_option("#ai-research", "ai_task.ia_azul")
        self.wait()
        self.assertEqual(self.notice(), "IA para pesquisar na internet escolhida")
        a = self.data()["ajustes"]
        self.assertEqual((a["ia_entidade"], a["ia_fotos"], a["ia_pesquisa"]), ("ai_task.ia_texto", "ai_task.ia_azul", "ai_task.ia_azul"))

    def test_uso_da_ia_o_consumo_de_cada_ia_em_uso(self):
        """No fim do Uso da IA, uma linha para cada IA em uso (a de conversar, a de fotos e a de pesquisar), com o site do consumo e do saldo, como
        nos outros apps; Sem saber o provedor, nenhuma nota (T5), e os Últimos pedidos por último no cartão, depois das notas, como no CorrerIA."""
        self.open_(base(bancos=BANKS, ajustes={"ia_entidade": "ai_task.google_ai_task", "ia_fotos": "ai_task.claude_ai_task"}))
        self.integrations()
        ais = "[{ id: 'ai_task.google_ai_task', nome: 'Google AI Task', imagens: true }, { id: 'ai_task.claude_ai_task', nome: 'Claude AI Task', imagens: true }, { id: 'ai_task.casa', nome: 'IA da casa', imagens: true }]"
        self.js(f"(T.S.ia = {{ pronta: true, selecionada: '', entidades: {ais} }}, T.render(), true)")
        self.assertEqual(self.text("#uso-ia .panel-intro"), "Quantas vezes o GerencIA usou a IA, dia a dia.", "o mesmo texto dos outros apps")
        self.assertEqual(self.js("[...document.querySelectorAll('#uso-ia .usage-remark')].map(e => e.textContent.replace(/\\s+/g, ' ').trim())"), ["Gemini: veja o consumo e o limite no Google AI Studio, em Dashboard › Usage. O saldo fica em Billing.",
                                                           "Claude: veja o consumo e o custo no Claude Console. O saldo fica em Billing."])
        self.assertEqual(self.js("(d => [d.open, d.querySelector('summary').textContent.trim()])(document.querySelector('#uso-ia details.usage-where'))"),
                         [False, "Onde ver o consumo e o saldo"], "as notas numa dobra, fechada de início")
        self.assertEqual(self.js("[...document.querySelectorAll('#uso-ia .usage-remark a')].map(a => [a.textContent, a.href, a.target])"),
                         [["Google AI Studio", "https://aistudio.google.com/", "_blank"], ["Claude Console", "https://platform.claude.com/usage", "_blank"],
                          ["Billing", "https://platform.claude.com/settings/billing", "_blank"]])
        self.assertRegex(_cleaned(self.text("#uso-ia .usage-last summary")), r"^Últimos pedidos \(\d+\)$")
        # O histórico numa coluna (.usage-hist) e os Últimos pedidos na outra (.usage-cons)
        self.assertEqual(self.js("(d => [d.parentElement.className, d.parentElement.previousElementSibling.className, d.parentElement.previousElementSibling.lastElementChild.className, d.nextElementSibling])(document.querySelector('#uso-ia details.usage-last'))"),
                         ["usage-cons", "usage-hist", "usage-where", None], "os Últimos pedidos por último, depois das notas")
        # No computador, o cartão na largura toda, o histórico à esquerda e os Últimos pedidos à direita, abertos
        LAY = """(() => { const c = document.querySelector('#uso-ia'), g = c.parentElement.getBoundingClientRect(), b = c.getBoundingClientRect();
          const h = c.querySelector('.usage-hist').getBoundingClientRect(), u = c.querySelector('.usage-cons').getBoundingClientRect();
          return [Math.round(b.width - g.width), Math.round(u.left - h.right), Math.round(h.top - u.top), Math.abs(h.width - u.width) <= 1, c.querySelector('.usage-last').open]; })()"""
        self.assertFalse(self.js(LAY)[4], "no celular, os Últimos pedidos fechados, embaixo do histórico")
        self.pg.set_viewport_size({"width": 1366, "height": 860})
        try:
            self.js("(T.S.usoAberto = undefined, T.render(), true)")
            self.assertEqual(self.js(LAY), [0, 18, 0, True, True], "computador: o Uso da IA na largura toda, em duas colunas, os Últimos pedidos abertos")
            # O que nasce aberto não conta como aberto pela pessoa (na largura do celular, volta a começar fechado); o toque no título, sim
            self.pg.wait_for_timeout(120)
            self.assertTrue(self.js("T.S.usoAberto === undefined"))
            self.pg.click("#uso-ia .usage-last > summary")
            self.assertEqual(self.js("(T.render(), [T.S.usoAberto, document.querySelector('#uso-ia .usage-last').open])"), [False, False])
            self.pg.click("#uso-ia .usage-last > summary")
            self.assertEqual(self.js("(T.render(), [T.S.usoAberto, document.querySelector('#uso-ia .usage-last').open])"), [True, True])
        finally:
            self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT})
            self.js("(T.S.usoAberto = false, T.render(), true)")
        summary = self.js("""(s => { const i = s.querySelectorAll('svg'); return [getComputedStyle(s).display, i.length, i[1].innerHTML.includes('M12 7v5l3 2')]; })(document.querySelector('#uso-ia .usage-last summary'))""")
        self.assertEqual(summary, ["inline-flex", 2, True], "a seta e o relógio, como no CorrerIA")
        self.assertFalse(self.js("document.documentElement.scrollWidth > innerWidth"), "nada sai da tela")
        # na padrão do Home Assistant: com as IAs de lá de um provedor só, o dele; com mais de um, só onde fica
        self.js("(T.S.d.ajustes.ia_entidade = '', T.S.d.ajustes.ia_fotos = '', T.S.uso.recent = [], T.render(), true)")
        self.assertEqual(self.js("[...document.querySelectorAll('#uso-ia .usage-remark')].map(e => e.textContent.replace(/\\s+/g, ' ').trim())"), [], "sem saber o provedor, nenhuma nota (T5)")
        self.js("(T.S.ia.entidades = T.S.ia.entidades.slice(0, 1), T.render(), true)")
        self.assertEqual(len(self.js("[...document.querySelectorAll('#uso-ia .usage-remark')].map(e => e.textContent.replace(/\\s+/g, ' ').trim())")), 1)
        self.assertIn("Google AI Studio", " ".join(self.js("[...document.querySelectorAll('#uso-ia .usage-remark')].map(e => e.textContent.replace(/\\s+/g, ' ').trim())")))

    def test_claude_e_gemini_pelo_correria_nas_caixas_e_no_uso(self):
        """Com o CorrerIA ligado, o Claude e o Gemini de lá nas caixas de conversar e de fotos (não na de pesquisar com o CorrerIA antigo, que não
        busca na web: 1.173.0); a escolhida que saiu fica só com o nome, e o motivo no cartão; no Uso da IA, «Claude pelo CorrerIA», o custo e
        onde ver o consumo."""
        self.open_(base(bancos=BANKS, ajustes={"correria": True}))
        self.integrations()
        ais = ("[{ id: 'ai_task.ia_azul', nome: 'IA Azul', imagens: true }, { id: 'correria.claude', nome: 'Claude (pelo CorrerIA)', imagens: true, central: true },"
               " { id: 'correria.gemini', nome: 'Gemini (pelo CorrerIA)', imagens: true, central: true }]")
        self.js(f"(T.S.ia = {{ pronta: true, selecionada: '', entidades: {ais} }}, T.render(), true)")
        self.assertEqual(self.texts("#ai-incoming option"), ["Padrão do Home Assistant", "IA Azul", "Claude (pelo CorrerIA)", "Gemini (pelo CorrerIA)"])
        self.assertEqual(self.texts("#ai-photos option"), ["Igual à de conversar", "IA Azul", "Claude (pelo CorrerIA)", "Gemini (pelo CorrerIA)"])
        self.assertEqual(self.texts("#ai-research option"), ["Igual à de conversar", "IA Azul"])
        self.assertEqual(self.text("#ia .note-text"), "Para pesquisar, a IA precisa da busca na web ligada no Home Assistant.")
        self.pg.select_option("#ai-incoming", "correria.claude")
        self.wait()
        self.assertEqual(self.data()["ajustes"]["ia_entidade"], "correria.claude")
        # o Claude saiu do CorrerIA (ou a opção foi desligada): a caixa mostra a escolhida só pelo nome (o «(não encontrada)» cortava o nome a 390
        # px), e o cartão diz
        msg = "O Claude pelo CorrerIA não está mais disponível. Ligue em Mais › Configurações › Integrações › CorrerIA e confira as Chaves para os módulos no CorrerIA."
        self.js("(T.S.ia = { pronta: false, motivo: a, selecionada: 'correria.claude', entidades: [{ id: 'ai_task.ia_azul', nome: 'IA Azul', imagens: true }] }, T.render(), true)", msg)
        self.assertEqual(self.texts("#ai-incoming option"), ["Padrão do Home Assistant", "IA Azul", "Claude pelo CorrerIA"])
        # a do Home Assistant que saiu, nas três caixas: também só o nome (o porquê no alto do cartão: no visual central_e2e)
        self.js("(T.S.d.ajustes.ia_entidade = 'ai_task.ia_verde', T.S.d.ajustes.ia_fotos = 'ai_task.ia_roxa', T.S.d.ajustes.ia_pesquisa = 'ai_task.ia_lilas',"
                " T.S.ia = { pronta: false, motivo: 'A IA escolhida não está mais no Home Assistant.', selecionada: 'ai_task.ia_verde',"
                " entidades: [{ id: 'ai_task.ia_azul', nome: 'IA Azul', imagens: true }] }, T.render(), true)")
        self.assertEqual(self.texts("#ai-incoming option"), ["Padrão do Home Assistant", "IA Azul", "ia verde"])
        self.assertEqual(self.texts("#ai-photos option"), ["Igual à de conversar", "IA Azul", "ia roxa"])
        self.assertEqual(self.texts("#ai-research option"), ["Igual à de conversar", "IA Azul", "ia lilas"])
        self.js("(T.S.d.ajustes.ia_entidade = 'correria.claude', T.S.d.ajustes.ia_fotos = '', T.S.d.ajustes.ia_pesquisa = '', T.render(), true)")
        self.assertEqual(self.js("document.querySelector('#ai-incoming').value"), "correria.claude", "nunca outra no lugar")
        self.assertEqual(self.js("T.aiName('ai_task.que_saiu')"), "que saiu")  # o motivo no cartão: no visual central_e2e (a prévia diz outra coisa)
        # o Uso da IA: o nome, o custo da chamada e a nota do CorrerIA (sem as do Claude Console e do Google AI Studio)
        usage = {"today": {"calls": 2, "errors": 0, "quota": 0, "tokens": 1500}, "week": {"calls": 2, "kinds": {"ler": 2}}, "month": {"calls": 2},
               "days": [{"day": "2026-11-02", "calls": 2}],
               "recent": [{"at": "2026-11-02T09:00:00-03:00", "kind": "ler", "entity": "correria.claude", "result": "ok", "seconds": 3.1, "tokens": 1500, "images": 1, "custo_usd": 0.0042},
                          {"at": "2026-11-02T08:00:00-03:00", "kind": "chat", "entity": "correria.gemini", "result": "ok", "seconds": 1, "tokens": 900, "custo_usd": 0.25}]}
        self.js("(T.S.uso = a, T.S.usoEm = Date.now(), T.render(), true)", usage)
        self.click("#uso-ia .usage-last summary")
        last = [_cleaned(x) for x in self.texts("#uso-ia .usage-last ul li")]
        self.assertIn("Claude pelo CorrerIA", last[0])
        self.assertIn("1 anexo · US$ 0,0042 ·", last[0])
        self.assertIn("Gemini pelo CorrerIA", last[1])
        self.assertIn("· US$ 0,25 ·", last[1])
        self.assertEqual(self.js("[...document.querySelectorAll('#uso-ia .usage-remark')].map(e => e.textContent.replace(/\\s+/g, ' ').trim())"), ["Claude, Gemini e ChatGPT pelo CorrerIA: o consumo e o custo ficam no Uso da IA do CorrerIA; o limite de cada módulo, em Chaves para os módulos."])
        # Todas as IAs em uso pelo CorrerIA, só a nota dele, mesmo com um pedido de antes ao Gemini do Home Assistant
        self.js("(T.S.uso.recent.push({ at: '2026-11-01T08:00:00-03:00', kind: 'chat', entity: 'ai_task.google_ai_task', result: 'ok', seconds: 1, tokens: 500 }), T.render(), true)")
        self.assertTrue(self.js("document.querySelector('#uso-ia details.usage-last').open"), "a tela se desenha de novo: os Últimos pedidos abertos continuam abertos (como no CorrerIA)")
        self.assertEqual(self.js("[...document.querySelectorAll('#uso-ia .usage-remark')].map(e => e.textContent.replace(/\\s+/g, ' ').trim())"), ["Claude, Gemini e ChatGPT pelo CorrerIA: o consumo e o custo ficam no Uso da IA do CorrerIA; o limite de cada módulo, em Chaves para os módulos."])
        self.js("(T.S.d.ajustes.ia_pesquisa = 'ai_task.ia_azul', T.render(), true)")
        self.assertEqual(self.js("[...document.querySelectorAll('#uso-ia .usage-remark')].map(e => e.textContent.replace(/\\s+/g, ' ').trim())"), ["Claude, Gemini e ChatGPT pelo CorrerIA: o consumo e o custo ficam no Uso da IA do CorrerIA; o limite de cada módulo, em Chaves para os módulos.", "Gemini: veja o consumo e o limite no Google AI Studio, em Dashboard › Usage. O saldo fica em Billing."], "a de pesquisar pelo Home Assistant: o Gemini de antes conta")
        self.js("(T.S.d.ajustes.ia_pesquisa = '', T.S.d.ajustes.ia_entidade = 'ai_task.google_ai_task', T.render(), true)")
        self.assertEqual(len(self.js("[...document.querySelectorAll('#uso-ia .usage-remark')].map(e => e.textContent.replace(/\\s+/g, ' ').trim())")), 2, "com uma do Home Assistant também, a nota dela")
        self.assertFalse(self.js("document.documentElement.scrollWidth > innerWidth"), "nada sai da tela")

    def test_1_173_0_pesquisar_na_internet_pelo_correria(self):
        """Com o CorrerIA que pesquisa (o pesquisar das entidades, do central.json), o Claude e o Gemini de lá também na caixa Para pesquisar na
        internet, com o mesmo nome das outras caixas; sem ele, fora, e a escolhida que saiu fica só com o nome."""
        self.open_(base(bancos=BANKS, ajustes={"correria": True}))
        self.integrations()
        ais = lambda p: ("[{ id: 'ai_task.ia_azul', nome: 'IA Azul', imagens: true },"
                         f" {{ id: 'correria.claude', nome: 'Claude pelo CorrerIA', imagens: true, central: true{p} }},"
                         f" {{ id: 'correria.gemini', nome: 'Gemini pelo CorrerIA', imagens: true, central: true{p} }}]")
        self.js(f"(T.S.ia = {{ pronta: true, selecionada: '', entidades: {ais(', pesquisar: true')} }}, T.render(), true)")
        every_one = ["IA Azul", "Claude pelo CorrerIA", "Gemini pelo CorrerIA"]
        self.assertEqual(self.texts("#ai-research option"), ["Igual à de conversar"] + every_one)
        self.assertEqual(self.texts("#ai-incoming option")[1:], every_one, "o mesmo nome nas três caixas")
        self.assertEqual(self.texts("#ai-photos option")[1:], every_one)
        self.assertEqual(self.text("#ia .note-text"), "Para pesquisar, as IAs do Home Assistant precisam da busca na web ligada lá.")
        self.pg.select_option("#ai-research", "correria.gemini")
        self.wait()
        self.assertEqual((self.data()["ajustes"]["ia_pesquisa"], self.notice()), ("correria.gemini", "IA para pesquisar na internet escolhida"))
        # o CorrerIA antigo (sem o pesquisar): os dois fora da caixa de pesquisar e a escolhida só com o nome (o motivo no alto
        # do cartão vem do ia_status: no test_central_ai)
        msg = "O Gemini pelo CorrerIA não está mais disponível. Ligue em Mais › Configurações › Integrações › CorrerIA e confira as Chaves para os módulos no CorrerIA."
        self.js(f"(T.S.ia = {{ pronta: false, motivo: a, selecionada: '', entidades: {ais('')} }}, T.render(), true)", msg)
        self.assertEqual(self.texts("#ai-research option"), ["Igual à de conversar", "IA Azul", "Gemini pelo CorrerIA"])
        self.assertEqual(self.js("document.querySelector('#ai-research').value"), "correria.gemini", "nunca outra no lugar")
        self.assertEqual(self.texts("#ai-incoming option")[1:], every_one, "nas outras caixas, como antes")
        self.assertEqual(self.text("#ia .note-text"), "Para pesquisar, a IA precisa da busca na web ligada no Home Assistant.")
        self.assertFalse(self.js("document.documentElement.scrollWidth > innerWidth"), "nada sai da tela")

    def test_ligar_o_correria_le_a_ia_de_novo(self):
        """Ligar ou desligar o CorrerIA busca as IAs de novo (o Claude e o Gemini de lá vêm e vão)."""
        self.open_(base(bancos=BANKS))
        self.integrations()
        self.js("(T.S.ia = { pronta: true, selecionada: '', entidades: [] }, true)")
        self.click('#correria [data-a="ajuste"][data-k="correria"]')
        self.wait()
        self.assertTrue(self.data()["ajustes"]["correria"])
        self.assertIsNone(self.js("T.S.ia"), "a IA é lida de novo")

    def test_o_tesouro_direto_abre_num_toque(self):
        """Onde a tela fala de um site, o nome abre o site."""
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "invest"})
        self.assertEqual(self.js("[...document.querySelectorAll('#oportunidades .panel-intro a')].map(a => [a.textContent, a.href, a.target])"),
                         [["Tesouro Direto", "https://www.tesourodireto.com.br/", "_blank"]])

    def test_uso_da_ia_organizado_como_o_do_correria(self):
        """As partes na ordem do CorrerIA, cada uma com o título dela e o seu vão; o custo em quadros e a lista do mês por tipo em linhas."""
        import os, tempfile
        self.open_(base(bancos=BANKS))
        self.integrations()
        usage = {"today": {"calls": 3, "errors": 0, "quota": 0, "tokens": 1500, "custo_usd": 0.004},
               "week": {"calls": 5, "kinds": {"ler": 4, "chat": 1}, "custo_usd": 0.09},
               "month": {"calls": 40, "tokens": 12500, "custo_usd": 0.25,
                         "custo_tipos": {"chat": {"usd": 0.004, "tokens": 1900}, "ler": {"usd": 0.246, "tokens": 27300}}},
               "days": [{"day": f"2026-11-0{d}", "calls": d % 4} for d in range(1, 8)],
               "recent": [{"at": "2026-11-07T09:00:00-03:00", "kind": "ler", "entity": "ai_task.google_ai_task", "result": "ok", "seconds": 2, "tokens": 800}]}
        # usoSel: o dia que um teste de antes, na mesma página, tenha escolhido
        self.js("(T.S.d.ajustes.ia_entidade = 'ai_task.google_ai_task', T.S.uso = a, T.S.usoSel = null, T.S.usoEm = Date.now(), T.render(), true)", usage)
        parts = self.js("""[...document.querySelectorAll('#uso-ia :is(.usage-tiles, .usage-chart, .usage-day-count, .usage-cap, .usage-sec, .usage-kinds, .usage-grouping, .usage-cost, .usage-where, .usage-last)')]
          .map(e => e.classList[0] === 'usage-sec' ? e.textContent.trim().slice(0, 12) : e.classList.contains('usage-grouping') ? 'usage-grouping' : e.classList[0])""")
        # Sem o Em 7 dias; o Agrupar por antes da lista do custo
        self.assertEqual(parts, ["usage-tiles", "usage-chart", "usage-day-count", "Custo pelo C", "usage-tiles", "usage-grouping", "usage-cost",
                                  "usage-where", "usage-last"])
        self.assertEqual(self.js("[...document.querySelectorAll('#uso-ia .usage-tile.money-tile')].map(t => t.innerText.replace(/\\s+/g, ' ').trim())"),
                         ["Hoje US$ 0 menos de 1 centavo", "7 dias US$ 0,09", "Este mês US$ 0,25"])
        # O nome do quadro como se escreve, em 13px cinza, sem as maiúsculas espaçadas
        self.assertEqual(self.js("(s => [s.textTransform, s.letterSpacing, s.fontSize, s.fontWeight])(getComputedStyle(document.querySelector('#uso-ia .usage-tile .uk')))"), ["none", "normal", "13px", "400"])
        rows = [_cleaned(x) for x in self.texts("#uso-ia .usage-cost li")]
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[0].endswith("US$ 0,25 27 mil tokens") and rows[1].endswith("menos de US$ 0,01 2 mil tokens"), rows)
        self.assertEqual(self.texts("#uso-ia .usage-cost li b"), ["GerencIA: Ler arquivo com IA", "GerencIA: Conversa por chat"])
        gaps = self.js("""(() => { const q = s => document.querySelector(s), cs = s => getComputedStyle(q(s)), secs = document.querySelectorAll('#uso-ia .usage-sec');
          return [cs('#uso-ia .usage-sec').marginTop, cs('#uso-ia .usage-sec').marginBottom, cs('#uso-ia .usage-sec').fontWeight, !!q('#uso-ia .usage-sec svg'),
                  cs('#uso-ia .usage-tile.money-tile .v').fontSize, cs('#uso-ia .usage-tile.money-tile .v').whiteSpace, cs('#uso-ia .usage-last').marginTop,
                  getComputedStyle(q('#uso-ia .usage-cost li')).display, getComputedStyle(q('#uso-ia .usage-cost li')).paddingTop]; })()""")
        self.assertEqual(gaps, ["16px", "8px", "600", True, "20px", "nowrap", "10px", "grid", "8px"])
        # Tipo e IA, Tipo e IA; com a IA de cada pedido e quantos pedidos
        self.assertEqual(self.texts("#uso-ia .usage-grouping .grouping-seg button"), ["Tipo e IA", "Tipo", "IA"])
        self.js("""(T.S.uso.month.custo_tipos = { ler: { usd: 0.3, tokens: 30000, chamadas: 5, ias: { claude: { usd: 0.2, tokens: 20000, chamadas: 3 }, gemini: { usd: 0.1, tokens: 10000, chamadas: 2 } } },
          chat: { usd: 0.05, tokens: 5000, chamadas: 2, ias: { gemini: { usd: 0.04, tokens: 4000, chamadas: 1 } } } }, T.render(), true)""")
        self.assertEqual(self.texts("#uso-ia .usage-cost li b"), ["GerencIA: Ler arquivo com IA (Claude)", "GerencIA: Ler arquivo com IA (Gemini)", "GerencIA: Conversa por chat (Gemini)", "GerencIA: Conversa por chat"])
        self.assertEqual(_cleaned(self.texts("#uso-ia .usage-cost li .t")[0]), "20 mil tokens · 3 pedidos")
        self.click('#uso-ia [data-a="uso-por"][data-v="ia"]')
        self.assertEqual(self.texts("#uso-ia .usage-cost li b"), ["Claude pelo CorrerIA", "Gemini pelo CorrerIA", "IA não anotada"])
        self.assertEqual(_cleaned(self.texts("#uso-ia .usage-cost li .t")[1]), "14 mil tokens · 3 pedidos", "o Gemini dos dois tipos somado")
        self.click('#uso-ia [data-a="uso-por"][data-v="tipo"]')
        self.assertEqual(self.texts("#uso-ia .usage-cost li b"), ["GerencIA: Ler arquivo com IA", "GerencIA: Conversa por chat"])
        self.assertEqual(self.js("JSON.parse(localStorage.getItem('gerencia.agrupar') || '{}').uso"), "tipo", "o aparelho lembra")
        self.click('#uso-ia .usage-grouping .grouping-l')
        self.assertEqual(_cleaned(self.text("#uso-ia .usage-grouping .grouping-val")), "· Tipo", "fechado, o escolhido ao lado")
        self.assertEqual(self.account("#uso-ia .usage-grouping .grouping-seg"), 0)
        self.click('#uso-ia .usage-grouping .grouping-l')
        self.click('#uso-ia [data-a="uso-por"][data-v="linha"]')
        # Sem a nota, nem com o mês dos preços
        self.js("(T.S.uso.month.precos_de = '2026-11', T.render(), true)")
        self.assertEqual(self.js("document.querySelectorAll('#uso-ia .custo-nota').length"), 0)
        self.assertNotIn("estima o custo", self.text("#uso-ia"))
        self.pg.set_viewport_size({"width": 390, "height": 1400})
        try:
            self.pg.locator("#uso-ia").screenshot(path=os.path.join(os.environ.get("GERENCIA_SHOTS") or tempfile.gettempdir(), "uso-ia-390.png"))
        finally:
            self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT})

    def test_uso_da_ia_sem_dados_com_erro_e_sem_cota(self):
        self.open_(base(bancos=BANKS))
        self.integrations()
        self.js("(T.S.uso = { today: null, days: [] }, T.S.usoEm = Date.now(), T.render(), true)")
        self.assertEqual(self.text("#uso-ia .status"), "Sem dados de uso ainda.")
        usage = {"today": {"calls": 3, "errors": 1, "quota": 0, "tokens": 900},
               "week": {"calls": 5, "errors": 0, "quota": 2, "tokens": 1500, "kinds": {}},
               "month": {"calls": 9, "errors": 0, "quota": 1, "tokens": 2700},
               "days": [{"day": "2026-11-01", "calls": 2, "errors": 1, "quota": 1}, {"day": "2026-11-02", "calls": 3, "errors": 1, "quota": 0}],
               "recent": [{"at": "2026-11-02T09:00:00-03:00", "kind": "outro_tipo", "entity": "ai_task.ia_da_casa", "result": "falhou",
                           "seconds": 2.5, "tokens": 800, "images": 2, "error": "A IA não respondeu a tempo."}]}
        self.js("(T.S.uso = a, T.S.usoEm = Date.now(), T.render(), true)", usage)
        tiles = self.js("[...document.querySelectorAll('#uso-ia .usage-tile')].map(t => [t.querySelector('.uk').textContent, t.querySelector('.v').textContent, t.querySelector('.s').textContent])")
        self.assertEqual(tiles, [["Hoje", "3", "1 com erro"], ["7 dias", "5", "2 recusados pelo limite"], ["Este mês", "9", "1 recusado pelo limite"]])
        self.assertEqual(self.account("#uso-ia .usage-cap"), 0, "o de hoje já está no quadrinho Hoje")
        self.assertEqual(self.js("document.querySelector('#uso-ia .usage-chart').getAttribute('aria-label')"), "Pedidos à IA nos últimos 7 dias")
        self.click('#uso-ia [data-a="uso-dia"][data-v="2026-11-01"]')
        self.assertEqual(_cleaned(self.text("#uso-ia .usage-cap")), "Dom, 01/11: 2 pedidos, 1 com erro, 1 recusado pelo limite.")
        self.assertEqual(self.account("#uso-ia .usage-kinds"), 0, "1.184.0: sem o Em 7 dias")
        self.click("#uso-ia .usage-last summary")  # abre os Últimos pedidos
        last = _cleaned(self.text("#uso-ia .usage-last ul li"))
        self.assertTrue(last.startswith("outro_tipo"), last)
        self.assertIn("2,5 s", last)
        self.assertIn("2 anexos", last)
        self.assertIn("A IA não respondeu a tempo.", last)
        self.js("(T.S.uso.recent = [], T.render(), true)")
        self.assertEqual(_cleaned(self.text("#uso-ia .usage-last summary")), "Últimos pedidos")
        self.assertEqual(self.js("document.querySelector('#uso-ia .usage-last li').textContent"), "Nenhum pedido.")

    def test_sem_o_em_7_dias(self):
        """Sem a lista dos tipos da semana."""
        self.open_(base(bancos=BANKS))
        self.integrations()
        self.assertEqual(self.account("#uso-ia .usage-kinds"), 0)
        self.assertNotIn("Em 7 dias", self.text("#uso-ia"))


class TestCheckFields(AIScreen):
    """Em Conferir lançamentos, a categoria e a conta de cada linha com 50 px (tinham 33), uma embaixo da outra no celular, e a conta com o tipo
    primeiro, que era o que o campo cortava."""

    def fields(self):
        return self.js("[...document.querySelectorAll('#sheets .ai-item-x select')].map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map(Math.round); })")

    def test_o_tipo_primeiro_e_os_campos_inteiros(self):
        self.open_(base(bancos=BANKS))
        self.read([dict(FAIR, cartao=True, banco="Banco Azul"), dict(PIX, situacao="pendente")])
        names = self.js("[...document.querySelector('#sheets [data-iai=\"contasel\"]').options].map(o => o.textContent)")
        self.assertEqual(names[:3], ["Sem conta", "Débito · Banco Azul · Ana", "Crédito · Banco Azul · Ana"])
        self.assertIn("Banco Verde · Ana", names, "sem cartão, só o nome")
        cat, account, *_ = self.fields()
        self.assertEqual((cat[3], account[3], cat[2]), (50, 50, account[2]))
        self.assertGreaterEqual(account[1], cat[1] + 50 + 8, "no celular, a conta embaixo da categoria")
        self.assertEqual(self.js("""[...document.querySelectorAll('#sheets [data-iai="contasel"]')].map(s => { const c = document.createElement('canvas').getContext('2d'), e = getComputedStyle(s); c.font = e.fontWeight + ' ' + e.fontSize + ' ' + e.fontFamily;
            return c.measureText(s.selectedOptions[0].textContent).width < s.clientWidth - 40; })"""), [True, True], "o nome da conta cabe no campo")
        self.pg.set_viewport_size({"width": 900, "height": 900})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
        cat, account, *_ = self.fields()
        self.assertEqual((cat[1], cat[2], cat[3]), (account[1], account[2], account[3]), "na tela larga, lado a lado")
        self.assertGreater(account[0], cat[0] + cat[2])

    def test_a_pagar_na_linha_da_data(self):
        self.open_(base(bancos=BANKS))
        self.read([dict(FAIR, situacao="pendente")])
        self.assertEqual(self.text("#sheets .ai-item-t > span"), "01/11 · a pagar", "o «·» não fica sozinho no fim da linha")
        self.assertEqual(self.js("(e => e.getClientRects().length)(document.querySelector('#sheets .ai-item-t > span > .ai-pending'))"), 1)

    def test_o_credito_escolhido_vai_para_a_fatura(self):
        self.open_(base(bancos=BANKS))
        self.read([FAIR])
        self.pg.locator('#sheets [data-iai="contasel"]').first.select_option(label="Crédito · Banco Azul · Ana")
        self.wait()
        self.save_ai()
        self.assertEqual([(x["conta"], x["cartao"]) for x in self.data()["lancamentos"]], [("k-ana", True)])


if __name__ == "__main__":
    unittest.main()
