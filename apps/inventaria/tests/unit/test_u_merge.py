"""IN-R45: o Juntar do Selecionar: as contas (merge_rules.py), o Store, o que o app guarda pelo id de cada item, as tarefas do ResolvIA, os nomes de antes
e as ferramentas do CorrerIA. Casa, itens e pessoas inventados. Hoje: 04/11/2026 (o INV_HOJE)."""
import copy
import json
import os
import tempfile
from datetime import timedelta
from unittest import mock

from _boot import UnitBase, spoil, helpers, server as S

from ai import tools_inventaria as F
from services import merge_rules as J
from assistant import consumables  # noqa: E402
from assistant import definitions_inventaria as definitions  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

ANA = {"id": "person.ana", "nome": "Ana"}


def item(iid, **k):
    return {"id": iid, "room": "sala", "seq": 1, "name": iid, "qty": "1", "value": 0, "photos": [], **k}


class TheAccounts(UnitBase):
    def test_o_mais_completo_ja_vem_marcado(self):
        empty, full = item("a"), item("b", details="Preta, 127 V", warranty="2027-01-01")
        self.assertEqual(J.most_complete([empty, full])["id"], "b", "mais campos preenchidos")
        self.assertEqual(J.most_complete([item("a", photos=["1.jpg"]), item("b", photos=["2.jpg", "3.jpg"])])["id"], "b", "os mesmos campos: mais fotos")
        self.assertEqual(J.most_complete([item("a", photos=["1.jpg"]), item("b", anexos=[{"file": "1.pdf"}, {"file": "2.pdf"}])])["id"], "b", "o anexo conta como a foto")
        self.assertEqual(J.most_complete([item("a", details="Curto"), item("b", details="Um texto bem maior")])["id"], "b", "os mesmos: o texto maior")
        self.assertEqual(J.most_complete([item("a"), item("b")])["id"], "a", "empate: o primeiro")
        self.assertEqual(J.most_complete([item("a", cat="outros"), item("b", cat="cozinha")])["id"], "b", "Outros não conta como categoria")
        self.assertEqual(J.most_complete([{**full, "archived": "2026-01-01"}, empty])["id"], "a", "o que está em uso antes do arquivado")

    def test_a_quantidade_soma(self):
        for texts, of_it in ((["2", "1"], "3"), ([None, "", "1"], "3"), (["~2", "3"], "5"), (["1 jogo", "2"], "1 jogo + 2"),
                           (["1 jogo com 24 peças", "outro jogo com 12"], "1 jogo com 24 peças"), (["3"], "3")):
            self.assertEqual(J.sum_qty(texts), of_it, texts)

    def test_quem_entrou_fica_limpo(self):
        self.assertEqual(J.clean_joined("x"), [])
        self.assertEqual(J.clean_joined([3, {}, {"id": "../x"}, {"id": 5}, {"id": "a", "name": "  Um   nome "}, {"id": "a", "name": "de novo"},
                                         {"id": "b", "name": None, "ean": ["7891234567895", "x", 3], "lixo": 1}, {"id": "c", "name": "C", "ean": "789"}]),
                         [{"id": "a", "name": "Um nome"}, {"id": "b", "name": "", "ean": ["7891234567895"]}, {"id": "c", "name": "C"}])
        self.assertEqual([j["id"] for j in J.clean_joined([{"id": f"x-{n}"} for n in range(200)])], [f"x-{n}" for n in range(200)], "todos")

    def test_as_fotos_dos_outros(self):
        new_item, came = J.merge(item("a", photos=["1.jpg", "2.jpg"], photoSrc={"1.jpg": "https://loja.exemplo/a"}),
                             [item("b", photos=["2.jpg", "3.jpg"], photoSrc={"3.jpg": "https://loja.exemplo/b", "9.jpg": "https://loja.exemplo/x"}),
                              item("c", photos=[f"c{n}.jpg" for n in range(12)])])
        self.assertEqual(new_item["photos"], ["1.jpg", "2.jpg", "3.jpg", *(f"c{n}.jpg" for n in range(12))], "as dele primeiro, sem repetir")
        self.assertEqual(came["fotos"], 13)
        self.assertEqual(new_item["photoSrc"], {"1.jpg": "https://loja.exemplo/a", "3.jpg": "https://loja.exemplo/b"}, "de onde veio cada foto vai junto")

    def test_os_anexos_dos_outros(self):
        an = lambda *ns: [{"file": f"{n}.pdf", "name": f"Nota {n}", "at": "2026-01-01"} for n in ns]  # noqa: E731
        new_item, came = J.merge(item("a", anexos=an(1, 2, 3, 4)), [item("b", anexos=an(4, 5)), item("c", anexos=an(6, 7))])
        self.assertEqual([x["file"] for x in new_item["anexos"]], [f"{n}.pdf" for n in range(1, 8)])
        self.assertEqual(came["anexos"], 3)
        self.assertNotIn("anexos", J.merge(item("a"), [item("b")])[0], "sem anexo, sem o campo")

    def test_so_o_que_estava_vazio(self):
        a = item("a", details="Preta", brand="Marca Um", zone="Mesa", cat="outros")
        b = item("b", room="cozinha", details="Outro texto", flag="Trocar a borracha", zone="Pia", cat="cozinha", warranty="2027-03-01", brand="Marca Dois", model="X-20",
                 lentTo="Beto", lentAt="2026-10-20", sale={"price": 90, "at": "2026-10-01"})
        c = item("c", brand="marca um", model="Z-10", flag="Outra", manual="https://marca.exemplo/z10.pdf")
        before = copy.deepcopy((a, b, c))
        new_item, came = J.merge(a, [b, c])
        self.assertEqual((a, b, c), before, "a conta não mexe nos itens")
        self.assertEqual((new_item["details"], new_item["zone"], new_item["brand"], new_item["cat"]), ("Preta", "Mesa", "Marca Um", "cozinha"))
        self.assertEqual((new_item["flag"], new_item["warranty"], new_item["lentTo"], new_item["lentAt"], new_item["sale"]),
                         ("Trocar a borracha", "2027-03-01", "Beto", "2026-10-20", {"price": 90, "at": "2026-10-01"}), "do primeiro que tem")
        self.assertEqual((new_item["model"], new_item["manual"]), ("Z-10", "https://marca.exemplo/z10.pdf"), "o modelo só do que é da mesma marca")
        self.assertEqual(came["campos"], ["a categoria", "a observação", "o modelo", "o manual", "a garantia", "o À venda", "o emprestado"])
        self.assertEqual([j["id"] for j in new_item["joined"]], ["b", "c"])
        self.assertEqual((new_item["id"], new_item["room"], new_item["name"]), ("a", "sala", "a"))

    def test_a_zona_so_do_mesmo_comodo_e_a_fipe_so_de_veiculo(self):
        self.assertNotIn("zone", J.merge(item("a"), [item("b", room="cozinha", zone="Pia")])[0])
        self.assertEqual(J.merge(item("a"), [item("b", zone="Mesa")])[0]["zone"], "Mesa")
        car = item("b", cat="veiculos", fipe="001234-5", fipeYear="2020")
        self.assertNotIn("fipe", J.merge(item("a", cat="eletronicos"), [car])[0])
        new_item, came = J.merge(item("a"), [car])
        self.assertEqual((new_item["cat"], new_item["fipe"], new_item["fipeYear"], came["campos"]), ("veiculos", "001234-5", "2020", ["a categoria", "a Tabela FIPE"]))

    def test_o_valor_e_o_total(self):
        new_item, came = J.merge(item("a", qty="2", value=200.5, valueAt="2026-01-01"), [item("b", value=99.4), item("c", qty="3")])
        self.assertEqual((new_item["qty"], new_item["value"], new_item["valueAt"]), ("6", 299.9, "2026-01-01"))
        self.assertEqual((came["qtd"], came["valor"]), ("6", 299.9))
        new_item, _v = J.merge(item("a"), [item("b", value=80, createdAt="2025-05-05T10:00:00-03:00")])
        self.assertEqual((new_item["value"], new_item["valueAt"]), (80, "2025-05-05T10:00:00-03:00"), "sem valor nenhum: o valor do outro, com a data dele")

    def test_o_mesmo_item_fica_com_os_dele(self):
        """É o mesmo item: cadastrado mais de uma vez, continua sendo um; a quantidade e o valor não somam."""
        a, b = item("a", qty="1", value=100, valueAt="2026-01-01"), item("b", qty="2", value=80, valueAt="2026-05-05", photos=["2.jpg"], details="Preta")
        new_item, came = J.merge(a, [b], total=False)
        self.assertEqual((new_item["qty"], new_item["value"], new_item["valueAt"], came["qtd"], came["valor"]), ("1", 100, "2026-01-01", "1", 100))
        self.assertEqual((new_item["photos"], new_item["details"], came["campos"], came["fotos"]), (["2.jpg"], "Preta", ["os detalhes"], 1), "o resto vem do mesmo jeito")
        new_item, came = J.merge(b, [a], total=False)
        self.assertEqual((new_item["qty"], new_item["value"], new_item["valueAt"], came["qtd"], came["valor"]), ("2", 80, "2026-05-05", "2", 80), "trocou o que fica")

    def test_o_mesmo_item_sem_valor_no_que_fica(self):
        a = item("a", qty="1 jogo")
        b, c = item("b", value=80, valueAt="2026-05-05", qty="2"), item("c", value=90, valueAt="2026-06-06")
        new_item, came = J.merge(a, [b, c], total=False)
        self.assertEqual((new_item["qty"], new_item["value"], new_item["valueAt"]), ("1 jogo", 80, "2026-05-05"), "o do primeiro que tem, com o dia dele; a quantidade escrita fica")
        self.assertEqual((came["qtd"], came["valor"]), ("1 jogo", 80))
        new_item, _v = J.merge(a, [item("d"), item("e", value=70, createdAt="2025-05-05T10:00:00-03:00")], total=False)
        self.assertEqual((new_item["value"], new_item["valueAt"]), (70, "2025-05-05T10:00:00-03:00"), "sem o dia do valor, o do cadastro")
        new_item, came = J.merge({"id": "a", "room": "sala", "name": "a"}, [item("b", qty="3")], total=False)
        self.assertFalse(new_item.keys() & {"qty", "value", "valueAt"}, "nenhum tem valor: nada muda")
        self.assertEqual((came["qtd"], came["valor"]), ("1", 0))
        self.assertEqual((J.merge(a, [b])[1]["qtd"], J.merge(a, [b])[1]["valor"]), ("1 jogo + 2", 80), "somando, o texto vai junto")

    def test_num_consumivel_a_escolha_nao_muda_nada(self):
        a, b = item("a", dur=30), item("b", dur=60, details="Neutro")
        self.assertEqual(J.merge(a, [b], cons=True), J.merge(a, [b], cons=True, total=False))

    def test_num_consumivel(self):
        i_loved = {"v": "amei", "at": "2026-09-01", "by": "Ana"}
        a = item("a", dur=30, createdAt="2026-08-01T10:00:00-03:00", usedIn=["banheiro"])
        b = item("b", durAt="2026-10-15", dur=60, gosto=i_loved, usedIn=["cozinha", "banheiro"], details="Neutro. EAN 7891234567895.")
        new_item, came = J.merge(a, [b], cons=True)
        self.assertEqual((new_item["dur"], new_item["durAt"], new_item["gosto"], new_item["usedIn"]), (30, "2026-10-15", i_loved, ["banheiro", "cozinha"]), "a compra mais nova conta")
        self.assertEqual(new_item["joined"], [{"id": "b", "name": "b", "ean": ["7891234567895"]}])
        self.assertEqual((came["campos"], came["qtd"], came["valor"]), (["os detalhes", "onde se usa", "o Amei"], None, None))
        self.assertEqual(new_item["qty"], "1", "consumível não tem quantidade")
        new_item, came = J.merge(item("a", durAt="2026-10-20", dur=30), [item("b", gosto={"v": "odiei"}, durAt="2026-10-01")], cons=True)
        self.assertEqual((new_item["durAt"], came["campos"]), ("2026-10-20", ["o Odiei"]), "a dele já é a mais nova")
        self.assertNotIn("durAt", J.merge(item("a"), [item("b", durAt="2026-10-01")], cons=True)[0], "sem duração, sem conta")

    def test_a_validade_da_embalagem_em_uso(self):
        """Sem a validade no que fica, vem a do que sai, com o lote; a de um arquivado, não."""
        emb = {"validade": "2027-01-31", "lote": "L1", "valAt": "2026-10-01T10:00:00-03:00"}
        new_item, came = J.merge(item("a"), [item("b", archived="2026-09-01", validade="2026-08-01"), item("c", **emb)], cons=True)
        self.assertEqual(({k: new_item.get(k) for k in emb}, came["campos"]), (emb, ["a validade"]))
        new_item, came = J.merge(item("a", validade="2026-12-31"), [item("c", **emb)], cons=True)
        self.assertEqual((new_item["validade"], new_item.get("lote"), came["campos"]), ("2026-12-31", None, []), "a dele fica")

    def test_a_validade_e_a_da_compra_mais_nova(self):
        """A data que conta e a validade são da mesma embalagem."""
        stale = item("a", dur=30, durAt="2026-11-20T10:00:00-03:00", validade="2026-12-20", lote="VELHO", valAt="2026-11-20T10:00:00-03:00")
        emb = {"validade": "2027-06-30", "lote": "NOVO", "valAt": "2026-12-23T10:00:00-03:00"}
        new_one = item("b", dur=30, durAt="2026-12-23T10:00:00-03:00", **emb)
        new_item, came = J.merge(stale, [new_one], cons=True)
        self.assertEqual(({k: new_item.get(k) for k in emb}, new_item["durAt"], came["campos"]), (emb, new_one["durAt"], ["a validade"]))
        new_item, came = J.merge(new_one, [stale], cons=True)
        self.assertEqual(({k: new_item.get(k) for k in emb}, came["campos"]), (emb, []), "a que fica já é a mais nova")
        batch_only = {k: v for k, v in new_one.items() if k != "validade"}
        new_item, _v = J.merge(stale, [batch_only], cons=True)
        self.assertEqual((new_item.get("validade"), new_item["lote"]), (None, "NOVO"), "nunca a data de uma com o lote da outra")
        new_item, _v = J.merge(stale, [item("b", dur=30, durAt="2026-12-23T10:00:00-03:00")], cons=True)
        self.assertFalse(new_item.keys() & {"validade", "lote", "valAt"}, "a nova sem validade: a que passou antes da compra era da que acabou")
        new_item, came = J.merge({**stale, "validade": "2027-01-20"}, [item("b", dur=30, durAt="2026-12-23T10:00:00-03:00")], cons=True)
        self.assertEqual((new_item["validade"], new_item["lote"], came["campos"]), ("2027-01-20", "VELHO", []), "a que vale continua")
        three_items = [item("b", dur=30, durAt="2026-12-01T10:00:00-03:00", validade="2027-02-10"), batch_only]
        new_item, came = J.merge(stale, three_items, cons=True)
        self.assertEqual((new_item.get("validade"), new_item["lote"], came["campos"]), (None, "NOVO", ["a validade"]), "com três, a da mais nova, uma vez só")

    def test_a_validade_do_arquivado_acabou_com_ele(self):
        stale = item("a", archived="2026-11-01", validade="2026-10-20", lote="VELHO", valAt="2026-09-20T10:00:00-03:00")
        new_item, came = J.merge(stale, [item("b", dur=30, durAt="2026-12-01")], cons=True)
        self.assertFalse(new_item.keys() & {"validade", "lote", "valAt", "archived"}, "o que está em uso não tem validade")
        new_item, came = J.merge(stale, [item("b", durAt="2026-12-01"), item("c", durAt="2026-11-10", validade="2027-01-10")], cons=True)
        self.assertEqual((new_item["validade"], new_item.get("lote"), came["campos"]), ("2027-01-10", None, ["a validade"]), "a de outro em uso")
        new_item, _v = J.merge(stale, [item("b", archived="2026-10-01", validade="2026-08-01")], cons=True)
        self.assertEqual(new_item["validade"], "2026-10-20", "todos arquivados: como estava")

    def test_onde_se_usa_escrito_de_antes(self):
        self.assertEqual(J.merge(item("a", usedIn="banheiro"), [item("b", usedIn="cozinha")], cons=True)[0]["usedIn"], ["banheiro", "cozinha"])
        self.assertEqual(J.merge(item("a", usedIn="banheiro"), [item("b", usedIn="banheiro")], cons=True)[0]["usedIn"], "banheiro", "o mesmo: como estava")

    def test_o_arquivado_volta_a_ser_usado(self):
        stale = item("a", archived="2026-09-01", replacedBy="b", photos=["1.jpg"])
        new_item, _v = J.merge(stale, [item("b")], cons=True)
        self.assertFalse(new_item.keys() & {"archived", "replacedBy"})
        new_item, _v = J.merge(stale, [item("b", archived="2026-10-01")], cons=True)
        self.assertEqual((new_item.get("archived"), new_item.get("replacedBy")), ("2026-09-01", None), "nos arquivados os dois: fica lá, sem apontar para quem saiu")

    def test_quem_ja_tinha_recebido_outro(self):
        a = item("a", joined=[{"id": "z", "name": "Z"}])
        b = item("b", joined=[{"id": "y", "name": "Y"}])
        self.assertEqual([j["id"] for j in J.merge(a, [b])[0]["joined"]], ["z", "b", "y"])

    def test_a_frase(self):
        self.assertEqual(J.list_e([]), "")
        self.assertEqual(J.list_e(["um"]), "um")
        self.assertEqual(J.list_e(["um", "dois", "três"]), "um, dois e três")
        v = {"fotos": 1, "anexos": 2, "campos": ["os detalhes", "a garantia"]}
        self.assertEqual(J.sentence(v), "1 foto, 2 anexos, os detalhes e a garantia")
        self.assertEqual(J.sentence(v, purchases=True, outside=("a garantia",)), "1 foto, 2 anexos, os detalhes e as compras")
        self.assertEqual(J.sentence({"fotos": 3, "campos": list("abcde")}), "3 fotos, a, b, c e mais 2 campos")
        self.assertEqual(J.sentence({"campos": list("abcd")}), "a, b, c e d", "um a mais cabe")
        self.assertEqual(J.sentence({"campos": []}), "")


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        S.MERGED.clear()
        self.a, self.b, self.c = self.store.create_items([
            {"room": "sala", "name": "Luminária de mesa", "details": "Preta", "value": 100},
            {"room": "sala", "name": "Luminaria preta", "value": 80, "flag": "Trocar a lâmpada"},
            {"room": "cozinha", "name": "Luminária", "qty": "2"}], "Ana")
        self.ids = [self.a["id"], self.b["id"], self.c["id"]]

    def consumables(self, *names, **k):
        self.store.settings["consumiveis"] = True
        area = self.store.consumables_room() or self.store.create_room({"kind": "consumiveis"})
        return self.store.create_items([{"room": area["id"], "name": n, "dur": 30, **k} for n in names], "Ana")

    def photo(self, name):
        for d in (S.PHOTOS_DIR, S.THUMBS_DIR):
            helpers.write_file(os.path.join(d, name), helpers.jpeg())
        return name

    def writes(self, file, d):
        S.write_json_atomic(file, d)

    def le(self, file):
        return S.read_json(file)


class NoStore(Base):
    def test_um_fica_e_os_outros_vao_para_os_apagados(self):
        for it, n in ((self.b, "foto-b.jpg"), (self.c, "foto-c.jpg")):
            it["photos"] = [self.photo(n)]
        r = S.merge_items(self.a["id"], self.ids, "Beto")
        it = self.item(self.a["id"])
        self.assertEqual((it["photos"], it["qty"], it["value"], it["flag"], it["updatedBy"]), (["foto-b.jpg", "foto-c.jpg"], "4", 180, "Trocar a lâmpada", "Beto"))
        self.assertEqual((self.item(self.b["id"]), self.item(self.c["id"])), (None, None))
        self.assertEqual(r["vem"], "2 fotos e a observação")
        outside = S.deleted_list()
        self.assertEqual({(x["item"], x["junto"]) for x in outside}, {(self.b["id"], True), (self.c["id"], True)})
        S.housekeeping(S.time.time() + 60 * 86400)
        self.assertTrue(os.path.exists(os.path.join(S.PHOTOS_DIR, "foto-b.jpg")), "a foto agora é do que ficou")
        self.assertEqual(S.read_json(S.DATA_FILE)["items"][-1]["joined"], [{"id": self.b["id"], "name": "Luminaria preta"}, {"id": self.c["id"], "name": "Luminária"}])

    def test_sem_dizer_o_que_fica_fica_o_mais_completo(self):
        self.assertEqual(S.merge_items("", [self.c["id"], self.a["id"]])["item"]["id"], self.a["id"])

    def test_o_que_nao_da(self):
        assets = self.store.create_room({"kind": "bens"})
        self.store.settings["bens"] = True
        home = self.store.create_items([{"room": assets["id"], "name": "Terreno"}], "Ana")[0]
        one = self.a["id"]
        for stays, ids, code_id, sentence in (("", None, 400, "dois itens ou mais"), ("", [one], 400, "dois itens ou mais"), ("", [one, one], 400, "dois itens ou mais"), (one, [one, "nao-ha"], 404, "Um dos itens não existe mais."), (one, [one, home["id"]], 400, "do mesmo tipo: da casa, bens ou consumíveis"),
                                      (self.c["id"], [one, self.b["id"]], 400, "precisa ser um dos escolhidos")):
            with self.subTest(ids=ids):
                self.assertApiError(code_id, S.merge_items, stays, ids, msg_part=sentence)
        self.assertTrue(all(self.item(i) for i in self.ids), "nada mudou")
        self.assertEqual(S.deleted_list(), [])

    def test_o_desfazer_devolve_tudo(self):
        self.b["photos"], self.b["zone"] = [self.photo("foto-b.jpg")], "Mesa"
        self.store.save()
        before, brands = copy.deepcopy(self.store.data["items"]), copy.deepcopy(self.store.data.get("lastSeqs"))
        r = S.merge_items(self.c["id"], self.ids, "Ana")
        self.assertEqual({i["id"] for i in S.merge_undo(r["codigo"])}, set(self.ids))
        self.assertEqual(self.store.data["items"], before, "os itens, o que cada um tinha e a ordem")
        self.assertEqual(S.read_json(S.DATA_FILE)["items"], before)
        self.assertEqual(S.deleted_list(), [])
        self.assertApiError(404, S.merge_undo, r["codigo"], msg_part="Não dá mais para desfazer")
        self.assertApiError(404, S.merge_undo, None, msg_part="Dados › Apagados")
        new_item = self.store.create_items([{"room": "sala", "name": "Outro"}], "Ana")[0]
        self.assertNotIn(new_item["seq"], [i["seq"] for i in before if i["room"] == "sala"], "o código de ninguém se repete")
        self.assertTrue(brands is None or isinstance(brands, dict))

    def test_somar_nao_muda_o_valor_de_hoje(self):
        """R$ 2.000 de 5 anos atrás com R$ 2.000 de hoje ficavam R$ 4.000 de 5 anos atrás. A data do total é a que faz ele valer hoje o que os dois
        valiam, a menos de um dia de perda."""
        today, rates = S.date.today(), {"eletronicos": 20, "moveis": 10, "colecao": 0, "imoveis": -5}
        day = lambda years: (today - timedelta(days=round(years * 365.25))).isoformat() + "T00:00:00-03:00"  # noqa: E731
        cases = (("a mesma categoria", rates, [("eletronicos", 2000, 5), ("eletronicos", 2000, 0)]),
                 ("cada um perde num ritmo", rates, [("moveis", 3000, 4), ("eletronicos", 1000, 2), ("colecao", 700, 6)]),
                 ("só um tem valor, de outra categoria", rates, [("moveis", 0, 1), ("eletronicos", 1500, 3)]),
                 ("um sem data", rates, [("moveis", 900, 3), ("moveis", 400, None)]), ("valorizam", rates, [("imoveis", 90000, 8), ("imoveis", 10000, 1)]),
                 ("sem o GerencIA", None, [("moveis", 500, 6), ("moveis", 800, 1)]))
        for name, tx, items in cases:
            with self.subTest(name), mock.patch.object(S, "gerencia_rates", lambda tx=tx: tx):
                created_list = self.store.create_items([{"room": "sala", "name": f"{name} {n}", "cat": c, "value": v} for n, (c, v, _d) in enumerate(items)], "Ana")
                for it, (_c, _v, years) in zip(created_list, items, strict=True):
                    it["valueAt"] = day(years) if years is not None else None
                    it["createdAt"] = it["createdAt"] if years is not None else None
                before = copy.deepcopy(self.store.data["items"])
                was_valid, rate = sum(S.item_today(i, tx or {}) for i in created_list), (tx or {}).get(items[0][0], 10)
                r = S.merge_items(created_list[0]["id"], [i["id"] for i in created_list], "Ana")
                self.assertEqual(r["item"]["value"], sum(v for _c, v, _d in items), "o total gravado é a soma")
                one_day = r["item"]["value"] * abs(1 - (1 - rate / 100) ** (1 / 365.25)) + 0.01
                self.assertLess(abs(S.item_today(r["item"], tx or {}) - was_valid), one_day, name)
                S.merge_undo(r["codigo"])
                self.assertEqual(self.store.data["items"], before, "o Desfazer devolve o valor e a data de cada um")

    def test_a_data_que_ja_serve_fica(self):
        """A da compra (à meia-noite, a que o relatório para o seguro mostra) só muda quando a conta pede."""
        purchase, rates = "2024-03-10T00:00:00-03:00", {"moveis": 10, "colecao": 0, "vestuario": 100}
        for cat, other in (("moveis", purchase), ("colecao", "2020-01-01T00:00:00-03:00"), ("vestuario", "2020-01-01T00:00:00-03:00")):
            with self.subTest(cat), mock.patch.object(S, "gerencia_rates", lambda: rates):
                x, y = self.store.create_items([{"room": "sala", "name": n, "cat": cat, "value": 300} for n in ("Um", "Outro")], "Ana")
                x["valueAt"], y["valueAt"] = purchase, other
                self.assertEqual(S.merge_items(x["id"], [x["id"], y["id"]])["item"]["valueAt"], purchase)
        x, y = self.store.create_items([{"room": "sala", "name": n} for n in ("Sem valor", "Também sem")], "Ana")
        was = x["valueAt"]
        self.assertEqual(S.merge_items(x["id"], [x["id"], y["id"]])["item"]["valueAt"], was, "nenhum tem valor")
        x, y = self.store.create_items([{"room": "sala", "name": "Quase não perde", "cat": "moveis", "value": 10}, {"room": "sala", "name": "Perde muito", "cat": "texteis", "value": 5000}], "Ana")
        y["valueAt"] = "2006-01-01T00:00:00-03:00"
        with mock.patch.object(S, "gerencia_rates", lambda: {"moveis": 0.01, "texteis": 60}):
            self.assertEqual(S.merge_items(x["id"], [x["id"], y["id"]])["item"]["valueAt"][:10], "2000-01-01", "a data de um valor não passa de 2000")

    def test_o_mesmo_item_e_o_desfazer(self):
        """A mesma luminária cadastrada três vezes continua sendo uma; o Desfazer devolve cada uma."""
        before = copy.deepcopy(self.store.data["items"])
        r = S.merge_items(self.c["id"], self.ids, "Ana", total=False)
        it = self.item(self.c["id"])
        self.assertEqual((it["qty"], it["value"], it["valueAt"]), ("2", 100, self.a.get("valueAt") or self.a["createdAt"]), "a quantidade dela; o valor da primeira que tem")
        self.assertEqual((r["veio"]["qtd"], r["veio"]["valor"], it["details"], len(it["joined"])), ("2", 100, "Preta", 2))
        S.merge_undo(r["codigo"])
        self.assertEqual(self.store.data["items"], before)

    def test_o_desfazer_depois_de_mudar_o_que_ficou(self):
        r = S.merge_items(self.a["id"], self.ids[:2])
        self.store.data["items"][-2]["updatedAt"] = "2026-11-04T23:00:00-03:00"
        self.assertEqual(self.item(self.a["id"])["updatedAt"], "2026-11-04T23:00:00-03:00")
        self.assertApiError(409, S.merge_undo, r["codigo"], msg_part="O item mudou depois de juntar.")
        self.assertEqual(len(S.deleted_list()), 1)

    def test_o_desfazer_com_um_que_ja_voltou_ou_sem_o_comodo(self):
        """Quem já foi trazido de volta dos Apagados não pode entrar outra vez, e quem não tem mais o cômodo não fica solto."""
        r = S.merge_items(self.a["id"], self.ids[:2])
        S.bring_back(S.deleted_list()[0]["id"])
        before = copy.deepcopy(self.store.data["items"])
        self.assertApiError(409, S.merge_undo, r["codigo"], msg_part="Apagados")
        self.assertEqual(self.store.data["items"], before)
        self.assertEqual([i["id"] for i in self.store.data["items"]].count(self.b["id"]), 1)
        room = self.store.create_room({"name": "Despensa"})
        lamp = self.store.create_items([{"room": room["id"], "name": "Luminária da despensa"}], "Ana")[0]
        r = S.merge_items(self.a["id"], [self.a["id"], lamp["id"]])
        self.store.delete_room(room["id"])
        self.assertApiError(409, S.merge_undo, r["codigo"], msg_part="Apagados")
        self.assertIsNone(self.item(lamp["id"]))

    def test_o_mesmo_item_nao_muda_a_data_do_valor(self):
        """Sem somar, o valor é o da que fica, com o dia dela: a data não é refeita como na soma."""
        x, y = self.store.create_items([{"room": "sala", "name": n, "cat": "moveis", "value": 300} for n in ("Mesa", "Mesa de novo")], "Ana")
        x["valueAt"], y["valueAt"] = "2024-03-10T00:00:00-03:00", "2016-03-10T00:00:00-03:00"
        with mock.patch.object(S, "gerencia_rates", lambda: {"moveis": 10}):
            it = S.merge_items(x["id"], [x["id"], y["id"]], "Ana", total=False)["item"]
        self.assertEqual((it["value"], it["valueAt"]), (300, "2024-03-10T00:00:00-03:00"))

    def test_sem_gravar_nada_muda(self):
        before = copy.deepcopy(self.store.data["items"])
        self.store.save()
        with mock.patch.object(S, "write_json_atomic", side_effect=OSError("disco cheio")), self.assertRaises((OSError, S.ApiError)):
            S.merge_items(self.a["id"], self.ids)
        self.assertEqual([i["name"] for i in self.store.data["items"]], [i["name"] for i in before])
        self.assertEqual((S.deleted_list(), S.MERGED), ([], {}))

    def test_so_os_ultimos_se_desfazem(self):
        codes = []
        with mock.patch.object(S, "MERGED_MAX", 2):
            for n in range(3):
                x, y = self.store.create_items([{"room": "sala", "name": f"Par {n}"}] * 2, "Ana")
                codes.append(S.merge_items("", [x["id"], y["id"]])["codigo"])
        self.assertEqual(list(S.MERGED), codes[1:])

    def test_quem_foi_trocado_por_um_que_saiu(self):
        stale, x, y = self.consumables("Sabão de antes", "Sabão neutro", "Sabao neutro 500 ml")
        stale.update(archived="2026-09-01", replacedBy=y["id"])
        r = S.merge_items(x["id"], [x["id"], y["id"]])
        self.assertEqual(self.item(stale["id"])["replacedBy"], x["id"], "«substituído por» aponta para o que ficou")
        S.merge_undo(r["codigo"])
        self.assertEqual(self.item(stale["id"])["replacedBy"], y["id"])
        r = S.merge_items(x["id"], [x["id"], y["id"]])
        self.store.archive_item(stale["id"], False, "Ana")
        S.merge_undo(r["codigo"])
        self.assertNotIn("replacedBy", self.item(stale["id"]), "voltou a ser usado depois de juntar: o Desfazer não diz que foi substituído")

    def test_trazer_de_volta_um_so(self):
        S.merge_items(self.a["id"], self.ids)
        target = next(x for x in S.deleted_list() if x["item"] == self.b["id"])
        S.bring_back(target["id"])
        self.assertEqual(self.item(self.b["id"])["name"], "Luminaria preta")
        self.assertEqual([j["id"] for j in self.item(self.a["id"])["joined"]], [self.c["id"]], "o que ficou não responde mais por ele")
        S.bring_back(S.deleted_list()[0]["id"])
        self.assertNotIn("joined", self.item(self.a["id"]))

    def test_entra_e_sai_do_arquivo(self):
        S.merge_items(self.a["id"], self.ids)
        d = json.loads(json.dumps(self.store.data))
        d["items"][0]["joined"] = [{"id": "../fora", "name": "x"}]
        cleaned = S.Store.check_inventory(d)
        by = {i["id"]: i for i in cleaned["items"]}
        self.assertEqual([j["id"] for j in by[self.a["id"]]["joined"]], [self.b["id"], self.c["id"]])
        self.assertNotIn("joined", cleaned["items"][0])

    def test_vendido_ou_apagado_continua_com_os_nomes_de_antes(self):
        S.merge_items(self.a["id"], self.ids)
        has = self.item(self.a["id"])["joined"]
        deleted = self.store.delete_item(self.a["id"])
        back, = self.store.create_items([{**deleted, "_restore": True}], "Ana", restore=True)
        self.assertEqual(back["joined"], has, "o Desfazer do Apagar")
        self.store.sell_item(self.a["id"], 50, "2026-11-01", "Ana")
        d = json.loads(json.dumps(self.store.data))
        self.assertEqual([v.get("joined") for v in S.Store.check_inventory(d)["sold"]], [has], "e no backup, também o vendido")

    def test_a_janela_mostra_antes_o_mesmo(self):
        self.b["photos"] = [self.photo("foto-b.jpg")]
        p = S.merge_before(self.ids)
        self.assertEqual(p["fica"], self.b["id"])
        self.assertEqual(p["opcoes"][self.a["id"]], {"vem": "1 foto e a observação", "qtd": "4", "valor": 180, "mesmo": {"qtd": "1", "valor": 100}})
        self.assertEqual(p["opcoes"][self.b["id"]]["vem"], "os detalhes")
        self.assertEqual([p["opcoes"][i["id"]]["mesmo"] for i in (self.b, self.c)], [{"qtd": "1", "valor": 80}, {"qtd": "2", "valor": 100}], "sem valor, o do primeiro")
        for total in (True, False):  # o que a janela mostrou é o que fica gravado
            for i in self.ids:
                r, o = S.merge_items(i, self.ids, None, total), p["opcoes"][i]
                account = o if total else o["mesmo"]
                self.assertEqual((r["vem"], r["item"]["qty"], r["item"]["value"]), (o["vem"], account["qtd"], account["valor"]), (i, total))
                S.merge_undo(r["codigo"])

    def test_nos_consumiveis_a_janela_nao_fala_da_quantidade(self):
        x, y = self.consumables("Sabão neutro", "Detergente de coco")
        self.assertEqual({(o["qtd"], o["valor"], o["mesmo"]) for o in S.merge_before([x["id"], y["id"]])["opcoes"].values()}, {(None, None, None)})

    def test_o_que_esta_desligado_nao_se_fala(self):
        self.store.settings.update(zones=False, garantia=True, anexos=True)
        self.b.update(zone="Mesa", warranty="2027-01-01", anexos=[{"file": "n.pdf", "name": "Nota", "at": "2026-01-01"}], brand="Marca Um")
        self.assertEqual(S.merge_before(self.ids[:2])["opcoes"][self.a["id"]]["vem"], "1 anexo, a observação e a garantia", "sem zonas e sem a busca do item")
        self.store.settings.update(zones=True, garantia=False, anexos=False)
        self.assertEqual(S.merge_before(self.ids[:2])["opcoes"][self.a["id"]]["vem"], "a observação e a zona")
        S.merge_items(self.a["id"], self.ids[:2])
        it = self.item(self.a["id"])
        self.assertEqual((it["warranty"], it["brand"], len(it["anexos"])), ("2027-01-01", "Marca Um", 1), "vem do mesmo jeito")


class StoredById(Base):
    def test_os_recursos_o_parecer_e_o_preco(self):
        sig = {i["id"]: S.item_sig(i) for i in (self.a, self.b, self.c)}
        a, b, c = self.ids
        self.writes(S.REC_FILE, {b: {"at": "x", "sig": sig[b], "recursos": [{"nome": "Dimerizável"}]}, c: {"at": "x", "sig": sig[c], "recursos": [{"nome": "Outro"}]}})
        self.writes(S.PAR_FILE, {a: {"at": "x", "sig": "de antes", "nota": 3}, b: {"at": "y", "sig": sig[b], "nota": 9}})
        self.writes(S.MARKET_FILE, {a: {"at": "x", "sig": sig[a], "preco_medio": 120}, b: {"at": "y", "sig": sig[b], "preco_medio": 90}})
        was = [self.le(x) for x in (S.REC_FILE, S.PAR_FILE, S.MARKET_FILE)]
        self.a["details"] = ""  # sem detalhes: ganha os de outro, e a chave do que está guardado muda junto
        self.b["details"] = "Preta, com regulagem"
        was[0][b]["sig"] = was[1][b]["sig"] = was[2][b]["sig"] = S.item_sig(self.b)
        was[2][a]["sig"] = S.item_sig(self.a)
        for file, d in zip((S.REC_FILE, S.PAR_FILE, S.MARKET_FILE), was):
            self.writes(file, d)
        r = S.merge_items(a, self.ids)
        self.assertEqual(self.item(a)["details"], "Preta, com regulagem")
        self.assertEqual(S.rec_of(a)["recursos"], [{"nome": "Dimerizável"}], "do primeiro que tem")
        self.assertEqual((S.par_of(a)["nota"], S.market_of(a)["preco_medio"]), (9, 120), "o que não vale mais dá lugar; o dele, se vale, fica")
        S.merge_undo(r["codigo"])
        self.assertEqual([self.le(x) for x in (S.REC_FILE, S.PAR_FILE, S.MARKET_FILE)], was)

    def news(self, title, data, **k):
        return {"titulo": title, "data": data, "tipo": "atualizacao", "fonte": "", **k}

    def test_as_novidades(self):
        a, b, c = self.ids
        d = {"itens": {a: {"at": "2026-10-01T08:00:00", "sig": S.item_sig(self.a), "news": {"novidades": [self.news("Firmware 1.0", "2026-08")]}},
                       b: {"at": "2026-10-20T08:00:00", "sig": S.item_sig(self.b), "news": {"resumo": "Em linha", "novidades": [self.news("Firmware 2.0", "2026-10")]}},
                       c: {"at": "2026-09-01T08:00:00", "sig": S.item_sig(self.c),
                           "news": {"novidades": [self.news("Recall do carregador", "2026-09", nova=True), self.news("Cor nova", "2025-01"), self.news("Firmware 2.0", "2026-10", nova=True)]}}},
             "triagem": {b: {"sig": S.item_sig(self.b), "conferir": True}}, "apagadas": {a: ["um"], c: ["dois", "um"]}}
        self.writes(S.NEWS_FILE, {**S.news_read(), **d})
        was = S.news_read()
        r = S.merge_items(a, self.ids)
        n = S.news_of(a)
        self.assertEqual((n["at"], n["news"]["resumo"]), ("2026-10-20T08:00:00", "Em linha"), "a conferência mais nova")
        self.assertEqual([x["titulo"] for x in n["news"]["novidades"]], ["Firmware 2.0", "Recall do carregador"], "com a que ninguém leu dos outros, sem repetir")
        read_data = S.news_read()
        self.assertEqual(read_data["itens"][a]["sig"], S.item_sig(self.item(a)))
        self.assertEqual((read_data["triagem"][a], sorted(read_data["apagadas"][a])), ({"sig": S.item_sig(self.item(a)), "conferir": True}, ["dois", "um"]))
        S.merge_undo(r["codigo"])
        after = S.news_read()
        self.assertEqual({k: after[k] for k in ("itens", "triagem", "apagadas")}, {k: was[k] for k in ("itens", "triagem", "apagadas")})

    def test_o_aviso_nao_se_repete(self):
        a, b, _c = self.ids
        self.b["warranty"] = "2026-11-20"
        self.writes(S.WARRANTIES_FILE, {"dia": "2026-11-03", "avisadas": {b: "2026-11-20"}})
        self.writes(S.SEARCH_FILE, {"avisos_itens": {b: {"em": "2026-10-01", "de": "recall"}}})
        r = S.merge_items(a, self.ids[:2])
        self.assertEqual(self.le(S.WARRANTIES_FILE)["avisadas"][a], "2026-11-20")
        self.assertEqual(self.le(S.SEARCH_FILE)["avisos_itens"][a], {"em": "2026-10-01", "de": "recall"})
        S.merge_undo(r["codigo"])
        self.assertEqual(self.le(S.WARRANTIES_FILE)["avisadas"], {b: "2026-11-20"})
        self.assertEqual(self.le(S.SEARCH_FILE)["avisos_itens"], {b: {"em": "2026-10-01", "de": "recall"}})

    def test_um_arquivo_estragado_nao_impede(self):
        for doc in ("recursos", "pareceres", "precos_mercado"):
            spoil(doc)
        for file in (S.WARRANTIES_FILE, S.SEARCH_FILE):
            helpers.write_file(file, "[1")
        r = S.merge_items(self.a["id"], self.ids)
        self.assertEqual(len(S.merge_undo(r["codigo"])), 3)
        with mock.patch.object(S, "_merge_stored", side_effect=OSError("disco cheio")):
            r = S.merge_items(self.a["id"], self.ids)
        self.assertIsNone(self.item(self.b["id"]), "os itens já estão juntos")
        with mock.patch.object(S, "_restore_stored", side_effect=OSError("disco cheio")):
            self.assertEqual(len(S.merge_undo(r["codigo"])), 3)

    def test_o_arquivo_que_sumiu_antes_do_desfazer(self):
        self.writes(S.PAR_FILE, {self.b["id"]: {"at": "y", "sig": S.item_sig(self.b), "nota": 9}})
        r = S.merge_items(self.a["id"], self.ids)
        S.DATABASE.delete("pareceres")
        S.merge_undo(r["codigo"])
        self.assertFalse(S.DATABASE.exists("pareceres"))


class InOtherApps(Base):
    """Quem ficou responde também pelos nomes e pelos ids de quem entrou nele, e um consumível, pelos nomes que já teve."""

    def change(self, it, **b):
        """Mudar um item que já tinha o nome dele há mais de um dia."""
        self.store.name_since.pop(it["id"], None)
        self.store.item(it["id"])["createdAt"] = "2026-01-05T09:00:00-03:00"
        return self.store.update_item(it["id"], b, "Ana")

    def read_from_there(self, route):
        h = mock.Mock()
        route(h, {})
        return h.send_json.call_args.args[0]

    def test_o_nome_de_antes_de_um_consumivel(self):
        sponge, salt = self.consumables("Esponja de aço", "Sal")
        change = self.change
        change(sponge, name="Palha")
        change(sponge, name="palha")
        change(sponge, name="Palha de aço")
        self.assertEqual(self.item(sponge["id"])["oldNames"], ["Esponja de aço", "palha"], "só a maiúscula não é outro nome")
        self.assertEqual([i["id"] for i in S.by_name(self.store.data["items"], "esponja de ACO")], [sponge["id"]])
        self.assertEqual(S._consumable_by_name("Esponja de aço")["id"], sponge["id"])
        change(sponge, name="Esponja de aço")
        self.assertEqual(self.item(sponge["id"])["oldNames"], ["palha", "Palha de aço"], "o nome de hoje não é um de antes")
        change(self.a, name="Abajur")
        self.assertNotIn("oldNames", self.item(self.a["id"]), "só dos consumíveis")
        change(salt, name="Palha de aço")
        by = {c["nome"]: c.get("tambem") for c in self.read_from_there(S.r_integration_consumables)["consumiveis"]}
        self.assertEqual((by["Esponja de aço"], by["Palha de aço"]), (["palha"], ["Sal"]), "sem o nome que outro usa hoje")

    def test_1_226_2_o_nome_errado_ja_corrigido_nao_vale(self):
        """O nome que durou menos de um dia era um engano: a ficha do detergente dizia que ele estava na lista quando era o sabão."""
        it = self.consumables("Detergente")[0]
        self.change(it, name="Sabão em pó")
        self.store.update_item(it["id"], {"name": "Detergente"}, "Ana")
        self.assertEqual(self.item(it["id"])["oldNames"], [])
        new_item = self.consumables("Sabao")[0]
        self.store.update_item(new_item["id"], {"name": "Detergente de coco"}, "Ana")
        self.assertEqual(self.item(new_item["id"])["oldNames"], [], "o nome errado ao cadastrar")
        for pie in (None, "", "ontem", "2026-01-05T09:00:00"):
            self.assertFalse(S.with_less_than_a_day(pie))
        with mock.patch.object(S, "now_iso", lambda: "2026-11-04T10:00:00-03:00"):
            self.assertEqual([S.with_less_than_a_day(f"2026-11-03T{t}-03:00") for t in ("10:00:01", "10:00:00", "09:00:00")], [True, False, False], "24 horas, na hora certa")

    def test_quem_foi_juntado(self):
        stays, leaves = self.consumables("Pilha AA", "Pilhas alcalinas")
        self.change(leaves, name="Pilhas comuns")
        S.merge_items(stays["id"], [stays["id"], leaves["id"]])
        by = {c["nome"]: c for c in self.read_from_there(S.r_integration_consumables)["consumiveis"]}
        self.assertEqual(by["Pilha AA"]["tambem"], ["Pilhas alcalinas", "Pilhas comuns"])
        self.assertEqual(S._consumable_by_name("Pilhas alcalinas")["id"], stays["id"])
        S.merge_items(self.a["id"], [self.a["id"], self.b["id"]])
        by = {i["id"]: i for i in self.read_from_there(S.r_integration_items)["itens"]}
        self.assertEqual((by[self.a["id"]]["juntados"], "juntados" in by[self.c["id"]]), ([self.b["id"]], False))
        # o que saiu volta dos Apagados: o outro não responde mais pelos nomes dele
        S.bring_back(next(x for x in S.deleted_list() if x["item"] == leaves["id"])["id"])
        by = {c["nome"]: c.get("tambem") for c in self.read_from_there(S.r_integration_consumables)["consumiveis"]}
        self.assertEqual((by["Pilha AA"], by["Pilhas comuns"]), (None, ["Pilhas alcalinas"]))

    def test_os_nomes_que_vem_de_um_arquivo(self):
        self.assertEqual(J.clean_names(["  Um  ", "um", 3, "", "Dois", "DOIS ", "Hoje"], "hoje"), ["um", "DOIS"])
        self.assertEqual(J.clean_names([str(n) for n in range(9)]), ["4", "5", "6", "7", "8"])
        self.assertEqual((J.clean_names("x"), J.clean_names(None)), ([], []))
        i = {"name": "Sal", "oldNames": ["Sal", "Sal grosso", 4]}
        S._beside_file(i)
        self.assertEqual(i, {"name": "Sal", "oldNames": ["Sal grosso"]})
        i = {"name": "Sal", "oldNames": "x"}
        S._beside_file(i)
        self.assertEqual(i, {"name": "Sal"})
        mel = self.consumables("Mel")[0]
        self.change(mel, name="Mel de flores")
        before = dict(self.item(mel["id"]))
        self.store.delete_item(mel["id"])
        self.assertEqual(self.store.create_items([before], "Ana", restore=True)[0]["oldNames"], ["Mel"], "o Desfazer do Apagar")


class InResolvia(Base):
    def setUp(self):
        super().setUp()
        self.file = os.path.join(tempfile.mkdtemp(prefix="inv-jt-"), "integracao.json")
        for target, new_item in (("RESOLVIA_FILE", self.file), ("LINK_FILE", self.file + ".fila")):
            p = mock.patch.object(S, target, new_item)
            p.start()
            self.addCleanup(p.stop)
        S._rv.update(mtime=None, info=None)
        self.ha = self.fake_ha()
        a, b, _c = self.ids
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump({"app": "ResolvIA", "nome": "ResolvIA", "equipamentos": {"lista": [], "tarefas": {
                "todo.casa": {"trocar a lampada": b, "limpar": [a, b, "outro"], "varrer": "outro"}, "light.x": {"y": b}, "todo.torta": 3}}}, f)

    def test_as_tarefas_mudam_de_item(self):
        a, b, _c = self.ids
        r = S.merge_items(a, [a, b])
        ev = [e[1] for e in self.ha.events if e[0] == "resolvia_comodo"]
        base = {"entity_id": "todo.casa", "origem": "InventarIA"}
        self.assertEqual(ev, [{**base, "tarefa": "trocar a lampada", "equipamento": a}, {**base, "tarefa": "limpar", "equipamento": [a, "outro"]}])
        # Com o ResolvIA fechado, ficam guardadas e já valem na ficha; o Desfazer troca as guardadas
        self.assertEqual([(x["chave"], x["ev"]["equipamento"]) for x in S._link_queue()], [("trocar a lampada", a), ("limpar", [a, "outro"])])
        self.assertEqual(S._enabled_items("todo.casa", "limpar"), [a, "outro"])
        S.merge_undo(r["codigo"])
        self.assertEqual(S._link_queue(), [], "o arquivo do ResolvIA já está assim")
        ev = [e[1] for e in self.ha.events if e[0] == "resolvia_comodo"][2:]
        self.assertEqual(ev, [{**base, "tarefa": "trocar a lampada", "equipamento": b}, {**base, "tarefa": "limpar", "equipamento": [a, b, "outro"]}])

    def test_sem_o_home_assistant_a_ficha_acha_as_de_antes(self):
        a, b, _c = self.ids
        with mock.patch.object(S, "ha_request", side_effect=S.ApiError(502, "sem resposta")) as asks:
            S.merge_items(a, [a, b])
        self.assertEqual(asks.call_count, 1, "na primeira que falha, para")
        self.ha.todo_items["todo.casa"] = [{"summary": "Trocar a lâmpada", "uid": "u1", "status": "needs_action"}, {"summary": "Varrer", "uid": "u2", "status": "needs_action"}]
        self.ha.states += [{"entity_id": "todo.casa", "state": "2", "attributes": {"friendly_name": "Casa", "supported_features": 17}}]
        names = json.dumps(S.resolvia_tasks(a), ensure_ascii=False)
        self.assertIn("Trocar a lâmpada", names)
        self.assertNotIn("Varrer", names)


class PreviousNames(Base):
    def test_pelo_nome(self):
        x, y = self.consumables("Sabão neutro", "Sabonete líquido")
        items = [x, {**y, "joined": [{"id": "z", "name": "Sabao  neutro"}, {"id": "w", "name": "Detergente"}]}]
        self.assertEqual([i["id"] for i in S.by_name(items, "sabão NEUTRO")], [x["id"]], "quem tem o nome vem antes")
        self.assertEqual([i["id"] for i in S.by_name(items, "Detergente")], [y["id"]])
        self.assertEqual((S.by_name(items, ""), S.by_name(items, None), S.by_name(items, "Outro")), ([], [], []))

    def test_o_gosto_que_vem_do_economia(self):
        x, y = self.consumables("Sabão neutro", "Detergente de coco")
        S.merge_items(x["id"], [x["id"], y["id"]])
        self.store.outside_taste({"nome": "detergente de coco", "gosto": "amei"}, "Ana")
        self.assertEqual(self.item(x["id"])["gosto"]["v"], "amei")

    def test_as_compras_dos_dois_nomes(self):
        it = {"name": "Sabão neutro", "joined": [{"id": "a", "name": "Detergente"}, {"id": "b", "name": "sabao neutro"}, {"id": "c", "name": "Sabão em pó"}]}
        c = {"vezes": 2, "ultima": "2026-10-01", "compras": ["2026-10-01", "2026-09-01"], "item": "Sabão neutro", "na_lista": False}
        la = {"Detergente": {"item": "Detergente", "vezes": 3, "ultima": "2026-10-20", "compras": ["2026-10-20", "2026-09-01", "2026-08-01", "2026-07-01", "2026-06-01"]},
              "Sabão em pó": {"item": "Sabão neutro", "vezes": 2, "ultima": "2026-10-01", "compras": ["2026-10-01"]}}
        with mock.patch.object(S, "economia_request", side_effect=lambda m, q, **k: la[S.urllib.parse.unquote(q[len("?nome="):])]) as asks:
            r = S._merged_purchases(it, dict(c))
        self.assertEqual(asks.call_count, 2, "o mesmo nome não se pergunta de novo")
        self.assertEqual((r["vezes"], r["ultima"], r["compras"], r["item"]),
                         (5, "2026-10-20", ["2026-10-20", "2026-10-01", "2026-09-01", "2026-08-01", "2026-07-01"], "Sabão neutro"))
        with mock.patch.object(S, "economia_request", side_effect=S.ApiError(502, "sem resposta")):
            self.assertEqual(S._merged_purchases(it, dict(c)), c)


    def test_as_anotacoes_dos_que_entraram(self):
        S.merge_items(self.a["id"], self.ids)
        self.store.settings["memoria"] = True
        block = lambda x: {"bloco_id": x, "bloco": f"Bloco {x}", "folhas": 1}  # noqa: E731
        la = {self.a["id"]: ["um"], self.b["id"]: ["dois", "um"], self.c["id"]: ["tres"]}
        h = mock.Mock()
        with mock.patch.object(S, "memoria_on", return_value=True), \
             mock.patch.object(S, "memoria_request", side_effect=lambda i: {"ligado": True, "anotacoes": [block(x) for x in la[i]]}):
            S.r_memory_notes(h, {"item": [self.a["id"]]})
        r = h.send_json.call_args[0][0]
        self.assertEqual(([x["bloco_id"] for x in r["anotacoes"]], r["ligado"]), (["um", "dois", "tres"], True), "as do que ficou primeiro, sem repetir")
        with mock.patch.object(S, "memoria_on", return_value=True), mock.patch.object(S, "memoria_request", return_value={"ligado": False, "anotacoes": [block("x")]}):
            S.r_memory_notes(h, {"item": [self.a["id"]]})
        self.assertEqual(h.send_json.call_args[0][0], {"anotacoes": [], "ligado": False})


class InCorrerIA(Base):
    def use(self, name, **a):
        return F.call_fn(name, a, ANA, "Claude")

    def test_juntar_e_trazer_de_volta(self):
        r = self.use("juntar_itens", ids=[self.a["id"], self.b["id"]], fica=self.a["id"])
        self.assertIn("Juntado em Luminária de mesa (", r)
        self.assertIn("Do outro: a observação.", r)
        self.assertIn(f"inventario_trazer_de_volta com o id {self.b['id']} devolve com tudo.", r)
        view = json.loads(self.use("ver_item", id=self.b["id"]))
        self.assertEqual((view["id"], view["recebeu"], view["quantidade"], view["valor"]), (self.a["id"], ["Luminaria preta"], "2", 180), "o id de antes leva ao que ficou")
        self.assertIn("De volta em ", self.use("trazer_de_volta", id=self.b["id"]))
        self.assertNotIn("recebeu", json.loads(self.use("ver_item", id=self.a["id"])))

    def test_varios_pelo_codigo_e_o_mais_completo(self):
        r = self.use("juntar_itens", ids=[self.store.tag(self.c), self.store.tag(self.b), self.a["id"]])
        self.assertIn("Juntado em Luminária de mesa (", r)
        self.assertIn("Dos outros: a observação.", r)
        self.assertIn("quantidade 4", r)
        self.assertIn(f"devolve os outros ({self.c['id']}, {self.b['id']}).", r)

    def test_a_busca_acha_pelo_nome_de_antes(self):
        x, y = self.consumables("Sabão neutro", "Detergente de coco")
        self.use("juntar_itens", ids=[x["id"], y["id"]], fica=x["id"])
        did_find = json.loads(self.use("buscar_itens", texto="detergente coco"))
        self.assertEqual([i["id"] for i in did_find["itens"]], [x["id"]])
        self.assertIn("Sabão neutro", self.use("comprei", id=y["id"]))
        self.assertEqual(consumables._cons_by("Detergente de coco")["id"], x["id"])

    def test_somar_ou_o_mesmo_item(self):
        """A IA diz se são unidades diferentes ou a mesma coisa cadastrada mais de uma vez."""
        r = self.use("juntar_itens", ids=[self.a["id"], self.b["id"]], fica=self.a["id"], quantidade="mesmo_item")
        self.assertIn("Juntado em Luminária de mesa (", r)
        view = json.loads(self.use("ver_item", id=self.a["id"]))
        self.assertEqual((view.get("quantidade", "1"), view["valor"]), ("1", 100))
        self.use("juntar_itens", ids=[self.a["id"], self.c["id"]], fica=self.a["id"], quantidade="somar")
        self.assertEqual(json.loads(self.use("ver_item", id=self.a["id"]))["quantidade"], "3")

    def test_o_que_nao_da(self):
        for args, sentence in (({"ids": "x"}, "numa lista"), ({"ids": [self.a["id"]]}, "dois itens ou mais"), ({"ids": [self.a["id"], "nao-ha"]}, "não encontrado"),
                            ({"ids": [self.a["id"], self.b["id"]], "quantidade": "metade"}, "somar ou mesmo_item"),
                            ({"ids": [self.a["id"], self.b["id"]], "fica": self.c["id"]}, "um dos escolhidos")):
            with self.subTest(args=args), self.assertRaises(values.ToolError) as e:
                self.use("juntar_itens", **args)
            self.assertIn(sentence, str(e.exception))

    def test_a_ferramenta(self):
        f = next(x for x in definitions.item_list(only_enabled=True) if x["nome"] == "juntar_itens")
        self.assertEqual((f["entrada"]["required"], f["entrada"]["properties"]["ids"]["minItems"]), (["ids"], J.MIN))
        self.assertNotIn("maxItems", f["entrada"]["properties"]["ids"])
