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
        shown = {m[1]: m[2] for m in re.finditer(r"^  (\w+): \{ (.*) \},$", source, re.M)}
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
        self.assertEqual(self.js("T.numberText('banco_dias')"), "30 dias", "a janela dos avisos diz o prazo da casa")


class TestQuoteDays(Screen):
    def test_o_dia_de_cada_valor(self):
        self.open_(base(bancos=BANKS), ui={**CONFIG, "maisAba": "integracoes"})
        self.js("(T.S.cotacoes = { tem: true, fim: '••••1234', papeis: 2, atualizado_em: '2026-11-02T09:00:00', dias: [{ codigo: 'BOLA3', em: '2026-10-30' }, { codigo: 'CASA11', em: '' }] }, T.render(), true)")
        self.click('#cotacoes [data-a="recolher"][data-v="quote-days"]')
        self.assertEqual(self.texts("#cotacoes .email-l"), ["BOLA3\n30/10/2026", "CASA11\nSem valor"])


if __name__ == "__main__":
    unittest.main()
