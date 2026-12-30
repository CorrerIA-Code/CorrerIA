"""O Amei e o Odiei dos consumíveis. O Store (set_taste, o Desfazer, o que um item da casa não tem), o que vai ao EconomIA em
/api/integracao/consumiveis (gostos, também dos arquivados), a IA (gosto_consumivel, buscar_itens com gosto, ver o porquê)."""
import json
from unittest import mock

from _boot import UnitBase, server as S

from ai import tools_inventaria as F
from assistant import values_inventaria as values  # noqa: E402

ANA = {"id": "person.ana", "nome": "Ana"}


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings["consumiveis"] = True
        self.area = self.store.create_room({"kind": "consumiveis"})
        self.sab, self.battery, self.cream = self.store.create_items([
            {"room": self.area["id"], "name": "Sabonete Aurora", "cat": "c-higiene", "dur": 30},
            {"room": self.area["id"], "name": "Pilhas Rex"},
            {"room": self.area["id"], "name": "Creme Mimi", "cat": "c-higiene"}], "Ana")

    def call_fn(self, name, args):
        return F.call_fn(name, args, ANA, "CorrerIA")


class Store(Base):
    def test_amei_com_o_porque_e_quem(self):
        it = self.store.set_taste(self.sab["id"], {"gosto": "amei", "porque": "  não resseca   a pele "}, "Ana")
        g = it["gosto"]
        self.assertEqual((g["v"], g["por"], g["by"]), ("amei", "não resseca a pele", "Ana"))
        self.assertTrue(g["at"])
        # só o porquê muda: o quando e o quem ficam
        it2 = self.store.set_taste(self.sab["id"], {"gosto": "amei", "porque": "cheiro suave"}, "Beto")
        self.assertEqual((it2["gosto"]["por"], it2["gosto"]["at"], it2["gosto"]["by"]), ("cheiro suave", g["at"], "Ana"))
        # sem porque, o de antes fica
        self.assertEqual(self.store.set_taste(self.sab["id"], {"gosto": "amei"}, "Ana")["gosto"]["por"], "cheiro suave")
        # porque vazio apaga
        self.assertNotIn("por", self.store.set_taste(self.sab["id"], {"gosto": "amei", "porque": ""}, "Ana")["gosto"])

    def test_odiei_troca_e_tirar(self):
        self.store.set_taste(self.sab["id"], {"gosto": "amei", "porque": "macio"}, "Ana")
        it = self.store.set_taste(self.sab["id"], {"gosto": "odiei"}, "Beto")
        self.assertEqual(it["gosto"]["v"], "odiei")
        self.assertNotIn("por", it["gosto"], "o porquê do Amei não vale no Odiei")
        self.assertEqual(it["gosto"]["by"], "Beto")
        self.assertNotIn("gosto", self.store.set_taste(self.sab["id"], {"gosto": ""}, "Ana"))

    def test_o_desfazer_volta_quando_e_quem(self):
        it = self.store.set_taste(self.sab["id"], {"gosto": "amei", "porque": "macio", "at": "2026-01-02T10:00:00", "by": "Carla"}, "Ana")
        self.assertEqual((it["gosto"]["at"], it["gosto"]["by"]), ("2026-01-02T10:00:00", "Carla"))

    def test_erros(self):
        with self.assertRaises(S.ApiError):
            self.store.set_taste(self.sab["id"], {"gosto": "talvez"}, "Ana")
        with self.assertRaises(S.ApiError):
            self.store.set_taste(self.sab["id"], {"gosto": "amei", "porque": "x" * 301}, "Ana")
        living_room = self.store.create_room({"name": "Sala"})
        tv = self.store.create_items([{"room": living_room["id"], "name": "TV"}], "Ana")[0]
        with self.assertRaises(S.ApiError) as cm:
            self.store.set_taste(tv["id"], {"gosto": "amei"}, "Ana")
        self.assertIn("não é um consumível", cm.exception.msg)

    def test_fica_no_arquivado_e_sai_da_casa(self):
        self.store.set_taste(self.sab["id"], {"gosto": "amei"}, "Ana")
        self.store.archive_item(self.sab["id"], True, "Ana")
        self.assertEqual(self.store.item(self.sab["id"])["gosto"]["v"], "amei")
        self.store.set_taste(self.battery["id"], {"gosto": "odiei"}, "Ana")  # um arquivado também se marca
        living_room = self.store.create_room({"name": "Sala"})
        moved = self.store.update_item(self.battery["id"], {"room": living_room["id"]}, "Ana")
        self.assertNotIn("gosto", moved, "fora dos consumíveis, sem o Amei")

    def test_o_desfazer_do_apagar_volta_com_ele(self):
        it = self.store.set_taste(self.sab["id"], {"gosto": "amei", "porque": "macio"}, "Ana")
        backup = json.loads(json.dumps(it))
        self.store.delete_item(self.sab["id"])
        back = self.store.create_items([backup], "Ana", restore=True)[0]
        self.assertEqual(back["gosto"], backup["gosto"])

    def test_clean_gosto(self):
        self.assertIsNone(S.clean_taste(None))
        self.assertIsNone(S.clean_taste({"v": "nao"}))
        self.assertEqual(S.clean_taste({"v": "odiei", "por": " a  b ", "at": 3}), {"v": "odiei", "por": "a b"})
        self.assertEqual(S.taste_txt({"gosto": {"v": "amei", "por": "macio"}}), "amado (macio)")
        self.assertEqual(S.taste_txt({"gosto": {"v": "odiei"}}), "odiado")
        self.assertEqual(S.taste_txt({}), "")


class Integration(Base):
    def test_os_gostos_vao_ao_economia_com_os_arquivados(self):
        self.store.set_taste(self.sab["id"], {"gosto": "amei", "porque": "macio"}, "Ana")
        self.store.set_taste(self.cream["id"], {"gosto": "odiei", "porque": "cheiro forte"}, "Ana")
        self.store.archive_item(self.cream["id"], True, "Ana")
        h = mock.Mock()
        with mock.patch.object(S, "STORE", self.store):
            S.r_integration_consumables(h, {})
        out = h.send_json.call_args[0][0]
        self.assertEqual(out["gostos"], [
            {"nome": "Sabonete Aurora", "categoria": self.store.cat_of(self.sab), "gosto": "amei", "porque": "macio"},
            {"nome": "Creme Mimi", "categoria": self.store.cat_of(self.cream), "gosto": "odiei", "porque": "cheiro forte", "arquivado": True}])
        self.assertNotIn("Creme Mimi", [c["nome"] for c in out["consumiveis"]], "o arquivado não vai à Reposição")

    def test_a_rota(self):
        h = mock.Mock()
        h.read_body.return_value = {"gosto": "amei", "porque": "macio"}
        h.user.return_value = "Ana"
        with mock.patch.object(S, "STORE", self.store):
            S.r_item_taste(h, self.sab["id"], {})
        out = h.send_json.call_args[0][0]
        self.assertEqual(out["item"]["gosto"]["v"], "amei")
        self.assertEqual(out["rev"], self.store.data["rev"])
        self.assertTrue(any(m == "POST" and p.pattern.endswith("/gosto") for m, p, _ in S.ROUTES))


class Tools(Base):
    def test_amei_e_buscar_por_categoria(self):
        txt = self.call_fn("gosto_consumivel", {"id": self.sab["id"], "gosto": "amei", "por_que": "não resseca a pele"})
        self.assertEqual(txt, "Amados: Sabonete Aurora (por quê: não resseca a pele).")
        self.assertIn("Se a pessoa disser por quê", self.call_fn("gosto_consumivel", {"id": self.cream["id"], "gosto": "amei"}))
        self.call_fn("gosto_consumivel", {"ids": [self.battery["id"]], "gosto": "odiei", "por_que": "acabam rápido"})
        self.store.archive_item(self.cream["id"], True, "Ana")
        did_find = json.loads(self.call_fn("buscar_itens", {"gosto": "amei"}))
        items = {i["nome"]: i for i in did_find["itens"]}
        self.assertEqual(set(items), {"Sabonete Aurora", "Creme Mimi"}, "o amado arquivado também")
        self.assertEqual((items["Sabonete Aurora"]["gosto"], items["Sabonete Aurora"]["por_que"]), ("amei", "não resseca a pele"))
        self.assertIn("categoria", items["Sabonete Aurora"])
        self.assertIn("arquivado_em", items["Creme Mimi"])
        no_file = json.loads(self.call_fn("buscar_itens", {"gosto": "amei", "arquivados": False}))
        self.assertEqual([i["nome"] for i in no_file["itens"]], ["Sabonete Aurora"])
        no = json.loads(self.call_fn("buscar_itens", {"gosto": "odiei"}))
        self.assertEqual([(i["nome"], i["gosto"], i["por_que"]) for i in no["itens"]], [("Pilhas Rex", "odiei", "acabam rápido")])

    def test_tirar_e_erros(self):
        self.call_fn("gosto_consumivel", {"id": self.sab["id"], "gosto": "amei"})
        self.assertEqual(self.call_fn("gosto_consumivel", {"id": self.sab["id"], "gosto": "tirar"}), "Sem o Amei e sem o Odiei: Sabonete Aurora.")
        self.assertNotIn("gosto", self.store.item(self.sab["id"]))
        for args, part in (({"id": self.sab["id"], "gosto": "talvez"}, "gosto"), ({"ids": [], "gosto": "amei"}, "ids")):
            with self.assertRaises(values.ToolError) as cm:
                F.call_fn("gosto_consumivel", args, ANA, "CorrerIA")
            self.assertIn(part, str(cm.exception))
        with self.assertRaises(values.ToolError):
            self.call_fn("buscar_itens", {"gosto": "talvez"})


class Disliked(Base):
    """As marcas e os produtos odiados."""

    def test_odiar_repetir_e_tirar(self):
        o = self.store.add_disliked({"tipo": "marca", "nome": "  Rex ", "porque": "cheiro  forte"}, "Ana")
        self.assertEqual((o["tipo"], o["nome"], o["por"], o["by"]), ("marca", "Rex", "cheiro forte", "Ana"))
        self.assertTrue(o["id"].startswith("od-") and o["at"])
        # o mesmo nome (sem acento nem maiúscula) não repete: só troca o porquê; sem porque, fica o de antes
        once_more = self.store.add_disliked({"tipo": "marca", "nome": "REX"}, "Beto")
        self.assertEqual((once_more["id"], once_more["por"], once_more["by"]), (o["id"], "cheiro forte", "Ana"))
        self.assertNotIn("por", self.store.add_disliked({"tipo": "marca", "nome": "rex", "porque": ""}, "Ana"))
        # o produto com o mesmo nome é outro
        p = self.store.add_disliked({"tipo": "produto", "nome": "Rex"}, "Ana")
        self.assertNotEqual(p["id"], o["id"])
        self.assertEqual(len(self.store.public()["odiados"]), 2)
        has_left = self.store.remove_disliked(o["id"])
        self.assertEqual(has_left["nome"], "Rex")
        # o Desfazer volta com o mesmo id, o quando e o quem
        back = self.store.add_disliked({**has_left, "porque": has_left.get("por", "")}, "Beto")
        self.assertEqual((back["id"], back["at"], back["by"]), (has_left["id"], has_left["at"], "Ana"))
        self.store.remove_disliked(back["id"])
        self.store.remove_disliked(p["id"])
        self.assertNotIn("odiados", self.store.data, "sem nenhum, a chave sai")

    def test_erros(self):
        for body, part in (({"tipo": "loja", "nome": "X"}, "tipo"), ({"tipo": "marca", "nome": " "}, "nome"),
                             ({"tipo": "marca", "nome": "x" * 81}, "nome"), ("x", "tipo")):
            with self.assertRaises(S.ApiError) as cm:
                self.store.add_disliked(body, "Ana")
            self.assertIn(part, cm.exception.msg)
        with self.assertRaises(S.ApiError) as cm:
            self.store.remove_disliked("od-nada")
        self.assertEqual(cm.exception.status, 404)
        with mock.patch.object(S, "MAX_DISLIKED", 1):
            self.store.add_disliked({"tipo": "marca", "nome": "Rex"}, "Ana")
            with self.assertRaises(S.ApiError) as cm:
                self.store.add_disliked({"tipo": "marca", "nome": "Mimi"}, "Ana")
            self.assertEqual(cm.exception.status, 409)
        # o id de um que já existe não é reaproveitado por outro
        o = self.store.disliked()[0]
        self.assertNotEqual(self.store.add_disliked({"tipo": "produto", "nome": "Aurora", "id": o["id"]}, "Ana")["id"], o["id"])

    def test_limpos_ao_carregar_e_no_comecar_do_zero(self):
        item_list = S.clean_disliked_ones([{"id": "od-1", "tipo": "marca", "nome": "Rex"}, {"id": "od-2", "tipo": "marca", "nome": "rex"},
                                 {"id": "od-1", "tipo": "produto", "nome": "Outro"}, {"id": "x y", "tipo": "marca", "nome": "Z"},
                                 {"id": "od-3", "tipo": "loja", "nome": "Z"}, {"id": "od-4", "tipo": "produto", "nome": " "}, "x",
                                 {"id": "od-5", "tipo": "produto", "nome": "Areia Mimi", "por": " pó ", "at": 3, "by": "Ana"}])
        self.assertEqual(item_list, [{"id": "od-1", "tipo": "marca", "nome": "Rex"},
                                 {"id": "od-5", "tipo": "produto", "nome": "Areia Mimi", "por": "pó", "by": "Ana"}])
        self.assertEqual(S.clean_disliked_ones(None), [])
        data = {"rooms": [], "items": [], "rev": 1, "odiados": [{"id": "od-1", "tipo": "marca", "nome": "Rex"}, "x"]}
        self.assertEqual(self.store.check_inventory(data)["odiados"], [{"id": "od-1", "tipo": "marca", "nome": "Rex"}])
        self.assertNotIn("odiados", self.store.check_inventory({"rooms": [], "items": [], "rev": 1, "odiados": ["x"]}))
        self.store.add_disliked({"tipo": "marca", "nome": "Rex"}, "Ana")
        h = mock.Mock()
        h.read_body.return_value = {"confirm": True}
        with mock.patch.object(S, "STORE", self.store):
            S.r_erase(h, {})
        self.assertEqual(self.store.disliked(), [])

    def test_odiado_em_e_o_texto(self):
        self.store.add_disliked({"tipo": "marca", "nome": "Rex"}, "Ana")
        self.store.add_disliked({"tipo": "produto", "nome": "Areia Mimi", "porque": "pó"}, "Ana")
        with mock.patch.object(S, "STORE", self.store):
            self.assertEqual(S.disliked_at("Sabão REX 1 kg")["nome"], "Rex")
            self.assertEqual(S.disliked_at("areia  mimi fina")["nome"], "Areia Mimi")
            self.assertIsNone(S.disliked_at("Rexona"), "palavras inteiras")
            self.assertIsNone(S.disliked_at(None))
            self.assertIn("Nunca sugira nas alternativas: a marca Rex; o produto Areia Mimi (pó).", S.par_prompt(self.sab))
            alts = S.par_clean({"alternativas": [{"nome": "Pilhas Rex"}, {"nome": "Pilhas Davi", "porque": "duram"}]})["alternativas"]
            self.assertEqual([a["nome"] for a in alts], ["Pilhas Davi"])
        self.assertEqual(S.disliked_txt({"tipo": "marca", "nome": "Rex"}), "a marca Rex")

    def test_rotas_e_integracao(self):
        h = mock.Mock()
        h.read_body.return_value = {"tipo": "marca", "nome": "Rex", "porque": "cheiro forte"}
        h.user.return_value = "Ana"
        with mock.patch.object(S, "STORE", self.store):
            S.r_disliked_add(h, {})
            o = h.send_json.call_args[0][0]["odiado"]
            S.r_integration_consumables(h, {})
            self.assertEqual(h.send_json.call_args[0][0]["odiados"], [{"tipo": "marca", "nome": "Rex", "porque": "cheiro forte"}])
            self.store.settings["consumiveis"] = False
            S.r_integration_consumables(h, {})
            self.assertNotIn("odiados", h.send_json.call_args[0][0], "desligados, nada vai")
            S.r_disliked_del(h, o["id"], {})
        out = h.send_json.call_args[0][0]
        self.assertEqual((out["odiado"]["id"], out["rev"]), (o["id"], self.store.data["rev"]))
        self.assertTrue(any(m == "DELETE" and "odiados" in p.pattern for m, p, _ in S.ROUTES))

    def test_ferramentas(self):
        txt = self.call_fn("odiar_marca", {"nome": "Rex", "por_que": "cheiro forte"})
        self.assertEqual(txt, "A marca Rex está nos odiados (por quê: cheiro forte): o EconomIA não sugere mais.")
        self.assertIn("Se a pessoa disser por quê", self.call_fn("odiar_marca", {"nome": "Areia Mimi", "tipo": "produto"}))
        self.call_fn("gosto_consumivel", {"id": self.sab["id"], "gosto": "amei", "por_que": "macio"})
        self.call_fn("gosto_consumivel", {"id": self.battery["id"], "gosto": "odiei"})
        everything = json.loads(self.call_fn("amados_e_odiados", {}))
        self.assertEqual([(a["nome"], a["por_que"]) for a in everything["amados"]], [("Sabonete Aurora", "macio")])
        self.assertEqual([a["nome"] for a in everything["odiados"]], ["Pilhas Rex"])
        self.assertEqual([(m["tipo"], m["nome"]) for m in everything["marcas_e_produtos_odiados"]], [("marca", "Rex"), ("produto", "Areia Mimi")])
        self.assertEqual(self.call_fn("odiar_marca", {"nome": "rex", "tirar": True}), "Rex saiu dos odiados: o EconomIA pode sugerir de novo.")
        mimi = self.store.disliked()[0]
        self.assertIn("Areia Mimi saiu", self.call_fn("odiar_marca", {"id": mimi["id"], "tirar": True}))
        for args, part in (({"nome": "Rex", "tirar": True}, "nenhum"), ({"nome": " "}, "nome"), ({"nome": "X", "tipo": "loja"}, "tipo")):
            with self.assertRaises(values.ToolError) as cm:
                self.call_fn("odiar_marca", args)
            self.assertIn(part, str(cm.exception))
        self.store.settings["consumiveis"] = False
        for name, args in (("odiar_marca", {"nome": "Rex"}), ("amados_e_odiados", {})):
            with self.assertRaises(values.ToolError) as cm:
                self.call_fn(name, args)
            self.assertIn("desligados", str(cm.exception))

    def test_a_ia_da_conversa_sabe(self):
        self.store.add_disliked({"tipo": "marca", "nome": "Rex"}, "Ana")
        self.store.add_disliked({"tipo": "produto", "nome": "Leite Vaca Feliz 1 L"}, "EconomIA", "amados")
        with mock.patch.object(S, "STORE", self.store):
            ctx = S.chat_context({})
        self.assertIn("nunca sugira nem recomende nenhum deles): a marca Rex.", ctx)
        self.assertIn("Marcas e produtos amados (fora do inventário): o produto Leite Vaca Feliz 1 L.", ctx)


class Outsider(Base):
    """O POST /api/integracao/gostos. O consumível com o nome recebe o Amei ou o Odiei; senão, a marca ou o produto vai para os amados ou os odiados
    daqui, e sai da outra lista. Marcas inventadas (Vaca Feliz, Campo Verde)."""
    MILK = "Leite Integral Vaca Feliz 1 L"

    def test_amar_odiar_repetir_e_tirar_um_produto_de_fora(self):
        r = self.store.outside_taste({"nome": f"  {self.MILK} ", "gosto": "amei"}, "EconomIA")
        self.assertEqual(r, {"nome": self.MILK, "tipo": "produto", "gosto": "amei", "antes": {"gosto": ""}, "mudou": True})
        a = self.store.loved()[0]
        self.assertEqual((a["tipo"], a["nome"], a["by"]), ("produto", self.MILK, "EconomIA"))
        self.assertTrue(a["id"].startswith("am-") and a["at"])
        self.assertEqual(self.store.public()["amados"], [a])
        # o mesmo de novo (sem acento nem maiúscula): nada muda, nem a revisão
        rev = self.store.data["rev"]
        r = self.store.outside_taste({"nome": self.MILK.upper(), "gosto": "amei"}, "EconomIA")
        self.assertEqual((r["mudou"], r["antes"]["gosto"], r["antes"]["by"]), (False, "amei", "EconomIA"))
        self.assertEqual((self.store.data["rev"], self.store.loved()), (rev, [a]))
        # odiar: sai dos amados e entra nos odiados
        r = self.store.outside_taste({"nome": self.MILK, "gosto": "odiei"}, "EconomIA")
        self.assertEqual((r["antes"]["gosto"], r["mudou"]), ("amei", True))
        self.assertEqual(([x["nome"] for x in self.store.disliked()], self.store.loved()), ([self.MILK], []))
        self.assertNotIn("amados", self.store.data, "sem nenhum, a chave sai")
        # tirar: sai de tudo; o Desfazer volta com o quando e o quem de antes
        o = self.store.disliked()[0]
        r = self.store.outside_taste({"nome": self.MILK, "gosto": ""}, "EconomIA")
        self.assertEqual((r["antes"], self.store.disliked()), ({"gosto": "odiei", "at": o["at"], "by": "EconomIA"}, []))
        self.store.outside_taste({"nome": self.MILK, "gosto": "odiei", "at": "2026-01-02T03:04:05", "by": "Ana", "porque": "azedo"}, "EconomIA")
        o = self.store.disliked()[0]
        self.assertEqual((o["at"], o["by"], o["por"]), ("2026-01-02T03:04:05", "Ana", "azedo"))
        # tirar o que não está marcado: nada muda
        self.assertFalse(self.store.outside_taste({"nome": "Leite Campo Verde", "gosto": ""}, "EconomIA")["mudou"])
        # a marca é outra coisa que o produto com o mesmo nome
        self.store.outside_taste({"nome": "Campo Verde", "tipo": "marca", "gosto": "odiei"}, "EconomIA")
        self.assertEqual(sorted((x["tipo"], x["nome"]) for x in self.store.disliked()), [("marca", "Campo Verde"), ("produto", self.MILK)])

    def test_o_consumivel_recebe_o_gosto_dele(self):
        self.store.add_disliked({"tipo": "produto", "nome": "Sabonete Aurora"}, "Ana", "amados")  # um de antes, com o mesmo nome
        r = self.store.outside_taste({"nome": "sabonete aurora", "gosto": "amei"}, "EconomIA")
        self.assertEqual((r["antes"]["gosto"], r["mudou"]), ("amei", True), "o de antes vinha da lista")
        g = self.store.item(self.sab["id"])["gosto"]
        self.assertEqual((g["v"], g["by"]), ("amei", "EconomIA"))
        self.assertEqual(self.store.loved(), [], "o consumível manda: a lista não repete")
        self.store.set_taste(self.sab["id"], {"gosto": "amei", "porque": "macio"}, "Ana")
        r = self.store.outside_taste({"nome": "Sabonete Aurora", "gosto": ""}, "EconomIA")
        self.assertEqual((r["antes"]["gosto"], r["antes"]["porque"]), ("amei", "macio"))
        self.assertNotIn("gosto", self.store.item(self.sab["id"]))
        # o Desfazer devolve o porquê
        self.store.outside_taste({"nome": "Sabonete Aurora", "gosto": "amei", "porque": "macio"}, "EconomIA")
        self.assertEqual(self.store.item(self.sab["id"])["gosto"]["por"], "macio")
        self.assertFalse(self.store.outside_taste({"nome": "Creme Mimi", "gosto": ""}, "EconomIA")["mudou"], "sem gosto, nada a tirar")

    def test_erros(self):
        for body, part in (({"nome": "X", "gosto": "talvez"}, "gosto vale"), ({"nome": "X", "gosto": "amei", "tipo": "loja"}, "tipo vale"),
                            ({"nome": " ", "gosto": "amei"}, "nome"), ({"gosto": "amei"}, "nome"), ("x", "Mande")):
            with self.assertRaises(S.ApiError) as cm:
                self.store.outside_taste(body, "EconomIA")
            self.assertEqual(cm.exception.status, 400)
            self.assertIn(part, str(cm.exception))

    def test_a_rota_e_o_que_vai_ao_economia(self):
        h = mock.Mock()
        h.read_body.return_value = {"nome": self.MILK, "gosto": "amei"}
        with mock.patch.object(S, "STORE", self.store):
            S.r_integration_tastes(h, {})
            out = h.send_json.call_args[0][0]
            self.assertEqual((out["gosto"], out["mudou"], out["versao"]), ("amei", True, S.VERSION))
            S.r_integration_consumables(h, {})
            self.assertEqual(h.send_json.call_args[0][0]["amados"], [{"tipo": "produto", "nome": self.MILK}])
            self.store.settings["consumiveis"] = False
            with self.assertRaises(S.ApiError) as cm:
                S.r_integration_tastes(h, {})
            self.assertEqual(cm.exception.status, 409)
            S.r_integration_consumables(h, {})
            self.assertNotIn("amados", h.send_json.call_args[0][0], "desligados, nada vai")
        self.assertTrue(any(m == "POST" and p.pattern == r"/api/integracao/gostos" for m, p, _ in S.ROUTES))

    def test_tirar_dos_amados_pela_tela_e_o_desfazer(self):
        self.store.outside_taste({"nome": self.MILK, "gosto": "amei"}, "EconomIA")
        a = self.store.loved()[0]
        h = mock.Mock()
        h.user.return_value = "Ana"
        with mock.patch.object(S, "STORE", self.store):
            S.r_loved_del(h, a["id"], {})
            self.assertEqual(h.send_json.call_args[0][0]["amado"]["id"], a["id"])
            with self.assertRaises(S.ApiError) as cm:
                S.r_loved_del(h, a["id"], {})
            self.assertIn("amados", str(cm.exception))
            h.read_body.return_value = {**a, "porque": ""}
            S.r_loved_add(h, {})
        v = h.send_json.call_args[0][0]["amado"]
        self.assertEqual((v["id"], v["at"], v["by"]), (a["id"], a["at"], "EconomIA"), "o Desfazer volta igual")
        self.assertTrue(any(m == "DELETE" and "amados" in p.pattern for m, p, _ in S.ROUTES))

    def test_amar_pela_tela(self):
        # O Amar marca ou produto manda só {tipo, nome, porque}: o servidor põe o id, o quando e o quem (a pessoa da tela)
        h = mock.Mock()
        h.user.return_value = "Ana"
        with mock.patch.object(S, "STORE", self.store):
            h.read_body.return_value = {"tipo": "marca", "nome": "  Aurora ", "porque": "rende  muito"}
            S.r_loved_add(h, {})
            a = h.send_json.call_args[0][0]["amado"]
            self.assertEqual((a["tipo"], a["nome"], a["por"], a["by"]), ("marca", "Aurora", "rende muito", "Ana"))
            self.assertTrue(a["id"].startswith("am-") and a["at"])
            self.assertEqual(h.send_json.call_args[0][0]["rev"], self.store.data["rev"])
            # o nome vazio é recusado; o mesmo tipo e nome não repete (só troca o porquê), como nos odiados
            for empty in ("", "   "):
                h.read_body.return_value = {"tipo": "marca", "nome": empty}
                with self.assertRaises(S.ApiError) as cm:
                    S.r_loved_add(h, {})
                self.assertEqual(cm.exception.status, 400)
                self.assertIn("nome", cm.exception.msg)
            h.user.return_value = "Beto"
            h.read_body.return_value = {"tipo": "marca", "nome": "AURORA", "porque": "cheiro bom"}
            S.r_loved_add(h, {})
            once_more = h.send_json.call_args[0][0]["amado"]
            self.assertEqual((once_more["id"], once_more["por"], once_more["by"]), (a["id"], "cheiro bom", "Ana"))
            h.read_body.return_value = {"tipo": "produto", "nome": "Aurora"}
            S.r_loved_add(h, {})
            self.assertEqual([(x["tipo"], x["nome"]) for x in self.store.loved()], [("marca", "Aurora"), ("produto", "Aurora")], "o produto com o mesmo nome é outro")
            # e vai ao EconomIA, para o Escolher a marca
            S.r_integration_consumables(h, {})
            self.assertEqual(h.send_json.call_args[0][0]["amados"], [{"tipo": "marca", "nome": "Aurora", "porque": "cheiro bom"}, {"tipo": "produto", "nome": "Aurora"}])

    def test_limpos_ao_carregar_no_comecar_do_zero_e_na_ia(self):
        data = {"rooms": [], "items": [], "rev": 1, "amados": [{"id": "am-1", "tipo": "produto", "nome": "Leite"}, "x"]}
        self.assertEqual(self.store.check_inventory(data)["amados"], [{"id": "am-1", "tipo": "produto", "nome": "Leite"}])
        self.assertNotIn("amados", self.store.check_inventory({"rooms": [], "items": [], "rev": 1, "amados": ["x"]}))
        self.store.outside_taste({"nome": self.MILK, "gosto": "amei"}, "EconomIA")
        everything = json.loads(self.call_fn("amados_e_odiados", {}))
        self.assertEqual([(m["tipo"], m["nome"]) for m in everything["marcas_e_produtos_amados"]], [("produto", self.MILK)])
        h = mock.Mock()
        h.read_body.return_value = {"confirm": True}
        with mock.patch.object(S, "STORE", self.store):
            S.r_erase(h, {})
        self.assertEqual(self.store.loved(), [])


class Edit(Base):
    """O lápis de Mais › Gostos muda o registro que já existe (o nome, o tipo, o porquê, a lista). Marcas inventadas."""

    def route(self, method, full_path, body):
        """O que o servidor responde, pela tabela de rotas (o pedido da tela)."""
        fn, parts = next((f, p.fullmatch(full_path)) for m, p, f in S.ROUTES if m == method and p.fullmatch(full_path))
        h = mock.Mock()
        h.read_body.return_value = body
        h.user.return_value = "Beto"
        with mock.patch.object(S, "STORE", self.store):
            fn(h, *parts.groups(), {})
        return h.send_json.call_args[0][0]

    def test_muda_o_mesmo_registro_e_nada_duplica(self):
        a = self.store.add_disliked({"tipo": "produto", "nome": "Leite Vaca Feliz", "porque": "cremoso"}, "EconomIA", "amados")
        self.store.add_disliked({"tipo": "marca", "nome": "Rex"}, "Ana", "amados")
        out = self.route("PUT", f"/api/amados/{a['id']}", {"nome": "  Leite  Vaca Feliz 1 L ", "tipo": "produto", "porque": "cremoso"})
        self.assertEqual(out["amado"], {**a, "nome": "Leite Vaca Feliz 1 L"}, "o id, o quando e o pelo EconomIA ficam")
        self.assertEqual(out["rev"], self.store.data["rev"])
        self.assertEqual([x["nome"] for x in self.store.loved()], ["Leite Vaca Feliz 1 L", "Rex"], "no mesmo lugar da lista")
        # o que não veio fica; o porquê vazio sai; o tipo troca
        self.assertEqual(self.store.edit_disliked(a["id"], {"tipo": "marca"}, "amados")["por"], "cremoso")
        self.assertEqual(self.store.edit_disliked(a["id"], {"porque": " "}, "amados"), {k: v for k, v in {**a, "tipo": "marca", "nome": "Leite Vaca Feliz 1 L"}.items() if k != "por"})
        # salvar sem mudar nada, ou só o acento e a maiúscula do próprio nome, não é um nome repetido
        self.assertEqual(self.store.edit_disliked(a["id"], {"nome": "LEITE VACA FELIZ 1 L"}, "amados")["nome"], "LEITE VACA FELIZ 1 L")

    def test_de_amei_para_odiei_muda_de_lista(self):
        a = self.store.add_disliked({"tipo": "marca", "nome": "Aurora", "porque": "rende"}, "EconomIA", "amados")
        out = self.route("PUT", f"/api/amados/{a['id']}", {"lista": "odiados", "tipo": "marca", "nome": "Aurora", "porque": "mudou a fórmula"})
        self.assertEqual(out["odiado"], {**a, "por": "mudou a fórmula"})
        self.assertNotIn("amados", self.store.data, "sem nenhum, a chave sai")
        self.assertEqual([x["id"] for x in self.store.disliked()], [a["id"]])
        # o Desfazer é o mesmo pedido, com o de antes
        back = self.route("PUT", f"/api/odiados/{a['id']}", {"lista": "amados", "tipo": "marca", "nome": "Aurora", "porque": "rende"})
        self.assertEqual((back["amado"], self.store.disliked()), (a, []))
        # um id que já é de outro na lista de destino ganha um novo
        self.store.data["odiados"] = [{"id": a["id"], "tipo": "produto", "nome": "Areia Mimi"}]
        was_done = self.store.edit_disliked(a["id"], {"lista": "odiados"}, "amados")
        self.assertTrue(was_done["id"].startswith("od-") and was_done["id"] != a["id"])
        self.assertEqual([x["nome"] for x in self.store.disliked()], ["Areia Mimi", "Aurora"])

    def test_nome_repetido_diz_o_que_aconteceu_e_nada_muda(self):
        rex = self.store.add_disliked({"tipo": "marca", "nome": "Rex", "porque": "cheiro"}, "Ana")
        mimi = self.store.add_disliked({"tipo": "marca", "nome": "Mimi"}, "Ana")
        self.store.add_disliked({"tipo": "marca", "nome": "Aurora"}, "Ana", "amados")
        before, rev = self.store.disliked(), self.store.data["rev"]
        self.assertApiError(409, self.store.edit_disliked, mimi["id"], {"nome": "REX"}, msg_part="Rex já está nos odiados.")
        self.assertApiError(409, self.store.edit_disliked, rex["id"], {"nome": "Aurora", "lista": "amados"}, msg_part="Aurora já está nos amados.")
        self.assertEqual((self.store.disliked(), self.store.data["rev"]), (before, rev), "nem dois iguais, nem o porquê do outro perdido")
        # a marca e o produto com o mesmo nome são dois
        self.assertEqual(self.store.edit_disliked(mimi["id"], {"nome": "Rex", "tipo": "produto"})["tipo"], "produto")

    def test_erros(self):
        o = self.store.add_disliked({"tipo": "marca", "nome": "Rex"}, "Ana")
        self.assertApiError(404, self.store.edit_disliked, "od-nada", {"nome": "X"}, msg_part="Esta marca ou produto não está mais nos odiados.")
        self.assertApiError(404, self.store.edit_disliked, o["id"], {"nome": "X"}, "amados", msg_part="não está mais nos amados.")
        for body, part in (("x", "Mande"), ({"lista": "talvez"}, "lista vale"), ({"tipo": "loja"}, "tipo vale"), ({"nome": " "}, "nome"),
                             ({"nome": "x" * 81}, "nome"), ({"porque": "x" * 301}, "por quê")):
            self.assertApiError(400, self.store.edit_disliked, o["id"], body, msg_part=part)
        self.assertEqual(self.store.disliked(), [o])
        with mock.patch.object(S, "MAX_DISLIKED", 1):
            self.store.add_disliked({"tipo": "marca", "nome": "Mimi"}, "Ana", "amados")
            self.assertApiError(409, self.store.edit_disliked, o["id"], {"lista": "amados"}, msg_part="tire algum antes")
            self.assertEqual(self.store.edit_disliked(o["id"], {"nome": "Rexona"})["nome"], "Rexona", "na mesma lista, o limite não conta")

    def test_o_economia_e_a_ia_leem_o_nome_novo(self):
        o = self.store.add_disliked({"tipo": "marca", "nome": "Rexx"}, "Ana")
        self.route("PUT", f"/api/odiados/{o['id']}", {"nome": "Rex", "porque": "cheiro forte"})
        h = mock.Mock()
        with mock.patch.object(S, "STORE", self.store):
            S.r_integration_consumables(h, {})
            self.assertEqual(h.send_json.call_args[0][0]["odiados"], [{"tipo": "marca", "nome": "Rex", "porque": "cheiro forte"}])
            self.assertEqual(S.disliked_at("Sabão Rex 1 kg")["nome"], "Rex")
            self.assertIsNone(S.disliked_at("Sabão Rexx 1 kg"))
        self.assertEqual([m["nome"] for m in json.loads(self.call_fn("amados_e_odiados", {}))["marcas_e_produtos_odiados"]], ["Rex"])
