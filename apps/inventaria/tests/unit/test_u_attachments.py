"""Os Anexos de um item da casa, de um bem e de um vendido. Guardar (conferido pelos primeiros bytes, até 15 MB, até 6), apagar, a varredura dos
soltos depois de 30 dias, o backup e o restaurar, o Ler com a IA (só sugestões, sem número de série nem IMEI), o Mandar ao Gemini Notebook (pela
pasta de entrada, só com o CorrerIA conectado), a ferramenta anexos do CorrerIA e o ler_arquivo com PDF e PNG. Documentos inventados. As fotos que
ninguém usa saem do mesmo jeito (o sweep_photos)."""
import base64
import io
import json
import os
import tempfile
import time
import zipfile
from unittest import mock

from _boot import UnitBase, server as S

from ai import tools_inventaria as F
from assistant import definitions_inventaria as definitions  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

PDF = b"%PDF-1.4\n% nota fiscal inventada\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 200
ANA = {"id": "person.ana", "nome": "Ana"}


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings["anexos"] = True
        self.it = self.store.item("sal-001")

    def stashes(self, datum=PDF, name="Nota fiscal da TV.pdf", iid=None):
        return S.attachment_store(iid or self.it["id"], datum, name)

    def file(self, f):
        return os.path.join(S.ATTACHMENTS_DIR, f)


class Stash(Base):
    def test_guarda_o_pdf_com_nome_sorteado(self):
        it = self.stashes()
        a = it["anexos"][0]
        self.assertRegex(a["file"], r"^[a-f0-9]{24}\.pdf$")
        self.assertEqual((a["nome"], a["tipo"], a["tam"]), ("Nota fiscal da TV.pdf", "application/pdf", len(PDF)))
        self.assertTrue(a["em"].startswith("20"))
        with open(self.file(a["file"]), "rb") as fh:
            self.assertEqual(fh.read(), PDF)
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(os.stat(self.file(a["file"])).st_mode & 0o777, 0o600)
        self.assertEqual(self.store.item(self.it["id"])["updatedAt"], self.it["updatedAt"], "o Editar aberto salva sem conflito")

    def test_o_tipo_pelos_primeiros_bytes(self):
        self.assertEqual([S.file_kind(x) for x in (PDF, PNG, JPG, b"RIFF0000WEBPVP8 ", b"PK\x03\x04docx")],
                         ["application/pdf", "image/png", "image/jpeg", "image/webp", ""])
        self.assertApiError(400, self.stashes, b"PK\x03\x04 um docx inventado", "contrato.pdf", msg_part="Use um PDF ou uma foto")
        self.assertEqual(self.stashes(PNG, "foto.pdf")["anexos"][0]["tipo"], "image/png", "o nome não decide o tipo")

    def test_ate_15_mb_e_6_por_item(self):
        self.assertApiError(413, self.stashes, b"%PDF-" + b"0" * S.ATTACHMENT_MAX, msg_part="15 MB")
        for n in range(6):
            self.stashes(name=f"doc {n}.pdf")
        self.assertApiError(400, self.stashes, msg_part="até 6 anexos")
        self.assertEqual(len(os.listdir(S.ATTACHMENTS_DIR)), 6, "o sétimo não ficou no disco")

    def test_o_nome_sem_caminho(self):
        a = self.stashes(name="../../etc/\x00senha\\x.pdf")["anexos"][0]
        self.assertNotIn("/", a["nome"])
        self.assertNotIn("\\", a["nome"])
        self.assertEqual(self.stashes(PNG, "")["anexos"][1]["nome"], "foto.png")

    def test_desligado_consumivel_e_item_que_nao_existe(self):
        self.store.settings["anexos"] = False
        self.assertApiError(409, self.stashes, msg_part="Anexos em Mais")
        self.store.settings["anexos"] = True
        self.store.settings.update(itens=False, bens=False, consumiveis=True)
        self.assertFalse(S.attachments_enabled(), "sem os itens e os bens, não há anexos")
        self.store.settings.update(itens=True, bens=True)
        self.store.create_room({"kind": "consumiveis"})
        area = next(r for r in self.store.data["rooms"] if r.get("kind") == "consumiveis")
        c = self.store.create_items([{"room": area["id"], "name": "Creme inventado"}], None)[0]
        self.assertApiError(400, self.stashes, iid=c["id"], msg_part="consumível não tem anexos")
        self.assertApiError(404, self.stashes, iid="nao-existe")

    def test_o_recibo_de_um_vendido(self):
        self.store.sell_item(self.it["id"], 300, "2026-11-01", "Ana")
        v = self.stashes(name="Recibo.pdf")
        self.assertEqual((v["soldValue"], v["anexos"][0]["nome"]), (300.0, "Recibo.pdf"))
        self.assertEqual(self.store.sold_item(self.it["id"])["anexos"][0]["nome"], "Recibo.pdf")


class Delete(Base):
    def test_apaga_o_registro_e_o_arquivo(self):
        f = self.stashes()["anexos"][0]["file"]
        it = S.attachment_delete(self.it["id"], f)
        self.assertNotIn("anexos", it)
        self.assertFalse(os.path.exists(self.file(f)))
        self.assertApiError(404, S.attachment_delete, self.it["id"], f)
        self.assertApiError(404, S.attachment_find, self.it["id"], "nao.pdf")

    def test_apagar_o_item_deixa_30_dias_e_a_varredura_tira(self):
        f = self.stashes()["anexos"][0]["file"]
        other = self.stashes(name="manual.pdf", iid="sal-002")["anexos"][0]["file"]
        stale = time.time() - 90 * 86400
        for x in (f, other):
            os.utime(self.file(x), (stale, stale))
        self.store.delete_item(self.it["id"])
        self.assertTrue(os.path.exists(self.file(f)), "fica para o Desfazer")
        self.assertEqual(S.attachments_sweep(), 0, "solto há menos de 30 dias: fica")
        self.assertEqual(S.attachments_sweep(time.time() + 31 * 86400), 1, "depois de 30 dias sai; o em uso, nunca")
        self.assertFalse(os.path.exists(self.file(f)))
        self.assertTrue(os.path.exists(self.file(other)))

    def test_o_desfazer_traz_os_anexos(self):
        it = self.stashes()
        self.store.delete_item(it["id"])
        back = self.store.create_items([dict(it)], None, restore=True)[0]
        self.assertEqual(back["anexos"], it["anexos"])
        dup = self.store.create_items([{k: v for k, v in it.items() if k != "id"}], None)[0]
        self.assertNotIn("anexos", dup, "o Duplicar não leva os anexos")

    def test_o_vendido_apagado_e_a_restauracao_soltam(self):
        f = self.stashes()["anexos"][0]["file"]
        self.store.sell_item(self.it["id"], 10, "2026-11-01", None)
        stale = time.time() - 90 * 86400
        os.utime(self.file(f), (stale, stale))
        self.store.delete_sold(self.it["id"])
        self.assertGreater(os.path.getmtime(self.file(f)), time.time() - 60, "o recibo conta 30 dias de hoje")
        g = self.stashes(iid="sal-002")["anexos"][0]["file"]
        os.utime(self.file(g), (stale, stale))
        data = json.loads(json.dumps(self.store.data))
        for i in data["items"]:
            i.pop("anexos", None)
        self.store.replace_all(data)
        self.assertGreater(os.path.getmtime(self.file(g)), time.time() - 60, "o arquivo novo sem ele: 30 dias de hoje")


class LoosePhotos(UnitBase):
    """A foto de um item apagado, ou de um item novo que não foi salvo, ficava para sempre."""
    DAY = 86400

    def setUp(self):
        super().setUp()
        self.now = time.time()
        for n in ("solta.jpg", "outra.jpg"):
            self.by(n)

    def by(self, name, days=200):
        for d in (S.PHOTOS_DIR, S.THUMBS_DIR):
            p = os.path.join(d, name)
            with open(p, "wb") as f:
                f.write(JPG)
            os.utime(p, (self.now - days * self.DAY,) * 2)

    def has(self, name):
        return [os.path.exists(os.path.join(d, name)) for d in (S.PHOTOS_DIR, S.THUMBS_DIR)]

    def test_30_dias_de_quando_foi_vista_solta(self):
        before = sorted(os.listdir(S.PHOTOS_DIR))
        self.assertEqual(S.sweep_photos(self.now), 0, "a data do arquivo é a da foto: os dias contam de hoje")
        self.assertEqual(S.sweep_photos(self.now + 29 * self.DAY), 0)
        self.assertEqual(S.sweep_photos(self.now + 31 * self.DAY), 2)
        self.assertEqual((self.has("solta.jpg"), self.has("outra.jpg")), ([False, False], [False, False]))
        self.assertEqual(sorted(os.listdir(S.PHOTOS_DIR)), [n for n in before if n not in ("solta.jpg", "outra.jpg")], "as da casa ficam")
        self.assertEqual(S.read_json_ok(S.LOOSE_PHOTOS), {})

    def test_em_uso_em_qualquer_lugar_fica(self):
        for n in ("versao.jpg", "vendido.jpg", "estragado.jpg", "comodo.jpg", "voltou.jpg"):
            self.by(n)
        self.store.data["sold"] = [{"id": "v1", "name": "Banqueta", "photos": ["vendido.jpg"]}]
        self.store.data["rooms"][0]["photos"] = [{"file": "comodo.jpg", "label": ""}]
        self.store.save()
        S.write_json_atomic(os.path.join(S.HISTORY_DIR, "inventario-20260101-120000.json"), {"rooms": [], "items": [{"id": "x", "photos": ["versao.jpg"]}]})
        with open(os.path.join(S.DATA_DIR, "inventario.json.corrompido"), "w", encoding="utf-8") as f:
            f.write('{"rooms": [], "items": [{"id": "y", "photos": ["estragado.jpg"], ')  # o estragado que alguém ainda pode recuperar
        S.sweep_photos(self.now)
        self.store.update_item("sal-001", {"photos": ["voltou.jpg"]}, None)  # solta por um tempo e usada de novo: os dias recomeçam
        S.sweep_photos(self.now + 20 * self.DAY)
        self.store.update_item("sal-001", {"photos": []}, None)
        for f in os.listdir(S.HISTORY_DIR):
            if f != "inventario-20260101-120000.json":
                os.unlink(os.path.join(S.HISTORY_DIR, f))
        self.assertEqual(S.sweep_photos(self.now + 31 * self.DAY), 2, "só a solta e a outra")
        for n in ("versao.jpg", "vendido.jpg", "estragado.jpg", "comodo.jpg", "voltou.jpg"):
            self.assertEqual(self.has(n), [True, True], n)

    def test_sem_saber_o_que_esta_em_uso_nao_apaga(self):
        S.sweep_photos(self.now)
        after = self.now + 90 * self.DAY
        with mock.patch.object(self.store, "bad", True):
            self.assertEqual(S.sweep_photos(after), 0, "os dados não abriram")
        with mock.patch.object(S, "HISTORY_DIR", os.path.join(S.DATA_DIR, "nao-existe")):
            self.assertEqual(S.sweep_photos(after), 0, "a pasta das versões não abriu")
        self.assertEqual(self.has("solta.jpg"), [True, True])
        S.write_json_atomic(S.LOOSE_PHOTOS, {"solta.jpg": "lixo", "outra.jpg": -5})  # a lista estragada: os dias recomeçam
        self.assertEqual(S.sweep_photos(after), 0)
        with mock.patch.object(S, "write_json_atomic", side_effect=OSError("disco cheio")):
            self.assertEqual(S.sweep_photos(after + self.DAY), 0, "sem gravar a lista, o app sobe do mesmo jeito")


class File(Base):
    def test_check_inventory_so_deixa_os_bons(self):
        bom = {"file": "a" * 24 + ".pdf", "nome": "Nota", "tipo": "application/pdf", "tam": 10, "em": "2026-11-01", "nb": "2026-11-02"}
        d = json.loads(json.dumps(self.store.data))
        d["items"][0]["anexos"] = [bom, dict(bom), {"file": "../x.pdf", "tipo": "application/pdf"}, {"file": "b" * 24 + ".png", "tipo": "application/pdf"},
                                   {"file": "c" * 24 + ".jpg", "tipo": ["x"]}, "lixo"]
        d["items"][1]["anexos"] = "lixo"
        d["sold"] = [dict(d["items"][2], soldAt="2026-11-01", anexos=[bom, {"file": 3}])]
        out = S.Store.check_inventory(d)
        self.assertEqual(out["items"][0]["anexos"], [bom])
        self.assertNotIn("anexos", out["items"][1])
        self.assertEqual(out["sold"][0]["anexos"], [bom])
        self.assertEqual(S.clean_attachments([dict(bom, file=f"{i:024x}.pdf") for i in range(9)]).__len__(), 6)

    def test_backup_e_restaurar(self):
        f = self.stashes()["anexos"][0]["file"]
        g = self.stashes(PNG, "foto da garantia.png", iid="sal-002")["anexos"][0]["file"]
        with open(self.file("ffffffffffffffffffffffff.pdf"), "wb") as fh:
            fh.write(PDF)  # solto: não vai
        buf = io.BytesIO()
        S.write_zip(buf)
        z = zipfile.ZipFile(io.BytesIO(buf.getvalue()))
        self.assertEqual(sorted(n for n in z.namelist() if n.startswith("anexos/")), sorted([f"anexos/{f}", f"anexos/{g}"]))
        for x in os.listdir(S.ATTACHMENTS_DIR):
            os.unlink(self.file(x))
        full_path = os.path.join(tempfile.mkdtemp(prefix="inv-anx-"), "backup.zip")
        with open(full_path, "wb") as fh:
            fh.write(buf.getvalue())
        self.assertEqual(S.inspect_file(full_path)["kind"], "backup")
        S.restore_zip(full_path, "antes-de-restaurar")
        with open(self.file(f), "rb") as fh:
            self.assertEqual(fh.read(), PDF)
        self.assertTrue(os.path.exists(self.file(g)))
        self.assertEqual(self.store.item("sal-001")["anexos"][0]["file"], f)
        # um zip só com anexos (parte de um backup): eles chegam, os itens não mudam
        os.unlink(self.file(g))
        so = os.path.join(os.path.dirname(full_path), "so.zip")
        with zipfile.ZipFile(so, "w") as zz:
            zz.writestr(f"x/anexos/{g}", PNG)
            zz.writestr("anexos/../../fora.pdf", PDF)
        S.restore_zip(so, "antes-de-importar")
        self.assertTrue(os.path.exists(self.file(g)))
        self.assertFalse(os.path.exists(os.path.join(S.DATA_DIR, "fora.pdf")))

    def test_a_data_da_compra_vira_a_data_do_valor(self):
        it = self.store.update_item(self.it["id"], {"value": 1899.9, "valueAt": "14/03/2026"}, "Ana")
        self.assertEqual((it["value"], it["valueAt"][:10]), (1899.9, "2026-03-14"))
        self.assertApiError(400, self.store.update_item, self.it["id"], {"valueAt": "2099-01-01"}, None, msg_part="data da compra")
        self.assertApiError(400, self.store.update_item, self.it["id"], {"valueAt": "ontem"}, None, msg_part="data da compra")
        self.assertEqual(S.attachment_day("2026-03-14T10:00:00-03:00"), "2026-03-14")
        self.assertEqual(S.attachment_day("31/02/2026"), "")
        self.assertEqual(S.attachment_day("1999-01-01"), "")


class Read(Base):
    def test_so_sugestoes_sem_serie_nem_imei(self):
        f = self.stashes()["anexos"][0]["file"]
        with mock.patch.object(S, "AI_MOCK", True):
            self.store.settings["ai"] = True
            r = S.ai_read_attachment(self.it["id"], f)
        self.assertEqual(r["sugestoes"], {"comprado_em": "2026-03-14", "valor": 1899.9, "loja": "Loja Exemplo", "garantia_ate": "2027-03-14"})
        txt = json.dumps(r, ensure_ascii=False)
        for forbidden in ("SN4455667788", "111111111111111", "ABC123456789", "12.345.678"):
            self.assertNotIn(forbidden, txt)
        self.assertEqual(self.store.item(self.it["id"]).get("value"), self.it.get("value"), "nada é gravado sozinho")

    def test_a_limpeza(self):
        s = S.attachment_suggestions({"comprado_em": "2099-01-01", "valor": True, "loja": "Tel 11 3333-4444", "garantia_ate": "lixo", "serial": "X"})
        self.assertEqual(s, {})
        s = S.attachment_suggestions({"valor": "1.200,50", "loja": "Casa das Coisas — CNPJ 00.000.000/0001-00", "garantia_ate": "2027-01-31"})
        self.assertEqual(s, {"valor": 1200.5, "loja": "Casa das Coisas", "garantia_ate": "2027-01-31"})
        self.assertEqual(S.attachment_suggestions([1, 2]), {})
        self.assertEqual(S.attachment_suggestions({"valor": "abc", "loja": "1234567"}), {})

    def test_pela_ia_do_home_assistant(self):
        f = self.stashes(PNG, "nota.png")["anexos"][0]["file"]
        self.store.settings["ai"] = True
        response = '{"comprado_em": "2026-01-02", "valor": 10, "loja": "Bazar Exemplo", "imei": "123456789012345"}'
        with mock.patch.object(S, "SUPERVISOR_TOKEN", "x"), mock.patch.object(S, "chat_with_files", return_value=response) as ia:
            r = S.ai_read_attachment(self.it["id"], f)
        self.assertEqual(r["sugestoes"], {"comprado_em": "2026-01-02", "valor": 10.0, "loja": "Bazar Exemplo"})
        (prompt, _, files), kw = ia.call_args
        self.assertEqual((files[0][0], files[0][1], kw["task"]), (PNG, "image/png", "InventarIA: ler anexo"))
        self.assertIn("Nunca extraia nem devolva número de série, IMEI", prompt)
        with mock.patch.object(S, "SUPERVISOR_TOKEN", "x"), mock.patch.object(S, "chat_with_files", return_value=None):
            self.assertApiError(502, S.ai_read_attachment, self.it["id"], f)
        with mock.patch.object(S, "SUPERVISOR_TOKEN", "x"), mock.patch.object(S, "chat_with_files", return_value="sem json"):
            self.assertApiError(502, S.ai_read_attachment, self.it["id"], f)
        self.assertApiError(503, S.ai_read_attachment, self.it["id"], f)
        self.store.settings["ai"] = False
        self.assertApiError(409, S.ai_read_attachment, self.it["id"], f, msg_part="IA está desligada")
        self.store.settings.update(ai=True, anexos=False)
        self.assertApiError(409, S.ai_read_attachment, self.it["id"], f, msg_part="anexos estão desligados")


class Notebook(Base):
    def setUp(self):
        super().setUp()
        folder = tempfile.mkdtemp(prefix="inv-nb-")
        self.state = os.path.join(folder, "estado.json")
        p = mock.patch.object(S, "NB_STATE_FILE", self.state)
        p.start()
        self.addCleanup(p.stop)
        S._nb_cache.update(mtime=None, valor={})
        self.store.settings["correria"] = True

    def writes(self, body):
        with open(self.state, "w", encoding="utf-8") as fh:
            json.dump(body, fh)
        t = time.time() + len(json.dumps(body))  # o mtime muda a cada gravação (o cache relê)
        os.utime(self.state, (t, t))

    def test_so_com_o_correria_conectado(self):
        f = self.stashes()["anexos"][0]["file"]
        self.assertEqual(S.nb_info(), {"conectado": False, "envios": {}})
        self.assertApiError(409, S.nb_send, self.it["id"], f, msg_part="não está conectado")
        self.writes({"conectado": False})
        self.assertFalse(S.is_nb_connected())
        self.writes({"conectado": True})
        self.store.settings["correria"] = False
        self.assertFalse(S.is_nb_connected(), "o CorrerIA desligado aqui: não leva")
        self.store.settings["correria"] = True
        self.assertTrue(S.is_nb_connected())
        with open(self.state, "w") as fh:
            fh.write("{meio escrito")
        os.utime(self.state, (time.time() + 999, time.time() + 999))
        self.assertFalse(S.is_nb_connected())

    def test_a_pasta_de_entrada_e_o_status(self):
        f = self.stashes()["anexos"][0]["file"]
        slug = f[:-4]
        self.writes({"conectado": True})
        r = S.nb_send(self.it["id"], f)
        self.assertEqual(r["status"], {"estado": "fila"})
        with open(os.path.join(S.NB_INPUT, f), "rb") as fh:
            self.assertEqual(fh.read(), PDF)
        with open(os.path.join(S.NB_INPUT, f"{slug}.json"), encoding="utf-8") as fh:
            meta = json.load(fh)
        self.assertEqual((meta["titulo"], meta["app"]), (f"{self.it['name']} — Nota fiscal da TV.pdf", "inventario"))
        self.assertRegex(meta["pedido_em"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}$")
        self.assertTrue(self.store.item(self.it["id"])["anexos"][0]["nb"])
        self.assertEqual(S.nb_info()["envios"], {f: {"estado": "fila"}})
        os.unlink(os.path.join(S.NB_INPUT, f))  # o CorrerIA levou
        self.writes({"conectado": True, "ultimo": {f"inventario/{slug}": {"estado": "enviado", "em": "2026-12-13T21:40:00-03:00", "fonte_id": "x"}}})
        self.assertEqual(S.nb_status(f), {"estado": "enviado", "em": "2026-12-13T21:40:00-03:00", "motivo": ""})
        self.writes({"conectado": True, "ultimo": {f"inventario/{slug}": {"estado": "erro", "motivo": "O notebook está cheio"}}})
        self.assertEqual(S.nb_info()["envios"][f]["motivo"], "O notebook está cheio")
        self.writes({"conectado": True, "ultimo": "lixo"})
        self.assertIsNone(S.nb_status(f))
        self.store.settings["anexos"] = False
        self.assertApiError(409, S.nb_send, self.it["id"], f, msg_part="anexos estão desligados")
        self.assertEqual(S.nb_info(), {"conectado": False, "envios": {}})


class CorrerIA(Base):
    def call_fn(self, name, args=None, attachment=None, attachments=None):
        return F.call_fn(name, args or {}, ANA, attachment=attachment, attachments=attachments)

    def test_a_ferramenta_lista_so_os_nomes(self):
        self.assertIn("anexos", {f["nome"] for f in definitions.item_list(only_enabled=True)})
        self.assertIn("anexos", S.correria_resources())
        self.stashes()
        out = json.loads(self.call_fn("anexos", {"id": self.it["id"]}))
        self.assertEqual(out["anexos"], [{"nome": "Nota fiscal da TV.pdf", "tipo": "PDF", "tamanho_kb": 1, "em": out["anexos"][0]["em"]}])
        self.assertNotIn("file", json.dumps(out))
        self.assertIn("não tem anexos", self.call_fn("anexos", {"id": "sal-002"}))
        self.store.sell_item(self.it["id"], 10, "2026-11-01", None)
        self.assertTrue(json.loads(self.call_fn("anexos", {"id": self.it["id"]}))["vendido"])
        self.store.settings["anexos"] = False
        self.assertNotIn("anexos", {f["nome"] for f in definitions.item_list(only_enabled=True)})
        with self.assertRaises(values.ToolError) as cm:
            self.call_fn("anexos", {"id": "sal-002"})
        self.assertIn("Anexos", str(cm.exception))

    def test_um_consumivel_nao_tem(self):
        self.store.settings["consumiveis"] = True
        self.store.create_room({"kind": "consumiveis"})
        area = next(r for r in self.store.data["rooms"] if r.get("kind") == "consumiveis")
        c = self.store.create_items([{"room": area["id"], "name": "Creme inventado"}], None)[0]
        with self.assertRaises(values.ToolError) as cm:
            self.call_fn("anexos", {"id": c["id"]})
        self.assertIn("consumíveis não têm anexos", str(cm.exception))

    def test_ler_arquivo_aceita_pdf_e_png(self):
        self.assertEqual(definitions.BY_NAME_MAP["ler_arquivo"]["anexo"], ["image/jpeg", "image/png", "application/pdf"])
        self.store.settings["ai"] = True
        seen_items = []

        def ia(body):
            seen_items.append(body.get("_arquivo") or body.get("file"))
            return {"items": [{"name": "Televisão inventada", "cat": "eletronicos"}]}
        with mock.patch.object(S, "ai_identify", side_effect=ia):
            out = self.call_fn("ler_arquivo", {}, attachments=[{"tipo": "application/pdf", "b64": base64.b64encode(PDF).decode()},
                                                         {"tipo": "image/png", "b64": "data:image/png;base64," + base64.b64encode(PNG).decode()}])
        self.assertIn("Televisão inventada", out)
        self.assertEqual(seen_items, [(PDF, "application/pdf"), (PNG, "image/png")])
        self.assertEqual(os.listdir(S.PHOTOS_DIR).__len__(), len([x for x in os.listdir(S.PHOTOS_DIR)]), "nada guardado nas fotos")
        with self.assertRaises(values.ToolError):
            self.call_fn("ler_arquivo", {}, attachment={"tipo": "application/pdf", "b64": base64.b64encode(PDF).decode()[:-3] + "*=="})

    def test_ai_identify_com_o_arquivo_cru(self):
        ha = self.fake_ha()
        self.store.settings["ai"] = True
        with mock.patch.object(S, "ha_request", return_value={"service_response": {"data": {"items": [{"name": "Manual inventado", "cat": "outros"}]}}}) as req:
            r = S.ai_identify({"_arquivo": (PDF, "application/pdf")})
        self.assertEqual(r["items"][0]["name"], "Manual inventado")
        att = req.call_args[0][2]["attachments"][0]
        self.assertEqual(att["media_content_type"], "application/pdf")
        self.assertTrue(att["media_content_id"].endswith(".pdf"))
        self.assertApiError(400, S.ai_identify, {"_arquivo": [PDF, "application/pdf"]}, msg_part="Envie uma foto")
        del ha
