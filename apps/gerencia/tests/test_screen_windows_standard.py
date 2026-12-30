"""As janelas no padrão da família: toda escolha num campo com título, o Abrir tudo com dois campos que fecham, e o lápis só no que se escreve."""
import unittest

from tests.screen_base import BANKS, base
from tests.test_screen_more import MoreScreen

INV = {"id": "i1", "nome": "CDB Lua", "banco": "b-azul", "valor": 5000, "indexador": "cdi_pct", "taxa": 104, "tipo": "cdb",
       "data_valor": "2026-11-01", "titular": "meu"}
RECURRING = {"id": "r-sol", "tipo": "despesa", "descricao": "Plano Sol", "valor": 110, "dia": 5, "freq": "mensal", "inicio": "2026-01",
        "categoria": "c-assinaturas"}

# O que cada janela tem: as escolhas soltas (sem um campo com título em volta), os campos que fecham, o Abrir tudo e os
# títulos com o lápis.
LOOK_AT = r"""() => { const T = window.GERENCIA_TESTE, f = document.querySelector('#sheets .page-sheet');
  if (!f) return null;
  const corpo = f.querySelector('.dialog-body');
  const soltas = [...corpo.querySelectorAll('.seg, .chips, .colors')].filter(g => g.offsetParent && !g.closest('.form-field'))
    .map(g => g.textContent.trim().replace(/\s+/g, ' ').slice(0, 40));
  const bt = f.querySelector('.fold-all-button');
  return {soltas, dobraveis: corpo.querySelectorAll('.fold-c').length, abrirTudo: !!(bt && !bt.hidden && bt.offsetParent),
    lapis: [...corpo.querySelectorAll('.field-ic')].filter(s => T.fieldIcon(s.parentNode.textContent) === 'edit')
      .map(s => { const c = s.parentNode.cloneNode(true); c.querySelectorAll('.fl-val').forEach(x => x.remove());
        return c.textContent.trim().replace(/\s*\(opcional\)$/, ''); })}; }"""
DIALOGS = [
    ("Nova despesa", "T.openEntry(null, {tipo: 'despesa'})"),
    ("Novo recebimento", "T.openEntry(null, {tipo: 'receita'})"),
    ("Novo fixo", "T.openEntry(null, {tipo: 'despesa', repete: 'mensal'})"),
    ("Nova categoria", "T.openCategory(null)"),
    ("Editar categoria", "T.openCategory('c-mercado')"),
    ("Novo banco", "T.openBank(null)"),
    ("Nova oportunidade", "T.openGoal(null)"),
    ("Novo benefício", "T.openBenefit(null)"),
    ("Novo investimento", "T.openInvestment(null)"),
    ("Aplicar", "T.openInvest('i1')"),
    ("Transferir", "T.openTransfer('i1')"),
    ("Horizonte", "T.openHorizon()"),
    ("Período", "T.openPeriod()"),
    ("Ler benefícios", "T.openReadBenefits()"),
]
WRITE_ONLY = {"Nome", "Descrição", "Observação"}


class TestDialogs1140(MoreScreen):
    def open_dialog(self, js):
        self.js(f"({js}, true)")
        self.pg.wait_for_selector("#sheets .page-sheet .dialog-body")
        self.pg.wait_for_timeout(150)  # o fold-all.js põe o botão no quadro seguinte
        return self.js(f"({LOOK_AT})()")

    def close_window(self):
        for _ in range(3):
            if not self.js("!!T.TOP_SHEET"):
                return
            self.js("(T.closeSheet(true), true)")
            self.pg.wait_for_timeout(80)

    def test_toda_escolha_num_campo_com_titulo(self):
        self.open_(base(bancos=BANKS, investimentos=[INV], recorrencias=[RECURRING]), ui={"tab": "mais"})
        for name, js in DIALOGS:
            with self.subTest(janela=name):
                o = self.open_dialog(js)
                self.assertIsNotNone(o, name)
                self.assertEqual(o["soltas"], [], f"{name}: escolha sem o título do campo")
                if o["dobraveis"] >= 2:
                    self.assertTrue(o["abrirTudo"], f"{name}: {o['dobraveis']} campos que fecham e sem o Abrir tudo")
                self.assertLessEqual(set(o["lapis"]), WRITE_ONLY, f"{name}: o lápis numa escolha")
                self.close_window()

    def test_1_156_abrir_tudo_no_cabecalho_da_janela(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais"})
        self.open_dialog("T.openEntry(null, {tipo: 'despesa'})")
        r = self.js("""(() => { const cab = document.querySelector('#sheets .dialog-header'), b = cab.querySelector(':scope > .fold-all-button.dt-header');
          const x = cab.querySelector('[data-a="fechar"]'), h = cab.querySelector('h2');
          return {tem: !!b, antes: !!b && b.nextElementSibling === x, rotulo: b && b.getAttribute('aria-label'),
            linha: document.querySelectorAll('#sheets .fold-all-line.dt-window').length,
            mesma: !!b && Math.abs(b.getBoundingClientRect().top + b.offsetHeight / 2 - (x.getBoundingClientRect().top + x.offsetHeight / 2)) < 4,
            depois: !!b && b.getBoundingClientRect().left >= h.getBoundingClientRect().right}; })()""")
        self.assertTrue(r["tem"], "o botão no cabeçalho da janela")
        self.assertTrue(r["antes"], "logo antes do X")
        self.assertIn(r["rotulo"], ("Fechar tudo", "Abrir tudo"))
        self.assertEqual(r["linha"], 0, "sem a linha fina embaixo do cabeçalho")
        self.assertTrue(r["mesma"], "na mesma linha do X")
        self.assertTrue(r["depois"], "à direita do título")
        self.click('#sheets .dialog-header > .fold-all-button')
        self.assertEqual(self.js("[...document.querySelectorAll('#sheets .fold-c')].filter(c => !c.classList.contains('shut')).length"), 0,
                         "o Fechar tudo fecha os campos")
        self.click('#sheets .dialog-header > .fold-all-button')  # aberto de novo: o aparelho lembra, e os outros testes esperam os campos abertos
        self.close_window()

    def test_nova_categoria_com_o_tipo_e_o_abrir_tudo(self):
        self.open_(base(), ui={"tab": "mais"})
        o = self.open_dialog("T.openCategory(null)")
        self.assertTrue(o["abrirTudo"])
        kind = self.pg.locator("#sheets .fold-c", has=self.pg.locator('[data-a="cat-tipo"]'))
        self.assertEqual(kind.count(), 1)
        self.assertIn("Tipo", kind.locator(".lbl").first.inner_text())
        # a Cor com a paleta, não o lápis
        self.assertEqual(self.js("T.fieldIcon('Cor')"), "palette")
        kind.locator(".lbl").first.click()
        self.assertIn("Gasto", kind.locator(".fl-val").inner_text())

    def test_com_qual_cartao_num_campo_a_parte(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais"})
        self.open_dialog("T.openEntry(null, {tipo: 'despesa'})")
        self.js("(T.LF.conta = 'k-ana', T.renderSheet(), true)")
        card = self.pg.locator("#sheets .form-field.lf-card-field")
        self.assertEqual(card.count(), 1)
        self.assertIn("Com qual cartão", card.locator(".lbl").inner_text())
        self.assertEqual(card.locator('[data-a="lf-cartao"]').count(), 2)
        # o Como pagou fica só com as contas
        did_pay = self.pg.locator("#sheets .form-field", has=self.pg.locator('[data-a="lf-conta"]'))
        self.assertEqual(did_pay.locator('[data-a="lf-cartao"]').count(), 0)
        self.assertEqual(self.js("T.fieldIcon('Com qual cartão')"), "card")
        self.assertEqual(self.js("T.fieldIcon('Como pagou')"), "wallet")
        # no cartão, a fatura embaixo, no mesmo campo
        card.locator('[data-a="lf-cartao"][data-v="1"]').click()
        self.assertIn("Entra na fatura", self.pg.locator("#sheets .form-field.lf-card-field .help-text").inner_text())
        # uma conta sem cartão: o campo some
        self.js("(T.LF.conta = 'k-verde', T.LF.cartao = false, T.renderSheet(), true)")
        self.assertEqual(self.pg.locator("#sheets .form-field.lf-card-field").count(), 0)

    def test_aplicar_com_a_conta_num_campo_a_parte(self):
        self.open_(base(bancos=BANKS, investimentos=[INV]), ui={"tab": "mais"})
        self.open_dialog("T.openInvest('i1')")
        self.pg.locator('#sheets [data-a="ap-destino"][data-v="novo"]').click()
        account = self.pg.locator("#sheets .form-field.apply-account-field")
        self.assertIn("De qual conta", account.locator(".lbl").inner_text())
        self.assertGreater(account.locator('[data-a="ap-conta"]').count(), 0)


if __name__ == "__main__":
    unittest.main()
