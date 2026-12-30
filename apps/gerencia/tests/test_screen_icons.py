"""O padrão da família: toda seção com o cabeçalho (ícone e título), toda linha com título com um ícone pequeno antes dele, todo botão com texto com
ícone, e sem linha entre as linhas de opções. Confere as telas do app e as janelas mais usadas, com dados inventados (Ana, Beto, Banco Azul, Banco
Verde)."""
import unittest

from tests.screen_base import Screen, base, BANKS
from tests.test_screen_invest import INVS

# o que fica de fora: as linhas de listas de dados (lançamentos, investimentos, benefícios, vencimentos, calendário), as
# sugestões de texto e as abas; uma escolha com a bolinha da cor (categoria, conta, banco) já tem a sua marca
CHECKS = """() => {
  const vis = e => e && e.getClientRects().length;
  const fora = '.tab-row, nav, .tabbar, .bar, .sug-box, .cal, .lista-lanc, .invest-list, .due-list, .side, .scoreboard, p, .help-text, .note-text';  // um link no meio do texto não é botão
  const ruins = [];
  for (const b of document.querySelectorAll('#app button, #app a.btn, #sheets button, #sheets a.btn, #toast button')) {
    if (!vis(b) || b.closest(fora)) continue;
    const t = b.textContent.trim();
    if (!t || b.querySelector('svg, img, .boleto, .tsw, .sw-ring')) continue;
    if (b.matches('.entry, .invest, .benefit-t, .due-it, .due-bar, .sug-op, .hl-row, .op, .line, .menu-row, .side-item, .cal-d, .cal-m, .cal-heading, .sw, .email-l, .ai-item, .cat-l, .fx-l, .day, .bc-l')) continue;
    ruins.push('botão sem ícone: ' + t.replace(/\\s+/g, ' ').slice(0, 40));
  }
  // 1.192.0: um nome de ícone que não existe deixava o lugar dele em branco (o Outro dos níveis, no Novo banco)
  for (const s of document.querySelectorAll('#app svg.ic, #app svg.ic-s, #sheets svg.ic, #sheets svg.ic-s, #nav svg')) {
    if (vis(s) && !s.children.length) ruins.push('ícone em branco: ' + (s.closest('button, .lbl, .rot, h1, h2') || s.parentElement).textContent.trim().replace(/\\s+/g, ' ').slice(0, 40));
  }
  // com o ícone, o texto continua cabendo no botão (1.198.0: medido sem a área do toque, o ::before solto, que passa do botão pequeno)
  const passa = b => { b.classList.add('choice-measure'); const r = b.scrollWidth > b.clientWidth + 1; b.classList.remove('choice-measure'); return r; };
  for (const b of document.querySelectorAll('#app button, #sheets button')) {
    if (vis(b) && b.querySelector('svg') && b.textContent.trim() && getComputedStyle(b).overflowX !== 'auto' && passa(b))
      ruins.push('texto cortado: ' + b.textContent.trim().replace(/\\s+/g, ' ').slice(0, 40));
  }
  for (const b of document.querySelectorAll('#app .card .line-sw > div > b, #app .card .form-field > label, #app .card .form-field > .lbl, #app .card .opts > li > .ot > b')) {
    if (vis(b) && !b.querySelector('svg')) ruins.push('linha sem ícone: ' + b.textContent.trim().slice(0, 40));
  }
  for (const c of document.querySelectorAll('#app .more-panel > section.card, #app .more-panel > .card')) {
    if (vis(c) && !c.querySelector(':scope > .more-head svg')) ruins.push('seção sem cabeçalho: ' + (c.id || c.className));
  }
  // o título da tela e o de cada janela com o ícone
  const tt = document.querySelector('#app .header-line h1');
  if (vis(tt) && !tt.querySelector('.more-ic svg')) ruins.push('tela sem ícone no título: ' + tt.textContent.trim());
  const fh = document.querySelector('#sheets .dialog-header h2');
  if (vis(fh) && !fh.querySelector('.dialog-ic svg')) ruins.push('janela sem ícone no título: ' + fh.textContent.trim());
  // 1.71.2: as abas que não cabem mostram a seta do lado de onde há mais (por cima das abas); as que cabem, nenhuma
  const tb = document.querySelector('#app .tab-row-wrap > .more-tab-row');
  if (vis(tb)) {
    const w = tb.parentElement, mais = tb.scrollWidth > tb.clientWidth + 2;
    if (mais !== (w.classList.contains('has-right') || w.classList.contains('has-left'))) ruins.push('abas: a seta não bate com o que cabe');
    const f = w.querySelector('.tab-row-end.at-right');
    if (w.classList.contains('has-right')) { const r = f.getBoundingClientRect(); f.style.pointerEvents = 'auto'; const e = document.elementFromPoint(r.right - 6, (r.top + r.bottom) / 2); f.style.pointerEvents = ''; if (!(e && e.closest('.tab-row-end'))) ruins.push('abas: a seta escondida'); }
  }
  for (const l of document.querySelectorAll('#app .card .opts, #app .card .opts > li')) {
    if (vis(l) && (parseFloat(getComputedStyle(l).borderTopWidth) > 0 || parseFloat(getComputedStyle(l).borderBottomWidth) > 0)) { ruins.push('linha na lista de opções: ' + l.textContent.trim().slice(0, 30)); break; }
  }
  for (const l of document.querySelectorAll('#app .card .line-sw')) {
    if (vis(l) && parseFloat(getComputedStyle(l).borderTopWidth) > 0) { ruins.push('linha entre as opções: ' + l.textContent.trim().slice(0, 30)); break; }
  }
  return [...new Set(ruins)];
}"""


class TestIcons(Screen):
    def check(self, where):
        # O que não cabe, o no-clipping.js resolve nos quadros seguintes (sem o ícone em cima do texto); aqui, na hora
        self.pg.evaluate("() => window.semCorte && window.semCorte.conferir(document)")
        self.assertEqual(self.pg.evaluate(CHECKS), [], where)

    def data(self):
        return base(bancos=BANKS, investimentos=INVS, ajustes={"corrigir": True, "ia": True, "dicas": True},
                    lancamentos=[{"id": "l1", "tipo": "despesa", "descricao": "Feira", "valor": 10, "data": "2026-11-01", "categoria": "c-mercado", "pago": True}],
                    recorrencias=[{"id": "r1", "descricao": "Aluguel", "valor": 1500, "inicio": "2026-01", "tipo": "despesa", "dia": 5, "categoria": "c-moradia"}])

    def test_as_telas(self):
        self.screen_list()

    def test_as_telas_num_celular_estreito(self):
        self.pg.set_viewport_size({"width": 320, "height": 700})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
        self.screen_list()
        self.dialogs()

    def screen_list(self):
        for tab in ("inicio", "caixa", "investimentos"):
            self.open_(self.data(), ui={"tab": tab})
            self.check(tab)
        for screen in ("bancos", "caixa", "invest", "beneficios", "sobre"):
            self.open_(self.data(), ui={"tab": "mais", "maisTela": screen})
            self.check("Mais › " + screen)
        for tab_name in ("integracoes", "dados", "aparencia", "opcoes"):
            self.open_(self.data(), ui={"tab": "mais", "maisTela": "config", "maisAba": tab_name})
            self.check("Configurações › " + tab_name)

    def test_as_janelas(self):
        self.dialogs()

    def dialogs(self):
        dialogs = [
            ("Adicionar", "T.openNewChoice()"),
            ("Nova despesa", "T.openEntry(null, { tipo: 'despesa' })"),
            ("Novo recebimento", "T.openEntry(null, { tipo: 'receita' })"),
            ("Novo investimento", "T.openInvestment(null)"),
            ("Editar banco", "T.openBank('b-azul')"),
            ("Novo banco", "T.openBank(null)"),
            ("Pagar", "T.openPay('v:r1:2026-11')"),
            ("Ler benefícios", "T.openReadBenefits('conta:k-ana')"),
            ("Horizonte", "T.openHorizon()"),
            ("Período", "T.openPeriod()"),
            ("Ajustar saldo", "T.openSetting()"),
            ("Nova categoria", "T.openCategory(null, 'despesa')"),
            ("Ler com IA", "T.openIA('caixa')"),
            ("Nova oportunidade", "T.openGoal(null)"),
            ("Novo benefício", "T.openBenefit(null)"),
            ("Aplicar", "T.openInvest(T.S.d.investimentos[0].id)"),
            ("Transferir", "T.openTransfer(T.S.d.investimentos[0].id)"),
            ("Índice", "T.openIndex('cdi')"),
            ("Senha do PDF", "T.openNewPassword()"),
        ]
        for name, open_ in dialogs:
            self.open_(self.data())
            self.js(f"({open_}, true)")
            self.pg.wait_for_selector("#sheets .page-sheet", timeout=3000)
            self.check(name)


class TestSubOptions(Screen):
    """O que só vale com a chave de cima ligada fica num quadro recuado, logo abaixo dela: o De quanto em quanto tempo do Conferir sozinho, o Quem
    recebe e o Testar do Avisar no celular (Dicas, Faturas por e-mail, Oportunidades)."""
    def test_quadros_embaixo_das_chaves(self):
        aj = {"ia": True, "dicas": True, "dicas_auto": True, "dicas_aviso": True, "email": True, "email_aviso": True, "op_aviso": True}
        self.open_(base(ajustes=aj), ui={"tab": "mais", "maisTela": "config", "maisAba": "opcoes"})
        q = self.js("""[...document.querySelectorAll('#app .sub-box')].map(b => { const de = b.parentElement.previousElementSibling, r = b.getBoundingClientRect(), rc = de.getBoundingClientRect();
          return [b.closest('section').id, (de.querySelector('.sw') || {}).dataset?.k || '', Math.round(r.left - rc.left), parseFloat(getComputedStyle(b).borderTopWidth) > 0]; })""")
        self.assertEqual([x[:2] for x in q], [["op-dicas", "dicas_auto"], ["op-dicas", "dicas_aviso"], ["op-email", "email_aviso"], ["op-oport", "op_aviso"], ["op-acesso", ""]])
        self.assertTrue(all(x[2] >= 20 and x[3] for x in q), f"recuados e com a borda: {q}")
        self.assertEqual(self.account('#op-dicas .sub-box [data-a="dicas-freq"]'), 4)
        self.assertEqual(self.account('#op-dicas .sub-box [data-a="aviso-testar"]'), 1)
        self.assertEqual(self.account('#op-oport .sub-box [data-op-hora]'), 1)
        # O que cada seção faz, no começo dela
        self.assertEqual([self.text(f"#{i} .panel-intro")[:30].strip() for i in ("op-dicas", "op-email", "op-oport")],
                         ["A IA confere as assinaturas e", "A IA lê a fatura que chega por", "Avisa quando um investimento c"])
        # E o que depende de Usar IA (o estado, a IA, a fala para texto e o Verificar de novo)
        self.open_(base(ajustes=aj), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        # O Verificar de novo vem depois do quadro recuado, na largura do cartão (como nos outros apps)
        self.assertEqual(self.js("(b => b && [!!b.querySelector('.status'), !!b.querySelector('#ai-incoming'), !!b.querySelector('[data-a=ia-verificar]'), b.parentElement.previousElementSibling.querySelector('.sw').dataset.k])(document.querySelector('#ia .sub-box'))"),
                         [True, True, False, "ia"])
        self.assertTrue(self.js("(v => !!v && !!v.previousElementSibling && v.previousElementSibling.classList.contains('sub-op'))(document.querySelector('#ia [data-a=ia-verificar]'))"),
                        "logo depois do .sub-op")


if __name__ == "__main__":
    unittest.main()
