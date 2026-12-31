"""OdisseIA 0.84.0, as ideias aprovadas em 25/12 para as listas, no navegador de verdade: o Ordenar por, a parede de capas no computador, a
Situação no Alterar vários, a data em que viu, a foto do Escrever à mão e a planilha. A casa é inventada e o hoje é 24/11/2026."""
import unittest

from tests import test_screen as T, test_screen_ticket as I, test_screen_more as M
from tests.support import S
from tests.test_lists import PNG

NAMES = "() => [...document.querySelectorAll('#app .list-g :is(.t-g b, .poster-name)')].map(b => b.textContent)"
F1, F2, F3 = (I.movie(1, "Rio Lua", ano=2001, duracao=95, criado="2026-11-03T10:00:00"), I.movie(2, "Alto Mar 10", ano=1999, duracao=140, criado="2026-11-01T10:00:00"),
              I.movie(3, "Alto Mar 2", criado="2026-11-02T10:00:00"))


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Lists(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    setUp = I.Ticket.setUp
    home = I.Ticket.home
    open_ = M.More.open_
    default_value = T.TestScreen.default_value

    def go_to(self, width, screen="buscar", theme_name="dark"):
        pg = self.open_(width, theme_name)
        pg.click(f"{'#nav' if width < 1000 else '#sidebar'} [data-v={screen}]")
        pg.wait_for_selector("#app .list-g .gcard")
        return pg

    def test_ordenar_por(self):
        for width in (390, 1280):
            with self.subTest(largura=width):
                self.home(F1, F2, F3, I.series(1, "Torre", ano=2020, criado="2026-10-01T10:00:00"))
                pg = self.go_to(width)
                self.assertEqual(pg.evaluate("() => [...document.querySelectorAll('.upper-card > :is(.grouping) .grouping-l span:first-of-type')].map(x => x.textContent)"), ["Agrupar por", "Ordenar por", "Ver como"])
                self.assertEqual(pg.evaluate("() => [...document.querySelectorAll('.sort [data-a=ordenar]')].map(b => b.innerText.trim())"), ["Adicionado", "Nome", "Ano", "Duração"])
                wants = {"": ["Rio Lua", "Alto Mar 2", "Alto Mar 10", "Torre"], "data": ["Torre", "Alto Mar 10", "Alto Mar 2", "Rio Lua"], "nome": ["Alto Mar 2", "Alto Mar 10", "Rio Lua", "Torre"],
                        "ano": ["Torre", "Rio Lua", "Alto Mar 10", "Alto Mar 2"], "duracao": ["Rio Lua", "Alto Mar 10", "Alto Mar 2", "Torre"]}
                for k, order in wants.items():
                    if k:
                        pg.click(f".sort [data-v={k}]")
                    self.assertEqual(pg.evaluate(NAMES), order, k)
                pg.click(".sort [data-v=duracao]")
                self.assertEqual(pg.evaluate(NAMES), ["Alto Mar 10", "Rio Lua", "Alto Mar 2", "Torre"], "de novo no mesmo: ao contrário, e o que não tem o dado continua no fim")
                pg.click("#sort-l")
                self.assertEqual(pg.inner_text("#sort-l .grouping-val"), "· Duração, mais longos")
                self.default_value(pg, "Mídias com o Ordenar por fechado")
                pg.reload()
                pg.wait_for_selector("#app .card")
                pg.click(f"{'#nav' if width < 1000 else '#sidebar'} [data-v=buscar]")
                pg.wait_for_selector("#app .list-g .gcard")
                self.assertEqual(pg.evaluate(NAMES)[0], "Alto Mar 10", "o aparelho lembra")
                # só com as séries não há duração: volta ao Adicionado, sem esquecer a escolhida
                pg.click("#fs-tipo-serie")
                self.assertEqual(pg.evaluate("() => [...document.querySelectorAll('.sort [data-a=ordenar]')].map(b => b.dataset.v)"), ["data", "nome", "ano"])
                pg.close()

    def test_o_nome_comprido_inteiro(self):
        """O nome de um título sai inteiro, na linha de baixo quando não cabe, no Lista e no Capas do celular; as bolinhas de quem, o ano e o que vem à direita ficam no lugar."""
        twins = [f"A Volta do Farol Distante e os Segredos da Ilha das Marés Vivas, parte {x}" for x in ("um", "dois")]
        self.home(*[I.movie(i, n, ano=2001, duracao=95, quem=["person.ana", "person.beto"]) for i, n in enumerate(twins, 1)], I.movie(3, "Rio Lua", ano=1999, quem=["person.ana"]))
        rows = """() => [...document.querySelectorAll('#resultado .heading')].filter(h => h.getClientRects().length).map(h => { const b = h.querySelector('b'), r = e => e.getBoundingClientRect(), n = r(b);
          return { nome: b.textContent, cortado: b.scrollWidth > b.clientWidth + 1 || b.scrollHeight > b.clientHeight + 1, linhas: Math.round(n.height / parseFloat(getComputedStyle(b).lineHeight)),
            porCima: [...h.querySelectorAll('.people-mini, .year, small, .front-cover')].some(e => { const q = r(e); return q.width && q.left < n.right - 1 && q.right > n.left + 1 && q.top < n.bottom - 2 && q.bottom > n.top + 2; }) }; })"""
        for width, theme_name in ((320, "light"), (390, "dark"), (1280, "light")):
            for view in ("lista", "capas"):
                if view == "capas" and width > 1000:
                    continue  # no computador, o Capas é a parede
                with self.subTest(largura=width, ver=view):
                    pg = self.go_to(width, theme_name=theme_name)
                    pg.click(f".view-as [data-a=modo][data-v={view}]")
                    pg.wait_for_selector("#resultado .heading")
                    got = {x["nome"]: x for x in pg.evaluate(rows)}
                    self.assertEqual(sorted(got), sorted([*twins, "Rio Lua"]))
                    self.assertEqual([n for n, x in got.items() if x["cortado"] or x["porCima"]], [])
                    self.assertEqual(got["Rio Lua"]["linhas"], 1, "o curto continua numa linha")
                    self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), width)
                    pg.close()

    def test_nos_concluidos_pela_data(self):
        self.home(*[dict(f, situacao="visto", visto_em=v) for f, v in ((F1, "2026-11-01"), (F2, "2026-11-20"), (F3, "2026-10-01"))])
        pg = self.go_to(390, "vistos")
        pg.click("[data-a=hist][data-v=filme]")
        self.assertEqual((pg.inner_text(".sort .on"), pg.evaluate(NAMES)), ("Visto em", ["Alto Mar 10", "Rio Lua", "Alto Mar 2"]))
        pg.click(".sort .on")
        self.assertEqual(pg.evaluate(NAMES), ["Alto Mar 2", "Rio Lua", "Alto Mar 10"])
        pg.click("#sort-l")
        row = "() => [...document.querySelectorAll('.grouping-l')].map(l => [Math.round(l.getBoundingClientRect().height), (v => v ? v.scrollWidth <= v.clientWidth : true)(l.querySelector('.grouping-val'))])"
        self.assertEqual(pg.evaluate(row), [[40, True]] * 3, "fechada, o nome e o escolhido inteiros, numa linha só")
        pg.set_viewport_size({"width": 320, "height": 700})
        self.assertEqual([h for h, _ in pg.evaluate(row)], [40] * 3)

    def test_a_parede_de_capas(self):
        self.home(*[I.movie(i, f"Filme de nome comprido {i}", ano=2000 + i) for i in range(1, 12)], I.game(1, "Ilha Azul", jogando=True), I.series(1, "Mar Alto", temp=1, ep=2),
                  I.movie(20, "Já visto", situacao="visto", visto_em="2026-11-01"))
        for theme_name in ("dark", "light"):
            with self.subTest(tema=theme_name):
                pg = self.go_to(1280, theme_name=theme_name)
                self.assertEqual((pg.locator("#resultado .posters .poster").count(), pg.locator("#resultado .line-heading").count()), (14, 0))
                wid = pg.evaluate("() => [...new Set([...document.querySelectorAll('#resultado .poster-cover')].map(c => Math.round(c.getBoundingClientRect().width)))]")
                self.assertTrue(len(wid) == 1 and 138 <= wid[0] <= 180, wid)
                self.default_value(pg, "a parede de capas")
                pg.close()
        pg = self.go_to(1280)
        self.assertEqual(pg.inner_text("#resultado .poster:has-text('Já visto') .poster-status"), "Visto")
        ep = pg.locator("#resultado .poster:has-text('Mar Alto') .poster-ep")
        self.assertEqual(ep.inner_text(), "T1 E3")
        ep.click()
        pg.wait_for_selector("#resultado .poster-ep >> text=T1 E4")
        self.assertEqual(next(t for t in S.read()["titulos"] if t["tipo"] == "serie")["ep"], 3)
        pg.click("#resultado .poster:has-text('Ilha Azul') .poster-bt")
        pg.click(".page-sheet [data-a=sit][data-v=quero]")
        pg.wait_for_selector(".page-sheet", state="detached")
        self.assertFalse(next(t for t in S.read()["titulos"] if t["tipo"] == "jogo")["jogando"])
        # o Selecionar marca a capa; um tipo só de cada vez
        pg.click("[data-a=sel-comecar]")
        pg.click("#resultado .poster:has-text('Já visto') .poster-cover")
        self.assertEqual(pg.locator("#resultado .poster .brand-mark.on").count(), 1)
        self.assertTrue(pg.is_disabled("#resultado .poster:has-text('Ilha Azul') .poster-cover"))
        self.assertEqual(pg.locator("#resultado .poster-bt, #resultado .cat-tap").count(), 0)
        pg.go_back()
        pg.click("#resultado .poster:has-text('Mar Alto') .poster-cover")
        pg.wait_for_selector(".page-sheet .top-heading")
        pg.keyboard.press("Escape")
        pg.click(".view-as [data-v=lista]")
        self.assertEqual((pg.locator("#resultado .poster").count(), pg.locator("#resultado .short").count()), (0, 14))
        self.assertEqual(self.go_to(390).locator("#resultado .line-heading .front-cover").count(), 14, "no celular, as linhas com a capa, como sempre")

    def test_a_data_em_que_viu(self):
        for width in (320, 1280):
            with self.subTest(largura=width):
                self.home(dict(F1, situacao="visto", visto_em="2026-11-23"), F2)
                pg = self.go_to(width, "vistos")
                pg.click("#vistos :is(.heading, .poster-cover)")
                self.assertEqual(pg.inner_text("#watched-date"), "23/11/2026")
                pg.click("#watched-date")
                self.assertTrue(pg.is_disabled("#window .cal-d[data-v='2026-11-25']"), "nada depois de hoje")
                self.assertTrue(pg.is_disabled("#cal-after-j"))
                self.default_value(pg, "o mês na ficha")
                pg.click("#cal-before-j")
                pg.click("#cal-heading-j")
                pg.click("#window .cal-m[data-v='2026-09']")
                pg.click("#window .cal-d[data-v='2026-09-05']")
                pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('Rio Lua: visto em 05/09/2026.')")
                self.assertEqual((pg.inner_text("#watched-date"), pg.locator("#window .cal").count(), pg.evaluate("document.activeElement.id")), ("05/09/2026", 0, "watched-date"))
                pg.click("#toast .toast-a")
                pg.wait_for_selector("#watched-date >> text=23/11/2026")
                pg.close()

    def test_varios_como_vistos(self):
        for width in (390, 1280):
            with self.subTest(largura=width):
                self.home(F1, F2, dict(F3, situacao="visto", visto_em="2026-01-02"))
                pg = self.go_to(width)
                pg.click("[data-a=sel-comecar]")
                pg.click("[data-a=sel-todos]")
                pg.click("[data-a=sel-alterar]")
                self.assertEqual(pg.evaluate("() => [...document.querySelectorAll('.page-sheet .form-field > .lbl, .page-sheet .form-field > .fold-field')].map(x => x.textContent.trim().split('·')[0])")[0], "Situação", "acima da Categoria e do Quem")
                self.assertEqual(pg.evaluate("() => [...document.querySelectorAll('.page-sheet [data-a=lote-sit]')].map(x => x.textContent.trim())"), ["Manter", "Quero ver", "Visto"])
                self.assertTrue(pg.is_disabled("[data-a=lote-aplicar]"))
                pg.click(".page-sheet [data-a=lote-sit][data-v=visto]")
                self.assertEqual(pg.inner_text("#watched-date"), "24/11/2026")
                self.default_value(pg, "Alterar com a Situação")
                pg.click("[data-a=lote-aplicar]")
                pg.wait_for_selector(".page-sheet", state="detached")
                self.assertEqual({t["nome"]: t["visto_em"] for t in S.read()["titulos"]}, {"Rio Lua": "2026-11-24", "Alto Mar 10": "2026-11-24", "Alto Mar 2": "2026-01-02"}, "sem escolher a data, a de quem já era visto fica")
                pg.click("#toast .toast-a")
                pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('Desfeito')")
                self.assertEqual([t["situacao"] for t in S.read()["titulos"]].count("visto"), 1)
                pg.click("[data-a=sel-todos]")
                pg.click("[data-a=sel-alterar]")
                pg.click(".page-sheet [data-a=lote-sit][data-v=visto]")
                pg.click("#watched-date")
                pg.click("#window .cal-d[data-v='2026-11-10']")
                pg.click("[data-a=lote-aplicar]")
                pg.wait_for_selector(".page-sheet", state="detached")
                self.assertEqual({t["visto_em"] for t in S.read()["titulos"]}, {"2026-11-10"})
                pg.close()
        # sem guardar o que foi concluído, não há Situação para mudar
        self.home(F1, F2, historico=False)
        pg = self.go_to(390)
        pg.click("[data-a=sel-comecar]")
        pg.click("[data-a=sel-todos]")
        pg.click("[data-a=sel-alterar]")
        pg.wait_for_selector(".page-sheet [data-a=lote-cat], .page-sheet [data-a=lote-quem]")
        self.assertEqual(pg.locator(".page-sheet [data-a=lote-sit]").count(), 0)

    def test_a_foto_do_escrever_a_mao(self):
        for width in (390, 1280):
            with self.subTest(largura=width):
                self.home(F1)
                pg = self.open_(width)
                pg.keyboard.press("F2")
                pg.click(".page-sheet [data-a=add-mao]")
                pg.fill("#mao-nome", "Filme da casa")
                with pg.expect_file_chooser() as fc:
                    pg.click(".page-sheet [data-a=mao-foto]")
                fc.value.set_files({"name": "capa.png", "mimeType": "image/png", "buffer": PNG})
                pg.wait_for_selector(".page-sheet .manual-cover img")
                self.default_value(pg, "Escrever à mão com a foto")
                pg.click(".page-sheet [data-a=mao-salvar]")
                pg.wait_for_selector(".page-sheet .top-heading img.front-cover")
                t = S.read()["titulos"][0]
                self.assertEqual(t["capa"], t["id"] + ".jpg")
                self.assertTrue(pg.evaluate("() => document.querySelector('.page-sheet .top-heading img').getAttribute('src')").startswith(f"api/capa/{t['capa']}?v="), "a foto trocada não fica a de antes")
                pg.click(".page-sheet [data-a=mao-editar]")
                pg.click(".page-sheet [data-a=mao-sem-foto]")
                self.assertEqual(pg.locator(".page-sheet .manual-cover").count(), 0)
                pg.click(".page-sheet [data-a=mao-salvar]")
                pg.wait_for_selector(".page-sheet .top-heading span.front-cover")
                self.assertEqual(S.read()["titulos"][0]["capa"], "")
                pg.close()

    def test_a_planilha_nos_dados(self):
        self.home(F1)
        for width in (390, 1280):
            pg = self.open_(width)
            pg.click(f"{'#nav' if width < 1000 else '#sidebar'} [data-v=mais]")
            pg.click("[data-a=ir-config]")
            pg.click("[data-a=aba][data-v=dados]")
            pg.wait_for_selector("#exportar .export-line >> nth=1")
            self.assertEqual(pg.inner_text("#exportar .export-line >> nth=1 >> b"), "Planilha (Excel)")
            with pg.expect_download() as dl:
                pg.click("#exportar a:has-text('Baixar Excel')")
            self.assertEqual(dl.value.suggested_filename, "odisseia-lista-2026-11-24.xlsx")
            self.default_value(pg, "Dados")
            pg.close()


if __name__ == "__main__":
    unittest.main()
