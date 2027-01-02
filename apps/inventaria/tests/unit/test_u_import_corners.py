"""O Importar no limite (os tamanhos, as fotos e os anexos do arquivo, o envio em partes) e o número de um item, que nunca volta. Casa de teste, hoje
04/11/2026; nenhum arquivo grande de verdade: os tamanhos são imitados."""
import io
import json
import os
import shutil
import types
import unittest
from unittest import mock

from _boot import UnitBase, helpers

from data import restore
import settings

MB = 1024 * 1024
PHOTO, PAPER = "20261104-100000-abcdef.jpg", "a" * 24 + ".pdf"


class FakeZip:
    """Um .zip de mentira: os nomes, os tamanhos que ele diz ter e o conteúdo de cada um."""

    def __init__(self, sizes, inside=b"{}", error=None):
        self.sizes, self.inside, self.error = sizes, inside, error

    def namelist(self):
        return list(self.sizes)

    def infolist(self):
        return [types.SimpleNamespace(filename=n, file_size=s, is_dir=lambda: False) for n, s in self.sizes.items()]

    def getinfo(self, name):
        return types.SimpleNamespace(file_size=self.sizes[name])

    def read(self, name):
        return self.inside

    def open(self, info):
        if self.error:
            raise self.error
        return io.BytesIO(b"x")


class Import(UnitBase):
    def test_sixty_megabytes_of_inventory(self):
        """Um inventário de 60 MB justos abre; um byte a mais é recusado antes de ler."""
        inside = json.dumps({"rooms": [], "items": []}).encode()
        self.assertEqual(restore._zip_inventory(FakeZip({"inventario.json": 60 * MB}, inside))["items"], [])
        self.assertApiError(400, restore._zip_inventory, FakeZip({"inventario.json": 60 * MB + 1}, inside), msg_part="passa de 60 MB")

    def test_the_photos_and_the_papers(self):
        """A foto e o anexo vão cada um para a pasta dele, também quando a dos anexos não existe; o anexo só o app lê."""
        shutil.rmtree(settings.ATTACHMENTS_DIR, ignore_errors=True)
        sizes = {f"photos/{PHOTO}": 60 * MB, f"anexos/{PAPER}": 10, "photos/20261104-100000-bbbbbb.jpg": 60 * MB + 1}
        self.assertEqual(restore._extract_media(FakeZip(sizes)), 1)
        paper, photo = os.path.join(settings.ATTACHMENTS_DIR, PAPER), os.path.join(settings.PHOTOS_DIR, PHOTO)
        self.assertEqual([os.path.exists(x) for x in (paper, photo, os.path.join(settings.PHOTOS_DIR, "20261104-100000-bbbbbb.jpg"))], [True, True, False])
        if os.name != "nt":
            self.assertEqual([os.stat(x).st_mode & 0o077 == 0 for x in (paper, photo)], [True, False])

    def test_eight_gigabytes(self):
        """Os anexos e as fotos vão até 8 GB ao todo."""
        names = [f"anexos/{n:024x}.pdf" for n in range(137)]
        for last, ok in ((32 * MB, True), (32 * MB + 1, False)):  # 136 de 60 MB e mais 32 MB são 8 GB
            z = FakeZip({**dict.fromkeys(names[:-1], 60 * MB), names[-1]: last})
            if ok:
                restore._extract_media(z)
            else:
                self.assertApiError(400, restore._extract_media, z, msg_part="passam de 8 GB")

    def test_what_did_not_open(self):
        """O Registro diz se foi a foto ou o anexo que não abriu."""
        log = []
        with mock.patch.object(settings.log, "warning", lambda t, *a: log.append(t % a)):
            for name in (f"photos/{PHOTO}", f"anexos/{PAPER}"):
                self.assertApiError(400, restore._extract_media, FakeZip({name: 1}, error=EOFError("fim")))
        self.assertEqual(log, [f"Importar: a foto {PHOTO} não abre: fim", f"Importar: o anexo {PAPER} não abre: fim"])

    def test_the_parts_of_a_big_file(self):
        """O envio vai em partes de 4 MB, até 4 GB; o que ficou pela metade sai depois de 24 horas."""
        self.assertEqual((restore.UPLOAD_CHUNK, restore.UPLOAD_MAX, restore.BIG_IMPORT), (4_194_304, 4_294_967_296, "O arquivo passa de 4096 MB, o máximo para importar."))
        now = 1_793_800_000
        names = {"upload-1.part": 86_400, "upload-2.part": 86_401, "outro.tmp": 999_999}
        for n, age in names.items():
            p = os.path.join(settings.TMP_DIR, n)
            helpers.write_file(p, "x")
            os.utime(p, (now - age, now - age))
        with mock.patch.object(restore.time, "time", lambda: now):
            restore.cleanup_uploads()
        self.assertEqual([os.path.exists(os.path.join(settings.TMP_DIR, n)) for n in names], [True, False, True])


class Numbers(UnitBase):
    """O número de um item (SAL-003) nunca volta: o ResolvIA liga as tarefas por ele."""

    def new(self, rid):
        return self.store.create_items([{"room": rid, "name": "Novo"}], "Ana")[0]["id"]

    def test_the_first_number(self):
        """Apagado o cômodo com um item só, o de mesmo código começa do 2."""
        body = {"name": "Porão", "code": "POR"}
        rid = self.store.create_room(body)["id"]
        self.assertEqual(self.new(rid), "por-001")
        self.store._mark_all()
        self.store.data["rooms"] = [r for r in self.store.data["rooms"] if r["id"] != rid]
        self.store.data["items"] = [i for i in self.store.data["items"] if i["room"] != rid]
        self.assertEqual(self.new(self.store.create_room(body)["id"]), "por-002")

    def test_the_code_it_was_born_with(self):
        """O cômodo mudou de código e saiu: o número de quando o item nasceu não volta num cômodo que use o código antigo."""
        rid = self.store.create_room({"name": "Porão", "code": "POR"})["id"]
        self.new(rid)
        self.store.update_room(rid, {"code": "SUB"})
        self.store._mark_all()
        self.assertEqual({k: self.store.data["lastSeqs"].get(k) for k in ("POR", "SUB")}, {"POR": 1, "SUB": 1})

    def test_the_biggest_one_already_deleted(self):
        """O maior número já usado num cômodo continua valendo depois de restaurar outra casa."""
        self.store.room("sala")["lastSeq"] = 90
        self.store._mark_all()
        self.assertEqual(self.store.data["lastSeqs"]["SAL"], 90)


if __name__ == "__main__":
    unittest.main()
