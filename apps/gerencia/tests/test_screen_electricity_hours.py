"""A luz por horário na tela (Mais › Configurações › Integrações › Conta de luz): a chave, a distribuidora com a hora mais cara dela, a conta dos
últimos meses, se compensa e a bandeira do mês. Na prévia, os preços são de exemplo."""
import os
import unittest

import tests.test_screen_more as M
from tests.screen_base import BANKS, Screen, base

PHOTOS = os.environ.get("GE_FOTOS")


class TestElectricityBySchedule(Screen):
    did_store, did_load = M.TestIntegrations.did_store, M.TestIntegrations.did_load

    def photo(self, name):
        if PHOTOS:
            self.pg.wait_for_timeout(350)
            self.pg.locator("#energia").screenshot(path=f"{PHOTOS}/{name}.png")

    def test_a_luz_por_horario_compensa(self):
        """A chave Comparar com a luz por horário: a distribuidora (com a hora mais cara dela), a conta dos últimos meses e se compensa; e a bandeira
        do mês, sem IA."""
        recurring = {"id": "r-luz", "tipo": "despesa", "descricao": "Conta de luz", "valor": 200, "dia": 10, "inicio": "2026-01"}
        self.open_(base(bancos=BANKS, recorrencias=[recurring]), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.pg.wait_for_selector("#energia #en-fixo")
        self.did_load()
        self.assertEqual((self.account("#en-hora-de"), self.account("#en-bandeira")), (0, 0), "de início, desligada")
        self.click('#energia [data-a="en-hora"]')
        self.pg.wait_for_selector("#en-hora-de")
        self.did_store()
        self.assertEqual(self.account("#en-hora-ini"), 0, "a hora vem depois da distribuidora")
        self.assertIn("Escolha também o medidor e o preço do kWh", self.text("#energia"))
        self.pg.select_option("#en-hora-de", "EXEMPLO")
        self.pg.wait_for_selector("#en-hora-ini")
        self.assertEqual(self.js("document.querySelector('#en-hora-ini').selectedOptions[0].textContent"), "18h30 às 21h30, a da lista", "já com a hora dela")
        self.assertIn("A lista é a da ANEEL, lida em 26/12/2026: confira na sua conta de luz.", self.text("#energia"))
        self.assertEqual(self.js("document.querySelectorAll('#en-hora-ini option').length"), 14)
        self.pg.select_option("#en-sensor", "sensor.energia_da_casa")
        self.did_store()
        self.pg.fill("#en-preco", "1,00")
        self.pg.dispatch_event("#en-preco", "change")
        self.pg.wait_for_selector("#en-hora-conta")
        self.did_store()
        self.assertEqual(self.text("#en-hora-diz").replace("\xa0", " "), "Não compensa: R$ 46,80 a mais em 3 meses.")
        self.assertIn("27% na hora mais cara", self.text("#en-hora-conta"))
        speakers = [self.pg.locator(f"#en-hora-conta > div:nth-child({i})").bounding_box() for i in (1, 2)]
        self.assertEqual((round(speakers[0]["width"]), round(speakers[0]["height"])), (round(speakers[1]["width"]), round(speakers[1]["height"])))
        self.photo("luz_por_horario_nao")
        self.pg.select_option("#en-hora-ini", "1020")
        self.pg.wait_for_function("document.querySelector('#en-hora-diz').textContent.startsWith('Compensa')")
        self.did_store()
        self.assertIn("Para mudar, peça à distribuidora.", self.text("#energia"))
        self.pg.select_option("#en-hora-ini", "")
        self.pg.wait_for_function("document.querySelector('#en-hora-diz').textContent.startsWith('Não compensa')")
        self.did_store()
        # a distribuidora sem as horas: a pessoa diz
        self.pg.select_option("#en-hora-de", "OUTRA")
        self.pg.wait_for_function("document.querySelector('#en-hora-ini').value === ''")
        self.did_store()
        self.assertIn("Está na sua conta de luz ou no site da distribuidora.", self.text("#energia"))
        self.assertEqual(self.account("#en-hora-conta"), 0)
        # a bandeira do mês aparece com a Conta de luz ligada
        self.pg.select_option("#en-fixo", "r-luz")
        self.did_store()
        self.click('#energia [data-a="en-ligar"]')
        self.pg.wait_for_selector("#en-bandeira")
        self.did_store()
        self.assertEqual(self.text("#en-bandeira").replace("\xa0", " "), "Bandeira de novembro: amarela, R$ 1,89 a mais a cada 100 kWh.")
        self.photo("luz_por_horario_bandeira")
        for width in (320, 1280):
            self.pg.set_viewport_size({"width": width, "height": 900})
            self.pg.wait_for_function("w => document.documentElement.scrollWidth <= w", arg=width)
            self.photo(f"luz_por_horario_{width}")
        self.click('#energia [data-a="en-hora"]')
        self.pg.wait_for_function("!document.querySelector('#en-hora-de')")
        self.did_store()

    def test_a_tarifa_mudou_o_agora_leva_ao_cartao(self):
        recurring = {"id": "r-luz", "tipo": "despesa", "descricao": "Conta de luz", "valor": 200, "dia": 10, "inicio": "2026-01"}
        self.open_(base(bancos=BANKS, recorrencias=[recurring]), ui={"tab": "inicio"})
        self.js("(T.S.energyTariff = { nome: 'Celesc', desde: '2026-08-22' }, T.render(), 1)")
        self.pg.wait_for_selector(".avisos >> text=A tarifa da Celesc mudou")
        self.assertIn("Confira a hora mais cara na conta de luz", self.text(".avisos"))
        self.click('.avisos [data-ancora="energia"]')
        self.pg.wait_for_selector("#energia #en-fixo")
        self.did_load()
        self.click('#energia [data-a="en-hora"]')
        self.pg.wait_for_selector("#en-hora-de")
        self.did_store()
        self.pg.select_option("#en-hora-de", "EXEMPLO")
        self.pg.wait_for_selector("#en-hora-ini")
        self.did_store()
        self.js("(T.api._en.hora.mudou = '2026-08-22', T.energyAction({}), 1)")
        self.pg.wait_for_selector("#en-hour-check")
        self.assertIn("A tarifa mudou em 22/08/2026.", self.text("#en-hour-check"))
        self.photo("tarifa_mudou")
        self.click('[data-a="en-hour-checked"]')
        self.pg.wait_for_function("!document.querySelector('#en-hour-check')")
        self.assertIsNone(self.js("T.S.energyTariff"))


if __name__ == "__main__":
    unittest.main()
