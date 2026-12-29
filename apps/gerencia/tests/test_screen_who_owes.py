"""Na tela: o Dividir este gasto na despesa, o cartão Acerto do Caixa › Fluxo, o Acertado e o Cobrar pelo Pix; e a conta da tela contra a do
who_owes.py. Pessoas, contas e chaves inventadas; o relógio parado em 02/11/2026."""
import copy
import os
import unittest

from tests.test_who_owes import A, HOJE, casa, fixo, gasto, mes
from tests.screen_base import BANCOS, Tela, base

FOTOS = os.environ.get("GE_FOTOS", "")
CARTAO = "#cx-acerto"
SW = '#folhas [data-a="lf-racha"]'


class Acerto(Tela):
    def tearDown(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        super().tearDown()

    def foto(self, nome, sel=None):
        if FOTOS:
            self.pg.wait_for_timeout(350)
            (self.pg.locator(sel) if sel else self.pg).screenshot(path=f"{FOTOS}/ge-ac-{nome}.png")

    def fluxo(self, *lancs, fixos=(), dividir=True, **ajustes):
        self.abrir(base(bancos=BANCOS, lancamentos=copy.deepcopy(list(lancs)), recorrencias=copy.deepcopy(list(fixos)), ajustes={"dividir": dividir, **ajustes}), ui={"cxModo": "fluxo"})
        self.ir("caixa")

    def cartao(self):
        return self.pg.inner_text(CARTAO).replace("\u00a0", " ")

    def salvar(self, alcance=None):
        n = self.dados()["rev"]
        self.clicar('#folhas [data-a="lf-salvar"]' + (f'[data-v="{alcance}"]' if alcance else ":not([data-mais])"))
        self.pg.wait_for_function("n => window.GERENCIA_TESTE.S.d.rev > n && !window.GERENCIA_TESTE.FOLHA", arg=n)

    def test_desligado_nao_aparece(self):
        self.fluxo(gasto("jantar", 120), dividir=False)
        self.assertEqual(self.conta(CARTAO), 0)
        self.js("(T.abrirLancamento('jantar'), true)")
        self.assertEqual(self.conta(SW), 0)
        self.clicar('#folhas [data-a="lf-salvar"]')
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.FOLHA")
        self.assertEqual(self.dados()["lancamentos"][0]["racha"], {"com": "Beto", "quanto": "metade"}, "desligar não apaga o que já foi dividido")

    def test_ligar_nas_opcoes(self):
        self.fluxo(dividir=False)
        self.ir_mais("config", "opcoes")
        self.clicar('#op-caixa [data-a="ajuste"][data-k="dividir"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.S.d.ajustes.dividir === true")
        self.foto("opcoes", "#op-caixa")

    def test_o_cartao_e_o_acertado(self):
        muitos = [gasto(f"compra {k}", 10, data=f"2026-10-0{k}") for k in range(1, 7)]
        self.fluxo(gasto("jantar", 120), gasto("luz", 200, "k-beto", "2026-10-25", com="Ana"), gasto("mercado", 300, data="2026-10-28"), *muitos)
        t = self.cartao()
        for x in ("Beto deve R$ 140,00 a Ana", "28 de outubro · Ana pagou R$ 300,00", "25 de outubro · Beto pagou R$ 200,00", "− R$ 100,00"):
            self.assertIn(x, t)
        self.assertEqual(self.textos(CARTAO + " .ano-btns .btn"), ["Cobrar pelo Pix", "Acertado"])
        self.assertEqual(self.conta(CARTAO + " .acerto-par > .banco-row"), 6)
        for w in (320, 390, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.pg.wait_for_function("w => document.documentElement.scrollWidth <= w", arg=w)
            self.foto(f"cartao-{w}", CARTAO)
        self.clicar(CARTAO + ' [data-a="acerto-ok"]')
        self.pg.wait_for_function("() => !document.querySelector('#cx-acerto')")
        self.assertTrue(all(x["racha"]["ok"] == "2026-11-02" for x in self.dados()["lancamentos"]))
        self.clicar("#toast .toast-a")
        self.pg.wait_for_selector(CARTAO)
        self.assertFalse(any("ok" in x["racha"] for x in self.dados()["lancamentos"]))

    def test_quites_e_o_fixo_no_cartao(self):
        self.fluxo(gasto("jantar", 100), gasto("luz", 100, "k-beto", com="Ana"))
        self.assertIn("estão quites", self.cartao())
        self.assertEqual(self.textos(CARTAO + " .ano-btns .btn"), ["Acertado"])
        self.fluxo(mes("2026-09", cartao=True), fixos=[fixo(cartao=True)])
        self.assertIn("Beto deve R$ 100,00 a Ana", self.cartao())
        self.clicar(CARTAO + ' [data-a="acerto-ok"]')
        self.pg.wait_for_function("() => !document.querySelector('#cx-acerto')")
        self.assertEqual([(x["competencia"], x["racha"]) for x in self.dados()["lancamentos"]],
                         [(m, {"com": "Beto", "quanto": "metade", "ok": "2026-11-02"}) for m in ("2026-09", "2026-10")])

    def test_dividir_uma_despesa(self):
        self.fluxo()
        self.js("(T.abrirLancamento(null, {tipo: 'despesa', valor: 80, descricao: 'Jantar', conta: 'k-ana'}), true)")
        self.clicar(SW)
        self.assertEqual(self.textos('#folhas [data-a="lf-racha-pagou"]'), ["Ana", "Beto", "Outra pessoa"])
        self.assertEqual(self.textos('#folhas [data-a="lf-racha-com"]'), ["Beto", "Outra pessoa"])
        self.assertEqual(self.textos('#folhas [data-opcoes] .seg .on'), ["Ana", "Beto", "Metade"], "de quem é a conta, a outra pessoa da casa e a metade já vêm")
        self.assertIn("R$ 40,00", self.folha_texto().replace("\u00a0", " "))
        for w in (320, 390, 1280):
            self.pg.set_viewport_size({"width": w, "height": 1400})
            self.foto(f"janela-{w}")
        self.pg.set_viewport_size({"width": 390, "height": 844})
        self.clicar('#folhas [data-a="lf-racha-quanto"][data-v="valor"]')
        self.clicar('#folhas [data-a="lf-salvar"]:not([data-mais])')
        self.assertIn("Diga o valor.", self.folha_texto())
        self.digitar("#lf-racha-valor", "9000")
        self.clicar('#folhas [data-a="lf-salvar"]:not([data-mais])')
        self.assertIn("É mais do que o valor do gasto.", self.folha_texto())
        self.preencher("#lf-racha-valor", "3000")
        self.clicar('#folhas [data-a="lf-racha-pagou"][data-v="Beto"]')
        self.assertEqual(self.textos('#folhas [data-a="lf-racha-com"].on'), ["Ana"], "quem pagou não divide consigo")
        self.clicar('#folhas [data-a="lf-racha-com"][data-v=""]')
        self.clicar('#folhas [data-a="lf-salvar"]:not([data-mais])')
        self.assertIn("Diga com quem dividir.", self.folha_texto())
        self.digitar("#lf-racha-com", "Carla")
        self.salvar()
        self.assertEqual(self.dados()["lancamentos"][0]["racha"], {"com": "Carla", "quanto": "valor", "valor": 30, "pagou": "Beto"})
        self.assertIn("Carla deve R$ 30,00 a Beto", self.cartao())
        self.clicar(CARTAO + " .banco-row")
        self.assertEqual(self.textos('#folhas [data-opcoes] .seg .on'), ["Beto", "Carla", "Outro valor"])
        self.clicar(SW)
        self.salvar()
        self.assertNotIn("racha", self.dados()["lancamentos"][0])

    def test_sem_a_pessoa_da_conta_pergunta_quem_pagou(self):
        self.fluxo()
        self.js("(T.abrirLancamento(null, {tipo: 'despesa', valor: 80, descricao: 'Jantar', conta: ''}), true)")
        self.clicar(SW)
        self.clicar('#folhas [data-a="lf-salvar"]:not([data-mais])')
        t = self.folha_texto()
        self.assertIn("Diga quem pagou.", t)
        self.assertIn("Diga com quem dividir.", t)

    def test_parcelas(self):
        self.fluxo()
        self.js("(T.abrirLancamento(null, {tipo: 'despesa', valor: 1000, descricao: 'Sofá', conta: 'k-ana', cartao: true, repete: 'parcelado', vezes: 3}), true)")
        self.clicar(SW)
        self.clicar('#folhas [data-a="lf-racha-quanto"][data-v="valor"]')
        self.digitar("#lf-racha-valor", "40000")
        self.salvar()
        self.assertEqual([x["racha"]["valor"] for x in self.dados()["lancamentos"]], [133.33, 133.33, 133.34])
        self.assertIn("Beto deve R$ 133,33 a Ana", self.cartao(), "cada parcela no seu dia")

    def test_o_fixo(self):
        self.fluxo(mes("2026-10"), fixos=[fixo(racha=None)])
        self.js("(T.abrirLancamento('l-2026-10'), true)")
        self.clicar(SW)
        self.assertIn("Num fixo, vale deste mês em diante.", self.folha_texto())
        self.salvar("todos")
        d = self.dados()
        self.assertEqual(d["recorrencias"][0]["racha"], {"com": "Beto", "quanto": "metade", "desde": "2026-10"})
        self.assertNotIn("racha", d["lancamentos"][0], "o mês segue o fixo")
        self.assertIn("Beto deve R$ 50,00 a Ana", self.cartao())
        self.js("(T.abrirLancamento('l-2026-10'), true)")
        self.clicar(SW)
        self.salvar("este")
        self.assertIsNone(self.dados()["lancamentos"][0]["racha"])
        self.assertEqual(self.conta(CARTAO), 0)

    def test_ja_acertado(self):
        self.fluxo(gasto("jantar", 120, ok="2026-10-30"))
        self.js("(T.abrirLancamento('jantar'), true)")
        self.assertIn("Dividido com Beto. Acertado em 30/10/2026.", self.folha_texto())
        self.salvar()
        self.assertEqual(self.dados()["lancamentos"][0]["racha"]["ok"], "2026-10-30")
        self.js("(T.abrirLancamento('jantar'), true)")
        self.clicar('#folhas [data-a="lf-racha-volta"]')
        self.salvar()
        self.assertIn("Beto deve R$ 60,00 a Ana", self.cartao())

    def test_cobrar_pelo_pix(self):
        self.fluxo(gasto("jantar", 120))
        cel, erro = A.cobrar("51999991234", "Ana", 60), ""
        try:
            A.cobrar("ana", "Ana", 60)
        except ValueError as e:
            erro = str(e)
        self.js("""(window.__pix = T.api.pix, window.__pedidos = [], T.api.pix = async c => {
            window.__pedidos.push(c); if (c.chave === 'ana') throw new Error(a.erro); return a.cel; }, true)""", {"cel": cel, "erro": erro})
        self.addCleanup(lambda: self.js("(T.api.pix = window.__pix, true)"))
        self.clicar(CARTAO + ' [data-a="acerto-pix"]')
        self.clicar('#folhas [data-a="pix-gerar"]')
        self.assertIn("Escreva a chave Pix de quem recebe.", self.folha_texto())
        self.digitar("#pix-chave", "ana")
        self.clicar('#folhas [data-a="pix-gerar"]')
        self.pg.wait_for_selector("#folhas .msg-erro:has-text('não parece uma chave Pix')")
        self.preencher("#pix-chave", "51999991234")
        self.clicar('#folhas [data-a="pix-gerar"]')
        self.pg.wait_for_selector("#folhas .pix-qr")
        self.assertIn("Chave do tipo celular.", self.folha_texto())
        self.assertEqual(self.pg.input_value("#pix-chave"), "(51) 99999-1234")
        self.assertEqual(self.js("window.__pedidos.at(-1)"), {"chave": "51999991234", "nome": "Ana", "valor": 60})
        self.pg.wait_for_function("() => (window.GERENCIA_TESTE.S.d.ajustes.pix || {}).Ana === '(51) 99999-1234'")
        for w in (320, 390, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.foto(f"pix-{w}")
        self.assertTrue(self.pg.get_attribute('#folhas [data-a="cod-copiar"]', "data-v").startswith("000201"))
        self.digitar("#pix-chave", "ana@exemplo.com")
        self.pg.wait_for_function("() => !document.querySelector('.pix-qr')")
        self.js("(T.fecharFolha(true), true)")
        self.pg.wait_for_timeout(400)
        self.clicar(CARTAO + ' [data-a="acerto-pix"]')
        self.pg.wait_for_selector("#folhas .pix-qr")
        self.assertEqual(self.js("window.__pedidos.length"), 3, "com a chave guardada, o código já vem pronto")

    def test_a_conta_da_tela_e_a_do_servidor(self):
        casos = [casa(gasto("a", 10.01), gasto("b", 99.99, com="Carla", quanto="tudo"), gasto("c", 33.35, "k-beto", com="ana", quanto="valor", parte=12.34), gasto("d", 7, "k-beto", com="Carla", pagou="Davi")),
                 casa(mes("2026-08"), mes("2026-09"), mes("2026-10", racha=None), gasto("a", 40, "k-beto", com="Ana"), fixos=[fixo(), fixo("r-tv", 45.9, "2026-07", cartao=True)]),
                 casa(gasto("a", 10, pago=False), gasto("b", 10, pulado=True), gasto("c", 10, ok="2026-10-01"), gasto("d", 10, data="2026-11-03"), gasto("e", 10, pago=False, cartao=True)),
                 casa(gasto("a", 50), gasto("b", 50, "k-beto", com="Ana"))]
        for k, d in enumerate(casos):
            self.fluxo(*d["lancamentos"], fixos=d["recorrencias"])
            tela = self.js("T.acertos().map(p => [p.deve, p.recebe, p.valor, p.itens.map(i => [i.id, i.data, i.nome, i.pagou, i.total, i.parte])])")
            d["bancos"] = copy.deepcopy(BANCOS)
            self.assertEqual(tela, [[p["deve"], p["recebe"], p["valor"], [[i[c] for c in ("id", "data", "nome", "pagou", "total", "parte")] for i in p["itens"]]] for p in A.acertos(d, HOJE)], k)


if __name__ == "__main__":
    unittest.main()
