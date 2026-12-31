"""CorrerIA na tela: o Rastreio de encomendas: o cartão das Configurações (a chave, a cota, o CPF, os avisos), a janela que acompanha um código, o
histórico com o crédito do PacoteVício e o que a tela diz quando parou. Com o PacoteVício de mentira; CORRERIA_PRINTS=<pasta> guarda as fotos."""
import unittest
from datetime import datetime, timedelta, timezone

from tests.fake_tracking import CPF, DOG_FOOD, JT_CODE, KEY, LAMP, OTHER_KEY, SHOES, error, event, package, serve
from tests.test_screen_last_backup import HomeUpToDate, SCREEN_LIST
from tests.test_screen_states import S


def stamp(**ago):
    return (datetime.now(timezone.utc) - timedelta(**ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


class ScreenBase(HomeUpToDate):
    def setUp(self):
        super().setUp()
        self.api = serve(self)
        self.addCleanup(S._remove_datum, S.TRACKED_ARQ)
        self.addCleanup(S.TRACKED.forget)
        self.addCleanup(S.EMAILS._write, {})
        S.TRACKED.forget()
        S._remove_datum(S.TRACKED_ARQ)
        self.api.packages.update({
            SHOES: package(SHOES, "out_for_delivery", event("collected", "Objeto postado", stamp(days=2), "Franca", "SP"), event("in_transit", "Objeto em trânsito", stamp(days=1)),
                           event("out_for_delivery", "Objeto saiu para entrega ao destinatário", stamp(minutes=1))),
            DOG_FOOD: package(DOG_FOOD, "tax", event("tax", "Aguardando pagamento do despacho postal", stamp(hours=5))),
            LAMP: package(LAMP, "in_transit", event("in_transit", "Objeto em transferência - por favor aguarde", stamp(hours=9)))})

    def ready(self):
        S.TRACKED.change(ligado=True)
        S.TRACKED.save_key(KEY)

    def hold(self, route):
        """Segura os pedidos desta rota; o que devolve os solta, depois de ver que o pedido saiu."""
        self.pg.evaluate("""route => { const real = window.fetch; window.__held = [];
          window.fetch = (u, o) => (String(u).endsWith(route) ? new Promise(ok => window.__held.push(() => ok(real(u, o)))) : real(u, o)); }""", route)

        def release():
            self.pg.wait_for_function("window.__held.length > 0")
            self.pg.evaluate("() => { window.__held.forEach(go => go()); }")
        return release

    def screen(self, name, wid=390, alt=844, theme_name="dark"):
        self.open_(width=wid, height=alt)
        self.pg.emulate_media(color_scheme=theme_name)
        if name == "opcoes":
            self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'apps'; C.render(); }")
            self.pg.wait_for_selector("#tracking")
        else:
            self.touch("tela-encomendas")
            self.pg.wait_for_function("() => CORRERIA_TESTE.S.enc && CORRERIA_TESTE.S.tela === 'encomendas'")

    def touch(self, action):
        """O toque num botão que, sem um celular da casa, fica apagado."""
        self.pg.evaluate("a => { const b = document.createElement('button'); b.dataset.a = a; document.body.appendChild(b); b.click(); b.remove(); }", action)

    def says(self, sel, *texts):
        try:
            self.pg.wait_for_function("([s, t]) => { const x = document.querySelector(s); return x && t.every(y => x.innerText.replace(/\\s+/g, ' ').includes(y)); }", arg=[sel, list(texts)])
        except Exception as e:  # noqa: BLE001  o que a tela dizia no lugar
            self.fail(f"{texts} não está em {sel}, que diz: {self.pg.evaluate('s => (document.querySelector(s) || document.body).innerText', sel)} ({type(e).__name__})")

    def toast(self, text):
        self.pg.wait_for_function("t => (document.querySelector('#toast') || {}).innerText?.includes(t)", arg=text)

    def heights(self, *sels):
        for s in sels:
            self.assertGreaterEqual(self.height(s), 50, s)

    def shot(self, sel, name):
        self.pg.locator(sel).scroll_into_view_if_needed()
        self.photo(name)


class TheCard(ScreenBase):
    def test_from_off_to_working(self):
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                S.TRACKED.forget()
                S._remove_datum(S.TRACKED_ARQ)
                self.screen("opcoes", wid, alt, theme_name)
                self.assertEqual((self.pg.get_attribute('[data-a="trk-on"]', "aria-checked"), self.pg.locator("#f-trk-key").count()), ("false", 0), "desligado de início")
                self.pg.click('[data-a="trk-on"]')
                self.toast("Rastreio de encomendas ligado")
                self.says("#tracking", "Em PacoteVício, crie a conta e confirme o telefone.", "Escolha o plano. O site mostra qual é grátis e quantas consultas ele dá.", "Em Chaves de API, crie uma chave e copie.")
                self.assertEqual(self.pg.get_attribute("#tracking .yt-learn-more a", "href"), "https://pacotevicio.dev")
                self.assertEqual(self.pg.locator("#f-trk-cpf, [data-a='trk-notices']").count(), 0, "sem a chave, só o que falta")
                self.shot("#tracking", f"tracking-steps-{wid}")
                self.pg.click('[data-a="trk-key-save"]')
                self.toast("Cole a chave do PacoteVício.")
                self.pg.fill("#f-trk-key", OTHER_KEY)
                self.pg.press("#f-trk-key", "Enter")
                self.toast("O PacoteVício não aceitou a chave.")
                self.pg.fill("#f-trk-key", KEY)
                self.pg.click('[data-a="trk-key-save"]')
                self.toast("Chave do PacoteVício funcionando")
                self.says("#tracking", f"Chave ••••{KEY[-4:]} · funcionando", "Usado no mês", "de 1000 consultas", "Recomeça em", "A lista fica em Mais › Encomendas.")
                self.says("#trk-document", "Quem pede: J&T Express. O CPF só vai na consulta das encomendas de quem pede.")
                self.assertEqual(self.pg.input_value("#f-trk-key"), "", "a chave não fica na tela")
                self.assertNotIn(KEY, self.pg.content())
                self.pg.fill("#f-trk-cpf", "111")
                self.pg.click('[data-a="trk-cpf-save"]')
                self.toast("Esse CPF tem um número trocado.")
                self.pg.fill("#f-trk-cpf", "529.982.247-25")
                self.pg.click('[data-a="trk-cpf-save"]')
                self.toast("CPF salvo")
                self.pg.wait_for_selector('[data-a="trk-cpf-delete"]')
                self.assertNotIn(CPF, self.pg.content())
                self.heights("#f-trk-key", '[data-a="trk-key-save"]', '[data-a="trk-key-delete"]', "#f-trk-cpf", '[data-a="trk-cpf-save"]', '[data-a="trk-cpf-delete"]')
                self.fits()
                self.shot("#tracking .yt-quota", f"tracking-key-{wid}")
                self.shot("#trk-document", f"tracking-cpf-{wid}")
                self.pg.click('[data-a="trk-cpf-delete"]')
                self.toast("CPF apagado")
                self.pg.click('[data-a="trk-notices"]')
                self.toast("Aviso das encomendas desligado")
                self.pg.wait_for_selector('[data-a="trk-test"]', state="detached")
                self.assertFalse(S.TRACKED.choices()["avisos"])
                self.pg.click('[data-a="trk-key-delete"]')
                self.toast("Chave do PacoteVício apagada")
                self.says("#tracking", "crie a conta e confirme o telefone")
                self.pg.click('[data-a="trk-on"]')
                self.toast("Rastreio de encomendas desligado")
                self.pg.wait_for_selector("#f-trk-key", state="detached")
        self.assertEqual({p[1] for p in self.api.requests}, {"/v1/couriers"}, "nenhuma consulta foi gasta")

    def test_what_went_wrong(self):
        self.ready()
        S.TRACKED.save_document(CPF)
        S.TRACKED._save_account(erro="account_suspended")
        self.screen("opcoes")
        self.says("#tracking .status.error", "O PacoteVício suspendeu a conta. Fale com o suporte do PacoteVício.")
        S.TRACKED._save_account(erro="", cota={"limite": 1000, "resta": 90, "volta": int(S.TRACKED.now()) + 9 * 86400})
        self.pg.evaluate("CORRERIA_TESTE.carregar && CORRERIA_TESTE.carregar()")
        self.screen("opcoes", 320, 700, "light")
        self.says("#tracking .status.manual", "As consultas do mês estão no fim.", "quando você toca em Atualizar agora.")
        self.says("#tracking .yt-quota", "910 de 1000 consultas", "Restam 90")
        self.fits()
        self.pg.click(".trk-how > summary")
        self.says(".trk-how", "Entre em PacoteVício.", "Em Chaves de API")
        self.pg.evaluate("CORRERIA_TESTE.render()")
        self.assertTrue(self.pg.evaluate("document.querySelector('.trk-how').open"), "continua aberto")
        self.shot("#tracking", "tracking-ended-320")
        self.pg.route("**/api/rastreio/testar", lambda r: r.fulfill(json={"ok": True}))
        self.touch("trk-test")
        self.toast("Aviso enviado para o seu celular.")
        self.pg.unroute("**/api/rastreio/testar")
        self.touch("trk-test")
        self.toast("Você não é uma pessoa da casa")
        self.pg.click('[data-a="trk-key-delete"]')
        self.toast("Chave e CPF apagados")

    def test_who_does_not_manage(self):
        self.ready()
        self.screen("opcoes")
        self.pg.evaluate("() => { window.parent = { document: { querySelector: () => ({ hass: { user: { is_admin: false } } }) } }; CORRERIA_TESTE.render(); }")
        if self.pg.locator("#f-trk-key").count() == 0:
            self.says("#tracking", "Só quem administra muda as chaves e as contas da casa.")


class TheList(ScreenBase):
    def test_the_answer_that_comes_after_closing(self):
        """Fechada a janela enquanto o código era procurado, a resposta apagava o código escrito na janela seguinte e a fechava."""
        S.TRACKED.forget()
        S._remove_datum(S.TRACKED_ARQ)
        self.ready()
        self.screen("encomendas")
        self.pg.click('[data-a="trk-new"]')
        self.pg.fill("#trk-code", SHOES)
        release = self.hold("encomendas/acompanhar")
        self.pg.click('[data-a="trk-add"]')
        self.pg.click('#window [data-a="janela-fechar"]')
        self.pg.click('[data-a="sair-descartar"]')
        self.pg.wait_for_selector("#window", state="detached")
        self.pg.click('[data-a="trk-new"]')
        self.pg.fill("#trk-code", DOG_FOOD)
        release()
        self.pg.wait_for_selector("#enc-hoje")
        self.assertEqual(self.pg.locator("#trk-code").count() and self.pg.input_value("#trk-code"), DOG_FOOD)

    def test_follow_see_and_mark(self):
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                S.TRACKED.forget()
                S._remove_datum(S.TRACKED_ARQ)
                self.ready()
                self.screen("encomendas", wid, alt, theme_name)
                self.says("#app", "Nenhuma encomenda a caminho. Toque em Acompanhar encomenda e cole o código.")
                self.assertEqual(self.pg.locator(".trk-credit").count(), 0)
                self.assertEqual(self.pg.evaluate("getComputedStyle(document.querySelector('[data-a=\"trk-new\"]')).backgroundColor"), "rgb(200, 60, 10)", "a cor do Adicionar")
                self.pg.click('[data-a="trk-new"]')
                self.pg.wait_for_selector("#trk-code")
                self.pg.wait_for_function("(id) => document.activeElement.id === id", arg="trk-code")  # com o mouse, o cursor já está no campo
                self.says(".window", "Vale para Correios, J&T Express e Transportadora Nova.")
                self.pg.click('[data-a="trk-add"]')
                self.toast("Escreva o código de rastreio.")
                self.assertEqual(self.pg.get_attribute("#trk-code", "aria-invalid"), "true")
                self.pg.fill("#trk-code", "AA123456789BR")
                self.pg.click('[data-a="trk-add"]')
                self.toast("Esse código dos Correios tem uma letra ou um número trocado.")
                self.pg.fill("#trk-code", "aa 123 456 785 br")
                self.pg.fill("#trk-name", "Tênis da Ana")
                self.photo(f"tracking-window-{wid}")
                self.pg.click('[data-a="trk-add-more"]')
                self.toast("Adicionado. Pode adicionar o próximo.")
                self.assertEqual((self.pg.input_value("#trk-code"), self.pg.input_value("#trk-name")), ("", ""))
                self.pg.fill("#trk-code", DOG_FOOD)
                self.pg.fill("#trk-name", "Ração do Rex com um nome bem comprido, de caber em duas linhas")
                self.pg.click('[data-a="trk-add"]')
                self.pg.wait_for_selector("#window", state="detached")
                self.toast("Tem imposto a pagar")
                self.says("#enc-hoje", "Tênis da Ana", "Saiu para entrega hoje", f"Correios · {SHOES}", "Objeto saiu para entrega ao destinatário · Unidade de Distribuição · Curitiba, PR · ")
                self.says("#enc-atrasada", "Tem imposto a pagar", "Aguardando pagamento do despacho postal")
                self.assertEqual(self.pg.get_attribute("#app > .trk-credit a", "href"), "https://pacotevicio.dev")
                self.assertEqual(self.pg.inner_text("#app > .trk-credit"), "Rastreio fornecido por PacoteVicio.dev")
                self.fits()
                self.photo(f"tracking-list-{wid}")
                self.pg.click("#enc-hoje .trk-hist > summary")
                self.says("#enc-hoje .trk-hist", "Objeto postado · Unidade de Distribuição · Franca, SP", "Última consulta: hoje às")
                rows = self.pg.locator("#enc-hoje .trk-hist li .t").all_inner_texts()
                self.assertEqual((len(rows), rows[-1]), (4, "Rastreio fornecido por PacoteVicio.dev"), "o evento deles, como veio")
                self.heights('#enc-hoje [data-a="trk-refresh"]')
                self.fits()
                self.shot('#enc-hoje [data-a="trk-refresh"]', f"tracking-history-{wid}")
                eid = self.pg.get_attribute("#enc-hoje [data-enc]", "data-enc")
                S.TRACKED.change_parcel(eid, lida=0)
                self.api.packages[SHOES] = package(SHOES, "delivered", event("delivered", "Objeto entregue", stamp(minutes=1)), delivered_at=stamp(minutes=1))
                self.pg.click('#enc-hoje [data-a="trk-refresh"]')
                self.toast("Tênis da Ana: Entregue hoje")
                self.assertTrue(self.pg.evaluate("document.querySelector('#enc-hoje .trk-hist').open"), "o histórico continua aberto")
                self.pg.click(f'[data-enc="{eid}"] [data-a="enc-chegou"]')
                self.pg.wait_for_selector(f'#enc-chegou [data-enc="{eid}"]')
                self.assertEqual(self.pg.locator('#enc-chegou [data-a="trk-refresh"]').count(), 0, "a que chegou não se pergunta mais")
                self.pg.click('#enc-atrasada [data-a="enc-tirar"]')
                self.pg.wait_for_selector("#enc-atrasada", state="detached")
                self.pg.click("#toast .toast-a")
                self.pg.wait_for_selector("#enc-atrasada")
                self.api.packages[SHOES] = package(SHOES, "out_for_delivery", event("collected", "Objeto postado", stamp(days=2), "Franca", "SP"), event("in_transit", "Objeto em trânsito", stamp(days=1)),
                                                   event("out_for_delivery", "Objeto saiu para entrega ao destinatário", stamp(minutes=1)))

    def test_what_is_missing(self):
        self.ready()
        S.TRACKED.add(JT_CODE, "Fone do Beto")
        self.api.packages[LAMP] = error(504, "courier_timeout")
        S.TRACKED.add(LAMP, "")
        self.screen("encomendas")
        self.says("#enc-caminho", "Fone do Beto", "Falta o CPF de quem recebe", "Escreva o CPF em Mais › Configurações › Integrações › Rastreio de encomendas.", "Encomenda", "Sem resposta da transportadora")
        self.pg.click(f'#enc-caminho li:has-text("{LAMP}") .trk-hist > summary')
        self.says("#enc-caminho", "Nenhuma movimentação.", "O CorrerIA pergunta de novo sozinho.")
        self.pg.click(f'#enc-caminho li:has-text("{LAMP}") [data-a="trk-refresh"]')
        self.toast("A transportadora não respondeu. Tente de novo mais tarde.")
        self.pg.wait_for_selector(f'#enc-caminho li:has-text("{LAMP}") [data-a="trk-refresh"]:not([disabled])')
        self.fits()
        self.photo("tracking-missing-390")

    def test_when_it_does_not_update_by_itself(self):
        S.TRACKED.change(ligado=True)
        self.screen("encomendas")
        self.says("#trk-notice", "Falta a chave do PacoteVício. Cole em Mais › Configurações › Integrações › Rastreio de encomendas.")
        self.assertEqual(self.pg.locator('[data-a="trk-new"]').count(), 0)
        self.assertNotIn("Conta do Google", self.pg.inner_text("#app"), "não precisa do Google")
        self.pg.evaluate("CORRERIA_TESTE.S.e.rastreio = { ...CORRERIA_TESTE.S.e.rastreio, chave: '••••', erro: 'O PacoteVício não aceitou a chave.' }; CORRERIA_TESTE.render()")
        self.says("#trk-notice .status.error", "O PacoteVício não aceitou a chave.")
        self.pg.evaluate("CORRERIA_TESTE.S.tela = 'mais'; CORRERIA_TESTE.render()")
        self.assertEqual(self.pg.locator('[data-a="tela-encomendas"]').count(), 1)

    def test_leaving_the_window(self):
        self.ready()
        self.screen("encomendas")
        self.pg.click('[data-a="trk-new"]')
        self.pg.click('#window [data-a="janela-fechar"]')
        self.pg.wait_for_selector("#window", state="detached")
        self.pg.click('[data-a="trk-new"]')
        self.pg.fill("#trk-code", LAMP)
        self.pg.click('#window [data-a="janela-fechar"]')
        self.pg.click('[data-a="sair-descartar"]')
        self.pg.wait_for_selector("#window", state="detached")
        self.pg.click('[data-a="trk-new"]')
        self.assertEqual(self.pg.input_value("#trk-code"), "", "o que foi descartado não volta")
        self.pg.fill("#trk-code", LAMP)
        self.pg.click('#window [data-a="janela-fechar"]')
        self.pg.click('[data-a="sair-salvar"]')
        self.says("#enc-caminho", LAMP)


if __name__ == "__main__":
    unittest.main()
