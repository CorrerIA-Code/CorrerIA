"""Na tela: Chegou em casa, em Configurações › Opções › Avisos: a lista, a janela (a pessoa, o lugar, a hora, os dias e quem recebe), o que falta, o
salvar, o apagar com o Desfazer e quem não administra. Casa inventada (Ana, Beto, Davi, Carla e a Escola); CORRERIA_PRINTS=<pasta> guarda as
fotos."""
import unittest
import unittest.mock as mock

from tests.base import FakeApp, no_site
from tests.test_screen_last_backup import SCREEN_LIST, HomeUpToDate, S

HOME = {"gente": [["person.ana", "Ana", "home", 0, ["device_tracker.celular_ana"]], ["person.beto", "Beto", "not_home", 0, ["device_tracker.celular_beto"]],
                  ["person.davi", "Davi", "Escola", 0, ["device_tracker.celular_davi"]], ["person.carla", "Carla", "unknown", 0, []]],
        "lugares": [["zone.home", "Casa", ["person.ana"]], ["zone.escola", "Escola", ["person.davi"]], ["zone.trabalho", "Trabalho da Ana", []]]}
DAVI = {"id": "aaaa0001", "pessoa": "person.davi", "lugar": "zone.home", "ate": "12:40", "dias": [0, 1, 2, 3, 4], "para": ["person.ana"], "descansa": True}


class Arrived(HomeUpToDate):
    FOLKS = {"pessoas": [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True, "cor": "azul"}, {"id": "person.beto", "nome": "Beto", "celular": False, "eu": False},
                         {"id": "person.davi", "nome": "Davi", "celular": True, "eu": False, "cor": "verde"}, {"id": "person.carla", "nome": "Carla", "celular": False, "eu": False}]}
    CASH, KEY, JAN = "#arrival-notice", '#avisos [data-a="aviso-chegada"]', "#window .window"

    def setUp(self):
        super().setUp()
        self.testes, self.home_now = [], HOME
        for name, v in (("people_of_notice", lambda u: self.FOLKS), ("TOKEN", ""), ("_home_folks", self.folks), ("testar_chegadas", lambda u: self.testes.append(u) or {"ok": True, "celulares": 1})):
            p = mock.patch.object(S, name, v)
            p.start()
            self.addCleanup(p.stop)

    def folks(self):
        if not self.home_now:
            raise ValueError("O Home Assistant não respondeu. Espere um pouco e tente de novo.")
        return S.arrival_rules.folks(self.home_now)

    def stashes(self, on, *xs):
        S.write_config(dict(S.load_config(), chegada_on=on, chegadas=list(xs)))

    def cronologia(self):
        a = FakeApp("CronologIA", [{"nome": "agenda", "titulo": "Agenda", "descricao": "A agenda", "entrada": {"type": "object"}, "grava": False, "apaga": False}])
        self.addCleanup(a.close)
        a.publish(S.SHARE_DIR, "cronologia")

    def options(self):
        self.pg.evaluate("() => { const C = CORRERIA_TESTE; history.pushState({ tela: 'opcoes' }, ''); C.S.tela = 'opcoes'; C.S.aba = 'opcoes'; C.S.chegPedido = false; C.render(); }")

    def scrolls(self, sel):
        self.pg.wait_for_function("s => { const e = document.querySelector(s); if (e) e.scrollIntoView({ block: 'center' }); return !!e; }", arg=sel)
        self.pg.wait_for_timeout(350)

    def holds(self, route):
        """Segura os pedidos desta rota até o window.__go()."""
        self.pg.evaluate("""route => { const real = window.fetch, held = window.__held = [];
          window.__go = () => { held.forEach(go => go()); };
          window.fetch = (u, o) => (String(u).endsWith(route) ? new Promise(ok => held.push(() => ok(real(u, o)))) : real(u, o)); }""", route)

    def new_one(self, person, until):
        self.scrolls(f'{self.CASH} [data-a="chegada-nova"]')
        self.pg.click(f'{self.CASH} [data-a="chegada-nova"]')
        self.pg.click(f'{self.JAN} [data-a="chg-pessoa"] >> text={person}')
        self.pg.fill("#arrival-until", until)

    def marked_items(self, which, role="aria-checked"):
        return self.pg.locator(f'{self.JAN} [data-a="{which}"][{role}="true"]').evaluate_all("b => b.map(x => x.innerText.trim())")

    def open_fields(self):
        """Os campos da janela abertos (no celular, cada um dobra pelo nome)."""
        self.pg.evaluate("() => document.querySelectorAll('#window .form-field.is-closed > .fold-field, #window .fold-field[aria-expanded=\"false\"]').forEach(b => b.click())")
        self.pg.wait_for_timeout(120)

    def test_criar_mudar_e_apagar(self):
        self.cronologia()
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                self.stashes(False)
                self.open_(width=wid, height=alt)
                self.pg.emulate_media(color_scheme=theme_name)
                self.options()
                self.assertEqual(self.pg.get_attribute(self.KEY, "aria-checked"), "false", "de início, desligada")
                self.assertEqual(self.pg.locator(self.CASH).count(), 0)
                self.pg.click(self.KEY)
                self.notice("Chegou em casa: ligado")
                self.sees(self.CASH, "Nenhuma chegada.")
                self.pg.click(f'{self.CASH} [data-a="chegada-nova"]')
                self.pg.wait_for_selector(f'{self.JAN} [data-a="chg-pessoa"]')
                self.open_fields()
                self.assertEqual(self.pg.locator(f'{self.JAN} [data-a="chg-pessoa"]').all_inner_texts(), ["Ana", "Beto", "Davi"])
                self.sees(self.JAN, "Carla: sem localização. Ligue o celular à pessoa no Home Assistant.")
                self.assertEqual((self.marked_items("chg-pessoa"), self.marked_items("chg-lugar"), self.marked_items("chg-dia", "aria-pressed"), self.marked_items("chg-quem", "aria-pressed")),
                                 ([], ["Em casa"], ["Seg", "Ter", "Qua", "Qui", "Sex"], ["Ana"]))
                for b in ("chg-pessoa", "chg-lugar", "chg-dia", "chg-quem", "chegada-salvar"):
                    self.assertGreaterEqual(self.height(f'{self.JAN} [data-a="{b}"]'), 50, b)
                self.assertEqual(self.pg.locator(f'{self.JAN} [data-a="chg-dia"]').evaluate_all("b => new Set(b.map(x => Math.round(x.getBoundingClientRect().top))).size"), 1, "os 7 dias numa linha")
                self.assertFalse(self.pg.locator(f'{self.JAN} [data-a="chg-dia"]').evaluate_all("b => b.some(x => x.scrollWidth > x.clientWidth)"), "nenhum cortado")
                self.pg.click(f'{self.JAN} [data-a="chegada-salvar"]')
                self.notice("Escolha a pessoa.")
                self.pg.click(f'{self.JAN} [data-a="chg-pessoa"] >> text=Davi')
                self.sees(self.JAN, "O celular de Davi recebe um aviso de que a chegada é acompanhada.")
                self.assertEqual(self.pg.locator(f'{self.JAN} [data-a="chg-quem"]').all_inner_texts(), ["Ana", "Beto", "Carla"], "quem é acompanhado não recebe")
                self.pg.click(f'{self.JAN} [data-a="chegada-salvar"]')
                self.notice("Escreva até que horas, como 12:40.")
                self.pg.click("#arrival-until")
                self.pg.fill("#arrival-until", "1240")
                self.assertEqual(self.pg.input_value("#arrival-until"), "12:40")
                self.pg.click(f'{self.JAN} [data-a="chg-quem"] >> text=Beto')
                self.sees(self.JAN, "Sem celular para Beto: ligue o celular à pessoa no Home Assistant.")
                self.assertEqual(self.pg.input_value("#arrival-until"), "12:40", "a hora escrita fica")
                self.assertEqual(self.pg.evaluate("s => { const j = document.querySelector(s); return j.scrollWidth - j.clientWidth; }", self.JAN), 0)
                self.pg.evaluate("s => { document.querySelector(s).scrollTop = 0; }", self.JAN)
                self.photo(f"189-janela-{wid}")
                self.pg.evaluate("s => { const j = document.querySelector(s); j.scrollTop = j.scrollHeight; }", self.JAN)
                self.photo(f"189-janela-fim-{wid}")
                self.pg.click(f'{self.JAN} [data-a="chegada-salvar"]')
                self.notice("A chegada de Davi avisa")
                self.pg.wait_for_selector(self.JAN, state="detached")
                x = S.load_config()["chegadas"][0]
                self.assertEqual({k: x[k] for k in x if k != "id"}, {k: v for k, v in {**DAVI, "para": ["person.ana", "person.beto"]}.items() if k != "id"})
                self.sees(self.CASH, "Em casa · Até 12:40, de segunda a sexta")
                self.sees(self.CASH, "Avisa Ana e Beto")
                self.sees(self.CASH, "Agora: Escola")
                self.fits()
                self.pg.wait_for_timeout(2600)
                self.scrolls(self.CASH)
                self.photo(f"189-opcoes-{wid}")
                self.pg.click(f'{self.CASH} [data-a="chegada-testar"]')
                self.notice("Aviso enviado para o seu celular.")
                self.pg.click(f'{self.CASH} [data-a="chegada-editar"]')
                self.pg.wait_for_selector(f'{self.JAN} [data-a="chegada-apagar"]')
                self.open_fields()
                self.pg.click(f'{self.JAN} [data-a="chg-dia"] >> text=Sáb')
                self.pg.click(f'{self.JAN} [data-a="chg-descansa"]')
                self.pg.click(f'{self.JAN} [data-a="janela-fechar"]')
                self.pg.wait_for_selector("#leave")
                self.pg.click('[data-a="sair-salvar"]')
                self.notice("Chegada salva")
                x = S.load_config()["chegadas"][0]
                self.assertEqual((x["dias"], x["descansa"]), ([0, 1, 2, 3, 4, 5], False))
                self.pg.click(f'{self.CASH} [data-a="chegada-editar"]')
                self.pg.click(f'{self.JAN} [data-a="chegada-apagar"]')
                self.notice("Chegada de Davi apagada")
                self.sees(self.CASH, "Nenhuma chegada.")
                self.pg.click("#toast .toast-a")
                self.notice("De volta")
                self.assertEqual(S.load_config()["chegadas"], [x])
                self.pg.click(self.KEY)
                self.notice("Chegou em casa: desligado")
                self.assertEqual((S.load_config()["chegada_on"], S.load_config()["chegadas"]), (False, [x]), "desligar não apaga")
        self.assertEqual(len(self.testes), len(SCREEN_LIST))

    def test_dois_toques_criam_uma_so(self):
        self.stashes(True)
        self.open_()
        self.options()
        self.new_one("Davi", "7:45")
        self.pg.evaluate("""() => [1, 2].forEach(() => document.querySelector('#window [data-a="chegada-salvar"]').click())""")
        self.notice("A chegada de Davi avisa")
        self.pg.wait_for_timeout(500)
        self.assertEqual([x["pessoa"] for x in S.load_config()["chegadas"]], ["person.davi"])

    def test_fechada_enquanto_salvava(self):
        """A resposta da janela que se fechou apagava e fechava a chegada seguinte, já meio escrita."""
        self.stashes(True)
        self.open_()
        self.options()
        self.new_one("Davi", "7:45")
        self.holds("chegadas/salvar")
        self.pg.click(f'{self.JAN} [data-a="chegada-salvar"]')
        self.pg.click(f'{self.JAN} [data-a="janela-fechar"]')
        self.pg.click('[data-a="sair-descartar"]')
        self.pg.wait_for_selector(self.JAN, state="detached")
        self.new_one("Beto", "10:15")
        self.pg.evaluate("() => { window.__go(); }")
        self.notice("A chegada de Davi avisa")
        self.assertEqual(self.pg.locator("#arrival-until").count() and self.pg.input_value("#arrival-until"), "10:15")

    def test_adicionar_e_abrir_outro_e_descartar(self):
        self.stashes(True)
        self.open_(width=1280, height=900)
        self.options()
        self.pg.click(f'{self.CASH} [data-a="chegada-nova"]')
        self.assertEqual(self.pg.locator('[data-a="chg-descansa"]').count(), 0, "sem o CronologIA, não há agenda para descansar")
        self.pg.click(f'{self.JAN} [data-a="chg-pessoa"] >> text=Davi')
        self.pg.fill("#arrival-until", "7:45")
        self.pg.click(f'{self.JAN} [data-a="chg-lugar"] >> text=Escola')
        self.pg.click(f'{self.JAN} [data-a="chegada-outro"]')
        self.notice("Adicionado. Pode adicionar o próximo.")
        self.assertEqual((self.marked_items("chg-pessoa"), self.marked_items("chg-lugar"), self.pg.input_value("#arrival-until")), ([], ["Escola"], "07:45"))
        for d in ("Seg", "Ter", "Qua", "Qui", "Sex"):
            self.pg.click(f'{self.JAN} [data-a="chg-dia"] >> text={d}')
        self.pg.click(f'{self.JAN} [data-a="chg-pessoa"] >> text=Beto')
        self.pg.click(f'{self.JAN} [data-a="chegada-salvar"]')
        self.notice("Escolha ao menos um dia.")
        self.pg.click(f'{self.JAN} [data-a="chg-dia"] >> text=Dom')
        self.pg.click(f'{self.JAN} [data-a="chg-quem"] >> text=Ana')
        self.pg.click(f'{self.JAN} [data-a="chegada-salvar"]')
        self.notice("Escolha quem recebe o aviso.")
        self.pg.click(f'{self.JAN} [data-a="janela-fechar"]')
        self.pg.click('[data-a="sair-descartar"]')
        self.pg.wait_for_selector(self.JAN, state="detached")
        self.assertEqual([(x["pessoa"], x["ate"], x["lugar"]) for x in S.load_config()["chegadas"]], [("person.davi", "07:45", "zone.escola")])
        self.contrast(f"{self.CASH} .zips b", f"{self.CASH} .zips small")
        self.pg.click(f'{self.CASH} [data-a="chegada-nova"]')
        self.pg.click(f'{self.JAN} [data-a="janela-fechar"]')
        self.pg.wait_for_selector(self.JAN, state="detached")  # sem mudança, fecha sem perguntar
        with mock.patch.object(S, "arrivals_post", side_effect=ValueError("O disco encheu.")):
            self.pg.click(self.KEY)
            self.notice("O disco encheu.")

    def test_no_site_a_localizacao_vem_do_aplicativo(self):
        HOW = "No celular Android, no aplicativo CorrerIA, abra A sua conta › Este celular › Escolher o que os módulos usam e ligue Localização."
        self.stashes(True, DAVI, {**DAVI, "id": "aaaa0002", "pessoa": "person.carla"})
        self.open_(width=320, height=700)
        self.options()
        self.sees(self.CASH, "Carla: o CorrerIA não vê a localização.")
        no_site(self.pg)
        self.sees(self.CASH, f"Carla: o CorrerIA não vê a localização. {HOW}")
        self.pg.click(f'{self.CASH} [data-a="chegada-nova"]')
        self.pg.wait_for_selector(f'{self.JAN} [data-a="chg-pessoa"]')
        self.open_fields()
        self.sees(self.JAN, f"Carla: sem localização. {HOW}")
        self.sees(self.JAN, "Para pôr a escola ou o trabalho, crie o lugar em Administrar o site › Lugares e tempo.")
        self.assertNotIn("Home Assistant", self.pg.inner_text(self.CASH) + self.pg.inner_text(self.JAN))

    def test_sem_localizacao_sem_resposta_e_quem_nao_administra(self):
        self.stashes(True, DAVI, {**DAVI, "id": "aaaa0002", "pessoa": "person.carla"})
        self.home_now = None
        self.open_()
        self.options()
        self.sees(self.CASH, "O Home Assistant não respondeu.")
        self.home_now = HOME
        self.pg.click(f'{self.CASH} [data-a="de-novo"]')
        self.sees(self.CASH, "Carla: o CorrerIA não vê a localização. Ligue-a no app do Home Assistant, no celular de cada um.")
        self.contrast(f"{self.CASH} .arrival-now.error")
        home = "<!doctype html><home-assistant></home-assistant><iframe id='app' style='width:380px;height:800px;border:0' src='/'></iframe><script>document.querySelector('home-assistant').hass = { user: { is_admin: false } };</script>"
        self.pg.route("**/casa-falsa.html", lambda r: r.fulfill(content_type="text/html", body=home))
        self.pg.goto(self.url + "/casa-falsa.html")
        q = self.pg.frame_locator("#app")
        q.locator("#ch-txt").wait_for()
        self.pg.evaluate("() => { const C = document.querySelector('#app').contentWindow.CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'opcoes'; C.render(); }")
        q.locator(f"{self.CASH} li").first.wait_for()
        self.assertEqual([q.locator(f'[data-a="{a}"]').count() for a in ("aviso-chegada", "chegada-editar", "chegada-nova", "chegada-testar")], [0, 0, 0, 1])
        self.assertIn("Quem administra escolhe quem é acompanhado.", q.locator("#avisos").inner_text())


if __name__ == "__main__":
    unittest.main()
