"""IN-R46: a validade e o lote de um consumível: o que é gravado, a data que vale (o Dura até ou a validade, o que vem antes: end_of), o Comprei que
tira os da embalagem antiga e o Desfazer, e onde a data aparece: o Agora, o sensor, os gráficos, a planilha, o que o EconomIA lê e as ferramentas
do CorrerIA. E o /api/ean, o produto de um código de barras lido."""
import csv
import io
import json
import os
import re
import unittest
import zlib
from datetime import date, timedelta
import unittest.mock as mock

from _boot import UnitBase, server as S

from ai import tools_inventaria as F
from services import charts_inventaria as G
from assistant import definitions_inventaria as definitions  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

ANA = {"id": "person.ana", "nome": "Ana"}
TODAY = "2026-12-10"  # uma quinta-feira: a semana vai até o domingo, 13
D = date.fromisoformat(TODAY)
EAN = "7890000000017"


def day(n):
    return (D + timedelta(days=n)).isoformat()


class Request:
    """Um pedido de mentira para chamar as rotas direto."""
    def __init__(self, body=None):
        self.body, self.out, self.status = body or {}, None, None

    def read_body(self):
        return self.body

    def send_json(self, obj, status=200):
        self.out, self.status = obj, status

    def user(self):
        return "Ana"


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings["consumiveis"] = True
        self.area = self.store.create_room({"kind": "consumiveis"})["id"]
        for p in (mock.patch.dict(os.environ, {"INV_HOJE": TODAY}), mock.patch.object(S, "now_iso", lambda: f"{TODAY}T09:00:00-03:00")):
            p.start()
            self.addCleanup(p.stop)

    def new_item(self, item_name="Leite", **more):
        return self.store.create_items([{"room": self.area, "name": item_name, **more}], "Ana")[0]

    def change(self, it, **body):
        return self.store.update_item(it["id"], body, "Ana")

    def json(self, name, args=None):
        return json.loads(F.call_fn(name, args or {}, ANA, "Claude"))

    def error(self, name, args, part):
        with self.assertRaises(values.ToolError) as cm:
            F.call_fn(name, args, ANA, "Claude")
        self.assertIn(part, str(cm.exception))


class Accounts(unittest.TestCase):
    def test_a_data_que_vale_e_a_que_vem_antes(self):
        lasts = {"dur": 30, "durAt": "2026-12-01T08:00:00"}  # até 31/12
        cases = [({}, "", False), (lasts, "2026-12-31", False), ({"validade": "2027-03-01"}, "2027-03-01", True),
                 ({**lasts, "validade": "2027-03-01"}, "2026-12-31", False), ({**lasts, "validade": "2026-12-15"}, "2026-12-15", True),
                 ({**lasts, "validade": "2026-12-31"}, "2026-12-31", False), ({**lasts, "validade": "amanhã"}, "2026-12-31", False), (None, "", False)]
        self.assertEqual([(S.end_of(it), S.by_expiry(it)) for it, _f, _v in cases], [(f, v) for _i, f, v in cases])

    def test_o_que_entra(self):
        self.assertEqual([S.clean_expiry(v) for v in ("2027-12-31", "31/12/2027", "", None)], ["2027-12-31", "2027-12-31", "", ""])
        for bad in ("31/02/2027", "logo", "12/2027"):
            with self.assertRaises(S.ApiError) as cm:
                S.clean_expiry(bad)
            self.assertEqual((cm.exception.status, cm.exception.msg), (400, "Validade: uma data, como 31/12/2027."))
        self.assertEqual(S.clean_batch("  A12  B "), "A12 B")
        with self.assertRaises(S.ApiError):
            S.clean_batch("x" * 201)


class NoItem(Base):
    def test_so_no_consumivel(self):
        it = self.new_item(validade="31/12/2026", lote=" A12 ", dur=30)
        self.assertEqual((it["validade"], it["lote"], it["valAt"]), ("2026-12-31", "A12", f"{TODAY}T09:00:00-03:00"))
        vase = self.store.create_items([{"room": "sala", "name": "Vaso", "validade": "2026-12-31", "lote": "A"}], "Ana")[0]
        self.assertFalse({"validade", "lote", "valAt"} & set(vase), "um item da casa não tem validade")
        self.assertFalse({"validade", "lote", "valAt"} & set(self.change(vase, validade="2026-12-31")))
        without = self.new_item("Sal")
        self.assertFalse({"validade", "lote", "valAt"} & set(without), "sem validade, sem o campo")
        self.assertApiError(400, self.new_item, "Mel", validade="logo", msg_part="Validade: uma data")

    def test_muda_tira_e_sai_dos_consumiveis(self):
        it = self.new_item()
        n = self.change(it, validade="2027-01-05", lote="B7")
        self.assertEqual((n["validade"], n["lote"], n["valAt"][:10]), ("2027-01-05", "B7", TODAY))
        self.store.item(it["id"])["valAt"] = "2026-11-01T08:00:00"
        self.assertEqual(self.change(it, name="Leite integral")["valAt"], "2026-11-01T08:00:00", "nada mudou na embalagem: a data dela fica")
        self.assertNotIn("lote", self.change(it, lote=""))
        self.assertFalse({"validade", "lote", "valAt"} & set(self.change(it, validade="")))
        self.change(it, validade="2027-01-05", lote="B7")
        self.assertFalse({"validade", "lote", "valAt"} & set(self.change(it, room="sala")), "saiu dos consumíveis: perde a validade")

    def test_o_comprei_tira_os_da_embalagem_antiga(self):
        it = self.new_item(dur=30, validade="2026-12-12", lote="A1")
        self.store.item(it["id"])["valAt"] = "2026-11-20T08:00:00"
        n = self.change(it, _comprado=True)
        self.assertFalse({"validade", "lote", "valAt"} & set(n))
        self.assertEqual(S.end_of(n), day(30))
        # a pessoa leu o código da nova hoje e só depois tocou no Comprei hoje: a validade fica
        self.change(it, validade="2027-02-01", lote="C3")
        n = self.change(it, _comprado=True)
        self.assertEqual((n["validade"], n["lote"]), ("2027-02-01", "C3"))
        # a nova embalagem junto com o Comprei
        self.store.item(it["id"])["valAt"] = "2026-11-20T08:00:00"
        n = self.change(it, _comprado=True, validade="2027-05-01")
        self.assertEqual((n["validade"], "lote" in n, n["valAt"][:10]), ("2027-05-01", False, TODAY))

    def test_a_compra_de_outro_dia_e_a_validade_que_ja_passou(self):
        """A Nota fiscal lida dois dias depois (_compra): o que foi gravado do dia da compra em diante é da embalagem nova."""
        it = self.new_item(dur=30, validade="2027-10-31", lote="B2")
        for written, purchase, stays in (("2026-12-09", "2026-12-08", True), ("2026-12-08", "08/12/2026", True), ("2026-12-07", "2026-12-08", False),
                                      ("2026-12-09", "", False), ("2026-12-09", "logo", False), (TODAY, "2026-12-31", True)):
            self.store.item(it["id"]).update(validade="2027-10-31", lote="B2", valAt=f"{written}T08:00:00")
            n = self.change(it, _comprado=True, _compra=purchase)
            self.assertEqual("validade" in n, stays, (written, purchase))
        # gravada hoje, mas já vencida: é a da antiga, e o Comprei hoje tira
        self.change(it, validade=day(-1), lote="A9")
        self.assertFalse({"validade", "lote", "valAt"} & set(self.change(it, _comprado=True)))
        self.change(it, validade=TODAY)
        self.assertEqual(self.change(it, _comprado=True)["validade"], TODAY, "vence hoje: não passou")

    def test_o_substituir_por_um_arquivado(self):
        stale, new_item = self.new_item(dur=30, validade="2026-12-12", lote="A1"), self.new_item("Outro", dur=20)
        self.store.item(stale["id"])["valAt"] = "2026-11-20T08:00:00"
        self.store.archive_item(stale["id"], True, "Ana")
        n = self.store.substitute(new_item["id"], {"id": stale["id"]}, "Ana")["novo"]  # comprado agora: outra embalagem
        self.assertFalse({"validade", "lote", "valAt"} & set(n))
        self.assertEqual(S.end_of(n), day(30))
        # a da embalagem nova, gravada hoje, fica
        self.change(stale, validade="2027-02-01", lote="C3")
        self.store.archive_item(stale["id"], True, "Ana")
        self.store.archive_item(new_item["id"], False, "Ana")
        n = self.store.substitute(new_item["id"], {"id": stale["id"]}, "Ana")["novo"]
        self.assertEqual((n["validade"], n["lote"], n["valAt"][:10]), ("2027-02-01", "C3", TODAY))

    def test_o_desfazer_devolve(self):
        it = self.new_item(dur=30, validade="2026-12-12", lote="A1")
        self.store.item(it["id"]).update(valAt="2026-11-20T08:00:00", durAt="2026-11-20T08:00:00")
        before = {"id": it["id"], "dur": 30, "durAt": "2026-11-20T08:00:00", "validade": "2026-12-12", "lote": "A1", "valAt": "2026-11-20T08:00:00"}
        self.change(it, _comprado=True)
        back = self.store.update_items([before], "Ana")[0]
        self.assertEqual({k: back[k] for k in before}, before)
        self.assertFalse({"validade", "lote", "valAt"} & set(self.store.update_items([{"id": it["id"], "validade": "", "lote": ""}], "Ana")[0]))
        self.store.update_items([{"id": it["id"], "validade": "2027-01-01"}], "Ana")
        self.assertEqual(self.item(it["id"])["valAt"][:10], TODAY, "sem a data, a de hoje")
        self.assertFalse({"validade", "lote", "valAt"} & set(self.store.update_items([{"id": it["id"], "room": "sala"}], "Ana")[0]))

    def test_o_desfazer_do_apagar_e_um_arquivo_estragado(self):
        it = self.new_item(dur=30, validade="2026-12-12", lote="A1")
        self.store.item(it["id"])["valAt"] = "2026-11-20T08:00:00"
        before = dict(self.item(it["id"]))
        self.store.delete_item(it["id"])
        back = self.store.create_items([before], "Ana", restore=True)[0]
        self.assertEqual({k: back.get(k) for k in ("validade", "lote", "valAt")}, {k: before[k] for k in ("validade", "lote", "valAt")})
        bad = self.store.create_items([{"room": self.area, "name": "Mel", "validade": "logo"}], "Ana", restore=True)[0]
        self.assertNotIn("validade", bad, "uma data estragada num arquivo de antes não para o restaurar")


class ThePurchaseInEconomIA(Base):
    """A compra que vem do EconomIA e a desfeita lá no mesmo dia, também num consumível sem duração."""
    KEYS = ("validade", "lote", "valAt", "dur", "durAt")

    def calls(self, route, **body):
        h = Request(body)
        route(h, {})
        return h.out

    def stale(self, name="Protetor", **more):
        it = self.new_item(name, validade=day(-4), lote="P9", **more)
        self.store.item(it["id"])["valAt"] = "2026-01-01T08:00:00"
        return it

    def how(self, it):
        return {k: v for k, v in self.item(it["id"]).items() if k in self.KEYS and v}

    def test_sem_duracao(self):
        it = self.stale()
        before = self.how(it)
        self.calls(S.r_integration_bought, nome="protetor")
        self.assertEqual(self.how(it), {})
        r = self.calls(S.r_integration_undo, nome="Protetor", dura_ate="")
        self.assertEqual((r["ok"], r["dura_ate"], self.how(it)), (True, "", before))
        self.assertFalse(self.calls(S.r_integration_undo, nome="Protetor", dura_ate="")["ok"], "uma vez só")

    def test_com_a_duracao_escolhida_na_compra(self):
        it, salt = self.stale(), self.new_item("Sal")
        before = self.how(it)
        self.calls(S.r_integration_bought, nome="Protetor")
        self.calls(S.r_integration_bought, nome="Protetor", dias=30)  # o EconomIA avisa e, com a resposta de Quanto dura, avisa de novo
        self.assertEqual(self.how(it), {"dur": 30, "durAt": f"{TODAY}T09:00:00-03:00"})
        self.assertTrue(self.calls(S.r_integration_undo, nome="Protetor", dura_ate="")["ok"])
        self.assertEqual(self.how(it), before, "a validade volta, e a duração que a compra pôs sai")
        self.calls(S.r_integration_bought, nome="Sal", dias=15)
        self.assertTrue(self.calls(S.r_integration_undo, nome="Sal", dura_ate="")["ok"])
        self.assertEqual(self.how(salt), {}, "sem validade, sai só a duração")

    def test_a_validade_da_embalagem_nova_fica(self):
        it = self.stale()
        self.calls(S.r_integration_bought, nome="Protetor")
        self.change(it, validade=day(300), lote="N1")
        self.assertTrue(self.calls(S.r_integration_undo, nome="Protetor", dura_ate="")["ok"])
        self.assertEqual((self.item(it["id"])["validade"], self.item(it["id"])["lote"]), (day(300), "N1"))

    def test_o_que_nao_se_desfaz(self):
        it, with_ = self.stale(), self.stale("Leite", dur=30)
        self.calls(S.r_integration_bought, nome="Protetor")
        S._store_purchase(it["id"], dict(S._economia_purchases()[it["id"]], dia=day(-1)))
        r = self.calls(S.r_integration_undo, nome="Protetor", dura_ate="")
        self.assertEqual((r["ok"], self.how(it)), (False, {}), "a compra de ontem")
        self.calls(S.r_integration_bought, nome="Leite")
        S.write_json_atomic(S.ECO_SHOPPING_FILE, ["torto"])  # sem o que ele era (o arquivo estragado, ou uma compra de antes da 1.226.2)
        self.assertFalse(self.calls(S.r_integration_undo, nome="Leite", dura_ate="")["ok"], "o que tem duração volta só com a data de antes")
        r = self.calls(S.r_integration_undo, nome="Leite", dura_ate=day(3))
        self.assertEqual((r["ok"], r["dura_ate"], self.item(with_["id"]).get("lote")), (True, day(3), None))
        for bad in (None, "10/12/2026", 5):
            with self.assertRaises(S.ApiError):
                self.calls(S.r_integration_undo, nome="Leite", dura_ate=bad)


    def test_o_desfazer_que_esperou_o_app_abrir(self):
        """Comprou no EconomIA, o InventarIA fechou e a pessoa desfez: o Desfazer chega depois de ele abrir de novo. O que o consumível era fica no
        disco: antes, a validade e o lote da embalagem antiga se perdiam."""
        it = self.stale()
        before = self.how(it)
        self.calls(S.r_integration_bought, nome="Protetor")
        self.assertEqual(S.read_json(S.ECO_SHOPPING_FILE)[it["id"]]["dia"], TODAY)
        with mock.patch.object(S, "now_iso", lambda: f"{day(2)}T08:00:00-03:00"), mock.patch.object(S, "news_today", lambda: S.date.fromisoformat(day(2))):
            self.assertFalse(self.calls(S.r_integration_undo, nome="Protetor", dura_ate="")["ok"], "sem o dia, seria uma compra de hoje")
            r = self.calls(S.r_integration_undo, nome="Protetor", dura_ate="", em=TODAY)
        self.assertEqual((r["ok"], self.how(it), S.read_json(S.ECO_SHOPPING_FILE)), (True, before, {}))
        self.calls(S.r_integration_bought, nome="Protetor")
        with mock.patch.object(S, "news_today", lambda: S.date.fromisoformat(day(8))):
            self.assertEqual(S._economia_purchases(), {}, "passados 7 dias, ela não se desfaz mais")
        with mock.patch.object(S, "write_json_atomic", side_effect=OSError("disco cheio")):
            S._store_purchase(it["id"])  # a compra não falha por isso

    def test_a_mesma_compra_mandada_de_novo(self):
        """O EconomIA ficou sem a resposta e manda de novo: a validade nova que a Ana leu no meio fica, e o Desfazer ainda volta ao de antes."""
        it = self.stale(dur=40)
        before = self.how(it)
        self.calls(S.r_integration_bought, nome="Protetor")
        self.calls(S.r_integration_bought, nome="Protetor")
        self.assertTrue(self.calls(S.r_integration_undo, nome="Protetor", dura_ate=day(9), se_chegou=True)["ok"])
        self.assertEqual(self.how(it), before)
        self.calls(S.r_integration_bought, nome="Protetor")
        self.change(it, validade=day(300), lote="N1")
        self.assertEqual((self.calls(S.r_integration_bought, nome="Protetor")["duracao_dias"], self.item(it["id"])["lote"]), (40, "N1"))

    def test_o_desfazer_da_compra_que_talvez_nem_chegou(self):
        """Se_chegou: só desfaz a compra do EconomIA; a que a Ana anotou aqui no mesmo dia fica."""
        it = self.stale(dur=40)
        self.change(it, _comprado=True)
        ana = self.how(it)
        request = {"nome": "Protetor", "dura_ate": day(3), "se_chegou": True}
        self.assertEqual((self.calls(S.r_integration_undo, **request)["ok"], self.how(it)), (False, ana))
        with mock.patch.object(S, "now_iso", lambda: f"{TODAY}T18:00:00-03:00"):
            self.calls(S.r_integration_bought, nome="Protetor")
            self.assertNotEqual(self.how(it), ana)
            self.assertEqual((self.calls(S.r_integration_undo, **request)["ok"], self.how(it)), (True, ana))

    def test_volta_ao_que_alguem_anotou_aqui_um_instante_antes(self):
        """O Dura até que o EconomIA manda é o da última leitura dele; a compra da Ana, anotada aqui depois, sumia."""
        it = self.stale(dur=40)
        self.store.item(it["id"])["durAt"] = f"{day(-60)}T08:00:00"
        self.change(it, _comprado=True, validade=day(300), lote="N1")  # a Ana, no InventarIA
        ana = self.how(it)
        with mock.patch.object(S, "now_iso", lambda: f"{TODAY}T18:00:00-03:00"):
            self.calls(S.r_integration_bought, nome="Protetor", dias=60)
            self.assertEqual(self.item(it["id"])["dur"], 60)
            r = self.calls(S.r_integration_undo, nome="Protetor", dura_ate=day(-20))
        self.assertEqual((r["ok"], r["dura_ate"], self.how(it)), (True, day(40), ana))

    def test_a_segunda_compra_do_dia_desfeita_deixa_a_primeira(self):
        it = self.new_item("Leite", dur=30)
        self.store.item(it["id"])["durAt"] = f"{day(-29)}T08:00:00"
        self.calls(S.r_integration_bought, nome="Leite")
        self.calls(S.r_integration_bought, nome="Leite")
        r = self.calls(S.r_integration_undo, nome="Leite", dura_ate=day(30))  # antes da segunda, já durava até lá
        self.assertEqual((r["ok"], r["dura_ate"]), (True, day(30)))

    def test_a_duracao_mudada_aqui_depois_da_compra_fica(self):
        it = self.new_item("Leite", dur=30)
        self.store.item(it["id"])["durAt"] = f"{day(-29)}T08:00:00"
        self.calls(S.r_integration_bought, nome="Leite")
        self.change(it, dur=45)
        r = self.calls(S.r_integration_undo, nome="Leite", dura_ate=day(1))
        self.assertEqual((r["ok"], r["dura_ate"], self.item(it["id"])["dur"]), (True, day(1), 45), "volta só a data")

    def test_a_compra_que_chega_depois(self):
        """O EconomIA guarda a compra feita com o InventarIA fechado e a manda depois, com o dia dela."""
        it = self.stale("Leite", dur=30)
        self.store.item(it["id"]).update(durAt=f"{day(-40)}T08:00:00")
        before = self.how(it)
        r = self.calls(S.r_integration_bought, nome="Leite", em=day(-2))
        self.assertEqual((r["dura_ate"], self.item(it["id"])["durAt"], self.item(it["id"]).get("lote")), (day(28), day(-2), None))
        self.assertEqual(self.calls(S.r_integration_bought, nome="Leite", dias=10, em=day(-2))["dura_ate"], day(8), "o Dura quanto tempo? dela")
        self.assertEqual(self.calls(S.r_integration_undo, nome="Leite", dura_ate=day(-10))["aviso"], "A duração não conta de hoje: ficou como estava.")
        r = self.calls(S.r_integration_undo, nome="Leite", dura_ate=day(-10), em=day(-2))
        self.assertEqual((r["ok"], self.how(it)), (True, before))
        self.assertEqual(self.calls(S.r_integration_undo, nome="Leite", dura_ate=day(-10), em=day(-2))["aviso"], "A duração não conta desse dia: ficou como estava.")
        self.change(it, _comprado=True)  # comprado hoje, aqui
        today = self.how(it)
        self.assertEqual((self.calls(S.r_integration_bought, nome="Leite", dias=5, em=day(-2))["dura_ate"], self.how(it)), (day(30), today), "a de hoje vale mais")
        for at in (TODAY, day(3), "logo", None):
            self.store.item(it["id"])["durAt"] = f"{day(-40)}T08:00:00"
            self.assertEqual(self.calls(S.r_integration_bought, nome="Leite", em=at)["dura_ate"], day(30), "sem um dia de antes, conta de hoje")


class WhereShown(Base):
    def setUp(self):
        super().setUp()
        self.milk = self.new_item("Leite", dur=30, validade=day(5))        # vence antes de acabar
        self.stale = self.new_item("Protetor", validade=day(-4), lote="P9")  # venceu, sem duração
        self.coffee = self.new_item("Café", dur=20, validade=day(300))         # acaba antes de vencer
        self.salt = self.new_item("Sal")

    def test_o_agora_e_o_sensor(self):
        self.assertEqual([(x["name"], x["ate"]) for x in S.running_out_consumables(5)], [("Protetor", day(-4)), ("Leite", day(5))])
        at = S.consumables_state()
        self.assertEqual((at["state"], at["attributes"]["itens"]), (1, [{"nome": "Protetor", "comodo": "", "desde": day(-4), "venceu": True}]))
        self.assertEqual((at["attributes"]["proximo"], at["attributes"]["proximo_em"]), ("Leite", day(5)))
        self.new_item("Pilhas", dur=5)
        self.store.data["items"][-1]["durAt"] = f"{day(-10)}T08:00:00"
        self.assertEqual([x.get("venceu") for x in S.consumables_state()["attributes"]["itens"]], [None, True], "o que acabou não diz que venceu")

    def test_o_economia_le(self):
        h = Request()
        S.r_integration_consumables(h, {})
        by = {c["nome"]: c for c in h.out["consumiveis"]}
        self.assertEqual((by["Leite"]["validade"], by["Leite"]["dura_ate"]), (day(5), day(30)), "o dura_ate não mudou")
        self.assertNotIn("validade", by["Sal"])

    def test_comprado_la_sem_duracao(self):
        h = Request({"nome": "protetor"})
        self.store.item(self.stale["id"])["valAt"] = "2026-01-01T08:00:00"
        S.r_integration_bought(h, {})
        self.assertNotIn("validade", self.item(self.stale["id"]), "a validade da embalagem antiga sai")
        with self.assertRaises(S.ApiError) as cm:
            S.r_integration_bought(Request({"nome": "Sal"}), {})
        self.assertIn("mande dias", cm.exception.msg)

    def test_a_planilha(self):
        ls = list(csv.reader(io.StringIO(S.export_csv_bytes().decode("utf-8-sig"), newline=""), delimiter=";"))
        self.assertEqual(ls[0][-2:], ["Validade", "Lote"])
        by = {x[3]: x[-2:] for x in ls[1:]}
        self.assertEqual((by["Protetor"], by["Sal"]), ([S.br_day(day(-4)), "P9"], ["", ""]))

    def test_o_relatorio_em_pdf(self):
        self.new_item("Pilhas", dur=5)
        self.store.data["items"][-1]["durAt"] = f"{day(-10)}T08:00:00"
        self.assertEqual([S.end_txt(self.item(x["id"])) for x in (self.milk, self.stale, self.coffee, self.salt, self.store.data["items"][-1])],
                         ["vence em 15/12", "venceu em 06/12", "até 30/12", "", "acabou em 05/12"])
        self.assertEqual(S.end_txt({"validade": day(300)}), f"vence em {S.br_day(day(300))}", "com o ano, quando não é este")
        for src, last, after in (({"validade": TODAY}, "vence em 10/12", "venceu em 09/12"), ({"dur": 5, "durAt": f"{day(-5)}T08:00:00"}, "até 10/12", "acabou em 09/12")):
            self.assertEqual(S.end_txt(src), last, "no último dia ainda vale")
            was = {k: day(-6) if k == "durAt" else day(-1) if k == "validade" else v for k, v in src.items()}
            self.assertEqual(S.end_txt(was), after, "no dia seguinte, já passou")
        for photos in ("0", "1"):
            h = mock.Mock()
            S.r_report_pdf(h, {"consumiveis": ["1"], "fotos": [photos], "itens": ["0"]})
            raw = h.send_bytes.call_args.args[1]
            txt = b"\n".join(zlib.decompress(m.group(1)) for m in re.finditer(rb"stream\n(.*?)\nendstream", raw, re.S)).decode("latin-1")
            for part in ("vence em 15/12", "venceu em 06/12", "até 30/12", "acabou em 05/12"):
                self.assertIn(part, txt, f"photos={photos}")

    def test_a_conversa_sabe(self):
        self.assertIn(f"validade {S.br_day(day(5))}", S.chat_context({}))


class InChart(unittest.TestCase):
    def runs_out(self, *cs):
        its = [{"name": n, "fim": f, "v": v} for n, f, v in cs]
        return G.runs_out(its, D, lambda i: i["fim"], lambda i: i["v"])

    def test_as_frases(self):
        cases = [([("Leite", day(-1), True)], "1 consumível já acabou ou venceu: hora de comprar de novo."),
                 ([("Leite", day(-1), True), ("Pilhas", day(-2), False)], "2 consumíveis já acabaram ou venceram: hora de comprar de novo."),
                 ([("Pilhas", day(-2), False), ("Leite", day(1), True)], "1 consumível já acabou: hora de comprar de novo."),
                 ([("Leite", day(1), True)], "1 consumível acaba ou vence esta semana."),
                 ([("Leite", day(1), True), ("Café", day(2), False)], "2 consumíveis acabam ou vencem esta semana."),
                 ([("Café", day(2), False)], "1 consumível acaba esta semana."),
                 ([("Leite", day(20), True)], f"Nada acaba esta semana: o próximo, Leite, vence em {G.dm(D + timedelta(days=20))}."),
                 ([("Café", day(20), False)], f"Nada acaba esta semana: o próximo, Café, dura até {G.dm(D + timedelta(days=20))}.")]
        self.assertEqual([self.runs_out(*cs)["frase"] for cs, _f in cases], [f for _c, f in cases])
        self.assertEqual([self.runs_out(*cs)["venceu"] for cs, _f in cases[:3]], [True, True, False])


class InTools(Base):
    def test_cadastrar_ver_editar_e_buscar(self):
        F.call_fn("cadastrar_itens", {"comodo": "Consumíveis", "itens": [{"nome": "Iogurte", "duracao_dias": 30, "validade": day(3), "lote": "Y1"}, {"nome": "Sal"}]}, ANA, "Claude")
        it = next(i for i in self.items_in(self.area) if i["name"] == "Iogurte")
        v = self.json("ver_item", {"id": it["id"]})
        self.assertEqual((v["validade"], v["lote"], v["vencimento"]), (day(3), "Y1", "Esta semana"))
        self.assertIn(f"validade: {S.br_day(day(3))} → {S.br_day(day(40))}", F.call_fn("editar_item", {"id": it["id"], "validade": day(40)}, ANA, "Claude"))
        self.assertIn('lote: "Y1" → (vazio)', F.call_fn("editar_item", {"id": it["id"], "lote": ""}, ANA, "Claude"))
        self.change(it, validade=day(3), lote="Y1")
        names = lambda **a: [x["nome"] for x in self.json("buscar_itens", a)["itens"]]
        self.assertEqual((names(acaba_em_dias=5), names(vencimento="esta_semana"), names(acaba_de=day(3), acaba_ate=day(3)), names(texto="y1")), (["Iogurte"],) * 4)
        self.assertEqual((names(acaba_em_dias=2), names(vencimento="acabou")), ([], []))
        row = self.json("buscar_itens", {"texto": "iogurte"})["itens"][0]
        self.assertEqual((row["validade"], row["dura_ate"]), (day(3), day(30)))
        self.assertIn(f"validade {S.br_day(day(3))}", F.call_fn("resumo", {}, ANA, "Claude") + values._sentence(self.item(it["id"])))

    def test_os_erros(self):
        self.error("cadastrar_itens", {"comodo": "sala", "itens": [{"nome": "Vaso", "lote": "A"}]}, "A validade e o lote só valem num consumível")
        self.error("cadastrar_itens", {"comodo": "sala", "itens": [{"nome": "Vaso", "validade": day(3)}, {"nome": "Mesa", "valor": 10}]}, "Item 1: A validade e o lote só valem num consumível")
        F.call_fn("cadastrar_itens", {"comodo": "sala", "itens": [{"nome": "Requeijão", "validade": day(3)}]}, ANA, "Claude")
        self.assertEqual([i["name"] for i in self.items_in(self.area)], ["Requeijão"], "só com a validade, vai para os Consumíveis")
        self.error("cadastrar_itens", {"comodo": "Consumíveis", "itens": [{"nome": "Mel", "validade": "logo"}]}, "Validade: uma data, como 31/12/2027.")
        self.error("editar_item", {"id": "sal-001", "validade": day(3)}, "validade e lote só valem num consumível.")

    def test_o_agora_e_o_comprei(self):
        it, stale = self.new_item("Leite", dur=30, validade=day(2)), self.new_item("Protetor", validade=day(-3))
        rows = {x["texto"]: x["detalhe"] for x in self.json("agora")["linhas"]}
        self.assertEqual((rows["Leite"], rows["Protetor"]), ("vence em 2 dias", "venceu há 3 dias"))
        for x in (it, stale):
            self.store.item(x["id"])["valAt"] = "2026-01-01T08:00:00"
        self.assertEqual(F.call_fn("comprei", {"id": it["id"]}, ANA, "Claude").count("validade"), 0)
        self.assertNotIn("validade", self.item(it["id"]))
        self.assertIn(f"validade {S.br_day(day(90))}", F.call_fn("comprei", {"id": stale["id"], "validade": day(90)}, ANA, "Claude"), "sem duração, com a validade nova")
        self.error("comprei", {"id": self.new_item("Sal")["id"]}, "duracao_dias")

    def test_sem_os_consumiveis_a_ferramenta_nao_fala_de_validade(self):
        self.assertIn('"validade"', json.dumps(definitions.item_list(only_enabled=True), ensure_ascii=False))
        self.store.settings["consumiveis"] = False
        self.assertNotIn('"validade"', json.dumps(definitions.item_list(only_enabled=True), ensure_ascii=False))


class Barcode(UnitBase):
    def asks(self, code_id, info, photo=False):
        h = Request()
        with mock.patch.object(S.barcodes, "fetch_ean_cached", return_value=info) as search, mock.patch.object(S.barcodes, "ean_photo", return_value="f.jpg" if photo else ""):
            S.r_ean(h, code_id, {})
        return h.out, search

    def test_o_produto(self):
        out, search = self.asks(EAN, {"nome": "Café moído 500 g", "categoria": "c-despensa"}, True)
        self.assertEqual(out, {"ean": EAN, "nome": "Café moído 500 g", "categoria": "c-despensa", "foto": True})
        self.assertIsNone(search.call_args.kwargs["si5_fn"], "sem a chave da SI5, só as bases abertas")
        self.assertEqual(self.asks(EAN, None)[0], {"ean": EAN, "nome": "", "categoria": "", "foto": False})

    def test_o_numero_errado(self):
        with self.assertRaises(S.ApiError) as cm:
            S.r_ean(Request(), "7890000000018", {})
        self.assertEqual((cm.exception.status, cm.exception.msg), (400, "Este número não é um código de barras. Confira os dígitos."))


if __name__ == "__main__":
    unittest.main()
