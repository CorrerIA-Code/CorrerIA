"""IN-R44: Conferir um cômodo: as contas (room_check.py), o Store e a ferramenta do CorrerIA. A casa de teste (inventada)."""
import copy
import json
from unittest import mock

from _boot import UnitBase, helpers, server as S

from services import room_check as C
from ai import tools_inventaria as F
from assistant import definitions_inventaria as definitions  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

ANA = {"id": "person.ana", "nome": "Ana"}
D1, D2, D3 = ("2026-11-04T10:00:00-03:00", "2026-11-05T18:30:00-03:00", "2026-12-25T09:00:00-03:00")
IDS = ["a", "b", "c", "d"]


class TheAccounts(UnitBase):
    def test_quem_se_confere(self):
        items = [{"id": "a", "room": "sala"}, {"id": "b", "room": "cozinha"}, {"id": "c", "room": "sala", "lentTo": "Beto"},
                 {"id": "d", "room": "sala", "archived": "2026-01-01"}, {"id": "e", "room": "sala", "lentTo": ""}]
        self.assertEqual(C.of_room(items, "sala"), ["a", "e"], "o emprestado está com outra pessoa: fica de fora")

    def test_a_primeira_marca_comeca(self):
        conf = C.brand(None, IDS, {"a": "aqui"}, D1)
        self.assertEqual(conf, {"desde": D1, "aqui": ["a"], "nao": []})
        self.assertEqual(C.state(conf, IDS), {"andando": True, "conferido_em": "", "total": 4, "aqui": ["a"], "nao": [], "falta": ["b", "c", "d"]})
        self.assertEqual(C.brand(conf, IDS, {"b": "nao"}, D2)["desde"], D1, "começou na primeira")

    def test_o_botao_que_poe_tambem_tira(self):
        conf = C.brand(None, IDS, {"a": "aqui", "b": "nao"}, D1)
        conf = C.brand(conf, IDS, {"a": "nao"}, D1)
        self.assertEqual((conf["aqui"], conf["nao"]), ([], ["b", "a"]), "trocou de lado")
        conf = C.brand(conf, IDS, {"a": "", "b": ""}, D1)
        self.assertEqual((conf["aqui"], conf["nao"]), ([], []))
        self.assertFalse(C.state(conf, IDS)["andando"], "sem marca nenhuma, não está conferindo")

    def test_o_que_saiu_no_meio_nao_conta(self):
        conf = C.brand(None, IDS, {"a": "aqui", "b": "nao"}, D1)
        e = C.state(conf, ["b", "c", "novo"])
        self.assertEqual((e["total"], e["aqui"], e["nao"], e["falta"]), (3, [], ["b"], ["c", "novo"]))
        self.assertEqual(C.state(conf, IDS)["aqui"], ["a"], "voltou: a marca também")
        self.assertEqual(C.brand(conf, ["b", "c"], {"a": "aqui", "c": "aqui"}, D1)["aqui"], ["a", "c"], "a marca de um que saiu não derruba as outras")
        with self.assertRaisesRegex(ValueError, "Este item não está mais neste cômodo."):
            C.brand(conf, ["b", "c"], {"a": "nao"}, D1)

    def test_terminar(self):
        conf = C.brand(None, IDS, {"a": "aqui", "b": "nao"}, D1)
        with self.assertRaisesRegex(ValueError, "^Faltam 2 itens para conferir.$"):
            C.ends(conf, IDS, D2)
        with self.assertRaisesRegex(ValueError, "^Falta 1 item para conferir.$"):
            C.ends(conf, IDS[:3], D2, "talvez")
        self.assertEqual(C.ends(conf, IDS, D2, "aqui"), {"fim": D2, "n": 3, "nao": ["b"]})
        self.assertEqual(C.ends(conf, IDS, D2, "nao"), {"fim": D2, "n": 1, "nao": ["b", "c", "d"]})
        full_screen = C.brand(conf, IDS, {"c": "aqui", "d": "aqui"}, D1)
        end = C.ends(full_screen, IDS, D2)
        self.assertEqual(end, {"fim": D2, "n": 3, "nao": ["b"]}, "tudo marcado: sem precisar do resto")
        self.assertIs(C.ends(end, IDS, D3, "nao"), end, "outro aparelho já terminou: fica como está")
        self.assertEqual(C.ends(None, IDS, D1, "aqui"), {"fim": D1, "n": 4, "nao": []}, "tudo no lugar, sem marcar um por um")
        self.assertEqual(C.state(end, IDS), {"andando": False, "conferido_em": D2, "total": 4, "aqui": [], "nao": ["b"], "falta": []})

    def test_depois_de_terminar(self):
        end = {"fim": D2, "n": 2, "nao": ["b", "c"]}
        self.assertEqual(C.brand(end, IDS, {"b": "aqui"}, D3), {"fim": D2, "n": 3, "nao": ["c"]}, "o Achei")
        self.assertEqual(C.brand({"fim": D2, "n": 3, "nao": ["c"]}, IDS, {"b": "nao"}, D3), {"fim": D2, "n": 2, "nao": ["c", "b"]}, "e o Desfazer dele")
        self.assertEqual(C.brand(end, IDS, {"a": "aqui", "b": "nao"}, D3), end, "já estava assim")
        self.assertEqual(C.brand({"fim": D2, "n": 0, "nao": []}, IDS, {"b": "nao"}, D3)["n"], 0)
        with self.assertRaisesRegex(ValueError, "já terminou"):
            C.brand(end, IDS, {"b": ""}, D3)
        self.assertEqual(C.brand({"fim": D2, "n": 4, "nao": []}, IDS, {"a": "", "b": "nao", "c": "nao"}, D3), {"fim": D2, "n": 2, "nao": ["b", "c"]},
                         "as marcas feitas sem conexão: a que a pessoa tirou não derruba as outras")

    def test_outra_guarda_a_data_da_ultima(self):
        new_one = C.new_one({"fim": D2, "n": 2, "nao": ["b"]}, D3)
        self.assertEqual(new_one, {"desde": D3, "aqui": [], "nao": [], "antes": D2})
        self.assertEqual(C.state(new_one, IDS)["conferido_em"], D2, "até a nova terminar, vale a última")
        self.assertEqual(C.new_one(new_one, D3)["antes"], D2)
        self.assertEqual(C.new_one(None, D1), {"desde": D1, "aqui": [], "nao": []})
        self.assertEqual(C.ends(C.brand(new_one, IDS, {"a": "aqui"}, D3), IDS, D3, "aqui"), {"fim": D3, "n": 4, "nao": []})

    def test_as_marcas_que_nao_valem(self):
        for bad in (None, {}, [], "a", {"a": "sim"}, {"a": None}, {"a": ["aqui"]}, {"a": "aqui", "b": 1}):
            with self.subTest(ruim=bad), self.assertRaisesRegex(ValueError, "Marque os itens com Está aqui ou Não achei."):
                C.brand(None, IDS, bad, D1)

    def test_o_que_vem_de_um_arquivo(self):
        for bad in (None, "x", [], {}, {"desde": "ontem"}, {"fim": 3}, {"aqui": ["a"]}, {"fim": "2026-11-05<script>"}):
            self.assertIsNone(C.clean(bad), bad)
        self.assertEqual(C.clean({"desde": D1, "aqui": ["a", "a", 3, ""], "nao": ["a", "b"], "antes": D2, "lixo": 1}),
                         {"desde": D1, "aqui": ["a"], "nao": ["b"], "antes": D2})
        self.assertEqual(C.clean({"fim": "2026-11-05", "n": True, "nao": "b", "desde": D1}), {"fim": "2026-11-05", "n": 0, "nao": []})
        for conf in ({"desde": D1, "aqui": ["a"], "nao": []}, {"fim": D2, "n": 3, "nao": ["b"]}):
            self.assertEqual(C.clean(copy.deepcopy(conf)), conf, "o que o app grava volta igual")


class NoStore(UnitBase):
    def check(self, rid="varanda", **body):
        return self.store.check_room(rid, body)

    def error(self, status, msg, rid="varanda", **body):
        with self.assertRaises(S.ApiError) as cm:
            self.check(rid, **body)
        self.assertEqual((cm.exception.status, cm.exception.msg), (status, msg))

    def test_marca_grava_e_continua_depois_de_reiniciar(self):
        with mock.patch.object(S, "now_iso", return_value=D1):
            room = self.check(marcas={"var-001": "aqui", "var-002": "nao"})
        self.assertEqual(room["conf"], {"desde": D1, "aqui": ["var-001"], "nao": ["var-002"]})
        S.STORE = S.Store()
        S.STORE.load()
        self.assertEqual(S.STORE.room("varanda")["conf"], room["conf"])
        with mock.patch.object(S, "now_iso", return_value=D2):
            room = S.STORE.check_room("varanda", {"marcas": {"var-003": "aqui"}, "terminar": True})
        self.assertEqual(room["conf"], {"fim": D2, "n": 2, "nao": ["var-002"]})

    def test_so_grava_quando_muda(self):
        rev = self.store.data["rev"]
        self.check(marcas={"var-001": "aqui"})
        self.assertEqual(self.store.data["rev"], rev + 1)
        self.check(marcas={"var-001": "aqui"})
        self.assertEqual(self.store.data["rev"], rev + 1, "o mesmo toque duas vezes")
        self.check()
        self.assertEqual(self.store.data["rev"], rev + 1, "sem nada para fazer")

    def test_duas_pessoas_no_conferir_de_novo(self):
        """A tela manda o fim da conferência que mostrava: a primeira marca de cada pessoa começa a nova uma vez só."""
        with mock.patch.object(S, "now_iso", return_value=D1):
            self.check(terminar=True, resto="aqui")
        with mock.patch.object(S, "now_iso", return_value=D2):
            self.assertEqual(self.check(de_novo=D1, marcas={"var-001": "nao"})["conf"], {"desde": D2, "aqui": [], "nao": ["var-001"], "antes": D1})
            self.assertEqual(self.check(de_novo=D1, marcas={"var-002": "aqui"})["conf"], {"desde": D2, "aqui": ["var-002"], "nao": ["var-001"], "antes": D1})
        with mock.patch.object(S, "now_iso", return_value=D3):
            self.assertEqual(self.check(de_novo=True, marcas={"var-003": "aqui"})["conf"], {"desde": D3, "aqui": ["var-003"], "nao": [], "antes": D1}, "o True, sempre")

    def test_o_editar_comodo_aberto_nao_perde_nada(self):
        before = self.store.room("varanda").get("updatedAt")
        self.check(marcas={"var-001": "aqui"})
        self.assertEqual(self.store.room("varanda").get("updatedAt"), before)
        r = self.store.update_room("varanda", {"name": "Varanda da frente", "_base": before})
        self.assertEqual(r["conf"]["aqui"], ["var-001"], "e mudar o nome não apaga a conferência")

    def test_o_que_nao_da(self):
        self.error(404, "Este cômodo não existe mais.", "nao-ha", marcas={"var-001": "aqui"})
        self.error(409, "Este item não está mais neste cômodo.", marcas={"sal-001": "aqui"})
        self.error(409, "Marque os itens com Está aqui ou Não achei.", marcas="var-001")
        self.error(409, "Faltam 3 itens para conferir.", terminar=True)
        self.assertNotIn("conf", self.store.room("varanda"), "um pedido recusado não muda nada")
        empty = self.store.create_room({"name": "Sótão"})
        self.error(409, "Este cômodo não tem itens para conferir.", empty["id"], terminar=True, resto="aqui")
        self.store.settings["bens"] = True
        self.error(404, "Este cômodo não existe mais.", self.store.create_room({"kind": "bens"})["id"], marcas={})

    def test_o_emprestado_fica_de_fora(self):
        self.store.update_item("var-002", {"lentTo": "Beto"}, "Ana")
        with mock.patch.object(S, "now_iso", return_value=D1):
            self.assertEqual(self.check(terminar=True, resto="aqui")["conf"], {"fim": D1, "n": 2, "nao": []})

    def test_o_restaurar_so_traz_o_que_o_app_grava(self):
        d = helpers.fixture_data()
        d["rooms"][0]["conf"] = {"fim": D2, "n": 2, "nao": ["sal-001"], "lixo": "x"}
        d["rooms"][1]["conf"] = "estragada"
        S.Store.check_inventory(d)
        self.assertEqual(d["rooms"][0]["conf"], {"fim": D2, "n": 2, "nao": ["sal-001"]})
        self.assertNotIn("conf", d["rooms"][1])


class InCorreriaTests(UnitBase):
    def uses(self, **a):
        return json.loads(F.call_fn("conferir_comodo", a, ANA, "Claude"))

    def error(self, msg, **a):
        with self.assertRaises(values.ToolError) as cm:
            F.call_fn("conferir_comodo", a, ANA, "Claude")
        self.assertEqual(str(cm.exception), msg)

    def test_marca_para_e_continua(self):
        with mock.patch.object(S, "now_iso", return_value=D1):
            r = self.uses(comodo="Varanda")
            self.assertEqual((r["comodo"], r["itens"], r["nao_achou"], [x["codigo"] for x in r["faltam"]]), ("Varanda", 3, [], ["VAR-001", "VAR-002", "VAR-003"]))
            self.assertNotIn("conf", self.store.room("varanda"), "ver não começa nada")
            r = self.uses(comodo="varanda", aqui=["VAR-001"], nao_achei=["var-002"])
            self.assertEqual((r["conferindo"], [x["id"] for x in r["nao_achou"]], [x["id"] for x in r["faltam"]]), ("2 de 3", ["var-002"], ["var-003"]))
            self.assertEqual(self.uses(comodo="varanda", sem_marca=["var-002"])["conferindo"], "1 de 3")
        with mock.patch.object(S, "now_iso", return_value=D2):
            r = self.uses(comodo="varanda", terminar=True, o_resto="nao_achei")
        self.assertEqual((r["conferido_em"], len(r["nao_achou"]), r["faltam"], "conferindo" in r), ("2026-11-05", 2, [], False))
        self.assertEqual(self.store.room("varanda")["conf"], {"fim": D2, "n": 1, "nao": ["var-002", "var-003"]})
        self.assertEqual([x["nome"] for x in self.uses(comodo="varanda", aqui=["var-003"])["nao_achou"]], [self.store.item("var-002")["name"]], "achou depois")
        with mock.patch.object(S, "now_iso", return_value=D3):
            r = self.uses(comodo="varanda", de_novo=True, terminar=True, o_resto="aqui")
        self.assertEqual((r["conferido_em"], r["nao_achou"]), ("2026-12-25", []))

    def test_num_comodo_ja_conferido(self):
        """Sem o de_novo, a conferência de hoje não aconteceria e a resposta diria que sim, com a data da de antes."""
        with mock.patch.object(S, "now_iso", return_value=D1):
            self.uses(comodo="Varanda", nao_achei=["var-002"], terminar=True, o_resto="aqui")
        before = copy.deepcopy(self.store.room("varanda")["conf"])
        msg = "A última conferência deste cômodo terminou em 04/11/2026. Para conferir outra vez, mande de_novo na primeira chamada. Se a pessoa achou um item que faltava, mande só ele, em aqui."
        for a in ({"terminar": True, "o_resto": "aqui"}, {"aqui": ["var-001"]}, {"nao_achei": ["var-003"]}, {"sem_marca": ["var-002"]}, {"aqui": ["var-002", "var-001"]}):
            with self.subTest(a=a):
                self.error(msg, comodo="Varanda", **a)
        self.assertEqual(self.store.room("varanda")["conf"], before)
        with mock.patch.object(S, "now_iso", return_value=D1):  # no mesmo dia, a pessoa ainda corrige: «a bicicleta também não está»
            self.error(msg, comodo="Varanda", terminar=True, o_resto="aqui")
            r = self.uses(comodo="Varanda", nao_achei=["var-003"])
        self.assertEqual((r["conferido_em"], [x["id"] if isinstance(x, dict) else x for x in r["nao_achou"]], self.store.room("varanda")["conf"]["n"]), ("2026-11-04", ["var-002", "var-003"], before["n"] - 1))
        with mock.patch.object(S, "now_iso", return_value=D2):
            r = self.uses(comodo="Varanda", de_novo=True, terminar=True, o_resto="aqui")
        self.assertEqual((r["conferido_em"], r["nao_achou"]), ("2026-11-05", []))

    def test_o_resumo_diz_quando_foi(self):
        room = lambda: next(c for c in json.loads(F.call_fn("resumo", {}, ANA, "Claude"))["comodos"] if c["id"] == "varanda")  # noqa: E731
        self.assertFalse(room().keys() & {"conferido_em", "conferindo", "nao_achou"}, "nunca conferido: nada")
        with mock.patch.object(S, "now_iso", return_value=D1):
            self.store.check_room("varanda", {"marcas": {"var-002": "nao"}, "terminar": True, "resto": "aqui"})
        self.assertEqual({k: room().get(k) for k in ("conferido_em", "conferindo", "nao_achou")}, {"conferido_em": "2026-11-04", "conferindo": None, "nao_achou": 1})
        self.store.check_room("varanda", {"de_novo": True, "marcas": {"var-001": "aqui"}})
        self.assertEqual({k: room().get(k) for k in ("conferido_em", "conferindo", "nao_achou")}, {"conferido_em": "2026-11-04", "conferindo": "1 de 3", "nao_achou": None})

    def test_o_que_nao_da(self):
        self.error("Mesa bistrô com 2 cadeiras não está em Sala de estar: está em Varanda.", comodo="Sala de estar", aqui=["var-001"])
        self.error("Mesa bistrô com 2 cadeiras veio duas vezes: mande cada item numa lista só.", comodo="Varanda", aqui=["var-001"], nao_achei=["VAR-001"])
        self.error("aqui: uma lista de ids.", comodo="Varanda", aqui="var-001")
        self.error("Faltam 3 itens para conferir.", comodo="Varanda", terminar=True)
        self.store.update_item("var-002", {"lentTo": "Beto"}, "Ana")
        self.error("Bicicleta aro 29 está emprestado: não entra na conferência.", comodo="Varanda", nao_achei=["var-002"])
        self.store.settings["bens"] = True
        self.store.create_room({"kind": "bens"})
        self.error("Só os cômodos da casa se conferem: Bens e Consumíveis não.", comodo="Bens")
        self.store.settings["itens"] = False
        self.assertNotIn("conferir_comodo", [f["nome"] for f in definitions.item_list(only_enabled=True)])
