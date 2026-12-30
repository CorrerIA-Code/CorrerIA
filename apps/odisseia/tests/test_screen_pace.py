"""OdisseIA 0.95.0, no navegador: o Trailer na ficha, No seu ritmo e o Terminar até e Qual streaming vale este mês, em Mídias. A casa é inventada
(Ana e Beto). Com ODISSEIA_FOTOS, as capturas vão para a pasta."""
import os
import unittest
from datetime import date, timedelta

from tests import support, test_screen as T, test_screen_ticket as I, test_screen_more as M
from tests.support import S

TODAY = date(2026, 11, 24)


def where(*signs):
    return {"assinatura": list(signs), "gratis": [], "alugar": [], "comprar": []}


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Pace(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    home = I.Ticket.home
    open_ = M.More.open_
    saw = M.More.saw
    default_value = T.TestScreen.default_value

    def setUp(self):
        I.Ticket.setUp(self)
        support.pin_today(self)

    def photo(self, pg, name):
        if os.environ.get("ODISSEIA_FOTOS"):
            pg.wait_for_timeout(350)
            pg.screenshot(path=os.path.join(os.environ["ODISSEIA_FOTOS"], f"ritmo-{name}.png"))

    def item_list(self):
        self.home({"id": "t0000c001", "tipo": "livro", "nome": "O Farol Azul", "pagina": 100, "paginas": 320, "autores": ["Lia Prado"], "isbn": "9780000000001"},
                  I.series(1, "Mar Alto", tmdb=202, temporadas=[{"n": 1, "episodios": 10}], ultimo={"data": "2026-11-01", "temp": 1, "ep": 8, "nome": ""}, temp=1, ep=2, trailer="abcdefgh123", onde=where("Netflix")),
                  I.movie(1, "Rio Lua", tmdb=101, trailer="trailerPT01", onde=where("Netflix", "MUBI"), ano=2019, duracao=132, generos=["Aventura", "Drama"], sinopse="Uma família cruza o país num ônibus velho."),
                  I.movie(2, "Vale Cinza", tmdb=103, trailer="", onde=where("HBO Max")), I.movie(3, "Só no cinema", tmdb=105),
                  I.movie(4, "Já visto", tmdb=106, situacao="visto", onde=where("Netflix")), servicos={"Netflix": True, "Disney+": True}, tipos={"filme": True, "serie": True, "jogo": True, "livro": True})
        S.DATABASE.write("andamento", {"versao": 1, "dias": {"2026-11-14": {"pg": {"t0000c001": 60}, "ep": {"t0000a001": 1}}, "2026-11-20": {"pg": {"t0000c001": 40}, "ep": {"t0000a001": 10}}}})

    def info_card(self, pg, tid):
        pg.click("#nav [data-v=buscar], #lado [data-v=buscar] >> visible=true")
        pg.click(f"#resultado [data-a=abrir][data-id={tid}] >> nth=0")
        pg.wait_for_selector(".folha .topo-tit")

    def test_o_trailer_na_ficha(self):
        self.item_list()
        for width, theme_name in ((390, "dark"), (320, "light"), (1280, "light"), (1280, "dark")):
            pg = self.open_(width, theme_name)
            self.info_card(pg, "t0000f001")
            a = pg.locator(".folha .trailer a")
            self.assertEqual([a.inner_text().strip(), a.get_attribute("href"), a.get_attribute("target"), a.get_attribute("rel")],
                             ["Trailer", "https://www.youtube.com/watch?v=trailerPT01", "_blank", "noopener noreferrer"])
            self.default_value(pg, f"a ficha, {width}")
            self.photo(pg, f"trailer-{width}-{theme_name}")
            pg.click(".folha .fechar")
            pg.wait_for_selector(".folha", state="detached")
            self.info_card(pg, "t0000f002")
            self.assertEqual(pg.locator(".folha .trailer").count(), 0, "sem trailer, nada")

    def test_o_ritmo_e_o_dia_para_terminar(self):
        self.item_list()
        for width, theme_name in ((390, "light"), (320, "dark"), (1280, "dark")):
            pg = self.open_(width, theme_name)
            self.info_card(pg, "t0000c001")
            self.assertIn("No seu ritmo, acaba em 55 dias.", pg.inner_text(".folha .pag-txt"))
            pg.click("#terminar-data")
            pg.wait_for_selector(".folha .cal")
            self.assertTrue(pg.is_disabled(f".cal [data-v='{TODAY - timedelta(days=1)}']"), "ontem não vale")
            self.assertTrue(pg.is_disabled("#cal-antes-j"))
            pg.click("#cal-tit-j ~ button")
            pg.wait_for_selector(".cal [data-v='2026-12-13']")
            pg.click(".cal [data-v='2026-12-13']")
            pg.wait_for_selector("#terminar-data.on")
            field = pg.locator(".folha .campo", has=pg.locator("#terminar-data"))
            self.assertIn("São 11 páginas por dia.", field.inner_text())
            self.default_value(pg, f"o livro, {width}")
            field.scroll_into_view_if_needed()
            self.photo(pg, f"livro-{width}-{theme_name}")
            pg.click("[data-a=terminar-tirar]")
            pg.wait_for_selector("#terminar-data:not(.on)")
            self.assertEqual(S.read()["titulos"][0]["terminar"], "")
            pg.click(".folha .fechar")
            pg.wait_for_selector(".folha", state="detached")
            self.info_card(pg, "t0000a001")
            self.assertIn("No seu ritmo, fica em dia em 6 dias.", pg.inner_text(".folha .ep-info"))
            self.photo(pg, f"serie-{width}-{theme_name}")

    def test_a_pagina_nova_muda_o_ritmo_e_o_dia_que_passou(self):
        self.item_list()
        with S.LOCK:
            d = S.read()
            next(t for t in d["titulos"] if t["id"] == "t0000c001")["terminar"] = "2026-11-20"
            S.save_titles(d)
        pg = self.open_(390, "dark")
        self.info_card(pg, "t0000c001")
        self.assertIn("O dia passou, e faltam 220 páginas.", pg.inner_text(".folha"))
        pg.fill("#f-pagina", "310")
        pg.click("[data-a=pagina]")
        pg.wait_for_function("() => document.querySelector('.folha .pag-txt').innerText.includes('No seu ritmo, acaba em 1 dia.')")

    def test_qual_streaming_vale(self):
        self.item_list()
        for width, theme_name in ((390, "dark"), (320, "light"), (1280, "light"), (1280, "dark")):
            pg = self.open_(width, theme_name)
            pg.click("#nav [data-v=buscar], #lado [data-v=buscar] >> visible=true")
            self.assertIn("fechada", pg.get_attribute("#streams", "class"), "começa fechado")
            self.photo(pg, f"streams-fechado-{width}-{theme_name}")
            pg.click("#streams > .rot")
            pg.wait_for_selector("#streams:not(.fechada)")
            self.assertEqual(pg.get_attribute("#streams > .rot", "aria-expanded"), "true")
            self.assertEqual([x.replace("\n", " | ") for x in pg.locator("#streams .linha-t").all_inner_texts()],
                             ["Netflix | 2 de 4 por ver · a casa assina", "HBO Max | 1 de 4 por ver", "MUBI | 1 de 4 por ver", "Disney+ | Nada da sua lista · a casa assina"])
            self.default_value(pg, f"os streamings, {width}")
            self.photo(pg, f"streams-{width}-{theme_name}")
            pg.click("#streams [data-v=Netflix]")
            pg.wait_for_selector(".folha .linha-tit")
            self.assertEqual(pg.locator(".folha .linha-tit b").all_inner_texts(), ["Mar Alto", "Rio Lua"])
            self.photo(pg, f"stream-{width}-{theme_name}")
            pg.click(".folha .linha-tit [data-id=t0000f001]")
            pg.wait_for_selector(".folha .topo-tit")
            pg.click(".folha .fechar")
            pg.wait_for_function("() => { const t = document.querySelector('.folha-tt'); return t && t.textContent === 'Netflix'; }")  # a de baixo volta
            pg.click(".folha .fechar")
            pg.wait_for_selector(".folha", state="detached")
            pg.fill("#b-texto", "rio")
            pg.wait_for_selector("#streams", state="detached")  # procurando, só o que se procura

    def test_sem_streaming_marcado_ou_nada_por_ver_nao_aparece(self):
        self.home(I.movie(1, "Rio Lua", tmdb=101, onde=where("Netflix")))
        pg = self.open_(390)
        pg.click("#nav [data-v=buscar]")
        pg.wait_for_selector("#resultado")
        self.assertEqual(pg.locator("#streams").count(), 0)


if __name__ == "__main__":
    unittest.main()
