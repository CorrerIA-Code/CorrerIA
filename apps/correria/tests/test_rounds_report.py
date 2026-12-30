"""Testes do relatório das rondas (dados e geração de PDF)."""
from datetime import datetime
import os
import sys
import unittest
from unittest import mock

APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app")
if APP not in sys.path:
    sys.path.insert(0, APP)

from reports import report_correria as report  # noqa: E402
from tests.pdf_reader import problems, read  # noqa: E402


class TestRoundsReport(unittest.TestCase):
    def test_dados_e_pdf(self):
        now = datetime(2026, 12, 8, 20, 0)
        hist = [
            {"ronda": "casa", "onde": "Cozinha", "em": "2026-12-06T10:00:00", "pessoa": "Ana", "perguntas": 4},
            {"ronda": "casa", "onde": "Sala", "em": "2026-12-07T18:30:00", "pessoa": "Beto", "perguntas": 3},
            {"ronda": "noite", "onde": "", "em": "2026-12-08T19:00:00", "pessoa": "Ana", "perguntas": 2},
            {"ronda": "casa", "onde": "Quarto", "em": "2026-10-01T10:00:00", "pessoa": "Ana", "perguntas": 3},
        ]
        devs_list = [
            {"id": "casa", "nome": "Ronda da casa"},
            {"id": "noite", "nome": "Ronda da noite"},
        ]
        due_date = [{"ronda": "casa", "nome": "Ronda da casa", "onde": "Quarto", "dias": 68, "prazo": 30, "atrasada": True},
                 {"ronda": "noite", "nome": "Ronda da noite", "onde": "", "dias": 0, "prazo": 1, "atrasada": False}]
        d = report.report_data(hist, devs_list, due_date, due_dates={"casa": 30, "noite": 1}, date_range="30d", now=now)
        self.assertEqual(d["resumo"]["feitas"], 3)
        self.assertEqual(d["resumo"]["atrasadas"], 1)
        self.assertEqual(d["resumo"]["em_dia"], 1)
        self.assertEqual(d["atrasadas"], [{"ronda": "casa", "nome": "Ronda da casa", "onde": "Quarto", "dias": 68, "prazo": 30}])
        self.assertEqual(d["resumo"]["comodos"], 2)
        self.assertEqual(d["resumo"]["perguntas"], 9)
        self.assertEqual(d["por_ronda"][0]["id"], "casa")
        self.assertEqual(d["por_ronda"][0]["vezes"], 2)
        self.assertEqual(len(d["por_pessoa"]), 2)

        d_night = report.report_data(hist, devs_list, due_date, date_range="30d", round_id="noite", now=now)
        self.assertEqual(d_night["resumo"]["feitas"], 1)
        self.assertEqual((d_night["resumo"]["atrasadas"], d_night["resumo"]["em_dia"], d_night["resumo"]["com_prazo"]), (0, 1, 1))

        pdf_bytes = report.generate_pdf(d, color="#FF5A4F", now=now)
        self.assertEqual(problems(pdf_bytes), [], "marcado para o leitor de tela")
        self.assertIn("H1", read(pdf_bytes).roles)
        # O título do arquivo também
        self.assertIn(b"(Relat", pdf_bytes)
        self.assertNotIn(b"rondas \\267 CorrerIA", pdf_bytes)
        self.assertTrue(pdf_bytes.startswith(b"%PDF-1.4"))
        self.assertGreater(len(pdf_bytes), 500)

    def test_1_108_cabecalho_e_pe_da_familia(self):
        """O cabeçalho dos relatórios dos apps e, no pé de cada página, a marca CorrerIA Code com o número."""
        now = datetime(2026, 12, 8, 20, 0)
        hist = [
            {"ronda": "casa", "onde": f"Cômodo {i % 9}", "em": f"2026-12-0{1 + i % 8}T10:00:00", "pessoa": "Ana" if i % 2 else "Beto", "perguntas": 2}
            for i in range(90)
        ]
        devs_list = [{"id": "casa", "nome": "Ronda da casa"}]
        d = report.report_data(hist, devs_list, [], date_range="30d", now=now)
        texts, polygons = [], []
        orig_text, orig_pol = report.pdf.Document.text, report.pdf.Document.polygon

        def text(doc, x, y, s, *a, **k):
            texts.append((len(doc.pages), s))
            return orig_text(doc, x, y, s, *a, **k)

        def polygon(doc, point_list, *a, **k):
            polygons.append(len(point_list))
            return orig_pol(doc, point_list, *a, **k)

        report.pdf.Document.text, report.pdf.Document.polygon = text, polygon
        try:
            report.generate_pdf(d, color="#2F6FED", now=now)
        finally:
            report.pdf.Document.text, report.pdf.Document.polygon = orig_text, orig_pol
        so = [s for _, s in texts]
        self.assertIn("Relatório", so)
        self.assertIn("Correr", so)
        self.assertIn("IA", so)
        self.assertIn("· os módulos na Conversa, no WhatsApp e em outras IAs", so)
        with mock.patch.object(report.pdf.Document, "text", text):
            texts.clear()
            report.generate_pdf(d, now=now, with_ai=False)
        self.assertIn("· os módulos num lugar só", [s for _, s in texts], "sem a IA, nem a Conversa nem o WhatsApp")
        self.assertIn("90 rondas feitas · Últimos 30 dias · 09/11/2026 a 08/12/2026 · 08/12/2026 às 20:00", so)
        self.assertFalse(any("RELATÓRIO DE RONDAS" in s or s == "CorrerIA Code · CorrerIA" for s in so))
        n = so.count("DESENVOLVIMENTO DE SOFTWARES")
        self.assertGreater(n, 1)  # 90 rondas no histórico: mais de uma página, a marca em cada uma
        self.assertEqual(so.count(" Code"), n)
        # Da segunda folha em diante, a linha do alto diz de que relatório é (como nos outros apps)
        self.assertEqual([k for k, s in texts if s == "Relatório · CorrerIA"], list(range(2, n + 1)))
        self.assertIn(f"página 1 de {n}", so)
        self.assertIn(f"página {n} de {n}", so)
        # a marca: o quadrado de cantos redondos (28 pontos) e o raio (6), no cabeçalho e em cada pé
        self.assertEqual(polygons.count(28), n + 1)
        self.assertEqual(polygons.count(len(report.pdf_parts.RADIUS)), n + 1)

    def test_1_108_uma_pagina_sem_o_numero(self):
        now = datetime(2026, 12, 8, 20, 0)
        d = report.report_data([{"ronda": "casa", "onde": "Sala", "em": "2026-12-07T18:30:00", "pessoa": "Ana", "perguntas": 1}],
                                      [{"id": "casa", "nome": "Ronda da casa"}], [], date_range="30d", round_id="casa", now=now)
        texts = []
        orig = report.pdf.Document.text
        report.pdf.Document.text = lambda doc, x, y, s, *a, **k: (texts.append(s), orig(doc, x, y, s, *a, **k))[1]
        try:
            report.generate_pdf(d, now=now)
        finally:
            report.pdf.Document.text = orig
        self.assertIn("DESENVOLVIMENTO DE SOFTWARES", texts)
        self.assertTrue(any(s.startswith("Ronda da casa · 1 ronda feita · ") for s in texts))
        self.assertFalse(any(s.startswith("página ") for s in texts))

    def test_1_159_os_periodos(self):
        """Os nomes da família, com as datas de cada um; e o Outro, com as duas datas escolhidas."""
        def f(key, day=datetime(2026, 12, 23, 23, 30), **k):
            ini, end, text = report.range_period(key, day, **k)
            return ini and ini.isoformat(), end.isoformat(), text

        self.assertEqual(list(report.DATE_RANGES.values()), ["Últimos 7 dias", "Este mês", "Mês passado", "Últimos 30 dias", "Últimos 3 meses", "Tudo"])
        self.assertEqual(f("7d"), ("2026-12-17", "2026-12-23", "Últimos 7 dias · 17/12/2026 a 23/12/2026"))
        self.assertEqual(f("mes"), ("2026-12-01", "2026-12-23", "Este mês · 01/12/2026 a 23/12/2026"))
        self.assertEqual(f("mes", datetime(2027, 1, 1, 8)), ("2027-01-01", "2027-01-01", "Este mês · 01/01/2027"), "um dia só: uma data")
        self.assertEqual(f("mes-passado"), ("2026-11-01", "2026-11-30", "Mês passado · 01/11/2026 a 30/11/2026"))
        self.assertEqual(f("mes-passado", datetime(2027, 1, 31, 8)), ("2026-12-01", "2026-12-31", "Mês passado · 01/12/2026 a 31/12/2026"), "na virada do ano")
        self.assertEqual(f("30d"), ("2026-11-24", "2026-12-23", "Últimos 30 dias · 24/11/2026 a 23/12/2026"))
        self.assertEqual(f("90d"), ("2026-09-25", "2026-12-23", "Últimos 3 meses · 25/09/2026 a 23/12/2026"))
        self.assertEqual(f("tudo"), (None, "2026-12-23", "Tudo"))
        self.assertEqual(f("um que não existe"), f("30d"), "um período que não existe vale como o de início")
        self.assertEqual(f("outro", src="2024-02-29", until="2026-03-01"), ("2024-02-29", "2026-03-01", "29/02/2024 a 01/03/2026"))
        self.assertEqual(f("outro", src="2026-03-01", until="2026-03-01"), ("2026-03-01", "2026-03-01", "01/03/2026"))
        for src, until, error in (("", "", "Escolha o De e o Até"), ("2026-03-01", "", "Escolha o De e o Até"), (None, None, "Escolha o De e o Até"),
                              ("2026-02-30", "2026-03-01", "Escolha o De e o Até"), ("2026-03-02", "2026-03-01", "O De precisa ser antes do Até")):
            with self.assertRaisesRegex(ValueError, error):
                f("outro", src=src, until=until)

    def test_1_159_o_cabecalho_do_pdf_em_duas_linhas(self):
        """Com o nome do período, a linha do cabeçalho passa para a de baixo quando não cabe, e nada é cortado."""
        now = datetime(2026, 12, 23, 23, 30)

        def rows(name, **k):
            hist = [{"ronda": "casa", "onde": "Sala", "em": f"2026-12-{1 + i % 20:02d}T18:30:00", "pessoa": "Ana", "perguntas": 1} for i in range(100)]
            d = report.report_data(hist, [{"id": "casa", "nome": name}], [], round_id="casa", now=now, **k)
            gas_stations, orig = [], report.pdf.Document.text
            report.pdf.Document.text = lambda doc, x, y, s, *a, **kk: (gas_stations.append((len(doc.pages), y, s)), orig(doc, x, y, s, *a, **kk))[1]
            try:
                report.generate_pdf(d, now=now)
            finally:
                report.pdf.Document.text = orig
            title = next(y for page_no, y, s in gas_stations if page_no == 1 and s == "Relatório")
            return [(y, s) for page_no, y, s in gas_stations if page_no == 1 and title < y < title + 36]  # o que há entre o título e o fim do cartão

        is_short = rows("Ronda da casa", date_range="outro", src="2026-12-01", until="2026-12-20")
        self.assertEqual([s for _, s in is_short], ["Ronda da casa · 100 rondas feitas · 01/12/2026 a 20/12/2026 · 23/12/2026 às 23:30"])
        name = "Ronda de sábado de manhã, com as crianças e o cachorro"
        long = rows(name, date_range="30d")
        self.assertEqual([s for _, s in long], [f"{name} · 100 rondas feitas", "Últimos 30 dias · 24/11/2026 a 23/12/2026 · 23/12/2026 às 23:30"])
        self.assertGreater(long[1][0] - long[0][0], 11, "uma linha não passa por cima da outra")

    def test_1_159_o_tudo_comeca_na_primeira_ronda(self):
        """O Tudo diz o dia da primeira ronda (é com ele que o Outro abre o De); de uma ronda só, o da primeira dela."""
        now = datetime(2026, 12, 23, 9, 0)
        hist = [{"ronda": "noite", "onde": "", "em": "2025-02-03T10:00:00", "pessoa": "Ana", "perguntas": 1},
                {"ronda": "casa", "onde": "Sala", "em": "2026-01-05T10:00:00", "pessoa": "Ana", "perguntas": 1},
                {"ronda": "casa", "onde": "Sala", "em": "isto não é data", "pessoa": "Ana", "perguntas": 1}]
        devs_list = [{"id": "casa", "nome": "Ronda da casa"}, {"id": "noite", "nome": "Ronda da noite"}]
        p = lambda h, **k: report.report_data(h, devs_list, [], date_range="tudo", now=now, **k)["periodo"]
        self.assertEqual(p(hist), {"chave": "tudo", "texto": "Tudo", "de": "2025-02-03", "ate": "2026-12-23"})
        self.assertEqual(p(hist, round_id="casa")["de"], "2026-01-05")
        self.assertEqual(p([])["de"], "2026-12-23", "sem nenhuma ronda: hoje")


class TestHomeChartsInPdf(unittest.TestCase):
    """Os gráficos da casa no PDF do Relatório, os mesmos dos Gráficos (o indicadores.tela; os números inventados do tests/test_indicators.py: Ana,
    Beto, Carla, Davi, o Banco Sol)."""

    def texts(self, home):
        import tests.test_indicators as TI
        from services import indicators as I
        now = datetime(2026, 12, 14, 9, 0)
        d = report.report_data([], [{"id": "casa", "nome": "Ronda da casa"}], [], now=now)
        if home is not None:
            d["casa"] = home
        texts, icon_list = [], []
        orig_t, orig_q = report.pdf.Document.text, report.pdf.Document.board_icon
        report.pdf.Document.text = lambda doc, x, y, s, *a, **k: (texts.append((s, a[2] if len(a) > 2 else k.get("color"))), orig_t(doc, x, y, s, *a, **k))[1]
        report.pdf.Document.board_icon = lambda doc, x, y, side, svg, *a, **k: (icon_list.append(svg), orig_q(doc, x, y, side, svg, *a, **k))[1]
        try:
            pdf_bytes = report.generate_pdf(d, now=now)
        finally:
            report.pdf.Document.text, report.pdf.Document.board_icon = orig_t, orig_q
        self.assertTrue(pdf_bytes.startswith(b"%PDF-1.4"))
        return texts, icon_list, TI, I

    def test_os_cinco_como_na_tela(self):
        import tests.test_indicators as TI
        from services import indicators as I
        apps = [I.clear(TI.gerencia(), {"app": "gerencia", "nome": "GerencIA"}), I.clear(TI.cronologia(), {"app": "cronologia", "nome": "CronologIA"}),
                I.clear(TI.odisseia(), {"app": "odisseia", "nome": "OdisseIA"})]
        still_missing = [{"app": "inventario", "nome": "InventarIA", "porque": "Atualize o InventarIA para ver os números dele.", "velho": True}]
        home = I.screen({"apps": apps, "faltam": still_missing})
        self.assertEqual([g["id"] for g in home], ["saude_da_casa", "carga_por_pessoa", "o_que_piorou", "orcamento_realizado", "acaba_14_dias"])
        texts, icon_list, _, _ = self.texts(home)
        so = [s for s, _ in texts]
        color = dict(texts)
        for t in ("Gráficos da casa", "Saúde da casa", "Carga por pessoa", "O que piorou no mês", "Orçamento × realizado",
                  "O que acontece em 14 dias", "62", "de 100", "Renda comprometida", "Ana", "Beto", "Carla", "Davi", "de 62% para 70%", "Mercado",
                  "a média do gasto da casa nos 3 últimos meses", "Caixa negativo"):
            self.assertIn(t, so, t)
        self.assertFalse(any("o período e a ronda" in s for s in so), "1.137.0: sem a nota dos gráficos da casa")
        self.assertIn("3 números pedem atenção, 2 no GerencIA.", " ".join(so))
        for sentence in ("1 de 3 pede atenção", "2 de 3 pedem atenção", "Em 30 dias: 30 feitas e 120 pontos."):
            self.assertIn(sentence, so)
        self.assertNotIn("A casa está em", " ".join(so), "1.158.0: a nota vai no número grande")
        self.assertTrue(any(s.startswith("R$ 1.300 de R$ 950") for s in so), "o realizado contra a média")
        self.assertEqual(so.count("Atualize o InventarIA para ver os números dele."), 3, "o porquê na Saúde, no O que piorou e no O que acaba")
        self.assertEqual(color["de 62% para 70%"], report.pdf.rgb_color("#C62828"), "o que piorou em vermelho")
        for ic in ("activity", "users", "trending-up", "wallet", "hourglass"):
            self.assertIn(report.ICON_SET[ic], icon_list, ic)

    def test_o_vazio_e_sem_os_apps(self):
        from services import indicators as I
        home = I.screen({"apps": [{"app": "memoria", "nome": "MemorIA", "itens": [{"id": "dias_sem_escrever", "titulo": "Dias sem escrever", "valor": 2,
                                                                                    "unidade": "", "sinal": "bom", "detalhe": ""}], "mensal": []}], "faltam": []})
        texts, _, _, _ = self.texts(home)
        so = [s for s, _ in texts]
        self.assertIn("O gráfico aparece com 2 meses fechados de histórico.", " ".join(so), "o porquê, como na tela")
        texts, _, _, _ = self.texts(None)
        self.assertNotIn("Gráficos da casa", [s for s, _ in texts], "sem os apps, sem a seção")


class TestIconsInPdf(unittest.TestCase):
    """os números com o ícone num quadrado e o anel do Em dia, e cada seção com o ícone dela, os mesmos da tela."""

    def test_os_icones_e_o_anel(self):
        now = datetime(2026, 12, 8, 20, 0)
        hist = [{"ronda": "casa", "onde": "Sala", "em": "2026-12-07T18:30:00", "pessoa": "Ana", "perguntas": 3},
                {"ronda": "noite", "onde": "", "em": "2026-12-08T19:00:00", "pessoa": "Beto", "perguntas": 2}]
        devs_list = [{"id": "casa", "nome": "Ronda da casa"}, {"id": "noite", "nome": "Ronda da noite"}]
        due_date = [{"ronda": "casa", "nome": "Ronda da casa", "onde": "Quarto", "dias": 40, "prazo": 30, "atrasada": True},
                 {"ronda": "casa", "nome": "Ronda da casa", "onde": "Sala", "dias": 1, "prazo": 30, "atrasada": False}]
        d = report.report_data(hist, devs_list, due_date, due_dates={"casa": 30, "noite": 1}, date_range="30d", now=now)
        self.assertEqual((d["resumo"]["em_dia"], d["resumo"]["atrasadas"]), (1, 1))
        drawings, orig = [], report.pdf.Document.icon_name
        report.pdf.Document.icon_name = lambda doc, x, y, size, svg, *a, **k: (drawings.append(svg), orig(doc, x, y, size, svg, *a, **k))[1]
        try:
            report.generate_pdf(d, now=now)
        finally:
            report.pdf.Document.icon_name = orig
        I = report.ICON_SET
        for name in ("ronda", "alert", "check", "casa", "users", "clock"):
            self.assertIn(I[name], drawings, name)
        self.assertIn(report.ring_svg(1, 2), drawings, "o anel das rondas em dia")

    def test_em_dia_so_das_que_tem_prazo(self):
        """O Em dia contava todas as rondas, até as sem prazo e as nunca feitas (13 numa casa em que só a Ronda da casa foi feita), e o anel somava
        rondas com cômodos (13/16)."""
        now = datetime(2026, 12, 8, 20, 0)
        hist = [{"ronda": "casa", "onde": "Sala", "em": "2026-12-07T18:30:00", "pessoa": "Ana", "perguntas": 1}]
        devs_list = [{"id": "casa", "nome": "Ronda da casa"}] + [{"id": f"r{i}", "nome": f"Ronda {i}"} for i in range(12)]

        def texts(due_date):
            d = report.report_data(hist, devs_list, due_date, now=now)
            so, drawings, orig_t, orig_i = [], [], report.pdf.Document.text, report.pdf.Document.icon_name
            report.pdf.Document.text = lambda doc, x, y, s, *a, **k: (so.append(s), orig_t(doc, x, y, s, *a, **k))[1]
            report.pdf.Document.icon_name = lambda doc, x, y, size, svg, *a, **k: (drawings.append(svg), orig_i(doc, x, y, size, svg, *a, **k))[1]
            try:
                report.generate_pdf(d, now=now)
            finally:
                report.pdf.Document.text, report.pdf.Document.icon_name = orig_t, orig_i
            return d["resumo"], so, drawings
        room = lambda name, days: {"ronda": "casa", "nome": "Ronda da casa", "onde": name, "dias": days, "prazo": 30, "atrasada": days > 30}
        r, so, drawings = texts([room("Sala", 1), room("Cozinha", 2), room("Quarto", 3), room("Varanda", 41), room("Garagem", 50), room("Banheiro", 60)])
        self.assertEqual((r["em_dia"], r["com_prazo"], r["atrasadas"]), (3, 6, 3))
        for t in ("de 6 com prazo", "3/6", "precisam de atenção", "1 etapa"):
            self.assertIn(t, so)
        self.assertIn(report.ring_svg(3, 6), drawings)
        # sem nenhum prazo: nem o anel, nem o «tudo em dia»
        r, so, drawings = texts([])
        self.assertEqual((r["em_dia"], r["com_prazo"], r["atrasadas"]), (0, 0, 0))
        self.assertIn("nenhuma com prazo", so)
        self.assertIn("nenhum prazo vencido", so)
        self.assertNotIn("0/0", so)

    def test_o_titulo_da_secao_nunca_fica_sozinho_no_pe(self):
        """Com qualquer tanto de linhas em cima, o título de cada seção vai com a primeira linha dela."""
        now = datetime(2026, 12, 8, 20, 0)
        orig = report.pdf.Document.text
        for n in range(18, 32):
            hist = [{"ronda": f"r{i}", "onde": "Sala", "em": "2026-12-07T18:30:00", "pessoa": "Ana", "perguntas": 1} for i in range(n)]
            d = report.report_data(hist, [{"id": f"r{i}", "nome": f"Ronda {i}"} for i in range(n)], [], now=now)
            texts = []
            report.pdf.Document.text = lambda doc, x, y, s, *a, **k: (texts.append((len(doc.pages), s)), orig(doc, x, y, s, *a, **k))[1]
            try:
                report.generate_pdf(d, now=now)
            finally:
                report.pdf.Document.text = orig
            k = next(i for i, (_, s) in enumerate(texts) if s == "Por cômodo")
            self.assertEqual(texts[k][0], texts[k + 1][0], f"com {n} rondas, o «Por cômodo» ficou sozinho no pé da folha")

    def test_o_anel(self):
        self.assertEqual(report.ring_svg(0, 3), "")
        self.assertEqual(report.ring_svg(0, 0), "")
        self.assertEqual(report.ring_svg(3, 3), '<circle cx="12" cy="12" r="10"/>')
        self.assertIn("A10 10 0 0 1 22.000 12.000", report.ring_svg(1, 4), "um quarto: o arco pequeno até as 3 horas")
        self.assertIn(" 1 1 ", report.ring_svg(3, 4), "três quartos: o arco grande")

if __name__ == "__main__":
    unittest.main()
