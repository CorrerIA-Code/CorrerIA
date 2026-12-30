"""CorrerIA 1.201.0 na tela: o Google Agenda, o Google Tasks e o Outlook no site do CorrerIA: as chaves (só com a base no site), o login, o que
falta permitir, a escolha de quais aparecem e os erros. Com o Google e a Microsoft de mentira e um site de mentira (fake_google.py)."""
import os
import unittest

from tests.fake_google import APPLICATION, CID, DISABLED_ONE, READ_GMAIL, SECRET
from tests.screen_ruler import Ruler
from tests.test_screen_gov_emails import FromScreen as Da170
from tests.test_screen_states import S

FAMILY = "familia@group.calendar.google.com"
PHOTOS = os.environ.get("FOTOS_DA_TELA")  # uma pasta: guarda as fotos dos cartões, para olhar


class FromScreen(Da170):
    def setUp(self):
        super().setUp()
        self.site.base = "site"
        self.calendars.take()

    def with_(self, *which_ones, enter=True, yes=()):
        """As partes ligadas, com a conta dentro e estas já marcadas."""
        for k in which_ones:
            self.calendars.do_change({"qual": k, "on": True})
        if enter:
            self.account.save_client(CID, SECRET)
            self.g.enter(self.account, self.calendars.scopes("google"))
            self.calendars.entered("google")
        for k in which_ones:
            for i in self.calendars.public_item()[k]["itens"]:
                if i["nome"] in yes:
                    self.calendars.do_change({"qual": k, "id": i["id"], "sim": True})

    def with_outlook(self, *yes):
        """O Outlook ligado, com a conta dentro e estas agendas já marcadas."""
        self.calendars.do_change({"qual": "outlook", "on": True})
        self.outlook.save_client(APPLICATION)
        self.ms.did_accept = True
        self.outlook.wait(self.outlook.ask_code(), lambda: self.calendars.entered("outlook"))
        for i in self.calendars.public_item()["outlook"]["itens"]:
            if i["nome"] in yes:
                self.calendars.do_change({"qual": "outlook", "id": i["id"], "sim": True})

    def chips(self, group, card="google"):
        return self.pg.evaluate("([g, c]) => [...document.querySelectorAll(`#${c} [role=group][aria-label=\"${g}\"] .chip`)].map(b => [b.innerText.trim(), b.getAttribute('aria-pressed') === 'true'])", [group, card])

    def box(self, k):
        """O quadro embaixo da chave."""
        return self.pg.locator(f"#outside-{k} + .sub-op").inner_text()

    def comes(self, selector):
        """O que muda no servidor chega à tela sozinho, de 4 em 4 segundos: aqui, sem esperar o relógio."""
        for _ in range(60):
            self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
            if self.pg.locator(selector).count():
                return
            self.pg.wait_for_timeout(50)
        self.fail(f"não veio: {selector}")

    def photo(self, name, selector="#google"):
        if not PHOTOS:
            return
        for width in (390, 320, 1280):
            for theme_name in ("light", "dark"):
                self.pg.set_viewport_size({"width": width, "height": 900})
                self.pg.emulate_media(color_scheme=theme_name)
                for _ in range(5):  # a tela se redesenha ao mudar de largura
                    self.pg.wait_for_timeout(300)
                    try:
                        self.pg.locator(selector).screenshot(path=os.path.join(PHOTOS, f"{name}-{width}-{theme_name}.png"))
                        break
                    except Exception:  # noqa: BLE001
                        continue
        self.pg.set_viewport_size({"width": 390, "height": 844})


class Google(FromScreen):
    def test_so_no_site_com_a_base_nele(self):
        self.site.base = "ha"
        self.calendars.take()
        self.card()
        names = "[...document.querySelectorAll('#google .sw')].map(b => b.getAttribute('aria-label'))"
        self.assertEqual((self.pg.evaluate(names), self.pg.locator("#outlook").count()), (["Listas em planilhas", "E-mails do governo"], 0), "no Home Assistant, nada muda")
        self.site.base = "site"
        self.calendars.take()
        self.pg.reload()
        self.options("apps")
        self.pg.wait_for_selector("#outside-google_agenda")
        self.assertEqual(self.pg.evaluate(names), ["Listas em planilhas", "E-mails do governo", "Google Agenda", "Google Tasks"])
        self.assertEqual(self.pg.locator("#google .sub-op, #outlook .sub-op").count(), 0, "tudo desligado de início")
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#app .card')].map(c => c.id).slice(-3)"), ["google", "outlook", "tracking"], "logo depois da Conta do Google")
        self.photo("1-desligado")

    def test_sem_o_home_assistant_nada_dele_aparece(self):
        """Os avisos e os quadros que dependem dos aparelhos só aparecem com eles."""
        S.write_config({"quadros_on": True})
        self.open_()
        notices = {"Aviso de correção urgente", "Saiu e esqueceu ligado"}
        for base, has in (("aparelhos", True), ("site", False)):
            self.site.base = base
            self.calendars.take()
            self.pg.reload()
            self.pg.wait_for_selector('.header-bts [data-a="mais"]')
            self.pg.evaluate("t => { const era = window.appsDoSite.casa(); window.appsDoSite.casa = () => ({ ...era, ha: false, aparelhos: t }); }", has)
            self.options("opcoes")
            self.pg.wait_for_selector("#avisos")
            seen_items = set(self.pg.evaluate("[...document.querySelectorAll('#avisos .sw')].map(b => b.getAttribute('aria-label'))"))
            self.assertEqual(notices & seen_items, notices if has else set(), base)
            self.assertIn("Chegou em casa", seen_items)
            self.pg.reload()
            self.boards()
            names = self.text("#board-lists")
            self.assertIn("Tempo", names)
            self.assertEqual(("Energia agora" in names, "Home Assistant" in names), (has, has), base)
            Q = S.app_state()["quadro"]
            self.assertEqual(("luzes" in Q["escondidos"], "presenca" in Q["escondidos"]), (not has, False), base)

    def test_dos_passos_as_agendas_escolhidas(self):
        self.card()
        self.pg.click('#outside-google_agenda [data-a="fora-ligar"]')
        self.notice("Google Agenda ligado")
        self.sees("#google .sub-box", "Uma vez só, com a sua conta pessoal do Google:")
        self.pg.fill("#f-g-id", CID)
        self.pg.fill("#f-g-seg", SECRET)
        self.pg.click('[data-a="google-cliente"]')
        self.notice("ID do cliente salvo")
        self.pg.click('#outside-google_tarefas [data-a="fora-ligar"]')
        self.notice("Google Tasks ligado")
        self.sees("#google .sub-box", "Falta entrar com o Google", "Ative o Google Agenda e o Google Tasks no mesmo projeto.")
        self.assertEqual(self.box("google_tarefas").strip(), "Falta entrar com o Google", "o login aparece uma vez")
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#google .yt-learn-more a')].map(a => a.href.split('apiid=')[1])"), ["calendar-json.googleapis.com", "tasks.googleapis.com"])
        self.photo("2-login")
        requested = self.consents()
        self.assertEqual({x.rsplit("/", 1)[-1] for x in requested if "drive" not in x and "/" in x}, {"calendar.calendarlist.readonly", "calendar.events", "tasks"})
        self.assertNotIn(READ_GMAIL, requested)
        self.assertEqual(self.chips("Quais agendas"), [["Agenda do Google", False], ["Família", False], ["Feriados no Brasil", False]])
        self.assertEqual(self.chips("Quais listas"), [["Minhas tarefas", False], ["Mercado", False]])
        self.assertIn("As que têm o olho são só para ver.", self.box("google_agenda"))
        self.assertIn("O Google guarda só o dia do prazo, sem a hora.", self.box("google_tarefas"))
        self.assertEqual([self.pg.locator(f'#google [data-a="{x}"]').count() for x in ("google-sair", "fora-atualizar")], [1, 2])
        self.pg.click('[role=group][aria-label="Quais agendas"] .chip:has-text("Família")')
        self.pg.wait_for_selector('.chip[aria-pressed="true"]:has-text("Família")')
        self.pg.click('[role=group][aria-label="Quais listas"] .chip:has-text("Mercado")')
        self.pg.wait_for_selector('.chip[aria-pressed="true"]:has-text("Mercado")')
        self.assertEqual([(i["tipo"], i["nome"]) for i in self.site.carried_items[-1]["google"]["itens"]], [("agenda", "Família"), ("lista", "Mercado")])
        self.assertNotIn(FAMILY, self.pg.content())
        self.photo("3-escolhidas")
        # o que mudou de nome no Google
        self.g.calendars[1]["summaryOverride"] = "Nós"
        self.pg.click('#outside-google_agenda + .sub-op [data-a="fora-atualizar"]')
        self.notice("Atualizado")
        self.assertEqual(self.chips("Quais agendas")[1], ["Nós", True])
        self.pg.click('[role=group][aria-label="Quais agendas"] .chip:has-text("Nós")')
        self.pg.wait_for_selector('.chip[aria-pressed="false"]:has-text("Nós")')
        self.pg.click('#outside-google_tarefas [data-a="fora-ligar"]')
        self.notice("Google Tasks desligado")
        self.assertEqual(self.site.carried_items[-1], {})
        self.pg.click('[data-a="google-sair"]')
        self.sees("#google .sub-box", "Falta entrar com o Google")

    def test_falta_permitir_num_login_so(self):
        """Quem já tinha entrado para as planilhas: o login fica no quadro da primeira que falta, e as planilhas seguem."""
        self.the_apps(S)
        self.is_enabled("compras")
        self.with_("google_agenda", "google_tarefas", enter=False)
        self.card()
        t = self.box("google_agenda")
        for x in ("Falta permitir o Google Agenda e o Google Tasks", "Ative o Google Agenda e o Google Tasks no mesmo projeto.", "escolha a mesma conta, marque todas as caixas"):
            self.assertIn(x, t)
        self.assertEqual(self.box("google_tarefas").strip(), "Falta permitir o Google Tasks")
        self.assertEqual(self.pg.locator('[data-a="google-login"]').count(), 1)
        self.photo("4-falta-permitir")
        self.consents()
        self.assertEqual((len(self.chips("Quais agendas")), self.marked_items()), (3, ["Lista de compras"]))

    def test_os_erros_dizem_o_que_fazer(self):
        self.with_("google_agenda", yes=("Família", "Feriados no Brasil"))
        for la in (FAMILY, "feriados@group.v.calendar.google.com"):
            self.site.errors[la] = "O Google não respondeu. Tente de novo daqui a pouco."
        self.calendars.take()
        self.g.errors = [(403, DISABLED_ONE)]
        self.calendars.refresh("google_agenda")
        self.card()
        t = self.box("google_agenda")
        self.assertIn("Falta ativar a API do Google Agenda. Depois de ativar, espere alguns minutos e toque em Atualizar agora. Ativar a API", t)
        self.assertIn("Família e Feriados no Brasil: O Google não respondeu. Tente de novo daqui a pouco.", t)
        self.assertEqual(self.pg.get_attribute("#google .status.error a", "href"), "https://console.cloud.google.com/flows/enableapi?apiid=calendar-json.googleapis.com")
        self.photo("5-erros")

    def test_o_login_que_venceu_avisa_na_conversa_e_diz_dos_7_dias(self):
        self.with_("google_agenda", "google_tarefas", yes=("Família", "Mercado"))
        self.g.refresh = "outro"
        self.clock[0] += 4000
        self.calendars.back()
        self.open_()
        self.sees(".notice-top", "As agendas do Google e as listas do Google Tasks pararam: entre com o Google de novo.")
        self.pg.click('[data-a="ir-google"]')
        self.sees("#google .sub-box", "O login do Google venceu. Entre com o Google de novo.", "Para o login não vencer de novo, passe o app para Em produção em Público-alvo antes de entrar.")
        self.photo("6-venceu")
        self.consents()
        self.assertEqual([x for x in self.chips("Quais agendas") if x[1]], [["Família", True]], "as escolhas continuam")
        self.assertEqual(self.pg.locator(".notice-top").count(), 0)


class Outlook(FromScreen):
    def test_dos_passos_as_agendas_escolhidas(self):
        self.card()
        self.pg.click('#outside-outlook [data-a="fora-ligar"]')
        self.notice("Agenda do Outlook ligada")
        self.sees("#outlook .yt-learn-more", "Uma vez só, com a sua conta da Microsoft:", "escolha Qualquer locatário do Entra ID + contas pessoais da Microsoft.", "ligue Permitir fluxos de clientes públicos.")
        self.photo("7-outlook-passos", "#outlook")
        self.pg.click('[data-a="outlook-cliente"]')
        self.notice("Cole o ID do aplicativo.")
        self.assertEqual(self.pg.get_attribute("#f-o-id", "aria-invalid"), "true")
        self.pg.fill("#f-o-id", "abc")
        self.pg.click('[data-a="outlook-cliente"]')
        self.notice("Esse não é o ID do aplicativo: ele tem 36 letras e números, com traços.")
        self.assertEqual(self.pg.input_value("#f-o-id"), "abc", "o que se colou fica, para corrigir")
        self.pg.fill("#f-o-id", APPLICATION)
        self.pg.click('[data-a="outlook-cliente"]')
        self.notice("ID do aplicativo salvo")
        self.sees("#outlook .status.manual", "Falta entrar com o Outlook")
        self.photo("8-outlook-entrar", "#outlook")
        self.pg.click('[data-a="outlook-login"]')
        self.pg.wait_for_selector("#f-o-code")
        self.assertEqual((self.pg.input_value("#f-o-code"), self.pg.get_attribute("#outlook a.btn", "href"), self.pg.get_attribute("#outlook a.btn", "rel")),
                         ("ABCD1EFG", "https://microsoft.com/devicelogin", "noopener noreferrer"))
        self.photo("9-outlook-codigo", "#outlook")
        self.pg.click('[data-a="outlook-cancelar"]')
        self.pg.click('[data-a="outlook-login"]')
        self.pg.wait_for_selector("#f-o-code")
        self.ms.did_accept = True  # colou o código e aceitou na página da Microsoft
        self.comes("#outlook .chip")
        self.assertEqual(self.text("#outlook .status").replace("\u2060", ""), "Conectado · a…@exemplo.com")
        self.assertEqual(self.chips("Quais agendas", "outlook"), [["Agenda do Outlook", False], ["Trabalho", False], ["Feriados", False]])
        self.pg.click('#outlook .chip:has-text("Trabalho")')
        self.pg.wait_for_selector('#outlook .chip[aria-pressed="true"]')
        self.assertEqual([i["nome"] for i in self.site.carried_items[-1]["outlook"]["itens"]], ["Trabalho"])
        for secret in (APPLICATION, "ana.inventada", self.ms.refresh, self.ms.access, "segredo-"):
            self.assertNotIn(secret, self.pg.content(), "nada do login na tela")
        self.photo("10-outlook-conectado", "#outlook")
        self.pg.click('#outlook [data-a="fora-atualizar"]')
        self.notice("Atualizado")
        self.pg.click('[data-a="outlook-sair"]')
        self.notice("Você saiu da conta.")
        self.pg.click('[data-a="outlook-esquecer"]')
        self.notice("ID do aplicativo apagado")
        self.sees("#outlook .yt-learn-more", "Uma vez só")
        self.pg.click('#outside-outlook [data-a="fora-ligar"]')
        self.notice("Agenda do Outlook desligada")

    def test_o_que_deu_errado_e_o_login_que_venceu(self):
        self.calendars.do_change({"qual": "outlook", "on": True})
        self.outlook.save_client(APPLICATION)
        self.ms.refuse_code = ("invalid_client", "AADSTS7000218")
        self.card()
        self.pg.click('[data-a="outlook-login"]')
        self.notice("No registro do aplicativo, em Autenticação, ligue Permitir fluxos de clientes públicos e tente de novo.")
        self.pg.wait_for_selector('[data-a="outlook-login"]:not([disabled])')
        self.ms.refuse_code, self.ms.refusal = None, ("authorization_declined", "")
        self.pg.click('[data-a="outlook-login"]')
        self.comes("#outlook .status.error")
        self.sees("#outlook .status.error", "A permissão não foi dada. Entre com o Outlook de novo e toque em Aceitar.")
        self.ms.refusal = None
        self.with_outlook("Trabalho")
        self.ms.refresh = "outro"
        self.clock[0] += 4000
        self.calendars.back()
        self.pg.evaluate("window.CORRERIA_TESTE.S.tela = ''; window.CORRERIA_TESTE.carregar()")
        self.sees(".notice-top", "As agendas do Outlook pararam: entre com o Outlook de novo.")
        self.pg.click('[data-a="ir-google"]')
        self.sees("#outlook .status.error", "O login do Outlook venceu. Entre com o Outlook de novo.")
        self.photo("11-outlook-venceu", "#outlook")

    def test_o_que_a_aba_dados_diz(self):
        self.with_outlook("Trabalho")
        self.open_()
        self.options("dados")
        self.sees("#app", "O Gemini Notebook, a Conta do Google e a do Outlook, você liga de novo.", "As agendas e as listas do Google e do Outlook saem do site e continuam lá.")


class Rules(FromScreen):
    def test_a_regua(self):
        self.with_("google_agenda", "google_tarefas", yes=("Família",))
        self.with_outlook("Trabalho")
        # com o código à vista, a tela pergunta ao servidor a cada 4 segundos: a resposta trocava o que se mede no meio da medida
        card = """m => { const go = window.fetch; window.fetch = (u, o) => String(u).endsWith('api/estado') ? new Promise(() => {}) : go(u, o);
            const S = window.CORRERIA_TESTE.S, A = S.e.agendas; S.tela = 'opcoes'; S.aba = 'apps'; Object.assign(A.google_agenda, m.a || {}); Object.assign(A.google_tarefas, m.t || {});
            if (m.fora) S.e.google.conta.conectado = S.e.outlook.conectado = false; if (m.o) Object.assign(S.e.outlook, { conectado: false }, m.o); window.CORRERIA_TESTE.render(); }"""
        self.open_()
        screen_list = [(name, lambda pg, m=m: (pg.evaluate(card, m), pg.wait_for_selector("#google .sub-op"))) for name, m in (
            ("escolhidas", {}), ("falta permitir", {"a": {"falta": "permitir"}}), ("fora da conta", {"fora": True}), ("com erro", {"a": {"erro": "O Google não respondeu agora."}}),
            ("o Outlook sem o ID", {"o": {"cliente": ""}}), ("o código do Outlook", {"o": {"codigo": "ABCD1EFG", "pagina": "https://microsoft.com/devicelogin"}}))]
        errors = Ruler(self.url, screen_list, is_ready="#app .header-bts, #sidebar", outside=["Ana", "Beto", "Carla", "Família", "Trabalho"], error=False,
                      accepted=[(r"^toque: .*usage-bar", "as 7 barras do Uso da IA dividem a largura do celular de 320 px")]).measure()
        self.assertEqual(errors, [], "\n" + "\n".join(errors))


if __name__ == "__main__":
    unittest.main()
