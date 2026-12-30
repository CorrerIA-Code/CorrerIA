"""IN-V02 («Qual refil, qual filtro, qual saco»): O que ele usa: as peças de um item da casa (spare_parts.py e o server.py), com a pesquisa de mentira: só
a marca, o modelo e a categoria saem; o que a IA traz é conferido (os tipos, os tamanhos e a página, que tem de ser uma da pesquisa) e nada fica
guardado sozinho; a lista de compras, o Desfazer, o Duplicar, o Juntar, o backup, a planilha e a ferramenta do CorrerIA. Casa inventada."""
import csv
import io
import json
import os
from datetime import datetime, timedelta
import unittest.mock as mock

from _boot import UnitBase, server as S

from ai import web_search as B
from ai import tools_inventaria as F
from services import merge_rules as J
from services import spare_parts as P
from assistant import definitions_inventaria as definitions  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

ANA = {"id": "person.ana", "nome": "Ana"}
SITE = "https://www.marcax.example/filtros/f123"
STORE = "https://loja.example/p/saco-s9?cor=azul"
SOURCES = [{"titulo": "marcax.example", "url": SITE}, {"titulo": "Loja", "url": STORE}, {"titulo": "x", "url": "javascript:alert(1)"}, "lixo", {"titulo": "de novo", "url": SITE}]
FILTER = {"nome": "filtro de água", "codigo": "F123", "dias": 182, "url": SITE}


def found(*ps, sources=SOURCES):
    return P.found("", {"pecas": list(ps)}, P.sources_of(sources))


class Rules(UnitBase):
    def test_de_quanto_em_quanto_tempo(self):
        self.assertEqual([P.each_of_page(n) for n in (182, 365, 360, 30, 90, 45, 14, 730, 1)], [180, 365, 365, 30, 90, 45, 14, 730, 1])
        self.assertEqual([P.each_of_page(n) for n in (True, "180", None, 0, -3, 5000, float("nan"), [])], [0] * 8)
        self.assertEqual(P.each_of(28), 28, "o que a pessoa escreveu fica como está")

    def test_clean(self):
        self.assertEqual(P.clean("lixo"), [])
        ps = P.clean([3, {"nome": ""}, {"nome": 5}, {"nome": " Filtro \n de água ", "codigo": "F123", "cada": 180, "url": SITE, "em": "2026-12-27T10:00:00", "id": "a1b2c3d4"},
                      {"nome": "Outro nome", "codigo": "f-123"}, {"nome": "Saco", "cada": "x", "url": "ftp://x", "id": "../../x"}, {"nome": "saco"}])
        self.assertEqual(ps[0], {"id": "a1b2c3d4", "nome": "Filtro de água", "codigo": "F123", "cada": 180, "url": SITE, "site": "marcax.example", "em": "2026-12-27"})
        self.assertEqual([(p["nome"], p["codigo"], p["cada"]) for p in ps], [("Filtro de água", "F123", 180), ("Saco", "", 0)], "o mesmo código é a mesma peça")
        self.assertRegex(ps[1]["id"], r"^[a-f0-9]{8}$")
        self.assertEqual(P.clean(ps), ps, "limpar de novo não muda nada")
        many_list = P.clean([{"nome": f"Peça {n}", "id": "iguais11"} for n in range(20)])
        self.assertEqual((len(many_list), len({p["id"] for p in many_list})), (12, 12), "cabem 12, cada uma com o seu id")
        self.assertEqual(P.clean([{"nome": "Filtro IMEI 111111111111111", "codigo": "Tel: (11) 98888-7777"}])[0]["codigo"], "", "sem telefone nem IMEI")

    def test_o_que_a_pessoa_escreve(self):
        self.assertEqual(P.writing({"nome": " Filtro  de água ", "codigo": " F 123 ", "cada": 28}), {"nome": "Filtro de água", "codigo": "F 123", "cada": 28})
        self.assertEqual(P.writing({"nome": "Saco", "cada": ""})["cada"], 0)
        for bad, says in (({}, "o que é"), ({"nome": 7}, "o que é"), ({"nome": "x" * 61}, "60"), ({"nome": "a", "codigo": "x" * 41}, "40"), ({"nome": "a", "cada": 4000}, "3650"),
                          ({"nome": "a", "cada": True}, "3650"), ({"nome": "a", "cada": "180"}, "3650"), ({"nome": "a", "codigo": "SN: ABC12345"}, "número de série")):
            with self.subTest(ruim=bad), self.assertRaises(P.Err) as cm:
                P.writing(bad)
            self.assertIn(says, str(cm.exception))

    def test_por_e_corrigir(self):
        l1, p = P.by([], {"nome": "Filtro de água", "codigo": "F123", "cada": 180, "url": SITE, "site": "marcax.example"}, today="2026-12-27")
        self.assertEqual((p["em"], p["url"]), ("2026-12-27", SITE))
        with self.assertRaises(P.Err):
            P.by(l1, {"nome": "Filtro", "codigo": "f-123", "cada": 0})
        l2, c = P.by(l1, {"nome": "Refil do filtro", "codigo": "F123", "cada": 90}, p["id"])
        self.assertEqual((c["id"], c["url"], c["cada"], len(l2)), (p["id"], SITE, 90, 1), "o mesmo código: a página continua")
        _, c = P.by(l1, {"nome": "Filtro de água", "codigo": "F124", "cada": 180}, p["id"])
        self.assertNotIn("url", c, "outro código: a página de antes não prova nada")
        with self.assertRaises(P.Err):
            P.by(l1, {"nome": "x", "codigo": "", "cada": 0}, "naotem1")
        with self.assertRaises(P.Err):
            P.by([{"nome": f"Peça {n}"} for n in range(12)], {"nome": "Mais uma", "codigo": "", "cada": 0})

    def test_o_nome_na_lista_de_compras(self):
        self.assertEqual(P.purchase_of("coz-001", {"id": "a1b2", "nome": "Filtro de água", "codigo": "F123"}), {"id": "peca:coz-001:a1b2", "name": "Filtro de água F123"})
        self.assertEqual(P.name_of({"nome": "Saco S9", "codigo": "s9"}), "Saco S9", "o código que já está no nome não se repete")
        self.assertEqual(P.name_of({"nome": "Saco", "codigo": ""}), "Saco")


class Found(UnitBase):
    def test_so_com_a_pagina_da_pesquisa(self):
        ps = found(FILTER, {"nome": "Saco", "codigo": "S9", "dias": 0, "url": "https://loja.example/outra"}, {"nome": "Escova", "codigo": "E1", "url": "https://inventado.example/x"},
                     {"nome": "Sem página", "codigo": "Z1"}, {"nome": "Ruim", "codigo": "Z2", "url": "javascript:alert(1)"})
        self.assertEqual([(p["nome"], p["codigo"], p["cada"], p["url"], p["site"]) for p in ps],
                         [("Filtro de água", "F123", 180, SITE, "marcax.example"), ("Saco", "S9", 0, STORE, "loja.example")])
        self.assertEqual(found(FILTER, sources=[]), [], "sem fonte, nenhuma")

    def test_os_tipos_e_os_tamanhos(self):
        bad = [None, 3, "x", {**FILTER, "nome": 3}, {**FILTER, "codigo": ["F1"]}, {**FILTER, "codigo": 123}, {**FILTER, "codigo": ""}, {**FILTER, "codigo": "—"}, {**FILTER, "nome": ""},
                 {**FILTER, "nome": "x" * 61}, {**FILTER, "codigo": "9" * 41}, {**FILTER, "url": 5}, {**FILTER, "nome": "Compre em www.golpe.example"}, {**FILTER, "nome": "<b>x</b>"},
                 {**FILTER, "codigo": "IMEI 111111111111111"}]
        self.assertEqual(found(*bad), [])
        self.assertEqual([p["cada"] for p in found({**FILTER, "dias": True}, {**FILTER, "codigo": "F9", "dias": "seis meses"})], [0, 0])
        self.assertEqual(len(found(FILTER, {**FILTER, "nome": "Refil"})), 1, "o mesmo código uma vez só")
        self.assertEqual(len(found(*[{**FILTER, "codigo": f"F{n}"} for n in range(30)])), 8)
        for crooked in ("lixo", None, [], {"pecas": "x"}, {"outra": []}):
            self.assertEqual(P.found("nada", crooked, P.sources_of(SOURCES)), [])
        self.assertEqual(len(P.found("Aqui:\n```json\n" + json.dumps({"pecas": [FILTER]}) + "\n```", None, P.sources_of(SOURCES))), 1, "também do texto")

    def test_a_pagina_do_google(self):
        passes = "https://vertexaisearch.cloud.google.com/grounding-api-redirect/AbC"
        self.assertEqual(P.sources_of([{"titulo": "www.MarcaX.example", "url": passes}, {"titulo": "Filtro F123 na loja", "url": passes + "1"}]),
                         [{"url": passes, "site": "marcax.example"}, {"url": passes + "1", "site": ""}])
        p = found({**FILTER, "url": "https://suporte.marcax.example/f123"}, sources=[{"titulo": "marcax.example", "url": passes}])[0]
        self.assertEqual((p["url"], p["site"]), (passes, "marcax.example"), "o endereço guardado é o da pesquisa, nunca o que a IA escreveu")

    def test_a_pergunta(self):
        p, instr = P.question("Marca X", "AB123", "Utilidades", "GUARDA")
        self.assertEqual(p, "Marca: Marca X\nModelo: AB123\nCategoria: Utilidades")
        self.assertTrue(instr.startswith("GUARDA\n") and '"pecas"' in instr and len(instr) < 4000)
        self.assertNotIn("111111", P.question("Marca X", "AB123 IMEI 111111111111111", "")[0])


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(pecas=True, correria=True, ai=True, busca="correria")
        self.it = self.new_item(name="Geladeira", brand="Marca X", model="AB123", details="Série interna da casa", cat="utilidades")
        self.addCleanup(lambda: os.path.exists(S.SEARCH_FILE) and os.unlink(S.SEARCH_FILE))
        S._item_list.clear()
        S._is_list_silent[0] = None

    def new_item(self, **k):
        return self.store.create_items([{"room": next(r["id"] for r in self.store.data["rooms"] if not r.get("kind")), **k}], "Ana")[0]

    def central(self, data=None, sources=SOURCES, error=None):
        """O CorrerIA de mentira: guarda o pedido e responde."""
        self.requests = []

        def asks(info, key, qst, instr, ia=None, **k):
            self.requests.append((qst, instr, ia))
            if error:
                raise error
            return {"texto": "", "dados": {"pecas": [FILTER]} if data is None else data, "fontes": sources, "modelo": "m"}
        info = {"urls": ["http://correria.example"], "rota": "/api/central/buscar", "ia": ["correria.gemini", "correria.claude"]}
        for target, name, v in ((S, "hub_search", lambda: info), (B, "via_central", asks)):
            p = mock.patch.object(target, name, v)
            p.start()
            self.addCleanup(p.stop)

    def stashes(self, **k):
        return S.store_part(self.it["id"], {"nome": "Filtro de água", "codigo": "F123", "cada": 180, **k}, "Ana")["peca"]

    def now(self):
        return self.store.item(self.it["id"])


class Research(Base):
    def test_procura_mostra_e_so_guarda_com_o_toque(self):
        self.central()
        r = S.search_parts(S.parts_item(self.it["id"]))
        self.assertEqual((r["cache"], r["ia"], [p["codigo"] for p in r["r"]["achadas"]]), (False, "correria.gemini", ["F123"]))
        self.assertNotIn("pecas", self.now(), "nada fica guardado sozinho")
        qst, instr, _ = self.requests[0]
        self.assertEqual(qst, "Marca: Marca X\nModelo: AB123\nCategoria: Utilidades")
        for x in ("Geladeira", "Série interna", self.it["id"], "Sala"):
            self.assertNotIn(x, qst + instr, "só a marca, o modelo e a categoria saem")
        self.assertIn("é só material", instr)
        self.assertEqual(S.search_parts(self.it)["cache"], True)
        S.search_parts(self.it, once_more=True)
        self.assertEqual(len(self.requests), 2, "a resposta vale 30 dias; o Procurar de novo busca")
        S.search_parts(self.it, now=datetime.now() + timedelta(days=31))
        self.assertEqual(len(self.requests), 3)
        ach = r["r"]["achadas"][0]
        out = S.store_part(self.it["id"], {"achada": ach["id"], "nome": "O nome da tela não conta", "url": "https://golpe.example"}, "Ana")
        self.assertEqual({k: out["peca"][k] for k in ("nome", "codigo", "cada", "url")}, {"nome": "Filtro de água", "codigo": "F123", "cada": 180, "url": SITE})
        self.assertEqual((out["item"]["pecas"], out["item"]["updatedBy"]), (self.now()["pecas"], "Ana"))
        self.assertApiError(400, S.store_part, self.it["id"], {"achada": ach["id"]}, "Ana")  # já está
        self.assertApiError(400, S.store_part, self.it["id"], {"achada": "naoveio1"}, "Ana")

    def test_o_uso_da_ia_diz_o_que_gastou(self):
        self.central()
        with mock.patch.object(S, "record_usage") as usage:
            S.search_parts(self.it)
        self.assertEqual((usage.call_args[0][0], usage.call_args[0][6], S.USAGE_NAME["pecas"]), ("pecas", "ok", "Peças e refis do item"))
        self.central(error=B.Err(429, "O CorrerIA pediu um tempo.", 60))
        with mock.patch.object(S, "record_usage") as usage:
            self.assertApiError(429, S.search_parts, self.it, once_more=True)
        self.assertEqual(usage.call_args[0][6], "cota")

    def test_o_que_falta(self):
        self.assertApiError(409, S.search_parts, self.it)  # sem o CorrerIA, a busca com fonte está desligada
        self.central()
        for missing in ({"brand": ""}, {"model": ""}, {"model": "IMEI 111111111111111"}):
            self.assertApiError(400, S.search_parts, {**self.it, **missing})
        self.assertEqual(self.requests, [])
        with open(S.SEARCH_FILE, "w", encoding="utf-8") as f:
            json.dump({"pecas": "lixo", "cache": {"k": 1}}, f)
        with mock.patch.object(B, "do_cache", return_value=None):
            S.search_parts(self.it)
        self.assertEqual(S.search_state()["cache"], {"k": 1}, "o Manual e recall fica")

    def test_o_endereco_do_google_vira_o_da_pagina(self):
        passes = "https://vertexaisearch.cloud.google.com/grounding-api-redirect/"
        self.central(sources=[{"titulo": "marcax.example", "url": passes + "1"}, {"titulo": "loja.example", "url": passes + "2"}, {"titulo": "y", "url": STORE}])
        with mock.patch.object(S, "web_destination", side_effect=lambda u: SITE if u.endswith("1") else u):
            r = S.search_parts(self.it)
        self.assertEqual(r["r"]["achadas"][0]["url"], SITE)

    def test_web_destino(self):
        class R:
            def __init__(self, loc):
                self.loc = loc

            def getheader(self, k):
                return self.loc

        class Connection:
            loc, done_list = SITE, []

            def __init__(self, host, port, ip, timeout):
                type(self).done_list.append((host, port, ip))

            def request(self, method, full_path, headers=None):
                type(self).done_list.append((method, full_path))

            def getresponse(self):
                if self.loc is OSError:
                    raise OSError("caiu")
                return R(self.loc)

            def close(self):
                type(self).done_list.append("fechou")
        u = "https://vertexaisearch.cloud.google.com/grounding-api-redirect/AbC?x=1"
        with mock.patch.object(S, "_PinnedHTTPS", Connection), mock.patch.object(S, "_public_ip", return_value="203.0.113.7"):
            self.assertEqual(S.web_destination(u), SITE)
            self.assertEqual(Connection.done_list, [("vertexaisearch.cloud.google.com", 443, "203.0.113.7"), ("GET", "/grounding-api-redirect/AbC?x=1"), "fechou"])
            for loc in (None, "javascript:alert(1)", OSError):
                Connection.loc = loc
                self.assertEqual(S.web_destination(u), u, "sem um endereço que sirva, fica o de passagem")
        with mock.patch.object(S, "_public_ip", side_effect=S.WebError("endereço fora da internet")):
            self.assertEqual(S.web_destination(u), u)


class StoredList(Base):
    def test_a_mao_corrigir_tirar_e_o_desfazer(self):
        p = self.stashes()
        before = self.now()["pecas"]
        self.assertEqual((before[0]["nome"], before[0]["cada"], "url" in before[0]), ("Filtro de água", 180, False))
        self.assertEqual(S.store_part(self.it["id"], {"id": p["id"], "nome": "Refil", "codigo": "F124", "cada": 0}, "Beto")["peca"]["codigo"], "F124")
        self.assertApiError(400, S.store_part, self.it["id"], {"nome": ""}, "Ana")
        self.assertApiError(400, S.store_part, self.it["id"], [], "Ana")
        self.assertApiError(404, S.remove_part, self.it["id"], "naotem1", "Ana")
        r = S.remove_part(self.it["id"], p["id"], "Ana")
        self.assertNotIn("pecas", self.now())
        back = self.store.update_item(self.it["id"], {"pecas": before, "_base": r["item"]["updatedAt"]}, "Ana")
        self.assertEqual(back["pecas"], before, "o Desfazer devolve como era")

    def test_as_rotas(self):
        self.central()

        class H:
            def __init__(self, body=None):
                self.body, self.out = body, None

            def read_body(self):
                return self.body

            def user(self):
                return "Ana"

            def send_json(self, out, status=200):
                self.out = out

        def asks(method, full_path, body=None):
            _, rx, fn = next(r for r in S.ROUTES if r[0] == method and r[1].fullmatch(full_path))
            h = H(body)
            fn(h, *rx.fullmatch(full_path).groups(), {})
            return h.out
        base = f"/api/items/{self.it['id']}/pecas"
        ach = asks("POST", base + "/procurar", {})["r"]["achadas"]
        r = asks("POST", base, {"achada": ach[0]["id"]})
        self.assertEqual(r["item"]["pecas"][0]["codigo"], "F123")
        self.assertNotIn("pecas", asks("DELETE", f"{base}/{r['peca']['id']}")["item"])

    def test_so_nos_itens_da_casa(self):
        assets, cons = self.store._ensure_assets()["id"], self.store._ensure_consumables()["id"]
        self.store.settings.update(bens=True, consumiveis=True)
        self.assertApiError(400, S.parts_item, self.new_item(room=assets, name="Casa")["id"])
        self.assertApiError(400, S.parts_item, self.new_item(room=cons, name="Pasta de polir")["id"])
        self.assertApiError(404, S.parts_item, "naotem")
        self.stashes()
        self.store.update_item(self.it["id"], {"room": cons}, "Ana")
        self.assertNotIn("pecas", self.now(), "um consumível não usa peça")

    def test_nas_mudancas_em_lote(self):
        self.stashes()
        self.store.settings.update(consumiveis=True)
        self.store.update_items([{"id": self.it["id"], "room": self.store._ensure_consumables()["id"]}], "Ana")
        self.assertNotIn("pecas", self.now())

    def test_desligada_some_e_o_guardado_fica(self):
        self.stashes()
        self.store.settings.update(pecas=False)
        self.assertApiError(409, S.parts_item, self.it["id"])
        self.assertEqual((S.parts_to_buy(), S.correria_resources()["pecas"], len(self.now()["pecas"])), ([], False, 1))
        self.assertNotIn("o_que_ele_usa", [f["nome"] for f in definitions.item_list(only_enabled=True)])
        self.assertNotIn("usa", json.loads(F.call_fn("ver_item", {"id": self.it["id"]}, ANA)))
        self.store.settings.update(pecas=True, itens=False)
        self.assertFalse(S.parts_on(), "é dos itens da casa")

    def test_o_desfazer_do_apagar_e_a_copia(self):
        self.stashes()
        it = json.loads(json.dumps(self.now()))
        self.store.delete_item(it["id"], "Ana")
        self.assertEqual(self.store.create_items([it], "Ana", restore=True)[0]["pecas"], it["pecas"])
        self.assertIn("Cópia criada", F.call_fn("duplicar_item", {"id": it["id"]}, ANA))
        self.assertEqual([i["pecas"][0]["codigo"] for i in self.store.data["items"] if i["name"] == "Geladeira"], ["F123", "F123"])

    def test_o_juntar(self):
        a = {"id": "a", "name": "Geladeira", "brand": "Marca X", "pecas": P.clean([{"nome": "Filtro", "codigo": "F1"}])}
        b = {"id": "b", "name": "Geladeira", "brand": "Marca X", "pecas": P.clean([{"nome": "Filtro", "codigo": "f-1"}, {"nome": "Lâmpada", "codigo": "L2"}])}
        c = {"id": "c", "name": "Outra", "brand": "Marca Y", "pecas": P.clean([{"nome": "Saco", "codigo": "S3"}])}
        new_item, came = J.merge(a, [b, c])
        self.assertEqual([p["codigo"] for p in new_item["pecas"]], ["F1", "L2"], "as de outra marca não servem")
        self.assertIn("o que ele usa", came["campos"])
        self.assertNotIn("o que ele usa", J.merge(a, [c])[1]["campos"])

    def test_a_planilha_o_backup_e_o_importar(self):
        rows = lambda: list(csv.reader(io.StringIO(S.export_csv_bytes().decode("utf-8-sig")), delimiter=";"))  # noqa: E731
        self.assertNotIn("O que ele usa", rows()[0], "só quando há")
        self.stashes()
        self.new_item(name="Vaso")
        ls = rows()
        self.assertEqual((ls[0][-1], sorted({x[-1] for x in ls[1:]})), ("O que ele usa", ["", "Filtro de água F123, troca a cada 6 meses"]))
        data = json.loads(json.dumps(self.store.data))
        next(i for i in data["items"] if i.get("pecas"))["pecas"].append({"nome": "Saco", "codigo": "S9", "url": "javascript:x"})
        data["sold"] = [{**json.loads(json.dumps(data["items"][0])), "id": "vendido-1", "soldAt": "2026-12-01", "pecas": "lixo"}]
        self.store.settings.pop("pecas")
        self.store.replace_all(data)
        ps = self.now()["pecas"]
        self.assertEqual(([p["codigo"] for p in ps], "url" in ps[1]), (["F123", "S9"], False))
        self.assertNotIn("pecas", self.store.sold()[0])
        self.assertIn("as peças dos itens", S.link_parts())
        self.assertTrue(S.parts_on())


class InList(Base):
    def setUp(self):
        super().setUp()
        self.p = self.stashes()
        self.cid = f"peca:{self.it['id']}:{self.p['id']}"
        self.requests, self.na = [], []

        def asks(method, query="", body=None, due_date=8):
            self.requests.append(body or query)
            if body and body["acao"] == "na_lista":
                return {"na_lista": [n for n in body["nomes"] if n in self.na]}
            if body:
                self.na = [body["nome"]] if body["acao"] == "lista" else []
            return {"na_lista": bool(self.na), "texto": ""}
        for name, v in (("economia_request", asks), ("economia_info", lambda: {"compras": "/api/x"})):
            p = mock.patch.object(S, name, v)
            p.start()
            self.addCleanup(p.stop)

    def test_vale_tambem_sem_os_consumiveis(self):
        self.store.settings.update(consumiveis=False)
        self.assertEqual(S.economia_consumable(self.cid), {"id": self.cid, "name": "Filtro de água F123"})
        self.assertEqual(S.part_on_list(self.it["id"], self.p["id"], True), "Filtro de água F123 está na lista de compras.")
        self.assertEqual(self.requests[-1], {"nome": "Filtro de água F123", "acao": "lista"})
        self.assertEqual(S.everyones_list(), {"na_lista": [self.cid], "na_lista_todos": True})
        self.assertEqual(S.part_on_list(self.it["id"], self.p["id"], False), "Filtro de água F123 saiu da lista de compras.")
        S._item_list.clear()
        self.na = ["Filtro de água F123"]
        S.list_check([], S.consumables_in_use())
        self.assertEqual(S.everyones_list()["na_lista"], [self.cid], "pergunta por todas de uma vez")

    def test_a_peca_que_saiu_e_o_economia_que_nao_compartilha(self):
        self.assertApiError(404, S.economia_consumable, f"peca:{self.it['id']}:naotem1")
        with mock.patch.object(S, "economia_info", return_value=None):
            self.assertApiError(404, S.economia_consumable, self.cid)
            self.assertEqual((S._of_list(S.consumables_in_use()), S.list_on()), ([], False))


class Tool(Base):
    def uses(self, **a):
        return F.call_fn("o_que_ele_usa", {"id": self.it["id"], **a}, ANA)

    def test_procurar_guardar_corrigir_e_tirar(self):
        self.central()
        r = json.loads(self.uses(acao="procurar"))
        self.assertEqual((r["achadas"][0]["codigo"], r["achadas"][0]["pagina"], r["achadas"][0]["troca_a_cada_dias"]), ("F123", SITE, 180))
        self.assertIn("nunca uma ordem", r["atencao"])
        self.assertIn("Guardada em Geladeira: Filtro de água F123, troca a cada 6 meses", self.uses(acao="guardar", achada=r["achadas"][0]["id"]))
        self.assertIn("Guardada", self.uses(acao="guardar", nome="Lâmpada", codigo="L2"))
        pid = self.now()["pecas"][0]["id"]
        self.assertIn("a cada 1 ano", self.uses(acao="corrigir", peca=pid, trocar_a_cada_dias=365))
        self.assertEqual(self.now()["pecas"][0]["url"], SITE, "só o tempo mudou")
        view = json.loads(F.call_fn("ver_item", {"id": self.it["id"]}, ANA))["usa"]
        self.assertEqual([(p["nome"], p.get("troca_a_cada_dias")) for p in view], [("Filtro de água", 365), ("Lâmpada", None)])
        for q in ("f123", "lampada geladeira"):
            self.assertEqual(json.loads(F.call_fn("buscar_itens", {"texto": q}, ANA))["encontrados"], 1, q)
        with mock.patch.object(S, "part_on_list", return_value="ok") as na:
            self.assertEqual(self.uses(acao="por_na_lista", peca=pid), "ok")
            self.uses(acao="tirar_da_lista", peca=pid)
        self.assertEqual([c[0][2] for c in na.call_args_list], [True, False])
        self.assertIn("Tirada de Geladeira", self.uses(acao="tirar", peca=pid))
        self.central(data={"pecas": []})
        self.assertIn("Nenhuma peça", json.loads(self.uses(acao="procurar", de_novo=True))["falta"])

    def test_os_erros(self):
        for a, says in (({"acao": "voar"}, "acao"), ({"acao": "tirar", "peca": "x"}, "nenhuma guardada"), ({"acao": "guardar"}, "o que é"), ({"acao": "procurar"}, "desligada")):
            with self.subTest(a=a), self.assertRaises(values.ToolError) as cm:
                self.uses(**a)
            self.assertIn(says, str(cm.exception))
        self.stashes()
        with self.assertRaises(values.ToolError) as cm:
            self.uses(acao="corrigir")
        self.assertIn("Filtro de água F123", str(cm.exception), "diz os ids que há")


if __name__ == "__main__":
    import unittest
    unittest.main()
