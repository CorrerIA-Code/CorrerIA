"""O Importar em partes: a casa traz de volta o que ela mesma exportou, por maior que seja. Títulos inventados."""
import io
import json
import os
import unittest
import urllib.request
import zipfile
from unittest import mock

from tests import support

S = support.S
PICTURE = b"\xff\xd8\xff" + os.urandom(700_000)


def exported(n, broken=False):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("odisseia.json", json.dumps({"titulos": [{"id": f"t{k:08x}", "tipo": "filme", "nome": f"Rio Lua {k}", "situacao": "quero", "capa": f"t{k:08x}.jpg"} for k in range(1, n + 1)]}))
        for k in range(1, n + 1):
            z.writestr(f"capas/t{k:08x}.jpg", PICTURE)
    data = bytearray(out.getvalue())
    if broken:
        at = data.rindex(PICTURE[:50]) + 5000
        data[at:at + 9] = b"estragado"
    return bytes(data)


class ImportInParts(unittest.TestCase):
    def setUp(self):
        support.clear()
        self.base = support.Server.do_upload()

    def post(self, route, body):
        return support.ask_for(self.base, "POST", route, body)

    def part(self, uid, at, data):
        q = urllib.request.Request(f"{self.base}/api/dados/importar/parte?id={uid}&de={at}", data=data, headers={"Content-Type": "application/octet-stream"})
        with urllib.request.urlopen(q, timeout=20) as r:
            return json.loads(r.read())["recebido"]

    def send(self, data, lose=()):
        st, up = self.post("/api/dados/importar/comecar", {"tamanho": len(data)})
        self.assertEqual(st, 200)
        at, n = 0, 0
        while at < len(data):
            got = self.part(up["id"], at, data[at:at + up["parte"]])
            n += 1
            at = at if n in lose else got  # a resposta que se perdeu: a tela manda a mesma parte outra vez
        return up["id"]

    def left(self):
        folder = S.backup.UPLOADS.folder
        return os.listdir(folder) if os.path.isdir(folder) else []

    def test_the_covers_of_a_big_house(self):
        data = exported(30)
        self.assertGreater(len(data), 20 << 20)
        st, r = self.post("/api/dados/importar/fim", {"id": self.send(data, lose=(1, 3)), "tamanho": len(data)})
        self.assertEqual((st, len(S.read()["titulos"])), (200, 30), r)
        with open(S.cover_path("t0000001e.jpg"), "rb") as f:
            self.assertEqual(f.read(), PICTURE)
        self.assertEqual(self.left(), [], "o que chegou sai da pasta passageira")

    def test_a_broken_one_changes_nothing(self):
        self.post("/api/dados/importar/fim", {"id": self.send(exported(2)), "tamanho": len(exported(2))})
        before = S.read()["titulos"]
        data = exported(3, broken=True)
        st, r = self.post("/api/dados/importar/fim", {"id": self.send(data), "tamanho": len(data)})
        self.assertEqual((st, r["erro"]), (400, "O arquivo está danificado. Exporte de novo e tente outra vez."))
        self.assertEqual((S.read()["titulos"], self.left()), (before, []), "a capa estragada é dita antes de trocar os dados")

    def test_what_does_not_go(self):
        self.assertEqual(self.post("/api/dados/importar/comecar", {"tamanho": 0})[0], 400)
        uid = self.post("/api/dados/importar/comecar", {"tamanho": 10})[1]["id"]
        self.assertEqual(self.part(uid, 5, b"xx"), 0, "fora de ordem: diz o que falta")
        self.assertIn("incompleto", self.post("/api/dados/importar/fim", {"id": uid, "tamanho": 10})[1]["erro"])
        for bad in ("../../odisseia", "a" * 16):
            self.assertIn("expirou", self.post("/api/dados/importar/fim", {"id": bad, "tamanho": 10})[1]["erro"])
        uid = self.post("/api/dados/importar/comecar", {"tamanho": 10})[1]["id"]
        self.assertEqual((self.post("/api/dados/importar/desistir", {"id": uid})[1], self.left()), ({"ok": True}, []))

    def test_only_who_administers(self):
        for route in ("comecar", "parte", "fim", "desistir"):
            self.assertEqual(S.ADMIN_ONLY[f"/api/dados/importar/{route}"], "importar")
        with mock.patch.object(S.admin_only, "refusal", return_value=(403, "Só quem administra.")):
            self.assertEqual(self.post("/api/dados/importar/comecar", {"tamanho": 10})[0], 403)


if __name__ == "__main__":
    unittest.main()
