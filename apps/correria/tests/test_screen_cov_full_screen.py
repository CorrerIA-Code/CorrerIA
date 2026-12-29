"""A Tela cheia: a nota fiscal bipada pelo leitor, a janela do Adicionar, o YouTube (a fila, o vídeo que não toca, o que a IA pede), o
Chrome virtual e a visita. O CronologIA, o player e os outros apps são de mentira; os números das notas, inventados."""
import base64
import json
import unittest

from tests import test_screen as T
from tests.screen_states import Telas

PAINEL = """<!doctype html><body style="margin:0"><p>Painel</p><script>window.__m = []; addEventListener('message', e => __m.push(e.data));
parent.postMessage({ painel: 'pronto', blocos: 9, youtube: true, tem: {} }, location.origin);</script></body>"""
PLAYER = "<!doctype html><body><script>window.__m = []; addEventListener('message', e => __m.push(JSON.parse(e.data)));</script></body>"
JANELA = """<!doctype html><body><button>Fechar</button><script>window.__m = []; addEventListener('message', e => __m.push(e.data)); parent.postMessage({ novo: 'pronto' }, location.origin);</script></body>"""
INVENTARIA = {"app": "inventario", "nome": "InventarIA", "ligado": True, "tela": "/api/hassio_ingress/inv", "painel": "/app/inventario", "novos": [{"tipo": "cupom", "nome": "Nota fiscal", "ic": "receipt"}, {"tipo": "item", "nome": "Item"}]}


def chave(uf="35", aamm="2612", modelo="65", certa=True):
    """O número de 44 algarismos de uma nota inventada, com o último (o que confere) certo ou errado."""
    n = f"{uf}{aamm}{'12345678000199'}{modelo}001000000123100000012"
    n = (n + "0" * 43)[:43]
    soma = sum(int(d) * (2 + i % 8) for i, d in enumerate(reversed(n)))
    dv = 0 if soma % 11 < 2 else 11 - soma % 11
    return n + str(dv if certa else (dv + 1) % 10)


class Cheia(Telas):
    def entrar(self, mudar=None, antes=None):
        """A Tela cheia aberta, com o painel do CronologIA pronto."""
        def estado(e):
            e.update(painel="/api/hassio_ingress/cron/?painel=1", painel_cabecalho=True, cheia=True, adicionar=[dict(INVENTARIA)])
            e["apps"] = [{"app": "inventario", "nome": "InventarIA", "ferramentas": True, "assunto": "a casa"}]
            if mudar:
                mudar(e)

        def rotas(pg):
            self.trocar("**/api/estado", estado, pg)
            pg.route("**/api/hassio_ingress/**", lambda r: r.fulfill(body=PAINEL if "/cron/" in r.request.url else JANELA, content_type="text/html"))
            pg.route("https://www.youtube.com/embed/**", lambda r: r.fulfill(body=PLAYER, content_type="text/html"))
            pg.route("https://i.ytimg.com/**", lambda r: r.abort())
            self.responder("**/api/quadro", {"ligado": False}, pg)
            pg.add_init_script("Element.prototype.requestFullscreen = function () { return Promise.resolve(); };")
            if antes:
                antes(pg)
        self.abrir(largura=1440, altura=900, antes=rotas)
        self.pg.click('[data-a="cheia"]')
        self.pg.wait_for_selector("body.cheia #painel[data-pronto]", state="attached")
        self.painel = T.esperar_quadro(self.pg, lambda u: "/cron/" in u)

    def diz(self, **d):
        """O que o painel manda para cá."""
        self.painel.evaluate("d => parent.postMessage(d, location.origin)", d)

    def janela(self):
        """A janela do outro app que abriu: o caminho dela."""
        return self.pg.wait_for_selector("#nv-janela.pronto iframe").get_attribute("src")

    def fechar_janela(self, **d):
        T.esperar_quadro(self.pg, lambda u: "/inv/" in u).evaluate("d => parent.postMessage({ novo: 'fechou', ...d }, location.origin)", d)
        self.pg.wait_for_selector("#nv-janela", state="detached")

    def bipar(self, texto, fim="Enter"):
        """O leitor de código é um teclado muito rápido, com o Enter (ou o Tab, ou nada) no fim."""
        self.pg.evaluate("""([t, fim]) => { const v = [...t, ...(fim ? [fim] : [])].map(key => { const e = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true });
            document.body.dispatchEvent(e); return e.defaultPrevented; }); window.__parou = v.at(-1); }""", [texto, fim])


class ANotaBipada(Cheia):
    def test_a_nota_bipada_abre_no_inventaria(self):
        self.entrar()
        boa, site = chave(), "https://www.nfce.fazenda.exemplo.gov.br/consulta?p=" + chave() + "|2|1"
        for texto, fim in ((boa, "Enter"), (boa, "Tab"), (boa, ""), (site, "Enter")):
            with self.subTest(texto[:20] + fim):
                self.bipar(texto, fim)
                src = self.janela()
                self.assertTrue(src.startswith("/api/hassio_ingress/inv/?novo=cupom&janela=1&nfce="))
                self.assertIn(chave(), src)
                self.bipar(boa)  # com a janela aberta, o leitor é dela
                self.fechar_janela()
        self.assertTrue(self.pg.evaluate("(() => { window.__parou = false; return true; })()"))
        self.diz(painel="nfce", texto=boa)  # bipada com o foco no painel
        self.janela()
        self.fechar_janela()
        self.diz(painel="pedir", texto=boa)  # e escrita no Pedir algo
        self.janela()
        self.fechar_janela()

    def test_o_que_nao_e_uma_nota_nao_abre_nada(self):
        self.entrar()
        for x in ("12345678", chave(certa=False), chave(uf="99"), chave(aamm="2613"), chave(modelo="57"), "https://exemplo.com/?id=1", "uma frase qualquer", chave() + "\n1"):
            self.diz(painel="nfce", texto=x)
            self.bipar(x)
        # o que se digita num campo, com o Ctrl, ou devagar não é o leitor
        self.pg.evaluate("""c => { const manda = (el, key, k) => el.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...k })), i = document.createElement('input');
            document.body.appendChild(i); [...c].forEach(k => manda(i, k)); manda(document.body, c[0]); manda(i, 'Enter'); i.remove();
            manda(document.body, c[0]); [...c].slice(1).forEach(k => manda(document.body, k, { ctrlKey: true })); manda(document.body, 'Enter');
            [...c].slice(0, 20).forEach(k => manda(document.body, k)); manda(document.body, 'ArrowLeft'); [...c].slice(20).forEach(k => manda(document.body, k)); manda(document.body, 'Shift'); manda(document.body, 'Enter');
            'x'.repeat(600).split('').forEach(k => manda(document.body, k)); manda(document.body, 'Enter');
            const agora = Date.now, metade = agora() + 1000; [...c].slice(0, 20).forEach(k => manda(document.body, k)); Date.now = () => metade; [...c].slice(20).forEach(k => manda(document.body, k)); manda(document.body, 'Enter'); Date.now = agora; }""", chave())
        # as mensagens chegam em ordem: a boa é a primeira que abre
        self.diz(painel="nfce", texto="  " + " ".join(chave()[i:i + 4] for i in range(0, 44, 4)) + "  ")
        self.assertIn("nfce=" + "%20".join(chave()[i:i + 4] for i in range(0, 44, 4)), self.janela())
        self.fechar_janela()
        self.pg.keyboard.press("Escape")
        self.pg.wait_for_selector("body:not(.cheia)", state="attached")
        self.bipar(chave())  # fora da Tela cheia, o leitor não é ouvido
        self.assertEqual(self.pg.locator("#nv-janela").count(), 0)

    def test_sem_o_inventaria_diz_o_que_falta(self):
        self.entrar(lambda e: e.update(adicionar=[{**INVENTARIA, "ligado": False}]))
        self.diz(painel="nfce", texto=chave())
        self.painel.wait_for_function("() => __m.some(m => m.pedido && m.pedido.erro === 'Ligue o InventarIA para lançar notas fiscais.')")
        self.diz(painel="conversa")  # na Conversa, o aviso é o de sempre
        self.pg.fill("#ch-txt", chave())
        self.pg.click("#ch-pri")
        self.viu("Ligue o InventarIA para lançar notas fiscais.")

    def test_sem_a_tela_do_inventaria_vai_para_ele(self):
        self.entrar(lambda e: e.update(adicionar=[{**INVENTARIA, "tela": ""}]))
        self.pg.route("**/app/inventario/novo/cupom", lambda r: r.fulfill(body="<p>InventarIA</p>", content_type="text/html"))
        self.bipar(chave())
        self.pg.wait_for_url("**/app/inventario/novo/cupom")


class AJanelaDoAdicionar(Cheia):
    def test_adicionar_pelo_painel(self):
        self.entrar()
        self.diz(painel="adicionar", x="sem número", y=10, w=100, h=40)
        self.pg.wait_for_selector("#nv-menu")
        self.diz(painel="adicionar", x=1200, y=10, w=100, h=40)  # outro toque fecha
        self.pg.wait_for_selector("#nv-menu", state="detached")
        self.diz(painel="adicionar", x=1200, y=10, w=100, h=40)
        self.pg.click('#nv-menu .nv-app[data-v="inventario"]')
        self.pg.click('[data-a="ad-novo"][data-v="inventario:item"]')
        self.janela()
        self.fechar_janela(erro="tipo")
        self.viu("O InventarIA não tem esse cadastro. Atualize o módulo.")
        self.assertEqual(self.pg.locator("#nv-menu").count(), 0)
        for erro, dito in (("salvar", "O InventarIA não salvou. Tente de novo."), ("", "")):
            self.diz(painel="adicionar", x=1200, y=10, w=100, h=40)
            self.pg.click('#nv-menu .nv-app[data-v="inventario"]')
            self.pg.click('[data-a="ad-novo"][data-v="inventario:item"]')
            self.janela()
            self.fechar_janela(erro=erro)
            if dito:
                self.viu(dito)
            self.pg.wait_for_selector("#nv-menu")  # fechada sem salvar, volta ao menu
            self.pg.keyboard.press("Escape")
            self.pg.wait_for_selector("#nv-menu", state="detached")

    def test_com_a_visita_o_painel_esconde_o_dinheiro(self):
        self.entrar(lambda e: e.update(visita={"ligada": True, "agora": False, "pode": True}))
        mandou = self.mandados("**/api/config", {})
        self.diz(painel="conversa")
        self.pg.wait_for_selector("body.cheia:not(.recolhida)", state="attached")
        self.diz(painel="visita")
        self.viu("Com visita: o dinheiro, os remédios e as contas voltam à meia-noite")
        self.pg.wait_for_selector("body.recolhida", state="attached")
        self.desenho("S.tela = ''; e.visita.agora = true; e.painel_cabecalho = true;")
        self.diz(painel="visita")
        self.viu("O painel mostra tudo de novo")
        self.assertEqual(mandou, [{"visita": True}, {"visita": False}])


class AsFotos(Cheia):
    PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")

    def test_uma_de_cada_vez_e_a_que_nao_abre_e_pulada(self):
        ids, pedidas = {"x": ["f1", "f2", "f3"]}, []

        def foto(r):
            pedidas.append(r.request.url.rsplit("/", 1)[-1])
            r.abort() if pedidas[-1] == "f2" else r.fulfill(body=self.PNG, content_type="image/png")
        pagina = {"id": "fotos", "titulo": "Fotos", "bloco": "dir_meio", "fotos": {"n": 3, "v": "v1"}}

        def rotas(pg):
            pg.add_init_script("Math.random = () => 0; const st = window.setTimeout; window.setTimeout = (f, ms, ...a) => st(f, ms === 5000 ? 50 : ms, ...a);")  # a ordem de sempre, e a nova tentativa logo
            pg.route("**/api/fotos/*", foto)
            self.api("**/api/fotos", get=lambda r: {"v": pagina["fotos"]["v"], "ids": ids["x"]}, pg=pg)
        self.entrar(antes=rotas)
        self.pg.unroute("**/api/quadro")
        self.responder("**/api/quadro", {"ligado": True, "paginas": [pagina]})
        self.diz(painel="pronto", blocos=9, fotos=True, tem={})
        fotos = "() => __m.filter(m => m.blocos && m.blocos.dir_meio && m.blocos.dir_meio.foto).map(m => m.blocos.dir_meio.foto.split('/').pop()).filter((f, i, L) => f !== L[i - 1])"

        def tocou():
            self.diz(painel="quadro", bloco="dir_meio", passo=1)  # a seta do painel: a próxima foto, quando ela já está pronta
            return len(self.painel.evaluate(fotos)) >= 4
        self.quando(tocou)
        self.assertEqual(self.painel.evaluate(fotos)[:4], ["f1", "f3", "f1", "f3"], "todas, menos a que não abre")
        self.assertIn("f2", pedidas)


class OYouTube(Cheia):
    V = [{"id": f"video-inv-{i}", "titulo": f"Vídeo {i}", "canal": "Canal da Ana"} for i in range(3)]

    def entrar_yt(self, chrome=None, dados=None, antes=None):
        self.pedido = {"n": 0}  # o que a IA pediu: a Tela cheia pergunta a cada 3 s (aqui, a cada 100 ms)
        self.dados = {"chave": True, "recentes": []} if dados is None else dados

        def rotas(pg):
            pg.add_init_script("const si = window.setInterval; window.setInterval = (f, ms, ...a) => si(f, ms === 3000 ? 100 : ms, ...a);")
            self.api("**/api/youtube", get=lambda r: self.dados, pg=pg)
            self.api("**/api/youtube/pedido", get=lambda r: self.pedido, pg=pg)
            if antes:
                antes(pg)
        self.entrar(lambda e: e.update(youtube={"ligado": True, "chave": "x"}, chrome=chrome or {}), rotas)
        self.diz(painel="youtube")
        self.pg.wait_for_selector("#yt-q")

    def player(self):
        return T.esperar_quadro(self.pg, lambda u: "youtube.com/embed" in u)

    def conta(self, x):
        self.player().evaluate("d => parent.postMessage(d, '*')", x if isinstance(x, str) else json.dumps(x))

    def titulo(self, t):
        self.pg.wait_for_function("t => document.querySelector('.yt-tit').innerText.trim() === t", arg=t)

    def test_a_busca_a_fila_e_o_video_que_nao_toca(self):
        self.entrar_yt(antes=lambda pg: (self.responder("**/api/youtube/buscar?**", {"resultados": self.V}, pg),
                                         self.api("**/api/youtube/abrir", post=lambda r: {"video": {**self.V[0]}, "recentes": self.V[:1] + [{"id": "", "lista": "PL-inventada", "titulo": ""}]}, pg=pg)))
        self.pg.click('[data-a="yt-ir"]')  # sem nada escrito, nada
        self.pg.fill("#yt-q", "receita de bolo")
        self.pg.click('[data-a="yt-ir"]')
        self.pg.click('.yt-lista [data-id="video-inv-0"]')
        self.assertIn("playlist=video-inv-1%2Cvideo-inv-2", self.pg.wait_for_selector("#yt .yt-tela iframe").get_attribute("src"))
        self.conta("isto não é do player {")
        self.conta("null")
        self.conta({"event": "infoDelivery"})
        self.conta({"event": "infoDelivery", "info": {"videoData": {"title": "Vídeo 1 de verdade"}, "playlist": ["a", "b", "c"], "playlistIndex": 1, "playerState": 1}})
        self.titulo("Vídeo 1 de verdade")
        # na fila, o que não toca aqui dá a vez ao seguinte; no último, a frase
        self.conta({"event": "onError", "info": 150})
        self.player().wait_for_function("() => __m.some(m => m.func === 'nextVideo')")
        self.assertEqual(self.pg.locator(".yt-erro:visible").count(), 0)
        self.conta({"event": "infoDelivery", "info": {"playlist": ["a", "b", "c"], "playlistIndex": 2}})
        self.pg.wait_for_selector('[data-a="yt-proxima"]', state="detached")
        self.conta({"event": "onError", "info": "sem número"})
        self.ve(".yt-erro", "Este vídeo não toca fora do YouTube.")
        self.pg.click('[data-a="yt-outro"]')
        self.ve(".yt-escolha", "Recentes", "Vídeo do YouTube")

    def test_o_que_estava_aberto_nao_carrega(self):
        """Os Recentes que não vieram: a frase, e o link colado continua tocando; o Ampliar e o Fechar seguidos deixam a Tela cheia como estava."""
        self.entrar_yt(dados="O YouTube não respondeu.", chrome={"disponivel": True, "ligado": True},
                       antes=lambda pg: self.api("**/api/youtube/abrir", post=lambda r: {"video": {**self.V[0], "embutivel": False}, "recentes": []}, pg=pg))
        self.ve(".yt-escolha", "O YouTube não respondeu.")
        self.pg.fill("#yt-q", "https://youtu.be/video-inv-0")
        self.pg.click('[data-a="yt-ir"]')
        self.ve(".yt-erro", "Este vídeo não toca fora do YouTube.", "Assistir no Chrome virtual")
        self.pg.click('.yt-cab [data-a="yt-amplo"]')
        self.pg.wait_for_selector("body.yt-amplo", state="attached")
        self.tocar("yt-fechar")
        self.pg.wait_for_selector("body.cheia:not(.yt-on):not(.yt-amplo)", state="attached")
        self.assertFalse(self.pg.evaluate("!!(history.state || {}).ytAmplo && window.CORRERIA_TESTE.S.cheia === false"))

    def test_o_que_a_ia_pede_toca_na_hora(self):
        self.entrar_yt()
        self.pedido = {"n": 1, "video": {**self.V[0]}}
        self.titulo("Vídeo 0")
        self.conta({"event": "infoDelivery", "info": {"videoData": {"title": "Vídeo 0 no player"}}})
        self.titulo("Vídeo 0 no player")
        # o pedido seguinte ficava com o título do vídeo de antes
        self.pedido = {"n": 2, "video": {**self.V[1], "embutivel": False}}
        self.titulo("Vídeo 1")
        self.ve(".yt-erro", "Este vídeo não toca fora do YouTube.")
        self.pedido = {"n": 3, "video": {"id": "", "lista": "PL-inventada", "titulo": "A lista da Ana", "inicio": 5}}
        self.titulo("A lista da Ana")
        src = self.pg.wait_for_selector("#yt .yt-tela iframe").get_attribute("src")
        self.assertIn("/embed/videoseries?", src)
        self.assertIn("list=PL-inventada", src)
        self.assertIn("start=5", src)
        self.diz(painel="youtube")
        self.pg.wait_for_selector("body:not(.yt-on)", state="attached")

    def test_o_que_falha_no_youtube(self):
        erro = {"abrir": "Esse link não é de um vídeo.", "buscar": "O YouTube não respondeu."}
        self.entrar_yt(antes=lambda pg: (self.falhar("**/api/youtube/buscar?**", erro["buscar"], pg=pg), self.falhar("**/api/youtube/abrir", erro["abrir"], pg=pg)))
        self.pg.fill("#yt-q", "bolo")
        self.pg.click('[data-a="yt-ir"]')
        self.ve(".yt-escolha", erro["buscar"])
        self.pg.fill("#yt-q", "https://youtu.be/video-inv-0")
        self.pg.click('[data-a="yt-ir"]')
        self.ve(".yt-escolha", erro["abrir"])

    def test_o_chrome_virtual(self):
        r = {"ligar": {"erro": "Falta memória neste computador."}, "chrome": {}, "parou": 0}

        def rotas(pg):
            self.api("**/api/chrome/ligar", post=lambda q: r["ligar"], pg=pg)
            self.api("**/api/chrome/parar", post=lambda q: (r.update(parou=r["parou"] + 1), {})[1], pg=pg)
            self.api("**/api/chrome/tela", post="O neko não respondeu.", pg=pg)
            self.api("**/api/chrome?tocando=1", get=lambda q: r["chrome"], pg=pg)
            pg.route("**/chrome/?embed=1", lambda q: q.fulfill(body="<p>Neko</p>", content_type="text/html"))
            pg.add_init_script("const s2 = window.setInterval; window.setInterval = (f, ms, ...a) => { if (f.name === 'nvConferir') window.__conferir = f; return s2(f, ms, ...a); };")
        self.entrar_yt({"disponivel": True, "ligado": True, "minutos": 5}, antes=rotas)
        self.pg.click('[data-a="yt-modo"]')
        self.ve(".yt-escolha", "Falta memória neste computador.")
        r["ligar"] = {"pronto": True}
        self.pg.click('[data-a="yt-nv-tentar"]')
        self.pg.wait_for_selector('#yt iframe[title="Chrome virtual"]')
        # sem ninguém mexer: com um vídeo tocando, fica; parado, fecha e desliga
        depois = "async () => { const n = Date.now; Date.now = () => n() + 6 * 60000; try { await window.__conferir(); } finally { Date.now = n; } }"
        self.pg.evaluate("window.__conferir()")
        r["chrome"] = {"tocando": True}
        self.pg.evaluate(depois)
        self.assertEqual(r["parou"], 0)
        self.assertEqual(self.pg.locator('#yt iframe[title="Chrome virtual"]').count(), 1)
        r["chrome"] = "Caiu."
        self.pg.evaluate("window.dispatchEvent(new Event('x')); (" + depois.replace("6 * 60000", "20 * 60000") + ")()")
        self.assertEqual(r["parou"], 0)
        r["chrome"] = {}
        self.pg.evaluate("(" + depois.replace("6 * 60000", "40 * 60000") + ")()")
        self.viu("Chrome virtual fechado depois de 5 minutos sem uso.")
        self.pg.wait_for_selector("body:not(.yt-on)", state="attached")
        self.quando(lambda: r["parou"])
        self.assertEqual(r["parou"], 1)


if __name__ == "__main__":
    unittest.main()
