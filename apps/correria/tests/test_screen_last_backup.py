"""Na tela: o Casa em dia diz onde está o último backup, em vermelho quando está só em casa, e a linha no alto dos Gráficos abre os passos. Casa
inventada (Ana); CORRERIA_PRINTS=<pasta> guarda as fotos."""
import os
import unittest
import unittest.mock as mock

from tests.test_backup_ha import AGORA, B, CASA, DRIVE, copia, info
from tests.test_screen_states import Base, S

TELAS = ((390, 844, "dark"), (320, 700, "light"), (1280, 860, "dark"))


def lido(i, conhecidos=(CASA, DRIVE)):
    """O resumo do que o Home Assistant de mentira responde, com a data de agora."""
    r = B.resumo(i, lambda: [CASA], lambda: list(conhecidos))
    return r and dict(r, quando=r["quando"] and r["quando"] + (B.datetime.now().astimezone() - AGORA))


class CasaEmDia(Base):
    ESTADOS = [{"entity_id": "update.app", "state": "on", "attributes": {"title": "App Exemplo", "latest_version": "2.4.0"}}]

    def casa(self, backup=None, estados=None):
        """Os Gráficos com o quadro Casa em dia."""
        for p in (mock.patch.object(S, "quadro_estados", lambda: (list(self.ESTADOS if estados is None else estados), {})), mock.patch.object(S, "quadro_backup", lambda: backup)):
            p.start()
            self.addCleanup(p.stop)
        S._agora_cache.update(t=0.0, v=None)
        self.addCleanup(S._agora_cache.update, t=0.0, v=None)
        S.salvar_config({"ia_on": False, "quadro": {"ligado": True, "listas": [{"id": "c1", "nome": "Casa em dia", "pronta": "casa_em_dia", "bloco": "esq_meio", "ligada": True}]}})

    def graficos(self, largura=390, altura=844, tema="dark", antes=None):
        self.abrir(espera=".ag-grade .card", largura=largura, altura=altura, antes=antes)
        self.pg.emulate_media(color_scheme=tema)

    def linha(self, nome):
        """[a classe, o valor, a cor é a do alerta] de uma linha do cartão."""
        return self.pg.evaluate("""n => { const li = [...document.querySelectorAll('.ag-grade .vis-est li')].find(x => x.querySelector('b').textContent === n);
            return li && [li.className, li.querySelector('small') ? li.querySelector('small').textContent : '']; }""", nome)

    def foto(self, nome):
        if os.environ.get("CORRERIA_PRINTS"):
            self.pg.wait_for_timeout(350)
            self.pg.screenshot(path=os.path.join(os.environ["CORRERIA_PRINTS"], nome + ".png"))

    def altura(self, sel):
        return round(self.pg.evaluate("s => document.querySelector(s).getBoundingClientRect().height", sel))

    def cabe(self):
        self.assertEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0, "sem rolar para o lado")


class Backup(CasaEmDia):
    LINHA = '#app > .aviso-topo[data-a="backup-fora"]'

    def test_so_em_casa(self):
        self.casa(lido(info(copia())))
        for larg, alt, tema in TELAS:
            with self.subTest(largura=larg):
                self.graficos(larg, alt, tema)
                self.assertEqual(self.linha("Último backup"), ["alerta", "hoje · Só em casa"])
                self.assertEqual(self.texto(self.LINHA), "O último backup está só em casa.")
                self.assertEqual(self.pg.evaluate("() => document.querySelectorAll('.ag-grade .card :is(a, button):not(.rot)').length"), 0, "o quadro só mostra")
                self.assertGreaterEqual(self.altura(self.LINHA), 40)
                self.cabe()
                self.foto(f"172-casa-{larg}")
                self.pg.click(self.LINHA)
                self.pg.wait_for_selector("#janela .passos")
                self.assertEqual(self.pg.locator("#janela .passos li").count(), 3)
                bt = self.pg.evaluate("""() => { const b = document.querySelector('#janela .jn-pe .btn'), r = b.getBoundingClientRect(), p = document.querySelector('#janela .janela').getBoundingClientRect();
                    return [b.textContent.trim(), Math.round(r.height), Math.round(p.width - r.width), b.getAttribute('href')]; }""")
                self.assertEqual((bt[0], bt[1], bt[3]), ("Abrir os backups", 50, "/config/backup"))
                self.assertLess(bt[2], 45, "na largura toda")
                self.cabe()
                self.foto(f"172-passos-{larg}")
                self.pg.go_back()
                self.pg.wait_for_selector("#janela", state="detached")

    def test_o_envio_falhou(self):
        self.casa(lido(info(copia(falhou=(DRIVE,))), conhecidos=(CASA,)))
        self.graficos(320, 700, "light")
        self.assertEqual(self.linha("Último backup"), ["alerta", "hoje · Só em casa · O Google Drive está desconectado"])
        self.assertEqual(self.texto(self.LINHA), "O envio do backup para o Google Drive falhou.")
        self.foto("172-envio-320")
        self.pg.click(self.LINHA)
        self.assertEqual(self.texto("#janela .lead"), "O Google Drive está desconectado.")
        self.assertIn("confira o Google Drive", self.texto("#janela .passos"))
        self.foto("172-envio-passos-320")
        S.quadro_backup = lambda: lido(info(copia(lugares=(CASA, DRIVE))))
        S._agora_cache.update(t=0.0, v=None)
        self.pg.evaluate("() => { CORRERIA_TESTE.S.agEm = 0; CORRERIA_TESTE.render(); }")
        self.pg.wait_for_selector(self.LINHA, state="detached")
        self.assertEqual(self.linha("Último backup"), ["ok", "hoje · Em casa e no Google Drive"], "resolveu: a linha do alto some")
        self.assertEqual(self.pg.locator("#janela .passos").count(), 1, "e os passos não somem no meio da leitura")

    def test_sem_o_que_dizer_a_linha_fica_como_era(self):
        self.casa(None, self.ESTADOS + [{"entity_id": "sensor.backup_last_successful_automatic_backup", "state": B.datetime.now().astimezone().isoformat(), "attributes": {}}])
        self.graficos()
        self.assertEqual(self.linha("Último backup"), ["", "hoje"])
        self.assertEqual(self.pg.locator(self.LINHA).count(), 0)

    def test_so_quem_administra_ve_o_caminho(self):
        self.casa(lido(info(copia())))
        pai = """<!doctype html><home-assistant></home-assistant><script>document.querySelector('home-assistant').hass = { user: { is_admin: false } };</script>
            <iframe src="/" style="border:0;width:380px;height:800px"></iframe>"""
        self.abrir(espera=None, antes=lambda pg: pg.route("**/painel", lambda r: r.fulfill(body=pai, content_type="text/html")))
        self.pg.goto(self.url + "painel")
        q = self.pg.frame_locator("iframe")
        q.locator(".ag-grade .vis-est li.alerta").wait_for()
        self.assertEqual(q.locator(".aviso-topo").count(), 0)


if __name__ == "__main__":
    unittest.main()
