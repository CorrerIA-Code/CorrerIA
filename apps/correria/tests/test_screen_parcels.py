"""CorrerIA na tela: as Encomendas por e-mail no quadro dos E-mails do governo (a chave, as lojas, o Procurar lojas, a hora do aviso), Mais ›
Encomendas, o Chegou com o Desfazer e a janela que guarda no InventarIA. Com o Google de mentira e a casa inventada; CORRERIA_PRINTS=<pasta>
guarda as fotos."""
import unittest
from datetime import timedelta
import unittest.mock as mock

from tests.test_parcels import says, store
from tests.test_screen_last_backup import SCREEN_LIST
from tests.test_screen_email_events import FromScreen as Da176
from tests.test_screen_states import S


class FromScreen(Da176):
    def setUp(self):
        super().setUp()
        self.says_store = {}
        p = mock.patch.object(S, "parcel_ai", lambda request: next((v for k, v in self.says_store.items() if k in request), None))
        p.start()
        self.addCleanup(p.stop)

    def with_stores(self):
        self.with_emails(enter=not self.account.public_item()["conectado"])
        S.EMAILS.do_change({"entregas_on": True})
        S.EMAILS.do_change({"entregas": "lojasol.exemplo", "marca": True})

    def three_items(self):
        """Uma que chega hoje, uma a caminho, uma atrasada e uma sem nome."""
        today = S.EMAILS.today()
        br, iso = (lambda n: (today + timedelta(days=n)).strftime("%d/%m/%Y")), (lambda n: (today + timedelta(days=n)).isoformat())
        for mid, name, k, text in (("a", "Ração do Rex", {"situacao": "saiu", "hora": "18:00"}, "chega até as 18h"), ("b", "Tênis da Ana", {"data": iso(3)}, f"chega em {br(3)}"),
                                    ("c", "Prateleira de madeira para o quarto do Davi", {"data": iso(-1)}, f"chega em {br(-1)}"), ("d", "", {}, "código 998877")):
            self.says_store[f"Pedido {mid}"] = says(produto=name, **k)
            self.arrives(mid, **store(f"Pedido {mid} foi enviado", f"{name} {text}"))
        S.EMAILS.check()

    def goes(self, wid, alt, theme_name):
        self.open_(width=wid, height=alt)
        self.pg.emulate_media(color_scheme=theme_name)
        self.pg.evaluate("() => { const b = document.createElement('button'); b.dataset.a = 'tela-encomendas'; document.body.appendChild(b); b.click(); b.remove(); }")
        self.pg.wait_for_selector("#enc-hoje")


class TheStores(FromScreen):
    def test_a_chave_as_lojas_e_a_hora(self):
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                S.EMAILS._write({})
                self.with_emails(enter=not self.account.public_item()["conectado"])
                self.theme_name(wid, alt, theme_name)
                sw = '[data-a="entregas-ligar"]'
                self.pg.wait_for_selector(sw)
                self.assertEqual((self.pg.get_attribute(sw, "aria-checked"), self.pg.locator("#deliveries-from").count()), ("false", 0), "de início, desligada")
                self.pg.evaluate("CORRERIA_TESTE.S.tela = 'mais'; CORRERIA_TESTE.render()")
                self.assertEqual(self.pg.locator('[data-a="tela-encomendas"]').count(), 0, "desligada, some do Mais")
                self.pg.evaluate("CORRERIA_TESTE.S.tela = 'opcoes'; CORRERIA_TESTE.render()")
                self.pg.click(sw)
                self.notice("Encomendas por e-mail ligadas")
                with mock.patch.object(S.EMAILS, "stores", lambda turn=0: {"mais": turn < 1, "lojas": [{"dominio": "lojadovento.exemplo", "nome": "", "n": 1}] if turn else [{"dominio": "lojasol.exemplo", "nome": "Loja Sol", "n": 3}, {"dominio": "lojalua.exemplo", "nome": "Loja Lua", "n": 1}]}):
                    self.pg.click("#deliveries-stores")
                    self.pg.wait_for_selector('[data-a="entregas-de"][data-v="lojalua.exemplo"]')
                    self.pg.click("#deliveries-more")  # a loja usada há meses
                    self.pg.wait_for_selector('[data-a="entregas-de"][data-v="lojadovento.exemplo"]')
                    self.pg.wait_for_selector("#deliveries-more", state="detached")
                self.assertEqual(self.group("De quais lojas"), [["lojasol.exemplo", False], ["lojalua.exemplo", False], ["lojadovento.exemplo", False], ["Outro", False]])
                self.pg.click('[data-a="entregas-de"][data-v="lojasol.exemplo"]')
                self.waits(entregas=["lojasol.exemplo"])
                self.pg.click('[data-a="entregas-outro"]')
                self.pg.click("#deliveries-from-ok")
                self.notice("Escreva um endereço, ou só o que vem depois do @.")
                self.pg.fill("#f-deliveries-from", "@Transporta.exemplo")
                self.pg.press("#f-deliveries-from", "Enter")
                self.waits(entregas=["lojasol.exemplo", "transporta.exemplo"])
                self.pg.wait_for_selector("#f-deliveries-from", state="detached")
                for b in ('[data-a="entregas-de"]', '[data-a="entregas-outro"]', "#deliveries-stores", "#deliveries-time"):
                    self.assertGreaterEqual(self.height(b), 50, b)
                self.fits()
                self.photo_of("#deliveries-from", f"186-lojas-{wid}")
                self.contrast("#deliveries-key span", "#deliveries-from .chip.on")
                self.pg.click('[data-a="entregas-de"][data-v="transporta.exemplo"]')
                self.notice("Sem as encomendas de transporta.exemplo")
                self.waits(entregas=["lojasol.exemplo"])
                self.assertEqual(self.pg.get_attribute('[data-a="entregas-de"][data-v="transporta.exemplo"]', "aria-pressed"), "false", "a que saiu fica à vista")
                self.pg.click("#toast .toast-a")
                self.waits(entregas=["lojasol.exemplo", "transporta.exemplo"])
                self.pg.wait_for_selector('[data-a="entregas-de"][data-v="transporta.exemplo"][aria-pressed="true"]')
                gap = self.pg.evaluate("document.querySelector('#deliveries-stores').getBoundingClientRect().top - document.querySelector('[data-a=\"entregas-outro\"]').getBoundingClientRect().bottom")
                self.assertGreaterEqual(round(gap), 12, "o Procurar não encosta no Outro")
                self.pg.select_option("#deliveries-time", "")
                self.waits(entregas_hora="")
                self.pg.evaluate("CORRERIA_TESTE.S.lojasG = null")
                S.EMAILS.forget()

    def test_nenhuma_loja_e_o_erro(self):
        self.with_emails()
        S.EMAILS.do_change({"entregas_on": True})
        self.card(width=390, height=800)
        with mock.patch.object(S.EMAILS, "stores", lambda turn=0: {"lojas": [], "mais": False}):
            self.pg.click("#deliveries-stores")
            self.sees("#deliveries-from", "Nenhuma outra loja nos e-mails.")

        def falls(_turn):
            raise ValueError("O Google não respondeu.")
        with mock.patch.object(S.EMAILS, "stores", falls):
            self.pg.click("#deliveries-stores")
            self.notice("O Google não respondeu.")
        self.pg.wait_for_selector("#deliveries-stores:not([disabled])")


class TheList(FromScreen):
    def test_a_lista_e_os_botoes(self):
        self.with_stores()
        self.three_items()
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                self.goes(wid, alt, theme_name)
                self.sees("#enc-hoje", "Chega hoje", "Ração do Rex", "Saiu para entrega hoje, até as 18h", "Loja Sol (envios.lojasol.exemplo)")
                self.sees("#enc-atrasada", "Prateleira de madeira para o quarto do Davi", "Era para chegar até")
                self.sees("#enc-caminho", "Tênis da Ana", "Encomenda", "A caminho")
                self.assertEqual(self.pg.locator("#enc-chegou").count(), 0)
                self.fits()
                self.photo(f"186-lista-{wid}")
                self.contrast("#enc-hoje small", "#enc-atrasada small.error")
                self.pg.click('[data-enc="b"] [data-a="enc-chegou"]')
                self.notice("Chegou")
                self.pg.wait_for_selector('#enc-chegou [data-enc="b"]')
                self.assertEqual(self.pg.locator("#window").count(), 0, "sem o InventarIA, nada a guardar")
                self.pg.click("#toast .toast-a")
                self.pg.wait_for_selector('#enc-caminho [data-enc="b"]')
                self.pg.click('[data-enc="d"] [data-a="enc-tirar"]')
                self.pg.wait_for_selector('[data-enc="d"]', state="detached")
                self.pg.click("#toast .toast-a")
                self.pg.wait_for_selector('#enc-caminho [data-enc="d"]')

    def test_guardar_no_inventaria(self):
        self.with_stores()
        self.three_items()
        requests, rooms = [], [{"id": "sala", "nome": "Sala"}, {"id": "cozinha", "nome": "Cozinha"}, {"id": "Consumíveis", "nome": "Consumíveis"}]
        for k, v in (("_tem_inventaria", lambda: True), ("comodos_do_inventaria", lambda person=None: rooms),
                     ("store_parcel", lambda eid, name, room, person: requests.append((eid, name, room)) or S.EMAILS.change_parcel(eid, guardado="sal-1") and "ok")):
            p = mock.patch.object(S, k, v)
            p.start()
            self.addCleanup(p.stop)
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                self.goes(wid, alt, theme_name)
                self.pg.click('[data-enc="b"] [data-a="enc-chegou"]')
                self.pg.wait_for_selector("#enc-comodos .chip")
                self.pg.wait_for_function("(id) => document.activeElement.id === id", arg="f-parcel-name")  # com o mouse, o cursor já está no campo
                self.assertEqual(self.pg.input_value("#f-parcel-name"), "Tênis da Ana")
                self.pg.click('[data-a="enc-guardar-ok"]')
                self.notice("Escolha o cômodo.")
                self.pg.click('[data-a="enc-comodo"][data-v="sala"]')
                self.pg.fill("#f-parcel-name", "Tênis azul")
                self.photo(f"186-guardar-{wid}")
                self.pg.click('[data-a="enc-guardar-ok"]')
                self.notice("Guardado no InventarIA")
                self.pg.wait_for_selector("#window", state="detached")
                self.assertEqual(requests[-1], ("b", "Tênis azul", "sala"))
                self.sees("#enc-chegou", "No InventarIA")
                self.photo(f"186-chegou-{wid}")
                S.EMAILS.change_parcel("b", guardado="", chegou="")

    def test_a_janela_seguinte_fica(self):
        """Fechada a janela enquanto o InventarIA guardava, a resposta fechava a da outra encomenda, aberta depois."""
        self.with_stores()
        self.three_items()
        for k, v in (("_tem_inventaria", lambda: True), ("comodos_do_inventaria", lambda person=None: [{"id": "sala", "nome": "Sala"}]),
                     ("store_parcel", lambda eid, name, room, person: S.EMAILS.change_parcel(eid, guardado="sal-1") and "ok")):
            p = mock.patch.object(S, k, v)
            p.start()
            self.addCleanup(p.stop)
        for eid in ("b", "c"):
            S.EMAILS.change_parcel(eid, chegou=S.EMAILS.today().isoformat())
        self.goes(390, 844, "dark")
        self.pg.click('[data-enc="b"] [data-a="enc-guardar"]')
        self.pg.click('[data-a="enc-comodo"][data-v="sala"]')
        self.pg.evaluate("""() => { const real = window.fetch;
          window.fetch = (u, o) => (String(u).endsWith('encomendas/mudar') ? new Promise(ok => { window.__go = () => ok(real(u, o)); }) : real(u, o)); }""")
        self.pg.click('[data-a="enc-guardar-ok"]')
        self.pg.wait_for_function("!!window.__go")
        self.pg.click('#window .window-header [data-a="janela-fechar"]')
        self.pg.wait_for_selector("#window", state="detached")
        self.pg.click('[data-enc="c"] [data-a="enc-guardar"]')
        self.pg.evaluate("() => { window.__go(); }")
        self.notice("Guardado no InventarIA")
        self.assertEqual(self.pg.locator("#f-parcel-name").count() and self.pg.input_value("#f-parcel-name"), "Prateleira de madeira para o quarto do Davi")

    def test_vazia(self):
        self.with_emails()
        S.EMAILS.do_change({"entregas_on": True})
        self.open_(width=390, height=800)
        self.pg.evaluate("CORRERIA_TESTE.S.tela = 'mais'; CORRERIA_TESTE.render()")
        self.pg.click('[data-a="tela-encomendas"]')
        self.pg.wait_for_function("document.querySelector('#app').innerText.includes('Nenhuma encomenda a caminho.')")
        self.assertIn("Escolha as lojas em Mais › Configurações › Integrações › Conta do Google.", self.pg.inner_text("#app"))


if __name__ == "__main__":
    unittest.main()
