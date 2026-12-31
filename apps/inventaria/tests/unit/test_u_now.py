"""O que pede ação no Agora, no servidor: os consumíveis que acabam logo, quem deles já está na lista de compras do EconomIA (a pergunta fica
lembrada), as notas fiscais por lançar, as novidades que ninguém leu e tudo isso na ferramenta agora do CorrerIA. A ordem dos cartões está no
test_u_card_order; a tela, no e2e_now. Dados inventados."""
import json
import os
import threading
import time
import unittest
from datetime import date
import unittest.mock as mock

from _boot import UnitBase, server as S

from ai import tools_inventaria as F
from assistant import definitions_inventaria as definitions  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

TODAY = "2026-11-05"
TV, NOTEBOOK, AIR, CASH, SOFA = "sal-007", "esc-001", "qua-005", "sal-010", "sal-001"


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings["consumiveis"] = True
        p = mock.patch.dict(os.environ, {"INV_HOJE": TODAY})
        p.start()
        self.addCleanup(p.stop)
        S._item_list.clear()
        S._is_list_silent[0] = None

    def consumable(self, item_name, until=None, **more):
        """Um consumível que dura até `ate` (AAAA-MM-DD); sem ele, sem duração."""
        area = self.store.create_room({"kind": "consumiveis"})
        it = self.store.create_items([{"room": area["id"], "name": item_name, **({"dur": 10} if until else {}), **more}], "Ana")[0]
        if until:
            self.store.item(it["id"])["durAt"] = (date.fromisoformat(until) - S.timedelta(days=10)).isoformat() + "T08:00:00"
        return self.store.item(it["id"])

    def now(self):
        return json.loads(F.call_fn("agora", {}, {"id": "person.ana", "nome": "Ana"}, "CorrerIA"))


class RunningLow(Base):
    def test_os_que_acabaram_e_os_que_acabam_do_mais_antigo_ao_ultimo(self):
        for name, until in (("Sabão", "2026-11-10"), ("Detergente", "2026-11-05"), ("Creme", "2026-10-01"), ("Álcool", "2026-11-05"),
                          ("Papel", "2026-11-11"), ("Esponja", None)):
            self.consumable(name, until)
        stale = self.consumable("Creme arquivado", "2026-10-02")
        stale["archived"] = True
        self.assertEqual([(x["name"], x["ate"]) for x in S.running_out_consumables(5)],
                         [("Creme", "2026-10-01"), ("Álcool", "2026-11-05"), ("Detergente", "2026-11-05"), ("Sabão", "2026-11-10")],
                         "hoje e daqui a 5 dias entram; daqui a 6, sem duração e arquivado, não")
        self.assertEqual(len(S.running_out_consumables(6)), 5)
        self.store.settings["consumiveis"] = False
        self.assertEqual(S.running_out_consumables(5), [], "com os consumíveis desligados, nada")

    def test_sem_a_area(self):
        self.assertEqual(S.running_out_consumables(5), [])


class InList(Base):
    """Quem já está na lista de compras do EconomIA: o servidor pergunta um nome por vez e lembra por LIST_VALID_FOR segundos."""

    def setUp(self):
        super().setUp()
        self.na, self.requests, self.failure = {"Sabão"}, [], {}
        self.old, self.outside, self.all_items = True, None, []
        self.items = [{"id": f"con-{i}", "name": n, "ate": TODAY} for i, n in enumerate(("Creme", "Sabão", "Papel"), 1)]
        self.now_s = 1000.0
        for target, new_item in (("economia_on", lambda: True), ("economia_request", self.economia)):
            p = mock.patch.object(S, target, new_item)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(S.time, "monotonic", lambda: self.now_s)
        p.start()
        self.addCleanup(p.stop)

    def economia(self, method, query="", body=None, due_date=8):
        if (body or {}).get("acao") == "na_lista":  # Por todos de uma vez; o de antes da 1.153.6 pede o nome
            self.assertEqual((method, due_date), ("POST", S.LIST_DUE))
            self.all_items.append(body["nomes"])
            if self.outside or self.old:
                raise self.outside or S.ApiError(400, 'Falta "nome": o nome do produto.')
            return {"na_lista": [n for n in (" ".join(x.split()) for x in body["nomes"]) if n in self.na]}
        name = S.urllib.parse.parse_qs(query.lstrip("?"))["nome"][0]
        self.requests.append(name)
        self.assertEqual((method, due_date), ("GET", S.LIST_DUE), "só pergunta, com o prazo curto")
        if name in self.failure:
            raise self.failure[name]
        return {"na_lista": name in self.na}

    def test_o_nome_comprido_tambem_aparece_na_lista(self):
        """O EconomIA devolve o nome inteiro (até 200 letras), e o de antes só as 120 primeiras: nos dois o carrinho fica pintado."""
        long_one = "Sabão líquido de exemplo para roupas brancas e coloridas, " + "com perfume suave e refil econômico, " * 3
        for cut in (200, 120):
            S._item_list.clear()
            self.items[0]["name"] = long_one.strip()
            with mock.patch.object(S, "economia_request", lambda method, query="", body=None, due_date=8, cut=cut: {"na_lista": [body["nomes"][0][:cut]]}):
                self.assertEqual(S.list_check(self.items), {self.items[0]["id"]}, cut)

    def test_pergunta_uma_vez_e_lembra(self):
        self.assertEqual(S.known_list(self.items), set(), "antes da primeira resposta, ninguém")
        self.assertEqual(S.list_check(self.items), {"con-2"})
        self.assertEqual(sorted(self.requests), ["Creme", "Papel", "Sabão"])
        self.assertEqual((S.list_check(self.items), S.known_list(self.items)), ({"con-2"}, {"con-2"}))
        self.assertEqual(len(self.requests), 3, "dentro do prazo, sem perguntar de novo")
        self.items[0]["name"] = "Sabão"
        self.assertEqual(S.list_check(self.items), {"con-1", "con-2"}, "com outro nome, a resposta de antes não vale")
        self.assertEqual(self.requests[3:], ["Sabão"])
        self.now_s += S.LIST_VALID_FOR + 1
        self.na = set()
        self.assertEqual(S.known_list(self.items), {"con-1", "con-2"}, "a tela começa com o que já se sabia")
        self.assertEqual(S.list_check(self.items), set(), "passado o prazo, pergunta de novo")

    def test_o_economia_fora_do_ar_ninguem_some(self):
        S.list_check(self.items)
        self.now_s += S.LIST_VALID_FOR + 1
        self.failure = {n: S.ApiError(502, "O EconomIA não respondeu.") for n in ("Creme", "Sabão", "Papel")}
        self.requests.clear()
        with self.assertLogs(S.log, "INFO") as lg:
            self.assertEqual(S.list_check(self.items), set())
            self.assertEqual(S.list_check(self.items), set())
            self.assertEqual(self.requests, ["Creme"], "parou no primeiro e, na pausa, não pergunta")
            self.now_s += S.LIST_PAUSE + 1
            self.assertEqual(S.list_check(self.items), set())
            self.assertEqual(len(self.requests), 2, "depois da pausa, tenta de novo")
        self.assertEqual(len(lg.output), 1, "uma linha só no Registro enquanto está fora")
        self.failure = {}
        self.now_s += S.LIST_PAUSE + 1
        self.assertEqual(S.list_check(self.items), {"con-2"}, "voltou")

    def test_um_sem_resposta_e_um_nome_que_ele_nao_aceita(self):
        self.na = {"Creme", "Sabão", "Papel"}
        self.failure = {"Sabão": S.ApiError(502, "x"), "Creme": S.ApiError(400, "Diga o nome do item.")}
        self.assertEqual(S.list_check(self.items), {"con-3"}, "sem resposta fica na tela; recusado, está fora da lista")
        self.requests.clear()
        S.list_check(self.items)
        self.assertEqual(self.requests, ["Sabão"], "só o que não teve resposta é perguntado de novo")

    def test_o_toque_no_carrinho_vale_mais_que_a_pergunta_de_antes(self):
        before = self.now_s
        self.now_s += 2
        S.list_remember(self.items[0], True)
        S.list_remember(self.items[0], False, since=before)
        self.assertEqual(S.known_list(self.items), {"con-1"})
        self.now_s += 1
        S.list_remember(self.items[0], False, since=self.now_s)
        self.assertEqual(S.known_list(self.items), set())

    def test_todos_de_uma_vez(self):
        """O carrinho de cada consumível, e não só o dos que estão acabando."""
        self.old = False
        more = [*self.items, {"id": "con-9", "name": "Pó  de  café"}]
        self.na.add("Pó de café")
        with mock.patch.object(S, "consumables_in_use", lambda: more):
            self.assertEqual(S.everyones_list(), {"na_lista": [], "na_lista_todos": False}, "antes da resposta, não sabe")
            self.assertEqual(S.list_check(self.items[:1], more), set())
            self.assertEqual(S.everyones_list(), {"na_lista": ["con-2", "con-9"], "na_lista_todos": True})
            self.assertEqual((len(self.all_items), self.requests), (1, []), "um pedido só")
            S.list_check(self.items[:1], more)
            self.assertEqual(len(self.all_items), 1, "dentro do prazo, sem perguntar de novo")
            more.append({"id": "con-10", "name": "Novo"})
            self.assertFalse(S.everyones_list()["na_lista_todos"])
            S.list_check([], more)
            self.assertEqual((self.all_items[1:], S.everyones_list()["na_lista_todos"]), ([["Novo"]], True), "só pelo que falta")
            self.now_s += S.LIST_VALID_FOR + 1
            self.outside = S.ApiError(502, "O EconomIA não respondeu.")
            self.assertEqual((S.list_check([], more), S.everyones_list()), (set(), {"na_lista": [], "na_lista_todos": False}))
        with mock.patch.object(S, "consumables_in_use", lambda: []):
            self.assertFalse(S.everyones_list()["na_lista_todos"])

    def test_um_economia_de_antes_diz_so_dos_que_acabam(self):
        more = [*self.items, {"id": "con-9", "name": "Pó de café"}]
        self.assertEqual(S.list_check(self.items[:2], more), {"con-2"})
        self.assertEqual((sorted(self.requests), len(self.all_items)), (["Creme", "Sabão"], 1))
        self.assertEqual(S.list_check([], more), set())
        self.assertEqual(len(self.requests), 2, "ninguém acabando: não pergunta um por um")
        with mock.patch.object(S, "consumables_in_use", lambda: more):
            self.assertEqual(S.everyones_list(), {"na_lista": ["con-2"], "na_lista_todos": False})
        with mock.patch.object(S, "economia_request", lambda *a, **k: {"na_lista": True}):
            self.assertFalse(S._list_ask_all(more), "uma resposta que não é uma lista")

    def test_quais_estao_em_uso(self):
        self.store.settings["consumiveis"] = False
        self.assertEqual(S.consumables_in_use(), [])
        self.store.settings["consumiveis"] = True
        area = self.store.consumables_room() or self.store.create_room({"kind": "consumiveis"})
        _one, two = self.store.create_items([{"room": area["id"], "name": n} for n in ("Mel", "Sal")], "Ana")
        self.store.archive_item(two["id"], True, "Ana")
        names = [i["name"] for i in S.consumables_in_use()]
        self.assertEqual(("Mel" in names, "Sal" in names), (True, False))

    def test_sem_compartilhar_nao_pergunta(self):
        S.list_check(self.items)
        with mock.patch.object(S, "economia_on", lambda: False):
            self.requests.clear()
            self.assertEqual((S.list_check(self.items), S.known_list(self.items), self.requests), (set(), set(), []))
        self.assertEqual(S.list_check([]), set())

    def test_por_tras_nao_segura_quem_pede(self):
        release = threading.Event()
        self.addCleanup(release.set)

        def slow(*a, **k):
            release.wait(10)
            return {"na_lista": True}
        t0 = time.perf_counter()
        with mock.patch.object(S, "economia_request", slow):
            S.list_behind(self.items, waits=0.05)
            self.assertLess(time.perf_counter() - t0, 5, "espera só o combinado")
            self.assertEqual(S.known_list(self.items), set())
            release.set()
            with S._LIST_REQUESTING:
                pass
        S.list_behind([], waits=1)


def new_one(title, kind="atualizacao", data="2026-10-20", read=False):
    summary = "O fabricante chamou de volta o lote: a peça pode esquentar." if kind == "recall" else "x"
    return {"tipo": kind, "titulo": title, "resumo": summary, "data": data, "fonte": f"https://fab.exemplo/{len(title)}", "boato": False, **({} if read else {"nova": True})}


class WithNew(Base):
    def writes(self, items=None, apps=None, at="2026-11-01T10:00:00-03:00"):
        def conf(v):
            moment, ns = v if isinstance(v, tuple) else (at, v)
            return {"at": moment, "news": {"produto": "x", "novidades": ns}}
        S.write_json_atomic(S.NEWS_FILE, {"itens": {k: conf(v) for k, v in (items or {}).items()}, "apps": {k: conf(v) for k, v in (apps or {}).items()}})


class UnreadNews(WithNew):
    """As novidades que ninguém abriu (a marca Nova): uma linha por equipamento ou app, os recalls primeiro."""

    def test_uma_linha_por_equipamento_recall_primeiro_e_depois_a_mais_nova(self):
        self.writes({TV: [new_one("Firmware 2"), new_one("Modelo novo", data="2026-10-28"), new_one("Já vi esta", data="2026-11-01", read=True)],
                    NOTEBOOK: [new_one("Bateria nova", data="2026-11-02"), new_one("Troca da fonte", "recall", "2026-03-01")],
                    AIR: [new_one("Conexão melhor", data="2026-11-03")], CASH: [new_one("Vista", read=True)]})
        name = {i: self.store.item(i)["name"] for i in (TV, NOTEBOOK, AIR)}
        room = {i: self.store.room(self.store.item(i)["room"])["name"] for i in (TV, NOTEBOOK, AIR)}
        self.assertEqual(S.unread_news(), [
            {"tipo": "item", "id": NOTEBOOK, "itens": [NOTEBOOK], "nome": name[NOTEBOOK], "onde": room[NOTEBOOK], "titulo": "Recall: Troca da fonte", "recall": True},
            {"tipo": "item", "id": AIR, "itens": [AIR], "nome": name[AIR], "onde": room[AIR], "titulo": "Conexão melhor"},
            {"tipo": "item", "id": TV, "itens": [TV], "nome": name[TV], "onde": room[TV], "titulo": "Modelo novo"}])
        S.news_seen({"item": NOTEBOOK})
        self.assertEqual([x["id"] for x in S.unread_news()], [AIR, TV], "quem abre tira a linha")

    def test_o_mesmo_em_dois_comodos_e_um_so(self):
        other = self.store.create_items([{"room": self.store.item(NOTEBOOK)["room"], "name": self.store.item(TV)["name"] + " preta", "cat": "eletronicos"}], "Ana")[0]
        self.writes({TV: ("2026-11-01T10:00:00-03:00", [new_one("De antes")]), other["id"]: ("2026-11-02T10:00:00-03:00", [new_one("Recall do cabo", "recall")])})
        self.assertEqual(S.unread_news(), [{"tipo": "item", "id": other["id"], "itens": [TV, other["id"]], "nome": self.store.item(TV)["name"], "onde": "2 cômodos",
                                              "titulo": "Recall do cabo", "recall": True}], "o resultado mais novo, com o nome mais curto e sem repetir a palavra")
        S.news_seen({"item": TV})
        self.assertEqual(S.unread_news(), [], "abrir um lê os dois")

    def test_desligado_ou_fora_da_lista_nao_entra(self):
        self.writes({TV: [new_one("Firmware")], SOFA: [new_one("Não é eletrônico")], "nao-existe": [new_one("x")]}, {"com.exemplo.fotos": [new_one("App")], "pc.editor": [new_one("PC")]})
        self.assertEqual([x["id"] for x in S.unread_news()], [TV], "um item de outra categoria e os apps desligados ficam de fora")
        for key in ("ai", "news", "itens"):
            self.store.settings[key] = False
            self.assertEqual(S.unread_news(), [], key)
            self.store.settings[key] = True
        S.write_json_atomic(S.NEWS_FILE, {"itens": {TV: {"at": 5, "news": None}, NOTEBOOK: "x", AIR: {"news": {"novidades": None}}}})
        self.assertEqual(S.unread_news(), [], "um guardado estragado não derruba a tela")

    def test_os_apps_do_celular_e_do_computador(self):
        self.store.settings.update(news_apps=True, news_pc=True)
        S.write_json_atomic(S.APPS_FILE, {"apps": {"com.exemplo.fotos": {"nome": "Fotos", "pessoas": ["Ana", "Beto"]}, "com.exemplo.mapa": {"nome": "Mapa", "pessoas": []},
                                                   "com.exemplo.banco": {"nome": "Banco", "pessoas": ["Ana"]}}})
        S.write_json_atomic(S.APPS_PC_FILE, {"apps": {"pc.editor": {"nome": "Editor Sol"}}})
        self.writes(apps={"com.exemplo.fotos": [new_one("Modo novo", data="2026-10-03")], "com.exemplo.mapa": [new_one("Rotas", data="2026-10-02")], "com.exemplo.banco": [],
                         "pc.editor": [new_one("Versão 9", data="2026-10-01")]})
        self.assertEqual(S.unread_news(), [
            {"tipo": "app", "id": "com.exemplo.fotos", "nome": "Fotos", "onde": "Ana e Beto", "titulo": "Modo novo"},
            {"tipo": "app", "id": "com.exemplo.mapa", "nome": "Mapa", "onde": "App do celular", "titulo": "Rotas"},
            {"tipo": "app", "id": "pc.editor", "pc": True, "nome": "Editor Sol", "onde": "App do computador", "titulo": "Versão 9"}])
        self.assertEqual(S.app_news_of("com.exemplo.fotos")["news"]["novidades"][0]["titulo"], "Modo novo", "a janela da linha lê só o app dela")
        self.assertEqual(S.app_news_of("com.exemplo.outro"), {})
        S.news_seen({"pacote": "com.exemplo.fotos"})
        self.store.settings["news_pc"] = False
        self.assertEqual([x["id"] for x in S.unread_news()], ["com.exemplo.mapa"])
        self.assertApiError(409, S.app_news_of, "pc.editor")


def note(n, total=50.0, items=2, **more):
    """Uma nota lida, com a chave de 44 números terminada em n."""
    return {"chave": str(n).rjust(44, "4"), "emitente": f"Mercado {n}", "data": "20/12/2026", "modelo": "65", "total": total,
            "itens": [{"nome": f"Produto {i}", "qtd": 1, "un": "UN", "preco_total": total / items, "destino": "consumivel"} for i in range(items)], **more}


class Screen:
    """O pedido da tela, sem o HTTP: o que foi mandado e o que voltou."""

    headers = {}

    def __init__(self, body=None):
        self.body, self.code, self.data = body or {}, None, None

    def read_body(self):
        return self.body

    def user(self):
        return "Ana"

    def send_json(self, d, code=200):
        self.code, self.data = code, d


class InvoicesToPost(Base):
    """As notas fiscais lidas e não lançadas: as da janela da Nota fiscal, até lançar ou dispensar."""

    def ask_for(self, route, body=None):
        h = Screen(body)
        route(h, {})
        return h.data

    def read(self, *notes_list):
        for i, n in enumerate(notes_list):
            with mock.patch.object(S.time, "time", lambda i=i: 1_700_000_000 + i):
                S._nfce_cache_write(n)

    def test_a_de_empresa_com_letras_no_cnpj_tambem_e_lembrada(self):
        k = "42261212ABC34501DE3565002000012345100012345"
        k += next(str(d) for d in range(10) if S.nfce.key_digit_ok(k + str(d)))
        self.read({**note(1), "chave": k})
        self.assertEqual([x["chave"] for x in S.invoices_to_post()], [k])
        S._nfce_cache_refresh(k, {"lancado_gasto": {"quando": 1}})
        self.assertEqual((S._nfce_cache_read(k) or {}).get("chave"), k, "lida de novo, o módulo sabe que já passou por aqui")

    def test_da_lida_por_ultimo_a_mais_antiga(self):
        self.assertEqual(S.invoices_to_post(), [], "nenhuma lida")
        self.read(note(1), note(2, total=152.3, items=8), note(3, items=1))
        r = S.invoices_to_post()
        self.assertEqual([x["emitente"] for x in r], ["Mercado 3", "Mercado 2", "Mercado 1"])
        self.assertEqual((r[1]["chave"], r[1]["data"], r[1]["qtd_itens"], r[1]["total"]), (note(2)["chave"], "20/12/2026", 8, 152.3))
        self.assertNotIn("falta_gasto", r[1])
        for who in (self.ask_for(S.r_rev), self.ask_for(S.r_nfce_state)):
            self.assertEqual(who.get("notas") or who["pendentes"], r, "as mesmas na janela da Nota fiscal e no que a tela confere a cada 30 s")
        with open(S.NFCE_CACHE_FILE, "w", encoding="utf-8") as f:
            f.write("[1, 2]")
        self.assertEqual(S.invoices_to_post(), [])
        with open(S.NFCE_CACHE_FILE, "w", encoding="utf-8") as f:
            f.write("{estragado")
        self.assertEqual(S.invoices_to_post(), [], "um arquivo estragado não derruba a tela")

    def test_o_arquivo_so_e_lido_de_novo_quando_muda(self):
        self.read(note(1))
        S.invoices_to_post()[0]["emitente"] = "mudado por fora"
        with mock.patch.object(S.json, "load", side_effect=AssertionError("não era para ler de novo")):
            self.assertEqual(S.invoices_to_post()[0]["emitente"], "Mercado 1")
        self.read(note(2))
        self.assertEqual(len(S.invoices_to_post()), 2)

    def test_dispensar_e_desfazer(self):
        self.read(note(1), note(2))
        self.assertEqual([x["emitente"] for x in self.ask_for(S.r_nfce_dismiss, {"chave": note(2)["chave"]})["pendentes"]], ["Mercado 1"])
        self.assertEqual(len(S.invoices_to_post()), 1)
        self.assertEqual([x["emitente"] for x in self.ask_for(S.r_nfce_dismiss, {"chave": note(2)["chave"], "dispensada": False})["pendentes"]],
                         ["Mercado 2", "Mercado 1"], "o Desfazer põe no mesmo lugar")
        self.assertApiError(400, S.r_nfce_dismiss, Screen({"chave": "123"}), {})

    def test_desligado_nao_mostra(self):
        self.read(note(1))
        self.store.settings["consumiveis"] = False
        self.assertEqual(len(S.invoices_to_post()), 1, "só com os itens da casa")
        self.store.settings.update(consumiveis=True, itens=False)
        self.assertEqual(len(S.invoices_to_post()), 1, "só com os consumíveis")
        self.store.settings["consumiveis"] = False
        self.assertEqual(S.invoices_to_post(), [], "com os dois desligados, a nota não teria onde entrar")

    def save(self, n, expense=True):
        return self.ask_for(S.r_nfce_save, {"emitente": n["emitente"], "data": n["data"], "modelo": "65", "chave": n["chave"],
                                            "itens": [{"nome": "Produto 0", "destino": "consumivel", "valor": 5}],
                                            "gerencia": {"ativo": expense, "valor": n["total"], "conta": "k-1", "categoria": "c-1"}})

    def test_os_itens_entraram_e_o_gasto_nao(self):
        """Continua na lista, dizendo que falta o gasto, e sai quando ele entra ou quando a pessoa dispensa."""
        self.read(note(1), note(2), note(3))
        with mock.patch.object(S, "correria_chrome_call", side_effect=S.ApiError(502, "O GerencIA não respondeu.")):
            r = self.save(note(1))
            self.assertEqual((r["ok"], r["consumiveis"], r["gerencia_erro"]), (True, 1, "O GerencIA não respondeu."))
            self.save(note(3))
        self.assertEqual([(x["emitente"], x.get("falta_gasto")) for x in r["pendentes"]], [("Mercado 3", None), ("Mercado 2", None), ("Mercado 1", True)])
        self.assertIs(self.ask_for(S.r_nfce_open, {"url": note(1)["chave"]})["nota"]["falta_gasto"], True, "a janela abre no gasto")
        self.read(note(1))
        self.assertIs(S._nfce_cache_write(note(1))["falta_gasto"], True, "ler de novo não perde a marca")
        n_items, asked = len(self.store.data["items"]), []

        def gerencia(method, route, body=None, timeout=0):
            asked.append((method, route, body))
            return {"texto": "Lançado."}
        expense = {"chave": note(1)["chave"], "gerencia": {"ativo": True, "descricao": "Compra do mês", "valor": 50, "conta": "k-1", "cartao": True, "parcelas": 2}}
        with mock.patch.object(S, "correria_chrome_call", side_effect=S.ApiError(502, "x")):
            r = self.ask_for(S.r_nfce_expense, expense)
        self.assertEqual((r["gerencia_ok"], len(r["pendentes"])), (False, 3), "falhou de novo: continua")
        with mock.patch.object(S, "correria_chrome_call", side_effect=gerencia):
            r = self.ask_for(S.r_nfce_expense, expense)
        self.assertEqual((r["gerencia_ok"], r["gerencia_resumo"], [x["emitente"] for x in r["pendentes"]]), (True, "R$ 50,00 · Cartão de crédito (2x)", ["Mercado 3", "Mercado 2"]))
        self.assertEqual(asked, [("POST", "/api/central/gerencia/lancar", {"descricao": "Compra do mês", "valor": 25.0, "cartao": True, "obs": f"NFC-e · Chave {note(1)['chave']}",
                                                                          "data": "2026-12-20", "conta": "k-1", "parcelas": 2, "valor_total": 50.0})], "com a data, a chave e a forma da nota")
        self.assertEqual(len(self.store.data["items"]), n_items, "os itens não entram de novo")
        self.assertIn("lancado_gerencia", self.ask_for(S.r_nfce_open, {"url": note(1)["chave"]})["nota"])
        self.assertApiError(409, S.r_nfce_expense, Screen(expense), {})
        self.assertApiError(404, S.r_nfce_expense, Screen({"chave": note(9)["chave"]}), {})
        self.assertApiError(400, S.r_nfce_expense, Screen({"chave": note(3)["chave"]}), {})
        self.assertEqual([x["emitente"] for x in self.ask_for(S.r_nfce_dismiss, {"chave": note(3)["chave"]})["pendentes"]], ["Mercado 2"], "dispensada, sai")

    def test_o_app_para_no_meio_do_gasto(self):
        """Parado entre gravar os itens e o GerencIA responder, o gasto se perdia calado: a nota dizia que já tinha entrado. Ela fica nas Pendentes,
        para conferir lá: às vezes o gasto entrou."""
        self.read(note(1))
        key = note(1)["chave"]
        expense = {"chave": key, "gerencia": {"ativo": True, "valor": 50}}

        def brands():
            n = self.ask_for(S.r_nfce_open, {"url": key})["nota"]
            pend = [(x.get("falta_gasto"), x.get("gasto_duvida")) for x in S.invoices_to_post()]
            self.assertEqual(pend, [(n.get("falta_gasto"), n.get("gasto_duvida"))] if n.get("falta_gasto") else [], "a lista e a janela dizem o mesmo")
            return n.get("falta_gasto"), n.get("gasto_duvida")
        with mock.patch.object(S, "correria_chrome_call", side_effect=SystemExit), self.assertRaises(SystemExit):
            self.save(note(1))
        self.assertEqual(brands(), (True, True))
        self.assertEqual(self.now()["linhas"][-1]["detalhe"].split(" · ")[0], "confira no GerencIA se o gasto entrou")
        self.assertIs(S._nfce_cache_write(note(1))["gasto_duvida"], True)
        self.assertEqual(brands(), (True, True), "ler de novo não perde a marca")
        with mock.patch.object(S, "correria_chrome_call", side_effect=S.ApiError(503, "x")):
            self.ask_for(S.r_nfce_expense, expense)
        self.assertEqual(brands(), (True, True), "um erro depois não diz se o da vez de antes entrou")
        with mock.patch.object(S, "correria_chrome_call", return_value={"texto": "Lançado."}):
            self.assertEqual(self.ask_for(S.r_nfce_expense, expense)["pendentes"], [])
        self.assertEqual(brands(), (None, None))

    def test_o_gasto_que_foi_recusado_ou_demorou(self):
        self.read(note(1), note(2))
        for n, error, doubt in ((note(1), S.ApiError(400, "Esta conta não existe."), None), (note(2), S.ApiError(502, "O GerencIA não respondeu a tempo."), True)):
            with mock.patch.object(S, "correria_chrome_call", side_effect=error):
                r = self.save(n)
            self.assertEqual({x["emitente"]: x.get("gasto_duvida") for x in r["pendentes"]}.get(n["emitente"], "fora"), doubt, error.msg)
        expense = {"chave": note(1)["chave"], "gerencia": {"ativo": True, "valor": 50}}
        with mock.patch.object(S, "correria_chrome_call", side_effect=SystemExit), self.assertRaises(SystemExit):
            self.ask_for(S.r_nfce_expense, expense)
        self.assertEqual([x.get("gasto_duvida") for x in S.invoices_to_post()], [True, True], "parado no meio do Lançar, a dúvida fica")

    def test_o_lancar_de_outro_celular_espera_quem_salva(self):
        """A nota já está nas Pendentes enquanto o gasto vai ao GerencIA: tocada noutro celular, ela não lança outra vez."""
        self.read(note(1))
        asked, has_left, in_gerencia, follows = [], [], threading.Event(), threading.Event()

        def gerencia(method, route, body=None, timeout=0):
            asked.append(body["valor"])
            in_gerencia.set()
            self.assertTrue(follows.wait(10))
            return {"texto": "Lançado."}

        def post_entry():
            try:
                has_left.append(self.ask_for(S.r_nfce_expense, {"chave": note(1)["chave"], "gerencia": {"ativo": True, "valor": 50}})["gerencia_ok"])
            except S.ApiError as e:
                has_left.append(e.status)
        with mock.patch.object(S, "correria_chrome_call", side_effect=gerencia):
            one, other = threading.Thread(target=self.save, args=(note(1),)), threading.Thread(target=post_entry)
            one.start()
            self.assertTrue(in_gerencia.wait(10))
            other.start()
            other.join(0.3)
            follows.set()
            one.join(10), other.join(10)
        self.assertEqual((len(asked), has_left, S.invoices_to_post()), (1, [409], []))

    def test_dois_celulares_no_mesmo_instante_lancam_uma_vez(self):
        """Os dois liam «falta o gasto» antes de o primeiro terminar, e o GerencIA ficava com a compra em dobro."""
        self.read(note(1))
        with mock.patch.object(S, "correria_chrome_call", side_effect=S.ApiError(502, "x")):
            self.save(note(1))
        expense, asked, in_gerencia, follows = {"chave": note(1)["chave"], "gerencia": {"ativo": True, "valor": 50}}, [], threading.Event(), threading.Event()

        def gerencia(method, route, body=None, timeout=0):
            asked.append(body["valor"])
            in_gerencia.set()
            self.assertTrue(follows.wait(10))
            return {"texto": "Lançado."}
        has_left = []

        def play():
            try:
                has_left.append(self.ask_for(S.r_nfce_expense, expense)["gerencia_ok"])
            except S.ApiError as e:
                has_left.append(e.status)
        with mock.patch.object(S, "correria_chrome_call", side_effect=gerencia):
            one, other = threading.Thread(target=play), threading.Thread(target=play)
            one.start()
            self.assertTrue(in_gerencia.wait(10))
            other.start()
            other.join(0.3)
            follows.set()
            one.join(10), other.join(10)
        self.assertEqual((asked, has_left), ([50.0], [True, 409]))

    def test_sem_pedir_o_gasto_a_nota_esta_lancada(self):
        self.read(note(1))
        self.assertEqual(self.save(note(1), expense=False)["pendentes"], [])

    def test_na_ferramenta(self):
        self.read(*[note(i, total=1234.5, items=1 if i == 5 else 3) for i in range(6)])
        with mock.patch.object(S, "correria_chrome_call", side_effect=S.ApiError(502, "x")):
            self.save(note(4))
        cream = self.consumable("Creme", "2026-11-04")
        r = self.now()
        self.assertEqual(r["linhas"][0]["texto"], cream["name"], "os consumíveis antes")
        self.assertEqual([x["tipo"] for x in r["linhas"]], ["consumivel"] + ["nota"] * definitions.NOW_NOTES)
        notes_list = {x["texto"]: x for x in r["linhas"][1:]}
        self.assertEqual(notes_list["Mercado 5"], {"texto": "Mercado 5", "detalhe": "nota por lançar · 20/12/2026 · 1 item · R$ 1234,50", "tipo": "nota"})
        self.assertEqual(notes_list["Mercado 4"]["detalhe"], "falta lançar o gasto no GerencIA · 20/12/2026 · 3 itens · R$ 1234,50")
        self.assertEqual((r["total"], r["notas_por_lancar"]), (7, 6))


class InTool(WithNew):
    """A agora do CorrerIA: o que já está na lista de compras diz isso, e as novidades por ler vão junto."""

    def test_a_lista_de_compras_e_as_novidades(self):
        cream, soap = self.consumable("Creme", "2026-11-04"), self.consumable("Sabão", "2026-11-08")
        self.writes({TV: [new_one("Firmware 2")], NOTEBOOK: [new_one("Recall da fonte", "recall")]})
        with mock.patch.object(S, "economia_on", lambda: True), mock.patch.object(S, "economia_request", lambda m, q="", body=None, due_date=8: {"na_lista": [n for n in body["nomes"] if n == "Sabão"]}):
            r = self.now()
        self.assertEqual(r, {"linhas": [
            {"texto": self.store.item(NOTEBOOK)["name"], "detalhe": "Recall da fonte", "tom": "atrasado", "tipo": "recall"},
            {"texto": "Creme", "detalhe": "acabou ontem", "tom": "atrasado", "tipo": "consumivel"},
            {"texto": "Sabão", "detalhe": "acaba em 3 dias · na lista de compras", "tipo": "consumivel", "na_lista": True},
            {"texto": self.store.item(TV)["name"], "detalhe": "novidade: Firmware 2", "tipo": "novidade"}], "total": 4, "novidades_para_ler": 2})
        self.assertEqual(S.known_list([cream, soap]), set(), "com o EconomIA sem compartilhar, a lembrança não vale")

    def test_a_garantia_aparece_com_muitos_consumiveis_acabando(self):
        """Eram só 8 linhas, e o quadro Garantias do CorrerIA dizia que não havia garantia vencendo."""
        for i in range(12):
            self.consumable(f"Creme {i}", "2026-11-01")
        tv = self.store.item(TV)
        with mock.patch.object(S, "warranty_days", lambda it: 5 if it["id"] == TV else None):
            r = self.now()
        self.assertIn({"texto": tv["name"], "detalhe": "garantia acaba em 5 dias", "tipo": "garantia"}, r["linhas"])
        for i in range(definitions.NOW_MAX):  # O limite é de cada tipo
            self.consumable(f"Sabão {i}", "2026-11-01")
        with mock.patch.object(S, "warranty_days", lambda it: 5 if it["id"] == TV else None):
            r = self.now()
        self.assertEqual([[x["tipo"] for x in r["linhas"]].count(t) for t in ("consumivel", "garantia")] + [r["total"]], [definitions.NOW_MAX, 1, definitions.NOW_MAX + 13])

    def test_muitas_novidades_nao_tiram_o_lugar_dos_outros(self):
        for i in range(definitions.NOW_MAX + 1):
            self.consumable(f"Creme {i}", "2026-11-06")
        self.store.settings.update(news_apps=True)
        S.write_json_atomic(S.APPS_FILE, {"apps": {f"com.exemplo.a{i}": {"nome": f"App {i}", "pessoas": ["Ana"]} for i in range(6)}})
        self.writes(apps={f"com.exemplo.a{i}": [new_one(f"Versão {i}")] for i in range(6)})
        r = self.now()
        self.assertEqual([x["tipo"] for x in r["linhas"]], ["consumivel"] * definitions.NOW_MAX + ["novidade"] * definitions.NOW_NEW)
        self.assertEqual((r["total"], r["novidades_para_ler"]), (definitions.NOW_MAX + 7, 6))

    def test_so_com_as_novidades_ligadas(self):
        self.store.settings.update(consumiveis=False, garantia=False, itens=False, news_apps=True)
        S.write_json_atomic(S.APPS_FILE, {"apps": {"com.exemplo.fotos": {"nome": "Fotos", "pessoas": ["Ana"]}}})
        self.writes(apps={"com.exemplo.fotos": [new_one("Modo novo")]})
        self.assertEqual([x["tipo"] for x in self.now()["linhas"]], ["novidade"], "só com as Novidades ligadas, a ferramenta existe")
        self.store.settings["news"] = False
        with self.assertRaises(values.ToolError) as cm:
            self.now()
        self.assertIn("as Novidades estão desligados", str(cm.exception))

    def test_sem_nada_para_ler(self):
        self.writes()
        self.assertEqual(self.now(), {"linhas": [], "total": 0}, "sem nada para ler, sem a conta")


if __name__ == "__main__":
    unittest.main()
