"""Quem abre o CorrerIA, e quem o abre só vê aqui os apps que também abre: nos quadros, nos Gráficos, na Conversa e no Adicionar. Ana administra,
Beto não; os apps, os números e o Home Assistant são de mentira."""
import json
import os
import threading
import unittest
import unittest.mock as mock

from tests.test_board import Base, S, request_url
from tests.base import FakeApp, temp_folder
from tests.test_screen_last_backup import SCREEN_LIST, HomeUpToDate
from tests.test_screen_read_only_connections import Screen166
from shared import access_control as A
from integrations import apps as P

HOME = [{"id": "u-ana", "name": "Ana", "is_active": True, "is_owner": True, "group_ids": ["system-admin"]},
        {"id": "u-beto", "name": "Beto", "is_active": True, "is_owner": False, "group_ids": ["system-users"]},
        {"id": "u-tablet", "name": "Tablet da sala", "is_active": True, "is_owner": False, "group_ids": ["system-users"]}]


def ws(command):
    if command["type"] == "config/auth/list":
        return HOME
    raise OSError("sem resposta")


def at_home(teste, who=("u-beto",), all_items=False):
    """O acesso do CorrerIA como na casa (só quem administra, e o Beto), do zero."""
    new_item = A.Access(temp_folder(teste), S.SHARE_DIR, "correria", ws, all_items=False)
    new_item.do_change("u-ana", {"todos": all_items, "quem": list(who)})
    p = mock.patch.object(S, "ACCESS", new_item)
    p.start()
    teste.addCleanup(p.stop)
    return new_item


def close_app(app, who=("u-ana",)):
    """O share/<app>/acesso.json de um app que só quem está em quem abre."""
    os.makedirs(os.path.join(S.SHARE_DIR, app), exist_ok=True)
    with open(os.path.join(S.SHARE_DIR, app, "acesso.json"), "w", encoding="utf-8") as f:
        json.dump({"versao": 1, "todos": False, "quem": [A.brand(x) for x in who]}, f)


class WhoOpens(Base):
    def setUp(self):
        super().setUp()
        self.addCleanup(P.without_opening, ())
        at_home(self)

    def with_(self, login, full_path, method="GET", body=None):
        st, r = request_url(self.url + full_path, method, body, hdr={"X-Remote-User-Id": login})
        return st, r if full_path == "/" else json.loads(r)

    def two_apps(self):
        """O GerencIA, que só a Ana abre, e o ResolvIA, de todos."""
        self.apps = {}
        for app, name in (("gerencia", "GerencIA"), ("resolvia", "ResolvIA")):
            self.apps[app] = FakeApp(name)
            self.addCleanup(self.apps[app].close)
            self.apps[app].publish(S.SHARE_DIR, app)
        close_app("gerencia")

    def test_so_quem_foi_liberado(self):
        self.assertEqual([self.with_(u, "/api/estado")[0] for u in ("u-ana", "u-beto", "u-tablet")], [200, 200, 403])
        st, r = self.with_("u-tablet", "/api/estado")
        self.assertEqual(r, {"erro": A.CANNOT, "codigo": "sem_acesso"})
        st, page = self.with_("u-tablet", "/")
        self.assertEqual(st, 403)
        self.assertIn(A.CANNOT, page.decode())
        self.assertNotIn(b"app.js", page)
        st, r = self.with_("u-tablet", "/api/config", "POST", {"ia_on": False, "x": "a" * 5000})
        self.assertEqual((st, r["codigo"]), (403, "sem_acesso"))
        self.assertTrue(S.load_config()["ia_on"], "nada gravado")

    def test_quem_administra_escolhe(self):
        _st, r = self.with_("u-ana", "/api/acesso")
        self.assertEqual([(u["nome"], u["admin"], u["pode"]) for u in r["logins"]], [("Ana", True, True), ("Beto", False, True), ("Tablet da sala", False, False)])
        self.assertEqual(self.with_("u-beto", "/api/acesso"), (200, {"administra": False}))
        self.assertEqual(self.with_("u-beto", "/api/acesso", "POST", {"todos": True})[0], 403)
        self.assertEqual(self.with_("u-ana", "/api/acesso", "POST", {"quem": ["u-outro"]})[0], 400)
        self.assertEqual(self.with_("u-ana", "/api/acesso", "POST", {"quem": []})[0], 200)
        self.assertEqual(self.with_("u-beto", "/api/estado")[0], 403)
        self.assertEqual(self.with_("u-ana", "/api/acesso", "POST", {"todos": True})[0], 200)
        self.assertEqual(self.with_("u-tablet", "/api/estado")[0], 200)

    def test_o_app_que_a_pessoa_nao_abre_some(self):
        self.two_apps()
        ana, beto = self.with_("u-ana", "/api/estado")[1], self.with_("u-beto", "/api/estado")[1]
        names = lambda e: [a["nome"] for a in e["apps"]]  # noqa: E731
        self.assertEqual((names(ana), names(beto)), (["GerencIA", "ResolvIA"], ["ResolvIA"]))
        self.assertNotIn("GerencIA", [a["nome"] for a in beto["apps_desligados"]], "não é um app sem a integração")
        self.assertNotIn("GerencIA", json.dumps(beto["adicionar"], ensure_ascii=False))
        self.assertIn("GerencIA", json.dumps(ana["adicionar"], ensure_ascii=False))
        do = lambda e: {m["tipo"]: m for m in e["quadro"]["modelos"]}  # noqa: E731
        self.assertEqual((do(beto)["contas"]["disponivel"], do(beto)["contas"]["fora"], do(beto)["contas"]["porque"]), (False, True, "O GerencIA não está liberado para você."))
        self.assertTrue(do(ana)["contas"]["disponivel"] and do(beto)["tarefas"]["disponivel"])
        self.assertEqual(names(self.with_("u-ana", "/api/estado")[1]), ["GerencIA", "ResolvIA"], "o pedido do Beto não muda o da Ana")

    def test_a_conversa_nao_tem_as_ferramentas_dele(self):
        self.two_apps()
        ids = lambda: {f["app"]["app"] for f in S.TOOL_DEF.every_one()}  # noqa: E731
        self.assertLessEqual({"gerencia", "resolvia"}, ids())
        P.without_opening({"gerencia"})
        self.assertTrue("resolvia" in ids() and "gerencia" not in ids())
        self.assertIsNone(S.TOOL_DEF.find("gerencia_resumo"))
        says = S.TOOL_DEF.instructions()
        self.assertIn("Módulos que não estão liberados para quem pergunta: GerencIA.", says)
        self.assertNotIn("GerencIA (um assunto)", says)
        with P.of_home():
            self.assertIn("gerencia", ids())
        self.assertEqual(P.outside(), {"gerencia"})
        from_outside = []
        thread = threading.Thread(target=lambda: from_outside.append(P.outside()))
        thread.start()
        thread.join()
        self.assertEqual(from_outside, [frozenset()], "os outros fios (os laços, os avisos) seguem com todos")

    def test_os_quadros_sem_o_que_e_dele(self):
        """O que ficou guardado é da casa toda, e cada um recebe só os apps que abre."""
        self.two_apps()
        rows = {"gerencia": {"nome": "GerencIA", "linhas": [{"texto": "Luz Exemplo"}], "total": 1}, "resolvia": {"nome": "ResolvIA", "linhas": [], "total": 0}}
        with mock.patch.object(S, "_apps_board", lambda: {**rows, "correria:mudos": {"gerencia": "GerencIA", "memoria": "MemorIA"}}), \
                mock.patch.object(S, "_quotas_board", lambda force=False: [{"app": "GerencIA", "apis": []}, {"app": "CorrerIA", "apis": []}]), \
                mock.patch.object(S, "_home_board", lambda wait=False: {"apps": [{"app": "gerencia"}, {"app": "resolvia"}], "faltam": [{"app": "gerencia"}]}):
            everything = (S.apps_board(), S.quotas_board(), S.home_board())
            P.without_opening({"gerencia", "memoria"})
            self.assertEqual(S.apps_board(), {"resolvia": rows["resolvia"]})
            self.assertEqual([g["app"] for g in S.quotas_board()], ["CorrerIA"])
            self.assertEqual(S.home_board(), {"apps": [{"app": "resolvia"}], "faltam": []})
            P.without_opening({"gerencia"})
            self.assertEqual(S.apps_board()["correria:mudos"], {"memoria": "MemorIA"})
            self.assertTrue(S.board_disabled("contas") and S.board_disabled("milhas") and not S.board_disabled("tarefas"))
            P.without_opening(())
            self.assertEqual((S.apps_board(), S.quotas_board(), S.home_board()), everything)

    def test_o_guardado_nasce_com_todos(self):
        """Quem pede primeiro não abre o GerencIA: o que fica guardado para a casa vem inteiro."""
        self.two_apps()
        P.without_opening({"gerencia"})
        seen_items = []
        with mock.patch.dict(S._apps_cache, t=0.0, v=None, indo=False), mock.patch.dict(S._quotas_cache, t=0.0, v=None, indo=False), \
                mock.patch.dict(S._board_home, t=0.0, v=None, indo=False), \
                mock.patch.object(S, "now_apps", lambda person, muted_list=None: (seen_items.append(P.outside()), ([], None))[1]), \
                mock.patch.object(S, "quotas_text", lambda force=False: (seen_items.append(P.outside()), '{"apps": []}')[1]), \
                mock.patch.object(S.IND, "all_items", lambda: (seen_items.append(P.outside()), {"apps": [], "faltam": []})[1]):
            S._fetch_apps()
            S._fetch_quotas()
            S._home_board(wait=True)
        self.assertEqual(seen_items, [frozenset()] * 3)

    def test_o_agora_de_cada_um(self):
        self.two_apps()
        S._now_cache.update(t=0.0, v=None)
        self.addCleanup(S._now_cache.update, t=0.0, v=None)
        S._now_of.clear()
        src = lambda person, scoreboard=False, so=None, muted_list=None: ([{"app": a["app"], "nome": a["nome"], "linhas": [{"texto": "Algo"}], "total": 1} for a in S.APPS.item_list()], None)  # noqa: E731
        with mock.patch.object(S, "now_apps", src), mock.patch.object(S, "_store_apps") as stashes:
            names = lambda u: [a["nome"] for a in self.with_(u, "/api/agora")[1]["apps"]]  # noqa: E731
            self.assertEqual([names("u-ana"), names("u-beto"), names("u-ana"), names("u-beto")], [["GerencIA", "ResolvIA"], ["ResolvIA"]] * 2)
            self.assertEqual(stashes.call_count, 1, "só o que a Ana leu fica para os quadros da casa; o segundo pedido de cada um vem do guardado")
        S.save_config({"quadros_on": S.load_config()["quadros_on"]})
        self.assertEqual(S._now_of, {}, "uma mudança nas Configurações limpa o de todos")


class OnScreen(Screen166):
    height, fits, photo = HomeUpToDate.height, HomeUpToDate.fits, HomeUpToDate.photo
    CARD = "#quem-abre"

    def setUp(self):
        super().setUp()
        self.access = at_home(self, who=())

    def home(self, user_id, adm, **kw):
        """O CorrerIA dentro do Home Assistant de mentira, com o login que o Ingress diz."""
        parent = f"""<!doctype html><meta name="viewport" content="width=device-width"><body style="margin:0"><home-assistant></home-assistant><iframe id="app" src="/" style="position:fixed;inset:0;width:100%;height:100%;border:0"></iframe>
            <script>document.querySelector('home-assistant').hass = {{ user: {{ id: '{user_id}', is_admin: {json.dumps(adm)} }} }};</script>"""
        self.open_(waits=None, before=lambda pg: (pg.set_extra_http_headers({"X-Remote-User-Id": user_id}),
                                                  pg.route("**/casa-falsa.html", lambda r: r.fulfill(body=parent, content_type="text/html"))), **kw)
        self.pg.goto(self.url + "casa-falsa.html")
        self.pg.wait_for_function("document.querySelector('#app').contentDocument.readyState === 'complete'")
        return next(f for f in self.pg.frames if f != self.pg.main_frame)

    def in_options(self, fr):
        fr.wait_for_function("window.CORRERIA_TESTE && CORRERIA_TESTE.S.e")
        fr.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'opcoes'; C.render(); }")
        fr.wait_for_selector("#conversas-velhas")

    def buttons(self, fr):
        return fr.evaluate("c => [...document.querySelectorAll(c + ' .chip')].map(b => [b.innerText.trim(), b.getAttribute('aria-pressed'), b.disabled])", self.CARD)

    def test_o_cartao(self):
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                self.access.do_change("u-ana", {"todos": False, "quem": []})
                fr = self.home("u-ana", True, width=wid, height=alt)
                self.pg.emulate_media(color_scheme=theme_name)
                self.in_options(fr)
                fr.wait_for_selector(f"{self.CARD} .chip")
                self.assertEqual(self.buttons(fr), [["Todos da casa", "false", False], ["Só alguns", "true", False], ["Ana", "true", True], ["Beto", "false", False], ["Tablet da sala", "false", False]])
                fr.click(f'{self.CARD} [data-v="u-beto"]')
                fr.wait_for_selector(f'{self.CARD} [data-v="u-beto"][aria-pressed="true"]')
                fr.wait_for_function("() => document.querySelector('#toast').innerText.includes('Beto abre o CorrerIA')")  # a escolha aparece no toque; o aviso, depois de salvar
                self.assertEqual(self.access.who, ["u-beto"])
                fr.click("#toast .toast-a")
                fr.wait_for_selector(f'{self.CARD} [data-v="u-beto"][aria-pressed="false"]')
                fr.wait_for_function("() => document.querySelector('#toast').innerText.includes('Desfeito')")
                self.assertEqual(self.access.who, [])
                m = fr.evaluate("""c => { const s = document.querySelector(c); s.style.alignSelf = 'start'; /* no computador, o cartão fica da altura do vizinho */ const r = s.getBoundingClientRect(), b = [...s.querySelectorAll('.chip')].map(x => x.getBoundingClientRect());
                    const q = s.querySelector('.sub-box').getBoundingClientRect(), t = s.querySelector('.chips-time').getBoundingClientRect(), a = s.firstElementChild.getBoundingClientRect();
                    return { sobra: document.documentElement.scrollWidth - innerWidth, baixos: b.filter(x => x.height < 49).length, dentro: b.every(x => x.right <= r.right && x.left >= r.left),
                        vao: Math.round(q.top - t.bottom), alto: Math.round(a.top - r.top), pe: Math.round(r.bottom - q.bottom), corta: [...s.querySelectorAll('.chip')].filter(x => x.scrollWidth > x.clientWidth + 1).length }; }""", self.CARD)
                self.assertEqual((m["sobra"], m["baixos"], m["dentro"], m["corta"], m["vao"]), (0, 0, True, 0, 14), m)
                self.assertLessEqual(abs(m["alto"] - m["pe"]), 2, m)
                fr.evaluate("c => { document.querySelector('#toast').classList.remove('on'); document.querySelector(c).scrollIntoView({ block: 'center' }); }", self.CARD)
                self.photo(f"187-quem-abre-{wid}")
                fr.click(f'{self.CARD} [data-a="acesso-todos"][data-v="1"]')
                fr.wait_for_selector(f"{self.CARD} .sub-box", state="detached")
                self.assertTrue(self.access.all_items)
                self.pg.close()

    def test_quem_nao_administra_nao_ve_o_cartao(self):
        self.access.do_change("u-ana", {"quem": ["u-beto"]})
        fr = self.home("u-beto", False)
        self.in_options(fr)
        self.assertEqual(fr.locator(self.CARD).count(), 0)

    def test_quem_nao_pode_ve_so_o_aviso(self):
        fr = self.home("u-tablet", False)
        self.assertEqual(fr.inner_text("h1"), "CorrerIA")
        self.assertIn(A.CANNOT, fr.inner_text("body"))
        self.photo("187-nao-pode")

    def test_o_home_assistant_fora_do_ar(self):
        fr = self.home("u-ana", True)
        outside = [True]
        self.replace("**/api/acesso", lambda j: None)
        self.pg.route("**/api/acesso", lambda r: r.fulfill(status=503, json={"erro": A.DONT_KNOW}) if outside[0] else r.fallback())
        self.in_options(fr)
        fr.wait_for_selector(f'{self.CARD} [data-a="de-novo"]')
        self.assertIn("Não consegui conferir quem administra.", fr.inner_text(self.CARD))
        outside[0] = False
        fr.click(f'{self.CARD} [data-a="de-novo"]')
        fr.wait_for_selector(f"{self.CARD} .chip")


for _n in [n for n in dir(Screen166) if n.startswith("test_")]:  # só o preparo dela; os testes rodam lá
    setattr(OnScreen, _n, None)
del Screen166, Base, HomeUpToDate

if __name__ == "__main__":
    unittest.main()
