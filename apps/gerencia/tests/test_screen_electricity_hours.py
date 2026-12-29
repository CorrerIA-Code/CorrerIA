"""A luz por horário na tela (Mais › Configurações › Integrações › Conta de luz): a chave, a distribuidora com a hora mais cara dela, a conta dos
últimos meses, se compensa e a bandeira do mês. Na prévia, os preços são de exemplo."""
import os
import unittest

import tests.test_screen_more as M
from tests.screen_base import BANCOS, Tela, base

FOTOS = os.environ.get("GE_FOTOS")


class TestLuzPorHorario(Tela):
    guardou, carregou = M.TestIntegracoes.guardou, M.TestIntegracoes.carregou

    def foto(self, nome):
        if FOTOS:
            self.pg.wait_for_timeout(350)
            self.pg.locator("#energia").screenshot(path=f"{FOTOS}/{nome}.png")

    def test_a_luz_por_horario_compensa(self):
        """A chave Comparar com a luz por horário: a distribuidora (com a hora mais cara dela), a conta dos últimos meses e se compensa; e a bandeira
        do mês, sem IA."""
        fixo = {"id": "r-luz", "tipo": "despesa", "descricao": "Conta de luz", "valor": 200, "dia": 10, "inicio": "2026-01"}
        self.abrir(base(bancos=BANCOS, recorrencias=[fixo]), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.pg.wait_for_selector("#energia #en-fixo")
        self.carregou()
        self.assertEqual((self.conta("#en-hora-de"), self.conta("#en-bandeira")), (0, 0), "de início, desligada")
        self.clicar('#energia [data-a="en-hora"]')
        self.pg.wait_for_selector("#en-hora-de")
        self.guardou()
        self.assertEqual(self.conta("#en-hora-ini"), 0, "a hora vem depois da distribuidora")
        self.assertIn("Escolha também o medidor e o preço do kWh", self.texto("#energia"))
        self.pg.select_option("#en-hora-de", "EXEMPLO")
        self.pg.wait_for_selector("#en-hora-ini")
        self.assertEqual(self.js("document.querySelector('#en-hora-ini').selectedOptions[0].textContent"), "18h30 às 21h30", "já com a hora dela")
        self.assertEqual(self.js("document.querySelectorAll('#en-hora-ini option').length"), 14)
        self.pg.select_option("#en-sensor", "sensor.energia_da_casa")
        self.guardou()
        self.pg.fill("#en-preco", "1,00")
        self.pg.dispatch_event("#en-preco", "change")
        self.pg.wait_for_selector("#en-hora-conta")
        self.guardou()
        self.assertEqual(self.texto("#en-hora-diz").replace("\xa0", " "), "Não compensa: R$ 46,80 a mais em 3 meses.")
        self.assertIn("27% na hora mais cara", self.texto("#en-hora-conta"))
        caixas = [self.pg.locator(f"#en-hora-conta > div:nth-child({i})").bounding_box() for i in (1, 2)]
        self.assertEqual((round(caixas[0]["width"]), round(caixas[0]["height"])), (round(caixas[1]["width"]), round(caixas[1]["height"])))
        self.foto("luz_por_horario_nao")
        self.pg.select_option("#en-hora-ini", "1020")
        self.pg.wait_for_function("document.querySelector('#en-hora-diz').textContent.startsWith('Compensa')")
        self.guardou()
        self.assertIn("Para mudar, peça à distribuidora.", self.texto("#energia"))
        # a distribuidora sem as horas: a pessoa diz
        self.pg.select_option("#en-hora-de", "OUTRA")
        self.pg.wait_for_function("document.querySelector('#en-hora-ini').value === ''")
        self.guardou()
        self.assertIn("Está na sua conta de luz ou no site da distribuidora.", self.texto("#energia"))
        self.assertEqual(self.conta("#en-hora-conta"), 0)
        # a bandeira do mês aparece com a Conta de luz ligada
        self.pg.select_option("#en-fixo", "r-luz")
        self.guardou()
        self.clicar('#energia [data-a="en-ligar"]')
        self.pg.wait_for_selector("#en-bandeira")
        self.guardou()
        self.assertEqual(self.texto("#en-bandeira").replace("\xa0", " "), "Bandeira de novembro: amarela, R$ 1,89 a mais a cada 100 kWh.")
        self.foto("luz_por_horario_bandeira")
        for largura in (320, 1280):
            self.pg.set_viewport_size({"width": largura, "height": 900})
            self.pg.wait_for_function("w => document.documentElement.scrollWidth <= w", arg=largura)
            self.foto(f"luz_por_horario_{largura}")
        self.clicar('#energia [data-a="en-hora"]')
        self.pg.wait_for_function("!document.querySelector('#en-hora-de')")
        self.guardou()


if __name__ == "__main__":
    unittest.main()
