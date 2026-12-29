"""CorrerIA na tela: os Compromissos por e-mail no quadro dos E-mails do governo (a chave, os remetentes, o que falta) e a mensagem da Conversa com o
Pôr na agenda. Com o Google de mentira e a casa inventada; CORRERIA_PRINTS=<pasta> guarda as fotos."""
import unittest
import unittest.mock as mock

from tests.test_email_events import CLINICA, DIZ, TEXTO
from tests.test_screen_gov_emails import DaTela as Da170
from tests.test_screen_last_backup import TELAS, CasaEmDia
from tests.test_screen_states import S


class DaTela(Da170):
    altura, cabe, foto = CasaEmDia.altura, CasaEmDia.cabe, CasaEmDia.foto

    def setUp(self):
        super().setUp()
        p = mock.patch.object(S, "ia_do_compromisso", lambda pedido: self.diz)
        p.start()
        self.addCleanup(p.stop)
        self.diz = DIZ

    def tema(self, larg, alt, tema):
        self.abrir(largura=larg, altura=alt)
        self.pg.emulate_media(color_scheme=tema)
        self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'integracoes'; C.render(); }")
        self.pg.wait_for_selector("#google")

    def foto_de(self, sel, nome):
        self.pg.locator(sel).scroll_into_view_if_needed()
        self.foto(nome)

    def espera(self, **quer):
        for _ in range(200):
            c = S.EMAILS.escolhas()
            if all(c[k] == v for k, v in quer.items()):
                return
            self.pg.wait_for_timeout(20)
        self.assertEqual({k: S.EMAILS.escolhas()[k] for k in quer}, quer)


class OQuadro(DaTela):
    def test_a_chave_e_os_remetentes(self):
        self.os_apps(S, "cronologia")
        for larg, alt, tema in TELAS:
            with self.subTest(largura=larg):
                S.EMAILS._gravar({})
                self.com_emails(entrar=not self.conta.publico()["conectado"])
                self.tema(larg, alt, tema)
                sw = '[data-a="agenda-ligar"]'
                self.pg.wait_for_selector(sw)
                self.assertEqual((self.pg.get_attribute(sw, "aria-checked"), self.pg.locator("#agenda-de").count()), ("false", 0), "de início, desligada")
                self.ve("#agenda-chave", "A passagem, a consulta ou o ingresso chegou: o celular pergunta se põe na agenda.")
                self.pg.click(sw)
                self.aviso("Compromissos por e-mail ligados")
                self.ve("#agenda-de", "O da companhia aérea, da clínica ou da loja de ingressos. Um endereço, ou só o que vem depois do @.")
                self.assertNotEqual(self.pg.evaluate("document.activeElement.id"), "f-agenda-de", "nada abre o teclado sozinho")
                self.foto_de("#agenda-de", f"176-vazio-{larg}")
                self.pg.click("#agenda-de-ok")
                self.aviso("Escreva um endereço, ou só o que vem depois do @.")
                self.pg.fill("#f-agenda-de", "gov.br")
                self.pg.click("#agenda-de-ok")
                self.aviso("Escreva o endereço inteiro do órgão.")
                self.pg.fill("#f-agenda-de", " @Clinica.exemplo.com.br ")
                self.pg.press("#f-agenda-de", "Enter")
                self.espera(agenda=["clinica.exemplo.com.br"])
                self.pg.wait_for_selector("#f-agenda-de", state="detached")
                self.pg.click('[data-a="agenda-outro"]')
                self.pg.fill("#f-agenda-de", "passagens@linhaazul.exemplo.com.br")
                self.pg.click("#agenda-de-ok")
                self.espera(agenda=["clinica.exemplo.com.br", "passagens@linhaazul.exemplo.com.br"])
                self.pg.wait_for_selector("#f-agenda-de", state="detached")
                self.assertEqual(self.grupo("De quem são os compromissos"), [["clinica.exemplo.com.br", True], ["passagens@linhaazul.exemplo.com.br", True], ["Outro", False]])
                self.assertEqual(self.grupo("De quem"), [["Todo endereço .gov.br", True], ["Outro", False]], "a outra lista fica como estava")
                vao = self.pg.evaluate("document.querySelector('#agenda-chave').getBoundingClientRect().top - document.querySelector('#google [data-a=\"emails-testar\"]').getBoundingClientRect().bottom")
                self.assertGreaterEqual(round(vao), 16, "a chave não encosta no Testar")
                for b in ('[data-a="agenda-de"]', '[data-a="agenda-outro"]'):
                    self.assertGreaterEqual(self.altura(b), 50)
                self.cabe()
                self.foto_de("#agenda-de", f"176-remetentes-{larg}")
                self.contraste("#agenda-chave span", "#agenda-de .chip.on")
                # o mesmo toque tira, e o Desfazer traz de volta
                self.pg.click('[data-a="agenda-de"][data-v="clinica.exemplo.com.br"]')
                self.aviso("Sem os compromissos de clinica.exemplo.com.br")
                self.espera(agenda=["passagens@linhaazul.exemplo.com.br"])
                self.pg.click("#toast .toast-a")
                self.espera(agenda=["passagens@linhaazul.exemplo.com.br", "clinica.exemplo.com.br"])
                # só com os compromissos, o Conferir agora vale
                self.pg.click('[data-a="emails-de"][data-v="gov.br"]')
                self.espera(remetentes=[])
                self.pg.wait_for_selector('[data-a="emails-conferir"]:not([disabled])')
                self.pg.click(sw)
                self.aviso("Compromissos por e-mail desligados")
                self.pg.wait_for_selector('[data-a="emails-conferir"][disabled]')

    def test_o_que_falta(self):
        self.com_emails()
        self.cartao(largura=320, altura=700)
        self.ve("#agenda-chave", "Precisa do CronologIA ligado aqui.")
        self.assertTrue(self.pg.is_disabled('[data-a="agenda-ligar"]'))
        self.foto_de("#agenda-chave", "176-falta-320")
        self.os_apps(S, "cronologia")
        S.salvar_config({"ia_on": False})
        self.addCleanup(S.salvar_config, {"ia_on": True})
        self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
        self.ve("#agenda-chave", "Precisa da IA ligada.")


class NaConversa(DaTela):
    def test_por_na_agenda(self):
        self.os_apps(S, "cronologia")
        self.com_emails()
        S.EMAILS.mudar({"agenda_on": True})
        S.EMAILS.mudar({"agenda": "clinica.exemplo.com.br", "marca": True})
        for n, (larg, alt, tema) in enumerate(TELAS):
            with self.subTest(largura=larg):
                self.postos.clear()
                self.diz = {**DIZ, "data": f"2027-01-{12 + n}"}
                self.chega(f"a{n}", **{**CLINICA, "html": f"<p>{TEXTO.replace('12/01', f'{12 + n}/01')}</p>"})
                self.assertEqual(self.avisos[-1][:2], ("mobile_app_celular_da_ana", "CorrerIA · 📅 Pôr na agenda?"))
                self.abrir(largura=larg, altura=alt)
                self.pg.emulate_media(color_scheme=tema)
                cid = next(x["id"] for x in S._tela_de(S.ler_json(S.CONVERSAS_ARQ), "u-ana")["lista"] if x.get("agenda"))
                S._mudar_tela("u-ana", lambda t: t.update(atual=cid))
                self.recarregar()
                m = f'[data-gov="a{n}"]'
                self.pg.wait_for_selector(f'{m} [data-a="gov-pede"]')
                self.ve(m, "Dentista", f"{12 + n}/01/2027, às 14:30", "Rua das Flores, 100, sala 3", "Clínica Exemplo (clinica.exemplo.com.br)", "Pôr na agenda", "Dispensar")
                self.assertNotIn("golpe", self.pg.inner_text(m))
                self.pg.click(f'{m} [data-a="gov-pede"]')
                self.ve(m, f"Pôr Dentista na agenda do CronologIA, em {12 + n}/01/2027, às 14:30?")
                self.pg.wait_for_timeout(300)
                self.cabe()
                self.foto_de(m, f"176-conversa-{larg}")
                self.pg.click(f'{m} [data-a="gov-sim"]')
                self.aviso("Posto na agenda")
                self.pg.wait_for_selector(f'{m} [data-a="gov-pede"][aria-pressed="true"]')
                self.assertEqual([p[1]["data"] for p in self.postos.values()], [f"2027-01-{12 + n}"])
                self.assertEqual(self.pg.get_attribute(f'{m} [data-a="gov-pede"]', "title"), "Tirar da agenda")
                self.pg.click(f'{m} [data-a="gov-pede"]')
                self.ve(m, "Tirar Dentista da agenda do CronologIA?")
                self.pg.click(f'{m} [data-a="gov-sim"]')
                self.aviso("Tirado da agenda")
                self.assertEqual(self.postos, {})

    def test_com_a_ia_desligada_o_que_ja_chegou_fica_nos_graficos(self):
        self.os_apps(S, "cronologia")
        self.com_emails()
        S.EMAILS.mudar({"agenda_on": True})
        S.EMAILS.mudar({"agenda": "clinica.exemplo.com.br", "marca": True})
        self.chega("a1", **{**CLINICA, "html": f"<p>{TEXTO}</p>"})
        S.salvar_config({"ia_on": False})
        self.addCleanup(S.salvar_config, {"ia_on": True})
        self.abrir(largura=390, altura=844, espera="#gov-emails")
        self.ve("#gov-emails", "Dentista", "12/01/2027, às 14:30. Rua das Flores, 100, sala 3", "Pôr na agenda")


if __name__ == "__main__":
    unittest.main()
