"""A tela da 1.167.0, com o servidor de verdade: a Ronda do Filtros em botões, os Gráficos com tudo escondido, o arrastar da Ordem dos cartões, o app
que parou, o modelo novo de IA, o mais novo e o melhor custo-benefício. Pessoas, modelos e números inventados."""
import json
import os
import unittest
import unittest.mock as mock

from tests import test_central as TC
from tests import test_rounds as R
from tests import test_screen_states as TE
from tests import test_screen_read_only_connections as T166
from tests.test_new_models import FLASH_4, SONNET_57, on_the_day
from tests.test_screen_states import S, T
from tests.base import with_official_prices
from ai import provider_apis as P


class Base(TE.Base):
    """O caminho até cada tela, o do tests/test_screen_read_only_connections.py."""
    drag, go_to, with_report = T.Screen.drag, T166.Screen166.go_to, T166.Screen166.with_report
    home, enable = R.Base.home, R.Base.enable


class Finds(Base):
    # ------------------------------------------------------------------------------------------------ Relatório › Filtros › Ronda
    def with_rounds(self, n):
        """O relatório com n rondas para escolher, uma com um nome comprido criada pela casa."""
        self.with_report()
        ops = ([{"id": k, "nome": r["nome"]} for k, r in S.rounds.ROUNDS.items() if not r.get("minha")][:n - 1] + [{"id": "minha-1", "nome": "Garagem, quintal e churrasqueira"}])[:n]
        orig = S.report_rounds_data
        p = mock.patch.object(S, "report_rounds_data", lambda *a, **k: {**orig(*a, **k), "opcoes": ops})
        p.start()
        self.addCleanup(p.stop)
        return ops

    def filters(self, width, height=844):
        self.open_(width=width, height=height)
        self.pg.evaluate("localStorage.setItem('correria.relFiltrosFechado', '0')")
        self.go_to("relatorio")
        self.pg.wait_for_selector("#rel-resumo")

    CHIPS = """() => [...document.querySelectorAll('#rel-ronda .chip')].map(b => { const r = b.getBoundingClientRect(), g = document.createRange(); g.selectNodeContents(b.querySelector('span'));
        const t = g.getBoundingClientRect(); return { nome: b.textContent, x: Math.round(r.left), d: Math.round(r.right), y: Math.round(r.top), h: Math.round(r.height), dentro: t.left >= r.left + 4 && t.right <= r.right - 4 && t.bottom <= r.bottom, ic: !!b.querySelector('svg').getClientRects().length, letra: getComputedStyle(b).fontSize }; })"""

    def test_a_ronda_em_botoes_todas_a_vista(self):
        ops = self.with_rounds(15)
        for wid in (390, 320, 1280):
            with self.subTest(largura=wid):
                self.filters(wid)
                self.assertEqual(self.pg.locator(".report-tools select").count(), 0, "nenhuma caixa fechada")
                cx, per = self.pg.evaluate(self.CHIPS), self.pg.evaluate("() => { const g = document.querySelector('#rel-periodo').getBoundingClientRect(), b = document.querySelector('#rel-periodo .chip').getBoundingClientRect(); return [g.left, g.right, b.width].map(Math.round); }")
                self.assertEqual([c["nome"] for c in cx], ["Todas"] + [o["nome"] for o in ops], "Todas na frente e a ordem de antes")
                self.assertTrue(all(c["dentro"] and c["ic"] and c["letra"] == "14px" for c in cx), "o nome inteiro, com o ícone e a letra de sempre")
                self.assertGreaterEqual(min(c["h"] for c in cx), 50)
                rows = {}
                for c in cx:
                    rows.setdefault(c["y"], []).append(c)
                self.assertEqual({len(v) for v in rows.values()}, {4} if wid == 1280 else {2}, "a grade do Período")
                self.assertEqual({(v[0]["x"], v[-1]["d"]) for v in rows.values()}, {(per[0], per[1])}, "cada linha enche a largura")
                self.assertEqual(cx[0]["d"] - cx[0]["x"], per[2], "o tamanho dos botões do Período")
                self.assertFalse(self.pg.evaluate("document.documentElement.scrollWidth > innerWidth"))

    def test_as_que_sobram_enchem_a_linha(self):
        for n, at_end in ((5, 2), (6, 3), (8, 1)):
            with self.subTest(rondas=n):
                with mock.patch.object(S, "report_rounds_data", S.report_rounds_data):
                    self.with_rounds(n)
                    self.filters(1000, 800)
                    cx = self.pg.evaluate(self.CHIPS)
                    end = [c for c in cx if c["y"] == cx[-1]["y"]]
                    self.assertEqual((len(end), end[0]["x"], end[-1]["d"]), (at_end, cx[0]["x"], cx[3]["d"]))
                self.doCleanups()
                self.setUp()

    def test_escolher_a_ronda(self):
        self.with_rounds(4)
        self.filters(390)
        is_marked = lambda: self.pg.locator("#rel-ronda [aria-checked=true]").inner_text().strip()
        self.assertEqual((is_marked(), self.pg.get_attribute("#rel-ronda", "role")), ("Todas", "radiogroup"))
        self.pg.click('#rel-ronda [data-v="casa"]')
        self.pg.wait_for_function("() => document.querySelector('.report-meta').textContent.startsWith('Ronda da casa · ')")
        self.assertEqual(is_marked(), "Ronda da casa")
        self.assertIn("ronda=casa", self.pg.get_attribute(".report-tools a.btn.pri", "href"), "o PDF também")
        # a mesma de novo não pede nada
        requests = []
        self.pg.on("request", lambda r: requests.append(r.url) if "/api/relatorio?" in r.url else None)
        self.pg.click('#rel-ronda [data-v="casa"]')
        self.pg.wait_for_timeout(200)
        self.assertEqual(requests, [])
        # pelo teclado, as setas andam nas escolhas
        self.pg.focus('#rel-ronda [data-v="casa"]')
        self.pg.keyboard.press("ArrowLeft")
        self.pg.keyboard.press("Enter")
        self.pg.wait_for_function("() => document.querySelector('#rel-ronda [aria-checked=true]').dataset.v === ''")
        # fechado, o Filtros diz a ronda escolhida
        self.pg.click('#rel-ronda [data-v="compras"]')
        self.pg.click("#rel-filtros")
        self.assertEqual(self.text("#rel-filtros .grouping-val"), "· Últimos 30 dias, Ronda de compras")
        self.contrast("#rel-filtros .grouping-val")

    def test_com_uma_ronda_so_nao_ha_o_que_escolher(self):
        self.with_rounds(1)
        self.filters(390)
        self.assertEqual((self.pg.locator("#rel-ronda").count(), self.pg.locator("#rel-periodo").count()), (0, 1))

    # ------------------------------------------------------------------------------------------------ Gráficos com tudo escondido
    def test_graficos_com_tudo_escondido(self):
        self.with_report()
        S.save_config({"graficos_ocultos": ["hoje", "cotas", "uso_ia", "casa:saude_da_casa", "casa:acaba_14_dias"], "quadros_on": False})
        self.open_()
        self.go_to("agora")
        self.pg.wait_for_selector("#ag-nada")
        self.assertEqual(self.text("#ag-nada"), "Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.")
        self.assertEqual((self.pg.locator(".now-empty").count(), self.pg.locator(".order-end").count()), (0, 1))
        self.pg.click(".order-end")
        self.pg.click(".window .charts-line[data-cartao='casa:saude_da_casa'] .sw")
        self.pg.wait_for_selector("#cg-saude_da_casa")
        self.assertEqual(self.pg.locator("#ag-nada").count(), 0)

    # ------------------------------------------------------------------------------------------------ Ordem dos cartões: arrastar
    ROWS = "[...document.querySelectorAll('.window .charts-line')].map(l => l.dataset.cartao)"

    def order(self, width=390, height=844):
        self.with_report()
        self.open_(width=width, height=height)
        self.go_to("relatorio")
        self.pg.wait_for_selector("#cg-saude_da_casa")
        self.pg.click(".order-end")
        self.pg.wait_for_selector(".window .charts-order")
        self.pg.wait_for_timeout(300)  # a janela sobe

    def get_item(self, card):
        a = self.pg.locator(f".window .charts-line[data-cartao='{card}'] .grip").bounding_box()
        x, y = a["x"] + a["width"] / 2, a["y"] + a["height"] / 2
        self.pg.mouse.move(x, y)
        self.pg.mouse.down()
        return x, y

    def test_a_ultima_linha_vai_ao_alto_num_gesto_so(self):
        """Com a lista maior do que a janela: perto da borda ela rola sozinha, sem crescer com a linha levada."""
        self.order(height=420)
        scrolls = lambda: self.pg.evaluate("(() => { const j = document.querySelector('.window'); return [j.scrollTop, j.scrollHeight - j.clientHeight].map(Math.round); })()")
        self.pg.evaluate("(() => { const j = document.querySelector('.window'); j.scrollTop = j.scrollHeight; })()")
        at_end, maximum = scrolls()
        self.assertGreater(maximum, 100, "a lista não cabe na janela")
        self.assertEqual(at_end, maximum)
        x, y = self.get_item("historico")
        self.pg.wait_for_timeout(300)
        self.assertEqual(scrolls(), [maximum, maximum], "pegar a linha que já está na borda não rola nada")
        self.pg.mouse.move(x, y + 60, steps=3)
        self.pg.wait_for_timeout(200)
        self.assertEqual(scrolls()[0], maximum, "a linha que passa do fim não faz a janela crescer")
        top_edge = self.pg.locator(".window").bounding_box()["y"]
        self.pg.mouse.move(x, top_edge + 8, steps=6)
        self.pg.wait_for_function("() => document.querySelector('.window').scrollTop === 0")
        self.pg.mouse.up()
        self.pg.wait_for_function(f"() => {self.ROWS}[0] === 'historico'")
        self.assertEqual(S.load_config()["relatorio_ordem"][0], "historico")

    def test_os_vizinhos_abrem_o_espaco_da_linha_levada(self):
        """A linha de um nome só (menor) por cima das de duas linhas, e o contrário: nada encosta em nada."""
        self.order()
        heights = self.pg.evaluate("Object.fromEntries([...document.querySelectorAll('.window .charts-line')].map(l => [l.dataset.cartao, l.getBoundingClientRect().height]))")
        self.assertNotEqual(heights["resumo"], heights["atrasadas"], "a das duas linhas é mais alta")
        for carry, about in (("resumo", ("atrasadas", "rondas")), ("rondas", ("resumo", "atrasadas"))):
            before = {c: self.pg.evaluate("c => document.querySelector(`.window .charts-line[data-cartao='${c}']`).getBoundingClientRect().top", c) for c in about}
            x, y = self.get_item(carry)
            target = self.pg.locator(f".window .charts-line[data-cartao='{about[1] if carry == 'resumo' else about[0]}']").bounding_box()
            self.pg.mouse.move(x, target["y"] + (target["height"] - 3 if carry == "resumo" else 3), steps=8)
            self.pg.wait_for_timeout(260)  # o .opening
            was_done = {c: self.pg.evaluate("c => document.querySelector(`.window .charts-line[data-cartao='${c}']`).getBoundingClientRect().top", c) - before[c] for c in about}
            for c, d in was_done.items():
                self.assertAlmostEqual(abs(d), heights[carry], delta=1, msg=f"{carry} por cima de {c}")
            self.pg.mouse.move(x, y, steps=4)
            self.pg.mouse.up()
            self.pg.wait_for_timeout(260)  # cada uma volta ao lugar dela
        self.assertEqual(S.load_config()["relatorio_ordem"], [], "de volta ao lugar: nada muda")

    def test_o_cartao_que_nao_aparece_guarda_o_lugar(self):
        """Os gráficos da casa que não vieram desta vez continuam onde estavam quando outro é arrastado."""
        self.with_report()
        S.save_config({"relatorio_ordem": ["resumo", "casa:saude_da_casa", "rondas", "comodos", "casa:acaba_14_dias", "pessoas", "atrasadas", "historico"]})
        with mock.patch.object(S, "home_charts", return_value={"graficos": [], "em": ""}):
            self.open_()
            self.go_to("relatorio")
            self.pg.wait_for_selector("#rel-pessoas")
            self.pg.click(".order-end")
            self.pg.wait_for_selector(".window .charts-order")
            self.assertEqual(self.pg.evaluate(self.ROWS), ["resumo", "rondas", "comodos", "pessoas", "atrasadas", "historico"])
            self.drag(".window .charts-line[data-cartao='pessoas'] .grip", ".window .charts-line[data-cartao='resumo']")
            self.pg.wait_for_function(f"() => {self.ROWS}[0] === 'pessoas'")
            self.assertEqual(S.load_config()["relatorio_ordem"], ["pessoas", "resumo", "casa:saude_da_casa", "rondas", "comodos", "casa:acaba_14_dias", "atrasadas", "historico"])
            # e a primeira para o fim: os dois ausentes ficam no lugar deles, não vão atrás dela
            self.drag(".window .charts-line[data-cartao='comodos'] .grip", ".window .charts-line[data-cartao='historico']", above=False)
            self.pg.wait_for_function(f"() => {self.ROWS}.at(-1) === 'comodos'")
            self.assertEqual(S.load_config()["relatorio_ordem"], ["pessoas", "resumo", "casa:saude_da_casa", "rondas", "casa:acaba_14_dias", "atrasadas", "historico", "comodos"])


class WithAIs(Base):
    """As chaves do Google e da Anthropic de mentira, com a lista de modelos já lida (dezembro de 2026)."""

    def with_ais(self, gemini="gemini-3.8-flash", claude="claude-sonnet-5-6", **more):
        self.f = TC.Fakes()
        self.addCleanup(self.f.close)
        day = on_the_day(2026, 12, 25)
        day.__enter__()
        self.addCleanup(day.__exit__, None, None, None)
        for k, v in (("GEMINI_API", self.f.google.url), ("CLAUDE_API", self.f.claude.url), ("snooze", lambda s: None)):
            p = mock.patch.object(P, k, v)
            p.start()
            self.addCleanup(p.stop)
        S.write_config(dict(S.load_config(), gemini_chave=TC.GEMINI, claude_chave=TC.CLAUDE, gemini_modelo=gemini, claude_modelo=claude, **more))
        S.check_models(on_enable=True)
        self.publish_app()

    def has_left(self, *more):
        for m in more:
            (self.f.claude_models if m.get("type") == "model" else self.f.google_models).insert(0, m)
        S.check_models(on_enable=True)

    def item_list(self, prov):
        """Abre a lista de modelos com um toque no campo (o select-sheet.js recebe o toque por cima do <select>)."""
        field = self.pg.locator(f"#f-ch-{prov}-model")
        field.evaluate("s => s.scrollIntoView({ block: 'center' })")
        b = field.bounding_box()
        self.pg.mouse.click(b["x"] + 60, b["y"] + b["height"] / 2)
        self.pg.wait_for_selector(f'.ss-wrap.in .ss-sheet[aria-label="Modelo do {prov.capitalize()}"]')

    def close_list(self):
        self.pg.keyboard.press("Escape")
        self.pg.wait_for_selector(".ss-wrap", state="detached")

    OPTIONS = """() => [...document.querySelectorAll('.ss-wrap .ss-opt')].map(o => {
        const r = o.getBoundingClientRect(), s = o.querySelector('.ss-seal'), f = o.querySelector('.ss-phrase'), v = o.querySelector('svg').getBoundingClientRect();
        const cabe = x => { const b = x.getBoundingClientRect(); return b.left >= r.left && b.right <= v.left && b.top >= r.top && b.bottom <= r.bottom; };
        return { nome: [...o.querySelector('span').childNodes].find(n => n.nodeType === 3).data.trim(), frase: f ? f.textContent : '', selo: s ? s.textContent : '', cabe: [s, f].filter(Boolean).every(cabe),
                 linhas: s ? Math.round(s.getBoundingClientRect().height / 21) : 0, on: o.getAttribute('aria-selected') === 'true' }; })"""

    def names(self):
        return [o["nome"] for o in self.pg.evaluate(self.OPTIONS)]


class ModelList(WithAIs):
    """O mais novo no alto e a etiqueta Melhor custo-benefício."""
    CLAUDE = ["O mais novo", "Fable 5.2 · o mais capaz", "Opus 5.6", "Sonnet 5.6", "Haiku 5.5 · o mais barato"]
    GEMINI = ["O mais novo", "Helium", "4 Neon", "4 Carbon · o mais capaz", "3.8 Flash", "3.5 Flash-Lite · o mais barato"]

    def test_a_frase_e_a_etiqueta_cabem_em_toda_largura(self):
        self.with_ais()
        for wid, alt in ((320, 700), (390, 844), (1280, 800)):
            with self.subTest(largura=wid):
                self.open_(width=wid, height=alt)
                self.go_to("opcoes", "apps")
                for prov, names, recommended in (("claude", self.CLAUDE, "Sonnet 5.6"), ("gemini", self.GEMINI, "3.8 Flash")):
                    self.item_list(prov)
                    o = self.pg.evaluate(self.OPTIONS)
                    self.assertEqual([x["nome"] for x in o], names)
                    self.assertEqual(o[0]["frase"], "Troca sozinho quando sai um novo do mesmo tipo.")
                    self.assertTrue(all(x["frase"].startswith("Preço por milhão de tokens: US$") for x in o[1:]), "o preço de cada modelo")
                    self.assertEqual([(x["nome"], x["selo"], x["linhas"], x["on"]) for x in o if x["selo"]], [(recommended, "Melhor custo-benefício", 1, True)])
                    self.assertTrue(all(x["cabe"] for x in o), "dentro da linha, sem encostar no ✓")
                    self.contrast(".ss-seal", ".ss-phrase", ".ss-opt span")
                    self.close_list()
                self.assertFalse(self.pg.evaluate("document.documentElement.scrollWidth > innerWidth"))
        # fora da linha escolhida, a etiqueta e a frase também se leem
        S.write_config(dict(S.load_config(), claude_novo=True))
        self.reload()
        self.go_to("opcoes", "apps")
        self.item_list("claude")
        self.assertEqual([x["nome"] for x in self.pg.evaluate(self.OPTIONS) if x["on"]], ["O mais novo"])
        self.contrast(".ss-seal", ".ss-phrase")

    def test_a_etiqueta_do_gemini_muda_de_dono_em_2027(self):
        self.with_ais()
        self.open_()
        self.options()
        with on_the_day(2027, 1, 1):
            self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
            self.item_list("gemini")
            self.assertEqual([x["nome"] for x in self.pg.evaluate(self.OPTIONS) if x["selo"]], ["Helium"])

    def test_escolher_o_mais_novo_e_voltar(self):
        self.with_ais(claude="claude-opus-5-5")
        self.open_()
        self.options()
        field, hint = "#f-ch-claude-model", "#ch-claude .form-field:has(select) .tip-text:not(.price)"
        closed = lambda: self.pg.eval_on_selector(field, "s => s.selectedOptions[0].textContent")
        self.assertEqual((closed(), self.pg.locator(hint).count()), ("Opus 5.5", 0))
        self.assertEqual(self.text("#ch-claude .price"), "Preço por milhão de tokens: US$\u00a04,00 para ler e US$\u00a020,00 para responder.")
        self.item_list("claude")
        self.pg.click(".ss-opt >> nth=0")
        self.saw("Modelo: Claude Opus 5.6, o mais novo")
        self.pg.wait_for_selector(".ss-wrap", state="detached")
        self.pg.wait_for_selector(field + ":enabled")
        self.assertEqual((closed(), self.text(hint)), ("Opus 5.6 · o mais novo", "Troca sozinho quando sai um novo do mesmo tipo."))
        self.assertEqual((S.load_config()["claude_modelo"], S.load_config()["claude_novo"]), ("claude-opus-5-6", True))
        self.assertEqual(self.pg.evaluate("s => { const g = document.querySelector(s).getBoundingClientRect(), c = document.querySelector('#f-ch-claude-model').getBoundingClientRect(); return Math.round(g.top - c.bottom); }", hint), 8, "a dica a 8 px do campo")
        self.contrast(hint)
        self.item_list("claude")
        self.pg.click(".ss-opt >> text=Sonnet 5.6")
        self.saw("Modelo: Claude Sonnet 5.6")
        self.pg.wait_for_selector(field + ":enabled")
        self.assertEqual((closed(), self.pg.locator(hint).count(), S.load_config()["claude_novo"]), ("Sonnet 5.6", 0, False))

    def test_o_mais_novo_que_nao_responde(self):
        self.with_ais(claude="claude-opus-5-5")
        self.f.claude.route_list["/v1/messages"] = (404, {"error": {"type": "not_found_error"}})
        self.open_()
        self.options()
        self.item_list("claude")
        self.pg.click(".ss-opt >> nth=0")
        self.saw("O Claude Opus 5.6 não funcionou com esta chave. Continua o Claude Opus 5.5.")
        self.pg.wait_for_selector("#f-ch-claude-model:enabled")
        self.assertEqual((self.pg.input_value("#f-ch-claude-model"), S.load_config()["claude_novo"]), ("claude-opus-5-5", False))

    def test_a_escolha_vale_com_a_tela_recebendo_dados_por_baixo(self):
        """A leitura de cada poucos segundos refazia a tela com a caixa aberta, e a escolha ia para o campo que já tinha saído."""
        self.with_ais()
        self.open_()
        self.options()
        self.assertEqual(self.pg.input_value("#f-lim-gerar"), "200")
        self.item_list("claude")
        S.save_config({"central_limites": {"gerar": 100}})
        self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
        self.pg.wait_for_function("() => CORRERIA_TESTE.S.e.central.limites.gerar === 100")
        self.assertEqual(self.pg.input_value("#f-lim-gerar"), "200", "a tela espera a caixa fechar")
        self.pg.click(".ss-opt >> text=Haiku 5.5")
        self.saw("Modelo: Claude Haiku 5.5")
        self.assertEqual(S.load_config()["claude_modelo"], "claude-haiku-5-5")
        self.pg.wait_for_function("() => document.querySelector('#f-lim-gerar').value === '100'")
        # sem escolher nada, a tela é refeita quando a caixa fecha
        self.item_list("claude")
        S.save_config({"central_limites": {"gerar": 500}})
        self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
        self.pg.wait_for_function("() => CORRERIA_TESTE.S.e.central.limites.gerar === 500")
        self.close_list()
        self.pg.wait_for_function("() => document.querySelector('#f-lim-gerar').value === '500'")


class NewModel(WithAIs):
    """CO-R47: a linha do que saiu, no alto da Conversa e dos Gráficos, até alguém abrir a lista."""
    ROWS = "() => [...document.querySelectorAll('#app .notice-top.is-new')].map(b => b.textContent.replace(/\\u00a0/g, ' '))"

    def test_a_linha_o_toque_e_o_sumico(self):
        self.with_ais()
        self.has_left(FLASH_4, SONNET_57)
        gem, cla = "Saiu o Gemini 4 Flash.", "Saiu o Claude Sonnet 5.7."
        for wid in (390, 1280):
            with self.subTest(largura=wid):
                self.open_(width=wid, height=844)
                self.assertEqual(self.pg.evaluate(self.ROWS), [gem, cla], "na Conversa, a tela em que o app abre")
                self.contrast(".notice-top.is-new span")
                self.go_to("agora")
                self.pg.wait_for_selector(".notice-top.is-new")
                self.assertEqual(self.pg.evaluate(self.ROWS), [gem, cla])
                self.assertEqual(self.pg.evaluate("() => document.querySelectorAll('.now-grid .notice-top').length"), 0, "fora dos cartões: dentro deles nada se clica")
                self.assertFalse(self.pg.evaluate("() => [...document.querySelectorAll('.seal, .mk-n, .side-n, .lado-n')].some(x => x.getClientRects().length && /\\d/.test(x.textContent))"), "não entra em número nenhum")
        self.pg.click(".notice-top.is-new >> nth=0")
        self.pg.wait_for_selector('.ss-wrap.in .ss-sheet[aria-label="Modelo do Gemini"]')
        self.assertIn("4 Flash", self.names(), "o que saiu está na lista")
        self.assertEqual(self.pg.locator('.tab-row [data-v="apps"].on').count(), 1)
        self.when(lambda: "linhas" not in S.app_state()["central"]["gemini"])
        self.close_list()
        self.assertEqual(self.pg.evaluate("document.activeElement.id"), "f-ch-gemini-model")
        self.go_to("agora")
        self.pg.wait_for_function("() => document.querySelectorAll('#app .notice-top.is-new').length === 1")
        self.assertEqual(self.pg.evaluate(self.ROWS), [cla], "a do Claude fica até abrir a lista dele")

    def test_a_linha_fica_onde_a_conversa_abre(self):
        """Sem mensagens, a Conversa abre no começo, com a linha e a saudação à vista. Com mensagens, que abrem no fim, a linha
        fica embaixo da última."""
        cash_price = """s => { const b = document.querySelector(s).getBoundingClientRect(), cab = document.querySelector('#app > .header').getBoundingClientRect(),
            pe = document.querySelector('.ch-footer').getBoundingClientRect(); return b.height > 0 && b.top >= cab.bottom - 1 && b.bottom <= pe.top; }"""
        end = "() => Math.round(document.body.scrollHeight - innerHeight - scrollY)"
        self.with_ais()
        self.has_left(FLASH_4)
        for wid, alt in ((320, 640), (390, 844), (1280, 800)):
            with self.subTest(largura=wid):
                S._write_screen("_", [])
                self.open_(width=wid, height=alt, waits=".ch-empty")
                self.assertTrue(self.pg.evaluate(cash_price, ".notice-top.is-new"), "sem mensagens: a linha")
                self.assertTrue(self.pg.evaluate(cash_price, ".ch-empty > p"), "e a saudação")
                if wid == 320:
                    self.assertGreater(self.pg.evaluate(end), 40, "as perguntas prontas não cabem na tela")
                    self.pg.evaluate("() => { scrollTo(0, 60); CORRERIA_TESTE.render(); }")
                    self.assertEqual(self.pg.evaluate("() => scrollY"), 60, "a leitura de tempos em tempos não tira a pessoa do lugar")
                self.assertEqual(self.pg.get_attribute(".mwg-top", "aria-label"), "Ir para o começo", "sem mensagens, a seta do fim cobria uma pergunta pronta")
                S._write_screen("_", [{"papel": p, "texto": f"{t} {i}", "em": S.now_iso()} for i in range(12) for p, t in (("eu", "Quanto gastei?"), ("ia", "Você gastou R$ 10,00."))])
                self.reload()
                self.pg.wait_for_selector("#ch-lista > .notice-top.is-new:last-child")
                self.assertLess(self.pg.evaluate(end), 2, "com mensagens, a tela abre no fim")
                self.assertTrue(self.pg.evaluate(cash_price, ".notice-top.is-new"), "e a linha fica embaixo da última")
                self.pg.wait_for_selector('.mwg-top[aria-label="Ir para o fim"]', state="attached")
                self.pg.click('[data-a="ch-nova"]:visible')
                self.pg.wait_for_selector(".ch-empty")
                self.assertEqual(self.pg.evaluate("() => scrollY"), 0, "a conversa nova começa no alto")

    def test_a_leitura_que_saiu_antes_nao_volta_atras(self):
        """A leitura de cada poucos segundos que saiu antes de uma mudança e chegou depois: a linha voltava, e a chave também."""
        self.with_ais()
        self.has_left(FLASH_4)
        self.open_()
        holds = []

        def route(route):
            if holds:
                return route.continue_()
            holds.append((route, route.fetch()))
            return None

        def with_reading_on_the_way(do_change):
            """A leitura sai, a pessoa muda algo, e só então a resposta de antes chega."""
            holds.clear()
            self.pg.route("**/api/estado", route)
            self.pg.evaluate("() => { CORRERIA_TESTE.carregar(); }")
            self.when(lambda: holds)
            do_change()
            with self.pg.expect_response("**/api/estado"):
                holds[0][0].fulfill(response=holds[0][1])
            with self.pg.expect_response("**/api/estado"):  # e a tela lê de novo
                pass
            self.pg.unroute("**/api/estado")

        def view():
            self.pg.click(".notice-top.is-new")
            self.pg.wait_for_function("() => !CORRERIA_TESTE.S.e.central.gemini.linhas")
        with_reading_on_the_way(view)
        self.assertIsNone(self.pg.evaluate("() => CORRERIA_TESTE.S.e.central.gemini.linhas || null"))
        self.close_list()
        self.pg.click('.tab-row [data-v="opcoes"]')

        def disable():
            self.pg.click('#avisos [data-a="aviso-parado"]')
            self.pg.wait_for_selector('#avisos [data-a="aviso-parado"][aria-checked="false"]')
        with mock.patch.object(S, "watch_apps", lambda: None):
            with_reading_on_the_way(disable)
        self.assertEqual(self.pg.get_attribute('#avisos [data-a="aviso-parado"]', "aria-checked"), "false")

    def test_com_o_cartao_fechado_a_lista_abre(self):
        self.with_ais()
        self.has_left(SONNET_57)
        self.open_()
        self.options()
        self.pg.click("#ch-claude > .rot")
        self.pg.wait_for_selector('#ch-claude > .rot[aria-expanded="false"]')
        self.reload()
        self.pg.wait_for_selector(".notice-top.is-new")
        self.pg.click(".notice-top.is-new")
        self.pg.wait_for_selector('.ss-wrap.in .ss-sheet[aria-label="Modelo do Claude"]')
        self.pg.click(".ss-opt >> text=Sonnet 5.7")
        self.saw("Modelo: Claude Sonnet 5.7")

    def test_o_que_entrou_sozinho_com_o_preco(self):
        self.with_ais(claude_novo=True)
        with with_official_prices({"claude-sonnet-5-7": (3.0, 15.0)}):
            self.has_left(SONNET_57)
            self.open_(width=320, height=700)
            self.assertEqual(self.pg.evaluate(self.ROWS), ["O Claude Sonnet 5.7 entrou no lugar do Sonnet 5.6. O preço por milhão de tokens mudou: para ler, de US$ 2 para US$ 3 e para responder, de US$ 10 para US$ 15."])
            self.assertEqual(self.loose_values(), [])
            self.assertFalse(self.pg.evaluate("document.documentElement.scrollWidth > innerWidth"))

    def test_nada_na_tela_cheia_nem_sem_novidade(self):
        """O painel da parede não leva às Configurações: a linha fica para quem abre o app."""
        self.with_ais()
        os.makedirs(os.path.join(S.SHARE_DIR, "cronologia"), exist_ok=True)
        with open(os.path.join(S.SHARE_DIR, "cronologia", "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"app": "CronologIA", "nome": "CronologIA", "versao": "1.95.0", "tela": "/api/hassio_ingress/AbC123_-xyz"}, f)
        self.open_(width=1440, height=900, before=lambda pg: pg.route("**/api/hassio_ingress/**", lambda r: r.fulfill(body="<p>painel</p>", content_type="text/html")))
        self.assertEqual(self.pg.locator(".notice-top.is-new").count(), 0)
        self.has_left(FLASH_4)
        self.reload()
        self.pg.wait_for_selector(".notice-top.is-new")
        self.pg.click('[data-a="cheia"]')
        self.pg.wait_for_selector("body.collapsed .rail")
        self.pg.click('[data-a="conversa-abrir"]')
        self.pg.wait_for_selector("body.full-screen:not(.collapsed) #ch-txt")
        self.assertEqual(self.pg.locator(".notice-top.is-new").count(), 0)

    def test_o_toque_no_aviso_do_celular_abre_a_lista(self):
        """O endereço do aviso (/app/<slug>/modelos/claude) chega pelo painel do Home Assistant."""
        self.with_ais()
        self.open_(waits=None, before=lambda pg: pg.route("**/casa-falsa.html", lambda r: r.fulfill(body=TE.HomeAssistantBoard.HOME, content_type="text/html")))
        for full_path, name in (("/modelos/claude", "Claude"), ("/modelos/gemini", "Gemini"), ("/modelos", "Gemini")):
            with self.subTest(caminho=full_path):
                self.pg.goto(self.url + "casa-falsa.html")
                fr = self.pg.frame_locator("#app")
                fr.locator("#ch-txt").wait_for()
                self.pg.evaluate("p => document.querySelector('#app').contentWindow.postMessage({type: 'home-assistant/properties', route: {path: p}}, '*')", full_path)
                fr.locator(f'.ss-wrap.in .ss-sheet[aria-label="Modelo do {name}"]').wait_for()

    def test_sem_as_chaves_o_caminho_nao_quebra(self):
        self.publish_app()
        self.open_()
        self.pg.evaluate("() => { const b = document.createElement('button'); b.dataset.a = 'ir-modelos'; document.body.append(b); b.click(); }")
        self.pg.wait_for_selector('.tab-row [data-v="apps"].on')
        self.assertEqual(self.pg.locator(".ss-wrap").count(), 0)


class Notices(WithAIs):
    """Configurações › Opções › Avisos: o App parado e o Modelo novo de IA."""
    FOLKS = {"pessoas": [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True}, {"id": "person.beto", "nome": "Beto", "celular": True, "eu": False}]}

    def folks(self):
        self.testes = []
        for name, v in (("people_of_notice", lambda u: self.FOLKS), ("testar_aviso_modelo", lambda u: self.testes.append(u) or {"ok": True, "celulares": 1}), ("watch_apps", lambda: None)):
            p = mock.patch.object(S, name, v)
            p.start()
            self.addCleanup(p.stop)

    def test_as_duas_chaves(self):
        self.folks()
        self.with_ais()
        self.open_()
        self.options("opcoes")
        self.pg.wait_for_function("() => CORRERIA_TESTE.S.avisoPessoas")
        self.assertEqual(self.pg.locator("#avisos .sw").evaluate_all("s => s.map(x => [x.getAttribute('aria-label'), x.getAttribute('aria-checked')])"),
                         [["Aviso de módulo parado", "true"], ["Aviso de correção urgente", "false"], ["Saiu e esqueceu ligado", "false"], ["Chegou em casa", "false"], ["Aviso de modelo novo de IA", "false"]], "o que avisa defeito começa ligado; os do celular, desligados")
        self.sees("#avisos", "Depois de 30 minutos sem resposta de um módulo, avisa no sino do Home Assistant.", "Quando sai um modelo do Claude ou do Gemini, ou 30 dias antes de o escolhido sair do ar, avisa no celular quem você escolher.")
        self.assertEqual(self.pg.locator("#template-notice").count(), 0)
        self.pg.click('#avisos [data-a="aviso-parado"]')
        self.saw("Aviso de módulo parado desligado")
        self.assertFalse(S.load_config()["avisa_parado"])
        self.pg.click('#avisos [data-a="aviso-parado"][aria-checked="false"]')
        self.saw("Aviso de módulo parado ligado")
        # o do celular: ligar começa com quem está na tela; o Quem recebe e o Testar são os de sempre
        self.pg.click('#avisos [data-a="aviso-modelo"]')
        self.saw("Aviso de modelo novo ligado")
        self.pg.wait_for_selector("#template-notice .who-p.on")
        self.assertEqual((S.load_config()["modelo_aviso"], S.load_config()["modelo_para"]), (True, ["person.ana"]))
        self.assertEqual(self.pg.locator("#template-notice .who-p b").all_inner_texts(), ["Ana", "Beto"])
        self.pg.click('#template-notice .who-p >> text=Beto')
        self.pg.wait_for_function("() => document.querySelectorAll('#template-notice .who-p.on').length === 2")
        self.pg.click('#template-notice .who-p >> text=Ana')
        self.pg.wait_for_function("() => document.querySelectorAll('#template-notice .who-p.on').length === 1")
        self.assertEqual(S.load_config()["modelo_para"], ["person.beto"])
        self.pg.click('#template-notice [data-a="modelo-testar"]')
        self.saw("Aviso enviado para o seu celular.")
        self.assertEqual(len(self.testes), 1)
        self.contrast("#avisos .line-sw span", "#avisos .line-sw b")
        self.pg.click('#avisos [data-a="aviso-modelo"]')
        self.saw("Aviso de modelo novo desligado")
        self.pg.click('#avisos [data-a="aviso-modelo"][aria-checked="false"]')
        self.pg.wait_for_selector("#template-notice .who-p.on")
        self.assertEqual(S.load_config()["modelo_para"], ["person.beto"], "ligado de novo, com quem já estava escolhido")

    def test_cada_chave_so_com_o_que_ela_olha(self):
        self.folks()
        self.open_()
        self.options("opcoes")
        self.assertEqual(self.pg.locator("#avisos .line-sw b").all_inner_texts(), ["Correção urgente", "Saiu e esqueceu ligado", "Chegou em casa"], "sem app ligado e sem chave de IA, só as do Home Assistant (1.173.0 e 1.174.0)")
        self.publish_app()
        self.reload()
        self.options("opcoes")
        self.assertEqual(self.pg.locator("#avisos .line-sw b").all_inner_texts(), ["Módulo parado", "Correção urgente", "Saiu e esqueceu ligado", "Chegou em casa"])
        T.delete_folder(S.SHARE_DIR)
        self.with_ais()
        S.write_config(dict(S.load_config(), gemini_chave=""))
        T.delete_folder(S.SHARE_DIR)
        self.reload()
        self.options("opcoes")
        self.assertEqual(self.pg.locator("#avisos .line-sw b").all_inner_texts(), ["Correção urgente", "Saiu e esqueceu ligado", "Chegou em casa", "Modelo novo de IA"])
        self.sees("#avisos", "Quando sai um modelo do Claude, ou 30 dias antes de o escolhido sair do ar, avisa no celular quem você escolher.")

    def test_o_erro_do_testar(self):
        self.folks()
        self.with_ais(modelo_aviso=True, modelo_para=["person.ana"])
        self.open_()
        self.fail_now("**/api/modelo/testar", "O Home Assistant não aceitou o aviso.", status=400)
        self.options("opcoes")
        self.pg.click('#template-notice [data-a="modelo-testar"]')
        self.saw("O Home Assistant não aceitou o aviso.")


if __name__ == "__main__":
    unittest.main()
