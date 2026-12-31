"""Na tela: os Financiamentos em Mais, a ficha com o Antecipar quanto?, o Já antecipei e o Acertar pelo banco; o que falta sai do Patrimônio; e as
contas da tela contra as do financing.py. Valores inventados; o relógio parado em 02/11/2026."""
import os
import sys
import unittest
from datetime import date

from tests.screen_base import BANKS, Screen, base

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
from services import financing as F  # noqa: E402

PHOTOS = os.environ.get("GE_FOTOS", "")
TODAY = date(2026, 11, 2)
CAR = {"id": "fi-carro", "nome": "Carro", "tipo": "carro", "valor": 48000, "juros": 1.5, "juros_em": "mes", "vezes": 48, "primeira": "2026-01-10", "sac": False, "extras": []}
HOME = {"id": "fi-casa", "nome": "Apartamento da praia", "tipo": "casa", "valor": 240000, "juros": 10.5, "juros_em": "ano", "vezes": 240, "primeira": "2024-03-05", "sac": True, "extras": []}
INV = [{"id": "i-1", "nome": "CDB do Azul", "tipo": "cdb", "banco": "b-azul", "indexador": "cdi_pct", "taxa": 100, "valor": 60000, "liquidez": "diaria", "data_valor": "2026-11-02"}]


class Financing(Screen):
    def tearDown(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        super().tearDown()

    def photo(self, name):
        if PHOTOS:
            self.pg.wait_for_timeout(350)
            self.pg.screenshot(path=f"{PHOTOS}/ge-fi-{name}.png")

    def widths(self, name):
        for w in (320, 390, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.pg.wait_for_function("w => document.documentElement.scrollWidth <= w", arg=w)
            self.photo(f"{name}-{w}")
        self.pg.set_viewport_size({"width": 390, "height": 844})

    def home(self, *fs, is_enabled=True, **x):
        self.open_(base(bancos=BANKS, financiamentos=[dict(f, extras=list(f["extras"])) for f in fs], ajustes={"financia": is_enabled}, **x))

    def sheet(self):
        return self.sheet_text().replace("\u00a0", " ")

    def wait_levels(self, n):
        self.pg.wait_for_function("n => (window.GERENCIA_TESTE.TOP_SHEET ? 1 + window.GERENCIA_TESTE.STACK.length : 0) === n", arg=n)

    def saved_items(self):
        self.wait()
        return self.js("T.S.d.financiamentos")

    def test_desligado_nao_aparece(self):
        self.home(CAR, is_enabled=False, investimentos=INV)
        self.assertIn("60.000", self.js("document.querySelector('.scoreboard-num').getAttribute('aria-label')"))
        self.assertNotIn("Falta pagar", self.pg.inner_text("#app"))
        self.go_to("mais")
        self.assertEqual(self.account('#app .menu-row[data-v="financia"]'), 0)
        self.go_to_more("config", "opcoes")
        self.click('#op-invest .sw[data-k="financia"]')
        self.go_to_more("financia")
        self.assertIn("Carro", self.pg.inner_text("#financiamentos"))

    def test_a_lista_a_ficha_e_o_patrimonio(self):
        self.home(CAR, HOME, investimentos=INV)
        missing = F.summary(F.clear([CAR])[0], TODAY)["falta"] + F.summary(F.clear([HOME])[0], TODAY)["falta"]
        scoreboard = self.js("document.querySelector('.scoreboard').innerText").upper()
        self.assertIn("FALTA PAGAR", scoreboard)
        self.assertIn(f"{missing:,.0f}".replace(",", "."), scoreboard)
        self.widths("agora")
        self.go_to_more("financia")
        t = self.pg.inner_text("#financiamentos").replace("\u00a0", " ")
        for x in ("Carro", "Faltam 38 de 48 parcelas", "Apartamento da praia", "Faltam 208 de 240 parcelas"):
            self.assertIn(x, t)
        self.widths("lista")
        self.click('#financiamentos [data-id="fi-carro"]')
        t = self.sheet()
        for x in ("Próxima parcela", "R$ 1.410,00", "10 de novembro", "acaba em dezembro de 2029", "Corta 6 parcelas", "Antecipar vale mais.", "em CDB do Azul", "O número oficial é o do banco"):
            self.assertIn(x, t)
        self.widths("ficha")
        self.click('#sheets [data-a="fin-corta"][data-v="valor"]')
        self.assertIn("A parcela cai de R$ 1.410,00 para", self.sheet())
        self.click('#sheets [data-a="fin-valor"][data-v="quitar"]')
        self.assertIn("Quitar hoje custa R$ 40.", self.sheet())
        self.assertEqual(self.account('#sheets [data-a="fin-corta"]'), 0)
        self.click('#sheets [data-a="fin-outro"]')
        self.type_in("#loan-how-much", "250000")
        self.pg.wait_for_function("document.querySelector('#loan-answer').innerText.includes('economiza')")
        self.photo("outro")

    def test_novo(self):
        self.home()
        self.go_to_more("financia")
        self.click('#financiamentos [data-a="fin-novo"]')
        self.click('#sheets [data-a="fin-ok"]')
        t = self.sheet()
        for x in ("Diga um nome.", "Diga o valor financiado.", "Diga a taxa, de 0 a 100%.", "De 1 a 600 parcelas.", "Diga quando venceu ou vence a primeira."):
            self.assertIn(x, t)
        self.widths("novo")
        self.assertIn("SAC", t)
        self.click('#sheets [data-a="fin-tipo"][data-v="carro"]')
        self.assertIn("Price", self.sheet())
        self.click('#sheets [data-a="fin-sac"][data-v="menos"]')
        self.click('#sheets [data-a="fin-tipo"][data-v="emprestimo"]')
        self.assertIn("SAC", self.sheet(), "o que a pessoa escolheu fica")
        self.click('#sheets [data-a="fin-sac"][data-v="iguais"]')
        self.type_in("#loan-nome", "Reforma")
        self.type_in("#loan-valor", "1000000")
        self.type_in("#loan-juros", "2.5x")
        self.assertEqual(self.pg.input_value("#loan-juros"), "2,5")
        self.click('#sheets [data-a="fin-juros-em"][data-v="mes"]')
        self.type_in("#loan-vezes", "1a0")
        self.click('#sheets [data-a="dc"][data-v="2026-11-03"]')
        self.click('#sheets [data-a="fin-ok"]')
        f = self.saved_items()[0]
        self.assertEqual({k: f[k] for k in f if k != "id"}, {"nome": "Reforma", "tipo": "emprestimo", "valor": 10000, "juros": 2.5, "juros_em": "mes", "vezes": 10, "primeira": "2026-11-03", "sac": False, "extras": []})
        self.assertIn("Faltam 10 de 10 parcelas", self.sheet(), "a ficha abre no lugar")
        self.wait_levels(1)

    def test_o_adicionar(self):
        self.home(CAR)
        self.go_to_more("financia")
        self.click('#nav [data-a="novo"]')
        self.assertIn("Novo financiamento", self.sheet())
        self.js("(T.closeSheet(true), true)")
        self.go_to("inicio")
        self.click('#nav [data-a="novo"]')
        self.click('#sheets [data-a="fin-novo"]')
        self.assertIn("Valor financiado", self.sheet())

    def test_editar_e_apagar(self):
        self.home(CAR)
        self.go_to_more("financia")
        self.click('#financiamentos [data-a="fin"]')
        self.click('#sheets [data-a="fin-editar"]')
        self.wait_levels(2)
        self.assertEqual([self.pg.input_value(f"#loan-{k}") for k in ("nome", "valor", "juros", "vezes")], ["Carro", "48.000,00", "1,5", "48"])
        self.type_in("#loan-vezes", "60")
        self.click('#sheets [data-a="fin-ok"]')
        self.wait_levels(1)
        self.assertIn("de 60 parcelas", self.sheet())
        self.click('#sheets [data-a="fin-apagar"]')
        self.click('#sheets [data-a="confirmar"]')
        self.assertEqual(self.saved_items(), [])
        self.click("#toast button")
        self.assertEqual(len(self.saved_items()), 1)

    def test_ja_antecipei(self):
        self.home(CAR)
        self.go_to_more("financia")
        self.click('#financiamentos [data-a="fin"]')
        self.click('#sheets [data-a="fin-antecipei"]')
        self.assertEqual(self.pg.input_value("#loan-pago"), "5.000,00")
        self.type_in("#loan-pago", "9900000")
        self.click('#sheets [data-a="fin-extra-ok"]')
        self.assertIn("É mais do que falta: R$ 40.", self.sheet())
        self.type_in("#loan-pago", "500000")
        self.widths("antecipei")
        self.click('#sheets [data-a="fin-extra-ok"]')
        self.wait_levels(1)
        t = self.sheet()
        self.assertIn("Faltam 32 de 42 parcelas", t)
        self.assertIn("Cortou parcelas", t)
        self.widths("depois")
        self.click('#sheets [data-a="fin-extra"]')
        self.click('#sheets [data-a="fin-extra-corta"][data-v="valor"]')
        self.click('#sheets [data-a="fin-extra-ok"]')
        self.wait_levels(1)
        self.assertIn("Faltam 38 de 48 parcelas", self.sheet())
        self.assertIn("Baixou a parcela", self.sheet())
        self.click('#sheets [data-a="fin-extra"]')
        self.click('#sheets [data-a="fin-extra-apagar"]')
        self.wait_levels(1)
        self.assertEqual(self.saved_items()[0]["extras"], [])

    def test_acertar_pelo_banco(self):
        self.home(HOME)
        self.go_to_more("financia")
        self.click('#financiamentos [data-a="fin"]')
        self.click('#sheets [data-a="fin-banco"]')
        self.assertEqual(self.pg.input_value("#loan-remaining"), "208")
        self.type_in("#loan-remaining", "0")
        self.click('#sheets [data-a="fin-banco-ok"]')
        self.assertIn("Diga quanto falta.", self.sheet())
        self.assertIn("De 1 a 600 parcelas.", self.sheet())
        self.type_in("#loan-saldo", "21150000")
        self.type_in("#loan-remaining", "207")
        self.widths("banco")
        self.click('#sheets [data-a="fin-banco-ok"]')
        self.wait_levels(1)
        t = self.sheet()
        for x in ("R$ 211.500,00", "Faltam 207 de", "Acertado pelo banco em 2 de novembro."):
            self.assertIn(x, t)
        self.click('#sheets [data-a="fin-banco"]')
        self.click('#sheets [data-a="fin-banco-tirar"]')
        self.wait_levels(1)
        self.assertNotIn("banco", self.saved_items()[0])

    def test_tudo_pago(self):
        self.home(dict(CAR, vezes=3))
        self.go_to_more("financia")
        self.assertIn("Tudo pago", self.pg.inner_text("#financiamentos"))
        self.click('#financiamentos [data-a="fin"]')
        self.assertIn("Tudo pago", self.sheet())
        self.assertEqual(self.account('#sheets [data-a="fin-antecipei"]'), 0)

    def test_so_o_que_cabe(self):
        """Falta pouco: as escolhas acima do que falta saem."""
        self.home(dict(CAR, valor=3000, vezes=12))
        self.go_to_more("financia")
        self.click('#financiamentos [data-a="fin"]')
        self.assertEqual(self.account('#sheets [data-a="fin-valor"]'), 1)
        self.assertIn("Quitar hoje custa", self.sheet())

    def test_os_graficos_descontam(self):
        self.home(CAR, investimentos=INV)
        self.go_to_more("graficos")
        self.assertIn("menos o que falta dos financiamentos", self.pg.inner_text("#app"))

    def test_apagado_em_outro_aparelho(self):
        self.home(CAR)
        self.go_to_more("financia")
        self.click('#financiamentos [data-a="fin"]')
        self.js("(T.S.d.financiamentos = [], T.renderSheet(), true)")
        self.assertIn("foi apagado em outro aparelho", self.sheet())

    def test_as_contas_iguais_as_do_servidor(self):
        cases = [CAR, HOME, dict(CAR, juros=0), dict(HOME, sac=False, primeira="2025-01-31"), dict(HOME, banco={"valor": 200000, "faltam": 190, "data": "2026-10-20"}),
                 dict(HOME, banco={"valor": 200000, "faltam": 190, "data": TODAY.isoformat()}),
                 dict(CAR, extras=[{"id": "a", "data": "2026-03-01", "valor": 4000, "corta": "parcelas"}, {"id": "b", "data": "2026-08-01", "valor": 2500, "corta": "valor"}])]
        ind = {"cdi": 13.65, "selic": 13.75, "ipca": 4.58, "tr": 0.17}
        for setting in (INV, []):
            d = base(bancos=BANKS, investimentos=setting, ajustes={"financia": True}, financiamentos=[], indices=ind)
            self.use(d)
            for f in cases:
                g = F.clear([f])[0]
                for cuts in ("parcelas", "valor"):
                    for v in (1000, 25000, 9e6):
                        screen, here = self.js("[T.finSummary(a.f), T.simulateFinance(a.f, a.v, a.corta)]", {"f": g, "v": v, "corta": cuts}), F.summary(g, TODAY)
                        for k in ("falta", "faltam", "pagas", "soma", "juros", "fim"):
                            self.assertAlmostEqual(screen[0][k], here[k], places=2) if k != "fim" else self.assertEqual(screen[0][k], here[k])
                        s = F.simulate(d, g, v, cuts, TODAY)
                        self.assertEqual([screen[1][k] for k in ("menos", "quita", "melhor")], [s[k] for k in ("menos", "quita", "melhor")], (f, v, cuts))
                        for k in ("valor", "economia", "renderia", "de", "para"):
                            self.assertAlmostEqual(screen[1][k], s[k], delta=0.011, msg=(k, f, v, cuts))


if __name__ == "__main__":
    unittest.main()
