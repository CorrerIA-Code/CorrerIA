"""O Relatório em PDF, peça por peça: onde cai cada número, título, legenda e linha de item, e quando a folha acaba. A folha de mentira tem 572 de largura (500 dentro
das margens de 36), e cada letra tem 5; as posições são contadas à mão."""
import contextlib
import unittest

from support import OneServer

GREEN, DARK = (0.5, 1.0, 0.0), (0.1, 0.2, 0.3)


class Sheet:
    """Uma folha que só anota o que se escreve nela."""
    page_width = 572
    page_height = 842

    def __init__(self, *a, **k):
        self.pages, self.seen = [1], []

    def add_new_page(self):
        self.pages.append(1)
        self.seen.append(("folha",))

    def text(self, x, y, t, size=10, bold=False, color=None, align="esquerda", tag=None):
        self.seen.append(("texto", x, y, t, size, color, align))

    def rectangle(self, x, y, w, h, **k):
        self.seen.append(("quadro", x, y, w, h, k.get("background"), k.get("radius")))

    def row(self, x0, y0, x1, y1, color, thick):
        self.seen.append(("linha", x0, y0, x1, y1, color, thick))

    def board_icon(self, x, y, size, path, color, back):
        self.seen.append(("icone", x, y, size, color, back))

    def icon_name(self, x, y, size, path, color, thick):
        self.seen.append(("desenho", x, y, size))

    @contextlib.contextmanager
    def artifact(self, *a, **k):
        yield

    tag = artifact

    def begin(self, *a):
        pass

    end = begin

    def bytes(self):
        return b"%PDF"


def near(x):
    return round(x, 2) if isinstance(x, float) else tuple(near(i) for i in x) if isinstance(x, tuple) else x


class Report(OneServer):
    def setUp(self):
        C = self.C = self.S.charts
        self.sheet = None
        def document(*a, **k):
            self.sheet = Sheet()
            self.sheet.page_height = self.height
            return self.sheet
        self.height = 842
        self.swap(C.pdf, Document=document, width=lambda t, size, bold=False: 5 * len(t), cut=lambda t, wid, size, bold=False: f"{t}<{round(wid, 2):g}", break_text=lambda t, wid, size: t.split("|") if t else [])
        self.swap(C.pdf_parts, top_edge=lambda *a: 86, foot=lambda *a: None)
        self.swap(C, no_pdf=lambda doc, b, x, y, color, ink: doc.seen.append(("grafico", x, y)))
        self.red, self.good = C.pdf.rgb_color(C.PDF_COLOR["ruim"]), C.pdf.rgb_color(C.PDF_COLOR["bom"])

    def block(self, **k):
        return {"id": "gasto", "titulo": "Gasto", "ic": "seta", "sinal": "bom", "texto": "Uma frase", "vazio": "", "desenho": {"h": 100}, "legenda": [("ruim", "abc"), ("bom", "de")], "nota": "Nota", **k}

    def make(self, cards, blocks=(), resume=(), items=(), ink="#1A334D", height=842):
        self.height = height
        self.swap(self.C, blocks=lambda d, wid: [b for b in blocks if wid == 500])
        self.C.generate_pdf({"lista": list(items), "resumo": list(resume), "em": "2026-06-20"}, "#80FF00", bool(items), ink=ink, card_list=cards)
        return [near(s) for s in self.sheet.seen]

    def test_the_numbers_on_top(self):
        """Dois cartões dividem a largura com 8 entre eles; o ruim em vermelho, o bom em verde. O que vem depois começa 86 abaixo."""
        seen = self.make(("numeros", "numeros"), resume=[("Gasto", "R$\u00a050", "ruim", "seta", "em 3 meses"), ("Outro", "9", "bom", "cesta", "")])
        red, tint = near(self.red), lambda c: near(tuple(1 - 0.14 * (1 - x) for x in c))
        self.assertEqual(seen[:5], [("quadro", 36, 100, 246, 64, None, 8), ("icone", 45, 108, 17, red, tint(self.red)), ("texto", 67, 120, "Gasto<210", 8, self.C.PDF_TXT, "esquerda"), ("texto", 46, 143, "R$ 50<226", 14, red, "esquerda"),
                                    ("texto", 46, 155, "em 3 meses", 7.5, self.C.PDF_MUTED, "esquerda")])
        self.assertEqual(seen[5:9], [("quadro", 290, 100, 246, 64, None, 8), ("icone", 299, 108, 17, near(tuple(v / 255 for v in (26, 51, 77))), tint((128 / 255, 1, 0))), ("texto", 321, 120, "Outro<210", 8, self.C.PDF_TXT, "esquerda"), ("texto", 300, 143, "9<226", 14, near(self.good), "esquerda")])
        self.assertEqual(seen[9][:3], ("quadro", 36, 186))

    def test_at_most_five(self):
        seen = self.make(("numeros",), resume=[(str(i), "9", "neutro", "seta", "") for i in range(6)])
        self.assertEqual([(s[1], s[3]) for s in seen if s[0] == "quadro"], [(36, 93.6), (137.6, 93.6), (239.2, 93.6), (340.8, 93.6), (442.4, 93.6)])
        self.assertEqual({s[5] for s in seen if s[3:] and str(s[3]).startswith("9<")}, {self.C.PDF_TXT})

    def test_the_ink_when_it_is_not_said(self):
        """Sem a cor da letra, é a do app escurecida a 55%."""
        seen = self.make(("numeros",), resume=[("Gasto", "9", "neutro", "seta", "")], ink=None)
        self.assertEqual(seen[1][4], near((0.55 * 128 / 255, 0.55, 0.0)))

    def test_a_chart(self):
        """O título, a faixa, a frase, o gráfico, a legenda e a nota, um embaixo do outro; depois, um que ainda não tem o que mostrar."""
        lower = lambda s, by: (*s[:2], s[2] + by, s[3], s[4] + by) if s[0] == "linha" else (*s[:2], s[2] + by, *s[3:])
        C, empty = self.C, self.block(id="economia", titulo="Economia", sinal="ruim", texto="", vazio="Falta|uma compra", desenho={"h": 50})
        seen = [s[:4] + s[6:7] if s[0] == "texto" else s[:5] for s in self.make(("gasto", "economia", "gasto"), [self.block(), empty])]
        ink = near(tuple(v / 255 for v in (26, 51, 77)))
        self.assertEqual(seen, [("icone", 36, 100, 18, ink), ("texto", 61, 113, "Gasto", "esquerda"), ("texto", 536, 113, "Bom", "direita"), ("linha", 36, 119, 536, 119), ("texto", 36, 135, "Uma frase", "esquerda"), ("grafico", 36, 150),
                                ("quadro", 36, 254, 8, 8), ("texto", 48, 261, "abc", "esquerda"), ("quadro", 75, 254, 8, 8), ("texto", 87, 261, "de", "esquerda"), ("texto", 36, 274, "Nota", "esquerda"),
                                ("icone", 36, 285, 18, ink), ("texto", 61, 298, "Economia", "esquerda"), ("linha", 36, 304, 536, 304), ("texto", 36, 326, "Falta", "esquerda"), ("texto", 36, 339, "uma compra", "esquerda"), ("texto", 36, 357, "Nota", "esquerda"),
                                *(lower(s, 268) for s in seen[:11])], "o terceiro, igual ao primeiro, 268 abaixo")
        self.assertEqual(C.SIGNAL_TXT, {"ruim": "Atenção", "bom": "Bom"})

    def test_a_chart_that_says_nothing(self):
        """Nem boa nem má notícia: sem palavra à direita. E sem desenho, só o título e a nota."""
        seen = self.make(("gasto",), [self.block(sinal="neutro", desenho=None, legenda=[])])
        self.assertEqual([s[3] for s in seen if s[0] == "texto"], ["Gasto", "Uma frase", "Nota"])

    def turns(self, end, cards, **k):
        """Em que altura cada folha nova começou a ser preciso: quantas folhas saem quando o fim útil é `end` (62 acima do pé)."""
        self.make(cards, height=end + 62, **k)
        return len(self.sheet.pages)

    def test_when_the_sheet_ends(self):
        """O que termina justo no fim fica na folha; por um ponto, vai inteiro para a outra."""
        number = [("Gasto", "9", "neutro", "seta", "")]
        empty = self.block(texto="", vazio="Falta|uma compra")
        for end, cards, k in ((164, ("numeros",), {"resume": number}), (113 + 30 + 13 + 116 + 28, ("gasto",), {"blocks": [self.block()]}), (113 + 30 + 26 + 116 + 28, ("gasto",), {"blocks": [self.block(texto="Uma|frase")]}), (113 + 30 + 13 + 100 + 28, ("gasto",), {"blocks": [self.block(legenda=[])]}),
                              (113 + 30 + 3 + 26 + 28, ("gasto",), {"blocks": [empty]}), (113 + 30 + 13 + 3 + 28, ("gasto",), {"blocks": [self.block(desenho=None)]}), (173, ("itens",), {"items": [{"produto": "Café"}]})):
            self.assertEqual([self.turns(end, cards, **k), self.turns(end - 1, cards, **k)], [1, 2], (end, cards))

    def test_the_new_sheet(self):
        """A outra folha diz de que relatório é, e o resto começa logo abaixo."""
        seen = self.make(("numeros",), resume=[("Gasto", "9", "neutro", "seta", "")], height=160 + 62)
        self.assertEqual([s[:4] for s in seen[:3]], [("folha",), ("texto", 36, 42, "Relatório · EconomIA"), ("quadro", 36, 72, 500)])

    ITEMS = [{"produto": "Café", "loja": "Sol", "preco": 20.5}, {"produto": "Sal", "loja": "Lua", "preco": 3, "visto": "2026-06-18"}, {"produto": "Mel"}]

    def test_the_items(self):
        """O produto, a loja do mais barato (e o dia do preço antigo) e o preço, cada um na sua coluna."""
        seen = self.make(("itens", "numeros"), items=self.ITEMS, resume=[("Gasto", "9", "neutro", "seta", "")])
        self.assertEqual([s[:5] for s in seen[:3]], [("icone", 36, 100, 18, near(tuple(v / 255 for v in (26, 51, 77)))), ("texto", 61, 113, "Itens", 12.5), ("linha", 36, 119, 536, 119)])
        cells = [(s[1], s[2], s[3], s[6]) for s in seen if s[0] == "texto"][1:13]
        self.assertEqual(cells, [(40, 137, "ITEM", "esquerda"), (311, 137, "MAIS BARATO", "esquerda"), (532, 137, "PREÇO", "direita"), (40, 153, "Café<250", "esquerda"), (311, 153, "Sol<170", "esquerda"), (532, 153, "R$ 20,50", "direita"),
                                 (40, 169, "Sal<250", "esquerda"), (311, 169, "Lua<85 · visto em 18/06", "esquerda"), (532, 169, "R$ 3,00", "direita"), (40, 185, "Mel<250", "esquerda"), (311, 185, "—<170", "esquerda"), (532, 185, "sem preço", "direita")])
        self.assertEqual([s[2] for s in seen if s[0] == "quadro"], [220])

    def test_the_items_in_two_sheets(self):
        """A linha que cai justo no fim fica; a seguinte começa a outra folha."""
        for end, want in ((185, [153, 169, 185]), (184, [153, 169, 72])):
            seen = self.make(("itens",), items=self.ITEMS, height=end + 62)
            self.assertEqual([s[2] for s in seen if s[0] == "texto" and s[1] == 532][1:], want)

    def test_all_hidden(self):
        seen = self.make(())
        self.assertEqual([s[:3] for s in seen], [("texto", 36, 112)])

    def test_the_icon(self):
        """O recibo numa caixa de 32, no dobro do tamanho: a barra em cima, as quatro linhas e o %."""
        doc = Sheet()
        self.C._app_icon(doc, 100, 200, 64, GREEN)
        ink = self.C.PDF_TXT
        self.assertEqual(doc.seen, [("desenho", 100, 200, 48), ("quadro", 106, 205, 52, 8, ink, 4), ("linha", 118, 221, 132, 221, ink, 3.2), ("linha", 118, 227, 128, 227, ink, 3.2), ("linha", 141, 221, 146, 221, ink, 3.2), ("linha", 139, 227, 146, 227, ink, 3.2),
                                    ("texto", 132, 249.2, "%", 21, ink, "centro")])


if __name__ == "__main__":
    unittest.main()
