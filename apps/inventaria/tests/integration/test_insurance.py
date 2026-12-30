"""IN-R43: o Relatório para o seguro pelo HTTP, com o servidor de verdade: o PDF (só os itens da casa, a partir de um valor, o total, a loja e o dia
da compra de uma nota lida), as notas anexadas em imagem (a cópia menor que a tela guarda antes de baixar), as recusas e a pasta temporária limpa.
Lojas e notas inventadas."""
import json
import os
import re
import tempfile
import time
import unittest
import urllib.parse
import zlib

from _boot import AppServer, ServerCase

RAW = {"Content-Type": "application/octet-stream"}
PDF = b"%PDF-1.4\n% nota inventada\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 60


def jpg(wid, alt, weight=300):
    hdr = b"\xff\xd8\xff\xc0\x00\x11\x08" + alt.to_bytes(2, "big") + wid.to_bytes(2, "big") + b"\x03" + b"\x00" * 12
    return hdr + b"\x00" * (weight - len(hdr))


def pages(raw):
    out = []
    for m in re.finditer(rb"stream\n(.*?)\nendstream", raw, re.S):
        try:
            out.append(zlib.decompress(m[1]).decode("latin-1"))
        except zlib.error:
            pass  # uma foto
    return out


class Safe(ServerCase):
    def setUp(self):
        self.app.ok("PUT", "api/settings", {"anexos": True})

    def lowers(self, q="", app=None):
        st, h, body = (app or self.app).get("api/relatorio/seguro.pdf" + q)
        self.assertEqual(st, 200, body)
        self.assertEqual(body[:5], b"%PDF-")
        self.assertEqual(int(h["Content-Length"]), len(body))
        return h, pages(body), body

    def attaches(self, iid, name, datum):
        st, _, out = self.app.request("POST", f"api/items/{iid}/anexos?nome={urllib.parse.quote(name)}", raw=datum, headers=RAW)
        self.assertEqual(st, 201, out)
        a = out["item"]["anexos"][-1]["file"]
        self.addCleanup(self.app.delete, f"api/items/{iid}/anexos/{a}")
        return f"api/items/{iid}/anexos/{a}", a

    def test_o_arquivo(self):
        h, ps, _ = self.lowers()
        self.assertEqual(h["Content-Type"], "application/pdf")
        self.assertRegex(h["Content-Disposition"], r'^attachment; filename="inventario-seguro-\d{4}-\d\d-\d\d\.pdf"$')
        self.assertEqual((h["Cache-Control"], h["X-Content-Type-Options"]), ("no-store", "nosniff"))
        self.assertIn("(Para o seguro \xb7 a partir de R$ 500 \xb7 ", ps[0], "sem dizer quanto, R$ 500")
        self.assertIn("(R$ 23.330)", ps[-1], "o total, no fim")
        _, ps, _ = self.lowers("?min=2500&cor=%2362b5ff&tinta=%231f5f96")
        self.assertIn("a partir de R$ 2.500", ps[0])
        self.assertIn("(R$ 6.400)", ps[0])
        self.assertIn("0.384 0.710 1.000 rg", ps[0], "na cor do módulo")
        _, ps, _ = self.lowers("?min=10000000&cor=azul")
        self.assertIn("(Nenhum item a partir de R$ 10.000.000.)", ps[0])
        end = time.monotonic() + 10  # o servidor apaga o arquivo logo depois de mandar o último pedaço
        while [f for f in os.listdir(self.app.path("data", "tmp")) if f.endswith(".pdf")]:
            self.assertLess(time.monotonic(), end, "o arquivo ficou no tmp")
            time.sleep(0.05)

    def test_as_recusas(self):
        for v in ("0", "-5", "abc", "10000001", "12.5"):
            st, _, out = self.app.get(f"api/relatorio/seguro.pdf?min={v}")
            self.assertEqual((st, out["error"]), (400, "A partir de: um valor de R$ 1 a R$ 10.000.000."), v)

    def test_so_os_itens_da_casa(self):
        app = self.fresh()
        app.ok("PUT", "api/settings", {"bens": True, "consumiveis": True})
        app.ok("POST", "api/rooms", {"kind": "bens"})
        app.ok("POST", "api/items", {"room": "bens", "name": "Terreno do sítio", "cat": "imoveis", "value": 90000})
        _, ps, _ = self.lowers(app=app)
        self.assertNotIn("Terreno", "".join(ps), "um bem não é da casa: o seguro dele é outro")
        self.assertIn("(R$ 23.330)", ps[-1])

    def test_a_nota_lida_diz_a_loja_e_o_dia(self):
        out = self.app.ok("POST", "api/nfce/salvar", {"emitente": "Loja Exemplo", "data": "16/12/2025", "room": "sala",
                                                      "itens": [{"nome": "Projetor de teste", "qtd": 1, "un": "UN", "valor": 7000, "destino": "item", "ean": "7891000100103", "cat": "eletronicos"}]})
        iid = out["items"][0]["id"]
        self.addCleanup(self.app.delete, f"api/items/{iid}")
        _, ps, _ = self.lowers("?min=5000")
        for t in ("(Projetor de teste)", "(Comprado em)", "(16/12/2025)", "(Loja)", "(Loja Exemplo)"):
            self.assertIn(t, ps[0])

    def test_a_nota_em_imagem_entra_pela_copia(self):
        note, a = self.attaches("esc-001", "nota do notebook.jpg", jpg(3000, 4000, 5000))
        pay_slip, b = self.attaches("esc-001", "recibo.png", PNG)
        self.attaches("coz-004", "nota fiscal.pdf", PDF)
        self.assertEqual(self.app.ok("GET", "api/relatorio/notas"), {"prontas": []})
        _, ps, _ = self.lowers()
        self.assertIn("(nota do notebook.jpg, recibo.png)", ps[0], "sem a cópia, o nome")
        before = len(ps)
        st, h, body = self.app.get(note + "/menor")
        self.assertEqual((st, h["Content-Type"], body), (200, "image/jpeg", jpg(3000, 4000, 5000)), "na tela, a própria, enquanto não há cópia")
        self.assertEqual(self.app.get(pay_slip + "/menor")[1]["Content-Type"], "image/png")
        for target, datum in ((note, jpg(1200, 1600, 900)), (pay_slip, jpg(800, 600, 700))):
            st, _, out = self.app.request("POST", target + "/menor", raw=datum, headers=RAW)
            self.assertEqual((st, out), (201, {"ok": True}))
        self.assertEqual(self.app.ok("GET", "api/relatorio/notas"), {"prontas": sorted([a, b])})
        st, h, body = self.app.get(pay_slip + "/menor")
        self.assertEqual((h["Content-Type"], body), ("image/jpeg", jpg(800, 600, 700)))
        _, ps, raw = self.lowers()
        self.assertEqual(len(ps), before + 2, "uma página por nota em imagem")
        self.assertIn("(ESC-001 \xb7 nota do notebook.jpg)", ps[-2])
        self.assertIn("(ESC-001 \xb7 recibo.png)", ps[-1])
        self.assertIn(jpg(1200, 1600, 900), raw, "a cópia, inteira")
        self.assertIn("(nota fiscal.pdf)", "".join(ps), "a que é PDF, só o nome")
        # com os Anexos desligados, nenhuma nota
        self.app.ok("PUT", "api/settings", {"anexos": False})
        _, ps, _ = self.lowers()
        self.assertNotIn("nota do notebook", "".join(ps))
        self.app.ok("PUT", "api/settings", {"anexos": True})
        # a cópia fica fora do Exportar e sai com o anexo
        self.assertNotIn(b"nota-" + a[:24].encode(), self.app.get("api/export.zip")[2])
        self.assertEqual(self.app.delete(note)[0], 200)
        self.assertEqual(self.app.ok("GET", "api/relatorio/notas"), {"prontas": [b]})
        self.assertEqual(sorted(f for f in os.listdir(self.app.path("data", "tmp")) if f.startswith("nota-")), [f"nota-{b[:24]}.jpg"])

    def test_a_copia_que_nao_serve(self):
        note, _ = self.attaches("sal-001", "nota.jpg", jpg(900, 1200))
        fiscal, _ = self.attaches("sal-001", "nota.pdf", PDF)
        for target, datum, at in ((note, PNG, 400), (note, jpg(4001, 900), 400), (note, b"", 400), (fiscal, jpg(900, 1200), 400), (note, jpg(900, 1200, 1536 * 1024 + 1), 413),
                               ("api/items/sal-001/anexos/" + "0" * 24 + ".jpg", jpg(900, 1200), 404)):
            st, _, out = self.app.request("POST", target + "/menor", raw=datum, headers=RAW)
            self.assertEqual(st, at, out)
        self.assertEqual(self.app.get(fiscal + "/menor")[0], 404)
        self.assertEqual(self.app.ok("GET", "api/relatorio/notas"), {"prontas": []})
        self.assertEqual(self.app.request("POST", note + "/menor", raw=jpg(4000, 900), headers=RAW)[0], 201, "a de uma nota comprida, até 4000 pontos")


class WithGerencia(unittest.TestCase):
    def test_o_valor_de_hoje(self):
        """Com a Depreciação ligada, o PDF usa o valor de hoje, como a tela, e diz o gravado e a data dele."""
        file = os.path.join(tempfile.mkdtemp(prefix="inv-ger-"), "integracao.json")
        with open(file, "w", encoding="utf-8") as f:
            json.dump({"app": "gerencia", "nome": "GerencIA", "depreciacao": {"eletronicos": 50, "outros": 0}}, f)
        app = AppServer(env={"INV_GERENCIA": file})
        self.addCleanup(app.stop)
        app.ok("PUT", "api/settings", {"deprec": True})
        app.ok("PUT", "api/items/esc-001", {"value": 9000, "valueAt": "2020-01-01"})
        body = app.get("api/relatorio/seguro.pdf?min=1")[2]
        together = "".join(pages(body))
        self.assertIn("valor de hoje", together)
        self.assertIn("(R$ 9.000 em 01/01/2020)", together)
        self.assertNotIn("(R$ 9.000)", together)


if __name__ == "__main__":
    unittest.main()
