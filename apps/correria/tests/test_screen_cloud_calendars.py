"""CorrerIA 1.201.0 na tela: o Google Agenda, o Google Tasks e o Outlook no site do CorrerIA: as chaves (só com a base no site), o login, o que
falta permitir, a escolha de quais aparecem e os erros. Com o Google e a Microsoft de mentira e um site de mentira (fake_google.py)."""
import os
import unittest

from tests.fake_google import APLICATIVO, CID, DESLIGADA, LER_GMAIL, SEGREDO
from tests.screen_ruler import Regua
from tests.test_screen_gov_emails import DaTela as Da170
from tests.test_screen_states import S

FAMILIA = "familia@group.calendar.google.com"
FOTOS = os.environ.get("FOTOS_DA_TELA")  # uma pasta: guarda as fotos dos cartões, para olhar


class DaTela(Da170):
    def setUp(self):
        super().setUp()
        self.site.base = "site"
        self.agendas.levar()

    def com(self, *quais, entrar=True, sim=()):
        """As partes ligadas, com a conta dentro e estas já marcadas."""
        for k in quais:
            self.agendas.mudar({"qual": k, "on": True})
        if entrar:
            self.conta.salvar_cliente(CID, SEGREDO)
            self.g.entrar(self.conta, self.agendas.escopos("google"))
            self.agendas.entrou("google")
        for k in quais:
            for i in self.agendas.publico()[k]["itens"]:
                if i["nome"] in sim:
                    self.agendas.mudar({"qual": k, "id": i["id"], "sim": True})

    def com_outlook(self, *sim):
        """O Outlook ligado, com a conta dentro e estas agendas já marcadas."""
        self.agendas.mudar({"qual": "outlook", "on": True})
        self.outlook.salvar_cliente(APLICATIVO)
        self.ms.aceitou = True
        self.outlook.esperar(self.outlook.pedir_codigo(), lambda: self.agendas.entrou("outlook"))
        for i in self.agendas.publico()["outlook"]["itens"]:
            if i["nome"] in sim:
                self.agendas.mudar({"qual": "outlook", "id": i["id"], "sim": True})

    def chips(self, grupo, cartao="google"):
        return self.pg.evaluate("([g, c]) => [...document.querySelectorAll(`#${c} [role=group][aria-label=\"${g}\"] .chip`)].map(b => [b.innerText.trim(), b.getAttribute('aria-pressed') === 'true'])", [grupo, cartao])

    def caixa(self, k):
        """O quadro embaixo da chave."""
        return self.pg.locator(f"#fora-{k} + .sub-op").inner_text()

    def vem(self, seletor):
        """O que muda no servidor chega à tela sozinho, de 4 em 4 segundos: aqui, sem esperar o relógio."""
        for _ in range(60):
            self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
            if self.pg.locator(seletor).count():
                return
            self.pg.wait_for_timeout(50)
        self.fail(f"não veio: {seletor}")

    def foto(self, nome, seletor="#google"):
        if not FOTOS:
            return
        for largura in (390, 320, 1280):
            for tema in ("light", "dark"):
                self.pg.set_viewport_size({"width": largura, "height": 900})
                self.pg.emulate_media(color_scheme=tema)
                for _ in range(5):  # a tela se redesenha ao mudar de largura
                    self.pg.wait_for_timeout(300)
                    try:
                        self.pg.locator(seletor).screenshot(path=os.path.join(FOTOS, f"{nome}-{largura}-{tema}.png"))
                        break
                    except Exception:  # noqa: BLE001
                        continue
        self.pg.set_viewport_size({"width": 390, "height": 844})


class Google(DaTela):
    def test_so_no_site_com_a_base_nele(self):
        self.site.base = "ha"
        self.agendas.levar()
        self.cartao()
        nomes = "[...document.querySelectorAll('#google .sw')].map(b => b.getAttribute('aria-label'))"
        self.assertEqual((self.pg.evaluate(nomes), self.pg.locator("#outlook").count()), (["Listas em planilhas", "E-mails do governo"], 0), "no Home Assistant, nada muda")
        self.site.base = "site"
        self.agendas.levar()
        self.pg.reload()
        self.opcoes("apps")
        self.pg.wait_for_selector("#fora-google_agenda")
        self.assertEqual(self.pg.evaluate(nomes), ["Listas em planilhas", "E-mails do governo", "Google Agenda", "Google Tasks"])
        self.assertEqual(self.pg.locator("#google .sub-op, #outlook .sub-op").count(), 0, "tudo desligado de início")
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#app .card')].map(c => c.id).slice(-3)"), ["google", "outlook", "tracking"], "logo depois da Conta do Google")
        self.foto("1-desligado")

    def test_sem_o_home_assistant_nada_dele_aparece(self):
        """Os avisos e os quadros que dependem dos aparelhos só aparecem com eles."""
        S.gravar_config({"quadros_on": True})
        self.abrir()
        avisos = {"Aviso de correção urgente", "Saiu e esqueceu ligado"}
        for base, tem in (("aparelhos", True), ("site", False)):
            self.site.base = base
            self.agendas.levar()
            self.pg.reload()
            self.pg.wait_for_selector('.cab-bts [data-a="mais"]')
            self.pg.evaluate("t => { const era = window.appsDoSite.casa(); window.appsDoSite.casa = () => ({ ...era, ha: false, aparelhos: t }); }", tem)
            self.opcoes("opcoes")
            self.pg.wait_for_selector("#avisos")
            vistos = set(self.pg.evaluate("[...document.querySelectorAll('#avisos .sw')].map(b => b.getAttribute('aria-label'))"))
            self.assertEqual(avisos & vistos, avisos if tem else set(), base)
            self.assertIn("Chegou em casa", vistos)
            self.pg.reload()
            self.quadros()
            nomes = self.texto("#quadro-listas")
            self.assertIn("Tempo", nomes)
            self.assertEqual(("Energia agora" in nomes, "Home Assistant" in nomes), (tem, tem), base)
            Q = S.estado()["quadro"]
            self.assertEqual(("luzes" in Q["escondidos"], "presenca" in Q["escondidos"]), (not tem, False), base)

    def test_dos_passos_as_agendas_escolhidas(self):
        self.cartao()
        self.pg.click('#fora-google_agenda [data-a="fora-ligar"]')
        self.aviso("Google Agenda ligado")
        self.ve("#google .sub-box", "Uma vez só, com a sua conta pessoal do Google:")
        self.pg.fill("#f-g-id", CID)
        self.pg.fill("#f-g-seg", SEGREDO)
        self.pg.click('[data-a="google-cliente"]')
        self.aviso("ID do cliente salvo")
        self.pg.click('#fora-google_tarefas [data-a="fora-ligar"]')
        self.aviso("Google Tasks ligado")
        self.ve("#google .sub-box", "Falta entrar com o Google", "Ative o Google Agenda e o Google Tasks no mesmo projeto.")
        self.assertEqual(self.caixa("google_tarefas").strip(), "Falta entrar com o Google", "o login aparece uma vez")
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#google .yt-saiba a')].map(a => a.href.split('apiid=')[1])"), ["calendar-json.googleapis.com", "tasks.googleapis.com"])
        self.foto("2-login")
        pedidas = self.consente()
        self.assertEqual({x.rsplit("/", 1)[-1] for x in pedidas if "drive" not in x and "/" in x}, {"calendar.calendarlist.readonly", "calendar.events", "tasks"})
        self.assertNotIn(LER_GMAIL, pedidas)
        self.assertEqual(self.chips("Quais agendas"), [["Agenda do Google", False], ["Família", False], ["Feriados no Brasil", False]])
        self.assertEqual(self.chips("Quais listas"), [["Minhas tarefas", False], ["Mercado", False]])
        self.assertIn("As que têm o olho são só para ver.", self.caixa("google_agenda"))
        self.assertIn("O Google guarda só o dia do prazo, sem a hora.", self.caixa("google_tarefas"))
        self.assertEqual([self.pg.locator(f'#google [data-a="{x}"]').count() for x in ("google-sair", "fora-atualizar")], [1, 2])
        self.pg.click('[role=group][aria-label="Quais agendas"] .chip:has-text("Família")')
        self.pg.wait_for_selector('.chip[aria-pressed="true"]:has-text("Família")')
        self.pg.click('[role=group][aria-label="Quais listas"] .chip:has-text("Mercado")')
        self.pg.wait_for_selector('.chip[aria-pressed="true"]:has-text("Mercado")')
        self.assertEqual([(i["tipo"], i["nome"]) for i in self.site.levados[-1]["google"]["itens"]], [("agenda", "Família"), ("lista", "Mercado")])
        self.assertNotIn(FAMILIA, self.pg.content())
        self.foto("3-escolhidas")
        # o que mudou de nome no Google
        self.g.agendas[1]["summaryOverride"] = "Nós"
        self.pg.click('#fora-google_agenda + .sub-op [data-a="fora-atualizar"]')
        self.aviso("Atualizado")
        self.assertEqual(self.chips("Quais agendas")[1], ["Nós", True])
        self.pg.click('[role=group][aria-label="Quais agendas"] .chip:has-text("Nós")')
        self.pg.wait_for_selector('.chip[aria-pressed="false"]:has-text("Nós")')
        self.pg.click('#fora-google_tarefas [data-a="fora-ligar"]')
        self.aviso("Google Tasks desligado")
        self.assertEqual(self.site.levados[-1], {})
        self.pg.click('[data-a="google-sair"]')
        self.ve("#google .sub-box", "Falta entrar com o Google")

    def test_falta_permitir_num_login_so(self):
        """Quem já tinha entrado para as planilhas: o login fica no quadro da primeira que falta, e as planilhas seguem."""
        self.os_apps(S)
        self.ligada("compras")
        self.com("google_agenda", "google_tarefas", entrar=False)
        self.cartao()
        t = self.caixa("google_agenda")
        for x in ("Falta permitir o Google Agenda e o Google Tasks", "Ative o Google Agenda e o Google Tasks no mesmo projeto.", "escolha a mesma conta, marque todas as caixas"):
            self.assertIn(x, t)
        self.assertEqual(self.caixa("google_tarefas").strip(), "Falta permitir o Google Tasks")
        self.assertEqual(self.pg.locator('[data-a="google-login"]').count(), 1)
        self.foto("4-falta-permitir")
        self.consente()
        self.assertEqual((len(self.chips("Quais agendas")), self.marcados()), (3, ["Lista de compras"]))

    def test_os_erros_dizem_o_que_fazer(self):
        self.com("google_agenda", sim=("Família", "Feriados no Brasil"))
        for la in (FAMILIA, "feriados@group.v.calendar.google.com"):
            self.site.erros[la] = "O Google não respondeu. Tente de novo daqui a pouco."
        self.agendas.levar()
        self.g.erros = [(403, DESLIGADA)]
        self.agendas.atualizar("google_agenda")
        self.cartao()
        t = self.caixa("google_agenda")
        self.assertIn("Falta ativar a API do Google Agenda. Depois de ativar, espere alguns minutos e toque em Atualizar agora. Ativar a API", t)
        self.assertIn("Família e Feriados no Brasil: O Google não respondeu. Tente de novo daqui a pouco.", t)
        self.assertEqual(self.pg.get_attribute("#google .status.erro a", "href"), "https://console.cloud.google.com/flows/enableapi?apiid=calendar-json.googleapis.com")
        self.foto("5-erros")

    def test_o_login_que_venceu_avisa_na_conversa_e_diz_dos_7_dias(self):
        self.com("google_agenda", "google_tarefas", sim=("Família", "Mercado"))
        self.g.refresh = "outro"
        self.relogio[0] += 4000
        self.agendas.volta()
        self.abrir()
        self.ve(".aviso-topo", "As agendas do Google e as listas do Google Tasks pararam: entre com o Google de novo.")
        self.pg.click('[data-a="ir-google"]')
        self.ve("#google .sub-box", "O login do Google venceu. Entre com o Google de novo.", "Para o login não vencer de novo, passe o app para Em produção em Público-alvo antes de entrar.")
        self.foto("6-venceu")
        self.consente()
        self.assertEqual([x for x in self.chips("Quais agendas") if x[1]], [["Família", True]], "as escolhas continuam")
        self.assertEqual(self.pg.locator(".aviso-topo").count(), 0)


class Outlook(DaTela):
    def test_dos_passos_as_agendas_escolhidas(self):
        self.cartao()
        self.pg.click('#fora-outlook [data-a="fora-ligar"]')
        self.aviso("Agenda do Outlook ligada")
        self.ve("#outlook .yt-saiba", "Uma vez só, com a sua conta da Microsoft:", "escolha Qualquer locatário do Entra ID + contas pessoais da Microsoft.", "ligue Permitir fluxos de clientes públicos.")
        self.foto("7-outlook-passos", "#outlook")
        self.pg.click('[data-a="outlook-cliente"]')
        self.aviso("Cole o ID do aplicativo.")
        self.assertEqual(self.pg.get_attribute("#f-o-id", "aria-invalid"), "true")
        self.pg.fill("#f-o-id", "abc")
        self.pg.click('[data-a="outlook-cliente"]')
        self.aviso("Esse não é o ID do aplicativo: ele tem 36 letras e números, com traços.")
        self.assertEqual(self.pg.input_value("#f-o-id"), "abc", "o que se colou fica, para corrigir")
        self.pg.fill("#f-o-id", APLICATIVO)
        self.pg.click('[data-a="outlook-cliente"]')
        self.aviso("ID do aplicativo salvo")
        self.ve("#outlook .status.manual", "Falta entrar com o Outlook")
        self.foto("8-outlook-entrar", "#outlook")
        self.pg.click('[data-a="outlook-login"]')
        self.pg.wait_for_selector("#f-o-codigo")
        self.assertEqual((self.pg.input_value("#f-o-codigo"), self.pg.get_attribute("#outlook a.btn", "href"), self.pg.get_attribute("#outlook a.btn", "rel")),
                         ("ABCD1EFG", "https://microsoft.com/devicelogin", "noopener noreferrer"))
        self.foto("9-outlook-codigo", "#outlook")
        self.pg.click('[data-a="outlook-cancelar"]')
        self.pg.click('[data-a="outlook-login"]')
        self.pg.wait_for_selector("#f-o-codigo")
        self.ms.aceitou = True  # colou o código e aceitou na página da Microsoft
        self.vem("#outlook .chip")
        self.assertEqual(self.texto("#outlook .status").replace("\u2060", ""), "Conectado · a…@exemplo.com")
        self.assertEqual(self.chips("Quais agendas", "outlook"), [["Agenda do Outlook", False], ["Trabalho", False], ["Feriados", False]])
        self.pg.click('#outlook .chip:has-text("Trabalho")')
        self.pg.wait_for_selector('#outlook .chip[aria-pressed="true"]')
        self.assertEqual([i["nome"] for i in self.site.levados[-1]["outlook"]["itens"]], ["Trabalho"])
        for segredo in (APLICATIVO, "ana.inventada", self.ms.refresh, self.ms.acesso, "segredo-"):
            self.assertNotIn(segredo, self.pg.content(), "nada do login na tela")
        self.foto("10-outlook-conectado", "#outlook")
        self.pg.click('#outlook [data-a="fora-atualizar"]')
        self.aviso("Atualizado")
        self.pg.click('[data-a="outlook-sair"]')
        self.aviso("Você saiu da conta.")
        self.pg.click('[data-a="outlook-esquecer"]')
        self.aviso("ID do aplicativo apagado")
        self.ve("#outlook .yt-saiba", "Uma vez só")
        self.pg.click('#fora-outlook [data-a="fora-ligar"]')
        self.aviso("Agenda do Outlook desligada")

    def test_o_que_deu_errado_e_o_login_que_venceu(self):
        self.agendas.mudar({"qual": "outlook", "on": True})
        self.outlook.salvar_cliente(APLICATIVO)
        self.ms.recusa_codigo = ("invalid_client", "AADSTS7000218")
        self.cartao()
        self.pg.click('[data-a="outlook-login"]')
        self.aviso("No registro do aplicativo, em Autenticação, ligue Permitir fluxos de clientes públicos e tente de novo.")
        self.pg.wait_for_selector('[data-a="outlook-login"]:not([disabled])')
        self.ms.recusa_codigo, self.ms.recusa = None, ("authorization_declined", "")
        self.pg.click('[data-a="outlook-login"]')
        self.vem("#outlook .status.erro")
        self.ve("#outlook .status.erro", "A permissão não foi dada. Entre com o Outlook de novo e toque em Aceitar.")
        self.ms.recusa = None
        self.com_outlook("Trabalho")
        self.ms.refresh = "outro"
        self.relogio[0] += 4000
        self.agendas.volta()
        self.pg.evaluate("window.CORRERIA_TESTE.S.tela = ''; window.CORRERIA_TESTE.carregar()")
        self.ve(".aviso-topo", "As agendas do Outlook pararam: entre com o Outlook de novo.")
        self.pg.click('[data-a="ir-google"]')
        self.ve("#outlook .status.erro", "O login do Outlook venceu. Entre com o Outlook de novo.")
        self.foto("11-outlook-venceu", "#outlook")

    def test_o_que_a_aba_dados_diz(self):
        self.com_outlook("Trabalho")
        self.abrir()
        self.opcoes("dados")
        self.ve("#app", "O Gemini Notebook, a Conta do Google e a do Outlook, você liga de novo.", "As agendas e as listas do Google e do Outlook saem do site e continuam lá.")


class Regras(DaTela):
    def test_a_regua(self):
        self.com("google_agenda", "google_tarefas", sim=("Família",))
        self.com_outlook("Trabalho")
        cartao = """m => { const S = window.CORRERIA_TESTE.S, A = S.e.agendas; S.tela = 'opcoes'; S.aba = 'apps'; Object.assign(A.google_agenda, m.a || {}); Object.assign(A.google_tarefas, m.t || {});
            if (m.fora) S.e.google.conta.conectado = S.e.outlook.conectado = false; if (m.o) Object.assign(S.e.outlook, { conectado: false }, m.o); window.CORRERIA_TESTE.render(); }"""
        self.abrir()
        telas = [(nome, lambda pg, m=m: (pg.evaluate(cartao, m), pg.wait_for_selector("#google .sub-op"))) for nome, m in (
            ("escolhidas", {}), ("falta permitir", {"a": {"falta": "permitir"}}), ("fora da conta", {"fora": True}), ("com erro", {"a": {"erro": "O Google não respondeu agora."}}),
            ("o Outlook sem o ID", {"o": {"cliente": ""}}), ("o código do Outlook", {"o": {"codigo": "ABCD1EFG", "pagina": "https://microsoft.com/devicelogin"}}))]
        erros = Regua(self.url, telas, pronto="#app .cab-bts, #lado", fora=["Ana", "Beto", "Carla", "Família", "Trabalho"], erro=False,
                      aceitos=[(r"^toque: .*uso-bar", "as 7 barras do Uso da IA dividem a largura do celular de 320 px")]).medir()
        self.assertEqual(erros, [], "\n" + "\n".join(erros))


if __name__ == "__main__":
    unittest.main()
