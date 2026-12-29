"""O que os tests/test_screen_cov_*.py usam: uma página só por classe, com o servidor de verdade e as respostas que o caso trocar. `troca` diz o que
muda: a rota de leitura («estado», «lojas») ou a de gravar («POST ajustes»), com uma função que mexe no que o servidor disse, o que responder no
lugar, uma frase (o servidor recusa com ela) ou SEM_REDE. O que a tela grava fica em `mandados`, e os avisos que apareceram, em `avisos`. A casa é
inventada (Ana e Beto)."""
import re
import unittest

from tests import support, test_screen as T
from tests.support import S

SEM_REDE = object()


class Telas(unittest.TestCase):
    largura, tema, toque = 390, "light", False

    @classmethod
    def setUpClass(cls):
        T.TestTela.setUpClass.__func__(cls)
        cls.troca, cls.mandados, cls.erros = {}, [], []
        cls.pg = pg = cls.nav.new_page(viewport={"width": cls.largura, "height": 800}, color_scheme=cls.tema, has_touch=cls.toque, is_mobile=cls.toque)
        pg.set_default_timeout(8000)
        pg.on("pageerror", lambda e: cls.erros.append(str(e)))
        pg.add_init_script("""window.__avisos = []; addEventListener('DOMContentLoaded', () => { const t = document.querySelector('#toast');
            if (t) new MutationObserver(() => { const x = t.querySelector('.toast-t'); if (x) window.__avisos.push(x.textContent); }).observe(t, { childList: true, subtree: true }); });""")
        support.filtros_abertos(pg)
        pg.route(re.compile(re.escape(cls.base) + "/api/"), cls.responder)

    tearDownClass = classmethod(T.TestTela.tearDownClass.__func__)

    @classmethod
    def responder(cls, rota):
        ped = rota.request
        nome = ped.url[len(cls.base) + 5:].split("?")[0]
        if ped.method == "POST":
            cls.mandados.append((nome, ped.post_data_json))
            nome = "POST " + nome
        x = cls.troca.get(nome)
        if x is None:
            return rota.continue_()
        if x is SEM_REDE:
            return rota.abort()
        if isinstance(x, str):
            return rota.fulfill(status=409, json={"erro": x})
        if callable(x):
            j = rota.fetch().json()
            x(j)
            return rota.fulfill(json=j)
        rota.fulfill(json=x)
        return None

    def setUp(self):
        self.pg.goto("about:blank")  # nada do teste de antes pede mais nada
        support.limpar()
        support.fixar_hoje(self)
        S.guardar_chave(support.CHAVE)
        S.guardar_igdb(support.IGDB_ID, support.IGDB_SEGREDO)
        self.troca.clear()
        self.mandados.clear()
        self.erros.clear()
        self.addCleanup(lambda: self.assertEqual(self.erros, [], "nenhum erro na página"))
        self.casa()

    def casa(self):
        """O que a classe põe na casa antes de cada teste."""

    def por(self, *titulos):
        """Põe na lista (tipo, número, situação) e devolve os ids."""
        return [S.adicionar({"tipo": t, "igdb" if t == "jogo" else "tmdb": n, "situacao": s}, "person.ana")["titulo"]["id"] for t, n, s in titulos]

    def abrir(self, estado=None, guardado=None, caminho="/"):
        """Abre o app. estado: a função que mexe no /api/estado; guardado: o que o aparelho lembra."""
        if estado:
            self.troca["estado"] = estado
        self.pg.goto(self.base + "/icon.svg")
        self.pg.evaluate("g => { localStorage.clear(); for (const [k, v] of Object.entries(g)) localStorage.setItem(k, v); }", guardado or {})
        self.pg.goto(self.base + caminho)
        self.pg.wait_for_selector("#app .card, #app .boot [data-a]")
        return self.pg

    def ir(self, tela):
        self.pg.click("[data-v=mais] >> visible=true")
        self.pg.click(f"#app [data-a=ir-{tela}]")

    def config(self, aba="integracoes", estado=None):
        pg = self.abrir(estado, {"odisseia-aba": aba})
        self.ir("config")
        pg.wait_for_selector(f"[data-a=aba][data-v={aba}].on")
        return pg

    def ve(self, sel, *textos):
        """Espera cada texto aparecer em `sel` (os espaços juntos, sem o que não quebra)."""
        for t in textos:
            try:
                self.pg.wait_for_function("([s, t]) => [...document.querySelectorAll(s)].some(e => e.innerText.replace(/\\s+/g, ' ').includes(t))", arg=[sel, t])
            except Exception:
                self.fail(f"«{t}» em {sel}: {self.pg.locator(sel).all_inner_texts()}")

    def nao_ve(self, sel, texto):
        self.assertNotIn(texto, " ".join(" ".join(self.pg.locator(sel).all_inner_texts()).split()))

    def avisos(self):
        return self.pg.evaluate("window.__avisos")

    def avisou(self, texto):
        try:
            self.pg.wait_for_function("t => window.__avisos.includes(t)", arg=texto)
        except Exception:
            self.fail(f"o aviso «{texto}» não veio: {self.avisos()}")
        self.pg.evaluate("() => { window.__avisos.length = 0; }")

    def recusa(self, sel, rota, frase="A casa inventada recusou."):
        """O servidor recusa a rota: o toque em `sel` diz a frase dele, e o botão volta a valer."""
        self.troca["POST " + rota] = frase
        self.pg.click(sel)
        self.avisou(frase)
        self.troca.pop("POST " + rota)
        if self.pg.locator(sel).count():
            self.assertTrue(self.pg.locator(sel).first.is_enabled(), f"{sel}: o botão volta")

    def desfazer(self, rota="titulo", frase="Não deu para desfazer."):
        """O Desfazer do aviso, com o servidor recusando."""
        self.troca["POST " + rota] = frase
        self.pg.click("#toast .toast-a")
        self.avisou(frase)
        self.troca.pop("POST " + rota)
