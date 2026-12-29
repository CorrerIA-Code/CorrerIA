"""O apoio dos tests/test_screen_cov_*.py: uma tela desenhada em vários estados, numa página só.

O estado que o servidor mandou fica guardado (a base), e cada caso começa dela: o que muda, o desenho e a leitura vão numa ida só à
página. Assim uma tabela de estados custa milissegundos, sem esperar o relógio. Pessoas, números e valores inventados (Ana, Beto)."""
from tests.test_screen_states import Base  # noqa: F401 (o S é dos testes que gravam no servidor)

# depois do primeiro desenho, a leitura de poucos em poucos segundos traz o mesmo estado, e a dos Gráficos espera: o que o teste pôs na
# tela fica até o caso seguinte
PARADO = """const vai = window.fetch; window.fetch = (u, o) => { const r = String(u);
  if (window.__base && r.endsWith('api/estado')) return Promise.resolve(new Response(JSON.stringify(window.CORRERIA_TESTE.S.e), { headers: { 'Content-Type': 'application/json' } }));
  if (window.__base && /api\\/(agora|casa\\/graficos)(\\?|$)/.test(r)) return new Promise(() => {});
  return vai(u, o); };"""
# o caso: a base de novo, o que muda (o corpo de uma função com S, e, T e x), o desenho e o que se lê
CASO = """([js, ler, x]) => {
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


class Telas(Base):
    """A tela desenhada em cada estado da tabela; o teste que troca pedidos ou toca nos botões abre a página dele (abrir)."""

    def abrir(self, *a, antes=None, **kw):
        def tudo(pg):
            pg.add_init_script(PARADO)
            if antes:
                antes(pg)
        super().abrir(*a, antes=tudo, **kw)

    def desenho(self, js, ler="#app", x=None):
        """O que a pessoa lê em `ler` (um seletor), numa linha só, depois do que muda; com «=» na frente, o valor de uma expressão. Sem o elemento, None."""
        return self.pg.evaluate(CASO, [js, ler, x])

    def tabela(self, ler, casos, antes=""):
        """casos: [(o que muda, [os textos que aparecem], [os que não aparecem])]; antes: o que muda em todos."""
        for js, tem, *nao in casos:
            with self.subTest(js):
                t = self.desenho(antes + js, ler)
                if tem is None:
                    self.assertIsNone(t, "não aparece")
                    continue
                self.assertIsNotNone(t, f"{ler} não está na tela")
                for x in tem:
                    self.assertIn(x, t)
                for x in (nao[0] if nao else ()):
                    self.assertNotIn(x, t)

    def tocar(self, a, **ds):
        """O toque num botão com esta ação (data-a) e estes data-*, como se ele estivesse na tela."""
        self.pg.evaluate("""([a, ds]) => { const b = document.createElement('button'); b.dataset.a = a; Object.assign(b.dataset, ds);
            const d = document.createElement('div'); d.appendChild(b); document.body.appendChild(d); b.click(); d.remove(); }""", [a, ds])

    def sem_a_casa(self, ha=False, aparelhos=False):
        """O corpo que põe a tela no site do CorrerIA, sem o Home Assistant (ou só com os aparelhos)."""
        return f"window.appsDoSite.casa = () => ({{ ...window.__casa(), ha: {str(ha).lower()}, aparelhos: {str(aparelhos).lower()} }});"

    def mandados(self, padrao, resposta=None):
        """Os corpos dos POST desta rota, em ordem; resposta: o JSON (ou uma função do corpo; um texto é o erro). Sem ela, vai ao servidor."""
        lista = []

        def post(r):
            corpo = r.post_data_json
            lista.append(corpo)
            return resposta(corpo) if callable(resposta) else resposta

        def rota(route):
            if route.request.method != "POST":
                return route.fallback()
            x = post(route.request)
            if x is None:
                return route.continue_()
            if isinstance(x, str):
                return route.fulfill(status=500, json={"erro": x})
            route.fulfill(json=x)
            return None
        self.pg.route(padrao, rota)
        return lista


class Desenhos(Telas):
    """Os testes que só desenham: a página abre uma vez e serve a classe inteira."""
    pagina_so = None

    def setUp(self):
        c = type(self)
        if c.pagina_so is None:
            super().setUp()
            pg = self.nav.new_page(viewport={"width": 390, "height": 844}, color_scheme="dark")
            c.addClassCleanup(pg.close)
            c.addClassCleanup(setattr, c, "pagina_so", None)
            c.erros_dela = []
            pg.on("pageerror", lambda e: c.erros_dela.append(str(e)))
            pg.set_default_timeout(5000)
            pg.add_init_script(PARADO)
            pg.goto(self.url)
            pg.wait_for_selector("#ch-txt")
            c.pagina_so = pg
        self.pg, self.erros = c.pagina_so, c.erros_dela
        self.addCleanup(lambda: self.assertEqual(self.erros, [], "nenhum erro na página"))


class Toques(Telas):
    """Uma tabela de toques: o estado, o botão, o que vai ao servidor e o aviso que a pessoa lê."""

    def toques(self, casos):
        """casos: [(o que muda, a ação, os data-*, {rota: corpo} que o servidor recebe, o aviso)]; o aviso com «!» na frente é o erro da
        resposta. Sem o pedido ({}), nada foi mandado."""
        vindos, erro = [], {}

        def rota(r):
            if r.request.method != "POST":
                return r.fallback()
            vindos.append({r.request.url.split("/api/")[-1]: r.request.post_data_json})
            if erro.get("x"):
                return r.fulfill(status=500, json={"erro": erro["x"]})
            r.fulfill(json=erro.get("ok") or {})
            return None
        self.pg.route("**/api/**", rota)
        for js, a, ds, manda, aviso, *resposta in casos:
            with self.subTest(f"{a} {ds}"):
                vindos.clear()
                erro["x"] = aviso[1:] if aviso.startswith("!") else ""
                erro["ok"] = resposta[0] if resposta else None
                self.desenho(js)
                self.pg.evaluate("window.__avisos = []")
                self.tocar(a, **ds)
                if aviso:
                    self.viu(aviso.lstrip("!"))
                else:
                    self.quando(lambda: vindos or not manda, 5)
                self.assertEqual(vindos, [{k: v} for k, v in manda.items()])
