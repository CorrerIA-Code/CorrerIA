"""Os PDFs do Relatório e do O ano da casa, pelo que se desenha em cada folha: nada sai da margem, nenhum texto fica em cima de outro, de uma barra ou de um ícone, cada barra tem o tamanho do número dela, e um título nunca
fica sozinho no pé. As medidas saem do papel (A4, margem de 42, o rodapé de 64), e não do que o programa escreveu."""
import contextlib
import unittest
import unittest.mock as mock
from datetime import datetime

from reports import report_correria as R
from services import year_correria as Y
from shared import pdf

NOW = datetime(2026, 12, 25, 10, 0)
WIDTH, HEIGHT, LEFT, FOOT = 595.28, 841.89, 42.0, 64
RIGHT = WIDTH - LEFT
COLOR = "#FF5A4F"
RGB, DARK, LIGHT = (1, 90 / 255, 79 / 255), (0.62, 0.62 * 90 / 255, 0.62 * 79 / 255), (1, 1 - 0.14 * 165 / 255, 1 - 0.14 * 176 / 255)
RED, GREEN = pdf.rgb_color("#C62828"), pdf.rgb_color("#1a7f37")


class Drawing:
    """O Documento, guardando em cada folha o que se desenha e onde: {kind, left, right, top, bottom, …}."""
    last = None

    def __init__(self, **k):
        Drawing.last, self.page_width, self.page_height, self.pages = self, WIDTH, HEIGHT, [[]]

    def _put(self, kind, left, top, right, bottom, **k):
        self.pages[-1].append({"kind": kind, "left": left, "top": top, "right": right, "bottom": bottom, **k})

    def text(self, x, y, s, size=10, bold=False, color=(0, 0, 0), align="esquerda", space=0, tag=None):
        wide = pdf.width(str(s), size, bold)
        left = x - (wide if align == "direita" else wide / 2 if align == "centro" else 0)
        self._put("text", left, y - size * 0.75, left + wide, y + size * 0.2, text=str(s), color=color, size=size, tag=tag, base=y)

    def rectangle(self, x, y, w, h, border=None, background=None, esp=0.6, radius=0):
        self._put("card" if border else "bar", x, y, x + w, y + h, color=background, radius=radius)

    def board_icon(self, x, y, side, svg, color, background):
        self._put("icon", x, y, x + side, y + side, color=color, background=background)

    def icon_name(self, x, y, size, svg, color=(0, 0, 0), esp=2.0):
        self._put("ring" if size == 30 else "icon", x, y, x + size, y + size, color=color, svg=svg)

    def row(self, x1, y1, x2, y2, color=(0, 0, 0), esp=0.5):
        self._put("line", x1, min(y1, y2), x2, max(y1, y2))

    def add_new_page(self):
        self.pages.append([])

    def begin(self, *a, **k):
        pass

    end = begin

    def tag(self, *a):
        return contextlib.nullcontext()

    artifact = tag

    def bytes(self):
        return b""

    def found(self, kind, page=None):
        return [x for p in (self.pages if page is None else [self.pages[page]]) for x in p if x["kind"] == kind]

    def says(self, text):
        return next(x for x in self.found("text") if x["text"] == text)


def touch(a, b, slack=0.3):
    return a["left"] < b["right"] - slack and b["left"] < a["right"] - slack and a["top"] < b["bottom"] - slack and b["top"] < a["bottom"] - slack


class Base(unittest.TestCase):
    def near(self, a, b, far=0.01, msg=None):
        self.assertLessEqual(max(abs(x - y) for x, y in zip(a, b)) if isinstance(a, tuple) else abs(a - b), far, msg or (a, b))

    def check(self, doc, gap=32):
        """O que vale em qualquer folha."""
        for n, page in enumerate(doc.pages):
            texts, solid = [x for x in page if x["kind"] == "text"], [x for x in page if x["kind"] in ("bar", "icon", "ring")]
            for x in page:
                self.assertTrue(LEFT - 0.01 <= x["left"] and x["right"] <= RIGHT + 0.6 and LEFT <= x["top"] + 0.01 and x["bottom"] <= HEIGHT - FOOT + 0.6, ("fora da folha", n, x))
            self.assertEqual([x for x in page if x["kind"] == "line" and x["bottom"] - x["top"] > 0.01], [], "linha torta")
            for i, a in enumerate(texts):
                for b in texts[i + 1:]:
                    self.assertFalse(touch(a, b), ("texto em cima de texto", a["text"], b["text"]))
                for b in solid:
                    inside = b["kind"] == "ring" and b["left"] < a["left"] and a["right"] < b["right"]
                    self.assertFalse(touch(a, b) and not inside, ("texto em cima do desenho", a["text"], b))
                for c in page:
                    if c["kind"] == "card" and touch(a, c):
                        self.assertTrue(c["left"] + 5 <= a["left"] and a["right"] <= c["right"] - 5 and c["top"] + 5 <= a["top"] and a["bottom"] <= c["bottom"] - 4, ("texto fora do cartão", a, c))
            cards = [x for x in page if x["kind"] == "card"]
            for i, a in enumerate(cards):
                self.assertFalse(any(touch(a, b) for b in cards[i + 1:]), "cartão em cima de cartão")
            edge = max((x["bottom"] for x in page[:1]), default=0)
            for x in sorted(page, key=lambda x: x["top"]):  # nenhum buraco no meio da folha
                self.assertLessEqual(x["top"] - edge, gap, ("um buraco", n, x))
                edge = max(edge, x["bottom"])


def numbers(**k):
    return {"feitas": 12, "atrasadas": 2, "em_dia": 3, "com_prazo": 5, "comodos": 4, "perguntas": 1, **k}


def report(**k):
    """Os dados do relatório, com um pouco de cada cartão."""
    return {"periodo": {"texto": "Últimos 30 dias"}, "ronda": "", "ronda_nome": "", "resumo": numbers(), "atrasadas": [], "por_ronda": [], "por_comodo": [], "por_pessoa": [], "historico": [], "historico_total": len(k.get("historico", ())), "casa": [], **k}


LONG = "Um nome bem comprido de ronda da casa inteira, com todos os cômodos do primeiro e do segundo andar e também o quintal da frente"
LATE = [{"nome": "Ronda da casa", "onde": "Quarto", "dias": 68, "prazo": 30}, {"nome": LONG, "onde": "", "dias": None, "prazo": 3}]
COUNTS = [{"nome": "Sala", "vezes": 8, "ultima": "25/12/2026 10:00"}, {"nome": LONG, "vezes": 4}, {"nome": "Quarto", "vezes": 1}]
HISTORY = [{"quando": "25/12/2026 10:00", "nome": LONG if n % 3 == 1 else "Ronda da casa", "onde": "Sala", "pessoa": "Ana"} for n in range(5)]
HOUSE = [{"id": "saude_da_casa", "titulo": "Saúde da casa", "frase": "A casa vai bem.", "sinal": "bom", "nota": 80, "apps": [{"nome": "GerencIA", "ruins": 1, "total": 4}, {"nome": "ResolvIA", "ruins": 0, "total": 3}],
          "linhas": [{"titulo": LONG, "nome": "GerencIA", "detalhe": "sexta", "valor": "R$ 1.234"}, {"titulo": "Comprida", "nome": "GerencIA", "detalhe": LONG + LONG, "valor": "R$ 9"}, {"titulo": "Atrasadas", "valor": "5"}], "faltam": ["O MemorIA não respondeu agora. " + LONG]},
         {"id": "carga_por_pessoa", "titulo": "Carga por pessoa", "frase": LONG + ". " + LONG, "sinal": "ruim", "pessoas": [
             {"nome": "Ana", "texto": "8 feitas", "numeros": [{"id": "feitas_30_dias", "valor": 8}, {"id": "atrasadas", "valor": 90}], "atrasadas": 1}, {"nome": "Beto", "texto": LONG + " " + LONG, "numeros": [{"id": "feitas_30_dias", "valor": 2}]}]},
         {"id": "o_que_piorou", "titulo": "O que piorou", "linhas": [{"titulo": "Atrasadas", "nome": "ResolvIA", "antes": "2", "agora": "5"}]},
         {"id": "orcamento_realizado", "titulo": "Orçamento × realizado", "linhas": [{"titulo": "Mercado", "realizado": 1300, "orcamento": 1000, "acima": True, "texto_realizado": "R$ 1.300", "texto_orcamento": "R$ 1.000", "outros": [{"nome": "EconomIA", "valor": "R$ 900"}]}, {"titulo": "Lazer", "realizado": 80, "orcamento": 100, "acima": False, "texto_realizado": "R$ 80", "texto_orcamento": "R$ 100", "outros": [{"nome": LONG, "valor": LONG}]},
                                                                                     {"titulo": "Farmácia", "realizado": 50, "orcamento": 100, "acima": False, "texto_realizado": "R$ 50", "texto_orcamento": "R$ 100"}]},
         {"id": "acaba_14_dias", "titulo": "O que acontece em 14 dias", "linhas": [{"titulo": "Contas", "nome": "GerencIA", "detalhe": "duas", "valor": "77", "sinal": "ruim"}, {"titulo": "Prazos", "valor": "88", "sinal": "neutro"}]},
         {"id": "vazio", "titulo": "Sem números. " + LONG, "vazio": ["O gráfico aparece com 2 meses fechados de histórico. " + LONG, "Atualize o MemorIA."]}]


class TheReport(Base):
    def draw(self, top=120, **k):
        """O relatório, com o cartão do alto acabando nesta altura."""
        with mock.patch.object(R.pdf, "Document", Drawing), mock.patch.object(R, "top_edge", lambda *a: top), mock.patch.object(R.pdf_parts, "foot"):
            R.generate_pdf(report(**k), COLOR, NOW)
        return Drawing.last

    def test_every_page_holds_what_it_has(self):
        """Com o começo em qualquer altura da folha, tudo cabe, nada encosta e nenhum título fica no pé sem nada embaixo."""
        for k in ({"atrasadas": LATE}, {"por_ronda": COUNTS}, {"historico": HISTORY, "historico_total": 9}, *({"casa": [g]} for g in HOUSE)):
            for top in range(120, 776, 7):
                doc = self.draw(top, **k)
                self.check(doc)
                for page in doc.pages:
                    for i, x in enumerate(page):
                        if x.get("tag") in ("H2", "H3"):
                            self.assertTrue([y for y in page[i + 1:] if y["kind"] == "text"], ("título sozinho no pé", top, x["text"]))

    def test_the_numbers(self):
        """Os quatro cartões: do mesmo tamanho, com o mesmo espaço entre eles, de uma margem à outra; o atrasado em vermelho."""
        doc = self.draw()
        cards, icons = doc.found("card"), doc.found("icon")
        self.assertEqual(len(cards), 4)
        self.near((cards[0]["left"], cards[-1]["right"]), (LEFT, RIGHT))
        for a, b in zip(cards, cards[1:]):
            self.near((b["left"] - a["right"], b["right"] - b["left"], b["top"]), (8, a["right"] - a["left"], a["top"]))
        for card, icon, value, name, sub in zip(cards, icons, ("12", "2", "3", "4"), ("Rondas feitas", "Atrasadas", "Em dia", "Cômodos"), ("1 etapa", "precisam de atenção", "de 5 com prazo", "checados no período")):
            late = name == "Atrasadas"
            self.near((icon["left"], icon["top"]), (card["left"] + 10, card["top"] + 9))
            self.near(icon["color"], RED if late else DARK)
            self.near(icon["background"], tuple(1 - 0.12 * (1 - c) for c in RED) if late else LIGHT)
            self.near((doc.says(value)["left"], doc.says(sub)["left"]), (card["left"] + 10,) * 2)
            self.assertTrue(icon["right"] < doc.says(name)["left"] < icon["right"] + 10)
            self.assertEqual(doc.says(value)["color"] == RED, late)
            self.assertTrue(doc.says(name)["bottom"] < doc.says(value)["top"] < doc.says(value)["bottom"] < doc.says(sub)["top"])

    def test_the_ring(self):
        """O anel só no Em dia, com o «3/5» no meio dele, vermelho enquanto há atrasadas."""
        for late, color in ((2, RED), (0, GREEN)):
            doc = self.draw(resumo=numbers(atrasadas=late))
            back, done = doc.found("ring")
            card, text = doc.found("card")[2], doc.says("3/5")
            self.assertEqual((done["color"], done["svg"]), (color, R.ring_svg(3, 5)))
            self.near((card["right"] - back["right"], back["left"]), (10, done["left"]))
            self.assertTrue(card["top"] < back["top"] and back["bottom"] < card["bottom"])
            self.near((text["left"] + text["right"], text["top"] + text["bottom"]), (back["left"] + back["right"], back["top"] + back["bottom"]), 1.5)
        self.assertEqual(self.draw(resumo=numbers(com_prazo=0)).found("ring"), [])
        self.assertEqual([self.draw(resumo=numbers(em_dia=a, com_prazo=b)).says(f"{a}/{b}")["size"] for a, b in ((12, 15), (123, 150))], [7.6, 7])

    def test_the_sentences_of_the_numbers(self):
        for k, text in (({"atrasadas": 1}, "precisa de atenção"), ({"atrasadas": 0}, "tudo em dia"), ({"atrasadas": 0, "com_prazo": 0}, "nenhum prazo vencido"), ({"perguntas": 2}, "2 etapas")):
            self.assertTrue(self.draw(resumo=numbers(**k)).says(text))

    def test_the_bars_of_the_counts(self):
        """Cada barra sobre o fundo dela, do tamanho da conta: a maior vai de margem a margem."""
        doc = self.draw(por_ronda=COUNTS)
        bars = doc.found("bar")
        for n, (back, bar) in enumerate(zip(bars[::2], bars[1::2])):
            self.near((back["left"], back["right"], bar["left"], bar["top"]), (LEFT, RIGHT, LEFT, back["top"]))
            self.near(bar["right"] - bar["left"], (RIGHT - LEFT) * COUNTS[n]["vezes"] / 8, 0.6)
            self.near(bar["color"], RGB)
        self.near((doc.says("8x · última 25/12/2026")["right"], doc.says("Sala")["left"]), (RIGHT, LEFT))
        for name in ("Sala", "Quarto"):
            self.near(doc.says(name)["base"] - next(b["top"] for b in bars if b["top"] > doc.says(name)["base"]), -4)

    def test_the_late_ones(self):
        doc = self.draw(atrasadas=LATE)
        self.near((doc.says("Ronda da casa — Quarto")["left"], doc.says("há 68 dias (prazo 30 d)")["right"], doc.says("nunca feita")["right"]), (LEFT, RIGHT, RIGHT))
        self.assertEqual(doc.says("nunca feita")["color"], RED)
        self.near(doc.says("Ronda da casa — Quarto")["base"], doc.says("há 68 dias (prazo 30 d)")["base"])

    def test_the_title_of_a_part(self):
        """O ícone na margem, o nome ao lado e uma linha embaixo, de ponta a ponta."""
        doc = self.draw(atrasadas=LATE)
        (line,), title, icon = doc.found("line"), doc.says("Rondas atrasadas"), doc.found("icon")[-1]
        self.near((line["left"], line["right"], icon["left"]), (LEFT, RIGHT, LEFT))
        self.assertTrue(icon["right"] + 4 < title["left"] < icon["right"] + 10 and icon["bottom"] + 2 < line["top"] < icon["bottom"] + 10 and icon["top"] < title["top"] and title["bottom"] < icon["bottom"] + 1)
        self.near((icon["color"] + icon["background"]), DARK + LIGHT)

    def chart(self, n, **k):
        return self.draw(casa=[{**HOUSE[n], **k}])

    def rails(self, doc):
        """[(a barra, o fundo)], com o fundo sempre antes."""
        bars = [b for b in doc.found("bar") if b["bottom"] - b["top"] == 5]
        backs = [b for b in bars if b["color"] == pdf.rgb_color("#EEF1F6")]
        return [(next((b for b in bars if b is not back and b["top"] == back["top"]), None), back) for back in backs]

    def test_the_health(self):
        """A barra é a parte que vai bem, no meio entre o nome e a frase; toda boa, em verde."""
        doc = self.chart(0)
        (some, back), (every, other) = self.rails(doc)
        self.near((some["right"] - some["left"]) / (back["right"] - back["left"]), 3 / 4)
        self.near((every["left"], every["right"]), (other["left"], other["right"]), 0.6)
        self.near(some["color"] + every["color"], RGB + GREEN)
        self.assertEqual((doc.says("80")["color"], doc.says("80")["left"]), (GREEN, LEFT))
        self.near((doc.says("1 de 4 pede atenção")["right"], doc.says("tudo bem")["right"]), (RIGHT, RIGHT))
        for name in ("GerencIA", "ResolvIA"):
            label = next(x for x in doc.found("text") if x["text"] == name)
            self.near(label["base"], doc.says("1 de 4 pede atenção" if name == "GerencIA" else "tudo bem")["base"])
            self.assertTrue(label["left"] == LEFT and any(label["top"] < b["top"] and b["bottom"] < label["bottom"] + 1 for _, b in self.rails(doc)), name)
        self.assertTrue(150 < back["left"] < 160 and RIGHT - 145 < back["right"] < RIGHT - 130)
        self.assertTrue(3 < doc.says("de 100")["left"] - doc.says("80")["right"] < 10)
        self.near(doc.says("de 100")["base"], doc.says("80")["base"])
        self.near((doc.says("R$ 1.234")["right"], doc.says("GerencIA · sexta")["left"]), (RIGHT, LEFT))
        self.assertEqual(doc.says("R$ 1.234")["color"], RED)
        line = doc.found("line")[-1]
        self.near((line["left"], line["right"]), (LEFT, RIGHT))
        self.assertEqual([x for x in doc.found("text") if touch(x, {**line, "top": line["top"] - 1, "bottom": line["bottom"] + 1})], [])

    def test_the_load(self):
        """A barra de cada um é só o que ele fez; o que está atrasado não a aumenta, e deixa o texto dele em vermelho."""
        doc = self.chart(1)
        (ana, back), (beto, _) = self.rails(doc)
        self.near((ana["right"], back["right"], (beto["right"] - beto["left"]) / (back["right"] - back["left"])), (RIGHT, RIGHT, 1 / 4), 0.6)
        self.assertTrue(150 < back["left"] < 160 and doc.says("Ana")["top"] < back["top"] and back["bottom"] < doc.says("Ana")["bottom"] + 1)
        self.assertEqual((doc.says("8 feitas")["color"] == RED, doc.says("8 feitas")["left"]), (True, LEFT))
        self.assertEqual(self.rails(self.chart(1, pessoas=[{"nome": "Ana", "texto": "nada", "numeros": []}])), [])
        one = self.rails(self.chart(1, pessoas=[{"nome": n, "texto": "x", "numeros": [{"id": "feitas_30_dias", "valor": v}]} for n, v in (("Ana", 1), ("Beto", 0))]))
        self.assertEqual([bar is not None for bar, _ in one], [True, False], "zero não tem barra, e um tem")

    def test_the_budget(self):
        """A barra é o gasto e o risco é a média, na mesma régua; acima da média, em vermelho."""
        doc = self.chart(3)
        marks = [b for b in doc.found("bar") if abs(b["right"] - b["left"] - 1.6) < 0.01]
        for (bar, back), mark, spent, average, color in zip(self.rails(doc), marks, (1, 0.8, 0.5), (1000 / 1300, 1, 1), (RED, RGB, RGB)):
            wide = back["right"] - back["left"]
            self.near(((bar["right"] - bar["left"]) / wide, ((mark["left"] + mark["right"]) / 2 - back["left"]) / wide, back["right"]), (spent, average, RIGHT))
            self.near(bar["color"], color)
            self.assertTrue(mark["top"] < bar["top"] - 1 and bar["bottom"] + 1 < mark["bottom"])
            self.near(mark["top"] + mark["bottom"], bar["top"] + bar["bottom"])
        for name, (_, back) in zip(("Mercado", "Lazer", "Farmácia"), self.rails(doc)):
            self.assertTrue(doc.says(name)["top"] < back["top"] and back["bottom"] < doc.says(name)["bottom"] + 1, name)
        for text in ("R$ 1.300 de R$ 1.000 · EconomIA: R$ 900", "R$ 50 de R$ 100"):
            self.near(doc.says(text)["left"], self.rails(doc)[0][1]["left"])
        legend, text = marks[-1], doc.says("a média do gasto da casa nos 3 últimos meses")
        self.assertTrue(LEFT < legend["left"] < legend["right"] + 3 < text["left"] < legend["right"] + 10)
        self.near(legend["top"] + legend["bottom"], text["top"] + text["bottom"], 3)

    def test_what_goes_in_red(self):
        """O que piorou, sempre; do que acontece nos próximos dias, só o que é ruim."""
        doc = self.chart(2)
        self.assertEqual((doc.says("de 2 para 5")["color"], doc.says("ResolvIA")["left"]), (RED, LEFT))
        doc = self.chart(4)
        self.assertEqual([doc.says(v)["color"] == RED for v in ("77", "88")], [True, False])
        self.near((doc.says("77")["right"], doc.says("88")["right"]), (RIGHT, RIGHT))

    def test_the_sentence_and_the_reason(self):
        """A bolinha na cor do sinal e a frase ao lado; o porquê, com o ícone dele."""
        doc = self.chart(0)
        dot, text = next(b for b in doc.found("bar") if b["right"] - b["left"] == 6), doc.says("A casa vai bem.")
        self.assertEqual(dot["color"], GREEN)
        self.assertTrue(LEFT <= dot["left"] and dot["right"] + 4 < text["left"] < dot["right"] + 10)
        self.near(dot["top"] + dot["bottom"], text["top"] + text["bottom"], 3)
        doc = self.chart(5)
        info, text = next(i for i in doc.found("icon") if i["right"] - i["left"] == 10), doc.says("Atualize o MemorIA.")
        self.assertTrue(info["left"] == LEFT and info["right"] + 3 < text["left"] < info["right"] + 9)
        self.near(doc.found("icon")[-1]["top"] + doc.found("icon")[-1]["bottom"], text["top"] + text["bottom"], 3)

    def test_what_is_shown(self):
        """Por pessoa só com mais de uma; a conta do que ficou de fora do histórico; e a frase de quando tudo está escondido."""
        shown = lambda **k: [x["text"] for x in self.draw(**k).found("text")]  # noqa: E731
        self.assertEqual(["Por pessoa" in shown(por_pessoa=COUNTS[:n]) for n in (1, 2)], [False, True])
        for total, text in ((5, None), (6, "e mais 1, de antes dessas"), (9, "e mais 4, de antes dessas")):
            self.assertEqual([t for t in shown(historico=HISTORY, historico_total=total) if t.startswith("e mais")], [text] if text else [])
        with mock.patch.object(R.pdf, "Document", Drawing), mock.patch.object(R, "top_edge", lambda *a: 120), mock.patch.object(R.pdf_parts, "foot"):
            R.generate_pdf(report(), COLOR, NOW, hidden_items=R.CARDS)
        self.assertEqual((Drawing.last.says(R.NO_CARDS)["left"], len(Drawing.last.pages[0])), (LEFT, 1))
        self.assertGreaterEqual(Drawing.last.says(R.NO_CARDS)["top"], 120)
        self.check(Drawing.last)

    def test_the_foot(self):
        with mock.patch.object(R.pdf, "Document", Drawing), mock.patch.object(R, "top_edge", lambda *a: 120), mock.patch.object(R.pdf_parts, "foot") as foot:
            R.generate_pdf(report(), COLOR, NOW)
        self.near(foot.call_args.args[1:3], (LEFT, RIGHT))
        self.near(foot.call_args.args[3] + foot.call_args.args[4], RGB + DARK)

    def test_the_top(self):
        """O que foi contado, o período e quando, numa linha; o que não cabe ao lado do nome vai para a de baixo. O desenho da marca fica no meio do quadrado dela."""
        for parts, rows in ((["3 rondas feitas", "", "Tudo"], ["3 rondas feitas · Tudo"]), ([LONG, "Tudo", "hoje"], [LONG, "Tudo · hoje"]),
                            ([LONG, "Tudo"], [LONG, "Tudo"]), ([], [""])):
            with mock.patch.object(R.pdf_parts, "top_edge", return_value=100) as top:
                self.assertEqual(R.top_edge(None, LEFT, LEFT, RIGHT - LEFT, RGB, "Relatório", parts), 114, "14 de espaço depois do cartão")
            self.assertEqual(top.call_args.args[8], rows)
            self.near(top.call_args.args[4], DARK)
        with mock.patch.object(R.pdf_parts, "brand") as brand:
            top.call_args.args[9](None, 50, 70, 20, RGB)
        self.assertEqual(brand.call_args.args[1:3], (60, 80))

    def test_the_arc(self):
        """Do alto, no sentido do relógio: um quarto para à direita, a metade embaixo, três quartos à esquerda; cheio é o anel inteiro."""
        end = lambda path: (path.split("A10 10 0 ")[1][0], *map(float, path.split('"')[1].split()[-2:]))  # noqa: E731
        for done, big, x, y in ((1, "0", 22, 12), (2, "0", 12, 22), (3, "1", 2, 12)):
            self.assertEqual(end(R.ring_svg(done, 4)), (big, x, y))
        self.assertEqual((R.ring_svg(4, 4), R.ring_svg(0, 4), R.ring_svg(0, 0), R.ring_svg(1, 1)), ('<circle cx="12" cy="12" r="10"/>', "", "", '<circle cx="12" cy="12" r="10"/>'))

    def test_the_color_of_the_house(self):
        for color, used in (("#123456", "#123456"), ("123456", COLOR), ("#123", COLOR), ("vermelho", COLOR), (None, COLOR), ("abcdefg", COLOR)):
            self.assertEqual(R.pdf_color(color), pdf.rgb_color(used), color)


class TheData(unittest.TestCase):
    def test_the_names(self):
        """O nome de agora; o da ronda que saiu, pelo que se sabe; e sem nenhum, o id ou «Ronda»."""
        rows = [{"ronda": "casa", "em": "2026-12-20T10:00", "pessoa": "Ana"}, {"ronda": "antiga", "em": "2026-12-21"}, {"em": "2026-12-22"}, {"ronda": "casa"}]
        late = [{"ronda": "casa", "atrasada": True}, {"ronda": "x", "nome": "Do aviso", "atrasada": True}, {"atrasada": True}]
        d = R.report_data(rows, [{"id": "casa", "nome": "Ronda da casa"}, {"id": "nova"}, {"nome": "sem id"}], late, {"casa": 30}, now=NOW)
        self.assertEqual(d["opcoes"], [{"id": "casa", "nome": "Ronda da casa"}, {"id": "nova", "nome": "nova"}, {"id": "antiga", "nome": "antiga"}])
        self.assertEqual([(x["nome"], x["em"]) for x in d["historico"]], [("Ronda", "2026-12-22"), ("antiga", "2026-12-21"), ("Ronda da casa", "2026-12-20T10:00")])
        self.assertEqual([x["nome"] for x in d["atrasadas"]], ["Ronda da casa", "Do aviso", "Ronda"])
        self.assertEqual({x["id"]: x["prazo"] for x in d["por_ronda"]}, {"casa": 30, "antiga": 0, "": 0})
        self.assertEqual(R.report_data(None, None, None, now=NOW)["opcoes"], [])

    def test_a_day(self):
        self.assertEqual([R._br(d) for d in (NOW, NOW.date(), "ontem", None)], ["25/12/2026", "25/12/2026", "ontem", ""])
        self.assertEqual([R._time(t)[0] for t in ("2026-12-25T10:00", "ontem de manhã cedo", None)], ["25/12/2026 10:00", "ontem de manhã c", ""])


if __name__ == "__main__":
    unittest.main()
