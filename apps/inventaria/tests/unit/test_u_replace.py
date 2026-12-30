"""Substituir e Arquivar um consumível. O Store (archive_item, substitute), o que fica de fora (visible_data, a avaliação de vários, os outros apps),
o parecer que fica guardado e as ferramentas do CorrerIA (substituir_consumivel, substituir_por_foto, arquivar_consumivel, buscar_itens com
arquivados, ver_item, pareceres)."""
import base64
import os
import json
from unittest import mock

from _boot import UnitBase, server as S

from ai import tools_inventaria as F
from assistant import definitions_inventaria as definitions  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

ANA = {"id": "person.ana", "nome": "Ana"}
PHOTO = {"tipo": "image/jpeg", "nome": "foto.jpg", "b64": "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8" + b"x" * 200).decode()}


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings["consumiveis"] = True
        self.area = self.store.create_room({"kind": "consumiveis"})
        self.sab, self.battery = self.store.create_items([
            {"room": self.area["id"], "name": "Sabonete Aurora", "cat": "c-higiene", "dur": 30},
            {"room": self.area["id"], "name": "Pilhas Rex"}], "Ana")

    def call_fn(self, name, args, attachment=None):
        return F.call_fn(name, args, ANA, "CorrerIA", **({"attachment": attachment} if attachment else {}))

    def error(self, name, args, part, attachment=None):
        with self.assertRaises(values.ToolError) as cm:
            self.call_fn(name, args, attachment)
        self.assertIn(part, str(cm.exception))


class Store(Base):
    def test_substituir_por_um_novo(self):
        out = self.store.substitute(self.sab["id"], {"name": "Sabonete Beto", "dur": 60}, "Ana")
        old, new = out["antigo"], out["novo"]
        self.assertEqual((out["criado"], out["reativado"]), (True, False))
        self.assertTrue(old["archived"])
        self.assertEqual(old["replacedBy"], new["id"])
        self.assertEqual((new["room"], new["cat"], new["dur"], new["name"]), (self.area["id"], "c-higiene", 60, "Sabonete Beto"))
        self.assertTrue(new["durAt"])
        # sem a duração, a do antigo
        out = self.store.substitute(new["id"], {"name": "Sabonete Davi"}, "Ana")
        self.assertEqual(out["novo"]["dur"], 60)

    def test_ir_e_voltar_entre_os_dois(self):
        new = self.store.substitute(self.sab["id"], {"name": "Sabonete Beto"}, "Ana")["novo"]
        out = self.store.substitute(new["id"], {"id": self.sab["id"], "dur": 45}, "Ana")
        self.assertEqual((out["criado"], out["reativado"]), (False, True))
        back = self.store.item(self.sab["id"])
        self.assertNotIn("archived", back)
        self.assertNotIn("replacedBy", back)
        self.assertEqual(back["dur"], 45)
        self.assertEqual(self.store.item(new["id"])["replacedBy"], self.sab["id"])
        # um que já estava em uso entra no lugar: nem criado, nem reativado
        out = self.store.substitute(self.sab["id"], {"id": self.battery["id"]}, "Ana")
        self.assertEqual((out["criado"], out["reativado"]), (False, False))

    def test_os_erros(self):
        self.assertApiError(404, self.store.substitute, "nao-existe", {"name": "X"}, "Ana")
        home = next(i for i in self.store.data["items"] if not self.store.is_cons(i["room"]))
        self.assertApiError(400, self.store.substitute, home["id"], {"name": "X"}, "Ana")
        self.assertApiError(400, self.store.archive_item, home["id"], True, "Ana")
        self.assertApiError(400, self.store.substitute, self.sab["id"], {"id": self.sab["id"]}, "Ana")
        self.assertApiError(400, self.store.substitute, self.sab["id"], {"name": "X", "dur": 9999}, "Ana")
        self.assertApiError(400, self.store.substitute, self.sab["id"], {"name": ""}, "Ana")
        self.store.archive_item(self.sab["id"], True, "Ana")
        self.assertApiError(409, self.store.substitute, self.sab["id"], {"name": "X"}, "Ana")

    def test_o_desfazer_devolve_o_dia_e_o_no_lugar_dele(self):
        """O arquivado voltava aos arquivados com a data de hoje e sem dizer quem ficou no lugar dele."""
        was = {"archived": "2026-01-10T08:00:00-03:00", "replacedBy": self.sab["id"]}
        self.store.item(self.battery["id"]).update(was)
        self.store.substitute(self.sab["id"], {"id": self.battery["id"]}, "Ana")
        self.assertFalse(self.store.item(self.battery["id"]).keys() & was.keys())
        for send, stays in ((was, was), ({"archived": was["archived"], "replacedBy": "nao-existe"}, {"archived": was["archived"]}),
                            ({"archived": was["archived"], "replacedBy": None}, {"archived": was["archived"]})):
            self.store.update_items([{"id": self.battery["id"], "archived": False}], "Ana")
            self.store.update_items([{"id": self.battery["id"], **send}], "Ana")
            self.assertEqual({k: v for k, v in self.store.item(self.battery["id"]).items() if k in was}, stays)
        for crooked in (True, "ontem", 7):
            self.store.update_items([{"id": self.battery["id"], "archived": False}], "Ana")
            self.store.update_items([{"id": self.battery["id"], "archived": crooked}], "Ana")
            self.assertGreater(self.store.item(self.battery["id"])["archived"], "2026-02", "sem um dia que valha, agora")

    def test_arquivar_e_voltar(self):
        it = self.store.archive_item(self.battery["id"], True, "Ana")
        when = it["archived"]
        self.assertEqual(self.store.archive_item(self.battery["id"], True, "Ana")["archived"], when, "de novo: a mesma data")
        it = self.store.archive_item(self.battery["id"], False, "Ana")
        self.assertNotIn("archived", it)

    def test_mover_para_a_casa_tira_o_arquivado(self):
        self.store.archive_item(self.battery["id"], True, "Ana")
        it = self.store.update_item(self.battery["id"], {"room": "sala"}, "Ana")
        self.assertNotIn("archived", it)

    def test_o_desfazer_traz_o_arquivado(self):
        out = self.store.substitute(self.sab["id"], {"name": "Sabonete Beto"}, "Ana")
        old = out["antigo"]
        self.store.delete_item(old["id"])
        back = self.store.create_items([{**old, "_restore": True}], "Ana", restore=True)[0]
        self.assertEqual((back["archived"], back["replacedBy"]), (old["archived"], old["replacedBy"]))


class OutOfSight(Base):
    def test_visible_data_e_os_outros_apps(self):
        self.store.archive_item(self.battery["id"], True, "Ana")
        ids = {i["id"] for i in S.visible_data()[1]}
        self.assertNotIn(self.battery["id"], ids)
        self.assertIn(self.sab["id"], ids)
        self.assertIn(self.battery["id"], {i["id"] for i in S.visible_data(archived=True)[1]})

    def test_o_parecer_fica_guardado(self):
        S.par_save(self.sab["id"], {"nota": 4, "resumo": "Bom."})
        self.store.settings["ai"] = True
        new = self.store.substitute(self.sab["id"], {"name": "Sabonete Beto"}, "Ana")["novo"]
        S.par_save(new["id"], {"nota": 3, "resumo": "Ok."})  # o par_save limpa só os apagados
        self.assertEqual(S.par_of(self.sab["id"])["nota"], 4, "o arquivado continua com o parecer")
        ov = S.par_overview()
        self.assertEqual(ov["itens"][self.sab["id"]], {"nota": 4, "at": mock.ANY, "arquivado": True})
        self.assertNotIn("arquivado", ov["itens"][new["id"]])
        # a avaliação dos que faltam não pega o arquivado: sem parecer, só a pilha, que está nos arquivados
        self.store.archive_item(self.battery["id"], True, "Ana")
        with mock.patch.object(S, "SUPERVISOR_TOKEN", "x"), mock.patch.object(S.threading, "Thread") as th:
            self.assertApiError(400, S.par_batch_start, {})
            self.store.archive_item(self.battery["id"], False, "Ana")
            S.par_batch_start({})
        self.assertEqual(th.call_args.kwargs["args"][1], [self.battery["id"]])


class Tools(Base):
    def test_a_lista(self):
        self.assertEqual(definitions.BY_NAME_MAP["substituir_por_foto"]["anexo"], ["image/jpeg"])
        self.assertNotIn("anexo", definitions.BY_NAME_MAP["substituir_consumivel"])
        for n in ("substituir_consumivel", "substituir_por_foto", "arquivar_consumivel"):
            self.assertTrue(definitions.BY_NAME_MAP[n]["grava"])
            self.assertFalse(definitions.BY_NAME_MAP[n].get("apaga"))

    def test_substituir_por_nome_e_voltar_ao_arquivado(self):
        txt = self.call_fn("substituir_consumivel", {"antigo": self.store.tag(self.sab), "novo": "Sabonete Beto", "duracao_dias": 60})
        self.assertIn("Substituído: Sabonete Aurora foi para os arquivados (o parecer dele fica guardado). No lugar, Sabonete Beto", txt)
        self.assertIn("cadastrado agora, dura 2 meses", txt)
        beto = next(i for i in self.store.data["items"] if i["name"] == "Sabonete Beto")
        # o arquivado pelo nome, sem acento nem maiúscula: volta
        txt = self.call_fn("substituir_consumivel", {"antigo": beto["id"], "novo": "sabonete aurora"})
        self.assertIn("voltou dos arquivados", txt)
        self.assertNotIn("archived", self.store.item(self.sab["id"]))
        # um que está em uso
        self.assertIn("já estava cadastrado", self.call_fn("substituir_consumivel", {"antigo": self.sab["id"], "novo": self.battery["id"]}))
        self.error("substituir_consumivel", {"antigo": "nao-existe", "novo": "X"}, "Item não encontrado")
        home = next(i for i in self.store.data["items"] if not self.store.is_cons(i["room"]))
        self.error("substituir_consumivel", {"antigo": home["id"], "novo": "X"}, "não é um consumível")
        self.error("substituir_consumivel", {"antigo": self.battery["id"], "novo": "X", "duracao_dias": -1}, "duracao_dias")

    def test_pela_foto(self):
        read_data = {"items": [{"name": "Sabonete Beto", "details": "Barra, 90 g.", "cat": "c-higiene"}]}
        with mock.patch.object(S, "ai_enabled", return_value=True), mock.patch.object(S, "ai_identify", return_value=read_data) as ia:
            txt = self.call_fn("substituir_por_foto", {"antigo": self.sab["id"], "duracao_dias": 60}, PHOTO)
        self.assertEqual(ia.call_args.args[0]["consumivel"], True)
        self.assertIn("No lugar, Sabonete Beto", txt)
        beto = next(i for i in self.store.data["items"] if i["name"] == "Sabonete Beto")
        self.assertEqual((beto["dur"], beto["details"], len(beto["photos"])), (60, "Barra, 90 g.", 1))
        # com o nome de um arquivado: volta, e fica com a foto (não tinha nenhuma)
        with mock.patch.object(S, "ai_identify") as ia:
            txt = self.call_fn("substituir_por_foto", {"antigo": beto["id"], "nome": "Sabonete Aurora"}, PHOTO)
        ia.assert_not_called()
        self.assertIn("voltou dos arquivados", txt)
        self.assertEqual(len(self.store.item(self.sab["id"])["photos"]), 1)
        self.error("substituir_por_foto", {"antigo": beto["id"], "nome": "X"}, "já está nos arquivados", PHOTO)

    def test_1_160_1_pela_foto_com_varias_fotos(self):
        """Todas as fotos da mensagem vão para o que entra (a IA lê a primeira); o que já existia com foto fica com as dele."""
        photos = [{"tipo": "image/jpeg", "nome": f"f{k}.jpg", "b64": "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8" + bytes([k]) * 200).decode()}
                 for k in (1, 2, 3)]
        read_data = {"items": [{"name": "Sabonete Beto", "details": "", "cat": "c-higiene"}]}
        with mock.patch.object(S, "ai_enabled", return_value=True), mock.patch.object(S, "ai_identify", return_value=read_data) as ia:
            F.call_fn("substituir_por_foto", {"antigo": self.sab["id"]}, ANA, "CorrerIA", attachment=photos[-1], attachments=photos)
        beto = next(i for i in self.store.data["items"] if i["name"] == "Sabonete Beto")
        self.assertEqual(ia.call_count, 1)
        self.assertEqual(ia.call_args.args[0]["file"], beto["photos"][0], "a IA lê a primeira")
        self.assertEqual(len(beto["photos"]), 3)
        before = set(os.listdir(S.PHOTOS_DIR))
        F.call_fn("substituir_por_foto", {"antigo": self.battery["id"], "nome": "Sabonete Beto"}, ANA, "CorrerIA", attachment=photos[-1], attachments=photos)
        self.assertEqual(set(os.listdir(S.PHOTOS_DIR)), before, "já tinha as fotos dele: as novas não ficam")
        with mock.patch.object(S, "ai_enabled", return_value=False), self.assertRaises(values.ToolError):
            F.call_fn("substituir_por_foto", {"antigo": beto["id"]}, ANA, "CorrerIA", attachment=photos[-1], attachments=photos)
        self.assertEqual(set(os.listdir(S.PHOTOS_DIR)), before, "sem ler, as fotos saem")

    def test_pela_foto_sem_a_ia_ou_sem_ler(self):
        with mock.patch.object(S, "ai_enabled", return_value=False):
            self.error("substituir_por_foto", {"antigo": self.sab["id"]}, "IA do InventarIA está desligada", PHOTO)
        with mock.patch.object(S, "ai_enabled", return_value=True), mock.patch.object(S, "ai_identify", return_value={"items": []}):
            self.error("substituir_por_foto", {"antigo": self.sab["id"]}, "Não reconheci o produto", PHOTO)
        with mock.patch.object(S, "ai_enabled", return_value=True), mock.patch.object(S, "ai_identify", side_effect=S.ApiError(502, "Fora do ar.")):
            self.error("substituir_por_foto", {"antigo": self.sab["id"]}, "Não consegui ler a foto (Fora do ar.)", PHOTO)

    def test_arquivar_buscar_e_ver(self):
        self.assertIn("foi para os arquivados", self.call_fn("arquivar_consumivel", {"id": self.battery["id"]}))
        self.assertIn("já está nos arquivados", self.call_fn("arquivar_consumivel", {"id": self.battery["id"]}))
        findings = json.loads(self.call_fn("buscar_itens", {"arquivados": True}))
        self.assertEqual([i["id"] for i in findings["itens"]], [self.battery["id"]])
        self.assertTrue(findings["itens"][0]["arquivado_em"])
        self.assertNotIn(self.battery["id"], [i["id"] for i in json.loads(self.call_fn("buscar_itens", {}))["itens"]])
        self.error("buscar_itens", {"arquivados": "sim"}, "arquivados é true ou false")
        self.assertIn("voltou a ser usado", self.call_fn("arquivar_consumivel", {"id": self.battery["id"], "voltar_a_usar": True}))
        self.assertIn("já está em uso", self.call_fn("arquivar_consumivel", {"id": self.battery["id"], "voltar_a_usar": True}))
        self.call_fn("substituir_consumivel", {"antigo": self.sab["id"], "novo": "Sabonete Beto"})
        view = json.loads(self.call_fn("ver_item", {"id": self.sab["id"]}))
        self.assertTrue(view["arquivado_em"])
        self.assertEqual(view["substituido_por"]["nome"], "Sabonete Beto")

    def test_pareceres_com_o_arquivado(self):
        self.store.settings["ai"] = True
        S.par_save(self.sab["id"], {"nota": 4, "resumo": "Bom."})
        self.store.archive_item(self.sab["id"], True, "Ana")
        self.store.archive_item(self.battery["id"], True, "Ana")
        with mock.patch.object(S, "ai_enabled", return_value=True):
            out = json.loads(self.call_fn("pareceres", {}))
        self.assertEqual(out["com_parecer"][0]["arquivado"], True)
        self.assertNotIn(self.battery["id"], [x["id"] for x in out["sem_parecer"]], "o arquivado sem parecer não pede avaliação")
