"""O À venda de um item, vender (o item sai do inventário e fica nos Vendidos), desfazer, o recebimento no GerencIA (um GerencIA de mentira) e as
ferramentas do CorrerIA. A casa é a de teste; os valores são inventados."""
import json
import os
import threading
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

from _boot import UnitBase, server as S

from ai import tools_inventaria as F
from assistant import definitions_inventaria as definitions  # noqa: E402
from assistant import overview  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

ANA = {"id": "person.ana", "nome": "Ana"}


class Gerencia(BaseHTTPRequestHandler):
    requests, status = [], 200

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        type(self).requests.append((self.path, self.headers.get("Authorization"), body))
        st = type(self).status
        datum = json.dumps({"ok": True, "id": "l-1", "rev": 2} if st == 200 else {"erro": "Coloque o valor."} if st == 400 else {}).encode()
        self.send_response(st)
        self.send_header("Content-Length", str(len(datum)))
        self.end_headers()
        self.wfile.write(datum)


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.it = next(i for i in self.store.data["items"] if not self.store.is_cons(i["room"]))
        Gerencia.requests, Gerencia.status = [], 200

    def gerencia(self, **more):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), Gerencia)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (srv.shutdown(), srv.server_close()))
        file = os.path.join(S.DATA_DIR, "gerencia-integracao.json")
        with open(file, "w", encoding="utf-8") as f:
            json.dump({"app": "gerencia", "url": f"http://127.0.0.1:{srv.server_address[1]}", "chave": "segredo-de-teste",
                       "recebimentos": "/api/integracao/nova", **more}, f)
        p = mock.patch.object(S, "GERENCIA_FILE", file)
        p.start()
        self.addCleanup(p.stop)

    def call_fn(self, name, args=None):
        return F.call_fn(name, args or {}, ANA, "Claude")

    def error(self, name, args, part):
        with self.assertRaises(values.ToolError) as cm:
            self.call_fn(name, args)
        self.assertIn(part, str(cm.exception))


class TheSale(Base):
    def test_por_tirar_e_o_que_fica_guardado(self):
        it = self.store.update_item(self.it["id"], {"sale": {"price": "1.200,50", "note": "  Com a caixa  "}}, "Ana")
        self.assertEqual((it["sale"]["price"], it["sale"]["note"], bool(it["sale"]["at"])), (1200.5, "Com a caixa", True))
        since = it["sale"]["at"]
        it = self.store.update_item(self.it["id"], {"sale": {"price": 900}}, "Ana")
        self.assertEqual((it["sale"]["price"], it["sale"]["note"], it["sale"]["at"]), (900, "Com a caixa", since), "mudar o preço não muda o resto")
        it = self.store.update_item(self.it["id"], {"sale": {"price": "", "note": ""}}, "Ana")
        self.assertEqual(set(it["sale"]), {"at"}, "à venda sem preço nem observação")
        it = self.store.update_item(self.it["id"], {"name": it["name"]}, "Ana")
        self.assertIn("sale", it, "editar outra coisa não tira da venda")
        it = self.store.update_item(self.it["id"], {"sale": False}, "Ana")
        self.assertNotIn("sale", it)
        with self.assertRaises(S.ApiError):
            self.store.update_item(self.it["id"], {"sale": {"price": "caro"}}, "Ana")
        self.assertEqual([S.clean_sale(x) for x in (None, False, "", 0)], [None] * 4)

    def test_varios_de_uma_vez_e_um_consumivel_nao(self):
        other_items = [i for i in self.store.data["items"] if not self.store.is_cons(i["room"])][:3]
        self.store.update_items([{"id": i["id"], "sale": True} for i in other_items], "Ana")
        self.assertTrue(all(self.store.item(i["id"]).get("sale") for i in other_items))
        self.store.update_items([{"id": other_items[0]["id"], "sale": False}], "Ana")
        self.assertNotIn("sale", self.store.item(other_items[0]["id"]))
        self.store.settings["consumiveis"] = True
        area = self.store.create_room({"kind": "consumiveis"})
        cons = self.store.create_items([{"room": area["id"], "name": "Creme de exemplo", "sale": True}], "Ana")[0]
        self.assertNotIn("sale", cons)
        self.assertNotIn("sale", self.store.update_item(cons["id"], {"sale": True}, "Ana"))
        self.store.update_items([{"id": cons["id"], "sale": True}], "Ana")
        self.assertNotIn("sale", self.store.item(cons["id"]))
        with self.assertRaises(S.ApiError):
            self.store.sell_item(cons["id"], 10, None, "Ana")
        # um item à venda que vira consumível sai da venda
        self.store.update_items([{"id": other_items[1]["id"], "room": area["id"]}], "Ana")
        self.assertNotIn("sale", self.store.item(other_items[1]["id"]))


class Sell(Base):
    def test_vender_tira_do_inventario_e_desfazer_traz_de_volta(self):
        before, n = dict(self.it), len(self.store.data["items"])
        self.store.update_item(before["id"], {"sale": {"price": 500}}, "Ana")
        r = S.sell(before["id"], "450,00", None, "Ana")
        v = r["sold"]
        self.assertEqual((v["soldValue"], v["soldAt"], v["soldBy"], v["name"], r["recebido"]), (450, "2026-11-04", "Ana", before["name"], False))
        self.assertEqual((v["soldTag"], bool(v["soldRoom"])), (self.store.tag(before), True))
        self.assertIsNone(self.store.item(before["id"]))
        self.assertEqual(len(self.store.data["items"]), n - 1)
        self.assertNotIn(before["id"], [i["id"] for i in S.visible_data()[1]], "fora do patrimônio e dos outros módulos")
        self.assertEqual([i["id"] for i in self.store.public()["sold"]], [before["id"]])
        # um item novo pega o número seguinte, não o do vendido
        new_item = self.store.create_items([{"room": before["room"], "name": "Item novo de exemplo"}], "Ana")[0]
        self.assertGreater(new_item["seq"], before["seq"])
        back_again = self.store.unsell_item(before["id"])
        self.assertEqual((back_again["id"], back_again["seq"], back_again["value"], back_again["sale"]["price"]), (before["id"], before["seq"], before["value"], 500))
        self.assertFalse(any(k.startswith("sold") for k in back_again))
        self.assertEqual(self.store.sold(), [])
        with self.assertRaises(S.ApiError):
            self.store.unsell_item(before["id"])

    def test_erros_da_venda(self):
        for value, day in (("caro", None), (10, "28/11/2026"), (10, "2026-13-40"), (10, "2099-01-01")):
            with self.assertRaises(S.ApiError):
                self.store.sell_item(self.it["id"], value, day, "Ana")
        with self.assertRaises(S.ApiError):
            self.store.sell_item("nao-existe", 10, None, "Ana")
        self.assertIsNotNone(self.store.item(self.it["id"]))
        v = self.store.sell_item(self.it["id"], 0, "2026-10-30", None)
        self.assertEqual((v["soldValue"], v["soldAt"]), (0, "2026-10-30"))
        self.assertNotIn("soldBy", v)
        with self.assertRaises(S.ApiError):
            self.store.delete_sold("nao-existe")
        with self.assertRaises(S.ApiError):
            self.store.mark_received("nao-existe", "gerencia")
        self.assertEqual(self.store.delete_sold(v["id"])["id"], v["id"])
        self.assertEqual(self.store.sold(), [])

    def test_o_dia_da_venda_ate_hoje_com_um_de_folga(self):
        """O dia é o do celular de quem vende: o de hoje e o de amanhã valem (o fuso); depois disso, é o futuro."""
        with mock.patch.object(S, "news_today", lambda: date(2040, 1, 15)):
            for day, stays in (("", "2040-01-15"), ("2040-01-15", "2040-01-15"), ("2040-01-16", "2040-01-16")):
                with self.subTest(day=day):
                    self.assertEqual(self.store.sell_item(self.it["id"], 10, day, "Ana")["soldAt"], stays)
                    self.store.unsell_item(self.it["id"])
            self.assertApiError(400, self.store.sell_item, self.it["id"], 10, "2040-01-17", "Ana", msg_part="futuro")
        self.assertIsNotNone(self.item(self.it["id"]))

    def test_desfazer_sem_o_comodo_ou_com_o_numero_ocupado(self):
        a = self.it
        other = self.store.create_items([{"room": a["room"], "name": "Vizinho de exemplo"}], "Ana")[0]
        self.store.sell_item(other["id"], 10, None, "Ana")
        # o número do vendido foi dado a outro: ao voltar, ganha o próximo
        self.store.data["items"].append(dict(a, id="clone-de-teste", seq=other["seq"]))
        back_again = self.store.unsell_item(other["id"])
        self.assertNotEqual(back_again["seq"], other["seq"])
        self.store.sell_item(back_again["id"], 10, None, "Ana")
        self.store.data["sold"][0]["room"] = "comodo-que-sumiu"
        with self.assertRaises(S.ApiError) as cm:
            self.store.unsell_item(back_again["id"])
        self.assertIn("cômodo", cm.exception.msg)

    def test_os_vendidos_no_arquivo_e_no_comecar_do_zero(self):
        self.store.sell_item(self.it["id"], 99, None, "Ana")
        d = S.Store.check_inventory(json.loads(json.dumps(self.store.data)))
        self.assertEqual([i["id"] for i in d["sold"]], [self.it["id"]])
        d["sold"] += ["x", {"id": "sem-data", "name": "Sem data"}, dict(d["sold"][0])]
        self.assertEqual(len(S.Store.check_inventory(d)["sold"]), 1, "só o que parece um vendido, sem repetir")
        d["sold"] = "x"
        self.assertNotIn("sold", S.Store.check_inventory(d))
        self.assertEqual(len(S.clean_sold([{"id": f"v{i}", "name": "x", "soldAt": "2026-11-01"} for i in range(2000)])), 2000, "nenhum sai")

    def test_o_vendido_mais_velho_fica(self):
        first = self.store.sell_item(self.it["id"], 99, "2020-03-01", "Ana")
        self.store.data["sold"] += [{"id": f"v{i}", "name": f"Livro {i}", "soldValue": 5, "soldAt": "2025-01-01", "soldTs": "2025-01-01"} for i in range(1500)]
        other = self.store.create_items([{"name": "Bicicleta azul", "room": self.it["room"]}], "Ana")[0]
        self.store.sell_item(other["id"], 300, None, "Ana")
        self.assertEqual((len(self.store.sold()), self.store.sold()[0]["id"], self.store.sold()[0]["soldValue"]), (1502, first["id"], 99.0), "o valor e o dia da venda antiga, para o imposto")
        with mock.patch.object(S.store, "STORE", self.store):
            seen, more = [], {}
            while True:
                r = json.loads(S.sales._sales(more))
                seen += [v["id"] for v in r["vendidos"]]
                if "proximo" not in r:
                    break
                more = {"a_partir_de": r["proximo"]}
            self.assertEqual((len(seen), len(set(seen))), (1502, 1502), "todos, uma parte de cada vez")
            found = json.loads(S.sales._sales({"procurar": first["name"]}))
        self.assertEqual((found["total_vendidos"], [v["id"] for v in found["vendidos"]]), (1502, [first["id"]]))


class Receipt(Base):
    def test_sem_o_gerencia(self):
        self.assertIsNone(S.gerencia_receives())
        r = S.sell(self.it["id"], 300, None, "Ana", receive=True)
        self.assertEqual((r["recebido"], "GerencIA não está compartilhando" in r["erro_gerencia"]), (False, True))
        self.assertIsNotNone(self.store.sold_item(self.it["id"]), "a venda vale mesmo sem o recebimento")

    def test_lanca_no_gerencia(self):
        self.gerencia()
        self.assertIsNotNone(S.gerencia_receives())
        r = S.sell(self.it["id"], 300, "2026-11-02", "Ana", receive=True)
        self.assertEqual((r["recebido"], r["erro_gerencia"], r["sold"]["soldReceived"]), (True, "", "gerencia"))
        full_path, auth, body = Gerencia.requests[-1]
        self.assertEqual((full_path, auth), ("/api/integracao/nova", "Bearer segredo-de-teste"))
        self.assertEqual(body, {"tipo": "receita", "descricao": "Venda: " + self.it["name"], "valor": 300, "vencimento": "2026-11-02", "pago": True, "obs": "Pelo InventarIA"})

    def test_o_gerencia_recusa_ou_some(self):
        self.gerencia()
        for st, part in ((400, "Coloque o valor."), (401, "ligue de novo"), (500, "respondeu 500")):
            Gerencia.status = st
            it = next(i for i in self.store.data["items"] if not self.store.is_cons(i["room"]))
            r = S.sell(it["id"], 50, None, "Ana", receive=True)
            self.assertIn(part, r["erro_gerencia"], st)
            self.assertNotIn("soldReceived", self.store.sold_item(it["id"]))
        v = self.store.sold()[0]
        with self.assertRaises(S.ApiError) as cm:
            S.gerencia_receive(dict(v, soldValue=0))
        self.assertIn("Sem o valor", cm.exception.msg)
        with mock.patch.object(S, "GERENCIA_FILE", os.path.join(S.DATA_DIR, "nao-existe.json")):
            self.assertIsNone(S.gerencia_receives())
        file = os.path.join(S.DATA_DIR, "g2.json")
        for content in ("{", json.dumps({"url": "http://127.0.0.1:9", "chave": "k"}), json.dumps([1])):
            with open(file, "w") as f:
                f.write(content)
            with mock.patch.object(S, "GERENCIA_FILE", file):
                self.assertIsNone(S.gerencia_receives(), content)
        with open(file, "w") as f:
            json.dump({"url": "", "ip_url": "http://127.0.0.1:9", "chave": "k", "recebimentos": "/api/integracao/nova"}, f)
        with mock.patch.object(S, "GERENCIA_FILE", file), self.assertRaises(S.ApiError) as cm:
            S.gerencia_receive(v)
        self.assertIn("não respondeu", cm.exception.msg)


class Tools(Base):
    def test_por_a_venda_buscar_e_vendas(self):
        self.assertIn("À venda: ", self.call_fn("por_a_venda", {"ids": [self.it["id"]], "preco": 800, "observacao": "Com a nota"}))
        self.assertIn("pedindo R$ 800,00", self.call_fn("por_a_venda", {"ids": [self.store.tag(self.it)], "preco": 800}))
        findings = json.loads(self.call_fn("buscar_itens", {"a_venda": True}))
        row = findings["itens"][0] if "itens" in findings else findings[0]
        self.assertEqual((row["id"], row["a_venda"], row["preco_pedido"], row["observacao_da_venda"]), (self.it["id"], True, 800.0, "Com a nota"))
        other_items = [i["id"] for i in self.store.data["items"] if not self.store.is_cons(i["room"]) and i["id"] != self.it["id"]][:2]
        self.assertIn("2 itens à venda", self.call_fn("por_a_venda", {"ids": other_items}))
        self.error("por_a_venda", {"ids": other_items, "preco": 10}, "um item só")
        v = json.loads(self.call_fn("vendas"))
        self.assertEqual((v["total_a_venda"], v["soma_pedida"], v["total_vendidos"], v["gerencia_recebe"]), (3, 800.0, 0, False))
        self.assertIn("Fora da venda", self.call_fn("por_a_venda", {"ids": other_items, "tirar": True}))
        self.error("por_a_venda", {"ids": other_items, "tirar": True}, "não está à venda")
        self.store.settings["consumiveis"] = True
        area = self.store.create_room({"kind": "consumiveis"})
        cons = self.store.create_items([{"room": area["id"], "name": "Creme de exemplo"}], "Ana")[0]
        self.error("por_a_venda", {"ids": [cons["id"]]}, "consumível")

    def test_por_a_venda_sem_o_preco_vai_pelo_valor(self):
        # Como a janela da tela
        tv = self.store.update_item(self.it["id"], {"value": 412.37}, "Ana")
        r = self.call_fn("por_a_venda", {"ids": [tv["id"]], "observacao": "Com a nota"})
        self.assertIn("pedindo R$ 412,37", r, "a resposta diz o preço")
        self.assertEqual((self.store.item(tv["id"])["sale"]["price"], self.store.item(tv["id"])["sale"]["note"]), (412.37, "Com a nota"))
        # já à venda, com outro preço: mudar só a observação não troca o preço pelo valor
        self.call_fn("por_a_venda", {"ids": [tv["id"]], "preco": 300})
        self.call_fn("por_a_venda", {"ids": [tv["id"]], "observacao": "Sem a caixa"})
        self.assertEqual((self.store.item(tv["id"])["sale"]["price"], self.store.item(tv["id"])["sale"]["note"]), (300, "Sem a caixa"))
        # o preço 0 pedido de propósito: sem preço
        self.call_fn("por_a_venda", {"ids": [tv["id"]], "tirar": True})
        self.call_fn("por_a_venda", {"ids": [tv["id"]], "preco": 0})
        self.assertNotIn("price", self.store.item(tv["id"])["sale"])
        # sem valor: sem preço, como hoje
        without = self.store.update_item(next(i for i in self.store.data["items"] if not self.store.is_cons(i["room"]) and i["id"] != tv["id"])["id"], {"value": 0}, "Ana")
        self.assertNotIn("pedindo", self.call_fn("por_a_venda", {"ids": [without["id"]]}))
        self.assertNotIn("price", self.store.item(without["id"])["sale"])

    def test_por_a_venda_sem_o_preco_com_o_valor_de_hoje(self):
        # com o Valor de hoje ligado (a depreciação do GerencIA), o valor de hoje, o mesmo da janela
        tv = self.store.update_item(self.it["id"], {"value": 1000}, "Ana")
        tv["valueAt"] = (date.today() - timedelta(days=365)).isoformat()  # o valor informado há um ano (a data fixa venceu em 12/2026)
        S._ger.update(mtime=None, taxas=None)
        self.gerencia(depreciacao={tv["cat"]: 20})
        self.store.settings["deprec"] = True
        today = values._v(tv, overview._rates())
        self.assertTrue(780 < today < 820, f"um ano com 20% ao ano ({today})")
        self.assertIn(f"pedindo R$ {today:.2f}".replace(".", ","), self.call_fn("por_a_venda", {"ids": [tv["id"]]}))
        self.assertEqual(self.store.item(tv["id"])["sale"]["price"], today)

    def test_marcar_vendido_e_desfazer(self):
        self.gerencia()
        self.error("marcar_vendido", {"id": "nao-existe", "valor": 10}, "")
        r = self.call_fn("marcar_vendido", {"id": self.it["id"], "valor": 650.5, "receber_no_gerencia": True})
        self.assertIn(f"Vendido: {self.it['name']} por R$ 650,50, em 04/11/2026.", r)
        self.assertIn("O recebimento foi lançado no GerencIA.", r)
        v = json.loads(self.call_fn("vendas"))
        self.assertEqual((v["total_vendidos"], v["soma_vendida"], v["vendidos"][0]["recebimento_no_gerencia"], v["gerencia_recebe"]), (1, 650.5, True, True))
        back_again = self.call_fn("desfazer_venda", {"id": self.it["name"].upper()})
        self.assertIn("De volta ao inventário", back_again)
        self.assertIn("continua lá", back_again)
        self.error("desfazer_venda", {"id": self.it["id"]}, "não está nos vendidos")
        # sem pedir o recebimento, a resposta lembra que dá para lançar depois; com o GerencIA recusando, diz por quê. O ponto do nome fica (só o do
        # valor vira vírgula: saía «12,000 BTUs»)
        self.store.update_item(self.it["id"], {"name": "Ar 12.000 BTUs"}, "Ana")
        r = self.call_fn("marcar_vendido", {"id": self.it["id"], "valor": 10})
        self.assertIn("dá para lançar na tela Vendas", r)
        self.assertIn("Vendido: Ar 12.000 BTUs por R$ 10,00, em ", r)
        self.call_fn("desfazer_venda", {"id": self.it["id"]})
        Gerencia.status = 400
        self.assertIn("não foi para o GerencIA: Coloque o valor.", self.call_fn("marcar_vendido", {"id": self.it["id"], "valor": 10, "receber_no_gerencia": True}))
        names = [f["nome"] for f in definitions.item_list()]
        i = names.index("por_a_venda")
        self.assertEqual(names[i:i + 3], ["por_a_venda", "marcar_vendido", "desfazer_venda"])
        self.assertFalse(definitions.BY_NAME_MAP["vendas"]["grava"])
