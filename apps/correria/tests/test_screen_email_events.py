"""CorrerIA na tela: os Compromissos por e-mail no quadro dos E-mails do governo (a chave, os remetentes, o que falta) e a mensagem da Conversa com o
Pôr na agenda. Com o Google de mentira e a casa inventada; CORRERIA_PRINTS=<pasta> guarda as fotos."""
import unittest
import unittest.mock as mock

from tests.test_email_events import CLINIC, SAYS, TEXT
from tests.test_screen_gov_emails import FromScreen as Da170
from tests.test_screen_last_backup import SCREEN_LIST, HomeUpToDate
from tests.test_screen_states import S


class FromScreen(Da170):
    height, fits, photo = HomeUpToDate.height, HomeUpToDate.fits, HomeUpToDate.photo

    def setUp(self):
        super().setUp()
        p = mock.patch.object(S, "appointment_ai", lambda request: self.says)
        p.start()
        self.addCleanup(p.stop)
        self.says = SAYS

    def theme_name(self, wid, alt, theme_name):
        self.open_(width=wid, height=alt)
        self.pg.emulate_media(color_scheme=theme_name)
        self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'integracoes'; C.render(); }")
        self.pg.wait_for_selector("#google")

    def photo_of(self, sel, name):
        self.pg.locator(sel).scroll_into_view_if_needed()
        self.photo(name)

    def waits(self, **wants):
        for _ in range(200):
            c = S.EMAILS.choices()
            if all(c[k] == v for k, v in wants.items()):
                return
            self.pg.wait_for_timeout(20)
        self.assertEqual({k: S.EMAILS.choices()[k] for k in wants}, wants)


class TheBoard(FromScreen):
    def test_a_chave_e_os_remetentes(self):
        self.the_apps(S, "cronologia")
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                S.EMAILS._write({})
                self.with_emails(enter=not self.account.public_item()["conectado"])
                self.theme_name(wid, alt, theme_name)
                sw = '[data-a="agenda-ligar"]'
                self.pg.wait_for_selector(sw)
                self.assertEqual((self.pg.get_attribute(sw, "aria-checked"), self.pg.locator("#agenda-from").count()), ("false", 0), "de início, desligada")
                self.sees("#agenda-key", "Quando chega passagem, consulta ou ingresso, o celular pergunta se põe na agenda.")
                self.pg.click(sw)
                self.notice("Compromissos por e-mail ligados")
                self.sees("#agenda-from", "O da companhia aérea, da clínica ou da loja de ingressos. Um endereço, ou só o que vem depois do @.")
                self.assertNotEqual(self.pg.evaluate("document.activeElement.id"), "f-agenda-from", "nada abre o teclado sozinho")
                self.photo_of("#agenda-from", f"176-vazio-{wid}")
                self.pg.click("#agenda-from-ok")
                self.notice("Escreva um endereço, ou só o que vem depois do @.")
                self.pg.fill("#f-agenda-from", "gov.br")
                self.pg.click("#agenda-from-ok")
                self.notice("Escreva o endereço inteiro do órgão.")
                self.pg.fill("#f-agenda-from", " @Clinica.exemplo.com.br ")
                self.pg.press("#f-agenda-from", "Enter")
                self.waits(agenda=["clinica.exemplo.com.br"])
                self.pg.wait_for_selector("#f-agenda-from", state="detached")
                self.pg.click('[data-a="agenda-outro"]')
                self.pg.fill("#f-agenda-from", "passagens@linhaazul.exemplo.com.br")
                self.pg.click("#agenda-from-ok")
                self.waits(agenda=["clinica.exemplo.com.br", "passagens@linhaazul.exemplo.com.br"])
                self.pg.wait_for_selector("#f-agenda-from", state="detached")
                self.assertEqual(self.group("De quem são os compromissos"), [["clinica.exemplo.com.br", True], ["passagens@linhaazul.exemplo.com.br", True], ["Outro", False]])
                self.assertEqual(self.group("De quem"), [["Todo endereço .gov.br", True], ["Outro", False]], "a outra lista fica como estava")
                gap = self.pg.evaluate("document.querySelector('#agenda-key').getBoundingClientRect().top - document.querySelector('#google [data-a=\"emails-testar\"]').getBoundingClientRect().bottom")
                self.assertGreaterEqual(round(gap), 16, "a chave não encosta no Testar")
                for b in ('[data-a="agenda-de"]', '[data-a="agenda-outro"]'):
                    self.assertGreaterEqual(self.height(b), 50)
                self.fits()
                self.photo_of("#agenda-from", f"176-remetentes-{wid}")
                self.contrast("#agenda-key span", "#agenda-from .chip.on")
                # o mesmo toque tira, e o Desfazer traz de volta
                self.pg.click('[data-a="agenda-de"][data-v="clinica.exemplo.com.br"]')
                self.notice("Sem os compromissos de clinica.exemplo.com.br")
                self.waits(agenda=["passagens@linhaazul.exemplo.com.br"])
                self.pg.click("#toast .toast-a")
                self.waits(agenda=["passagens@linhaazul.exemplo.com.br", "clinica.exemplo.com.br"])
                # só com os compromissos, o Conferir agora vale
                self.pg.click('[data-a="emails-de"][data-v="gov.br"]')
                self.waits(remetentes=[])
                self.pg.wait_for_selector('[data-a="emails-conferir"]:not([disabled])')
                self.pg.click(sw)
                self.notice("Compromissos por e-mail desligados")
                self.pg.wait_for_selector('[data-a="emails-conferir"][disabled]')

    def test_o_que_falta(self):
        self.with_emails()
        self.card(width=320, height=700)
        self.sees("#agenda-key", "Precisa do CronologIA ligado aqui.")
        self.assertTrue(self.pg.is_disabled('[data-a="agenda-ligar"]'))
        self.photo_of("#agenda-key", "176-falta-320")
        self.the_apps(S, "cronologia")
        S.save_config({"ia_on": False})
        self.addCleanup(S.save_config, {"ia_on": True})
        self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
        self.pg.wait_for_selector("#agenda-key", state="detached")  # quem acha o compromisso é a IA: some com ela
        self.pg.wait_for_selector("#deliveries-key")
        S.save_config({"ia_on": True})
        self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
        self.pg.wait_for_selector("#agenda-key")


class InConversation(FromScreen):
    def test_por_na_agenda(self):
        self.the_apps(S, "cronologia")
        self.with_emails()
        S.EMAILS.do_change({"agenda_on": True})
        S.EMAILS.do_change({"agenda": "clinica.exemplo.com.br", "marca": True})
        for n, (wid, alt, theme_name) in enumerate(SCREEN_LIST):
            with self.subTest(largura=wid):
                self.gas_stations.clear()
                self.says = {**SAYS, "data": f"2027-01-{12 + n}"}
                self.arrives(f"a{n}", **{**CLINIC, "html": f"<p>{TEXT.replace('12/01', f'{12 + n}/01')}</p>"})
                self.assertEqual(self.notices[-1][:2], ("mobile_app_celular_da_ana", "CorrerIA · 📅 Pôr na agenda?"))
                self.open_(width=wid, height=alt)
                self.pg.emulate_media(color_scheme=theme_name)
                cid = next(x["id"] for x in S._screen_from(S.read_json(S.CONVERSATIONS_FILE), "u-ana")["lista"] if x.get("agenda"))
                S._change_screen("u-ana", lambda t: t.update(atual=cid))
                self.reload()
                m = f'[data-gov="a{n}"]'
                self.pg.wait_for_selector(f'{m} [data-a="gov-pede"]')
                self.sees(m, "Dentista", f"{12 + n}/01/2027, às 14:30", "Rua das Flores, 100, sala 3", "Clínica Exemplo (clinica.exemplo.com.br)", "Pôr na agenda", "Dispensar")
                self.assertNotIn("golpe", self.pg.inner_text(m))
                self.pg.click(f'{m} [data-a="gov-pede"]')
                self.sees(m, f"Pôr Dentista na agenda do CronologIA, em {12 + n}/01/2027, às 14:30?")
                self.pg.wait_for_timeout(300)
                self.fits()
                self.photo_of(m, f"176-conversa-{wid}")
                self.pg.click(f'{m} [data-a="gov-sim"]')
                self.notice("Posto na agenda")
                self.pg.wait_for_selector(f'{m} [data-a="gov-pede"][aria-pressed="true"]')
                self.assertEqual([p[1]["data"] for p in self.gas_stations.values()], [f"2027-01-{12 + n}"])
                self.assertEqual(self.pg.get_attribute(f'{m} [data-a="gov-pede"]', "title"), "Tirar da agenda")
                self.pg.click(f'{m} [data-a="gov-pede"]')
                self.sees(m, "Tirar Dentista da agenda do CronologIA?")
                self.pg.click(f'{m} [data-a="gov-sim"]')
                self.notice("Tirado da agenda")
                self.assertEqual(self.gas_stations, {})

    def test_com_a_ia_desligada_o_que_ja_chegou_fica_nos_graficos(self):
        self.the_apps(S, "cronologia")
        self.with_emails()
        S.EMAILS.do_change({"agenda_on": True})
        S.EMAILS.do_change({"agenda": "clinica.exemplo.com.br", "marca": True})
        self.arrives("a1", **{**CLINIC, "html": f"<p>{TEXT}</p>"})
        S.save_config({"ia_on": False})
        self.addCleanup(S.save_config, {"ia_on": True})
        self.open_(width=390, height=844, waits="#gov-emails")
        self.sees("#gov-emails", "Dentista", "12/01/2027, às 14:30. Rua das Flores, 100, sala 3", "Pôr na agenda")


if __name__ == "__main__":
    unittest.main()
