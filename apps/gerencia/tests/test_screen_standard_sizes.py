"""As medidas da skill padroes-tela: os nomes em maiúsculas espaçadas (o resumo do Caixa, o Fim do mês, as linhas do cartão do Caixa, as Horas) como
se escrevem; o nome da opção das Configurações em 600 16px; nada passa da largura em 390 e 320 px. Dados inventados da prévia."""
import unittest

from tests.screen_base import Screen, WIDTH

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None

# os papéis medidos num elemento de cada classe posto no #app (o estilo é o da classe, com ou sem dados na tela)
PAPER_ROLES = """(() => { const a = document.querySelector('#app'), w = document.createElement('div');
  w.innerHTML = '<div class="cash-summary"><div><span>Entradas</span></div></div><div class="end-hero"><span class="end-says">Vai sobrar</span></div>'
    + '<div class="cash-view-l"><span class="cash-view-k">Entra</span></div><div class="hours-hero"><span class="hours-k">Este mês</span></div>';
  a.append(w);
  const r = ['.cash-summary span', '.end-says', '.cash-view-k', '.hours-k'].map(s => (c => [s, c.textTransform, c.letterSpacing, c.fontSize, c.fontWeight].join(' '))(getComputedStyle(w.querySelector(s))));
  w.remove(); return r; })()"""


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestStandards1186(Screen):
    def test_os_nomes_como_se_escrevem(self):
        self.open_()
        self.assertEqual(self.js(PAPER_ROLES), [".cash-summary span none normal 13px 400", ".end-says none normal 14px 500",
                                           ".cash-view-k none normal 14px 500", ".hours-k none normal 14px 500"])

    def test_o_nome_da_opcao_em_600_16px(self):
        self.open_()
        self.go_to_more("config", "dados")
        b = self.js("[...document.querySelectorAll('#app .opts .ot b')].map(b => (s => s.fontSize + ' ' + s.fontWeight)(getComputedStyle(b)))")
        self.assertTrue(b, "há opções na aba")
        self.assertEqual(set(b), {"16px 600"})

    def test_nada_passa_da_largura_em_390_e_320(self):
        self.open_()
        for w in (390, 320):
            with self.subTest(w=w):
                self.pg.set_viewport_size({"width": w, "height": 844})
                self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
                self.pg.wait_for_timeout(300)
                for tab in ("inicio", "caixa"):
                    self.go_to(tab)
                    self.assertEqual(self.js(WIDTH), {"passa": False, "fora": [], "cortados": []}, f"{w} px, {tab}")


if __name__ == "__main__":
    unittest.main()
