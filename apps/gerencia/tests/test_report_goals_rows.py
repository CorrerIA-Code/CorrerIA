"""O Relatório das oportunidades linha por linha: o que cada uma diz, na tela e no PDF, e o PDF medido. Casa inventada, hoje 06/12/2026."""
import functools
import re
import unittest
from datetime import date, datetime
from unittest import mock

from tests.base import import_server
from tests.pdf_measure import Measured, drawn, fits
from tests.test_report_goals import NOTHING, home
S = import_server()
from reports import common, opportunities  # noqa: E402
from services.chosen_cards import REL_CARDS  # noqa: E402
from shared import pdf  # noqa: E402

TODAY, NOW = date(2026, 12, 6), datetime(2026, 12, 6, 9, 5)
LONG = "um nome comprido que não cabe na coluna e tem de ser cortado antes de chegar à coluna do lado, com reticências no fim da linha"


def report(d=None, ins=None, show="tudo"):
    if d is None:
        d, ins = home(TODAY)
    return opportunities.ob_report_data(d, show, NOW, ins if ins is not None else NOTHING)


def rows(r, section):
    return next(s for s in r["secoes"] if s["id"] == section)["linhas"]


def offer(name, value, group="pos", **more):
    return {"id": name, "nome": name, "indexador": {"pos": "cdi_pct", "pre": "pre"}[group], "taxa": value, "eq": {"grupo": group, "valor": value}, "meus": None, "passa": "", **more}


class TheRows(unittest.TestCase):
    def test_the_benefits(self):
        d, ins = home(TODAY)
        d["beneficios"][1]["usos"][0]["qtd"] = 50  # todo usado
        d["beneficios"].append({"id": "x5", "nome": "Lavagem", "tipo": "contagem", "total": 1, "renova": "ano", "desde": "2026-01-01", "usos": []})
        d["beneficios"].append({"id": "x6", "nome": "Zerado", "tipo": "contagem", "total": 0, "renova": "ano", "desde": "2026-01-01", "usos": []})
        r = report(d, ins)
        got = {l["nome"]: (l["sub"], l["c1"], l["valor"], l["valor_sub"], l["pct"]) for l in rows(r, "beneficios")}
        self.assertEqual(got, {
            "Crédito no app de corrida": ("", "Banco Sol · Ana · Black", "acabou", "de R$ 50", 100), "Frete grátis": ("Entregas sem frete nas lojas do clube.", "Clube Lua", "Vantagem", "", None),
            "Sala VIP": ("Acesso às salas VIP dos aeroportos, com um acompanhante.", "Banco Sol · Ana · Black", "restam 3", "de 4", 25),
            "Lavagem": ("", "Sem origem", "restam 1", "de 1", 0), "Zerado": ("", "Sem origem", "acabou", "de 0", None)})
        self.assertNotIn("Saldo para usar", dict(r["resumo"]), "não sobrou nada do crédito")

    def test_one_or_two(self):
        d = S.empty()
        d["beneficios"] = [{"id": "a", "nome": "Frete", "tipo": "vantagem", "renova": "nunca"}, {"id": "v", "nome": "Velho", "tipo": "saldo", "total": 9, "renova": "nunca", "validade": "2026-12-01"}]
        d["metas"] = [{"id": "m", "tipo": "investido", "valor": 10, "ganha": "Nível"}]
        ins = {**NOTHING, "avaliadas": [offer("CDB", 100)], "promos": [{"nome": "Cine", "preco": 9.9, "meses": 1}]}
        one = report(d, ins)
        self.assertEqual(one["contagem"], "1 benefício · 1 meta · 1 oferta de investimento · 1 promoção")
        self.assertRegex(one["notas"][0], r"^1 benefício encerrado ficou de fora: vencido,")
        self.assertEqual(next(s for s in one["secoes"] if s["id"] == "pos")["total"], "1 oferta")
        for key, more in (("beneficios", [{**x, "id": x["id"] + "2"} for x in d["beneficios"]]), ("metas", [{**d["metas"][0], "id": "m2"}])):
            d[key] = d[key] + more
        two = report(d, {**ins, "avaliadas": [offer("CDB", 100), offer("LC", 90), offer("Pré", 12, "pre")], "promos": ins["promos"] * 2})
        self.assertEqual(two["contagem"], "2 benefícios · 2 metas · 3 ofertas de investimento · 2 promoções")
        self.assertRegex(two["notas"][0], r"^2 benefícios encerrados ficaram de fora: vencidos,")
        self.assertEqual([next(s for s in two["secoes"] if s["id"] == k)["total"] for k in ("pos", "pre")], ["2 ofertas", "1 oferta"])

    def test_the_goals(self):
        d, ins = home(TODAY)
        d["metas"] += [{"id": "g3", "origem": "conta:k1", "tipo": "gasto", "valor": 1000, "ganha": "Cashback", "cartoes": ["credito"]},
                       {"id": "g4", "tipo": "investido", "valor": 100, "ganha": "Nível novo"}, {"id": "g5", "origem": "fixo:r1", "tipo": "plano", "valor": 39.9}]
        d["lancamentos"] = [{"id": f"l{m}", "tipo": "despesa", "descricao": "Mercado Sol", "valor": 600, "data": f"2026-{m}-08", "conta": "k1", "cartao": True, "pago": True} for m in ("08", "09", "10", "11")]
        got = [(l["nome"], l["sub"], l["c1"], l["valor"], l["valor_sub"], l["pct"]) for l in rows(report(d, ins), "metas")]
        self.assertEqual(got[:4], [
            ("Nível Ouro", "com R$ 50.000 investidos", "Banco Sol · Ana · Black", "faltam R$ 18.000", "tem R$ 32.000", 64),
            ("Nível Ouro", "com 30.000 milhas qualificáveis", "Voa Mais · Ana", "faltam 11.600", "tem 18.400", 61.3),
            ("Cashback", "gastando R$ 1.000 por mês no crédito", "Banco Sol · Ana · Black", "faltam R$ 400", "média R$ 600", 60),
            ("Frete grátis em tudo", "Clube Lua Mais por R$ 59,90 por mês", "Clube Lua", "+R$ 20,00 por mês", "", None)])
        self.assertIn(("Nível novo", "com R$ 100 investidos", "Sem origem", "Sem como saber", opportunities.MSG_NO_GOAL_OB["origem"], None), got)
        self.assertIn(("", "por R$ 39,90 por mês", "Clube Lua", "Já dá", "", None), got)

    def test_what_asks_less_comes_first(self):
        """Com a mesma parte feita, a que falta menos dinheiro."""
        d = S.empty()
        d["bancos"] = [{"id": "b", "nome": "Banco Sol", "contas": [{"id": "k", "pessoa": "Ana"}]}]
        d["metas"] = [{"id": n, "tipo": "investido", "origem": "conta:k", "valor": v, "ganha": n} for n, v in (("maior", 900), ("menor", 300), ("média", 600))]
        self.assertEqual([l["nome"] for l in rows(report(d), "metas")], ["menor", "média", "maior"])

    def test_the_offers(self):
        best = {"n": 1, "abaixo": 0, "melhor": {"nome": "CDB Sol", "valor": 100}}
        offers = [offer("Tesouro Selic", 100.5, indexador="selic_mais", taxa=0.1, origem="tesouro", liquidez="diaria", meus=best), offer("CDB Sol", 110, origem="pagina", fonte="Banco Sol", liquidez="diaria", condicao="para clientes novos", meus=best, passa="alvo"),
                  offer("CDB Lua", 90, origem="busca", banco="Banco Lua", fonte="guia.exemplo", liquidez="vencimento", vencimento="2028-01-10", meus=best), offer("CDB Mar", 100.1, origem="busca", banco="Banco Mar", fonte="guia.exemplo", meus=best),
                  offer("CDB Rio", 100, origem="pagina"), offer("CDB Ilha", 100.15, origem="pagina", meus=best)]
        d = S.empty()
        d["indices"] = {"cdi": 10}
        r = report(d, {**NOTHING, "avaliadas": offers, "tesouro_dia": "2026-12-04"})
        got = {l["nome"]: (l["sub"], l["c2"], l["valor"], l["valor_sub"], l["tag"]) for l in rows(r, "pos")}
        # R$ 10.000 a 10% em um ano são R$ 1.000, e R$ 825 depois dos 17,5% de imposto: cada 1% do CDI vale R$ 8,25
        self.assertEqual(got, {"Tesouro Selic": ("Tesouro Direto", "100,5% do CDI", "+R$ 829", "R$ 4 a mais que o seu melhor", ""),
                               "CDB Sol": ("Banco Sol · liquidez diária · para clientes novos", "", "+R$ 908", "R$ 83 a mais que o seu melhor", "No alvo"),
                               "CDB Lua": ("Banco Lua · vista em guia.exemplo · vence 10/01/2028", "", "+R$ 743", "R$ 83 a menos que o seu melhor", ""),
                               "CDB Mar": ("Banco Mar · vista em guia.exemplo", "", "+R$ 826", "", ""), "CDB Rio": ("", "", "+R$ 825", "", ""), "CDB Ilha": ("", "", "+R$ 826", "R$ 1 a mais que o seu melhor", "")})
        self.assertEqual(dict(r["resumo"])["Investimentos no alvo"], "1")
        d["ajustes"]["op_simular"] = 2000
        self.assertEqual(rows(report(d, {**NOTHING, "avaliadas": offers[4:5]}), "pos")[0]["valor"], "+R$ 165", "a conta com o valor que a casa escolheu")
        self.assertIn("quanto R$ 2.000 rendem", " ".join(report(d, {**NOTHING, "avaliadas": offers[4:5]})["notas"]))

    def test_the_promotions(self):
        promos = [{"nome": "Cine", "plano": "Padrão", "preco": 9.9, "meses": 1}, {"nome": "Som", "preco": 11.9, "meses": 3, "normal": 21.9, "onde": "Loja Vento", "ate": "2026-12-15"}, {"nome": "Jogo", "preco": 5}]
        self.assertEqual([(l["sub"], l["c1"], l["c2"]) for l in rows(report(S.empty(), {**NOTHING, "promos": promos}), "promos")],
                         [("Padrão", "por 1 mês", ""), ("em Loja Vento · até 15/12/2026", "por 3 meses", "R$ 21,90 por mês"), ("", "—", "")])

    def test_what_is_read_outside(self):
        with mock.patch.object(opportunities.investment_offers, "oport_read", lambda: {"tesouro": {"dia": "2026-12-04"}}), mock.patch.object(opportunities.promotions, "promos_on", lambda d: True), \
                mock.patch.object(opportunities.promotions, "promos_state", lambda d, fire: {"promocoes": ["x"]}):
            r = opportunities.opportunity_inputs(S.empty())
        self.assertEqual((r["tesouro_dia"], r["promos"]), ("2026-12-04", ["x"]))


class ThePage(unittest.TestCase):
    def page(self, d, ins, **hidden):
        return opportunities._part_ob(opportunities.ob_report_data(d, "tudo", NOW, ins), str)

    def test_the_line_below_the_name_on_the_phone(self):
        r = {"resumo": [], "notas": [], "ordem": ["x"], "cartoes": ["x"], "vazio": "", "secoes": [{"id": "x", "titulo": "T", "ic": "gift", "total": "3", "colunas": ["a", "b", "c", "d"], "linhas": [
            {"nome": "um", "sub": "embaixo", "c1": "Ouro", "c2": "—", "valor": "1", "valor_sub": "", "pct": None}, {"nome": "dois", "sub": "", "c1": "Ouro", "c2": "amanhã", "valor": "2", "valor_sub": "", "pct": None},
            {"nome": "três", "sub": "", "c1": "", "c2": "—", "valor": "3", "valor_sub": "", "pct": None}, {"nome": "quatro", "sub": "só", "c1": "", "c2": "", "valor": "4", "valor_sub": "", "pct": None}]}]}
        cells = re.findall(r"<td>(.*?)</td><td class=c1>", opportunities._part_ob(r, str))
        self.assertEqual(cells, ["um<small>embaixo<span class=bm> · Ouro</span></small>", "dois<small><span class=bm>Ouro · amanhã</span></small>", "três", "quatro<small>só</small>"])

    def test_when_there_is_nothing_or_everything_is_hidden(self):
        empty = "Nenhum benefício nem oportunidade"
        self.assertIn(empty, self.page(S.empty(), NOTHING))
        d, ins = home(TODAY)
        self.assertNotIn(empty, self.page(d, ins))
        d["ajustes"]["relatorio_ocultos"] = list(REL_CARDS["ob"])
        hidden = self.page(d, ins)
        self.assertNotIn(empty, hidden)
        self.assertIn(opportunities.wealth.NO_CARDS, hidden)

    def test_the_dark_page_is_dark(self):
        d, ins = home(TODAY)
        css = {theme: opportunities.generate_ob_report(d, theme, part=True, inputs_data=ins).decode() for theme in ("claro", "escuro")}
        self.assertIn("--bg:var(--ha-bg-dark", css["escuro"])
        self.assertIn("--bg:var(--ha-bg-light", css["claro"])


class ThePaper(Measured):
    """O PDF: as quatro colunas, a barra do tamanho do número, a folha que continua e as notas no fim."""
    COLUMNS = (42, 314, 474)

    def paper(self, d, ins, **settings):
        d["ajustes"] |= settings
        with mock.patch.object(opportunities, "ob_report_data", functools.partial(opportunities.ob_report_data, now=NOW)):
            everything = drawn(lambda: opportunities.generate_ob_report_pdf(d, inputs_data=ins))
        body = self.measure(everything)
        self.color = next(p.color for p in everything if p.part == "top" and p.kind == "rect" and p.w == 5)
        end = everything[0].sheet[1] - 62  # onde o corpo acaba: só as notas passam, até a linha do pé
        self.assertEqual([p.text or p.kind for p in body if p.b > end and not (p.kind == "text" and p.size == 8 and not p.bold)], [])
        for band in (p for p in body if p.kind == "rect" and p.h == 19):
            self.assertTrue(any(p.kind == "text" and p.size == 9.5 and p.page == band.page and 0 < p.y - band.b < 12 for p in body), "embaixo dos nomes das colunas há uma linha")
        for t in (p for p in body if p.kind == "text"):
            on = [b for b in body if b.kind == "rect" and not b.border and b.h == 19 and b.page == t.page and b.x <= t.x and t.y < b.b and b.y < t.b]
            self.assertTrue(all(t.y >= b.y + 2 and t.b <= b.b - 2 for b in on), f"o nome da coluna no meio da faixa: {t.text}")
            self.assertEqual(bool(on), t.size == 8 and t.bold, f"na faixa, só os nomes das colunas: {t.text}")
        return body

    def house(self, n=0):
        d, ins = home(TODAY)
        for k in range(n):
            d["beneficios"].append({"id": f"y{k}", "nome": f"Vale {chr(97 + k // 26)}{chr(97 + k % 26)}" + (" " + LONG if k % 3 == 0 else ""), "origem": "conta:k1" if k % 2 else "", "tipo": ("saldo", "contagem", "vantagem")[k % 3],
                                    "total": 40, "renova": "ano", "desde": "2026-01-01", "usos": [{"id": f"w{k}", "data": "2026-06-01", "qtd": k % 40}] if k % 3 != 2 else [], "descricao": LONG * 2 if k % 4 == 0 else ""})
        ins["avaliadas"][0] |= {"condicao": LONG, "passa": "alvo"}
        return d, ins

    def test_the_whole_house(self):
        body = self.paper(*self.house(30))
        right = body[0].sheet[0] - 36 - 6
        texts = [p for p in body if p.kind == "text"]
        names = [p for p in texts if p.size == 9.5 and p.align == "esquerda"]
        self.assertEqual(len(names), 3 + 30 + 1 + 4 + 5 + 2 + 1, "nenhuma linha se perde")
        for name in names:
            line = [p for p in texts if p.page == name.page and abs(p.base - name.base) < 0.01 and p is not name]
            below = [p for p in texts if p.page == name.page and p.size == 7.5 and 0 < p.base - name.base < 12]
            self.assertEqual(name.x, self.COLUMNS[0])
            for p in line + below:
                self.assertTrue(round(p.x, 2) in self.COLUMNS or abs(p.r - right) < 0.01 and p.align == "direita", f"fora da coluna: {p.text}")
            value = [p for p in line if p.align == "direita"]
            self.assertEqual((len(value), value[0].bold), (1, True))
            self.assertTrue(all(abs(p.base - name.base - 11) < 0.01 for p in below), "a linha de baixo, onze pontos abaixo")
            rule = min((p for p in body if p.kind == "row" and p.page == name.page and p.y > name.base), key=lambda p: p.y)
            self.assertTrue(all(p.b <= rule.y for p in [name, *line, *below]) and rule.y - max(p.b for p in [name, *line, *below]) < 22, name.text)
        for title in (p for p in texts if p.size == 12.5 and p.align == "esquerda"):
            self.assertEqual(title.x, 61)
            self.assertTrue(next(p for p in body if p.kind == "icon" and p.page == title.page and p.x == 36 and abs(p.y - title.base + 13) < 0.01))
            self.assertTrue(next(p for p in texts if p.size == 12.5 and p.align == "direita" and p.page == title.page and p.base == title.base and abs(p.r - right - 6) < 0.01))

    def test_the_bar_is_the_size_of_the_number(self):
        d, ins = self.house(30)
        d["beneficios"].append({"id": "pouco", "nome": "Quase nada", "tipo": "contagem", "total": 400, "renova": "ano", "desde": "2026-01-01", "usos": [{"id": "q", "data": "2026-06-01", "qtd": 2}]})
        want = {l["nome"]: l["pct"] for s in opportunities.ob_report_data(d, "tudo", NOW, ins)["secoes"] for l in s["linhas"]}
        body, seen = self.paper(d, ins), 0
        for name in (p for p in body if p.size == 9.5 and p.kind == "text" and p.align == "esquerda"):
            pct = next(v for k, v in want.items() if k.startswith(name.text.rstrip("…")))
            bars = [p for p in body if p.kind == "rect" and p.h == 5 and p.page == name.page and 0 < p.y - name.base < 24]
            if name.text.startswith("Nível Ouro"):
                continue  # são duas com o mesmo nome
            self.assertEqual([round(b.w, 1) for b in bars], [] if pct is None else [180] if pct == 0 else [180, round(max(5, 1.8 * pct), 1)], name.text)
            self.assertTrue(all(b.x == 42 for b in bars))
            seen += len(bars) > 1
        self.assertGreater(seen, 15)

    def test_every_section_wherever_it_starts(self):
        """Cinco números em duas linhas, no fim, e as seções uma depois da outra em qualquer altura da folha."""
        for n in range(0, 24):
            d, ins = self.house(n)
            body = self.paper(d, {**NOTHING, "avaliadas": ins["avaliadas"]}, relatorio_ordem=["beneficios", "milhas", "metas", "pos", "pre", "ipca", "o_resumo"])
            boxes = [p for p in body if p.kind == "rect" and p.h == 62]
            self.assertEqual((len(boxes), len({b.page for b in boxes})), (5, 1), "as duas linhas de números na mesma folha")

    def test_the_sheet_that_goes_on(self):
        """De 0 a 45 benefícios a mais: o título nunca fica sozinho, a folha nova repete as colunas, e a nota vai com a última linha."""
        for n in range(0, 46, 2):
            d, ins = self.house(n)
            body = self.paper(d, {**NOTHING}, relatorio_ordem=["beneficios", "o_resumo"], relatorio_ocultos=["milhas", "metas", "pos", "pre", "ipca", "promos", "dicas"])
            texts = [p for p in body if p.kind == "text"]
            self.assertEqual(sum(1 for p in texts if p.size == 9.5 and p.align == "esquerda"), 3 + n)
            heads = [p for p in texts if p.text == "Benefício" and p.size == 8]
            goes_on = [p for p in texts if p.text == "Benefícios (continuação)"]
            self.assertEqual(len(heads), len(goes_on) + 1)
            for p in heads:
                self.assertTrue(any(q.page == p.page and q.size == 9.5 and q.y > p.b for q in texts), "embaixo dos nomes das colunas há uma linha")
            for p in goes_on:
                self.assertEqual(p.x, 36)
                self.assertTrue(any(h.page == p.page and 0 < h.y - p.b < 20 for h in heads))
            boxes, title = [p for p in body if p.kind == "rect" and p.h == 62], next(p for p in texts if p.size == 12.5)
            last = max((p for p in body if p.kind == "row"), key=lambda p: (p.page, p.y))
            self.assertEqual((title.page, len(boxes)), (0, 4))
            if boxes[0].page == last.page:
                self.assertTrue(8 < boxes[0].y - last.y < 30, f"{n}: {boxes[0].y - last.y}")
            notes = [p for p in texts if p.size == 8 and not p.bold]
            self.assertTrue(notes and all(p.page == boxes[-1].page and p.y > boxes[-1].b for p in notes), "as notas vão com o último cartão")
            self.assertEqual([round(b.base - a.base, 2) for a, b in zip(notes, notes[1:])], [11] * (len(notes) - 1))

    def test_the_notes_go_with_the_last_row(self):
        for n in range(0, 46, 2):
            d, ins = self.house(n)
            body = self.paper(d, {**NOTHING}, relatorio_ordem=["o_resumo", "beneficios"], relatorio_ocultos=["milhas", "metas"])
            notes = [p for p in body if p.kind == "text" and p.size == 8 and not p.bold]
            last = max((p for p in body if p.kind == "text" and p.size == 9.5), key=lambda p: (p.page, p.y))
            self.assertTrue(len(notes) >= 2 and all(p.page == last.page and p.y > last.b for p in notes), n)

    def test_the_numbers_in_rows_of_four(self):
        d, ins = self.house()
        body = self.paper(d, ins)
        boxes = [p for p in body if p.kind == "rect" and p.h == 62]
        self.assertEqual(len(boxes), 7)
        for k, c in enumerate(boxes):
            self.assertAlmostEqual(c.x, 36 + k % 4 * (c.w + 10), 2)
            self.assertAlmostEqual(c.y, boxes[0].y + 74 * (k // 4), 2)
            inside = [p for p in body if p is not c and fits(p, c)]
            icon, name, value = inside
            self.assertTrue(icon.r < name.x and abs((icon.y + icon.b) / 2 - (name.y + name.b) / 2) < 3 and value.y > icon.b and abs(value.x - icon.x) < 2)
            self.assertEqual(bool(c.color), k == 0, "só o primeiro na cor do app")
        self.assertAlmostEqual(boxes[3].r, boxes[0].sheet[0] - 36, 2)
        self.assertEqual(len({tuple(round(x, 4) for x in next(p for p in body if p.kind == "icon" and fits(p, c)).color) for c in boxes}), 2)
        for got, share in ((boxes[0].border, 0.45), (boxes[0].color, 0.12), (next(p for p in body if p.kind == "icon" and fits(p, boxes[0])).color, 0.24), (next(p for p in body if p.kind == "icon" and fits(p, boxes[1])).color, 0.14)):
            for a, b in zip(got, self.color, strict=True):
                self.assertAlmostEqual(a, 1 - share * (1 - b), 4)
        first = next(p for p in body if p.kind == "icon" and p.x == 36)
        self.assertTrue(10 < first.y - boxes[-1].b < 30, "entre os números e a primeira seção")

    def test_the_new_home_and_the_one_that_hid_everything(self):
        new = self.paper(S.empty(), NOTHING)
        self.assertEqual([p.text for p in new], ["Nenhum benefício nem oportunidade. Cadastre em Mais › Benefícios."])
        d, ins = home(TODAY)
        body = self.paper(d, ins, relatorio_ocultos=list(REL_CARDS["ob"]))
        self.assertEqual([p.text for p in body], [opportunities.wealth.NO_CARDS])
        self.assertTrue(all(132 < p.y < 150 for p in new + body), "embaixo do cartão do alto")
