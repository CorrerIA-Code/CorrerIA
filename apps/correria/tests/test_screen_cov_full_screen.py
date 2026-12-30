"""A Tela cheia: a nota fiscal bipada pelo leitor, a janela do Adicionar, o YouTube (a fila, o vídeo que não toca, o que a IA pede), o
Chrome virtual e a visita. O CronologIA, o player e os outros apps são de mentira; os números das notas, inventados."""
import base64
import unittest

from tests import fake_youtube_script, test_screen as T
from tests.screen_states import Screens

PANEL_UI = """<!doctype html><body style="margin:0"><p>Painel</p><script>window.__m = []; addEventListener('message', e => __m.push(e.data));
parent.postMessage({ painel: 'pronto', blocos: 9, youtube: true, tem: {} }, location.origin);</script></body>"""
PLAYER = "<!doctype html><body>Vídeo de mentira</body>"
DIALOG = """<!doctype html><body><button>Fechar</button><script>window.__m = []; addEventListener('message', e => __m.push(e.data)); parent.postMessage({ novo: 'pronto' }, location.origin);</script></body>"""
INVENTARIA = {"app": "inventario", "nome": "InventarIA", "ligado": True, "tela": "/api/hassio_ingress/inv", "painel": "/app/inventario", "novos": [{"tipo": "cupom", "nome": "Nota fiscal", "ic": "receipt"}, {"tipo": "item", "nome": "Item"}]}


def key(uf="35", yymm="2612", model="65", right=True):
    """O número de 44 algarismos de uma nota inventada, com o último (o que confere) certo ou errado."""
    n = f"{uf}{yymm}{'12345678000199'}{model}001000000123100000012"
    n = (n + "0" * 43)[:43]
    total = sum(int(d) * (2 + i % 8) for i, d in enumerate(reversed(n)))
    dv = 0 if total % 11 < 2 else 11 - total % 11
    return n + str(dv if right else (dv + 1) % 10)


class FullScreen(Screens):
    def enter(self, do_change=None, before=None, **k):
        """A Tela cheia aberta, com o painel do CronologIA pronto."""
        def state(e):
            e.update(painel="/api/hassio_ingress/cron/?painel=1", painel_cabecalho=True, cheia=True, adicionar=[dict(INVENTARIA)])
            e["apps"] = [{"app": "inventario", "nome": "InventarIA", "ferramentas": True, "assunto": "a casa"}]
            if do_change:
                do_change(e)

        def route_list(pg):
            self.replace("**/api/estado", state, pg)
            pg.route("**/api/hassio_ingress/**", lambda r: r.fulfill(body=PANEL_UI if "/cron/" in r.request.url else DIALOG, content_type="text/html"))
            pg.route("https://www.youtube.com/embed/**", lambda r: r.fulfill(body=PLAYER, content_type="text/html"))
            fake_youtube_script.serve(pg)
            pg.route("https://i.ytimg.com/**", lambda r: r.abort())
            self.answer("**/api/quadro", {"ligado": False}, pg)
            pg.add_init_script("Element.prototype.requestFullscreen = function () { return Promise.resolve(); };")
            if before:
                before(pg)
        self.open_(width=1440, height=900, before=route_list, **k)
        self.pg.click('[data-a="cheia"]')
        self.pg.wait_for_selector("body.full-screen #wall-panel[data-pronto]", state="attached")
        self.dashboard = T.wait_board(self.pg, lambda u: "/cron/" in u)

    def says(self, **d):
        """O que o painel manda para cá."""
        self.dashboard.evaluate("d => parent.postMessage(d, location.origin)", d)

    def dialog(self):
        """A janela do outro app que abriu: o caminho dela."""
        return self.pg.wait_for_selector("#add-menu-window.ready iframe").get_attribute("src")

    def close_window(self, **d):
        T.wait_board(self.pg, lambda u: "/inv/" in u).evaluate("d => parent.postMessage({ novo: 'fechou', ...d }, location.origin)", d)
        self.pg.wait_for_selector("#add-menu-window", state="detached")

    def beep(self, text, end="Enter"):
        """O leitor de código é um teclado muito rápido, com o Enter (ou o Tab, ou nada) no fim."""
        self.pg.evaluate("""([t, fim]) => { const v = [...t, ...(fim ? [fim] : [])].map(key => { const e = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true });
            document.body.dispatchEvent(e); return e.defaultPrevented; }); window.__parou = v.at(-1); }""", [text, end])


class TheScannedInvoice(FullScreen):
    def test_a_nota_bipada_abre_no_inventaria(self):
        self.enter()
        good, site = key(), "https://www.nfce.fazenda.exemplo.gov.br/consulta?p=" + key() + "|2|1"
        for text, end in ((good, "Enter"), (good, "Tab"), (good, ""), (site, "Enter")):
            with self.subTest(text[:20] + end):
                self.beep(text, end)
                src = self.dialog()
                self.assertTrue(src.startswith("/api/hassio_ingress/inv/?novo=cupom&janela=1&nfce="))
                self.assertIn(key(), src)
                self.beep(good)  # com a janela aberta, o leitor é dela
                self.close_window()
        self.assertTrue(self.pg.evaluate("(() => { window.__parou = false; return true; })()"))
        self.says(painel="nfce", texto=good)  # bipada com o foco no painel
        self.dialog()
        self.close_window()
        self.says(painel="pedir", texto=good)  # e escrita no Pedir algo
        self.dialog()
        self.close_window()

    def test_o_que_nao_e_uma_nota_nao_abre_nada(self):
        self.enter()
        for x in ("12345678", key(right=False), key(uf="99"), key(yymm="2613"), key(model="57"), "https://exemplo.com/?id=1", "uma frase qualquer", key() + "\n1"):
            self.says(painel="nfce", texto=x)
            self.beep(x)
        # o que se digita num campo, com o Ctrl, ou devagar não é o leitor
        self.pg.evaluate("""c => { const manda = (el, key, k) => el.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...k })), i = document.createElement('input');
            document.body.appendChild(i); [...c].forEach(k => manda(i, k)); manda(document.body, c[0]); manda(i, 'Enter'); i.remove();
            manda(document.body, c[0]); [...c].slice(1).forEach(k => manda(document.body, k, { ctrlKey: true })); manda(document.body, 'Enter');
            [...c].slice(0, 20).forEach(k => manda(document.body, k)); manda(document.body, 'ArrowLeft'); [...c].slice(20).forEach(k => manda(document.body, k)); manda(document.body, 'Shift'); manda(document.body, 'Enter');
            'x'.repeat(600).split('').forEach(k => manda(document.body, k)); manda(document.body, 'Enter');
            const agora = Date.now, metade = agora() + 1000; [...c].slice(0, 20).forEach(k => manda(document.body, k)); Date.now = () => metade; [...c].slice(20).forEach(k => manda(document.body, k)); manda(document.body, 'Enter'); Date.now = agora; }""", key())
        # as mensagens chegam em ordem: a boa é a primeira que abre
        self.says(painel="nfce", texto="  " + " ".join(key()[i:i + 4] for i in range(0, 44, 4)) + "  ")
        self.assertIn("nfce=" + "%20".join(key()[i:i + 4] for i in range(0, 44, 4)), self.dialog())
        self.close_window()
        self.pg.keyboard.press("Escape")
        self.pg.wait_for_selector("body:not(.full-screen)", state="attached")
        self.beep(key())  # fora da Tela cheia, o leitor não é ouvido
        self.assertEqual(self.pg.locator("#add-menu-window").count(), 0)

    def test_sem_o_inventaria_diz_o_que_falta(self):
        self.enter(lambda e: e.update(adicionar=[{**INVENTARIA, "ligado": False}]))
        self.says(painel="nfce", texto=key())
        self.dashboard.wait_for_function("() => __m.some(m => m.pedido && m.pedido.erro === 'Ligue o InventarIA para lançar notas fiscais.')")
        self.says(painel="conversa")  # na Conversa, o aviso é o de sempre
        self.pg.fill("#ch-txt", key())
        self.pg.click("#ch-pri")
        self.saw("Ligue o InventarIA para lançar notas fiscais.")

    def test_sem_a_tela_do_inventaria_vai_para_ele(self):
        self.enter(lambda e: e.update(adicionar=[{**INVENTARIA, "tela": ""}]))
        self.pg.route("**/app/inventario/novo/cupom", lambda r: r.fulfill(body="<p>InventarIA</p>", content_type="text/html"))
        self.beep(key())
        self.pg.wait_for_url("**/app/inventario/novo/cupom")


class TheAddDialog(FullScreen):
    def test_adicionar_pelo_painel(self):
        self.enter()
        self.says(painel="adicionar", x="sem número", y=10, w=100, h=40)
        self.pg.wait_for_selector("#add-menu-list")
        self.says(painel="adicionar", x=1200, y=10, w=100, h=40)  # outro toque fecha
        self.pg.wait_for_selector("#add-menu-list", state="detached")
        self.says(painel="adicionar", x=1200, y=10, w=100, h=40)
        self.pg.click('#add-menu-list .add-menu-app[data-v="inventario"]')
        self.pg.click('[data-a="ad-novo"][data-v="inventario:item"]')
        self.dialog()
        self.close_window(erro="tipo")
        self.saw("O InventarIA não tem esse cadastro. Atualize o módulo.")
        self.assertEqual(self.pg.locator("#add-menu-list").count(), 0)
        for error, spoken in (("salvar", "O InventarIA não salvou. Tente de novo."), ("", "")):
            self.says(painel="adicionar", x=1200, y=10, w=100, h=40)
            self.pg.click('#add-menu-list .add-menu-app[data-v="inventario"]')
            self.pg.click('[data-a="ad-novo"][data-v="inventario:item"]')
            self.dialog()
            self.close_window(erro=error)
            if spoken:
                self.saw(spoken)
            self.pg.wait_for_selector("#add-menu-list")  # fechada sem salvar, volta ao menu
            self.pg.keyboard.press("Escape")
            self.pg.wait_for_selector("#add-menu-list", state="detached")

    def test_com_a_visita_o_painel_esconde_o_dinheiro(self):
        self.enter(lambda e: e.update(visita={"ligada": True, "agora": False, "pode": True}))
        did_send = self.sent_items("**/api/config", {})
        self.says(painel="conversa")
        self.pg.wait_for_selector("body.full-screen:not(.collapsed)", state="attached")
        self.says(painel="visita")
        self.saw("Com visita: o dinheiro, os remédios e as contas voltam à meia-noite")
        self.pg.wait_for_selector("body.collapsed", state="attached")
        self.drawing("S.tela = ''; e.visita.agora = true; e.painel_cabecalho = true;")
        self.says(painel="visita")
        self.saw("O painel mostra tudo de novo")
        self.assertEqual(did_send, [{"visita": True}, {"visita": False}])


class ThePhotos(FullScreen):
    PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")

    def test_uma_de_cada_vez_e_a_que_nao_abre_e_pulada(self):
        ids, requested = {"x": ["f1", "f2", "f3"]}, []

        def photo(r):
            requested.append(r.request.url.rsplit("/", 1)[-1])
            r.abort() if requested[-1] == "f2" else r.fulfill(body=self.PNG, content_type="image/png")
        page = {"id": "fotos", "titulo": "Fotos", "bloco": "dir_meio", "fotos": {"n": 3, "v": "v1"}}

        def route_list(pg):
            pg.add_init_script("Math.random = () => 0; const st = window.setTimeout; window.setTimeout = (f, ms, ...a) => st(f, ms === 5000 ? 50 : ms, ...a);")  # a ordem de sempre, e a nova tentativa logo
            pg.route("**/api/fotos/*", photo)
            self.api("**/api/fotos", get=lambda r: {"v": page["fotos"]["v"], "ids": ids["x"]}, pg=pg)
        self.enter(before=route_list)
        self.pg.unroute("**/api/quadro")
        self.answer("**/api/quadro", {"ligado": True, "paginas": [page]})
        self.says(painel="pronto", blocos=9, fotos=True, tem={})
        photos = "() => __m.filter(m => m.blocos && m.blocos.dir_meio && m.blocos.dir_meio.foto).map(m => m.blocos.dir_meio.foto.split('/').pop()).filter((f, i, L) => f !== L[i - 1])"

        def did_play():
            self.says(painel="quadro", bloco="dir_meio", passo=1)  # a seta do painel: a próxima foto, quando ela já está pronta
            return len(self.dashboard.evaluate(photos)) >= 4
        self.when(did_play)
        self.assertEqual(self.dashboard.evaluate(photos)[:4], ["f1", "f3", "f1", "f3"], "todas, menos a que não abre")
        self.assertIn("f2", requested)


class TheYouTube(FullScreen):
    V = [{"id": f"video-inv-{i}", "titulo": f"Vídeo {i}", "canal": "Canal da Ana"} for i in range(3)]

    def enter_yt(self, chrome=None, data=None, before=None):
        T.S.save_config({"youtube_on": True})  # a página só deixa entrar o script do tocador com ele ligado
        self.addCleanup(T.S.save_config, {"youtube_on": False})
        self.request = {"n": 0}  # o que a IA pediu: a Tela cheia pergunta a cada 3 s (aqui, a cada 100 ms)
        self.data = {"chave": True, "recentes": []} if data is None else data

        def route_list(pg):
            pg.add_init_script("const si = window.setInterval; window.setInterval = (f, ms, ...a) => si(f, ms === 3000 ? 100 : ms, ...a);")
            self.api("**/api/youtube", get=lambda r: self.data, pg=pg)
            self.api("**/api/youtube/pedido", get=lambda r: self.request, pg=pg)
            if before:
                before(pg)
        self.enter(lambda e: e.update(youtube={"ligado": True, "chave": "x"}, chrome=chrome or {}), route_list)
        self.says(painel="youtube")
        self.pg.wait_for_selector("#yt-q")

    def player(self, expression):
        """O tocador de mentira (fake_youtube_script.py), já tocando."""
        self.pg.wait_for_function("() => window.__player && !window.__player.gone && window.__player.state === 1")
        return self.pg.evaluate(f"() => {{ const p = window.__player; return {expression}; }}")

    def title(self, t):
        self.pg.wait_for_function("t => document.querySelector('.yt-heading').innerText.trim() === t", arg=t)

    def test_a_busca_a_fila_e_o_video_que_nao_toca(self):
        self.enter_yt(before=lambda pg: (self.answer("**/api/youtube/buscar?**", {"resultados": self.V}, pg),
                                         self.api("**/api/youtube/abrir", post=lambda r: {"video": {**self.V[0]}, "recentes": self.V[:1] + [{"id": "", "lista": "PL-inventada", "titulo": ""}]}, pg=pg)))
        self.pg.click('[data-a="yt-ir"]')  # sem nada escrito, nada
        self.pg.fill("#yt-q", "receita de bolo")
        self.pg.click('[data-a="yt-ir"]')
        self.pg.click('.yt-list [data-id="video-inv-0"]')
        self.assertIn("playlist=video-inv-0%2Cvideo-inv-1%2Cvideo-inv-2", self.pg.wait_for_selector("#yt .yt-screen iframe").get_attribute("src"))
        self.title("Vídeo 0")
        # na fila, o que não toca aqui dá a vez ao seguinte, com o título dele; no último, a frase
        self.player("p.fail(150)")
        self.title("Vídeo 1")
        self.assertEqual(self.player("p.called"), ["nextVideo"])
        self.assertEqual(self.pg.locator(".yt-error:visible").count(), 0)
        self.player("p.nextVideo()")
        self.pg.wait_for_selector('[data-a="yt-proxima"]', state="detached")
        self.player("p.fail('sem número')")
        self.sees(".yt-error", "Este vídeo não toca fora do YouTube.")
        self.pg.click('[data-a="yt-outro"]')
        self.sees(".yt-choice", "Recentes", "Vídeo do YouTube")

    def test_o_que_estava_aberto_nao_carrega(self):
        """Os Recentes que não vieram: a frase, e o link colado continua tocando; o Ampliar e o Fechar seguidos deixam a Tela cheia como estava."""
        self.enter_yt(data="O YouTube não respondeu.", chrome={"disponivel": True, "ligado": True},
                       before=lambda pg: self.api("**/api/youtube/abrir", post=lambda r: {"video": {**self.V[0], "embutivel": False}, "recentes": []}, pg=pg))
        self.sees(".yt-choice", "O YouTube não respondeu.")
        self.pg.fill("#yt-q", "https://youtu.be/video-inv-0")
        self.pg.click('[data-a="yt-ir"]')
        self.sees(".yt-error", "Este vídeo não toca fora do YouTube.", "Assistir no Chrome virtual")
        self.pg.click('.yt-header [data-a="yt-amplo"]')
        self.pg.wait_for_selector("body.yt-wide", state="attached")
        self.play("yt-fechar")
        self.pg.wait_for_selector("body.full-screen:not(.yt-on):not(.yt-wide)", state="attached")
        self.assertFalse(self.pg.evaluate("!!(history.state || {}).ytAmplo && window.CORRERIA_TESTE.S.cheia === false"))

    def test_o_que_a_ia_pede_toca_na_hora(self):
        self.enter_yt()
        self.request = {"n": 1, "video": {**self.V[0]}}
        self.title("Vídeo 0")
        self.player("true")
        # o pedido seguinte ficava com o título do vídeo de antes
        self.request = {"n": 2, "video": {**self.V[1], "embutivel": False}}
        self.title("Vídeo 1")
        self.sees(".yt-error", "Este vídeo não toca fora do YouTube.")
        self.request = {"n": 3, "video": {"id": "", "lista": "PL-inventada", "titulo": "A lista da Ana", "inicio": 5}}
        self.title("A lista da Ana")
        src = self.pg.wait_for_selector("#yt .yt-screen iframe").get_attribute("src")
        self.assertIn("/embed/videoseries?", src)
        self.assertIn("list=PL-inventada", src)
        self.assertIn("start=5", src)
        self.says(painel="youtube")
        self.pg.wait_for_selector("body:not(.yt-on)", state="attached")

    def test_o_que_falha_no_youtube(self):
        error = {"abrir": "Esse link não é de um vídeo.", "buscar": "O YouTube não respondeu."}
        self.enter_yt(before=lambda pg: (self.fail_now("**/api/youtube/buscar?**", error["buscar"], pg=pg), self.fail_now("**/api/youtube/abrir", error["abrir"], pg=pg)))
        self.pg.fill("#yt-q", "bolo")
        self.pg.click('[data-a="yt-ir"]')
        self.sees(".yt-choice", error["buscar"])
        self.pg.fill("#yt-q", "https://youtu.be/video-inv-0")
        self.pg.click('[data-a="yt-ir"]')
        self.sees(".yt-choice", error["abrir"])

    def test_o_chrome_virtual(self):
        r = {"ligar": {"erro": "Falta memória neste computador."}, "chrome": {}, "parou": 0}

        def route_list(pg):
            self.api("**/api/chrome/ligar", post=lambda q: r["ligar"], pg=pg)
            self.api("**/api/chrome/parar", post=lambda q: (r.update(parou=r["parou"] + 1), {})[1], pg=pg)
            self.api("**/api/chrome/tela", post="O neko não respondeu.", pg=pg)
            self.api("**/api/chrome?tocando=1", get=lambda q: r["chrome"], pg=pg)
            pg.route("**/chrome/?embed=1", lambda q: q.fulfill(body="<p>Neko</p>", content_type="text/html"))
            pg.add_init_script("const s2 = window.setInterval; window.setInterval = (f, ms, ...a) => { if (f.name === 'fsCheck') window.__conferir = f; return s2(f, ms, ...a); };")
        self.enter_yt({"disponivel": True, "ligado": True, "minutos": 5}, before=route_list)
        self.pg.click('[data-a="yt-modo"]')
        self.sees(".yt-choice", "Falta memória neste computador.")
        r["ligar"] = {"pronto": True}
        self.pg.click('[data-a="yt-nv-tentar"]')
        self.pg.wait_for_selector('#yt iframe[title="Chrome virtual"]')
        # sem ninguém mexer: com um vídeo tocando, fica; parado, fecha e desliga
        after = "async () => { const n = Date.now; Date.now = () => n() + 6 * 60000; try { await window.__conferir(); } finally { Date.now = n; } }"
        self.pg.evaluate("window.__conferir()")
        r["chrome"] = {"tocando": True}
        self.pg.evaluate(after)
        self.assertEqual(r["parou"], 0)
        self.assertEqual(self.pg.locator('#yt iframe[title="Chrome virtual"]').count(), 1)
        r["chrome"] = "Caiu."
        self.pg.evaluate("window.dispatchEvent(new Event('x')); (" + after.replace("6 * 60000", "20 * 60000") + ")()")
        self.assertEqual(r["parou"], 0)
        r["chrome"] = {}
        self.pg.evaluate("(" + after.replace("6 * 60000", "40 * 60000") + ")()")
        self.saw("Chrome virtual fechado depois de 5 minutos sem uso.")
        self.pg.wait_for_selector("body:not(.yt-on)", state="attached")
        self.when(lambda: r["parou"])
        self.assertEqual(r["parou"], 1)


if __name__ == "__main__":
    unittest.main()
