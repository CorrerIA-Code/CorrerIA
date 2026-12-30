"""OdisseIA 0.85.0, no navegador: o Vão sair do Agora e o ingresso com os filmes, o cartão O que sai das Opções e a janela O que ver hoje (Quem,
Tempo com o Outro, Sortear outro). A casa é inventada (Ana e Beto) e o hoje é 24/11/2026."""
import datetime
import unittest
import unittest.mock as mock

from tests import test_screen as T, test_screen_ticket as I, test_screen_more as M
from tests.support import S

TODAY, ANA, BETO = I.TODAY, "person.ana", "person.beto"


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Leaving(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    setUp = I.Ticket.setUp
    home = I.Ticket.home
    says = I.Ticket.says
    open_ = M.More.open_
    default_value = T.TestScreen.default_value

    def test_vao_sair_e_o_ingresso_com_os_filmes(self):
        for width in (320, 390, 1280):
            with self.subTest(largura=width):
                self.home(I.movie(1, "Rio Lua", data=TODAY), I.movie(2, "Vale Cinza", data="2027-06-01"), I.movie(3, "Antigo", data="2001-01-01"), I.game(1, "Ilha Azul", TODAY), I.game(2, "Torre", "2026-11-25"),
                          I.movie(4, "Já visto", data=TODAY, situacao="visto"), dict(I.series(1, "Mar Alto", "2026-12-01"), ultimo={"data": TODAY, "temp": 1, "ep": 4, "nome": ""}), I.series(2, "Vento Sul", TODAY))
                pg = self.open_(width)
                pg.wait_for_selector("#saem")
                self.assertEqual(self.says(pg)[:3], ["Saem hoje", "4", "2 episódios, 1 filme e 1 jogo"])
                self.assertEqual(S.sensor_states(S.read(), datetime.date.fromisoformat(TODAY))[S.SENSOR_OUT_TODAY]["state"], 4)
                self.assertEqual(pg.inner_text("#saem .rot h2").split(), ["Vão", "sair", "4"])
                self.assertEqual(pg.evaluate("() => [...document.querySelectorAll('#saem .heading')].map(t => [t.querySelector('.t-g b').textContent, t.querySelector('.t-b small').textContent])"),
                                 [["Ilha Azul", "sai hoje"], ["Rio Lua", "sai hoje"], ["Torre", "sai amanhã"], ["Vale Cinza", "sai em 01/06/2027"]])
                self.assertEqual(pg.evaluate("() => [...document.querySelectorAll('#episodios .t-b small')].map(x => x.textContent)"), ["T1 E4 · hoje", "T1 E5 · hoje"])
                self.default_value(pg, "o Agora com o que sai")
                pg.click("#saem .heading:has-text('Vale Cinza')")
                pg.wait_for_selector(".page-sheet .top-heading")
                self.assertIn("sai em 01/06/2027", pg.inner_text(".page-sheet .top-heading .meta"))
                pg.close()
        self.home(I.movie(1, "Rio Lua", data=TODAY))
        self.assertEqual(self.says(self.open_(390))[:3], ["Sai hoje", "1", "filme"])

    def test_o_aviso_nas_opcoes(self):
        self.home(I.movie(1), quem=True)
        pg = self.open_(390)
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=opcoes]") if pg.locator("[data-a=aba][data-v=opcoes]").count() else None
        pg.wait_for_selector("#sai")
        self.assertIn("Um aviso no dia em que sai um episódio, um filme ou um jogo da lista.", pg.inner_text("#sai"))
        self.assertEqual(pg.locator("#sai .sub-box").count(), 0, "desligado de início")
        pg.click("#sai .sw")
        pg.wait_for_selector("#sai [data-a=nov-pessoa]")
        self.assertIn("Escolha quem recebe o aviso.", pg.inner_text("#sai"))
        pg.click("#sai [data-a=nov-pessoa]:has-text('Ana')")
        pg.wait_for_selector("#sai [data-a=nov-pessoa].on")
        self.assertIn("Cada pessoa recebe o que está marcado para ela.", pg.inner_text("#sai"))
        pg.select_option("#sai-hora", "18:30")
        pg.wait_for_function("() => document.querySelector('#sai-hora').value === '18:30'")
        S.NOTICES.sent.clear()
        pg.click("#sai [data-a=nov-testar]")
        pg.wait_for_selector("#toast:has-text('Aviso enviado')")
        self.assertEqual(S.NOTICES.sent[-1][0], "mobile_app_celular_da_ana")
        a = S.read()["ajustes"]
        self.assertEqual((a["sai_aviso"], a["sai_hora"], a["sai_para"]), (True, "18:30", [ANA]))
        self.default_value(pg, "as Opções com O que sai")

    def test_as_novidades_ligadas_na_largura_toda(self):
        self.home(I.movie(1), novidades=True, nov_cada=7)
        pg = self.open_(1280)
        pg.click("#sidebar [data-v=mais]")
        pg.click("#app [data-a=ir-config]")
        pg.click("[data-a=aba][data-v=opcoes]")
        pg.wait_for_selector("#novidades .choices.every")
        r = pg.evaluate("() => { const w = s => Math.round(document.querySelector(s).getBoundingClientRect().width); return [w('.cfg-grid'), w('#sai'), w('#novidades')]; }")
        self.assertEqual((r[1], r[2]), (r[0], r[0]), "cada um numa linha, sem sobrar meia tela vazia")
        self.assertEqual(set(pg.evaluate("() => [...document.querySelectorAll('#novidades .choices.every .choice')].map(b => Math.round(b.getBoundingClientRect().height))")), {50})

    def item_list(self):
        self.home(I.movie(1, "Curto", duracao=80, quem=[ANA], generos=["Drama"], ano=2020, onde={"assinatura": ["Cine Casa"]}), I.movie(2, "Comprido", duracao=190, quem=[]), I.movie(3, "Do Beto", duracao=100, quem=[BETO]),
                  I.movie(4, "Vai estrear", data="2027-01-01", quem=[]), I.series(1, "Meia Hora", quem=[ANA, BETO]), I.series(2, "Em andamento", temp=1, ep=2, quem=[]), I.movie(5, "Sem saber", quem=[ANA]), quem=True)

    def test_o_que_ver_hoje(self):
        folks = [{"id": ANA, "nome": "Ana", "usuario": "u-ana", "em_casa": True}, {"id": BETO, "nome": "Beto", "usuario": "u-beto", "em_casa": False}]
        for width in (320, 390, 1280):
            with self.subTest(largura=width), mock.patch.object(S, "people_list", return_value=folks):
                self.item_list()
                pg = self.open_(width)
                pg.click("#quero [data-a=sorteio]")
                pg.wait_for_selector(".page-sheet .lucky-name")
                name = lambda: pg.inner_text(".page-sheet .lucky-name")
                self.assertEqual(pg.evaluate("() => [...document.querySelectorAll('.page-sheet .choice.on')].map(b => b.innerText.trim())"), ["Ana", "Qualquer"], "de início, quem está em casa")
                self.default_value(pg, "O que ver hoje")
                seen_items = [name()]
                for _ in range(3):
                    pg.click("[data-a=sorte-outro]")
                    seen_items.append(name())
                self.assertEqual(sorted(seen_items), ["Comprido", "Curto", "Meia Hora", "Sem saber"], "passa por todos antes de repetir")
                pg.click("[data-a=sorte-outro]")
                self.assertNotEqual(name(), seen_items[-1])
                pg.click("[data-a=sorte-tempo][data-v='90']")
                while name() != "Curto":
                    pg.click("[data-a=sorte-outro]")
                self.assertEqual([x.strip() for x in pg.locator(".page-sheet .top-heading .meta").all_inner_texts()], ["2020 · Filme · 1h 20", "Cine Casa"])
                crooked = pg.evaluate("() => { const [i, t] = [...document.querySelector('.page-sheet .lucky-where').children].map(e => e.getBoundingClientRect()); return Math.abs((i.top + i.bottom - t.top - t.bottom) / 2); }")
                self.assertLess(crooked, 1, "a televisão no meio da linha do Cine Casa")
                pg.click("[data-a=sorte-quem]:has-text('Beto')")
                self.assertEqual(name(), "Meia Hora", "o que serve aos dois")
                self.assertEqual(pg.locator("[data-a=sorte-outro]").count(), 0, "só um: nada para sortear de novo")
                pg.click("[data-a=sorte-tempo][data-v=outro]")
                pg.fill("#lucky-min", "5")
                self.assertTrue(pg.is_visible("#lucky-error"))
                pg.fill("#lucky-min", "45")
                pg.wait_for_selector(".page-sheet .empty-text")
                self.assertFalse(pg.is_visible("#lucky-error"))
                self.assertEqual(pg.inner_text(".page-sheet .empty-text"), "Nada no Quero ver com essas escolhas. Mude o tempo ou quem vai ver.")
                self.default_value(pg, "O que ver hoje, sem nada")
                pg.fill("#lucky-min", "200")
                pg.wait_for_selector(".page-sheet .lucky-name")
                pg.click("[data-a=abrir-sorteado]")
                pg.wait_for_selector(".page-sheet [data-a=sit]")
                pg.keyboard.press("Escape")
                pg.wait_for_selector(".page-sheet .lucky-name")
                pg.close()

    def test_com_um_so_no_quero_ver_sem_o_botao(self):
        self.home(I.movie(1), I.movie(2, "Vai estrear", data="2027-01-01"))
        pg = self.open_(390)
        pg.wait_for_selector("#quero")
        self.assertEqual(pg.locator("[data-a=sorteio]").count(), 0)


if __name__ == "__main__":
    unittest.main()
