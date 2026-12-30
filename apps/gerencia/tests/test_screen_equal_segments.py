"""Tela: as escolhas em botões (.seg) com os botões do mesmo tamanho, lado a lado, sem texto cortado nem passando da borda. Nas telas e nas janelas,
no celular, no celular estreito e no computador. Dados inventados (Ana, Beto, Banco Azul). Com o Outro, há grupos de cinco; os que não cabem numa
linha ficam em 3 + 2 ou 2 + 2 + 1, como o Agrupar por do Caixa, e o Tipo do lançamento, no celular, em 2 + 1: iguais em cada
linha, e toda linha cheia até a borda («sem vão no fim da linha»)."""
import unittest

from tests.screen_base import Screen, base, BANKS
from tests.test_screen_dates import INV

MEASURE_IT = """() => [...document.querySelectorAll('.seg:not(.bank-account-tabs)')].filter(s => s.offsetParent).map(s => {
  const bs = [...s.children].filter(b => b.tagName === 'BUTTON' && b.offsetParent);
  const sr = s.getBoundingClientRect(), qs = bs.map(b => b.getBoundingClientRect()), linhas = [];
  for (const q of qs) { const varias = bs.length === 3 || bs.length === 5, l = varias ? linhas.find(x => Math.abs(x[0].top - q.top) < 3) : linhas[0]; l ? l.push(q) : linhas.push([q]); }
  const mesma = l => Math.max(...l.map(q => q.width)) - Math.min(...l.map(q => q.width)) <= 1.5, fim = Math.max(...qs.map(q => q.right));
  return { onde: bs.map(b => b.textContent.replace(/\\s+/g, ' ').trim()).join(' | '),
    iguais: linhas.every(l => mesma(l) && (linhas.length < 2 || Math.max(...l.map(q => q.right)) > fim - 1.5)),
    cortados: bs.filter(b => b.scrollWidth > b.clientWidth + 1 || b.scrollHeight > b.clientHeight + 2).map(b => b.textContent.trim()),
    fora: bs.some(b => b.getBoundingClientRect().right > sr.right + 1) };
})"""


class TestEqualSecs(Screen):
    maxDiff = None

    def check(self, where):
        for s in self.pg.evaluate(MEASURE_IT):
            self.assertTrue(s["iguais"], f"{where}: {s['onde']}: os botões do mesmo tamanho")
            self.assertEqual(s["cortados"], [], f"{where}: {s['onde']}: sem texto cortado")
            self.assertFalse(s["fora"], f"{where}: {s['onde']}: dentro da borda")

    def every_one(self):
        d = base(bancos=BANKS, investimentos=[INV])
        for tab_name in ("integracoes", "dados", "aparencia", "opcoes"):
            self.open_(d, ui={"tab": "mais", "maisTela": "config", "maisAba": tab_name})
            self.check(f"Configurações › {tab_name}")
        for screen in ("bancos", "invest", "caixa", "beneficios", "graficos", "relatorio"):
            self.open_(d, ui={"tab": "mais", "maisTela": screen})
            self.check(f"Mais › {screen}")
        for tab in ("inicio", "caixa", "investimentos"):
            self.open_(d, ui={"tab": tab})
            self.check(tab)
        for open_, where in (("T.openEntry(null, { tipo: 'despesa' })", "Nova despesa"),
                            ("T.openEntry(null, { tipo: 'despesa', repete: 'mensal' })", "Novo fixo"),
                            ("T.openInvestment(null)", "Novo investimento"), ("T.openInvestment('i-cdb')", "Editar investimento"),
                            ("T.openBank('b-azul')", "Editar banco"), ("T.openBenefit(null)", "Novo benefício"),
                            ("(T.openBenefit(null), T.FBEN.origem = 'conta:k-ana', T.renderSheet())", "Novo benefício, da conta"),
                            ("(T.openBenefit(null), T.FBEN.tipo = 'milhas', T.renderSheet())", "Novo benefício, milhas"),
                            ("(T.openGoal(null), T.FMETA.tipo = 'gasto', T.renderSheet())", "Nova oportunidade")):
            self.open_(d)
            self.js(f"({open_}, true)")
            self.wait()
            self.check(where)

    def dimension(self, w, h):
        self.pg.set_viewport_size({"width": w, "height": h})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))

    def test_celular(self):
        self.every_one()

    def test_celular_estreito(self):
        self.dimension(320, 700)
        self.every_one()

    def test_computador(self):
        self.dimension(1280, 860)
        self.every_one()


if __name__ == "__main__":
    unittest.main()
