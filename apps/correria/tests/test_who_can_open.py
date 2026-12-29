"""Quem abre o CorrerIA, e quem o abre só vê aqui os apps que também abre: nos quadros, nos Gráficos, na Conversa e no Adicionar. Ana administra,
Beto não; os apps, os números e o Home Assistant são de mentira."""
import json
import os
import threading
import unittest
import unittest.mock as mock

from tests.test_board import Base, S, pedir_url
from tests.base import AppFalso, pasta_temp
from tests.test_screen_last_backup import TELAS, CasaEmDia
from tests.test_screen_read_only_connections import Tela166
from shared import access_control as A
from integrations import apps as P

CASA = [{"id": "u-ana", "name": "Ana", "is_active": True, "is_owner": True, "group_ids": ["system-admin"]},
        {"id": "u-beto", "name": "Beto", "is_active": True, "is_owner": False, "group_ids": ["system-users"]},
        {"id": "u-tablet", "name": "Tablet da sala", "is_active": True, "is_owner": False, "group_ids": ["system-users"]}]


def ws(comando):
    if comando["type"] == "config/auth/list":
        return CASA
    raise OSError("sem resposta")


def na_casa(teste, quem=("u-beto",), todos=False):
    """O acesso do CorrerIA como na casa (só quem administra, e o Beto), do zero."""
    novo = A.Acesso(pasta_temp(teste), S.SHARE_DIR, "correria", ws, todos=False)
    novo.mudar("u-ana", {"todos": todos, "quem": list(quem)})
    p = mock.patch.object(S, "ACESSO", novo)
    p.start()
    teste.addCleanup(p.stop)
    return novo


def fecha_app(app, quem=("u-ana",)):
    """O share/<app>/acesso.json de um app que só quem está em quem abre."""
    os.makedirs(os.path.join(S.SHARE_DIR, app), exist_ok=True)
    with open(os.path.join(S.SHARE_DIR, app, "acesso.json"), "w", encoding="utf-8") as f:
        json.dump({"versao": 1, "todos": False, "quem": [A.marca(x) for x in quem]}, f)


class QuemAbre(Base):
    def setUp(self):
        super().setUp()
        self.addCleanup(P.sem_abrir, ())
        na_casa(self)

    def com(self, login, caminho, metodo="GET", corpo=None):
        st, r = pedir_url(self.url + caminho, metodo, corpo, cab={"X-Remote-User-Id": login})
        return st, r if caminho == "/" else json.loads(r)

    def dois_apps(self):
        """O GerencIA, que só a Ana abre, e o ResolvIA, de todos."""
        self.apps = {}
        for app, nome in (("gerencia", "GerencIA"), ("resolvia", "ResolvIA")):
            self.apps[app] = AppFalso(nome)
            self.addCleanup(self.apps[app].fechar)
            self.apps[app].publicar(S.SHARE_DIR, app)
        fecha_app("gerencia")

    def test_so_quem_foi_liberado(self):
        self.assertEqual([self.com(u, "/api/estado")[0] for u in ("u-ana", "u-beto", "u-tablet")], [200, 200, 403])
        st, r = self.com("u-tablet", "/api/estado")
        self.assertEqual(r, {"erro": A.NAO_PODE, "codigo": "sem_acesso"})
        st, pagina = self.com("u-tablet", "/")
        self.assertEqual(st, 403)
        self.assertIn(A.NAO_PODE, pagina.decode())
        self.assertNotIn(b"app.js", pagina)
        st, r = self.com("u-tablet", "/api/config", "POST", {"ia_on": False, "x": "a" * 5000})
        self.assertEqual((st, r["codigo"]), (403, "sem_acesso"))
        self.assertTrue(S.ler_config()["ia_on"], "nada gravado")

    def test_quem_administra_escolhe(self):
        _st, r = self.com("u-ana", "/api/acesso")
        self.assertEqual([(u["nome"], u["admin"], u["pode"]) for u in r["logins"]], [("Ana", True, True), ("Beto", False, True), ("Tablet da sala", False, False)])
        self.assertEqual(self.com("u-beto", "/api/acesso"), (200, {"administra": False}))
        self.assertEqual(self.com("u-beto", "/api/acesso", "POST", {"todos": True})[0], 403)
        self.assertEqual(self.com("u-ana", "/api/acesso", "POST", {"quem": ["u-outro"]})[0], 400)
        self.assertEqual(self.com("u-ana", "/api/acesso", "POST", {"quem": []})[0], 200)
        self.assertEqual(self.com("u-beto", "/api/estado")[0], 403)
        self.assertEqual(self.com("u-ana", "/api/acesso", "POST", {"todos": True})[0], 200)
        self.assertEqual(self.com("u-tablet", "/api/estado")[0], 200)

    def test_o_app_que_a_pessoa_nao_abre_some(self):
        self.dois_apps()
        ana, beto = self.com("u-ana", "/api/estado")[1], self.com("u-beto", "/api/estado")[1]
        nomes = lambda e: [a["nome"] for a in e["apps"]]  # noqa: E731
        self.assertEqual((nomes(ana), nomes(beto)), (["GerencIA", "ResolvIA"], ["ResolvIA"]))
        self.assertNotIn("GerencIA", [a["nome"] for a in beto["apps_desligados"]], "não é um app sem a integração")
        self.assertNotIn("GerencIA", json.dumps(beto["adicionar"], ensure_ascii=False))
        self.assertIn("GerencIA", json.dumps(ana["adicionar"], ensure_ascii=False))
        do = lambda e: {m["tipo"]: m for m in e["quadro"]["modelos"]}  # noqa: E731
        self.assertEqual((do(beto)["contas"]["disponivel"], do(beto)["contas"]["fora"], do(beto)["contas"]["porque"]), (False, True, "O GerencIA não está liberado para você."))
        self.assertTrue(do(ana)["contas"]["disponivel"] and do(beto)["tarefas"]["disponivel"])
        self.assertEqual(nomes(self.com("u-ana", "/api/estado")[1]), ["GerencIA", "ResolvIA"], "o pedido do Beto não muda o da Ana")

    def test_a_conversa_nao_tem_as_ferramentas_dele(self):
        self.dois_apps()
        ids = lambda: {f["app"]["app"] for f in S.FERR.todas()}  # noqa: E731
        self.assertLessEqual({"gerencia", "resolvia"}, ids())
        P.sem_abrir({"gerencia"})
        self.assertTrue("resolvia" in ids() and "gerencia" not in ids())
        self.assertIsNone(S.FERR.achar("gerencia_resumo"))
        diz = S.FERR.instrucoes()
        self.assertIn("Módulos que não estão liberados para quem pergunta: GerencIA.", diz)
        self.assertNotIn("GerencIA (um assunto)", diz)
        with P.da_casa():
            self.assertIn("gerencia", ids())
        self.assertEqual(P.fora(), {"gerencia"})
        de_fora = []
        fio = threading.Thread(target=lambda: de_fora.append(P.fora()))
        fio.start()
        fio.join()
        self.assertEqual(de_fora, [frozenset()], "os outros fios (os laços, os avisos) seguem com todos")

    def test_os_quadros_sem_o_que_e_dele(self):
        """O que ficou guardado é da casa toda, e cada um recebe só os apps que abre."""
        self.dois_apps()
        linhas = {"gerencia": {"nome": "GerencIA", "linhas": [{"texto": "Luz Exemplo"}], "total": 1}, "resolvia": {"nome": "ResolvIA", "linhas": [], "total": 0}}
        with mock.patch.object(S, "_quadro_apps", lambda: {**linhas, "correria:mudos": {"gerencia": "GerencIA", "memoria": "MemorIA"}}), \
                mock.patch.object(S, "_quadro_cotas", lambda forcar=False: [{"app": "GerencIA", "apis": []}, {"app": "CorrerIA", "apis": []}]), \
                mock.patch.object(S, "_quadro_casa", lambda esperar=False: {"apps": [{"app": "gerencia"}, {"app": "resolvia"}], "faltam": [{"app": "gerencia"}]}):
            tudo = (S.quadro_apps(), S.quadro_cotas(), S.quadro_casa())
            P.sem_abrir({"gerencia", "memoria"})
            self.assertEqual(S.quadro_apps(), {"resolvia": linhas["resolvia"]})
            self.assertEqual([g["app"] for g in S.quadro_cotas()], ["CorrerIA"])
            self.assertEqual(S.quadro_casa(), {"apps": [{"app": "resolvia"}], "faltam": []})
            P.sem_abrir({"gerencia"})
            self.assertEqual(S.quadro_apps()["correria:mudos"], {"memoria": "MemorIA"})
            self.assertTrue(S.quadro_desligado("contas") and S.quadro_desligado("milhas") and not S.quadro_desligado("tarefas"))
            P.sem_abrir(())
            self.assertEqual((S.quadro_apps(), S.quadro_cotas(), S.quadro_casa()), tudo)

    def test_o_guardado_nasce_com_todos(self):
        """Quem pede primeiro não abre o GerencIA: o que fica guardado para a casa vem inteiro."""
        self.dois_apps()
        P.sem_abrir({"gerencia"})
        vistos = []
        with mock.patch.dict(S._apps_cache, t=0.0, v=None, indo=False), mock.patch.dict(S._cotas_cache, t=0.0, v=None, indo=False), \
                mock.patch.dict(S._casa_quadro, t=0.0, v=None, indo=False), \
                mock.patch.object(S, "agora_apps", lambda pessoa, mudos=None: (vistos.append(P.fora()), ([], None))[1]), \
                mock.patch.object(S, "texto_cotas", lambda forcar=False: (vistos.append(P.fora()), '{"apps": []}')[1]), \
                mock.patch.object(S.IND, "todos", lambda: (vistos.append(P.fora()), {"apps": [], "faltam": []})[1]):
            S._buscar_apps()
            S._buscar_cotas()
            S._quadro_casa(esperar=True)
        self.assertEqual(vistos, [frozenset()] * 3)

    def test_o_agora_de_cada_um(self):
        self.dois_apps()
        S._agora_cache.update(t=0.0, v=None)
        self.addCleanup(S._agora_cache.update, t=0.0, v=None)
        S._agora_de.clear()
        de = lambda pessoa, placar=False, so=None, mudos=None: ([{"app": a["app"], "nome": a["nome"], "linhas": [{"texto": "Algo"}], "total": 1} for a in S.APPS.lista()], None)  # noqa: E731
        with mock.patch.object(S, "agora_apps", de), mock.patch.object(S, "_guardar_apps") as guarda:
            nomes = lambda u: [a["nome"] for a in self.com(u, "/api/agora")[1]["apps"]]  # noqa: E731
            self.assertEqual([nomes("u-ana"), nomes("u-beto"), nomes("u-ana"), nomes("u-beto")], [["GerencIA", "ResolvIA"], ["ResolvIA"]] * 2)
            self.assertEqual(guarda.call_count, 1, "só o que a Ana leu fica para os quadros da casa; o segundo pedido de cada um vem do guardado")
        S.salvar_config({"quadros_on": S.ler_config()["quadros_on"]})
        self.assertEqual(S._agora_de, {}, "uma mudança nas Configurações limpa o de todos")


class NaTela(Tela166):
    altura, cabe, foto = CasaEmDia.altura, CasaEmDia.cabe, CasaEmDia.foto
    CARD = "#quem-abre"

    def setUp(self):
        super().setUp()
        self.acesso = na_casa(self, quem=())

    def casa(self, usuario, adm, **kw):
        """O CorrerIA dentro do Home Assistant de mentira, com o login que o Ingress diz."""
        pai = f"""<!doctype html><meta name="viewport" content="width=device-width"><body style="margin:0"><home-assistant></home-assistant><iframe id="app" src="/" style="position:fixed;inset:0;width:100%;height:100%;border:0"></iframe>
            <script>document.querySelector('home-assistant').hass = {{ user: {{ id: '{usuario}', is_admin: {json.dumps(adm)} }} }};</script>"""
        self.abrir(espera=None, antes=lambda pg: (pg.set_extra_http_headers({"X-Remote-User-Id": usuario}),
                                                  pg.route("**/casa-falsa.html", lambda r: r.fulfill(body=pai, content_type="text/html"))), **kw)
        self.pg.goto(self.url + "casa-falsa.html")
        self.pg.wait_for_function("document.querySelector('#app').contentDocument.readyState === 'complete'")
        return next(f for f in self.pg.frames if f != self.pg.main_frame)

    def nas_opcoes(self, fr):
        fr.wait_for_function("window.CORRERIA_TESTE && CORRERIA_TESTE.S.e")
        fr.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'opcoes'; C.render(); }")
        fr.wait_for_selector("#conversas-velhas")

    def botoes(self, fr):
        return fr.evaluate("c => [...document.querySelectorAll(c + ' .chip')].map(b => [b.innerText.trim(), b.getAttribute('aria-pressed'), b.disabled])", self.CARD)

    def test_o_cartao(self):
        for larg, alt, tema in TELAS:
            with self.subTest(largura=larg):
                self.acesso.mudar("u-ana", {"todos": False, "quem": []})
                fr = self.casa("u-ana", True, largura=larg, altura=alt)
                self.pg.emulate_media(color_scheme=tema)
                self.nas_opcoes(fr)
                fr.wait_for_selector(f"{self.CARD} .chip")
                self.assertEqual(self.botoes(fr), [["Todos da casa", "false", False], ["Só alguns", "true", False], ["Ana", "true", True], ["Beto", "false", False], ["Tablet da sala", "false", False]])
                fr.click(f'{self.CARD} [data-v="u-beto"]')
                fr.wait_for_selector(f'{self.CARD} [data-v="u-beto"][aria-pressed="true"]')
                self.assertEqual(self.acesso.quem, ["u-beto"])
                self.assertIn("Beto abre o CorrerIA", fr.inner_text("#toast"))
                fr.click("#toast .toast-a")
                fr.wait_for_selector(f'{self.CARD} [data-v="u-beto"][aria-pressed="false"]')
                self.assertEqual(self.acesso.quem, [])
                m = fr.evaluate("""c => { const s = document.querySelector(c), r = s.getBoundingClientRect(), b = [...s.querySelectorAll('.chip')].map(x => x.getBoundingClientRect());
                    const q = s.querySelector('.sub-box').getBoundingClientRect(), t = s.querySelector('.chips-tempo').getBoundingClientRect(), a = s.firstElementChild.getBoundingClientRect();
                    return { sobra: document.documentElement.scrollWidth - innerWidth, baixos: b.filter(x => x.height < 49).length, dentro: b.every(x => x.right <= r.right && x.left >= r.left),
                        vao: Math.round(q.top - t.bottom), alto: Math.round(a.top - r.top), pe: Math.round(r.bottom - q.bottom), corta: [...s.querySelectorAll('.chip')].filter(x => x.scrollWidth > x.clientWidth + 1).length }; }""", self.CARD)
                self.assertEqual((m["sobra"], m["baixos"], m["dentro"], m["corta"], m["vao"]), (0, 0, True, 0, 14), m)
                self.assertLessEqual(abs(m["alto"] - m["pe"]), 2, m)
                fr.evaluate("c => { document.querySelector('#toast').classList.remove('on'); document.querySelector(c).scrollIntoView({ block: 'center' }); }", self.CARD)
                self.foto(f"187-quem-abre-{larg}")
                fr.click(f'{self.CARD} [data-a="acesso-todos"][data-v="1"]')
                fr.wait_for_selector(f"{self.CARD} .sub-box", state="detached")
                self.assertTrue(self.acesso.todos)
                self.pg.close()

    def test_quem_nao_administra_nao_ve_o_cartao(self):
        self.acesso.mudar("u-ana", {"quem": ["u-beto"]})
        fr = self.casa("u-beto", False)
        self.nas_opcoes(fr)
        self.assertEqual(fr.locator(self.CARD).count(), 0)

    def test_quem_nao_pode_ve_so_o_aviso(self):
        fr = self.casa("u-tablet", False)
        self.assertEqual(fr.inner_text("h1"), "CorrerIA")
        self.assertIn(A.NAO_PODE, fr.inner_text("body"))
        self.foto("187-nao-pode")

    def test_o_home_assistant_fora_do_ar(self):
        fr = self.casa("u-ana", True)
        fora = [True]
        self.trocar("**/api/acesso", lambda j: None)
        self.pg.route("**/api/acesso", lambda r: r.fulfill(status=503, json={"erro": A.NAO_SEI}) if fora[0] else r.fallback())
        self.nas_opcoes(fr)
        fr.wait_for_selector(f'{self.CARD} [data-a="de-novo"]')
        self.assertIn("Não consegui conferir quem administra.", fr.inner_text(self.CARD))
        fora[0] = False
        fr.click(f'{self.CARD} [data-a="de-novo"]')
        fr.wait_for_selector(f"{self.CARD} .chip")


for _n in [n for n in dir(Tela166) if n.startswith("test_")]:  # só o preparo dela; os testes rodam lá
    setattr(NaTela, _n, None)
del Tela166, Base, CasaEmDia

if __name__ == "__main__":
    unittest.main()
