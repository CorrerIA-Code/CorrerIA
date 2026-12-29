"""IN-R03: o que falta preencher (Sem foto, Sem valor e Sem nota, o Falta dos Filtros da tela Itens), na ferramenta de buscar itens do CorrerIA. A
tela faz a mesma conta (o temNota e o faltaNo do app.js, conferidos no e2e_missing_items com os NOTAS daqui)."""
import json
import unittest

from _boot import UnitBase, server as S
from test_u_no_serial_numbers import Base as Nota1216

from ai import tools_inventaria as F
from assistant import definitions_inventaria as definitions  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

# (os detalhes do item, os nomes dos anexos, tem a nota?)
NOTAS = (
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


class Nota(UnitBase):
    def test_tem_nota(self):
        for detalhes, nomes, tem in NOTAS:
            it = {"details": detalhes, "anexos": [{"id": f"a{k}", "nome": n} for k, n in enumerate(nomes)]}
            self.assertIs(definitions.tem_nota(it), tem, (detalhes, nomes))
        self.assertFalse(definitions.tem_nota({}))
        self.assertTrue(definitions.tem_nota({"anexos": [{"id": "a"}, None]}), "um anexo sem nome também vale")

    def test_falta_no(self):
        inteiro = {"photos": ["a.jpg"], "value": 10, "details": "Nota fiscal de Loja Exemplo"}
        self.assertEqual(definitions.falta_no(inteiro), set())
        self.assertEqual(definitions.falta_no({**inteiro, "photos": []}), {"foto"})
        for v in (0, None, ""):
            self.assertEqual(definitions.falta_no({**inteiro, "value": v}), {"valor"}, v)
        self.assertEqual(definitions.falta_no({}), {"foto", "valor", "nota"})


class DaLeitura(Nota1216):
    def test_o_item_que_veio_da_leitura_de_uma_nota_tem_a_nota(self):
        r = self.pedir(S.r_nfce_salvar, {"emitente": "Loja Exemplo", "data": "20/12/2026", "modelo": "55", "room": "sala",
                                         "itens": [{"nome": "Luminária de mesa", "destino": "item", "valor": 90, "ean": "7891000100103"}]})
        self.assertEqual(definitions.falta_no(r["items"][0]), {"foto"})


class Buscar(UnitBase):
    def setUp(self):
        super().setUp()
        for it in self.store.data["items"]:  # a casa toda preenchida
            it.update(photos=["sala-1.jpg"], value=100, details="Nota fiscal de Loja Exemplo")
        self.foto, self.valor, self.nota, self.tudo = self.store.data["items"][:4]
        self.foto["photos"], self.valor["value"], self.nota["details"] = [], 0, ""
        self.tudo.update(photos=[], value=0, details="")

    def buscar(self, **a):
        return json.loads(F.chamar("buscar_itens", {"limite": 200, **a}, {"id": "person.ana", "nome": "Ana"}, "Claude"))

    def ids(self, **a):
        return sorted(x["id"] for x in self.buscar(**a)["itens"])

    def de(self, *its):
        return sorted(i["id"] for i in its)

    def test_cada_falta(self):
        self.assertEqual(self.ids(falta=["foto"]), self.de(self.foto, self.tudo))
        self.assertEqual(self.ids(falta=["valor"]), self.de(self.valor, self.tudo))
        self.assertEqual(self.ids(falta=["nota"]), self.de(self.nota, self.tudo))

    def test_com_mais_de_uma_quem_tem_qualquer_uma(self):
        self.assertEqual(self.ids(falta=["foto", "nota"]), self.de(self.foto, self.nota, self.tudo))
        r = self.buscar(falta=["foto", "valor", "nota"])
        self.assertEqual((r["encontrados"], sorted(x["id"] for x in r["itens"])), (4, self.de(self.foto, self.valor, self.nota, self.tudo)), "o total segue o filtro")

    def test_um_texto_solto_vazio_e_junto_dos_outros_filtros(self):
        self.assertEqual(self.ids(falta="foto"), self.ids(falta=["foto"]))
        for nada in (None, "", []):
            self.assertEqual(self.buscar(falta=nada)["encontrados"], len(self.store.data["items"]), nada)
        self.assertEqual(self.ids(falta=["foto", "valor"], valor_min=1), self.de(self.foto))

    def test_so_os_itens_da_casa(self):
        """Como na tela Itens: um bem e um consumível não entram."""
        self.store.settings["consumiveis"] = True
        bens, cons = self.store.create_room({"kind": "bens"}), self.store.create_room({"kind": "consumiveis"})
        self.store.create_items([{"room": bens["id"], "name": "Terreno na serra", "cat": "imoveis"}, {"room": cons["id"], "name": "Café em grãos"}], "Ana")
        self.assertEqual(self.ids(falta=["foto", "valor", "nota"]), self.de(self.foto, self.valor, self.nota, self.tudo))

    def test_um_pedido_ruim_diz_o_que_vale(self):
        for ruim in ("fotos", ["foto", "marca"], [1], {"foto": True}, True, 3):
            with self.assertRaises(values.ErroFerramenta) as cm:
                self.buscar(falta=ruim)
            self.assertEqual(str(cm.exception), "falta: foto, valor, nota (uma ou mais).", ruim)

    def test_com_os_itens_da_casa_desligados_o_campo_some(self):
        campos = lambda: next(f for f in definitions.lista(so_ligadas=True) if f["nome"] == "buscar_itens")["entrada"]["properties"]  # noqa: E731
        self.assertEqual(campos()["falta"]["items"]["enum"], ["foto", "valor", "nota"])
        self.store.settings["itens"] = False
        self.assertNotIn("falta", campos())
        with self.assertRaises(values.ErroFerramenta) as cm:
            self.buscar(falta=["foto"])
        self.assertEqual(str(cm.exception), definitions.DESLIGADO["areas"])


if __name__ == "__main__":
    unittest.main()
