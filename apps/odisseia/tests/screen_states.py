"""O que os tests/test_screen_cov_*.py usam: uma página só por classe, com o servidor de verdade e as respostas que o caso trocar. `troca` diz o que
muda: a rota de leitura («estado», «lojas») ou a de gravar («POST ajustes»), com uma função que mexe no que o servidor disse, o que responder no
lugar, uma frase (o servidor recusa com ela) ou NO_NETWORK. O que a tela grava fica em `mandados`, e os avisos que apareceram, em `avisos`. A casa é
inventada (Ana e Beto)."""
import re
import unittest

from tests import support, test_screen as T
from tests.support import S

NO_NETWORK = object()


class Screens(unittest.TestCase):
    width, theme_name, tap = 390, "light", False

    @classmethod
    def setUpClass(cls):
        T.TestScreen.setUpClass.__func__(cls)
        cls.swap, cls.sent_items, cls.errors = {}, [], []
        cls.pg = pg = cls.nav.new_page(viewport={"width": cls.width, "height": 800}, color_scheme=cls.theme_name, has_touch=cls.tap, is_mobile=cls.tap)
        pg.set_default_timeout(8000)
        pg.on("pageerror", lambda e: cls.errors.append(str(e)))
        pg.add_init_script("""window.__avisos = []; addEventListener('DOMContentLoaded', () => { const t = document.querySelector('#toast');
            if (t) new MutationObserver(() => { const x = t.querySelector('.toast-t'); if (x) window.__avisos.push(x.textContent); }).observe(t, { childList: true, subtree: true }); });""")
        support.open_filters(pg)
        pg.route(re.compile(re.escape(cls.base) + "/api/"), cls.answer)

    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)

    @classmethod
    def answer(cls, route):
        ped = route.request
        name = ped.url[len(cls.base) + 5:].split("?")[0]
        if ped.method == "POST":
            cls.sent_items.append((name, ped.post_data_json))
            name = "POST " + name
        x = cls.swap.get(name)
        if x is None:
            return route.continue_()
        if x is NO_NETWORK:
            return route.abort()
        if isinstance(x, str):
            return route.fulfill(status=409, json={"erro": x})
        if callable(x):
            j = route.fetch().json()
            x(j)
            return route.fulfill(json=j)
        route.fulfill(json=x)
        return None

    def setUp(self):
        self.pg.goto("about:blank")  # nada do teste de antes pede mais nada
        support.clear()
        support.pin_today(self)
        S.store_key(support.KEY)
        S.store_igdb(support.IGDB_ID, support.IGDB_SECRET)
        self.swap.clear()
        self.sent_items.clear()
        self.errors.clear()
        self.addCleanup(lambda: self.assertEqual(self.errors, [], "nenhum erro na página"))
        self.home()

    def home(self):
        """O que a classe põe na casa antes de cada teste."""

    def by(self, *title_list):
        """Põe na lista (tipo, número, situação) e devolve os ids."""
        return [S.add({"tipo": t, "igdb" if t == "jogo" else "tmdb": n, "situacao": s}, "person.ana")["titulo"]["id"] for t, n, s in title_list]

    def open_(self, state=None, kept=None, full_path="/"):
        """Abre o app. estado: a função que mexe no /api/estado; guardado: o que o aparelho lembra."""
        if state:
            self.swap["estado"] = state
        self.pg.goto(self.base + "/icon.svg")
        self.pg.evaluate("g => { localStorage.clear(); for (const [k, v] of Object.entries(g)) localStorage.setItem(k, v); }", kept or {})
        self.pg.goto(self.base + full_path)
        self.pg.wait_for_selector("#app .card, #app .boot [data-a]")
        return self.pg

    def go_to(self, screen):
        self.pg.click("[data-v=mais] >> visible=true")
        self.pg.click(f"#app [data-a=ir-{screen}]")

    def config(self, tab="integracoes", state=None):
        pg = self.open_(state, {"odisseia-aba": tab})
        self.go_to("config")
        pg.wait_for_selector(f"[data-a=aba][data-v={tab}].on")
        return pg

    def sees(self, sel, *texts):
        """Espera cada texto aparecer em `sel` (os espaços juntos, sem o que não quebra)."""
        for t in texts:
            try:
                self.pg.wait_for_function("([s, t]) => [...document.querySelectorAll(s)].some(e => e.innerText.replace(/\\s+/g, ' ').includes(t))", arg=[sel, t])
            except Exception:
                self.fail(f"«{t}» em {sel}: {self.pg.locator(sel).all_inner_texts()}")

    def does_not_see(self, sel, text):
        self.assertNotIn(text, " ".join(" ".join(self.pg.locator(sel).all_inner_texts()).split()))

    def notices(self):
        return self.pg.evaluate("window.__avisos")

    def did_notify(self, text):
        try:
            self.pg.wait_for_function("t => window.__avisos.includes(t)", arg=text)
        except Exception:
            self.fail(f"o aviso «{text}» não veio: {self.notices()}")
        self.pg.evaluate("() => { window.__avisos.length = 0; }")

    def refusal(self, sel, route, sentence="A casa inventada recusou."):
        """O servidor recusa a rota: o toque em `sel` diz a frase dele, e o botão volta a valer."""
        self.swap["POST " + route] = sentence
        self.pg.click(sel)
        self.did_notify(sentence)
        self.swap.pop("POST " + route)
        if self.pg.locator(sel).count():
            self.assertTrue(self.pg.locator(sel).first.is_enabled(), f"{sel}: o botão volta")

    def undo(self, route="titulo", sentence="Não deu para desfazer."):
        """O Desfazer do aviso, com o servidor recusando."""
        self.swap["POST " + route] = sentence
        self.pg.click("#toast .toast-a")
        self.did_notify(sentence)
        self.swap.pop("POST " + route)
