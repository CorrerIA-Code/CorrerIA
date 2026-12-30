"""Pelo HTTP com o servidor de verdade: Conferir um cômodo (POST /api/rooms/<id>/conferir), num aparelho e continuando noutro, o Achei depois de
terminar, o que volta depois de reiniciar, o backup e a ferramenta do CorrerIA. A casa de teste (inventada)."""
import io
import json
import unittest
import zipfile

from _boot import AppServer, ServerCase


class Check(ServerCase):
    def conf(self, app, rid="varanda"):
        return next(r for r in app.data()["rooms"] if r["id"] == rid).get("conf")

    def brand(self, app, rid="varanda", **body):
        return app.ok("POST", f"api/rooms/{rid}/conferir", body)

    def test_para_num_aparelho_e_continua_noutro(self):
        app = AppServer()
        root, port = app.root, app.port
        try:
            self.assertIsNone(self.conf(app))
            rev = app.ok("GET", "api/rev")["rev"]
            r = self.brand(app, marcas={"var-001": "aqui", "var-002": "nao"})
            self.assertEqual((r["room"]["id"], r["room"]["conf"]["aqui"], r["room"]["conf"]["nao"]), ("varanda", ["var-001"], ["var-002"]))
            self.assertGreater(r["rev"], rev, "as outras telas abertas ficam sabendo")
            app.stop(clean=False)
            app = AppServer(root=root, port=port)
            self.assertEqual(self.conf(app), r["room"]["conf"], "parou aqui: continua dali")
            end = self.brand(app, marcas={"var-003": "aqui"}, terminar=True)["room"]["conf"]
            self.assertEqual((end["n"], end["nao"], "desde" in end), (2, ["var-002"], False))
            self.assertRegex(end["fim"], r"^\d{4}-\d{2}-\d{2}T")
            self.assertEqual(self.brand(app, marcas={"var-002": "aqui"})["room"]["conf"], {**end, "n": 3, "nao": []}, "o Achei")
            # o backup leva a conferência, e o Restaurar traz de volta
            st, _, body = app.get("api/export.zip")
            with zipfile.ZipFile(io.BytesIO(body)) as z:
                d = json.loads(z.read("inventario.json"))
            self.assertEqual((st, next(x for x in d["rooms"] if x["id"] == "varanda")["conf"]), (200, {**end, "n": 3, "nao": []}))
            self.brand(app, de_novo=True, marcas={"var-001": "nao"})
            app.ok("POST", "api/import", {"data": d})
            self.assertEqual(self.conf(app), {**end, "n": 3, "nao": []})
        finally:
            app.stop()

    def test_o_que_mudou_de_lugar_foi_vendido_ou_apagado_sai_da_conta(self):
        app = self.fresh()
        end = self.brand(app, "sala", marcas={f"sal-00{n}": "nao" for n in range(1, 5)}, terminar=True, resto="aqui")["room"]["conf"]
        self.assertEqual((end["n"], end["nao"]), (8, ["sal-001", "sal-002", "sal-003", "sal-004"]))
        app.ok("PUT", "api/items/sal-001", {"room": "quarto"})
        app.ok("POST", "api/items/sal-002/sell", {"value": "50", "date": "2026-11-04"})
        app.ok("DELETE", "api/items/sal-003")
        from_here = {i["id"] for i in app.data()["items"] if i["room"] == "sala"}
        self.assertEqual([i for i in self.conf(app, "sala")["nao"] if i in from_here], ["sal-004"], "fica só o que ainda não achou")
        app.ok("POST", "api/sold/sal-002/restore")
        from_here = {i["id"] for i in app.data()["items"] if i["room"] == "sala"}
        self.assertEqual([i for i in self.conf(app, "sala")["nao"] if i in from_here], ["sal-002", "sal-004"], "o Desfazer traz o item, com a marca")

    def test_o_que_nao_da(self):
        app = self.fresh()
        rev = app.ok("GET", "api/rev")["rev"]
        for rid, body, status, msg in (
                ("nao-ha", {"marcas": {"var-001": "aqui"}}, 404, "Este cômodo não existe mais."),
                ("varanda", {"marcas": {"sal-001": "aqui"}}, 409, "Este item não está mais neste cômodo."),
                ("varanda", {"marcas": {"var-001": "talvez"}}, 409, "Marque os itens com Está aqui ou Não achei."),
                ("varanda", {"terminar": True}, 409, "Faltam 3 itens para conferir.")):
            with self.subTest(corpo=body):
                st, _, out = app.post(f"api/rooms/{rid}/conferir", body)
                self.assertEqual((st, out.get("error")), (status, msg))
        self.assertEqual((app.ok("GET", "api/rev")["rev"], self.conf(app)), (rev, None))


if __name__ == "__main__":
    unittest.main()
