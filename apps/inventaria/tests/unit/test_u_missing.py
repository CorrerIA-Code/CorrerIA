"""IN-R03: o que falta preencher (Sem foto, Sem valor e Sem nota, o Falta dos Filtros da tela Itens), na ferramenta de buscar itens do CorrerIA. A
tela faz a mesma conta (o has_note e o faltaNo do app.js, conferidos no e2e_missing_items com os NOTAS daqui)."""
import json
import unittest

from _boot import UnitBase, server as S
from test_u_no_serial_numbers import Base as Nota1216

from ai import tools_inventaria as F
from assistant import definitions_inventaria as definitions  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

# (os detalhes do item, os nomes dos anexos, tem a nota?)
NOTES = (
    ("", [], False),
    ("Madeira de demolição, 1,80 m", [], False),
    ("Nota fiscal · EAN 7891000100103 · Loja Exemplo", [], True),  # o que a leitura de uma nota escreve
    ("NF-e · EAN 7891000200308 · Loja Exemplo · 20/12/2026", [], True),  # e o que escrevia antes da 1.215.0
    ("Cupom fiscal · Mercado Exemplo", [], True),
    ("Nota Fiscal 123, na gaveta", [], True),
    ("NFCe 456", [], True),
    ("Comprado sem nota fiscal", [], False),
    ("Sem a nota fiscal", [], False),
    ("Sem cupom fiscal", [], False),
    ("sem NF-e", [], False),
    ("Sem nota", [], False),
    ("Notável peça de família", [], False),
    ("", ["Nota fiscal.pdf"], True),
    ("", ["nota-fiscal-tv.pdf"], True),
    ("", ["NF 1234.pdf"], True),
    ("", ["NFe35261100000000000191.pdf"], True),
    ("", ["nfce_mercado.jpg"], True),
    ("", ["DANFE.pdf"], True),
    ("", ["Cupom fiscal.jpg"], True),
    ("", ["Recibo da loja.pdf"], True),
    ("", ["Comprovante.png"], True),
    ("", ["Manual.pdf"], False),
    ("", ["Manual da TV.pdf", "Certificado de garantia.pdf"], False),
    ("", ["Garantia estendida.pdf"], False),
    ("", ["Etiqueta de energia.jpg"], False),
    ("", ["Nota e garantia.pdf"], True),  # os dois num arquivo só
    ("", ["Manual.pdf", "Fatura.pdf"], True),
    ("", ["IMG_2031.jpg"], True),  # o nome não diz o que é: vale como nota
    ("", ["scan0001.pdf"], True),
    ("Sem nota fiscal", ["Nota fiscal.pdf"], True),
)


class Note(UnitBase):
    def test_tem_nota(self):
        for details, names, has in NOTES:
            it = {"details": details, "anexos": [{"id": f"a{k}", "nome": n} for k, n in enumerate(names)]}
            self.assertIs(definitions.has_note(it), has, (details, names))
        self.assertFalse(definitions.has_note({}))
        self.assertTrue(definitions.has_note({"anexos": [{"id": "a"}, None]}), "um anexo sem nome também vale")

    def test_falta_no(self):
        integer = {"photos": ["a.jpg"], "value": 10, "details": "Nota fiscal de Loja Exemplo"}
        self.assertEqual(definitions.missing_in(integer), set())
        self.assertEqual(definitions.missing_in({**integer, "photos": []}), {"foto"})
        for v in (0, None, ""):
            self.assertEqual(definitions.missing_in({**integer, "value": v}), {"valor"}, v)
        self.assertEqual(definitions.missing_in({}), {"foto", "valor", "nota"})


class FromReading(Nota1216):
    def test_o_item_que_veio_da_leitura_de_uma_nota_tem_a_nota(self):
        r = self.ask_for(S.r_nfce_save, {"emitente": "Loja Exemplo", "data": "20/12/2026", "modelo": "55", "room": "sala",
                                         "itens": [{"nome": "Luminária de mesa", "destino": "item", "valor": 90, "ean": "7891000100103"}]})
        self.assertEqual(definitions.missing_in(r["items"][0]), {"foto"})


class Fetch(UnitBase):
    def setUp(self):
        super().setUp()
        for it in self.store.data["items"]:  # a casa toda preenchida
            it.update(photos=["sala-1.jpg"], value=100, details="Nota fiscal de Loja Exemplo")
        self.photo, self.value, self.note, self.everything = self.store.data["items"][:4]
        self.photo["photos"], self.value["value"], self.note["details"] = [], 0, ""
        self.everything.update(photos=[], value=0, details="")

    def fetch(self, **a):
        return json.loads(F.call_fn("buscar_itens", {"limite": 200, **a}, {"id": "person.ana", "nome": "Ana"}, "Claude"))

    def ids(self, **a):
        return sorted(x["id"] for x in self.fetch(**a)["itens"])

    def src(self, *its):
        return sorted(i["id"] for i in its)

    def test_cada_falta(self):
        self.assertEqual(self.ids(falta=["foto"]), self.src(self.photo, self.everything))
        self.assertEqual(self.ids(falta=["valor"]), self.src(self.value, self.everything))
        self.assertEqual(self.ids(falta=["nota"]), self.src(self.note, self.everything))

    def test_com_mais_de_uma_quem_tem_qualquer_uma(self):
        self.assertEqual(self.ids(falta=["foto", "nota"]), self.src(self.photo, self.note, self.everything))
        r = self.fetch(falta=["foto", "valor", "nota"])
        self.assertEqual((r["encontrados"], sorted(x["id"] for x in r["itens"])), (4, self.src(self.photo, self.value, self.note, self.everything)), "o total segue o filtro")

    def test_um_texto_solto_vazio_e_junto_dos_outros_filtros(self):
        self.assertEqual(self.ids(falta="foto"), self.ids(falta=["foto"]))
        for nothing_val in (None, "", []):
            self.assertEqual(self.fetch(falta=nothing_val)["encontrados"], len(self.store.data["items"]), nothing_val)
        self.assertEqual(self.ids(falta=["foto", "valor"], valor_min=1), self.src(self.photo))

    def test_so_os_itens_da_casa(self):
        """Como na tela Itens: um bem e um consumível não entram."""
        self.store.settings["consumiveis"] = True
        assets, cons = self.store.create_room({"kind": "bens"}), self.store.create_room({"kind": "consumiveis"})
        self.store.create_items([{"room": assets["id"], "name": "Terreno na serra", "cat": "imoveis"}, {"room": cons["id"], "name": "Café em grãos"}], "Ana")
        self.assertEqual(self.ids(falta=["foto", "valor", "nota"]), self.src(self.photo, self.value, self.note, self.everything))

    def test_um_pedido_ruim_diz_o_que_vale(self):
        for bad in ("fotos", ["foto", "marca"], [1], {"foto": True}, True, 3):
            with self.assertRaises(values.ToolError) as cm:
                self.fetch(falta=bad)
            self.assertEqual(str(cm.exception), "falta: foto, valor, nota (uma ou mais).", bad)

    def test_com_os_itens_da_casa_desligados_o_campo_some(self):
        fields = lambda: next(f for f in definitions.item_list(only_enabled=True) if f["nome"] == "buscar_itens")["entrada"]["properties"]  # noqa: E731
        self.assertEqual(fields()["falta"]["items"]["enum"], ["foto", "valor", "nota"])
        self.store.settings["itens"] = False
        self.assertNotIn("falta", fields())
        with self.assertRaises(values.ToolError) as cm:
            self.fetch(falta=["foto"])
        self.assertEqual(str(cm.exception), definitions.DISABLED["areas"])


if __name__ == "__main__":
    unittest.main()
