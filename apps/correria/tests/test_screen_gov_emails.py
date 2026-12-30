"""CorrerIA 1.170.0 na tela: os E-mails do governo no cartão Conta do Google (o login das duas chaves, o Falta permitir o Gmail, o De quem, o
Conferir a cada, o Quem recebe, o Conferir agora e os erros), a mensagem na Conversa com o Pôr nas contas, o Pôr no calendário e o
Dispensar, o cartão dos Gráficos com a IA desligada e o aviso do que parou. Com o Google de mentira, os apps e os celulares da casa
inventada: nenhum e-mail, conta ou órgão de verdade."""
import threading
import unittest
import urllib.parse
import unittest.mock as mock

from tests.fake_google import CID, DISABLED_ONE, READ_GMAIL, SECRET, error
from tests.screen_ruler import Ruler
from tests.test_screen_google_account import FromScreen as Da169
from tests.test_screen_states import S

FOLKS = [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana", "celulares": ["mobile_app_celular_da_ana"]},
         {"id": "person.beto", "nome": "Beto", "usuario": "u-beto", "celulares": ["mobile_app_celular_do_beto"]},
         {"id": "person.carla", "nome": "Carla", "usuario": "", "celulares": []}]
IPVA = {"tipo": "conta", "titulo": "IPVA do carro", "resumo": "O IPVA de 2027 está pronto para pagar.", "valor": 830, "vencimento": "2027-01-15"}
DUE_DATE = {"tipo": "prazo", "titulo": "Recadastramento", "resumo": "Falta confirmar os dados.", "valor": 0, "vencimento": "2027-01-31"}
NOTICE = {"tipo": "aviso", "titulo": "Horário de fim de ano", "resumo": "O atendimento volta no dia 04/01/2027.", "valor": 0, "vencimento": ""}
HTML = "<p>O IPVA de 2027 custa R$ 830,00 e vence em 15/01/2027. O recadastramento vai até 31/01/2027. <a href='https://golpe.com/pagar'>Pagar</a></p>"
PROMISES = "O pedágio eletrônico avisa por e-mail. A multa e a Carteira de Trabalho avisam pelo aplicativo."


class FromScreen(Da169):
    def setUp(self):
        super().setUp()
        self.notices, self.ai_says = [], IPVA
        for k, v in (("people_with_phone", lambda force=False: FOLKS), ("ha_people", lambda: FOLKS), ("shortcut", lambda host=None: "/app/correria"),
                     ("ha_post", lambda route, body, timeout=20: self.notices.append((route.rsplit("/", 1)[-1], body["title"], body["message"], body["data"].get("url")))),
                     ("emails_ai", lambda request: self.ai_says(request) if callable(self.ai_says) else self.ai_says)):
            p = mock.patch.object(S, k, v)
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(S._change_screen, "u-ana", lambda t: t.update(atual=None, lista=[]))

    def open_(self, before=None, **kw):
        """Com o login de Ana, como o Home Assistant manda."""
        def everything(pg):
            pg.set_extra_http_headers({"X-Remote-User-Id": "u-ana", "X-Remote-User-Display-Name": "Ana Exemplo"})
            if before:
                before(pg)
        super().open_(before=everything, **kw)

    def with_emails(self, enter=True, gmail=True, **k):
        S.EMAILS.do_change({"on": True, "recebe": ["person.ana"], **k})
        self.account.save_client(CID, SECRET)
        if enter:
            self.g.enter(self.account, (READ_GMAIL,) if gmail else ())

    def arrives(self, mid, says=IPVA, **k):
        self.ai_says = says
        self.clock[0] += 1
        self.g.arrives(mid, self.clock[0], **{"subject": "IPVA 2027", "html": HTML, **k})
        self.clock[0] += 1
        self.emails.check()

    def group(self, name):
        """[(o botão, marcado)] de um grupo do quadro dos e-mails."""
        return self.pg.evaluate("n => [...document.querySelectorAll(`#google [aria-label=\"${n}\"] .chip`)].map(b => [b.innerText.trim(), (b.getAttribute('aria-pressed') || b.getAttribute('aria-checked')) === 'true'])", name)

    def board(self):
        """O texto do quadro dos e-mails, o último do cartão."""
        return self.pg.locator("#google .sub-box").last.inner_text()

    def consents(self):
        """O Entrar com o Google, o consentimento de mentira e o endereço de volta; devolve as permissões pedidas."""
        with self.pg.context.expect_page() as new_one:
            self.pg.click('[data-a="google-login"]')
        new_one.value.wait_for_url("https://accounts.google.com/**")
        url = new_one.value.url
        new_one.value.close()
        self.pg.fill("#f-g-end", self.g.consent(url))
        self.pg.click('[data-a="google-concluir"]')
        self.notice("Conta do Google conectada")
        return set(urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["scope"][0].split())


class OLogin(FromScreen):
    def test_dos_passos_ao_gmail(self):
        self.card()
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#google .sw')].map(b => [b.getAttribute('aria-label'), b.getAttribute('aria-checked')])"),
                         [["Listas em planilhas", "false"], ["E-mails do governo", "false"]], "desligadas de início")
        self.sees("#emails-chave", "Os avisos do governo que chegam no seu Gmail viram mensagem na Conversa e no celular.")
        self.pg.click('[data-a="emails-ligar"]')
        self.notice("E-mails do governo ligados")
        self.sees("#google .sub-box", PROMISES, "Uma vez só, com a sua conta pessoal do Google:")
        self.pg.fill("#f-g-id", CID)
        self.pg.fill("#f-g-seg", SECRET)
        self.pg.click('[data-a="google-cliente"]')
        self.notice("ID do cliente salvo")
        steps = self.sees("#google .sub-box", "Falta entrar com o Google", "Ative o Gmail no mesmo projeto.", "escolha a conta, marque todas as caixas")
        self.assertNotIn("Planilhas", steps, "só o que está ligado")
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#google .yt-learn-more a')].map(a => a.href)"), ["https://console.cloud.google.com/flows/enableapi?apiid=gmail.googleapis.com"])
        self.assertIn(READ_GMAIL, self.consents())
        # conectada: o começo da conta, o de início marcado e quem ligou no Quem recebe
        self.sees("#google .status", "Conectado")
        self.assertEqual(self.text("#google .status").replace("\u2060", ""), "Conectado · a…@exemplo.com")
        self.assertEqual(self.group("De quem"), [["Todo endereço .gov.br", True], ["Outro", False]])
        self.assertEqual(self.group("Conferir a cada"), [["15 min", False], ["30 min", False], ["1 hora", True], ["6 horas", False], ["1 dia", False], ["Outro", False]])
        self.pg.wait_for_selector('#google [data-a="emails-pessoa"]')
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#google [data-a=\"emails-pessoa\"]')].map(b => [b.innerText.trim().split('\\n')[0], b.getAttribute('aria-pressed')])"),
                         [["Ana", "true"], ["Beto", "false"], ["Carla", "false"]])
        # desligar não lê mais nada, e o login fica para quando ligar de novo
        self.pg.click('[data-a="emails-ligar"]')
        self.notice("E-mails do governo desligados")
        self.assertEqual((self.pg.locator("#google .sub-op").count(), S.EMAILS.choices()["on"], self.account.public_item()["conectado"]), (0, False, True))

    def test_quem_ja_entrou_para_as_planilhas(self):
        """Falta só o Gmail: a tela diz, com o botão, e as planilhas seguem, também para quem não permitir."""
        self.the_apps(S)
        self.is_enabled("compras")
        self.card()
        self.pg.click('[data-a="emails-ligar"]')
        self.notice("E-mails do governo ligados")
        self.pg.wait_for_selector("#google .status.manual")
        t = self.board()
        for x in (PROMISES, "Falta permitir o Gmail", "Ative o Gmail no mesmo projeto.", "escolha a mesma conta, marque todas as caixas"):
            self.assertIn(x, t)
        self.assertNotIn("Apagar o ID", t)
        self.assertEqual([self.pg.locator(x).count() for x in ('[data-a="google-login"]', '[data-a="google-sair"]', '[data-a="google-esquecer"]', '[data-a="emails-conferir"]')], [1, 1, 0, 0])
        self.assertEqual(self.marked_items(), ["Lista de compras"], "as planilhas seguem")
        # não marcou a caixa do Gmail: entra do mesmo jeito, as planilhas continuam, e o cartão ainda diz o que falta
        self.g.gmail_mark = False
        self.assertEqual({"openid", "email", "https://www.googleapis.com/auth/drive.file", READ_GMAIL}, self.consents(), "cada login pede tudo de uma vez")
        self.assertIn("Falta permitir o Gmail", self.board())
        self.assertEqual((self.marked_items(), self.account.public_item()["conectado"]), (["Lista de compras"], True))
        self.g.gmail_mark = True
        self.consents()
        self.pg.wait_for_selector('[data-a="emails-conferir"]')
        self.assertIn("De quem", self.board())
        self.assertEqual(self.pg.locator('[data-a="google-sair"]').count(), 1, "o Sair da conta, uma vez, no quadro das planilhas")

    def test_as_duas_antes_de_entrar_e_com_o_login_vencido(self):
        """O login aparece uma vez só, no quadro da primeira chave ligada."""
        self.is_enabled(enter=False)
        self.with_emails(enter=False)
        self.card()
        self.sees("#google .yt-learn-more", "Ative o Google Planilhas, o Google Drive e o Gmail no mesmo projeto.")
        self.assertEqual((self.board().split("\n")[-1], self.pg.locator("#f-g-end").count()), ("Falta entrar com o Google", 1))
        self.g.enter(self.account, (READ_GMAIL,))
        self.account._expired()
        self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
        self.sees("#google .status.error", "O login do Google venceu.")
        self.assertEqual((self.board().split("\n")[-1], self.pg.locator("#f-g-end").count()), ("Falta entrar com o Google", 1))

    def test_sem_as_planilhas_o_quadro_tem_o_sair(self):
        self.with_emails(gmail=False)
        self.card()
        self.sees("#google .sub-box", "Falta permitir o Gmail", "Sair da conta")
        self.pg.click('[data-a="google-sair"]')
        self.notice("Você saiu da conta.")
        self.sees("#google .sub-box", "Falta entrar com o Google", "Apagar o ID do cliente")

    def test_com_a_ia_desligada(self):
        S.save_config({"ia_on": False})
        self.open_(waits="#app .header")
        self.pg.click('.header-bts [data-a="mais"]')
        self.pg.click('.more-list [data-a="opcoes"]')
        self.sees("#emails-chave", "viram mensagem nos Gráficos e no celular.")


class TheBoard(FromScreen):
    def test_de_quem(self):
        self.with_emails()
        self.card()
        self.sees("#google .sub-box", "O CorrerIA lê só os e-mails de quem está marcado.")
        # o Outro abre e fecha o campo; vazio, diz e não grava
        self.pg.click('[data-a="emails-outro"]')
        self.sees("#google .sub-box", "Um endereço, ou só o que vem depois do @.")
        self.assertEqual(self.pg.evaluate("document.activeElement.id"), "f-gov-from")
        self.pg.click('[data-a="emails-outro"]')
        self.assertEqual(self.pg.locator("#f-gov-from").count(), 0)
        self.pg.click('[data-a="emails-outro"]')
        self.pg.click('[data-a="emails-de-salvar"]')
        self.notice("Escreva um endereço, ou só o que vem depois do @.")
        self.assertEqual(self.pg.get_attribute("#f-gov-from", "aria-invalid"), "true")
        # um endereço de qualquer pessoa: o servidor diz por quê, e o que se escreveu fica, também quando a tela se redesenha
        self.pg.fill("#f-gov-from", "gmail.com")
        self.pg.click('[data-a="emails-de-salvar"]')
        self.notice("Qualquer pessoa pode ter um endereço gmail.com. Escreva o endereço inteiro.")
        self.assertEqual(self.pg.get_attribute("#f-gov-from", "aria-invalid"), "true")
        self.pg.evaluate("window.CORRERIA_TESTE.render()")
        self.assertEqual(self.pg.input_value("#f-gov-from"), "gmail.com")
        self.pg.fill("#f-gov-from", " Avisos@Pedagio.exemplo.com.br ")
        self.pg.press("#f-gov-from", "Enter")  # o mesmo que o Salvar
        self.pg.wait_for_selector("#f-gov-from", state="detached")
        self.assertEqual(self.group("De quem"), [["Todo endereço .gov.br", True], ["avisos@pedagio.exemplo.com.br", True], ["Outro", False]])
        self.pg.click('[data-a="emails-outro"]')
        self.assertEqual(self.pg.input_value("#f-gov-from"), "", "limpo para o próximo")
        self.pg.click('[data-a="emails-outro"]')
        # o mesmo toque tira; o endereço some da tela, e o Desfazer o traz de volta
        self.pg.click('[data-a="emails-de"][data-v="avisos@pedagio.exemplo.com.br"]')
        self.notice("Sem os e-mails de avisos@pedagio.exemplo.com.br")
        self.assertEqual(self.group("De quem"), [["Todo endereço .gov.br", True], ["Outro", False]])
        self.pg.click("#toast .toast-a")
        self.pg.wait_for_selector('[data-a="emails-de"][data-v="avisos@pedagio.exemplo.com.br"].on')
        self.pg.click('[data-a="emails-de"][data-v="avisos@pedagio.exemplo.com.br"]')
        self.pg.wait_for_selector('[data-a="emails-de"][data-v="avisos@pedagio.exemplo.com.br"]', state="detached")
        # ninguém marcado: diz o que fazer, e o Conferir agora espera
        self.pg.click('[data-a="emails-de"][data-v="gov.br"]')
        self.sees("#google .sub-box", "Escolha de quem são os e-mails.")
        self.assertEqual((S.EMAILS.choices()["remetentes"], self.pg.is_disabled('[data-a="emails-conferir"]')), ([], True))
        self.pg.click('[data-a="emails-de"][data-v="gov.br"]')
        self.pg.wait_for_selector('[data-a="emails-conferir"]:not([disabled])')
        self.assertEqual(S.EMAILS.choices()["remetentes"], ["gov.br"])

    def test_de_quanto_em_quanto_tempo(self):
        self.with_emails()
        self.card()
        chooses = '#google [data-a="gov-minutos"]'
        for v, spoken in ((15, "15 min"), (360, "6 horas"), (1440, "1 dia"), (60, "1 hora")):
            self.pg.click(f'{chooses}[data-v="{v}"]')
            self.notice(f"Confere os e-mails a cada {spoken}")
            self.assertEqual(S.EMAILS.choices()["minutos"], v)
        # o Outro, em horas: só abre o campo; fora do limite, diz e não grava
        self.pg.click(f'{chooses}[data-v="outro"]')
        self.sees("#google .sub-box", "De 1 a 168 horas.")
        for n in ("0", "169"):
            self.pg.fill("#time-gov_minutos", n)
            self.pg.click("#time-gov_minutos-ok")
            self.notice("De 1 a 168 horas.")
            self.assertEqual(S.EMAILS.choices()["minutos"], 60)
        self.pg.fill("#time-gov_minutos", "168")
        self.pg.press("#time-gov_minutos", "Enter")
        self.notice("Confere os e-mails a cada 168 horas")
        self.assertEqual((S.EMAILS.choices()["minutos"], self.pg.input_value("#time-gov_minutos")), (10080, "168"))
        self.reload()
        self.pg.wait_for_selector("#ch-txt")
        self.options("apps")
        self.pg.wait_for_selector("#time-gov_minutos")
        self.assertEqual((self.pg.input_value("#time-gov_minutos"), self.group("Conferir a cada")[-1]), ("168", ["Outro", True]), "guardado fora das prontas: o Outro já aberto")
        # um dos prontos escrito no Outro: o pronto fica marcado, e o campo fecha
        self.pg.fill("#time-gov_minutos", "1")
        self.pg.click("#time-gov_minutos-ok")
        self.notice("Confere os e-mails a cada 1 hora")
        self.pg.wait_for_selector("#time-gov_minutos", state="detached")
        self.assertEqual(self.group("Conferir a cada")[2], ["1 hora", True])

    def test_quem_recebe_e_o_testar(self):
        self.with_emails()
        self.card()
        self.pg.click('#google [data-a="emails-pessoa"][data-v="person.beto"]')
        self.pg.wait_for_selector('#google [data-a="emails-pessoa"][data-v="person.beto"].on')
        self.assertEqual(sorted(S.EMAILS.choices()["recebe"]), ["person.ana", "person.beto"])
        self.pg.click('#google [data-a="emails-testar"]')
        self.notice("Aviso enviado para o seu celular.")
        self.assertEqual(self.notices, [("mobile_app_celular_da_ana", "CorrerIA · 🏛️ E-mails do governo", "Teste: é assim que chega o aviso de um e-mail do governo.", "/app/correria/agora")])
        for p in ("person.beto", "person.ana"):
            self.pg.click(f'#google [data-a="emails-pessoa"][data-v="{p}"]')
            self.pg.wait_for_selector(f'#google [data-a="emails-pessoa"][data-v="{p}"]:not(.on)')
        self.sees("#google .sub-box", "Escolha quem recebe.")
        self.assertTrue(self.pg.is_disabled('[data-a="emails-conferir"]'))
        # quem não tem celular ligado recebe na Conversa
        self.pg.click('#google [data-a="emails-pessoa"][data-v="person.carla"]')
        self.sees("#google .sub-box", "Sem celular para Carla")
        self.assertNotIn("Escolha quem recebe.", self.board())

    def test_conferir_agora_e_a_volta_sozinha(self):
        """Enquanto a IA lê, o botão espera; a tela relê sozinha e diz quantos chegaram."""
        self.with_emails()
        self.card()
        self.pg.click('[data-a="emails-conferir"]')
        self.pg.wait_for_selector("#gov-last", timeout=15000)
        self.assertEqual(self.text("#gov-last"), "Última vez: hoje às 15:00, nada novo.")
        release = threading.Event()
        self.addCleanup(release.set)
        self.ai_says = lambda request: release.wait(20) and IPVA
        self.clock[0] += 60
        for m in ("m1", "m2"):
            self.g.arrives(m, self.clock[0], subject="IPVA 2027", html=HTML)
        self.clock[0] += 120
        self.pg.click('[data-a="emails-conferir"]')
        self.pg.wait_for_selector('[data-a="emails-conferir"][disabled]')
        self.assertEqual(self.text('[data-a="emails-conferir"]'), "Conferindo…")
        release.set()
        self.pg.wait_for_selector('[data-a="emails-conferir"]:not([disabled])', timeout=20000)
        self.assertEqual((self.text("#gov-last"), self.text('[data-a="emails-conferir"]')), ("Última vez: hoje às 15:03, 2 novos.", "Conferir agora"))
        self.arrives("m3")
        self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
        self.sees("#gov-last", "1 novo.")

    def test_cada_erro_com_o_proximo_passo(self):
        self.with_emails()
        self.emails.check()
        self.g.errors = [(403, DISABLED_ONE)]
        with self.assertRaises(Exception):
            self.emails.check()
        self.card()
        self.sees("#google .status.error", "Falta ativar a API do Gmail. Depois de ativar, espere alguns minutos e toque em Conferir agora.", "Ativar a API")
        self.assertEqual(self.pg.evaluate("(a => [a.href, a.target, a.rel.includes('noopener')])(document.querySelector('#google .status.error a'))"),
                         ["https://console.cloud.google.com/flows/enableapi?apiid=gmail.googleapis.com", "_blank", True])
        self.contrast("#google .status.error", "#google .tip-text", "#google .chip", "#google .lead")
        # sem link, só a frase; a leitura que dá certo tira o erro
        self.g.errors = [error(400, "failedPrecondition", "Mail service not enabled", "FAILED_PRECONDITION")]
        with self.assertRaises(Exception):
            self.emails.check()
        self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
        self.sees("#google .status.error", "Essa conta do Google não tem o Gmail. Entre com a conta que recebe os e-mails.")
        self.assertEqual(self.pg.locator("#google .status.error a").count(), 0)
        self.emails.check()
        self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
        self.pg.wait_for_selector("#google .status.error", state="detached")

    def test_o_servidor_que_recusa(self):
        self.with_emails()
        self.card(before=lambda pg: self.fail_now("**/api/emails/**", "O servidor caiu.", pg=pg))
        for tap in ('[data-a="emails-ligar"]', '[data-a="emails-de"]', '[data-a="emails-testar"]', '[data-a="emails-conferir"]'):
            self.pg.evaluate("document.querySelector('#toast').innerHTML = '<span class=toast-t></span>'")
            self.pg.click("#google " + tap)
            self.notice("O servidor caiu.")
        self.assertEqual(self.pg.get_attribute('[data-a="emails-ligar"]', "aria-checked"), "true")


class InConversation(FromScreen):
    def the_three(self, *apps, **kw):
        """Três e-mails que já chegaram (um aviso, um prazo e uma conta), com a conversa deles aberta como o toque no aviso abre."""
        self.the_apps(S, *apps)
        self.with_emails()
        self.emails.check()
        self.arrives("m1", NOTICE, subject="Horário de fim de ano", html="<p>O atendimento volta no dia 04/01/2027.</p>")
        self.arrives("m2", DUE_DATE)
        self.arrives("m3")
        self.open_(**kw)
        self.pg.click('.header-bts [data-a="conversas"]')
        self.pg.click('#conv-body [data-a="conv-abrir"]')
        self.pg.wait_for_selector('.ch-msg[data-gov="m3"]')

    def bts(self, mid):
        """[(o botão, o nome dele para quem não enxerga, marcado)] de um e-mail."""
        return self.pg.evaluate("m => [...document.querySelectorAll(`[data-gov=\"${m}\"] button`)].map(b => [b.innerText.trim(), b.getAttribute('aria-label') || '', b.getAttribute('aria-pressed')])", mid)

    def plays(self, mid, action):
        self.pg.click(f'[data-gov="{mid}"] [data-a="{action}"]')

    def test_as_mensagens(self):
        self.the_apps(S)
        self.with_emails()
        self.emails.check()
        self.arrives("m2", DUE_DATE)
        self.arrives("m3")
        self.open_()
        # conta nas não lidas, sem trocar a conversa que estava aberta; aberta, elas estão lidas
        self.pg.wait_for_function("document.querySelector('.header-bts [data-a=\"conversas\"] .n-behind').textContent === '2'")
        self.assertEqual(self.pg.locator(".ch-msg").count(), 0)
        self.pg.click('.header-bts [data-a="conversas"]')
        self.sees("#conv-body", "E-mails do governo")
        self.pg.click('#conv-body [data-a="conv-abrir"]')
        self.pg.wait_for_selector('.ch-msg[data-gov="m3"]')
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('.ch-msg .ch-bubble')].map(b => b.innerText.replace(/\\u00a0/g, ' ').split('\\n').filter(x => x.trim()))"),
                         [["Recadastramento", "Órgão Exemplo (exemplo.gov.br), 25/12/2026", "Falta confirmar os dados.", "Até 31/01/2027", "Confira no site ou no aplicativo do órgão."],
                          ["IPVA do carro", "Órgão Exemplo (exemplo.gov.br), 25/12/2026", "O IPVA de 2027 está pronto para pagar.", "R$ 830,00, vence em 15/01/2027", "Confira no site ou no aplicativo do órgão."]])
        self.assertEqual((self.bts("m2"), self.bts("m3")), ([["Pôr no calendário", "", "false"], ["Dispensar", "", None]], [["Pôr nas contas", "", "false"], ["Dispensar", "", None]]))
        self.assertEqual(self.pg.locator(".ch-msg a").count(), 0, "nenhum link do e-mail")
        self.assertNotIn("golpe.com", self.pg.content())
        self.pg.wait_for_function("document.querySelector('.header-bts [data-a=\"conversas\"] .n-behind').hidden")
        self.when(lambda: not S.unread("u-ana"))
        self.assertEqual(S.unread("u-ana"), {})
        # a que chega com a conversa aberta aparece sozinha, com os botões
        self.arrives("m4", NOTICE, subject="Horário de fim de ano", html="<p>O atendimento volta no dia 04/01/2027.</p>")
        self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
        self.pg.wait_for_selector('.ch-msg[data-gov="m4"] [data-a="gov-dispensar"]')
        self.assertEqual(self.bts("m4"), [["Dispensar", "", None]])

    def test_por_nas_contas_e_tirar(self):
        self.the_three()
        # o primeiro toque só pergunta, dizendo o que vai para onde
        self.plays("m3", "gov-pede")
        self.assertEqual((self.text('[data-gov="m3"] .ch-others > span').replace("\xa0", " "), [b[0] for b in self.bts("m3")], self.gas_stations), ("Pôr IPVA do carro nas contas do GerencIA: R$ 830,00, vence em 15/01/2027?", ["Não", "Sim"], {}))
        self.plays("m3", "gov-nao")
        self.assertEqual((self.bts("m3")[0], self.gas_stations), (["Pôr nas contas", "", "false"], {}))
        self.plays("m3", "gov-pede")
        self.plays("m3", "gov-sim")
        self.notice("Posto nas contas")
        self.assertEqual(self.bts("m3"), [["Nas contas", "Tirar das contas", "true"], ["Dispensar", "", None]])
        self.assertEqual([(app, p["descricao"], p["valor"], p["data"], p["pago"]) for app, p in self.gas_stations.values()], [("gerencia", "IPVA do carro", 830, "2027-01-15", False)])
        colors = self.pg.evaluate("[...document.querySelectorAll('.ch-msg [data-a=\"gov-pede\"]')].map(b => getComputedStyle(b).backgroundColor)")
        self.assertEqual((len(colors), len(set(colors))), (2, 2), "o que já está lá fica marcado também na cor")
        # o mesmo botão tira, também com o Sim
        self.plays("m3", "gov-pede")
        self.assertEqual(self.text('[data-gov="m3"] .ch-others > span'), "Tirar IPVA do carro das contas do GerencIA?")
        self.plays("m3", "gov-sim")
        self.notice("Tirado das contas")
        self.assertEqual((self.bts("m3")[0], self.gas_stations), (["Pôr nas contas", "", "false"], {}))

    def test_por_no_calendario(self):
        self.the_three()
        self.plays("m2", "gov-pede")
        self.assertEqual(self.text('[data-gov="m2"] .ch-others > span'), "Pôr Recadastramento no calendário do CronologIA, em 31/01/2027?")
        self.plays("m2", "gov-sim")
        self.notice("Posto no calendário")
        self.assertEqual(self.bts("m2")[0], ["No calendário", "Tirar do calendário", "true"])
        self.assertEqual([(app, p["titulo"], p["data"]) for app, p in self.gas_stations.values()], [("cronologia", "Recadastramento", "2027-01-31")])
        self.plays("m2", "gov-pede")
        self.assertEqual(self.text('[data-gov="m2"] .ch-others > span'), "Tirar Recadastramento do calendário do CronologIA?")

    def test_a_conta_sem_vencimento(self):
        self.the_apps(S)
        self.with_emails()
        self.arrives("m1", dict(IPVA, vencimento=""))
        self.open_()
        self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
        self.pg.click('.header-bts [data-a="conversas"]')
        self.pg.click('#conv-body [data-a="conv-abrir"]')
        self.plays("m1", "gov-pede")
        self.assertEqual(self.text('[data-gov="m1"] .ch-others > span').replace("\xa0", " "), "Pôr IPVA do carro nas contas do GerencIA: R$ 830,00, com a data de hoje?")

    def test_enquanto_o_app_recebe_e_quando_ele_recusa(self):
        self.the_three()
        release, correct = threading.Event(), self.home["gerencia"]["lancar"]
        self.addCleanup(release.set)
        self.home["gerencia"]["lancar"] = lambda a: release.wait(20) and (400, "O mês está fechado.")
        self.plays("m3", "gov-pede")
        self.plays("m3", "gov-sim")
        self.pg.wait_for_selector('[data-gov="m3"] [data-a="gov-sim"][disabled]')
        self.assertEqual((self.text('[data-gov="m3"] [data-a="gov-sim"]'), self.pg.is_disabled('[data-gov="m3"] [data-a="gov-nao"]')), ("Pondo…", True))
        release.set()
        self.notice("O mês está fechado.")
        self.assertEqual(self.bts("m3")[0], ["Pôr nas contas", "", "false"], "os botões voltam, para tentar de novo")
        self.home["gerencia"]["lancar"] = correct
        self.plays("m3", "gov-pede")
        self.plays("m3", "gov-sim")
        self.notice("Posto nas contas")

    def test_dispensar_e_desfazer(self):
        self.the_three()
        self.plays("m2", "gov-dispensar")
        self.notice("E-mail dispensado")
        self.assertEqual((self.bts("m2"), self.pg.locator('.ch-msg[data-gov="m2"]').count()), ([], 1), "a mensagem fica")
        self.pg.click("#toast .toast-a")
        self.pg.wait_for_selector('[data-gov="m2"] [data-a="gov-dispensar"]')
        self.assertEqual(self.bts("m2")[0][0], "Pôr no calendário")

    def test_a_mensagem_tocada_fica_no_lugar(self):
        """A conversa, ao ser redesenhada, vai para o fim: o toque numa mensagem de antes não pode levar a pessoa embora."""
        self.the_three(height=620)  # mais baixa, a barra de escrever cobre o Não, e quem rola é o Playwright
        where = "document.querySelector('.ch-msg[data-gov=\"m2\"] .ch-bubble').getBoundingClientRect().top"
        self.pg.evaluate("window.scrollTo(0, 120)")
        before = self.pg.evaluate(where)
        for a in ("gov-pede", "gov-nao", "gov-pede", "gov-sim"):
            self.plays("m2", a)
            self.pg.wait_for_timeout(60)
            self.assertAlmostEqual(self.pg.evaluate(where), before, delta=3, msg=a)
        self.notice("Posto no calendário")
        self.assertAlmostEqual(self.pg.evaluate(where), before, delta=3)
        self.plays("m2", "gov-dispensar")
        self.notice("E-mail dispensado")
        self.assertAlmostEqual(self.pg.evaluate(where), before, delta=3)

    def test_quem_le_o_meio_da_conversa_fica_onde_esta(self):
        """A mensagem que chega sozinha redesenha a tela: quem está no fim vai com ela, e quem está lendo o meio, não."""
        self.the_three(height=620)
        read_items = lambda: (self.pg.wait_for_function("!Object.keys(CORRERIA_TESTE.S.ch.novas).length && !CORRERIA_TESTE.S.ch.lendo"), self.when(lambda: not S.unread("u-ana")))  # noqa: E731
        read_items()
        where = "document.querySelector('.ch-msg[data-gov=\"m1\"]').getBoundingClientRect().top"
        self.pg.evaluate("window.scrollTo(0, 40)")
        before = self.pg.evaluate(where)
        self.arrives("m4")
        self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
        self.pg.wait_for_selector('.ch-msg[data-gov="m4"]')
        self.pg.wait_for_timeout(200)
        self.assertAlmostEqual(self.pg.evaluate(where), before, delta=3)
        # outra coisa da casa mudou: a tela também é redesenhada
        S.save_config({"planilhas_on": True})
        self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
        self.pg.wait_for_function("CORRERIA_TESTE.S.e.google.ligado")
        self.assertAlmostEqual(self.pg.evaluate(where), before, delta=3)
        # outra pessoa dispensou um de cima: ele perde os botões, e a mensagem que se lê não sobe
        read_items()
        na_m3 = where.replace("m1", "m3")
        self.pg.evaluate("document.querySelector('.ch-msg[data-gov=\"m3\"]').scrollIntoView({block: 'center'})")
        before = self.pg.evaluate(na_m3)
        S.EMAILS.dismiss("m1")
        self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
        self.pg.wait_for_function("!document.querySelector('.ch-msg[data-gov=\"m1\"] button')")
        self.assertAlmostEqual(self.pg.evaluate(na_m3), before, delta=3)
        missing = "(r => r.scrollHeight - r.clientHeight - r.scrollTop)(document.scrollingElement)"
        self.pg.evaluate("window.scrollTo(0, 99999)")
        self.assertLess(self.pg.evaluate(missing), 8)
        read_items()
        self.arrives("m5")
        self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
        self.pg.wait_for_selector('.ch-msg[data-gov="m5"]')
        self.pg.wait_for_function(missing + " < 8")

    def test_o_teclado_chega_ao_sim(self):
        self.the_three()
        self.plays("m3", "gov-pede")
        for src, key_name, to in (("gov-nao", "Tab", "gov-sim"), ("gov-sim", "Shift+Tab", "gov-nao")):
            self.pg.focus(f'[data-gov="m3"] [data-a="{src}"]')
            self.pg.keyboard.press(key_name)
            self.assertEqual(self.pg.evaluate("document.activeElement.dataset.a"), to)

    def test_o_toque_no_aviso_do_celular(self):
        """Dentro do Home Assistant, com o app já aberto: cada aviso abre a conversa dos e-mails, da tela em que a pessoa estiver."""
        self.the_three()
        cid = next(iter(x["id"] for x in S._screen_from(S.read_json(S.CONVERSATIONS_FILE), "u-ana")["lista"] if x.get("gov")))
        home = '<!doctype html><meta charset="utf-8"><body style="margin:0"><iframe id="ha" src="/" style="width:390px;height:844px;border:0"></iframe>'
        self.pg.route("**/casa-de-teste", lambda r: r.fulfill(body=home, content_type="text/html"))
        self.pg.goto(self.url + "casa-de-teste")
        fr = self.pg.query_selector("#ha").content_frame()
        fr.wait_for_selector("#ch-txt")
        for screen, mid in (("opcoes", "m1"), ("agora", "m2"), ("", "m3")):
            fr.evaluate("t => { const T = window.CORRERIA_TESTE; T.S.ch.msgs = []; T.S.tela = t; T.render(); }", screen)
            self.assertEqual(fr.locator(".ch-msg").count(), 0)
            self.pg.evaluate("p => document.getElementById('ha').contentWindow.postMessage({ type: 'home-assistant/properties', route: { path: p } }, '*')", f"/conversa/{cid}/{mid}")
            fr.wait_for_selector(f'.ch-msg[data-gov="{mid}"]')
            self.assertEqual(fr.evaluate("[CORRERIA_TESTE.S.tela, CORRERIA_TESTE.S.ch.conversa]"), ["", cid], screen)

    def test_so_com_o_app_ligado(self):
        self.the_three("cronologia")
        self.assertEqual([[b[0] for b in self.bts(m)] for m in ("m1", "m2", "m3")], [["Dispensar"], ["Pôr no calendário", "Dispensar"], ["Pôr no calendário", "Dispensar"]])

    def test_o_que_nao_passou_na_conferencia(self):
        self.with_emails()
        self.emails.check()
        self.arrives("m1", air="mx.google.com; dmarc=fail header.from=exemplo.gov.br", subject="Multa: pague agora")
        self.open_()
        self.pg.click('.header-bts [data-a="conversas"]')
        self.pg.click('#conv-body [data-a="conv-abrir"]')
        self.pg.wait_for_selector(".ch-bubble.fake")
        self.assertEqual(self.text(".ch-bubble.fake"), "Um e-mail que se diz do governo não passou na conferência do Gmail. Não abra os links desse e-mail.")
        self.assertEqual((self.pg.locator(".ch-bubble.fake svg").count(), self.pg.locator("[data-gov] button").count(), "pague agora" in self.pg.content(), self.notices), (1, 0, False, []))

    def test_o_sim_de_uma_mudanca_continua(self):
        """O e-mail que chega depois não esconde o Sim e o Não do que a pessoa pediu na mesma conversa."""
        self.the_apps(S)
        self.with_emails()
        self.arrives("m1")
        cid = S._screen_from(S.read_json(S.CONVERSATIONS_FILE), "u-ana")["lista"][0]["id"]
        request = {"papel": "ia", "texto": "Vou apagar a lista. Posso?", "em": "2026-12-25T15:00:00-03:00", "confirmar": True}
        S._change_screen("u-ana", lambda t: (t.update(atual=cid), t["lista"][0]["mensagens"].append(request)))
        self.arrives("m2", DUE_DATE)
        self.open_()
        self.pg.wait_for_selector('.ch-msg[data-gov="m2"]')
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('.ch-msg')].map(m => [...m.querySelectorAll('button')].map(b => b.innerText.trim()))"),
                         [["Pôr nas contas", "Dispensar"], ["Não", "Sim", "Ouvir"], ["Pôr no calendário", "Dispensar"]])

    def test_a_resposta_de_uma_chave_nao_leva_os_botoes(self):
        """Só a leitura e os botões dos e-mails trazem os que chegaram; depois de mexer numa chave, eles continuam na conversa."""
        self.the_three()
        before = self.pg.evaluate("CORRERIA_TESTE.S.e.emails.itens.map(i => i.id)")
        self.assertEqual(sorted(before), ["m1", "m2", "m3"])
        self.options("apps")
        self.pg.click('#google [data-a="gov-minutos"][data-v="360"]')
        self.notice("Confere os e-mails a cada 6 horas")
        self.assertEqual(self.pg.evaluate("CORRERIA_TESTE.S.e.emails.itens.map(i => i.id)"), before)


class NoAI(FromScreen):
    def test_o_suspeito_e_as_nao_lidas(self):
        """Sem a Conversa, o alerta do e-mail falso também fica nos Gráficos, e o número das não lidas, que não teria o que abrir, some."""
        self.the_apps(S)
        self.with_emails()
        self.emails.check()
        self.arrives("m1")
        self.assertTrue(S.unread("u-ana"))
        S.save_config({"ia_on": False})
        self.arrives("m2", air="mx.google.com; dmarc=fail header.from=exemplo.gov.br", subject="Multa: pague agora")
        self.open_(waits="#gov-emails")
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('.n-behind')].filter(x => !x.hidden).map(x => x.outerHTML)"), [])
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#gov-emails [data-gov=\"m2\"] > span')].map(s => s.innerText.split('\\n').filter(x => x.trim()))"),
                         [["E-mail suspeito", "25/12/2026", "Um e-mail que se diz do governo não passou na conferência do Gmail. Não abra os links desse e-mail."]])
        self.assertEqual((self.pg.locator('#gov-emails [data-gov="m2"] button').all_inner_texts(), "pague agora" in self.pg.content()), (["Dispensar"], False))
        self.pg.click('#gov-emails [data-a="gov-dispensar"][data-v="m2"]')
        self.pg.wait_for_selector('#gov-emails [data-gov="m2"]', state="detached")
        self.assertEqual(self.pg.locator("#gov-emails li").count(), 1)

    def test_no_alto_dos_graficos(self):
        """Com a IA desligada não há Conversa: o assunto, de quem e o dia ficam no alto dos Gráficos, e o aviso no celular abre neles."""
        self.the_apps(S)
        self.with_emails()
        self.emails.check()
        self.arrives("m1")
        S.save_config({"ia_on": False})
        self.arrives("m2", None, subject="Aviso <b>novo</b> da prefeitura", html="<p>Leia.</p>")
        self.open_(waits="#gov-emails")
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#gov-emails li > span')].map(s => s.innerText.replace(/\\u00a0/g, ' ').split('\\n').filter(x => x.trim()))"),
                         [["Aviso ‹b›novo‹/b› da prefeitura", "Órgão Exemplo (exemplo.gov.br) · 25/12/2026", "Confira no site ou no aplicativo do órgão."],
                          ["IPVA do carro", "Órgão Exemplo (exemplo.gov.br) · 25/12/2026", "O IPVA de 2027 está pronto para pagar. R$ 830,00, vence em 15/01/2027. Confira no site ou no aplicativo do órgão."]])
        self.assertTrue(self.notices[-1][3].endswith("/agora"), self.notices[-1])
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#gov-emails li')].map(l => [...l.querySelectorAll('button')].map(b => b.innerText.trim()))"), [["Dispensar"], ["Pôr nas contas", "Dispensar"]])
        self.pg.click('#gov-emails [data-a="gov-pede"]')
        self.pg.click('#gov-emails [data-a="gov-sim"]')
        self.notice("Posto nas contas")
        self.assertEqual([app for app, _ in self.gas_stations.values()], ["gerencia"])
        for m in ("m1", "m2"):
            self.pg.click(f'#gov-emails [data-a="gov-dispensar"][data-v="{m}"]')
            self.pg.wait_for_selector(f'#gov-emails [data-gov="{m}"]', state="detached")
        self.assertEqual(self.pg.locator("#gov-emails").count(), 0, "sem nenhum, sem o cartão")
        # com a IA, eles são da Conversa
        S.EMAILS.dismiss("m1", False)
        S.save_config({"ia_on": True})
        self.reload()
        self.pg.wait_for_selector("#ch-txt")
        self.pg.evaluate("() => { const T = window.CORRERIA_TESTE; T.S.tela = 'agora'; T.render(); }")
        self.assertEqual((self.pg.locator("#gov-emails").count(), self.pg.evaluate("CORRERIA_TESTE.S.e.emails.itens.length")), (0, 1))


class TheOtherTexts(FromScreen):
    def test_o_que_parou(self):
        """O aviso do alto diz o que parou e leva ao cartão."""
        self.with_emails()
        self.emails.check()
        self.open_()
        self.assertEqual(self.pg.locator('[data-a="ir-google"]').count(), 0)

        def says(awaited):
            self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
            self.sees("#app", awaited)
            self.assertEqual(self.text('[data-a="ir-google"]'), awaited)
        # só a permissão do Gmail saiu: param os e-mails, e as planilhas não
        S.save_config({"planilhas_on": True})
        self.g.errors = [error(403, "insufficientPermissions", "Request had insufficient authentication scopes.", "PERMISSION_DENIED")]
        with self.assertRaises(Exception):
            self.emails.check()
        says("Os e-mails do governo pararam: entre com o Google de novo.")
        self.account._expired()
        says("As planilhas do Google e os e-mails do governo pararam: entre com o Google de novo.")
        S.save_config({"planilhas_on": False})
        says("Os e-mails do governo pararam: entre com o Google de novo.")
        self.pg.click('[data-a="ir-google"]')
        self.sees("#google .status.error", "O login do Google venceu.")
        # quem nunca permitiu o Gmail vê no cartão, e não no alto da tela
        S.EMAILS.do_change({"on": False})
        S.EMAILS.do_change({"on": True})
        self.g.enter(self.account)
        self.pg.evaluate("history.back()")
        self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
        self.pg.wait_for_selector('[data-a="ir-google"]', state="detached")

    def test_o_comecar_do_zero(self):
        self.with_emails()
        self.open_()
        self.options("dados")
        t = self.sees("#app", "A Conta do Google sai. Os E-mails do governo desligam. Antes, o CorrerIA guarda uma cópia")
        self.assertNotIn("planilhas continuam", t)
        S.save_config({"planilhas_on": True})
        self.reload()
        self.pg.wait_for_selector("#ch-txt")
        self.options("dados")
        self.sees("#app", "A Conta do Google sai, e as planilhas continuam no seu Drive. Os E-mails do governo desligam.")

    def test_o_nome_no_uso_da_ia(self):
        self.open_()
        kinds = [{"tipo": k, "ia": i, "usd": 0.02, "entrada": 900, "saida": 80, "chamadas": 1} for k, i in (("email:claude", "claude"), ("email:gemini", "gemini"))]
        self.replace("**/api/estado", lambda e: e.update(custo_ia={"mes": 0.04, "hoje": 0.04, "ontem": 0, "tipos": kinds}))
        self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
        self.options("apps")
        for by, rows in (("linha", ["CorrerIA: Resumir os e-mails do governo (Claude API)", "CorrerIA: Resumir os e-mails do governo (Gemini API)"]), ("tipo", ["Resumir os e-mails do governo"])):
            self.pg.evaluate("p => { const T = window.CORRERIA_TESTE; T.S.usoPor = p; T.render(); }", by)
            for x in rows:
                self.sees("#uso", x)

    def test_a_regua(self):
        """O cartão em cada estado e os botões na Conversa e nos Gráficos, com nomes de 60 letras, em 320, 390 e 1280 px, nos dois temas."""
        self.the_apps(S)
        self.is_enabled("compras", enter=False)
        self.with_emails(minutos=5000)
        for r in ("avisos@pedagio-da-estrada-inteira.exemplo.com.br", "exemplo.org.br"):
            S.EMAILS.do_change({"remetente": r, "marca": True})
        self.emails.check()
        self.g.errors = [(403, DISABLED_ONE)]
        with self.assertRaises(Exception):
            self.emails.check()
        card = """(m) => { const C = window.CORRERIA_TESTE, S = C.S; S.tela = 'opcoes'; S.aba = 'apps'; S.outro.gov = true; Object.assign(S.e.emails, m); S.e.google.ligado = !m.so; C.render(); document.querySelector('#google').scrollIntoView(); }"""
        item = [{"id": "m1", "tipo": "conta", "titulo": "Imposto do carro", "resumo": "O imposto de 2027 está pronto.", "de": "Fazenda", "dia": "2026-12-25", "valor": 830, "vencimento": "2027-01-15",
                 "onde": "Confira no site ou no aplicativo do órgão.", "feito": ["calendario"], "botoes": ["contas", "calendario"]}]
        conversation = """([itens, ia, pede]) => { const C = window.CORRERIA_TESTE, S = C.S; S.tela = ''; S.e.ia_on = ia; S.e.emails.itens = itens; S.govPede = pede ? { id: 'm1', onde: 'contas', por: true } : null;
            S.ch.msgs = [{ papel: 'ia', texto: '*Imposto do carro*\\nFazenda, 25/12/2026\\nR$ 830,00, vence em 15/01/2027', app: 'CorrerIA', gov: 'm1' }, { papel: 'ia', texto: 'Um e-mail que se diz do governo não passou na conferência do Gmail.', app: 'CorrerIA', gov: 'm2', falso: true }]; C.render(); }"""
        screen_list = [(name, lambda pg, m=m: (pg.evaluate(card, m), pg.wait_for_selector("#google .sub-op"))) for name, m in (("as duas chaves", {}), ("só os e-mails", {"so": True}), ("falta permitir", {"permitido": False}))]
        screen_list += [(name, lambda pg, a=a, s=s: (pg.evaluate(conversation, [item, *a]), pg.wait_for_selector(s))) for name, a, s in (("na conversa", (True, False), ".ch-msg [data-a=gov-pede]"), ("a pergunta", (True, True), "[data-a=gov-sim]"),
                                                                                                                            ("sem a IA", (False, False), "#gov-emails"))]
        errors = Ruler(self.url, screen_list, is_ready="#app .header-bts, #sidebar", outside=["Ana", "Beto", "Carla"], error=False,
                      accepted=[(r"^toque: .*usage-bar", "as 7 barras do Uso da IA dividem a largura do celular de 320 px")]).measure()
        self.assertEqual(errors, [], "\n" + "\n".join(errors))


if __name__ == "__main__":
    unittest.main()
