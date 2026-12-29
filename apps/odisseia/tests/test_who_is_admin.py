"""Só quem administra o Home Assistant importa, restaura e apaga tudo. O servidor confere antes de olhar o que veio; a tela não mostra esses cartões
e botões a quem não administra. Exportar e criar backup continuam para todos. A casa inventada: a Ana administra, o Beto não."""
import base64
import json
import os
import shutil
import tempfile
import unittest
import unittest.mock as mock

from tests import support, test_final_review as RF, test_screen as T, test_screen_more as M
from tests.support import S

DICA = "Só quem administra muda as chaves e as contas da casa."
CASA = [{"id": "u-ana", "is_owner": True, "group_ids": ["system-admin"]}, {"id": "u-beto", "is_owner": False, "group_ids": ["system-users"]}]
SO = "Só quem administra "
NAO_ABRIU = "Não consegui abrir os dados guardados. Nada foi apagado. "


class NoServidor(RF.Base):
    def setUp(self):
        super().setUp()
        self.responde(CASA)

    def responde(self, r):
        """O Home Assistant de mentira responde quem são as pessoas (r) ou, com um erro, não responde."""
        def perguntar(url, token, comando, timeout=10):
            self.assertEqual(comando, {"type": "config/auth/list"})
            if isinstance(r, Exception):
                raise r
            return r
        p = mock.patch.object(S.ws_ha, "perguntar", perguntar)
        p.start()
        self.addCleanup(p.stop)

    def como(self, quem, rota, corpo, metodo="POST"):
        return support.pedir(self.base, metodo, "/api/dados/" + rota, corpo, cab={"X-Remote-User-Id": quem})

    def test_so_quem_administra_importa_restaura_e_apaga(self):
        self.chave()
        v = self.versao(("filme", 101))
        st, d = self.como("u-beto", "backup", {})  # um só: dois no mesmo segundo têm o mesmo nome, e fica o mais novo
        self.assertEqual(st, 200, "criar o backup é de todos")
        backup = d["nome"]
        zip_ = base64.b64encode(self.get("/api/dados/exportar")[1]).decode()
        self.add("serie", 202)
        casa = lambda: (sorted(self.nomes()), [x["nome"] for x in S.versoes()])  # noqa: E731
        antes = casa()
        pedidos = (("importar", {"arquivo": zip_}, "importa dados."), ("importar", {"arquivo": "isto não é base64!"}, "importa dados."),
                   ("importar", {"arquivo": "A" * (5 << 20)}, "importa dados."), ("restaurar", {"origem": "versao", "nome": v["nome"]}, "restaura uma cópia."),
                   ("restaurar", {"origem": "backup", "nome": backup}, "restaura uma cópia."), ("zerar", {"confirmar": True}, "apaga tudo."), ("zerar", {}, "apaga tudo."))
        for quem in ("u-beto", "u-que-saiu"):
            for rota, corpo, fim in pedidos:
                with self.subTest(quem=quem, rota=rota, corpo=str(corpo)[:40]):
                    self.assertEqual((self.como(quem, rota, corpo), casa()), ((403, {"erro": SO + fim}), antes))
        st, z = self.como("u-beto", "exportar", None, "GET")
        self.assertEqual((st, z[:2]), (200, b"PK"), "e exportar também")
        # sem ninguém identificado, só no computador de quem programa
        self.assertIsNone(S.recusa_dados("/api/dados/zerar", ""))
        with mock.patch.object(S, "DEV", False):
            self.assertEqual(S.recusa_dados("/api/dados/zerar", ""), (403, SO + "apaga tudo."))
            self.assertIsNone(S.recusa_dados("/api/dados/backup", ""), "a rota de todos não pergunta nada")
        # sem a resposta do Home Assistant, ninguém apaga na dúvida
        self.responde(OSError("caiu"))
        nao_sei = (503, {"erro": "Não consegui conferir quem administra. Espere um pouco e tente de novo."})
        for rota, corpo, _ in pedidos:
            self.assertEqual(self.como("u-ana", rota, corpo), nao_sei)
        self.assertEqual(casa(), antes)
        self.responde(CASA)
        self.assertEqual(self.como("u-ana", "zerar", {})[0], 400, "quem administra ainda confirma")
        self.assertEqual(self.como("u-ana", "restaurar", {"origem": "backup", "nome": backup})[0], 200)
        self.assertEqual(self.nomes(), ["A Grande Viagem"])
        self.assertEqual((self.como("u-ana", "zerar", {"confirmar": True})[0], self.nomes()), (200, []))
        self.assertEqual((self.como("u-ana", "importar", {"arquivo": zip_})[0], self.nomes()), (200, ["A Grande Viagem"]))

    def test_as_chaves_da_casa(self):
        """Gravar, trocar e apagar uma chave da casa, só quem administra; as lojas de jogos e o resto, todos."""
        for dono, nome in ((S.T.TMDB, "testar"), (S.G.IGDB, "testar"), (S.L.GoogleBooks, "testar"), (S.SD.Saidas, "testar"), (S, "saidas_atualizar")):
            p = mock.patch.object(dono, nome, lambda *a, **k: None)
            p.start()
            self.addCleanup(p.stop)

        def ler(arq):
            if not os.path.exists(arq):
                return {}
            with open(arq, encoding="utf-8") as f:
                return json.load(f)

        def como(quem, rota, corpo):
            return support.pedir(self.base, "POST", "/api/" + rota, corpo, cab={"X-Remote-User-Id": quem})
        guardado = lambda: (ler(S.SEGREDOS_ARQ), ler(S.LOJAS_ARQ))  # noqa: E731
        novas = (("tmdb", {"chave": "a" * 32}), ("igdb", {"cliente": "b" * 30, "segredo": "c" * 30}), ("googlebooks", {"chave": "AIza" + "d" * 35}),
                 ("saidas", {"chave": "chave-inventada-0001"}), ("lojas", {"acao": "itad", "chave": "e" * 40}))
        apagar = (("tmdb", {}), ("tmdb", {"chave": ""}), ("igdb", {}), ("googlebooks", {}), ("saidas", {"chave": ""}), ("lojas", {"acao": "itad", "chave": ""}))
        nada = guardado()
        for rota, corpo in novas:
            self.assertEqual((como("u-beto", rota, corpo), guardado()), ((403, {"erro": DICA}), nada), rota)
        for rota, corpo in novas:
            self.assertEqual(como("u-ana", rota, corpo)[0], 200, rota)
        antes = guardado()
        self.assertEqual((len(antes[0]) >= 4, antes[1]["itad"]), (True, {"chave": "e" * 40}))
        for quem in ("u-beto", "u-que-saiu"):
            for rota, corpo in (*novas, *apagar):
                with self.subTest(quem=quem, rota=rota, corpo=corpo):
                    self.assertEqual((como(quem, rota, corpo), guardado()), ((403, {"erro": DICA}), antes))
        self.assertEqual(como("u-beto", "ajustes", {"precos": True})[0], 200, "as opções são de todos")
        self.assertEqual(como("u-beto", "lojas", {"acao": "desconectar", "loja": "steam"})[0], 200, "a loja de jogos é de quem a ligou")
        self.assertNotEqual(como("u-beto", "lojas", {"acao": "conectar", "loja": "steam", "campos": {}})[0], 403)
        self.responde(OSError("caiu"))
        for rota, corpo in (*novas, *apagar):
            self.assertEqual((como("u-ana", rota, corpo), guardado()), ((503, {"erro": "Não consegui conferir quem administra. Espere um pouco e tente de novo."}), antes))
        self.responde(CASA)
        for rota, corpo in apagar:
            self.assertEqual(como("u-ana", rota, corpo)[0], 200, rota)
        self.assertEqual((sorted(guardado()[0]), "itad" in guardado()[1]), (sorted(nada[0]), False))

    def test_o_tamanho_do_pedido_que_nao_e_numero(self):
        """A recusa não depende do que veio: com um Content-Length quebrado, a pessoa recebe a mesma frase."""
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", int(self.base.rsplit(":", 1)[1]), timeout=10)
        self.addCleanup(c.close)
        c.putrequest("POST", "/api/dados/zerar")
        c.putheader("Content-Length", "muito")
        c.putheader("X-Remote-User-Id", "u-beto")
        c.endheaders()
        r = c.getresponse()
        self.assertEqual((r.status, json.loads(r.read())), (403, {"erro": SO + "apaga tudo."}))


def da_casa(caso, todos=True):
    """O access_control.py desta casa, numa pasta só do teste: a Ana administra; o Beto e o tablet, não. caso.fora: o Home Assistant fora do ar."""
    pasta, caso.fora = tempfile.mkdtemp(), False
    caso.addCleanup(shutil.rmtree, pasta, True)
    casa = [*({**u, "is_active": True, "name": u["id"][2:].capitalize()} for u in CASA), {"id": "u-tablet", "name": "Tablet da sala", "is_active": True, "group_ids": ["system-users"]}]

    def ws(comando):
        if caso.fora:
            raise OSError("caiu")
        return {"config/auth/list": casa, "person/list": {"storage": [], "config": []}, "get_panels": {}}[comando["type"]]
    p = mock.patch.object(S, "ACESSO", S.access_control.Acesso(pasta, pasta, "odisseia", ws, todos=todos))
    p.start()
    caso.addCleanup(p.stop)


class QuemAbre(RF.Base):
    """O servidor confere quem é em cada pedido da tela."""

    def setUp(self):
        super().setUp()
        da_casa(self)

    def como(self, quem, metodo, rota, corpo=None):
        st, d = support.pedir(self.base, metodo, rota, corpo, cab={"X-Remote-User-Id": quem})
        return st, d

    def test_quem_nao_pode_nao_ve_nenhum_dado(self):
        self.assertEqual(self.como("u-tablet", "GET", "/api/estado")[0], 200, "sem escolher nada, a casa toda, como antes")
        st, d = self.como("u-ana", "POST", "/api/acesso", {"todos": False, "quem": ["u-beto"]})
        self.assertEqual((st, d["todos"], [(u["nome"], u["pode"]) for u in d["logins"]]), (200, False, [("Ana", True), ("Beto", True), ("Tablet da sala", False)]))
        frase = {"erro": "Este módulo não está liberado para você.", "codigo": "sem_acesso"}
        for metodo, rota, corpo in (("GET", "/api/estado", None), ("GET", "/api/dados/exportar", None), ("POST", "/api/titulo", {"acao": "apagar"}), ("POST", "/api/acesso", {"todos": True}), ("GET", "/api/acesso", None)):
            self.assertEqual(self.como("u-tablet", metodo, rota, corpo), (403, frase), rota)
            self.assertEqual(self.como("u-que-saiu", metodo, rota, corpo)[0], 403, rota)
        st, pag = self.como("u-tablet", "GET", "/")
        pag = pag.decode() if isinstance(pag, bytes) else str(pag)
        self.assertEqual((st, "Este módulo não está liberado para você." in pag, "app.js" in pag), (403, True, False))
        self.assertEqual([self.como(q, "GET", "/api/estado")[0] for q in ("u-ana", "u-beto")], [200, 200])
        self.assertEqual(self.como("u-beto", "GET", "/api/acesso"), (200, {"administra": False}))
        self.assertEqual(self.como("u-beto", "POST", "/api/acesso", {"todos": True}), (403, {"erro": "Só quem administra escolhe quem abre o módulo."}))
        self.fora = True
        self.assertEqual([self.como(q, "GET", "/api/estado")[0] for q in ("u-ana", "u-beto")], [200, 200], "com o Home Assistant fora do ar, quem já podia segue entrando")
        self.fora = False
        self.assertTrue(self.como("u-ana", "POST", "/api/acesso", {"todos": True})[1]["todos"])
        self.assertEqual(self.como("u-tablet", "GET", "/api/estado")[0], 200)


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class NaTela(unittest.TestCase):
    setUpClass = classmethod(T.TestTela.setUpClass.__func__)
    tearDownClass = classmethod(T.TestTela.tearDownClass.__func__)
    setUp = T.TestTela.setUp
    abrir, viu, config, padrao = M.Mais.abrir, M.Mais.viu, M.Mais.config, T.TestTela.padrao
    TODOS = ["exportar", "backup", "tabelas", "assistidos", "importar", "versoes", "onde", "zerar"]

    def na_casa(self, usuario, largura=390, estado=None, dados=True):
        """O OdisseIA dentro do Home Assistant, com essa pessoa: o quadro do app, já em Configurações › Dados."""
        quem = f", user: {json.dumps(usuario)}" if usuario else ""
        casa = f"""<!doctype html><html><body style="margin:0"><home-assistant></home-assistant>
<iframe id="app" src="/" style="width:{largura}px;height:800px;border:0"></iframe>
<script>document.querySelector('home-assistant').hass = {{ themes: {{ darkMode: false }}{quem} }};</script></body></html>"""
        pg = self.nav.new_page(viewport={"width": largura, "height": 800})
        self.addCleanup(pg.close)
        self.addCleanup(lambda: self.assertEqual(self.erros, [], "nenhum erro na página"))
        pg.set_default_timeout(8000)
        pg.on("pageerror", lambda e: self.erros.append(str(e)))
        pg.route("**/casa-falsa.html", lambda r: r.fulfill(body=casa, content_type="text/html"))
        if estado:
            pg.route("**/api/estado", lambda r: r.fulfill(json=dict(r.fetch().json(), **estado)))
        pg.add_init_script("localStorage.setItem('odisseia-aba', 'dados')")
        pg.goto(self.base + "/casa-falsa.html")
        app = next(f for f in pg.frames if f != pg.main_frame)
        app.wait_for_selector("#app .card")
        if dados:
            app.click("#lado [data-v=mais]" if largura >= 1000 else "#nav [data-v=mais]")
            app.click("[data-a=ir-config]")
            app.wait_for_selector("#exportar")
        return app

    def test_quem_abre_este_app(self):
        """Todos da casa ou só alguns; quem administra entra sempre; cada toque com o Desfazer."""
        for largura, tema in ((390, "dark"), (320, "light"), (1280, "dark")):
            with self.subTest(largura=largura):
                da_casa(self)
                pg = self.abrir(largura, tema)
                pg.set_extra_http_headers({"X-Remote-User-Id": "u-ana"})
                pg.click("[data-v=mais] >> visible=true")
                pg.click("#app [data-a=ir-config]")
                pg.click("[data-a=aba][data-v=opcoes]")
                pg.wait_for_selector("#quem-abre .escolha")
                botoes = lambda: pg.evaluate("() => [...document.querySelectorAll('#quem-abre .escolha')].map(b => [b.innerText.trim(), b.getAttribute('aria-pressed'), b.disabled])")  # noqa: E731
                self.assertEqual(botoes(), [["Todos da casa", "true", False], ["Só alguns", "false", False]])
                pg.click('#quem-abre [data-a="acesso-todos"][data-v=""]')
                pg.wait_for_selector('#quem-abre [data-v="u-beto"]')
                self.assertEqual(botoes()[2:], [["Ana", "true", True], ["Beto", "false", False], ["Tablet da sala", "false", False]])
                pg.click('#quem-abre [data-v="u-beto"]')
                pg.wait_for_selector('#quem-abre [data-v="u-beto"][aria-pressed="true"]')
                self.assertIn("Beto abre o OdisseIA", pg.inner_text("#toast"))
                pg.click("#toast .toast-a")
                pg.wait_for_selector('#quem-abre [data-v="u-beto"][aria-pressed="false"]')
                pg.wait_for_timeout(300)
                self.padrao(pg, "Quem abre este módulo")
                pg.locator("#quem-abre").scroll_into_view_if_needed()
                if os.environ.get("ODISSEIA_FOTOS"):
                    pg.wait_for_timeout(6200)
                    pg.locator("#quem-abre").screenshot(path=os.path.join(os.environ["ODISSEIA_FOTOS"], f"acesso-{largura}.png"))
                pg.click('#quem-abre [data-a="acesso-todos"][data-v="1"]')
                pg.wait_for_selector('#quem-abre [data-v="u-beto"]', state="detached")

    def test_quem_nao_administra_nao_ve_o_cartao(self):
        da_casa(self)
        pg = self.abrir(390)
        pg.set_extra_http_headers({"X-Remote-User-Id": "u-beto"})
        with pg.expect_response("**/api/acesso"):
            pg.click("[data-v=mais] >> visible=true")
            pg.click("#app [data-a=ir-config]")
            pg.click("[data-a=aba][data-v=opcoes]")
        pg.wait_for_selector("#quem-abre", state="detached")

    def cartoes(self, app):
        return app.evaluate("() => [...document.querySelectorAll('#app .card')].map(c => c.id)")

    def test_quem_nao_administra(self):
        for largura in (320, 390, 1280):
            with self.subTest(largura=largura):
                app = self.na_casa({"id": "u-beto", "is_admin": False}, largura)
                self.assertEqual(self.cartoes(app), ["exportar", "backup", "tabelas", "assistidos", "onde"], "o Importar o que já vi só acrescenta: é de todos")
                self.assertEqual([t.strip() for t in app.locator("#app .card:not(#assistidos) .btn").all_inner_texts()], ["Baixar ZIP", "Baixar Excel", "Criar backup", "Atualizar agora"])
                self.assertNotRegex(app.locator("#app").inner_text(), "Apagar tudo|Importar(?! o que já vi)|Versões anteriores|Ver backups")
                # os dois na mesma hora: a tela se redesenha logo depois de abrir, e um botão que já saiu mede zero
                bt, cartao = app.evaluate("() => ['#backup .btn', '#backup'].map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.left, r.width]; })")
                self.assertAlmostEqual(bt[1], 280 if largura == 1280 else cartao[1] - 2 * (bt[0] - cartao[0]), delta=1.5, msg="sozinho, como os outros botões do cartão")
                self.assertTrue(app.evaluate("() => document.documentElement.scrollWidth <= innerWidth"))

    def test_quem_administra_e_quem_nao_se_sabe(self):
        for usuario in ({"id": "u-ana", "is_admin": True}, {"id": "u-ana"}, None):
            with self.subTest(usuario=usuario):
                app = self.na_casa(usuario)
                self.assertEqual(self.cartoes(app), self.TODOS)
                self.assertEqual(app.locator("#backup .btn").count(), 2)

    def test_o_recado_dos_dados_que_nao_abriram(self):
        """O cartão no Agora e na aba Dados: quem não administra lê a quem pedir, sem um botão que não vai funcionar."""
        for adm, fim, botoes in ((False, "Quem administra pode restaurar uma versão.", []), (True, "Restaure um backup ou importe um arquivo.", ["Ver backups"])):
            with self.subTest(adm=adm):
                app = self.na_casa({"id": "u-1", "is_admin": adm}, estado={"nao_abriu": True, "titulos": []}, dados=False)
                self.assertEqual((app.inner_text("#nao-abriu .lead"), [t.strip() for t in app.locator("#nao-abriu .btn").all_inner_texts()]), (NAO_ABRIU + fim, botoes))
                app.click("#nav [data-v=mais]")
                app.click("[data-a=ir-config]")
                app.wait_for_selector("#exportar")
                self.assertEqual(app.locator("#nao-abriu .lead").first.inner_text(), NAO_ABRIU + fim)
        for adm, botoes in ((False, ["Entendi"]), (True, ["Entendi", "Ver versões"])):
            with self.subTest(voltou=adm):
                app = self.na_casa({"id": "u-1", "is_admin": adm}, estado={"voltou": "2026-12-20T21:15:00"}, dados=False)
                self.assertEqual([t.strip() for t in app.locator("#voltou .btn").all_inner_texts()], botoes)

    def test_as_chaves_da_casa(self):
        """Quem não administra vê o estado de cada chave e a dica, sem os campos e os botões; as lojas continuam de todos."""
        ver = """() => Object.fromEntries(['tmdb', 'igdb', 'saidas', 'gb', 'precos'].map(id => { const c = document.getElementById(id), t = e => e.textContent.replace(/\\s+/g, ' ').trim();
          return [id, [c.querySelectorAll('input').length, [...c.querySelectorAll('.btn')].map(t), [...c.querySelectorAll('.nota')].map(t).filter(x => x.startsWith('Só quem')), t(c)]]; }))"""
        for com in (True, False):
            chave = lambda fim, **m: dict({"chave": com, "fim": fim if com else "", "erro": "", "em": ""}, **m)  # noqa: E731
            for largura in (320, 1280) if com else (390,):
                for usuario in ({"id": "u-beto", "is_admin": False}, {"id": "u-ana", "is_admin": True}):
                    with self.subTest(com=com, largura=largura, usuario=usuario["id"]):
                        ajustes = json.loads(json.dumps(support.pedir(self.base, "GET", "/api/estado")[1]))
                        lojas = dict(ajustes["lojas"], itad={"chave": com, "fim": "••••5555" if com else ""})
                        app = self.na_casa(usuario, largura, dados=False, estado={
                            "ajustes": dict(ajustes["ajustes"], precos=True, tipos={k: True for k in ajustes["ajustes"]["tipos"]}), "lojas": lojas,
                            "tmdb": chave("••••1111"), "igdb": chave("••••2222"), "saidas": chave("••••3333", lida=True), "gb": chave("••••4444")})
                        app.click("#lado [data-v=mais]" if largura >= 1000 else "#nav [data-v=mais]")
                        app.click("[data-a=ir-config]")
                        app.click("[data-a=aba][data-v=integracoes]")
                        app.wait_for_selector("#precos .sub-box")
                        v, dono = app.evaluate(ver), usuario["is_admin"]
                        for cartao, fim in (("tmdb", "1111"), ("igdb", "2222"), ("saidas", "3333"), ("gb", "4444"), ("precos", "5555")):
                            _campos, botoes, dica, texto = v[cartao]
                            self.assertEqual("••••" + fim in texto, com, cartao)
                            self.assertEqual(dica, [] if dono else [DICA], cartao)
                            mexe = [b for b in botoes if b in ("Apagar", "Trocar", "Salvar e testar", "Salvar a chave")]
                            self.assertEqual(mexe, [] if not dono else ["Apagar", "Trocar"] if com else ["Salvar a chave" if cartao == "precos" else "Salvar e testar"], cartao)
                            if not dono:
                                self.assertEqual(app.locator(f"#{cartao} input[type=password]").count(), 0, cartao)
                        self.assertIn("Conferir agora", v["precos"][1], "usar a chave é de todos")
                        self.assertGreater(app.locator("#lojas .sw").count(), 0)
                        self.assertTrue(app.evaluate("() => document.documentElement.scrollWidth <= innerWidth"))
                        if os.environ.get("ODISSEIA_FOTOS") and not dono:
                            for c in ("tmdb", "precos"):
                                app.locator("#" + c).screenshot(path=os.path.join(os.environ["ODISSEIA_FOTOS"], f"chaves-{c}-{largura}-{com}.png"))

    def test_a_recusa_do_servidor_aparece_inteira(self):
        """Sem saber quem é, os botões aparecem; o servidor recusa, e a tela diz a frase dele, sem mais nada."""
        frase = SO + "apaga tudo."
        pg = self.abrir()
        self.config(pg, "dados")
        pg.route("**/api/dados/zerar", lambda r: r.fulfill(status=403, json={"erro": frase}))
        pg.click("#zerar [data-a=conf]")
        pg.click("#zerar [data-a=zerar]")
        self.viu(pg, frase)


if __name__ == "__main__":
    unittest.main()
