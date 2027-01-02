"""O Exportar e o Importar sem perder nada: a planilha com a linha nova, a data escrita de outro jeito, as compras de quem já está no Histórico, a loja
escolhida; e o Começar do zero, que dá para desfazer com as fotos. Casa inventada."""
import io
import json
import os
import re
import unittest
import zipfile

from page_functions import HAS_NODE, on_screen
from support import Scenario

SOAP, COFFEE = "Sabão Aurora", "Café Lume"


class Sheet(Scenario):
    def exported(self):
        self.config(lista=[{"produto": COFFEE, "compras": ["2026-10-01", "2026-10-15"]}, {"produto": SOAP, "compras": ["2026-09-09"]}])
        return self.S.export_data("xlsx")[0]

    def edited(self, change):
        """A planilha do Exportar depois de mexida no Excel."""
        out = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(self.exported())) as old, zipfile.ZipFile(out, "w") as new:
            for n in old.namelist():
                d = old.read(n)
                new.writestr(n, change(d.decode()) if n == "xl/worksheets/sheet1.xml" else d)
        return self.S.read_sheet_file(out.getvalue())

    def with_row(self, name, cell):
        """Uma linha nova no meio: as células vazias fecham em si mesmas, como o Excel grava."""
        row = f'<row r="9"><c r="A9" t="inlineStr"><is><t>{name}</t></is></c><c r="B9" s="1"/><c r="C9"/><c r="I9" s="3"/>{cell}</row>'
        return self.edited(lambda xml: re.sub(r"(</row>)", r"\1" + row, xml, count=1))

    def test_a_linha_nova_no_meio(self):
        cell = '<c r="J9" t="inlineStr"><is><t>05/12/2026, 9/1/2027</t></is></c>'
        found = self.with_row("Arroz Sol", cell)
        self.assertEqual({i["produto"]: i["compras"] for i in found["lista"]}, {"Arroz Sol": ["2026-12-05", "2027-01-09"], COFFEE: ["2026-10-01", "2026-10-15"], SOAP: ["2026-09-09"]})
        self.assertNotIn("datas_nao_lidas", found)

    def test_a_data_de_cada_jeito(self):
        for cell, days, unread in (('<c r="J9"><v>46361</v></c>', ["2026-12-05"], ""), ('<c r="J9" s="4"><v>46361.5</v></c>', ["2026-12-05"], ""),
                                   ('<c r="J9" t="inlineStr"><is><t>5/12/2026</t></is></c>', ["2026-12-05"], ""), ('<c r="J9" t="inlineStr"><is><t>2026-12-05</t></is></c>', ["2026-12-05"], ""),
                                   ('<c r="J9" t="inlineStr"><is><t>5/12/2026 e 31/02/2026</t></is></c>', ["2026-12-05"], "31/02/2026"), ('<c r="J9" t="inlineStr"><is><t>ontem</t></is></c>', [], "ontem"),
                                   ("", [], "")):
            found = self.with_row("Arroz Sol", cell)
            self.assertEqual(found["lista"][0]["compras"], days, cell)
            self.assertEqual([x["texto"] for x in found.get("datas_nao_lidas", [])], [unread] if unread else [], cell)


class Json(Scenario):
    def test_o_arquivo_leva_o_que_e_do_item(self):
        choice = {"rede": "sol", "q": 2, "q_base": 1, "obs": "Pacote 2 kg"}
        self.config(lista=[{"produto": SOAP, "qtd": 2, "escolha": choice, "levou": {"2026-10-01": {"n": 3}}, "compras": ["2026-10-01"], "foto": "0123456789abcdef"}],
                    comida=[{"nome": "Ana", "nao_pode": ["leite"], "evita": [], "outras": []}])
        d = json.loads(self.S.export_data("json")[0])
        self.assertEqual((d["lista"][0]["escolha"], d["lista"][0]["levou"], d["comida"][0]["nome"]), (choice, {"2026-10-01": {"n": 3}}, "Ana"))
        self.assertNotIn("foto", d["lista"][0], "a foto só vai no Backup")
        if HAS_NODE:
            run = f"(matters({json.dumps(d)}), [state.lista[0].escolha, state.lista[0].levou, state.lista[0].qtd, !!state.lista[0].desde, state.comida.length])"
            self.assertEqual(on_screen({"cfg": {}, "run": run})[0], [choice, {"2026-10-01": {"n": 3}}, 2, True, 1])


@unittest.skipUnless(HAS_NODE, "sem o Node")
class OnScreen(unittest.TestCase):
    def brings(self, cfg, datum):
        return on_screen({"cfg": cfg, "run": f"(matters({json.dumps(datum)}), {{lista: state.lista.map(function(i){{ return [i.produto, i.compras]; }}), historico: state.historico.map(function(i){{ return [i.produto, i.compras]; }})}})"})[0]

    def test_as_compras_de_quem_ja_esta_no_historico(self):
        here = {"historico": [{"produto": SOAP, "compras": ["2026-05-01"]}]}
        got = self.brings(here, {"historico": [{"produto": SOAP, "compras": ["2026-03-01", "2026-05-01", "2026-07-01"]}]})
        self.assertEqual(got, {"lista": [], "historico": [[SOAP, ["2026-03-01", "2026-05-01", "2026-07-01"]]]})

    def test_o_item_da_lista_sai_do_historico(self):
        """Num lugar só, com as compras do arquivo e as daqui."""
        got = self.brings({"historico": [{"produto": SOAP, "compras": ["2026-05-01"]}]}, {"lista": [{"produto": SOAP, "compras": ["2026-07-01"]}]})
        self.assertEqual(got, {"lista": [[SOAP, ["2026-05-01", "2026-07-01"]]], "historico": []})

    def test_o_que_esta_na_lista_ganha_as_do_historico_do_arquivo(self):
        got = self.brings({"lista": [{"produto": SOAP, "compras": ["2026-05-01"]}]}, {"historico": [{"produto": SOAP, "compras": ["2026-03-01"]}]})
        self.assertEqual(got, {"lista": [[SOAP, ["2026-03-01", "2026-05-01"]]], "historico": []})


class FromZero(Scenario):
    def test_as_fotos_voltam_com_a_versao(self):
        """O Começar do zero guarda uma versão: as fotos dos itens dela ficam até ela sair."""
        from services import purchase_photos
        S, fid, other = self.S, "0123456789abcdef", "fedcba9876543210"
        self.config(lista=[{"produto": SOAP, "foto": fid}])
        os.makedirs(S.ITEM_PHOTOS, exist_ok=True)
        for k in (fid, other):
            purchase_photos.writes(S.ITEM_PHOTOS, k, b"jpg")
        S.reset()
        self.assertEqual(S.load_config().get("lista"), None)
        self.assertEqual(S.photo_ids(), {fid})
        purchase_photos.clean(S.ITEM_PHOTOS, purchase_photos.used(S.load_config()) | S.photo_ids(), now=os.path.getmtime(S.ITEM_PHOTOS) + 10 ** 7)
        self.assertEqual(os.listdir(S.ITEM_PHOTOS), [fid + ".jpg"])
        S.restore_version(S.list_versions()[0]["nome"])
        self.assertEqual((S.load_config()["lista"][0]["foto"], purchase_photos.opens(S.ITEM_PHOTOS, fid)), (fid, b"jpg"))


if __name__ == "__main__":
    unittest.main()
