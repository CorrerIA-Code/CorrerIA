"""Tela: faturas por e-mail. O aviso no Início, a conferência do que a IA leu, o PDF com senha, ler de novo e
ignorar; o cartão em Mais › Configurações › Integrações (conta de e-mail, De quem, Recebidos) e o aviso no celular em
Opções. A lista de e-mails vem da api da prévia (T.api._emails), com faturas e remetentes inventados."""
import unittest

from tests.screen_base import Screen, base, BANKS

NO_ANIMATION = "*, *::before, *::after { transition: none !important; animation: none !important; }"


def entry(desc, value, cat="c-mercado", day="2026-11-01", kind="despesa"):
    return {"tipo": kind, "descricao": desc, "valor": value, "data": day, "categoria": cat, "parcela_atual": 0, "parcelas_total": 0,
            "cartao": True, "banco": "Banco Azul", "situacao": "", "confianca": "alta"}


def email(n, state, src="Banco Azul", subject=None, **more):
    it = {"id": f"e0000000000{n}", "de": src, "endereco": "fatura@" + src.lower().replace(" ", "") + ".com.br", "assunto": subject or f"Fatura {n}",
          "arquivo": f"fatura-{n}.pdf", "data": "2026-11-01T08:00:00", "recebido_em": "2026-11-01T08:00:05", "estado": state, "erro": ""}
    if state == "conferir":
        it["resultado"] = {"lancamentos": [entry("Mercado Bom", 123.45), entry("Farmácia Sol", 45.9, "c-saude", "2026-11-02")], "investimentos": []}
    it.update(more)
    return it


INTEG = {"tab": "mais", "maisTela": "config", "maisAba": "integracoes"}


class EmailScreen(Screen):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.pg.add_style_tag(content=NO_ANIMATION)
        cls.pg.set_default_timeout(5000)

    def open_with(self, items=(), ui=None, **aj):
        """Abre com a opção ligada (e estes ajustes) e estes e-mails na api da prévia."""
        settings = dict({"email": True, "email_de": []}, **aj)
        self.js("(T.api._emails = a, T.S.emails = undefined, T.S.emailsPedido = null, clearTimeout(T.S.emailsTimer), true)", list(items))
        self.open_(base(bancos=BANKS, lancamentos=[{"id": "l1", "tipo": "despesa", "descricao": "Feira", "valor": 10, "data": "2026-11-01", "categoria": "c-mercado", "pago": True}],
                        ajustes=settings), ui=ui)
        self.js("T.loadEmails()")
        self.wait()

    def replace_api(self, name, js_body):
        """Troca uma função da api por uma falsa (JavaScript) até o fim do teste (trocar de novo vale a última)."""
        first = self.js("!(window.__api0 && a in window.__api0)", name)
        self.js("(window.__api0 = window.__api0 || {}, (a[0] in window.__api0) || (window.__api0[a[0]] = T.api[a[0]]), "
                "T.api[a[0]] = new Function('return (' + a[1] + ')')(), true)", [name, js_body])
        if first:
            self.addCleanup(lambda: self.js("(T.api[a] = window.__api0[a], delete window.__api0[a], true)", name))

    def notices(self):
        return self.js("[...document.querySelectorAll('[data-a=\"email-abrir\"]')].map(b => [b.querySelector('.op-t b').textContent, b.querySelector('.op-t span').textContent, (b.querySelector('.op-n') || {}).textContent || ''])")

    def states(self):
        return self.js("T.api._emails.map(x => x.estado)")


# ---------------------------------------------------------------------------------------------------------------
class TestNoticeAtStart(EmailScreen):
    def test_cada_fatura_pendente_aparece_nos_avisos(self):
        self.open_with([email(1, "conferir"), email(2, "senha", "Banco Verde"), email(3, "lendo", "Banco Lua"), email(4, "erro", "Banco Sol", erro="Sem resposta do Home Assistant."),
                        email(5, "fora", "Loja"), email(6, "feito"), email(7, "ignorado")])
        self.assertEqual(self.notices(), [["Fatura Banco Azul", "Por e-mail · 2 lançamentos", "R$ 169"],
                                         ["Fatura Banco Verde", "Por e-mail · o PDF tem senha", ""],
                                         ["Fatura Banco Lua", "Por e-mail · lendo com IA…", ""],
                                         ["Fatura Banco Sol", "Por e-mail · Sem resposta do Home Assistant.", ""]])
        self.assertTrue(self.js("document.querySelector('[data-a=\"email-abrir\"][data-v=\"e00000000003\"]').disabled"), "lendo: ainda não dá para abrir")
        self.assertEqual(self.js("document.querySelector('.rot-t') && [...document.querySelectorAll('.rot-t')].map(e => e.textContent).includes('Avisos')"), True)

    def test_foto_do_whatsapp_tambem_aparece(self):
        """O CorrerIA: uma foto ou PDF lido pelo WhatsApp fica para conferir no Início, mesmo com o e-mail desligado."""
        zap = email(8, "conferir", "Ana", subject="", origem="whatsapp", endereco="", arquivo="Foto")
        self.open_with([zap, email(1, "conferir")], email=False, correria=True)
        self.assertEqual(self.notices(), [["Enviado por Ana", "Pelo WhatsApp · 2 lançamentos", "R$ 169"]], "a fatura do e-mail não (e-mail desligado)")
        self.click('[data-a="email-abrir"]')
        self.assertEqual(self.sheet(), "Conferir lançamentos")
        self.assertEqual(self.texts("#sheets .dialog-footer .btn")[0], "Ignorar")
        self.click('#sheets [data-a="email-ignorar"]')
        self.assertEqual(self.states()[0], "ignorado")
        self.open_with([zap], email=False, correria=False)
        self.assertEqual(self.notices(), [], "sem o CorrerIA e sem o e-mail, nada")

    def test_foto_do_whatsapp_fora_dos_recebidos_do_email(self):
        zap = email(8, "fora", "Ana", origem="whatsapp", endereco="")
        self.open_with([zap, email(1, "conferir")], ui=INTEG, correria=True)
        self.assertEqual(self.js("[...document.querySelectorAll('#email .email-l b')].map(b => b.textContent)"), ["Banco Azul"])

    def test_some_com_a_opcao_ou_a_ia_desligada(self):
        self.open_with([email(1, "conferir")], email=False)
        self.assertEqual(self.notices(), [])
        self.open_with([email(1, "conferir")], ia=False)
        self.assertEqual(self.notices(), [])

    def test_lendo_olha_de_novo_sozinho(self):
        self.open_with([email(1, "lendo")])
        self.assertTrue(self.js("!!T.S.emailsTimer"))
        self.js("(T.api._emails[0] = a, true)", email(1, "conferir"))
        self.pg.wait_for_function("() => document.querySelector('[data-a=\"email-abrir\"]') && !document.querySelector('[data-a=\"email-abrir\"]').disabled", timeout=8000)
        self.assertEqual(self.notices()[0][1], "Por e-mail · 2 lançamentos")


class TestCheck(EmailScreen):
    def test_tocar_abre_a_conferencia_com_o_que_a_ia_leu(self):
        self.open_with([email(1, "conferir")])
        self.click('[data-a="email-abrir"]')
        self.assertEqual(self.sheet(), "Conferir lançamentos")
        self.assertEqual(self.texts("#sheets .ai-item-t b"), ["Mercado Bom", "Farmácia Sol"])
        self.assertEqual(self.texts("#sheets .dialog-footer .btn"), ["Ignorar", "Adicionar 2 · −R$ 169"])

    def test_lancar_grava_e_marca_a_fatura_como_lancada(self):
        self.open_with([email(1, "conferir")])
        self.click('[data-a="email-abrir"]')
        self.click('#sheets [data-a="ia-salvar"]')
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.TOP_SHEET")
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.api._emails[0].estado === 'feito'")
        self.wait()
        self.assertEqual(sorted(l["descricao"] for l in self.data()["lancamentos"]), ["Farmácia Sol", "Feira", "Mercado Bom"])
        self.assertEqual(self.js("T.S.ui.tab"), "caixa", "vai para o Caixa, como a leitura por IA")
        self.go_to("inicio")
        self.assertEqual(self.notices(), [], "o aviso some")

    def test_lancar_parte_deixa_o_resto_para_conferir(self):
        """A fatura fica para conferir até lançar todas as linhas; o Ignorar encerra o resto."""
        self.open_with([email(1, "conferir")])
        self.click('[data-a="email-abrir"]')
        self.click('#sheets [data-a="ia-marca"][data-i="1"]')
        self.assertEqual(self.texts("#sheets .dialog-footer .btn"), ["Ignorar", "Adicionar 1 · −R$ 123"])
        self.click('#sheets [data-a="ia-salvar"]')
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.TOP_SHEET")
        self.pg.wait_for_function("() => (window.GERENCIA_TESTE.api._emails[0].resultado || {lancamentos: []}).lancamentos.length === 1")
        self.wait()
        self.assertEqual(self.states(), ["conferir"])
        self.assertIn("Mercado Bom", [l["descricao"] for l in self.data()["lancamentos"]])
        self.go_to("inicio")
        self.assertEqual(self.notices()[0][1], "Por e-mail · 1 lançamento", "o aviso continua, só com o que falta")
        self.click('[data-a="email-abrir"]')
        self.assertEqual(self.texts("#sheets .ai-item-t b"), ["Farmácia Sol"])
        self.go_back()
        self.click('[data-a="email-abrir"]')
        self.click('#sheets [data-a="ia-salvar"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.api._emails[0].estado === 'feito'")
        self.assertEqual(sorted(l["descricao"] for l in self.data()["lancamentos"]), ["Farmácia Sol", "Feira", "Mercado Bom"])
        self.assertNotIn('"_k"', __import__("json").dumps(self.data()), "o número da linha não vai para os dados")

    def test_ignorar_fecha_sem_lancar(self):
        self.open_with([email(1, "conferir")])
        self.click('[data-a="email-abrir"]')
        self.click('#sheets [data-a="email-ignorar"]')
        self.assertEqual(self.notice(), "Fatura ignorada")
        self.assertEqual((self.levels_list(), self.states()), (0, ["ignorado"]))
        self.assertEqual([l["descricao"] for l in self.data()["lancamentos"]], ["Feira"])
        self.assertEqual(self.notices(), [])

    def test_voltar_do_celular_fecha_e_a_fatura_continua_esperando(self):
        self.open_with([email(1, "conferir")])
        self.click('[data-a="email-abrir"]')
        self.go_back()
        self.assertEqual((self.levels_list(), self.states()), (0, ["conferir"]))
        self.assertEqual(len(self.notices()), 1)

    def test_erro_le_de_novo(self):
        self.open_with([email(1, "erro", erro="Sem resposta do Home Assistant.")])
        self.click('[data-a="email-abrir"]')
        self.assertEqual(self.notice(), "Lendo de novo")
        self.assertEqual(self.states(), ["lendo"])
        self.assertEqual(self.levels_list(), 0, "não abre janela")
        self.assertEqual(self.notices()[0][1], "Por e-mail · lendo com IA…")


class TestPassword(EmailScreen):
    PDF = "data:application/pdf;base64,JVBERi0xLjQKJSBmYXR1cmEgaW52ZW50YWRhCiUlRU9GCg=="

    NO_PASSWORD = ("async c => { window.__ped.push(c); if (!c.senha) throw Object.assign(new Error('Nenhuma das senhas cadastradas abre este PDF.'), "
                 "{ codigo: 'senha_pdf' }); return { lancamentos: [{ tipo: 'despesa', descricao: 'Posto Bom', valor: 80, data: '2026-11-01', "
                 "categoria: 'c-transporte', cartao: true }], investimentos: [] }; }")

    def test_tenta_as_senhas_cadastradas_e_so_entao_pede_a_senha(self):
        self.open_with([email(2, "senha", "Banco Verde", erro="Este PDF tem senha.")])
        self.replace_api("emailPdf", "async id => ({ b64: '" + self.PDF + "', nome: 'fatura-2.pdf' })")
        self.js("(window.__ped = [], true)")
        self.replace_api("aiRead", self.NO_PASSWORD)
        self.click('[data-a="email-abrir"]')
        self.pg.wait_for_selector("#ai-password")
        self.assertEqual(self.sheet(), "Escolher fotos ou PDF", "só o arquivo, sem as outras opções")
        self.assertEqual(self.text("#sheets .ai-prev b"), "fatura-2.pdf")
        self.assertEqual(self.text("#sheets .msg-error"), "Nenhuma das senhas cadastradas abre este PDF.")
        self.pg.wait_for_function("document.activeElement && document.activeElement.id === 'ai-password'")
        self.assertEqual([("senha" in p, p["anexo"]["b64"]) for p in self.js("window.__ped")], [(False, self.PDF)], "primeiro sem digitar nada")

    def test_uma_senha_cadastrada_abre_direto(self):
        # a senha entrou depois que o e-mail chegou (digitada em outra fatura): abre sem pedir
        self.open_with([email(2, "senha", "Banco Verde", erro="Este PDF tem senha.")])
        self.replace_api("emailPdf", "async id => ({ b64: '" + self.PDF + "', nome: 'fatura-2.pdf' })")
        self.replace_api("aiRead", "async c => ({ lancamentos: [{ tipo: 'despesa', descricao: 'Posto Bom', valor: 80, data: '2026-11-01', categoria: 'c-transporte' }], investimentos: [] })")
        self.click('[data-a="email-abrir"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.AIS && window.GERENCIA_TESTE.AIS.etapa === 'revisao'")
        self.assertEqual(self.sheet(), "Conferir lançamentos")
        self.assertEqual(self.account("#ai-password"), 0)

    def test_com_a_senha_le_e_ao_lancar_marca_a_fatura(self):
        self.open_with([email(2, "senha", "Banco Verde")])
        self.replace_api("emailPdf", "async id => ({ b64: '" + self.PDF + "', nome: 'fatura-2.pdf' })")
        self.js("(window.__ped = [], true)")
        self.replace_api("aiRead", self.NO_PASSWORD)
        self.click('[data-a="email-abrir"]')
        self.pg.wait_for_selector("#ai-password")
        self.fill_in("#ai-password", "12345")
        self.click('#sheets [data-a="ia-ler"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.AIS && window.GERENCIA_TESTE.AIS.etapa === 'revisao'")
        p = self.js("window.__ped[1]")
        self.assertEqual((p["senha"], p["guardar_senha"], p["nome_arquivo"], p["anexo"]["b64"]), ("12345", True, "fatura-2.pdf", self.PDF))
        self.assertEqual(self.texts("#sheets .dialog-footer .btn")[0], "Ignorar")
        self.click('#sheets [data-a="ia-salvar"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.api._emails[0].estado === 'feito'")

    def test_pdf_que_sumiu(self):
        self.open_with([email(2, "senha", "Banco Verde")])
        self.click('[data-a="email-abrir"]')  # a prévia não tem o PDF
        self.pg.wait_for_function("() => (document.querySelector('#sheets .msg-error') || {}).textContent === 'Na prévia não há PDF.'")
        self.assertEqual(self.account("#ai-password"), 0)


# ---------------------------------------------------------------------------------------------------------------
class TestIntegrationsCard(EmailScreen):
    def card(self):
        return self.text("#email")

    def test_comeca_desligado_e_ligar_mostra_a_conta(self):
        self.open_with([], ui=INTEG, email=False)
        self.assertEqual(self.text("#email h2"), "Faturas por e-mail")
        self.assertIn("A IA lê as faturas em PDF que chegam no e-mail e deixa para você conferir no Agora.", self.card())  # O que faz, sem «Desligado»
        self.assertEqual(self.account("#email-from"), 0)
        self.click('#email [data-a="ajuste"][data-k="email"]')
        self.assertTrue(self.data()["ajustes"]["email"])
        self.pg.wait_for_selector("#email .status")
        self.assertEqual(self.text("#email .status"), "ana@exemplo.com")
        self.assertIn("Recebendo os e-mails pelo Home Assistant.", self.card())
        self.assertIn("Sem nenhum, os e-mails com PDF e “fatura”, “boleto”, “recibo” ou “assinatura” no assunto.", self.card())

    def test_some_sem_a_ia(self):
        self.open_with([], ui=INTEG, ia=False)
        self.assertEqual(self.account("#email"), 0)

    def test_sem_conta_de_email_explica_o_que_fazer(self):
        self.open_with([], ui=INTEG)
        self.replace_api("emails", "async () => ({ ligado: true, conectada: true, contas: [], itens: [] })")
        self.js("(T.S.emails = undefined, T.render(), T.loadEmails())")
        self.wait()
        self.assertEqual(self.text("#email .status"), "Nenhuma conta de e-mail no Home Assistant. Adicione a integração IMAP: no Gmail, imap.gmail.com, porta 993, com uma senha de app.")

    def test_conta_com_erro_e_sem_resposta(self):
        self.open_with([], ui=INTEG)
        self.replace_api("emails", "async () => ({ ligado: true, conectada: false, contas: [{ id: 'e', nome: 'ana@exemplo.com', ok: false }], itens: [] })")
        self.js("(T.S.emails = undefined, T.render(), T.loadEmails())")
        self.wait()
        self.assertEqual(self.text("#email .status"), "ana@exemplo.com (com erro no Home Assistant) · conectando…")
        self.assertTrue(self.js("document.querySelector('#email .status').classList.contains('manual')"))
        self.replace_api("emails", "async () => ({ ligado: true, conectada: false, contas: null, itens: [] })")
        self.js("(T.S.emails = undefined, T.render(), T.loadEmails())")
        self.wait()
        self.assertEqual(self.text("#email .status"), "Não consegui ver as contas de e-mail do Home Assistant.")

    def test_o_remetente_que_nao_foi_salvo_fica_no_campo(self):
        self.open_with([], ui=INTEG)
        self.replace_api("save", "async () => { throw new Error('O servidor respondeu 500.'); }")
        self.fill_in("#email-from", "fatura@bancoazul.com.br")
        self.click('#email [data-a="email-de-add"]')
        self.wait()
        self.assertEqual((self.data()["ajustes"]["email_de"], self.pg.input_value("#email-from")), ([], "fatura@bancoazul.com.br"), "é só tocar de novo")

    def test_de_quem_adicionar_e_tirar(self):
        self.open_with([], ui=INTEG)
        self.fill_in("#email-from", "Banco Azul <Fatura@BancoAzul.com.br>")
        self.click('#email [data-a="email-de-add"]')
        self.fill_in("#email-from", "@bancoverde.com.br")
        self.pg.press("#email-from", "Enter")
        self.wait()
        self.click('#email [data-a="email-de-add"]')  # vazio: nada
        self.assertEqual(self.data()["ajustes"]["email_de"], ["fatura@bancoazul.com.br", "bancoverde.com.br"])
        self.assertEqual(self.texts("#email .email-from .chip"), ["fatura@bancoazul.com.br", "bancoverde.com.br"])
        self.assertIn("Só os e-mails desses remetentes.", self.card())
        self.click('#email [data-a="email-de-rm"][data-v="fatura@bancoazul.com.br"]')
        self.assertEqual(self.data()["ajustes"]["email_de"], ["bancoverde.com.br"])
        self.fill_in("#email-from", "bancoverde.com.br")
        self.click('#email [data-a="email-de-add"]')
        self.assertEqual(self.data()["ajustes"]["email_de"], ["bancoverde.com.br"], "sem repetir")

    def test_recebidos_com_o_estado_e_ler(self):
        self.open_with([email(1, "conferir"), email(2, "senha", "Banco Verde"), email(3, "fora", "Loja", "Seu boleto"), email(4, "feito"), email(5, "ignorado"), email(6, "erro")], ui=INTEG)
        rows = self.js("[...document.querySelectorAll('#email .email-l')].map(l => [l.querySelector('b').textContent, l.querySelector('small').textContent, l.querySelector('em, button').textContent])")
        self.assertEqual(rows, [["Banco Azul", "Fatura 1 · 01/11", "Para conferir"], ["Banco Verde", "Fatura 2 · 01/11", "Precisa da senha"],
                                  ["Loja", "Seu boleto · 01/11", "Ler"], ["Banco Azul", "Fatura 4 · 01/11", "Lançada"], ["Banco Azul", "Fatura 6 · 01/11", "Ler"]],
                         "os 5 últimos; o que não parecia fatura e o com erro dá para ler")
        # o ignorado fica no fim, recolhido
        self.assertEqual(self.text('#email [data-a="recolher"][data-v="email-ignorados"]'), "Ignorados (1)")
        self.click('#email [data-a="recolher"][data-v="email-ignorados"]')
        self.assertEqual(self.texts('#email [data-rec="email-ignorados"] .email-l small'), ["Fatura 5 · 01/11"])
        self.assertEqual(self.text('#email [data-rec="email-ignorados"] [data-a="email-ler"]'), "Ler")
        self.click('#email [data-a="email-ler"][data-v="e00000000003"]')
        self.assertEqual(self.notice(), "Lendo com IA")
        self.assertEqual(self.states()[2], "lendo")
        self.assertEqual(self.js("[...document.querySelectorAll('#email .email-l')].filter(l => l.scrollWidth > l.clientWidth + 1).length"), 0, "nada sai da linha")

    def test_procurar_faturas_agora(self):
        self.open_with([], ui=INTEG)
        self.assertEqual(self.text("#email [data-a=\"email-procurar\"]"), "Procurar faturas agora")
        self.assertEqual(self.text("#email .email-find + .help-text"), "Abre os 30 e-mails mais novos e lê as faturas que achar.")
        is_running = "{ ligado: true, conectada: true, contas: [{ id: 'e', nome: 'ana@exemplo.com', ok: true }], itens: [], procura: { rodando: true, vistos: 3, total: 30, pdfs: 0, achados: 0, erro: '', etapa: 'Abrindo os e-mails de ana@exemplo.com…', fim: null } }"
        self.replace_api("emailSearch", f"async () => ({is_running})")
        self.replace_api("emails", f"async () => ({is_running})")
        self.click('#email [data-a="email-procurar"]')
        self.pg.wait_for_selector("#email .email-find[disabled]")
        self.assertEqual(self.text("#email .email-find"), "Procurando… 3 de 30")
        self.assertEqual(self.text("#email .email-find + .help-text"), "Abrindo os e-mails de ana@exemplo.com…")
        self.replace_api("emails", "async () => ({ ligado: true, conectada: true, contas: [{ id: 'e', nome: 'ana@exemplo.com', ok: true }], itens: [], procura: { rodando: false, vistos: 30, total: 30, pdfs: 3, achados: 2, erro: '', etapa: '', fim: '2026-11-02T10:00:00' } })")
        self.pg.wait_for_function("() => (document.querySelector('#email .email-find + .help-text') || {}).textContent === 'Achei 2 faturas nos 30 e-mails mais novos.'", timeout=8000)
        self.assertEqual(self.text("#email [data-a=\"email-procurar\"]"), "Procurar faturas agora", "olha de novo sozinho enquanto procura")
        self.replace_api("emails", "async () => ({ ligado: true, conectada: true, contas: [{ id: 'e', nome: 'ana@exemplo.com', ok: true }], itens: [], procura: { rodando: false, vistos: 30, total: 30, pdfs: 1, achados: 0, erro: '', etapa: '', fim: '2026-11-02T10:00:00' } })")
        self.js("T.loadEmails()")
        self.wait()
        self.assertEqual(self.text("#email .email-find + .help-text"), "Nenhuma fatura nos 30 e-mails mais novos; o PDF que achei está em Recebidos.")

    def test_procurar_na_previa_explica(self):
        self.open_with([], ui=INTEG)
        self.click('#email [data-a="email-procurar"]')
        self.assertEqual(self.notice(), "Na prévia não há caixa de entrada.")
        self.assertFalse(self.js("document.querySelector('#email .email-find').disabled"))

    def test_sem_conta_funcionando_sem_procurar(self):
        self.open_with([], ui=INTEG)
        self.replace_api("emails", "async () => ({ ligado: true, conectada: false, contas: [{ id: 'e', nome: 'ana@exemplo.com', ok: false }], itens: [] })")
        self.js("(T.S.emails = undefined, T.render(), T.loadEmails())")
        self.wait()
        self.assertEqual(self.account("#email .email-find"), 0)

    def test_ordem_dos_cartoes(self):
        self.open_with([], ui=INTEG)
        self.assertEqual(self.js("[...document.querySelectorAll('#app section.card')].map(s => s.id)"),
                         ["outros-apps", "bens", "correria", "ia", "memoria-ia", "falar", "uso-ia", "email", "senhas-pdf", "compras", "openfinance", "energia", "salario-hora", "cotacoes", "fundos", "sensores"])


class TestSender(EmailScreen):
    """Recebidos › ⋯: Sempre é um fixo (lido sempre; o valor vai para o fixo do mês, que pode ser criado ali) e Nunca
    considerar (some dos Recebidos e do Início); as regras ficam listadas e saem pela lixeira."""
    RECURRING = {"id": "r-nuvem", "tipo": "despesa", "descricao": "Nuvem Sol", "valor": 30, "dia": 5, "categoria": "c-assinaturas", "conta": "k-verde", "cartao": False,
            "obs": "", "inicio": "2026-01", "fim": None}

    def open_sender(self, items, rule_list=(), recurrences=(), ui=INTEG):
        self.js("(T.api._emails = a, T.S.emails = undefined, T.S.emailsPedido = null, clearTimeout(T.S.emailsTimer), true)", list(items))
        self.open_(base(bancos=BANKS, recorrencias=list(recurrences), ajustes={"email": True, "email_de": [], "email_remetentes": list(rule_list)}), ui=ui)
        self.js("T.loadEmails()")
        self.wait()

    def sender(self, eid=None):
        """Recebidos › ⋯ › E-mails deste remetente (o ⋯ abre um menu, com Abrir o PDF)."""
        self.click('#email [data-a="email-menu"]' + (f'[data-v="{eid}"]' if eid else ''))
        self.click('#sheets [data-a="email-remetente"]')

    def test_menu_do_email_abre_o_pdf_e_o_remetente(self):
        self.open_sender([email(1, "conferir"), email(2, "fora", "Loja Lua", "Seu boleto", endereco="")])
        self.click('#email [data-a="email-menu"][data-v="e00000000001"]')
        self.assertEqual(self.sheet(), "Banco Azul")
        self.assertEqual(self.text("#sheets .email-menu-ass"), "Fatura 1")
        self.assertEqual(self.texts("#sheets .email-menu .btn"), ["Abrir o PDF", "E-mails deste remetente"])
        a = self.pg.locator("#sheets .email-menu a")
        self.assertEqual((a.get_attribute("href"), a.get_attribute("download")), ("api/emails/arquivo?id=e00000000001", "fatura-1.pdf"))
        self.click('#sheets [data-a="email-remetente"]')
        self.assertEqual(self.sheet(), "E-mails deste remetente", "abre por cima do menu")
        self.go_back()
        self.assertEqual(self.sheet(), "Banco Azul", "o Voltar volta para o menu")
        self.go_back()
        self.click('#email [data-a="email-menu"][data-v="e00000000002"]')
        self.assertEqual(self.texts("#sheets .email-menu .btn"), ["Abrir o PDF"], "sem o endereço, só o PDF")

    def test_endereco_longo_nao_sai_do_botao(self):
        long_text = email(3, "conferir", "Sistema Imobiliario Exemplo", endereco="sistemaimobiliarioexemplo@sistemaimobiliarioexemplo.com.br")
        self.open_sender([long_text])
        self.sender("e00000000003")
        outside = self.js("[...document.querySelectorAll('#sheets .chips .chip')].filter(c => c.scrollWidth > c.clientWidth + 1).length")
        self.assertEqual(outside, 0, "o endereço quebra a linha dentro do botão")
        self.assertEqual(self.texts("#sheets .chips .chip"), ["sistemaimobiliarioexemplo@sistemaimobiliarioexemplo.com.br", "Todo o sistemaimobiliarioexemplo.com.br"])

    def test_nunca_considerar(self):
        self.open_sender([email(1, "conferir"), email(2, "fora", "Loja Lua", "Seu boleto")])
        self.sender("e00000000002")
        self.assertEqual(self.sheet(), "E-mails deste remetente")
        self.assertEqual(self.texts("#sheets .chips .chip"), ["fatura@lojalua.com.br", "Todo o lojalua.com.br"])
        self.assertEqual(self.texts("#sheets .seg button"), ["Normal", "É um fixo", "Nunca"])
        self.click('#sheets [data-a="frem-de"][data-v="lojalua.com.br"]')
        self.click('#sheets [data-a="frem-acao"][data-v="nunca"]')
        self.assertEqual(self.text("#sheets .help-text"), "Não entra, mesmo com fatura ou boleto no assunto.")
        self.click('#sheets [data-a="frem-salvar"]')
        self.assertEqual(self.notice(), "Os e-mails de lojalua.com.br não entram mais")
        self.assertEqual(self.data()["ajustes"]["email_remetentes"], [{"de": "lojalua.com.br", "acao": "nunca"}])
        self.pg.wait_for_function("() => document.querySelectorAll('#email .emails .email-l').length === 1")
        # Nunca considerar fica no fim, recolhido
        self.assertEqual(self.text('#email [data-a="recolher"][data-v="email-nunca"]'), "Nunca considerar (1)")
        self.assertEqual(self.account("#email .email-rules .email-l"), 0, "fechado por padrão")
        self.click('#email [data-a="recolher"][data-v="email-nunca"]')
        self.assertEqual(self.texts("#email .email-rules .email-l b"), ["lojalua.com.br"])
        self.assertEqual(self.texts("#email .email-rules .email-l small"), ["Nunca considerar"])
        # tirar a regra: o e-mail volta
        self.click('#email [data-a="email-regra-rm"][data-v="lojalua.com.br"]')
        self.pg.wait_for_function("() => document.querySelectorAll('#email .emails .email-l').length === 2")
        self.assertEqual(self.data()["ajustes"]["email_remetentes"], [])

    def test_sempre_um_fixo_novo_le_e_lanca_no_fixo(self):
        res = {"lancamentos": [entry("Nuvem assinatura", 32.5, "c-outros-gastos", "2026-11-03")], "investimentos": []}
        self.open_sender([email(1, "fora", "Nuvem", "Subscription receipt")])
        self.sender()
        self.click('#sheets [data-a="frem-acao"][data-v="fixo"]')
        self.click('#sheets [data-a="frem-salvar"]')
        self.assertEqual(self.text("#sheets .msg-error"), "Escolha o fixo.")
        self.pg.select_option("#frem-fixed", "novo")
        self.assertEqual(self.pg.input_value("#frem-name"), "Nuvem")
        self.assertEqual(self.text("#sheets .frem-new .help-text"), "Todo dia 1, em Assinaturas. O valor vem da leitura do e-mail.")
        self.fill_in("#frem-name", "Nuvem Sol")
        # ao salvar, o e-mail que não parecia fatura já é lido (na prévia, a IA simulada devolve o recibo)
        self.replace_api("emailAction", "async function (acao, id) { const it = this._emails.find(x => x.id === id); it.estado = 'conferir'; it.resultado = " + __import__("json").dumps(res) + "; return this.emails(); }")
        self.click('#sheets [data-a="frem-salvar"]')
        self.assertEqual(self.notice(), "Os e-mails de fatura@nuvem.com.br vão para Nuvem Sol")
        d = self.data()
        fx = [r for r in d["recorrencias"] if r["descricao"] == "Nuvem Sol"][0]
        self.assertEqual({k: fx[k] for k in ("tipo", "valor", "dia", "categoria", "inicio", "fim")},
                         {"tipo": "despesa", "valor": 0, "dia": 1, "categoria": "c-assinaturas", "inicio": "2026-11", "fim": None})
        self.assertEqual(d["ajustes"]["email_remetentes"], [{"de": "fatura@nuvem.com.br", "acao": "fixo", "fixo": fx["id"]}])
        self.pg.wait_for_function("() => (document.querySelector('#email .email-fixed') || {}).textContent === 'Nuvem Sol'")
        # a conferência: a despesa vai para o fixo do mês
        self.go_to("inicio")
        self.click('[data-a="email-abrir"]')
        self.assertEqual(self.text("#sheets .ai-fixed"), "Fixo Nuvem Sol · nov/26")
        self.click('#sheets [data-a="ia-salvar"]')
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.TOP_SHEET")
        self.wait()
        d = self.data()
        fx = [r for r in d["recorrencias"] if r["id"] == fx["id"]][0]
        self.assertEqual(fx["valor"], 32.5, "o fixo sem valor fica com o valor lido")
        lc = [l for l in d["lancamentos"] if l.get("recorrencia") == fx["id"]]
        self.assertEqual([(l["descricao"], l["valor"], l["competencia"], l["categoria"]) for l in lc], [("Nuvem Sol", 32.5, "2026-11", "c-assinaturas")])
        self.assertEqual([l for l in d["lancamentos"] if l["descricao"] == "Nuvem assinatura"], [], "sem lançamento solto")

    def test_fixo_ja_lancado_muda_o_valor_e_regra_listada(self):
        res = {"lancamentos": [entry("Nuvem", 31.9, "c-outros-gastos", "2026-11-05")], "investimentos": []}
        month = {"id": "l-nv", "tipo": "despesa", "descricao": "Nuvem Sol", "valor": 30, "data": "2026-11-05", "categoria": "c-assinaturas", "conta": "k-verde",
               "cartao": False, "pago": False, "recorrencia": "r-nuvem", "competencia": "2026-11", "obs": ""}
        self.js("(T.api._emails = a, T.S.emails = undefined, T.S.emailsPedido = null, clearTimeout(T.S.emailsTimer), true)", [email(1, "conferir", "Nuvem", resultado=res)])
        self.open_(base(bancos=BANKS, recorrencias=[self.RECURRING], lancamentos=[month],
                        ajustes={"email": True, "email_de": [], "email_remetentes": [{"de": "nuvem.com.br", "acao": "fixo", "fixo": "r-nuvem"}]}), ui=INTEG)
        self.js("T.loadEmails()")
        self.wait()
        self.assertEqual(self.texts("#email .email-rules small"), ["Fixo: Nuvem Sol"])
        self.sender()
        self.assertEqual(self.js("[T.FREM.de, T.FREM.acao, T.FREM.fixo]"), ["nuvem.com.br", "fixo", "r-nuvem"], "abre com a regra que vale")
        self.go_back()
        self.go_back()  # o menu do ⋯
        self.go_to("inicio")
        self.click('[data-a="email-abrir"]')
        self.assertEqual(self.text("#sheets .ai-fixed"), "Fixo Nuvem Sol · nov/26")
        self.click('#sheets [data-a="ia-salvar"]')
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.TOP_SHEET")
        self.wait()
        lc = [l for l in self.data()["lancamentos"] if l.get("recorrencia") == "r-nuvem"]
        self.assertEqual([(l["id"], l["valor"], l["conta"]) for l in lc], [("l-nv", 31.9, "k-verde")], "o mês já lançado muda o valor, na conta do fixo")

    def test_1_69_o_resto_nao_vai_de_novo_para_o_fixo(self):
        """Lançou a linha do fixo e deixou outra: ao abrir de novo, a que ficou não vai para o fixo."""
        res = {"lancamentos": [entry("Nuvem", 31.9, "c-outros-gastos", "2026-11-05"), entry("Nuvem extra", 5, "c-outros-gastos", "2026-11-05")], "investimentos": []}
        self.js("(T.api._emails = a, T.S.emails = undefined, T.S.emailsPedido = null, clearTimeout(T.S.emailsTimer), true)", [email(1, "conferir", "Nuvem", resultado=res)])
        self.open_(base(bancos=BANKS, recorrencias=[self.RECURRING],
                        ajustes={"email": True, "email_de": [], "email_remetentes": [{"de": "nuvem.com.br", "acao": "fixo", "fixo": "r-nuvem"}]}))
        self.js("T.loadEmails()")
        self.wait()
        self.click('[data-a="email-abrir"]')
        self.assertEqual(self.texts("#sheets .ai-fixed"), ["Fixo Nuvem Sol · nov/26"])
        self.click('#sheets [data-a="ia-marca"][data-i="1"]')
        self.click('#sheets [data-a="ia-salvar"]')
        self.pg.wait_for_function("() => (window.GERENCIA_TESTE.api._emails[0].resultado || {}).sem_fixo === true")
        self.wait()
        self.go_to("inicio")
        self.click('[data-a="email-abrir"]')
        self.assertEqual(self.texts("#sheets .ai-item-t b"), ["Nuvem extra"])
        self.assertEqual(self.account("#sheets .ai-fixed"), 0, "o fixo já foi lançado")

    def test_na_conferencia_uma_despesa_vira_fixo(self):
        self.js("(T.api._emails = a, T.S.emails = undefined, T.S.emailsPedido = null, clearTimeout(T.S.emailsTimer), true)", [email(1, "conferir")])
        self.open_(base(bancos=BANKS, recorrencias=[self.RECURRING], ajustes={"email": True, "email_de": []}))
        self.js("T.loadEmails()")
        self.wait()
        self.click('[data-a="email-abrir"]')
        self.assertEqual(self.texts("#sheets .ai-pin"), ["Fixo", "Fixo"])
        # Mercado Bom: um fixo novo, feito da linha
        self.click('#sheets [data-a="ia-fixo"][data-i="0"]')
        self.assertEqual(self.sheet(), "Despesa fixa")
        self.assertEqual(self.texts("#sheets .ai-fixed-list .op-t b"), ["Novo fixo", "Nuvem Sol"])
        self.assertEqual(self.texts("#sheets .ai-fixed-list .op-t span")[0], "Mercado Bom · R$ 123,45 todo dia 1")
        self.click('#sheets [data-a="ia-fixo-usar"][data-v="novo"]')
        self.assertEqual(self.sheet(), "Conferir lançamentos", "volta para a conferência")
        self.assertEqual(self.text('#sheets [data-a="ia-fixo"][data-i="0"]'), "Novo fixo · todo dia 1")
        # Farmácia Sol: no fixo que já existe; depois, Não é fixo e de novo
        self.click('#sheets [data-a="ia-fixo"][data-i="1"]')
        self.click('#sheets [data-a="ia-fixo-usar"][data-v="r-nuvem"]')
        self.assertEqual(self.text('#sheets [data-a="ia-fixo"][data-i="1"]'), "Fixo Nuvem Sol · nov/26")
        self.click('#sheets [data-a="ia-fixo"][data-i="1"]')
        self.assertEqual(self.texts("#sheets .ai-fixed-list .op-t b")[-1], "Não é fixo")
        self.click('#sheets [data-a="ia-fixo-usar"][data-v=""]')
        self.assertEqual(self.text('#sheets [data-a="ia-fixo"][data-i="1"]'), "Fixo")
        self.click('#sheets [data-a="ia-fixo"][data-i="1"]')
        self.click('#sheets [data-a="ia-fixo-usar"][data-v="r-nuvem"]')
        self.click('#sheets [data-a="ia-salvar"]')
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.TOP_SHEET")
        self.wait()
        d = self.data()
        new_item = [r for r in d["recorrencias"] if r["descricao"] == "Mercado Bom"]
        self.assertEqual([(r["valor"], r["dia"], r["inicio"], r["categoria"], r["fim"]) for r in new_item], [(123.45, 1, "2026-11", "c-mercado", None)])
        month = sorted((l["descricao"], l["valor"], l.get("recorrencia"), l.get("competencia")) for l in d["lancamentos"] if l.get("recorrencia"))
        self.assertEqual(month, [("Mercado Bom", 123.45, new_item[0]["id"], "2026-11"), ("Nuvem Sol", 45.9, "r-nuvem", "2026-11")])
        self.assertEqual([l for l in d["lancamentos"] if not l.get("recorrencia")], [], "nada solto")

    def test_pagamento_da_fatura_fica_no_fim_desmarcado(self):
        page_no = dict(entry("Pagamento online", 1200, "c-outros-receb", "2026-10-09", "receita"), cartao=False)
        flag = dict(entry("Crédito recebido", 50, "c-outros-receb", "2026-10-10", "receita"), pagamento_fatura=True)
        pix = dict(entry("Pagamento recebido de Beto", 80, "c-outros-receb", "2026-10-11", "receita"), cartao=False)
        res = {"lancamentos": [entry("Mercado Bom", 123.45), page_no, flag, entry("Farmácia Sol", 45.9, "c-saude")], "investimentos": []}
        self.open_with([email(1, "conferir", resultado=res)])
        self.click('[data-a="email-abrir"]')
        self.assertEqual(self.text('#sheets [data-a="recolher"][data-v="ia-fora"]'), "Pagamentos desconsiderados (2)")
        self.assertEqual(self.account("#sheets .ai-items"), 1, "recolhidos por padrão")
        self.click('#sheets [data-a="recolher"][data-v="ia-fora"]')
        sections = self.js("[...document.querySelectorAll('#sheets .ai-items')].map(g => [...g.querySelectorAll('.ai-item-t > b')].map(b => b.textContent))")
        self.assertEqual(sections, [["Mercado Bom", "Farmácia Sol"], ["Pagamento online", "Crédito recebido"]])
        self.assertEqual(self.js("[...document.querySelectorAll('#sheets .ai-items')][1].querySelectorAll('.ai-check.on').length"), 0, "desmarcados")
        self.assertEqual(self.text('#sheets [data-a="ia-salvar"]'), "Adicionar 2 · −R$ 169")
        # (era bug na 1.47.0: o aviso no Início descontava o pagamento do total da fatura)
        self.assertEqual(self.js("[T.totalEmail(T.api._emails[0]), T.emailSummary(T.api._emails[0])]"), [169.35, "2 lançamentos"])
        self.click('#sheets .ai-items:last-of-type [data-a="ia-marca"]')
        self.assertEqual(self.text('#sheets [data-a="ia-salvar"]'), "Adicionar 3 · R$ 1.031", "marcado, entra")
        # fora de uma fatura de cartão, um recebimento com "pagamento" no nome continua normal
        res2 = {"lancamentos": [dict(entry("Aluguel", 900), cartao=False), pix], "investimentos": []}
        self.open_with([email(2, "conferir", resultado=res2)])
        self.click('[data-a="email-abrir"]')
        self.assertEqual(self.account('#sheets [data-v="ia-fora"]'), 0)
        self.assertEqual(self.text('#sheets [data-a="ia-salvar"]'), "Adicionar 2 · −R$ 820")

    def test_pagamento_da_fatura_igual_ao_servidor(self):
        from services import calc, statement_payment
        cases = [{"tipo": "receita", "descricao": "Pagamento online", "cartao": True}, {"tipo": "receita", "descricao": "PAGTO DEBITO AUTOMATICO", "cartao": False},
                 {"tipo": "receita", "descricao": "Pagamento recebido de Beto", "cartao": False}, {"tipo": "receita", "descricao": "Débito automático da fatura", "cartao": True},
                 {"tipo": "despesa", "descricao": "Pagamento online", "cartao": True}, {"tipo": "receita", "descricao": "Estorno", "pagamento_fatura": True},
                 {"tipo": "receita", "descricao": "Salário", "cartao": True}]
        self.open_with([])
        for card in (False, True):
            with self.subTest(cartao=card):
                self.assertEqual(self.js("a[0].map(x => T.isStatementPayment(x, a[1]))", [cases, card]), [statement_payment.is_statement_payment(x, card) for x in cases])
        rows = [entry("Mercado Bom", 10), entry("Farmácia", 5), {"tipo": "receita", "descricao": "Pagamento online", "valor": 99, "cartao": False}]
        self.assertEqual(self.js("T.withoutStatementPayments(a).map(x => x.descricao)", rows), [x["descricao"] for x in calc.without_statement_payments(rows)])
        self.assertEqual([x["descricao"] for x in calc.without_statement_payments(rows)], ["Mercado Bom", "Farmácia"])

    def test_igual_ao_servidor(self):
        from integrations import emails as E  # o screen_base põe app no caminho
        rule_list = [{"de": "nuvem.com.br", "acao": "fixo", "fixo": "r1"}, {"de": "fatura@nuvem.com.br", "acao": "nunca"}, {"de": "lua.com", "acao": "nunca"}]
        cases = ["fatura@nuvem.com.br", "outro@nuvem.com.br", "x@mail.nuvem.com.br", "x@nuvem.com.br.falso", "x@lua.com", "x@sol.com", ""]
        self.open_sender([])
        self.assertEqual(self.js("a[0].map(e => T.emailRule(e, a[1]))", [cases, rule_list]), [E.rule_def(c, rule_list) for c in cases])


class TestPhoneNotice(EmailScreen):
    OP = {"tab": "mais", "maisTela": "config", "maisAba": "opcoes"}

    def test_opcao_so_com_a_leitura_do_email_ligada(self):
        self.open_with([], ui=self.OP, email=False)
        self.assertEqual(self.account("#op-email"), 0)
        self.open_with([], ui=self.OP)
        self.assertEqual(self.text("#op-email h2"), "Faturas por e-mail")
        self.assertIn("Avisa quando uma fatura do e-mail fica pronta para conferir.", self.text("#op-email"))
        self.assertEqual(self.account("#op-email .who-p"), 0)

    def test_quantas_resolvidas_guardar(self):
        self.open_with([], ui=self.OP)
        chosen = lambda: self.texts("#op-email .number-choice button.on")  # noqa: E731
        self.assertEqual((self.texts("#op-email .number-choice button"), chosen()), (["30 faturas", "100 faturas", "Sem limite", "Outro"], ["30 faturas"]), "o padrão é o de sempre")
        self.click('#op-email [data-a="number-set"][data-v="0"]')
        self.assertEqual((self.data()["ajustes"]["email_guardar"], chosen()), (0, ["Sem limite"]))
        self.click('#op-email [data-a="number-other"]')
        self.assertEqual(self.data()["ajustes"]["email_guardar"], 0, "tocar no Outro ainda não muda nada")
        self.fill_in('[data-number="email_guardar"]', "2")
        self.pg.keyboard.press("Tab")
        self.assertEqual((self.data()["ajustes"]["email_guardar"], self.notice()), (0, "Use de 5 a 1000 faturas."))
        self.fill_in('[data-number="email_guardar"]', "250")
        self.pg.keyboard.press("Tab")
        self.wait()
        self.assertEqual((self.data()["ajustes"]["email_guardar"], chosen()), (250, ["Outro"]))

    def test_quarenta_esperando_nao_viram_uma_parede(self):
        self.open_with([email(n, "conferir") for n in range(10, 50)])
        self.assertEqual((len(self.notices()), self.text('[data-a="pending-all"] b')), (8, "Mais 32 para conferir"))
        self.click('[data-a="pending-all"]')
        self.assertEqual(len(self.notices()), 40)
        self.open_with([email(n, "feito") for n in range(10, 50)], ui=INTEG)
        self.assertEqual((self.account("#email .emails > *"), self.text('[data-a="emails-all"]')), (5, "Ver mais 35"))
        self.click('[data-a="emails-all"]')
        self.assertEqual(self.account("#email .emails > *"), 40)

    def test_ligar_comeca_com_quem_esta_usando_e_escolher_outras(self):
        self.open_with([], ui=self.OP)
        self.js("(T.S.avisoPessoas = undefined, T.S.avisoPedido = null, true)")
        self.click('#op-email [data-a="ajuste"][data-k="email_aviso"]')
        self.pg.wait_for_function("() => (window.GERENCIA_TESTE.S.d.ajustes.email_para || []).length === 1")
        self.wait()
        self.assertEqual(self.data()["ajustes"]["email_para"], ["person.ana"], "começa com quem está usando o app")
        self.assertEqual(self.data()["ajustes"].get("dicas_para") or [], [], "as dicas ficam como estavam")
        self.assertEqual(self.account('#op-email .op-test[data-v="email"]'), 1, "1.68.0: com o Testar no meu celular, o das faturas")
        self.click('#op-email [data-a="aviso-pessoa"][data-v="person.beto"]')
        self.assertEqual(self.data()["ajustes"]["email_para"], ["person.ana", "person.beto"])
        self.assertIn("Sem celular para Beto", self.text("#op-email"))


if __name__ == "__main__":
    unittest.main()
