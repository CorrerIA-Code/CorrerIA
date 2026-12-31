"""OdisseIA: o que mudou na tela, no navegador de verdade. No celular, o alto das listas começa fechado; os dados que o app não abriu, ou que voltou
de uma versão, aparecem num cartão; a nota não se perde; o Desfazer em tudo o que muda a situação; a Ordem dos cartões também no Agora; o que não
veio tem o Tentar de novo e volta sozinho com a conexão. O servidor e o TMDB de mentira do tests/test_screen.py; a casa inventada (Ana e Beto)."""
import datetime
import unittest

from tests import test_screen as T, test_screen_more as M
from tests.support import S

ANA, BETO = "person.ana", "person.beto"


def day(n):
    return (datetime.date.today() + datetime.timedelta(days=n)).isoformat()


MOVIE = {"id": "t0000e001", "tipo": "filme", "nome": "Rio Lua", "notas": "Com pipoca"}
SERIES_ITEM = {"id": "t0000e002", "tipo": "serie", "nome": "Casa no Morro", "temp": 1, "ep": 1, "quem": [ANA],
         "temporadas": [{"n": 1, "episodios": 6}], "ultimo": {"data": day(-3), "temp": 1, "ep": 4, "nome": ""}}
GAME = {"id": "t0000e003", "tipo": "jogo", "nome": "Ilha Azul", "jogando": True}
BOOK = {"id": "t0000e004", "tipo": "livro", "nome": "O Farol", "pagina": 10, "paginas": 320}


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Revision(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    setUp = T.TestScreen.setUp
    open_, saw, config = M.More.open_, M.More.saw, M.More.config

    def home(self, *title_list, **more):
        d = S.read()
        d["titulos"] = [dict({"quem": [], "situacao": "quero"}, **t) for t in title_list]
        d["ajustes"]["tipos"] = {"filme": True, "serie": True, "jogo": True, "livro": True}
        d["ajustes"].update(more.pop("ajustes", {}))
        d.update(more)
        S.save_titles(d)

    def title(self, i=0):
        return S.read()["titulos"][i]

    def info_card(self, pg, name):
        pg.click(f"#resultado .heading:has-text('{name}')")
        pg.wait_for_selector(".page-sheet")

    # ---------------------------------------------------------------- as listas
    def test_no_celular_o_alto_da_lista_comeca_fechado(self):
        """O Filtros, o Agrupar por, o Ordenar por e o Ver como começam fechados no celular, para a lista aparecer, e abertos no computador;
        o que a pessoa abre fica aberto."""
        self.home(MOVIE, SERIES_ITEM)
        reset = lambda p: p.add_init_script("""if (!sessionStorage.z) { sessionStorage.z = 1;
            for (const k of ['odisseia-filtros', 'odisseia-vistos-filtros', 'odisseia-agrupar-fechado', 'odisseia-ordenar-fechado', 'odisseia-ver-fechado']) localStorage.removeItem(k); }""")
        TOP_EDGE = "() => [...document.querySelectorAll('#app .filters-h, #app .grouping-l')].map(b => b.getAttribute('aria-expanded'))"
        pg = self.open_(before=reset)
        pg.click("#nav [data-v=buscar]")
        pg.wait_for_selector("#resultado .heading")
        self.assertEqual(pg.evaluate(TOP_EDGE), ["false"] * 4)
        self.assertLess(pg.evaluate("() => document.querySelector('#resultado .heading').getBoundingClientRect().top"), 520, "o primeiro título sem rolar")
        pg.click("#app .filters-h")
        self.assertEqual(pg.evaluate(TOP_EDGE), ["true", "false", "false", "false"])
        pg.reload()
        pg.wait_for_selector("#app .card")
        pg.click("#nav [data-v=buscar]")
        self.assertEqual(pg.get_attribute("#app .filters-h", "aria-expanded"), "true", "o aparelho lembra")
        pg = self.open_(width=1280, before=reset)
        pg.click("#sidebar [data-v=buscar]")
        pg.wait_for_selector("#resultado .poster")
        self.assertEqual(pg.evaluate(TOP_EDGE), ["true"] * 4)
        pg = self.open_(width=1000, before=reset)
        pg.click("#sidebar [data-v=buscar]")
        pg.wait_for_selector("#resultado .poster")
        self.assertEqual(pg.evaluate(TOP_EDGE), ["false", "true", "false", "true"], "no notebook estreito, os filtros e o Ordenar por abertos tomariam a tela")
        self.assertLess(pg.evaluate("() => document.querySelector('#resultado .poster').getBoundingClientRect().top"), 620)

    def test_o_meio_da_linha_abre_o_titulo(self):
        """A etiqueta da categoria tem mais lugar para o dedo, mas o meio da linha continua abrindo o título."""
        self.home(dict(MOVIE, categoria="c0000e1"), categorias={"filme": [{"id": "c0000e1", "nome": "Favoritos", "cor": "azul"}]})
        pg = self.open_()
        pg.click("#nav [data-v=buscar]")
        self.assertGreaterEqual(pg.locator("#resultado .cat-tap").bounding_box()["height"], 30)
        pg.click("#resultado .heading")
        pg.wait_for_selector(".page-sheet #f-notas")
        pg.keyboard.press("Escape")
        pg.wait_for_selector(".page-sheet", state="detached")
        pg.click("#resultado .cat-tap")
        pg.wait_for_selector(".page-sheet [data-a=cat]")
        self.assertEqual(pg.locator(".page-sheet #f-notas").count(), 0, "na etiqueta, só a categoria")

    def test_a_etiqueta_comprida_nao_entra_embaixo_do_botao(self):
        """A categoria de nome comprido quebra entre as palavras. Antes, na coluna estreita (o celular de 320 px, as duas colunas do computador), ela
        e a linha do episódio entravam embaixo do botão do próximo episódio."""
        self.home(dict(SERIES_ITEM, categoria="c0000e1"), MOVIE, categorias={"serie": [{"id": "c0000e1", "nome": "Para ver com os avós no fim de semana", "cor": "azul"}]})
        for wid in (320, 390, 1000, 1280):
            with self.subTest(larg=wid):
                pg = self.open_(width=wid)
                li = "#app .line-heading:has(.plus-one):has-text('Casa no Morro')"
                pg.wait_for_selector(li)
                leftover, truncated = pg.eval_on_selector(li, """l => {
                    const b = l.querySelector('.plus-one').getBoundingClientRect().left, t = l.querySelector('.cat-tag');
                    return [Math.max(...[...l.querySelectorAll('.t-g b, .t-g small, .cat-tag, .people-mini')].map(e => e.getBoundingClientRect().right)) - b, t.scrollWidth > t.clientWidth + 1];
                }""")
                self.assertLessEqual(leftover, 0, "nada da linha embaixo do botão")
                self.assertFalse(truncated, "o nome inteiro")

    def test_procurar_no_concluidos_e_limpar(self):
        """O Concluídos também tem o Procurar; sem nada achado, o que fazer e o botão que limpa."""
        self.home(*[dict(MOVIE, id=f"t0000e01{i}", nome=n, situacao="visto", visto_em=day(-i) + "T20:00:00") for i, n in enumerate(("Rio Lua", "Mar Aberto"))])
        pg = self.open_()
        pg.click("#nav [data-v=vistos]")
        pg.fill("#v-text", "mar")
        pg.wait_for_function("() => document.querySelectorAll('#vistos .heading').length === 1")
        self.assertIn("Mar Aberto", pg.inner_text("#vistos"))
        pg.fill("#v-text", "zzz")
        pg.wait_for_selector("[data-a=v-limpar]")
        self.assertIn("Nada com esse nome. Tente outra palavra.", pg.inner_text("#app"))
        pg.click("[data-a=v-limpar]")
        pg.wait_for_function("() => document.querySelectorAll('#vistos .heading').length === 2")

    # ---------------------------------------------------------------- os dados que não abriram
    def test_o_arquivo_que_voltou_e_o_que_nao_abriu(self):
        """O app voltou sozinho a uma versão: o cartão diz de quando ela é, até o Entendi. Nada abriu: o cartão no lugar da
        lista, em vez de uma casa vazia."""
        self.home(MOVIE)

        def state(**k):
            def f(route):
                j = route.fetch().json()
                route.fulfill(json=dict(j, **k))
            return f
        back = state(voltou="2026-12-20T21:15:00")
        pg = self.open_(before=lambda p: p.route("**/api/estado", back))
        self.assertIn("O arquivo dos dados estragou. Voltei à versão de 20/12/2026, 21:15. O que mudou depois dela se perdeu.", pg.inner_text("#voltou"))
        pg.unroute("**/api/estado")
        with pg.expect_response("**/api/dados/entendi"):
            pg.click("#voltou [data-a=entendi]")
        pg.wait_for_selector("#voltou", state="detached")
        pg = self.open_(before=lambda p: p.route("**/api/estado", state(nao_abriu=True, titulos=[])))
        for v in ("agora", "buscar", "vistos", "graficos", "relatorio"):  # Os dois últimos mostravam os zeros de uma casa vazia
            if v in ("graficos", "relatorio"):
                pg.click("#nav [data-v=mais]")
                pg.click(f"[data-a=ir-{v}]")
            else:
                pg.click(f"#nav [data-v={v}]")
            self.assertIn("Não consegui abrir os dados guardados. Nada foi apagado. Restaure um backup ou importe um arquivo.", pg.inner_text("#nao-abriu"), v)
            self.assertEqual(pg.locator("#app .card").count(), 1, f"{v}: só o cartão que explica")
            self.assertEqual(pg.locator("#app .rep-pdf, #app .g-num").count(), 0, f"{v}: nem os zeros nem o PDF")
        pg.click("#nao-abriu [data-a=ver-zips]")
        pg.wait_for_selector(".page-sheet:has-text('Backups')")

    # ---------------------------------------------------------------- a ficha
    def test_a_nota_nao_se_perde(self):
        """A nota que não chegou ao servidor fica no campo e no aparelho, com o Tentar de novo; duas pessoas na mesma nota
        ficam com os dois textos; perto do limite, quantas letras cabem."""
        self.home(MOVIE)
        pg = self.open_()
        pg.click("#nav [data-v=buscar]")
        self.info_card(pg, "Rio Lua")
        pg.route("**/api/titulo", lambda r: r.abort())
        pg.fill("#f-notas", "Rever no domingo")
        pg.locator("#f-notas").blur()
        pg.wait_for_selector(".page-sheet .rating-missing")
        self.assertEqual(pg.inner_text(".page-sheet .rating-missing p"), "A nota não foi salva. Sem conexão com o Home Assistant.")
        pg.keyboard.press("Escape")
        pg.wait_for_selector(".page-sheet", state="detached")
        self.info_card(pg, "Rio Lua")
        self.assertEqual(pg.input_value("#f-notas"), "Rever no domingo", "o que se escreveu continua ali")
        self.assertEqual(self.title()["notas"], "Com pipoca", "e o servidor não recebeu")
        pg.unroute("**/api/titulo")
        pg.click(".page-sheet [data-a=nota-salvar]")
        pg.wait_for_selector(".page-sheet .rating-missing", state="detached")
        self.assertEqual(self.title()["notas"], "Rever no domingo")
        # outra pessoa escreve na mesma nota
        pg.fill("#f-notas", "Rever no domingo com a Carla")
        d = S.read()
        d["titulos"][0]["notas"] = "Rever no domingo. Levar pipoca"
        S.save_titles(d)
        pg.locator("#f-notas").blur()
        self.saw(pg, "Outra pessoa também escreveu nesta nota. Ficaram os dois textos.")
        for part in ("com a Carla", "Levar pipoca"):
            self.assertIn(part, self.title()["notas"])
        pg.fill("#f-notas", "a" * 3950)
        self.assertEqual(pg.inner_text("#f-notes-account"), "Cabem mais 50 letras.")
        pg.fill("#f-notas", "a" * 3999)
        self.assertEqual(pg.inner_text("#f-notes-account"), "Cabe mais 1 letra.")

    def test_a_nota_espera_a_conexao(self):
        """Escreveu sem conexão e fechou a ficha: quando a conexão volta, a nota vai sozinha."""
        self.home(MOVIE)
        pg = self.open_()
        pg.click("#nav [data-v=buscar]")
        self.info_card(pg, "Rio Lua")
        pg.route("**/api/titulo", lambda r: r.abort())
        pg.fill("#f-notas", "Da próxima, com legenda")
        pg.keyboard.press("Escape")
        pg.wait_for_selector(".page-sheet", state="detached")
        pg.wait_for_function("() => (JSON.parse(localStorage.getItem('odisseia-notas') || '{}').t0000e001 || {}).erro")
        pg.unroute("**/api/titulo")
        with pg.expect_response("**/api/titulo"):
            pg.evaluate("() => dispatchEvent(new Event('online'))")
        pg.wait_for_function("() => localStorage.getItem('odisseia-notas') === '{}'")
        self.assertEqual(self.title()["notas"], "Da próxima, com legenda")

    def test_desfazer_o_episodio_a_situacao_e_o_apagar(self):
        """O «Vi o episódio», a situação e o Apagar dizem o que mudou, com o Desfazer; um toque duplo conta um episódio só."""
        self.home(SERIES_ITEM, MOVIE)
        pg = self.open_()
        requests = []
        pg.on("request", lambda r: requests.append(r.post_data_json) if r.url.endswith("/api/titulo") else None)
        pg.evaluate("() => { const b = document.querySelector('#app [data-a=proximo]'); b.click(); b.click(); }")
        self.saw(pg, "Casa no Morro: T1 E2 visto.")
        self.assertEqual([p["ep"] for p in requests if p["acao"] == "proximo"], [[1, 2]], "o segundo toque não conta")
        pg.click("#toast .toast-a")
        self.saw(pg, "Desfeito.")
        self.assertEqual([self.title()["temp"], self.title()["ep"]], [1, 1])
        pg.click("#nav [data-v=buscar]")
        self.info_card(pg, "Rio Lua")
        pg.click(".page-sheet [data-a=sit][data-v=visto]")
        self.saw(pg, "Rio Lua: Visto.")
        self.assertEqual(self.title(1)["situacao"], "visto")
        pg.click("#toast .toast-a")
        pg.wait_for_function("() => document.querySelector('.page-sheet [data-a=sit][data-v=quero]').classList.contains('on')")
        self.assertEqual([self.title(1)["situacao"], self.title(1).get("visto_em") or ""], ["quero", ""])
        pg.click(".page-sheet [data-a=conf]")
        self.assertIn("Apagar «Rio Lua» da lista?", pg.inner_text(".page-sheet"))
        pg.evaluate("() => { const b = document.querySelector('.page-sheet [data-a=apagar]'); b.click(); b.click(); }")
        pg.wait_for_selector(".page-sheet", state="detached")
        self.assertEqual(len(S.read()["titulos"]), 1)
        self.assertEqual(len([r for r in requests if r["acao"] == "apagar_varios"]), 1, "o segundo toque não apaga de novo, nem tira o Desfazer")
        pg.click("#toast .toast-a")
        pg.wait_for_selector("#resultado .heading:has-text('Rio Lua')")
        self.assertEqual([t["notas"] for t in S.read()["titulos"] if t["nome"] == "Rio Lua"], ["Com pipoca"], "volta com as notas")

    def test_a_pagina_e_o_total_do_livro(self):
        """A edição da casa tem outro número de páginas: o total se muda ao lado da página."""
        self.home(BOOK)
        pg = self.open_()
        pg.click("#nav [data-v=buscar]")
        self.info_card(pg, "O Farol")
        self.assertEqual([pg.input_value("#f-page"), pg.input_value("#f-pages")], ["10", "320"])
        pg.fill("#f-page", "40")
        pg.fill("#f-pages", "280")
        pg.press("#f-pages", "Enter")
        pg.wait_for_function("() => document.querySelector('.page-sheet .page-txt').textContent.includes('280')")
        self.assertEqual([self.title()["pagina"], self.title()["paginas"]], [40, 280])

    # ---------------------------------------------------------------- o Adicionar, os cartões e as abas
    def test_uma_fonte_que_nao_respondeu(self):
        """Uma das fontes não respondeu: o que as outras acharam aparece, com a frase da que faltou e o Tentar de novo."""
        self.home()
        found = {"tipo": "filme", "tmdb": 9301, "nome": "Rio Lua", "ano": 2020}
        pg = self.open_(before=lambda p: p.route("**/api/busca?*", lambda r: r.fulfill(json={"resultados": [found], "falhas": ["O IGDB não respondeu."]})))
        pg.click("#nav .add")
        pg.fill("#add-q", "rio")
        pg.wait_for_selector(".page-sheet [data-a=add-de-novo]")
        self.assertIn("Rio Lua", pg.inner_text(".page-sheet"))
        self.assertIn("O IGDB não respondeu.", pg.inner_text(".page-sheet"))
        with pg.expect_request("**/api/busca?*"):
            pg.click(".page-sheet [data-a=add-de-novo]")

    def test_a_ordem_dos_cartoes_do_agora(self):
        """A Ordem dos cartões, que só os Gráficos tinham, também no Agora: esconder um cartão tira só dele."""
        self.home(SERIES_ITEM, GAME, BOOK)
        pg = self.open_()
        self.assertEqual(pg.locator("#app .card h2").all_inner_texts()[1:], ["Continuar vendo 1", "Continuar lendo 1", "Continuar jogando 1"], "depois do Comece aqui")
        pg.click("[data-a=gr-ordem-abrir]")
        pg.wait_for_selector(".page-sheet .ord-list")
        self.assertIn("A ordem do Agora e quais cartões aparecem, para todos da casa.", pg.inner_text(".page-sheet"))
        with pg.expect_response("**/api/ajustes"):
            pg.click(".page-sheet .ord-line:has-text('Continuar jogando') [data-a=gr-mostrar]")
        pg.keyboard.press("Escape")
        pg.wait_for_selector(".page-sheet", state="detached")
        self.assertNotIn("Ilha Azul", pg.inner_text("#app"))
        self.assertIn("Casa no Morro", pg.inner_text("#app"))
        self.assertEqual([len(S.read()["ajustes"]["agora_ocultos"]), S.read()["ajustes"]["graficos_ocultos"]], [1, []])

    def test_as_abas_que_nao_cabem(self):
        """Numa tela estreita, a barra das abas mostra a seta do lado em que há mais, e a aba escolhida aparece inteira."""
        self.home(MOVIE)
        pg = self.open_(width=320)
        pg.click("#nav .add")
        pg.wait_for_selector(".page-sheet .tab-row-wrap")
        SIDES = "() => { const w = document.querySelector('.page-sheet .tab-row-wrap').classList; return [w.contains('has-left'), w.contains('has-right')]; }"
        self.assertEqual(pg.evaluate(SIDES), [False, True])
        pg.evaluate("() => document.querySelector('.page-sheet [data-a=add-tipo][data-v=livro]').click()")
        pg.wait_for_function("() => document.querySelector('.page-sheet .tab-row-wrap').classList.contains('has-left')")
        self.assertEqual(pg.evaluate(SIDES), [True, False])
        self.assertTrue(pg.evaluate("() => { const a = document.querySelector('.page-sheet .tab-row').getBoundingClientRect(), b = document.querySelector('.page-sheet .tab-row .on').getBoundingClientRect(); return b.left >= a.left - 1 && b.right <= a.right + 1; }"))
        pg.evaluate("() => { document.querySelector('.page-sheet .tab-row').scrollLeft = 0; }")
        pg.wait_for_function("() => !document.querySelector('.page-sheet .tab-row-wrap').classList.contains('has-left')")

    def test_o_sobre_fecha_e_as_lojas_num_cartao(self):
        """O Sobre como nos outros apps, com a seta e o Fechar tudo; as lojas de jogos juntas num cartão só, cada uma com a chave."""
        self.home(MOVIE)
        pg = self.open_()
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=sobre]")
        pg.wait_for_selector("#versao")  # O Novidades da versão, que chega depois da tela
        pg.wait_for_selector("#app .fold-all-button:has-text('Fechar tudo')")  # o texto também
        self.assertEqual((pg.locator("#app .card > .rot[aria-expanded=true]").count(), pg.locator("#app .fold-all-button").inner_text().strip()), (3, "Fechar tudo"))
        pg.click("#porque > .rot")
        self.assertFalse(pg.locator("#porque .sb-txt").is_visible())
        pg.click("#porque > .rot")
        self.assertTrue(pg.locator("#porque .sb-txt").is_visible())
        self.config(pg)
        self.assertEqual(pg.locator("#lojas .store").count(), len(S.R.STORES))
        self.assertEqual(pg.locator("#lojas .store > .line-sw .sw").count(), len(S.R.STORES))

    def test_o_relatorio_no_notebook_estreito(self):
        """Com 1000 px e a barra do lado, a caixa dos tipos sumia embaixo do Mostrar itens. O período, o tipo e o Mostrar itens no Filtros e, embaixo
        do cartão, o Baixar PDF: cada um na sua linha."""
        self.home(MOVIE, SERIES_ITEM)
        for width in (1000, 1280):
            pg = self.open_(width=width)
            pg.click("#sidebar [data-v=relatorio]")
            pg.wait_for_selector('.rep-tools [data-k="g-tipo"]')
            cx = pg.evaluate("() => [...document.querySelectorAll('.rep-tools .sfiltros-chips > *, .rep-tools > .btn')].map(e => e.getBoundingClientRect()).map(r => [r.left, r.right, r.top, r.width])")
            self.assertEqual((len(cx), len({round(c[2]) for c in cx})), (4, 4), width)
            self.assertGreaterEqual(round(min(c[3] for c in cx)), 280, width)
            for i, a in enumerate(cx):
                for b in cx[i + 1:]:
                    self.assertTrue(a[2] != b[2] or a[1] <= b[0] + 0.5, f"{width}: um embaixo do outro")

    # ---------------------------------------------------------------- sem conexão e a seta do começo
    def test_o_que_nao_veio_vem_quando_a_conexao_volta(self):
        """Os Gráficos sem conexão dizem o que houve, com o Tentar de novo; quando a conexão volta, vêm sozinhos."""
        self.home(MOVIE, SERIES_ITEM)
        pg = self.open_(before=lambda p: p.route("**/api/graficos*", lambda r: r.abort()))
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-graficos]")
        pg.wait_for_selector("#app [data-a=gr-de-novo]")
        self.assertIn("Sem conexão com o Home Assistant.", pg.inner_text("#app"))
        with pg.expect_request("**/api/graficos*"):
            pg.click("#app [data-a=gr-de-novo]")
        pg.wait_for_selector("#app [data-a=gr-de-novo]")
        pg.unroute("**/api/graficos*")
        pg.evaluate("() => dispatchEvent(new Event('online'))")
        pg.wait_for_selector("#g-resumo .g-num")
        self.assertEqual(pg.locator("#app [data-a=gr-de-novo]").count(), 0)

    # Por que o pedido não voltou: (como o Home Assistant responde, a frase inteira, a do lado do Tentar de novo)
    OUT_MARK = {"rede": (lambda r: r.abort(), "Sem conexão com o Home Assistant. Tente de novo.", "Sem conexão com o Home Assistant."),
            "app": (lambda r: r.fulfill(status=502, content_type="text/plain", body="502: Bad Gateway"),
                    "O OdisseIA não respondeu. Espere um pouco e tente de novo.", "O OdisseIA não respondeu."),
            "pagina": (lambda r: r.fulfill(status=200, content_type="text/html", body="<!doctype html><title>Home Assistant</title>"),
                       "O OdisseIA não respondeu. Espere um pouco e tente de novo.", "O OdisseIA não respondeu."),
            "sessao": (lambda r: r.fulfill(status=401, content_type="text/plain", body="401: Unauthorized"),
                       "A sessão do Home Assistant expirou. Recarregue a página.", "A sessão do Home Assistant expirou. Recarregue a página.")}

    def test_cada_cartao_diz_por_que_nao_veio(self):
        """A Memória da IA, o Uso da IA, os Preços e o Quem recebe, sem a resposta: a frase certa, com o Tentar de novo (antes,
        vazios, ou «sua conta não está ligada a uma pessoa»); a conexão volta, e cada um se completa sozinho."""
        self.home(GAME)
        S.change_settings({"ia": True, "novidades": True, "nov_cada": 1, "nov_aviso": True, "precos": True, "pre_cada": 1, "pre_aviso": True})
        route_list = ("memoria-ia", "uso", "precos", "novidades/pessoas", "ia")
        for mode, (answers, _, sentence) in self.OUT_MARK.items():
            with self.subTest(modo=mode):
                pg = self.open_(width=390 if mode != "app" else 1280, before=lambda p: [p.route(f"**/api/{r}", answers) for r in route_list])
                if mode == "app":  # no computador, pela barra lateral
                    pg.click("#sidebar [data-v=mais]")
                    pg.click("[data-a=ir-config]")
                    pg.wait_for_selector("#app .tab-row")
                else:
                    self.config(pg)
                pg.click("[data-a=aba][data-v=integracoes]")
                for card in ("#memoria-ia", "#uso-ia", "#precos"):
                    pg.wait_for_selector(card + " [data-a=falta-de-novo]")
                    self.assertIn(sentence, pg.inner_text(card), card)
                self.assertNotIn("Sem dados de uso", pg.inner_text("#uso-ia"))
                self.assertNotIn("Carregando…", pg.inner_text("#app"))
                self.assertNotIn("Sua conta não está ligada", pg.inner_text("#app"))
                self.assertGreaterEqual(pg.locator("[data-a=falta-de-novo][data-v=pessoas]").count(), 1, "o Quem recebe")
                self.assertIn(sentence, pg.inner_text("#ia"))
                self.assertIn(sentence, pg.inner_text("#falar"))
                self.assertEqual(pg.locator("#falar .instructions-box").count(), 0, "não se sabe se falta a fala para texto: nada de passos para instalar")
                self.assertGreaterEqual(pg.evaluate("""() => { const c = document.querySelector('#memoria-ia'), r = e => e.getBoundingClientRect();
                  return r(c.querySelector('[data-a=falta-de-novo]').closest('.actions').previousElementSibling).top - r(c.querySelector('[data-a=mem-add]')).bottom; }"""), 16, "a frase não encosta no botão")
                self.assertLessEqual(pg.evaluate("() => document.documentElement.scrollWidth - innerWidth"), 0)
                # não pede de novo a cada desenho
                requests = []
                pg.on("request", lambda r: requests.append(r.url))
                for _ in range(3):
                    pg.click("#precos > .rot[data-fold]")
                pg.wait_for_timeout(200)
                self.assertEqual([u for u in requests if u.rsplit("/api/", 1)[-1] in route_list], [])
                for r in route_list:
                    pg.unroute(f"**/api/{r}")
                pg.evaluate("() => dispatchEvent(new Event('online'))")
                pg.wait_for_function("f => !document.querySelector('#app [data-a=falta-de-novo]') && !document.querySelector('#app').innerText.includes(f)", arg=sentence)

    def test_a_conversa_de_antes_que_nao_veio(self):
        """A Conversa sem as mensagens de antes diz por quê, com o Tentar de novo (parecia uma conversa nova); a que também não
        foi volta para a caixa, e a frase continua ali."""
        self.home(MOVIE)
        S.change_settings({"ia": True})
        _, _, sentence = self.OUT_MARK["app"]
        pg = self.open_(before=lambda p: p.route("**/api/conversa", self.OUT_MARK["app"][0]))
        pg.click("#app .chat-top")
        pg.wait_for_selector(".page-sheet [data-a=falta-de-novo]")
        self.assertIn(sentence, pg.inner_text(".page-sheet"))
        self.assertNotIn("Pergunte sobre a lista da casa", pg.inner_text(".page-sheet"))
        pg.fill("#conv-text", "o que vimos este mês?")
        pg.click(".page-sheet [data-a=conv-enviar]")
        self.saw(pg, self.OUT_MARK["app"][1])
        self.assertEqual(pg.input_value("#conv-text"), "o que vimos este mês?")
        self.assertIn(sentence, pg.inner_text(".page-sheet"))
        pg.unroute("**/api/conversa")
        pg.click(".page-sheet [data-a=falta-de-novo]")
        pg.wait_for_selector(".page-sheet .conv-empty")

    def test_a_resposta_da_conversa_que_se_perde_no_caminho(self):
        """O celular bloqueou com a IA pensando: a mensagem voltava para a caixa como se não tivesse ido, e mandar de novo a punha em dobro. A tela
        manda de novo sozinha, com o mesmo número, e o servidor responde uma vez só; o Sim também."""
        self.home()
        S.change_settings({"ia": True})
        self.addCleanup(S.new_conversation)
        were, loses = [], [1]

        def full_path(r):
            if r.request.method != "POST":
                return r.continue_()
            were.append(r.request.post_data_json["pedido"])
            if loses[0] > 0:  # o servidor fez, e a resposta não chegou
                loses[0] -= 1
                r.fetch()
                return r.abort()
            r.continue_()
            return None
        pg = self.open_(before=lambda p: (p.route("**/api/conversa", full_path), p.route("**/api/conversa/sim", full_path)))
        pg.click("#app .chat-top")
        pg.fill("#conv-text", "quero ver Farol Distante")
        pg.click(".page-sheet [data-a=conv-enviar]")
        pg.wait_for_selector(".page-sheet [data-a=conv-sim][data-v='1']")
        self.assertEqual((len(were), len(set(were))), (2, 1), "o mesmo número nas duas")
        self.assertEqual((pg.input_value("#conv-text"), len(S.read_conversation()["mensagens"])), ("", 2))
        were.clear()
        loses[0] = 1
        pg.click(".page-sheet [data-a=conv-sim][data-v='1']")
        pg.wait_for_selector(".page-sheet >> text=Adicionado: Farol Distante")
        self.assertEqual((len(were), len(set(were)), [t["nome"] for t in S.read()["titulos"]]), (2, 1, ["Farol Distante"]))
        self.assertNotIn("Nada esperando", pg.inner_text("body"))

    def test_abrir_com_o_app_reiniciando(self):
        """O Home Assistant responde uma página no lugar do OdisseIA: a frase, e o app abre sozinho quando ele volta."""
        self.home(MOVIE)
        for mode, (answers, sentence, is_short) in self.OUT_MARK.items():
            with self.subTest(modo=mode):
                pg = self.nav.new_page(viewport={"width": 390, "height": 800})
                self.addCleanup(pg.close)
                pg.on("pageerror", lambda e: self.errors.append(str(e)))
                pg.route("**/api/estado", answers)
                pg.goto(self.base + "/")
                pg.wait_for_selector(".boot [data-a=abrir-de-novo]")
                self.assertEqual(pg.inner_text(".boot p"), is_short)
                pg.unroute("**/api/estado")
                pg.wait_for_selector("#app .card", timeout=9000)
        self.assertEqual(self.errors, [])

    def test_as_janelas_voltam_com_a_conexao(self):
        """Os Backups e a coleção que não vieram sem conexão vêm sozinhos na volta, com a janela aberta."""
        self.home(MOVIE)
        pg = self.open_(before=lambda p: p.route("**/api/dados", self.OUT_MARK["app"][0]))
        self.config(pg, "dados")
        pg.click("[data-a=ver-zips][data-v=backups]")
        pg.wait_for_selector(".page-sheet [data-a=dados-de-novo]")
        self.assertIn("O OdisseIA não respondeu.", pg.inner_text(".page-sheet"))
        pg.unroute("**/api/dados")
        pg.evaluate("() => dispatchEvent(new Event('online'))")
        pg.wait_for_selector(".page-sheet:has-text('Nenhum backup. Toque em Criar backup.')")

    def test_o_tentar_de_novo_das_pesquisas(self):
        """As Pesquisas da IA sem conexão: a frase, o Tentar de novo, e a tela que vem depois dele (a Biblioteca de jogos, no
        test_screen_stores.py)."""
        self.home(GAME)
        S.change_settings({"novidades": True})
        pg = self.open_(before=lambda p: p.route("**/api/novidades", lambda r: r.abort()))
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-pesquisas]")
        pg.wait_for_selector("#app [data-a=nov-de-novo]")
        self.assertIn("Sem conexão com o Home Assistant.", pg.inner_text("#app"))
        pg.unroute("**/api/novidades")
        pg.click("#app [data-a=nov-de-novo]")
        pg.wait_for_selector("#nov-conferir")
        self.assertEqual(pg.locator("#app [data-a=nov-de-novo]").count(), 0)

    def test_limpar_os_filtros_que_nao_acham_nada(self):
        """Nada com os filtros escolhidos: a frase e o Limpar os filtros, no Buscar e no Concluídos."""
        self.home(MOVIE, dict(SERIES_ITEM, situacao="visto", visto_em=day(-2) + "T20:00:00"), categorias={"serie": [{"id": "c0000e2", "nome": "Favoritas", "cor": "azul"}]})
        pg = self.open_(width=1280)
        pg.click("#sidebar [data-v=buscar]")
        pg.click("[data-k=tipo][data-v=jogo]")
        pg.click("[data-a=b-limpar-filtros]")
        pg.wait_for_selector("#resultado .poster:has-text('Rio Lua')")
        pg.click("#sidebar [data-v=vistos]")
        pg.click("[data-a=hist][data-v=serie]")
        pg.wait_for_selector("#vistos .poster:has-text('Casa no Morro')")
        pg.click("#app .sfiltros-chips button:has-text('Favoritas')")
        pg.click("[data-a=v-limpar-filtros]")
        pg.wait_for_selector("#vistos .poster:has-text('Casa no Morro')")

    def test_a_seta_do_comeco_acima_do_selecionar(self):
        """A seta de ir para o começo fica acima da barra do Selecionar, sem cobrir os botões, e some com uma janela aberta."""
        self.home(*[dict(MOVIE, id=f"t0000f{i:03d}", nome=f"Filme {i}") for i in range(30)])
        pg = self.open_()
        pg.click("#nav [data-v=buscar]")
        pg.click("[data-a=sel-comecar]")
        pg.click("#resultado .line-heading >> nth=0")
        pg.wait_for_selector(".selbar")
        pg.mouse.wheel(0, 1500)
        pg.wait_for_function("() => { const b = document.querySelector('.mwg-top'); return b && getComputedStyle(b).visibility === 'visible' && getComputedStyle(b).opacity === '1'; }")
        pg.wait_for_timeout(350)
        arrow, bar = pg.locator(".mwg-top").bounding_box(), pg.locator(".selbar").bounding_box()
        self.assertLessEqual(arrow["y"] + arrow["height"], bar["y"] + 0.5, "acima da barra")
        pg.click("[data-a=sel-alterar]")
        pg.wait_for_selector(".page-sheet")
        pg.wait_for_function("() => getComputedStyle(document.querySelector('.mwg-top')).visibility === 'hidden'")


if __name__ == "__main__":
    unittest.main()
