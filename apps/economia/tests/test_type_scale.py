"""Na página, as letras na escala; o número grande (o valor da etiqueta, o do cupom, o melhor preço, o total da rota, a média, os dias da reposição)
com o tabular-nums. As maiúsculas que ficam são marcas: o «OLÁ, NOME» do alto, o Cupom de economia, o Sobre e a marca do relatório. E o vão entre
o que fica dentro do cartão: 18 px (o .panel)."""
import importlib.util
import os
import re
import unittest

from support import read_screen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location("style", os.path.join(ROOT, "..", "..", "tools", "style.py"))
style = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(style)
T = read_screen()


def _rule(sel):
    """As declarações de todas as regras só desse seletor, juntas (a de depois vale)."""
    out = {}
    for m in re.finditer(r"(?m)^[ \t]*" + re.escape(sel) + r"\{([^}]*)\}", T):
        out.update(dict(x.split(":", 1) for x in m.group(1).split(";") if ":" in x))
    return out or None


class Scale(unittest.TestCase):
    def test_letras_na_escala(self):
        # O 17 é o nome da linha do Mais, e o 22, o título da janela
        outside = sorted({o for t, o, _, where in style.cases(T) if t == "letra" and style.de_proposito(t, o, where) is None} - {"17px", "22px"})
        self.assertEqual(outside, [])

    def test_numero_de_destaque_com_tabular_nums(self):
        # O número do alto dos Gráficos e do Relatório é o do quadro das Ofertas (o .fact .v)
        self.assertIn('class="fact g-num', T)
        for sel in (".receipt-v", ".notice-average b", ".restock-days-val b", ".i-best .via", ".route-total .via", ".fact .v", ".receipt-items .v"):
            self.assertEqual((_rule(sel) or {}).get("font-variant-numeric"), "tabular-nums", sel)

    def test_papeis(self):
        self.assertEqual(_rule(".window-header h2")["font-size"], "22px", "o título da janela")
        self.assertEqual(_rule(".chat-header h2")["font-size"], "22px", "o da Conversa também")
        self.assertEqual(_rule(".menu-row b")["font-size"], "17px", "a linha do Mais")
        self.assertEqual(_rule(".sb-name")["font-size"], "34px", "o nome no Sobre")

    def test_so_as_marcas_em_maiusculas(self):
        owners = []
        for t, _, pos, _ in style.cases(T):
            if t == "maiúsculas":
                a = T.rfind("\n", 0, pos) + 1
                owners.append(T[a:T.find("{", a)].strip())
        self.assertEqual(owners, [".eyebrow", ".receipt-top", ".receipt-k", ".sb-what", ".report-brand small"])

    def test_18_px_entre_o_que_fica_no_cartao(self):
        self.assertEqual(_rule(".panel")["gap"], "18px")


if __name__ == "__main__":
    unittest.main()
