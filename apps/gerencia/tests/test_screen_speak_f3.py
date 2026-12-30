"""GerencIA 1.171.0, a janela do Falar e o F3, iguais em todos os apps (dados inventados: Ana, Beto, Banco Azul...):

- no computador, o Falar (e o Transcrevendo… depois dele), passo da janela Ler com IA, tem até 440 px, no meio da área ao lado da
  barra lateral; o microfone, os textos, o erro e o Pronto cabem, e nada corta. Nos outros passos, a largura de sempre. No celular
  (390 px), a largura toda, como antes.
- o F3 abre a Conversa (o keyboard-keys.js) e, com ela aberta, fecha pelo caminho do X; com outra janela por cima, nada.
"""
import unittest

from tests.screen_base import Screen, base, BANKS

# a janela de cima: a largura, a distância do meio da área dela (de left até a borda direita) e se tudo cabe
MEASUREMENT = """() => { const f = document.querySelector('#sheets .page-sheet'), r = f.getBoundingClientRect(), c = f.querySelector('.dialog-body');
  const esq = parseFloat(getComputedStyle(f).left) || 0, meio = (esq + document.documentElement.clientWidth) / 2;
  const dentro = [...f.querySelectorAll('.speech-mic, .speech-state, .speech-tip, .msg-error, .dialog-footer .btn')].every(e => {
    const b = e.getBoundingClientRect(); return b.left >= r.left - 0.5 && b.right <= r.right + 0.5; });
  return { largura: Math.round(r.width), meio: Math.round(r.left + r.width / 2 - meio), dentro, corta: c.scrollWidth > c.clientWidth,
           falar: f.classList.contains('speak') }; }"""
STOP_POINT = "() => { const f = document.querySelector('#sheets .page-sheet.on'); return !!f && getComputedStyle(f).transform === 'none'; }"


class _Speak:
    """O Falar pequeno: a mesma conferência no computador e no celular (só a largura esperada muda)."""
    EXPECTED = 440

    def open_speak(self):
        self.open_(base(bancos=BANKS))
        self.js("(T.S.voz = { pronta: true }, T.render(), true)")
        self.js("(T.openIA('caixa', 'voz'), true)")
        self.pg.wait_for_selector("#sheets .page-sheet.speak .speech-state")
        self.pg.wait_for_function(STOP_POINT)

    def test_o_falar_pequeno(self):
        self.open_speak()
        m = self.js(f"({MEASUREMENT})()")
        self.assertEqual((m["largura"], m["falar"]), (self.EXPECTED, True), m)
        self.assertLessEqual(abs(m["meio"]), 1, f"no meio ({m})")
        self.assertTrue(m["dentro"] and not m["corta"], f"tudo dentro, nada cortado ({m})")
        # com o erro: a caixa do erro também cabe, e o texto quebra
        self.js("(T.stopSpeech(), T.AIS.rec = 'off', T.AIS.erro = 'O microfone está bloqueado para o Home Assistant. Libere no cadeado ao lado do endereço ou, no celular, nas permissões do app.', T.renderSheet(), true)")
        m = self.js(f"({MEASUREMENT})()")
        self.assertEqual(m["largura"], self.EXPECTED, m)
        self.assertTrue(m["dentro"] and not m["corta"], f"com o erro, tudo dentro ({m})")
        # o Transcrevendo… depois do Falar, também pequeno; de volta à entrada, a largura de sempre
        self.js("(T.AIS.etapa = 'transcrevendo', T.renderSheet(), true)")
        self.assertEqual(self.js(f"({MEASUREMENT})()")["largura"], self.EXPECTED)
        self.js("(T.AIS.etapa = 'entrada', T.AIS.erro = '', T.renderSheet(), true)")
        m = self.js(f"({MEASUREMENT})()")
        self.assertFalse(m["falar"], m)
        if self.EXPECTED == 440:
            self.assertGreater(m["largura"], 440, f"os outros passos com a largura de sempre ({m})")
        self.js("T.closeSheet(true)")


class TestSpeakOnComputer(_Speak, Screen):
    WIDTH, HEIGHT = 1280, 800

    def test_o_f3_abre_e_fecha_a_conversa(self):
        self.open_(base(bancos=BANKS))
        self.pg.keyboard.press("F3")
        self.pg.wait_for_function("() => { const T = window.GERENCIA_TESTE; return !!T.TOP_SHEET && T.TOP_SHEET.montar === T.buildChat && !!T.CH; }")
        n = self.js("history.length")
        self.pg.keyboard.press("F3")
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.TOP_SHEET && !window.GERENCIA_TESTE.CH")
        self.pg.wait_for_selector("#sheets .page-sheet", state="detached")
        self.pg.keyboard.press("F3")
        self.pg.wait_for_function("() => !!window.GERENCIA_TESTE.CH")
        self.assertEqual(self.js("history.length"), n, "abrir de novo usa a mesma entrada do histórico")
        self.pg.keyboard.press("F3")
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.TOP_SHEET")
        # com outra janela por cima (o Falar), o F3 não fecha nem abre nada
        self.js("(T.S.voz = { pronta: true }, T.render(), T.openIA('caixa', 'voz'), true)")
        self.pg.wait_for_selector("#sheets .page-sheet.speak")
        self.pg.keyboard.press("F3")
        self.wait()
        self.assertEqual(self.js("[!!T.TOP_SHEET && T.TOP_SHEET.montar === T.buildAI, T.CH]"), [True, None])
        self.js("T.closeSheet(true)")


class TestSpeakOnPhone(_Speak, Screen):
    WIDTH, HEIGHT = 390, 844
    EXPECTED = 390


if __name__ == "__main__":
    unittest.main()
