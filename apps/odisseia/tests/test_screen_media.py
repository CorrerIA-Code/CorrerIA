"""OdisseIA 0.78.0, no navegador de verdade: a situação na linha e no Filtros
de Mídias, o Escrever à mão, a ficha com a Categoria e o Quem cada um na sua linha, e os cartões fechados do Agora na mesma
altura. A casa é inventada (Ana e Beto) e o hoje é 24/11/2026."""
import unittest

from tests import support, test_screen as T, test_screen_ticket as I, test_screen_more as M
from tests.support import S


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class MediaTests(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    setUp = I.Ticket.setUp
    home = I.Ticket.home
    open_ = M.More.open_
    default_value = T.TestScreen.default_value

    def media_list(self, width):
        pg = self.open_(width)
        pg.click("#nav [data-v=buscar]" if width < 1000 else "#sidebar [data-v=buscar]")
        pg.wait_for_selector("#resultado :is(.line-heading, .poster)")
        return pg

    def test_filter_that_left_the_screen_hides_nothing(self):
        """O filtro guardado de uma pessoa ou de uma categoria não vale mais quando ele sai da tela: o Marcar quem vê desligado, a categoria apagada."""
        self.home(I.movie(1), I.game(2, "Torre Verde"))
        d = S.read()
        d["ajustes"].update(quem=False, cat_unicas=False)
        d["categorias"]["jogo"] = [{"id": "c0000aa", "nome": "Corrida", "cor": "azul"}]
        S.save_titles(d)
        pg = self.media_list(390)
        for kept, name in (({"quem": "person.beto"}, "Rio Lua"), ({"tipo": "jogo", "categoria": "c0000bb"}, "Torre Verde")):
            with self.subTest(kept=kept):
                pg.evaluate("(f) => localStorage.setItem('odisseia-busca', JSON.stringify(f))", kept)
                pg.reload()
                pg.click("#nav [data-v=buscar]")
                pg.wait_for_selector("#resultado")
                self.assertIn(name, pg.inner_text("#resultado"))
        self.assertEqual(pg.inner_text(".f-chip.on[data-k=categoria]").strip(), "Todas", "o botão marcado é o que vale")

    def test_a_situacao_na_linha_e_no_filtro(self):
        """"na aba midias as opções de Jogando, Quero Jogar, concluido e Acompanhar"."""
        book = {"id": "t0000c001", "tipo": "livro", "nome": "Farol Azul", "pagina": 20, "paginas": 200}
        for width in (390, 1280):
            with self.subTest(largura=width):
                self.home(I.game(1, "Ilha Azul"), I.game(2, "Torre Verde", jogando=True), I.game(3, "Vale Cinza", acompanhando=True), book, I.movie(1),
                          I.series(1, "Mar Alto", temp=1, ep=2))
                pg = self.media_list(width)
                # No computador, a parede de capas: o episódio ou a situação num botão em cima da capa
                item, tap = ("#resultado .line-heading", ".status-tap") if width < 1000 else ("#resultado .poster", ".poster-bt")
                bt = f"() => Object.fromEntries([...document.querySelectorAll('{item}')].map(l => [l.querySelector('.t-g b, .poster-name').textContent, (b => b && (b.title || b.innerText.trim()))(l.querySelector('.plus-one, .poster-bt'))]))"
                self.assertEqual(pg.evaluate(bt), {"Ilha Azul": "Quero jogar", "Torre Verde": "Jogando", "Vale Cinza": "Acompanhando", "Farol Azul": "Lendo", "Rio Lua": "Quero ver", "Mar Alto": "T1 E3"})
                b = pg.locator(f"{item}:has-text('Ilha Azul') {tap}")
                self.assertEqual((b.locator("span:visible").count(), b.get_attribute("aria-label")), (0, "Quero jogar: Ilha Azul. Mudar"), "só o ícone")
                self.assertGreaterEqual(b.bounding_box()["width"], 44 if width < 1000 else 36)
                self.default_value(pg, "Mídias com a situação")
                b.click()
                pg.wait_for_selector(".page-sheet [data-a=sit]")
                self.assertEqual([x.strip() for x in pg.locator(".page-sheet [data-a=sit]").all_inner_texts()], ["Quero jogar", "Jogando", "Acompanhando", "Jogado"])
                pg.click(".page-sheet [data-a=sit][data-v=jogando]")
                pg.wait_for_selector(".page-sheet", state="detached")
                pg.wait_for_function("() => document.querySelector(\"#resultado :is(.status-tap, .poster-bt)[aria-label^='Jogando: Ilha Azul']\")")
                self.assertTrue(next(t for t in S.read()["titulos"] if t["nome"] == "Ilha Azul")["jogando"])
                pg.click("#toast button")  # o Desfazer
                pg.wait_for_function("() => document.querySelector(\"#resultado :is(.status-tap, .poster-bt)[aria-label^='Quero jogar: Ilha Azul']\")")
                # o Filtros
                names = "() => [...document.querySelectorAll('#resultado :is(.t-g b, .poster-name)')].map(b => b.textContent).sort()"
                ops = "() => [...document.querySelectorAll('[data-a=filtro-set][data-k=situacao]')].map(b => b.textContent.trim())"
                self.assertEqual(pg.evaluate(ops), ["Todas", "Quero", "Em andamento", "Acompanhando", "Concluídos"])
                for k, which_ones in (("andamento", ["Farol Azul", "Mar Alto", "Torre Verde"]), ("acompanhando", ["Vale Cinza"]), ("quero", ["Ilha Azul", "Rio Lua"])):
                    pg.click(f"[data-a=filtro-set][data-k=situacao][data-v={k}]")
                    self.assertEqual(pg.evaluate(names), which_ones, k)
                pg.click("[data-a=filtro-set][data-k=situacao][data-v='']")
                pg.click("[data-a=filtro-set][data-k=tipo][data-v=jogo]")
                self.assertEqual(pg.evaluate(ops)[1:], ["Quero jogar", "Jogando", "Acompanhando", "Jogados"])
                pg.close()

    def test_escrever_a_mao(self):
        """"e se eu quiser adicionar simplesmente escrevendo as infos ao invés de improtar de apis?"."""
        for width in (390, 1280):
            with self.subTest(largura=width):
                self.home(I.movie(1))
                pg = self.open_(width)
                pg.keyboard.press("F2")
                pg.click(".page-sheet [data-a=add-mao]")
                pg.wait_for_selector(".page-sheet #mao-nome")
                self.default_value(pg, "Escrever à mão")
                pg.click(".page-sheet [data-a=mao-salvar]")
                pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('Escreva o nome.')")
                pg.click(".page-sheet [data-a=mao-tipo][data-v=livro]")
                for k, v in (("nome", "Vento Norte"), ("ano", "2004"), ("autores", "Ana Autora"), ("generos", "Aventura, Drama"), ("sinopse", "Uma vila no fim da estrada."), ("paginas", "180")):
                    pg.fill(f"#mao-{k}", v)
                pg.press("#mao-paginas", "Enter")
                pg.wait_for_selector(".page-sheet [data-a=mao-editar]")
                t = S.read()["titulos"][0]
                self.assertEqual((t["nome"], t["tipo"], t["ano"], t["autores"], t["paginas"], t["generos"], t["sinopse"]),
                                 ("Vento Norte", "livro", 2004, ["Ana Autora"], 180, ["Aventura", "Drama"], "Uma vila no fim da estrada."))
                self.assertEqual(pg.locator(".page-sheet [data-a=atualizar], .page-sheet .credit").count(), 0, "sem o Atualizar nem a fonte")
                self.default_value(pg, "A ficha do escrito à mão")
                # o Editar: fechar com mudança pergunta, e o Salvar da pergunta guarda
                pg.click(".page-sheet [data-a=mao-editar]")
                self.assertEqual(pg.locator(".page-sheet [data-a=mao-tipo]").count(), 0, "o tipo não muda")
                pg.fill("#mao-nome", "Vento Norte e Sul")
                pg.keyboard.press("Escape")
                pg.click("#window [data-a=sair-salvar]")
                pg.wait_for_function("() => (document.querySelector('.page-sheet .top-heading') || {}).textContent && document.querySelector('.page-sheet').textContent.includes('Vento Norte e Sul')")
                self.assertEqual(S.read()["titulos"][0]["nome"], "Vento Norte e Sul")
                pg.close()

    def test_a_ficha_em_linhas(self):
        """"catregoria e quenm em linhas separadas"; "atirar esse botão da categoria daqui"."""
        self.home(I.game(1, "Ilha Azul", plataformas=["PC", "Switch"]))
        support.ask_for(self.base, "POST", "/api/categorias", {"acao": "nova", "tipo": "jogo", "nome": "Para dois"})
        pg = self.media_list(1280)
        pg.click("#resultado .poster-cover")
        pg.wait_for_selector(".page-sheet [data-a=quem]")
        self.assertEqual(pg.locator(".page-sheet [data-a=cat-nova-t]").count(), 0)
        # os dois medidos juntos: a janela ainda sobe enquanto abre
        cat, who = pg.evaluate("""() => ['[data-a=cat]', '[data-a=quem]'].map((s) => { const r = document.querySelector('.page-sheet ' + s).closest('.form-field').getBoundingClientRect();
          return [Math.round(r.left), Math.round(r.right), Math.round(r.top), Math.round(r.bottom)]; })""")
        self.assertEqual(cat[:2], who[:2], "os dois na largura toda")
        self.assertGreaterEqual(who[2], cat[3], "o Quem embaixo da Categoria")

    def test_cartoes_fechados_na_mesma_altura(self):
        """"card desalinahdos, n~so pode acontecer nunca"."""
        for name in ("Mar Alto", "A Longa Viagem do Barco Azul pelas Ilhas do Sul e do Norte"):
            self.home(I.series(1, name, I.TODAY, temp=1, ep=4), I.game(1, "Ilha Azul", I.TODAY), I.game(2, "Torre Verde", jogando=True), {"id": "t0000c001", "tipo": "livro", "nome": "Farol Azul", "pagina": 20, "paginas": 200},
                      {"id": "t0000c002", "tipo": "livro", "nome": "Farol Verde", "paginas": 200}, I.game(3, "Vale Cinza"), *[I.movie(i, f"Filme {i}") for i in range(6)])
            for width in (1000, 1280, 1920):
                with self.subTest(nome=name, largura=width):
                    pg = self.open_(width)
                    pg.click("#app .now-fold-all button")
                    pg.wait_for_function("() => document.querySelectorAll('#app .g-mosaic > .card').length > 3 && !document.querySelector('#app .g-mosaic > .card:not(.folded)')")
                    cs = pg.evaluate("[...document.querySelectorAll('#app .g-mosaic > .card')].map(c => { const r = c.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top)]; })")
                    sides = sorted({x for x, _y in cs})
                    self.assertEqual(len(sides), 2, cs)
                    left, rt = (sorted(y for x, y in cs if x == side) for side in sides)
                    self.assertEqual([y for y in left if y <= max(rt) and y not in rt], [], f"cada cartão da esquerda na altura de um da direita ({left}, {rt})")
                    pg.close()
