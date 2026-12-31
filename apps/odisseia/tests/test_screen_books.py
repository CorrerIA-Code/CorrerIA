"""Na tela: o Lendo com a página e o anel, o Continuar lendo do Agora, a chave do Google Books em Integrações, a foto do código de barras e a câmera
sem o leitor do navegador (o leitor de EAN do EconomIA), as perguntas prontas dos livros. Livros e ISBN inventados (os do tests/support.py)."""
import os
import struct
import tempfile
import unittest
import zlib

from tests import support
from tests import test_screen as T
from tests.support import S

# o EAN-13: os módulos de cada dígito (L; o R é o contrário; o G, o R de trás para a frente) e o L/G pelo primeiro
EAN_L = ["0001101", "0011001", "0010011", "0111101", "0100011", "0110001", "0101111", "0111011", "0110111", "0001011"]
EAN_FIRST = ["LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG", "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL"]


def modules(ean):
    r = [x.translate(str.maketrans("01", "10")) for x in EAN_L]
    g = [x[::-1] for x in r]
    left = "".join((EAN_L if p == "L" else g)[int(c)] for p, c in zip(EAN_FIRST[int(ean[0])], ean[1:7]))
    return "0" * 11 + "101" + left + "01010" + "".join(r[int(c)] for c in ean[7:]) + "101" + "0" * 11


def png(ean=None, px=3, alt=140):
    """Uma foto (PNG, cinza) do código de barras desse número; sem número, uma foto branca."""
    m = modules(ean) if ean else "0" * 113
    row = bytes([0]) + b"".join((b"\x00" if c == "1" else b"\xff") * px for c in m)
    width = len(m) * px
    raw = row * alt

    def block(kind, datum):
        return struct.pack(">I", len(datum)) + kind + datum + struct.pack(">I", zlib.crc32(kind + datum) & 0xffffffff)
    datum = b"\x89PNG\r\n\x1a\n" + block(b"IHDR", struct.pack(">IIBBBBB", width, alt, 8, 0, 0, 0, 0)) + block(b"IDAT", zlib.compress(raw)) + block(b"IEND", b"")
    f = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    f.write(datum)
    f.close()
    return f.name


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Books(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    setUp = T.TestScreen.setUp
    default_value = T.TestScreen.default_value

    def open_(self, width=390, theme_name="dark", before=None):
        pg = self.nav.new_page(viewport={"width": width, "height": 800}, color_scheme=theme_name)
        pg.set_default_timeout(8000)
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        if before:
            before(pg)
        pg.goto(self.base + "/")
        pg.wait_for_selector("#app .card")
        self.addCleanup(pg.close)
        self.addCleanup(lambda: self.assertEqual(self.errors, [], "nenhum erro na página"))
        return pg

    def books_only(self):
        d = S.read()
        d["ajustes"]["tipos"] = {"filme": False, "serie": False, "jogo": False, "livro": True}
        S.save_titles(d)

    def toast(self, pg, txt):
        pg.wait_for_function("t => document.querySelector('#toast').textContent.includes(t)", arg=txt)

    def file(self, ean=None):
        p = png(ean)
        self.addCleanup(os.remove, p)
        return p

    def test_lendo_com_a_pagina(self):
        self.books_only()
        t = S.add({"tipo": "livro", "gb": "gbRioLua01"}, "person.ana")["titulo"]
        without = S.add({"tipo": "livro", "ol": 902}, "")["titulo"]
        pg = self.open_()
        self.assertEqual(pg.locator("#lendo").count(), 0)
        pg.click(f"#app [data-a=abrir][data-id={t['id']}]")
        pg.wait_for_selector(".page-sheet .page-box")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('.page-sheet [data-a=sit]')].map(b => b.textContent)"), ["Quero ler", "Lendo", "Lido"])
        self.assertIn("Ainda não começou", pg.inner_text(".page-sheet .page-box"))
        self.assertIn("Editora Sol · ISBN 9786500000047 · Dados do Google Books", pg.inner_text(".page-sheet .credit"))
        pg.click(".page-sheet [data-a=sit][data-v=lendo]")
        pg.wait_for_selector(".page-sheet [data-a=sit][data-v=lendo].on")
        self.assertEqual(S.read()["titulos"][1]["pagina"], 1)
        pg.fill("#f-page", "120")
        pg.click(".page-sheet [data-a=pagina]")
        pg.wait_for_selector(".page-sheet .page-txt >> text=página 120 de 240")
        self.assertEqual((pg.inner_text(".page-sheet .page-box .progress-ring b"), pg.get_attribute(".page-sheet .page-box .progress-ring", "aria-label")), ("50%", "120 de 240"))
        self.assertIn("Faltam 120 páginas.", pg.inner_text(".page-sheet .page-txt"))
        self.default_value(pg, "O livro em Lendo")
        pg.fill("#f-page", "dez")
        pg.click(".page-sheet [data-a=pagina]")
        self.toast(pg, "Escreva a página em números.")
        pg.fill("#f-page", "240")
        pg.press("#f-page", "Enter")
        pg.wait_for_selector(".page-sheet .page-txt >> text=Chegou ao fim: marque como Lido.")
        pg.fill("#f-page", "300")
        pg.press("#f-page", "Enter")
        self.toast(pg, "Esse livro tem 240 páginas.")
        pg.keyboard.press("Escape")
        pg.wait_for_selector("#lendo")
        self.assertIn("página 240 de 240", pg.inner_text("#lendo"))
        self.assertNotIn("Rio Lua", pg.inner_text("#quero-ler"), "o Lendo sai do Quero ler")
        pg.click(f"#lendo [data-a=abrir][data-id={t['id']}]")
        pg.click(".page-sheet [data-a=sit][data-v=quero]")
        pg.wait_for_selector(".page-sheet .page-txt >> text=Ainda não começou")
        pg.click(".page-sheet [data-a=sit][data-v=visto]")
        pg.wait_for_selector(".page-sheet [data-a=sit][data-v=visto].on")
        self.assertEqual(pg.locator(".page-sheet .page-box").count(), 0, "o Lido não tem página")
        pg.keyboard.press("Escape")
        # um livro que não diz quantas páginas tem: sem o anel
        pg.click(f"#app [data-a=abrir][data-id={without['id']}]")
        pg.fill("#f-page", "3")
        pg.click(".page-sheet [data-a=pagina]")
        pg.wait_for_selector(".page-sheet .page-txt >> text=página 3")
        self.assertEqual(pg.locator(".page-sheet .page-box .progress-ring").count(), 0)
        self.assertIn("Dados da Open Library", pg.inner_text(".page-sheet .credit"))

    def test_lido_sem_guardar_sai_e_a_brasilapi(self):
        self.books_only()
        d = S.read()
        d["ajustes"]["historico"] = False
        S.save_titles(d)
        t = S.add({"tipo": "livro", "isbn": "9786500000078"}, "")["titulo"]
        pg = self.open_(320, "light")
        pg.click(f"#app [data-a=abrir][data-id={t['id']}]")
        self.assertIn("Dados da BrasilAPI", pg.inner_text(".page-sheet .credit"))
        self.default_value(pg, "O livro em 320 px")
        # Sem o Lido; o Andamento (Quero ler ou Lendo) fica, porque o Lendo põe a página e leva ao Agora
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('.page-sheet [data-a=sit]')].map(b => b.dataset.v)"), ["quero", "lendo"])
        self.assertIn("Andamento", pg.inner_text(".page-sheet"))
        self.assertNotIn("Lido", pg.inner_text(".page-sheet"))
        pg.click(".page-sheet [data-a=sit][data-v=lendo]")
        pg.wait_for_selector(".page-sheet [data-a=sit][data-v=lendo].on")
        self.assertEqual(S.read()["titulos"][0]["pagina"], 1)
        pg.fill("#f-page", str(t["paginas"] or 200))
        pg.click(".page-sheet [data-a=pagina]")
        pg.wait_for_selector(".page-sheet .page-txt >> text=Chegou ao fim? A lixeira embaixo tira da lista.")
        pg.click(".page-sheet [data-a=conf]")
        self.assertIn("Sai da lista.", pg.inner_text(".page-sheet .confirm"))
        pg.click(".page-sheet [data-a=apagar]")
        self.toast(pg, "Saiu da lista.")
        self.assertEqual(S.read()["titulos"], [])
        self.assertEqual(pg.locator("#app [data-a=abrir]").count(), 0)

    def test_chave_do_google_books(self):
        self.books_only()
        S.GB_STATE.update(erro="O limite do Google Books acabou por hoje: sem a chave, ele é dividido com todo mundo.")
        pg = self.open_()
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=integracoes]")
        pg.wait_for_selector("#gb #f-gb")
        self.assertIn("dividido com todo mundo", pg.inner_text("#gb .status.error"))
        self.default_value(pg, "Integrações com os livros")
        pg.click("#gb [data-a=gb-salvar]")
        self.toast(pg, "Cole a chave do Google Books.")
        pg.fill("#f-gb", "curta")
        pg.click("#gb [data-a=gb-salvar]")
        self.toast(pg, "não parece do Google")
        pg.fill("#f-gb", support.GB_KEY)
        pg.press("#f-gb", "Enter")
        pg.wait_for_selector("#gb .status >> text=Chave ••••0001 · funcionando")
        self.assertNotIn(support.GB_KEY, pg.content())
        pg.click("#gb [data-a=gb-trocar]")
        pg.click("#gb [data-a=gb-cancelar]")
        pg.click("#gb [data-a=gb-apagar]")
        pg.wait_for_selector("#gb #f-gb")
        self.assertEqual(pg.locator("#gb .status").count(), 0)
        with open(S.SECRETS_PATH, encoding="utf-8") as f:
            self.assertNotIn("google_books", f.read())

    def test_the_limit_of_the_day_and_the_tables(self):
        self.books_only()
        S.store_gb(support.GB_KEY)
        self.addCleanup(S.store_gb, "")
        self.addCleanup(S.save_gb, {"limite": None})
        for width, theme in ((320, "dark"), (390, "light")):
            pg = self.open_(width, theme)
            pg.click("#nav [data-v=mais]")
            pg.click("[data-a=ir-config]")
            pg.click("[data-a=aba][data-v=integracoes]")
            pg.wait_for_selector("#f-gb-limit")
            self.assertEqual((pg.get_attribute("#f-gb-limit", "placeholder"), round(pg.locator("#f-gb-limit").bounding_box()["height"])), ("1000", 50))
            self.default_value(pg, f"O limite dos livros em {width} px")
        pg.set_viewport_size({"width": 1280, "height": 900})
        self.default_value(pg, "O limite dos livros no computador")
        pg.fill("#f-gb-limit", "300")
        pg.press("#f-gb-limit", "Tab")
        self.toast(pg, "Até 300 buscas por dia")
        self.assertIn("0 de 300 buscas", " ".join(pg.inner_text("#gb .api-quota").split()))
        pg.fill("#f-gb-limit", "")
        pg.press("#f-gb-limit", "Tab")
        self.toast(pg, "Voltou ao limite da tabela")
        pg.click("[data-a=aba][data-v=dados]")
        pg.wait_for_selector("#tabelas .export-line")
        self.assertIn("O Google não publica este número.", pg.inner_text("#tabelas"))
        pg.click("#tabelas [data-a=tables-refresh]")
        self.toast(pg, "Continua valendo a tabela que está aqui.")

    def test_foto_do_codigo(self):
        self.books_only()
        pg = self.open_()
        pg.click("#nav .add")
        pg.wait_for_selector(".page-sheet [data-a=add-foto]")
        self.assertIn("Google Books", pg.inner_text(".page-sheet .credit"))
        self.default_value(pg, "O Adicionar dos livros")
        pg.click(".page-sheet [data-a=add-foto]")  # abre a escolha da foto (no teste, nada acontece)
        pg.set_input_files("#code-photo", self.file())
        self.toast(pg, "Não deu para ler o código na foto")
        pg.set_input_files("#code-photo", self.file("7891234567895"))
        self.toast(pg, "Esse código não é de um livro")
        pg.set_input_files("#code-photo", self.file("9786500000078"))
        pg.wait_for_selector(".page-sheet .posters >> text=Jogo Coral")
        self.assertEqual(pg.input_value("#add-q"), "9786500000078")

    def test_foto_e_camera_com_o_leitor_do_navegador(self):
        self.books_only()

        def before(p):
            p.add_init_script("""window.__n = 0;
              window.BarcodeDetector = class { constructor() { if (++window.__n === 2) throw new Error('sem ean_13'); }
                async detect() { return [{ rawValue: '9786500000078' }]; } };""")
        pg = self.open_(before=before)
        pg.click("#nav .add")
        pg.set_input_files("#code-photo", self.file())  # o 1º leitor lê; nem precisa do código na foto
        pg.wait_for_selector(".page-sheet .posters >> text=Jogo Coral")
        pg.fill("#add-q", "")
        pg.wait_for_selector(".page-sheet [data-a=add-foto]")
        pg.set_input_files("#code-photo", self.file("9786500000047"))  # o 2º não nasce: o leitor daqui
        pg.wait_for_selector(".page-sheet .posters >> text=Rio Lua")

    def test_camera_sem_o_leitor_do_navegador(self):
        self.books_only()
        mods = modules("9786500000078")

        def before(p):
            p.add_init_script("""(() => {
              const m = '%s';
              delete window.BarcodeDetector;
              navigator.mediaDevices.getUserMedia = async () => {
                const cv = document.createElement('canvas'), x = cv.getContext('2d');
                cv.width = m.length * 4; cv.height = 160;
                const pinta = () => { x.fillStyle = '#fff'; x.fillRect(0, 0, cv.width, cv.height); x.fillStyle = '#000';
                  [...m].forEach((c, i) => { if (c === '1') x.fillRect(i * 4, 0, 4, cv.height); }); };
                pinta(); setInterval(pinta, 100);
                return cv.captureStream(10);
              };
            })();""" % mods)
        pg = self.open_(before=before)
        pg.click("#nav .add")
        pg.click(".page-sheet [data-a=add-codigo]")
        pg.wait_for_selector(".page-sheet .posters >> text=Jogo Coral", timeout=15000)
        self.assertEqual(pg.locator(".code-cam").count(), 0, "a câmera fechou")

    def test_two_taps_open_one_camera(self):
        """A câmera demora a responder, e a pessoa toca de novo: abre uma só, e o Fechar a desliga."""
        self.books_only()
        pg = self.open_(before=lambda p: p.add_init_script("""(() => {
          delete window.BarcodeDetector;
          window.__cams = [];
          navigator.mediaDevices.getUserMedia = async () => {
            await new Promise((ok) => setTimeout(ok, 400));
            const cv = document.createElement('canvas');
            cv.getContext('2d');
            const s = cv.captureStream(10);
            window.__cams.push(s);
            return s;
          };
        })();"""))
        pg.click("#nav .add")
        pg.wait_for_selector(".page-sheet [data-a=add-codigo]")
        pg.evaluate("() => { const b = document.querySelector('.page-sheet [data-a=add-codigo]'); b.click(); setTimeout(() => b.click(), 100); }")
        pg.wait_for_selector(".code-cam")
        pg.wait_for_timeout(500)
        self.assertEqual(pg.locator(".code-cam").count(), 1)
        pg.click(".code-cam [data-a=cod-fechar]")
        pg.wait_for_selector(".code-cam", state="detached")
        self.assertEqual(pg.evaluate("() => [window.__cams.length, window.__cams.filter((s) => s.active).length]"), [1, 0], "nenhuma câmera ficou ligada")
        self.assertTrue(pg.is_visible(".page-sheet #add-q"), "o Fechar volta ao Adicionar")

    def test_sem_https_so_a_foto(self):
        self.books_only()
        pg = self.open_(before=lambda p: p.add_init_script("Object.defineProperty(window, 'isSecureContext', { get: () => false });"))
        pg.click("#nav .add")
        pg.wait_for_selector(".page-sheet [data-a=add-foto].pri")
        self.assertNotIn("https", pg.inner_text(".page-sheet"))
        self.assertNotIn("câmera", pg.inner_text(".page-sheet"))
        self.assertEqual(pg.locator(".page-sheet [data-a=add-codigo]").count(), 0)

    def test_perguntas_dos_livros(self):
        pg = self.open_()
        pg.click("#app .chat-top")
        pg.click(".page-sheet [data-a=perg-editar]")
        pg.wait_for_selector(".page-sheet .question-ed")
        self.assertNotIn("O que estou lendo?", pg.inner_text(".page-sheet"), "sem os livros, sem as perguntas deles")
        pg.close()
        self.books_only()
        pg = self.open_()
        pg.click("#app .chat-top")
        self.assertIn("O que estou lendo?", pg.inner_text(".page-sheet .conv-ideas"), "só com os livros, as deles são as prontas")
        self.assertNotIn("filme", pg.inner_text(".page-sheet .conv-ideas"))


if __name__ == "__main__":
    unittest.main()
