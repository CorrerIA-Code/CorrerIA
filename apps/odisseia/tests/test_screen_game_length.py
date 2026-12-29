"""OdisseIA 0.93.0, no navegador: o tempo do jogo na linha e na capa, o Ordenar por Duração com os jogos e Quanto tempo leva na ficha, com o que
falta. A casa é inventada."""
import os
import unittest

from tests import test_screen as T, test_screen_ticket as I, test_screen_more as M
from tests.support import S

FOTOS = os.environ.get("OD_FOTOS")
TORRE = {"h": 720, "n": 1200, "c": 2400}


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Tempo(unittest.TestCase):
    setUpClass = classmethod(T.TestTela.setUpClass.__func__)
    tearDownClass = classmethod(T.TestTela.tearDownClass.__func__)
    setUp = I.Ingresso.setUp
    casa = I.Ingresso.casa
    abrir = M.Mais.abrir
    padrao = T.TestTela.padrao
    NOMES = "() => [...document.querySelectorAll('#resultado .t-g b, #resultado .cz-nome')].map(x => x.textContent)"
    METAS = "() => Object.fromEntries([...document.querySelectorAll('#resultado .linha-tit, #resultado .cz')].map(l => [l.querySelector('.t-g b, .cz-nome').textContent, l.querySelector('small').textContent.replaceAll('\\u00a0', ' ')]))"

    def lista(self):
        self.casa(I.jogo(1, "Torre do Relógio", igdb=701, ano=2021, tempo=TORRE, plataformas=["PC", "PlayStation 5"], criado="2026-11-01T10:00:00"),
                  I.jogo(2, "Ilha dos Ventos", igdb=705, ano=2025, tempo={"h": 40}, criado="2026-11-02T10:00:00"),
                  I.jogo(3, "Vale Cinza", igdb=706, tempo={}, criado="2026-11-03T10:00:00"), I.jogo(4, "Mar Alto", igdb=707, tempo={"c": 1500}, situacao="visto", visto_em="2026-11-04", criado="2026-11-04T10:00:00"),
                  I.filme(1, "Rio Lua", duracao=95, criado="2026-10-01T10:00:00"))

    def foto(self, pg, nome):
        if FOTOS:
            pg.screenshot(path=os.path.join(FOTOS, f"tempo-{nome}.png"))

    def midias(self, pg, *como):
        pg.click("[data-v=buscar] >> visible=true")
        pg.wait_for_selector("#resultado :is(.tit, .cz)")

    def test_na_linha_e_no_ordenar(self):
        for largura, tema in ((320, "light"), (390, "dark"), (1280, "light")):
            with self.subTest(largura=largura):
                self.lista()
                pg = self.abrir(largura, tema)
                self.midias(pg)
                m = pg.evaluate(self.METAS)
                self.assertIn("cerca de 12 h", m["Torre do Relógio"])
                self.assertIn("cerca de 40 min", m["Ilha dos Ventos"])
                self.assertNotIn("cerca", m["Vale Cinza"])
                pg.click("#fs-tipo-jogo")
                pg.click(".ordenar [data-v=duracao]")
                self.assertEqual(pg.evaluate(self.NOMES), ["Ilha dos Ventos", "Torre do Relógio", "Mar Alto", "Vale Cinza"], "o mais curto primeiro; o sem tempo, no fim")
                self.padrao(pg, "Mídias com o tempo dos jogos")
                self.foto(pg, f"lista-{largura}")
                pg.close()

    def test_na_ficha(self):
        self.lista()
        ids = {t["nome"]: t["id"] for t in S.ler()["titulos"]}
        antes = S.bib_jogado
        S.bib_jogado = lambda d: {ids["Torre do Relógio"]: 300, ids["Mar Alto"]: 2000}
        self.addCleanup(setattr, S, "bib_jogado", antes)
        campo = "() => { const c = [...document.querySelectorAll('.folha .campo')].find(x => x.textContent.includes('Quanto tempo leva')); return c ? [...c.querySelectorAll('dl > div')].map(d => [...d.children].map(x => x.textContent)) : null; }"
        for largura in (320, 1280):
            pg = self.abrir(largura)
            self.midias(pg)
            for nome, quer in (("Torre do Relógio", [["Só a história", "Cerca de 12 horas"], ["Com extras", "Cerca de 20 horas"], ["Com tudo", "Cerca de 40 horas"], ["Já jogado", "5 horas · faltam cerca de 7 horas"]]),
                               ("Ilha dos Ventos", [["Só a história", "Cerca de 40 min"]]), ("Mar Alto", [["Com tudo", "Cerca de 25 horas"], ["Já jogado", "33 horas"]]), ("Vale Cinza", None)):
                pg.click(f"#resultado .linha-tit .tit:has-text('{nome}')" if pg.locator("#resultado .linha-tit").count() else f"#resultado .cz:has-text('{nome}') .cz-quadro")
                pg.wait_for_selector(".folha .topo-tit")
                self.assertEqual(pg.evaluate(campo), quer, nome)
                self.padrao(pg, "a ficha com o tempo")
                if nome == "Torre do Relógio":
                    pg.evaluate("() => [...document.querySelectorAll('.folha .campo')].find(x => x.textContent.includes('Quanto tempo leva')).scrollIntoView({ block: 'center' })")
                    self.foto(pg, f"ficha-{largura}")
                pg.go_back()
                pg.wait_for_selector(".folha", state="detached")
            pg.close()


if __name__ == "__main__":
    unittest.main()
