"""CorrerIA na tela: as Encomendas por e-mail no quadro dos E-mails do governo (a chave, as lojas, o Procurar lojas, a hora do aviso), Mais ›
Encomendas, o Chegou com o Desfazer e a janela que guarda no InventarIA. Com o Google de mentira e a casa inventada; CORRERIA_PRINTS=<pasta>
guarda as fotos."""
import unittest
from datetime import timedelta
import unittest.mock as mock

from tests.test_parcels import diz, loja
from tests.test_screen_last_backup import TELAS
from tests.test_screen_email_events import DaTela as Da176
from tests.test_screen_states import S


class DaTela(Da176):
    def setUp(self):
        super().setUp()
        self.diz_loja = {}
        p = mock.patch.object(S, "ia_da_encomenda", lambda pedido: next((v for k, v in self.diz_loja.items() if k in pedido), None))
        p.start()
        self.addCleanup(p.stop)

    def com_lojas(self):
        self.com_emails(entrar=not self.conta.publico()["conectado"])
        S.EMAILS.mudar({"entregas_on": True})
        S.EMAILS.mudar({"entregas": "lojasol.exemplo", "marca": True})

    def tres(self):
        """Uma que chega hoje, uma a caminho, uma atrasada e uma sem nome."""
        hoje = S.EMAILS.hoje()
        br, iso = (lambda n: (hoje + timedelta(days=n)).strftime("%d/%m/%Y")), (lambda n: (hoje + timedelta(days=n)).isoformat())
        for mid, nome, k, texto in (("a", "Ração do Rex", {"situacao": "saiu", "hora": "18:00"}, "chega até as 18h"), ("b", "Tênis da Ana", {"data": iso(3)}, f"chega em {br(3)}"),
                                    ("c", "Prateleira de madeira para o quarto do Davi", {"data": iso(-1)}, f"chega em {br(-1)}"), ("d", "", {}, "código 998877")):
            self.diz_loja[f"Pedido {mid}"] = diz(produto=nome, **k)
            self.chega(mid, **loja(f"Pedido {mid} foi enviado", f"{nome} {texto}"))
        S.EMAILS.conferir()

    def vai(self, larg, alt, tema):
        self.abrir(largura=larg, altura=alt)
        self.pg.emulate_media(color_scheme=tema)
        self.pg.evaluate("() => { const b = document.createElement('button'); b.dataset.a = 'tela-encomendas'; document.body.appendChild(b); b.click(); b.remove(); }")
        self.pg.wait_for_selector("#enc-hoje")


class AsLojas(DaTela):
    def test_a_chave_as_lojas_e_a_hora(self):
        for larg, alt, tema in TELAS:
            with self.subTest(largura=larg):
                S.EMAILS._gravar({})
                self.com_emails(entrar=not self.conta.publico()["conectado"])
                self.tema(larg, alt, tema)
                sw = '[data-a="entregas-ligar"]'
                self.pg.wait_for_selector(sw)
                self.assertEqual((self.pg.get_attribute(sw, "aria-checked"), self.pg.locator("#entregas-de").count()), ("false", 0), "de início, desligada")
                self.pg.evaluate("CORRERIA_TESTE.S.tela = 'mais'; CORRERIA_TESTE.render()")
                self.assertEqual(self.pg.locator('[data-a="tela-encomendas"]').count(), 0, "desligada, some do Mais")
                self.pg.evaluate("CORRERIA_TESTE.S.tela = 'opcoes'; CORRERIA_TESTE.render()")
                self.pg.click(sw)
                self.aviso("Encomendas por e-mail ligadas")
                with mock.patch.object(S.EMAILS, "lojas", lambda: [{"dominio": "lojasol.exemplo", "nome": "Loja Sol", "n": 3}, {"dominio": "lojalua.exemplo", "nome": "Loja Lua", "n": 1}]):
                    self.pg.click("#entregas-lojas")
                    self.pg.wait_for_selector('[data-a="entregas-de"][data-v="lojalua.exemplo"]')
                self.assertEqual(self.grupo("De quais lojas"), [["lojasol.exemplo", False], ["lojalua.exemplo", False], ["Outro", False]])
                self.pg.click('[data-a="entregas-de"][data-v="lojasol.exemplo"]')
                self.espera(entregas=["lojasol.exemplo"])
                self.pg.click('[data-a="entregas-outro"]')
                self.pg.click("#entregas-de-ok")
                self.aviso("Escreva um endereço, ou só o que vem depois do @.")
                self.pg.fill("#f-entregas-de", "@Transporta.exemplo")
                self.pg.press("#f-entregas-de", "Enter")
                self.espera(entregas=["lojasol.exemplo", "transporta.exemplo"])
                self.pg.wait_for_selector("#f-entregas-de", state="detached")
                for b in ('[data-a="entregas-de"]', '[data-a="entregas-outro"]', "#entregas-lojas", "#entregas-hora"):
                    self.assertGreaterEqual(self.altura(b), 50, b)
                self.cabe()
                self.foto_de("#entregas-de", f"186-lojas-{larg}")
                self.contraste("#entregas-chave span", "#entregas-de .chip.on")
                self.pg.click('[data-a="entregas-de"][data-v="transporta.exemplo"]')
                self.aviso("Sem as encomendas de transporta.exemplo")
                self.espera(entregas=["lojasol.exemplo"])
                self.assertEqual(self.pg.get_attribute('[data-a="entregas-de"][data-v="transporta.exemplo"]', "aria-pressed"), "false", "a que saiu fica à vista")
                self.pg.click("#toast .toast-a")
                self.espera(entregas=["lojasol.exemplo", "transporta.exemplo"])
                self.pg.wait_for_selector('[data-a="entregas-de"][data-v="transporta.exemplo"][aria-pressed="true"]')
                vao = self.pg.evaluate("document.querySelector('#entregas-lojas').getBoundingClientRect().top - document.querySelector('[data-a=\"entregas-outro\"]').getBoundingClientRect().bottom")
                self.assertGreaterEqual(round(vao), 12, "o Procurar não encosta no Outro")
                self.pg.select_option("#entregas-hora", "")
                self.espera(entregas_hora="")
                self.pg.evaluate("CORRERIA_TESTE.S.lojasG = null")
                S.EMAILS.esquecer()

    def test_nenhuma_loja_e_o_erro(self):
        self.com_emails()
        S.EMAILS.mudar({"entregas_on": True})
        self.cartao(largura=390, altura=800)
        with mock.patch.object(S.EMAILS, "lojas", lambda: []):
            self.pg.click("#entregas-lojas")
            self.ve("#entregas-de", "Nenhuma outra loja nos e-mails dos últimos 3 meses.")

        def cai():
            raise ValueError("O Google não respondeu.")
        with mock.patch.object(S.EMAILS, "lojas", cai):
            self.pg.click("#entregas-lojas")
            self.aviso("O Google não respondeu.")
        self.pg.wait_for_selector("#entregas-lojas:not([disabled])")


class ALista(DaTela):
    def test_a_lista_e_os_botoes(self):
        self.com_lojas()
        self.tres()
        for larg, alt, tema in TELAS:
            with self.subTest(largura=larg):
                self.vai(larg, alt, tema)
                self.ve("#enc-hoje", "Chega hoje", "Ração do Rex", "Saiu para entrega hoje, até as 18h", "Loja Sol (envios.lojasol.exemplo)")
                self.ve("#enc-atrasada", "Prateleira de madeira para o quarto do Davi", "Era para chegar até")
                self.ve("#enc-caminho", "Tênis da Ana", "Encomenda", "A caminho")
                self.assertEqual(self.pg.locator("#enc-chegou").count(), 0)
                self.cabe()
                self.foto(f"186-lista-{larg}")
                self.contraste("#enc-hoje small", "#enc-atrasada small.erro")
                self.pg.click('[data-enc="b"] [data-a="enc-chegou"]')
                self.aviso("Chegou")
                self.pg.wait_for_selector('#enc-chegou [data-enc="b"]')
                self.assertEqual(self.pg.locator("#janela").count(), 0, "sem o InventarIA, nada a guardar")
                self.pg.click("#toast .toast-a")
                self.pg.wait_for_selector('#enc-caminho [data-enc="b"]')
                self.pg.click('[data-enc="d"] [data-a="enc-tirar"]')
                self.pg.wait_for_selector('[data-enc="d"]', state="detached")
                self.pg.click("#toast .toast-a")
                self.pg.wait_for_selector('#enc-caminho [data-enc="d"]')

    def test_guardar_no_inventaria(self):
        self.com_lojas()
        self.tres()
        pedidos, comodos = [], [{"id": "sala", "nome": "Sala"}, {"id": "cozinha", "nome": "Cozinha"}, {"id": "Consumíveis", "nome": "Consumíveis"}]
        for k, v in (("_tem_inventaria", lambda: True), ("comodos_do_inventaria", lambda pessoa=None: comodos),
                     ("guardar_encomenda", lambda eid, nome, comodo, pessoa: pedidos.append((eid, nome, comodo)) or S.EMAILS.mudar_encomenda(eid, guardado="sal-1") and "ok")):
            p = mock.patch.object(S, k, v)
            p.start()
            self.addCleanup(p.stop)
        for larg, alt, tema in TELAS:
            with self.subTest(largura=larg):
                self.vai(larg, alt, tema)
                self.pg.click('[data-enc="b"] [data-a="enc-chegou"]')
                self.pg.wait_for_selector("#enc-comodos .chip")
                self.pg.wait_for_function("(id) => document.activeElement.id === id", arg="f-enc-nome")  # com o mouse, o cursor já está no campo
                self.assertEqual(self.pg.input_value("#f-enc-nome"), "Tênis da Ana")
                self.pg.click('[data-a="enc-guardar-ok"]')
                self.aviso("Escolha o cômodo.")
                self.pg.click('[data-a="enc-comodo"][data-v="sala"]')
                self.pg.fill("#f-enc-nome", "Tênis azul")
                self.foto(f"186-guardar-{larg}")
                self.pg.click('[data-a="enc-guardar-ok"]')
                self.aviso("Guardado no InventarIA")
                self.pg.wait_for_selector("#janela", state="detached")
                self.assertEqual(pedidos[-1], ("b", "Tênis azul", "sala"))
                self.ve("#enc-chegou", "No InventarIA")
                self.foto(f"186-chegou-{larg}")
                S.EMAILS.mudar_encomenda("b", guardado="", chegou="")

    def test_vazia(self):
        self.com_emails()
        S.EMAILS.mudar({"entregas_on": True})
        self.abrir(largura=390, altura=800)
        self.pg.evaluate("CORRERIA_TESTE.S.tela = 'mais'; CORRERIA_TESTE.render()")
        self.pg.click('[data-a="tela-encomendas"]')
        self.pg.wait_for_function("document.querySelector('#app').innerText.includes('Nenhuma encomenda a caminho.')")
        self.assertIn("Escolha as lojas em Mais › Configurações › Integrações › Conta do Google.", self.pg.inner_text("#app"))


if __name__ == "__main__":
    unittest.main()
