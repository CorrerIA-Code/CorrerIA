"""CorrerIA na tela: as páginas vigiadas: o cartão das Configurações, a janela que põe uma, a lista do Mais com o de antes e o de agora, a que recusou, a que uma IA
conectada pediu e o Apagar com o Desfazer. Com um site de mentira que muda; CORRERIA_PRINTS=<pasta> guarda as fotos."""
import unittest
import unittest.mock as mock

from tests.test_screen_last_backup import SCREEN_LIST
from tests.test_screen_states import S
from tests.test_screen_tracking import ScreenBase
from integrations.page_reader import Refused
from services import watch_rules as W

SHOP, NOTICE = "https://loja.exemplo.com/cafeteira", "https://prefeitura.exemplo.com/concurso"
LONG = "https://loja.exemplo.com/produto-com-um-nome-bem-comprido-para-caber-no-celular?cor=azul&tamanho=grande"


class FromScreen(ScreenBase):
    def setUp(self):
        super().setUp()
        self.site = {SHOP: "<title>Cafeteira Sol</title><main><p>R$ 199,90</p></main>", NOTICE: "<title>Concurso</title><main><p>Inscrições encerradas</p></main>", LONG: "<title>Produto</title><p>R$ 5,00</p>"}
        self.addCleanup(S._remove_datum, S.PAGES_FILE)
        for name, value in (("simple", self.read), ("has_browser", lambda: False), ("explain", lambda *_: "")):
            p = mock.patch.object(S.WATCHED, name, value)
            p.start()
            self.addCleanup(p.stop)

    def read(self, link):
        got = self.site[link]
        if isinstance(got, Exception):
            raise got
        return {"url": link, "html": got}

    def on(self):
        S._remove_datum(S.PAGES_FILE)
        S.WATCHED.change(True, ["person.ana"])

    def list(self, wid=390, alt=844, theme_name="dark"):
        self.open_(width=wid, height=alt)
        self.pg.emulate_media(color_scheme=theme_name)
        self.touch("pw-open")
        self.pg.wait_for_function("() => CORRERIA_TESTE.S.pages && CORRERIA_TESTE.S.tela === 'paginas'")

    def check(self, page):
        """A conferência de agora, sem esperar o dia dela."""
        S.WATCHED.check(page["id"])


class TheAnswerAfterClosing(FromScreen):
    def test_the_next_window_stays(self):
        """Fechada a janela enquanto a página abria, a resposta apagava o link escrito na janela seguinte e a fechava."""
        self.on()
        self.list()
        self.pg.click('[data-a="pw-new"]')
        self.pg.fill("#pw-link", SHOP)
        release = self.hold("paginas/adicionar")
        self.pg.click('[data-a="pw-add"]')
        self.pg.click('#window [data-a="janela-fechar"]')
        self.pg.click('[data-a="sair-descartar"]')
        self.pg.wait_for_selector("#window", state="detached")
        self.pg.click('[data-a="pw-new"]')
        self.pg.fill("#pw-link", NOTICE)
        release()
        self.pg.wait_for_selector("[data-page]")
        self.assertEqual(self.pg.locator("#pw-link").count() and self.pg.input_value("#pw-link"), NOTICE)


class TheCard(FromScreen):
    def test_from_off_to_on(self):
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                S._remove_datum(S.PAGES_FILE)
                self.open_(width=wid, height=alt)
                self.pg.emulate_media(color_scheme=theme_name)
                self.pg.evaluate("CORRERIA_TESTE.S.tela = 'mais'; CORRERIA_TESTE.render()")
                self.assertEqual(self.pg.locator('[data-a="pw-open"]').count(), 0, "desligado, some do Mais")
                self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'apps'; C.render(); }")
                self.pg.wait_for_selector("#watch-pages")
                self.assertEqual((self.pg.get_attribute('[data-a="pw-on"]', "aria-checked"), self.pg.locator("#watch-pages .sub-box").count()), ("false", 0), "desligado de início")
                self.pg.click('[data-a="pw-on"]')
                self.toast("Vigiar páginas ligado")
                self.says("#watch-pages", "Quem recebe", "A lista fica em Mais › Páginas vigiadas.", "ligue também o Leitor de página")
                self.fits()
                self.shot("#watch-pages", f"watch-card-{wid}")
                self.touch("pw-test")
                self.pg.wait_for_function("document.querySelector('#toast').innerText.length > 5 && !document.querySelector('#toast').innerText.includes('ligado')")
                self.pg.evaluate("v => { const b = document.createElement('button'); b.dataset.a = 'pw-person'; b.dataset.v = v; document.body.appendChild(b); b.click(); b.remove(); }", "person.beto")
                self.pg.wait_for_function("CORRERIA_TESTE.S.e.paginas.recebe.includes('person.beto')")
                self.pg.evaluate("CORRERIA_TESTE.S.tela = 'mais'; CORRERIA_TESTE.render()")
                self.says(".more-list", "Páginas vigiadas", "O que mudou nas páginas que você escolheu.")
                self.pg.click('.more-list [data-a="pw-open"]')
                self.says("#app", "Nenhuma página vigiada. Toque em Vigiar página e cole o link.")
                self.pg.evaluate("CORRERIA_TESTE.S.tela = 'opcoes'; CORRERIA_TESTE.render()")
                self.pg.click('[data-a="pw-on"]')
                self.toast("Vigiar páginas desligado")


class TheWindow(FromScreen):
    def test_add_one_and_another(self):
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                self.on()
                self.list(wid, alt, theme_name)
                self.pg.click('[data-a="pw-new"]')
                self.pg.wait_for_selector("#pw-link")
                self.heights("#pw-link", "#pw-name", "#pw-look", '[data-a="pw-every"]', '[data-a="pw-add"]', '[data-a="pw-add-more"]')
                self.fits()
                self.photo(f"watch-window-{wid}")
                self.pg.click('[data-a="pw-add"]')
                self.toast("Cole o link da página.")
                self.assertEqual(self.pg.get_attribute("#pw-link", "aria-invalid"), "true")
                self.pg.fill("#pw-link", "javascript:alert(1)")
                self.pg.click('[data-a="pw-add"]')
                self.toast("Esse link não é de uma página da internet.")
                self.pg.fill("#pw-link", SHOP)
                self.pg.fill("#pw-name", "Cafeteira")
                self.pg.fill("#pw-look", "o preço")
                self.pg.click('[data-a="pw-every"][data-v="6h"]')
                self.pg.click('[data-a="pw-add-more"]')
                self.toast("Adicionado. Pode adicionar o próximo.")
                self.pg.wait_for_function("document.querySelector('#pw-link').value === ''")
                self.assertEqual(self.pg.get_attribute('[data-a="pw-every"][data-v="6h"]', "aria-checked"), "true", "de quanto em quanto tempo continua")
                self.pg.fill("#pw-link", "prefeitura.exemplo.com/concurso")
                self.pg.click('[data-a="pw-every"][data-v="dia"]')
                self.pg.click('[data-a="pw-add"]')
                self.toast("Vigiando Concurso.")
                self.pg.wait_for_selector("#window", state="detached")
                self.says("#pw-igual", "Cafeteira", "R$ 199,90, sem mudança desde", "Olha: o preço · de 6 em 6 horas · conferida hoje às", "Concurso", "uma vez por dia")
                self.assertEqual([p["olhar"] for p in S.WATCHED.pages()], ["o preço", ""])

    def test_the_question_before_leaving(self):
        self.on()
        self.list()
        self.pg.click('[data-a="pw-new"]')
        self.pg.click('#window [data-a="janela-fechar"]')
        self.pg.wait_for_selector("#window", state="detached")
        self.pg.click('[data-a="pw-new"]')
        self.pg.fill("#pw-link", SHOP)
        self.pg.click('#window [data-a="janela-fechar"]')
        self.says("#leave", "Salvar as mudanças?")
        self.pg.click('[data-a="sair-descartar"]')
        self.pg.wait_for_selector("#window", state="detached")
        self.assertEqual(S.WATCHED.pages(), [])
        self.pg.click('[data-a="pw-new"]')
        self.assertEqual(self.pg.input_value("#pw-link"), "")
        self.pg.fill("#pw-link", SHOP)
        self.pg.click('#window [data-a="janela-fechar"]')
        self.pg.click('[data-a="sair-salvar"]')
        self.says("#pw-igual", "Cafeteira Sol")


class TheList(FromScreen):
    def test_every_group(self):
        self.on()
        shop = S.WATCHED.add(SHOP, "Cafeteira", "o preço")
        notice = S.WATCHED.add(NOTICE, "Concurso da prefeitura")
        S.WATCHED.add(LONG, "Prateleira de madeira para o quarto do Davi", "o preço")
        S.WATCHED.add(LONG, asked_by="Claude")
        self.site[SHOP] = "<main><p>R$ 179,90</p></main>"
        self.site[NOTICE] = Refused("O site não deixa programas lerem essa página.", "robots")
        self.check(shop)
        self.check(notice)
        S.WATCHED.mark(notice["id"], parou=True)
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                self.list(wid, alt, theme_name)
                self.says("#pw-mudou", "Mudaram", "Cafeteira", "O preço baixou de R$ 199,90 para R$ 179,90.", "Mudou hoje às", "Olha: o preço")
                self.says("#pw-erro", "Não abriram", "Concurso da prefeitura", "O site não deixa programas lerem essa página. O CorrerIA parou de tentar.")
                self.says("#pw-igual", "Prateleira de madeira para o quarto do Davi", "R$ 5,00, sem mudança desde")
                self.says("#pw-espera", "Para conferir", "Pedida pelo Claude. Confira o link antes de vigiar.", LONG)
                self.assertEqual((self.pg.get_attribute("#pw-mudou a.btn", "href"), self.pg.get_attribute("#pw-mudou a.btn", "rel"), self.pg.locator("#pw-espera a").count()), (SHOP, "noopener noreferrer", 0))
                self.fits()
                self.pg.click("#pw-mudou summary")
                self.says("#pw-mudou details", "Antes: R$ 199,90", "Agora: R$ 179,90")
                self.contrast("#pw-mudou small", "#pw-erro small.error", "#pw-mudou details .t")
                self.photo(f"watch-list-{wid}")

    def test_check_now_approve_and_delete(self):
        self.on()
        shop = S.WATCHED.add(SHOP, "Cafeteira", "o preço")
        S.WATCHED.add(LONG, "Do Claude", asked_by="Claude")
        S.WATCHED.mark(shop["id"], lida=0)
        self.site[SHOP] = "<main><p>R$ 209,90</p></main>"
        self.list()
        self.pg.click("#pw-igual summary")
        self.says("#pw-igual details", "Nenhuma mudança até agora.")
        self.pg.click('#pw-igual [data-a="pw-check"]')
        self.toast("Cafeteira: O preço subiu de R$ 199,90 para R$ 209,90.".replace("R$ ", "R$\u00a0"))
        self.says("#pw-mudou", "Agora: R$ 209,90")
        self.site[LONG] = Refused("Essa página não abriu. Confira o link e tente de novo.")
        self.pg.click('[data-a="pw-approve"]')
        self.toast("Essa página não abriu.")
        self.site[LONG] = "<title>Produto</title><p>R$ 5,00</p>"
        self.pg.click('[data-a="pw-approve"]')
        self.toast("Vigiando Do Claude")
        self.pg.wait_for_selector("#pw-espera", state="detached")
        self.pg.click('#pw-igual [data-a="pw-delete"]')
        self.toast("Página apagada")
        self.pg.wait_for_selector("#pw-igual", state="detached")
        self.pg.click("#toast .toast-a")
        self.says("#pw-igual", "Do Claude")
        with mock.patch.object(S.WATCHED, "erase", side_effect=ValueError(W.TITLE)):
            self.pg.click('#pw-igual [data-a="pw-delete"]')
            self.toast(W.TITLE)

    def test_the_list_that_did_not_come(self):
        self.on()
        self.open_(width=390, height=844)
        self.pg.route("**/api/paginas", lambda r: r.fulfill(status=500, json={"erro": "Deu erro."}))
        self.touch("pw-open")
        self.pg.wait_for_selector('[data-a="de-novo"][data-v="paginas"]')
        self.pg.unroute("**/api/paginas")
        self.pg.click('[data-a="de-novo"][data-v="paginas"]')
        self.says("#app", "Nenhuma página vigiada.")


if __name__ == "__main__":
    unittest.main()
