"""Os números das Opções na tela: os botões, o Outro, a faixa e o que cada um muda; e a faixa da tela é a do servidor. Dados inventados."""
import re
import unittest
from pathlib import Path

from tests.base import ROOT
from tests.screen_base import Screen, base, BANKS
from services.number_options import NUMBERS

CONFIG = {"tab": "mais", "maisTela": "config"}


class TestSameRange(unittest.TestCase):
    def test_a_faixa_da_tela_e_a_do_servidor(self):
        source = (Path(ROOT) / "web" / "components" / "number-choice.js").read_text(encoding="utf-8")
        source += (Path(ROOT) / "web" / "shared" / "number-field.js").read_text(encoding="utf-8")
        shown = {m[1]: m[2].replace('"', "'") for m in re.finditer(r"^  (\w+): \{ (.*) \},$", source, re.M)}
        shown = {k: v for k, v in shown.items() if k not in ("apagados_dias", "historico_dias", "google_pct", "fotos_livre", "ia_espera")}  # do shared, para os outros módulos
        self.assertEqual(sorted(shown), sorted(NUMBERS))
        for key, spec in NUMBERS.items():
            number = lambda name, text=shown[key]: int(re.search(rf"\b{name}: (\d+)", text)[1])  # noqa: E731
            self.assertEqual((number("start"), number("low"), number("high")), (spec.start, spec.low, spec.high), key)
            unlimited = re.search(r"unlimited: '([^']*)'", shown[key])
            self.assertEqual(unlimited[1] if unlimited else "", spec.unlimited, key)
            ready = [int(n) for n in re.search(r"ready: \[([\d, ]+)\]", shown[key])[1].split(",")]
            self.assertIn(spec.start, ready, "o padrão é um dos botões")
            self.assertTrue(all(spec.low <= n <= spec.high or (n == 0 and spec.unlimited) for n in ready), key)


class TestBankNotice(Screen):
    def test_guardar_o_aviso_sem_resposta_por(self):
        self.js("(T.api._emails = [], T.S.emails = undefined, T.S.emailsPedido = null, true)")
        self.open_(base(bancos=BANKS, ajustes={"compras": True, "compras_sensores": {}}), ui={**CONFIG, "maisAba": "integracoes"})
        self.js("T.loadEmails()")
        self.wait()
        self.assertEqual(self.texts("#compras .number-choice button"), ["7 dias", "15 dias", "30 dias", "60 dias", "Outro"])
        self.click('#compras [data-a="number-set"][data-v="30"]')
        self.assertEqual((self.data()["ajustes"]["banco_dias"], self.notice()), (30, "Guardar o aviso sem resposta por: 30 dias"))
        self.assertEqual(self.js("T.choiceText('banco_dias')"), "30 dias", "a janela dos avisos diz o prazo da casa")


OPTIONS = {**CONFIG, "maisAba": "opcoes"}


class TestOptions(Screen):
    def test_as_linhas_do_vermelho(self):
        self.open_(base(bancos=BANKS), ui=OPTIONS)
        self.assertEqual(self.account("#op-graficos .number-choice"), 0, "a dobra começa fechada")
        self.click('#op-graficos [data-v="chart-lines"]')
        self.assertEqual(self.texts("#op-graficos .number-choice button.on"), ["70%", "70%", "R$ 20", "10%"], "os de sempre")
        self.click('#op-graficos [data-a="number-set"][data-k="renda_max"][data-v="80"]')
        self.click('#op-graficos [data-a="number-other"][data-k="subiu_reais"]')
        self.fill_in('[data-number="subiu_reais"]', "150")
        self.pg.keyboard.press("Tab")
        self.wait()
        aj = self.data()["ajustes"]
        self.assertEqual((aj["renda_max"], aj["subiu_reais"], self.js("[T.GF.renda, T.GF.subiu]")), (80, 150, [80, [150, 10]]))
        self.assertIn("R$ 150 e 10%", self.js("T.leastRise()").replace("\u00a0", " "))

    def test_quantas_copias_guardar(self):
        self.open_(base(bancos=BANKS), ui={**CONFIG, "maisAba": "dados"})
        self.assertEqual(self.account("#backup .number-choice"), 0, "a linha começa fechada")
        self.click("#backup [data-more-options] > .grouping-l")
        self.click("#versoes [data-more-options] > .grouping-l")
        self.assertEqual(self.texts("#backup .number-choice button.on, #versoes .number-choice button.on"), ["7 dias", "10", "2 GB", "3"])
        self.click('#backup [data-k="backup_guardar"][data-v="0"]')
        self.click('#versoes [data-k="versoes_guardar"][data-v="30"]')
        aj = self.data()["ajustes"]
        self.assertEqual((aj["backup_guardar"], aj["versoes_guardar"], self.notice()), (0, 30, "Quantas versões guardar: 30"))
        self.js("T.persist(d => { d.ajustes.backup_auto = false; }, '')")
        self.wait()
        self.assertEqual(self.account("#backup .number-choice"), 1, "sem o sozinho, só o quantos guardar")

    def test_o_aviso_do_investimento(self):
        self.open_(base(bancos=BANKS, ajustes={"inv_aviso": True, "inv_aviso_para": ["person.ana"]}), ui=OPTIONS)
        self.assertEqual(self.texts("#op-invest .number-choice button.on"), ["7 dias"])
        self.click('#op-invest [data-a="number-set"][data-v="15"]')
        self.click('#op-invest [data-a="aviso-hora"][data-k="inv_aviso_hora"][data-v="12:00"]')
        aj = self.data()["ajustes"]
        self.assertEqual((aj["inv_aviso_dias"], aj["inv_aviso_hora"]), (15, "12:00"))
        self.js("T.persist(d => { d.ajustes.inv_aviso = false; }, '')")
        self.wait()
        self.assertEqual(self.account("#op-invest .number-choice"), 0, "desligado, o campo some")


class TestLimitWarns(Screen):
    def test_avisar_com(self):
        self.open_(base(bancos=BANKS, lancamentos=[{"id": "l", "tipo": "despesa", "descricao": "Feira", "valor": 300, "data": "2026-11-01", "categoria": "c-mercado", "pago": True}]),
                   ui={"tab": "agora"})
        self.js("T.openCategory('c-mercado')")
        self.assertEqual(self.account('.page-sheet [data-a="cat-avisa"]'), 0, "sem limite, sem o campo")
        self.fill_in("#cat-limit", "500")
        self.pg.wait_for_selector('.page-sheet [data-a="cat-avisa"]')
        self.assertEqual(self.texts('.page-sheet [data-a="cat-avisa"].on'), ["90%"])
        self.click('.page-sheet [data-a="cat-avisa"][data-v=""]')
        self.fill_in('.page-sheet [data-fc="avisa"]', "0")
        self.click('.page-sheet [data-a="cat-salvar"]')
        self.assertIn("De 1 a 100%.", self.sheet_text())
        self.fill_in('.page-sheet [data-fc="avisa"]', "60")
        self.click('.page-sheet [data-a="cat-salvar"]')
        self.wait()
        c = next(c for c in self.data()["categorias"] if c["id"] == "c-mercado")
        self.assertEqual((c["limite"], c["limite_avisa"]), (500, 60))
        self.assertEqual(self.js("T.monthLimits().map(x => x.c.id)"), ["c-mercado"], "R$ 300 de R$ 500: 60%, já avisa")
        self.js("T.openCategory('c-mercado')")
        self.click('.page-sheet [data-a="cat-avisa"][data-v="90"]')
        self.click('.page-sheet [data-a="cat-salvar"]')
        self.wait()
        self.assertNotIn("limite_avisa", next(c for c in self.data()["categorias"] if c["id"] == "c-mercado"))
        self.assertEqual(self.js("T.monthLimits().length"), 0)


class TestQuoteDays(Screen):
    def test_o_dia_de_cada_valor(self):
        self.open_(base(bancos=BANKS), ui={**CONFIG, "maisAba": "integracoes"})
        self.js("(T.S.cotacoes = { tem: true, fim: '••••1234', papeis: 2, atualizado_em: '2026-11-02T09:00:00', dias: [{ codigo: 'BOLA3', em: '2026-10-30' }, { codigo: 'CASA11', em: '' }] }, T.render(), true)")
        self.click('#cotacoes [data-a="recolher"][data-v="quote-days"]')
        self.assertEqual(self.texts("#cotacoes .email-l"), ["BOLA3\n30/10/2026", "CASA11\nSem valor"])


if __name__ == "__main__":
    unittest.main()
