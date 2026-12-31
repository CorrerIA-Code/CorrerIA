"""A tela num Chromium (playwright), com o servidor de verdade e o TMDB e o IGDB de mentira: adicionar, marcar o
episódio, os jogos, o Voltar do celular, Buscar, Vistos (Selecionar e Alterar), Categorias, Configurações, Sobre e o
padrão da família (ícones, nada passando da largura)."""
import unittest

from tests import support
from tests.support import S

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover (o GitHub instala; sem ele, o teste diz que pulou)
    sync_playwright = None


@unittest.skipIf(sync_playwright is None, "sem o playwright")
class TestScreen(unittest.TestCase):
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

    def open_(self, width=390, theme_name="dark", **context):
        pg = self.nav.new_page(viewport={"width": width, "height": 800}, color_scheme=theme_name, **context)
        pg.set_default_timeout(8000)  # um clique ou uma leitura que não acha o que procura desiste em 8 s, não nos 30 s do Playwright
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        support.open_filters(pg)
        pg.goto(self.base + "/")
        pg.wait_for_selector("#app .card")
        self.addCleanup(pg.close)
        return pg

    def default_value(self, pg, where):
        """O padrão da família: nada passa da largura, todo cartão começa com o ícone e todo botão com texto tem ícone."""
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), pg.viewport_size["width"], where)
        without = pg.evaluate("""[...document.querySelectorAll('.card')].filter(c => !c.querySelector(':scope > .rot .rot-ic svg')).map(c => c.id)""")
        self.assertEqual(without, [], where + ": cartão sem ícone")
        without = pg.evaluate("""[...document.querySelectorAll('button.btn, a.btn, .choice, .line, .chip')].filter(b => b.textContent.trim() && !b.querySelector('svg, .dot')).map(b => b.textContent.trim())""")
        self.assertEqual(without, [], where + ": botão sem ícone")

    def test_adicionar_marcar_e_voltar(self):
        pg = self.open_(has_touch=True)
        self.assertIn("Vamos começar", pg.inner_text("#app"))
        self.default_value(pg, "Agora vazio")
        pg.click("#nav .add")
        pg.wait_for_selector(".posters .poster")
        self.assertEqual(pg.inner_text(".lists-ready .on"), "Em alta", "abre nas listas prontas")
        self.assertFalse(pg.evaluate("document.activeElement.id === 'add-q'"), "no celular, sem o foco no campo: o teclado não sobe")
        self.default_value(pg, "Adicionar")
        pg.fill("#add-q", "estrelas")
        pg.wait_for_function("() => document.querySelectorAll('.posters .poster').length === 1")
        pg.click(".poster:has-text('Mar de Estrelas') .poster-cover")
        pg.wait_for_selector(".page-sheet .top-heading")
        self.assertEqual(pg.inner_text(".dialog-tt"), "Mar de Estrelas")
        self.assertIn("on", pg.get_attribute(".choice[data-v=quero]", "class"))
        self.assertEqual(pg.locator(".page-sheet [data-a=sit]").count(), 2, "0.3.0: só Quero ver e Visto")
        self.assertEqual(pg.locator(".page-sheet .stars").count(), 0, "0.3.0: a nota saiu")
        pg.click(".page-sheet [data-a=proximo]")
        pg.wait_for_function("() => document.querySelector('#f-ep') && document.querySelector('#f-ep').value === '1'")
        self.assertEqual(pg.input_value("#f-temp"), "1")
        pg.click(".page-sheet [data-a=quem-todos]")
        pg.wait_for_selector(".page-sheet .choice.on[data-a=quem-todos]")
        self.default_value(pg, "o título")
        t = S.read()["titulos"][0]
        self.assertEqual((t["situacao"], t["temp"], t["ep"], t["quem"]), ("quero", 1, 1, ["person.ana", "person.beto"]))
        pg.go_back()
        pg.wait_for_selector(".page-sheet #add-q")
        pg.go_back()
        pg.wait_for_selector(".page-sheet", state="detached")
        self.assertIn("Continuar vendo", pg.inner_text("#app"))
        self.assertIn("Novos episódios", pg.inner_text("#app"))
        pg.click("#vendo .plus-one")
        pg.wait_for_function("() => document.querySelector('#vendo').textContent.includes('parou em T1 E2')")
        self.assertEqual(self.errors, [])

    def test_buscar_vistos_mais(self):
        for kind, n, status in (("serie", 202, "quero"), ("filme", 101, "visto"), ("filme", 103, "quero")):
            S.add({"tipo": kind, "tmdb": n, "situacao": status}, "person.beto")
        pg = self.open_(320, "light")
        self.default_value(pg, "Agora")
        pg.click("#nav [data-v=buscar]")
        self.assertEqual(pg.locator("#resultado .heading").count(), 3)
        pg.click('[data-a="filtro-set"][data-k="tipo"][data-v="serie"]')
        pg.wait_for_function("() => document.querySelectorAll('#resultado .heading').length === 1")
        pg.click('[data-a="filtro-set"][data-k="tipo"][data-v=""]')
        pg.click('[data-a="filtro-set"][data-k="situacao"][data-v="visto"]')
        pg.wait_for_function("() => document.querySelectorAll('#resultado .heading').length === 1")
        pg.click("[data-a=filtros]")
        self.assertFalse(pg.is_visible(".sfiltros-chips"), "o Filtros fecha e o aparelho lembra")
        pg.reload()
        pg.wait_for_selector("#app .card")
        pg.click("#nav [data-v=buscar]")
        self.assertFalse(pg.is_visible(".sfiltros-chips"))
        pg.click("[data-a=filtros]")
        # A busca em cima e, embaixo, um cartão só com o Filtros, as caixas e o Agrupar por, sem vão entre eles; A busca na .search-line, com o Abrir
        # tudo ao lado; O Agrupar por e o Ver como, cada um na sua linha, em qualquer largura
        self.assertEqual(pg.evaluate("[...document.querySelector('.sbar').children].map(c => c.className)"), ["search-line", "upper-card"])
        self.assertEqual(pg.locator(".sbar > .search-line > .search #b-text").count(), 1)
        self.assertEqual(pg.evaluate("[...document.querySelector('.sbar > .upper-card').children].map(c => c.className.replace(/ n\\d+$/, ''))"), ["filters-h", "sfiltros-chips", "grouping", "grouping sort", "grouping view-as"], "0.50.0: o Ver como embaixo do Agrupar por")
        pg.fill("#b-text", "zzz")
        self.assertIn("Nenhum título com esses filtros.", pg.inner_text("#resultado"))
        self.default_value(pg, "Mídias")
        self.assertEqual(pg.locator('[data-k="categoria"]').count(), 0, "0.5.0: com todos os tipos, a categoria fica inativa")
        pg.click('[data-a="filtro-set"][data-k="tipo"][data-v="filme"]')
        pg.click('[data-a="filtro-set"][data-k="categoria"][data-v="__criar"]')  # sem nenhuma categoria, a caixa leva a criar
        pg.wait_for_function("() => document.querySelector('#app h1').textContent.includes('Categorias')")
        pg.go_back()
        pg.click("#nav [data-v=vistos]")
        self.assertIn("A Grande Viagem", pg.inner_text("#app"), "0.74.0: abre na primeira aba, Filmes (a ordem dos tipos é a mesma em todas as telas)")
        pg.click("[data-a=hist][data-v=serie]")
        self.assertIn("Nenhuma série vista", pg.inner_text("#app"))
        pg.click("[data-a=hist][data-v=filme]")
        self.assertIn("A Grande Viagem", pg.inner_text("#app"))
        self.default_value(pg, "Vistos")
        pg.click("#nav [data-v=mais]")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('.line-card .line')].map(b => b.dataset.screen)"), ["categorias", "graficos", "relatorio", "config", "sobre"], "0.27.0: no celular, o Mais tem tudo (0.74.0: na ordem dos outros apps)")
        pg.click("[data-a=ir-config]")
        self.assertIn("••••aaaa", pg.inner_text("#app"))
        self.assertIn("não é endossado nem certificado pelo TMDB", pg.inner_text("#tmdb"), "o crédito do TMDB fica no cartão dele")
        self.default_value(pg, "Integrações")
        for tab in ("dados", "aparencia", "opcoes"):
            pg.click(f"[data-a=aba][data-v={tab}]")
            pg.wait_for_timeout(150)
            self.default_value(pg, tab)
        pg.click("[data-a=aba][data-v=aparencia]")
        pg.click(".tsw[data-v=azul]")
        # a resposta do servidor desliga a Cor do dia (no dia em que a cor do dia é o azul, a cor já estava certa antes)
        pg.wait_for_selector("[data-a=aj][data-k=cor_dia][aria-checked=false]")
        pg.wait_for_function("() => getComputedStyle(document.documentElement).getPropertyValue('--accent').trim().toUpperCase() === '#62B5FF'")
        self.assertEqual(S.read()["ajustes"]["cor"], "azul")
        pg.go_back()
        pg.click("[data-a=sobre]")
        self.assertIn("Este módulo · v" + S.VERSION, pg.inner_text("#app"))
        self.assertEqual(pg.locator("#creditos").count(), 0, "0.4.0: De onde vêm os dados saiu do Sobre")
        self.default_value(pg, "Sobre")
        pg.go_back()
        pg.go_back()
        pg.wait_for_function("() => document.querySelector('#app h1').textContent.includes('Concluídos')")
        self.assertEqual(pg.get_attribute("#nav [data-v=vistos]", "aria-current"), "page", "o Voltar do celular volta tela por tela")
        self.assertIn("A Grande Viagem", pg.inner_text("#app"), "a aba de Vistos fica guardada")
        # O + abre no tipo da aba do Concluídos; do Agora, em Tudo
        tab = pg.evaluate("localStorage.getItem('odisseia-vistos') || 'serie'")
        pg.click("#nav .add")
        self.assertEqual(pg.get_attribute("[data-a=add-tipo].on", "data-v"), tab)
        pg.keyboard.press("Escape")
        pg.click("#nav [data-v=agora]")
        pg.click("#nav .add")
        self.assertEqual(pg.get_attribute("[data-a=add-tipo].on", "data-v"), "")
        pg.keyboard.press("Escape")
        self.assertEqual(self.errors, [])

    def test_ja_vi_e_colecao(self):
        pg = self.open_()
        pg.click("#nav .add")
        pg.click("[data-a=add-lista][data-v=avaliados]")
        pg.click("[data-a=add-tipo][data-v=serie]")
        pg.wait_for_selector(".posters .poster-name >> text=Mar de Estrelas")
        pg.click(".poster:has-text('Mar de Estrelas') [data-a=cz-visto]")
        pg.wait_for_selector(".poster.completed .poster-status >> text=Visto")
        t = S.read()["titulos"][0]
        self.assertEqual((t["situacao"], t["temp"], t["ep"]), ("visto", 2, 2), "a série inteira, até o último episódio que saiu")
        self.assertEqual(pg.locator(".poster.completed [data-a=cz-visto]").count(), 0, "vista: sem o Já vi")
        pg.click(".poster:has-text('Casa no Morro') [data-a=cz-quero]")
        pg.wait_for_selector(".poster:has-text('Casa no Morro') .poster-status >> text=Quero ver")
        # No Quero ver, o marcador fica marcado e o mesmo toque tira, com o Desfazer
        bt = ".poster:has-text('Casa no Morro') [data-a=cz-quero]"
        self.assertEqual(pg.get_attribute(bt, "aria-pressed"), "true", "na lista, o marcador marcado")
        self.assertTrue(pg.get_attribute(bt, "aria-label").startswith("Tirar do Quero ver"))
        pg.click(bt)
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('fora da lista')")
        self.assertFalse(any(t["nome"] == "Casa no Morro" for t in S.read()["titulos"]), "o mesmo toque tira da lista")
        self.assertEqual(pg.get_attribute(bt, "aria-pressed"), "false", "fora da lista, o marcador de novo")
        self.assertEqual(pg.locator(".poster:has-text('Casa no Morro') .poster-status").count(), 0)
        pg.click("#toast .toast-a")
        pg.wait_for_selector(".poster:has-text('Casa no Morro') .poster-status >> text=Quero ver")
        self.assertTrue(any(t["nome"] == "Casa no Morro" and t["situacao"] == "quero" for t in S.read()["titulos"]), "o Desfazer põe de volta")
        pg.click("[data-a=add-mais]")
        pg.wait_for_function("() => document.querySelectorAll('.posters .poster').length === 2 && !document.querySelector('[data-a=add-mais]')")  # a página 2 só tem um item estragado
        pg.click("[data-a=add-tipo][data-v='']")
        pg.fill("#add-q", "grande viagem")
        pg.wait_for_selector(".poster-name >> text=Coleção A Grande Viagem")
        self.assertEqual(pg.locator(".poster:has-text('A Grande Viagem 3') [data-a=cz-visto]").count(), 0, "o que ainda não saiu não tem o Já vi")
        pg.click(".poster:has-text('Coleção A Grande Viagem') .poster-cover")
        pg.wait_for_selector(".page-sheet [data-a=col-todos][data-v=visto]")
        self.assertIn("sai em 01/06/2027", pg.inner_text(".page-sheet"))
        self.default_value(pg, "a coleção")
        pg.click(".page-sheet [data-a=col-todos][data-v=visto]")
        pg.wait_for_function("() => document.querySelectorAll('.page-sheet .poster.completed').length === 2")
        names = sorted((x["nome"], x["situacao"]) for x in S.read()["titulos"] if x["tipo"] == "filme")
        self.assertEqual(names, [("A Grande Viagem", "visto"), ("A Grande Viagem 2", "visto")], "o que ainda não saiu fica de fora")
        pg.click(".page-sheet .poster-cover >> nth=0")
        pg.wait_for_selector(".page-sheet [data-a=abrir-colecao]")
        pg.go_back()
        pg.wait_for_selector(".page-sheet [data-a=col-todos]")
        pg.go_back()
        pg.wait_for_selector(".page-sheet #add-q")
        self.assertEqual(pg.input_value("#add-q"), "grande viagem", "o Voltar volta janela por janela")
        pg.go_back()
        pg.wait_for_selector(".page-sheet", state="detached")
        self.assertEqual(self.errors, [])

    def test_colecoes_no_mais(self):
        pg = self.open_()
        pg.click("#nav .add")
        pg.click("[data-a=add-lista][data-v=populares]")
        pg.click("[data-a=add-tipo][data-v=filme]")
        pg.wait_for_selector(".poster:has-text('A Grande Viagem') [data-a=cz-colecao]")
        pg.click(".poster:has-text('A Grande Viagem 2') [data-a=cz-colecao]")
        pg.wait_for_selector(".page-sheet [data-a=col-todos]")
        pg.go_back()
        pg.wait_for_selector(".page-sheet [data-a=add-lista]")
        pg.click("[data-a=add-lista][data-v=colecoes]")
        pg.wait_for_selector(".poster:has-text('Coleção A Grande Viagem') [data-a=cz-col-todos][data-v=visto]")
        self.default_value(pg, "Coleções")
        pg.click(".poster:has-text('Coleção A Grande Viagem') [data-a=cz-col-todos][data-v=visto]")
        pg.wait_for_selector(".poster:has-text('Coleção A Grande Viagem') .poster-status >> text=Visto")
        self.assertEqual(sorted((t["nome"], t["situacao"]) for t in S.read()["titulos"]), [("A Grande Viagem", "visto"), ("A Grande Viagem 2", "visto")],
                         "Já vi todos direto na capa: só os que já saíram")
        self.assertIn("2 filmes postos na lista", pg.inner_text("#toast"))
        pg.click("[data-a=add-tipo][data-v=serie]")
        self.assertEqual(pg.locator("[data-a=add-lista][data-v=colecoes]").count(), 0, "nas séries, sem Coleções")
        self.assertEqual(self.errors, [])

    def test_categorias(self):
        """Como no MemorIA: cada categoria com a cor dela; o toque abre o nome e a cor; a escolha no título, com a bolinha na cor, e a Nova ali
        mesmo."""
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"})
        pg = self.open_()
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-categorias]")
        pg.click("#cat-filme [data-a=cat-abrir]")
        pg.wait_for_selector(".page-sheet #cat-nome")
        self.assertEqual(pg.get_attribute(".page-sheet .tsw.on", "data-v"), "vermelho", "começa numa cor livre")
        pg.fill("#cat-nome", "Para ver em família")
        pg.click(".page-sheet .tsw[data-v=azul]")
        self.default_value(pg, "Nova categoria")
        pg.focus("#cat-nome")
        pg.keyboard.press("Enter")
        pg.wait_for_selector(".page-sheet", state="detached")
        self.assertEqual([(c["nome"], c["cor"]) for c in S.read()["categorias"]["filme"]], [("Para ver em família", "azul")])
        pg.click("#cat-filme .cat-line:has-text('Para ver em família')")
        pg.wait_for_selector(".page-sheet #cat-nome")
        pg.fill("#cat-nome", "Em família")
        pg.click(".page-sheet .tsw[data-v=verde]")
        self.assertEqual(pg.inner_text(".page-sheet [data-a=cat-salvar]").strip(), "Salvar", "a que já existe: Salvar")
        pg.click(".page-sheet [data-a=cat-salvar]")
        pg.wait_for_selector(".page-sheet", state="detached")
        self.assertEqual([(c["nome"], c["cor"]) for c in S.read()["categorias"]["filme"]], [("Em família", "verde")])
        self.default_value(pg, "Categorias")
        # Aqui, o + cria uma categoria, com o tipo à escolha. O nome é sempre Adicionar; a coisa vai no aria-label («Adicionar: nova categoria») e no
        # title
        self.assertEqual(pg.get_attribute("#nav .add", "aria-label"), "Adicionar: nova categoria")
        self.assertIn(pg.get_attribute("#nav .add", "title"), ("Nova categoria", "Adicionar: nova categoria (F2)"), "com o mouse em cima, a dica do F2")
        pg.click("#nav .add")
        pg.wait_for_selector(".page-sheet #cat-nome")
        self.assertEqual(pg.inner_text(".dialog-tt"), "Nova categoria")
        self.assertGreater(pg.locator(".page-sheet [data-a=cat-tipo]").count(), 1, "o tipo da categoria nova")
        pg.click(".page-sheet [data-a=cat-tipo][data-v=filme]")
        # A nova, Adicionar
        self.assertEqual(pg.inner_text(".page-sheet [data-a=cat-salvar]").strip(), "Adicionar")
        # O Adicionar e abrir outro grava e deixa a janela limpa
        self.assertEqual(pg.inner_text(".page-sheet [data-a=cat-outro]").strip(), "Adicionar e abrir outro")
        pg.fill("#cat-nome", "Dramas")
        pg.click(".page-sheet [data-a=cat-outro]")
        pg.wait_for_function("() => document.querySelector('#cat-nome') && document.querySelector('#cat-nome').value === ''")
        self.assertEqual(pg.inner_text(".dialog-tt"), "Nova categoria", "a janela fica aberta")
        self.assertIn("Adicionado. Pode adicionar o próximo.", pg.inner_text("#toast"))
        self.assertEqual([c["nome"] for c in S.read()["categorias"]["filme"]], ["Em família", "Dramas"])
        pg.fill("#cat-nome", "Comédias")
        pg.click(".page-sheet [data-a=cat-salvar]")
        pg.wait_for_selector(".page-sheet", state="detached")
        self.assertEqual([c["nome"] for c in S.read()["categorias"]["filme"]], ["Em família", "Dramas", "Comédias"])
        pg.click("#cat-filme .cat-line:has-text('Comédias')")
        pg.wait_for_selector(".page-sheet #cat-nome")
        pg.click(".page-sheet [data-a=conf]")
        pg.click(".page-sheet [data-a=cat-apagar]")
        pg.wait_for_selector(".page-sheet", state="detached")
        pg.click("#nav [data-v=agora]")
        self.assertEqual(pg.get_attribute("#nav .add", "aria-label"), "Adicionar")
        pg.click("#quero .heading")
        pg.click(".page-sheet [data-a=cat] >> text=Em família")
        pg.wait_for_selector(".page-sheet .choice.color.on >> text=Em família")
        self.assertEqual(S.read()["titulos"][0]["categoria"], S.read()["categorias"]["filme"][0]["id"])
        # Sem a Nova; as categorias nascem em Mais › Categorias
        self.assertEqual(pg.locator(".page-sheet [data-a=cat-nova-t]").count(), 0)
        support.ask_for(self.base, "POST", "/api/categorias", {"acao": "nova", "tipo": "filme", "nome": "Clássicos"})
        pg.go_back()
        pg.wait_for_selector(".page-sheet", state="detached")
        pg.reload()
        pg.click("#quero .heading")
        pg.click(".page-sheet [data-a=cat] >> text=Clássicos")
        pg.wait_for_selector(".page-sheet .choice.color.on >> text=Clássicos")
        cs = S.read()["categorias"]["filme"]
        self.assertEqual(([c["nome"] for c in cs], S.read()["titulos"][0]["categoria"]), (["Em família", "Dramas", "Clássicos"], cs[2]["id"]))
        self.default_value(pg, "o título")
        pg.go_back()
        pg.wait_for_selector("#quero .cat-tag >> text=Clássicos")
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-categorias]")
        pg.click("#cat-filme .cat-line:has-text('Clássicos')")
        pg.click(".page-sheet [data-a=conf]")
        self.assertIn("fica sem categoria", pg.inner_text(".page-sheet"))
        pg.click(".page-sheet [data-a=cat-apagar]")
        pg.wait_for_selector(".page-sheet", state="detached")
        self.assertEqual(([c["nome"] for c in S.read()["categorias"]["filme"]], S.read()["titulos"][0]["categoria"]), (["Em família", "Dramas"], ""))
        self.assertEqual(self.errors, [])

    def test_vistos_selecionar_e_alterar(self):
        """Vistos (o que está salvo como visto), Capas ou Lista, o filtro da categoria e o Selecionar com o Alterar (a categoria e quem, com o
        Desfazer), como no InventarIA."""
        for n in (101, 105, 103):
            S.add({"tipo": "filme", "tmdb": n, "situacao": "visto"}, "person.ana")
        S.add({"tipo": "serie", "tmdb": 204, "situacao": "visto"})
        d = S.read()
        c = S.R.change_categories(d, {"acao": "nova", "tipo": "filme", "nome": "Sessão da tarde"})
        S.save_titles(d)
        pg = self.open_()
        pg.click("#nav [data-v=vistos]")
        pg.click("[data-a=hist][data-v=filme]")
        self.assertEqual(pg.locator("#vistos .line-heading").count(), 3)
        self.assertEqual(pg.inner_text("#vistos .line-heading >> nth=0 >> .av"), "A", "quem fica na linha do título")
        pg.click("[data-a=modo][data-v=lista]")
        self.assertEqual(pg.locator("#vistos .short").count(), 3)
        self.assertEqual(pg.locator("#vistos .front-cover").count(), 0, "a lista menor, sem as capas")
        self.default_value(pg, "Vistos em lista")
        pg.click("[data-a=sel-comecar]")
        pg.click("#vistos .heading:has-text('A Grande Viagem 2')")
        pg.click("#vistos .heading:has-text('Farol Distante')")
        self.assertEqual(pg.inner_text(".sel-n"), "2 selecionados")
        pg.click("[data-a=sel-alterar]")
        pg.wait_for_selector(".page-sheet [data-a=lote-aplicar][disabled]")
        self.default_value(pg, "Alterar")
        pg.click(".page-sheet [data-a=lote-cat] >> text=Sessão da tarde")
        pg.click(".page-sheet [data-a=lote-quem][data-v=__ninguem__]")
        pg.click(".page-sheet [data-a=lote-quem][data-v='person.beto']")
        pg.click(".page-sheet [data-a=lote-aplicar]")
        pg.wait_for_selector(".page-sheet", state="detached")
        self.assertIn("2 títulos alterados", pg.inner_text("#toast"))
        ts = {t["nome"]: t for t in S.read()["titulos"]}
        self.assertEqual([(ts[n]["categoria"], ts[n]["quem"]) for n in ("A Grande Viagem 2", "Farol Distante")], [(c["id"], ["person.beto"])] * 2)
        self.assertEqual((ts["A Grande Viagem"]["categoria"], ts["A Grande Viagem"]["quem"]), ("", ["person.ana"]))
        self.assertEqual(pg.inner_text(".sel-n"), "Selecionar", "feita a alteração, os títulos ficam desmarcados")
        pg.click("#toast .toast-a")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('Desfeito')")
        ts = {t["nome"]: t for t in S.read()["titulos"]}
        self.assertEqual([(ts[n]["categoria"], ts[n]["quem"]) for n in ("A Grande Viagem 2", "Farol Distante")], [("", ["person.ana"])] * 2, "o Desfazer volta como era")
        pg.go_back()
        pg.wait_for_selector("[data-a=sel-comecar]")
        self.assertEqual(pg.locator("#vistos .brand-mark").count(), 0, "o Voltar do celular sai do Selecionar")
        S.R.batch(d := S.read(), [{"id": ts["Farol Distante"]["id"], "campos": {"categoria": c["id"]}}], None)
        S.save_titles(d)
        pg.reload()
        pg.wait_for_selector("#app .card")
        pg.click("#nav [data-v=vistos]")
        self.assertEqual(pg.locator("#vistos .short").count(), 3, "o aparelho lembra a Lista e a aba")
        # A categoria numa caixa, como nos Filtros do Buscar
        pg.click('[data-a="filtro-set"][data-k="vcat"][data-v="%s"]' % (c["id"],))
        self.assertEqual(pg.locator("#vistos .line-heading").count(), 1)
        # A categoria no Filtros com a bolinha e, escolhida, na cor dela; o título do grupo e os botões com a medida do título de grupo e da escolha
        chip = '[data-a="filtro-set"][data-k="vcat"][data-v="%s"]' % (c["id"],)
        self.assertEqual(pg.evaluate("(s) => { const b = document.querySelector(s); return [b.classList.contains('color'), !!b.querySelector('.dot'), b.style.getPropertyValue('--c') !== ''] }", chip), [True, True, True])
        color = pg.evaluate("""(s) => { const b = document.querySelector(s), h = b.style.getPropertyValue('--c').trim().replace('#', '');
          const rgb = 'rgb(' + [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16)).join(', ') + ')';
          return [getComputedStyle(b).borderTopColor, rgb, getComputedStyle(b).backgroundColor]; }""", chip)
        self.assertEqual(color[0], color[1], "escolhida, a borda na cor da categoria e não na do app")
        self.assertNotEqual(color[2], "rgba(0, 0, 0, 0)", "escolhida, o fundo leva a cor da categoria")
        med = pg.evaluate("""() => { const f = (s, p) => getComputedStyle(document.querySelector(s))[p];
          const ch = '[data-a="filtro-set"][data-k="vcat"][data-v=""]', t = '.fg-l';
          return [f(t, 'fontSize'), f(t, 'fontWeight'), f(t, 'lineHeight'), Math.round(document.querySelector(t + ' svg').getBoundingClientRect().width),
                  Math.round(document.querySelector(ch).getBoundingClientRect().height), f(ch, 'borderTopWidth'), f(ch, 'borderTopLeftRadius'), f(ch, 'fontSize'), f(ch, 'fontWeight')]; }""")
        # a borda de 1.5px sai 1px numa tela de densidade 1 (o Chromium arredonda a borda ao pixel), como a da .choice
        self.assertIn(med.pop(5), ("1px", "1.5px"))
        self.assertEqual(med, ["14px", "500", "18.2px", 18, 50, "12px", "14px", "500"], "o Filtros com a medida do título de grupo e da escolha")
        pg.click('[data-a="filtro-set"][data-k="vcat"][data-v="sem"]')
        self.assertEqual(pg.locator("#vistos .line-heading").count(), 2)
        self.default_value(pg, "Vistos filtrados")
        pg.click('[data-a="filtro-set"][data-k="vcat"][data-v=""]')
        pg.click("#vistos .heading >> nth=0", button="right")  # segurar o dedo começa o Selecionar com ele marcado
        self.assertEqual(pg.inner_text(".sel-n"), "1 selecionado")
        pg.click("[data-a=sel-todos]")
        self.assertEqual(pg.inner_text(".sel-n"), "3 selecionados")
        pg.click("[data-a=sel-todos]")
        self.assertEqual(pg.inner_text(".sel-n"), "Selecionar")
        pg.click("[data-a=sel-fim]")
        pg.wait_for_selector("[data-a=sel-comecar]")
        pg.click("#nav [data-v=buscar]")
        pg.click("[data-a=sel-comecar]")
        pg.click("#resultado .heading:has-text('Casa no Morro')")
        self.assertEqual(pg.locator("#resultado .line-heading.outside").count(), 3, "uma seleção é de um tipo só")
        # O Apagar ao lado do Alterar, com o Desfazer
        self.assertEqual(pg.eval_on_selector_all(".selbar .btn", "bs => bs.map(b => b.textContent.trim())"), ["Apagar", "Alterar 1 título"])
        pg.click("[data-a=sel-apagar]")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('1 título apagado')")
        self.assertNotIn("Casa no Morro", [t["nome"] for t in S.read()["titulos"]])
        pg.wait_for_selector("[data-a=sel-comecar]")
        pg.click("#toast .toast-a")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('Desfeito')")
        self.assertIn("Casa no Morro", [t["nome"] for t in S.read()["titulos"]])
        pg.wait_for_selector("#resultado .heading:has-text('Casa no Morro')")
        self.assertEqual(self.errors, [])

    def test_categoria_na_linha_agrupar_e_campos(self):
        """A categoria tocável em cada linha (abre só a escolha dela), Agrupar por (a categoria ou o gênero, os grupos fecham), o Buscar com a
        categoria só com um tipo, a categoria de todos numa coleção e os campos das janelas que fecham."""
        for n in (101, 103):
            S.add({"tipo": "filme", "tmdb": n, "situacao": "visto"}, "person.ana")
        d = S.read()
        c = S.R.change_categories(d, {"acao": "nova", "tipo": "filme", "nome": "Favoritos"})
        S.save_titles(d)
        pg = self.open_()
        pg.click("#nav [data-v=vistos]")
        self.assertIn("Concluídos", pg.inner_text("#app h1"), "0.5.0: o nome que serve também para os jogos")
        pg.click("[data-a=hist][data-v=filme]")
        # Sem categoria, nada na linha (o «+ Categoria» tracejado saiu); escolhe-se na janela do título
        self.assertEqual(pg.locator("#vistos .line-heading:has-text('Farol Distante') .cat-tag").count(), 0)
        pg.click("#vistos .heading:has-text('Farol Distante')")
        pg.wait_for_selector(".page-sheet [data-a=cat]")
        self.assertEqual(pg.inner_text(".dialog-tt"), "Farol Distante")
        pg.click(".page-sheet [data-a=cat] >> text=Favoritos")
        pg.wait_for_selector(".page-sheet [data-a=cat].on >> text=Favoritos")
        pg.keyboard.press("Escape")
        pg.wait_for_selector(".page-sheet", state="detached")
        self.assertEqual(next(t for t in S.read()["titulos"] if t["nome"] == "Farol Distante")["categoria"], c["id"])
        self.assertIn("Favoritos", pg.inner_text("#vistos .line-heading:has-text('Farol Distante') .cat-tag"))
        self.assertEqual([t.strip() for t in pg.locator(".grouping:not(.view-as, .sort) .grouping-seg button").all_inner_texts()], ["Categoria", "Gênero", "Nenhum"], "0.12.0: Categoria, Gênero e o Nenhum por último")
        # Fora do cartão, logo embaixo do Filtros, as duas linhas do mesmo tamanho
        # O Filtros fechado sempre diz o que vale (sem nada escolhido, a primeira caixa)
        is_open = pg.get_attribute(".sbar .filters-h", "aria-expanded") == "true"
        if is_open:
            pg.click(".sbar .filters-h")
        self.assertRegex(" ".join(pg.inner_text(".sbar .filters-h").split()), r"^Filtros · .+", "fechado, o que vale ao lado")
        if is_open:
            pg.click(".sbar .filters-h")
        fh, ah = pg.locator(".sbar .filters-h").bounding_box(), pg.locator(".sbar .grouping-l >> nth=0").bounding_box()
        self.assertTrue(abs(fh["height"] - ah["height"]) < 1 and pg.evaluate("getComputedStyle(document.querySelector('.grouping-l')).fontSize") == "15px", f"Filtros e Agrupar por iguais ({fh}, {ah})")
        vh = pg.locator(".sbar #view-as-l").bounding_box()
        self.assertLess(abs(vh["height"] - ah["height"]), 1, "o Ver como do tamanho do Agrupar por")
        # Um cartão só, com o fundo, a borda, os cantos e o respiro dos cartões do app; as categorias abertas dentro dele 0.50.0: embaixo do Agrupar
        # por, o Ver como (as Capas e a Lista), uma linha como ele
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('.sbar > .upper-card > *')].map(c => c.className)"), ["filters-h", "sfiltros-chips", "grouping", "grouping sort", "grouping view-as"])
        style = "(s => [s.backgroundColor, s.borderTopWidth, s.borderTopColor, s.borderTopLeftRadius])(getComputedStyle(document.querySelector(%r)))"
        self.assertEqual(pg.evaluate(style % ".sbar > .upper-card"), pg.evaluate(style % "#vistos .gcard"), "o cartão com o visual dos outros")
        self.assertEqual(pg.evaluate("(s => [s.paddingTop, s.paddingBottom, s.paddingLeft])(getComputedStyle(document.querySelector('.sbar > .upper-card')))"),
                         ["4px", "4px", "14px"], "0.50.0: o respiro do .upper-list dos outros apps")
        if is_open:
            pg.click(".sbar .filters-h")
        fh, ah = pg.locator(".sbar .filters-h").bounding_box(), pg.locator(".sbar .grouping-l >> nth=0").bounding_box()
        self.assertLess(abs(fh["y"] + fh["height"] - ah["y"]), 1, "fechado o Filtros, o Agrupar por logo embaixo, sem vão")
        if is_open:
            pg.click(".sbar .filters-h")
        wid = pg.evaluate("[...document.querySelectorAll('.grouping .grouping-seg')].map(g => [...g.querySelectorAll('button')].map(b => Math.round(b.getBoundingClientRect().width)))")
        self.assertEqual([len(set(g)) for g in wid], [1, 1, 1], f"em cada linha, as escolhas do mesmo tamanho ({wid})")
        pg.click("[data-a=agrupar][data-v=categoria]")
        # Cada grupo é um cartão
        groups = "[...document.querySelectorAll('#vistos .gcard > .rot')].map(g => [g.querySelector('h2').textContent.trim(), g.querySelector('.cont').textContent.trim()])"
        self.assertEqual(pg.evaluate(groups), [["Favoritos", "1 filme"], ["Sem categoria", "1 filme"]], "a contagem fora do título (na tela, só o número)")
        self.assertEqual(pg.locator("#vistos .gcard > .rot .rot-ic.color").count(), 1, "a categoria com o ícone na cor dela")
        # O Concluídos também tem o Procurar, com o Fechar tudo ao lado, como o Buscar. O fold-all.js mostra o botão no quadro seguinte ao desenho
        # da lista (request_animation_frame): ler antes dele, no GitHub, dava a linha sem ele
        pg.wait_for_selector(".sbar > .search-line > .fold-all-button:not([hidden])")
        self.assertEqual(pg.inner_text(".sbar > .search-line > .fold-all-button").strip(), "Fechar tudo")
        self.assertEqual(" ".join(pg.inner_text("#vistos > .ssum").split()), "2 filmes Selecionar", "a contagem e o Selecionar")
        pg.fill("#v-text", "farol")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('#vistos .line-heading .t-name, #vistos .line-heading .t-n, #vistos .line-heading b')].map(b => b.textContent.trim())[0]"), "Farol Distante", "o Procurar do Concluídos")
        self.assertEqual(pg.locator("#vistos .line-heading").count(), 1)
        pg.fill("#v-text", "zzz")
        self.assertIn("Nada com esse nome. Tente outra palavra.", pg.inner_text("#app"))
        pg.click("[data-a=v-limpar]")
        self.assertEqual((pg.input_value("#v-text"), pg.locator("#vistos .line-heading").count()), ("", 2), "o Limpar")
        pg.click(".grouping-l")
        self.assertTrue(pg.is_hidden(".grouping-seg") and pg.inner_text(".grouping-val").strip() == "· Categoria", "o título fecha o bloco, com o escolhido ao lado")
        pg.click(".grouping-l")
        pg.click("[data-a=agrupar][data-v=genero]")
        self.assertEqual(pg.evaluate(groups), [["Aventura", "1 filme"], ["Suspense", "1 filme"]], "o primeiro gênero de cada um")
        pg.click("#vistos .gcard > .rot >> text=Aventura")
        pg.wait_for_selector("#vistos .gcard.folded")
        self.assertEqual(pg.locator("#vistos .line-heading:visible").count(), 1, "o grupo fecha")
        self.default_value(pg, "Concluídos agrupados")
        pg.reload()
        pg.wait_for_selector("#app .card")
        pg.click("#nav [data-v=vistos]")
        self.assertEqual((pg.locator("#vistos .gcard").count(), pg.locator("#vistos .gcard.folded").count()), (2, 1), "o aparelho lembra")
        pg.click("[data-a=agrupar][data-v='']")
        # O Nenhum num grupo só
        pg.wait_for_selector("#vistos .gcard h2 >> text=Filmes")
        self.assertEqual(pg.locator("#vistos .gcard h2").all_inner_texts(), ["Filmes"], "Nenhum: um cartão só, com o nome da aba (quantos são, a linha de cima diz)")
        pg.wait_for_selector(".sbar .fold-all-button:not([hidden])")
        self.assertEqual(pg.locator(".sbar .fold-all-button:not([hidden])").count(), 1, "Nenhum: o Abrir tudo à vista")
        # a categoria de todos numa coleção; os campos das janelas fecham pelo título
        pg.click("#nav .add")
        pg.fill("#add-q", "grande viagem")
        pg.click(".poster:has-text('Coleção A Grande Viagem') .poster-cover")
        pg.wait_for_selector(".page-sheet [data-a=col-cat]")
        self.default_value(pg, "a coleção com a categoria")
        pg.click(".page-sheet [data-a=col-cat] >> text=Favoritos")
        pg.click(".page-sheet [data-a=col-todos][data-v=visto]")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('Categoria de todos: Favoritos')")
        self.assertEqual(sorted((t["nome"], t["categoria"] == c["id"]) for t in S.read()["titulos"] if t["nome"].startswith("A Grande")),
                         [("A Grande Viagem", True), ("A Grande Viagem 2", True)], "os novos e os que já estavam")
        pg.wait_for_selector(".page-sheet .poster .cat-tag >> text=Favoritos")
        pg.click(".page-sheet .fold-field >> text=3 filmes")
        self.assertFalse(pg.is_visible(".page-sheet .posters"), "o campo fecha pelo título")
        pg.go_back()
        pg.go_back()
        pg.wait_for_selector(".page-sheet", state="detached")
        pg.click("#nav [data-v=buscar]")
        pg.click("#resultado .heading >> nth=0")
        pg.click(".page-sheet .fold-field >> text=Quem")
        self.assertTrue(pg.locator(".page-sheet .form-field:has(.fold-field:has-text('Quem'))").evaluate("c => c.classList.contains('is-closed')"))
        # Fechado, o escolhido ao lado do título (Quem · Ana); aberto, não
        val = pg.locator(".page-sheet .fold-field:has-text('Quem') .fl-val")
        self.assertTrue(val.is_visible() and val.inner_text().startswith("· "), f"Quem fechado: o escolhido ao lado ({val.inner_text() if val.count() else ''})")
        status = pg.locator(".page-sheet .fold-field:has-text('Situação') .fl-val")
        self.assertFalse(status.is_visible(), "aberto, sem o escolhido no título")
        # Fechado sem nada escrito, «Nenhuma» (as Notas, a Observação) ou «Nenhum»
        empties = pg.evaluate("[...document.querySelectorAll('.page-sheet .fold-field')].map(r => [r.dataset.campo, (r.querySelector('.fl-val') || {}).textContent || ''])")
        self.assertTrue(all(v.startswith("· ") for _, v in empties), f"todo campo tem o que vale, também o vazio ({empties})")
        self.default_value(pg, "o título com um campo fechado")
        pg.go_back()
        pg.click("#resultado .heading >> nth=1")
        self.assertTrue(pg.locator(".page-sheet .form-field:has(.fold-field:has-text('Quem'))").evaluate("c => c.classList.contains('is-closed')"), "fechado em todos os títulos")
        self.assertEqual(self.errors, [])

    def test_jogos(self):
        """Os jogos pelo IGDB: a conta em Integrações, as listas, Já joguei, a coleção inteira e Onde jogar."""
        pg = self.open_()
        self.assertIn("Conecte a conta grátis da Twitch", pg.inner_text("#comeco"), "sem a conta do IGDB, o Vamos começar diz o passo")
        pg.click("#comeco [data-a=ir-config]")
        pg.fill("#f-igdb-id", support.IGDB_ID)
        pg.fill("#f-igdb-secret", support.IGDB_SECRET)
        pg.keyboard.press("Enter")
        pg.wait_for_selector("#igdb .status:not(.error)")
        self.assertEqual(S.igdb_account(), (support.IGDB_ID, support.IGDB_SECRET))
        self.default_value(pg, "Integrações com o IGDB")
        pg.click("#nav .add")
        pg.click("[data-a=add-tipo][data-v=jogo]")
        pg.wait_for_selector(".poster:has-text('Ilha dos Ventos')")
        # Dentro, só «Procurar»; o que ele acha vai no nome
        self.assertEqual((pg.get_attribute("#add-q", "placeholder"), pg.get_attribute("#add-q", "aria-label")), ("Procurar", "Procurar pelo nome do jogo"))
        self.assertEqual(pg.inner_text("[data-a=add-lista][data-v=populares]"), "Mais jogados")
        pg.click(".poster:has-text('Torre do Relógio 2') [data-a=cz-visto]")
        pg.wait_for_selector(".poster:has-text('Torre do Relógio 2') .poster-status >> text=Jogado")
        pg.click(".poster:has-text('Torre do Relógio 2') [data-a=cz-colecao]")
        pg.wait_for_selector(".page-sheet [data-a=col-todos][data-v=visto]")
        self.assertIn("Já joguei todos", pg.inner_text(".dialog-footer"))
        self.default_value(pg, "a coleção de jogos")
        pg.click(".page-sheet [data-a=col-todos][data-v=visto]")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('Saga da Torre')")
        self.assertIn("1 jogo posto na lista como Jogado", pg.inner_text("#toast"))
        pg.go_back()
        pg.fill("#add-q", "ilha")
        pg.wait_for_selector(".poster:has-text('Ilha dos Ventos') [data-a=cz-quero]")
        pg.click(".poster:has-text('Ilha dos Ventos') .poster-cover")
        pg.wait_for_selector(".page-sheet .top-heading")
        self.assertIn("Quero jogar", pg.inner_text(".page-sheet [data-a=sit][data-v=quero]"))
        # As plataformas em português, para tocar em onde a casa joga
        self.assertEqual(pg.locator(".page-sheet [data-a=plataforma]").all_inner_texts(), ["Switch", "Navegador"])
        self.default_value(pg, "o jogo")
        pg.click(".page-sheet [data-a=atualizar]")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('IGDB')")
        pg.go_back()
        pg.go_back()
        pg.wait_for_selector(".page-sheet", state="detached")
        pg.click("#nav [data-v=agora]")
        self.assertIn("Quero jogar", pg.inner_text("#app"))
        pg.click("#nav [data-v=vistos]")
        pg.click("[data-a=hist][data-v=jogo]")
        self.assertEqual(pg.locator("#vistos .line-heading").count(), 2)
        self.assertEqual(sorted(t["nome"] for t in S.read()["titulos"] if t["situacao"] == "visto"), ["Torre do Relógio", "Torre do Relógio 2"])
        self.assertEqual(self.errors, [])

    def test_livros(self):
        """Os livros pela Open Library: ligar em Opções, a busca, Já li, o título com o autor e o código de barras."""
        pg = self.nav.new_page(viewport={"width": 390, "height": 800}, color_scheme="dark")
        pg.set_default_timeout(8000)
        self.addCleanup(pg.close)
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        # uma câmera e um leitor de código de barras de mentira (o ISBN inventado de A Torre de Vidro)
        pg.add_init_script("""
            navigator.mediaDevices.getUserMedia = async () => document.createElement('canvas').captureStream();
            window.BarcodeDetector = class { async detect() { return [{ rawValue: '123' }, { rawValue: '9786500000023' }]; } };
        """)
        pg.goto(self.base + "/")
        pg.wait_for_selector("#app .card")
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=opcoes]")
        self.assertEqual(pg.get_attribute("[data-a=aj-tipo][data-k=livro]", "aria-checked"), "false", "os livros começam desligados")
        pg.click("[data-a=aj-tipo][data-k=livro]")
        pg.wait_for_selector("[data-a=aj-tipo][data-k=livro][aria-checked=true]")
        self.default_value(pg, "Opções com os livros")
        pg.click("#nav .add")
        pg.click("[data-a=add-tipo][data-v=livro]")
        pg.wait_for_selector("[data-a=add-codigo]")
        self.assertEqual(pg.get_attribute("#add-q", "aria-label"), "Procurar pelo nome do livro, autor ou ISBN")
        self.assertEqual(pg.locator("[data-a=add-lista]").count(), 0, "os livros não têm listas prontas")
        self.assertIn("Open Library", pg.inner_text(".page-sheet .credit"))
        self.default_value(pg, "Adicionar livros")
        pg.fill("#add-q", "farol das")
        pg.wait_for_selector(".poster:has-text('O Farol das Marés')")
        self.assertIn("Ana Autora", pg.inner_text(".poster"))
        self.assertIn("api/img/ol_M/5001.jpg", pg.get_attribute(".poster img", "src"))
        self.assertEqual(pg.get_attribute(".poster [data-a=cz-visto]", "aria-label"), "Já li O Farol das Marés")
        pg.click(".poster [data-a=cz-visto]")
        pg.wait_for_selector(".poster .poster-status >> text=Lido")
        pg.click(".poster .poster-cover")
        pg.wait_for_selector(".page-sheet .top-heading")
        sheet = pg.inner_text(".page-sheet:last-of-type")
        for txt in ("Quero ler", "Lido", "Autor", "Ana Autora", "320 páginas", "ISBN 9786500000016", "Open Library", "Uma faroleira"):
            self.assertIn(txt, sheet)
        self.assertNotIn("Onde assistir", sheet)
        self.default_value(pg, "o livro")
        pg.click(".page-sheet [data-a=atualizar]")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('Open Library')")
        pg.go_back()
        pg.wait_for_selector("#add-q")
        # o código de barras: a câmera abre por cima, o número vai para a busca e o Voltar fecha a câmera
        pg.click("[data-a=add-limpar]")
        pg.click("[data-a=add-codigo]")
        pg.wait_for_selector(".poster:has-text('A Torre de Vidro')")
        self.assertEqual(pg.input_value("#add-q"), "9786500000023")
        self.assertEqual(pg.locator(".code-cam").count(), 0)
        pg.click(".poster [data-a=cz-quero]")
        pg.wait_for_selector(".poster .poster-status >> text=Quero ler")
        pg.go_back()
        pg.wait_for_selector(".page-sheet", state="detached")
        pg.click("#nav [data-v=agora]")
        self.assertIn("A Torre de Vidro", pg.inner_text("#quero-ler"))
        self.assertIn("Beto Escritor", pg.inner_text("#quero-ler"))
        self.default_value(pg, "Agora com os livros")
        pg.click("#nav [data-v=vistos]")
        pg.click("[data-a=hist][data-v=livro]")
        self.assertIn("O Farol das Marés", pg.inner_text("#vistos"))
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-categorias]")
        self.assertIn("Livros", pg.inner_text("#app"))
        self.assertEqual(self.errors, [])

    def test_codigo_de_barras_sem_camera(self):
        d = S.read()
        d["ajustes"]["tipos"] = {"filme": False, "serie": False, "jogo": False, "livro": True}
        S.save_titles(d)
        pg = self.nav.new_page(viewport={"width": 320, "height": 700}, color_scheme="light")
        pg.set_default_timeout(8000)
        self.addCleanup(pg.close)
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        pg.add_init_script("delete window.BarcodeDetector; window.BarcodeDetector = undefined; delete window.BarcodeDetector;")
        pg.goto(self.base + "/")
        pg.wait_for_selector("#app .card")
        self.assertEqual(pg.locator("#comeco [data-v=integracoes]").count(), 0, "só os livros: não falta conta nenhuma")
        pg.click("#nav .add")
        pg.wait_for_selector("[data-a=add-codigo]")
        self.assertEqual(pg.locator("[data-a=add-tipo]").count(), 0)
        pg.click("[data-a=add-codigo]")
        pg.wait_for_function("() => document.querySelector('#toast').textContent === 'Não consegui abrir a câmera. Você pode escolher uma foto ou escrever o número do código.'")
        self.assertEqual(pg.locator(".code-cam").count(), 0)
        self.default_value(pg, "Adicionar só com os livros, em 320 px")
        self.assertEqual(self.errors, [])

    def test_dados_backups_e_versoes_em_janelas(self):
        """Criar backup e Ver backups lado a lado; Ver backups e Ver versões abrem janelas, com a data
        «às» a hora; restaurar fecha a janela; o Apagar tudo do Começar do zero em vermelho, também na confirmação."""
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"})
        S.make_backup()
        S.store_version("antes de importar")
        pg = self.open_()
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=dados]")
        pg.wait_for_selector("#backup [data-a=ver-zips]")
        two = pg.eval_on_selector_all("#backup .actions.two-cols > .btn", "bs => bs.map(b => [b.textContent.trim(), b.className, Math.round(b.getBoundingClientRect().width), Math.round(b.getBoundingClientRect().top)])")
        self.assertEqual([x[0] for x in two], ["Criar backup", "Ver backups"])
        self.assertEqual(two[0][2:], two[1][2:], "lado a lado, do mesmo tamanho")
        self.assertIn("pri", two[0][1], "só o Criar backup cheio")
        self.assertIn("out", two[1][1])
        self.assertEqual(pg.locator("#app ul.zips").count(), 0, "a lista não fica no cartão")
        self.assertEqual(pg.locator("#versoes [data-a=ver-zips][data-v=versoes]").count(), 1, "Ver versões sempre à vista")
        self.assertEqual(pg.inner_text("#exportar .export-line a.btn").strip(), "Baixar ZIP")
        self.default_value(pg, "Dados")
        pg.click("[data-a=ver-zips][data-v=backups]")
        pg.wait_for_selector(".page-sheet ul.zips li")
        self.assertEqual(pg.inner_text(".dialog-tt"), "Backups")
        self.assertRegex(pg.inner_text(".page-sheet ul.zips li b"), r"^\d\d/\d\d/\d{4} às \d\d:\d\d$")
        self.assertIn(".zip", pg.inner_text(".page-sheet ul.zips li small"))
        self.default_value(pg, "a janela Backups")
        pg.go_back()
        pg.wait_for_selector(".page-sheet", state="detached")
        self.assertIn("Backup na pasta share", pg.inner_text("#app"), "o Voltar fecha a janela e fica em Dados")
        pg.click("[data-a=ver-zips][data-v=versoes]")
        pg.wait_for_selector(".page-sheet ul.zips li")
        self.assertEqual(pg.inner_text(".dialog-tt"), "Versões anteriores")
        self.assertIn("antes de importar", pg.inner_text(".page-sheet"))
        pg.click(".page-sheet ul.zips li:first-child [data-a=conf]")
        pg.click(".page-sheet [data-a=restaurar]")
        pg.wait_for_selector(".page-sheet", state="detached")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('Versão restaurada')")
        # Começar do zero: o Apagar tudo em vermelho; na confirmação, o único vermelho
        pg.click("#zerar [data-a=conf]")
        bt = pg.eval_on_selector_all("#zerar .confirm-box .btn", "bs => bs.map(b => [b.textContent.trim(), b.className, getComputedStyle(b).color])")
        self.assertEqual([b[0] for b in bt], ["Cancelar", "Apagar tudo"])
        self.assertIn("risk", bt[1][1])
        self.assertNotEqual(bt[0][2], bt[1][2], "só o Apagar tudo em vermelho")
        self.default_value(pg, "a confirmação do Começar do zero")
        pg.click("#zerar [data-a=zerar]")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('Tudo apagado')")
        self.assertEqual(S.read()["titulos"], [])
        self.assertIn("antes de começar do zero", [v["motivo"] for v in S.versions()])
        self.assertEqual(self.errors, [])

    def test_categorias_unicas(self):
        """Opções › Categorias únicas: uma lista só em Mais › Categorias, e o filtro do Buscar vale com todos os tipos."""
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"})
        S.add({"tipo": "serie", "tmdb": 202, "situacao": "quero"})
        d = S.read()
        for kind in ("filme", "serie"):
            S.R.change_categories(d, {"acao": "nova", "tipo": kind, "nome": "Favoritos"})
        for t in d["titulos"]:
            t["categoria"] = d["categorias"][t["tipo"]][0]["id"]
        S.save_titles(d)
        pg = self.open_()
        pg.click("#nav [data-v=buscar]")
        self.assertEqual(pg.locator('[data-k="categoria"]').count(), 0, "cada tipo com as suas: sem o tipo, a categoria fica inativa")
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=opcoes]")
        # Embaixo da chave, o que ela faz, ligada ou não
        self.assertIn("Uma lista só de categorias, para todos os tipos.", pg.inner_text("#cat-unicas"))
        pg.click("[data-a=aj-cat]")
        pg.wait_for_selector("[data-a=aj-cat][aria-checked=true]")
        self.assertIn("Uma lista só de categorias, para todos os tipos.", pg.inner_text("#cat-unicas"))
        self.default_value(pg, "Opções com as Categorias únicas")
        pg.go_back()
        pg.click("[data-a=ir-categorias]")
        pg.wait_for_selector("#cat-todas")
        self.assertEqual(pg.locator(".card").count(), 1, "uma lista só")
        self.assertEqual(pg.locator("#cat-todas .cat-line:not(.new-button)").count(), 1, "as duas Favoritos viraram uma")
        self.assertIn("2 títulos", pg.inner_text("#cat-todas"))
        pg.click("#nav [data-a=adicionar]")  # O + da barra cria a categoria
        pg.fill("#cat-nome", "Clássicos")
        pg.click("[data-a=cat-salvar]")
        pg.wait_for_function("() => document.querySelectorAll('#cat-todas .cat-line:not(.new-button)').length === 2")
        self.default_value(pg, "Categorias únicas")
        self.assertEqual([c["nome"] for c in S.read()["categorias"]["jogo"]], ["Favoritos", "Clássicos"])
        pg.click("#nav [data-v=buscar]")
        self.assertGreater(pg.locator('[data-k="categoria"]').count(), 0, "uma lista só: a categoria vale com todos os tipos")
        pg.click('[data-a="filtro-set"][data-k="categoria"]:text-is("Favoritos")')
        pg.wait_for_function("() => document.querySelectorAll('#resultado .line-heading, #resultado .poster').length === 2")
        self.assertEqual(self.errors, [])

    def test_busca_pergunta_e_teclado(self):
        """A busca rápida nas Configurações, «Salvar as mudanças?», a Nova categoria no fim, o Conversar e o Falar com o nome e a Conversa na lateral
        no computador, e o Tab preso na janela."""
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"})
        d = S.read()
        S.R.change_categories(d, {"acao": "nova", "tipo": "filme", "nome": "Favoritos"})
        S.save_titles(d)
        pg = self.open_()
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-config]")
        pg.fill("#bq-config", "tema")
        pg.wait_for_function("() => !!document.querySelector('#tema') && !document.querySelector('[data-a=aba]')")
        vis = pg.evaluate("[...document.querySelectorAll('#app > .cfg-grid > section.card')].filter(c => !c.hidden).map(c => c.id)")
        self.assertEqual(vis, ["tema"], "procurando, os cartões de todas as abas, só o que casa")
        pg.fill("#bq-config", "zzzz")
        pg.wait_for_selector("[data-bq-empty=config]:not([hidden])")
        pg.click("[data-a=bq-limpar][data-v=config]")
        pg.wait_for_selector("[data-a=aba]")
        # a Nova categoria no fim da lista, e a pergunta ao fechar com mudança
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-categorias]")
        self.assertEqual(pg.locator("#cat-filme .new-end").count(), 0, "com categorias, sem a Nova no fim: o + da barra cria")
        self.assertEqual(pg.get_attribute("#nav [data-a=adicionar]", "aria-label"), "Adicionar: nova categoria")
        pg.click("#cat-filme .cat-line:has-text('Favoritos')")
        pg.click(".page-sheet .close")
        pg.wait_for_function("() => !document.querySelector('#window .page-sheet')")  # sem mudança, fecha direto
        pg.click("#cat-filme .cat-line:has-text('Favoritos')")
        pg.fill("#cat-nome", "Os favoritos")
        pg.click(".page-sheet .close")
        pg.wait_for_selector(".leave-box")
        # O Voltar com a pergunta aberta fecha a janela sem salvar
        pg.go_back()
        pg.wait_for_function("() => !document.querySelector('.leave-box') && !document.querySelector('#window .page-sheet')")
        self.assertEqual(S.read()["categorias"]["filme"][0]["nome"], "Favoritos", "sem salvar")
        pg.click("#cat-filme .cat-line:has-text('Favoritos')")
        pg.fill("#cat-nome", "Os favoritos")
        pg.keyboard.press("Escape")
        pg.wait_for_selector(".leave-box")
        pg.click("[data-a=sair-salvar]")
        pg.wait_for_function("() => !document.querySelector('#window .page-sheet')")
        self.assertEqual(S.read()["categorias"]["filme"][0]["nome"], "Os favoritos")
        # no computador: o nome ao lado do ícone, a Conversa na lateral e o Tab dentro da janela
        pc = self.open_(width=1280)
        self.assertEqual(pc.inner_text(".mh-row .chat-top").strip(), "Conversar")
        pc.click(".mh-row .chat-top")
        pc.wait_for_selector(".page-sheet.conversation")
        r = pc.evaluate("(() => { const b = document.querySelector('.page-sheet.conversation').getBoundingClientRect(); return [b.top, Math.round(innerWidth - b.right), Math.round(b.height - innerHeight)]; })()")
        self.assertEqual(r, [0, 0, 0], "a Conversa na lateral direita, da altura da tela")
        pc.keyboard.press("Escape")
        pc.click("#sidebar [data-v=mais]")
        # No computador, o Mais sem as telas da barra lateral (os Gráficos e o Relatório); estreita, a barra some e o Mais fica com tudo
        more = "[...document.querySelectorAll('.line-card .line')].map(b => b.dataset.screen)"
        side = pc.evaluate("[...document.querySelectorAll('#sidebar [data-a=ir]')].map(b => b.dataset.v)")
        self.assertEqual(set(pc.evaluate(more)) & set(side), set())
        self.assertEqual(pc.evaluate(more), ["categorias", "config", "sobre"])
        support.dimension(pc, 390, 800)
        pc.wait_for_function("() => !getComputedStyle(document.querySelector('#sidebar')).display.startsWith('flex')")
        pc.wait_for_function(f"() => {more}.length === 5")  # o change do matchMedia chega depois do CSS
        self.assertEqual(pc.evaluate(more), ["categorias", "graficos", "relatorio", "config", "sobre"], "no celular, o Mais tem tudo")
        support.dimension(pc, 1280, 800)
        pc.wait_for_function("() => getComputedStyle(document.querySelector('#sidebar')).display === 'flex'")
        pc.wait_for_function(f"() => {more}.length === 3")  # o change do matchMedia chega depois do CSS
        self.assertEqual(pc.evaluate(more), ["categorias", "config", "sobre"], "a largura volta e o Mais desenha de novo")
        pc.click("[data-a=ir-categorias]")
        self.assertEqual(pc.get_attribute("#cat-filme .rot", "tabindex"), "-1", "o título que fecha fica fora do Tab")
        pc.click("#cat-filme .cat-line:has-text('favoritos')")
        pc.wait_for_function("() => document.activeElement.id === 'cat-nome'")  # o cursor já no nome
        for _ in range(25):
            pc.keyboard.press("Tab")
            self.assertTrue(pc.evaluate("!!document.activeElement.closest('#window .page-sheet')"), "o Tab fica na janela")
        self.assertEqual(self.errors, [])

    def test_o_que_controlar(self):
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"})
        S.add({"tipo": "serie", "tmdb": 202, "situacao": "quero"})
        pg = self.open_()
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=opcoes]")
        pg.click("[data-a=aj-tipo][data-k=filme]")
        pg.wait_for_selector("[data-a=aj-tipo][data-k=filme][aria-checked=false]")
        pg.click("[data-a=aj-tipo][data-k=jogo]")
        pg.wait_for_selector("[data-a=aj-tipo][data-k=serie][disabled]")
        self.assertIn("Pelo menos um fica ligado.", pg.inner_text("#controlar"))
        self.assertFalse(S.read()["ajustes"]["tipos"]["filme"])
        self.default_value(pg, "Opções")
        pg.click("#nav [data-v=buscar]")
        self.assertEqual(pg.locator('[data-k="tipo"]').count(), 0, "com um tipo só, sem a escolha do tipo")
        self.assertNotIn("A Grande Viagem", pg.inner_text("#resultado"))
        pg.click("#nav [data-v=vistos]")
        self.assertEqual(pg.locator("[data-a=hist]").count(), 0)
        pg.click("#nav .add")
        pg.wait_for_selector(".posters .poster")
        self.assertEqual(pg.locator("[data-a=add-tipo]").count(), 0)
        self.assertEqual(self.errors, [])

    def test_sem_chave_e_computador(self):
        S.store_key("")
        pg = self.open_(1280)
        self.assertIn("Vamos começar", pg.inner_text("#app"))
        self.assertTrue(pg.is_visible("#sidebar"))
        self.assertFalse(pg.is_visible("#nav"))
        # No computador, o Adicionar fica no alto, à direita, em laranja (saiu da barra lateral)
        self.assertEqual(pg.locator("#sidebar [data-a=adicionar]").count(), 0)
        pg.click(".add-top[data-a=adicionar]")
        self.assertIn("Falta a chave do TMDB", pg.inner_text(".page-sheet"))
        pg.click(".page-sheet [data-a=ir-config]")
        pg.wait_for_selector("#f-key")
        pg.fill("#f-key", support.KEY)
        pg.click("[data-a=chave-salvar]")
        # o status do cartão do TMDB (as Integrações têm outros, o da IA e o do Falar, já à vista antes de salvar)
        pg.wait_for_selector("#tmdb .status:not(.error)")
        self.assertEqual(S.tmdb_key(), support.KEY)
        self.assertEqual(self.errors, [])

    def test_vamos_comecar(self):
        """A casa nova tem um cartão só: uma frase, o passo certo e até três opções, com os
        botões iguais, um por linha no celular; sem as contas, o passo é elas; com as contas, o Adicionar; e some com o
        primeiro título."""
        MEASURE_JS = """() => { const c = document.querySelector('#comeco'), bs = [...c.querySelectorAll('.intro-acts > .btn')].map(b => { const r = b.getBoundingClientRect(); return [b.textContent.trim(), Math.round(r.left), Math.round(r.width), Math.round(r.height)]; });
        return { titulo: c.querySelector('h2').textContent.trim(), dobra: c.classList.contains('fold') || !!c.querySelector('[data-fold]'), frases: c.querySelectorAll('p').length, bs, sobra: document.documentElement.scrollWidth - innerWidth }; }"""
        S.store_key("")
        for w in (320, 390, 1280):
            with self.subTest(largura=w):
                pg = self.open_(w)
                v = pg.evaluate(MEASURE_JS)
                self.assertEqual((v["titulo"], v["dobra"], v["frases"], v["sobra"]), ("Vamos começar", False, 1, 0))
                self.assertEqual([b[0] for b in v["bs"]], ["Conectar as contas", "Adicionar", "Ligar os livros", "Importar backup"])
                self.assertEqual(({b[3] for b in v["bs"]}, len({b[2] for b in v["bs"]})), ({50}, 1), v)
                self.assertEqual(len({b[1] for b in v["bs"]}), 1 if w < 1000 else 4, v)
        S.store_key(support.KEY)
        support.ask_for(self.base, "POST", "/api/igdb", {"cliente": support.IGDB_ID, "segredo": support.IGDB_SECRET})
        pg = self.open_()
        self.assertEqual([pg.inner_text("#comeco p").strip(), pg.inner_text("#comeco .btn.new-button").strip()], ["Adicione o que a casa quer ver ou jogar.", "Adicionar"])
        pg.click('#comeco [data-v=dados]')
        pg.wait_for_selector("#importar", state="visible")
        S.add({"tipo": "filme", "tmdb": 103, "situacao": "quero"}, "person.beto")
        self.assertEqual(self.open_().locator("#comeco").count(), 0, "com o primeiro título, some")

    def test_o_adicionar_do_alto_diz_sempre_adicionar(self):
        """No computador (1280 px), o botão laranja do alto de cada tela diz exatamente «Adicionar», com a ação da tela; em Mais › Categorias, que
        cria uma coisa só, o aria-label diz «Adicionar: nova categoria» e o title, «Nova categoria» (como o add_button do CorrerIA); nas
        outras, os dois Adicionar."""
        TOP = """() => { const b = [...document.querySelectorAll('.mh-row .add-top')];
          return b.length && [b[0].innerText.trim(), b[0].dataset.a, b[0].getAttribute('aria-label'), b[0].getAttribute('title'), b.length]; }"""
        TITLE = "t => { const h = document.querySelector('.header-screen h1'); return !!h && h.innerText.trim() === t; }"
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"})
        pg = self.open_(1280)
        every_one = ["Adicionar", "adicionar", "Adicionar", "Adicionar", 1]
        for how, title, awaited in (
                (None, "Agora", every_one), ("#sidebar [data-v=buscar]", "Mídias", every_one), ("#sidebar [data-v=vistos]", "Concluídos", every_one),
                ("#sidebar [data-v=graficos]", "Gráficos", every_one), ("#sidebar [data-v=relatorio]", "Relatório", every_one),
                ("#sidebar [data-v=mais]", "Mais", every_one),
                (".line[data-screen=categorias]", "Categorias", ["Adicionar", "adicionar", "Adicionar: nova categoria", "Nova categoria", 1]),
                ("#sidebar [data-v=mais]", "Mais", every_one), (".line[data-screen=config]", "Configurações", every_one),
                ("#sidebar [data-v=mais]", "Mais", every_one), (".line[data-screen=sobre]", "Sobre", every_one)):
            if how:
                pg.click(how)
            pg.wait_for_function(TITLE, arg=title)
            self.assertEqual(pg.evaluate(TOP), awaited, f"{title}: o botão do alto diz Adicionar")
        # No Sobre, o CorrerIA «na Conversa»
        self.assertIn("Pergunte e peça a qualquer módulo, aqui ou no WhatsApp.", pg.inner_text("#app"))
        # a ação continua a de cada tela: em Categorias, a Nova categoria; no Sobre, o Adicionar dos títulos
        pg.click(".mh-row .add-top")
        pg.wait_for_selector(".page-sheet .lists-ready")
        self.assertEqual(pg.inner_text(".dialog-tt"), "Adicionar")
        pg.keyboard.press("Escape")
        pg.wait_for_function("() => !document.querySelector('#window .page-sheet')")
        pg.click("#sidebar [data-v=mais]")
        pg.click(".line[data-screen=categorias]")
        pg.wait_for_function(TITLE, arg="Categorias")
        pg.click(".mh-row .add-top")
        pg.wait_for_selector(".page-sheet #cat-nome")
        self.assertEqual(pg.inner_text(".dialog-tt"), "Nova categoria")
        self.assertEqual(self.errors, [])

    def test_falar_pequeno_e_o_f3_que_fecha_a_conversa(self):
        """No computador, a janela do Falar tem até 440 px, no meio da área ao lado da barra lateral, com o microfone, os textos e o Pronto dentro e
        nada cortado; no celular (390 px), a largura toda, como antes. E: o F3 abre a Conversa e, com ela aberta, fecha pelo caminho do X (sai a
        entrada do histórico)."""
        SPEAK = """() => { const f = document.querySelector('.page-sheet').getBoundingClientRect(), c = document.querySelector('.dialog-body');
          const dentro = s => { const r = document.querySelector(s).getBoundingClientRect(); return r.left >= f.left && r.right <= f.right; };
          const lado = document.querySelector('#sidebar'), l = lado && getComputedStyle(lado).display !== 'none' ? lado.getBoundingClientRect().right : 0;
          return { largura: Math.round(f.width), meio: Math.round(f.left + f.width / 2 - (l + (document.documentElement.clientWidth - l) / 2)), corta: c.scrollWidth > c.clientWidth,
                   dentro: ['#speech-mic', '.speech-state', '#speech-ready'].every(dentro) }; }"""
        for width, awaited in ((1280, 440), (390, 390)):
            pg = self.nav.new_page(viewport={"width": width, "height": 800})
            pg.set_default_timeout(8000)
            self.addCleanup(pg.close)
            pg.on("pageerror", lambda e: self.errors.append(str(e)))
            pg.add_init_script("""
                navigator.mediaDevices.getUserMedia = async () => {
                  const ac = new AudioContext(), o = ac.createOscillator(), d = ac.createMediaStreamDestination();
                  o.connect(d); o.start(); return d.stream;
                };
            """)
            pg.goto(self.base + "/")
            pg.click("#app .mic-top")
            pg.wait_for_selector(".page-sheet.speak .speech-state >> text=Ouvindo")
            pg.wait_for_timeout(300)  # a janela já no lugar
            m = pg.evaluate(SPEAK)
            self.assertEqual(m["largura"], awaited, f"{width} px: a largura do Falar ({m})")
            self.assertLessEqual(abs(m["meio"]), 2, f"{width} px: no meio ({m})")
            self.assertTrue(m["dentro"] and not m["corta"], f"{width} px: tudo dentro, nada cortado ({m})")
            pg.click(".page-sheet [data-a=fechar]")
            pg.wait_for_selector(".page-sheet", state="detached")
            if width == 390:
                continue
            # o F3: abre a Conversa; de novo, fecha (sem entrada a mais no histórico)
            pg.keyboard.press("F3")
            pg.wait_for_selector(".page-sheet.conversation")
            self.assertTrue(pg.evaluate("!!(history.state && history.state.folha)"))
            n = pg.evaluate("history.length")
            pg.keyboard.press("F3")
            pg.wait_for_selector(".page-sheet", state="detached")
            pg.wait_for_function("() => !(history.state && history.state.folha)")
            pg.keyboard.press("F3")
            pg.wait_for_selector(".page-sheet.conversation")
            self.assertEqual(pg.evaluate("history.length"), n, "abrir de novo usa a mesma entrada")
            pg.click(".page-sheet [data-a=fechar]")
            pg.wait_for_selector(".page-sheet", state="detached")
        self.assertEqual(self.errors, [])

    def test_falar_adiciona_titulos(self):
        """O microfone do alto abre a janela Falar, ouvindo: o microfone com o nível, o tempo e só o Pronto embaixo (sem Cancelar); o Pronto manda a
        fala e o nome falado abre no Adicionar, na busca, para conferir; o X fecha. Um microfone e a fala de mentira."""
        pg = self.nav.new_page(viewport={"width": 390, "height": 800})
        pg.set_default_timeout(8000)
        self.addCleanup(pg.close)
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        pg.add_init_script("""
            navigator.mediaDevices.getUserMedia = async () => {
              const ac = new AudioContext(), o = ac.createOscillator(), d = ac.createMediaStreamDestination();
              o.connect(d); o.start(); return d.stream;
            };
        """)
        pg.route("**/api/fala", lambda r: r.fulfill(status=200, content_type="application/json", body='{"texto": "Farol Distante."}'))
        pg.goto(self.base + "/")
        pg.wait_for_selector("#app .mic-top")
        self.assertEqual(pg.get_attribute("#app .mic-top", "aria-label"), "Falar: adicionar título falando")
        pg.click("#app .mic-top")
        pg.wait_for_selector(".page-sheet .speech-state >> text=Ouvindo")
        self.assertEqual(pg.inner_text(".page-sheet .dialog-tt"), "Falar")
        self.assertEqual(pg.locator(".page-sheet.conversation").count(), 0, "não abre a Conversa")
        self.assertEqual([b.strip() for b in pg.locator(".page-sheet .btn").all_inner_texts()], ["Pronto"], "só o Pronto, no pé")
        self.assertEqual(pg.locator(".page-sheet .dialog-header .dialog-ic svg").count(), 1, "o título com o ícone do microfone")
        self.default_value(pg, "Falar ouvindo")
        # o som já chegando (o nível no microfone) e o tempo andando; só então os 0,7 s: o app pede 0,4 s gravados
        pg.wait_for_function("() => (document.querySelector('#speech-mic') || {style: {getPropertyValue: () => ''}}).style.getPropertyValue('--level') !== ''")
        pg.wait_for_function("() => /^0:0[1-9]$/.test(document.querySelector('#speech-time').textContent)")
        pg.wait_for_timeout(300)
        pg.click("#speech-ready")
        pg.wait_for_function("() => (document.querySelector('#add-q') || {}).value === 'Farol Distante'")
        self.assertEqual(pg.inner_text(".page-sheet .dialog-tt"), "Adicionar", "o que se falou abre no Adicionar, para conferir")
        pg.wait_for_selector(".poster:has-text('Farol Distante')")
        # o X fecha a janela e o microfone para
        pg.go_back()
        pg.wait_for_selector(".page-sheet", state="detached")
        pg.click("#app .mic-top")
        pg.wait_for_selector(".page-sheet .speech-state >> text=Ouvindo")
        pg.click(".page-sheet [data-a=fechar]")
        pg.wait_for_selector(".page-sheet", state="detached")
        pg.click("#app .mic-top")
        pg.wait_for_selector(".page-sheet .speech-state >> text=Ouvindo")
        pg.go_back()
        pg.wait_for_selector(".page-sheet .speech-state >> text=Toque no microfone e fale")
        self.assertEqual((pg.locator(".page-sheet").count(), pg.inner_text(".page-sheet .dialog-tt")), (1, "Falar"), "o Voltar só para o microfone; a janela fica")
        self.assertTrue(pg.is_disabled("#speech-ready"), "parado, o Pronto espera")
        pg.go_back()
        pg.wait_for_selector(".page-sheet", state="detached")
        self.assertEqual(self.errors, [])

    def test_a_ia_conversa_falar_e_integracoes(self):
        """No alto de toda tela, a Conversa e o Falar; a Conversa com as perguntas prontas, a resposta, o Sim e o Não, Nova conversa e o Voltar do
        celular; em Integrações, IA, Memória da IA, Falar e Uso da IA; Usar IA desligado tira tudo. A IA simulada."""
        pg = self.open_()
        pg.wait_for_selector("#app .chat-top")
        for screen in ("buscar", "vistos", "mais"):
            pg.click(f"#nav [data-v={screen}]")
            pg.wait_for_selector("#app .chat-top")
            self.assertEqual(pg.locator("#app .mic-top").count(), 1, f"{screen}: o Falar no alto")
        self.assertIn("olá, ana", pg.inner_text("#app .eyebrow").lower())
        pg.click("#nav [data-v=agora]")
        pg.click("#app .chat-top")
        pg.wait_for_selector(".page-sheet.conversation .conv-ideas")
        self.assertEqual(pg.inner_text(".dialog-tt"), "Conversa")
        self.assertEqual(pg.locator(".page-sheet [data-a=conv-falar]").count(), 1, "o campo vazio: o Falar no lugar do Enviar")
        self.default_value(pg, "a Conversa vazia")
        pg.fill("#conv-text", "quero ver Farol Distante")
        pg.wait_for_selector(".page-sheet [data-a=conv-enviar]:not([disabled])")
        pg.click(".page-sheet [data-a=conv-enviar]")
        pg.wait_for_selector(".page-sheet .msg-yes")
        self.assertIn("Vou fazer isto:", pg.inner_text(".page-sheet .msgs"))
        self.assertEqual(pg.input_value("#conv-text"), "")
        self.default_value(pg, "a Conversa com o Sim")
        pg.click(".page-sheet [data-a=conv-sim][data-v='1']")
        pg.wait_for_selector(".page-sheet .msg-dec")
        self.assertIn("Feito:", pg.inner_text(".page-sheet .msgs"))
        self.assertEqual([t["nome"] for t in S.read()["titulos"]], ["Farol Distante"])
        pg.go_back()
        pg.wait_for_selector(".page-sheet", state="detached")
        pg.wait_for_function("() => document.querySelector('#app').innerText.includes('Farol Distante')")
        # aberta de novo, a conversa guardada; Nova conversa recomeça
        pg.click("#app .chat-top")
        pg.wait_for_selector(".page-sheet .msgs .msg.from-me")
        pg.click(".page-sheet [data-a=conv-nova]")
        pg.wait_for_selector(".page-sheet .conv-ideas")
        # 6 perguntas prontas à vista e, em Editar perguntas, as Mais perguntas (20 modelos)
        self.assertEqual(pg.locator(".page-sheet [data-a=conv-ideia]").count(), 6)
        pg.click(".page-sheet [data-a=perg-editar]")
        pg.wait_for_selector(".page-sheet .question-ed")
        self.assertEqual((pg.locator(".page-sheet .question-txt").count(), pg.locator(".page-sheet .question-template").count()), (6, 20))
        self.default_value(pg, "Editar perguntas")
        pg.click(".page-sheet .question-template >> nth=0")
        pg.click(".page-sheet [data-a=perg-tirar][data-v='0']")
        pg.click(".page-sheet [data-a=perg-pronto]")
        pg.wait_for_function("() => !document.querySelector('.page-sheet .question-ed')")
        self.assertEqual(pg.locator(".page-sheet [data-a=conv-ideia]").count(), 6, "uma tirada, um modelo posto")
        self.assertEqual(pg.inner_text(".page-sheet [data-a=conv-ideia] >> nth=5"), "O que a casa viu este mês?")
        pg.click(".page-sheet [data-a=perg-editar]")
        pg.wait_for_selector(".page-sheet .question-ed")
        pg.go_back()  # o Voltar do celular fecha o Editar perguntas, não a Conversa
        pg.wait_for_function("() => !document.querySelector('.page-sheet .question-ed')")
        self.assertEqual(pg.locator(".page-sheet.conversation").count(), 1)
        pg.click(".page-sheet [data-a=perg-editar]")
        pg.click(".page-sheet [data-a=perg-padrao]")
        pg.click(".page-sheet [data-a=perg-pronto]")
        pg.wait_for_function("() => !document.querySelector('.page-sheet .question-ed')")
        self.assertEqual(pg.inner_text(".page-sheet [data-a=conv-ideia] >> nth=0"), "O que tem de novo para ver?")
        pg.fill("#conv-text", "e amanhã?")
        pg.click(".page-sheet [data-a=conv-ideia]")
        pg.wait_for_selector(".page-sheet .msg.ai-mark:not(.thinking)")
        self.assertEqual(pg.input_value("#conv-text"), "e amanhã?", "a pergunta pronta não apaga o que estava escrito")
        pg.fill("#conv-text", "")
        self.assertIn("Pelo que vi", pg.inner_text(".page-sheet .msgs"))
        # com mensagens, o ✨ ao lado da caixa abre as perguntas; o Voltar fecha só elas
        pg.click(".page-sheet [data-a=perg-rapidas]")
        pg.wait_for_selector(".page-sheet .conv-quick [data-a=conv-ideia]")
        pg.go_back()
        pg.wait_for_function("() => !document.querySelector('.page-sheet .conv-quick')")
        self.assertEqual(pg.locator(".page-sheet.conversation").count(), 1)
        pg.keyboard.press("Escape")
        pg.wait_for_selector(".page-sheet", state="detached")
        # Integrações: IA, Memória da IA, Falar e Uso da IA, na ordem da família
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-config]")
        pg.wait_for_selector("#uso-ia .status")
        pg.wait_for_function("() => !/Carregando/.test(document.querySelector('#uso-ia').innerText)")  # no GitHub, às vezes ainda carregando
        self.assertIn("Sem dados de uso ainda.", pg.inner_text("#uso-ia"), "a IA simulada não conta")
        ids = pg.evaluate("[...document.querySelectorAll('#app .card')].map(c => c.id)")
        sources = [x for x in ("tmdb", "omdb", "saidas", "igdb") if x in ids]  # cada um com o tipo dele ligado
        stores = ["lojas", "precos", "gratis"] if "igdb" in ids else []  # As lojas e os preços, com os jogos ligados; As lojas num cartão só
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('#lojas .store')].map(c => c.id)"), ["store-" + k for k in S.R.STORES] if stores else [])
        self.assertEqual(ids[ids.index("correria"):], ["correria", "ia", "memoria-ia", "falar", "uso-ia", *sources, *stores, "sensores"])
        self.assertIn("Pronta. Usando a padrão do Home Assistant.", pg.inner_text("#ia"))
        self.assertIn("Pronto para ouvir", pg.inner_text("#falar"))
        # A fala para texto
        self.assertEqual(pg.eval_on_selector_all("#talk-engine option", "os => os.map(o => o.textContent)"),
                         ["Automático: Fala simulada (teste)", "Fala simulada (teste)", "Outra fala simulada"])
        pg.select_option("#talk-engine", "stt.outra_simulada")
        pg.wait_for_function("() => document.querySelector('#falar').innerText.includes('Transcreve com Outra fala simulada')")
        self.assertEqual(S.read()["ajustes"]["fala"], "stt.outra_simulada")
        # Os sensores no Home Assistant, desligados de início; ligados, a lista deles
        self.assertIn("aparece no Home Assistant, para usar em painéis e automações", pg.inner_text("#sensores"))
        self.assertNotIn("Desligado", pg.inner_text("#sensores"), "0.20.0: sem «Desligado» embaixo da chave")
        pg.click("[data-a=aj][data-k=sensores]")
        pg.wait_for_selector("#sensores .sensor-row")
        self.assertIn("sensor.odisseia_proximo_episodio", pg.inner_text("#sensores"))
        self.assertTrue(S.read()["ajustes"]["sensores"])
        self.default_value(pg, "os sensores")
        self.assertIn("O que você escreve aqui a IA lembra em toda conversa, em todos os módulos.", pg.inner_text("#memoria-ia"))
        pg.fill("#mem-texto", "Sexta é dia de filme")
        pg.click("[data-a=mem-add]")
        pg.wait_for_selector(".mem-list li")
        self.assertIn("Sexta é dia de filme", pg.inner_text(".mem-list"))
        self.default_value(pg, "Integrações com a IA")
        pg.click("[data-a=aj][data-k=ia]")
        pg.wait_for_function("() => !document.querySelector('#memoria-ia')")
        self.assertEqual(pg.locator("#app .chat-top").count(), 0, "Usar IA desligado: a Conversa some")
        self.assertEqual(pg.locator("#sensores").count(), 1, "os sensores não dependem da IA")
        self.assertFalse(S.read()["ajustes"]["ia"])
        self.assertEqual(self.errors, [])

    def test_0_47_configuracoes_em_duas_colunas(self):
        """No computador, os cartões de cada aba das Configurações em duas colunas; em linhas de dois, os dois de cada linha terminando juntos; a
        busca com um cartão só usa a largura toda; no celular, um embaixo do outro."""
        import os
        pc = self.open_(width=1280)
        pc.click("#sidebar [data-v=mais]")
        pc.click("[data-a=ir-config]")
        pc.click("[data-a=aba][data-v=dados]")
        # as colunas, se toda linha tem no máximo dois, se os dois de cada linha (abertos) terminam juntos e se há uma linha de dois
        measures = """() => { const g = document.querySelector('#app .cfg-grid'), cs = [...g.children].filter(c => !c.hidden && c.getClientRects().length)
            .map(c => ({r: c.getBoundingClientRect(), f: c.classList.contains('folded')}));
          const xs = new Set(cs.map(c => Math.round(c.r.left))).size, ls = {};
          cs.forEach(c => (ls[Math.round(c.r.top)] = ls[Math.round(c.r.top)] || []).push(c));
          const pares = Object.values(ls).filter(l => l.length === 2);
          return [xs, Object.values(ls).every(l => l.length <= 2), pares.filter(l => !l[0].f && !l[1].f).every(l => Math.abs(l[0].r.bottom - l[1].r.bottom) <= 1), pares.length > 0]; }"""
        # nenhum botão sai do cartão dele (o cartão tem meia largura)
        outside = """() => { const f = []; for (const p of document.querySelectorAll('#app .cfg-grid > section.card')) { const r = p.getBoundingClientRect(); if (!r.width) continue;
          for (const b of p.querySelectorAll('.btn, button.pri, button.sec')) { const q = b.getBoundingClientRect(); if (q.width && (q.left < r.left - 1 || q.right > r.right + 1)) f.push((b.textContent || '').trim()); } } return f; }"""
        pc.wait_for_timeout(500)
        self.assertEqual(pc.evaluate(measures), [2, True, True, True], "Dados: em linhas de dois, cada par terminando junto")
        self.assertEqual(pc.evaluate(outside), [], "Dados: os botões dentro dos cartões")
        for tab in ("integracoes", "aparencia", "opcoes", "dados"):
            pc.click(f"[data-a=aba][data-v={tab}]")
            pc.wait_for_timeout(500)
            self.assertEqual(pc.evaluate(outside), [], f"{tab}: os botões dentro dos cartões")
            self.assertEqual(pc.evaluate(measures)[1:3], [True, True], f"{tab}: cada par terminando junto")
            if os.environ.get("ODISSEIA_SHOTS"):
                pc.screenshot(path=os.path.join(os.environ["ODISSEIA_SHOTS"], f"cfg-{tab}.png"), full_page=True)
        pc.fill("#bq-config", "tema")
        pc.wait_for_function("() => !!document.querySelector('#app .cfg-grid.mosaic-one')")
        wid = pc.evaluate("[document.querySelector('#app .cfg-grid > section.card:not([hidden])').getBoundingClientRect().width, document.querySelector('#app .cfg-grid').getBoundingClientRect().width]")
        self.assertAlmostEqual(wid[0], wid[1], delta=1, msg="um cartão só, na largura toda")
        pc.click("[data-a=bq-limpar][data-v=config]")
        support.dimension(pc, 390, 800)
        pc.wait_for_timeout(500)
        self.assertEqual(pc.evaluate(measures)[0], 1, "no celular, uma coluna")
        self.assertEqual(self.errors, [])
