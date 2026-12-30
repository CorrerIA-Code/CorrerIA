"""CorrerIA na tela: o «É golpe?» na Conversa, com a mensagem colada e com o print. O servidor é o de verdade; a leitura do print, a IA e o registro
dos sites são falsos. Marcas, sites e pessoas inventados; CORRERIA_PRINTS=<pasta> guarda as fotos."""
import unittest
from datetime import date
import unittest.mock as mock

from tests.test_scam import CPF, G, TODAY, BRANDS, TAXED, created, pix
from tests.test_screen_read_only_connections import Screen166
from tests.test_screen_last_backup import SCREEN_LIST, HomeUpToDate
from tests.test_screen_states import S

PASTE = """async () => { const c = document.createElement('canvas'); c.width = 60; c.height = 90; const x = c.getContext('2d'); x.fillStyle = '#ddd'; x.fillRect(0, 0, 60, 90);
    const png = await new Promise(r => c.toBlob(r, 'image/png')), dt = new DataTransfer(); dt.items.add(new File([png], 'print.png', { type: 'image/png' }));
    document.querySelector('#ch-txt').dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })); }"""


class IsScam(Screen166):
    photo, fits = HomeUpToDate.photo, HomeUpToDate.fits

    def setUp(self):
        super().setUp()
        for d in (S.SCAM_ASKS, S.SCAM_PHOTO):
            d.clear()
        self.read_data = f"{TAXED}\nOu pague com o Pix {CPF}"
        check = G.check
        for target, name, value in ((G, "BRANDS", BRANDS), (S, "emails_ai", lambda *a: {"segredo": "", "pressa": "será devolvida em 24 horas"}), (S, "read_ai_file", lambda photos, question: self.read_data),
                                  (G, "check", lambda t, **k: check(t, created, TODAY, **k)), (G, "date", mock.Mock(today=lambda: TODAY, fromisoformat=date.fromisoformat))):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)

    def new_one(self, wid, alt, theme_name):
        self.open_(width=wid, height=alt, before=lambda pg: self.replace(
            "**/api/estado", lambda e: e.update(apps=[{"app": "gerencia", "nome": "GerencIA", "assunto": "finanças", "ferramentas": True, "anexos": ["image/jpeg", "application/pdf"]}]), pg))
        self.pg.emulate_media(color_scheme=theme_name)

    def answered(self, n):
        self.pg.wait_for_function("n => document.querySelectorAll('.ch-msg.ai-mark .ch-bubble:not(.ch-thinking)').length === n && !document.querySelector('.ch-thinking')", arg=n)
        return self.pg.locator(".ch-msg.ai-mark .ch-bubble").last.inner_text()

    def test_a_mensagem_e_o_print(self):
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                self.new_one(wid, alt, theme_name)
                self.pg.evaluate("() => fetch('api/conversa/nova', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' })")
                self.pg.reload()
                self.pg.wait_for_selector(".ch-sug .chip")
                chip = self.pg.locator('.ch-sug .chip[data-v="É golpe?"]')
                self.assertEqual(chip.count(), 1, "a pergunta pronta")
                chip.click()
                self.assertIn(G.ASKS, self.answered(1))
                self.pg.fill("#ch-txt", f"{TAXED}\n{pix()}")
                self.pg.click("#ch-pri")
                r = self.answered(2)
                self.assertIn("5 sinais de golpe", r)
                self.assertIn("tem 9 dias: foi criado em 17/12/2026", r)
                self.assertIn("não prova nada", r)
                self.assertEqual(self.pg.locator(".ch-msg.ai-mark .ch-bubble a").count(), 0, "nenhum link para tocar na resposta")
                self.assertGreaterEqual(self.pg.locator(".ch-msg.ai-mark .ch-bubble").last.locator("li").count(), 7, "um sinal por linha")
                self.fits()
                self.photo(f"178-mensagem-{wid}")
                self.pg.evaluate(PASTE)
                self.pg.wait_for_selector(".ch-prev")
                self.pg.fill("#ch-txt", "é golpe?")
                self.pg.click("#ch-pri")
                r = self.answered(3)
                self.assertIn("Li o endereço no print", r)
                self.assertIn("A chave do Pix é um CPF", r)
                self.fits()
                self.photo(f"178-print-{wid}")


for _n in [n for n in dir(Screen166) if n.startswith("test_")]:  # só o preparo dela; os testes rodam lá
    setattr(IsScam, _n, None)
del Screen166

if __name__ == "__main__":
    unittest.main()
