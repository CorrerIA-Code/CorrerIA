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

HINT = "Só quem administra muda as chaves e as contas da casa."
HOME = [{"id": "u-ana", "is_owner": True, "group_ids": ["system-admin"]}, {"id": "u-beto", "is_owner": False, "group_ids": ["system-users"]}]
SO = "Só quem administra "
DID_NOT_OPEN = "Não consegui abrir os dados guardados. Nada foi apagado. "


class InServer(RF.Base):
    def setUp(self):
        super().setUp()
        self.answers(HOME)

    def answers(self, r):
        """O Home Assistant de mentira responde quem são as pessoas (r) ou, com um erro, não responde."""
        def ask(url, token, command, timeout=10):
            self.assertEqual(command, {"type": "config/auth/list"})
            if isinstance(r, Exception):
                raise r
            return r
        p = mock.patch.object(S.ws_ha, "ask", ask)
        p.start()
        self.addCleanup(p.stop)

    def how(self, who, route, body, method="POST"):
        return support.ask_for(self.base, method, "/api/dados/" + route, body, hdr={"X-Remote-User-Id": who})

    def test_so_quem_administra_importa_restaura_e_apaga(self):
        self.key()
        v = self.version(("filme", 101))
        st, d = self.how("u-beto", "backup", {})  # um só: dois no mesmo segundo têm o mesmo nome, e fica o mais novo
        self.assertEqual(st, 200, "criar o backup é de todos")
        backup = d["nome"]
        zip_ = base64.b64encode(self.get("/api/dados/exportar")[1]).decode()
        self.add("serie", 202)
        home = lambda: (sorted(self.names()), [x["nome"] for x in S.versions()])  # noqa: E731
        before = home()
        requests = (("importar", {"arquivo": zip_}, "importa dados."), ("importar", {"arquivo": "isto não é base64!"}, "importa dados."),
                   ("importar", {"arquivo": "A" * (5 << 20)}, "importa dados."), ("restaurar", {"origem": "versao", "nome": v["nome"]}, "restaura uma cópia."),
                   ("restaurar", {"origem": "backup", "nome": backup}, "restaura uma cópia."), ("zerar", {"confirmar": True}, "apaga tudo."), ("zerar", {}, "apaga tudo."))
        for who in ("u-beto", "u-que-saiu"):
            for route, body, end in requests:
                with self.subTest(quem=who, rota=route, corpo=str(body)[:40]):
                    self.assertEqual((self.how(who, route, body), home()), ((403, {"erro": SO + end}), before))
        st, z = self.how("u-beto", "exportar", None, "GET")
        self.assertEqual((st, z[:2]), (200, b"PK"), "e exportar também")
        # sem ninguém identificado, só no computador de quem programa
        self.assertIsNone(S.refuse_data("/api/dados/zerar", ""))
        with mock.patch.object(S, "DEV", False):
            self.assertEqual(S.refuse_data("/api/dados/zerar", ""), (403, SO + "apaga tudo."))
            self.assertIsNone(S.refuse_data("/api/dados/backup", ""), "a rota de todos não pergunta nada")
        # sem a resposta do Home Assistant, ninguém apaga na dúvida
        self.answers(OSError("caiu"))
        dont_know = (503, {"erro": "Não consegui conferir quem administra. Espere um pouco e tente de novo."})
        for route, body, _ in requests:
            self.assertEqual(self.how("u-ana", route, body), dont_know)
        self.assertEqual(home(), before)
        self.answers(HOME)
        self.assertEqual(self.how("u-ana", "zerar", {})[0], 400, "quem administra ainda confirma")
        self.assertEqual(self.how("u-ana", "restaurar", {"origem": "backup", "nome": backup})[0], 200)
        self.assertEqual(self.names(), ["A Grande Viagem"])
        self.assertEqual((self.how("u-ana", "zerar", {"confirmar": True})[0], self.names()), (200, []))
        self.assertEqual((self.how("u-ana", "importar", {"arquivo": zip_})[0], self.names()), (200, ["A Grande Viagem"]))

    def test_as_chaves_da_casa(self):
        """Gravar, trocar e apagar uma chave da casa, só quem administra; as lojas de jogos e o resto, todos."""
        for owner, name in ((S.T.TMDB, "testar"), (S.G.IGDB, "testar"), (S.L.GoogleBooks, "testar"), (S.SD.LeavingTitles, "testar"), (S, "exits_refresh")):
            p = mock.patch.object(owner, name, lambda *a, **k: None)
            p.start()
            self.addCleanup(p.stop)

        def read(file):
            if not os.path.exists(file):
                return {}
            with open(file, encoding="utf-8") as f:
                return json.load(f)

        def how(who, route, body):
            return support.ask_for(self.base, "POST", "/api/" + route, body, hdr={"X-Remote-User-Id": who})
        kept = lambda: (read(S.SECRETS_PATH), read(S.STORES_FILE))  # noqa: E731
        new_list = (("tmdb", {"chave": "a" * 32}), ("igdb", {"cliente": "b" * 30, "segredo": "c" * 30}), ("googlebooks", {"chave": "AIza" + "d" * 35}),
                 ("saidas", {"chave": "chave-inventada-0001"}), ("lojas", {"acao": "itad", "chave": "e" * 40}))
        delete = (("tmdb", {}), ("tmdb", {"chave": ""}), ("igdb", {}), ("googlebooks", {}), ("saidas", {"chave": ""}), ("lojas", {"acao": "itad", "chave": ""}))
        nothing_val = kept()
        for route, body in new_list:
            self.assertEqual((how("u-beto", route, body), kept()), ((403, {"erro": HINT}), nothing_val), route)
        for route, body in new_list:
            self.assertEqual(how("u-ana", route, body)[0], 200, route)
        before = kept()
        self.assertEqual((len(before[0]) >= 4, before[1]["itad"]), (True, {"chave": "e" * 40}))
        for who in ("u-beto", "u-que-saiu"):
            for route, body in (*new_list, *delete):
                with self.subTest(quem=who, rota=route, corpo=body):
                    self.assertEqual((how(who, route, body), kept()), ((403, {"erro": HINT}), before))
        self.assertEqual(how("u-beto", "ajustes", {"precos": True})[0], 200, "as opções são de todos")
        self.assertEqual(how("u-beto", "lojas", {"acao": "desconectar", "loja": "steam"})[0], 200, "a loja de jogos é de quem a ligou")
        self.assertNotEqual(how("u-beto", "lojas", {"acao": "conectar", "loja": "steam", "campos": {}})[0], 403)
        self.answers(OSError("caiu"))
        for route, body in (*new_list, *delete):
            self.assertEqual((how("u-ana", route, body), kept()), ((503, {"erro": "Não consegui conferir quem administra. Espere um pouco e tente de novo."}), before))
        self.answers(HOME)
        for route, body in delete:
            self.assertEqual(how("u-ana", route, body)[0], 200, route)
        self.assertEqual((sorted(kept()[0]), "itad" in kept()[1]), (sorted(nothing_val[0]), False))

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


def of_home(case_item, all_items=True):
    """O access_control.py desta casa, numa pasta só do teste: a Ana administra; o Beto e o tablet, não. caso.fora: o Home Assistant fora do ar."""
    folder, case_item.outside = tempfile.mkdtemp(), False
    case_item.addCleanup(shutil.rmtree, folder, True)
    home = [*({**u, "is_active": True, "name": u["id"][2:].capitalize()} for u in HOME), {"id": "u-tablet", "name": "Tablet da sala", "is_active": True, "group_ids": ["system-users"]}]

    def ws(command):
        if case_item.outside:
            raise OSError("caiu")
        return {"config/auth/list": home, "person/list": {"storage": [], "config": []}, "get_panels": {}}[command["type"]]
    p = mock.patch.object(S, "ACCESS", S.access_control.Access(folder, folder, "odisseia", ws, all_items=all_items))
    p.start()
    case_item.addCleanup(p.stop)


class WhoOpens(RF.Base):
    """O servidor confere quem é em cada pedido da tela."""

    def setUp(self):
        super().setUp()
        of_home(self)

    def how(self, who, method, route, body=None):
        st, d = support.ask_for(self.base, method, route, body, hdr={"X-Remote-User-Id": who})
        return st, d

    def test_quem_nao_pode_nao_ve_nenhum_dado(self):
        self.assertEqual(self.how("u-tablet", "GET", "/api/estado")[0], 200, "sem escolher nada, a casa toda, como antes")
        st, d = self.how("u-ana", "POST", "/api/acesso", {"todos": False, "quem": ["u-beto"]})
        self.assertEqual((st, d["todos"], [(u["nome"], u["pode"]) for u in d["logins"]]), (200, False, [("Ana", True), ("Beto", True), ("Tablet da sala", False)]))
        sentence = {"erro": "Este módulo não está liberado para você.", "codigo": "sem_acesso"}
        for method, route, body in (("GET", "/api/estado", None), ("GET", "/api/dados/exportar", None), ("POST", "/api/titulo", {"acao": "apagar"}), ("POST", "/api/acesso", {"todos": True}), ("GET", "/api/acesso", None)):
            self.assertEqual(self.how("u-tablet", method, route, body), (403, sentence), route)
            self.assertEqual(self.how("u-que-saiu", method, route, body)[0], 403, route)
        st, page_no = self.how("u-tablet", "GET", "/")
        page_no = page_no.decode() if isinstance(page_no, bytes) else str(page_no)
        self.assertEqual((st, "Este módulo não está liberado para você." in page_no, "app.js" in page_no), (403, True, False))
        self.assertEqual([self.how(q, "GET", "/api/estado")[0] for q in ("u-ana", "u-beto")], [200, 200])
        self.assertEqual(self.how("u-beto", "GET", "/api/acesso"), (200, {"administra": False}))
        self.assertEqual(self.how("u-beto", "POST", "/api/acesso", {"todos": True}), (403, {"erro": "Só quem administra escolhe quem abre o módulo."}))
        self.outside = True
        self.assertEqual([self.how(q, "GET", "/api/estado")[0] for q in ("u-ana", "u-beto")], [200, 200], "com o Home Assistant fora do ar, quem já podia segue entrando")
        self.outside = False
        self.assertTrue(self.how("u-ana", "POST", "/api/acesso", {"todos": True})[1]["todos"])
        self.assertEqual(self.how("u-tablet", "GET", "/api/estado")[0], 200)


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class OnScreen(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    setUp = T.TestScreen.setUp
    open_, saw, config, default_value = M.More.open_, M.More.saw, M.More.config, T.TestScreen.default_value
    ALL = ["exportar", "backup", "tabelas", "assistidos", "importar", "versoes", "onde", "zerar"]

    def at_home(self, user_id, width=390, state=None, data=True):
        """O OdisseIA dentro do Home Assistant, com essa pessoa: o quadro do app, já em Configurações › Dados."""
        who = f", user: {json.dumps(user_id)}" if user_id else ""
        home = f"""<!doctype html><html><body style="margin:0"><home-assistant></home-assistant>
<iframe id="app" src="/" style="width:{width}px;height:800px;border:0"></iframe>
<script>document.querySelector('home-assistant').hass = {{ themes: {{ darkMode: false }}{who} }};</script></body></html>"""
        pg = self.nav.new_page(viewport={"width": width, "height": 800})
        self.addCleanup(pg.close)
        self.addCleanup(lambda: self.assertEqual(self.errors, [], "nenhum erro na página"))
        pg.set_default_timeout(8000)
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        pg.route("**/casa-falsa.html", lambda r: r.fulfill(body=home, content_type="text/html"))
        if state:
            pg.route("**/api/estado", lambda r: r.fulfill(json=dict(r.fetch().json(), **state)))
        pg.add_init_script("localStorage.setItem('odisseia-aba', 'dados')")
        pg.goto(self.base + "/casa-falsa.html")
        app = next(f for f in pg.frames if f != pg.main_frame)
        app.wait_for_selector("#app .card")
        if data:
            app.click("#sidebar [data-v=mais]" if width >= 1000 else "#nav [data-v=mais]")
            app.click("[data-a=ir-config]")
            app.wait_for_selector("#exportar")
        return app

    def test_quem_abre_este_app(self):
        """Todos da casa ou só alguns; quem administra entra sempre; cada toque com o Desfazer."""
        for width, theme_name in ((390, "dark"), (320, "light"), (1280, "dark")):
            with self.subTest(largura=width):
                of_home(self)
                pg = self.open_(width, theme_name)
                pg.set_extra_http_headers({"X-Remote-User-Id": "u-ana"})
                pg.click("[data-v=mais] >> visible=true")
                pg.click("#app [data-a=ir-config]")
                pg.click("[data-a=aba][data-v=opcoes]")
                pg.wait_for_selector("#quem-abre .choice")
                buttons = lambda: pg.evaluate("() => [...document.querySelectorAll('#quem-abre .choice')].map(b => [b.innerText.trim(), b.getAttribute('aria-pressed'), b.disabled])")  # noqa: E731
                self.assertEqual(buttons(), [["Todos da casa", "true", False], ["Só alguns", "false", False]])
                pg.click('#quem-abre [data-a="acesso-todos"][data-v=""]')
                pg.wait_for_selector('#quem-abre [data-v="u-beto"]')
                self.assertEqual(buttons()[2:], [["Ana", "true", True], ["Beto", "false", False], ["Tablet da sala", "false", False]])
                pg.click('#quem-abre [data-v="u-beto"]')
                pg.wait_for_selector('#quem-abre [data-v="u-beto"][aria-pressed="true"]')
                pg.wait_for_function("() => document.querySelector('#toast').innerText.includes('Beto abre o OdisseIA')")  # a escolha aparece no toque; o aviso, depois de salvar
                pg.click("#toast .toast-a")
                pg.wait_for_selector('#quem-abre [data-v="u-beto"][aria-pressed="false"]')
                pg.wait_for_timeout(300)
                self.default_value(pg, "Quem abre este módulo")
                pg.locator("#quem-abre").scroll_into_view_if_needed()
                if os.environ.get("ODISSEIA_FOTOS"):
                    pg.wait_for_timeout(6200)
                    pg.locator("#quem-abre").screenshot(path=os.path.join(os.environ["ODISSEIA_FOTOS"], f"acesso-{width}.png"))
                pg.click('#quem-abre [data-a="acesso-todos"][data-v="1"]')
                pg.wait_for_selector('#quem-abre [data-v="u-beto"]', state="detached")

    def test_quem_nao_administra_nao_ve_o_cartao(self):
        of_home(self)
        pg = self.open_(390)
        pg.set_extra_http_headers({"X-Remote-User-Id": "u-beto"})
        with pg.expect_response("**/api/acesso"):
            pg.click("[data-v=mais] >> visible=true")
            pg.click("#app [data-a=ir-config]")
            pg.click("[data-a=aba][data-v=opcoes]")
        pg.wait_for_selector("#quem-abre", state="detached")

    def card_list(self, app):
        return app.evaluate("() => [...document.querySelectorAll('#app .card')].map(c => c.id)")

    def test_quem_nao_administra(self):
        for width in (320, 390, 1280):
            with self.subTest(largura=width):
                app = self.at_home({"id": "u-beto", "is_admin": False}, width)
                self.assertEqual(self.card_list(app), ["exportar", "backup", "tabelas", "assistidos", "onde"], "o Importar o que já vi só acrescenta: é de todos")
                self.assertEqual([t.strip() for t in app.locator("#app .card:not(#assistidos) .btn").all_inner_texts()], ["Baixar ZIP", "Baixar Excel", "Criar backup", "Atualizar agora"])
                self.assertNotRegex(app.locator("#app").inner_text(), "Apagar tudo|Importar(?! o que já vi)|Versões anteriores|Ver backups")
                # os dois na mesma hora: a tela se redesenha logo depois de abrir, e um botão que já saiu mede zero
                bt, card = app.evaluate("() => ['#backup .btn', '#backup'].map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.left, r.width]; })")
                self.assertAlmostEqual(bt[1], 280 if width == 1280 else card[1] - 2 * (bt[0] - card[0]), delta=1.5, msg="sozinho, como os outros botões do cartão")
                self.assertTrue(app.evaluate("() => document.documentElement.scrollWidth <= innerWidth"))

    def test_quem_administra_e_quem_nao_se_sabe(self):
        for user_id in ({"id": "u-ana", "is_admin": True}, {"id": "u-ana"}, None):
            with self.subTest(usuario=user_id):
                app = self.at_home(user_id)
                self.assertEqual(self.card_list(app), self.ALL)
                self.assertEqual(app.locator("#backup .btn").count(), 2)

    def test_o_recado_dos_dados_que_nao_abriram(self):
        """O cartão no Agora e na aba Dados: quem não administra lê a quem pedir, sem um botão que não vai funcionar."""
        for adm, end, buttons in ((False, "Quem administra pode restaurar uma versão.", []), (True, "Restaure um backup ou importe um arquivo.", ["Ver backups"])):
            with self.subTest(adm=adm):
                app = self.at_home({"id": "u-1", "is_admin": adm}, state={"nao_abriu": True, "titulos": []}, data=False)
                self.assertEqual((app.inner_text("#nao-abriu .lead"), [t.strip() for t in app.locator("#nao-abriu .btn").all_inner_texts()]), (DID_NOT_OPEN + end, buttons))
                app.click("#nav [data-v=mais]")
                app.click("[data-a=ir-config]")
                app.wait_for_selector("#exportar")
                self.assertEqual(app.locator("#nao-abriu .lead").first.inner_text(), DID_NOT_OPEN + end)
        for adm, buttons in ((False, ["Entendi"]), (True, ["Entendi", "Ver versões"])):
            with self.subTest(voltou=adm):
                app = self.at_home({"id": "u-1", "is_admin": adm}, state={"voltou": "2026-12-20T21:15:00"}, data=False)
                self.assertEqual([t.strip() for t in app.locator("#voltou .btn").all_inner_texts()], buttons)

    def test_as_chaves_da_casa(self):
        """Quem não administra vê o estado de cada chave e a dica, sem os campos e os botões; as lojas continuam de todos."""
        view = """() => Object.fromEntries(['tmdb', 'igdb', 'saidas', 'gb', 'precos'].map(id => { const c = document.getElementById(id), t = e => e.textContent.replace(/\\s+/g, ' ').trim();
          return [id, [c.querySelectorAll('input').length, [...c.querySelectorAll('.btn')].map(t), [...c.querySelectorAll('.note-text')].map(t).filter(x => x.startsWith('Só quem')), t(c)]]; }))"""
        for with_ in (True, False):
            key = lambda end, **m: dict({"chave": with_, "fim": end if with_ else "", "erro": "", "em": ""}, **m)  # noqa: E731
            for width in (320, 1280) if with_ else (390,):
                for user_id in ({"id": "u-beto", "is_admin": False}, {"id": "u-ana", "is_admin": True}):
                    with self.subTest(com=with_, largura=width, usuario=user_id["id"]):
                        settings = json.loads(json.dumps(support.ask_for(self.base, "GET", "/api/estado")[1]))
                        stores = dict(settings["lojas"], itad={"chave": with_, "fim": "••••5555" if with_ else ""})
                        app = self.at_home(user_id, width, data=False, state={
                            "ajustes": dict(settings["ajustes"], precos=True, tipos={k: True for k in settings["ajustes"]["tipos"]}), "lojas": stores,
                            "tmdb": key("••••1111"), "igdb": key("••••2222"), "saidas": key("••••3333", lida=True), "gb": key("••••4444")})
                        app.click("#sidebar [data-v=mais]" if width >= 1000 else "#nav [data-v=mais]")
                        app.click("[data-a=ir-config]")
                        app.click("[data-a=aba][data-v=integracoes]")
                        app.wait_for_selector("#precos .sub-box")
                        v, owner = app.evaluate(view), user_id["is_admin"]
                        for card, end in (("tmdb", "1111"), ("igdb", "2222"), ("saidas", "3333"), ("gb", "4444"), ("precos", "5555")):
                            _fields, buttons, hint, text = v[card]
                            self.assertEqual("••••" + end in text, with_, card)
                            self.assertEqual(hint, [] if owner else [HINT], card)
                            touches = [b for b in buttons if b in ("Apagar", "Trocar", "Salvar e testar", "Salvar a chave")]
                            self.assertEqual(touches, [] if not owner else ["Apagar", "Trocar"] if with_ else ["Salvar a chave" if card == "precos" else "Salvar e testar"], card)
                            if not owner:
                                self.assertEqual(app.locator(f"#{card} input[type=password]").count(), 0, card)
                        self.assertIn("Conferir agora", v["precos"][1], "usar a chave é de todos")
                        self.assertGreater(app.locator("#lojas .sw").count(), 0)
                        self.assertTrue(app.evaluate("() => document.documentElement.scrollWidth <= innerWidth"))
                        if os.environ.get("ODISSEIA_FOTOS") and not owner:
                            for c in ("tmdb", "precos"):
                                app.locator("#" + c).screenshot(path=os.path.join(os.environ["ODISSEIA_FOTOS"], f"chaves-{c}-{width}-{with_}.png"))

    def test_a_recusa_do_servidor_aparece_inteira(self):
        """Sem saber quem é, os botões aparecem; o servidor recusa, e a tela diz a frase dele, sem mais nada."""
        sentence = SO + "apaga tudo."
        pg = self.open_()
        self.config(pg, "dados")
        pg.route("**/api/dados/zerar", lambda r: r.fulfill(status=403, json={"erro": sentence}))
        pg.click("#zerar [data-a=conf]")
        pg.click("#zerar [data-a=zerar]")
        self.saw(pg, sentence)


if __name__ == "__main__":
    unittest.main()
