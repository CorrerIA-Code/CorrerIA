"""A prévia (preview/preview.js, a da demonstração) aceita o que o servidor aceita: juntar quantos itens quiser, com todas as fotos e os anexos, e mais de seis anexos num item."""
import json
import os
import subprocess
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
RUN = """
import { readFileSync } from "node:fs";
const items = Array.from({ length: 8 }, (_, n) => ({ id: `sal-00${n + 1}`, room: "sala", seq: n + 1, name: `Item ${n + 1}`, cat: "outros", qty: "1", value: 10, photos: [`a${n}.jpg`, `b${n}.jpg`], anexos: [{ file: `${n}.pdf` }] }));
globalThis.window = {};
globalThis.fetch = async () => ({ ok: true, json: async () => ({ rooms: [{ id: "sala", code: "SAL", name: "Sala", order: 0, photos: [] }], items }) });
globalThis.LAW = { data: {} }; globalThis.LIFE = {}; globalThis.TABLE_DAYS = {};
(0, eval)(readFileSync("preview/preview.js", "utf8"));
const ask = window.INV_BACKEND, pdf = () => new Blob([new Uint8Array([0x25, 0x50, 0x44, 0x46, 0x2d])]);
const { item } = await ask("POST", "api/items/juntar", { fica: "sal-001", ids: items.map((i) => i.id) });
await ask("PUT", "api/settings", { anexos: true });
await ask("POST", "api/items/sal-001/anexos?nome=nota.pdf", pdf());
const after = (await ask("GET", "api/data")).items[0];
console.log(JSON.stringify([item.photos.length, item.anexos.length, after.anexos.length]));
"""


class Preview(unittest.TestCase):
    def test_sem_os_limites_que_o_servidor_nao_tem(self):
        r = subprocess.run(["node", "--input-type=module", "-e", RUN], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60, check=False)
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        self.assertEqual(json.loads(r.stdout), [16, 8, 9])


if __name__ == "__main__":
    unittest.main()
