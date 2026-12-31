"""Os Apagados de Mais › Configurações › Dados: o que saiu nos últimos 30 dias, inteiro, e o Trazer de volta (o deleted_items.py, o Store e as ferramentas
do CorrerIA). As fotos e os anexos esperam no disco o mesmo tempo. Casa inventada."""
import copy
import json
import os
import time
from unittest import mock

from _boot import UnitBase, server as S

from services import deleted_items as AP
from ai import tools_inventaria as F
from assistant import values_inventaria as values  # noqa: E402

DAY = 86400
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 200
PDF = b"%PDF-1.4\n% nota inventada\n%%EOF\n"


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.now = time.time()

    def item_list(self):
        return S.deleted_list()

    def back(self, n=0):
        return S.bring_back(self.item_list()[n]["id"])

    def photo(self, name):
        for d in (S.PHOTOS_DIR, S.THUMBS_DIR):
            with open(os.path.join(d, name), "wb") as f:
                f.write(JPG)
        return name

    def no_disco(self, name):
        return os.path.exists(os.path.join(S.PHOTOS_DIR, name))


class TheFile(Base):
    def ap(self):
        a = AP.Deleted(S.DELETED_FILE, S.read_json, S.write_json_atomic)
        a.open_()
        return a

    def test_guarda_e_reabre(self):
        self.store.delete_item("sal-001")
        self.assertEqual([x["dado"]["id"] for x in self.ap().items], ["sal-001"], "reiniciar o app não perde nada")
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(os.stat(S.DATABASE.file).st_mode & 0o777, 0o600)

    def test_o_estragado_recomeca(self):
        for garbage in ("{", "[]", '{"itens": 3}', "null"):
            with open(S.DELETED_FILE, "w", encoding="utf-8") as f:
                f.write(garbage)
            self.assertEqual(self.ap().items, [], garbage)

    def test_so_entram_os_que_servem(self):
        bom = {"id": "a", "em": self.now, "tipo": "item", "dado": {"id": "sal-001", "name": "Sofá"}}
        bad = [3, {**bom, "id": 1}, {**bom, "em": True}, {**bom, "em": "ontem"}, {**bom, "tipo": "outro"}, {**bom, "dado": []}, {**bom, "dado": {"id": "x"}}]
        S.write_json_atomic(S.DELETED_FILE, {"itens": [*bad, bom, {**bom, "id": "b", "em": self.now + 90 * DAY}]})
        a = self.ap()
        self.assertEqual([x["id"] for x in a.items], ["a", "b"])
        self.assertLessEqual(a.items[1]["em"], time.time(), "o relógio que andou para trás não guarda ninguém para sempre")

    def test_quem_apaga_mil_nao_perde_os_primeiros(self):
        a = self.ap()
        a.did_delete("item", [{"id": f"x-{n}", "name": f"Item {n}"} for n in range(1000)], lambda d: None)
        a.did_delete("item", [{"id": "x-1000", "name": "Item 1000"}], lambda d: None)
        self.assertEqual((len(self.ap().items), a.items[0]["dado"]["id"], a.items[-1]["dado"]["id"]), (1001, "x-1000", "x-999"))

    def test_o_prazo_da_casa(self):
        a = self.ap()
        for n in (2, 3, 4):
            a.did_delete("item", [{"id": f"x-{n}", "name": f"Item {n}"}], lambda d: None)
        for chosen, days, stay in ((30, 31, 0), (90, 60, 3), (90, 91, 0), (0, 5000, 3)):  # 0: para sempre
            a.options = lambda c=chosen: {"apagados_dias": c}
            self.assertEqual(len(a.outside(time.time() + days * DAY)), stay, (chosen, days))
        a.options = dict
        a.items[1]["em"] -= 31 * DAY
        self.assertEqual([x["dado"]["id"] for x in a.outside()], ["x-4", "x-2"])
        self.assertEqual((a.has("x-3"), a.has("x-2"), a.grab(a.items[1]["id"])), (False, True, None))
        a.clean()
        self.assertEqual(len(self.ap().items), 2)

    def test_sem_gravar_ninguem_percebe(self):
        def full(*_a):
            raise OSError("disco cheio")
        self.store.deleted.write = full
        self.assertEqual(self.store.delete_item("sal-001")["id"], "sal-001", "o pedido de apagar segue")
        self.assertEqual(len(self.item_list()), 1)

    def test_nada_a_guardar(self):
        self.store.deleted.did_delete("item", [], lambda d: None)
        self.assertEqual(self.item_list(), [])


class Item(Base):
    def test_volta_como_era(self):
        self.store.settings["anexos"] = True
        S.attachment_store("sal-001", PDF, "Nota.pdf")
        self.store.update_item("sal-001", {"warranty": "2027-01-06", "sale": {"price": 900}, "brand": "Marca", "model": "M1", "photos": [self.photo("sofa.jpg")]}, "Beto")
        was = copy.deepcopy(self.item("sal-001"))
        self.store.delete_item("sal-001")
        x = self.item_list()[0]
        self.assertEqual((x["tipo"], x["item"], x["nome"], x["comodo"], x["area"], x["junto"]), ("item", "sal-001", was["name"], "Sala de estar", "", False))
        r = S.bring_back(x["id"])
        self.assertEqual((r["tipo"], r["onde"], r["item"]["id"]), ("item", "Sala de estar", "sal-001"))
        self.assertNotIn("ligou", r)
        self.assertEqual(self.item("sal-001"), was)
        self.assertEqual(self.item_list(), [])
        self.assertApiError(404, S.bring_back, x["id"], msg_part="não está mais nos Apagados")
        self.assertApiError(404, S.bring_back, None)

    def test_o_desfazer_tira_da_lista(self):
        it = copy.deepcopy(self.store.delete_item("sal-001"))
        self.store.create_items([it], None, restore=True)
        self.assertEqual(self.item_list(), [])
        self.store.delete_item("sal-002", stash=False)  # o Desfazer de quem acabou de criar
        self.assertEqual(self.item_list(), [])

    def test_o_comodo_que_nao_existe_mais(self):
        for i in list(self.items_in("varanda")):
            self.store.delete_item(i["id"])
        n = len(self.item_list())
        self.store.delete_room("varanda")
        r = self.back(1)
        without = self.store.room(r["item"]["room"])
        self.assertEqual((r["onde"], without["name"], without["code"]), ("Sem cômodo", "Sem cômodo", "SEM"))
        self.assertTrue(without["cor"])
        self.assertEqual(self.item_list()[1]["comodo"], "Varanda", "o nome de quando saiu")
        self.back(1)
        together_list = self.items_in(without["id"])
        self.assertEqual(len(together_list), 2)
        self.assertEqual(sorted(i["seq"] for i in together_list), [1, 2])
        self.assertTrue(all(i["id"].startswith("var-") for i in together_list), "o id fica: as tarefas e as novidades acham o item")
        self.assertEqual(len([r for r in self.store.data["rooms"] if r["name"] == "Sem cômodo"]), 1)
        self.assertEqual(len(self.item_list()), n - 1)

    def test_o_numero_a_categoria_e_o_id_ocupados(self):
        self.store.data["cats"] = S.default_cats() + [{"id": "festa", "name": "Festa", "cor": "rosa"}]
        self.store.update_item("sal-001", {"cat": "festa"}, None)
        stale = copy.deepcopy(self.store.delete_item("sal-001"))
        self.store.delete_cat("festa")
        self.item("sal-002").update(seq=stale["seq"])
        new_item = dict(copy.deepcopy(self.item("sal-003")), id="sal-001", createdAt="2020-01-01T10:00:00-03:00")
        self.store.data["items"].append(new_item)
        r = self.back()["item"]
        self.assertEqual(r["cat"], "outros")
        self.assertNotEqual(r["seq"], stale["seq"])
        self.assertRegex(r["id"], r"^sal-001-[0-9a-f]{4}$")
        self.assertEqual(len({i["id"] for i in self.store.data["items"]}), len(self.store.data["items"]))

    def test_a_foto_que_sumiu_do_disco(self):
        self.store.update_item("sal-001", {"photos": [self.photo("a.jpg"), self.photo("b.jpg")]}, None)
        self.store.delete_item("sal-001")
        os.unlink(os.path.join(S.PHOTOS_DIR, "a.jpg"))
        self.assertEqual(self.back()["item"]["photos"], ["b.jpg"])

    def test_o_bem_e_o_consumivel(self):
        self.store.settings.update(consumiveis=True, bens=True)
        cons = self.store.create_room({"kind": "consumiveis"})
        assets = self.store.create_room({"kind": "bens"})
        folder = self.store.create_items([{"room": cons["id"], "name": "Pasta de dente", "cat": "c-higiene", "dur": 30, "usedIn": ["quarto", "varanda"]}], "Ana")[0]
        car = self.store.create_items([{"room": assets["id"], "name": "Carro", "cat": "veiculos", "value": 50000}], None)[0]
        self.store.set_taste(folder["id"], {"gosto": "amei", "porque": "Não arde"}, "Ana")
        self.store.archive_item(folder["id"], True, "Ana")
        was = copy.deepcopy(self.item(folder["id"]))
        for i in (folder, car):
            self.store.delete_item(i["id"])
        for i in list(self.items_in("varanda")):
            self.store.delete_item(i["id"])
        self.store.delete_room("varanda")
        self.store.settings.update(consumiveis=False, bens=True)
        self.store.data["rooms"] = [r for r in self.store.data["rooms"] if not r.get("kind")]
        self.store.data["consCats"] = [{"id": "c-outros", "name": "Outros"}, {"id": "c-pets", "name": "Pets"}]
        by = {x["nome"]: x for x in self.item_list()}
        self.assertEqual([(by[n]["area"], by[n]["comodo"]) for n in ("Pasta de dente", "Carro")], [("consumiveis", "Consumíveis"), ("bens", "Bens")])
        r = S.bring_back(by["Pasta de dente"]["id"])
        self.assertEqual((r["onde"], r["ligou"]), ("Consumíveis", "Liguei os consumíveis."))
        self.assertTrue(S.consumables_enabled())
        it = self.item(folder["id"])
        self.assertEqual({k: it[k] for k in ("gosto", "archived", "dur", "durAt", "createdAt")}, {k: was[k] for k in ("gosto", "archived", "dur", "durAt", "createdAt")})
        self.assertEqual((it["usedIn"], it["cat"]), (["quarto"], "c-outros"), "sem o cômodo e a categoria que saíram")
        r = S.bring_back(by["Carro"]["id"])
        self.assertEqual((r["onde"], r.get("ligou")), ("Bens", None))
        self.assertEqual(self.store.room(r["item"]["room"])["kind"], "bens")

    def test_a_opcao_que_nao_grava_nao_segura(self):
        self.store.delete_item("sal-001")
        self.store.settings["itens"] = False
        with mock.patch.object(S, "items_enabled", return_value=False), mock.patch.object(S, "apply_settings", side_effect=S.ApiError(500, "disco cheio")):
            r = self.back()
        self.assertNotIn("ligou", r)
        self.assertTrue(self.item("sal-001"))

    def test_sem_gravar_o_inventario_continua_na_lista(self):
        self.store.delete_item("sal-001")
        with mock.patch.object(S, "write_json_atomic", side_effect=OSError("disco cheio")):
            self.assertApiError(500, self.back, msg_part="Nada foi salvo")
        self.assertIsNone(self.item("sal-001"))
        self.assertEqual(len(self.item_list()), 1)


class SoldAndRoom(Base):
    def test_o_vendido_volta_para_o_lugar(self):
        for n, iid in enumerate(("sal-001", "sal-002", "sal-003")):
            self.store.sell_item(iid, 100 + n, "2026-11-01", "Ana")
            self.item(iid)
        order = [v["id"] for v in self.store.sold()]
        was = copy.deepcopy(self.store.sold_item("sal-002"))
        for n, v in enumerate(self.store.sold()):  # vendidos em segundos diferentes
            v["soldTs"] = f"2026-11-01T10:00:0{n}-03:00"
        was["soldTs"] = "2026-11-01T10:00:01-03:00"
        self.store.delete_sold("sal-002")
        x = self.item_list()[0]
        self.assertEqual((x["tipo"], x["comodo"]), ("vendido", "Sala de estar"))
        r = S.bring_back(x["id"])
        self.assertEqual((r["tipo"], r["onde"], r["sold"]), ("vendido", "Vendidos", was))
        self.assertEqual([v["id"] for v in self.store.sold()], order)

    def test_o_comodo_volta_com_as_fotos_e_no_lugar(self):
        order = [r["id"] for r in self.store.data["rooms"]]
        for i in list(self.items_in("quarto")):
            self.store.delete_item(i["id"])
        was = copy.deepcopy(self.store.delete_room("quarto"))
        x = self.item_list()[0]
        self.assertEqual((x["tipo"], x["nome"], x["comodo"]), ("comodo", "Quarto", ""))
        r = S.bring_back(x["id"])
        self.assertEqual((r["tipo"], r["onde"]), ("comodo", "Cômodos"))
        self.assertEqual([r["id"] for r in self.store.data["rooms"]], order)
        self.assertEqual({k: r["room"][k] for k in ("id", "code", "name", "cor", "photos", "cover")}, {k: was[k] for k in ("id", "code", "name", "cor", "photos", "cover")})
        self.assertEqual(self.back()["onde"], "Quarto", "e os itens voltam para ele")

    def test_outro_com_o_mesmo_nome_e_a_capa_que_sumiu(self):
        for i in list(self.items_in("quarto")):
            self.store.delete_item(i["id"])
        self.store.room("quarto").update(cover=1, photos=[{"file": "nao-existe.jpg", "label": ""}, {"file": self.photo("q.jpg"), "label": "Porta"}])
        self.store.delete_room("quarto")
        self.store.create_room({"name": "Quarto"})
        r = self.back()["room"]
        self.assertEqual((r["id"], r["name"], r["cover"], [p["file"] for p in r["photos"]]), ("quarto-2", "Quarto", 0, ["q.jpg"]))
        self.assertEqual(len({x["code"] for x in self.store.data["rooms"]}), len(self.store.data["rooms"]))


class TheFiles(Base):
    """A foto e o anexo saem do disco quando o item faz 30 dias nos Apagados, e não 30 dias depois disso."""

    def deletes(self):
        self.store.settings["anexos"] = True
        f = S.attachment_store("sal-001", PDF, "Nota.pdf")["anexos"][0]["file"]
        self.store.update_item("sal-001", {"photos": [self.photo("sofa.jpg")]}, None)
        self.store.delete_item("sal-001")
        for v in os.listdir(S.HISTORY_DIR):
            os.unlink(os.path.join(S.HISTORY_DIR, v))
        return os.path.join(S.ATTACHMENTS_DIR, f)

    def test_ficam_30_dias_e_saem(self):
        attachment = self.deletes()
        os.utime(attachment, (self.now - 90 * DAY,) * 2)  # um relógio de arquivo que não vale: quem segura é a lista
        S.housekeeping(self.now + 29 * DAY)
        self.assertTrue(self.no_disco("sofa.jpg") and os.path.exists(attachment))
        self.assertEqual(len(self.item_list()), 1)
        S.housekeeping(self.now + 31 * DAY)
        self.assertFalse(self.no_disco("sofa.jpg") or os.path.exists(attachment))
        self.assertEqual(self.store.deleted.items, [])

    def test_com_um_ano_a_foto_espera_junto(self):
        attachment = self.deletes()
        self.store.settings["apagados_dias"] = 365
        S.housekeeping(self.now + 31 * DAY)
        S.housekeeping(self.now + 300 * DAY)
        self.assertTrue(self.no_disco("sofa.jpg") and os.path.exists(attachment), "a foto e o anexo ficam o mesmo tempo do item")
        self.assertEqual(len(self.store.deleted.items), 1)
        S.housekeeping(self.now + 366 * DAY)
        self.assertEqual(self.store.deleted.items, [])
        S.housekeeping(self.now + 400 * DAY)
        self.assertFalse(self.no_disco("sofa.jpg") or os.path.exists(attachment))

    def test_a_foto_que_outro_usa_fica(self):
        self.deletes()
        self.store.update_item("sal-002", {"photos": ["sofa.jpg"]}, None)
        S.housekeeping(self.now + 31 * DAY)
        self.assertTrue(self.no_disco("sofa.jpg"))

    def test_a_de_dois_apagados_conta_do_ultimo(self):
        self.photo("casa.jpg")
        for iid in ("sal-001", "sal-002"):
            self.store.update_item(iid, {"photos": ["casa.jpg"]}, None)
            self.store.delete_item(iid)
        self.store.deleted.items[1]["em"] -= 20 * DAY
        self.assertGreaterEqual(self.store.deleted.photos(S.PHOTO_IN_JSON)["casa.jpg"], int(self.now))

    def test_uma_vez_por_dia_sem_reiniciar(self):
        class Interrupted(Exception):
            pass
        days = iter([S.date(2026, 11, 4)] * 2 + [S.date(2026, 11, 5)] * 3 + [S.date(2026, 11, 6)] * 9)
        with mock.patch.object(S, "housekeeping", side_effect=[None, RuntimeError("inventado")]) as does, \
                mock.patch.object(S, "date", mock.Mock(today=lambda: next(days))), \
                mock.patch.object(S.time, "sleep", side_effect=[None, None, None, None, Interrupted]):
            with self.assertRaises(Interrupted):
                S.cleanup_loop()
        self.assertEqual(does.call_count, 2, "um erro não para o laço")

    def test_o_que_a_ia_guardou_dele_espera_junto(self):
        S.write_json_atomic(S.REC_FILE, {"sal-001": {"sig": "x", "recursos": ["a"]}, "nao-existe": {"sig": "y"}})
        S.write_json_atomic(S.PAR_FILE, {"sal-001": {"sig": "x"}, "nao-existe": {"sig": "y"}})
        S.write_json_atomic(S.MARKET_FILE, {"sal-001": {"sig": "x"}, "nao-existe": {"sig": "y"}})
        self.store.delete_item("sal-001")
        S.rec_save("sal-002", {"recursos": ["b"]})
        S.par_save("sal-002", {"parecer": "bom"})
        S.market_save("sal-002", {"preco_medio": 10})
        for file in (S.REC_FILE, S.PAR_FILE, S.MARKET_FILE):
            self.assertEqual(sorted(S.read_json(file)), ["sal-001", "sal-002"], file)


class ReplaceInventory(Base):
    def test_o_que_voltou_no_arquivo_sai_da_lista(self):
        before = json.loads(json.dumps(self.store.data))
        self.store.delete_item("sal-001")
        for i in list(self.items_in("varanda")):
            self.store.delete_item(i["id"])
        self.store.delete_room("varanda")
        self.assertGreater(len(self.item_list()), 2)
        self.store.replace_all(before)
        self.assertEqual(self.item_list(), [])

    def test_outro_item_com_o_mesmo_codigo_nao_conta(self):
        before = json.loads(json.dumps(self.store.data))
        self.store.delete_item("sal-001")
        next(i for i in before["items"] if i["id"] == "sal-001").update(name="Outra coisa", createdAt="2020-01-01T10:00:00-03:00")
        self.store.replace_all(before)
        self.assertEqual([x["item"] for x in self.item_list()], ["sal-001"])


class CorrerIA(Base):
    def call_fn(self, name, args=None):
        return F.call_fn(name, args or {}, {"id": "person.ana", "nome": "Ana"}, "WhatsApp")

    def error(self, name, args, part):
        with self.assertRaises(values.ToolError) as cm:
            self.call_fn(name, args)
        self.assertIn(part, str(cm.exception))

    def test_lista_e_traz_de_volta(self):
        self.assertEqual(json.loads(self.call_fn("apagados")), {"apagados": [], "total": 0})
        txt = self.call_fn("apagar_item", {"id": "sal-001"})
        self.assertTrue(txt.endswith("inventario_trazer_de_volta com o id sal-001 devolve com tudo."), txt)
        self.store.sell_item("sal-002", 10, "2026-11-01", None)
        self.assertIn("id sal-002", self.call_fn("apagar_vendido", {"id": "sal-002"}))
        self.call_fn("novo_comodo", {"nome": "Garagem"})
        self.assertIn("com o id garagem", self.call_fn("editar_comodo", {"comodo": "Garagem", "apagar": True}))
        r = json.loads(self.call_fn("apagados"))
        today = time.strftime("%Y-%m-%d")
        self.assertEqual(r["total"], 3)
        self.assertEqual([(x["id"], x["tipo"], x.get("de"), x["apagado_em"]) for x in r["apagados"]],
                         [("garagem", "cômodo", None, today), ("sal-002", "vendido", "Sala de estar", today), ("sal-001", "item", "Sala de estar", today)])
        self.assertEqual([x["id"] for x in json.loads(self.call_fn("apagados", {"busca": "SOFA"}))["apagados"]], ["sal-001"])
        self.assertTrue(self.call_fn("trazer_de_volta", {"id": "SAL-001"}).startswith("De volta em Sala de estar: Sofá"))
        self.assertEqual(self.call_fn("trazer_de_volta", {"id": "garagem"}), "De volta em Cômodos: Garagem.")
        self.assertTrue(self.store.room("garagem") and self.item("sal-001"))

    def test_pelo_nome_e_os_erros(self):
        self.error("trazer_de_volta", {"id": " "}, "Falta o id")
        self.error("trazer_de_volta", {"id": "Sofá"}, "não está nos Apagados")
        for iid in ("sal-001", "sal-002"):
            self.store.update_item(iid, {"name": "Banqueta"}, None)
            self.store.delete_item(iid)
        self.error("trazer_de_volta", {"id": "banqueta"}, "Há 2 apagados com esse nome. Mande o id de um: sal-002, sal-001.")
        with mock.patch.object(S.STORE, "bring_back", side_effect=S.ApiError(404, "saiu agora")):
            self.error("trazer_de_volta", {"id": "sal-001"}, "saiu agora")
        self.store.settings["consumiveis"] = True
        cons = self.store.create_room({"kind": "consumiveis"})
        it = self.store.create_items([{"room": cons["id"], "name": "Sabonete", "cat": "c-higiene"}], None)[0]
        self.store.delete_item(it["id"])
        self.store.settings["consumiveis"] = False
        self.assertEqual(json.loads(self.call_fn("apagados", {"busca": "sabonete"}))["apagados"][0]["tipo"], "consumível")
        self.assertTrue(self.call_fn("trazer_de_volta", {"id": "sabonete"}).endswith("Liguei os consumíveis."))
