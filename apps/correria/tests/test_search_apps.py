"""Procurar na casa toda, sem IA: o que cada app responde vira linhas iguais, com o caminho para abrir no lugar certo. As respostas são as dos apps
de verdade, com a casa inventada; a data de hoje, nos testes das linhas, é 27/12/2026."""
import json
import os
import unittest
from datetime import date
import unittest.mock as mock

from tests.test_board import Base, S, pedir_url
from tests.base import AppFalso
from tests.test_screen_last_backup import TELAS, CasaEmDia
from tests.test_screen_read_only_connections import Tela166
from tests.test_who_can_open import fecha_app, na_casa
from integrations import apps as A
from services import search_apps as P

HOJE = date(2026, 12, 27)
NOMES = {k: n for k, n, _ in A.FAMILIA}


def ev(id_, titulo, data, inicio="", de="casa", **k):
    return {"id": id_, "titulo": titulo, "data": data, "de": de, **({"inicio": inicio} if inicio else {}), "calendario": "Casa", **k}


AGENDA = {
    "vindo": [ev("calendar.casa|f1|20261227", "Limpar a geladeira", "2026-12-27", modelo="Rotina da casa", quem="Davi"),
              ev("calendar.casa|f1|20270127", "Limpar a geladeira", "2027-01-27", modelo="Rotina da casa", quem="Davi"),
              ev("calendar.ana|f2|x", "Entrega da geladeira", "2027-01-10", "10:00", de="Ana")],
    "ido": [ev("calendar.casa|f1|20261127", "Limpar a geladeira", "2026-11-27", modelo="Rotina da casa"), ev("calendar.casa|f3|y", "Técnico da geladeira", "2026-03-02", "09:00"),
            ev("calendar.casa|f4|z", "Medir a geladeira", "2026-05-02")]}
RESPOSTAS = {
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


def responde(app):
    def usar(nome, args):
        if app == "cronologia":
            return {"eventos": AGENDA["vindo" if args["de"] == HOJE.isoformat() else "ido"]}
        return RESPOSTAS[app][nome]
    return usar


def linhas(app, texto="geladeira", usar=None):
    return P.procura(app, texto, usar or responde(app), HOJE)


class AsLinhas(unittest.TestCase):
    def certo(self, app, texto, esperado):
        r = linhas(app, texto)
        self.assertEqual([(x["nome"], x["diz"], x["caminho"]) for x in r["itens"]], esperado)
        self.assertEqual(r["total"], len(esperado))

    def test_o_cronologia_diz_a_proxima_vez(self):
        self.certo("cronologia", "geladeira", [
            ("Limpar a geladeira", "hoje · Rotina da casa · Davi", "/evento/calendar.casa%7Cf1%7C20261227"),
            ("Entrega da geladeira", "10/01/2027, 10:00 · Ana", "/evento/calendar.ana%7Cf2%7Cx"),
            ("Medir a geladeira", "02/05/2026", "/evento/calendar.casa%7Cf4%7Cz"),
            ("Técnico da geladeira", "02/03/2026, 09:00", "/evento/calendar.casa%7Cf3%7Cy")])

    def test_o_resolvia_diz_o_prazo(self):
        self.certo("resolvia", "geladeira", [
            ("Trocar a borracha da geladeira", "Casa · atrasada desde ontem", "/tarefa/todo.casa%3Au9"),
            ("Descongelar a geladeira", "Casa · vence amanhã", "/tarefa/todo.casa%3Au1"),
            ("Nivelar a geladeira", "Casa · vence em 01/02/2027", "/tarefa/todo.casa%3Au2"),
            ("Pintar a geladeira", "Casa", "/tarefa/todo.casa%3Au4"),
            ("Vender a geladeira velha", "Casa · feita", "/tarefa/todo.casa%3Au3")])

    def test_o_memoria(self):
        r = linhas("memoria")
        self.assertEqual([x["nome"] for x in r["itens"]], ["Geladeira Lume", "Sem título"])
        self.assertTrue(r["itens"][0]["diz"].startswith("Manual da casa · Série ABC123 e mais") and r["itens"][0]["diz"].endswith("…"))
        self.assertEqual((len(r["itens"][0]["diz"]) <= 90 + len("Manual da casa · "), r["itens"][1]["diz"], r["itens"][1]["caminho"]), (True, "Receitas", "/folha/ab13"))

    def test_o_inventaria_diz_onde_e_ate_quando(self):
        self.certo("inventario", "geladeira", [
            ("Geladeira Lume", "Cozinha · Pia · R$ 2.600,00 · garantia até 10/05/2027", "/i/coz-004"),
            ("Geladeira de praia", "Depósito · garantia acabou em 10/05/2026", "/i/coz-005"),
            ("Geladeira pequena", "Depósito · garantia acabou ontem", "/i/coz-006"),
            ("Filtro da geladeira", "Consumíveis · dura até 01/03/2027", "/i/con-001"),
            ("Limpador de geladeira", "Consumíveis · validade 01/04/2027", "/i/con-002")])

    def test_o_gerencia_mostra_o_mais_perto_de_hoje_do_que_se_repete(self):
        self.certo("gerencia", "geladeira", [
            ("Geladeira nova", "R$ 333,33 · 15/12/2026 · parcela 2/3 · Casa · a pagar", "/lancamento/l3"),
            ("Conserto da geladeira", "R$ 1.250,50 · 02/08/2026 · Casa · pago", "/lancamento/l2"),
            ("Conserto da geladeira", "R$ 80,00 · 02/02/2026 · Casa · pago", "/lancamento/l1"),
            ("Seguro da geladeira", "R$ 12,00 · 10/01/2027 · Casa · a pagar", "/lancamento/v%3Ar1%3A2027-01")])

    def test_o_odisseia_e_o_economia_que_respondem_em_texto(self):
        self.certo("odisseia", "geladeira", [("A geladeira mágica (2010)", "filme · visto em 03/12/2026 · Ana, Beto", "/titulo/t12"), ("Geladeira", "", "/titulo/t13")])
        self.certo("economia", "geladeira", [("Filtro de geladeira 1 un", "Na lista de compras · 3 unidades · R$ 1.039,90 no Loja Sol", "/item/Filtro%20de%20geladeira%201%20un"),
                                             ("Geladeira: em miniatura", "Na lista de compras", "/item/Geladeira%3A%20em%20miniatura")])

    def test_todas_as_palavras_em_qualquer_ordem(self):
        pedidos = []

        def usar(app):
            r = responde(app)
            return lambda nome, args: (pedidos.append((app, args.get("busca") or args.get("texto"))), r(nome, args))[1]
        self.assertEqual([x["nome"] for x in linhas("resolvia", "geladeira  BORRACHA", usar("resolvia"))["itens"]], ["Trocar a borracha da geladeira"])
        self.assertEqual([x["nome"] for x in linhas("economia", "gela filtro", usar("economia"))["itens"]], ["Filtro de geladeira 1 un"])
        linhas("inventario", "lume geladeira", usar("inventario"))
        self.assertEqual(pedidos, [("resolvia", "geladeira"), ("economia", None), ("inventario", "lume geladeira")], "quem procura a frase inteira recebe a palavra maior")
        self.assertEqual(linhas("cronologia", "geladeira calendar")["total"], 0, "o id não conta")

    def test_quem_comeca_assim_vem_primeiro(self):
        ts = [{"id": str(i), "lista": "Ar livre", "texto": t, "situacao": "pendente"} for i, t in enumerate(("Pagar a luz", "Limpar o filtro do ar", "Trocar o gás", "Árvore do jardim"))]
        r = linhas("resolvia", "ar", lambda nome, args: {"tarefas": ts})
        self.assertEqual([x["nome"] for x in r["itens"]], ["Limpar o filtro do ar", "Árvore do jardim", "Pagar a luz", "Trocar o gás"])

    def test_o_que_nao_da_para_procurar(self):
        nunca = mock.Mock(side_effect=AssertionError)
        for texto in ("", "a", "  ã ", None, 12, "´"):
            self.assertEqual(linhas("inventario", texto, nunca), {"itens": [], "total": 0}, texto)
        for torto in ("", None, [], {"itens": "x"}, {"itens": [1, {"id": "x"}]}):
            self.assertEqual(linhas("inventario", "geladeira", lambda n, a, t=torto: t)["itens"], [])
        muitos = [{"id": f"i{n}", "nome": f"Caixa {n}", "comodo": "Depósito", "garantia_ate": "x"} for n in range(60)]
        r = linhas("inventario", "caixa", lambda n, a: {"itens": muitos})
        self.assertEqual((len(r["itens"]), r["total"], r["itens"][0]["diz"]), (P.MAX_LINHAS, 60, "Depósito"))

    def test_todo_app_da_familia_responde(self):
        self.assertEqual(sorted(P.APPS), sorted(NOMES))
        self.assertEqual(sorted(P.ORDEM), sorted(P.APPS))


class AppDaBusca(AppFalso):
    """Um app com as respostas de cima. .chegou guarda quem perguntou e o quê."""

    def __init__(self, app):
        super().__init__(NOMES[app])
        self.app, self.chegou, self.erro = app, [], None

        def rota(h, c):
            if h.command == "GET":
                return 200, {"ferramentas": []}
            self.chegou.append((c["nome"], c["argumentos"], c["pessoa"]))
            if self.erro:
                return self.erro
            r = {"eventos": AGENDA["vindo"]} if app == "cronologia" else RESPOSTAS[app][c["nome"]]
            return 200, {"texto": r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)}
        self.rotas["/api/integracao/ferramentas"] = rota

    def publicar(self, share, app=None, painel=True):
        super().publicar(share, self.app)
        arq = os.path.join(share, self.app, "correria.json")
        with open(arq, encoding="utf-8") as f:
            d = json.load(f)
        with open(arq, "w", encoding="utf-8") as f:
            json.dump({**d, **({"painel": f"/app/a1b2c3d4_{self.app}"} if painel else {})}, f)


def liga(teste, *quais):
    out = {}
    for app in quais:
        out[app] = AppDaBusca(app)
        teste.addCleanup(out[app].fechar)
        out[app].publicar(S.SHARE_DIR)
    S.APPS._quando = 0
    return out


class NoServidor(Base):
    def procura(self, app, texto="geladeira", login=""):
        st, r = pedir_url(self.url + "/api/procurar", "POST", {"app": app, "texto": texto}, cab={**self.CAB, **({"X-Remote-User-Id": login} if login else {})})
        return st, json.loads(r)

    def test_desligado_de_inicio(self):
        liga(self, "gerencia")
        self.assertEqual(S.estado()["procurar"], {"on": False, "apps": [{"app": "gerencia", "nome": "GerencIA"}]})
        st, r = self.procura("gerencia")
        self.assertEqual((st, r["erro"]), (400, "O Procurar na casa toda está desligado. Ligue em Mais › Configurações › Opções."))

    def test_um_app_por_vez(self):
        ap = liga(self, "gerencia", "inventario", "memoria")
        S.salvar_config({"procurar_on": True})
        self.assertEqual([a["app"] for a in S.estado()["procurar"]["apps"]], ["inventario", "gerencia", "memoria"])
        st, r = self.procura("inventario")
        self.assertEqual((st, r["app"], r["total"], r["itens"][0]), (200, "inventario", 5, {"nome": "Geladeira Lume", "diz": "Cozinha · Pia · R$ 2.600,00 · garantia até 10/05/2027",
                                                                                         "href": "/app/a1b2c3d4_inventario/i/coz-004"}))
        self.assertEqual(ap["inventario"].chegou[0][:2], ("buscar_itens", {"texto": "geladeira", "limite": 100}))
        self.assertEqual(ap["gerencia"].chegou, [], "só o app pedido")
        ap["inventario"].publicar(S.SHARE_DIR, painel=False)
        self.assertEqual(self.procura("inventario")[1]["itens"][0]["href"], "", "fora do Home Assistant, sem caminho")
        self.assertEqual(self.procura("odisseia"), (400, {"erro": "Esse módulo não está ligado ao CorrerIA."}))
        self.assertEqual(self.procura("inventario", "a")[1]["total"], 0)

    def test_o_app_fora_do_ar_e_a_parte_desligada(self):
        ap = liga(self, "memoria")
        S.salvar_config({"procurar_on": True})
        ap["memoria"].erro = (400, {"erro": "Isso está desligado."})
        self.assertEqual(self.procura("memoria")[1], {"app": "memoria", "total": 0, "itens": []})
        ap["memoria"].erro = (500, {"erro": "Erro interno."})
        self.assertEqual(self.procura("memoria")[1], {"app": "memoria", "total": 0, "itens": [], "erro": True})

    def test_so_os_apps_que_a_pessoa_abre(self):
        ap = liga(self, "gerencia", "memoria")
        S.salvar_config({"procurar_on": True})
        na_casa(self)
        fecha_app("gerencia")
        self.assertEqual(self.procura("gerencia", login="u-beto"), (400, {"erro": "Esse módulo não está ligado ao CorrerIA."}))
        self.assertEqual((self.procura("memoria", login="u-beto")[0], self.procura("gerencia", login="u-ana")[0]), (200, 200))
        self.assertEqual([len(ap[a].chegou) for a in ("gerencia", "memoria")], [1, 1])

    def test_pelas_ias(self):
        S.mudar_opcoes({"procurar_na_casa_toda": True})
        self.assertTrue(S.ler_config()["procurar_on"] and json.loads(S.texto_opcoes())["procurar_na_casa_toda"])


class NaTela(Tela166):
    altura, cabe, foto = CasaEmDia.altura, CasaEmDia.cabe, CasaEmDia.foto

    def setUp(self):
        super().setUp()
        self.apps = liga(self, "inventario", "gerencia", "cronologia", "resolvia", "memoria", "economia", "odisseia")
        S.salvar_config({"procurar_on": True, "rondas_on": True})
        self.addCleanup(S.salvar_config, {"procurar_on": False, "rondas_on": False})

    def ir(self, larg=390, alt=844, tema="dark", **k):
        self.abrir(largura=larg, altura=alt, **({} if larg >= 1000 else {"has_touch": True, "is_mobile": True}), **k)
        self.pg.emulate_media(color_scheme=tema)
        self.pg.click('#lado [data-v="procurar"]' if larg >= 1000 else '.cab-bts [data-a="tela-procurar"]')
        self.pg.wait_for_selector("#busca-casa")

    def cartoes(self):
        return self.pg.evaluate("[...document.querySelectorAll('[data-proc]')].map(x => [x.dataset.proc, x.querySelectorAll('li').length])")

    def procura(self, texto):
        self.pg.fill("#busca-casa", texto)
        self.pg.wait_for_function("t => (CORRERIA_TESTE.S.proc || {}).texto === t", arg=texto)
        self.pg.wait_for_function("!document.querySelector('#proc-corpo').textContent.includes('Procurando')")

    def test_tudo_junto(self):
        for larg, alt, tema in TELAS:
            with self.subTest(largura=larg):
                self.ir(larg, alt, tema)
                self.assertEqual(self.pg.evaluate("document.activeElement.id === 'busca-casa'"), larg >= 1000, "no celular, o teclado só abre no toque")
                self.assertIn("Todos os módulos ligados respondem.", self.pg.inner_text("#proc-corpo"))
                self.foto(f"187-procurar-vazio-{larg}")
                self.pg.fill("#busca-casa", "geladeira")
                self.pg.wait_for_function("document.querySelectorAll('[data-proc]').length === 7")
                self.assertEqual([a for a, _ in self.cartoes()], ["inventario", "gerencia", "cronologia", "resolvia", "memoria", "economia", "odisseia"])
                self.assertEqual(self.pg.input_value("#busca-casa"), "geladeira")
                a = self.pg.locator('[data-proc="inventario"] a').first
                self.assertEqual(a.get_attribute("href"), "/app/a1b2c3d4_inventario/i/coz-004")
                self.assertIn("garantia até 10/05/2027", a.inner_text())
                self.cabe()
                realce = self.pg.evaluate("() => [...(CSS.highlights.get('busca-rapida') || [])].map(r => r.startContainer.parentElement.closest('.proc-lista') ? '' : r.startContainer.textContent).filter(Boolean)")
                self.assertEqual(realce, [], "só o que se achou ganha a cor da busca")
                self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('.proc-n')].map(x => x.textContent).join()"), "5,4,2,5,2,2,2")
                m = self.pg.evaluate("""() => { const c = [...document.querySelectorAll('.proc .ag-grade > .card')].map(x => x.getBoundingClientRect());
                    return { alto: Math.min(...[...document.querySelectorAll('.proc-lista .linha')].map(x => x.getBoundingClientRect().height)), esq: new Set(c.map(x => Math.round(x.left))).size, cor: getComputedStyle(document.querySelector('.proc-lista b')).color,
                        cor2: getComputedStyle(document.body).color, sub: getComputedStyle(document.querySelector('.proc-lista a')).textDecorationLine }; }""")
                self.assertGreaterEqual(m["alto"], 44)
                pe = self.pg.evaluate("() => { const c = document.querySelector('[data-proc]'), r = x => x.getBoundingClientRect(); return [r(c.querySelector('.rot-ic')).top - r(c).top, r(c).bottom - r(c.querySelector('li:last-child .linha-t')).bottom]; }")
                if larg < 1000:  # no computador, o mosaico estica o último de cada coluna
                    self.assertAlmostEqual(*pe, delta=2, msg="o respiro de baixo igual ao de cima")
                if larg >= 1000:
                    self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('.side-link.on, .side-link[aria-current]')].map(x => x.textContent.trim())"), ["Procurar"], "só a tela aberta fica acesa")
                self.assertEqual((m["esq"], m["cor"], m["sub"]), (2 if larg >= 1000 else 1, m["cor2"], "none"))
                self.foto(f"187-procurar-{larg}")
                self.pg.click("#busca-casa ~ .busca-x")
                self.pg.wait_for_function("!document.querySelector('[data-proc]')")
                self.assertEqual(self.pg.input_value("#busca-casa"), "")
                self.pg.close()

    def test_a_lista_inteira_e_nada(self):
        muitos = [{"id": f"i{n}", "nome": f"Caixa {n}", "comodo": "Depósito"} for n in range(60)]
        with mock.patch.dict(RESPOSTAS, inventario={"buscar_itens": {"itens": muitos}}, memoria={"buscar": {"folhas": []}}):
            self.ir()
            self.procura("caixa")
            self.assertEqual(self.cartoes(), [["inventario", 40]])
            self.assertEqual(self.pg.inner_text(".proc-n"), "60")
            self.assertIn("Mais 20 no InventarIA. Escreva mais uma palavra.", self.pg.inner_text("[data-proc]"))
        with mock.patch.dict(RESPOSTAS, inventario={"buscar_itens": {"itens": []}}, memoria={"buscar": {"folhas": []}}):
            self.procura("zebra")
            self.assertIn("Nada com esse nome. Tente outra palavra.", self.pg.inner_text("#proc-corpo"))
            self.foto("187-procurar-nada")
            self.pg.click('#proc-corpo [data-a="busca-limpar"]')
            self.pg.wait_for_function("document.querySelector('#proc-corpo').textContent.includes('Escreva o nome')")

    def test_os_cartoes_fecham(self):
        self.ir()
        # sem cartão, sem o Fechar tudo: ele nasce à vista e o fold-all.js o esconde
        self.pg.wait_for_function("getComputedStyle(document.querySelector('.busca-linha .dobrar-tudo')).display === 'none'")
        self.procura("geladeira")
        self.pg.wait_for_function("getComputedStyle(document.querySelector('.busca-linha .dobrar-tudo')).display !== 'none'")
        self.assertEqual(self.pg.inner_text(".busca-linha .dobrar-tudo").strip(), "Fechar tudo")
        self.pg.click('[data-proc="inventario"] > .rot')
        self.assertFalse(self.pg.is_visible('[data-proc="inventario"] .proc-lista'))
        self.assertTrue(self.pg.is_visible('[data-proc="gerencia"] .proc-lista'))
        self.pg.fill("#busca-casa", "gela")
        self.pg.wait_for_function("CORRERIA_TESTE.S.proc.texto === 'gela' && !document.querySelector('#proc-corpo').textContent.includes('Procurando')")
        self.assertFalse(self.pg.is_visible('[data-proc="inventario"] .proc-lista'), "fechado, continua fechado na busca seguinte")
        self.pg.click(".busca-linha .dobrar-tudo")
        self.pg.wait_for_function("[...document.querySelectorAll('.proc-lista')].every(x => !x.getClientRects().length)")
        self.pg.click(".busca-linha .dobrar-tudo")
        self.pg.wait_for_function("[...document.querySelectorAll('.proc-lista')].every(x => x.getClientRects().length)")

    def test_quem_nao_respondeu(self):
        self.ir()
        self.apps["gerencia"].erro = self.apps["odisseia"].erro = (500, {"erro": "x"})
        self.procura("geladeira")
        self.assertIn("GerencIA e OdisseIA não responderam.", self.pg.inner_text("#proc-corpo"))
        self.foto("187-procurar-mudos")
        self.apps["gerencia"].erro = self.apps["odisseia"].erro = None
        self.pg.click('[data-a="proc-de-novo"]')
        self.pg.wait_for_function("document.querySelectorAll('[data-proc]').length === 7 && !document.querySelector('[data-a=proc-de-novo]')")

    def test_a_resposta_atrasada_nao_troca_a_nova(self):
        self.ir()
        presas = []

        def rota(r):
            c = json.loads(r.request.post_data)
            if c["texto"] == "gela" and c["app"] == "memoria":
                return presas.append(r)
            r.fallback()
            return None
        self.pg.route("**/api/procurar", rota)
        self.pg.fill("#busca-casa", "gela")
        self.pg.wait_for_function("document.querySelectorAll('[data-proc]').length === 6")
        self.assertIn("Procurando…", self.pg.inner_text("#proc-corpo"))
        self.procura("geladeira")
        presas[0].fulfill(json={"app": "memoria", "itens": [{"nome": "Velha", "diz": "", "href": ""}], "total": 1})
        self.pg.wait_for_timeout(200)
        self.assertNotIn("Velha", self.pg.inner_text("#proc-corpo"))

    def test_o_caminho_e_a_chave(self):
        self.ir()
        self.assertEqual(self.pg.inner_text(".cab .voltar").strip(), "Conversa")
        self.pg.go_back()
        self.pg.wait_for_selector("#ch-txt")
        n = self.pg.evaluate("() => { const b = [...document.querySelectorAll('.cab-bts > .bt-icone')].map(x => x.getBoundingClientRect()); return [b.length, Math.max(...b.map(x => x.right)) <= innerWidth, new Set(b.map(x => Math.round(x.top))).size]; }")
        self.assertEqual(n[1:], [True, 1], n)
        self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'opcoes'; C.render(); }")
        self.pg.click('#procurar-casa [data-a="procurar-ligar"]')
        self.aviso("Procurar na casa toda desligado")
        self.pg.evaluate("() => { CORRERIA_TESTE.S.tela = ''; CORRERIA_TESTE.render(); }")
        self.assertEqual(self.pg.locator('[data-a="tela-procurar"]').count(), 0, "desligado, some de tudo")


for _n in [n for n in dir(Tela166) if n.startswith("test_")]:  # só o preparo dela; os testes rodam lá
    setattr(NaTela, _n, None)
del Tela166, Base, CasaEmDia

if __name__ == "__main__":
    unittest.main()
