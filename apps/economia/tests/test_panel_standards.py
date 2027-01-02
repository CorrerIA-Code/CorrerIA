"""Dois padrões da família conferidos no código da página (page/painel.html), sem navegador; o que só se vê desenhado fica nos visuais
(tests/e2e/ec_group_by.py e ec_desktop.py).

No computador, o Mais não repete as telas da barra lateral. Aqui a barra tem o Agora, o Roteiro, as Ofertas e o Mais, e o Mais tem Lojas, Reposição,
Combustíveis, Configurações e Sobre: nada se repete, e o Mais fica igual no celular e no computador. Uma tela do Mais que for para a barra precisa
sair do Mais no computador (este teste avisa).

O Filtros e o Agrupar por (aqui só há o Agrupar por, no Agora) num cartão só, o .upper-list, com o fundo, a borda, os cantos e o respiro de dentro
dos cartões do app (o .panel)."""
import re
import unittest

from support import read_screen



def _rule(text, selector, after=0):
    """As declarações da primeira regra com exatamente este seletor (a partir de `depois`), num dicionário."""
    m = re.compile(r"(?<![\w.#-])" + re.escape(selector) + r"\{([^{}]*)\}").search(text, after)
    if not m:
        return None
    return {k.strip(): v.strip() for k, _, v in (d.partition(":") for d in m.group(1).split(";")) if k.strip()}


def _function(text, name):
    """O corpo de uma função do nível de cima do script (até a próxima declaração do mesmo nível)."""
    m = re.search(r"^function " + re.escape(name) + r"\(.*?(?=^(?:function |var |\$\(|//|/\*))", text, re.M | re.S)
    return m.group(0) if m else ""


def _px(v):
    return [int(x) for x in re.findall(r"(\d+)px", v)]


class MoreOnComputer(unittest.TestCase):
    def test_o_mais_nao_repete_as_telas_da_barra_lateral(self):
        t = read_screen()
        menu = re.search(r'<nav id="more-menu".*?</nav>', t, re.S).group(0)
        rows = re.findall(r'class="menu-row"[^>]*data-mais="([a-z]+)"[^>]*>.*?<b>([^<]+)</b>', menu)
        keys, names = [k for k, _ in rows], [n for _, n in rows]
        self.assertEqual(keys, ["lojas", "reposicao", "combustivel", "graficos", "relatorio", "config", "sobre"], "as linhas do Mais")
        self.assertEqual(names[-2:], ["Configurações", "Sobre"], "Configurações e Sobre por último")
        side = _function(t, "renderSide")
        self.assertIn("side-link", side, "achou a barra lateral")
        screen_list = re.findall(r"link\('([a-z]+)'", side)
        # A Reposição na barra, antes do Mais: os Gráficos e o Relatório também
        self.assertEqual(screen_list, ["lista", "roteiro", "ofertas", "reposicao", "graficos", "relatorio", "mais"], "as telas da barra lateral")
        title_list = dict(re.findall(r"(\w+):'([^']+)'", re.search(r"var TITLES = \{([^}]*)\}", t).group(1)))
        in_bar = {title_list[k] for k in screen_list if k in title_list} | {"Buscar ofertas"}
        msg = ("no computador, uma tela do Mais que está na barra lateral sai do Mais (PADROES.md, Navegação › Mais): "
               "esconda a linha dela a partir de 1000 px")
        of_more = [k for k in screen_list if k in keys]
        self.assertEqual(of_more, ["reposicao", "graficos", "relatorio"], "da barra, as telas do Mais: Reposição, Gráficos e Relatório")
        hides = re.search(r"@media \(min-width:1000px\)\{(#more-menu li:has\(> #menu-[a-z]+\)(?:,#more-menu li:has\(> #menu-[a-z]+\))*)\{display:none\}\}", t)
        self.assertTrue(hides, msg)
        self.assertEqual(re.findall(r"#menu-([a-z]+)", hides.group(1)), ["restock", "charts", "report"], msg)
        self.assertFalse(set(names) & in_bar, msg)
        click_tap = re.search(r"\$\('sidebar'\)\.addEventListener\('click'.*?\n\}\);", t, re.S).group(0)
        self.assertIn("if (MORE_SIDE.indexOf(b.dataset.lado) >= 0){ openMore(b.dataset.lado); return; }", click_tap, msg + " (a barra lateral abre as telas do Mais que estão nela)")
        self.assertEqual(re.findall(r"'([a-z]+)'", re.search(r"var MORE_SIDE = \[([^\]]*)\]", t).group(1)), of_more)


class ListTop(unittest.TestCase):
    def test_o_agrupar_por_num_cartao_com_a_cara_dos_cartoes(self):
        t = read_screen()
        self.assertIn('<div class="upper-list" id="list-upper" hidden><div class="grouping" id="list-grouping" hidden></div><div class="grouping" id="vis-list" hidden></div></div>', t,
                      "o Agrupar por e o Ver como do Agora dentro do cartão do alto da lista")
        # O Ordenar por das Ofertas, embaixo do Filtros, já está num cartão, o das Ofertas (o .of-upper)
        self.assertRegex(t, r'<div class="of-upper" id="of-upper"><div class="grouping of-filters" id="of-filters">[^\n]*\n[^\n]*\n *<div class="grouping" id="of-order" hidden></div></div>')
        self.assertEqual(t.count('class="grouping"'), sum(t.count(f'<div class="{c}"') for c in ("upper-list", "panel upper-list", "of-upper")) + 1,
                         "todo Agrupar por / Ver como num cartão")
        # O Agrupar por da Reposição: o da Reposição sem o .panel, como o do ResolvIA
        self.assertIn('<div class="upper-list" id="restock-upper"><div class="grouping" id="restock-grouping"></div></div>', t)
        dashboard, card = _rule(t, ".panel"), _rule(t, ".upper-list")
        for k in ("background", "border", "border-radius"):
            self.assertEqual(card.get(k), dashboard.get(k), f"o {k} dos cartões do app")
        # o respiro de dentro: o do .panel, contado até o ícone de 18 px da linha de 40 px (11 px acima e 2 px ao lado)
        row = _rule(t, ".grouping-l")
        self.assertEqual((row["min-height"], row["padding"]), ("40px", "0 2px"))
        v, h = _px(card["padding"])
        (resp,) = _px(dashboard["padding"])
        self.assertEqual((v + 11, h + 2), (resp, resp), "o respiro do .panel no computador")
        # No celular, o .panel tem os 18 px do computador (saiu o .panel{padding:15px} do @media (max-width:640px)); o .upper-list fica com os 4 px
        # de cima e de baixo (50 px fechado, o pedido da 1.108.0) e os lados do .panel
        self.assertNotIn("  .panel{padding:15px}", t)
        v, h = _px(_rule(t, ".upper-list", t.index("@media (max-width:640px){.upper-list"))["padding"])
        self.assertEqual((v, h + 2), (4, resp), "o respiro do .panel nos lados, no celular")
        self.assertEqual(_rule(t, ".upper-list > :last-child:not(.is-closed)"), {"padding-bottom": "11px"},
                         "aberto, as escolhas ficam dentro, com o mesmo respiro embaixo")
        self.assertNotIn("gap", card, "sem vão entre o Filtros e o Agrupar por")

    def test_o_cartao_some_com_o_agrupar_por(self):
        t = read_screen()
        body = _function(t, "renderGroupBy")
        self.assertIn("$('list-upper').hidden = !ok", body, "sem o Agrupar por (selecionando, lista vazia), sem o cartão")
        item_list = _function(t, "drawList")
        self.assertLess(item_list.index("renderGroupBy(items)"), item_list.index("if (!items.length && alreadyBought.length)"),
                        "com a lista vazia também (antes ficava o da última vez)")


class TestSummaryWithIcons196(unittest.TestCase):
    """O Melhor cupom agora e o Destaque para você com o ícone num quadrado de 30 px e o nome em cima, o número embaixo."""

    def test_cada_quadro_do_resumo_com_o_icone(self):
        t = read_screen()
        summary = re.search(r'<section class="panel of-summary" id="resumo"[^>]*>.*?<div class="summary">(.*?)\n      </div>', t, re.S).group(1)
        boards = re.findall(r'<(?:div|button)[^>]*class="fact[^"]*"[^>]*>(<span class="fact-ic" aria-hidden="true"><svg viewBox="0 0 24 24">.*?</svg></span>)?<span class="k">([^<]+)', summary)
        self.assertEqual([(bool(ic), name) for ic, name in boards], [(True, "Melhor cupom agora"), (True, "Destaque para você")])
        fact = _rule(t, ".fact", t.index("\n.fact{"))
        self.assertEqual((fact["display"], fact["grid-template-columns"]), ("grid", "30px minmax(0,1fr)"), "o ícone e o nome lado a lado")
        self.assertEqual(_rule(t, ".fact .v,.fact .s")["grid-column"], "1/-1", "o número e a linha de baixo na largura toda")
        ic = _rule(t, ".fact-ic")
        self.assertEqual((ic["width"], ic["height"], ic["background"]), ("30px", "30px", "var(--accent-soft)"))
        self.assertEqual(_rule(t, ".fact .k")["font-size"], "14px", "o nome como nos outros apps")


class TestWideDialogs196(unittest.TestCase):
    """O Novo item, a reposição e o Desconto fixo até 1280 px no computador; os Backups e as Versões com os 560 px."""

    def test_so_as_de_adicionar_e_editar_ficam_largas(self):
        t = read_screen()
        opens = _function(t, "openDialog")
        self.assertIn("function openDialog(tit, icOf, content, onClick, broad){", opens)
        self.assertIn("document.querySelector('#window .window').classList.toggle('is-wide', !!broad);", opens)
        self.assertIn("openDialog('Novo item', 'h-lista', $('addArea'), null, true);", t)
        self.assertIn("openDialog(name ? 'Volta a cada' : r ? 'Editar reposição' : 'Nova reposição', 'menu-restock', RESTOCK_FORM, null, true);", t)
        desc = t[t.index("openDialog('Desconto fixo'"):]
        self.assertIn("}, true);", desc[:desc.index("DLG.foto = photoJn();")])
        for tit in ("Backups", "Versões anteriores"):
            for m in re.finditer(r"openDialog\('" + tit + r"'[^\n]*", t):
                self.assertNotIn(", true)", m.group(0), tit + " fica estreita")

    def test_a_regra_so_no_computador(self):
        t = read_screen()
        i = t.index(".window.is-wide{")
        self.assertEqual(t.rindex("@media", 0, i), t.rindex("@media (min-width:1000px){", 0, i))
        self.assertEqual(_rule(t, ".window.is-wide")["width"], "min(1280px,calc(100vw - var(--side-w) - 48px))")


# a paleta da família: a cor cheia (os fundos) e a da letra (o que se lê no claro), as mesmas nos 8 apps
FAMILY = {"vermelho": ("#FF5A4F", "#C42A1F"), "coral": ("#FF8A65", "#B23909"), "laranja": ("#FFA23E", "#A34A07"), "ouro": ("#F2C14E", "#8A6100"),
           "verde": ("#8BD45F", "#3F7A17"), "menta": ("#4ED3A6", "#0E7A57"), "turquesa": ("#3CCBDA", "#0B7285"), "azul": ("#62B5FF", "#0B67A8"),
           "indigo": ("#8F9BFF", "#3D4BC2"), "lilas": ("#B99BFF", "#6D3FD6"), "rosa": ("#FF77A9", "#BE185D"), "grafite": ("#B5B9C2", "#4E5560")}


def _contrast(a, b):
    def light_power(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    a, b = sorted((light_power(a), light_power(b)), reverse=True)
    return (a + 0.05) / (b + 0.05)


class TestAppColor1144(unittest.TestCase):
    """A cor do app são duas: a cheia, nos fundos, e a da letra, nos textos, nos ícones e nos contornos. No tema claro, os fundos do EconomIA eram o
    tom escuro com a letra branca, outra cor ao lado dos outros."""

    def setUp(self):
        self.t = read_screen()
        self.css = self.t[self.t.index("<style"):self.t.rindex("</style>")]

    def test_as_12_cores_sao_as_dos_outros_apps(self):
        for name, (full_screen, letter) in FAMILY.items():
            with self.subTest(cor=name):
                r = _rule(self.t, f':root[data-color="{name}"]')
                self.assertEqual((r["--accent"], r["--accent-ink"]), (full_screen, letter))
                self.assertGreaterEqual(_contrast(r["--on-accent"], full_screen), 4.5, "a letra em cima do fundo cheio")
                for background in ("#FFFFFF", "#FAFAFA"):
                    self.assertGreaterEqual(_contrast(letter, background), 4.5, "a letra no claro")
                for background in ("#1C1C1C", "#111111"):
                    self.assertGreaterEqual(_contrast(full_screen, background), 4.5, "a letra no escuro")
        self.assertEqual(len(re.findall(r'^:root\[data-color="\w+"\]\{--accent:', self.t, re.M)), 12)

    def test_a_da_letra_troca_com_o_tema(self):
        self.assertEqual(self.t.count("--accent-text:var(--accent-ink);"), 1, "no claro, a da tabela")
        self.assertEqual(self.t.count("--accent-text:var(--accent); --accent-soft:var(--soft-dark);"), 2, "no escuro (o do sistema e o escolhido), a cheia")

    def test_cada_papel_com_a_sua(self):
        self.assertEqual(re.findall(r"[^{}]*\{[^{}]*(?<![-\w])(?:color|stroke|fill):var\(--accent\)[^{}]*\}", self.css), [], "o texto e o traço na cor da letra")
        full = [s.strip().split("\n")[-1] for s, d in re.findall(r"([^{}]*)\{([^{}]*)\}", self.css) if re.search(r"background(?:-color)?:var\(--accent-text\)", d)]
        self.assertEqual(full, [".g-leg i.c-traco"], "o fundo na cheia (a legenda da linha fina do gráfico é da cor da linha)")


if __name__ == "__main__":
    unittest.main()
