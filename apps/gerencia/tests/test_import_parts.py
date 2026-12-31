"""O Importar de um arquivo grande, em partes: a casa traz de volta o que ela mesma exportou, por maior que seja. Dados inventados."""
import io
import json
import os
import unittest
import unittest.mock as mock
import zipfile

from tests.test_notices import S
from data import imports
from shared import upload_parts

PHOTO = b"\xff\xd8" + os.urandom(1 << 20)


def exported(photos):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("gerencia.json", json.dumps({"investimentos": [{"id": "i1", "nome": "CDB", "valor": 10, "fotos": [name(k) for k in range(photos)]}]}))
        for k in range(photos):
            z.writestr(f"fotos/{name(k)}", PHOTO)
    return out.getvalue()


def name(k):
    return f"20260101-0000{k:02d}-abcdef.jpg"


class TestParts(unittest.TestCase):
    def setUp(self):
        before = S.load()
        self.addCleanup(lambda: S.save(before, version=False))
        for k in range(40):
            self.addCleanup(lambda p=os.path.join(S.PHOTOS, name(k)): os.path.exists(p) and os.remove(p))

    def send(self, data, lose=()):
        up = imports.in_parts("comecar", {"tamanho": len(data)})
        at, n = 0, 0
        while at < len(data):
            got = imports.in_parts("parte", {"id": up["id"], "de": at}, data[at:at + up["parte"]])["recebido"]
            n += 1
            at = at if n in lose else got  # a resposta perdida: a tela manda a mesma parte de novo
        return up["id"]

    def left(self):
        folder = imports.UPLOADS.folder
        return os.listdir(folder) if os.path.isdir(folder) else []

    def test_mais_de_25_mb_com_as_fotos(self):
        data = exported(40)
        self.assertGreater(len(data), 40 << 20)
        d = imports.in_parts("fim", {"id": self.send(data, lose=(1, 3)), "tamanho": len(data), "nome": "gerencia.zip"})
        self.assertEqual((d["investimentos"][0]["nome"], len(d["investimentos"][0]["fotos"])), ("CDB", 40))
        with open(os.path.join(S.PHOTOS, name(39)), "rb") as f:
            self.assertEqual(f.read(), PHOTO)
        self.assertEqual(self.left(), [], "o que chegou sai da pasta passageira")

    def test_o_que_nao_vale(self):
        for size in (0, -1, None, True, "10", upload_parts.HIGHEST + 1):
            with self.assertRaisesRegex(ValueError, "incompleto"):
                imports.in_parts("comecar", {"tamanho": size})
        with self.assertRaisesRegex(ValueError, "expirou"):
            imports.in_parts("parte", {"id": "../../dados", "de": 0}, b"x")
        with self.assertRaisesRegex(ValueError, "expirou"):
            imports.in_parts("parte", {"id": "a" * 16, "de": 0}, b"x")
        uid = imports.in_parts("comecar", {"tamanho": 10})["id"]
        self.assertEqual(imports.in_parts("parte", {"id": uid, "de": 5}, b"xx"), {"recebido": 0}, "fora de ordem: diz o que falta")
        with self.assertRaisesRegex(ValueError, "incompleto"):
            imports.in_parts("fim", {"id": uid, "tamanho": 10})
        self.assertEqual(self.left(), [])
        uid = imports.in_parts("comecar", {"tamanho": 10})["id"]
        self.assertEqual((imports.in_parts("desistir", {"id": uid}), self.left()), ({"ok": True}, []))

    def test_sem_espaco_e_o_envio_velho(self):
        with mock.patch.object(upload_parts.shutil, "disk_usage", return_value=mock.Mock(free=1 << 20)), self.assertRaisesRegex(ValueError, "Falta espaço livre"):
            imports.in_parts("comecar", {"tamanho": 10})
        old = imports.in_parts("comecar", {"tamanho": 10})["id"]
        path = imports.UPLOADS._path(old)
        os.utime(path, (1, 1))
        uid = imports.in_parts("comecar", {"tamanho": 10})["id"]
        self.assertEqual(self.left(), [f"upload-{uid}"], "o de ontem saiu")
        imports.in_parts("desistir", {"id": uid})


if __name__ == "__main__":
    unittest.main()
