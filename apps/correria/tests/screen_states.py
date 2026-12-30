"""O apoio dos tests/test_screen_cov_*.py: uma tela desenhada em vários estados, numa página só.

O estado que o servidor mandou fica guardado (a base), e cada caso começa dela: o que muda, o desenho e a leitura vão numa ida só à
página. Assim uma tabela de estados custa milissegundos, sem esperar o relógio. Pessoas, números e valores inventados (Ana, Beto)."""
from tests.test_screen_states import Base  # noqa: F401 (o S é dos testes que gravam no servidor)

# depois do primeiro desenho, a leitura de poucos em poucos segundos traz o mesmo estado, e a dos Gráficos espera: o que o teste pôs na
# tela fica até o caso seguinte
STOPPED = """const vai = window.fetch; window.fetch = (u, o) => { const r = String(u);
  if (window.__base && r.endsWith('api/estado')) return Promise.resolve(new Response(JSON.stringify(window.CORRERIA_TESTE.S.e), { headers: { 'Content-Type': 'application/json' } }));
  if (window.__base && /api\\/(agora|casa\\/graficos)(\\?|$)/.test(r)) return new Promise(() => {});
  return vai(u, o); };"""
# o caso: a base de novo, o que muda (o corpo de uma função com S, e, T e x), o desenho e o que se lê
CASE_ONE = """([js, ler, x]) => {
  const T = window.CORRERIA_TESTE, S = T.S;
  window.__base = window.__base || JSON.stringify(S.e);
  if (window.__casa) window.appsDoSite.casa = window.__casa; else window.__casa = window.appsDoSite.casa;
  S.e = JSON.parse(window.__base);
  Object.assign(S, { tela: '', aba: 'apps', janela: null, form: {}, num: {}, outro: {}, busca: {} });
  new Function('S', 'e', 'T', 'x', js)(S, S.e, T, x);
  T.render();
  const limpo = t => t.replace(/\\u2060/g, '').replace(/\\s+/g, ' ').replace(/ ([.,:;!?])/g, '$1').trim();
  if (ler.startsWith('=')) { const v = new Function('S', 'return ' + ler.slice(1))(S); return typeof v === 'string' ? limpo(v) : v; }
  const el = document.querySelector(ler);
  return el ? limpo(el.innerText) : null;
}"""


class Screens(Base):
    """A tela desenhada em cada estado da tabela; o teste que troca pedidos ou toca nos botões abre a página dele (abrir)."""

    def open_(self, *a, before=None, **kw):
        def everything(pg):
            pg.add_init_script(STOPPED)
            if before:
                before(pg)
        super().open_(*a, before=everything, **kw)

    def drawing(self, js, read="#app", x=None):
        """O que a pessoa lê em `ler` (um seletor), numa linha só, depois do que muda; com «=» na frente, o valor de uma expressão. Sem o elemento, None."""
        return self.pg.evaluate(CASE_ONE, [js, read, x])

    def table(self, read, cases, before=""):
        """casos: [(o que muda, [os textos que aparecem], [os que não aparecem])]; antes: o que muda em todos."""
        for js, has, *no in cases:
            with self.subTest(js):
                t = self.drawing(before + js, read)
                if has is None:
                    self.assertIsNone(t, "não aparece")
                    continue
                self.assertIsNotNone(t, f"{read} não está na tela")
                for x in has:
                    self.assertIn(x, t)
                for x in (no[0] if no else ()):
                    self.assertNotIn(x, t)

    def play(self, a, **ds):
        """O toque num botão com esta ação (data-a) e estes data-*, como se ele estivesse na tela."""
        self.pg.evaluate("""([a, ds]) => { const b = document.createElement('button'); b.dataset.a = a; Object.assign(b.dataset, ds);
            const d = document.createElement('div'); d.appendChild(b); document.body.appendChild(d); b.click(); d.remove(); }""", [a, ds])

    def without_home(self, ha=False, devices=False):
        """O corpo que põe a tela no site do CorrerIA, sem o Home Assistant (ou só com os aparelhos)."""
        return f"window.appsDoSite.casa = () => ({{ ...window.__casa(), ha: {str(ha).lower()}, aparelhos: {str(devices).lower()} }});"

    def sent_items(self, default_value, response=None):
        """Os corpos dos POST desta rota, em ordem; resposta: o JSON (ou uma função do corpo; um texto é o erro). Sem ela, vai ao servidor."""
        item_list = []

        def post(r):
            body = r.post_data_json
            item_list.append(body)
            return response(body) if callable(response) else response

        def route(route):
            if route.request.method != "POST":
                return route.fallback()
            x = post(route.request)
            if x is None:
                return route.continue_()
            if isinstance(x, str):
                return route.fulfill(status=500, json={"erro": x})
            route.fulfill(json=x)
            return None
        self.pg.route(default_value, route)
        return item_list


class Drawings(Screens):
    """Os testes que só desenham: a página abre uma vez e serve a classe inteira."""
    page_alone = None

    def setUp(self):
        c = type(self)
        if c.page_alone is None:
            super().setUp()
            pg = self.nav.new_page(viewport={"width": 390, "height": 844}, color_scheme="dark")
            c.addClassCleanup(pg.close)
            c.addClassCleanup(setattr, c, "page_alone", None)
            c.its_errors = []
            pg.on("pageerror", lambda e: c.its_errors.append(str(e)))
            pg.set_default_timeout(5000)
            pg.add_init_script(STOPPED)
            pg.goto(self.url)
            pg.wait_for_selector("#ch-txt")
            c.page_alone = pg
        self.pg, self.errors = c.page_alone, c.its_errors
        self.addCleanup(lambda: self.assertEqual(self.errors, [], "nenhum erro na página"))


class Taps(Screens):
    """Uma tabela de toques: o estado, o botão, o que vai ao servidor e o aviso que a pessoa lê."""

    def taps(self, cases):
        """casos: [(o que muda, a ação, os data-*, {rota: corpo} que o servidor recebe, o aviso)]; o aviso com «!» na frente é o erro da
        resposta. Sem o pedido ({}), nada foi mandado."""
        coming_items, error = [], {}

        def route(r):
            if r.request.method != "POST":
                return r.fallback()
            coming_items.append({r.request.url.split("/api/")[-1]: r.request.post_data_json})
            if error.get("x"):
                return r.fulfill(status=500, json={"erro": error["x"]})
            r.fulfill(json=error.get("ok") or {})
            return None
        self.pg.route("**/api/**", route)
        for js, a, ds, send, notice, *response in cases:
            with self.subTest(f"{a} {ds}"):
                coming_items.clear()
                error["x"] = notice[1:] if notice.startswith("!") else ""
                error["ok"] = response[0] if response else None
                self.drawing(js)
                self.pg.evaluate("window.__avisos = []")
                self.play(a, **ds)
                if notice:
                    self.saw(notice.lstrip("!"))
                else:
                    self.when(lambda: coming_items or not send, 5)
                self.assertEqual(coming_items, [{k: v} for k, v in send.items()])
