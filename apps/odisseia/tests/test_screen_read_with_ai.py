"""No Adicionar (o + e o F2), com a IA ligada, o Colar mensagem e o Ler com IA; o que a IA achou aparece em capas, como a busca. A IA simulada lê
cada linha da mensagem como um nome. Títulos inventados."""
import unittest

from tests import support
from tests.support import S

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None


@unittest.skipIf(sync_playwright is None, "sem o playwright")
class TestReadWithAI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = support.Server.do_upload()
        cls.pw = sync_playwright().start()
        cls.nav = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.nav.close()
        cls.pw.stop()

    def setUp(self):
        support.clear()
        support.pin_today(self)
        S.store_key(support.KEY)
        self.errors = []

    def open_(self, width=390):
        pg = self.nav.new_page(viewport={"width": width, "height": 800}, color_scheme="dark")
        pg.set_default_timeout(8000)
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        pg.goto(self.base + "/")
        pg.wait_for_selector("#app .card")
        self.addCleanup(pg.close)
        return pg

    def speakers(self, pg):
        return pg.evaluate("""[...document.querySelectorAll('.add-ai .btn')].map(b => { const r = b.getBoundingClientRect(); return [Math.round(r.top), Math.round(r.width), Math.round(r.height), b.textContent.trim()]; })""")

    def test_a_mensagem_comprida_vem_em_partes(self):
        """Os títulos aparecem conforme a IA lê; ela para no meio, e o Ler o resto continua de onde parou."""
        pg, asked = self.open_(), []

        def answer(route):
            asked.append(route.request.post_data_json["texto"])
            n = len(asked)
            if n == 2:
                return route.fulfill(status=400, json={"erro": "A IA não respondeu."})
            return route.fulfill(json={"resultados": [{"tipo": "filme", "tmdb": n, "nome": f"Filme Inventado {n}", "ano": 2020, "capa": "", "ja": ""}], "nao_achei": [f"Sumido {n}"], **({"resto": "o resto"} if n == 1 else {})})
        pg.route("**/api/ia/ler", answer)
        pg.keyboard.press("F2")
        pg.click('[data-a="add-colar"]')
        pg.fill("#add-colar-txt", "uma mensagem comprida")
        pg.click('[data-a="add-colar-ler"]')
        pg.wait_for_selector('[data-a="add-resto"]')
        self.assertIn("A IA parou no meio da mensagem.", pg.inner_text(".page-sheet"))
        self.assertEqual(pg.locator(".page-sheet .poster-name").all_inner_texts(), ["Filme Inventado 1"], "o que já foi lido fica")
        pg.click('[data-a="add-resto"]')
        pg.wait_for_selector("text=Filme Inventado 3")
        self.assertEqual(pg.inner_text(".add-read"), "Achei 2 títulos na mensagem.")
        self.assertIn("Não achei: Sumido 1, Sumido 3.", pg.inner_text(".page-sheet"))
        self.assertEqual((asked, pg.locator('[data-a="add-resto"]').count()), (["uma mensagem comprida", "o resto", "o resto"], 0))
        self.assertEqual(self.errors, [])

    def test_as_mensagens_anteriores(self):
        S.DATABASE.write("conversa", {"mensagens": [{"papel": "eu", "texto": f"Mensagem {i}", "em": "2026-01-01T00:00:00"} for i in range(130)], "pendente": None})
        pg = self.open_()
        pg.evaluate("window.abreCaminho ? 0 : 0")
        pg.click('[data-a="conversa"]')
        for many in (60, 120, 130):
            pg.wait_for_function("n => document.querySelectorAll('.page-sheet .msg').length === n", arg=many)
            if many < 130:
                pg.click('[data-a="conv-antes"]')
        self.assertEqual((pg.locator(".page-sheet .msg").first.inner_text().strip(), pg.locator('[data-a="conv-antes"]').count()), ("Mensagem 0", 0))
        self.assertEqual(self.errors, [])

    def test_colar_mensagem(self):
        for width in (390, 1280):
            with self.subTest(largura=width):
                pg = self.open_(width)
                pg.keyboard.press("F2")
                pg.wait_for_selector(".page-sheet .add-ai")
                cx = self.speakers(pg)
                self.assertEqual([c[3] for c in cx], ["Colar mensagem", "Ler com IA", "Escrever à mão"])
                if width > 700:
                    self.assertEqual(cx[2][:3], cx[0][:3], "0.78.0: os três na mesma linha")
                else:
                    self.assertGreater(cx[2][0], cx[0][0])
                    self.assertGreater(cx[2][1], 2 * cx[0][1], "o terceiro na linha toda")
                self.assertEqual(cx[0][0], cx[1][0], "lado a lado")
                self.assertEqual((cx[0][1], cx[0][2]), (cx[1][1], cx[1][2]), "do mesmo tamanho")
                self.assertGreaterEqual(cx[0][2], 50)
                self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), width)
                pg.click('[data-a="add-colar"]')
                pg.wait_for_selector("#add-colar-txt")
                pg.go_back()
                pg.wait_for_selector(".page-sheet .add-ai")
                self.assertEqual(pg.locator("#add-colar-txt").count(), 0, "o Voltar volta ao Adicionar")
                pg.click('[data-a="add-colar"]')
                pg.click('[data-a="add-colar-ler"]')
                pg.wait_for_selector("#add-colar-txt")  # vazia: fica e pede a mensagem
                pg.fill("#add-colar-txt", "Farol Distante\nNada Que Exista Aqui")
                pg.click('[data-a="add-colar-ler"]')
                pg.wait_for_selector(".add-read")
                self.assertEqual(pg.inner_text(".add-read"), "Achei 1 título na mensagem.")
                self.assertIn("Não achei: Nada Que Exista Aqui", pg.inner_text(".page-sheet"))
                self.assertEqual(pg.locator(".page-sheet .poster-name").all_inner_texts(), ["Farol Distante"])
                pg.click('.page-sheet [data-a="cz-quero"]')
                pg.wait_for_selector('.page-sheet [data-a="cz-quero"][aria-pressed="true"]')
                self.assertEqual([t["nome"] for t in S.read()["titulos"]], ["Farol Distante"])
                gap = pg.evaluate("document.querySelector('[data-a=add-lidos-x]').getBoundingClientRect().top - document.querySelector('.page-sheet .posters').getBoundingClientRect().bottom")
                self.assertGreaterEqual(gap, 16)
                pg.click('[data-a="add-lidos-x"]')
                pg.wait_for_selector(".lists-ready")
                pg.go_back()
                pg.wait_for_function("!document.querySelector('.page-sheet')")
                self.assertTrue(pg.url.startswith(self.base), "o Voltar fecha o Adicionar e fica no app")
                self.assertEqual(self.errors, [])
                support.clear()
                S.store_key(support.KEY)

    def test_ler_foto_e_ia_desligada(self):
        pg = self.open_()
        pg.click("#nav .add")
        pg.wait_for_selector(".page-sheet .add-ai")
        # A tela desenhada de novo com o seletor aberto (a lista que acabou de abrir) não perde a foto escolhida
        with pg.expect_file_chooser() as choice:
            pg.click('[data-a="add-ler"]')
        pg.evaluate("document.querySelector('#add-read-photo').replaceWith(document.querySelector('#add-read-photo').cloneNode())")
        choice.value.set_files(files=[{"name": "capa.jpg", "mimeType": "image/jpeg", "buffer": support.COVERS["/viagem.jpg"]}])
        pg.wait_for_selector(".add-read")
        self.assertIn("na foto", pg.inner_text(".add-read"))
        self.assertEqual(self.errors, [])
        pg.close()
        S.change_settings({"ia": False})
        pg = self.open_()
        pg.click("#nav .add")
        pg.wait_for_selector(".lists-ready")
        self.assertEqual([x.strip() for x in pg.locator(".add-ai .btn").all_inner_texts()], ["Escrever à mão"], "sem a IA, sem os dois botões dela")


if __name__ == "__main__":
    unittest.main()
