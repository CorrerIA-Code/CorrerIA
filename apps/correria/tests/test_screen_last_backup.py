"""Na tela: o Casa em dia diz onde está o último backup, em vermelho quando está só em casa, e a linha no alto dos Gráficos abre os passos. Casa
inventada (Ana); CORRERIA_PRINTS=<pasta> guarda as fotos."""
import os
import unittest
import unittest.mock as mock

from tests.test_backup_ha import NOW, B, HOME, DRIVE, backup, info
from tests.test_screen_states import Base, S

SCREEN_LIST = ((390, 844, "dark"), (320, 700, "light"), (1280, 860, "dark"))


def read_data(i, known_items=(HOME, DRIVE)):
    """O resumo do que o Home Assistant de mentira responde, com a data de agora."""
    r = B.summary(i, lambda: [HOME], lambda: list(known_items))
    return r and dict(r, quando=r["quando"] and r["quando"] + (B.datetime.now().astimezone() - NOW))


class HomeUpToDate(Base):
    STATES = [{"entity_id": "update.app", "state": "on", "attributes": {"title": "App Exemplo", "latest_version": "2.4.0"}}]

    def home(self, copy_of=None, states=None):
        """Os Gráficos com o quadro Casa em dia."""
        for p in (mock.patch.object(S, "board_states", lambda: (list(self.STATES if states is None else states), {})), mock.patch.object(S, "backup_board", lambda: copy_of)):
            p.start()
            self.addCleanup(p.stop)
        S._now_cache.update(t=0.0, v=None)
        self.addCleanup(S._now_cache.update, t=0.0, v=None)
        S.save_config({"ia_on": False, "quadro": {"ligado": True, "listas": [{"id": "c1", "nome": "Casa em dia", "pronta": "casa_em_dia", "bloco": "esq_meio", "ligada": True}]}})

    def charts(self, width=390, height=844, theme_name="dark", before=None):
        self.open_(waits=".now-grid .card", width=width, height=height, before=before)
        self.pg.emulate_media(color_scheme=theme_name)

    def row(self, name):
        """[a classe, o valor, a cor é a do alerta] de uma linha do cartão."""
        return self.pg.evaluate("""n => { const li = [...document.querySelectorAll('.now-grid .vis-estimate li')].find(x => x.querySelector('b').textContent === n);
            return li && [li.className, li.querySelector('small') ? li.querySelector('small').textContent : '']; }""", name)

    def photo(self, name):
        if os.environ.get("CORRERIA_PRINTS"):
            self.pg.wait_for_timeout(350)
            self.pg.screenshot(path=os.path.join(os.environ["CORRERIA_PRINTS"], name + ".png"))

    def height(self, sel):
        return round(self.pg.evaluate("s => document.querySelector(s).getBoundingClientRect().height", sel))

    def fits(self):
        self.assertEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0, "sem rolar para o lado")


class Backup(HomeUpToDate):
    ROW = '#app > .notice-top[data-a="backup-fora"]'

    def test_so_em_casa(self):
        self.home(read_data(info(backup())))
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                self.charts(wid, alt, theme_name)
                self.assertEqual(self.row("Último backup"), ["warning", "hoje · Só em casa"])
                self.assertEqual(self.text(self.ROW), "O último backup está só em casa.")
                self.assertEqual(self.pg.evaluate("() => document.querySelectorAll('.now-grid .card :is(a, button):not(.rot)').length"), 0, "o quadro só mostra")
                self.assertGreaterEqual(self.height(self.ROW), 40)
                self.fits()
                self.photo(f"172-casa-{wid}")
                self.pg.click(self.ROW)
                self.pg.wait_for_selector("#window .instructions")
                self.assertEqual(self.pg.locator("#window .instructions li").count(), 3)
                bt = self.pg.evaluate("""() => { const b = document.querySelector('#window .window-footer .btn'), r = b.getBoundingClientRect(), p = document.querySelector('#window .window').getBoundingClientRect();
                    return [b.textContent.trim(), Math.round(r.height), Math.round(p.width - r.width), b.getAttribute('href')]; }""")
                self.assertEqual((bt[0], bt[1], bt[3]), ("Abrir os backups", 50, "/config/backup"))
                self.assertLess(bt[2], 45, "na largura toda")
                self.fits()
                self.photo(f"172-passos-{wid}")
                self.pg.go_back()
                self.pg.wait_for_selector("#window", state="detached")

    def test_o_envio_falhou(self):
        self.home(read_data(info(backup(failed=(DRIVE,))), known_items=(HOME,)))
        self.charts(320, 700, "light")
        self.assertEqual(self.row("Último backup"), ["warning", "hoje · Só em casa · O Google Drive está desconectado"])
        self.assertEqual(self.text(self.ROW), "O envio do backup para o Google Drive falhou.")
        self.photo("172-envio-320")
        self.pg.click(self.ROW)
        self.assertEqual(self.text("#window .lead"), "O Google Drive está desconectado.")
        self.assertIn("confira o Google Drive", self.text("#window .instructions"))
        self.photo("172-envio-passos-320")
        S.backup_board = lambda: read_data(info(backup(places=(HOME, DRIVE))))
        S._now_cache.update(t=0.0, v=None)
        self.pg.evaluate("() => { CORRERIA_TESTE.S.agEm = 0; CORRERIA_TESTE.render(); }")
        self.pg.wait_for_selector(self.ROW, state="detached")
        self.assertEqual(self.row("Último backup"), ["ok", "hoje · Em casa e no Google Drive"], "resolveu: a linha do alto some")
        self.assertEqual(self.pg.locator("#window .instructions").count(), 1, "e os passos não somem no meio da leitura")

    def test_sem_o_que_dizer_a_linha_fica_como_era(self):
        self.home(None, self.STATES + [{"entity_id": "sensor.backup_last_successful_automatic_backup", "state": B.datetime.now().astimezone().isoformat(), "attributes": {}}])
        self.charts()
        self.assertEqual(self.row("Último backup"), ["", "hoje"])
        self.assertEqual(self.pg.locator(self.ROW).count(), 0)

    def test_so_quem_administra_ve_o_caminho(self):
        self.home(read_data(info(backup())))
        parent = """<!doctype html><home-assistant></home-assistant><script>document.querySelector('home-assistant').hass = { user: { is_admin: false } };</script>
            <iframe src="/" style="border:0;width:380px;height:800px"></iframe>"""
        self.open_(waits=None, before=lambda pg: pg.route("**/painel", lambda r: r.fulfill(body=parent, content_type="text/html")))
        self.pg.goto(self.url + "painel")
        q = self.pg.frame_locator("iframe")
        q.locator(".now-grid .vis-estimate li.warning").wait_for()
        self.assertEqual(q.locator(".notice-top").count(), 0)


if __name__ == "__main__":
    unittest.main()
