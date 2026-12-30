"""OdisseIA 0.88.0, no navegador: o cartão Streamings da casa nas Opções (os do GerencIA já marcados, a pessoa manda, o aviso), o Dá para ver agora
do Filtros das Mídias e O que ver hoje só com o que está neles. A casa é inventada (Ana e Beto)."""
import unittest

from tests import test_screen as T, test_screen_ticket as I, test_screen_more as M
from tests.support import S

ANA, BETO = "person.ana", "person.beto"


def where(*signs, **more):
    return dict({"assinatura": list(signs), "gratis": [], "alugar": [], "comprar": []}, **more)


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Streamings(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    setUp = I.Ticket.setUp
    home = I.Ticket.home
    open_ = M.More.open_
    default_value = T.TestScreen.default_value

    def item_list(self, **settings):
        self.home(I.movie(1, "Rio Lua", tmdb=101, onde=where("Netflix", "MUBI")), I.movie(2, "Vale Cinza", onde=where("HBO Max")), I.movie(3, "Só para alugar", onde=where(alugar=["Netflix"])),
                  I.series(1, "Mar Alto", tmdb=202, onde=where("Univer Vídeo", gratis=["Netflix"])), I.game(1, "Ilha Azul"), I.movie(4, "Já visto", situacao="visto", onde=where("Netflix")), **settings)

    def options(self, pg):
        pg.click("[data-v=mais] >> visible=true")
        pg.click("#app [data-a=ir-config]")
        pg.click("[data-a=aba][data-v=opcoes]")
        pg.wait_for_selector("#streamings")

    MARKED = "() => [...document.querySelectorAll('#streamings .choice.on')].map(b => b.innerText.replace(/\\s+/g, ' ').trim())"

    def test_o_cartao_nas_opcoes(self):
        for width in (320, 390, 1280):
            with self.subTest(largura=width):
                self.item_list(servicos={}, servicos_gerencia=["Netflix", "HBO Max"], ser_aviso=False, ser_para=[], quem=True)
                pg = self.open_(width)
                self.options(pg)
                self.assertEqual(pg.evaluate(self.MARKED), ["Netflix GerencIA", "HBO Max GerencIA"], "os do GerencIA já vêm marcados")
                self.assertEqual(pg.locator("#streamings .choice").count(), 13, "os doze do Brasil e o Univer Vídeo, dos títulos")
                self.default_value(pg, "os Streamings da casa")
                self.assertEqual(set(pg.evaluate("() => [...document.querySelectorAll('#streamings .choice')].map(b => Math.round(b.getBoundingClientRect().height))")), {50})
                pg.click("#streamings [data-v='Netflix']")
                pg.wait_for_selector("#streamings [data-v='Netflix'][aria-pressed=false]")
                pg.click("#streamings [data-v='Prime Video']")
                pg.wait_for_selector("#streamings [data-v='Prime Video'].on")
                self.assertEqual(pg.evaluate(self.MARKED), ["Prime Video", "HBO Max GerencIA"])
                self.assertEqual(S.read()["ajustes"]["servicos"], {"Netflix": False, "Prime Video": True})
                self.assertEqual(pg.locator("#streamings .sub-box").count(), 0, "o aviso desligado de início")
                pg.click("#streamings .sw")
                pg.wait_for_selector("#streamings [data-a=nov-pessoa]")
                self.assertIn("Escolha quem recebe o aviso.", pg.inner_text("#streamings"))
                pg.click("#streamings [data-a=nov-pessoa]:has-text('Ana')")
                pg.wait_for_selector("#streamings [data-a=nov-pessoa].on")
                self.assertIn("Cada pessoa recebe o que está marcado para ela.", pg.inner_text("#streamings"))
                pg.select_option("#ser-hora", "20:00")
                pg.wait_for_function("() => document.querySelector('#ser-hora').value === '20:00'")
                S.NOTICES.sent.clear()
                pg.click("#streamings [data-a=nov-testar]")
                pg.wait_for_selector("#toast:has-text('Aviso enviado')")
                self.assertIn("Dá para ver agora", S.NOTICES.sent[-1][1])
                self.default_value(pg, "o aviso dos streamings")
                a = S.read()["ajustes"]
                self.assertEqual((a["ser_aviso"], a["ser_hora"], a["ser_para"]), (True, "20:00", [ANA]))
                pg.close()

    def test_sem_nenhum_marcado_e_sem_filme_nem_serie(self):
        self.item_list(servicos={}, servicos_gerencia=[])
        pg = self.open_()
        self.options(pg)
        self.assertEqual((pg.evaluate(self.MARKED), pg.locator("#streamings .sw").count()), ([], 0), "sem nenhum marcado, nem o aviso aparece")
        pg.click("#nav [data-v=buscar]")
        pg.wait_for_selector("#resultado :is(.heading, .poster)")
        self.assertEqual(pg.locator("[data-a=filtro-set][data-k=agora]").count(), 0)
        S.change_settings({"tipos": {"filme": False, "serie": False}})
        pg = self.open_()
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=opcoes]")
        pg.wait_for_selector("#controlar")
        self.assertEqual(pg.locator("#streamings").count(), 0, "só jogos e livros: sem o cartão")

    def names(self, pg):
        return sorted(pg.evaluate("() => [...document.querySelectorAll('#resultado .t-g b, #resultado .poster-name')].map(x => x.textContent.trim())"))

    def test_o_filtro_da_para_ver_agora(self):
        for width in (320, 1280):
            with self.subTest(largura=width):
                self.item_list(servicos={"Netflix": True}, servicos_gerencia=[])
                pg = self.open_(width)
                pg.click("[data-v=buscar] >> visible=true")
                pg.wait_for_selector("#resultado :is(.heading, .poster)")
                self.assertEqual(pg.locator("#resultado :is(.heading, .poster)").count(), 6)
                pg.click("[data-k=agora][data-v='1']")
                pg.wait_for_function("() => document.querySelectorAll('#resultado :is(.heading, .poster)').length === 3")
                self.assertEqual(self.names(pg), ["Já visto", "Mar Alto", "Rio Lua"], "por assinatura ou de graça nele, nunca para alugar; o jogo fica de fora")
                self.default_value(pg, "o Filtros com o Dá para ver agora")
                pg.click("[data-a=filtros]")
                self.assertIn("Dá para ver agora", pg.inner_text(".filters-val"))
                pg.click("[data-a=filtros]")
                pg.reload()
                pg.wait_for_selector("#app .card")
                pg.click("[data-v=buscar] >> visible=true")
                pg.wait_for_function("() => document.querySelectorAll('#resultado :is(.heading, .poster)').length === 3")
                pg.click("[data-k=tipo][data-v=jogo]")
                pg.wait_for_function("() => document.querySelectorAll('#resultado :is(.heading, .poster)').length === 1")
                self.assertEqual(pg.locator("[data-k=agora]").count(), 0, "só com os jogos, o filtro sai e não vale")
                pg.click("[data-k=tipo][data-v=filme]")
                pg.click("[data-k=situacao][data-v=quero]")
                pg.wait_for_function("() => document.querySelectorAll('#resultado :is(.heading, .poster)').length === 1")
                pg.click("[data-k=agora][data-v='']")
                pg.wait_for_function("() => document.querySelectorAll('#resultado :is(.heading, .poster)').length === 3")
                pg.close()

    def test_o_que_ver_hoje_so_nos_da_casa(self):
        self.item_list(servicos={"Netflix": True}, servicos_gerencia=[], quem=False)
        pg = self.open_()
        pg.click("#quero [data-a=sorteio]")
        pg.wait_for_selector(".page-sheet .lucky-name")
        seen_items = {}
        for _ in range(6):
            seen_items[pg.inner_text(".page-sheet .lucky-name")] = pg.inner_text(".page-sheet .lucky-where").strip()
            pg.click("[data-a=sorte-outro]")
        self.assertEqual(seen_items, {"Rio Lua": "Netflix", "Mar Alto": "Netflix"}, "e diz só o streaming da casa")
        pg.click("[data-a=abrir-sorteado]")
        pg.wait_for_selector(".page-sheet .where-to")
        pg.go_back()
        S.change_settings({"servicos": {"Netflix": False, "MUBI": False, "Looke": True}})
        pg = self.open_()
        pg.click("#quero [data-a=sorteio]")
        pg.wait_for_selector(".page-sheet .empty-text")
        self.assertIn("Nada do Quero ver está nos streamings da casa com essas escolhas. Mude o tempo.", pg.inner_text(".page-sheet .empty-text"))
        self.default_value(pg, "o sorteio sem nada")
        pg.click(".page-sheet [data-a=ir-config]")
        pg.wait_for_selector("#streamings")
        S.change_settings({"servicos": {"Looke": False}})
        pg = self.open_()
        pg.click("#quero [data-a=sorteio]")
        pg.wait_for_selector(".page-sheet .lucky-name")

    def test_a_ficha_mostra_todos(self):
        self.item_list(servicos={"Netflix": True})
        pg = self.open_()
        pg.click("#nav [data-v=buscar]")
        pg.click("#resultado :is(.heading, .poster):has-text('Rio Lua')")
        pg.wait_for_selector(".page-sheet .where-to")
        self.assertIn("Netflix, MUBI", pg.inner_text(".page-sheet .where-to"))


if __name__ == "__main__":
    unittest.main()
