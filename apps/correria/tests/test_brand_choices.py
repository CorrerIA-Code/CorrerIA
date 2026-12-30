"""Dois padrões da família, lidos no código da tela e no styles.css:

- «Escolhas em botões»:
  o Tema e o Quem recebe são botões com a borda, a marcada cheia na cor do app; as pessoas, duas por linha.
- «O alto das telas»: o ícone e o
  nome do app, no alto e na barra lateral, são o botão que leva ao início (a Conversa ou, sem a IA, os Gráficos).

Nenhum CSS esconde o ícone de um botão; se ele não cabe, quem mede e decide é o no-clipping.js."""
import os
import re
import unittest

from tests.base import screen_source

WWW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "www")


def read(name):
    with open(os.path.join(WWW, name), encoding="utf-8") as f:
        return f.read()


CSS = read("styles.css")
APP = screen_source()


def rule_def(sel):
    m = re.search(r"^" + re.escape(sel) + r"\s*\{([^}]*)\}", CSS, re.M)
    assert m, sel
    return m.group(1)


class Choices(unittest.TestCase):
    def test_o_tema_sem_fundo_cinza(self):
        r = rule_def(".theme-list")
        self.assertNotIn("background", r)
        self.assertNotIn("padding", r)
        self.assertIn("border: 1px solid var(--line-2)", rule_def(".theme-list button"))
        on = rule_def(".theme-list button.on")
        self.assertIn("background: var(--accent)", on)
        self.assertIn("color: var(--on-accent)", on)
        self.assertNotIn("box-shadow", on)
        self.assertNotIn(':root[data-theme="dark"] .theme-list button.on', CSS)

    def test_as_pessoas_duas_por_linha_e_a_marcada_cheia(self):
        self.assertIn("repeat(2, minmax(0, 1fr))", rule_def(".who"))
        on = rule_def(".who-p.on")
        self.assertIn("background: var(--accent)", on)
        self.assertIn("color: var(--on-accent)", on)


def hidden_icons(css):
    """Os seletores com display: none que terminam num ícone (o svg do ic: a classe ic ou ic-s)."""
    outside = r"(?![^()]*\))"  # a vírgula e o espaço de dentro de um:is(…) não separam
    findings = []
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S)):
        if re.search(r"(^|;)\s*display:\s*none", body):
            for s in re.split("," + outside, selectors):
                if re.search(r"(^svg|\.ic(-s)?)(?![\w-])", re.split(r"[\s>+~]+" + outside, s.strip())[-1]):
                    findings.append(s.strip())
    return findings


class IconTests(unittest.TestCase):
    def test_nenhum_css_esconde_o_icone_de_um_botao(self):
        """O Tema até 380 px e o Agrupar por do Uso da IA até 559 px ficavam sem ícone mesmo com lugar."""
        self.assertEqual(hidden_icons(CSS), [])
        self.assertEqual(hidden_icons(" ".join(re.findall(r"<style[^>]*>(.*?)</style>", read("index.html"), re.S))), [])
        self.assertIn(".theme-list > button", re.search(r"semCorte\.observar\(document, \{ botoes: '([^']+)'", APP).group(1), "o Tema também é medido")

    def test_a_procura_acha_os_dois_que_havia(self):
        self.assertEqual(hidden_icons("@media (max-width: 380px) { .theme-list button .ic { display: none; } }"), [".theme-list button .ic"])
        self.assertEqual(hidden_icons(".a{color:red}.usage-by .chip > .ic-s { flex: none; display: none } .b { }"), [".usage-by .chip > .ic-s"])
        self.assertEqual(hidden_icons(".a, .b > svg:first-child, .c :is(.ic, .ic-s) { display:none!important; }"), [".b > svg:first-child", ".c :is(.ic, .ic-s)"])
        self.assertEqual(hidden_icons("/* .ic { display: none; } */ .icone, .ic + span, .x[hidden] { display: none; } .ic { display: block; }"), [])


class Brand(unittest.TestCase):
    def test_o_alto_e_a_barra_lateral_levam_ao_inicio(self):
        attrs = 'data-a="lado-ir" data-v="" tabindex="-1" aria-label="CorrerIA: ir para o início" title="Início">'
        # O alto do app num lugar só, o eyebrow_app, nos Gráficos de início (sem a IA), na Conversa e em toda tela (screen_top)
        self.assertEqual(APP.count('<button type="button" class="brand go-start" ' + attrs + '${APP_ICON}Correr<span>IA</span></button>'), 1)
        self.assertEqual(APP.count("${eyebrowApp()}"), 3, "os Gráficos de início, a Conversa e o topoTela")
        self.assertIn('<button type="button" class="side-brand go-start" ' + attrs + '<span class="side-bolt"', APP)
        self.assertNotIn('<span class="brand">', APP)
        self.assertNotIn('<div class="side-brand">', APP)
        self.assertNotIn('brand marca', APP, "a .brand-mark é a do Sobre (flex em coluna): o nome quebrava em duas linhas")
        self.assertIn("} else if (a === 'lado-ir') {", APP)

    def test_o_botao_nao_muda_o_desenho(self):
        self.assertNotIn("font", rule_def("button.go-start"))
        self.assertIn("width: 100%", rule_def("button.side-brand.go-start"))


if __name__ == "__main__":
    unittest.main()
