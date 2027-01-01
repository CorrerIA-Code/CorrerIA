"""A garantia que o cartão dá a mais, com os cartões que o GerencIA publica. Tudo inventado."""
import json
import os
import tempfile
import unittest
from datetime import date, timedelta
import unittest.mock as mock

from _boot import UnitBase, server as S

from services import card_warranty as K
from services import repair_or_replace as C
from ai import tools_inventaria as F
from services import charts_inventaria as G
from assistant import definitions_inventaria as definitions  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

TODAY = date(2026, 12, 27)
iso = lambda n: (TODAY + timedelta(days=n)).isoformat()  # noqa: E731
BLUE = {"id": "k-azul", "nome": "Banco Azul · Ana", "nivel": "Black", "meses": 12}
GREEN = {"id": "k-verde", "nome": "Banco Verde · Beto", "nivel": "", "meses": 24}
A = {"id": "k-azul", "nome": "Banco Azul · Ana · Black", "meses": 12}


class Accounts(unittest.TestCase):
    def test_os_cartoes_do_gerencia(self):
        self.assertEqual(K.card_list([BLUE, GREEN, {**BLUE, "meses": 6}]), [{**A, "meses": 6}, {"id": "k-verde", "nome": "Banco Verde · Beto", "meses": 24}])
        for bad in (None, "x", {"a": 1}, [None, 3, {}], [{"id": 5, "nome": "A", "meses": 12}], [{"id": "a b", "nome": "A", "meses": 12}],
                     [{"id": "k", "nome": " ", "meses": 12}], [{"id": "k", "nome": "A", "meses": True}], [{"id": "k", "nome": "A", "meses": 0}], [{"id": "k", "nome": "A", "meses": 700}]):
            self.assertEqual(K.card_list(bad), [])

    def test_ate_quando_vai(self):
        for war, c, bought, until in (
                ("2027-03-10", {**A, "em": "2026-03-10"}, "", "2028-03-10"),    # 1 ano de fábrica: mais 1
                ("2027-03-10", {**A, "em": "2025-03-10"}, "", "2028-03-10"),    # 2 anos: só mais 1, o limite do cartão
                ("2026-06-10", {**A, "em": "2026-03-10"}, "", "2026-09-10"),    # 3 meses: mais 3
                ("2027-03-10", {**A, "meses": 24, "em": "2024-03-10"}, "", "2029-03-10"),
                ("2027-03-10", A, "2026-09-10", "2027-09-10"),                    # o dia que a nota diz
                ("2027-03-10", A, "", "2028-03-10"),                              # sem o dia: a comum, de 1 ano
                ("2027-01-31", {**A, "em": "2026-12-31"}, "", "2027-02-28"),    # o último dia do mês
                ("2026-03-10", {**A, "em": "2026-03-10"}, "", ""), ("", A, "", ""), ("2027-03-10", {}, "", ""), ("x", A, "", "")):
            self.assertEqual(K.until(war, c, bought), until, (war, c, bought))

    def test_o_que_o_item_guarda(self):
        has = K.card_list([BLUE])
        self.assertEqual(K.clean("k-azul", has, None, TODAY), A)
        self.assertEqual(K.clean({"id": "k-azul", "em": "2026-12-20", "nome": "Outro nome", "meses": 99}, has, None, TODAY), {**A, "em": "2026-12-20"})
        before = {**A, "em": "2026-12-20", "bilhete": "2026-12-21", "ate": "2028-12-20"}
        self.assertEqual(K.clean({"id": "k-azul"}, has, before, TODAY), {**A, "em": "2026-12-20", "bilhete": "2026-12-21"})
        self.assertEqual(K.clean({"id": "k-azul", "em": "", "bilhete": False}, has, before, TODAY), A)
        self.assertEqual(K.clean({"id": "k-azul", "bilhete": True}, [], before, TODAY)["bilhete"], "2026-12-27")  # saiu do GerencIA: continua
        for empty in ("", None, {}, {"id": ""}, 3):
            self.assertEqual(K.clean(empty, has, before, TODAY), {})
        for at in ("2026-12-27", "2026-12-28"):  # hoje, e um dia de folga para o relógio do celular
            self.assertEqual(K.clean({"id": "k-azul", "em": at}, has, None, TODAY), {**A, "em": at})
        for bad in ("k-outro", {"id": "k-azul", "em": "2026-12-29"}, {"id": "k-azul", "em": "2027-01-30"}, {"id": "k-azul", "em": "ontem"}, {"id": "k-azul", "em": "1999-01-01"}):
            with self.assertRaises(ValueError):
                K.clean(bad, has, None, TODAY)
        self.assertEqual(K.clean({**A, "bilhete": "2026-12-01"}, None, None, TODAY), {**A, "bilhete": "2026-12-01"})  # o Desfazer
        with self.assertRaises(ValueError):
            K.clean({"id": "k-azul", "nome": ""}, None, None, TODAY)

    def test_o_palpite_do_conserto(self):
        r = C.guess(300, {"garantia": {"ate": "2028-03-10", "dias": 439, "cartao": True}})
        self.assertEqual((r["acao"], r["titulo"]), ("garantia", "acionar a garantia do cartão"))
        self.assertIn("10/03/2028", r["motivo"])

    def test_o_cartao_novo_numa_ordem_guardada(self):
        stale = [x for x in G.NOW_CARDS if x != "bilhetes"][::-1]
        new_one = G.order_now(stale)
        self.assertEqual(new_one[new_one.index("novas") + 1], "bilhetes")
        self.assertEqual(sorted(new_one), sorted(G.NOW_CARDS))


class InServer(UnitBase):
    def setUp(self):
        super().setUp()
        self.file = os.path.join(tempfile.mkdtemp(prefix="inv-ger-"), "integracao.json")
        for target, v in (("news_today", lambda: TODAY), ("GERENCIA_FILE", self.file), ("_ger", {"mtime": None, "taxas": None, "cartoes": None})):
            p = mock.patch.object(S, target, v)
            p.start()
            self.addCleanup(p.stop)
        self.store.settings.update(garantia=True, garantia_cartao=True, bens=True)
        self.publishes([BLUE, GREEN])

    def publishes(self, card_list=None, **k):
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump({"app": "GerencIA", **({"cartoes_garantia": card_list} if card_list is not None else {}), **k}, f)
        S._ger["mtime"] = None

    def new_entry(self, **k):
        return self.store.create_items([{"name": "Cafeteira Aurora", "room": "sala", "cat": "utilidades", "qty": "1", **k}], "Ana")[0]

    def uses(self, name, **a):
        return F.call_fn(name, a, "Ana")

    def test_o_que_o_gerencia_publica(self):
        self.assertEqual([c["id"] for c in S.gerencia_cards()], ["k-azul", "k-verde"])
        self.publishes([])
        self.assertEqual(S.gerencia_cards(), [])
        self.publishes(depreciacao={"veiculos": 10})  # um GerencIA de antes da 1.218.0
        self.assertIsNone(S.gerencia_cards())
        os.remove(self.file)
        self.assertIsNone(S.gerencia_cards())

    def test_so_com_o_bilhete_a_garantia_vai_ate_a_do_cartao(self):
        it = self.new_entry(warranty="2027-03-10", card={"id": "k-azul", "em": "2026-03-10"})
        self.assertEqual(it["card"], {**A, "em": "2026-03-10", "ate": "2028-03-10"})
        self.assertEqual((S.warranty_until(it), S.ticket_missing(it), S.warranty_days(it, TODAY)), ("2027-03-10", True, 73))
        self.assertEqual([S.ticket_missing(it, date(2027, 3, d)) for d in (10, 11)], [True, False], "no último dia da do fabricante ainda dá para emitir")
        it = self.store.update_item(it["id"], {"card": {"id": "k-azul", "bilhete": True}}, "Ana")
        self.assertEqual((S.warranty_until(it), S.ticket_missing(it), it["card"]["bilhete"], it["card"]["em"]), ("2028-03-10", False, "2026-12-27", "2026-03-10"))
        self.assertEqual(it["warranty"], "2027-03-10")  # a do fabricante fica como foi escrita
        self.store.settings["garantia_cartao"] = False
        self.assertEqual((S.warranty_until(it), S.card_of(it)), ("2027-03-10", {}))
        self.assertEqual(self.store.update_item(it["id"], {"name": "Cafeteira"}, "Ana")["card"]["bilhete"], "2026-12-27")  # desligada, o gravado fica
        self.store.settings.update(garantia_cartao=True, garantia=False)
        self.assertEqual(S.card_of(it), {})

    def test_a_conta_segue_a_garantia(self):
        it = self.new_entry(card="k-azul")
        self.assertNotIn("ate", it["card"])  # sem a do fabricante, nada a somar
        self.assertFalse(S.ticket_missing(it))
        it = self.store.update_item(it["id"], {"warranty": "2027-06-27"}, "Ana")
        self.assertEqual(it["card"]["ate"], "2028-06-27")
        it = self.store.update_item(it["id"], {"arrived": "2026-12-27"}, "Ana")  # chegou hoje: a de fábrica é de 6 meses
        self.assertEqual(it["card"]["ate"], "2027-12-27")
        self.store.update_items([{"id": it["id"], "warranty": "2027-12-27"}], "Ana")
        self.assertEqual(self.store.item(it["id"])["card"]["ate"], "2028-12-27")
        it = self.store.update_item(it["id"], {"warranty": ""}, "Ana")
        self.assertNotIn("ate", it["card"])
        self.assertNotIn("card", self.store.update_item(it["id"], {"card": ""}, "Ana"))
        with self.assertRaises(S.ApiError) as e:
            self.store.update_item(it["id"], {"card": {"id": "k-nada"}}, "Ana")
        self.assertEqual(e.exception.status, 400)

    def test_um_consumivel_nao_tem(self):
        self.store.settings["consumiveis"] = True
        cons = self.store.create_room({"kind": "consumiveis"})["id"]
        self.assertNotIn("card", self.store.create_items([{"name": "Detergente", "room": cons, "card": "k-azul"}], "Ana")[0])
        it = self.new_entry(warranty="2027-03-10", card="k-azul")
        self.assertNotIn("card", self.store.update_item(it["id"], {"room": cons}, "Ana"))

    def test_o_sensor_e_o_aviso_usam_a_data_que_vale(self):
        without, with_ = self.new_entry(warranty=iso(10), card="k-azul"), self.new_entry(name="TV Boreal", warranty=iso(12), card="k-azul")
        self.store.update_item(with_["id"], {"card": {"id": "k-azul", "bilhete": True}}, "Ana")
        self.assertEqual([(i["id"], i["warranty"]) for _, i in S.warranties_logo(TODAY)], [(without["id"], iso(10))])
        self.assertEqual(self.store.item(with_["id"])["warranty"], iso(12))
        g = S.charts_ctx()["garantias"]
        self.assertEqual((len(g["linhas"]), g["total"]), (1, 2))
        self.assertEqual(S.return_due_date({"arrived": iso(-100), "warranty": iso(12)}, TODAY)[0], "defeito")  # o prazo da lei segue a do fabricante

    def test_o_conserto_pela_garantia_do_cartao(self):
        it = self.new_entry(warranty=iso(-30), card={"id": "k-azul", "em": iso(-395)})
        self.assertIsNone(S.repair_of(it["id"], 100)["palpite"])
        self.store.update_item(it["id"], {"card": {"id": "k-azul", "bilhete": iso(-60)}}, "Ana")
        r = S.repair_of(it["id"], 100)
        self.assertEqual((r["garantia"]["cartao"], r["palpite"]["titulo"]), (True, "acionar a garantia do cartão"))

    def test_juntar_importar_e_apagar(self):
        a, b = self.new_entry(warranty="2027-03-10"), self.new_entry(card={"id": "k-verde", "em": "2025-03-10"})
        r = self.store.join_items(a["id"], [a["id"], b["id"]], "Ana")
        self.assertEqual((r["item"]["card"]["id"], r["item"]["card"]["ate"]), ("k-verde", "2029-03-10"))
        self.assertIn("o cartão da compra", S.merge_sentence(r["veio"], False))
        self.store.settings["garantia_cartao"] = False
        self.assertNotIn("cartão", S.merge_sentence(r["veio"], False))
        i = {"warranty": "2027-03-10", "card": {**A, "ate": "2099-01-01", "lixo": 1}}
        S._file_card(i)
        self.assertEqual(i["card"], {**A, "ate": "2028-03-10"})
        for bad in ("x", 3, {"id": "k"}, {**A, "em": "nunca"}):
            i = {"card": bad}
            S._file_card(i)
            self.assertNotIn("card", i)

    def test_apagar_e_desfazer(self):
        it = self.new_entry(warranty="2027-03-10", card={"id": "k-azul", "em": "2026-03-10"})
        it = json.loads(json.dumps(self.store.update_item(it["id"], {"card": {"id": "k-azul", "bilhete": True}}, "Ana")))
        self.store.delete_item(it["id"])
        self.publishes([])  # o benefício saiu do GerencIA nesse meio tempo: o que estava gravado volta igual
        back = self.store.create_items([it], "Ana", restore=True)[0]
        self.assertEqual((back["id"], back["card"]), (it["id"], it["card"]))

    def test_a_nota_paga_no_cartao(self):
        note = {"emitente": "Loja Aurora", "data": "20/12/2026", "room": "sala", "itens": [{"nome": "Cafeteira", "destino": "item", "valor": 400}]}
        h = mock.Mock()
        h.user.return_value = "Ana"

        def saves(**ger):
            h.read_body.return_value = {**note, "gerencia": {"ativo": True, "valor": 400, "conta": "k-azul", "cartao": True, **ger}}
            before = {i["id"] for i in self.store.data["items"]}
            with mock.patch.object(S, "_nfce_post_expense", lambda *a, **k: {"gerencia_ok": True}):
                S.r_nfce_save(h, {})
            return next(i for i in self.store.data["items"] if i["id"] not in before)
        self.assertEqual(saves()["card"], {**A, "em": "2026-12-20"})
        for other in ({"cartao": False}, {"conta": "k-sem"}, {"ativo": False}):
            self.assertNotIn("card", saves(**other))
        self.store.settings["garantia_cartao"] = False
        self.assertNotIn("card", saves())

    def test_as_ferramentas(self):
        self.uses("cadastrar_itens", comodo="Sala", itens=[{"nome": "Cafeteira Aurora", "garantia_ate": "2027-03-10", "cartao": "banco azul", "comprado_em": "2026-03-10"}])
        iid = self.store.data["items"][-1]["id"]
        with self.assertRaises(values.ToolError):  # o dia sem dizer o cartão
            self.uses("cadastrar_itens", comodo="Sala", itens=[{"nome": "TV Boreal", "comprado_em": "2026-03-10"}])
        r = json.loads(self.uses("ver_item", id=iid))
        self.assertEqual((r["garantia_ate"], r["garantia_do_cartao"]["ate"], r["garantia_do_cartao"]["bilhete_emitido"], r["garantia_do_cartao"]["fabricante_ate"]),
                         ("2027-03-10", "2028-03-10", False, "2027-03-10"))
        self.assertIn("antes que dê defeito", r["garantia_do_cartao"]["aviso"])
        now = [x for x in json.loads(self.uses("agora"))["linhas"] if x["texto"] == "Cafeteira Aurora"]
        self.assertEqual([x["detalhe"] for x in now], ["emitir o bilhete da garantia do cartão até 10/03/2027"])
        self.assertIn("com o bilhete emitido", self.uses("editar_item", id=iid, bilhete_emitido=True))
        r = json.loads(self.uses("ver_item", id=iid))
        self.assertEqual((r["garantia_ate"], r["garantia_do_cartao"]["bilhete_emitido"], "aviso" in r["garantia_do_cartao"]), ("2028-03-10", True, False))
        self.assertIn("Nada mudou", self.uses("editar_item", id=iid, bilhete_emitido=True))
        self.assertEqual([x for x in json.loads(self.uses("agora"))["linhas"] if x["texto"] == "Cafeteira Aurora"], [])
        self.assertIn("→ (sem)", self.uses("editar_item", id=iid, cartao=""))
        for a in ({"cartao": "Banco Roxo"}, {"cartao": "banco"}, {"bilhete_emitido": True}, {"comprado_em": "2026-01-01"}, {"cartao": "Banco Azul", "bilhete_emitido": "sim"}, {"cartao": "Banco Azul", "comprado_em": "2030-01-01"}):
            with self.assertRaises(values.ToolError, msg=a):
                self.uses("editar_item", id=iid, **a)
        self.uses("mudar_opcoes", garantia_do_cartao=False)
        self.assertIs(json.loads(self.uses("opcoes"))["garantia_do_cartao"], False)
        self.assertNotIn("bilhete_emitido", next(f for f in definitions.item_list(only_enabled=True) if f["nome"] == "editar_item")["entrada"]["properties"])
        with self.assertRaises(values.ToolError):
            self.uses("editar_item", id=iid, cartao="Banco Azul")
        self.uses("mudar_opcoes", garantia_do_cartao=True)
        self.assertIn("bilhete_emitido", next(f for f in definitions.item_list(only_enabled=True) if f["nome"] == "editar_item")["entrada"]["properties"])
        self.assertIn("bilhete", next(f for f in definitions.item_list(only_enabled=True) if f["nome"] == "agora")["descricao"])


if __name__ == "__main__":
    unittest.main()
