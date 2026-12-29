"""OdisseIA: o www/already-seen.js, colado no Console do site de um streaming, numa página de mentira com as travas das de verdade (a CSP e o Trusted
Types). Os quatro jeitos de dizer o que já foi visto, a fileira escolhida na página, a planilha que o Importar lê, o relato sem nenhum título e o
Fechar que devolve tudo. Serviços, títulos e dias inventados."""
import datetime as dt
import json
import os
import unittest

from tests import test_screen as T
import tests.support  # põe o app no caminho

assert tests.support

from services import watch_history as A

with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "www", "already-seen.js"), encoding="utf-8") as f:
    PROGRAMA = f.read()
SITE = "https://play.streaming-lume.example/"
CSP = "default-src 'none'; script-src 'nonce-n1'; connect-src 'self'; style-src 'nonce-n1'; require-trusted-types-for 'script'"
PAGINA = """<!doctype html><html lang="pt-BR"><title>Lume</title><style nonce="n1">.f{display:flex;gap:8px}.f a{width:90px;height:60px;background:#345;color:#fff}</style>
<script type="application/json">{"props":{"items":[{"title":"Filme da Casa","type":"movie","isWatched":true}]}}</script>
<main><h2>Assistir de novo</h2><div class="f" id="f"><div><a href="/x/1" aria-label="Farol Antigo. Selecione para mais detalhes"></a></div><div><a href="/x/2"><img alt="Ilha do Vento"></a></div>
<div><a href="/x/3"><h3>Neve em Março</h3></a></div></div><p id="p">Nada aqui</p></main></html>"""
# cada um como o serviço manda: a lista com os relacionados à parte; o nome num pedido e o andamento noutro; o vídeo com o título dentro; e um campo só
LISTA = {"data": [
    {"id": "e1", "type": "video", "attributes": {"name": "A Partida", "videoType": "EPISODE", "seasonNumber": 1, "episodeNumber": 1, "runtime": 3000,
                                                 "viewingHistory": {"viewed": True, "completed": True, "position": 2990, "lastReportedTimestamp": "2026-11-03T15:20:00Z"}},
     "relationships": {"show": {"data": {"id": "s1", "type": "show"}}}},
    {"id": "e2", "type": "video", "attributes": {"name": "À Deriva", "videoType": "EPISODE", "seasonNumber": 1, "episodeNumber": 2, "viewingHistory": {"viewed": True, "completed": False, "position": 60}},
     "relationships": {"show": {"data": {"id": "s1", "type": "show"}}}},
    {"id": "e3", "type": "video", "attributes": {"name": "O Fim", "videoType": "EPISODE", "seasonNumber": 1, "episodeNumber": 3, "viewingHistory": {"viewed": False}},
     "relationships": {"show": {"data": {"id": "s1", "type": "show"}}}},
    {"id": "t1", "type": "video", "attributes": {"name": "Trailer", "videoType": "TRAILER", "viewingHistory": {"viewed": True, "completed": True}}}],
    "included": [{"id": "s1", "type": "show", "attributes": {"name": "Mar de Estrelas"}}]}
NOMES = {"data": {"containers": [{"items": [
    {"id": "a1b2c3d4-0001", "visuals": {"title": "A Grande Viagem"}, "personalization": {"pid": "pid-0001-aaaa"}, "type": "movie"},
    {"id": "a1b2c3d4-0002", "visuals": {"title": "Casa no Morro", "seasonNumber": "2", "episodeNumber": "4", "episodeTitle": "A Chuva"}, "personalization": {"pid": "pid-0002-bbbb"}},
    {"id": "a1b2c3d4-0003", "visuals": {"title": "Só Começado"}, "personalization": {"pid": "pid-0003-cccc"}, "type": "movie"}]}]}}
ANDAMENTO = {"data": {"entityStates": {"pid-0001-aaaa": {"progress": {"progressPercentage": 97}}, "pid-0002-bbbb": {"progress": {"progressPercentage": 100}}, "pid-0003-cccc": {"progress": {"progressPercentage": 12}}}}}
VIDEOS = {"data": {"user": {"myLastWatchedVideos": {"resources": [
    {"id": "11", "headline": "Capítulo 12", "kind": "episode", "duration": 2400000, "watchedProgress": 2380000, "relatedSeasonNumber": 1, "relatedEpisodeNumber": 12, "title": {"headline": "Rua do Sol", "type": "SERIES"}},
    {"id": "12", "headline": "Noite Clara", "kind": "movie", "duration": 6000000, "watchedProgress": 5900000, "title": {"headline": "Noite Clara", "type": "MOVIE"}},
    {"id": "13", "headline": "Jornal ao vivo", "kind": "live", "duration": 1000, "watchedProgress": 1000}]}}}}


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class JaVi(unittest.TestCase):
    setUpClass = classmethod(T.TestTela.setUpClass.__func__)
    tearDownClass = classmethod(T.TestTela.tearDownClass.__func__)

    def pagina(self, largura=1280, altura=800, cola=True):
        ctx = self.nav.new_context(viewport={"width": largura, "height": altura}, timezone_id="America/Sao_Paulo", accept_downloads=True)
        self.addCleanup(ctx.close)
        pg = ctx.new_page()
        self.erros, self.pedidos = [], []
        pg.on("pageerror", lambda e: self.erros.append(str(e)))
        rotas = {"lista": LISTA, "nomes": NOMES, "andamento": ANDAMENTO, "videos": VIDEOS}

        def responde(r):
            nome = r.request.url.rsplit("/", 1)[-1]
            self.pedidos.append(nome)
            if nome in rotas:
                return r.fulfill(json=rotas[nome])
            return r.fulfill(body=PAGINA, content_type="text/html; charset=utf-8", headers={"Content-Security-Policy": CSP})
        ctx.route("**/*", responde)
        pg.goto(SITE)
        if cola:
            pg.evaluate(PROGRAMA)
        return pg

    def itens(self, pg):
        return [" | ".join(x.split("\n")) for x in pg.locator("li label").all_inner_texts()]

    def baixa(self, pg, texto):
        with pg.expect_download() as d:
            pg.click(f"button:has-text('{texto}')")
        with open(d.value.path(), "rb") as f:
            return d.value.suggested_filename, f.read()

    def busca(self, pg, nome, jeito="json"):
        pg.evaluate({"json": "(n) => fetch(n).then((r) => r.json())", "text": "(n) => fetch(n).then((r) => r.text()).then((t) => JSON.parse(t))",
                     "xhr": "(n) => new Promise((ok) => { const x = new XMLHttpRequest(); x.open('GET', n); x.responseType = 'json'; x.onload = () => ok(1); x.send(); })"}[jeito], nome)

    def test_a_lista_com_os_relacionados(self):
        pg = self.pagina()
        pg.wait_for_selector("li")
        self.assertEqual(self.itens(pg), ["Filme da Casa"], "o que a página trouxe pronto")
        self.busca(pg, "lista")
        pg.wait_for_selector("li:has-text('Mar de Estrelas')")
        self.assertEqual(sorted(self.itens(pg)[1:]), ["Mar de Estrelas | T1E1 · 03/11/2026", "Mar de Estrelas | T1E2 · começado"])
        self.assertEqual(pg.locator("li input:checked").count(), 2, "o começado vem sem marca; o que ninguém viu e o trailer, fora")
        nome, planilha = self.baixa(pg, "Baixar a lista (2)")
        self.assertEqual(nome, "ja-vi-streaminglume.csv")
        r = A.ler(planilha, "", dt.date(2026, 12, 26))
        self.assertEqual(r["linhas"], 2)
        self.assertEqual(self.erros, [])

    def test_o_nome_num_pedido_e_o_andamento_noutro(self):
        for ordem in (("nomes", "andamento"), ("andamento", "nomes")):
            with self.subTest(ordem=ordem):
                pg = self.pagina()
                for n in ordem:
                    self.busca(pg, n, "xhr")
                pg.wait_for_selector("li:has-text('Casa no Morro')")
                self.assertEqual(sorted(self.itens(pg)), ["A Grande Viagem", "Casa no Morro | T2E4", "Filme da Casa", "Só Começado | começado"])
                self.assertEqual(pg.locator("li input:checked").count(), 3)

    def test_o_video_com_o_titulo_dentro(self):
        pg = self.pagina()
        self.busca(pg, "videos", "text")
        pg.wait_for_selector("li:has-text('Rua do Sol')")
        self.assertEqual(sorted(self.itens(pg)), ["Filme da Casa", "Noite Clara", "Rua do Sol | T1E12"])
        pg.click("li:has-text('Noite Clara') label")
        _, planilha = self.baixa(pg, "Baixar a lista (2)")
        self.assertEqual(planilha.decode("utf-8-sig").splitlines(), [
            '"Título","Tipo","Temporada","Número do episódio","Episódio","Data"', '"Filme da Casa","Filme","","","",""', '"Rua do Sol","Série","1","12","Capítulo 12",""'])
        i = A.ler(planilha, "", dt.date(2026, 12, 26))["itens"]
        self.assertEqual(sorted(x["nome"] for x in i), ["Filme da Casa", "Rua do Sol"], i)

    def test_escolher_uma_fileira(self):
        for largura in (1280, 390, 320):
            with self.subTest(largura=largura):
                pg = self.pagina(largura)
                pg.click("button:has-text('Escolher uma fileira da página')")
                pg.click("#p", position={"x": 2, "y": 2})
                self.assertIn("Não achei títulos nesse lugar", pg.inner_text("[role=dialog] p"))
                pg.click("button:has-text('Escolher uma fileira da página')")
                pg.click("#f a >> nth=1", position={"x": 5, "y": 5})
                self.assertEqual(pg.url, SITE, "o toque não abre o título")
                self.assertEqual(sorted(self.itens(pg)), ["Farol Antigo", "Filme da Casa", "Ilha do Vento", "Neve em Março"])
                self.assertIn("3 títulos entraram", pg.inner_text("[role=dialog] p"))
                sobra = pg.evaluate("""() => { const c = [...document.documentElement.children].pop(), r = c.getBoundingClientRect(), s = c.shadowRoot;
                  return [r.left < 0 || r.right > innerWidth || r.top < 0 || r.bottom > innerHeight, [...s.querySelectorAll('button')].filter((b) => b.offsetHeight < 50 || b.scrollWidth > b.clientWidth).map((b) => b.textContent)]; }""")
                self.assertEqual(sobra, [False, []])
                if os.environ.get("FOTOS"):
                    pg.screenshot(path=os.path.join(os.environ["FOTOS"], f"ja-vi-{largura}.png"))

    def test_recarregar_continua_e_fechar_devolve(self):
        pg = self.pagina()
        self.busca(pg, "lista")
        pg.wait_for_selector("li:has-text('Mar de Estrelas')")
        pg.wait_for_function("() => (sessionStorage.getItem('odisseia-ja-vi') || '').includes('Mar de Estrelas')")
        pg.reload()
        pg.evaluate(PROGRAMA)
        self.assertIn("Mar de Estrelas", " ".join(self.itens(pg)), "colar de novo depois de recarregar continua de onde parou")
        pg.evaluate(PROGRAMA)
        self.assertEqual(pg.locator("[role=dialog]").count(), 1, "colar duas vezes não abre duas")
        pg.click("button:has-text('Fechar')")
        self.assertEqual(pg.evaluate("() => [JSON.parse, Response.prototype.json, XMLHttpRequest.prototype.open].map((f) => /native code/.test(Function.prototype.toString.call(f)))"), [True] * 3)
        self.assertEqual(pg.evaluate("() => [sessionStorage.length, localStorage.length, document.querySelectorAll('html > div').length]"), [0, 0, 0])
        self.busca(pg, "videos")
        self.assertEqual(pg.locator("li").count(), 0)

    def test_nao_pede_nada_e_o_relato_nao_tem_titulo(self):
        global PAGINA
        era = PAGINA
        self.addCleanup(lambda: globals().update(PAGINA=era))
        PAGINA = era.replace('"isWatched":true', '"outra":"coisa secreta"')
        pg = self.pagina()
        pg.evaluate("() => JSON.parse('{\"senha\":\"abc123\",\"a1b2c3d4e5f6g7\":{\"nome\":\"Farol Antigo\",\"n\":3,\"ok\":true}}')")
        pg.wait_for_selector("button:has-text('Baixar o relato')")
        nome, relato = self.baixa(pg, "Baixar o relato")
        r = json.loads(relato)
        self.assertEqual((nome, r["site"], r["titulos"]), ("relato-streaminglume.json", "streaminglume", 0))
        self.assertEqual({k: r["campos"].get(k) for k in (".senha", ".*.nome", ".*.n", ".*.ok")}, {".senha": "texto", ".*.nome": "texto", ".*.n": "número", ".*.ok": "sim ou não"})
        for segredo in ("abc123", "a1b2c3d4", "Farol", "coisa secreta", "Filme da Casa"):
            self.assertNotIn(segredo, relato.decode())
        self.assertEqual(self.pedidos, [""], "o programa não faz pedido nenhum")

    def test_o_programa_nao_le_segredo_nem_manda_nada(self):
        codigo = PROGRAMA[PROGRAMA.index("(() => {"):]
        for proibido in ("document.cookie", "localStorage", "fetch(", ".send(", "sendBeacon", "WebSocket", "innerHTML", "eval(", "new Function", "password", "Authorization"):
            self.assertNotIn(proibido, codigo)


if __name__ == "__main__":
    unittest.main()
