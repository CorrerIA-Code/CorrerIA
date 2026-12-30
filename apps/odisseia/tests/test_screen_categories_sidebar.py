"""OdisseIA: no computador, as Categorias na barra do lado, embaixo do Quero ver e do Visto, no navegador de verdade: a cor, o nome inteiro, quantos
títulos e o Procurar em cima, como as Listas no ResolvIA e os Cômodos no InventarIA. O toque abre o Buscar já naquela categoria, com tantos
títulos quantos a linha diz, e a linha fica marcada. No celular, nada muda. A casa é inventada (Ana e Beto)."""
import unittest

from tests import support, test_screen as T, test_screen_more as M
from tests.support import S

ANA = "person.ana"
LINUX_FONT = "* { letter-spacing: 0.3px !important }"
MEASURE_JS = """(lado) => { const c = lado.getBoundingClientRect(), b = lado.querySelector('.side-fold'), t = b.getBoundingClientRect();
  const ve = (e) => !!e && e.getClientRects().length > 0 && e.getBoundingClientRect().width > 2;
  const links = [...lado.querySelectorAll('.side-link')].map((a) => { const m = a.getBoundingClientRect(), i = a.querySelector('svg').getBoundingClientRect(), s = a.querySelector('.side-badge'), q = s && s.getBoundingClientRect(), n = a.querySelector('span:not(.side-badge)');
    return { nome: n.textContent.trim(), ve: ve(n), dica: a.getAttribute('title') || '', reto: Math.abs(i.left + i.width / 2 - m.left - m.width / 2) <= 1, selo: !q || !q.width || (q.width >= 18 && q.right <= c.right) }; });
  return { larg: Math.round(c.width), nome: b.getAttribute('aria-label'), dica: b.title, tab: b.tabIndex, dentro: t.left >= c.left && t.right <= c.right, links,
    resto: [...lado.children].filter((e) => !e.matches('.side-upper, .side-nav') && ve(e)).length, rola: lado.scrollWidth > lado.clientWidth }; }"""
ROWS = """() => [...document.querySelectorAll('#sidebar .side-list')].filter(b => b.offsetWidth).map(b => [b.querySelector('.sl-name').textContent, b.querySelector('.side-num').textContent])"""


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Side(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    setUp = T.TestScreen.setUp
    open_ = M.More.open_

    def home(self, categories, unique_ones=False):
        """categorias: {tipo: [(nome, cor, quantos títulos)]}; mais um filme sem categoria. Devolve {nome: id}."""
        d, ids, n = S.read(), {}, 0
        d["titulos"] = [{"id": "t0000f000", "tipo": "filme", "nome": "Sem Nenhuma", "quem": [ANA], "situacao": "quero"}]
        d["ajustes"].update(tipos={"filme": True, "serie": True, "jogo": True, "livro": True}, cat_unicas=unique_ones)
        d["categorias"] = {k: [] for k in ("filme", "serie", "jogo", "livro")}
        for kind, cats in categories.items():
            for name, color, how_many in cats:
                i = f"c{len(ids) + 1:06x}"
                ids[name] = i
                for k in (d["categorias"] if unique_ones else (kind,)):
                    d["categorias"][k].append({"id": i, "nome": name, "cor": color})
                for q in range(how_many):
                    n += 1
                    d["titulos"].append({"id": f"t{n:08x}", "tipo": ("filme", "serie", "jogo")[q % 3] if unique_ones else kind, "nome": f"Título {n}", "categoria": i, "quem": [ANA],
                                         "situacao": "visto" if q == 1 else "quero", **({"visto_em": "2026-11-02"} if q == 1 else {})})
        S.save_titles(d)
        return ids

    def marked_list(self, pg):
        return pg.evaluate("() => [...document.querySelectorAll('#sidebar [aria-current=page]')].map(b => (b.querySelector('.sl-name') || b.querySelector('span')).textContent)")

    def test_a_barra_recolhe(self):
        """O botão ao lado do nome recolhe a barra para só os ícones das telas, a tela ganha a largura e o aparelho lembra."""
        self.home({"filme": [("Domingo", "ouro", 1)]})
        pg = self.open_(width=1280)
        a = pg.locator("#sidebar").evaluate(MEASURE_JS)
        before = pg.locator("#app").evaluate("e => e.getBoundingClientRect().width")
        self.assertEqual((a["larg"], a["nome"], a["dica"], a["tab"], a["dentro"]), (272, "Recolher o menu", "Recolher o menu", -1, True))
        self.assertTrue(all(x["ve"] and not x["dica"] for x in a["links"]), a["links"])
        self.assertGreater(a["resto"], 0)
        pg.click("#sidebar .side-fold")
        f = pg.locator("#sidebar").evaluate(MEASURE_JS)
        self.assertEqual((f["larg"], f["nome"], f["tab"], f["dentro"], f["resto"], f["rola"]), (72, "Abrir o menu", -1, True, 0, False))
        self.assertEqual([x["nome"] for x in f["links"]][:len(a["links"])], [x["nome"] for x in a["links"]])
        for x in f["links"]:  # só o ícone, no meio, com o nome na dica
            self.assertEqual((x["ve"], x["dica"], x["reto"], x["selo"]), (False, x["nome"], True, True))
        self.assertEqual(pg.locator("#app").evaluate("e => e.getBoundingClientRect().width") - before, 200)
        self.assertTrue(pg.evaluate("document.activeElement.matches('.side-fold')"))
        pg.reload()
        pg.wait_for_selector("#app .card")
        self.assertEqual(pg.locator("#sidebar").evaluate(MEASURE_JS)["larg"], 72)
        pg.click("#sidebar .side-link[title=Mídias]")
        self.assertEqual(pg.locator("#sidebar [aria-current=page]").get_attribute("title"), "Mídias")
        pg.click("#sidebar .side-fold")
        self.assertEqual(pg.locator("#sidebar").evaluate(MEASURE_JS)["larg"], 272)
        self.assertEqual(pg.locator("#sidebar .side-list").count(), 1)
        pg.set_viewport_size({"width": 390, "height": 800})
        self.assertFalse(pg.locator("#sidebar").is_visible())
        self.assertEqual(self.errors, [])

    def test_a_tecla_barra(self):
        """A tecla «/» leva ao Procurar da tela; sem ele, ao das Mídias. Com a dica no campo vazio, só no computador."""
        self.home({"filme": [("Domingo", "ouro", 1)]})
        pg = self.open_(width=1280)
        focus = "() => [document.activeElement.id, document.activeElement.value]"
        pg.keyboard.press("/")  # do Agora
        pg.wait_for_selector("#b-text")
        self.assertEqual(pg.evaluate(focus), ["b-text", ""])
        self.assertFalse(pg.is_visible("#b-text ~ kbd"))  # com o cursor, sem a dica
        pg.keyboard.type("a/b")  # escrevendo, a barra é uma letra
        self.assertEqual(pg.evaluate(focus), ["b-text", "a/b"])
        pg.fill("#b-text", "")
        pg.evaluate("document.activeElement.blur()")
        self.assertTrue(pg.is_visible("#b-text ~ kbd"))
        pg.click("#sidebar .side-link:has-text('Mais')")
        pg.click("#app >> text=Configurações")
        pg.wait_for_selector("#bq-config:focus")  # a tela abre com o cursor no Procurar
        pg.evaluate("document.activeElement.blur()")
        pg.keyboard.press("/")
        self.assertEqual(pg.evaluate(focus), ["bq-config", ""])
        pg.set_viewport_size({"width": 390, "height": 800})
        pg.evaluate("document.activeElement.blur()")
        self.assertFalse(pg.is_visible("#bq-config ~ kbd"))

    def test_a_lista_por_tipo_e_o_toque(self):
        """Um grupo por tipo que tem categoria, na ordem da tela Categorias; o número é o da lista que o toque abre."""
        ids = self.home({"filme": [("Para ver a dois", "rosa", 3), ("Domingo", "ouro", 0)], "jogo": [("No sofá", "verde", 1)]})
        pg = self.open_(width=1280)
        self.assertEqual(pg.evaluate("() => [...document.querySelectorAll('#sidebar > .side-h')].map(h => h.innerText.replace(/\\s+/g, ' '))"), ["Categorias 3"], "sem o Na lista")
        self.assertEqual(pg.locator("#sidebar .side-sub").all_inner_texts(), ["Filmes", "Jogos"], "as Séries e os Livros não têm categoria")
        self.assertEqual(pg.evaluate(ROWS), [["Para ver a dois", "3"], ["Domingo", "0"], ["No sofá", "1"]])
        self.assertEqual(pg.locator("#sidebar .side-list").evaluate_all("bs => bs.map(b => b.dataset.caminho)"), [f"/categoria/{ids[n]}" for n in ("Para ver a dois", "Domingo", "No sofá")], "o endereço da aba nova")
        colors = pg.locator("#sidebar .side-list .dot").evaluate_all("ds => ds.map(d => getComputedStyle(d).backgroundColor)")
        self.assertEqual(colors, ["rgb(255, 119, 169)", "rgb(242, 193, 78)", "rgb(139, 212, 95)"])
        # o que estava filtrado sai; fica só a categoria, e a linha dela acesa
        pg.click("#sidebar .side-link[data-v=buscar]")
        pg.click('[data-a="filtro-set"][data-k="situacao"][data-v="visto"]')
        self.assertEqual(self.marked_list(pg), ["Mídias"], "com uma situação, a aba")
        for name, kind, how_many in (("Para ver a dois", "filme", 3), ("No sofá", "jogo", 1)):
            pg.click(f"#sidebar .side-list:has-text('{name}')")
            pg.wait_for_function("n => document.querySelectorAll('#resultado :is(.heading, .poster-cover)').length === n", arg=how_many)
            self.assertEqual(self.marked_list(pg), [name], "não também a aba Mídias")
            self.assertEqual(pg.get_attribute("[data-k=tipo].on", "data-v"), kind)
            self.assertEqual(pg.get_attribute("[data-k=categoria].on", "data-v"), ids[name])
            self.assertEqual(pg.get_attribute("[data-k=situacao].on", "data-v"), "")
        pg.click("#sidebar .side-list:has-text('Domingo')")
        pg.wait_for_function("() => !document.querySelector('#resultado :is(.heading, .poster-cover)')")
        # com mais um filtro, a lista já não é a da linha: quem acende é a aba Mídias
        pg.fill("#b-text", "x")
        pg.wait_for_function("() => !document.querySelector('#sidebar .side-list[aria-current]')")
        self.assertEqual(self.marked_list(pg), ["Mídias"])
        pg.click("#sidebar [data-v=agora].side-link")
        self.assertEqual(self.marked_list(pg), ["Agora"])

    def test_a_lista_nova_comeca_do_alto(self):
        """Com o Buscar rolado, o toque noutra categoria mostra a lista dela pelo começo."""
        self.home({"filme": [("Para ver a dois", "rosa", 40), ("Domingo", "ouro", 38)]})
        pg = self.open_(width=1280)
        for target in (".side-list:has-text('Domingo')", ".side-list:has-text('Para ver a dois')"):
            pg.click("#sidebar " + target)
            pg.wait_for_selector("#resultado :is(.heading, .poster-cover)")
            self.assertEqual(pg.evaluate("window.scrollY"), 0, target)
            pg.evaluate("window.scrollTo(0, 900)")
            pg.wait_for_function("() => window.scrollY > 300")

    def test_as_categorias_unicas(self):
        """Uma lista só, sem os nomes dos tipos; o número e o Buscar com os títulos de todos os tipos."""
        self.home({"filme": [("Para ver a dois", "rosa", 5), ("Domingo", "ouro", 2)]}, unique_ones=True)
        pg = self.open_(width=1280)
        self.assertEqual(pg.locator("#sidebar .side-sub").count(), 0)
        self.assertEqual(pg.evaluate(ROWS), [["Para ver a dois", "5"], ["Domingo", "2"]])
        pg.click("#sidebar .side-list:has-text('Para ver a dois')")
        pg.wait_for_function("() => document.querySelectorAll('#resultado :is(.heading, .poster-cover)').length === 5")
        self.assertEqual(pg.get_attribute("[data-k=tipo].on", "data-v"), "")
        self.assertEqual(self.marked_list(pg), ["Para ver a dois"])
        pg.click("[data-k=tipo][data-v=filme]")
        pg.wait_for_function("() => document.querySelectorAll('#resultado :is(.heading, .poster-cover)').length === 2")
        self.assertEqual(self.marked_list(pg), ["Mídias"], "só os filmes dela não são os 5 da linha")

    def test_sem_categoria_e_no_celular(self):
        self.home({})
        pg = self.open_(width=1280)
        self.assertEqual(pg.locator("#sidebar .side-h").all_inner_texts(), [], "sem nenhuma, a lista não aparece")
        self.assertEqual(pg.locator("#side-q").count(), 0)
        self.home({"filme": [("Domingo", "ouro", 1)]})
        pg = self.open_(width=390)
        self.assertEqual(pg.locator("#side-q, .side-list").count(), 0, "no celular, nada muda")
        support.dimension(pg, 1000, 800)
        pg.wait_for_selector("#sidebar .side-list")
        self.assertEqual(pg.locator("#sidebar .side-sub").count(), 0, "um tipo só com categoria: sem o nome dele")
        self.assertTrue(pg.is_visible("#side-q"), "o Procurar à vista também com uma só")
        # num tipo desligado, as categorias dele saem
        S.change_settings({"tipos": {"filme": False}})
        pg = self.open_(width=1280)
        self.assertEqual(pg.locator("#side-q").count(), 0)

    def test_o_cursor_ja_no_procurar_nao_segura_o_que_mudou_em_outro_aparelho(self):
        self.home({"filme": [("Domingo", "ouro", 1)]})
        pg = self.open_(width=1280, before=lambda p: p.add_init_script("const si = window.setInterval; window.setInterval = (f, t, ...r) => { if (t === 20000) window.__conferir = f; return si(f, t, ...r); };"))
        pg.click('#sidebar [data-caminho="/buscar"]')
        pg.wait_for_function("() => document.activeElement.id === 'b-text'")
        d = S.read()
        d["categorias"]["filme"].append({"id": "c0000ff", "nome": "Ficção nova", "cor": "menta"})
        S.save_titles(d)
        pg.evaluate("() => window.__conferir()")
        pg.wait_for_function("() => document.querySelectorAll('#sidebar .side-list').length === 2")
        self.assertEqual(pg.evaluate("() => document.activeElement.id"), "b-text", "e o cursor continua no Procurar")

    def test_o_procurar_as_setas_e_o_tab(self):
        self.home({"filme": [("Ficção científica", "azul", 2), ("Domingo", "ouro", 1)], "serie": [("Só ficção leve", "rosa", 1), ("Noite", "lilas", 0)], "livro": [("Férias", "verde", 0)]})
        # a conferida de 20 em 20 segundos (o que mudou em outro aparelho), na mão do teste
        pg = self.open_(width=1280, before=lambda p: p.add_init_script("const si = window.setInterval; window.setInterval = (f, t, ...r) => { if (t === 20000) window.__conferir = f; return si(f, t, ...r); };"))
        self.assertEqual((pg.get_attribute("#side-q", "placeholder"), pg.get_attribute("#side-q", "aria-label")), ("Procurar", "Procurar categoria"))
        pg.fill("#side-q", "leve ficcao")
        self.assertEqual([n for n, _ in pg.evaluate(ROWS)], ["Só ficção leve"], "0.77.1: as palavras em qualquer ordem")
        pg.fill("#side-q", "FICCAO")
        self.assertEqual([n for n, _ in pg.evaluate(ROWS)], ["Ficção científica", "Só ficção leve"])
        self.assertEqual(pg.evaluate("() => [...document.querySelectorAll('#sidebar .side-sub')].filter(x => x.offsetWidth).map(x => x.textContent)"), ["Filmes", "Séries"], "o tipo sem nenhuma sai")
        self.assertFalse(pg.is_visible("#sidebar .side-empty"))
        # as setas andam na lista e o Enter abre; o foco fica na linha, com a tela nova
        name = "() => { const n = document.activeElement.querySelector('.sl-name'); return n ? n.textContent : document.activeElement.id; }"
        pg.keyboard.press("ArrowDown")
        self.assertEqual(pg.evaluate(name), "Ficção científica")
        pg.keyboard.press("ArrowDown")
        self.assertEqual(pg.evaluate(name), "Só ficção leve")
        pg.keyboard.press("ArrowUp")
        self.assertEqual(pg.evaluate(name), "Ficção científica")
        pg.keyboard.press("Enter")
        pg.wait_for_function("() => document.querySelectorAll('#resultado :is(.heading, .poster-cover)').length === 2")
        self.assertEqual((pg.evaluate(name), self.marked_list(pg)), ("Ficção científica", ["Ficção científica"]))
        self.assertEqual((pg.input_value("#side-q"), len(pg.evaluate(ROWS))), ("FICCAO", 2), "o que a pessoa procurou continua")
        # o Tab sai da lista para o próximo bloco, e o Shift+Tab volta para o Procurar
        pg.keyboard.press("Tab")
        self.assertFalse(pg.evaluate("() => !!document.activeElement.closest('#sidebar')"), "o Tab passa para a tela")
        pg.focus("#side-q")
        pg.keyboard.press("Tab")
        self.assertFalse(pg.evaluate("() => !!document.activeElement.closest('#sidebar')"))
        # um dado novo de outro aparelho redesenha a barra: o foco e o cursor continuam no Procurar
        pg.focus("#side-q")
        pg.evaluate("() => document.querySelector('#side-q').setSelectionRange(2, 2)")
        d = S.read()
        d["categorias"]["filme"].append({"id": "c0000ff", "nome": "Ficção nova", "cor": "menta"})
        S.save_titles(d)
        pg.evaluate("() => window.__conferir()")
        pg.wait_for_function("() => document.querySelectorAll('#sidebar .side-list').length === 6")
        self.assertEqual(pg.evaluate("() => { const a = document.activeElement; return [a.id, a.value, a.selectionStart]; }"), ["side-q", "FICCAO", 2])
        self.assertEqual([n for n, _ in pg.evaluate(ROWS)], ["Ficção científica", "Ficção nova", "Só ficção leve"])
        # nada com esse nome: só a frase; vazio, todas
        pg.fill("#side-q", "zzz")
        self.assertEqual((pg.evaluate(ROWS), pg.inner_text("#sidebar .side-lists").strip()), ([], "Nada com esse nome. Tente outra palavra."))
        pg.fill("#side-q", "")
        self.assertEqual(len(pg.evaluate(ROWS)), 6)
        self.assertFalse(pg.is_visible("#sidebar .side-empty"))

    FONT = """() => { const o = []; for (const b of document.querySelectorAll('#sidebar .side-list')) { const n = b.querySelector('.sl-name'), g = document.createRange(); g.selectNodeContents(n);
        const t = g.getBoundingClientRect(), r = n.getBoundingClientRect(), l = b.getBoundingClientRect(), q = b.querySelector('.side-num').getBoundingClientRect();
        o.push({ nome: n.textContent, letra: getComputedStyle(n).fontSize, linhas: Math.round(t.height / parseFloat(getComputedStyle(n).lineHeight)), alta: Math.round(l.height),
                 fora: t.right > q.left - 6 || t.right > r.right + .5 || q.right > l.right || t.top < l.top || t.bottom > l.bottom }); } return o; }"""

    def test_o_nome_inteiro_numa_linha(self):
        """O nome nunca corta nem dobra: a letra da lista toda, igual em todas, desce até 13 px, com a linha acesa em negrito e
        também na letra mais larga do Linux. O nome que nem com 13 px cabe vai para a linha de baixo, sem encolher os outros."""
        shorts = [("Para ver a dois", "rosa", 2), ("Domingo", "ouro", 1)]
        for extra, letters, fold in (([], ("16px",), False), ([("Para ver com as crianças", "azul", 12)], ("16px", "15px", "14px"), False), ([("Clássicos do cinema antigo", "azul", 3)], ("15px", "14px", "13px"), False),
                                     ([("Documentários de natureza e de história", "azul", 3)], ("16px",), True), ([("Supercalifragilisticoespialidoso e tudo!", "azul", 3)], ("16px",), True)):
            self.home({"filme": shorts + extra})
            for width in (1000, 1920):
                pg = self.open_(width=width)
                pg.wait_for_selector("#sidebar .side-list")
                for css in ("", LINUX_FONT):
                    if css:
                        pg.add_style_tag(content=css)
                        pg.evaluate("() => { delete document.querySelector('#sidebar .side-lists').dataset.letter; dispatchEvent(new Event('resize')); }")
                        pg.wait_for_selector("#sidebar .side-lists[data-letter]")
                    pg.click("#sidebar .side-list >> nth=-1")
                    pg.wait_for_selector("#sidebar .side-list[aria-current]")
                    m = pg.evaluate(self.FONT)
                    self.assertEqual([x["nome"] for x in m if x["fora"]], [], f"{width} {css}: {m}")
                    self.assertEqual(len({x["letra"] for x in m}), 1, "a mesma letra em toda a lista")
                    self.assertIn(m[0]["letra"], letters, f"{width} {css}: {m}")
                    self.assertEqual([x["linhas"] for x in m], [1] * (len(m) - 1) + [2 if fold else 1], f"{width} {css}: {m}")
                    self.assertTrue(all(x["alta"] == 38 for x in m[:2]), m)

    def test_muitas_categorias(self):
        """Com muitas, a lista vai inteira e a barra rola; o toque lá embaixo não volta a barra para o começo."""
        self.home({k: [(f"{n} {i}", "azul", 1 if i < 3 else 0) for i in range(20)] for k, n in (("filme", "Cinema"), ("serie", "Sofá"))})
        pg = self.open_(width=1280)
        self.assertEqual(len(pg.evaluate(ROWS)), 40)
        self.assertTrue(pg.evaluate("() => { const l = document.querySelector('#sidebar'); return l.scrollHeight > l.clientHeight && l.scrollWidth <= l.clientWidth; }"))
        last = pg.locator("#sidebar .side-list:has-text('Sofá 19')")
        last.scroll_into_view_if_needed()
        before = pg.evaluate("document.querySelector('#sidebar').scrollTop")
        self.assertGreater(before, 500)
        last.click()
        pg.wait_for_selector("#sidebar .side-list[aria-current]")
        self.assertEqual(self.marked_list(pg), ["Sofá 19"])
        self.assertEqual(pg.evaluate("document.querySelector('#sidebar').scrollTop"), before)

    def test_o_caminho_da_aba_nova(self):
        """No painel do Home Assistant, /categoria/<id> abre o Buscar naquela categoria; a que não existe mais, o Buscar inteiro."""
        ids = self.home({"serie": [("Noite", "lilas", 2)]})
        home = """<!doctype html><html><body style="margin:0"><home-assistant></home-assistant><iframe id="app" src="/" style="width:1200px;height:800px;border:0"></iframe>
<script>document.querySelector('home-assistant').hass = { themes: { darkMode: false } };</script></body></html>"""
        pg = self.nav.new_page(viewport={"width": 1240, "height": 820})
        pg.set_default_timeout(8000)
        self.addCleanup(pg.close)
        pg.route("**/casa-falsa.html", lambda r: r.fulfill(body=home, content_type="text/html"))
        pg.goto(self.base + "/casa-falsa.html")
        pg.frame_locator("#app").locator("#app .card").first.wait_for()
        app = next(f for f in pg.frames if f != pg.main_frame)
        do_send = lambda p: pg.evaluate("p => document.querySelector('#app').contentWindow.postMessage({type: 'home-assistant/properties', route: {path: p}}, '*')", p)
        do_send("/categoria/" + ids["Noite"])
        app.wait_for_function("() => document.querySelectorAll('#resultado :is(.heading, .poster-cover)').length === 2")
        self.assertEqual(self.marked_list(app), ["Noite"])
        do_send("/categoria/c0000aa")
        app.wait_for_function("() => document.querySelectorAll('#resultado :is(.heading, .poster-cover)').length === 3")
        self.assertEqual(self.marked_list(app), ["Mídias"])
        # O Procurar do CorrerIA abre a ficha de um título; o que saiu diz que não está mais aqui
        one = S.read()["titulos"][0]
        do_send("/titulo/" + one["id"])
        app.locator("#window .page-sheet", has_text=one["nome"]).wait_for()
        app.click("#window button[data-a=fechar] >> visible=true")
        do_send("/titulo/t0000000")
        app.locator("#toast", has_text="Este título não está mais aqui.").wait_for()


if __name__ == "__main__":
    unittest.main()
