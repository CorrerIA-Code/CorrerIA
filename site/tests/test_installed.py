"""A instalação de verdade (o compose.yml, com as imagens publicadas dos 8 apps e um Home Assistant de mentira), já ligada em SITE_INSTALADO
(http://127.0.0.1:8080): o backup trazido, o primeiro acesso e cada app aberto no endereço dele. Roda no GitHub (o trabalho CorrerIA - Site). Com
SITE_FOTOS, as capturas vão para a pasta."""
import json
import os
import re
import subprocess
import sys
import time
import unittest

BASE = os.environ.get("SITE_INSTALADO")
SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(os.path.dirname(SITE), "tools"))
from modules import folder_of

NAMES = {"correria": "CorrerIA", "cronologia": "CronologIA", "resolvia": "ResolvIA", "memoria": "MemorIA", "gerencia": "GerencIA", "inventario": "InventarIA", "economia": "EconomIA", "odisseia": "OdisseIA"}

# o que só aparece com os dados da casa inventada
DO_DEMO = {"correria": "Dentista", "cronologia": re.compile(r"Hoje · \d|para hoje"), "resolvia": "pendentes", "memoria": "Ideias", "gerencia": "Patrimônio",
           "inventario": re.compile("itens em"), "economia": "Economia possível", "odisseia": "Continuar vendo"}
FOLKS = "fetch(new URL('api/acesso', document.querySelector('iframe').src)).then(async (r) => ((await r.json()).logins || [String(r.status)]).map((u) => u.nome || u))"


def docker(*a, stdin=None, **env):
    return subprocess.run(["docker", "compose", *a], cwd=SITE, stdin=stdin, capture_output=True, text=True, check=True, env={**os.environ, **env}).stdout


def open_the_demo(case_item, base, photo=lambda pg, name: None):
    """Entra com demo e 1234 e abre os 8 apps da casa inventada: sem erro, sem nada de fora do site, e sem a conta nem o admin da casa."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        nav = p.chromium.launch()
        cx = nav.new_context(viewport={"width": 1280, "height": 800}, locale="pt-BR")
        outside = []
        cx.on("request", lambda r: None if r.url.startswith((base + "/", "data:", "blob:")) else outside.append(r.url))
        pg = cx.new_page()
        pg.goto(base + "/correria")
        pg.get_by_text("entre com o nome demo e a senha 1234").wait_for()
        pg.fill("#nome", "demo")
        pg.fill("#senha", "1234")
        pg.click('button[type="submit"]')
        pg.wait_for_url(base + "/correria")
        for id_, name in NAMES.items():
            with case_item.subTest(demo=name):
                errors = []
                pg = cx.new_page()
                pg.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
                pg.goto(base + ("/correria" if id_ == "correria" else "/correria/" + folder_of(id_)))
                q = pg.frame_locator("iframe")
                q.locator("apps-do-site .app").first.wait_for(timeout=30000)
                q.get_by_text(DO_DEMO[id_]).locator("visible=true").first.wait_for(timeout=30000)
                case_item.assertEqual(q.locator("apps-do-site .app").evaluate_all("l => l.map(a => a.dataset.app)"), list(NAMES))
                photo(pg, f"demo-{id_}")
                case_item.assertEqual(errors, [])
                pg.close()
        pg = cx.new_page()
        pg.goto(base + "/correria/admin")
        pg.get_by_role("heading", name="Casa demo").wait_for()
        case_item.assertEqual(outside, [])
        nav.close()


@unittest.skipUnless(BASE, "sem a instalação ligada (SITE_INSTALADO)")
class Installed(unittest.TestCase):
    def photo(self, pg, name):
        if os.environ.get("SITE_FOTOS"):
            pg.screenshot(path=os.path.join(os.environ["SITE_FOTOS"], name + ".png"))

    def test_os_8_apps(self):
        from playwright.sync_api import sync_playwright
        invitation = re.search(r"http://\S+/convite/\S+", docker("logs", "--no-log-prefix", "site")).group(0)
        with sync_playwright() as p:
            nav = p.chromium.launch()
            cx = nav.new_context(viewport={"width": 1280, "height": 800})
            pg = cx.new_page()
            pg.goto(invitation)
            pg.click(".choice:has-text('Home Assistant')")
            # o primeiro acesso liga o site ao Home Assistant; os 8 apps, que já estavam de pé sem ele, se ligam sozinhos
            pg.fill("#endereco", "http://ha:8123")
            pg.fill("#token", "token-da-casa-inventada")
            pg.click('button[type="submit"]')
            pg.select_option("#login", "u-ana")
            pg.fill("#senha", "uma frase da casa")
            pg.fill("#repete", "uma frase da casa")
            pg.click('button[type="submit"]')
            pg.wait_for_url(BASE + "/correria")
            pg.goto(BASE + "/correria/admin")
            pg.click("[data-nova]")
            pg.fill("#nome", "Davi")
            pg.click('.invite button[type="submit"]')
            pg.wait_for_selector("[data-login]:has-text('Davi')")
            self.photo(pg, "instalado-admin")
            for id_, name in NAMES.items():
                with self.subTest(app=name):
                    errors = []
                    pg = cx.new_page()
                    pg.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
                    pg.goto(BASE + ("/correria" if id_ == "correria" else "/correria/" + folder_of(id_)))
                    q = pg.frame_locator("iframe")
                    q.locator("apps-do-site .app").first.wait_for(timeout=60000)
                    pg.wait_for_timeout(2500)
                    self.photo(pg, f"instalado-{id_}")
                    self.assertEqual(q.locator("apps-do-site .app").evaluate_all("l => l.map(a => a.dataset.app)"), list(NAMES))
                    self.assertEqual(q.locator("apps-do-site [aria-current]").get_attribute("data-app"), id_)
                    for _ in range(40):  # quem abre cada app: as pessoas do Home Assistant e quem só está no site
                        folks = pg.evaluate(FOLKS)
                        if "Davi" in folks:
                            break
                        pg.wait_for_timeout(2000)
                    self.assertEqual([x for x in folks if x in ("Ana", "Beto", "Davi")], ["Ana", "Beto", "Davi"], folks)
                    self.assertEqual(errors, [])
                    pg.close()
            nav.close()

    def test_os_dados_vieram(self):
        self.assertEqual(json.loads(docker("exec", "-T", "correria-gerencia", "cat", "/data/veio-do-backup.json")), {"da": "Ana"})

    def test_os_limites(self):
        """Cada app só com os poderes do compose.yml, e o Chrome virtual do CorrerIA liga e desliga com os dele."""
        files = {0, 1, 3, 4}  # CHOWN, DAC_OVERRIDE, FOWNER, FSETID
        for id_ in NAMES:
            with self.subTest(app=id_):
                service = "correria-" + ("ofertas-do-bairro" if id_ == "economia" else id_)
                has = int(re.search(r"CapBnd:\s*(\w+)", docker("exec", "-T", service, "cat", "/proc/1/status")).group(1), 16)
                self.assertEqual({n for n in range(41) if has >> n & 1}, files | ({5, 6, 7} if id_ == "correria" else set()))  # KILL, SETGID, SETUID
        with open(os.path.join(SITE, "tests", "virtual_chrome.py"), encoding="utf-8") as f:
            r = json.loads(docker("exec", "-T", "correria-correria", "python3", "-", stdin=f).splitlines()[-1])
        self.assertTrue(r["pronto"], r)
        self.assertLessEqual({"chrome", "neko", "supervisord"}, set(r["de_pe"]))
        self.assertEqual(r["sobrou"], [])

    def test_todos_ligados(self):
        running = [json.loads(x) for x in docker("ps", "--format", "json").splitlines()]
        self.assertEqual(sorted(x["Service"] for x in running if x["State"] == "running" and x["Service"] != "ha"),
                         sorted(["site", "correria-correria", "correria-ofertas-do-bairro", *(f"correria-{i}" for i in NAMES if i not in ("correria", "economia"))]))
        ids = docker("ps", "-q").split()
        laps = subprocess.run(["docker", "inspect", "-f", "{{.Name}} {{.RestartCount}}", *ids], capture_output=True, text=True, check=True).stdout.split("\n")
        self.assertEqual([v for v in laps if v and not v.endswith(" 0")], [], "nenhum caiu e voltou")

    def test_z_so_o_site(self):
        """A mesma instalação, do começo, com a base no próprio site: os 8 apps sem Home Assistant nenhum. Fica por último: apaga o cadastro."""
        from playwright.sync_api import sync_playwright
        docker("exec", "-T", "site", "sh", "-c", "rm -f /data/ha.json /data/pessoas.json /data/logins.json")
        docker("restart", "site")
        for _ in range(60):
            invitations = re.findall(r"http://\S+/convite/\S+", docker("logs", "--no-log-prefix", "site"))
            if len(invitations) > 1:
                break
            time.sleep(1)
        with sync_playwright() as p:
            nav = p.chromium.launch()
            cx = nav.new_context(viewport={"width": 1280, "height": 800})
            pg = cx.new_page()
            pg.goto(invitations[-1])
            pg.fill("#nome", "Ana")
            pg.fill("#senha", "uma frase da casa")
            pg.fill("#repete", "uma frase da casa")
            pg.click('button[type="submit"]')
            pg.wait_for_url(BASE + "/correria/admin")
            pg.click("#acervo [data-nova]")
            pg.fill("#titulo", "Lista do site")
            pg.click('#acervo button[type="submit"]')
            pg.wait_for_selector("#acervo li:has-text('Lista do site')")
            self.photo(pg, "so-o-site-admin")
            for id_, name in NAMES.items():
                with self.subTest(app=name):
                    errors = []
                    pg = cx.new_page()
                    pg.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
                    pg.goto(BASE + ("/correria" if id_ == "correria" else "/correria/" + folder_of(id_)))
                    q = pg.frame_locator("iframe")
                    for _ in range(12):  # o app que só abre para quem administra leva até 20 s para conhecer a Ana daqui
                        try:
                            q.locator("apps-do-site .app").first.wait_for(timeout=5000)
                            break
                        except Exception:
                            pg.reload()
                    q.locator("apps-do-site .app").first.wait_for(timeout=5000)
                    for _ in range(40):
                        folks = pg.evaluate(FOLKS)
                        if folks == ["Ana"]:
                            break
                        pg.wait_for_timeout(2000)
                    self.assertEqual(folks, ["Ana"])
                    if id_ == "resolvia":
                        q.get_by_text("Lista do site").locator("visible=true").first.wait_for(timeout=60000)
                    self.photo(pg, f"so-o-site-{id_}")
                    self.assertEqual(errors, [])
                    pg.close()
            nav.close()

    def test_zz_o_demo(self):
        """Com o demo no COMPOSE_PROFILES, o nome demo e a senha 1234 abrem a casa inventada que veio na montagem do site."""
        docker("up", "-d", "--wait", "--wait-timeout", "120", "site", COMPOSE_PROFILES="demo")
        open_the_demo(self, BASE, self.photo)


if __name__ == "__main__":
    unittest.main()
