"""Na tela: as Novidades dos jogos. A IA simulada (novidades inventadas) e jogos inventados do IGDB de mentira."""
import time
import unittest

from tests import support, test_screen as T
from tests.support import S


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class NewsItems(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    default_value = T.TestScreen.default_value

    def setUp(self):
        T.TestScreen.setUp(self)
        S.store_igdb(T.support.IGDB_ID, T.support.IGDB_SECRET)
        S.NEWS_JOB.update(ativo=False, feitos=0, total=0, com=0, erro="", fim="")
        S.NOTICES.sent.clear()
        self.tower = S.add({"tipo": "jogo", "igdb": 703, "situacao": "quero"}, "person.ana")["titulo"]["id"]
        self.played = S.add({"tipo": "jogo", "igdb": 701, "situacao": "visto"}, "person.beto")["titulo"]["id"]

    def open_(self, width=390, theme_name="dark"):
        pg = T.TestScreen.open_(self, width, theme_name)
        self.addCleanup(lambda: self.assertEqual(self.errors, [], "nenhum erro na página"))
        return pg

    def wait(self, cond, what):
        for _ in range(100):
            if cond():
                return
            time.sleep(0.05)
        self.fail(what)

    def options(self, pg):
        pg.click("#nav [data-v=mais]" if pg.viewport_size["width"] < 1000 else "#sidebar [data-v=mais]")
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=opcoes]")

    def phone(self):
        """Um celular de verdade: o toque, sem o mouse (o app não abre o teclado sozinho)."""
        pg = self.nav.new_page(viewport={"width": 390, "height": 800}, has_touch=True, is_mobile=True)
        pg.set_default_timeout(8000)
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(self.errors, [], "nenhum erro na página"))
        pg.goto(self.base + "/")
        pg.wait_for_selector("#app .card")
        self.addCleanup(pg.close)
        return pg

    def marked_list(self, pg, card="#novidades"):
        return pg.eval_on_selector_all(card + " [data-a=cada].on", "l => l.map(b => b.innerText.trim())")

    def play(self, pg, field):
        """O toque no número, que já o marca (o que se escreve entra no lugar dele)."""
        pg.click(field)
        pg.wait_for_function("c => { const i = document.querySelector(c); return i === document.activeElement && i.selectionStart === 0 && i.selectionEnd === i.value.length; }", arg=field)

    def test_o_outro_do_conferir_a_cada(self):
        """Os botões, com o Outro no fim, e o número de dias logo abaixo dele."""
        S.change_settings({"novidades": True})
        bt, field, error = "#novidades [data-a=cada][data-v='{}']".format, "#every-nov_cada", "#every-nov_cada-error"
        for width in (390, 1280):
            with self.subTest(largura=width):
                S.change_settings({"nov_cada": 7})
                pg = self.phone() if width == 390 else self.open_(width)
                self.options(pg)
                pg.wait_for_selector(bt("outro"))
                self.assertEqual(pg.eval_on_selector_all("#novidades [data-a=cada]", "l => l.map(b => b.innerText.trim())"),
                                 ["Só quando eu pedir", "Todo dia", "A cada 3 dias", "Toda semana", "A cada 15 dias", "Todo mês", "Outro"])
                self.assertEqual((self.marked_list(pg), pg.locator(field).count()), (["Toda semana"], 0))
                # o toque no Outro abre o número com o que está guardado, e nada muda
                pg.click(bt("outro"))
                pg.wait_for_selector(field)
                self.assertEqual((self.marked_list(pg), pg.input_value(field)), (["Outro"], "7"))
                self.assertEqual(pg.evaluate("document.activeElement.id"), "every-nov_cada" if width > 1000 else "", "no celular, nada abre o teclado sozinho")
                self.assertTrue(pg.is_hidden(error))
                # o toque no campo já marca o número: escrever troca
                self.play(pg, field)
                pg.keyboard.type("400")
                self.assertEqual((pg.input_value(field), pg.inner_text(error), pg.get_attribute(field, "aria-invalid")), ("400", "De 1 a 365 dias.", "true"))
                pg.wait_for_timeout(1000)
                self.assertEqual(S.read()["ajustes"]["nov_cada"], 7, "fora da faixa: nada gravado")
                # só os números entram; um instante depois da última tecla, grava, com a pessoa ainda no campo
                for _ in range(3):
                    pg.keyboard.press("Backspace")
                pg.keyboard.type("1a0")
                self.assertEqual((pg.input_value(field), pg.is_hidden(error), pg.get_attribute(field, "aria-invalid")), ("10", True, None))
                self.wait(lambda: S.read()["ajustes"]["nov_cada"] == 10, "o número da pessoa guardado")
                pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('Conferir a cada 10 dias.')")
                self.assertEqual((self.marked_list(pg), pg.evaluate("document.activeElement.id")), (["Outro"], "every-nov_cada"))
                self.default_value(pg, f"o Outro {width}")
                # de volta: o que não é uma das prontas abre com o Outro marcado e o número no campo
                pg.close()
                pg = self.open_(width)
                self.options(pg)
                pg.wait_for_selector(field)
                self.assertEqual((self.marked_list(pg), pg.input_value(field)), (["Outro"], "10"))
                # uma das prontas fecha o Outro
                pg.click(bt(3))
                pg.wait_for_selector(bt(3) + ".on")
                self.assertEqual((self.marked_list(pg), pg.locator(field).count(), S.read()["ajustes"]["nov_cada"]), (["A cada 3 dias"], 0, 3))
                # um número que é uma das prontas: ao sair do campo (o Enter), ela fica marcada e o Outro fecha
                pg.click(bt("outro"))
                self.play(pg, field)
                pg.keyboard.type("15")
                pg.keyboard.press("Enter")
                pg.wait_for_selector(bt(15) + ".on")
                self.assertEqual((self.marked_list(pg), pg.locator(field).count(), S.read()["ajustes"]["nov_cada"]), (["A cada 15 dias"], 0, 15))
                # o número pela metade e, logo em seguida, uma pronta: vale a pronta
                pg.click(bt("outro"))
                self.play(pg, field)
                pg.keyboard.type("20")
                pg.click(bt(1))
                pg.wait_for_selector(bt(1) + ".on")
                pg.wait_for_timeout(1100)
                self.assertEqual((self.marked_list(pg), S.read()["ajustes"]["nov_cada"]), (["Todo dia"], 1))
                # apagou o número e saiu: a frase diz o que vale, e o guardado fica
                pg.click(bt("outro"))
                self.play(pg, field)
                pg.keyboard.press("Backspace")
                pg.click("#novidades .card-cab, #novidades h2")
                pg.wait_for_function("() => { const e = document.querySelector('#every-nov_cada-error'); return e && !e.hidden; }")
                self.assertEqual(S.read()["ajustes"]["nov_cada"], 1)
                pg.close()

    def test_o_outro_grava_ao_sair_da_tela(self):
        """Escrever o número e já tocar noutra tela não perde o que foi escrito; sem escrever, o Outro fecha na volta."""
        S.change_settings({"novidades": True, "nov_cada": 0})
        pg = self.open_()
        self.options(pg)
        pg.click("#novidades [data-a=cada][data-v=outro]")
        self.assertEqual(pg.input_value("#every-nov_cada"), "", "só quando pedir: sem número")
        self.assertEqual(pg.locator("#nov-hora").count(), 0)
        pg.click("#every-nov_cada")
        pg.keyboard.type("90")
        pg.click("#nav [data-v=agora]")
        self.wait(lambda: S.read()["ajustes"]["nov_cada"] == 90, "o número da pessoa guardado")
        S.change_settings({"nov_cada": 7})
        pg.reload()
        pg.wait_for_selector("#app .card")
        self.options(pg)
        pg.click("#novidades [data-a=cada][data-v=outro]")
        pg.click("#every-nov_cada")
        pg.click("[data-a=aba][data-v=dados]")
        pg.wait_for_timeout(400)
        pg.click("[data-a=aba][data-v=opcoes]")
        self.assertEqual(self.marked_list(pg), ["Toda semana"])

    def stash(self, **games):
        """As novidades de cada jogo, inventadas: 1 é a que ninguém leu ainda."""
        S.news_write({"acompanhar": {}, "jogos": {i: {"at": S.now_iso(), "novidades": [
            dict({"tipo": "evento", "titulo": f"Evento inventado {k + 1}", "fonte_url": "https://exemplo.com/n", "site": "exemplo.com"}, **({"nova": True} if new_one else {}))
            for k, new_one in enumerate(new_list)]} for i, new_list in games.items()}})

    # o cartão (cada linha com o que está embaixo do nome), o número e o nome lido da barra que aparece
    NOW = """() => { const b = document.querySelector(innerWidth < 1000 ? '#nav [data-v=agora]' : '#sidebar .side-link[data-v=agora]'), s = b.querySelector('.side-badge');
        return { linhas: [...document.querySelectorAll('#para-ler .line-heading')].map(l => [l.querySelector('b').textContent, l.querySelector('small').textContent]),
                 numero: s ? s.textContent : '', dito: b.getAttribute('aria-label') }; }"""

    def now(self, pg, rows, number, spoken):
        awaited = {"linhas": rows, "numero": number, "dito": spoken}
        for _ in range(120):
            did_find = pg.evaluate(self.NOW)
            if did_find == awaited:
                return
            pg.wait_for_timeout(50)
        self.assertEqual(did_find, awaited)

    def test_0_75_novidades_para_ler_e_o_numero_do_agora(self):
        """O cartão Novidades para ler, uma linha por jogo com novidade nova; o número ao lado do Agora é quantas linhas ele tem; a ficha marca como
        lidas e a linha sai na hora."""
        island = S.add({"tipo": "jogo", "igdb": 705, "situacao": "quero"}, "person.beto")["titulo"]["id"]
        river = S.add({"tipo": "jogo", "igdb": 709, "situacao": "quero"}, "")["titulo"]["id"]
        S.change_settings({"novidades": True})
        name = {t["id"]: t["nome"] for t in S.read()["titulos"]}
        for width, theme_name in ((390, "dark"), (1280, "light")):
            with self.subTest(largura=width):
                self.stash(**{self.tower: (1, 1, 0), island: (1,), river: (0,), self.played: (1,)})
                pg = self.open_(width, theme_name)
                # só os acompanhados com novidade nova; o jogado e o já lido, não
                self.now(pg, [[name[island], "1 nova"], [name[self.tower], "2 novas"]], "2", "Agora: 2 itens precisam de atenção")
                self.assertEqual(pg.inner_text("#para-ler h2").strip(), "Novidades para ler 2")
                self.default_value(pg, "Agora com as Novidades para ler")
                # o desenho do ResolvIA, legível nos dois temas
                m = pg.evaluate("""() => { const s = [...document.querySelectorAll('.side-badge')].find(x => x.offsetWidth), c = getComputedStyle(s), r = s.getBoundingClientRect();
                    const lum = t => { const v = t.match(/[\\d.]+/g).slice(0, 3).map(x => x / 255).map(x => (x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4)); return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]; };
                    const a = lum(c.color), b = lum(c.backgroundColor);
                    return [r.width, r.height, c.borderRadius, c.fontWeight, c.fontSize, s.getAttribute('aria-hidden'), (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)]; }""")
                self.assertEqual(m[:6], [22, 20, "11px", "600", "13px", "true"])
                self.assertGreater(m[6], 4.5, "o número se lê")
                # em qualquer tela o número continua; a ficha mostra o que é novo, e a linha e o número já caem
                pg.click("#nav [data-v=buscar]" if width < 1000 else "#sidebar [data-v=buscar]")
                self.now(pg, [], "2", "Agora: 2 itens precisam de atenção")
                pg.click("#nav [data-v=agora]" if width < 1000 else "#sidebar .side-link[data-v=agora]")
                pg.click(f"#para-ler [data-a=abrir][data-id={self.tower}]")
                pg.wait_for_selector(".page-sheet .news-list li")
                self.assertEqual(pg.locator(".page-sheet .news-list .tag.is-new").count(), 2, "o Novo, desta vez")
                self.now(pg, [[name[island], "1 nova"]], "1", "Agora: 1 item precisa de atenção")
                self.wait(lambda: not S.NV.new_list(S.news_read_state()["jogos"][self.tower]), "lidas no servidor")
                pg.keyboard.press("Escape")
                pg.wait_for_selector(".page-sheet", state="detached")
                self.now(pg, [[name[island], "1 nova"]], "1", "Agora: 1 item precisa de atenção")
                # a última: o cartão e o número somem
                pg.click("#para-ler .heading")
                pg.wait_for_selector(".page-sheet .news-list .tag.is-new")
                self.now(pg, [], "", None)
                # antes de o guardar da outra largura escrever por cima: a marcação que estava a caminho apagava as dele
                self.wait(lambda: not S.NV.new_list(S.news_read_state()["jogos"][island]), "a última lida no servidor")
                pg.keyboard.press("Escape")
                self.now(pg, [], "", None)
                self.assertEqual(pg.locator("#para-ler").count(), 0)
                pg.close()

    def test_0_78_so_conta_como_lida_quando_aparece(self):
        """Com a seção Novidades fechada neste aparelho, ou lá embaixo, abrir a ficha não dá as novidades como lidas; aberta e à vista, dá. Pelo
        Agora, a ficha abre direto na seção, e o aparelho continua lembrando dela fechada."""
        S.change_settings({"novidades": True})
        name = next(t["nome"] for t in S.read()["titulos"] if t["id"] == self.tower)
        unread = lambda: S.NV.new_list(S.news_read_state()["jogos"][self.tower])  # noqa: E731
        single = ([[name, "2 novas"]], "1", "Agora: 1 item precisa de atenção")
        pg = self.open_(390)

        def info_card(closed):
            """A ficha pela aba Mídias, não pelo Agora."""
            pg.click("#nav [data-v=buscar]")
            pg.click(f"#resultado [data-a=abrir][data-id={self.tower}]")
            pg.wait_for_selector(".page-sheet .news-field" + (".is-closed" if closed else ":not(.is-closed)"))
            pg.wait_for_selector(".page-sheet .news-list li", state="attached")

        def restarts(closed_list, height=800):
            self.stash(**{self.tower: (1, 1)})
            pg.evaluate("f => localStorage.setItem('odisseia-campos', JSON.stringify(f))", closed_list)
            support.dimension(pg, 390, height)
            pg.goto(self.base + "/")
            pg.wait_for_selector("#nav [data-v=agora]")
            self.now(pg, *single)
        # fechada neste aparelho: a ficha aberta não lê; abrir a seção, sim
        restarts(["Novidades"])
        info_card(True)
        pg.wait_for_timeout(500)
        self.assertEqual((unread(), pg.inner_text("#nav .side-badge")), (2, "1"), "ninguém viu: continua por ler")
        pg.click(".page-sheet .news-field [data-campo]")
        self.wait(lambda: unread() == 0, "aberta e à vista: lidas")
        # lá embaixo, numa tela baixa: só depois de rolar até ela
        restarts([], 420)
        info_card(False)
        pg.evaluate("document.querySelector('.dialog-body').scrollTop = 0")
        self.assertTrue(pg.evaluate("document.querySelector('.page-sheet .news-list li').getBoundingClientRect().top > innerHeight"), "a lista fora da tela")
        pg.wait_for_timeout(500)
        self.assertEqual(unread(), 2)
        pg.evaluate("document.querySelector('.page-sheet .news-list li').scrollIntoView({ block: 'center' })")
        self.wait(lambda: unread() == 0, "rolou até ela: lidas")
        # pelo Agora: direto na seção, aberta, também no aparelho que a tinha fechado (e continua lembrando)
        restarts(["Novidades"], 420)
        pg.click("#para-ler .heading")
        pg.wait_for_selector(".page-sheet .news-field:not(.is-closed) .news-list .tag.is-new")
        self.wait(lambda: unread() == 0, "lidas")
        self.assertTrue(pg.evaluate("(() => { const r = document.querySelector('.page-sheet .news-list li').getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; })()"), "a primeira novidade à vista")
        self.default_value(pg, "a ficha direto nas Novidades")
        self.assertEqual(pg.evaluate("localStorage.getItem('odisseia-campos')"), '["Novidades"]')
        # o toque no título fecha, como em qualquer seção
        pg.click(".page-sheet .news-field [data-campo]")
        pg.wait_for_selector(".page-sheet .news-field.is-closed")
        self.assertEqual(pg.evaluate("localStorage.getItem('odisseia-campos')"), '["Novidades"]')

    def test_0_75_o_numero_em_outro_aparelho_e_sem_gravar(self):
        """O que o Beto lê no celular dele (ou o que a conferência sozinha acha) muda o cartão e o número na tela aberta da Ana, na conferida de 20
        em 20 s; e a leitura que não gravou volta."""
        S.change_settings({"novidades": True})
        self.stash(**{self.tower: (0,)})
        name = next(t["nome"] for t in S.read()["titulos"] if t["id"] == self.tower)
        pg = self.nav.new_page(viewport={"width": 390, "height": 800})
        self.addCleanup(pg.close)
        pg.set_default_timeout(8000)
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        pg.clock.install()
        pg.goto(self.base + "/")
        pg.wait_for_selector("#app .card")
        self.now(pg, [], "", None)
        self.stash(**{self.tower: (1, 1)})
        pg.clock.fast_forward("00:21")
        self.now(pg, [[name, "2 novas"]], "1", "Agora: 1 item precisa de atenção")
        # a ficha lê as novidades de agora antes de marcar: mostra as que chegaram depois de a tela abrir. Sem gravar, volta
        pg.route("**/api/novidades", lambda r: r.abort() if r.request.method == "POST" else r.continue_())
        pg.click("#para-ler .heading")
        pg.wait_for_selector(".page-sheet .news-list .tag.is-new")
        self.now(pg, [], "", None)
        pg.keyboard.press("Escape")
        pg.wait_for_selector(".page-sheet", state="detached")
        pg.clock.fast_forward("00:21")
        self.now(pg, [[name, "2 novas"]], "1", "Agora: 1 item precisa de atenção")
        pg.unroute("**/api/novidades")
        # lida em outro aparelho
        S.news_change({"acao": "visto", "id": self.tower})
        pg.clock.fast_forward("00:21")
        self.now(pg, [], "", None)
        # mais de 99
        d = S.read()
        t = next(t for t in d["titulos"] if t["id"] == self.tower)
        d["titulos"] += [dict(t, id=f"t{k:08d}", igdb=9000 + k, nome=f"Jogo inventado {k}") for k in range(120)]
        S.save_titles(d)
        self.stash(**{f"t{k:08d}": (1,) for k in range(120)})
        pg.clock.fast_forward("00:21")
        pg.wait_for_function("() => (document.querySelector('#nav .side-badge') || {}).textContent === '99+'")
        self.assertEqual(pg.get_attribute("#nav [data-v=agora]", "aria-label"), "Agora: 120 itens precisam de atenção")

    def test_0_75_as_achadas_na_ficha_o_escondido_e_o_desligado(self):
        """O Buscar novidades com a ficha aberta já mostra o que achou: não vira linha do Agora; se a pessoa fechou antes da resposta, vira. O cartão
        escondido na Ordem dos cartões não conta, e com as Novidades desligadas ele nem existe."""
        S.change_settings({"novidades": True})
        name = next(t["nome"] for t in S.read()["titulos"] if t["id"] == self.tower)
        pg = self.open_()
        info_card = f"#quero-jogar [data-a=abrir][data-id={self.tower}]"
        pg.click(info_card)
        pg.click(".page-sheet [data-a=nov-buscar]:not([disabled])")
        pg.wait_for_function("() => document.querySelectorAll('.page-sheet .news-list .tag.is-new').length === 3")
        self.wait(lambda: not S.NV.new_list(S.news_read_state()["jogos"][self.tower]), "a ficha aberta: já lidas")
        pg.keyboard.press("Escape")
        pg.wait_for_selector(".page-sheet", state="detached")
        self.now(pg, [], "", None)
        # fechou antes da resposta
        S.news_change({"acao": "apagar", "id": self.tower})
        stuck_items = []
        pg.route("**/api/novidades", lambda r: stuck_items.append(r) if r.request.method == "POST" else r.continue_())
        pg.click(info_card)
        pg.click(".page-sheet [data-a=nov-buscar]:not([disabled])")
        self.wait(lambda: pg.wait_for_timeout(20) or stuck_items, "o pedido à IA")
        pg.keyboard.press("Escape")
        pg.wait_for_selector(".page-sheet", state="detached")
        stuck_items[0].continue_()
        pg.unroute("**/api/novidades")
        self.now(pg, [[name, "3 novas"]], "1", "Agora: 1 item precisa de atenção")
        # o cartão entra na Ordem dos cartões, depois do que a casa está vendo ou jogando; escondido, o número some
        card_list = "[...document.querySelectorAll('.ord-line .ord-name')].map(b => b.textContent)"
        pg.click("[data-a=gr-ordem-abrir]")
        pg.wait_for_selector(".ord-list")
        order = pg.evaluate(card_list)
        i = order.index("Novidades para ler")
        self.assertEqual(order[i - 1:i + 2], ["Acompanhando", "Novidades para ler", "Novos episódios"])
        pg.click("[data-cartao=novidades] [data-a=gr-mostrar]")
        self.now(pg, [], "", None)
        self.assertEqual(S.read()["ajustes"]["agora_ocultos"], ["novidades"])
        pg.click("[data-cartao=novidades] [data-a=gr-mostrar]")
        self.now(pg, [[name, "3 novas"]], "1", "Agora: 1 item precisa de atenção")
        pg.keyboard.press("Escape")
        # desligadas: nem o cartão, nem o número, nem a linha na Ordem dos cartões
        self.options(pg)
        pg.click("[data-a=aj][data-k=novidades]")
        self.now(pg, [], "", None)
        pg.click("#nav [data-v=agora]")
        pg.click("[data-a=gr-ordem-abrir]")
        pg.wait_for_selector(".ord-list")
        self.assertNotIn("Novidades para ler", pg.evaluate(card_list))

    def test_desligado_nada_aparece(self):
        pg = self.open_()
        pg.click("#nav [data-v=mais]")
        self.assertEqual(pg.locator("[data-a=ir-pesquisas]").count(), 0, "sem a linha das Pesquisas da IA")
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=opcoes]")
        sw = "[data-a=aj][data-k=novidades]"
        self.assertEqual(pg.get_attribute(sw, "aria-checked"), "false", "desligada de início")
        self.assertEqual(pg.locator("#novidades .sub-box").count(), 0)
        self.assertIn("A IA acha as atualizações, temporadas, expansões, eventos e o fim dos servidores", pg.inner_text("#novidades"))
        # a ficha do jogo sem a seção
        pg.click("#nav [data-v=buscar]")
        pg.click(f"[data-a=abrir][data-id={self.tower}]")
        pg.wait_for_selector(".page-sheet .top-heading")
        self.assertEqual(pg.locator(".page-sheet .news-field").count(), 0)
        # sem o Usar IA, o cartão some
        d = S.read()
        d["ajustes"].update(ia=False, novidades=True)
        S.save_titles(d)
        pg = self.open_()
        self.options(pg)
        self.assertEqual(pg.locator("#novidades [data-k=novidades]").count(), 0, "sem a IA, só os Jogos grátis")
        pg.click("#nav [data-v=mais]")
        self.assertEqual(pg.locator("[data-a=ir-pesquisas]").count(), 0)

    def test_novidades_no_celular(self):
        pg = self.open_()
        self.options(pg)
        pg.click("[data-a=aj][data-k=novidades]")
        pg.wait_for_selector("#novidades .sub-box [data-a=cada]")
        self.assertEqual(self.marked_list(pg), ["Toda semana"], "de início")
        self.assertEqual(pg.input_value("#nov-hora"), "10:00")
        pg.click("#novidades [data-a=cada][data-v='3']")
        self.wait(lambda: S.read()["ajustes"]["nov_cada"] == 3, "o Conferir a cada guardado")
        pg.wait_for_selector("#novidades [data-a=cada][data-v='3'].on")
        pg.select_option("#nov-hora", "08:30")
        self.wait(lambda: S.read()["ajustes"]["nov_hora"] == "08:30", "o Horário guardado")
        pg.click("[data-a=aj][data-k=nov_aviso]")
        pg.wait_for_selector("[data-a=nov-pessoa]")
        self.assertEqual(pg.locator("[data-a=nov-pessoa].on").count(), 0, "ninguém escolhido de início")
        self.assertIn("Ninguém escolhido", pg.inner_text("#novidades"))
        self.assertIn("sem celular", pg.inner_text("[data-a=nov-pessoa][data-v='person.beto']"))
        pg.click("[data-a=nov-pessoa][data-v='person.ana']")
        pg.wait_for_selector("[data-a=nov-pessoa][data-v='person.ana'].on")
        self.assertEqual(S.read()["ajustes"]["nov_para"], ["person.ana"])
        pg.click("[data-a=nov-pessoa][data-v='person.ana']")
        pg.wait_for_selector("[data-a=nov-pessoa][data-v='person.ana']:not(.on)")
        pg.evaluate("""() => ['person.ana', 'person.beto'].forEach(v => document.querySelector(`#novidades [data-a=nov-pessoa][data-v="${v}"]`).click())""")
        self.wait(lambda: S.read()["ajustes"]["nov_para"] == ["person.ana", "person.beto"], "dois toques seguidos, as duas pessoas")
        pg.wait_for_function("() => document.querySelector('#novidades').textContent.includes('Sem celular para Beto')")
        pg.click("[data-a=nov-pessoa][data-v='person.beto']")
        pg.wait_for_selector("[data-a=nov-pessoa][data-v='person.beto']:not(.on)")
        pg.click("[data-a=nov-grandes][data-v='0']")
        pg.wait_for_selector("[data-a=nov-grandes][data-v='0'].on")
        self.assertFalse(S.read()["ajustes"]["nov_grandes"])
        # O quadro recuado do PADROES.md, com a borda toda, os cantos e um tom diferente do cartão (não a linha só na esquerda); o de dentro, no tom
        # do cartão; a frase do Avisar de em cima
        box = pg.evaluate("""() => [...document.querySelectorAll('#novidades .sub-box')].map(x => {
            const c = getComputedStyle(x); return [c.borderTopWidth, c.borderLeftWidth, c.borderRadius, c.backgroundColor]; })""")
        background = pg.evaluate("getComputedStyle(document.querySelector('#novidades')).backgroundColor")
        self.assertEqual(len(box), 2, "o das Novidades e, dentro, o do Avisar no celular")
        for top, left, corner, _ in box:
            self.assertEqual((top, left, corner), ("1px", "1px", "14px"))
        self.assertNotEqual(box[0][3], background, "o quadro recuado um tom acima do cartão")
        self.assertEqual(box[1][3], background, "o de dentro, no tom do cartão")
        field = pg.locator("#novidades .form-field", has=pg.locator("[data-a=nov-grandes]"))
        self.assertEqual(field.evaluate("c => [...c.children].map(x => x.className).join(' | ')").split(" | ")[-1], "choices",
                         "nada embaixo dos botões")
        self.assertEqual(field.locator(".note-text").inner_text(), "As grandes são temporada nova, expansão e fim dos servidores.")
        # No celular e no computador
        for w in (390, 1280):
            support.dimension(pg, w, 900)
            wid = pg.evaluate("""() => { const b = document.querySelector('[data-a=nov-testar]'), c = b.closest('.sub-box');
                const s = getComputedStyle(c); return [b.getBoundingClientRect().width, c.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight)]; }""")
            self.assertLess(abs(wid[0] - wid[1]), 2, f"a largura toda a {w} px")
            # Todos da mesma altura; o «Só as grandes» quebrava em duas linhas dentro dos dois quadros recuados e virou «Grandes»
            alt = pg.evaluate("""() => [...document.querySelectorAll('#novidades [data-a=nov-grandes], #novidades [data-a=nov-pessoa]')]
                .map(b => [b.dataset.a, Math.round(b.getBoundingClientRect().height * 10) / 10, b.textContent.trim()])""")
            self.assertEqual(len({x[1] for x in alt}), 1, f"a {w} px, os botões do Avisar de e de Quem recebe da mesma altura: {alt}")
        support.dimension(pg, 390, 900)
        pg.click("[data-a=nov-testar]")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('celular')")
        self.assertEqual(S.NOTICES.sent[-1][0], "mobile_app_celular_da_ana")
        self.default_value(pg, "Opções com as Novidades dos jogos")
        # Mais › Pesquisas da IA
        pg.click("#nav [data-v=mais]")
        row = pg.locator("[data-a=ir-pesquisas]")
        self.assertIn("Novidades dos jogos, pela internet.", row.inner_text())
        row.click()
        pg.wait_for_selector("#nov-jogos .line-heading")
        self.assertEqual(pg.inner_text("#app h1").strip(), "Pesquisas da IA")
        self.assertEqual(pg.get_attribute("#nav [data-v=mais]", "aria-current"), "page")
        self.assertEqual(pg.locator("#nov-jogos .line-heading").count(), 1, "só o jogo em Quero jogar; o jogado, só pedindo")
        self.assertIn("Ainda não conferido", pg.inner_text("#nov-jogos"))
        pg.click("[data-a=nov-conferir]:not([data-todos])")  # O Os que faltam
        pg.wait_for_function("() => document.querySelector('#nov-jogos').textContent.includes('3 novas de 3')", timeout=15000)
        pg.wait_for_selector("#nov-conferir .status:has-text('Última conferência')")
        self.default_value(pg, "Pesquisas da IA")
        # a ficha do jogo: as novidades, com o Novo, a data e a fonte
        pg.click(f"#nov-jogos [data-a=abrir][data-id={self.tower}]")
        pg.wait_for_selector(".page-sheet .news-field .news-list li")
        self.assertEqual(pg.locator(".page-sheet .news-list li").count(), 3)
        self.assertEqual(pg.locator(".page-sheet .news-list .tag.is-new").count(), 3, "novas: ainda não abertas")
        self.assertEqual(pg.get_attribute(".page-sheet .news-list a", "href"), "https://exemplo.com/jogos/evento")
        self.assertIn("Buscar de novo", pg.inner_text(".page-sheet .news-field"))
        self.default_value(pg, "A ficha do jogo com as novidades")
        self.wait(lambda: not any(n.get("nova") for n in S.news_read_state()["jogos"][self.tower]["novidades"]), "abriu: deixam de ser novas")
        # Na ficha, o Apagar no lugar do Deixar de fora; o deixado de fora, de antes, continua na lista dele
        self.assertEqual(pg.locator(".page-sheet [data-a=nov-acomp]").count(), 0)
        self.assertEqual(pg.locator(".page-sheet [data-a=nov-apagar]").count(), 1)
        data = S.news_read_state()
        data["acompanhar"][self.tower] = False
        S.news_write(data)
        pg.click(".page-sheet [data-a=nov-buscar]")
        pg.wait_for_selector(".page-sheet [data-a=nov-buscar]:not([disabled])")
        pg.keyboard.press("Escape")
        pg.wait_for_selector("#nov-jogos details.news-outside")
        self.assertIn("Deixados de fora (1)", pg.inner_text("#nov-jogos"))
        # O resumo dos Últimos pedidos: a seta (que gira ao abrir) e o ícone, fechado de início; aberto continua aberto
        SUMMARY = """s => { const c = getComputedStyle(s), i = s.querySelectorAll('svg');
          return [c.display, c.listStyleType, c.fontWeight, c.gap, c.paddingTop, i.length, s.parentElement.open]; }"""
        # a tela pode se desenhar de novo logo depois do Buscar: espera o resumo novo, já com o estilo, e lê tudo de uma vez (ler depois, numa
        # segunda chamada, pegava às vezes o resumo de antes, já fora da tela, com o estilo vazio)
        got = pg.wait_for_function("() => { const s = document.querySelector('#nov-jogos details.news-outside summary');"
                                   " if (!s || !s.isConnected || getComputedStyle(s).display !== 'inline-flex') return null;"
                                   " return (" + SUMMARY + ")(s); }").json_value()
        self.assertEqual(got, ["inline-flex", "none", "600", "6px", "6px", 2, False])
        pg.click("#nov-jogos details.news-outside summary")
        pg.wait_for_function("() => { const m = getComputedStyle(document.querySelector('#nov-jogos .news-outside summary svg')).transform.match(/matrix\\(([^,]+), ([^,]+)/); return !!m && Math.abs(+m[1]) < 1e-6 && Math.abs(+m[2] - 1) < 1e-6; }")
        pg.click(f"#nov-jogos .news-outside [data-a=abrir][data-id={self.tower}]")
        pg.wait_for_selector(".page-sheet")
        pg.keyboard.press("Escape")
        pg.wait_for_selector(".page-sheet", state="detached")
        self.assertTrue(pg.eval_on_selector("#nov-jogos details.news-outside", "d => d.open"), "a tela se desenha de novo: aberto continua aberto")
        self.assertIn("Nenhum jogo acompanhado", pg.inner_text("#nov-jogos"))

    def test_jogado_acompanhado_e_computador(self):
        d = S.read()
        d["ajustes"].update(novidades=True)
        S.save_titles(d)
        pc = self.open_(1280, "light")
        pc.click("#sidebar [data-v=mais]")
        self.assertIn("pesquisas", pc.evaluate("[...document.querySelectorAll('.line-card .line')].map(b => b.dataset.screen)"), "no Mais, também no computador")
        pc.click("[data-a=ir-pesquisas]")
        pc.wait_for_selector("#nov-jogos .line-heading")
        pc.click("#nov-jogos [data-a=abrir]")
        pc.wait_for_selector(".page-sheet .news-field")
        self.assertIn("Ainda não conferido", pc.inner_text(".page-sheet .news-field"))
        pc.click(".page-sheet [data-a=nov-buscar]")
        pc.wait_for_selector(".page-sheet .news-list li")
        self.default_value(pc, "A ficha do jogo no computador")
        pc.keyboard.press("Escape")
        # o jogado: Sem o Acompanhar na ficha (a fase Acompanhando, no Andamento, é que segue o jogo zerado)
        pc.click("#sidebar [data-v=buscar]")
        pc.click(f"[data-a=abrir][data-id={self.played}]")
        pc.wait_for_selector(".page-sheet .top-heading")
        self.assertEqual(pc.locator(".page-sheet [data-a=nov-acomp]").count(), 0)

    def test_068_procurar_todos_os_que_faltam_e_limpar(self):
        d = S.read()
        d["ajustes"].update(novidades=True)
        S.save_titles(d)
        island = S.add({"tipo": "jogo", "igdb": 705, "situacao": "quero"}, "")["titulo"]["id"]
        now = S.now_iso()
        S.news_write({"acompanhar": {self.played: False}, "jogos": {
            self.tower: {"at": now, "novidades": [dict(tipo="evento", titulo="Evento inventado", fonte_url="https://exemplo.com/e", site="exemplo.com")]},
            island: {"at": now, "novidades": []}}})
        for w in (390, 1280):
            pg = self.open_(w)
            pg.click("#nav [data-v=mais]" if w < 1000 else "#sidebar [data-v=mais]")
            pg.click("[data-a=ir-pesquisas]")
            pg.wait_for_selector("#nov-jogos .line-heading")
            # o Procurar no alto, com o Abrir tudo e o Fechar tudo à direita
            pg.wait_for_selector(".search-line #bq-pesq")
            pg.wait_for_selector(".search-line .fold-all-button:not([hidden])")
            # o Todos e o Os que faltam: de contorno (nenhum verde), do mesmo tamanho, lado a lado
            bts = pg.locator("#nov-conferir [data-a=nov-conferir]")
            self.assertEqual([t.strip() for t in bts.all_inner_texts()], ["Todos", "Os que faltam"])
            self.assertEqual(pg.locator("#nov-conferir .btn.pri").count(), 0, "nada de verde")
            self.assertEqual(pg.locator("#nov-conferir .btn.out[data-a=nov-conferir]").count(), 2)
            b0, b1 = bts.nth(0).bounding_box(), bts.nth(1).bounding_box()
            self.assertLess(abs(b0["width"] - b1["width"]), 2)
            self.assertLess(abs(b0["y"] - b1["y"]), 1)
            self.default_value(pg, f"Pesquisas da IA 0.68.0 a {w} px")
            # procurando: só as linhas que casam; sem o Conferir e o Limpar; nada casa, a frase
            pg.fill("#bq-pesq", "ilha")
            vis = [x.strip() for x in pg.locator("#nov-jogos .line-heading:visible b").all_inner_texts()]
            self.assertEqual(vis, ["Ilha dos Ventos"])
            self.assertTrue(pg.locator("#nov-conferir").is_hidden() and pg.locator("#nov-limpar").is_hidden())
            pg.fill("#bq-pesq", "nada assim")
            self.assertTrue(pg.locator("[data-bq-empty=pesq]").is_visible())
            pg.click("[data-a=bq-limpar][data-v=pesq]")
            pg.wait_for_selector("#nov-conferir:visible")
            self.assertEqual(pg.locator("#nov-jogos .line-heading:visible").count(), 2)
            pg.close()
        # o Os que faltam: os dois de há pouco ficam; o Todos confere os dois de novo
        pg = self.open_()
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-pesquisas]")
        pg.wait_for_selector("#nov-conferir [data-a=nov-conferir]:not([disabled])")
        pg.click("#nov-conferir [data-a=nov-conferir]:not([data-todos])")
        self.wait(lambda: S.NEWS_JOB["fim"] and not S.NEWS_JOB["ativo"], "o Os que faltam acabou")
        self.assertEqual(S.NEWS_JOB["total"], 0)
        S.NEWS_JOB["fim"] = ""
        pg.wait_for_selector("#nov-conferir [data-a=nov-conferir][data-todos]:not([disabled])")
        pg.click("#nov-conferir [data-a=nov-conferir][data-todos]")
        self.wait(lambda: S.NEWS_JOB["fim"] and not S.NEWS_JOB["ativo"], "o Todos acabou")
        self.assertEqual(S.NEWS_JOB["total"], 2)
        # o Limpar: pergunta antes; apagadas, os jogos voltam a Ainda não conferido e o Limpar fica sem o que apagar
        pg.wait_for_selector("#nov-limpar [data-a=conf][data-v=nov-limpar]:not([disabled])")
        pg.click("#nov-limpar [data-a=conf][data-v=nov-limpar]")
        self.assertIn("Apagar as novidades achadas de todos os jogos?", pg.inner_text("#nov-limpar .confirm-box"))
        pg.click("#nov-limpar .confirm-box [data-a=nov-limpar]")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('Novidades apagadas.')")
        self.assertEqual(S.news_read_state()["jogos"], {})
        self.assertFalse(S.news_read_state()["acompanhar"][self.played], "o Deixar de fora fica")
        self.assertEqual(pg.inner_text("#nov-jogos").count("Ainda não conferido"), 2)
        self.assertTrue(pg.locator("#nov-limpar [data-a=conf][data-v=nov-limpar]").is_disabled())
        pg.close()

    def test_estados_da_lista_e_os_erros(self):
        """A ordem das Pesquisas da IA (as novas primeiro, depois as com novidade, as não conferidas e as sem nada novo),
        as novidades sem data, só com o mês ou o ano e sem resumo, a conferência que deu erro e a que não achou nada, a
        leitura que falha (sem pedir de novo a cada desenho), o Quem recebe sem pessoas e sem celular, e o Só quando eu pedir."""
        d = S.read()
        d["ajustes"].update(novidades=True)
        tower = next(t for t in d["titulos"] if t["id"] == self.tower)
        d["titulos"].append(dict(tower, id="t000000a5", nome="Vale Inventado"))
        S.save_titles(d)
        two = S.add({"tipo": "jogo", "igdb": 702, "situacao": "quero"}, "")["titulo"]["id"]
        island = S.add({"tipo": "jogo", "igdb": 705, "situacao": "quero"}, "")["titulo"]["id"]
        S.add({"tipo": "jogo", "igdb": 704, "situacao": "quero"}, "")
        at = "2026-11-23T10:00:00"
        n = lambda kind, title, **x: dict(tipo=kind, titulo=title, fonte_url="https://exemplo.com/jogos/" + kind, site="exemplo.com", **x)  # noqa: E731
        S.news_write({"acompanhar": {self.played: False}, "jogos": {
            two: {"at": at, "novidades": [n("temporada", "Temporada inventada", data="2026-11-20", resumo="Um mapa novo.", nova=True)]},
            self.tower: {"at": at, "novidades": [n("expansao", "Expansão inventada", data="2026-10"), n("misterio", "Coisa inventada", data="2027"),
                                                 n("evento", "Evento sem data")]},
            island: {"at": at, "novidades": [n("atualizacao", "Atualização inventada", data="2026-11-02", resumo="Corrige quedas.")]},
            "t000000a5": {"at": at, "novidades": []}}})
        S.NEWS_JOB.update(erro="A IA não respondeu.")
        pg = self.open_()
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-pesquisas]")
        pg.wait_for_selector("#nov-jogos .line-heading")
        txt = pg.inner_text("#nov-jogos")
        order = [txt.index(x) for x in ("Torre do Relógio 2", "Ilha dos Ventos", "Torre do Relógio 3", "Torre do Relógio Remasterizado", "Vale Inventado")]
        self.assertEqual(order, sorted(order), txt)
        for s in ("1 nova de 1", "1 novidade", "3 novidades", "Ainda não conferido", "Nada novo", "Deixados de fora (1)"):
            self.assertIn(s, txt)
        self.assertEqual(pg.inner_text("#nov-conferir .status.error").strip(), "A IA não respondeu.")
        self.default_value(pg, "Pesquisas da IA com os estados")
        # a ficha: o mês, o ano, sem data e sem resumo; o tipo que a tela não conhece é Novidade
        pg.click(f"#nov-jogos [data-a=abrir][data-id={self.tower}]")
        pg.wait_for_selector(".page-sheet .news-list li")
        lis = pg.locator(".page-sheet .news-list li").all_inner_texts()
        self.assertIn("out. 2026", lis[0])
        self.assertIn("Expansão", lis[0])
        self.assertEqual(pg.locator(".page-sheet .news-list li >> nth=0").locator(".tag.large").count(), 1, "a expansão é grande")
        self.assertIn("Novidade", lis[1])
        self.assertIn("2027", lis[1])
        self.assertEqual(pg.locator(".page-sheet .news-list li >> nth=2").locator(".news-date").count(), 0, "sem data")
        pg.keyboard.press("Escape")
        pg.wait_for_selector(".page-sheet", state="detached")
        # abrir o com novidade nova, com a gravação do visto falhando: nada quebra, e ela continua nova
        failures = []

        def only_watched(route):
            if route.request.method == "POST":
                failures.append(1)
                return route.fulfill(status=500, content_type="application/json", body='{"erro": "Sem gravar agora."}')
            return route.continue_()
        pg.route(lambda u: u.endswith("/api/novidades"), only_watched)
        pg.click(f"#nov-jogos [data-a=abrir][data-id={two}]")
        pg.wait_for_selector(".page-sheet .news-list .tag.is-new")
        for _ in range(60):  # a rota só anda com a página: o visto sai quando a novidade aparece na tela
            if failures:
                break
            pg.wait_for_timeout(50)
        self.assertTrue(failures, "o visto pedido")
        self.assertTrue(S.news_read_state()["jogos"][two]["novidades"][0]["nova"])
        # o Buscar de novo e o Apagar que falham: o erro no aviso de baixo, e a ficha continua
        for bt in (".page-sheet [data-a=nov-buscar]", ".page-sheet [data-a=nov-apagar]"):
            before = len(failures)
            pg.click(bt)
            pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('Sem gravar agora.')")
            self.wait(lambda: len(failures) > before, bt)
            pg.wait_for_selector(".page-sheet [data-a=nov-buscar]:not([disabled])")
        self.assertIsNone(S.news_read_state()["acompanhar"].get(two))
        pg.keyboard.press("Escape")
        pg.wait_for_selector(".page-sheet", state="detached")
        pg.close()
        # a conferência que não achou nada nova; a leitura que falha: o erro, sem pedir de novo a cada desenho
        S.NEWS_JOB.update(erro="")
        data = S.news_read_state()
        data["ultima"] = {"at": at, "jogos": 5, "com": 0, "auto": True}
        S.news_write(data)
        pg = self.open_()
        requests = []

        def read_failure(route):
            requests.append(1)
            return route.fulfill(status=500, content_type="application/json", body='{"erro": "Sem as novidades agora."}')
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-pesquisas]")
        pg.wait_for_selector("#nov-conferir .status")
        self.assertIn("5 jogos, nada novo", pg.inner_text("#nov-conferir .status"))
        pg.route(lambda u: u.endswith("/api/novidades"), read_failure)
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-pesquisas]")
        pg.wait_for_function("() => document.querySelector('#nov-jogos').textContent.includes('Sem as novidades agora.')")
        pg.wait_for_timeout(300)
        self.assertEqual(len(requests), 1, "um pedido só")
        pg.click("#nav [data-v=buscar]")
        pg.click(f"[data-a=abrir][data-id={self.tower}]")
        pg.wait_for_selector(".page-sheet .news-field")
        self.assertIn("Sem as novidades agora.", pg.inner_text(".page-sheet .news-field"))
        self.assertEqual(len(requests), 1)
        pg.close()
        # o Quem recebe: a leitura que falhou diz por quê (antes, «Nenhuma pessoa da casa»), a casa sem pessoas e a pessoa da tela sem o celular
        d = S.read()
        d["ajustes"].update(nov_aviso=True)
        S.save_titles(d)
        pg = self.open_()
        pg.route("**/api/novidades/pessoas", lambda r: r.fulfill(status=500, content_type="application/json", body='{"erro": "Fora do ar."}'))
        self.options(pg)
        pg.wait_for_selector("#novidades:has-text('Fora do ar.') [data-a=falta-de-novo][data-v=pessoas]")
        self.assertNotIn("Sua conta não está ligada", pg.inner_text("#novidades"))
        self.assertTrue(pg.is_disabled("[data-a=nov-testar]"))
        pg.route("**/api/novidades/pessoas", lambda r: r.fulfill(status=200, content_type="application/json", body='{"pessoas": []}'))
        pg.click("#novidades [data-a=falta-de-novo]")
        pg.wait_for_function("() => document.querySelector('#novidades').textContent.includes('Nenhuma pessoa da casa')")
        self.assertIn("Sua conta não está ligada a uma pessoa no Home Assistant", pg.inner_text("#novidades"))
        self.assertTrue(pg.is_disabled("[data-a=nov-testar]"))
        pg.close()
        pg = self.open_()
        people_list = '{"pessoas": [{"id": "person.ana", "nome": "Ana Lima", "celular": false, "eu": true}]}'
        pg.route("**/api/novidades/pessoas", lambda r: r.fulfill(status=200, content_type="application/json", body=people_list))
        self.options(pg)
        pg.wait_for_function("() => document.querySelector('#novidades').textContent.includes('Nenhum celular ligado a você')")
        self.assertTrue(pg.is_disabled("[data-a=nov-testar]"))
        self.assertIn("Ana", pg.inner_text("[data-a=nov-pessoa]"))
        # Só quando eu pedir: sem o Horário e sem o Avisar no celular
        pg.click("#novidades [data-a=cada][data-v='0']")
        pg.wait_for_selector("#nov-hora", state="detached")
        self.assertEqual(pg.locator("[data-a=aj][data-k=nov_aviso]").count(), 0)
        self.wait(lambda: S.read()["ajustes"]["nov_cada"] == 0, "o Só quando eu pedir guardado")
        self.default_value(pg, "Só quando eu pedir")

    def test_no_site_os_avisos_ligam_em_a_sua_conta(self):
        """No site do CorrerIA, quem não recebe os avisos liga em A sua conta: nada manda ao Home Assistant."""
        S.change_settings({"novidades": True, "nov_cada": 7, "nov_aviso": True, "nov_para": ["person.beto"]})
        my_one = "Nenhum aparelho seu recebe avisos. Na lista de módulos, toque em A sua conta e ligue."
        beto = '{"id": "person.beto", "nome": "Beto", "celular": false, "eu": %s}'
        each_one = "Sem celular para Beto: cada um liga os avisos no próprio aparelho, em A sua conta."
        for people_list, sentences in ((beto % "true", [each_one, my_one]), (beto % "false", [each_one, my_one]), ("", ["Nenhuma pessoa cadastrada no site.", my_one])):
            pg = self.open_()
            pg.add_init_script("window.parent = { correriaSite: { base: 'site', apps: [], pessoa: 'Ana', conta: '#' } }")
            pg.route("**/api/novidades/pessoas", lambda r: r.fulfill(status=200, content_type="application/json", body='{"pessoas": [%s]}' % people_list))
            pg.reload()
            pg.wait_for_selector("#app .card")
            self.options(pg)
            pg.wait_for_function("() => document.querySelector('#novidades').textContent.includes('A sua conta e ligue')")
            text = pg.inner_text("#novidades")
            for f in sentences:
                self.assertIn(f, text)
            self.assertNotIn("Home Assistant", text)
            self.assertTrue(pg.is_disabled("[data-a=nov-testar]"))
            pg.close()
