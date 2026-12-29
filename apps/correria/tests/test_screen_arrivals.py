"""Na tela: Chegou em casa, em Configurações › Opções › Avisos: a lista, a janela (a pessoa, o lugar, a hora, os dias e quem recebe), o que falta, o
salvar, o apagar com o Desfazer e quem não administra. Casa inventada (Ana, Beto, Davi, Carla e a Escola); CORRERIA_PRINTS=<pasta> guarda as
fotos."""
import unittest
import unittest.mock as mock

from tests.base import AppFalso, no_site
from tests.test_screen_last_backup import TELAS, CasaEmDia, S

CASA = {"gente": [["person.ana", "Ana", "home", 0, ["device_tracker.celular_ana"]], ["person.beto", "Beto", "not_home", 0, ["device_tracker.celular_beto"]],
                  ["person.davi", "Davi", "Escola", 0, ["device_tracker.celular_davi"]], ["person.carla", "Carla", "unknown", 0, []]],
        "lugares": [["zone.home", "Casa", ["person.ana"]], ["zone.escola", "Escola", ["person.davi"]], ["zone.trabalho", "Trabalho da Ana", []]]}
DAVI = {"id": "aaaa0001", "pessoa": "person.davi", "lugar": "zone.home", "ate": "12:40", "dias": [0, 1, 2, 3, 4], "para": ["person.ana"], "descansa": True}


class Chegou(CasaEmDia):
    GENTE = {"pessoas": [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True, "cor": "azul"}, {"id": "person.beto", "nome": "Beto", "celular": False, "eu": False},
                         {"id": "person.davi", "nome": "Davi", "celular": True, "eu": False, "cor": "verde"}, {"id": "person.carla", "nome": "Carla", "celular": False, "eu": False}]}
    CAIXA, CHAVE, JAN = "#chegada-aviso", '#avisos [data-a="aviso-chegada"]', "#janela .janela"

    def setUp(self):
        super().setUp()
        self.testes, self.casa_agora = [], CASA
        for nome, v in (("pessoas_do_aviso", lambda u: self.GENTE), ("TOKEN", ""), ("_gente_da_casa", self.gente), ("testar_chegadas", lambda u: self.testes.append(u) or {"ok": True, "celulares": 1})):
            p = mock.patch.object(S, nome, v)
            p.start()
            self.addCleanup(p.stop)

    def gente(self):
        if not self.casa_agora:
            raise ValueError("O Home Assistant não respondeu. Espere um pouco e tente de novo.")
        return S.arrival_rules.gente(self.casa_agora)

    def guarda(self, on, *xs):
        S.gravar_config(dict(S.ler_config(), chegada_on=on, chegadas=list(xs)))

    def cronologia(self):
        a = AppFalso("CronologIA", [{"nome": "agenda", "titulo": "Agenda", "descricao": "A agenda", "entrada": {"type": "object"}, "grava": False, "apaga": False}])
        self.addCleanup(a.fechar)
        a.publicar(S.SHARE_DIR, "cronologia")

    def opcoes(self):
        self.pg.evaluate("() => { const C = CORRERIA_TESTE; history.pushState({ tela: 'opcoes' }, ''); C.S.tela = 'opcoes'; C.S.aba = 'opcoes'; C.S.chegPedido = false; C.render(); }")

    def rola(self, sel):
        self.pg.wait_for_function("s => { const e = document.querySelector(s); if (e) e.scrollIntoView({ block: 'center' }); return !!e; }", arg=sel)
        self.pg.wait_for_timeout(350)

    def marcados(self, qual, papel="aria-checked"):
        return self.pg.locator(f'{self.JAN} [data-a="{qual}"][{papel}="true"]').evaluate_all("b => b.map(x => x.innerText.trim())")

    def abre_campos(self):
        """Os campos da janela abertos (no celular, cada um dobra pelo nome)."""
        self.pg.evaluate("() => document.querySelectorAll('#janela .campo.fechado > .dobra-campo, #janela .dobra-campo[aria-expanded=\"false\"]').forEach(b => b.click())")
        self.pg.wait_for_timeout(120)

    def test_criar_mudar_e_apagar(self):
        self.cronologia()
        for larg, alt, tema in TELAS:
            with self.subTest(largura=larg):
                self.guarda(False)
                self.abrir(largura=larg, altura=alt)
                self.pg.emulate_media(color_scheme=tema)
                self.opcoes()
                self.assertEqual(self.pg.get_attribute(self.CHAVE, "aria-checked"), "false", "de início, desligada")
                self.assertEqual(self.pg.locator(self.CAIXA).count(), 0)
                self.pg.click(self.CHAVE)
                self.aviso("Chegou em casa: ligado")
                self.ve(self.CAIXA, "Nenhuma chegada.")
                self.pg.click(f'{self.CAIXA} [data-a="chegada-nova"]')
                self.pg.wait_for_selector(f'{self.JAN} [data-a="chg-pessoa"]')
                self.abre_campos()
                self.assertEqual(self.pg.locator(f'{self.JAN} [data-a="chg-pessoa"]').all_inner_texts(), ["Ana", "Beto", "Davi"])
                self.ve(self.JAN, "Carla: sem localização. Ligue o celular à pessoa no Home Assistant.")
                self.assertEqual((self.marcados("chg-pessoa"), self.marcados("chg-lugar"), self.marcados("chg-dia", "aria-pressed"), self.marcados("chg-quem", "aria-pressed")),
                                 ([], ["Em casa"], ["Seg", "Ter", "Qua", "Qui", "Sex"], ["Ana"]))
                for b in ("chg-pessoa", "chg-lugar", "chg-dia", "chg-quem", "chegada-salvar"):
                    self.assertGreaterEqual(self.altura(f'{self.JAN} [data-a="{b}"]'), 50, b)
                self.assertEqual(self.pg.locator(f'{self.JAN} [data-a="chg-dia"]').evaluate_all("b => new Set(b.map(x => Math.round(x.getBoundingClientRect().top))).size"), 1, "os 7 dias numa linha")
                self.assertFalse(self.pg.locator(f'{self.JAN} [data-a="chg-dia"]').evaluate_all("b => b.some(x => x.scrollWidth > x.clientWidth)"), "nenhum cortado")
                self.pg.click(f'{self.JAN} [data-a="chegada-salvar"]')
                self.aviso("Escolha a pessoa.")
                self.pg.click(f'{self.JAN} [data-a="chg-pessoa"] >> text=Davi')
                self.ve(self.JAN, "O celular de Davi recebe um aviso de que a chegada é acompanhada.")
                self.assertEqual(self.pg.locator(f'{self.JAN} [data-a="chg-quem"]').all_inner_texts(), ["Ana", "Beto", "Carla"], "quem é acompanhado não recebe")
                self.pg.click(f'{self.JAN} [data-a="chegada-salvar"]')
                self.aviso("Escreva até que horas, como 12:40.")
                self.pg.click("#chg-ate")
                self.pg.fill("#chg-ate", "1240")
                self.assertEqual(self.pg.input_value("#chg-ate"), "12:40")
                self.pg.click(f'{self.JAN} [data-a="chg-quem"] >> text=Beto')
                self.ve(self.JAN, "Sem celular para Beto: ligue o celular à pessoa no Home Assistant.")
                self.assertEqual(self.pg.input_value("#chg-ate"), "12:40", "a hora escrita fica")
                self.assertEqual(self.pg.evaluate("s => { const j = document.querySelector(s); return j.scrollWidth - j.clientWidth; }", self.JAN), 0)
                self.pg.evaluate("s => { document.querySelector(s).scrollTop = 0; }", self.JAN)
                self.foto(f"189-janela-{larg}")
                self.pg.evaluate("s => { const j = document.querySelector(s); j.scrollTop = j.scrollHeight; }", self.JAN)
                self.foto(f"189-janela-fim-{larg}")
                self.pg.click(f'{self.JAN} [data-a="chegada-salvar"]')
                self.aviso("A chegada de Davi avisa")
                self.pg.wait_for_selector(self.JAN, state="detached")
                x = S.ler_config()["chegadas"][0]
                self.assertEqual({k: x[k] for k in x if k != "id"}, {k: v for k, v in {**DAVI, "para": ["person.ana", "person.beto"]}.items() if k != "id"})
                self.ve(self.CAIXA, "Em casa · Até 12:40, de segunda a sexta")
                self.ve(self.CAIXA, "Avisa Ana e Beto")
                self.ve(self.CAIXA, "Agora: Escola")
                self.cabe()
                self.pg.wait_for_timeout(2600)
                self.rola(self.CAIXA)
                self.foto(f"189-opcoes-{larg}")
                self.pg.click(f'{self.CAIXA} [data-a="chegada-testar"]')
                self.aviso("Aviso enviado para o seu celular.")
                self.pg.click(f'{self.CAIXA} [data-a="chegada-editar"]')
                self.pg.wait_for_selector(f'{self.JAN} [data-a="chegada-apagar"]')
                self.abre_campos()
                self.pg.click(f'{self.JAN} [data-a="chg-dia"] >> text=Sáb')
                self.pg.click(f'{self.JAN} [data-a="chg-descansa"]')
                self.pg.click(f'{self.JAN} [data-a="janela-fechar"]')
                self.pg.wait_for_selector("#sair")
                self.pg.click('[data-a="sair-salvar"]')
                self.aviso("Chegada salva")
                x = S.ler_config()["chegadas"][0]
                self.assertEqual((x["dias"], x["descansa"]), ([0, 1, 2, 3, 4, 5], False))
                self.pg.click(f'{self.CAIXA} [data-a="chegada-editar"]')
                self.pg.click(f'{self.JAN} [data-a="chegada-apagar"]')
                self.aviso("Chegada de Davi apagada")
                self.ve(self.CAIXA, "Nenhuma chegada.")
                self.pg.click("#toast .toast-a")
                self.aviso("De volta")
                self.assertEqual(S.ler_config()["chegadas"], [x])
                self.pg.click(self.CHAVE)
                self.aviso("Chegou em casa: desligado")
                self.assertEqual((S.ler_config()["chegada_on"], S.ler_config()["chegadas"]), (False, [x]), "desligar não apaga")
        self.assertEqual(len(self.testes), len(TELAS))

    def test_adicionar_e_abrir_outro_e_descartar(self):
        self.guarda(True)
        self.abrir(largura=1280, altura=900)
        self.opcoes()
        self.pg.click(f'{self.CAIXA} [data-a="chegada-nova"]')
        self.assertEqual(self.pg.locator('[data-a="chg-descansa"]').count(), 0, "sem o CronologIA, não há agenda para descansar")
        self.pg.click(f'{self.JAN} [data-a="chg-pessoa"] >> text=Davi')
        self.pg.fill("#chg-ate", "7:45")
        self.pg.click(f'{self.JAN} [data-a="chg-lugar"] >> text=Escola')
        self.pg.click(f'{self.JAN} [data-a="chegada-outro"]')
        self.aviso("Adicionado. Pode adicionar o próximo.")
        self.assertEqual((self.marcados("chg-pessoa"), self.marcados("chg-lugar"), self.pg.input_value("#chg-ate")), ([], ["Escola"], "07:45"))
        for d in ("Seg", "Ter", "Qua", "Qui", "Sex"):
            self.pg.click(f'{self.JAN} [data-a="chg-dia"] >> text={d}')
        self.pg.click(f'{self.JAN} [data-a="chg-pessoa"] >> text=Beto')
        self.pg.click(f'{self.JAN} [data-a="chegada-salvar"]')
        self.aviso("Escolha ao menos um dia.")
        self.pg.click(f'{self.JAN} [data-a="chg-dia"] >> text=Dom')
        self.pg.click(f'{self.JAN} [data-a="chg-quem"] >> text=Ana')
        self.pg.click(f'{self.JAN} [data-a="chegada-salvar"]')
        self.aviso("Escolha quem recebe o aviso.")
        self.pg.click(f'{self.JAN} [data-a="janela-fechar"]')
        self.pg.click('[data-a="sair-descartar"]')
        self.pg.wait_for_selector(self.JAN, state="detached")
        self.assertEqual([(x["pessoa"], x["ate"], x["lugar"]) for x in S.ler_config()["chegadas"]], [("person.davi", "07:45", "zone.escola")])
        self.contraste(f"{self.CAIXA} .zips b", f"{self.CAIXA} .zips small")
        self.pg.click(f'{self.CAIXA} [data-a="chegada-nova"]')
        self.pg.click(f'{self.JAN} [data-a="janela-fechar"]')
        self.pg.wait_for_selector(self.JAN, state="detached")  # sem mudança, fecha sem perguntar
        with mock.patch.object(S, "chegadas_post", side_effect=ValueError("O disco encheu.")):
            self.pg.click(self.CHAVE)
            self.aviso("O disco encheu.")

    def test_no_site_a_localizacao_vem_do_aplicativo(self):
        COMO = "No celular Android, no aplicativo CorrerIA, abra A sua conta › Este celular › Escolher o que os módulos usam e ligue Localização."
        self.guarda(True, DAVI, {**DAVI, "id": "aaaa0002", "pessoa": "person.carla"})
        self.abrir(largura=320, altura=700)
        self.opcoes()
        self.ve(self.CAIXA, "Carla: o CorrerIA não vê a localização.")
        no_site(self.pg)
        self.ve(self.CAIXA, f"Carla: o CorrerIA não vê a localização. {COMO}")
        self.pg.click(f'{self.CAIXA} [data-a="chegada-nova"]')
        self.pg.wait_for_selector(f'{self.JAN} [data-a="chg-pessoa"]')
        self.abre_campos()
        self.ve(self.JAN, f"Carla: sem localização. {COMO}")
        self.ve(self.JAN, "Para pôr a escola ou o trabalho, crie o lugar em Administrar o site › Lugares e tempo.")
        self.assertNotIn("Home Assistant", self.pg.inner_text(self.CAIXA) + self.pg.inner_text(self.JAN))

    def test_sem_localizacao_sem_resposta_e_quem_nao_administra(self):
        self.guarda(True, DAVI, {**DAVI, "id": "aaaa0002", "pessoa": "person.carla"})
        self.casa_agora = None
        self.abrir()
        self.opcoes()
        self.ve(self.CAIXA, "O Home Assistant não respondeu.")
        self.casa_agora = CASA
        self.pg.click(f'{self.CAIXA} [data-a="de-novo"]')
        self.ve(self.CAIXA, "Carla: o CorrerIA não vê a localização. Ligue-a no app do Home Assistant, no celular de cada um.")
        self.contraste(f"{self.CAIXA} .cheg-agora.erro")
        casa = "<!doctype html><home-assistant></home-assistant><iframe id='app' style='width:380px;height:800px;border:0' src='/'></iframe><script>document.querySelector('home-assistant').hass = { user: { is_admin: false } };</script>"
        self.pg.route("**/casa-falsa.html", lambda r: r.fulfill(content_type="text/html", body=casa))
        self.pg.goto(self.url + "/casa-falsa.html")
        q = self.pg.frame_locator("#app")
        q.locator("#ch-txt").wait_for()
        self.pg.evaluate("() => { const C = document.querySelector('#app').contentWindow.CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'opcoes'; C.render(); }")
        q.locator(f"{self.CAIXA} li").first.wait_for()
        self.assertEqual([q.locator(f'[data-a="{a}"]').count() for a in ("aviso-chegada", "chegada-editar", "chegada-nova", "chegada-testar")], [0, 0, 0, 1])
        self.assertIn("Quem administra escolhe quem é acompanhado.", q.locator("#avisos").inner_text())


if __name__ == "__main__":
    unittest.main()
