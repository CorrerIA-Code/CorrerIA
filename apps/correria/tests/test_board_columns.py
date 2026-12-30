"""CorrerIA e: cada bloco é um cartão, e os cartões ficam em duas colunas a partir de 1000 px, como as Rondas, com o Novo quadro na largura toda."""
import re
import unittest
from pathlib import Path

from tests.base import screen_source

ROOT = Path(__file__).resolve().parent.parent
CSS = re.sub(r"\s+", " ", (ROOT / "app/www/styles.css").read_text(encoding="utf-8"))
APP = screen_source()


class TestColumnBoards(unittest.TestCase):
    def block(self):
        i = CSS.index("body.sidebar #board-lists.board-blocks {")
        ini = CSS.rindex("@media (min-width: 1000px) {", 0, i)
        return CSS[ini:CSS.index(" } }", i) + 4]

    def test_duas_colunas_no_computador(self):
        b = self.block()
        self.assertIn("body.sidebar #board-lists.board-blocks { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; align-items: stretch; }", b)
        self.assertIn("body.sidebar #board-lists.board-blocks > .card.folded { align-self: start; }", b)
        self.assertIn("body.sidebar .board-no-blocks { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));", b)

    def test_o_novo_na_largura_toda(self):
        self.assertIn("body.sidebar #board-lists.board-blocks > :not(.card) { grid-column: 1 / -1; }", self.block())

    def test_1_113_um_cartao_por_bloco_sem_o_cartao_listas(self):
        self.assertIn("""<section class="card board-block" id="qd-${b}" data-bq-group="quadros">${hdr('lugar_' + b, name, '', k)}""", APP)  # O ícone marca o lugar do bloco
        self.assertNotIn("cab('layers', 'Listas'", APP)
        self.assertNotIn("qd-bloco-dobra", APP, "o cartão fecha pelo cab, como os outros")
        self.assertNotIn(".board-bloco-h", CSS)
        # o Abrir tudo e o Fechar tudo valem para os cartões dos blocos
        self.assertIn("foldAllB('.card > .rot', '#board-lists')", APP)
        self.assertIn("foldAllBt('.card > .rot', '#board-lists')", APP)
        # procurando, o cartão fechado com o que casa abre, só com os quadros
        self.assertIn(".card.board-block.folded.searching > .board-block-body { display: block !important; }", CSS)


if __name__ == "__main__":
    unittest.main()
