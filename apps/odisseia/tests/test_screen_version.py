"""Na tela: o Novidades da versão, no Sobre (a que está rodando e, numa linha que dobra, as de antes), e o Criar backup sozinho, em Configurações ›
Dados. O mesmo servidor de mentira do tests/test_screen.py; títulos inventados."""
import json
import unittest
import unittest.mock as mock

from tests import support
from tests import test_screen as T
from tests.support import S

MEASUREMENTS = """() => { const r = s => document.querySelector(s).getBoundingClientRect(), c = r('#versao'), l = r('#versao .nov-l'), d = r('#versoes-l');
  return { linha: Math.round(d.top - l.bottom), fim: Math.round(c.bottom - d.bottom), alto: Math.round(d.height) }; }"""


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Version(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    setUp = T.TestScreen.setUp
    default_value = T.TestScreen.default_value

    def open_(self, *taps, width=390, theme_name="light", before=None):
        pg = self.nav.new_page(viewport={"width": width, "height": 800}, color_scheme=theme_name)
        self.addCleanup(pg.close)
        pg.set_default_timeout(8000)
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        if before:
            before(pg)
        pg.goto(self.base + "/")
        pg.wait_for_selector("#app .card")
        for s in ("#nav [data-v=mais]" if width < 1000 else "#lado [data-v=mais]", *taps):
            pg.click(s)
        return pg

    def tearDown(self):
        self.assertEqual(self.errors, [], "nenhum erro na página")

    def test_novidades_da_versao(self):
        this_one, *before = S.OF_VERSION
        for width, theme_name in ((390, "light"), (320, "dark"), (1280, "dark")):
            with self.subTest(largura=width):
                pg = self.open_("[data-a=sobre]", width=width, theme_name=theme_name)
                pg.wait_for_selector("#versao")
                self.assertEqual(pg.evaluate("[...document.querySelectorAll('#app > *')].map(e => e.id || e.classList[0]).slice(-6)"),
                                 ["sobre-topo", "versao", "porque", "apps", "btn", "btn"], "logo embaixo da marca")
                self.assertEqual(pg.inner_text("#versao > .rot").strip(), "Novidades da versão")
                self.assertEqual(pg.locator("#versao .nov-v").all_inner_texts(), [f"Versão {S.VERSION}"], "só a que está rodando")
                self.assertEqual(pg.locator("#versao .nov-l > li").count(), len(this_one["itens"]))
                self.assertEqual(pg.locator("#versao .nov-l > li b").count(), sum(i.count("**") // 2 for i in this_one["itens"]), "o que vem entre ** sai em negrito")
                self.assertNotIn("**", pg.inner_text("#versao"))
                self.assertEqual(pg.evaluate(MEASUREMENTS), {"linha": 12, "fim": 11, "alto": 40}, "com os 10 px de folga da linha, os 20 px de sempre no fim do cartão")
                # a linha abre e fecha as de antes, sem sair do lugar nem perder o foco
                # no meio da tela: conforme o tamanho da versão, a linha parava atrás da barra de baixo, e o toque do teste rolava a tela
                pg.evaluate("document.querySelector('#versoes-l').scrollIntoView({ block: 'center' })")
                top_edge = pg.evaluate("document.querySelector('#versoes-l').getBoundingClientRect().top")
                self.assertEqual((pg.get_attribute("#versoes-l", "aria-expanded"), pg.inner_text("#versoes-l").strip()), ("false", "Versões anteriores"))
                pg.click("#versoes-l")
                pg.wait_for_selector("#versao .nov-velhas")
                self.assertEqual(pg.locator("#versao .nov-velhas .nov-v").all_inner_texts(), [f"Versão {v['versao']}" for v in before])
                self.assertEqual(pg.get_attribute("#versoes-l", "aria-expanded"), "true")
                self.assertAlmostEqual(pg.evaluate("document.querySelector('#versoes-l').getBoundingClientRect().top"), top_edge, delta=1)
                self.default_value(pg, f"Sobre, {width} px")
                pg.click("#versoes-l")
                pg.wait_for_selector("#versao .nov-velhas", state="detached")
                # o cartão fecha como os outros e entra na conta do Fechar tudo
                pg.wait_for_selector("#app .dobrar-tudo:has-text('Fechar tudo')")
                pg.click("#app .dobrar-tudo")
                pg.wait_for_selector("#versao.fechada")
                self.assertFalse(pg.locator("#versao .nov-l").is_visible())
                pg.close()

    def test_o_que_vem_do_arquivo_e_texto(self):
        """O negrito é só o par de **; o resto sai como está escrito. Sem versões, ou sem resposta, o Sobre fica sem o cartão."""
        def answers(**x):
            return lambda pg: pg.route("**/api/novidades/versao", lambda route: route.fulfill(**x))
        one = {"versoes": [{"versao": "9.9.9", "itens": ["**Lista**: agora <i>em duas</i> & três", "um ** solto"]}]}
        pg = self.open_("[data-a=sobre]", before=answers(json=one))
        pg.wait_for_selector("#versao")
        self.assertEqual(pg.locator("#versao .nov-l > li").all_inner_texts(), ["Lista: agora <i>em duas</i> & três", "um ** solto"])
        self.assertEqual((pg.locator("#versao li b").count(), pg.locator("#versao li i").count(), pg.locator("#versoes-l").count()), (1, 0, 0), "uma versão só: sem a linha")
        for x in ({"json": {"versoes": []}}, {"status": 500, "body": json.dumps({"erro": "não deu"})}):
            pg = self.open_(before=answers(**x))
            with pg.expect_response("**/api/novidades/versao"):
                pg.click("[data-a=sobre]")
            pg.wait_for_selector("#porque")
            pg.wait_for_timeout(200)
            self.assertEqual((pg.locator("#versao").count(), pg.locator("#toast.ver, #toast.on").count()), (0, 0), str(x))

    def test_criar_backup_sozinho(self):
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"}, "person.ana")
        data = ("[data-a=ir-config]", "[data-a=aba][data-v=dados]")
        sw = "#app .sw[data-k=backup_auto]"
        pg = self.open_(*data)
        pg.wait_for_selector(sw)
        self.assertEqual((pg.get_attribute(sw, "aria-checked"), pg.get_attribute(sw, "aria-label")), ("true", "Criar backup sozinho"), "ligado de início")
        self.assertEqual(pg.evaluate("s => [...document.querySelector(s).closest('.linha-sw').querySelectorAll(':scope > div > *')].map(e => e.textContent.trim())", sw),
                         ["Criar backup sozinho", "Um por semana. Ficam os 10 últimos."])
        # no cartão do backup, 18 px embaixo dos botões
        self.assertEqual(pg.evaluate("""s => { const l = document.querySelector(s).closest('.linha-sw'), a = l.previousElementSibling; return [a.className.split(' ')[0], l.closest('.card').querySelector('.rot').textContent.trim(),
            Math.round(l.getBoundingClientRect().top - a.getBoundingClientRect().bottom)]; }""", sw), ["acoes", "Backup na pasta share", 18])
        self.default_value(pg, "Dados")
        pg.click(sw)
        pg.wait_for_selector(sw + "[aria-checked=false]")
        self.assertFalse(S.read()["ajustes"]["backup_auto"])
        self.assertEqual(S.backups(), [])
        # ligou de novo: já cria um, que aparece no Ver backups
        pg.click(sw)
        pg.wait_for_selector(sw + "[aria-checked=true]")
        for _ in range(50):
            if S.backups():
                break
            pg.wait_for_timeout(100)
        self.assertEqual(len(S.backups()), 1)
        pg.click("[data-a=ver-zips][data-v=backups]")
        pg.wait_for_selector("#janela .zips li")
        self.assertIn(S.backups()[0]["nome"], pg.inner_text("#janela .zips"))
        for wid in (320, 1280):
            support.dimension(pg, wid, 800)
            self.assertFalse(pg.evaluate("document.documentElement.scrollWidth > innerWidth"), f"{wid} px: nada sai da tela")

    def test_o_backup_sozinho_parado(self):
        """Com menos de 2 GB livres, o recado entre os botões e a chave, com 18 px dos dois lados; com a chave desligada, nada."""
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"}, "person.ana")
        data, message_left = ("[data-a=ir-config]", "[data-a=aba][data-v=dados]"), "#backup .status"
        pg = self.open_(*data)
        pg.wait_for_function("() => document.querySelector('#backup .sw')")
        self.assertEqual(pg.locator(message_left).count(), 0, "com espaço, nenhum recado")
        with mock.patch.object(S, "free_space", return_value=1_500_000_000):
            for width in (320, 390, 1280):
                with self.subTest(largura=width):
                    pg = self.open_(*data, width=width, theme_name="dark" if width == 390 else "light")
                    pg.wait_for_selector(message_left)
                    self.assertEqual(pg.inner_text(message_left).strip(), "O backup sozinho está parado: há menos de 2\xa0GB livres no Home Assistant. Libere espaço.", "o 2 e o GB na mesma linha")
                    self.assertEqual(pg.evaluate("""s => { const r = document.querySelector(s), c = e => e.getBoundingClientRect(), a = r.previousElementSibling, d = r.nextElementSibling;
                        return [a.className.split(' ')[0], Math.round(c(r).top - c(a).bottom), d.className, Math.round(c(d).top - c(r).bottom)]; }""", message_left), ["acoes", 18, "linha-sw", 18])
                    self.assertTrue(pg.is_enabled("#app [data-a=backup]"), "o botão continua valendo")
                    self.default_value(pg, "Dados, sem espaço")
            pg.click("#app .sw[data-k=backup_auto]")
            pg.wait_for_selector("#app .sw[data-k=backup_auto][aria-checked=false]")
            self.assertEqual(pg.locator(message_left).count(), 0, "desligado, nada a dizer")

    def test_com_os_dados_sem_abrir(self):
        """A chave fica apagada, como o Criar backup: guardaria uma lista vazia."""
        def outside(pg):
            pg.route("**/api/estado", lambda route: route.fulfill(json=dict(route.fetch().json(), nao_abriu=True, titulos=[])))
        pg = self.open_("[data-a=ir-config]", "[data-a=aba][data-v=dados]", before=outside)
        pg.wait_for_selector("#nao-abriu")
        self.assertTrue(pg.is_disabled("#app .sw[data-k=backup_auto]"))
        self.assertTrue(pg.is_disabled("#app [data-a=backup]"))


if __name__ == "__main__":
    unittest.main()
