"""Procurar na casa toda, sem IA: o que cada app responde vira linhas iguais, com o caminho para abrir no lugar certo. As respostas são as dos apps
de verdade, com a casa inventada; a data de hoje, nos testes das linhas, é 27/12/2026."""
import json
import os
import unittest
from datetime import date
import unittest.mock as mock

from tests.test_board import Base, S, request_url
from tests.base import FakeApp
from tests.test_screen_last_backup import SCREEN_LIST, HomeUpToDate
from tests.test_screen_read_only_connections import Screen166
from tests.test_who_can_open import close_app, at_home
from integrations import apps as A
from services import search_apps as P

TODAY = date(2026, 12, 27)
NAMES = {k: n for k, n, _ in A.FAMILY}


def ev(id_, title, data, start="", src="casa", **k):
    return {"id": id_, "titulo": title, "data": data, "de": src, **({"inicio": start} if start else {}), "calendario": "Casa", **k}


CALENDAR = {
    "vindo": [ev("calendar.casa|f1|20261227", "Limpar a geladeira", "2026-12-27", modelo="Rotina da casa", quem="Davi"),
              ev("calendar.casa|f1|20270127", "Limpar a geladeira", "2027-01-27", modelo="Rotina da casa", quem="Davi"),
              ev("calendar.ana|f2|x", "Entrega da geladeira", "2027-01-10", "10:00", src="Ana")],
    "ido": [ev("calendar.casa|f1|20261127", "Limpar a geladeira", "2026-11-27", modelo="Rotina da casa"), ev("calendar.casa|f3|y", "Técnico da geladeira", "2026-03-02", "09:00"),
            ev("calendar.casa|f4|z", "Medir a geladeira", "2026-05-02")]}
RESPONSES = {
    "resolvia": {"tarefas": {"tarefas": [
        {"id": "todo.casa:u9", "lista": "Casa", "texto": "Trocar a borracha da geladeira", "situacao": "pendente", "prazo": "2026-12-26", "atrasada": True},
        {"id": "todo.casa:u1", "lista": "Casa", "texto": "Descongelar a geladeira", "situacao": "pendente", "prazo": "2026-12-28"},
        {"id": "todo.casa:u2", "lista": "Casa", "texto": "Nivelar a geladeira", "situacao": "pendente", "prazo": "2027-02-01"},
        {"id": "todo.casa:u4", "lista": "Casa", "texto": "Pintar a geladeira", "situacao": "pendente"},
        {"id": "todo.casa:u3", "lista": "Casa", "texto": "Vender a geladeira velha", "situacao": "concluida", "prazo": "2026-01-02"}]}},
    "memoria": {"buscar": {"folhas": [{"id": "ab12", "bloco": "Manual da casa", "titulo": "☐ Geladeira Lume", "trecho": "Série ABC123 " + "e mais " * 30}, {"id": "ab13", "bloco": "Receitas", "titulo": "", "trecho": ""}]}},
    "inventario": {"buscar_itens": {"itens": [
        {"id": "coz-004", "nome": "Geladeira Lume", "comodo": "Cozinha", "zona": "Pia", "valor": 2600.0, "garantia_ate": "2027-05-10", "garantia_dias": 134},
        {"id": "coz-005", "nome": "Geladeira de praia", "comodo": "Depósito", "garantia_ate": "2026-05-10", "garantia_dias": -231},
        {"id": "coz-006", "nome": "Geladeira pequena", "comodo": "Depósito", "garantia_ate": "2026-12-26", "garantia_dias": -1},
        {"id": "con-001", "nome": "Filtro da geladeira", "comodo": "Consumíveis", "tipo": "consumível", "dura_ate": "2027-03-01"},
        {"id": "con-002", "nome": "Limpador de geladeira", "comodo": "Consumíveis", "tipo": "consumível", "validade": "2027-04-01"}]}},
    "gerencia": {"lancamentos": {"lancamentos": [
        {"id": "l4", "data": "2027-01-15", "descricao": "Geladeira nova", "valor": 333.34, "categoria": "Casa", "situacao": "a pagar", "conta": "Banco Sol", "parcela": "3/3"},
        {"id": "v:r1:2027-01", "data": "2027-01-10", "descricao": "Seguro da geladeira", "valor": 12, "categoria": "Casa", "situacao": "a pagar", "conta": "Banco Sol", "fixo": "ainda não lançado"},
        {"id": "l3", "data": "2026-12-15", "descricao": "Geladeira nova", "valor": 333.33, "categoria": "Casa", "situacao": "a pagar", "conta": "Banco Sol", "parcela": "2/3"},
        {"id": "l2", "data": "2026-08-02", "descricao": "Conserto da geladeira", "valor": 1250.5, "categoria": "Casa", "situacao": "pago", "conta": "Banco Sol"},
        {"id": "l1", "data": "2026-02-02", "descricao": "Conserto da geladeira", "valor": 80, "categoria": "Casa", "situacao": "pago", "conta": "Banco Sol"}]}},
    "odisseia": {"buscar": "2 títulos:\n- t12 | A geladeira mágica (2010) · filme · visto em 03/12/2026 · Ana, Beto\n- t13 | Geladeira\nfim"},
    "economia": {"lista": "Lista de compras (4 itens).\nListas prontas: Semanal (padrão).\n- 3 × Filtro de geladeira 1 un: em Semanal; mais barato no Loja Sol, R$ 1.039,90 (Loja Lua R$ 1.100,00), 1 un\n"
                          "- Geladeira: em miniatura: sem lista; sem preço na última busca\n- Café 500 g: em Semanal; mais barato no Loja Sol, R$ 14,90"},
}


def answers(app):
    def use(name, args):
        if app == "cronologia":
            return {"eventos": [e for e in CALENDAR["vindo"] + CALENDAR["ido"] if args["de"] <= e["data"] <= args["ate"]]}
        return RESPONSES[app][name]
    return use


def rows(app, text="geladeira", use=None):
    return P.search(app, text, use or answers(app), TODAY)


class EveryYear(unittest.TestCase):
    """O que está a mais de um ano: a primeira resposta é a do ano, e a de longe olha um ano por vez, para nenhum módulo recusar o período."""

    def test_far_away(self):
        old = {"id": "a|velho|1", "titulo": "Geladeira: a garantia", "data": "2020-03-04", "calendario": "Casa"}
        ahead = {"id": "a|futuro|1", "titulo": "Geladeira: trocar", "data": "2030-06-01", "calendario": "Casa"}
        asked = []

        def use(name, args):
            days = (P.date.fromisoformat(args["ate"]) - P.date.fromisoformat(args["de"])).days
            self.assertLess(days, 366)
            asked.append((args["de"], args["ate"]))
            return {"eventos": [e for e in (old, ahead) if args["de"] <= e["data"] <= args["ate"]]}
        near = P.search("cronologia", "geladeira", use, TODAY)
        self.assertEqual((near["total"], near["longe"], len(asked)), (0, True, 2))
        asked.clear()
        far = P.search("cronologia", "geladeira", use, TODAY, far=True)
        self.assertEqual(([x["nome"] for x in far["itens"]], "longe" in far, "faltou" in far), (["Geladeira: trocar", "Geladeira: a garantia"], False, False))
        days = sorted(asked)
        self.assertTrue(all((P.date.fromisoformat(b[0]) - P.date.fromisoformat(a[1])).days == 1 for a, b in zip(days, days[1:])), "nenhum dia fica de fora nem vem duas vezes")

    def test_a_year_that_does_not_answer(self):
        calls = []

        def use(name, args):
            calls.append(1)
            if len(calls) > 4:
                raise P.apps_calls.AppError("não respondeu")
            return {"lancamentos": [{"id": f"l{len(calls)}", "data": args["de"], "descricao": "Geladeira", "valor": 10}]}
        far = P.search("gerencia", "geladeira", use, TODAY, far=True)
        self.assertEqual((far["total"], far["faltou"]), (4, True), "o que já veio fica")
        with self.assertRaises(P.apps_calls.AppError):
            P.search("gerencia", "geladeira", use, TODAY)
        self.assertNotIn("longe", P.search("odisseia", "geladeira", answers("odisseia"), TODAY))


class TheRows(unittest.TestCase):
    def correct(self, app, text, awaited):
        r = rows(app, text)
        self.assertEqual([(x["nome"], x["diz"], x["caminho"]) for x in r["itens"]], awaited)
        self.assertEqual(r["total"], len(awaited))

    def test_o_cronologia_diz_a_proxima_vez(self):
        self.correct("cronologia", "geladeira", [
            ("Limpar a geladeira", "hoje · Rotina da casa · Davi", "/evento/calendar.casa%7Cf1%7C20261227"),
            ("Entrega da geladeira", "10/01/2027, 10:00 · Ana", "/evento/calendar.ana%7Cf2%7Cx"),
            ("Medir a geladeira", "02/05/2026", "/evento/calendar.casa%7Cf4%7Cz"),
            ("Técnico da geladeira", "02/03/2026, 09:00", "/evento/calendar.casa%7Cf3%7Cy")])

    def test_o_resolvia_diz_o_prazo(self):
        self.correct("resolvia", "geladeira", [
            ("Trocar a borracha da geladeira", "Casa · atrasada desde ontem", "/tarefa/todo.casa%3Au9"),
            ("Descongelar a geladeira", "Casa · vence amanhã", "/tarefa/todo.casa%3Au1"),
            ("Nivelar a geladeira", "Casa · vence em 01/02/2027", "/tarefa/todo.casa%3Au2"),
            ("Pintar a geladeira", "Casa", "/tarefa/todo.casa%3Au4"),
            ("Vender a geladeira velha", "Casa · feita", "/tarefa/todo.casa%3Au3")])

    def test_o_memoria(self):
        r = rows("memoria")
        self.assertEqual([x["nome"] for x in r["itens"]], ["Geladeira Lume", "Sem título"])
        self.assertTrue(r["itens"][0]["diz"].startswith("Manual da casa · Série ABC123 e mais") and r["itens"][0]["diz"].endswith("…"))
        self.assertEqual((len(r["itens"][0]["diz"]) <= 90 + len("Manual da casa · "), r["itens"][1]["diz"], r["itens"][1]["caminho"]), (True, "Receitas", "/folha/ab13"))

    def test_o_inventaria_diz_onde_e_ate_quando(self):
        self.correct("inventario", "geladeira", [
            ("Geladeira Lume", "Cozinha · Pia · R$ 2.600,00 · garantia até 10/05/2027", "/i/coz-004"),
            ("Geladeira de praia", "Depósito · garantia acabou em 10/05/2026", "/i/coz-005"),
            ("Geladeira pequena", "Depósito · garantia acabou ontem", "/i/coz-006"),
            ("Filtro da geladeira", "Consumíveis · dura até 01/03/2027", "/i/con-001"),
            ("Limpador de geladeira", "Consumíveis · validade 01/04/2027", "/i/con-002")])

    def test_o_gerencia_mostra_o_mais_perto_de_hoje_do_que_se_repete(self):
        self.correct("gerencia", "geladeira", [
            ("Geladeira nova", "R$ 333,33 · 15/12/2026 · parcela 2/3 · Casa · a pagar", "/lancamento/l3"),
            ("Conserto da geladeira", "R$ 1.250,50 · 02/08/2026 · Casa · pago", "/lancamento/l2"),
            ("Conserto da geladeira", "R$ 80,00 · 02/02/2026 · Casa · pago", "/lancamento/l1"),
            ("Seguro da geladeira", "R$ 12,00 · 10/01/2027 · Casa · a pagar", "/lancamento/v%3Ar1%3A2027-01")])

    def test_o_odisseia_e_o_economia_que_respondem_em_texto(self):
        self.correct("odisseia", "geladeira", [("A geladeira mágica (2010)", "filme · visto em 03/12/2026 · Ana, Beto", "/titulo/t12"), ("Geladeira", "", "/titulo/t13")])
        self.correct("economia", "geladeira", [("Filtro de geladeira 1 un", "Na lista de compras · 3 unidades · R$ 1.039,90 cada no Loja Sol", "/item/Filtro%20de%20geladeira%201%20un"),
                                             ("Geladeira: em miniatura", "Na lista de compras", "/item/Geladeira%3A%20em%20miniatura")])

    def test_todas_as_palavras_em_qualquer_ordem(self):
        requests = []

        def use(app):
            r = answers(app)
            return lambda name, args: (requests.append((app, args.get("busca") or args.get("texto"))), r(name, args))[1]
        self.assertEqual([x["nome"] for x in rows("resolvia", "geladeira  BORRACHA", use("resolvia"))["itens"]], ["Trocar a borracha da geladeira"])
        self.assertEqual([x["nome"] for x in rows("economia", "gela filtro", use("economia"))["itens"]], ["Filtro de geladeira 1 un"])
        rows("inventario", "lume geladeira", use("inventario"))
        self.assertEqual(requests, [("resolvia", "geladeira"), ("economia", None), ("inventario", "lume geladeira")], "quem procura a frase inteira recebe a palavra maior")
        self.assertEqual(rows("cronologia", "geladeira calendar")["total"], 0, "o id não conta")

    def test_quem_comeca_assim_vem_primeiro(self):
        ts = [{"id": str(i), "lista": "Ar livre", "texto": t, "situacao": "pendente"} for i, t in enumerate(("Pagar a luz", "Limpar o filtro do ar", "Trocar o gás", "Árvore do jardim"))]
        r = rows("resolvia", "ar", lambda name, args: {"tarefas": ts})
        self.assertEqual([x["nome"] for x in r["itens"]], ["Limpar o filtro do ar", "Árvore do jardim", "Pagar a luz", "Trocar o gás"])

    def test_o_que_nao_da_para_procurar(self):
        never = mock.Mock(side_effect=AssertionError)
        for text in ("", "a", "  ã ", None, 12, "´"):
            self.assertEqual(rows("inventario", text, never), {"itens": [], "total": 0}, text)
        for crooked in ("", None, [], {"itens": "x"}, {"itens": [1, {"id": "x"}]}):
            self.assertEqual(rows("inventario", "geladeira", lambda n, a, t=crooked: t)["itens"], [])
        many = [{"id": f"i{n}", "nome": f"Caixa {n}", "comodo": "Depósito", "garantia_ate": "x"} for n in range(60)]
        r = rows("inventario", "caixa", lambda n, a: {"itens": many})
        self.assertEqual((len(r["itens"]), r["total"], r["itens"][0]["diz"]), (P.MAX_LINES, 60, "Depósito"))

    def test_todo_app_da_familia_responde(self):
        self.assertEqual(sorted(P.APPS), sorted(NAMES))
        self.assertEqual(sorted(P.ORDER), sorted(P.APPS))


class SearchApp(FakeApp):
    """Um app com as respostas de cima. .chegou guarda quem perguntou e o quê."""

    def __init__(self, app):
        super().__init__(NAMES[app])
        self.app, self.arrived, self.error = app, [], None

        def route(h, c):
            if h.command == "GET":
                return 200, {"ferramentas": []}
            self.arrived.append((c["nome"], c["argumentos"], c["pessoa"]))
            if self.error:
                return self.error
            r = {"eventos": CALENDAR["vindo"]} if app == "cronologia" else RESPONSES[app][c["nome"]]
            return 200, {"texto": r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)}
        self.route_list["/api/integracao/ferramentas"] = route

    def publish(self, share, app=None, dashboard=True):
        super().publish(share, self.app)
        file = os.path.join(share, self.app, "correria.json")
        with open(file, encoding="utf-8") as f:
            d = json.load(f)
        with open(file, "w", encoding="utf-8") as f:
            json.dump({**d, **({"painel": f"/app/a1b2c3d4_{self.app}"} if dashboard else {})}, f)


def turns_on(teste, *which_ones):
    out = {}
    for app in which_ones:
        out[app] = SearchApp(app)
        teste.addCleanup(out[app].close)
        out[app].publish(S.SHARE_DIR)
    S.APPS._when = 0
    return out


class InServer(Base):
    def search(self, app, text="geladeira", login=""):
        st, r = request_url(self.url + "/api/procurar", "POST", {"app": app, "texto": text}, hdr={**self.HDR, **({"X-Remote-User-Id": login} if login else {})})
        return st, json.loads(r)

    def test_desligado_de_inicio(self):
        turns_on(self, "gerencia")
        self.assertEqual(S.app_state()["procurar"], {"on": False, "apps": [{"app": "gerencia", "nome": "GerencIA"}]})
        st, r = self.search("gerencia")
        self.assertEqual((st, r["erro"]), (400, "O Procurar na casa toda está desligado. Ligue em Mais › Configurações › Opções."))

    def test_um_app_por_vez(self):
        ap = turns_on(self, "gerencia", "inventario", "memoria")
        S.save_config({"procurar_on": True})
        self.assertEqual([a["app"] for a in S.app_state()["procurar"]["apps"]], ["inventario", "gerencia", "memoria"])
        st, r = self.search("inventario")
        self.assertEqual((st, r["app"], r["total"], r["itens"][0]), (200, "inventario", 5, {"nome": "Geladeira Lume", "diz": "Cozinha · Pia · R$ 2.600,00 · garantia até 10/05/2027",
                                                                                         "href": "/app/a1b2c3d4_inventario/i/coz-004"}))
        self.assertEqual(ap["inventario"].arrived[0][:2], ("buscar_itens", {"texto": "geladeira", "limite": 100}))
        self.assertEqual(ap["gerencia"].arrived, [], "só o app pedido")
        ap["inventario"].publish(S.SHARE_DIR, dashboard=False)
        self.assertEqual(self.search("inventario")[1]["itens"][0]["href"], "", "fora do Home Assistant, sem caminho")
        self.assertEqual(self.search("odisseia"), (400, {"erro": "Esse módulo não está ligado ao CorrerIA."}))
        self.assertEqual(self.search("inventario", "a")[1]["total"], 0)

    def test_o_app_fora_do_ar_e_a_parte_desligada(self):
        ap = turns_on(self, "memoria")
        S.save_config({"procurar_on": True})
        ap["memoria"].error = (400, {"erro": "Isso está desligado."})
        self.assertEqual(self.search("memoria")[1], {"app": "memoria", "total": 0, "itens": []})
        ap["memoria"].error = (500, {"erro": "Não consegui fazer isso. Tente de novo."})
        self.assertEqual(self.search("memoria")[1], {"app": "memoria", "total": 0, "itens": [], "erro": True})

    def test_so_os_apps_que_a_pessoa_abre(self):
        ap = turns_on(self, "gerencia", "memoria")
        S.save_config({"procurar_on": True})
        at_home(self)
        close_app("gerencia")
        self.assertEqual(self.search("gerencia", login="u-beto"), (400, {"erro": "Esse módulo não está ligado ao CorrerIA."}))
        self.assertEqual((self.search("memoria", login="u-beto")[0], self.search("gerencia", login="u-ana")[0]), (200, 200))
        self.assertEqual([len(ap[a].arrived) for a in ("gerencia", "memoria")], [2, 1])

    def test_pelas_ias(self):
        S.change_options({"procurar_na_casa_toda": True})
        self.assertTrue(S.load_config()["procurar_on"] and json.loads(S.options_text())["procurar_na_casa_toda"])


class OnScreen(Screen166):
    height, fits, photo = HomeUpToDate.height, HomeUpToDate.fits, HomeUpToDate.photo

    def setUp(self):
        super().setUp()
        self.apps = turns_on(self, "inventario", "gerencia", "cronologia", "resolvia", "memoria", "economia", "odisseia")
        S.save_config({"procurar_on": True, "rondas_on": True})
        self.addCleanup(S.save_config, {"procurar_on": False, "rondas_on": False})

    def go_to(self, wid=390, alt=844, theme_name="dark", **k):
        self.open_(width=wid, height=alt, **({} if wid >= 1000 else {"has_touch": True, "is_mobile": True}), **k)
        self.pg.emulate_media(color_scheme=theme_name)
        self.pg.click('#sidebar [data-v="procurar"]' if wid >= 1000 else '.header-bts [data-a="tela-procurar"]')
        self.pg.wait_for_selector("#search-casa")

    def card_list(self):
        return self.pg.evaluate("[...document.querySelectorAll('[data-proc]')].map(x => [x.dataset.proc, x.querySelectorAll('li').length])")

    def search(self, text):
        self.pg.fill("#search-casa", text)
        self.pg.wait_for_function("t => (CORRERIA_TESTE.S.proc || {}).texto === t", arg=text)
        self.pg.wait_for_function("!document.querySelector('#find-body').textContent.includes('Procurando')")

    def test_tudo_junto(self):
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                self.go_to(wid, alt, theme_name)
                self.assertEqual(self.pg.evaluate("document.activeElement.id === 'search-casa'"), wid >= 1000, "no celular, o teclado só abre no toque")
                self.assertIn("Todos os módulos ligados respondem.", self.pg.inner_text("#find-body"))
                self.photo(f"187-procurar-vazio-{wid}")
                self.pg.fill("#search-casa", "geladeira")
                self.pg.wait_for_function("document.querySelectorAll('[data-proc]').length === 7")
                self.assertEqual([a for a, _ in self.card_list()], ["inventario", "gerencia", "cronologia", "resolvia", "memoria", "economia", "odisseia"])
                self.assertEqual(self.pg.input_value("#search-casa"), "geladeira")
                a = self.pg.locator('[data-proc="inventario"] a').first
                self.assertEqual(a.get_attribute("href"), "/app/a1b2c3d4_inventario/i/coz-004")
                self.assertIn("garantia até 10/05/2027", a.inner_text())
                self.fits()
                highlight = self.pg.evaluate("() => [...(CSS.highlights.get('search-quick') || [])].map(r => r.startContainer.parentElement.closest('.find-list') ? '' : r.startContainer.textContent).filter(Boolean)")
                self.assertEqual(highlight, [], "só o que se achou ganha a cor da busca")
                self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('.find-n')].map(x => x.textContent).join()"), "5,4,2,5,2,2,2")
                m = self.pg.evaluate("""() => { const c = [...document.querySelectorAll('.find-panel .now-grid > .card')].map(x => x.getBoundingClientRect());
                    return { alto: Math.min(...[...document.querySelectorAll('.find-list .line')].map(x => x.getBoundingClientRect().height)), esq: new Set(c.map(x => Math.round(x.left))).size, cor: getComputedStyle(document.querySelector('.find-list b')).color,
                        cor2: getComputedStyle(document.body).color, sub: getComputedStyle(document.querySelector('.find-list a')).textDecorationLine }; }""")
                self.assertGreaterEqual(m["alto"], 44)
                foot = self.pg.evaluate("() => { const c = document.querySelector('[data-proc]'), r = x => x.getBoundingClientRect(); return [r(c.querySelector('.rot-ic')).top - r(c).top, r(c).bottom - r(c.querySelector('li:last-child .line-t')).bottom]; }")
                if wid < 1000:  # no computador, o mosaico estica o último de cada coluna
                    self.assertAlmostEqual(*foot, delta=2, msg="o respiro de baixo igual ao de cima")
                if wid >= 1000:
                    self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('.side-link.on, .side-link[aria-current]')].map(x => x.textContent.trim())"), ["Procurar"], "só a tela aberta fica acesa")
                self.assertEqual((m["esq"], m["cor"], m["sub"]), (2 if wid >= 1000 else 1, m["cor2"], "none"))
                self.photo(f"187-procurar-{wid}")
                self.pg.click("#search-casa ~ .search-x")
                self.pg.wait_for_function("!document.querySelector('[data-proc]')")
                self.assertEqual(self.pg.input_value("#search-casa"), "")
                self.pg.close()

    def test_a_lista_inteira_e_nada(self):
        many = [{"id": f"i{n}", "nome": f"Caixa {n}", "comodo": "Depósito"} for n in range(60)]
        with mock.patch.dict(RESPONSES, inventario={"buscar_itens": {"itens": many}}, memoria={"buscar": {"folhas": []}}):
            self.go_to()
            self.search("caixa")
            self.assertEqual(self.card_list(), [["inventario", 40]])
            self.assertEqual(self.pg.inner_text(".find-n"), "60")
            self.assertIn("Mais 20 no InventarIA. Escreva mais uma palavra.", self.pg.inner_text("[data-proc]"))
        with mock.patch.dict(RESPONSES, inventario={"buscar_itens": {"itens": []}}, memoria={"buscar": {"folhas": []}}):
            self.search("zebra")
            self.assertIn("Nada com esse nome. Tente outra palavra.", self.pg.inner_text("#find-body"))
            self.photo("187-procurar-nada")
            self.pg.click('#find-body [data-a="busca-limpar"]')
            self.pg.wait_for_function("document.querySelector('#find-body').textContent.includes('Escreva o nome')")

    def test_os_cartoes_fecham(self):
        self.go_to()
        # sem cartão, sem o Fechar tudo: ele nasce à vista e o fold-all.js o esconde
        self.pg.wait_for_function("getComputedStyle(document.querySelector('.search-line .fold-all-button')).display === 'none'")
        self.search("geladeira")
        self.pg.wait_for_function("getComputedStyle(document.querySelector('.search-line .fold-all-button')).display !== 'none'")
        self.assertEqual(self.pg.inner_text(".search-line .fold-all-button").strip(), "Fechar tudo")
        self.pg.click('[data-proc="inventario"] > .rot')
        self.assertFalse(self.pg.is_visible('[data-proc="inventario"] .find-list'))
        self.assertTrue(self.pg.is_visible('[data-proc="gerencia"] .find-list'))
        self.pg.fill("#search-casa", "gela")
        self.pg.wait_for_function("CORRERIA_TESTE.S.proc.texto === 'gela' && !document.querySelector('#find-body').textContent.includes('Procurando')")
        self.assertFalse(self.pg.is_visible('[data-proc="inventario"] .find-list'), "fechado, continua fechado na busca seguinte")
        self.pg.click(".search-line .fold-all-button")
        self.pg.wait_for_function("[...document.querySelectorAll('.find-list')].every(x => !x.getClientRects().length)")
        self.pg.click(".search-line .fold-all-button")
        self.pg.wait_for_function("[...document.querySelectorAll('.find-list')].every(x => x.getClientRects().length)")

    def test_quem_nao_respondeu(self):
        self.go_to()
        self.apps["gerencia"].error = self.apps["odisseia"].error = (500, {"erro": "x"})
        self.search("geladeira")
        self.assertIn("GerencIA e OdisseIA não responderam.", self.pg.inner_text("#find-body"))
        self.photo("187-procurar-mudos")
        self.apps["gerencia"].error = self.apps["odisseia"].error = None
        self.pg.click('[data-a="proc-de-novo"]')
        self.pg.wait_for_function("document.querySelectorAll('[data-proc]').length === 7 && !document.querySelector('[data-a=proc-de-novo]')")

    def test_a_resposta_atrasada_nao_troca_a_nova(self):
        self.go_to()
        stuck_items = []

        def route(r):
            c = json.loads(r.request.post_data)
            if c["texto"] == "gela" and c["app"] == "memoria":
                return stuck_items.append(r)
            r.fallback()
            return None
        self.pg.route("**/api/procurar", route)
        self.pg.fill("#search-casa", "gela")
        self.pg.wait_for_function("document.querySelectorAll('[data-proc]').length === 6")
        self.assertIn("Procurando…", self.pg.inner_text("#find-body"))
        self.search("geladeira")
        stuck_items[0].fulfill(json={"app": "memoria", "itens": [{"nome": "Velha", "diz": "", "href": ""}], "total": 1})
        self.pg.wait_for_timeout(200)
        self.assertNotIn("Velha", self.pg.inner_text("#find-body"))

    def test_primeiro_o_ano_e_depois_os_outros(self):
        self.go_to()
        asked, held = [], []
        row = lambda name: {"nome": name, "diz": "", "href": ""}  # noqa: E731

        def route(r):
            c = json.loads(r.request.post_data)
            if c["app"] == "cronologia":
                asked.append(c.get("longe", False))
                if c.get("longe"):
                    return held.append(r)
                return r.fulfill(json={"app": "cronologia", "itens": [row("Geladeira: limpar")], "total": 1, "longe": True})
            return r.fulfill(json={"app": c["app"], "itens": [], "total": 0})
        self.pg.route("**/api/procurar", route)
        self.pg.fill("#search-casa", "geladeira")
        self.pg.wait_for_selector("[data-proc=cronologia]")
        self.assertIn("Procurando nos outros anos…", self.pg.inner_text("[data-proc=cronologia]"))
        self.pg.wait_for_function("CORRERIA_TESTE.S.proc.de.cronologia.longe")
        for _ in range(40):
            if held:
                break
            self.pg.wait_for_timeout(100)
        held[0].fulfill(json={"app": "cronologia", "itens": [row("Geladeira: limpar"), row("Geladeira: a garantia de 2020")], "total": 2, "faltou": True})
        self.pg.wait_for_function("document.querySelectorAll('[data-proc=cronologia] .find-list li').length === 2")
        self.assertIn("O CronologIA demorou, e não vi todos os anos.", self.pg.inner_text("[data-proc=cronologia]"))
        self.assertEqual(asked, [False, True])

    def test_o_caminho_e_a_chave(self):
        self.go_to()
        self.assertEqual(self.pg.inner_text(".header .go-back").strip(), "Conversa")
        self.pg.go_back()
        self.pg.wait_for_selector("#ch-txt")
        n = self.pg.evaluate("() => { const b = [...document.querySelectorAll('.header-bts > .bt-icon')].map(x => x.getBoundingClientRect()); return [b.length, Math.max(...b.map(x => x.right)) <= innerWidth, new Set(b.map(x => Math.round(x.top))).size]; }")
        self.assertEqual(n[1:], [True, 1], n)
        self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'opcoes'; C.render(); }")
        self.pg.click('#procurar-casa [data-a="procurar-ligar"]')
        self.notice("Procurar na casa toda desligado")
        self.pg.evaluate("() => { CORRERIA_TESTE.S.tela = ''; CORRERIA_TESTE.render(); }")
        self.assertEqual(self.pg.locator('[data-a="tela-procurar"]').count(), 0, "desligado, some de tudo")


for _n in [n for n in dir(Screen166) if n.startswith("test_")]:  # só o preparo dela; os testes rodam lá
    setattr(OnScreen, _n, None)
del Screen166, Base, HomeUpToDate

if __name__ == "__main__":
    unittest.main()
