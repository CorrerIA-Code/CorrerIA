"""Na tela: as lojas em Integrações, a Biblioteca de jogos, o Menor preço e o Grátis na Epic. As lojas de mentira (tests/fake_stores.py), com jogos
e pessoas inventados."""
import json
import os
import threading
import time
import unittest
import unittest.mock as mock

from tests import fake_stores as F
from tests import test_screen as T
from tests.support import S


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Stores(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    default_value = T.TestScreen.default_value

    def setUp(self):
        T.TestScreen.setUp(self)
        S.store_igdb(T.support.IGDB_ID, T.support.IGDB_SECRET)
        S.STORES_JOB.clear()
        S.PRICES_JOB["ativo"] = False
        S.NOTICES.sent.clear()
        self.f = F.Fake().enable(self)
        self.addCleanup(self.no_threads, threading.active_count())
        self.tower3 = S.add({"tipo": "jogo", "igdb": 703, "situacao": "quero"}, "person.ana")["titulo"]["id"]

    def no_threads(self, before):
        for _ in range(500):
            if threading.active_count() <= before and not S.STORES_JOB and not S.PRICES_JOB["ativo"]:
                return
            time.sleep(0.01)

    def open_(self, width=390, theme_name="dark"):
        pg = T.TestScreen.open_(self, width, theme_name)
        self.addCleanup(lambda: self.assertEqual(self.errors, [], "nenhum erro na página"))
        return pg

    def wait(self, cond, what):
        for _ in range(100):
            if cond():
                return
            time.sleep(0.05)
        self.fail(what() if callable(what) else what)

    def view(self, pg, sel, text):
        """Espera o texto aparecer (sem o wait_for_function: a página não deixa avaliar texto como código)."""
        seen = lambda: pg.inner_text(sel).replace("\xa0", " ") if pg.locator(sel).count() else "nada"  # noqa: E731
        self.wait(lambda: text in seen(), lambda: f"{text} em {sel}, que diz: {seen()}")

    def seed(self, price_values=True, free_of_charge=True):
        S.change_settings({"loja_steam": True})
        S.store_connect({"loja": "steam", "campos": {"chave": F.STEAM_KEY, "perfil": F.VANITY}})
        self.wait(lambda: not S.STORES_JOB, "a Steam lida")
        if price_values:
            S.change_settings({"precos": True})
            S.prices_check()
        if free_of_charge:
            S.change_settings({"gratis": True})
            self.wait(lambda: S.prices_read()["gratis"].get("em"), "o Grátis na Epic lido")

    def more(self, pg):
        pg.click("#nav [data-v=mais]" if pg.viewport_size["width"] < 1000 else "#sidebar [data-v=mais]")

    def integrations(self, pg):
        self.more(pg)
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=integracoes]")
        pg.wait_for_selector("#store-steam")

    def library(self, pg):
        self.more(pg)
        pg.click("[data-a=ir-biblioteca]")
        pg.wait_for_selector("#bib-jogos .library-list, #bib-vazia")

    def test_a_biblioteca_sem_conexao(self):
        """A Biblioteca que não veio diz o que houve, com o Tentar de novo; antes, a tela pedia de novo sem parar."""
        self.seed(price_values=False, free_of_charge=False)
        pg = self.open_()
        requests = []
        pg.route("**/api/biblioteca", lambda r: (requests.append(1), r.abort()))
        self.more(pg)
        pg.click("[data-a=ir-biblioteca]")
        pg.wait_for_selector("#bib-jogos [data-a=bib-de-novo]")
        pg.wait_for_timeout(400)
        self.assertEqual(len(requests), 1, "um pedido, e espera a pessoa ou a conexão")
        self.assertIn("Sem conexão com o Home Assistant.", pg.inner_text("#bib-jogos"))
        pg.unroute("**/api/biblioteca")
        pg.click("#bib-jogos [data-a=bib-de-novo]")
        pg.wait_for_selector("#bib-jogos .library-list")

    def test_desligado_nada_aparece(self):
        pg = self.open_()
        self.more(pg)
        self.assertEqual(pg.locator("[data-a=ir-biblioteca]").count(), 0, "sem a Biblioteca no Mais")
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=integracoes]")
        for sw in (*("loja_" + k for k in S.R.STORES), "precos", "gratis"):
            self.assertEqual(pg.get_attribute(f"[data-a=aj][data-k={sw}]", "aria-checked"), "false", sw)
        self.assertEqual(pg.locator("#store-steam .sub-box, #precos .sub-box, #gratis .sub-box").count(), 0)
        self.assertIn("A biblioteca, as horas, as conquistas", pg.inner_text("#store-steam"))
        self.default_value(pg, "Integrações com as lojas")
        pg.click("#nav [data-v=agora]")
        self.assertEqual(pg.locator("#gratis-epic, #promocao, #jogando").count(), 0)
        self.assertEqual(self.f.calls, [], "nada chamou as lojas")
        # sem os jogos (Opções), as lojas somem de Integrações
        d = S.read()
        d["ajustes"]["tipos"]["jogo"] = False
        d["ajustes"]["loja_steam"] = True
        S.save_titles(d)
        pg = self.open_()
        self.integrations_without_stores(pg)

    def integrations_without_stores(self, pg):
        self.more(pg)
        self.assertEqual(pg.locator("[data-a=ir-biblioteca]").count(), 0)
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=integracoes]")
        pg.wait_for_selector("#app .card")
        self.assertEqual(pg.locator("#store-steam, #precos, #gratis").count(), 0)

    def test_conectar_a_steam_no_celular(self):
        pg = self.open_()
        self.integrations(pg)
        pg.click("[data-a=aj][data-k=loja_steam]")
        pg.wait_for_selector("#f-steam-chave")
        self.assertEqual(pg.get_attribute("#f-steam-chave", "type"), "password")
        self.assertIn("steamcommunity.com/dev/apikey", pg.inner_html("#store-steam"))
        self.default_value(pg, "Steam sem conectar")
        pg.fill("#f-steam-chave", "curta")
        pg.fill("#f-steam-perfil", F.VANITY)
        pg.click("[data-a=loja-conectar][data-v=steam]")
        self.view(pg, "#toast", "32 letras")
        pg.fill("#f-steam-chave", F.STEAM_KEY)
        pg.press("#f-steam-perfil", "Enter")
        pg.wait_for_selector("#store-steam [data-a=loja-sair]")
        self.assertIn("Conectada como Ana · ••••0F0F", pg.inner_text("#store-steam"))
        self.view(pg, "#store-steam", "4 jogos e 2 na lista de desejos")
        self.assertNotIn(F.STEAM_KEY, pg.content(), "a chave não volta para a tela")
        self.default_value(pg, "Steam conectada")
        # ler de novo, e a sessão que acabou
        self.f.failure["steam"] = 403
        pg.click("[data-a=loja-atualizar][data-v=steam]")
        pg.wait_for_selector("#store-steam #f-steam-chave", timeout=8000)
        self.assertIn("A chave da Steam não vale mais", pg.inner_text("#store-steam"))
        del self.f.failure["steam"]
        pg.fill("#f-steam-chave", F.STEAM_KEY)
        pg.fill("#f-steam-perfil", F.STEAMID)
        pg.click("[data-a=loja-conectar][data-v=steam]")
        pg.wait_for_selector("#store-steam [data-a=loja-sair]")
        self.no_threads(10 ** 6)
        pg.click("[data-a=loja-sair][data-v=steam]")
        pg.wait_for_selector("#store-steam #f-steam-chave")
        self.assertFalse(S.store_sessions().get("steam"))

    def test_a_playstation(self):
        pg = self.open_()
        self.integrations(pg)
        pg.click("[data-a=aj][data-k=loja_psn]")
        pg.wait_for_selector("#f-psn-codigo")
        self.assertEqual(pg.get_attribute("#f-psn-codigo", "type"), "password", "o texto vale como a senha")
        self.default_value(pg, "PlayStation sem conectar")
        self.photo(pg, "psn-sem-conectar")
        pg.fill("#f-psn-codigo", "nada")
        pg.click("[data-a=loja-conectar][data-v=psn]")
        self.view(pg, "#toast", "Não achei o acesso nesse texto")
        pg.fill("#f-psn-codigo", F.PSN_TEXT)
        pg.click("[data-a=loja-conectar][data-v=psn]")
        self.view(pg, "#store-psn", "26 jogos, lidos")
        self.view(pg, "#store-psn", "Conectada como AnaJogaPSN")
        self.default_value(pg, "PlayStation conectada")
        self.photo(pg, "psn-conectada")

    def photo(self, pg, name):
        if os.environ.get("ODISSEIA_FOTOS"):
            pg.locator("#store-psn").screenshot(path=os.path.join(os.environ["ODISSEIA_FOTOS"], name + ".png"))

    def test_a_battle_net_pela_lista_colada(self):
        pg = self.open_()
        self.integrations(pg)
        pg.click("[data-a=aj][data-k=loja_battlenet]")
        pg.wait_for_selector("#f-battlenet-codigo")
        self.default_value(pg, "Battle.net sem conectar")
        pg.fill("#f-battlenet-codigo", "nada")
        pg.click("[data-a=loja-conectar][data-v=battlenet]")
        self.view(pg, "#toast", "Não achei nenhum jogo nesse texto")
        pg.fill("#f-battlenet-codigo", '{"gameAccounts":[{"titleId":101,"localizedGameName":"Reino de Vidro"},{"titleId":102,"localizedGameName":"Coral Runner"}]}')
        pg.click("[data-a=loja-conectar][data-v=battlenet]")
        self.view(pg, "#store-battlenet", "2 jogos, da lista colada")
        self.assertEqual(pg.locator("#store-battlenet [data-a=loja-atualizar], #f-battlenet-codigo").count(), 0, "não há o que ler de novo: cola outra vez")
        self.default_value(pg, "Battle.net conectada")
        pg.click("#store-battlenet [data-a=loja-colar]")
        pg.wait_for_selector("#f-battlenet-codigo")
        self.default_value(pg, "Battle.net, colar de novo")
        pg.click("#store-battlenet [data-a=loja-colar]")  # Cancelar
        pg.wait_for_selector("#f-battlenet-codigo", state="detached")
        pg.click("#store-battlenet [data-a=loja-colar]")
        pg.fill("#f-battlenet-codigo", '{"gameAccounts":[{"titleId":101,"localizedGameName":"Reino de Vidro"}]}')
        pg.press("#f-battlenet-codigo", "Enter")
        self.view(pg, "#store-battlenet", "1 jogo, da lista colada")
        self.assertEqual(self.f.calls, [])
        pg.click("[data-a=loja-sair][data-v=battlenet]")
        pg.wait_for_selector("#f-battlenet-codigo")

    def test_a_biblioteca_e_por_na_lista(self):
        self.seed()
        for width, theme_name in ((390, "light"), (1280, "dark")):
            pg = self.open_(width, theme_name)
            self.library(pg)
            rows = pg.locator("#bib-jogos .library-list > li")
            self.assertEqual(rows.count(), 4)
            self.assertIn("Steam · 13 h · jogou", rows.nth(1).inner_text())
            self.assertIn("10 de 40 conquistas", pg.inner_text("#bib-jogos"))
            self.assertIn("Ventos de Sal", pg.inner_text("#bib-jogos"))
            self.assertNotIn("™", pg.inner_text("#bib-jogos"))
            self.assertIn("Lista de desejos da Steam", pg.inner_text("#bib-desejos"))
            self.assertEqual(pg.locator(".library-stores").count(), 0, "uma loja: sem os botões das lojas")
            self.default_value(pg, f"Biblioteca {width} {theme_name}")
        # a busca
        pg.fill("#bq-bib", "coral")
        self.wait(lambda: pg.locator("#bib-jogos .library-list > li:visible").count() == 1, "só o Coral Runner")
        pg.fill("#bq-bib", "")
        # a janela de um jogo: as lojas e o Pôr na lista
        pg.click("[data-a=bib-abrir][data-v='rio de pedra']")
        pg.wait_for_selector(".page-sheet [data-a=bib-mover]")
        self.assertIn("Steam", pg.inner_text(".page-sheet"))
        self.assertNotIn("Nada entra sozinho", pg.inner_text(".page-sheet"), "0.60.0: o Pôr na lista já diz (a revisão de textos)")
        self.assertEqual(pg.locator(".page-sheet [data-a=bib-mover]").count(), 3, "Quero jogar, Jogando e Jogado")
        self.default_value(pg, "A janela da Biblioteca")
        pg.click(".page-sheet [data-a=bib-mover][data-v=jogando]")
        pg.wait_for_selector(".page-sheet [data-a=abrir]")
        self.assertIn("Jogando", pg.inner_text(".page-sheet"))
        t = next(t for t in S.read()["titulos"] if t["nome"] == "Rio de Pedra")
        self.assertEqual((t["situacao"], t["jogando"]), ("quero", True))
        pg.click(".page-sheet [data-a=abrir]")
        pg.wait_for_selector(".page-sheet [data-a=sit][data-v=jogando]")
        self.assertIn("on", pg.get_attribute(".page-sheet [data-a=sit][data-v=jogando]", "class"))
        pg.click(".page-sheet [data-a=sit][data-v=quero]")
        self.wait(lambda: not next(t for t in S.read()["titulos"] if t["nome"] == "Rio de Pedra")["jogando"], "de volta ao Quero jogar")
        pg.click(".page-sheet [data-a=sit][data-v=jogando]")
        self.wait(lambda: next(t for t in S.read()["titulos"] if t["nome"] == "Rio de Pedra")["jogando"], "Jogando de novo")
        # a lista de desejos: o preço
        pg.keyboard.press("Escape")
        pg.keyboard.press("Escape")
        pg.wait_for_selector(".page-sheet", state="detached")
        pg.click("[data-a=bib-abrir][data-v='d:ilha dos ventos']")
        pg.wait_for_selector(".page-sheet .prices-promo")
        self.view(pg, ".page-sheet", "US$ 3,99")
        self.assertIn("CheapShark", pg.inner_text(".page-sheet"))
        pg.keyboard.press("Escape")
        pg.wait_for_selector(".page-sheet", state="detached")
        pg.click("[data-a=bib-abrir][data-v='d:farol distante']")
        pg.wait_for_selector(".page-sheet [data-a=bib-mover]")
        self.view(pg, ".page-sheet", "US$ 14,99")

    def test_o_agora_e_a_ficha(self):
        self.seed()
        S.library_move({"k": "coral runner", "para": "jogando"}, "u-ana")
        pg = self.open_()
        pg.wait_for_selector("#gratis-epic")
        self.assertIn("Coral Runner", pg.inner_text("#jogando"))
        g = pg.inner_text("#gratis-epic")
        self.assertIn("Jogo Misterioso", g)
        self.assertIn("até 28/11", g)
        self.assertEqual(pg.get_attribute("#gratis-epic a.heading >> nth=0", "href"), "https://store.epicgames.com/pt-BR/p/coral-runner")
        self.assertIn("Ilha dos Ventos", pg.inner_text("#promocao"))
        self.default_value(pg, "O Agora com as lojas")
        # a ficha de um jogo em Quero jogar: o Menor preço
        pg.click(f"[data-a=abrir][data-id={self.tower3}]")
        pg.wait_for_selector(".page-sheet .top-heading")
        self.assertIn("Menor preço", pg.inner_text(".page-sheet"))
        self.assertIn("Sem oferta", pg.inner_text(".page-sheet"))
        self.view(pg, ".page-sheet", "US$ 29,99")
        # um jogo da lista em promoção: no Em promoção, a linha do título
        F.CS_GAMES["Torre do Relógio 3"][0]["gameID"] = "5002"
        self.addCleanup(F.CS_GAMES["Torre do Relógio 3"][0].__setitem__, "gameID", "5003")
        p = S.prices_read()
        p["cs"] = {}
        S._write_json(S.PRICES_FILE, p)
        S.prices_check()
        pg = self.open_(1280, "light")
        pg.wait_for_selector("#promocao")
        self.assertEqual(pg.locator(f"#promocao [data-a=abrir][data-id={self.tower3}]").count(), 1)
        self.default_value(pg, "O Agora no computador")

    def test_precos_e_gratis_em_integracoes(self):
        self.seed(price_values=False, free_of_charge=False)
        for width, theme_name in ((390, "dark"), (1280, "light")):
            pg = self.open_(width, theme_name)
            self.integrations(pg)
            if width == 390:
                pg.click("[data-a=aj][data-k=precos]")
                pg.wait_for_selector("#f-itad")
                pg.click("[data-a=itad-salvar]")
                self.view(pg, "#toast", "Cole a chave")
                pg.fill("#f-itad", "curta!")
                pg.press("#f-itad", "Enter")
                self.view(pg, "#toast", "letras e números")
                pg.fill("#f-itad", F.ITAD_KEY)
                pg.click("[data-a=itad-salvar]")
                pg.wait_for_selector("[data-a=itad-trocar]")
                self.assertIn("••••0000", pg.inner_text("#precos"))
                self.assertNotIn(F.ITAD_KEY, pg.content())
                pg.click("[data-a=itad-trocar]")
                pg.wait_for_selector("#f-itad")
                pg.click("[data-a=itad-cancelar]")
                pg.wait_for_selector("[data-a=itad-apagar]")
                pg.click("[data-a=itad-apagar]")
                pg.wait_for_selector("#f-itad")
                self.assertFalse(S.itad_key())
                pg.click("#precos [data-a=cada][data-v='3']")
                self.wait(lambda: S.read()["ajustes"]["pre_cada"] == 3, "o Conferir a cada")
                pg.wait_for_selector("#precos [data-a=cada][data-v='3'].on")
                # O Outro, com o número de dias
                self.assertEqual(pg.eval_on_selector_all("#precos [data-a=cada]", "l => l.map(b => b.innerText.trim())"),
                                 ["Só quando eu pedir", "Todo dia", "A cada 3 dias", "Toda semana", "Outro"])
                pg.click("#precos [data-a=cada][data-v=outro]")
                pg.fill("#every-pre_cada", "20")
                pg.keyboard.press("Enter")
                self.wait(lambda: S.read()["ajustes"]["pre_cada"] == 20, "os dias que a pessoa escreveu")
                self.view(pg, "#toast", "Conferir a cada 20 dias.")
                self.assertEqual((pg.locator("#precos [data-a=cada].on").inner_text().strip(), pg.input_value("#every-pre_cada")), ("Outro", "20"))
                pg.wait_for_selector("#pre-hora")
                pg.select_option("#pre-hora", "08:30")
                self.wait(lambda: S.read()["ajustes"]["pre_hora"] == "08:30", "o Horário")
                pg.click("[data-a=pre-conferir]")
                self.view(pg, "#precos", "1 em promoção")
                pg.click("[data-a=aj][data-k=pre_aviso]")
                pg.wait_for_selector("#precos [data-a=nov-pessoa][data-p=pre]")
                pg.click("#precos [data-a=nov-pessoa][data-p=pre][data-v='person.ana']")
                self.wait(lambda: S.read()["ajustes"]["pre_para"] == ["person.ana"], "Quem recebe o aviso de promoção")
                self.assertEqual(pg.locator("#precos [data-a=nov-grandes]").count(), 0, "o Avisar de é só das Novidades")
                pg.click("#precos [data-a=nov-testar][data-p=pre]")
                self.wait(lambda: S.NOTICES.sent, "o aviso de teste")
                self.assertEqual(S.NOTICES.sent[-1][3]["channel"], "Promoções dos jogos")
                pg.click("[data-a=aj][data-k=gratis]")
                pg.wait_for_selector("[data-a=aj][data-k=gra_aviso]")
                pg.click("[data-a=aj][data-k=gra_aviso]")
                pg.wait_for_selector("#gratis [data-a=nov-testar][data-p=gra]")
                pg.click("#gratis [data-a=nov-pessoa][data-p=gra][data-v='person.ana']")
                self.wait(lambda: S.read()["ajustes"]["gra_para"] == ["person.ana"], "Quem recebe o Grátis na Epic")
                pg.click("#gratis [data-a=nov-testar][data-p=gra]")
                self.wait(lambda: S.NOTICES.sent[-1][3]["channel"] == "Grátis na Epic", "o teste do Grátis na Epic")
                pg.click("#precos [data-a=cada][data-v='0']")
                pg.wait_for_selector("#pre-hora", state="detached")
            self.default_value(pg, f"Preços {width} {theme_name}")
            self.assertEqual(pg.locator("#precos [data-a=cada].on").inner_text().strip(), "Só quando eu pedir")

    def test_estados_da_biblioteca(self):
        # ligada sem conectar: o vazio leva às Integrações
        S.change_settings({"loja_steam": True})
        pg = self.open_()
        self.library(pg)
        self.assertIn("Os jogos das lojas conectadas aparecem aqui.", pg.inner_text("#bib-vazia"))
        self.assertIn("Conectar uma loja", pg.inner_text("#bib-vazia [data-a=ir-config]"))
        self.default_value(pg, "Biblioteca vazia")
        pg.click("#bib-vazia [data-a=ir-config]")
        pg.wait_for_selector("#store-steam #f-steam-chave")
        # a Biblioteca que não carrega, e duas lojas (os botões de cada loja)
        self.seed(price_values=False, free_of_charge=False)
        pg = self.open_()
        failed = []

        def one_failure(route):
            if not failed:
                failed.append(1)
                return route.fulfill(status=502, content_type="application/json", body=json.dumps({"erro": "Sem resposta agora."}))
            return route.continue_()
        pg.route("**/api/biblioteca", one_failure)
        self.more(pg)
        pg.click("[data-a=ir-biblioteca]")
        self.view(pg, "#bib-jogos", "Sem resposta agora")
        self.errors.clear()
        real = S.library_state

        def two_of(d=None):
            b = real(d)
            b["jogos"][0]["lojas"] = ["steam", "epic"]
            b["jogos"][0]["por"]["epic"] = {"min": None, "ult": "", "conq": None}
            return b
        with mock.patch.object(S, "library_state", side_effect=two_of):
            self.more(pg)
            pg.click("[data-a=ir-biblioteca]")
            pg.wait_for_selector(".library-stores")
            self.assertEqual(pg.locator(".library-stores .choice").count(), 3, "Todas, Steam e Epic")
            # Cada uma com o ícone
            sv = pg.locator(".library-stores .choice").evaluate_all("(bs) => bs.map(b => (b.querySelector('svg') || {}).innerHTML || '')")
            self.assertTrue(all(sv), "o ícone em cada uma")
            self.assertEqual((sv[0] != sv[1], sv[1] == sv[2]), (True, True), "o Todas com o da biblioteca; as lojas com o do jogo")
            pg.click(".library-stores [data-v=epic]")
            pg.wait_for_selector(".library-stores [data-v=epic].on")
            self.assertEqual(pg.locator("#bib-jogos .library-list > li").count(), 1)
            pg.click("#bib-jogos [data-a=bib-abrir]")
            pg.wait_for_selector(".page-sheet [data-a=bib-mover]")
            self.assertIn("Sem as horas", pg.inner_text(".page-sheet"))
        # a Steam que mudou o acesso aparece na Biblioteca
        self.f.changed.add("steam")
        S.store_sync("steam")
        pg = self.open_(1280, "dark")
        self.library(pg)
        self.assertIn("A Steam mudou o acesso", pg.inner_text("#app"))
        # o Jogado sem guardar o que foi concluído
        S.change_settings({"historico": False})
        pg = self.open_()
        self.library(pg)
        pg.click("[data-a=bib-abrir][data-v='coral runner']")
        pg.wait_for_selector(".page-sheet [data-a=bib-mover]")
        self.assertEqual(pg.locator(".page-sheet [data-a=bib-mover]").count(), 2, "sem o Jogado")

    def test_lendo_conferindo_e_os_erros(self):
        """A loja lendo e os preços conferindo (a tela pergunta de 2 em 2 s até acabar), os erros de cada pedido e o
        IsThereAnyDeal na ficha."""
        self.seed()
        S.STORES_JOB["steam"] = True
        S.PRICES_JOB["ativo"] = True
        pg = self.open_()
        self.library(pg)
        self.assertIn("Lendo a Steam", pg.inner_text("#app"))
        self.integrations(pg)
        self.assertIn("Lendo a biblioteca da Steam", pg.inner_text("#store-steam"))
        self.assertIn("Conferindo os preços", pg.inner_text("#precos"))
        self.assertTrue(pg.locator("[data-a=pre-conferir][disabled]").count())
        failures = []

        def one_failure(route):  # a primeira pergunta da volta falha: a próxima volta tenta de novo
            if not failures:
                failures.append(1)
                return route.fulfill(status=502, content_type="application/json", body=json.dumps({"erro": "Sem resposta agora."}))
            return route.continue_()
        pg.route("**/api/lojas", one_failure)
        time.sleep(2.5)
        S.STORES_JOB.clear()
        S.PRICES_JOB["ativo"] = False
        self.view(pg, "#store-steam", "4 jogos e 2 na lista de desejos")
        self.view(pg, "#precos", "Última conferência")
        self.assertTrue(failures)
        pg.unroute("**/api/lojas")
        # os pedidos que falham dizem no aviso
        def failure(route):
            if route.request.method == "POST":
                return route.fulfill(status=502, content_type="application/json", body=json.dumps({"erro": "Falhou agora."}))
            return route.continue_()
        S.save_itad({"chave": F.ITAD_KEY})
        pg = self.open_()
        for r in ("**/api/lojas", "**/api/precos", "**/api/biblioteca"):
            pg.route(r, failure)
        self.integrations(pg)
        for sel in ("[data-a=loja-atualizar]", "[data-a=loja-sair]", "[data-a=itad-apagar]", "[data-a=pre-conferir]"):
            pg.evaluate("document.querySelector('#toast').textContent = ''")
            pg.click(sel)
            self.view(pg, "#toast", "Falhou agora.")
        self.library(pg)
        pg.click("[data-a=bib-abrir][data-v='coral runner']")
        pg.evaluate("document.querySelector('#toast').textContent = ''")  # Sem o aviso do passo de antes
        pg.click(".page-sheet [data-a=bib-mover][data-v=quero]")
        self.view(pg, "#toast", "Falhou agora.")
        pg.wait_for_selector(".page-sheet [data-a=bib-mover][disabled]", state="detached", timeout=8000)  # os botões voltam
        self.errors.clear()

    def test_o_isthereanydeal_e_cada_parte_sozinha(self):
        self.seed(free_of_charge=False)
        S.save_itad({"chave": F.ITAD_KEY})
        p = S.prices_read()
        p["jogos"] = {}
        S._write_json(S.PRICES_FILE, p)
        pg = self.open_()
        pg.click(f"[data-a=abrir][data-id={self.tower3}]")
        self.view(pg, ".page-sheet", "Sem preço. Vem na próxima conferência.")
        self.assertIn("IsThereAnyDeal", pg.inner_text(".page-sheet"))
        S.prices_check()
        pg = self.open_(1280, "light")
        pg.click(f"#app [data-a=abrir][data-id={self.tower3}]")
        self.view(pg, ".page-sheet", "Sem oferta")
        self.assertNotIn("Menor de todos", pg.inner_text(".page-sheet"))
        self.assertEqual(pg.locator("#gratis-epic").count(), 0, "só o Menor preço ligado")
        self.view(pg, "#promocao", "R$ 18,00 na Loja Sol (−77%)")
        # o link da oferta, com o & dele
        F.ITAD_PRICES["itad-torre3"]["current"] = dict(F.ITAD_PRICES["itad-ilha"]["current"], url="https://itad.example/torre?loja=1&oferta=2")
        self.addCleanup(F.ITAD_PRICES["itad-torre3"].__setitem__, "current", None)
        p = S.prices_read()
        p["jogos"] = {}
        S._write_json(S.PRICES_FILE, p)
        S.prices_check()
        pg = self.open_(1280, "light")
        pg.click(f"#app [data-a=abrir][data-id={self.tower3}] >> nth=0")
        pg.wait_for_selector(".page-sheet .where-to a")
        self.assertEqual(pg.get_attribute(".page-sheet .where-to a", "href"), "https://itad.example/torre?loja=1&oferta=2")
        # a CheapShark que mudou: o erro no cartão
        S.save_itad({"chave": ""})
        self.f.changed.add("cheapshark")
        S.prices_check()
        pg = self.open_()
        self.integrations(pg)
        self.view(pg, "#precos", "A CheapShark mudou o acesso")
        # só o Grátis na Epic: sem o Em promoção; a lista de desejos com o preço da Steam
        S.change_settings({"precos": False, "gratis": True})
        self.wait(lambda: S.prices_read()["gratis"].get("em"), "o Grátis na Epic lido")
        pg = self.open_()
        pg.wait_for_selector("#gratis-epic")
        self.assertEqual(pg.locator("#promocao").count(), 0)
        real = S.library_state

        def another(d=None):
            b = real(d)
            b["jogos"][0].update(min=30)
            b["desejos"] += [{"k": "d:dado", "nome": "Dado de Graça", "appid": 1, "preco": None, "gratis": True, "tid": "", "sit": ""},
                             {"k": "d:sem", "nome": "Sem Preço Nenhum", "appid": 2, "preco": None, "gratis": False, "tid": "", "sit": ""}]
            return b
        with mock.patch.object(S, "library_state", side_effect=another):
            self.library(pg)
            txt = pg.inner_text("#app").replace("\xa0", " ")
            for x in ("30 min", "R$ 19,99 na Steam (−75%)", "R$ 59,90 na Steam", "Grátis", "Sem preço"):
                self.assertIn(x, txt)
            pg.click("[data-a=bib-abrir][data-v='d:ilha dos ventos']")
            self.view(pg, ".page-sheet", "R$ 19,99 na Steam")
        with mock.patch.object(S, "library_state", side_effect=lambda d=None: dict(real(d), jogos=[], desejos=[])):
            pg = self.open_()
            self.more(pg)
            pg.click("[data-a=ir-biblioteca]")
            self.view(pg, "#bib-jogos", "Nenhum jogo nas lojas conectadas.")
            self.assertEqual(pg.locator("#bib-desejos").count(), 0)

    def test_os_precos_que_nao_carregam(self):
        self.seed()
        pg = self.nav.new_page(viewport={"width": 390, "height": 800}, color_scheme="dark")
        self.addCleanup(pg.close)
        pg.route("**/api/precos", lambda r: r.fulfill(status=502, content_type="application/json", body=json.dumps({"erro": "Sem resposta."})))
        pg.goto(self.base + "/")
        pg.wait_for_selector("#app .card")
        time.sleep(0.5)
        self.assertEqual(pg.locator("#gratis-epic, #promocao").count(), 0, "sem os preços, o Agora segue")

    def test_epic_e_gog_pelo_site_da_loja(self):
        """O Entrar na X abre a página da loja numa aba nova (a senha fica lá); colar o que ela mostrou conecta."""
        pg = self.open_(1280, "light")
        pg.context.route("https://www.epicgames.com/**", lambda r: r.fulfill(status=200, content_type="text/html", body="<p>Epic</p>"))
        pg.context.route("https://auth.gog.com/**", lambda r: r.fulfill(status=200, content_type="text/html", body="<p>GOG</p>"))
        self.integrations(pg)
        pg.click("[data-a=aj][data-k=loja_epic]")
        pg.wait_for_selector("#f-epic-codigo")
        self.assertIn("copie tudo o que aparecer na página e cole aqui", pg.inner_text("#store-epic"), "0.74.0: sem o nome do código, que ninguém procura")
        with pg.context.expect_page() as new_one:
            pg.click("[data-a=loja-entrar][data-v=epic]")
        tab = new_one.value
        tab.wait_for_url("https://www.epicgames.com/id/login**", timeout=8000)
        tab.close()
        self.default_value(pg, "Epic sem conectar")
        pg.fill("#f-epic-codigo", "nada")
        pg.click("[data-a=loja-conectar][data-v=epic]")
        self.view(pg, "#toast", "Cole o texto inteiro que a página da Epic mostrou.")
        pg.fill("#f-epic-codigo", '{"redirectUrl":"https://localhost/","authorizationCode":"%s","sid":null}' % F.EPIC_CODE)
        pg.press("#f-epic-codigo", "Enter")
        pg.wait_for_selector("#store-epic [data-a=loja-sair]")
        self.view(pg, "#store-epic", "Conectada como AnaJoga")
        self.view(pg, "#store-epic", "2 jogos")
        self.assertNotIn(F.EPIC_CODE, pg.content())
        # a GOG: o endereço do fim
        pg.click("[data-a=aj][data-k=loja_gog]")
        pg.wait_for_selector("#f-gog-codigo")
        pg.route("**/api/lojas", lambda r: r.fulfill(status=502, content_type="application/json", body=json.dumps({"erro": "Sem resposta agora."}))
                 if r.request.method == "POST" and "entrar" in (r.request.post_data or "") else r.continue_())
        with pg.context.expect_page() as new_one:
            pg.click("[data-a=loja-entrar][data-v=gog]")
        self.view(pg, "#toast", "Sem resposta agora.")
        for _ in range(100):  # o wait_for_timeout deixa o Playwright receber o fechamento
            if new_one.value.is_closed():
                break
            pg.wait_for_timeout(50)
        self.assertTrue(new_one.value.is_closed(), "a aba fechada no erro")
        pg.unroute("**/api/lojas")
        pg.fill("#f-gog-codigo", f"https://embed.gog.com/on_login_success?origin=client&code={F.GOG_CODE}")
        pg.click("[data-a=loja-conectar][data-v=gog]")
        pg.wait_for_selector("#store-gog [data-a=loja-sair]")
        self.view(pg, "#store-gog", "Conectada como ana_gog")
        self.default_value(pg, "Epic e GOG conectadas")
        self.no_threads(10 ** 6)
        self.library(pg)
        self.view(pg, "#bib-jogos", "Ventos de Sal")
        self.assertIn("Epic", pg.inner_text("#bib-jogos"))
        self.errors.clear()

    def test_xbox_e_amazon_pelo_endereco_do_fim(self):
        """O Xbox e a Amazon, como a GOG: entrar no site e colar o endereço do fim."""
        pg = self.open_()
        pg.context.route("https://login.live.com/**", lambda r: r.fulfill(status=200, content_type="text/html", body="<p>Microsoft</p>"))
        pg.context.route("https://www.amazon.com/**", lambda r: r.fulfill(status=200, content_type="text/html", body="<p>Amazon</p>"))
        self.integrations(pg)
        pg.click("[data-a=aj][data-k=loja_xbox]")
        pg.wait_for_selector("#f-xbox-codigo")
        self.assertIn("oauth20_desktop.srf", pg.inner_text("#store-xbox"))
        pg.fill("#f-xbox-codigo", f"https://login.live.com/oauth20_desktop.srf?code={F.XBOX_CODE}&lc=1046")
        pg.click("[data-a=loja-conectar][data-v=xbox]")
        pg.wait_for_selector("#store-xbox [data-a=loja-sair]")
        self.view(pg, "#store-xbox", "Conectada como AnaJogaXbox")
        self.view(pg, "#store-xbox", "2 jogos")
        pg.click("[data-a=aj][data-k=loja_amazon]")
        pg.wait_for_selector("#f-amazon-codigo")
        with pg.context.expect_page() as new_one:
            pg.click("[data-a=loja-entrar][data-v=amazon]")
        new_one.value.wait_for_url("https://www.amazon.com/ap/signin**", timeout=8000)
        new_one.value.close()
        self.default_value(pg, "Amazon sem conectar")
        pg.fill("#f-amazon-codigo", f"https://www.amazon.com/?openid.oa2.authorization_code={F.AMAZON_CODE}")
        pg.press("#f-amazon-codigo", "Enter")
        pg.wait_for_selector("#store-amazon [data-a=loja-sair]")
        self.view(pg, "#store-amazon", "Conectada como Ana")
        self.default_value(pg, "Xbox e Amazon conectados")
        self.no_threads(10 ** 6)
        self.library(pg)
        self.view(pg, "#bib-jogos", "Lago Sereno")
        self.assertIn("Torre do Relógio 3", pg.inner_text("#bib-jogos"))
        self.errors.clear()

    def test_ea_e_ubisoft(self):
        """A EA pelo texto do acesso; a Ubisoft pelo e-mail e a senha (o campo de senha, que some depois) e o código de 2 etapas, no segundo
        Conectar."""
        self.f.ubi_2fa = True
        pg = self.open_(1280, "dark")
        pg.context.route("https://accounts.ea.com/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
        self.integrations(pg)
        pg.click("[data-a=aj][data-k=loja_ea]")
        pg.wait_for_selector("#f-ea-codigo")
        self.assertIn("Pegar o acesso da EA", pg.inner_text("#store-ea"))
        pg.fill("#f-ea-codigo", '{"access_token":"%s","token_type":"Bearer"}' % F.EA_TOKEN)
        pg.click("[data-a=loja-conectar][data-v=ea]")
        pg.wait_for_selector("#store-ea [data-a=loja-sair]")
        self.view(pg, "#store-ea", "Conectada como AnaEA")
        pg.click("[data-a=aj][data-k=loja_ubisoft]")
        pg.wait_for_selector("#f-ubisoft-senha")
        self.assertEqual(pg.get_attribute("#f-ubisoft-senha", "type"), "password")
        self.assertEqual(pg.locator("#store-ubisoft [data-a=loja-entrar]").count(), 0, "a Ubisoft não tem página para entrar")
        self.default_value(pg, "Ubisoft sem conectar")
        pg.fill("#f-ubisoft-email", F.UBI_EMAIL)
        pg.fill("#f-ubisoft-senha", F.UBI_PASSWORD)
        pg.click("[data-a=loja-conectar][data-v=ubisoft]")
        self.view(pg, "#toast", "código de 2 etapas")
        pg.fill("#f-ubisoft-codigo2", F.UBI_CODE)
        pg.click("[data-a=loja-conectar][data-v=ubisoft]")
        pg.wait_for_selector("#store-ubisoft [data-a=loja-sair]")
        self.view(pg, "#store-ubisoft", "Conectada como AnaUbi")
        self.assertEqual(pg.locator("#f-ubisoft-senha").count(), 0, "conectada, o campo da senha some")
        self.assertNotIn(F.UBI_PASSWORD, pg.content())
        self.default_value(pg, "EA e Ubisoft conectadas")
        self.no_threads(10 ** 6)
        self.errors.clear()


if __name__ == "__main__":
    unittest.main()
