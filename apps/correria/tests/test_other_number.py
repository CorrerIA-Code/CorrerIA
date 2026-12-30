"""Na tela: o Outro em toda escolha de tempo e no Período (a pessoa indica quantos dias ou horas quer, e os filtros por data também têm o Outro), os
botões de escolha na largura toda, o nome em primeiro e sempre aberto, e as chaves de uma janela em Opções, no fim. O servidor é o de verdade, com
as conversas e as rondas inventadas (Ana, Beto)."""
import json
import os
import unittest
import urllib.parse
from datetime import datetime, timedelta
import unittest.mock as mock

from tests import test_screen as T
from tests import test_screen_states as E

S = T.S
# em cada fileira de escolhas à vista, quanto sobra da largura em cada linha (o normal: 0)
LEFTOVERS = """() => [...document.querySelectorAll('.chips-time')].filter(g => g.getClientRects().length).map(g => {
  const largura = g.getBoundingClientRect().width, linhas = {};
  for (const b of g.querySelectorAll(':scope > .chip')) { const r = b.getBoundingClientRect(); (linhas[Math.round(r.top)] ||= []).push(r); }
  return [g.getAttribute('aria-label'), Object.values(linhas).map(l => l.length), Math.max(...Object.values(linhas).map(l =>
    Math.round(largura - (Math.max(...l.map(r => r.right)) - Math.min(...l.map(r => r.left))))))]; })"""


class Another(E.Base):
    def with_cronologia(self):
        os.makedirs(os.path.join(S.SHARE_DIR, "cronologia"), exist_ok=True)
        with open(os.path.join(S.SHARE_DIR, "cronologia", "integracao.json"), "w") as f:
            json.dump({"app": "cronologia", "nome": "CronologIA", "versao": "1.99.0", "tela": "/api/hassio_ingress/AbC123_-xyz"}, f)

    def write_out(self, field, text):
        """Como a pessoa: o toque no campo, o que havia sai e o número entra, tecla por tecla."""
        self.pg.locator(field).evaluate("(e) => e.scrollIntoView({ block: 'center' })")  # de uma vez: a tela pode se redesenhar no meio
        self.pg.click(field)
        self.pg.keyboard.press("Control+a")
        self.pg.keyboard.press("Delete")
        if text:
            self.pg.keyboard.type(text)
        self.assertEqual(self.pg.input_value(field), text)

    def save(self, k, *notices):
        self.pg.evaluate("() => { window.__avisos = []; }")
        self.pg.click(f"#time-{k}-ok")
        for a in notices:
            self.saw(a)

    def is_marked(self, where):
        return self.pg.locator(f'{where} .chip[aria-checked="true"]').all_inner_texts()

    def redraw(self):
        self.pg.evaluate("() => window.CORRERIA_TESTE.render()")

    def width(self, px):
        self.pg.set_viewport_size({"width": px, "height": 900})
        self.pg.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 120))))")

    # ------------------------------------------------------------------------------------------------ as conversas
    def test_guardar_as_conversas(self):
        """Guardar as conversas por: o Outro (o último, com o lápis) abre o número embaixo; nenhuma conversa sai antes do Salvar,
        nem com um número que não vale; o guardado fora das prontas abre com ele marcado, e um das prontas o fecha."""
        stale = (datetime.now() - timedelta(days=20)).isoformat(timespec="seconds")
        S._write_conversations({"tela": {"_": {"atual": "c-velha", "lista": [{"id": "c-velha", "titulo": "Velha", "criada": stale, "atualizada": stale,
                                                                         "mensagens": [{"papel": "eu", "texto": "oi", "em": stale}]}]}}, "conversas": {}})
        self.addCleanup(S.save_config, {"apagar_dias": 30})

        def how_it_is():
            return S.load_config()["apagar_dias"], [x["id"] for x in (S.read_json(S.CONVERSATIONS_FILE)["tela"].get("_") or {}).get("lista", [])]

        card, field = "#conversas-velhas", "#time-apagar_dias"
        self.open_()
        self.tab("opcoes")
        self.assertEqual(self.pg.locator(f"{card} .chip").all_inner_texts(), ["7 dias", "30 dias", "90 dias", "Sempre", "Outro"])
        self.assertEqual((self.is_marked(card), self.pg.locator(field).count()), (["30 dias"], 0), "com uma das prontas, sem o campo")
        icon_list = self.pg.evaluate("c => [...document.querySelectorAll(c + ' .chip svg')].map(x => x.innerHTML)", card)
        self.assertNotIn(icon_list[4], icon_list[:4], "o Outro com o ícone dele (o lápis)")
        self.pg.click(f'{card} [data-v="outro"]')
        self.assertEqual((self.is_marked(card), self.pg.input_value(field), self.pg.evaluate("document.activeElement.id")), (["Outro"], "", field[1:]))
        self.assertEqual(self.pg.evaluate("c => [document.querySelector(c).inputMode, document.querySelector(c).getAttribute('aria-label')]", field), ["numeric", "Dias"])
        self.sees(card, "De 1 a 3650 dias.")
        self.assertEqual(how_it_is(), (30, ["c-velha"]), "abrir o Outro não muda nada")
        for v in ("", "0", "9999"):
            self.write_out(field, v)
            self.save("apagar_dias", "De 1 a 3650 dias.")
            self.assertEqual((self.pg.get_attribute(field, "aria-invalid"), self.pg.input_value(field), how_it_is()), ("true", v, (30, ["c-velha"])), f"{v!r} não vale")
        self.write_out(field, "15")
        self.assertIsNone(self.pg.get_attribute(field, "aria-invalid"), "a borda vermelha sai assim que se escreve")
        self.redraw()
        self.assertEqual((self.pg.input_value(field), self.is_marked(card)), ("15", ["Outro"]), "a tela se desenha sozinha de tempos em tempos: o escrito fica")
        self.pg.focus(field)
        self.pg.keyboard.press("Tab")
        self.pg.wait_for_timeout(250)
        self.assertEqual(how_it_is(), (30, ["c-velha"]), "sair do campo não salva: nenhuma conversa sai antes do Salvar")
        self.write_out(field, "45")
        self.pg.focus(field)
        self.pg.keyboard.press("Enter")  # O mesmo que o Salvar
        self.saw("As conversas sem uso por 45 dias saem sozinhas")
        self.assertEqual((how_it_is(), self.is_marked(card), self.pg.input_value(field)), ((45, ["c-velha"]), ["Outro"], "45"))
        self.reload()
        self.tab("opcoes")
        self.assertEqual((self.is_marked(card), self.pg.input_value(field)), (["Outro"], "45"), "o guardado fora das prontas abre com o Outro")
        self.write_out(field, "15")
        self.save("apagar_dias", "As conversas sem uso por 15 dias saem sozinhas")
        self.assertEqual(how_it_is(), (15, []), "salvo: a de 20 dias saiu")
        self.write_out(field, "90")
        self.save("apagar_dias", "As conversas sem uso por 90 dias saem sozinhas")
        self.pg.wait_for_selector(f'{card} [data-v="90"][aria-checked="true"]')
        self.assertEqual((self.is_marked(card), self.pg.locator(field).count()), (["90 dias"], 0), "um das prontas: o Outro fecha")
        self.pg.click(f'{card} [data-v="outro"]')
        self.assertEqual(self.pg.input_value(field), "", "aberto de novo, sem o número de antes")
        self.write_out(field, "1")
        self.save("apagar_dias", "As conversas sem uso por 1 dia saem sozinhas")
        self.pg.click(f'{card} [data-v="0"]')
        self.saw("As conversas ficam guardadas")
        self.assertEqual((S.load_config()["apagar_dias"], self.is_marked(card), self.pg.locator(field).count()), (0, ["Sempre"], 0))

    def test_sem_conexao_o_escrito_fica_e_sair_desiste(self):
        """Não gravou: o número continua no campo, para tentar de novo; a outra aba e a outra tela fecham o Outro não salvo."""
        self.addCleanup(S.save_config, {"apagar_dias": 30})
        card, field = "#conversas-velhas", "#time-apagar_dias"
        self.open_()
        self.tab("opcoes")
        self.pg.click(f'{card} [data-v="outro"]')
        self.write_out(field, "45")
        self.fail_now("**/api/config", "O servidor caiu.")
        self.save("apagar_dias", "O servidor caiu.")
        self.redraw()
        self.assertEqual((self.pg.input_value(field), self.is_marked(card), S.load_config()["apagar_dias"]), ("45", ["Outro"], 30))
        self.pg.unroute("**/api/config")
        for leave, go_back in (('.tab-row [data-v="aparencia"]', '.tab-row [data-v="opcoes"]'), (None, None)):
            if leave:
                self.pg.click(leave)
                self.pg.wait_for_selector(card, state="detached")
                self.pg.click(go_back)
            else:
                self.pg.go_back()  # as Configurações voltam ao Mais
                self.pg.wait_for_selector(card, state="detached")
                self.pg.click('.more-list [data-a="opcoes"]')
                self.pg.click('.tab-row [data-v="opcoes"]')
            self.pg.wait_for_selector(card)
            self.assertEqual((self.is_marked(card), self.pg.locator(field).count()), (["30 dias"], 0), "o que não foi salvo não fica marcado")
            self.pg.click(f'{card} [data-v="outro"]')
            self.assertEqual(self.pg.input_value(field), "")
            self.write_out(field, "12")
        self.assertEqual(S.load_config()["apagar_dias"], 30)

    # ------------------------------------------------------------------------------------------------ o Recolher
    def test_recolher_a_conversa(self):
        """Recolher a Conversa sozinha: o Outro vai de 1 a 120 minutos, e a Tela cheia recolhe nesse tempo; ao painel da
        CronologIA vai no máximo uma hora (é até onde ela aceita; com mais, as Anotações sairiam nos 3 minutos dela)."""
        self.addCleanup(S.save_config, {"recolher": 3})
        self.publish_app()
        self.with_cronologia()
        self.open_()
        self.tab("opcoes")
        field = "#time-recolher"
        self.assertEqual(self.is_marked("#collapse"), ["3 min"])
        self.pg.click('#collapse [data-v="outro"]')
        self.sees("#collapse", "De 1 a 120 minutos.")
        for v in ("", "0", "121"):
            self.write_out(field, v)
            self.save("recolher", "De 1 a 120 minutos.")
            self.assertEqual((self.pg.get_attribute(field, "aria-invalid"), S.load_config()["recolher"]), ("true", 3), v)
        self.write_out(field, "25")
        self.save("recolher", "Recolhe depois de 25 minutos sem uso")
        self.assertEqual((S.load_config()["recolher"], self.is_marked("#collapse")), (25, ["Outro"]))
        # na Tela cheia, o relógio adiantado: aberta até os 25 minutos
        self.pg.set_viewport_size({"width": 1440, "height": 900})
        self.pg.route("**/api/hassio_ingress/**", lambda r: r.fulfill(body=T.Screen.FAKE_PANEL, content_type="text/html"))
        self.pg.add_init_script("Element.prototype.requestFullscreen = function () { return Promise.resolve(); };")
        self.pg.clock.install()
        self.reload()
        self.pg.click('[data-a="cheia"]')
        self.pg.wait_for_selector("body.full-screen.collapsed #wall-panel", state="attached")
        fr = T.Screen.panel_frame(self)
        fr.wait_for_function("() => window.__c.length && window.__c.at(-1).recolher_ms === 25 * 60000")
        self.pg.evaluate("() => { window.CORRERIA_TESTE.S.e.recolher = 90; window.CORRERIA_TESTE.render(); }")
        self.pg.frame_locator("#wall-panel").locator("#conv").click()
        self.pg.wait_for_selector("body.full-screen:not(.collapsed) #ch-txt")
        fr.wait_for_function("() => window.__c.at(-1).recolher_ms === 3600000")
        self.pg.evaluate("() => { window.CORRERIA_TESTE.S.e.recolher = 25; window.CORRERIA_TESTE.render(); }")
        self.pg.click("#ch-txt")  # usar conta o tempo de novo
        self.pg.clock.fast_forward("24:00")
        self.assertEqual(self.pg.locator("body.collapsed").count(), 0, "24 minutos: continua aberta")
        self.pg.clock.fast_forward("01:10")
        self.pg.wait_for_selector("body.collapsed", state="attached")

    # ------------------------------------------------------------------------------------------------ onde o Outro já existia
    def test_o_escrito_fica_nas_rondas_e_nos_quadros(self):
        """O prazo de uma ronda e o Trocar a cada dos Quadros já tinham o Outro: o que se escreve também fica quando a tela se
        desenha de novo (o campo voltava ao número guardado), e o Salvar grava esse número."""
        self.publish_app()
        self.with_cronologia()
        self.open_(before=lambda pg: self.api("**/api/rondas", get=E.ROUNDS, pg=pg))
        self.pg.click('.header-bts [data-a="mais"]')
        self.pg.click('.more-list [data-a="tela-rondas"]')
        self.pg.wait_for_selector("#ronda-casa")
        self.did_load("api/rondas", "api/rondas/editor")
        self.write_out("#round-other-casa", "20")
        self.redraw()
        self.assertEqual(self.pg.input_value("#round-other-casa"), "20")
        self.pg.click('[data-a="ronda-outro"][data-r="casa"]')
        self.saw("Aviso depois de 20 dias sem ronda")
        self.assertEqual(S.load_config()["ronda_prazos"].get("casa"), 20)
        icon_name = "s => document.querySelector(s + ' svg').innerHTML"
        pencil = self.pg.evaluate(icon_name, '#ronda-casa [data-a="ronda-dias"][data-v="outro"]')
        self.pg.go_back()
        self.pg.wait_for_selector(".more-list")
        self.pg.click('.more-list [data-a="tela-quadros"]')
        self.pg.click('[data-a="qd-tempo-outro"][data-b="esq_baixo"]')
        self.write_out("#board-other-esq_baixo", "45")
        self.redraw()
        self.assertEqual(self.pg.input_value("#board-other-esq_baixo"), "45")
        self.pg.click('[data-a="qd-tempo-salvar"][data-b="esq_baixo"]')
        self.pg.wait_for_function("() => (window.__avisos || []).some(t => t.startsWith('Troca a cada 45'))")
        self.assertEqual(S.load_config()["quadro"]["trocas"]["esq_baixo"], 45)
        self.assertEqual(self.pg.evaluate(icon_name, '[data-a="qd-tempo-outro"]'), pencil, "o Outro com o mesmo ícone nas duas telas (o lápis)")

    # ------------------------------------------------------------------------------------------------ o Período do Relatório
    def report(self):
        """O Relatório aberto num dia fixo, 10/03/2026 (aqui e no servidor), com quatro rondas feitas."""
        day = datetime(2026, 3, 10, 9, 0)

        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 3, 10, 9, 0)

        done_list = [{"ronda": "casa", "onde": o, "em": f"{d}T18:00:00", "pessoa": "Ana", "perguntas": 2}
                  for d, o in (("2025-11-01", "Sala"), ("2025-12-20", "Cozinha"), ("2026-01-20", "Quarto"), ("2026-03-08", "Sala"))]
        for p in (mock.patch.object(S, "rounds_history", return_value=done_list), mock.patch.object(S.report, "datetime", Clock)):
            p.start()
            self.addCleanup(p.stop)
        self.publish_app()  # sem nenhum app ligado, o Mais não tem o Relatório
        self.open_(before=lambda pg: pg.clock.set_fixed_time(day))
        self.requests = []
        self.pg.on("request", lambda r: self.requests.append(dict(urllib.parse.parse_qsl(urllib.parse.urlparse(r.url).query))) if "/api/relatorio?" in r.url else None)
        self.pg.click('.header-bts [data-a="mais"]')
        self.pg.click('.more-list [data-a="tela-relatorio"]')
        self.pg.wait_for_selector(".report-header")
        if self.pg.get_attribute("#rel-filtros", "aria-expanded") == "false":  # No celular, o Filtros do Relatório começa fechado
            self.pg.click("#rel-filtros")

    def header(self, *beginning):
        """A linha do cabeçalho do relatório já com o que se espera (o de antes fica apagado até o novo chegar)."""
        t = " · ".join(beginning)
        self.pg.wait_for_function("t => !document.querySelector('.report-header.reading') && (document.querySelector('.report-meta') || {}).textContent?.startsWith(t)", arg=t)

    def dates(self):
        return [self.text("#rel-de").replace("\n", " "), self.text("#rel-ate").replace("\n", " ")]

    def test_o_periodo_e_o_outro(self):
        """O Período em botões, com os nomes da família na ordem dela e o Outro no fim; ele abre o De e o Até com as datas que
        estão na tela, e os números continuam os mesmos; o mês abre embaixo do que foi tocado, com as setas e, pelo nome do mês,
        os meses do ano; depois de hoje, nada se escolhe; o outro lado acompanha; e o PDF sai das mesmas datas."""
        self.report()
        self.assertEqual(self.pg.locator("#rel-periodo .chip").all_inner_texts(),
                         ["Últimos 7 dias", "Este mês", "Mês passado", "Últimos 30 dias", "Últimos 3 meses", "Tudo", "Outro"])
        self.header("1 ronda feita", "Últimos 30 dias", "09/02/2026 a 10/03/2026")
        self.assertEqual((self.is_marked("#rel-periodo"), self.pg.locator("#rel-de, #rel-ate, .tcal").count()), (["Últimos 30 dias"], 0))
        for v, *says in (("7d", "1 ronda feita", "Últimos 7 dias", "04/03/2026 a 10/03/2026"), ("mes", "1 ronda feita", "Este mês", "01/03/2026 a 10/03/2026"),
                        ("mes-passado", "0 rondas feitas", "Mês passado", "01/02/2026 a 28/02/2026"), ("90d", "3 rondas feitas", "Últimos 3 meses", "11/12/2025 a 10/03/2026")):
            self.pg.click(f'#rel-periodo [data-v="{v}"]')
            self.header(*says)
            self.assertEqual(self.is_marked("#rel-periodo"), [says[1]])
        # o Outro com as datas da tela
        self.pg.click('#rel-periodo [data-v="outro"]')
        self.header("3 rondas feitas", "11/12/2025 a 10/03/2026")
        self.assertEqual((self.dates(), self.pg.locator(".tcal").count()), (["De 11/12/2025", "Até 10/03/2026"], 0))
        self.assertEqual({k: self.requests[-1].get(k) for k in ("periodo", "de", "ate")}, {"periodo": "outro", "de": "2025-12-11", "ate": "2026-03-10"})
        # o De: o mês dele aberto; outro toque fecha
        self.pg.click("#rel-de")
        self.assertEqual([self.pg.get_attribute(s, "aria-expanded") for s in ("#rel-de", "#rel-ate")], ["true", "false"])
        self.assertEqual((self.text(".tcal-t"), self.pg.locator(".tcal-d").count(), self.pg.locator(".tcal-d.on").inner_text()), ("Dezembro de 2025", 31, "11"))
        self.assertEqual(self.pg.evaluate("[...document.querySelector('.tcal-g').children].slice(7).findIndex(x => x.matches('.tcal-d'))"), 1, "1º de dezembro de 2025 é segunda")
        self.pg.click("#rel-de")
        self.assertEqual(self.pg.locator(".tcal").count(), 0)
        self.pg.click("#rel-de")
        self.pg.click('.tcal [aria-label="Mês anterior"]')
        self.assertEqual((self.text(".tcal-t"), self.pg.locator(".tcal-d").count(), self.pg.locator(".tcal-d.on").count()), ("Novembro de 2025", 30, 0))
        self.pg.click('.tcal-d[data-v="2025-11-01"]')
        self.header("4 rondas feitas", "01/11/2025 a 10/03/2026")
        self.assertEqual((self.dates(), self.pg.locator(".tcal").count(), self.pg.evaluate("document.activeElement.id")), (["De 01/11/2025", "Até 10/03/2026"], 0, "rel-de"))
        # o Até: hoje é o último dia; pelo nome do mês, os meses do ano
        self.pg.click("#rel-ate")
        days = self.pg.evaluate("[...document.querySelectorAll('.tcal-d')].map(b => [b.textContent, b.disabled, b.classList.contains('hoje')])")
        self.assertEqual(([d for d, is_inactive, _ in days if not is_inactive], [d for d, _, today in days if today]), ([str(n) for n in range(1, 11)], ["10"]), "depois de hoje, nada")
        self.assertTrue(self.pg.is_disabled('.tcal [aria-label="Próximo mês"]'))
        self.pg.click(".tcal-t")
        months = lambda: self.pg.evaluate("[...document.querySelectorAll('.tcal-month')].filter(b => !b.disabled).map(b => b.textContent)")  # noqa: E731
        self.assertEqual((self.text(".tcal-t"), months(), self.pg.is_disabled('.tcal [aria-label="Próximo ano"]')), ("2026", ["jan", "fev", "mar"], True))
        self.pg.click('.tcal [aria-label="Ano anterior"]')
        self.assertEqual((self.text(".tcal-t"), len(months())), ("2025", 12))
        self.pg.click('.tcal-month[data-v="2025-12"]')
        self.assertEqual(self.text(".tcal-t"), "Dezembro de 2025")
        self.pg.click('.tcal-d[data-v="2025-12-31"]')
        self.header("2 rondas feitas", "01/11/2025 a 31/12/2025")
        # o De depois do Até: o Até acompanha, e o período fica de um dia
        self.pg.click("#rel-de")
        for _ in range(2):
            self.pg.click('.tcal [aria-label="Próximo mês"]')
        self.pg.click('.tcal-d[data-v="2026-01-20"]')
        self.header("1 ronda feita", "20/01/2026", "10/03/2026 às 09:00")
        self.assertEqual(self.dates(), ["De 20/01/2026", "Até 20/01/2026"])
        # e o Até antes do De: o De acompanha
        self.pg.click("#rel-ate")
        self.pg.click('.tcal [aria-label="Mês anterior"]')
        self.pg.click('.tcal-d[data-v="2025-12-20"]')
        self.header("1 ronda feita", "20/12/2025", "10/03/2026")
        self.assertEqual(self.dates(), ["De 20/12/2025", "Até 20/12/2025"])
        # o PDF das mesmas datas
        href = self.pg.get_attribute(".report-tools a.btn.pri", "href")
        self.assertIn("periodo=outro&de=2025-12-20&ate=2025-12-20", href)
        self.assertEqual(self.pg.evaluate("h => fetch(h).then(r => r.arrayBuffer().then(b => [r.status, new TextDecoder('latin1').decode(b.slice(0, 5))]))", href), [200, "%PDF-"])
        # do Tudo para o Outro: o De é o dia da primeira ronda; e uma pronta fecha o Outro
        self.pg.click('#rel-periodo [data-v="tudo"]')
        self.header("4 rondas feitas", "Tudo", "10/03/2026")
        self.assertEqual(self.pg.locator("#rel-de, #rel-ate").count(), 0)
        self.pg.click('#rel-periodo [data-v="outro"]')
        self.header("4 rondas feitas", "01/11/2025 a 10/03/2026")
        self.assertEqual(self.dates(), ["De 01/11/2025", "Até 10/03/2026"])

    def test_o_periodo_pelo_teclado(self):
        """No computador, pelas teclas: escolhido o mês, ou na seta que parou (não há mês depois de hoje), o foco fica no título do
        calendário; escolhido o dia, volta ao De ou ao Até."""
        self.report()
        self.width(1280)
        focus = lambda: self.pg.evaluate("(e => e.id || e.getAttribute('aria-label') || e.className)(document.activeElement)")  # noqa: E731
        self.pg.click('#rel-periodo [data-v="outro"]')
        self.header("1 ronda feita", "09/02/2026")
        self.pg.focus("#rel-de")
        self.pg.keyboard.press("Enter")
        self.pg.wait_for_selector(".tcal.de")
        self.assertEqual(focus(), "rel-de")
        self.pg.focus('.tcal [aria-label="Próximo mês"]')
        self.pg.keyboard.press("Enter")
        self.assertEqual((self.text(".tcal-t"), focus()), ("Março de 2026", "Março de 2026: escolher o mês e o ano"), "a seta parou: o foco no título")
        self.pg.keyboard.press("Enter")
        self.pg.focus('.tcal-month[data-v="2026-01"]')
        self.pg.keyboard.press("Enter")
        self.assertEqual(focus(), "Janeiro de 2026: escolher o mês e o ano")
        self.pg.focus('.tcal-d[data-v="2026-01-20"]')
        self.pg.keyboard.press("Enter")
        self.header("2 rondas feitas", "20/01/2026 a 10/03/2026")
        self.assertEqual(focus(), "rel-de")

    # ------------------------------------------------------------------------------------------------ na largura toda
    def test_as_escolhas_na_largura_toda(self):
        """Em 320, 390, 1000 e 1280 px, nenhuma linha de uma fileira de escolhas termina antes do fim (a última sozinha ocupa a linha
        toda; no computador, o Período em duas linhas), com o Outro aberto e fechado, e nada sai da tela."""
        self.publish_app()
        self.with_cronologia()
        self.report()

        def check(where, *names):
            for px in (320, 390, 1000, 1280):
                self.width(px)
                lanes = self.pg.evaluate(LEFTOVERS)
                for n in names:
                    self.assertIn(n, [f[0] for f in lanes], f"{where} em {px} px")
                self.assertEqual([f for f in lanes if abs(f[2]) > 1], [], f"{where} em {px} px: (a fileira, quantos em cada linha, a sobra)")
                self.assertFalse(self.pg.evaluate("document.documentElement.scrollWidth > innerWidth"), f"{where} em {px} px")
                if "Período" in names:
                    self.assertEqual(next(f[1] for f in lanes if f[0] == "Período"), [2, 2, 2, 1] if px < 1000 else [4, 3], f"{px} px")
            self.width(390)

        check("o Relatório", "Período")
        self.pg.click('#rel-periodo [data-v="outro"]')
        self.pg.click("#rel-ate")
        check("o Relatório no Outro", "Período", "As datas do período")
        # no computador, o mês embaixo do botão dele
        self.width(1280)
        side = """s => { const m = document.querySelector('.tcal').getBoundingClientRect(), b = document.querySelector(s).getBoundingClientRect(); return [Math.round(m.left - b.left), Math.round(m.right - b.right), m.top >= b.bottom]; }"""
        self.assertEqual(self.pg.evaluate(side, "#rel-ate"), [0, 0, True])
        self.pg.click("#rel-de")
        self.assertEqual(self.pg.evaluate(side, "#rel-de"), [0, 0, True])
        self.width(390)
        self.pg.go_back()
        self.pg.wait_for_selector(".more-list")
        self.pg.click('.more-list [data-a="opcoes"]')
        self.pg.click('.tab-row [data-v="opcoes"]')
        self.pg.wait_for_selector("#collapse")
        check("as Opções", "Guardar as conversas por", "Recolher a Conversa sozinha")
        self.pg.click('#conversas-velhas [data-v="outro"]')
        self.pg.click('#collapse [data-v="outro"]')
        check("as Opções no Outro", "Guardar as conversas por", "Recolher a Conversa sozinha")

    # ------------------------------------------------------------------------------------------------ o nome e as Opções
    def test_o_nome_da_ronda_e_as_opcoes(self):
        """Editar ronda e Nova ronda: o Nome em primeiro, sem o título que fechava (nem numa casa que o deixou fechado, nem com o
        Fechar tudo); o Por cômodo em Opções, o último antes dos botões, que fecha e diz no título o que está ligado."""
        self.publish_app()
        S.write_config({"rondas_on": True})
        self.open_(before=lambda pg: (pg.add_init_script("if (!localStorage.getItem('correria-fechadas')) localStorage.setItem('correria-fechadas', '[\"Ronda\"]');"),
                                     self.api("**/api/rondas", get=E.ROUNDS, pg=pg), self.api("**/api/rondas/editor", get=E.editor(False), pg=pg)))
        self.pg.click('.header-bts [data-a="mais"]')
        self.pg.click('.more-list [data-a="tela-rondas"]')
        self.pg.click('[data-a="rd-editar"][data-v="casa"]')
        self.pg.wait_for_selector("#window #rd-etapas")
        parts = "[...document.querySelectorAll('#window section.card, #window #rounds-actions')].map(x => x.id)"
        self.assertEqual(self.pg.evaluate(parts), ["rd-ronda", "rd-etapas", "rd-opcoes", "rounds-actions"])
        fields = "[...document.querySelectorAll('#window .form-field > label')].slice(0, 2).map(l => l.innerText.trim())"
        self.assertEqual((self.pg.evaluate(fields), self.pg.locator("#rd-ronda [data-fold], #rd-ronda .fold-arrow").count()), (["Nome", "Objetivo"], 0))
        self.assertTrue(self.pg.is_visible("#rd-nome"), "o «Ronda» fechado de antes não esconde o Nome")
        title, key = "#rd-opcoes > .rot", '#rd-opcoes [data-a="rd-onde"]'
        self.assertEqual((self.text(title), self.pg.is_visible(key), self.pg.get_attribute(key, "aria-checked")), ("Opções", True, "true"), "aberta: só o nome")
        everything = "#window .window-header > .fold-all-button.dt-header"
        self.pg.click(everything)
        self.pg.wait_for_selector("#rd-opcoes.folded")
        self.assertEqual((self.text(title), self.pg.is_visible(key), self.pg.is_visible("#rd-nome")), ("Opções · Por cômodo", False, True), "o Fechar tudo não fecha o Nome")
        self.assertEqual(self.pg.get_attribute(title, "aria-expanded"), "false")
        self.pg.click(title)
        self.pg.click(key)
        self.pg.wait_for_selector(key + '[aria-checked="false"]')
        self.pg.click(title)
        self.assertEqual(self.text(title), "Opções · Nenhuma")
        self.pg.click(title)
        # a Nova ronda: as mesmas partes, com o Adicionar etapa antes das Opções
        self.pg.click(key)  # como estava: nada a salvar
        self.pg.click('#window [data-a="janela-fechar"]')
        self.pg.wait_for_selector("#window", state="detached")
        self.pg.click('#app .header-bts [data-a="adicionar"]')
        self.pg.wait_for_selector("#window #rd-catalogo")
        self.assertEqual(self.pg.evaluate(parts), ["rd-ronda", "rd-etapas", "rd-catalogo", "rd-opcoes", "rounds-actions"])

    def test_o_nome_do_quadro_em_primeiro(self):
        """Novo quadro: o Nome do quadro antes do O que mostrar, sem fechar; as Colunas, três na mesma linha, na largura toda."""
        self.open_()
        self.boards()
        self.pg.click('[data-aqui="qd-nova"]')
        self.pg.wait_for_selector("#qd-editor #qd-pronto")
        y = "s => document.querySelector(s).getBoundingClientRect().top"
        self.assertLess(self.pg.evaluate(y, "#qd-nome"), self.pg.evaluate(y, "#qd-pronto"))
        self.assertEqual(self.pg.evaluate("document.querySelector('#qd-editor .form-field label').innerText.trim()"), "Nome do quadro")
        self.pg.click("#window .window-header > .fold-all-button.dt-header")
        self.pg.wait_for_function("() => document.querySelector('#window .dt-header').getAttribute('aria-label') === 'Abrir tudo'")
        self.assertTrue(self.pg.is_visible("#qd-nome"), "o Fechar tudo não fecha o Nome")
        self.pg.click("#window .window-header > .fold-all-button.dt-header")
        self.pg.click('#qd-pronto [data-a="qd-modelo"][data-v=""]')
        self.pg.wait_for_selector('[data-a="qd-colunas"]')
        self.assertLess(self.pg.evaluate(y, "#qd-nome"), self.pg.evaluate(y, "#qd-pronto"), "com o escolhido, também")
        for px in (320, 390, 1000, 1280):
            self.width(px)
            lanes = {f[0]: f[1:] for f in self.pg.evaluate(LEFTOVERS)}
            self.assertEqual(lanes["Colunas"][0], [3], f"{px} px")
            self.assertEqual({k: v for k, v in lanes.items() if abs(v[1]) > 1}, {}, f"{px} px")


if __name__ == "__main__":
    unittest.main()
