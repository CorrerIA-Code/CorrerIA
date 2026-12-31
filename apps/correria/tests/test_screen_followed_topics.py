"""CorrerIA na tela: os assuntos acompanhados: o cartão das Configurações, a janela com os sites de preferência, a lista com o que saiu de novo, o Gostei, o Buscar agora, o
Pausar, o que uma IA conectada pediu e o Apagar com o Desfazer. A IA e as páginas são de mentira; CORRERIA_PRINTS=<pasta> guarda as fotos."""
import json
import time
import unittest
import unittest.mock as mock

from tests.test_screen_last_backup import SCREEN_LIST
from tests.test_screen_states import S
from tests.test_screen_tracking import ScreenBase
from ai import web_research as R
from services import followed_topics as F
from services import topic_rules as W

ZERO, CITY, LAMBDA = "https://www.moddb.com/mods/entropy-zero-3", "https://www.nexusmods.com/halflife2/mods/1700", "https://jogos.exemplo.com/projeto-lambda"
MODS = "mods novos de Half-Life 2"


class FromScreen(ScreenBase):
    def setUp(self):
        super().setUp()
        self.finds, self.wrong = [("Entropy: Zero 3", ZERO), ("City 17: Os Últimos Dias", CITY)], None
        self.addCleanup(S._remove_datum, S.TOPICS_FILE)
        for target, name, value in ((S.TOPICS, "research", self.research), (R, "write", lambda prompt: json.dumps({"endereco": "nexusmods.com" if "«nexus»" in prompt else ""})), (F, "MANUAL_GAP", 0)):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)

    def research(self, _ask, _subject, sites, _since):
        if self.wrong:
            raise self.wrong
        mine = [(n, link) for n, link in self.finds if not sites or any(W.is_from(link, s) for s in sites)]
        return {"text": json.dumps({"novidades": [{"nome": n, "porque": "Campanha nova, com fases abertas.", "link": link, "quando": ""} for n, link in mine]}), "pages": [link for _, link in mine], "cited": []}

    def on(self):
        S._remove_datum(S.TOPICS_FILE)
        S.TOPICS.turn_on(True)

    def add(self, subject=MODS, **more):
        topic = S.TOPICS.add({"assunto": subject, "recebe": ["person.ana"], **more})
        S.TOPICS.round()
        return topic["id"]

    def list(self, wid=390, alt=844, theme_name="dark"):
        self.open_(width=wid, height=alt)
        self.pg.emulate_media(color_scheme=theme_name)
        self.touch("tp-open")
        self.pg.wait_for_function("() => CORRERIA_TESTE.S.topics && CORRERIA_TESTE.S.tela === 'assuntos'")


class TheCard(FromScreen):
    def test_from_off_to_on(self):
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                S._remove_datum(S.TOPICS_FILE)
                self.open_(width=wid, height=alt)
                self.pg.emulate_media(color_scheme=theme_name)
                self.pg.evaluate("CORRERIA_TESTE.S.tela = 'mais'; CORRERIA_TESTE.render()")
                self.assertEqual(self.pg.locator('[data-a="tp-open"]').count(), 0, "desligado, some do Mais")
                self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'apps'; C.render(); }")
                self.pg.wait_for_selector("#follow-topics")
                self.assertEqual(self.pg.get_attribute('[data-a="tp-on"]', "aria-checked"), "false", "desligado de início")
                self.pg.click('[data-a="tp-on"]')
                self.toast("Acompanhar assuntos ligado")
                self.says("#follow-topics", "Avisar o que saiu de novo", "A lista fica em Mais › Assuntos acompanhados.")
                self.fits()
                self.shot("#follow-topics", f"topics-card-{wid}")
                self.pg.evaluate("CORRERIA_TESTE.S.tela = 'mais'; CORRERIA_TESTE.render()")
                self.pg.click('.more-list [data-a="tp-open"]')
                self.says("#app", "Nenhum assunto acompanhado. Toque em Acompanhar assunto e escreva o primeiro.")
                self.pg.evaluate("CORRERIA_TESTE.S.e.ia_on = false; CORRERIA_TESTE.S.tela = 'mais'; CORRERIA_TESTE.render()")
                self.assertEqual(self.pg.locator('[data-a="tp-open"]').count(), 0, "sem a IA, some também")

    def test_nobody_searches(self):
        self.on()
        with mock.patch.object(R, "who_searches", lambda *_: ""):
            self.list()
            self.says("#tp-notice", "Nenhuma IA daqui pesquisa na internet.", "Mais › Configurações › Integrações")


class TheWindow(FromScreen):
    def test_add_one_and_another(self):
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                self.on()
                self.list(wid, alt, theme_name)
                self.pg.click('[data-a="tp-new"]')
                self.pg.wait_for_selector("#tp-subject")
                self.heights("#tp-subject", "#tp-site", '[data-a="tp-site-add"]', '[data-a="tp-every"]', '[data-a="tp-weekday"]', "#tp-hour", '[data-a="tp-save"]', '[data-a="tp-save-more"]')
                self.fits()
                self.photo(f"topic-window-{wid}")
                self.pg.click('[data-a="tp-save"]')
                self.toast("Escreva o assunto.")
                self.assertEqual(self.pg.get_attribute("#tp-subject", "aria-invalid"), "true")
                self.pg.fill("#tp-subject", MODS)
                self.pg.fill("#tp-want", "no máximo 3")
                self.pg.fill("#tp-site", "nexus")
                self.pg.press("#tp-site", "Enter")
                self.pg.wait_for_function("(document.querySelector('#tp-addr-0') || {}).value === 'nexusmods.com'")
                self.says("#tp-sites", "Confira se este é o endereço de «nexus».", "São duas buscas de cada vez")
                self.pg.fill("#tp-site", "https://www.moddb.com/mods")
                self.pg.click('[data-a="tp-site-add"]')
                self.pg.wait_for_function("(document.querySelector('#tp-addr-1') || {}).value === 'moddb.com'")
                self.pg.fill("#tp-site", "blog do vizinho")
                self.pg.click('[data-a="tp-site-add"]')
                self.says("#tp-sites", "Não achei o endereço de «blog do vizinho». Escreva aqui em cima.")
                self.pg.click('[data-a="tp-save"]')
                self.toast("Falta o endereço de «blog do vizinho».")
                self.pg.click('[data-a="tp-site-remove"][data-v="2"]')
                self.pg.click('[data-a="tp-weekday"][data-v="5"]')
                self.pg.evaluate("v => { const b = document.createElement('button'); b.dataset.a = 'tp-person'; b.dataset.v = v; document.body.appendChild(b); b.click(); b.remove(); }", "person.ana")
                self.pg.wait_for_function("(CORRERIA_TESTE.S.topic.recebe || []).includes('person.ana')")
                self.pg.click('[data-a="tp-save-more"]')
                self.toast("Adicionado. Pode adicionar o próximo.")
                self.pg.wait_for_function("document.querySelector('#tp-subject').value === ''")
                self.assertEqual((self.pg.get_attribute('[data-a="tp-weekday"][data-v="5"]', "aria-pressed"), self.pg.locator("#tp-addr-0").count()), ("true", 0), "o dia continua, os sites não")
                self.pg.fill("#tp-subject", "livros da autora")
                self.pg.click('[data-a="tp-every"][data-v="other"]')
                self.pg.fill("#tp-days", "3")
                self.pg.wait_for_selector("#tp-weekday", state="detached")
                self.pg.click('[data-a="tp-save"]')
                self.pg.wait_for_selector("#window", state="detached")
                self.says("#tp-novas", "Mods novos de Half-Life 2", "2 novidades desde", "A cada 15 dias, sábado às 09:00", "Livros da autora", "A cada 3 dias, às 09:00")
                first = S.TOPICS.items()[0]
                self.assertEqual(([s["endereco"] for s in first["sites"]], first["interessa"], first["recebe"]), (["nexusmods.com", "moddb.com"], "no máximo 3", ["person.ana"]))

    def test_save_twice_while_the_site_is_searched(self):
        """Com um site escrito e não adicionado, o Adicionar procura o endereço antes; o segundo toque salvava de novo, e a tela dizia que o assunto já existia."""
        self.on()
        self.list()
        self.pg.click('[data-a="tp-new"]')
        self.pg.wait_for_selector("#tp-subject")
        self.pg.fill("#tp-subject", MODS)
        self.pg.fill("#tp-site", "nexus")
        release = self.hold("assuntos/site")
        self.pg.evaluate("""() => {
          window.__said = []; const box = document.querySelector('#toast'); new MutationObserver(() => window.__said.push(box.textContent.trim())).observe(box, { childList: true, subtree: true }); }""")
        self.pg.click('[data-a="tp-save"]')
        self.pg.wait_for_function("window.__held.length > 0")
        self.pg.click('[data-a="tp-save"]')
        release()
        self.pg.wait_for_selector("#window", state="detached")
        self.pg.wait_for_timeout(500)
        self.assertEqual([[s["endereco"] for s in t["sites"]] for t in S.TOPICS.items()], [["nexusmods.com"]])
        self.assertEqual(self.pg.evaluate("[...new Set(window.__said.filter(Boolean))]"), ["Adicionado. A primeira busca começou."])

    def test_discarded_while_the_site_is_searched(self):
        """Fechada a janela com Descartar enquanto o endereço do site era procurado, o assunto entrava na lista assim mesmo."""
        self.on()
        self.list()
        self.pg.click('[data-a="tp-new"]')
        self.pg.fill("#tp-subject", MODS)
        self.pg.fill("#tp-site", "nexus")
        release = self.hold("assuntos/site")
        self.pg.click('[data-a="tp-save"]')
        self.pg.click('#window [data-a="janela-fechar"]')
        self.pg.click('[data-a="sair-descartar"]')
        self.pg.wait_for_selector("#window", state="detached")
        release()
        self.pg.wait_for_timeout(600)
        self.assertEqual(S.TOPICS.items(), [])

    def test_edit_and_the_question_before_leaving(self):
        self.on()
        self.add(sites=[{"nome": "moddb", "endereco": "moddb.com"}])
        self.list()
        self.pg.click('[data-a="tp-edit"]')
        self.pg.wait_for_selector("#tp-subject")
        self.pg.click('#window [data-a="janela-fechar"]')
        self.pg.wait_for_selector("#window", state="detached")
        self.pg.click('[data-a="tp-edit"]')
        self.pg.fill("#tp-want", "só os que já dá para baixar")
        self.pg.click('#window [data-a="janela-fechar"]')
        self.says("#leave", "Salvar as mudanças?")
        self.pg.click('[data-a="sair-salvar"]')
        self.toast("Assunto salvo")
        self.assertEqual(S.TOPICS.items()[0]["interessa"], "só os que já dá para baixar")


class TheList(FromScreen):
    def test_every_group(self):
        self.on()
        self.add(sites=[{"nome": "nexus", "endereco": "nexusmods.com"}])
        self.finds, before = [], self.finds
        self.add("autores que não lançam nada há muito tempo no Brasil")
        self.wrong = F.SearchFailed("A IA está fora do ar.")
        broken = self.add("concursos da cidade")
        S.TOPICS.search(broken, by_hand=True)
        S.TOPICS.pause(self.add("bandas de garagem"), True)
        S.TOPICS.add({"assunto": "promoções de passagem"}, asked_by="Claude")
        self.finds, self.wrong = [*before, ("Projeto Lambda", LAMBDA)], None
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                self.list(wid, alt, theme_name)
                self.says("#tp-novas", "2 novidades desde", "City 17: Os Últimos Dias", "Campanha nova, com fases abertas.", "nexusmods.com", "Gostei", "Não me interessa")
                self.assertEqual(self.pg.get_attribute("#tp-novas .tp-news > a", "href"), CITY, "o site de preferência vem primeiro")
                self.says("#tp-nada", "Nada de novo desde")
                self.says("#tp-erro", "A IA está fora do ar.")
                self.says("#tp-pausado", "Pausados (1)")
                self.says("#tp-espera", "Pedido pelo Claude. Confira antes de acompanhar.", "Acompanhar")
                self.fits()
                self.photo(f"topics-{wid}")

    def test_what_each_button_does(self):
        self.on()
        self.add()
        self.list()
        self.pg.click('[data-taste="gostei"]')
        self.pg.wait_for_selector('[data-taste="gostei"][aria-pressed="true"]')
        self.pg.click('[data-taste="gostei"]')
        self.pg.wait_for_selector('.tp-news:first-child [data-taste="gostei"][aria-pressed="false"]')
        self.finds.append(("Projeto Lambda", LAMBDA))
        later = mock.patch.object(S.TOPICS, "now", lambda: time.time() + 120)  # numa máquina rápida, as duas buscas teriam o mesmo segundo
        later.start()
        self.addCleanup(later.stop)
        self.pg.click('[data-a="tp-search"]')
        self.says("#tp-novas", "1 novidade desde", "Projeto Lambda", "Das outras buscas (2)")
        self.pg.click('[data-a="tp-pause"]')
        self.toast("Assunto pausado")
        self.pg.click("#tp-pausado > details > summary")
        self.pg.click('#tp-pausado .trk-hist .trk-hist > summary')
        self.pg.click('[data-a="tp-pause"]')
        self.toast("Acompanhando de novo")
        self.pg.click('[data-a="tp-delete"]')
        self.toast("Assunto apagado")
        self.assertEqual(S.TOPICS.items(), [])
        self.pg.click("#toast button")
        self.says("#tp-novas", "Mods novos de Half-Life 2")

    def test_what_a_connected_ai_asked_for(self):
        self.on()
        S.TOPICS.add({"assunto": MODS, "interessa": "só os grátis"}, asked_by="Claude")
        self.list()
        self.says("#tp-espera", "só os grátis")
        self.pg.click('[data-a="tp-approve"]')
        self.toast("Acompanhando")
        self.says("#tp-novas", "2 novidades desde")


if __name__ == "__main__":
    unittest.main()
