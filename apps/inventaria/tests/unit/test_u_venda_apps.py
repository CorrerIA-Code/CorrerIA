"""IN-Q03 («Vendeu? O resto vai junto»): o que era do item vendido nos outros apps, pelo CorrerIA (um de mentira, com as rotas /api/central/venda/*):
ver, parar o escolhido na venda e depois dela, o Desfazer que traz de volta e o que não deu. Casa inventada."""
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

from _boot import UnitBase, server as S

from ai import ferramentas_inventaria as F

ANA = {"id": "person.ana", "nome": "Ana"}
VOLTA = [{"app": "CronologIA", "tipo": "evento", "nome": "Trocar o óleo", "volta": "ab12"}, {"app": "GerencIA", "tipo": "fixo", "nome": "Seguro", "volta": "r-seg"}]


class Correria(BaseHTTPRequestHandler):
    pedidos, respostas = [], {}

    def log_message(self, *a):
        pass

    def do_POST(self):
        corpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        rota = self.path.rsplit("/", 1)[-1]
        type(self).pedidos.append((rota, self.headers.get("X-App"), corpo))
        st, d = type(self).respostas.get(rota, (404, {"erro": "Não achei."}))
        dado = json.dumps(d).encode()
        self.send_response(st)
        self.send_header("Content-Length", str(len(dado)))
        self.end_headers()
        self.wfile.write(dado)


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        srv = ThreadingHTTPServer(("127.0.0.1", 0), Correria)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (srv.shutdown(), srv.server_close()))
        self.arq = os.path.join(S.DATA_DIR, "chrome-venda.json")
        self.publica(url=f"http://127.0.0.1:{srv.server_address[1]}")
        for nome, v in (("CHROME_CORRERIA_ARQ", self.arq), ("correria_enabled", lambda: True)):
            p = mock.patch.object(S, nome, v)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(S.CORRERIA, "chave", return_value="chave-de-teste")
        p.start()
        self.addCleanup(p.stop)
        self.store.settings["venda_apps"] = True
        self.addCleanup(self.store.settings.pop, "venda_apps", None)
        Correria.pedidos = []
        Correria.respostas = {
            "ver": (200, {"itens": [{"id": "cronologia|evento|a", "app": "CronologIA", "tipo": "evento", "nome": "Trocar o óleo", "diz": "Manutenção · a cada 6 meses"}, {"nome": "sem id"}, 3], "mudos": ["GerencIA"]}),
            "encerrar": (200, {"feitos": VOLTA, "falhas": []}), "voltar": (200, {"voltaram": 2, "falhas": []})}
        self.it = next(i for i in self.store.data["items"] if not self.store.is_cons(i["room"]))

    def publica(self, **mais):
        self.dado = {"versao": 1, "venda": 1, **getattr(self, "dado", {}), **mais}
        with open(self.arq, "w", encoding="utf-8") as f:
            json.dump(self.dado, f)

    def rotas(self):
        return [r for r, _, _ in Correria.pedidos]


class Ver(Base):
    def test_o_que_era_do_item(self):
        d = S.venda_ver(self.it["id"])
        self.assertEqual(d, {"itens": [{"id": "cronologia|evento|a", "app": "CronologIA", "nome": "Trocar o óleo", "diz": "Manutenção · a cada 6 meses"}], "mudos": ["GerencIA"]})
        self.assertEqual(Correria.pedidos, [("ver", "inventario", {"id": self.it["id"], "nome": self.it["name"], "carro": False, "carros": []})])
        with self.assertRaises(S.ApiError) as cm:
            S.venda_ver("nao-tem")
        self.assertEqual(cm.exception.status, 404)

    def test_o_nome_do_carro_vai_junto(self):
        carro = {"nome": "Solaris", "nomes": ["Solaris 1.0"], "km": 100, "em": "2026-11-01"}
        with mock.patch.object(S, "cronologia_info", return_value={"carros": [carro, {"nome": "Aurora 2.0"}, 3]}):
            self.assertEqual(S._venda_corpo({"id": "x", "name": "Solaris 1.0", "cat": "veiculos"}), {"id": "x", "nome": "Solaris 1.0", "carro": True, "carros": ["Solaris"]})
            self.assertEqual(S._venda_corpo({"id": "x", "name": "Solaris", "cat": "imoveis"})["carros"], [])

    def test_desligada_ou_com_um_correria_de_antes(self):
        for liga in (lambda: self.store.settings.update(venda_apps=False), lambda: (self.store.settings.update(venda_apps=True), self.publica(venda=0))):
            liga()
            self.assertFalse(S.venda_on())
            with self.assertRaisesRegex(S.ApiError, "Vendeu"):
                S.venda_ver(self.it["id"])
        os.remove(self.arq)
        self.assertFalse(S.venda_tem())
        self.assertEqual(self.rotas(), [])


class Parar(Base):
    def test_vende_para_e_desfaz(self):
        r = S.vender(self.it["id"], 100, None, "Ana", parar=["cronologia|evento|a", "gerencia|fixo|r-seg", 3, ""])
        self.assertEqual((r["parou"], r["erro_parar"], r["sold"]["soldParou"]), (2, "", VOLTA))
        self.assertEqual(Correria.pedidos[-1][2]["ids"], ["cronologia|evento|a", "gerencia|fixo|r-seg"])
        self.assertEqual(r["rev"], self.store.data["rev"])
        d = S.desvender(self.it["id"])
        self.assertEqual((d["voltaram"], d["erro_voltar"], d["item"]["id"]), (2, "", self.it["id"]))
        self.assertNotIn("soldParou", d["item"])
        self.assertEqual(Correria.pedidos[-1], ("voltar", "inventario", {"feitos": VOLTA}))

    def test_sem_escolher_nada_o_correria_nem_e_chamado(self):
        for parar in (None, [], "x", [""]):
            r = S.vender(self.it["id"], 100, None, "Ana", parar=parar)
            self.assertEqual((r["parou"], r["erro_parar"]), (0, ""))
            self.assertEqual(S.desvender(self.it["id"])["voltaram"], 0)
        self.assertEqual(self.rotas(), [])

    def test_o_que_nao_deu(self):
        falha = {"app": "GerencIA", "nome": "Seguro", "erro": "o GerencIA não respondeu"}
        Correria.respostas["encerrar"] = (200, {"feitos": [{**VOLTA[0], "volta": ""}], "falhas": [falha, {"app": "CronologIA", "nome": "", "erro": "não está mais lá."}]})
        r = S.vender(self.it["id"], 100, None, "Ana", parar=["a"])
        self.assertEqual((r["parou"], r["erro_parar"]), (1, "Seguro (o GerencIA não respondeu), um do CronologIA (não está mais lá)"))
        self.assertNotIn("soldParou", r["sold"], "o que não tem volta não se promete")
        self.assertTrue(self.store.sold_item(self.it["id"]), "vendido do mesmo jeito")
        Correria.respostas["encerrar"] = (503, {"erro": "Sem resposta."})
        self.assertEqual(S.venda_parar(self.it["id"], ["a"])["erro_parar"], "Sem resposta.")
        with mock.patch.object(S, "correria_chrome_chamar", side_effect=S.ApiError(504, "x")):
            self.assertIn("Confira nos outros módulos", S.venda_parar(self.it["id"], ["a"])["erro_parar"])
            self.assertIn("o que voltou", S._venda_volta(VOLTA)["erro_voltar"])
        self.store.settings["venda_apps"] = False
        self.assertIn("não está ligado", S.venda_parar(self.it["id"], ["a"])["erro_parar"])
        with self.assertRaises(S.ApiError):
            S.venda_parar("nao-tem", ["a"])

    def test_o_desfazer_diz_o_que_nao_voltou(self):
        S.vender(self.it["id"], 100, None, "Ana", parar=["a"])
        Correria.respostas["voltar"] = (200, {"voltaram": 1, "falhas": [{"app": "CronologIA", "nome": "Trocar o óleo", "erro": "o CronologIA não respondeu"}]})
        d = S.desvender(self.it["id"])
        self.assertEqual((d["voltaram"], d["erro_voltar"]), (1, "Trocar o óleo (o CronologIA não respondeu)"))
        self.assertTrue(self.store.item(self.it["id"]))

    def test_a_venda_desfeita_enquanto_parava(self):
        S.vender(self.it["id"], 100, None, "Ana")

        def no_meio(*a, **k):
            self.store.unsell_item(self.it["id"])
            return {"feitos": VOLTA}
        with mock.patch.object(S, "correria_chrome_chamar", side_effect=no_meio):
            self.assertEqual(S.venda_parar(self.it["id"], ["a"])["parou"], 2)
        self.assertNotIn("soldParou", self.store.item(self.it["id"]))


class Pedido:
    def __init__(self, corpo=None):
        self.corpo, self.saiu = corpo, None

    def read_body(self):
        return self.corpo

    def user(self):
        return "Ana"

    def send_json(self, d):
        self.saiu = d


class Rotas(Base):
    def vai(self, fn, corpo=None, iid=None):
        h = Pedido(corpo)
        fn(h, iid or self.it["id"], {})
        return h.saiu

    def test_vender_parar_depois_e_voltar_so_os_ultimos(self):
        self.assertEqual(self.vai(S.r_venda_ver)["mudos"], ["GerencIA"])
        self.assertEqual(self.vai(S.r_item_sell, {"value": 10, "parar": ["a"]})["parou"], 2)
        r = self.vai(S.r_sold_parar, {"ids": ["b"]})
        self.assertEqual((r["parou"], len(r["sold"]["soldParou"])), (2, 4))
        r = self.vai(S.r_sold_parar, {"voltar": 1})
        self.assertEqual((len(r["sold"]["soldParou"]), Correria.pedidos[-1][2]), (3, {"feitos": VOLTA[1:]}))
        self.assertEqual(self.vai(S.r_venda_ver)["itens"][0]["app"], "CronologIA", "vale para um vendido")
        self.assertEqual(self.vai(S.r_sold_restore)["voltaram"], 2)
        with self.assertRaises(S.ApiError):
            self.vai(S.r_sold_parar, {"voltar": 1})

    def test_pelas_ias(self):
        self.assertIn("vendeu_o_resto_vai_junto", json.loads(F.chamar("opcoes", {}, ANA, "Claude")))
        F.chamar("mudar_opcoes", {"vendeu_o_resto_vai_junto": True}, ANA, "Claude")
        self.assertIs(self.store.settings["venda_apps"], True)
        for voltaram, falhas, diz in ((1, [], "voltou 1 coisa"), (2, [], "voltaram 2 coisas"), (0, [{"app": "GerencIA", "nome": "Seguro", "erro": "não deu tempo"}], "Não voltou: Seguro (não deu tempo).")):
            S.vender(self.it["id"], 100, None, "Ana", parar=["a"])
            Correria.respostas["voltar"] = (200, {"voltaram": voltaram, "falhas": falhas})
            self.assertIn(diz, F.chamar("desfazer_venda", {"id": self.it["id"]}, ANA, "Claude"))
