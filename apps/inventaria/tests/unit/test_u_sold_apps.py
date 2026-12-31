"""IN-Q03 («Vendeu? O resto vai junto»): o que era do item vendido nos outros apps, pelo CorrerIA (um de mentira, com as rotas /api/central/venda/*):
ver, parar o escolhido na venda e depois dela, o Desfazer que traz de volta e o que não deu. Casa inventada."""
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

from _boot import UnitBase, server as S

from ai import tools_inventaria as F

ANA = {"id": "person.ana", "nome": "Ana"}
RETURN = [{"app": "CronologIA", "tipo": "evento", "nome": "Trocar o óleo", "volta": "ab12"}, {"app": "GerencIA", "tipo": "fixo", "nome": "Seguro", "volta": "r-seg"}]


class Correria(BaseHTTPRequestHandler):
    requests, replies = [], {}

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        route = self.path.rsplit("/", 1)[-1]
        type(self).requests.append((route, self.headers.get("X-App"), body))
        st, d = type(self).replies.get(route, (404, {"erro": "Não achei."}))
        datum = json.dumps(d).encode()
        self.send_response(st)
        self.send_header("Content-Length", str(len(datum)))
        self.end_headers()
        self.wfile.write(datum)


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        srv = ThreadingHTTPServer(("127.0.0.1", 0), Correria)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (srv.shutdown(), srv.server_close()))
        self.file = os.path.join(S.DATA_DIR, "chrome-venda.json")
        self.publishes(url=f"http://127.0.0.1:{srv.server_address[1]}")
        for name, v in (("CORRERIA_CHROME_FILE", self.file), ("correria_enabled", lambda: True)):
            p = mock.patch.object(S, name, v)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(S.CORRERIA, "key", return_value="chave-de-teste")
        p.start()
        self.addCleanup(p.stop)
        self.store.settings["venda_apps"] = True
        self.addCleanup(self.store.settings.pop, "venda_apps", None)
        Correria.requests = []
        Correria.replies = {
            "ver": (200, {"itens": [{"id": "cronologia|evento|a", "app": "CronologIA", "tipo": "evento", "nome": "Trocar o óleo", "diz": "Manutenção · a cada 6 meses"}, {"nome": "sem id"}, 3], "mudos": ["GerencIA"]}),
            "encerrar": (200, {"feitos": RETURN, "falhas": []}), "voltar": (200, {"voltaram": 2, "falhas": []})}
        self.it = next(i for i in self.store.data["items"] if not self.store.is_cons(i["room"]))

    def publishes(self, **more):
        self.datum = {"versao": 1, "venda": 1, **getattr(self, "datum", {}), **more}
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump(self.datum, f)

    def route_list(self):
        return [r for r, _, _ in Correria.requests]


class View(Base):
    def test_o_que_era_do_item(self):
        d = S.sale_view(self.it["id"])
        self.assertEqual(d, {"itens": [{"id": "cronologia|evento|a", "app": "CronologIA", "nome": "Trocar o óleo", "diz": "Manutenção · a cada 6 meses"}], "mudos": ["GerencIA"]})
        self.assertEqual(Correria.requests, [("ver", "inventario", {"id": self.it["id"], "nome": self.it["name"], "carro": False, "carros": []})])
        with self.assertRaises(S.ApiError) as cm:
            S.sale_view("nao-tem")
        self.assertEqual(cm.exception.status, 404)

    def test_o_nome_do_carro_vai_junto(self):
        car = {"nome": "Solaris", "nomes": ["Solaris 1.0"], "km": 100, "em": "2026-11-01"}
        with mock.patch.object(S, "cronologia_info", return_value={"carros": [car, {"nome": "Aurora 2.0"}, 3]}):
            self.assertEqual(S._sale_body({"id": "x", "name": "Solaris 1.0", "cat": "veiculos"}), {"id": "x", "nome": "Solaris 1.0", "carro": True, "carros": ["Solaris"]})
            self.assertEqual(S._sale_body({"id": "x", "name": "Solaris", "cat": "imoveis"})["carros"], [])

    def test_desligada_ou_com_um_correria_de_antes(self):
        for turns_on in (lambda: self.store.settings.update(venda_apps=False), lambda: (self.store.settings.update(venda_apps=True), self.publishes(venda=0))):
            turns_on()
            self.assertFalse(S.sale_on())
            with self.assertRaisesRegex(S.ApiError, "Vendeu"):
                S.sale_view(self.it["id"])
        os.remove(self.file)
        self.assertFalse(S.sale_has())
        self.assertEqual(self.route_list(), [])


class Stop(Base):
    def test_vende_para_e_desfaz(self):
        r = S.sell(self.it["id"], 100, None, "Ana", stop=["cronologia|evento|a", "gerencia|fixo|r-seg", 3, ""])
        self.assertEqual((r["parou"], r["erro_parar"], r["sold"]["soldParou"]), (2, "", RETURN))
        self.assertEqual(Correria.requests[-1][2]["ids"], ["cronologia|evento|a", "gerencia|fixo|r-seg"])
        self.assertEqual(r["rev"], self.store.data["rev"])
        d = S.unsell(self.it["id"])
        self.assertEqual((d["voltaram"], d["erro_voltar"], d["item"]["id"]), (2, "", self.it["id"]))
        self.assertNotIn("soldParou", d["item"])
        self.assertEqual(Correria.requests[-1], ("voltar", "inventario", {"feitos": RETURN}))

    def test_sem_escolher_nada_o_correria_nem_e_chamado(self):
        for stop in (None, [], "x", [""]):
            r = S.sell(self.it["id"], 100, None, "Ana", stop=stop)
            self.assertEqual((r["parou"], r["erro_parar"]), (0, ""))
            self.assertEqual(S.unsell(self.it["id"])["voltaram"], 0)
        self.assertEqual(self.route_list(), [])

    def test_o_que_nao_deu(self):
        failure = {"app": "GerencIA", "nome": "Seguro", "erro": "o GerencIA não respondeu"}
        Correria.replies["encerrar"] = (200, {"feitos": [{**RETURN[0], "volta": ""}], "falhas": [failure, {"app": "CronologIA", "nome": "", "erro": "não está mais lá."}]})
        r = S.sell(self.it["id"], 100, None, "Ana", stop=["a"])
        self.assertEqual((r["parou"], r["erro_parar"]), (1, "Seguro (o GerencIA não respondeu), um do CronologIA (não está mais lá)"))
        self.assertNotIn("soldParou", r["sold"], "o que não tem volta não se promete")
        self.assertTrue(self.store.sold_item(self.it["id"]), "vendido do mesmo jeito")
        Correria.replies["encerrar"] = (503, {"erro": "Sem resposta."})
        self.assertEqual(S.sale_stop(self.it["id"], ["a"])["erro_parar"], "Sem resposta.")
        with mock.patch.object(S, "correria_chrome_call", side_effect=S.ApiError(504, "x")):
            self.assertIn("Confira nos outros módulos", S.sale_stop(self.it["id"], ["a"])["erro_parar"])
            self.assertIn("o que voltou", S._sale_return(RETURN)["erro_voltar"])
        self.store.settings["venda_apps"] = False
        self.assertIn("não está ligado", S.sale_stop(self.it["id"], ["a"])["erro_parar"])
        with self.assertRaises(S.ApiError):
            S.sale_stop("nao-tem", ["a"])

    def test_o_desfazer_diz_o_que_nao_voltou(self):
        S.sell(self.it["id"], 100, None, "Ana", stop=["a"])
        Correria.replies["voltar"] = (200, {"voltaram": 1, "falhas": [{"app": "CronologIA", "nome": "Trocar o óleo", "erro": "o CronologIA não respondeu"}]})
        d = S.unsell(self.it["id"])
        self.assertEqual((d["voltaram"], d["erro_voltar"]), (1, "Trocar o óleo (o CronologIA não respondeu)"))
        self.assertTrue(self.store.item(self.it["id"]))

    def test_a_venda_desfeita_enquanto_parava(self):
        S.sell(self.it["id"], 100, None, "Ana")

        def in_middle(*a, **k):
            self.store.unsell_item(self.it["id"])
            return {"feitos": RETURN}
        with mock.patch.object(S, "correria_chrome_call", side_effect=in_middle):
            self.assertEqual(S.sale_stop(self.it["id"], ["a"])["parou"], 2)
        self.assertNotIn("soldParou", self.store.item(self.it["id"]))


class Request:
    headers = {}
    def __init__(self, body=None):
        self.body, self.has_left = body, None

    def read_body(self):
        return self.body

    def user(self):
        return "Ana"

    def send_json(self, d):
        self.has_left = d


class RouteList(Base):
    def goes(self, fn, body=None, iid=None):
        h = Request(body)
        fn(h, iid or self.it["id"], {})
        return h.has_left

    def test_vender_parar_depois_e_voltar_so_os_ultimos(self):
        self.assertEqual(self.goes(S.r_sale_view)["mudos"], ["GerencIA"])
        self.assertEqual(self.goes(S.r_item_sell, {"value": 10, "parar": ["a"]})["parou"], 2)
        r = self.goes(S.r_sold_stop, {"ids": ["b"]})
        self.assertEqual((r["parou"], len(r["sold"]["soldParou"])), (2, 4))
        r = self.goes(S.r_sold_stop, {"voltar": 1})
        self.assertEqual((len(r["sold"]["soldParou"]), Correria.requests[-1][2]), (3, {"feitos": RETURN[1:]}))
        self.assertEqual(self.goes(S.r_sale_view)["itens"][0]["app"], "CronologIA", "vale para um vendido")
        self.assertEqual(self.goes(S.r_sold_restore)["voltaram"], 2)
        with self.assertRaises(S.ApiError):
            self.goes(S.r_sold_stop, {"voltar": 1})

    def test_pelas_ias(self):
        self.assertIn("vendeu_o_resto_vai_junto", json.loads(F.call_fn("opcoes", {}, ANA, "Claude")))
        F.call_fn("mudar_opcoes", {"vendeu_o_resto_vai_junto": True}, ANA, "Claude")
        self.assertIs(self.store.settings["venda_apps"], True)
        for came_back_list, failures, says in ((1, [], "voltou 1 coisa"), (2, [], "voltaram 2 coisas"), (0, [{"app": "GerencIA", "nome": "Seguro", "erro": "não deu tempo"}], "Não voltou: Seguro (não deu tempo).")):
            S.sell(self.it["id"], 100, None, "Ana", stop=["a"])
            Correria.replies["voltar"] = (200, {"voltaram": came_back_list, "falhas": failures})
            self.assertIn(says, F.call_fn("desfazer_venda", {"id": self.it["id"]}, ANA, "Claude"))
