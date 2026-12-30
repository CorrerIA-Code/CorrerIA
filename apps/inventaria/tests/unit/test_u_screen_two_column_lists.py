"""O Dura até, o − e o + lado a lado; as listas em duas colunas a partir de 1200 px; o lápis no fim de cada linha."""
import os
import re
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")


def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read()


class Screen1172(unittest.TestCase):
    def setUp(self):
        self.js = helpers.screen_source()
        self.css = read("style.css")
        ini = self.js.index("function itemRow")
        self.row = self.js[ini:self.js.index("\n}\n", ini)]  # até o fim da função

    def test_texto_menos_e_mais_lado_a_lado(self):
        # A data (o iv_btn) vai para a linha do nome; o − e o + continuam lado a lado, nos botões de baixo
        self.assertIn('bt("dur-menos", "minus", "Um dia a menos", " only-ic"), bt("dur-mais", "plus", "Um dia a mais", " only-ic")', self.row)
        self.assertIn('${ivBtn}<div class="iacts durs">${steps}${bt("linha-comprei"', self.row)
        self.assertIn(".iacts.durs:not(.large) .iv { justify-items: end; text-align: right; }", self.css)

    def test_lapis_no_fim_de_cada_linha(self):
        self.assertIn("editar: edit = actions", self.row)
        self.assertIn('bt("item-edit", "edit", `Editar ${it.name}`, " ai-edit only-ic")', self.row)
        for end in ("${subst}${purchase}${pencil}</div>", '" ai-dmenu only-ic")}${pencil}</div>', "${acts}${pencil}</div>"):
            self.assertIn(end, self.row)
        # no Buscar (sem os botões da venda), só o lápis; No Consumíveis acabando do Agora, a linha dos Consumíveis inteira
        self.assertIn('<div class="iacts">${pencil}</div></li>', self.row)
        self.assertIn('return actionCard("cons", its.length, html`<ul class="ilist">${its.map((it) => itemRow(it, { mode: "cons", acoes: true }))}</ul>`', self.js)
        self.assertIn("itemRow(it, { toks, acoes: items, editar: true })", self.js)
        # a seleção continua sem botões
        self.assertNotIn("editar", self.js[self.js.index("pick: brand.has(it)") - 80:self.js.index("pick: brand.has(it)") + 80])
        self.assertIn('case "item-edit": if (item) openEditor({ item }); break;', self.js)

    def test_duas_colunas_a_partir_de_1200px(self):
        # As Vendas, com quatro botões em toda linha, ficam em uma coluna 1.223.0: o cartão Consumíveis acabando do Agora também; E o Garantias
        # vencendo; E o Pilhas fracas; a lista dos aparelhos do Home Assistant (device-l) tem as colunas dela
        sel = ":where(.zone:not(.folded), #results, .mscreen.bens, #home-cons, #home-pilhas, #home-garantias) > .ilist:not(.rooms, .device-l, .vendas *)"
        block = self.css[self.css.rindex("@media", 0, self.css.index(sel)):]
        self.assertTrue(block.startswith("@media (min-width: 1200px) {"))
        self.assertIn(sel + " {\n    display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); column-gap: 0;", block.replace("\r\n", "\n"))
        # a linha em pé entre as colunas e o vão de cada lado
        self.assertIn(sel + " > li:nth-child(odd) { padding-left: 0; padding-right: 14px; box-shadow: inset -1px 0 0 var(--line); }", block)
        self.assertIn(sel + " > li:nth-child(even) { padding-left: 14px; padding-right: 0; }", block)
        self.assertIn(sel + " > li:only-child { grid-column: 1 / -1; padding-right: 0; box-shadow: none; }", block)  # Sozinho, a largura toda
        # a última linha do cartão sem a linha de baixo; fora do cartão, o último sozinho com a linha até o fim
        self.assertIn(".zone > .ilist:not(.rooms, .device-l, .vendas *) > li:nth-last-child(2):nth-child(odd) { border-bottom: 0; }", block)
        self.assertIn(":is(#home-cons, #home-pilhas, #home-garantias) > .ilist > li:nth-last-child(2):nth-child(odd), #home-garantias > .ilist > li:last-child { border-bottom: 0; }", block)
        self.assertRegex(block, re.escape("li:nth-child(odd):last-child:not(:first-child)::after {") + r"\s*content: \"\"; position: absolute; left: 100%;")
        # um grupo fechado continua fechado (o:where não passa por cima do display: none)
        self.assertIn(".fold-z.folded > .ilist { display: none; }", self.css)
        self.assertNotIn(":is(.zone", block)
        # a linha estreita: o ⋯ da venda e o consumível em duas linhas
        self.assertIn("container: linha / inline-size;", block)
        # Os botões da venda só com o ícone cabem até 420px (antes, o ⋯ já com 700px)
        for q in (420, 540):
            self.assertIn(f"@container linha (max-width: {q}px) {{", block)
        self.assertNotIn("@container linha (max-width: 700px)", block)
        self.assertIn("li.ai-li:has(> .iacts.durs) > .irow { flex: 1 0 100%;", block)
        # os Cômodos (a lista que se arrasta) ficam numa coluna
        self.assertIn(".ilist:not(.rooms,", sel)

    def test_resumo_em_cartoes_com_icones(self):
        self.assertIn('const kpiCard = (iconName, name, value, sub = "", cls = "", runs = "") =>', self.js)
        self.assertIn('<span class="kpi-ic" aria-hidden="true">${ic(iconName)}</span><span class="kpi-t">${name}</span><b>${value}</b>', self.js)
        # o alto do Relatório e o Resumo dos Gráficos com os cartões
        self.assertIn('<div class="kpis rtotal" style="${kpiN(', self.js)  # Com as letras do número mais comprido
        for icon_name, name in (("wallet", 'nb ? "Na casa" : "Patrimônio"'), ("package", '"Itens"'), ("rooms", '"Cômodos"'), ("car", '"Bens"'), ("drop", '"Consumíveis"')):
            self.assertIn(f'kpiCard("{icon_name}", {name},', self.js)
        for icon_name in ("tag", "image"):
            self.assertIn(f'kpiCard("{icon_name}", ', self.js)
        self.assertNotIn("const stat = (label, value", self.js)
        # cada número num cartão (a borda, o fundo e os cantos), o ícone num quadrado na cor do app
        self.assertRegex(self.css, r"\.kpi \{[^}]*padding: 12px 14px; border-radius: 14px; background: var\(--surface-2\); border: 1px solid var\(--line\);")
        self.assertIn(".kpi-ic { width: 30px; height: 30px; border-radius: 9px;", self.css)
        # A última linha também vai até a borda
        self.assertIn("@media (min-width: 700px) { .report .rtotal { display: flex; flex-wrap: wrap; } .report .rtotal > .kpi { flex: 1 1 150px; } }", self.css)

class Ring1172(unittest.TestCase):
    """o «Com foto» dos Gráficos com o anel, no lugar do «12 de 30»."""

    def test_com_foto_com_o_anel(self):
        js, css = helpers.screen_source(), read("style.css")
        self.assertIn('kpiCard("image", "Com foto", pctTxt(c.photos, c.items.length), "", "", ring(c.photos, c.items.length))', js)
        self.assertNotIn("${int(c.photos)} de ${int(c.items.length)}", js)
        self.assertIn('role="img" aria-label="${int(done)} de ${int(total)}"', js)
        self.assertIn("<b>${labelText}</b></span>", js)
        for rule_def in (".progress-ring { position: relative; width: 44px; height: 44px;", ".progress-ring.ok .a-fg { stroke: var(--ok); }",
                      ".kpi.with-ring > .progress-ring { grid-column: 3; grid-row: 2;", ".kpi.with-ring .kpi-t { grid-column: 2 / -1; }"):
            self.assertIn(rule_def, css)


if __name__ == "__main__":
    unittest.main()


class WideDialogs1172(unittest.TestCase):

    def setUp(self):
        self.js = helpers.screen_source()
        self.css = read("style.css").replace("\r\n", "\n")

    def test_a_janela_com_campos_fica_larga(self):
        f = self.js[self.js.index("function wideDialog(dlg)"):self.js.index("function openDialog(")]
        self.assertIn('dlg.classList.contains("modal")', f)
        self.assertIn("(chat|rv-board|leave|short)", f, "a Conversa, o quadro do ResolvIA, a pergunta de sair e as escolhas curtas (o Juntar) ficam como estão")
        self.assertIn('dlg.querySelectorAll(".field").length >= 2', f, "uma escolha curta, de um campo só, também")
        opens = self.js[self.js.index("function openDialog("):self.js.index("function openDialog(") + 1500]
        self.assertLess(opens.index("foldFields(dlg);"), opens.index('dlg.classList.toggle("is-wide", /\\bis-wide\\b/.test(cls) || wideDialog(dlg));'))

    def test_so_no_computador_ate_1280(self):
        i = self.css.index("dialog.modal.is-wide {")
        self.assertEqual(self.css.rindex("@media", 0, i), self.css.rindex("@media (min-width: 1000px) {", 0, i))
        self.assertIn("dialog.modal.is-wide { width: min(1280px, calc(100vw - var(--side-w) - 48px)); }", self.css)
        self.assertIn("dialog.modal { width: min(660px, calc(100vw - 32px));", self.css, "no celular e fora do .is-wide, como era")
