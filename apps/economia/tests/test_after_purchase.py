"""Depois do Terminar: a compra que espera o Quanto pagou? fica no alto do Roteiro (As outras telas 14), e a ida ao mercado vai para a agenda do CronologIA
(O roteiro 63). Casa inventada."""
import json
import os
import unittest

from page_functions import HAS_NODE, on_screen
from support import Scenario, category

@unittest.skipUnless(HAS_NODE, "sem o Node para rodar a página")
class WaitsForThePrice(unittest.TestCase):
    CFG = {"lista": [{"produto": "Arroz Vale 5 kg"}], "categorias": ["mercados"]}
    OF = {"versao": 2, "categorias": [category("mercados", [("sol", "Mercado Sol", 0.8)])], "lista": [{"produto": "Arroz Vale 5 kg", "precos": {"sol": 31.6}}]}

    def run_page(self, body):
        start = "setMODE('addon'); waitsPrice({itens:[{produto:'Arroz Vale 5 kg', qtd:1}, {produto:'Café', qtd:1}], total:50, data:todayISO(), loja:'sol', lojas:['sol'], nome:'x', msg:'x'});"
        return on_screen({"cfg": self.CFG, "of": self.OF, "run": f"(function(){{ {start} {body} }})()"})[0]

    def test_fica_no_alto_ate_responder_ou_tirar(self):
        """Guarda o que o Quanto pagou? precisa, com o dia e a loja, e sai quando ele é respondido."""
        before, kept, after = self.run_page("var a = waitingHtml().length, c = ui.porPagar[0]; paidAnswered(c); return [a, [c.data === todayISO(), c.loja, c.itens.length], waitingHtml().length];")
        self.assertEqual((before, kept, after), (1, [True, "sol", 2], 0))

    def test_o_da_agenda_so_com_o_cronologia(self):
        self.assertEqual(self.run_page("var has = function(){ return !!agendaButton(['sol']); }; setScreens({}); var a = has(); setScreens({cronologia:'/cronologia'}); return [a, has()];"), [False, True])


class OtherScreens(Scenario):
    def test_so_um_caminho_desta_casa(self):
        """A tela do outro módulo abre num quadro: um endereço de fora nunca."""
        for said, want in (("/api/hassio_ingress/abcdef123456", True), ("/cronologia", True), ("https://fora.example/", False), ("//fora.example/x", False), ("/a/../b", False), (None, False)):
            folder = os.path.join(self.S.SHARE_HOME, "cronologia")
            os.makedirs(folder, exist_ok=True)
            with open(os.path.join(folder, "integracao.json"), "w", encoding="utf-8") as f:
                json.dump({"app": "cronologia", "tela": said}, f)
            self.assertEqual("cronologia" in self.S.module_screens(), want, said)


if __name__ == "__main__":
    unittest.main()
