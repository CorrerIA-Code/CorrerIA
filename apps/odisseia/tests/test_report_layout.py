"""O PDF do Relatório, medido: nada sai da folha, nenhum texto cai em cima de outro, cada coisa fica no cartão dela, e as barras e as colunas têm o
tamanho do número que mostram. Casa inventada."""
import contextlib
import functools
import itertools
import math
import types
import unittest
from datetime import date, timedelta
from unittest import mock

from tests import support  # noqa: F401 (a pasta do app no caminho, e nada fora dela)
from reports import report_odisseia as REL
from services import title_rules as R
from shared import pdf

TODAY = date(2026, 11, 24)
W, H = 595.28, 841.89  # a folha A4, em pontos
LEFT, RIGHT, TOP, BOTTOM = 40, W - 40, 40, H - 64  # dentro das margens, e acima do pé
FOOT = H - 50  # a linha em cima do pé
ACCENT, TRACK, GRAY, INK = (pdf.rgb_color(c) for c in ("#B99BFF", "#eef1f4", "#5b6573", "#141a22"))
FULL = "ab cd " * 20  # palavras curtas: cada linha enche até o fim


def ago(n):
    return (TODAY - timedelta(days=n)).isoformat()


def drawn(r, **options):
    """O desenho do PDF, peça por peça, na página em que caiu, sem o pé: [(page, kind, x, y, r, b, …)], com o y contado do alto."""
    out, state = [], {"inside": 0}

    def piece(doc, kind, corners, **more):
        if not state["inside"]:
            xs, ys = [p[0] for p in corners], [p[1] for p in corners]
            out.append(types.SimpleNamespace(page=doc.current, kind=kind, x=min(xs), y=min(ys), r=max(xs), b=max(ys), **{"text": "", "size": 0, **more}))

    @contextlib.contextmanager
    def whole():  # um desenho feito com outros (o quadro do ícone) conta uma vez só
        state["inside"] += 1
        try:
            yield
        finally:
            state["inside"] -= 1

    class Watched(pdf.Document):
        def text(self, x, y, s, size=10, bold=False, color=(0, 0, 0), align="esquerda", space=0, tag=None):
            w = pdf.width(str(s), size, bold) + space * max(0, len(str(s)) - 1)
            left = x - w if align == "direita" else x - w / 2 if align == "centro" else x
            if s:
                piece(self, "text", [(left, y - size * 0.72), (left + w, y + size * 0.2)], text=str(s), size=size, bold=bold, color=color, base=y)
            super().text(x, y, s, size, bold, color, align, space, tag)

        def rectangle(self, x, y, w, h, border=None, background=None, esp=0.6, radius=0):
            piece(self, "rect", [(x, y), (x + w, y + h)], w=w, h=h, border=border, color=background)
            super().rectangle(x, y, w, h, border, background, esp, radius)

        def row(self, x1, y1, x2, y2, color=(0, 0, 0), esp=0.5):
            piece(self, "row", [(x1, y1), (x2, y2)], color=color)
            super().row(x1, y1, x2, y2, color, esp)

        def polygon(self, point_list, background=(0, 0, 0)):
            piece(self, "polygon", point_list, color=background, points=point_list)
            super().polygon(point_list, background)

        def board_icon(self, x, y, side, *a):
            piece(self, "icon", [(x, y), (x + side, y + side)])
            with whole():
                super().board_icon(x, y, side, *a)
    with mock.patch.object(REL.pdf, "Document", Watched):
        REL.generate_pdf(r, **options)
    cut = next(k for k, p in enumerate(out) if p.kind == "row" and abs(p.y - FOOT) < 0.01)
    foot = [p for p in out[cut:] if p.kind == "row"]
    assert all(abs(p.x - LEFT) < 0.01 and abs(p.r - RIGHT) < 0.01 for p in foot), "a linha do pé não vai de margem a margem"
    return out[:cut]


def full_house():
    """Uma casa com de tudo: nomes compridos, o que está parado, os quatro tipos, categorias, as duas pessoas e o log do andamento."""
    t = lambda i, kind, name, created, **x: dict({"id": f"t{i:08x}", "tipo": kind, "nome": name, "situacao": "quero", "criado": created + "T10:00:00", "quem": ["person.ana"]}, **x)  # noqa: E731
    seen = lambda n: {"situacao": "visto", "visto_em": ago(n), "quem": ["person.ana", "person.beto", "person.davi"][: 1 + n % 5 % 3]}  # noqa: E731
    genres = ["Drama", "Comédia", "Aventura e fantasia com piratas, dragões, castelos e muito mais do que cabe", "Ação", "Mistério", "Romance", "Guerra", "Terror", "Música", "Infantil", "Crime", "Viagem"]
    long_name = lambda i, n: f"{n} {i}: " + (FULL if i % 4 == 0 else "")  # noqa: E731
    ts = [t(i, "serie", long_name(i, "Série"), ago(200), temp=1, ep=2, temporadas=[{"n": 1, "episodios": 9}], ultimo={"temp": 1, "ep": 9, "data": "2026-01-10"}, atualizado=ago(40 + i * 9),
            generos=genres[:1 + i % 12], categoria="c000001" if i % 2 else "", onde={"assinatura": ["Netflix", "Max"][: 1 + i % 2]}) for i in range(1, 12)]
    ts += [t(20 + i, "filme", long_name(i, "Filme"), ago(300 - i * 8), generos=genres[i % 12:], ano=1990 + i, categoria="c000002" if i % 3 else "", onde={"assinatura": ["Netflix"]}, **(seen(i * 6) if i % 2 else {}))
           for i in range(40)]
    ts += [t(70 + i, "jogo", long_name(i, "Jogo"), ago(400 - i * 20), generos=genres[:3], plataformas=["PC", "Switch"] if i % 5 else ["PC"], **(seen(i * 9) if i % 4 == 1 else {})) for i in range(20)]
    ts += [t(100 + i, "livro", long_name(i, "Livro"), ago(90 - i), generos=genres[3:6], paginas=300, paginas_mes={"2026-09": 120 + i, "2026-10": 90}, **(seen(i * 11) if i % 2 else {"pagina": 40 if i < 4 else 0})) for i in range(8)]
    d = R.clear_data({"titulos": ts, "categorias": {"serie": [{"id": "c000001", "nome": "Para ver a dois", "cor": "rosa"}], "filme": [{"id": "c000002", "nome": "Clássicos", "cor": "azul"}]},
                      "ajustes": {"tipos": {"livro": True}}})
    return d, {"dias": {ago(n): {"ep": {"t00000001": 1 + n % 5}} for n in range(60, 300, 7)}}


PEOPLE_LIST = [{"id": "person.ana", "nome": "Ana Silva", "cor": "rosa"}, {"id": "person.beto", "nome": "Beto Lima"}, {"id": "person.davi", "nome": "Davi"}]


@functools.cache
def report(items=True, kind="", date_range="tudo"):
    d, prog = full_house()
    return REL.data(d, date_range, kind, PEOPLE_LIST, TODAY, items=items, prog=prog)


def fits(p, box, slack=0.6):
    return p.page == box.page and p.x >= box.x - slack and p.r <= box.r + slack and p.y >= box.y - slack and p.b <= box.b + slack


def touches(a, b, slack=0.0):
    return a.page == b.page and a.x < b.r - slack and b.x < a.r - slack and a.y < b.b - slack and b.y < a.b - slack


def at(p):
    return f"página {p.page + 1}, {p.kind} {p.text} ({p.x:.1f}, {p.y:.1f}, {p.r:.1f}, {p.b:.1f})"


def cards_of(all_items):
    return [p for p in all_items if p.kind == "rect" and p.border and p.h > 20]


class Measured(unittest.TestCase):
    def measure(self, all_items):
        """Tudo na folha, nenhum texto em cima de outro nem de uma barra, e o que toca um cartão fica inteiro nele. Devolve os cartões."""
        for p in all_items:
            self.assertTrue(p.x >= LEFT - 0.6 and p.r <= RIGHT + 0.6 and p.y >= TOP - 0.6 and p.b <= BOTTOM + 0.6, "fora da folha: " + at(p))
        texts = [p for p in all_items if p.kind == "text"]
        for _page, group in itertools.groupby(texts, key=lambda p: p.page):
            for a, b in itertools.combinations(group, 2):
                if touches(a, b, 0.3):
                    self.fail(f"um em cima do outro: {at(a)} e {at(b)}")
        for a, b in itertools.pairwise(texts):  # as linhas de um mesmo texto descem
            if a.page == b.page and (a.size, a.bold, a.color) == (b.size, b.bold, b.color) and abs(a.x - b.x) < 0.01:
                self.assertGreater(b.base, a.base, "a linha de baixo em cima: " + at(b))
        small = [p for p in all_items if p.kind in ("icon", "row") or p.kind == "rect" and not p.border and p.h <= 8]
        for bar in small:
            for p in texts:
                if touches(p, bar, 0.3):
                    self.fail(f"em cima do texto: {at(p)} e {at(bar)}")
        cards = cards_of(all_items)
        for a, b in itertools.combinations(cards, 2):
            self.assertFalse(touches(a, b), f"dois cartões juntos: {at(a)} e {at(b)}")
            if a.page == b.page and a.x < b.r and b.x < a.r:
                self.assertGreaterEqual(max(a.y, b.y) - min(a.b, b.b), 8, f"colados: {at(a)} e {at(b)}")
        for c in cards:
            for p in all_items:
                if p is not c and touches(p, c):
                    self.assertTrue(fits(p, c), f"fora do cartão: {at(p)} em {at(c)}")
        return cards

    def only(self, r, *ids, kind=None, **options):
        """Só estes cartões, e cada coisa dentro de algum deles. Devolve o desenho e os cartões, sem o do alto."""
        every = ["resumo", *(a["k"] for a in r["alertas"]), *(g["k"] for g in r["graficos"]), *("itens_" + k for k in R.KINDS)]
        all_items = drawn(r, order=ids, hidden_items=[k for k in every if k not in ids], **options)
        cards = self.measure(all_items)
        for p in all_items:
            if not (p.page and p.size == 9 if p.kind == "text" else False):  # o nome do relatório, no alto das outras páginas
                self.assertTrue(p in cards or any(fits(p, c) for c in cards), f"{ids}, solto na folha: {at(p)}")
        return [p for p in all_items if p not in cards and any(fits(p, c) for c in cards[1:])], cards[1:]

    def chart(self, r, k):
        return next(g for g in r["graficos"] if g["k"] == k)


class Whole(Measured):
    """A folha inteira."""

    def test_a_casa_cheia(self):
        all_items = drawn(report())
        self.measure(all_items)
        pages = {p.page for p in all_items}
        self.assertGreater(len(pages), 4)
        for n in pages - {0}:
            name = min((p for p in all_items if p.page == n), key=lambda p: p.y)
            self.assertEqual((name.text, name.x), ("Relatório · OdisseIA", LEFT), "no alto de cada página, o nome do relatório")
            self.assertGreaterEqual(min(p.y for p in all_items if p.page == n and p is not name) - name.b, 8)

    def test_cada_tipo_e_cada_periodo(self):
        for kind in ("", *R.KINDS):
            for date_range in ("mes", "ano"):
                with self.subTest(kind=kind, date_range=date_range):
                    self.measure(drawn(report(kind=kind, date_range=date_range)))

    def test_a_casa_nova(self):
        d = R.clear_data({"titulos": [{"id": "t00000001", "tipo": "filme", "nome": "Cidade Sol", "criado": ago(1)}]})
        self.measure(drawn(REL.data(d, today=TODAY, items=True)))

    def test_o_alto_da_folha(self):
        all_items = drawn(report(items=False))
        band, name, ia = all_items[1], *(next(p for p in all_items if p.text == s) for s in ("Odisse", "IA"))
        self.assertEqual((band.color, round(ia.x - name.r, 6), ia.base), (ACCENT, 0, name.base))
        luminance = sum(k * (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for k, c in zip((0.2126, 0.7152, 0.0722), ia.color))
        self.assertGreater(1.05 / (luminance + 0.05), 4.5, "a cor do app, no texto, se lê no branco")
        self.assertEqual(drawn(report(items=False), color="#3366CC")[1].color, pdf.rgb_color("#3366CC"), "a cor que a casa escolheu")

    def test_o_icone_do_app(self):
        all_items = drawn(report(items=False))
        card, (square, play) = cards_of(all_items)[0], [p for p in all_items if p.kind == "polygon"]
        cx, cy, turn = card.x + 18 + 26, card.y + 18 + 26, math.radians(8)  # a caixa do ícone tem 52 de lado, a 18 das bordas do cartão
        flat = lambda p: [((x - cx) * math.cos(turn) - (y - cy) * math.sin(turn), (x - cx) * math.sin(turn) + (y - cy) * math.cos(turn)) for x, y in p.points]  # noqa: E731 (desfaz o giro de 8 graus)
        pts = flat(square)
        for axis in (0, 1):
            self.assertAlmostEqual(min(p[axis] for p in pts), -19.5, 2, "três quartos da caixa, no meio dela")
            self.assertAlmostEqual(max(p[axis] for p in pts), 19.5, 2)
        sides = [(b[0] - a[0], b[1] - a[1]) for a, b in itertools.pairwise([*pts, pts[0], pts[1]])]
        self.assertTrue(all(a[0] * b[1] - a[1] * b[0] > -1e-9 for a, b in itertools.pairwise(sides)), "um quadrado de cantos redondos, sem nenhuma dobra para dentro")
        self.assertAlmostEqual(max(math.hypot(*s) for s in sides), 22 / 64 * 52, 2, "o lado reto entre os cantos")
        a, tip, b = play.points
        self.assertEqual((a[0], round(tip[1] - cy, 6)), (b[0], 0))
        self.assertAlmostEqual((a[1] + b[1]) / 2, cy)
        self.assertTrue(b[1] > a[1] and tip[0] > a[0] and abs((a[0] + b[0] + tip[0]) / 3 - cx) < 1, "o play aponta para a direita, no meio do quadrado")

    def test_sem_nenhum_cartao_e_sem_nenhum_titulo(self):
        every = ["resumo", "sem_plataforma", *(g["k"] for g in report()["graficos"]), *("itens_" + k for k in R.KINDS)]
        for r, options, phrase in ((report(), {"hidden_items": every}, "Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões."),
                                   (REL.data(R.clear_data({}), today=TODAY), {}, "Nenhum título nesse período."),
                                   (REL.data(R.clear_data({}), today=TODAY, items=True), {"hidden_items": ["resumo"]}, "Nenhum título nesse período.")):
            all_items = drawn(r, **options)
            cards = self.measure(all_items)
            text = next(p for p in all_items if p.text == phrase)
            self.assertGreater(text.y, cards[-1].b)
        texts = [p.text for p in drawn(report(items=False))]
        self.assertNotIn("Nenhum título nesse período.", texts, "sem o Mostrar itens, mas com títulos")


class Numbers(Measured):
    def test_os_quatro_numeros(self):
        r = report()
        inside, cards = self.only(r, "resumo")
        self.assertEqual(len(cards), 4)
        self.assertAlmostEqual(cards[0].x, LEFT)
        self.assertAlmostEqual(cards[-1].r, RIGHT)
        self.assertEqual(len({round(b.x - a.r, 3) for a, b in itertools.pairwise(cards)} | {10.0}), 1, "o mesmo espaço entre eles")
        for n, c in zip(r["numeros"], cards):
            mine = [p for p in inside if fits(p, c)]
            icon, (name, value, *sub) = next(p for p in mine if p.kind == "icon"), [p for p in mine if p.kind == "text"]
            self.assertEqual([name.text, value.text, *(s.text for s in sub)], [n["nome"], str(n["valor"]), *([n["sub"]] if n["sub"] else [])])
            self.assertTrue(icon.r < name.x and icon.y < name.base < icon.b, "o nome do lado do ícone")
            self.assertTrue(value.y > icon.b and all(s.y > value.b for s in sub))
            self.assertLess(abs(value.x - icon.x), 3, "o número embaixo do ícone")
            self.assertTrue(all(abs(s.x - value.x) < 0.01 for s in sub))
        done = next(n for n in r["numeros"] if n.get("de"))
        track, bar = (p for p in inside if p.kind == "rect")
        value = next(p for p in inside if p.text == str(done["valor"]) and p.size == 17)
        self.assertTrue(track.x > value.r and value.y < track.y < value.base, "a barra do feito do lado do número")
        self.assertEqual((track.color, bar.color, bar.x, bar.y, bar.b), (TRACK, ACCENT, track.x, track.y, track.b))
        self.assertAlmostEqual(bar.w / track.w, done["valor"] / done["de"], 6)

    def test_os_numeros_depois_de_cada_grafico(self):
        r = report()
        for k in [g["k"] for g in r["graficos"]] + ["sem_plataforma"]:
            with self.subTest(k=k):
                inside, cards = self.only(r, k, "resumo")
                self.assertEqual(len(cards), 5)
                last = max(p.b for p in inside if fits(p, cards[0]))
                self.assertLessEqual(cards[0].b - last, 18, "o cartão é do tamanho do que há nele")
                self.assertGreaterEqual(cards[0].b - last, 2)
                self.assertLessEqual(cards[1].y - cards[0].b, 24)


class Charts(Measured):
    def test_dois_graficos_lado_a_lado(self):
        r = report()
        for a, b in itertools.pairwise(g["k"] for g in r["graficos"]):
            inside, cards = self.only(r, a, b, "resumo")
            left, right = cards[:2]
            self.assertTrue(abs(left.x - LEFT) < 0.01 and abs(right.r - RIGHT) < 0.01 and abs(left.w - right.w) < 0.01 and left.y == right.y and left.b == right.b, f"{a} e {b}")
            self.assertTrue(8 <= right.x - left.r <= 16)
            last = max(p.b for p in inside if fits(p, left) or fits(p, right))
            self.assertTrue(2 <= left.b - last <= 18, f"{a} e {b}: {left.b - last}")

    def test_o_titulo_ao_lado_do_icone(self):
        for g in report()["graficos"]:
            inside, (card,) = self.only(report(), g["k"])
            icon, title = inside[0], next(p for p in inside if p.kind == "text")
            self.assertEqual((icon.kind, title.text), ("icon", g["titulo"]))
            self.assertTrue(icon.r < title.x < icon.r + 12 and icon.y < title.base < icon.b + 1)
            self.assertTrue(8 <= icon.x - card.x <= 16 and min(p.y for p in inside if p not in (icon, title)) > title.b)

    def test_a_frase_na_cor_do_sinal(self):
        r = report()
        seen = set()
        for g in r["graficos"]:
            if g.get("frase"):
                inside, _cards = self.only(r, g["k"])
                words = [p for p in inside if p.kind == "text" and p.size == 8.5 and p.text in g["frase"]]
                color, bold = {"ruim": (pdf.rgb_color("#C42A1F"), True), "bom": (pdf.rgb_color("#3F7A17"), True), "neutro": (GRAY, False)}[g["sinal"]]
                self.assertEqual({(p.color, p.bold) for p in words}, {(color, bold)}, g["k"])
                self.assertEqual(" ".join(p.text for p in words), g["frase"])
                seen.add(g["sinal"])
        self.assertIn("ruim", seen)

    def test_as_barras_do_tamanho_do_numero(self):
        r = report()
        for g in r["graficos"]:
            if "colunas" in g or "parados" in g or g.get("vazio"):
                continue
            with self.subTest(k=g["k"]):
                inside, (card,) = self.only(r, g["k"])
                tracks, most = [p for p in inside if p.kind == "rect" and p.color == TRACK], max(x["n"] for x in g["linhas"])
                self.assertEqual(len(tracks), len(g["linhas"]) if len(g["linhas"]) > 1 or not g.get("placar") else 0)
                for x, track in zip(g["linhas"], tracks):
                    bars = [p for p in inside if p.kind == "rect" and p is not track and p.h == track.h and abs(p.y - track.y) < 0.01]
                    self.assertEqual(len(bars), 1 if x["n"] else 0)
                    for bar in bars:
                        self.assertTrue(abs(bar.x - track.x) < 0.01 and bar.r <= track.r + 0.01)
                        self.assertAlmostEqual(bar.w / track.w, max(x["n"] / most, 2 / track.w), 6, f"{x}")
                    name = next(p for p in inside if p.kind == "text" and p.size == 9.5 and p.x < track.x + 1 and 0 < track.y - p.base < 8)
                    self.assertTrue(x["nome"].startswith(name.text.rstrip("…")) and abs(name.x - track.x) < 0.01, at(name))
                    numbers = [p for p in inside if p.kind == "text" and abs(p.r - (card.r - 12)) < 0.01 and abs(p.base - name.base) < 12 and p is not name]
                    self.assertEqual([p.text for p in numbers], [f"{x['n']} {g['unidade'][x['n'] != 1]}"] if g.get("placar") else [str(x["n"]), x["parte"]])
                    self.assertTrue(numbers[0].base == name.base and name.r + 4 < min(p.x for p in numbers))
                    self.assertTrue(g.get("placar") or track.r + 4 < min(p.x for p in numbers), "a barra acaba antes do número")
                    self.assertTrue(not g.get("placar") or abs(track.r - numbers[0].r) < 0.01)

    def test_o_placar_com_a_bolinha_de_cada_um(self):
        r = report()
        g = self.chart(r, "quem_filme")
        inside, _cards = self.only(r, "quem_filme")
        dots = [p for p in inside if p.kind == "rect" and p.w == 16]
        self.assertEqual([p.color for p in dots], [pdf.rgb_color(REL.COLORS[x["pcor"]]) for x in g["linhas"]])
        for x, dot in zip(g["linhas"], dots):
            letter, name = (next(p for p in inside if p.kind == "text" and p.text == s and dot.y < p.base < dot.b) for s in (x["nome"][0], x["nome"]))
            self.assertTrue(abs((letter.x + letter.r) / 2 - (dot.x + 8)) < 0.01 and abs((letter.y + letter.b) / 2 - (dot.y + 8)) < 1.5, "a inicial no meio da bolinha")
            self.assertTrue(dot.r + 3 < name.x < dot.r + 10)
            ahead = [p for p in inside if p.text == "na frente" and p.base == name.base]
            self.assertEqual(len(ahead), x["lider"])
            self.assertTrue(all(3 < p.x - name.r < 10 for p in ahead))
        self.assertEqual(sum(x["lider"] for x in g["linhas"]), 1)

    def test_um_nome_comprido_no_placar(self):
        long_name = "Anamariabeatrizcarolinaluizahelena"
        d = R.clear_data({"titulos": [{"id": f"t0000000{i}", "tipo": kind, "nome": "Cidade Sol", "situacao": "visto", "visto_em": ago(2), "criado": ago(9), "quem": ["person.ana", "person.beto"][:i]}
                                      for i, kind in ((1, "filme"), (2, "filme"), (3, "serie"))]})
        r = REL.data(d, people_list=[dict(PEOPLE_LIST[0], nome=long_name), PEOPLE_LIST[1]], today=TODAY)
        inside, (_series, card) = self.only(r, "quem_serie", "quem_filme")
        ahead = next(p for p in inside if p.text == "na frente")
        name = next(p for p in inside if p.text.startswith("Anamaria") and fits(p, card))
        self.assertTrue(name.text.endswith("…") and name.base == ahead.base and 3 < ahead.x - name.r < 10, at(name))

    def test_uma_pessoa_so_nao_tem_barra(self):
        d = R.clear_data({"titulos": [{"id": "t00000001", "tipo": "filme", "nome": "Cidade Sol", "situacao": "visto", "visto_em": ago(2), "criado": ago(9), "quem": ["person.ana"]}]})
        inside, _cards = self.only(REL.data(d, people_list=PEOPLE_LIST, today=TODAY), "quem_filme")
        self.assertEqual([p.text for p in inside if p.kind == "text"], ["Quem vê os filmes", "A", "Ana", "1 filme"])
        self.assertEqual([p.h for p in inside if p.kind == "rect"], [16], "só a bolinha")
        d["titulos"][0]["quem"] = ["person.ana", "person.beto"]
        inside, _cards = self.only(REL.data(d, people_list=PEOPLE_LIST, today=TODAY), "quem_filme")
        self.assertEqual(len([p for p in inside if p.kind == "rect" and p.color == TRACK]), 2)

    def test_as_colunas_de_um_mes_a_mes(self):
        r = report()
        for k in ("episodios", "paginas"):
            g = self.chart(r, k)
            inside, (card,) = self.only(r, k)
            tracks, bars = ([p for p in inside if p.kind == "rect" and p.color == c] for c in (TRACK, ACCENT))
            most, step = max(c["n"] for c in g["colunas"]), {round(b.x - a.x, 3) for a, b in itertools.pairwise(tracks)}
            self.assertEqual((len(tracks), len(step)), (len(g["colunas"]), 1))
            self.assertAlmostEqual(tracks[0].x - card.x, card.r - tracks[-1].r, 3, "as colunas no meio do cartão")
            self.assertTrue(0.5 < tracks[0].w / step.pop() < 0.8)
            self.assertEqual(len(bars), sum(1 for c in g["colunas"] if c["n"]))
            for c, track in zip(g["colunas"], tracks):
                mine = [p for p in bars if abs(p.x - track.x) < 0.01]
                for bar in mine:
                    self.assertTrue(abs(bar.b - track.b) < 0.01 and bar.w == track.w)
                    self.assertAlmostEqual(bar.h / track.h, c["n"] / most, 6)
                middle = [p for p in inside if p.kind == "text" and p.size in (7.5, 9) and abs((p.x + p.r) / 2 - (track.x + track.r) / 2) < 0.01]
                self.assertEqual([p.text for p in sorted(middle, key=lambda p: p.y)], [*([str(c["n"])] if c["n"] else []), c["rotulo"]])
                self.assertTrue(0 < middle[-1].y - track.b < 10 and all(0 < track.y - p.b < 8 for p in middle[:-1]), "o número em cima, o mês embaixo")

    def test_entraram_e_concluidos(self):
        r = report()
        g = self.chart(r, "fila")
        inside, (card,) = self.only(r, "fila")
        tracks = [p for p in inside if p.kind == "rect" and p.color == TRACK]
        most = max(max(c["n"], c["entrou"]) for c in g["colunas"])
        self.assertEqual(len(tracks), 2 * len(g["colunas"]))
        self.assertAlmostEqual(tracks[0].x - card.x, card.r - tracks[-1].r, 3)
        legend = [p for p in inside if p.kind == "rect" and p.w == 8]
        came, done = (p.color for p in legend)
        self.assertEqual(done, ACCENT)
        for c, a, b in zip(g["colunas"], tracks[::2], tracks[1::2]):
            self.assertTrue(0 < b.x - a.r < a.w, "as duas de um mês juntas, sem encostar")
            for n, track, color in ((c["entrou"], a, came), (c["n"], b, done)):
                bars = [p for p in inside if p.kind == "rect" and p.color == color and p.w != 8 and abs(p.x - track.x) < 0.01]
                self.assertEqual(len(bars), 1 if n else 0)
                for bar in bars:
                    self.assertTrue(abs(bar.b - track.b) < 0.01 and bar.w == track.w)
                    self.assertAlmostEqual(bar.h / track.h, n / most, 6)
            label = next(p for p in inside if p.text == c["rotulo"] and abs((p.x + p.r) / 2 - (a.x + b.r) / 2) < 0.01)
            self.assertTrue(0 < label.y - a.b < 10)
        names = [next(p for p in inside if p.kind == "text" and p.size == 8 and 0 < p.x - dot.r < 8 and dot.y < p.base < dot.b + 1) for dot in legend]
        self.assertEqual([p.text for p in names], [f"Entraram {g['entraram']}", f"Concluídos {g['total']}"])
        self.assertTrue(8 < legend[1].x - names[0].r < 20)
        self.assertGreater(legend[0].y, max(p.b for p in inside if p.text == g["colunas"][0]["rotulo"]))

    def test_o_que_esta_parado(self):
        r = report()
        g = self.chart(r, "parado")
        self.assertGreater(g["n"], len(g["parados"]))
        inside, (card,) = self.only(r, "parado")
        sides = [p for p in inside if " · há " in p.text]
        self.assertEqual([p.text for p in sides], [f"{x['onde']} · há {x['ha']}" for x in g["parados"]])
        for x, side in zip(g["parados"], sides):
            self.assertAlmostEqual(side.r, card.r - 12, 3)
            name = next(p for p in inside if p.kind == "text" and p.base == side.base and p is not side)
            self.assertTrue(x["nome"].startswith(name.text.rstrip("…")) and name.r + 4 < side.x)
            line = min((p for p in inside if p.kind == "row" and p.y > side.base), key=lambda p: p.y)
            self.assertTrue(line.y == line.b and abs(line.x - name.x) < 0.01 and abs(line.r - side.r) < 0.01)
        more = next(p for p in inside if p.text == f"e mais {g['n'] - len(g['parados'])}")
        self.assertGreater(more.y, max(p.y for p in inside if p.kind == "row"))

    def test_o_grafico_que_ainda_espera(self):
        d = R.clear_data({"titulos": [{"id": "t00000001", "tipo": "filme", "nome": "Cidade Sol", "criado": ago(400)}]})
        r = REL.data(d, "mes", today=TODAY)
        for ks in (["fila"], ["fila", "episodios"]):  # na folha inteira, uma linha; em meia folha, duas
            inside, cards = self.only(r, *ks)
            for k, card in zip(ks, cards):
                words = [p for p in inside if p.size == 8.5 and fits(p, card)]
                self.assertEqual((" ".join(p.text for p in words), len(words)), (self.chart(r, k)["vazio"], len(ks)))
                self.assertTrue(card.b - words[-1].b >= 4)


class Lists(Measured):
    def test_o_aviso_dos_jogos_sem_plataforma(self):
        r = report()
        inside, (card,) = self.only(r, "sem_plataforma")
        self.assertEqual((card.x, round(card.r, 2)), (LEFT, round(RIGHT, 2)))
        self.assertEqual(inside[0].text, r["alertas"][0]["texto"])
        self.assertTrue(2 <= inside[0].y - card.y <= 14 and 2 <= card.b - inside[-1].b <= 14)
        few = REL.data(R.clear_data({"titulos": [{"id": "t00000001", "tipo": "jogo", "nome": "Jogo Coral", "criado": ago(3), "plataformas": ["PC", "Switch"]}]}), today=TODAY)
        self.assertEqual([p.text for p in self.only(few, "sem_plataforma")[0]], ["1 jogo sem plataforma: diga na ficha onde a casa joga.", "Jogo Coral."])

    def test_os_itens_nas_colunas(self):
        r = report()
        hidden = ["resumo", "sem_plataforma", *(g["k"] for g in r["graficos"])]
        for s in r["itens"]:
            all_items = drawn(r, hidden_items=[*hidden, *("itens_" + k for k in R.KINDS if k != s["tipo"])])
            self.measure(all_items)
            heads = [[p for p in all_items if p.page == n and p.text in ("TÍTULO", "ANO", "SITUAÇÃO", "DESDE")] for n in sorted({p.page for p in all_items})]
            self.assertTrue(all(len(h) == 4 and len({p.base for p in h}) == 1 for h in heads), "as colunas de novo em cada página")
            title, year, status, since = heads[0]
            self.assertTrue(title.x == LEFT and abs(since.r - RIGHT) < 0.01)
            dates = [p for p in all_items if p.kind == "text" and p.size == 9 and p.text.count("/") == 2 and "·" not in p.text]
            self.assertEqual([p.text for p in dates], [t["data"] for t in s["titulos"]])
            for t, day in zip(s["titulos"], dates):
                row = [p for p in all_items if p.kind == "text" and p.page == day.page and abs(p.base - day.base) < 0.01]
                name, *middle = row[:-1]
                self.assertTrue(t["nome"].startswith(name.text) and name.x == LEFT and abs(day.r - RIGHT) < 0.01)
                self.assertEqual([(p.x, p.text) for p in middle], [*([(year.x, str(t["ano"]))] if t["ano"] else []), (status.x, t["situacao"] + (f" · {t['ep']}" if t["ep"] else ""))])
                self.assertLess(name.r + 4, year.x)
                line = min((p for p in all_items if p.kind == "row" and p.page == day.page and p.y > day.base), key=lambda p: p.y)
                mine = [p for p in all_items if p.page == day.page and day.y - 3 <= p.y < line.y and p.kind != "row"]
                self.assertTrue((line.x, round(line.r, 2), line.y) == (LEFT, round(RIGHT, 2), line.b) and 2 <= line.y - max(p.b for p in mine) <= 14, "a linha embaixo do que é do título")
                if t["categoria"]:
                    dot, words = next(p for p in mine if p.kind == "rect"), next(p for p in mine if p.text == t["categoria"])
                    self.assertTrue(dot.x == LEFT and 2 < words.x - dot.r < 8 and abs((dot.y + dot.b) / 2 - (words.y + words.b) / 2) < 1.5, "a cor ao lado do nome da categoria")
            big = [p for p in all_items if p.kind == "text" and p.size == 14]
            self.assertEqual([p.text for p in big], [s["nome"]] + [s["nome"] + " (continuação)"] * (len(heads) - 1))
            for p, h in zip(big, heads):
                icon = next(i for i in all_items if i.kind == "icon" and i.page == p.page and abs(i.x - LEFT) < 0.01)
                count = next(c for c in all_items if c.page == p.page and c.text == REL.plural(len(s["titulos"]), "título", "títulos") and abs(c.r - RIGHT) < 0.01)
                line = min((q for q in all_items if q.kind == "row" and q.page == p.page), key=lambda q: q.y)
                self.assertTrue(icon.r < p.x < icon.r + 12 and icon.y < p.base < icon.b and count.base == p.base)
                self.assertTrue(line.y == line.b and line.x == LEFT and abs(line.r - RIGHT) < 0.01 and max(icon.b, p.b) < line.y < h[0].y)


if __name__ == "__main__":
    unittest.main()
