"""Na tela: o pé de cada janela com botões embaixo, medido pelo tests/window_footer.py (igual nos 8 apps) em 390, 320 e 1280 px, e o que é só deste app: um
respiro só no fim, o fundo nos dois temas, o aviso que nunca cobre os botões, a tela baixa e a janela do + aberta pelo CorrerIA. Títulos e pessoas
inventados."""
import re
import unittest
from pathlib import Path

from tests import support
from tests import test_screen as T
from tests.support import S, ask_for
from tests.window_footer import Foot

MIC = """() => { navigator.mediaDevices.getUserMedia = async () => { const ac = new AudioContext(), o = ac.createOscillator(), d = ac.createMediaStreamDestination(); o.connect(d); o.start(); return d.stream; }; }"""
TOUCHES = "s => { const L = [...document.querySelectorAll(s)], b = L.find(x => x.getClientRects().length); if (b) b.click(); return !!b; }"
SYNOPSIS = "Uma família atravessa o mar num barco pequeno e aprende o nome de cada vento. " * 6


def build(base):
    """Um título de cada tipo, com as categorias e as pessoas, e um escrito pela casa."""
    support.clear()
    S.store_key(support.KEY)
    S.store_igdb(support.IGDB_ID, support.IGDB_SECRET)
    S.change_settings({"tipos": {"livro": True}})
    ids = {}
    for name, t in (("filme", {"tipo": "filme", "tmdb": 101, "situacao": "quero"}), ("outro", {"tipo": "filme", "tmdb": 103, "situacao": "quero"}),
                    ("serie", {"tipo": "serie", "tmdb": 202, "situacao": "quero"}), ("jogo", {"tipo": "jogo", "igdb": 701, "situacao": "quero"}),
                    ("livro", {"tipo": "livro", "gb": "gbRioLua01"})):
        ids[name] = S.add(t, "person.ana")["titulo"]["id"]
    for kind in ("filme", "serie", "jogo", "livro"):
        for name, color in (("Para ver em família", "azul"), ("De novo um dia", "verde")):
            ask_for(base, "POST", "/api/categorias", {"acao": "nova", "tipo": kind, "nome": name, "cor": color})
    ids["mao"] = ask_for(base, "POST", "/api/titulo", {"acao": "escrever", "tipo": "filme", "nome": "Barco de Papel", "ano": "1998", "sinopse": SYNOPSIS[:1100]})[1]["titulo"]["id"]
    return ids


def open_dialog(base, *taps):
    """A janela no fim dos toques (cada um, um seletor), a partir da tela nova."""
    def go_to(pg):
        pg.goto(base + "/")
        pg.wait_for_selector("#app .card")
        pg.evaluate(MIC)
        for s in taps:
            pg.wait_for_function(TOUCHES, arg=s)
            pg.wait_for_timeout(60)
        pg.wait_for_selector("#window .dialog-footer")
    return go_to


NAV = "#nav [data-v={0}], #sidebar [data-v={0}]"
MEDIA_LIST, MORE, MORE1 = NAV.format("buscar"), NAV.format("mais"), "#nav .add, #app .add-top"
END = ".dialog-body"  # quem rola é a janela por dentro do cabeçalho: o fim dela é o da janela (o teste confere)


def dialogs(base, ids):
    info_card = lambda k: (MEDIA_LIST, f"#app [data-a=abrir][data-id={ids[k]}]")  # noqa: E731
    order = lambda *go_to: (*go_to, "#app .order-end")  # noqa: E731
    more = lambda v: (MORE, f"#app [data-a=ir-{v}], #sidebar [data-v={v}]")  # noqa: E731
    cats = (MORE, "#app [data-screen=categorias]")
    data = (MORE, "#app [data-a=ir-config]", "#app [data-a=aba][data-v=dados]")
    return [(name, open_dialog(base, *taps)) for name, taps in (
        ("Ficha do filme", info_card("filme")), ("Ficha da série", info_card("serie")), ("Ficha do jogo", info_card("jogo")), ("Ficha do livro", info_card("livro")),
        ("Ficha escrita à mão", info_card("mao")), ("Ficha, Apagar", (*info_card("filme"), ".dialog-footer [data-a=conf]")),
        ("Escrever à mão", (MORE1, ".page-sheet [data-a=add-mao]")), ("Escrever à mão, um livro", (MORE1, ".page-sheet [data-a=add-mao]", ".page-sheet [data-a=mao-tipo][data-v=livro]")),
        ("Editar", (*info_card("mao"), ".dialog-footer [data-a=mao-editar]")),
        ("Nova categoria", (*cats, MORE1)), ("Categoria", (*cats, "#app .cat-line")), ("Categoria, Apagar", (*cats, "#app .cat-line", ".dialog-footer [data-a=conf]")),
        ("Alterar", (MEDIA_LIST, "#app [data-a=sel-comecar]", f"#app [data-a=sel-marcar][data-id={ids['filme']}]", "#app [data-a=sel-alterar]")),
        ("Alterar, com a data", (MEDIA_LIST, "#app [data-a=sel-comecar]", f"#app [data-a=sel-marcar][data-id={ids['filme']}]", "#app [data-a=sel-alterar]", ".page-sheet [data-a=lote-sit][data-v=visto]", ".page-sheet #watched-date")),
        ("O que ver hoje", ("#app [data-a=sorteio]",)), ("Escolher juntos", ("#app [data-a=sorteio]", ".page-sheet [data-a=juntos]")), ("Coleção de filmes", (*info_card("filme"), ".page-sheet [data-a=abrir-colecao]")), ("Coleção de jogos", (*info_card("jogo"), ".page-sheet [data-a=abrir-colecao]")),
        ("Colar mensagem", (MORE1, ".page-sheet [data-a=add-colar]")), ("Falar", ("#app .mic-top",)),
        ("Importar da Netflix", (*data, "#assistidos [data-v=netflix]")), ("Importar do Prime Video", (*data, "#assistidos [data-v=prime]")),
        ("Ordem do Agora", order()), ("Ordem dos Gráficos", order(*more("graficos"))), ("Ordem do Relatório", order(*more("relatorio"))))]


class TheFoot(unittest.TestCase):
    """O tests/window_footer.py, que abre o Chromium dele."""

    @unittest.skipIf(T.sync_playwright is None, "sem o playwright")
    def test_o_salvar_sempre_a_vista(self):
        support.pin_today(self)
        base = support.Server.do_upload()
        js = dialogs(base, build(base))
        # a pergunta do Apagar fica entre os campos e os botões, dentro do pé
        ruler = Foot(base + "/", js, dialog=END, foot=".dialog-footer", is_ready="#app .card", waits=300, loose=[(r"Apagar .*vão", "a pergunta fica entre os campos e os botões")])
        errors = ruler.measure()
        self.assertEqual(errors, [], "\n" + "\n".join(errors))
        # 18 px em todas; a altura em vh dá uma janela com meio pixel (17,2 px), e o window_footer.py não rola os 2 px que faltam numa delas
        gaps = {k: (r["vao"], r["alto"]) for k, r in ruler.seen_items.items() if "Apagar" not in k[0]}
        self.assertEqual({k: v for k, v in gaps.items() if not 17 - (v[1] if v[1] <= 2 else 0) <= v[0] <= 18}, {}, "18 px em todas")
        they_scroll = {n for (n, w), r in ruler.seen_items.items() if r.get("alto", 0) > 60}
        self.assertGreaterEqual(len(they_scroll), 8, f"janelas compridas para medir ({sorted(they_scroll)})")


# o fim da janela, por dentro: o último que se vê, os botões, o fundo e o aviso
MEASURE_IT = r"""() => { const f = document.querySelector('.page-sheet'), c = f.querySelector('.dialog-body'), m = c.querySelector('.dialog-middle'), p = c.querySelector('.dialog-footer'); c.scrollTop = c.scrollHeight;
  const cx = e => e.getBoundingClientRect(), bt = [...p.querySelectorAll('button')], chao = e => { let y = -1e9; const w = document.createTreeWalker(e, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
    for (let n = w.nextNode(); n; n = w.nextNode()) { if (n.nodeType === 3) { if (!n.data.trim() || !n.parentElement.getClientRects().length) continue; const r = document.createRange(); r.selectNodeContents(n); y = Math.max(y, r.getBoundingClientRect().bottom); }
      else if (/^(BUTTON|INPUT|TEXTAREA|SELECT|IMG)$/.test(n.tagName) && n.getClientRects().length && n.offsetHeight > 1) y = Math.max(y, cx(n).bottom); } return y; };
  return { vao: Math.round(cx(bt[0]).top - chao(m)), fim: Math.round(cx(f).bottom - cx(c).bottom), baixo: Math.round(cx(f).bottom - Math.max(...bt.map(b => cx(b).bottom))),
    fundos: [getComputedStyle(p).backgroundColor, getComputedStyle(f).backgroundColor], pos: getComputedStyle(p).position, altos: [...new Set(bt.map(b => Math.round(cx(b).height)))], linhas: new Set(bt.map(b => Math.round(cx(b).top))).size }; }"""
# o aviso na tela, com o texto dado, e o quanto ele entra em cada botão do pé
NOTICE = """([t, acao]) => { const e = document.querySelector('#toast'); e.innerHTML = '<span class="toast-t"></span>' + (acao ? '<button type="button" class="toast-a">Desfazer</button>' : ''); e.firstChild.textContent = t; e.classList.toggle('with-action', acao); e.classList.add('on');
  e.getAnimations().forEach(a => a.finish()); const r = e.getBoundingClientRect(), cobre = [...document.querySelectorAll('.dialog-footer button')].filter(b => { const q = b.getBoundingClientRect(); return q.left < r.right && r.left < q.right && q.top < r.bottom && r.top < q.bottom; }).length;
  return { cobre, alto: Math.round(r.height), topo: Math.round(r.top), fim: Math.round(innerHeight - r.bottom), lado: Math.round(Math.min(r.left, innerWidth - r.right)) }; }"""
NOTICES = (("Salvo.", False), ("Não deu para ler o código na foto: chegue mais perto, com luz, ou escreva o número que fica embaixo dele.", False), ("A Grande Viagem de Ana e Beto até o Farol Distante: fora da lista.", True))


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class FootFromHere(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)

    def setUp(self):
        T.TestScreen.setUp(self)
        self.js = dict(dialogs(self.base, build(self.base)))

    def open_(self, name, width, height=800, theme_name="light", **context):
        pg = self.nav.new_page(viewport={"width": width, "height": height}, color_scheme=theme_name, **context)
        pg.set_default_timeout(8000)
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        self.addCleanup(pg.close)
        self.js[name](pg)
        pg.wait_for_function("() => !document.querySelector('#window .page-sheet').getAnimations().length")
        return pg

    def test_um_respiro_so_e_o_fundo_da_janela(self):
        """Do último campo aos botões, 18 px do que se vê (e não de uma caixa com um respiro dentro); dos botões ao fim da janela, 22."""
        for name in self.js:
            if "Apagar" in name:
                continue
            for width, theme_name in ((390, "light"), (1280, "dark")):
                with self.subTest(nome=name, largura=width):
                    pg = self.open_(name, width, theme_name=theme_name)
                    m = pg.evaluate(MEASURE_IT)
                    # a coleção tem sempre a altura toda: com poucos filmes, o pé fica no fim e sobra lugar no meio
                    self.assertTrue(16 <= m["vao"] <= (28 if not name.startswith("Coleção") else 800), m)
                    self.assertEqual((m["fim"], m["pos"]), (0, "sticky"), m)
                    self.assertAlmostEqual(m["baixo"], 22, delta=1)
                    self.assertEqual(m["fundos"][0], m["fundos"][1], m)
                    self.assertEqual((m["altos"], m["linhas"]), ([50], 1), "os botões numa linha só, da mesma altura")
                    pg.close()
        self.assertEqual(self.errors, [])

    def test_o_aviso_nunca_cobre_os_botoes(self):
        for name in ("Ficha da série", "Escrever à mão", "Colar mensagem"):
            for width, height in ((390, 844), (320, 568), (1280, 720), (1280, 600), (1000, 620)):
                pg = self.open_(name, width, height)
                for text, action in NOTICES:
                    with self.subTest(nome=name, tela=f"{width}x{height}", texto=text[:20]):
                        m = pg.evaluate(NOTICE, [text, action])
                        self.assertEqual(m["cobre"], 0, m)
                        self.assertGreaterEqual(m["lado"], 16, m)
                        self.assertEqual(m["topo"], 16, "no alto")
                        self.assertLess(m["alto"], 100, "um texto comprido usa a largura da tela, não a metade dela")
                pg.close()
        # sem a janela, embaixo, como sempre
        pg = self.open_("Colar mensagem", 390)
        for _ in range(2):
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(200)
        pg.wait_for_selector("#window .page-sheet", state="detached")
        self.assertLess(pg.evaluate(NOTICE, ["Salvo.", False])["fim"], 120)

    def test_a_tela_baixa_e_o_campo_atras_do_pe(self):
        """Com o teclado aberto numa tela baixa, o pé rola com o resto. O Nome que falta, atrás dos botões, aparece (no celular, sem o foco)."""
        pg = self.open_("Escrever à mão", 390, 400)
        self.assertEqual(pg.evaluate("getComputedStyle(document.querySelector('.dialog-footer')).position"), "static")
        pg.close()
        pg = self.open_("Escrever à mão", 390, 560, has_touch=True, is_mobile=True)
        # o Nome atrás do pé, dentro da tela
        behind = """() => { const c = document.querySelector('.dialog-body'), n = document.querySelector('#mao-nome'), p = document.querySelector('.dialog-footer').getBoundingClientRect(), r = n.getBoundingClientRect();
          document.querySelector('.dialog-middle').style.paddingTop = (18 + p.bottom - r.bottom - 4) + 'px'; c.scrollTop = 0; const x = n.getBoundingClientRect(); return x.bottom > p.top && x.bottom <= innerHeight; }"""
        self.assertTrue(pg.evaluate(behind), "o Nome atrás do pé, dentro da tela")
        pg.click(".dialog-footer [data-a=mao-salvar]")
        pg.wait_for_selector("#mao-nome[aria-invalid=true]")
        self.assertTrue(pg.evaluate("document.querySelector('#mao-nome').getBoundingClientRect().bottom < document.querySelector('.dialog-footer').getBoundingClientRect().top"), "à vista")
        self.assertNotEqual(pg.evaluate("document.activeElement.id"), "mao-nome", "no celular, sem abrir o teclado")

    def test_o_tab_nunca_para_atras_do_pe(self):
        """O teclado no computador: cada campo com o foco fica acima dos botões."""
        pg = self.open_("Editar", 1280, 600)
        pg.focus("#mao-nome")
        for _ in range(14):
            pg.keyboard.press("Tab")
            m = pg.evaluate("""() => { const a = document.activeElement, p = document.querySelector('.dialog-footer'); if (!a.closest('.dialog-middle')) return null; const r = a.getBoundingClientRect(); return [a.id || a.textContent.trim(), Math.round(p.getBoundingClientRect().top - r.bottom)]; }""")
            if m:
                self.assertGreaterEqual(m[1], 0, f"{m[0]} atrás dos botões")

    def test_pelo_correria(self):
        """O + aberto pelo CorrerIA (?novo=…&janela=1): a janela é a página inteira, com o pé no fim dela e o aviso no alto."""
        for width, height in ((390, 700), (1100, 760)):
            with self.subTest(largura=width):
                pg = self.nav.new_page(viewport={"width": width, "height": height}, color_scheme="light")
                pg.set_default_timeout(8000)
                self.addCleanup(pg.close)
                pg.goto(self.base + "/?novo=filme&janela=1")
                pg.click(".page-sheet [data-a=add-mao]")
                pg.wait_for_selector("#mao-nome")
                m = pg.evaluate(MEASURE_IT)
                self.assertEqual((m["fim"], m["baixo"]), (0, 22), m)
                self.assertEqual(pg.evaluate("Math.round(document.querySelector('.dialog-footer').getBoundingClientRect().bottom)"), height)
                for text, action in NOTICES:
                    a = pg.evaluate(NOTICE, [text, action])
                    self.assertEqual((a["cobre"], a["topo"]), (0, 16), a)

    def test_a_conversa_continua_com_o_campo_dela(self):
        pg = self.nav.new_page(viewport={"width": 390, "height": 800}, color_scheme="light")
        self.addCleanup(pg.close)
        pg.goto(self.base + "/")
        pg.click("#app .chat-top")
        pg.wait_for_selector(".page-sheet.conversation #conv-text")
        self.assertEqual(pg.evaluate("[document.querySelectorAll('.dialog-body .dialog-footer').length, getComputedStyle(document.querySelector('.page-sheet.conversation > .dialog-footer')).borderTopWidth]"), [0, "1px"])

    def test_o_mesmo_nome_em_todo_pe(self):
        """O texto do código: nenhum botão de fechar a janela no meio dela (o pe do folhaX) nem outro pé escrito à mão."""
        app = support.fonte_da_tela()
        self.assertEqual(len(re.findall(r'class="dialog-footer"', app)), 1)


if __name__ == "__main__":
    unittest.main()
