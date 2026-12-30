"""Na tela: O ano da casa, aberto pelo Mais. A resposta do servidor é de mentira (nomes e valores inventados); CORRERIA_PRINTS=<pasta> guarda as
fotos."""
import json
import unittest
from urllib.parse import parse_qs, urlparse

from tests.test_screen_read_only_connections import Screen166
from tests.test_screen_last_backup import SCREEN_LIST, HomeUpToDate

APPS = [{"app": "resolvia", "nome": "ResolvIA", "assunto": "tarefas", "ferramentas": True, "anexos": []}]


def card(app, name, n, measure_unit, **k):
    return {"app": app, "nome": name, "n": n, "unidade": measure_unit, "meses": [0] * 12, "pessoas": [], "mais": [], "dinheiro": [], "desde": "2026-01-01", **k}


def response(year, brl):
    if year < 2026:
        return {"ano": year, "antes": False, "vazios": ["MemorIA"], "faltam": [],
                "apps": [card("odisseia", "OdisseIA", 12, "títulos vistos", desde="2025-04-02", meses=[0, 0, 0, 3, 4, 5, 0, 0, 0, 0, 0, 0])]}
    return {"ano": year, "antes": True, "vazios": ["MemorIA"], "faltam": ["Atualize o InventarIA para ver o ano dele.", "O EconomIA não respondeu agora."], "apps": [
        card("resolvia", "ResolvIA", 312, "tarefas feitas", meses=[20, 18, 25, 30, 22, 28, 41, 26, 24, 27, 26, 25], campeao=["julho", 41],
               pessoas=[["Ana", 148], ["Beto", 120], ["Maria Aparecida", 44]], mais=["A lista que mais andou foi Casa, com 90 tarefas."]),
        card("odisseia", "OdisseIA", 41, "títulos vistos", meses=[2, 3, 1, 4, 2, 5, 9, 3, 2, 4, 3, 3], campeao=["julho", 9], mais=["28 filmes, 9 séries e 4 livros."]),
        card("gerencia", "GerencIA", 1240, "lançamentos", meses=[0, 0, 100, 120, 110, 130, 140, 125, 120, 135, 130, 130], campeao=["julho", 140], desde="2026-03-10",
               mais=["A maior parte dos gastos foi Mercado."], dinheiro=["Entraram R$ 84.200 e saíram R$ 71.350."] if brl else []),
        card("correria", "CorrerIA", 1, "ronda feita", meses=[0] * 11 + [1], desde="2026-12-20")]}


class Year(Screen166):
    photo, fits = HomeUpToDate.photo, HomeUpToDate.fits

    def new_one(self, wid, alt, theme_name, error=False):
        self.requests, self.error = [], error

        def year(route):
            q = {k: v[0] for k, v in parse_qs(urlparse(route.request.url).query).items()}
            self.requests.append((int(q["ano"]), q["dinheiro"]))
            if self.error:
                return route.fulfill(status=502, content_type="application/json", body=json.dumps({"erro": "Os módulos não responderam. Tente de novo."}))
            return route.fulfill(content_type="application/json", body=json.dumps(response(int(q["ano"]), q["dinheiro"] == "1")))

        def before(pg):
            pg.clock.set_fixed_time("2026-12-26T20:00:00-03:00")
            self.replace("**/api/estado", lambda e: e.update(apps=APPS))
            pg.route("**/api/ano?*", year)
        self.open_(width=wid, height=alt, before=before)
        self.pg.emulate_media(color_scheme=theme_name)
        self.pg.evaluate("document.querySelector('[data-a=\"mais\"], [data-a=\"lado-ir\"][data-v=\"mais\"]').click()")
        self.pg.click('.more-list [data-a="tela-ano"]')

    def rows(self, app):
        return self.pg.locator(f'.year-c[data-app="{app}"] .year-l li').all_inner_texts()

    def test_a_tela(self):
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                self.new_one(wid, alt, theme_name)
                self.pg.wait_for_selector(".year-c")
                self.assertEqual(self.pg.locator(".header-screen h1").inner_text().strip(), "O ano da casa")
                self.assertEqual(self.requests, [(2026, "0")], "de início, sem os valores")
                self.assertEqual(self.pg.locator(".year-n").all_inner_texts(), ["312 tarefas feitas", "41 títulos vistos", "1.240 lançamentos", "1 ronda feita"])
                self.assertEqual(self.rows("resolvia"), ["O mês campeão foi julho, com 41.", "A lista que mais andou foi Casa, com 90 tarefas.", "Ana 148 · Beto 120 · Maria Aparecida 44"])
                self.assertEqual(self.rows("gerencia")[-1], "Contado desde 10/03/2026.")
                self.assertEqual(self.pg.locator('.year-c[data-app="correria"] .year-m').count(), 0, "um mês só não vira gráfico")
                self.assertEqual(self.pg.locator("#ano-falta .lead").all_inner_texts(),
                                 ["Nada registrado em 2026: MemorIA.", "Atualize o InventarIA para ver o ano dele.", "O EconomIA não respondeu agora."])
                self.fits()
                self.photo(f"179-ano-{wid}")
                if wid == 390:
                    self.pg.screenshot(path=self.whole(f"179-ano-{wid}-inteira"), full_page=True) if self.whole("") else None
                if wid < 1000:  # no celular, os Filtros começam fechados
                    self.assertEqual(self.pg.locator(".grouping-val").inner_text(), "· 2026")
                    self.pg.click("#rel-filtros")
                self.pg.click('[data-a="ano-reais"]')
                self.pg.wait_for_function("() => document.querySelector('.year-c[data-app=\"gerencia\"]').innerText.includes('84.200')")
                self.assertEqual(self.requests[-1], (2026, "1"))
                self.fits()
                self.photo(f"179-ano-reais-{wid}")
                self.assertIn("dinheiro=1", self.pg.get_attribute(".report-tools > a.btn", "href"))
                self.pg.click('#year-which [data-v="2025"]')
                self.pg.wait_for_function("() => document.querySelectorAll('.year-c').length === 1")
                self.assertEqual(self.pg.locator("#year-which .chip").all_inner_texts(), ["2026", "2025"])
                self.assertEqual(self.pg.locator(".report-meta").inner_text(), "2025")
                self.pg.click('[data-a="ano-reais"]')
                self.fits()

    def whole(self, name):
        import os
        p = os.environ.get("CORRERIA_PRINTS")
        return os.path.join(p, name + ".png") if p else ""

    def test_sem_resposta(self):
        self.new_one(390, 844, "dark", error=True)
        self.pg.wait_for_selector('[data-a="de-novo"][data-v="ano"]')
        self.assertIn("Os módulos não responderam.", self.pg.locator("#app").inner_text())
        self.error = False
        self.pg.click('[data-a="de-novo"][data-v="ano"]')
        self.pg.wait_for_selector(".year-c")


for _n in [n for n in dir(Screen166) if n.startswith("test_")]:  # só o preparo dela; os testes rodam lá
    setattr(Year, _n, None)
del Screen166

if __name__ == "__main__":
    unittest.main()
