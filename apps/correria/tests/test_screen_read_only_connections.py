"""A tela da 1.166.0, com o servidor de verdade: o Só ver no pedido e nos Conectados, o Desconectar todas, o Criar backup sozinho, a ronda que
continua depois de o app reiniciar, a Ordem dos cartões do Relatório e as Novidades da versão. Pessoas, IAs e números inventados."""
import unittest
import urllib.parse
from datetime import datetime, timedelta
import unittest.mock as mock

from tests import test_rounds as R
from tests.test_oauth import pkce
from tests.test_screen_states import Base, S, T

HOME = [{"id": "saude_da_casa", "titulo": "Saúde da casa", "sinal": "ruim", "frase": "Uma coisa pede atenção.", "nota": 90, "apps": [{"nome": "GerencIA", "total": 5, "ruins": 1}],
         "linhas": [{"titulo": "Contas atrasadas", "nome": "GerencIA", "valor": "1"}]},
        {"id": "acaba_14_dias", "titulo": "O que acaba em 14 dias", "sinal": "neutro", "frase": "Uma coisa acaba.", "linhas": [{"titulo": "Arroz", "nome": "EconomIA", "valor": "em 2 dias"}]}]


class Screen166(Base):
    request = T.Screen.request
    drag = T.Screen.drag
    enable = R.Base.enable
    home = R.Base.home

    def go_to(self, screen, tab=None):
        """A uma tela do Mais (no computador, pelo lado quando ela está lá) e, nas Configurações, à aba."""
        side = self.pg.locator(f'#sidebar [data-a="lado-ir"][data-v="{screen}"]')
        if side.count() and side.is_visible():
            side.click()
        else:
            self.pg.locator('#sidebar [data-a="lado-ir"][data-v="mais"], .header-bts [data-a="mais"]').locator("visible=true").first.click()
            self.pg.locator(f'.more-list [data-a="{screen}"], .more-list [data-a="tela-{screen}"]').click()
        if tab:
            self.pg.click(f'.tab-row [data-v="{tab}"]')
            self.pg.wait_for_selector(f'.tab-row [data-v="{tab}"].on')

    def connect(self, name="Claude", person="Ana", view_only=False):
        cli = S.AUT.record({"client_name": name, "redirect_uris": ["https://ia-exemplo.com/volta"], "token_endpoint_auth_method": "none"})
        v, d = pkce()
        p = S.AUT.ask_for({"response_type": ["code"], "client_id": [cli["client_id"]], "code_challenge": [d], "code_challenge_method": ["S256"]}, "https://x")
        S.AUT.decide(p["id"], True, {"id": "person." + person.lower(), "nome": person}, view_only=view_only)
        self.replace_code(cli, v, p)

    def replace_code(self, cli, v, p):
        code = urllib.parse.parse_qs(urllib.parse.urlparse(S.AUT.situation(p["id"])["ir"]).query)["code"][0]
        return S.AUT.replace({"grant_type": "authorization_code", "code": code, "client_id": cli["client_id"], "code_verifier": v})

    def is_marked(self, where):
        return self.pg.locator(f"{where} [role=radio][aria-checked=true]").inner_text().strip()

    # ------------------------------------------------------------------------------------------------ CO-R41
    def test_a_escolha_no_pedido(self):
        S.save_config({"mcp": True})
        for wid in (390, 1280):
            cli, v, p = self.request()
            self.open_(width=wid)
            self.go_to("opcoes", "mcp")
            self.pg.wait_for_selector(".request")
            group = '.request [role=radiogroup][aria-label="O que Claude pode fazer"]'
            self.assertEqual([t.strip() for t in self.pg.locator(group + " [role=radio]").all_inner_texts()], ["Ver e mudar", "Só ver"])
            self.assertEqual(self.is_marked(".request"), "Ver e mudar", "como sempre foi, para quem já usa")
            says = self.pg.evaluate("g => [...document.querySelectorAll(g + ' [role=radio]')].map(b => document.getElementById(b.getAttribute('aria-describedby')).textContent)", group)
            self.assertEqual(says, ["Lê os módulos e faz o que você pedir.", "Só lê os módulos. Não muda nada."])
            # os dois botões de escolha na mesma linha e do mesmo tamanho, alinhados com o Recusar e o Aprovar; cada frase embaixo do dela
            cx = self.pg.evaluate("""() => { const c = s => [...document.querySelectorAll('.request ' + s)].map(e => { const r = e.getBoundingClientRect(); return [r.left, r.right, r.top, r.bottom].map(Math.round); });
                return { chips: c('[role=radio]'), diz: c('.mcp-allowed .tip-text'), fim: c('.btns .btn') }; }""")
            (a, b), (of_it, db), (fa, fb) = cx["chips"], cx["diz"], cx["fim"]
            self.assertEqual((a[2], a[3] - a[2], b[3] - b[2]), (b[2], 50, 50), cx)
            for src, until in ((a, fa), (b, fb), (a, of_it), (b, db)):
                self.assertLessEqual(abs(src[0] - until[0]), 1, cx)
            self.assertGreaterEqual(min(of_it[2] - a[3], db[2] - b[3], fa[2] - max(of_it[3], db[3])), 6, "nada encostado")
            self.pg.click('.request [data-pode="ver"]')
            self.assertEqual(self.is_marked(".request"), "Só ver")
            self.pg.evaluate("window.CORRERIA_TESTE.carregar()")  # a tela se atualiza sozinha: a escolha fica
            self.did_load("api/estado")
            self.assertEqual(self.is_marked(".request"), "Só ver")
            self.contrast(".request .mcp-allowed .tip-text", ".request .chip.on")
            self.pg.click('[data-a="mcp-aprovar"]')
            self.notice("Aprovado: volte para a IA")
            self.assertTrue(S.AUT.connection(self.replace_code(cli, v, p)["access_token"])["so_ver"])
            self.reload()
            self.pg.wait_for_selector("#ch-txt")
            self.go_to("opcoes", "mcp")
            self.pg.wait_for_selector(".connection")
            self.assertEqual(self.is_marked(".connection"), "Só ver", "nos Conectados, a escolha dela")
            S.AUT.forget_all()

    def test_sem_escolher_a_ia_ve_e_muda(self):
        S.save_config({"mcp": True})
        cli, v, p = self.request()
        self.open_()
        self.go_to("opcoes", "mcp")
        self.pg.click('[data-a="mcp-aprovar"]')
        self.notice("Aprovado: volte para a IA")
        self.assertNotIn("so_ver", S.AUT.connection(self.replace_code(cli, v, p)["access_token"]))

    def test_trocar_nos_conectados(self):
        S.save_config({"mcp": True})
        self.connect("Claude")
        self.connect("ChatGPT", view_only=True)
        self.open_()
        self.go_to("opcoes", "mcp")
        self.pg.wait_for_selector(".connection")
        of_it = lambda name: f'.connection:has(b:text-is("{name}"))'
        self.assertEqual((self.is_marked(of_it("Claude")), self.is_marked(of_it("ChatGPT"))), ("Ver e mudar", "Só ver"))
        self.assertEqual(self.pg.locator(".connection .mcp-allowed .tip-text").count(), 0, "a explicação fica só no pedido")
        self.pg.click(of_it("Claude") + ' [data-pode="ver"]')
        self.notice("Claude agora só vê os módulos")
        self.assertEqual(self.is_marked(of_it("Claude")), "Só ver")
        self.assertEqual({c["nome"]: c.get("so_ver", False) for c in S.AUT.connections()}, {"Claude": True, "ChatGPT": True})
        self.pg.click(of_it("ChatGPT") + ' [data-pode=""]')
        self.notice("ChatGPT agora vê e muda os módulos")
        self.assertEqual({c["nome"]: c.get("so_ver", False) for c in S.AUT.connections()}, {"Claude": True, "ChatGPT": False})
        # a mesma escolha de novo não pede nada ao servidor
        requests = []
        self.pg.on("request", lambda r: requests.append(r.url) if r.url.endswith("/api/mcp/escolher") else None)
        self.pg.click(of_it("ChatGPT") + ' [data-pode=""]')
        self.pg.wait_for_timeout(200)
        self.assertEqual(requests, [])
        # pelo teclado: as setas andam nas duas e o Tab segue
        self.pg.focus(of_it("Claude") + ' [data-pode="ver"]')
        self.pg.keyboard.press("ArrowLeft")
        self.assertEqual(self.pg.evaluate("document.activeElement.dataset.pode"), "")
        self.assertFalse(self.pg.evaluate("document.documentElement.scrollWidth > innerWidth"))

    def test_a_de_quem_saiu_so_se_desconecta(self):
        S.save_config({"mcp": True})
        has_left = {"id": "k1", "nome": "Claude", "pessoa": "Carla", "criado": "2026-12-01T10:00:00", "usado": "2026-12-20T10:00:00", "saiu": True}
        self.open_(before=lambda pg: self.replace("**/api/estado", lambda e: e["mcp"].update(conexoes=[has_left]), pg))
        self.go_to("opcoes", "mcp")
        self.pg.wait_for_selector(".connection .departed")
        self.assertEqual((self.pg.locator(".connection [role=radio]").count(), self.pg.locator('.connection [data-a="mcp-desconectar"]').count()), (0, 1))

    # ------------------------------------------------------------------------------------------------ CO-R42
    def test_desconectar_todas(self):
        S.save_config({"mcp": True, "endereco_mcp": "https://correria.casa-exemplo.com.br"})
        self.connect("Claude")
        self.open_()
        self.go_to("opcoes", "mcp")
        self.pg.wait_for_selector(".connection")
        every_one = '[data-a="dados-pedir"][data-v="mcp-todas"]'
        self.assertEqual(self.pg.locator(every_one).count(), 0, "com uma só, basta o Desconectar dela")
        self.connect("ChatGPT", "Beto")
        self.connect("Gemini")
        self.reload()
        self.pg.wait_for_selector("#ch-txt")
        self.go_to("opcoes", "mcp")
        self.pg.click(every_one)
        self.assertEqual(self.text("#mcp .data-confirm p"), "Desconectar as 3 IAs? Cada uma vai pedir para conectar de novo.")
        buttons = "#mcp .data-confirm .btn"
        self.assertEqual([t.strip() for t in self.pg.locator(buttons).all_inner_texts()], ["Cancelar", "Desconectar todas"])
        self.assertIn("risk", self.pg.locator(buttons).nth(1).get_attribute("class"), "de contorno vermelho, sem nenhum botão cheio")
        self.pg.click(buttons + " >> nth=0")
        self.pg.wait_for_selector(every_one)
        self.assertEqual(len(S.AUT.connections()), 3, "Cancelar não muda nada")
        self.pg.click(every_one)
        self.pg.click('[data-a="mcp-desconectar-todas"]')
        self.notice("IAs desconectadas")
        self.assertEqual((S.AUT.connections(), self.pg.locator(".connection").count(), self.pg.locator("#mcp .data-confirm").count()), ([], 0, 0))
        self.assertEqual(self.pg.locator("#mcp .instructions").count(), 1, "de volta aos passos para conectar")

    def test_desconectar_todas_so_para_quem_administra(self):
        """O Beto não vê o botão; e, com a tela sem saber quem é, o servidor recusa e a frase dele aparece."""
        S.save_config({"mcp": True})
        self.connect("Claude")
        self.connect("ChatGPT")
        home = """<!doctype html><home-assistant></home-assistant><iframe id="app" src="/"></iframe>
            <script>document.querySelector('home-assistant').hass = { user: { id: 'u-beto', is_admin: false } };</script>"""
        self.open_(waits=None, before=lambda pg: pg.route("**/casa-falsa.html", lambda r: r.fulfill(body=home, content_type="text/html")))
        self.pg.goto(self.url + "casa-falsa.html")
        fr = self.pg.frame_locator("#app")
        fr.locator('.header-bts [data-a="mais"]').click()
        fr.locator('.more-list [data-a="opcoes"]').click()
        fr.locator('.tab-row [data-v="mcp"]').click()
        fr.locator(".connection").nth(1).wait_for()
        self.assertEqual(fr.locator('[data-v="mcp-todas"]').count(), 0)
        self.assertEqual(fr.locator('[data-a="mcp-desconectar"]').count(), 2, "uma a uma, continua de qualquer pessoa da casa")
        # Aprovar e trocar o que a IA pode também são de quem administra
        self.assertEqual(fr.locator('[data-a="mcp-escolher"]').count(), 0)
        self.assertEqual(fr.locator('#mcp [data-a="mcp"], #mcp [data-a="tunel"], #mcp #f-address-mcp, #aprovar').count(), 0, "nem ligar, nem o endereço, nem o túnel")
        fr.locator('.tab-row [data-v="opcoes"]').click()
        fr.locator('#app section.card').first.wait_for()
        self.assertEqual(fr.locator('#aprovar').count(), 0)
        fr.locator('.tab-row [data-v="mcp"]').click()
        self.request()
        fr.locator(".request").wait_for(timeout=20000)
        self.assertIn("Quem administra aprova.", fr.locator(".request").inner_text())
        self.assertEqual(fr.locator('[data-a="mcp-aprovar"], [data-a="mcp-recusar"], [data-a="mcp-pode"]').count(), 0)
        self.open_()
        self.fail_now("**/api/mcp/desconectar-todas", "Só quem administra desconecta todas as IAs.", 403)
        self.go_to("opcoes", "mcp")
        self.pg.click('[data-v="mcp-todas"]')
        self.pg.click('[data-a="mcp-desconectar-todas"]')
        self.saw("Só quem administra desconecta todas as IAs.")
        self.assertEqual(self.pg.locator(".connection").count(), 2)

    # ------------------------------------------------------------------------------------------------ CO-R43
    def test_criar_backup_sozinho(self):
        for wid in (390, 1280):
            S.save_config({"backup_auto": True})
            self.open_(width=wid)
            self.go_to("opcoes", "dados")
            key = '#backup [data-a="backup-auto"]'
            self.pg.wait_for_selector(key)
            self.assertEqual(self.text("#backup .line-sw > div").split("\n"), ["Criar backup sozinho", "Um por semana."])
            self.assertEqual(self.pg.get_attribute(key, "aria-checked"), "true", "ligado de início")
            gap = self.pg.evaluate("Math.round(document.querySelector('#backup .line-sw').getBoundingClientRect().top - document.querySelector('#backup .data-actions').getBoundingClientRect().bottom)")
            self.assertEqual(gap, 18, "dos botões até a chave")
            self.pg.click(key)
            self.notice("Criar backup sozinho desligado")
            self.assertFalse(S.load_config()["backup_auto"])
            self.assertEqual(self.pg.get_attribute(key, "aria-checked"), "false")
            self.pg.click(key)
            self.notice("Criar backup sozinho ligado")
            self.assertTrue(S.load_config()["backup_auto"])
        self.with_state(lambda e: e.update(dados={"nao_abriu": True}))
        self.pg.wait_for_selector("#ch-txt")
        self.go_to("opcoes", "dados")
        self.assertTrue(self.pg.is_disabled(key), "com os dados sem abrir, nada é gravado")

    def test_quantas_copias_guardar(self):
        self.open_()
        self.go_to("opcoes", "dados")
        field = lambda key: f'[data-number-field="{key}"]'  # noqa: E731
        self.pg.wait_for_selector("[data-more-options=versions]")
        self.assertEqual(self.pg.locator("[data-number-field]").count(), 0, "a linha começa fechada")
        for x in ("backup", "versions"):
            self.pg.click(f"[data-more-options={x}] > .grouping-l")
        chosen = lambda: self.pg.locator("[data-number-field] .chip.on").all_inner_texts()  # noqa: E731
        self.assertEqual([x.strip() for x in chosen()], ["7 dias", "10", "2 GB", "3"], "os de sempre")
        self.pg.click(field("backup_guardar") + " .chip:has-text('Todos')")
        self.notice("Salvo")
        self.pg.click(field("backup_dias") + " .chip:has-text('Outro')")
        self.pg.fill(field("backup_dias") + " input", "91")
        self.pg.keyboard.press("Tab")
        self.assertEqual(self.text(field("backup_dias") + " .status"), "De 1 dia a 90 dias.")
        self.pg.fill(field("backup_dias") + " input", "3")
        self.pg.keyboard.press("Tab")
        self.pg.wait_for_function("document.querySelector('#backup .line-sw span').textContent === 'Um a cada 3 dias.'")
        c = S.load_config()
        self.assertEqual((c["backup_guardar"], c["backup_dias"], c["versoes_guardar"]), (0, 3, 3))
        self.assertFalse(self.pg.evaluate("document.documentElement.scrollWidth > innerWidth"))
        self.pg.click('#backup [data-a="backup-auto"]')
        self.pg.wait_for_selector(field("backup_dias"), state="detached")
        self.assertEqual(self.pg.locator(field("backup_guardar")).count(), 1, "o botão também cria: quantos guardar continua")
        self.pg.click("[data-more-options=where] > .grouping-l")
        self.pg.click(field("uso_ia_dias") + " .chip:has-text('1 ano')")
        self.notice("Salvo")
        self.assertEqual(S.load_config()["uso_ia_dias"], 365)
        self.with_state(lambda e: e.update(ia_on=False))
        self.go_to("opcoes", "dados")
        self.pg.wait_for_selector("[data-more-options=versions]")
        self.assertEqual(self.pg.locator("[data-more-options=where]").count(), 0, "sem a IA, não há uso a guardar")
        with self.assertRaisesRegex(ValueError, "De 1 a 90 dias"):
            S.save_config({"backup_dias": 0})

    def test_o_backup_sozinho_parado(self):
        """Com menos de 2 GB livres, o recado entre os botões e a chave, com 18 px dos dois lados; com a chave desligada, nada. Ao voltar à
        aba, a conta é de agora."""
        message_left, key = "#backup .status", '#backup [data-a="backup-auto"]'
        for wid in (320, 390, 1280):
            with self.subTest(largura=wid), mock.patch.object(S, "free_space", return_value=1_999_999_999) as free:
                S.save_config({"backup_auto": True})
                self.open_(width=wid)
                self.go_to("opcoes", "dados")
                self.pg.wait_for_selector(message_left)
                self.assertEqual(self.text(message_left), "O backup sozinho está parado: falta espaço livre no Home Assistant. Libere espaço.")
                self.assertEqual(self.pg.evaluate("""s => { const r = document.querySelector(s), c = e => e.getBoundingClientRect(), a = r.previousElementSibling, d = r.nextElementSibling;
                    return [a.classList[0], Math.round(c(r).top - c(a).bottom), d.className, Math.round(c(d).top - c(r).bottom), document.documentElement.scrollWidth <= innerWidth]; }""", message_left),
                    ["data-actions", 18, "line-sw", 18, True])
                self.assertTrue(self.pg.is_enabled('[data-a="dados-backup"]'), "o botão continua valendo")
                self.pg.click(key)
                self.pg.wait_for_selector(key + "[aria-checked=false]")
                self.assertEqual(self.pg.locator(message_left).count(), 0, "desligado, nada a dizer")
                self.pg.click(key)
                self.pg.wait_for_selector(message_left)
                free.return_value = 5_000_000_000  # a pessoa liberou espaço
                self.pg.click('.tab-row [data-v="aparencia"]')
                self.pg.click('.tab-row [data-v="dados"]')
                self.pg.wait_for_selector(message_left, state="detached")

    def test_o_que_o_app_criou_sozinho_aparece(self):
        """O Ver backups aberto depois de um backup sozinho: a lista de antes já aparece, e a de agora entra em seguida."""
        S.save_config({"endereco": "https://casa-exemplo.duckdns.org:8443"})
        self.addCleanup(S.shutil.rmtree, S.BACKUPS_DIR, True)
        S.shutil.rmtree(S.BACKUPS_DIR, True)
        self.open_()
        with self.pg.expect_response("**/api/dados"):
            self.go_to("opcoes", "dados")
        self.pg.wait_for_timeout(200)
        name = S.auto_backup()
        self.assertTrue(name)
        self.pg.click('[data-a="janela"][data-v="backups"]')
        self.pg.wait_for_selector(f"#window ul.zips li:has-text('{name}')")

    # ------------------------------------------------------------------------------------------------ CO-R45
    def test_a_ronda_continua_depois_de_reiniciar(self):
        self.home()
        self.addCleanup(S.finish_rounds)
        self.addCleanup(lambda: S._remove_datum(S.ROUNDS_FILE))
        with mock.patch.object(S, "answer_ai", return_value=("TOTAL: 2\nVocê tem 2 tarefas.\n- Regar a planta", ["ResolvIA"], False)):
            key = "_"
            S.round_step({"acao": "iniciar", "ronda": "casa", "onde": "Sala"}, {"nome": "Ana"}, key)
            S.round_step({"acao": "proxima"}, {"nome": "Ana"}, key)
            stage = S.rounds_state(key)["ativa"]
            S.ACTIVE_ROUNDS.clear()  # o app fechou
            S.back_rounds()        # e abriu de novo, na versão nova
            self.open_(waits=".ch-round")
            self.assertEqual(self.text(".ch-round-t").split("\n"), [f"{stage['n']}/{stage['total']}", "Sala", "Tarefas: Nova"])
            self.assertEqual(self.pg.locator(".ch-round-bts .btn").all_inner_texts(), ["Voltar", "Próxima"])
            self.pg.locator(".ch-round-bts .btn").nth(1).click()
            self.pg.wait_for_function("t => document.querySelector('.ch-round').innerText.includes(t)", arg=f"{stage['n'] + 1}/")

    # ------------------------------------------------------------------------------------------------ a Ordem dos cartões do Relatório
    def with_report(self):
        self.home()
        now = datetime.now()
        hist = [{"ronda": r, "onde": o, "em": (now - timedelta(days=d, hours=1)).isoformat(timespec="seconds"), "pessoa": p, "perguntas": 3}
                for r, o, d, p in (("casa", "Sala", 1, "Ana"), ("casa", "Cozinha", 2, "Beto"), ("compras", "", 3, "Ana"))]
        for name, value in (("rounds_history", hist), ("home_charts", {"graficos": HOME, "em": ""})):
            p = mock.patch.object(S, name, return_value=value)
            p.start()
            self.addCleanup(p.stop)

    CARDS = """() => [...document.querySelectorAll('#app section.card > .rot h2')].map(h => h.textContent.replace(/ \\(\\d+\\)$/, '')).filter(t => t !== 'Filtros')"""

    def card_list(self):
        return self.pg.evaluate(self.CARDS)

    def no_pdf(self, asks=None):
        """Os títulos do PDF que o Baixar PDF da tela pede (ou o deste endereço), na ordem."""
        spoken_list, orig = [], S.report.pdf.Document.text
        with mock.patch.object(S.report.pdf.Document, "text", lambda doc, x, y, s, *a, **k: (spoken_list.append(s), orig(doc, x, y, s, *a, **k))[1]):
            r = self.pg.request.get(self.url + (asks or self.pg.get_attribute('.report-tools a[href^="api/relatorio.pdf"]', "href")))
        self.assertEqual((r.status, r.body()[:4]), (200, b"%PDF"))
        names = {"Rondas feitas": "Resumo"}
        spoken_list = [names.get(s, "Histórico" if s.startswith("Histórico (") else s) for s in spoken_list]
        return [s for s in spoken_list if s in ("Resumo", "Por ronda", "Por cômodo", "Por pessoa", "Saúde da casa", "O que acaba em 14 dias", "Histórico")]

    def test_a_ordem_do_relatorio(self):
        self.with_report()
        self.open_()
        self.go_to("relatorio")
        self.pg.wait_for_selector("#cg-saude_da_casa")
        always = ["Resumo", "Por ronda", "Por cômodo", "Por pessoa", "Saúde da casa", "O que acaba em 14 dias"]
        self.assertEqual((self.card_list(), self.no_pdf()), (always, always))
        self.assertEqual(self.pg.evaluate("(() => { const a = document.querySelector('#app'), u = a.lastElementChild; return [u.className, u.textContent.trim(), u.previousElementSibling.className]; })()"),
                         ["order-end", "Ordem dos cartões", "report-brand"], "o último da tela, depois da marca")
        self.pg.click(".order-end")
        self.pg.wait_for_selector(".window .charts-order")
        self.assertIn("A ordem do Relatório e do PDF e quais cartões aparecem, para todos da casa.", self.text(".window"))
        rows = lambda: self.pg.evaluate("[...document.querySelectorAll('.window .charts-line')].map(l => [l.dataset.cartao, (l.querySelector('small') || {}).textContent || ''])")
        self.assertEqual(rows(), [["resumo", ""], ["atrasadas", "Sem nada neste período"], ["rondas", ""], ["comodos", ""], ["pessoas", ""], ["casa:saude_da_casa", ""],
                                    ["casa:acaba_14_dias", ""], ["historico", "Só neste aparelho"]])
        self.assertTrue(self.pg.is_disabled(".window .charts-back"))
        # arrastar e esconder: a tela atrás e o PDF mudam na hora, e a ordem vale para a casa toda
        self.drag(".window .charts-line[data-cartao='pessoas'] .grip", ".window .charts-line[data-cartao='resumo']")
        self.pg.wait_for_function("() => document.querySelector('.window .charts-line').dataset.cartao === 'pessoas'")
        self.assertEqual(S.load_config()["relatorio_ordem"][:2], ["pessoas", "resumo"])
        self.pg.click(".window .charts-line[data-cartao='comodos'] .sw")
        self.pg.wait_for_selector(".window .charts-line[data-cartao='comodos'].off")
        self.assertEqual((S.load_config()["relatorio_ocultos"], S.load_config()["graficos_ordem"], S.load_config()["graficos_ocultos"]), (["comodos"], [], []))
        changed = ["Por pessoa", "Resumo", "Por ronda", "Saúde da casa", "O que acaba em 14 dias"]
        self.assertEqual((self.card_list(), self.no_pdf()), (changed, changed))
        self.reload()
        self.pg.wait_for_selector("#ch-txt")
        self.go_to("relatorio")
        self.pg.wait_for_selector("#cg-saude_da_casa")
        self.assertEqual(self.card_list(), changed, "guardada")
        self.pg.click(".order-end")
        self.pg.click(".window .charts-line[data-cartao='comodos'] .sw")
        self.pg.wait_for_selector(".window .charts-line[data-cartao='comodos']:not(.off)")
        self.pg.click(".window .charts-back")
        self.notice("Ordem de sempre")
        self.assertEqual((self.card_list(), S.load_config()["relatorio_ordem"]), (always, []))

    def test_no_computador_os_graficos_seguidos_na_mesma_grade(self):
        """Em duas colunas; um número ou uma lista no meio parte a grade, e o que fica sozinho usa a largura toda."""
        self.with_report()
        S.save_config({"relatorio_ordem": ["pessoas", "rondas", "resumo", "comodos", "historico"], "relatorio_ocultos": ["casa:saude_da_casa", "casa:acaba_14_dias"]})
        self.open_(width=1280, height=900)
        self.go_to("relatorio")
        self.pg.wait_for_selector("#rel-pessoas")
        self.assertEqual(self.card_list(), ["Por pessoa", "Por ronda", "Resumo", "Por cômodo"])
        cx = self.pg.evaluate("""() => Object.fromEntries(['pessoas', 'rondas', 'resumo', 'comodos'].map(i => { const r = document.querySelector('#rel-' + i).getBoundingClientRect();
            return [i, [r.left, r.right, r.top, r.bottom].map(Math.round)]; }))""")
        self.assertEqual((cx["pessoas"][2:], cx["pessoas"][0], cx["rondas"][1]), (cx["rondas"][2:], cx["resumo"][0], cx["resumo"][1]), cx)
        self.assertEqual(cx["comodos"][:2], cx["resumo"][:2], "sozinho, na largura toda")
        self.assertEqual((cx["resumo"][2] - cx["pessoas"][3], cx["comodos"][2] - cx["resumo"][3]), (18, 18), "o mesmo vão")

    def test_a_chave_do_historico_e_a_mesma_do_filtros(self):
        self.with_report()
        self.open_()
        self.go_to("relatorio")
        self.pg.wait_for_selector("#cg-saude_da_casa")
        self.pg.click(".order-end")
        key = ".window .charts-line[data-cartao='historico'] .sw"
        self.assertEqual(self.pg.get_attribute(key, "aria-checked"), "false", "desligado de início, como no Filtros")
        self.pg.click(key)
        self.pg.wait_for_selector("#rel-hist")
        self.pg.wait_for_selector(key + "[aria-checked=true]")
        self.assertEqual((S.load_config()["relatorio_ocultos"], self.no_pdf()[-1]), ([], "Histórico"), "é deste aparelho: a casa toda não muda")
        self.drag(".window .charts-line[data-cartao='historico'] .grip", ".window .charts-line[data-cartao='resumo']")
        self.pg.wait_for_function("() => document.querySelector('.window .charts-line').dataset.cartao === 'historico'")
        self.assertEqual((self.card_list()[0], self.no_pdf()[0]), ("Histórico", "Histórico"))
        self.pg.click('.window [data-a="janela-fechar"]')
        self.pg.wait_for_selector(".window", state="detached")
        self.pg.click("#rel-filtros")
        self.assertEqual(self.pg.get_attribute('[data-a="rel-hist"]', "aria-checked"), "true")
        self.pg.click('[data-a="rel-hist"]')
        self.pg.wait_for_selector("#rel-hist", state="detached")

    def test_tudo_escondido(self):
        self.with_report()
        S.save_config({"relatorio_ocultos": ["resumo", "atrasadas", "rondas", "comodos", "pessoas", "casa:saude_da_casa", "casa:acaba_14_dias"]})
        self.open_()
        self.go_to("relatorio")
        self.pg.wait_for_selector("#rel-nada")
        self.assertEqual(self.text("#rel-nada"), S.report.NO_CARDS)
        self.assertEqual(self.no_pdf("api/relatorio.pdf?periodo=30d&historico=0"), [])
        self.assertTrue(self.pg.locator(".report-header").is_visible(), "o cabeçalho fica")
        download = self.pg.locator('.report-tools a[href^="api/relatorio.pdf"]')
        self.assertEqual((download.count(), self.pg.locator(".report-tools button.btn.pri:disabled").inner_text().strip()), (0, "Baixar PDF"), "1.167.0: o PDF sairia vazio")
        self.pg.click(".order-end")
        self.pg.click(".window .charts-line[data-cartao='resumo'] .sw")
        self.pg.wait_for_selector("#rel-resumo")
        self.assertEqual((self.pg.locator("#rel-nada").count(), download.count()), (0, 1), "com um cartão, o PDF volta")

    # ------------------------------------------------------------------------------------------------ as Novidades da versão
    def test_novidades_da_versao(self):
        versions = [{"versao": "1.166.0", "itens": ["**Só ver**: escolha se a IA só lê.", "Um ** sem par e um <b>texto</b> com sinais."]},
                   {"versao": "1.165.1", "itens": ["**Estreias de hoje**: a ronda conta também os filmes."]}, {"versao": "1.165.0", "itens": ["**Proteção do app**: só as pastas dele."]}]
        with mock.patch.object(S, "NEWS_ITEMS", versions):
            self.open_()
            self.go_to("sobre")
            self.pg.wait_for_selector("#novidades")
        self.assertEqual(self.pg.evaluate("document.querySelector('#novidades').previousElementSibling.classList.contains('about-top')"), True, "logo depois do nome do app")
        self.assertEqual([t.strip() for t in self.pg.locator("#novidades > .news-l li").all_inner_texts()], ["Só ver: escolha se a IA só lê.", "Um ** sem par e um <b>texto</b> com sinais."])
        self.assertEqual(self.pg.locator("#novidades > .news-l li b").all_inner_texts(), ["Só ver"], "o nome em negrito; o resto sai como veio")
        self.assertEqual((self.text("#novidades .news-v"), self.pg.get_attribute("#news-before", "aria-expanded"), self.pg.locator("#novidades .news-v").count()), ("Versão 1.166.0", "false", 1))
        self.pg.click("#news-before")
        self.assertEqual(self.pg.locator("#novidades .news-v").all_inner_texts(), ["Versão 1.166.0", "Versão 1.165.1", "Versão 1.165.0"])
        self.assertEqual(self.pg.get_attribute("#news-before", "aria-expanded"), "true")
        self.contrast("#novidades .news-v", "#novidades .news-l li")
        self.pg.click("#news-before")
        self.assertEqual(self.pg.locator("#novidades .news-v").count(), 1)

    def test_sem_as_novidades_o_sobre_continua(self):
        self.open_(before=lambda pg: self.fail_now("**/api/novidades", pg=pg))
        self.go_to("sobre")
        self.pg.wait_for_selector(".about-top")
        self.pg.wait_for_timeout(300)
        self.assertEqual((self.pg.locator("#novidades").count(), self.pg.locator(".sb-txt").count()), (0, 1))

    # ------------------------------------------------------------------------------------------------ o Salvar à vista
    def test_o_aviso_nunca_cobre_os_botoes_da_janela(self):
        """O recado de uma janela aberta: no celular, no alto; no computador, embaixo dela."""
        for wid, alt in ((390, 844), (1280, 800)):
            self.open_(width=wid, height=alt)
            self.go_to("quadros")
            self.pg.click('#app [data-aqui="qd-nova"]')
            self.pg.wait_for_selector("#qd-acoes .btn")
            self.pg.click('[data-a="qd-salvar"]')
            self.pg.wait_for_selector("#toast.shows, #toast.on, #toast:not(:empty)")
            cx = self.pg.evaluate("""() => { const r = e => document.querySelector(e).getBoundingClientRect(), t = r('#toast'), p = r('#qd-acoes .btn');
                return [Math.round(t.top), Math.round(t.bottom), Math.round(p.top), Math.round(p.bottom)]; }""")
            self.assertTrue(cx[1] <= cx[2] or cx[0] >= cx[3], f"{wid}: {cx}")
            if wid == 390:
                self.assertLess(cx[0], 40, "no alto")


if __name__ == "__main__":
    unittest.main()
