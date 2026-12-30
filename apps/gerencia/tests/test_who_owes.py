"""Quem pagou e quem deve (who_owes.py), o QR Code do Pix e as ferramentas do CorrerIA. Pessoas, contas e chaves inventadas."""
import json
import unittest
from datetime import date

from tests.base import import_server
S = import_server()
from services import who_owes as A  # noqa: E402
from services import payment_code  # noqa: E402
from shared import pix_payload  # noqa: E402
from ai import tools_gerencia as F  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

TODAY = date(2026, 11, 2)
BANKS = [{"id": "b-azul", "nome": "Banco Azul", "contas": [{"id": "k-ana", "pessoa": "Ana", "cartao": {"fecha": 25, "vence": 5}}, {"id": "k-beto", "pessoa": "Beto"}, {"id": "k-casa", "pessoa": ""}]}]


def expense(id, value, account="k-ana", data="2026-10-20", with_="Beto", how_much="metade", paid=True, **more):
    x = {k: more.pop(k) for k in ("pagou", "ok") if k in more}
    if "parte" in more:
        x["valor"] = more.pop("parte")
    return {"id": id, "tipo": "despesa", "descricao": id.capitalize(), "valor": value, "categoria": "c-lazer", "conta": account, "cartao": False, "data": data, "pago": paid,
            "racha": {"com": with_, "quanto": how_much, **x}, **more}


def recurring(id="r-net", value=100, since="2026-09", **more):
    return {"id": id, "tipo": "despesa", "descricao": "Internet", "valor": value, "dia": 10, "inicio": "2026-01", "fim": None, "categoria": "", "conta": "k-ana", "cartao": False,
            "racha": {"com": "Beto", "quanto": "metade", "desde": since}, **more}


def month(ym, rid="r-net", value=100, **more):
    return {"id": f"l-{ym}", "tipo": "despesa", "descricao": "Internet", "valor": value, "data": f"{ym}-10", "pago": True, "conta": "k-ana", "recorrencia": rid, "competencia": ym, **more}


def home(*entry_list, recurrings=(), split=True, **settings):
    d = S.empty()
    d.update(bancos=json.loads(json.dumps(BANKS)), lancamentos=[json.loads(json.dumps(x)) for x in entry_list], recorrencias=[json.loads(json.dumps(x)) for x in recurrings])
    d["ajustes"].update(dividir=split, **settings)
    return d


def short(d, today=TODAY):
    return [(p["deve"], p["recebe"], p["valor"], [i["id"] for i in p["itens"]]) for p in A.adjustments(d, today)]


class Accounts(unittest.TestCase):
    def test_um_desconta_o_que_o_outro_pagou(self):
        d = home(expense("jantar", 120), expense("luz", 200, "k-beto", "2026-10-25", with_="Ana"), expense("mercado", 300, data="2026-10-28"))
        self.assertEqual(short(d), [("Beto", "Ana", 110, ["mercado", "luz", "jantar"])])
        self.assertEqual([i["parte"] for i in A.adjustments(d, TODAY)[0]["itens"]], [150, -100, 60])
        d["lancamentos"][1]["valor"] = 900
        self.assertEqual(short(d)[0][:3], ("Ana", "Beto", 240))
        self.assertEqual([i["parte"] for i in A.adjustments(d, TODAY)[0]["itens"]], [-150, 450, -60])

    def test_quanto_e_de_quem_divide(self):
        for how_much, part, value, correct in (("metade", None, 10.01, 5), ("tudo", None, 80.5, 80.5), ("valor", 30, 100, 30), ("valor", 130, 100, 100), ("valor", -3, 100, 0)):
            self.assertEqual(A.part({"valor": value}, {"quanto": how_much, "valor": part}), correct)

    def test_quites(self):
        self.assertEqual(short(home(expense("jantar", 100), expense("luz", 100, "k-beto", with_="Ana")))[0][2], 0)

    def test_o_que_fica_de_fora(self):
        for x in (expense("a", 10, paid=False), expense("b", 10, data="2026-11-03"), expense("c", 10, ok="2026-10-30"), expense("d", 10, pulado=True), expense("e", 10, aporte=True),
                  expense("f", 10, ajuste=True), expense("g", 10, account="k-casa"), expense("h", 10, with_="ana"), expense("i", 10, with_=""), dict(expense("j", 10), tipo="receita"), dict(expense("k", 10), racha=None),
                  expense("l", 10, data="")):
            self.assertEqual(A.adjustments(home(x), TODAY), [], x["id"])
        self.assertEqual(short(home(expense("m", 10, paid=False, cartao=True))), [("Beto", "Ana", 5, ["m"])], "a compra no cartão vale no dia dela")
        self.assertEqual(short(home(expense("n", 10, account="k-casa", pagou="Carla"))), [("Beto", "Carla", 5, ["n"])], "a conta sem pessoa, com quem pagou escrito")

    def test_o_fixo_vale_do_mes_em_que_comecou(self):
        d = home(month("2026-08"), month("2026-09"), month("2026-10", racha=None), recurrings=[recurring()])
        self.assertEqual(short(d), [("Beto", "Ana", 50, ["l-2026-09"])])
        d["recorrencias"][0]["racha"]["desde"] = "2026-08"
        self.assertEqual(short(d)[0][2], 100)

    def test_o_fixo_no_cartao_nao_precisa_ser_lancado(self):
        d = home(month("2026-09", cartao=True), recurrings=[recurring(cartao=True)])
        self.assertEqual(short(d), [("Beto", "Ana", 100, ["v:r-net:2026-10", "l-2026-09"])])

    def test_um_par_de_cada_vez(self):
        self.assertEqual(short(home(expense("a", 10), expense("b", 90, with_="Carla"), expense("c", 30, "k-beto", with_="Carla"))),
                         [("Carla", "Ana", 45, ["b"]), ("Carla", "Beto", 15, ["c"]), ("Beto", "Ana", 5, ["a"])])


class Pix(unittest.TestCase):
    def test_as_chaves(self):
        for text, correct in (("(51) 99999-1234", ("+5551999991234", "celular")), ("51999991234", ("+5551999991234", "celular")), ("+55 51 99999-1234", ("+5551999991234", "celular")),
                             ("529.982.247-25", ("52998224725", "CPF")), ("11.222.333/0001-81", ("11222333000181", "CNPJ")), (" Ana@Exemplo.com ", ("ana@exemplo.com", "e-mail")),
                             ("123E4567-e89b-12d3-a456-426614174000", ("123e4567-e89b-12d3-a456-426614174000", "chave aleatória")), ("", ("", "")), ("Ana", ("", "")), ("529.982.247-24", ("", "")), ("a#b", ("", ""))):
            self.assertEqual(A.pix_key(text), correct, text)
        self.assertEqual(A.written_key("+5551999991234", "celular"), "(51) 99999-1234")

    def test_o_codigo_que_o_banco_le(self):
        r = A.charge("ana@exemplo.com", "Ana Conceição", 230.5)
        read_data = payment_code.read(r["codigo"])
        self.assertEqual((read_data["tipo"], read_data["valor"]), ("pix", 230.5))
        fields = pix_payload.fields(r["codigo"])
        self.assertEqual((fields["59"], fields["60"], fields["58"], fields["53"]), ("Ana Conceicao", "BRASIL", "BR", "986"))
        self.assertEqual(pix_payload.fields(fields["26"]), {"00": "br.gov.bcb.pix", "01": "ana@exemplo.com"})
        self.assertRegex(r["desenho"], r"^(M\d+ \d+h\d+v1h-\d+z)+$")
        self.assertEqual(pix_payload.fields(A.pix_code("x@y.com", "Ç" * 3 + "é, José da Silva Santos Oliveira", 1))["59"], "CCCe Jose da Silva Santos")
        self.assertEqual(pix_payload.fields(A.pix_code("x@y.com", "🙂", 1))["59"], "PIX")

    def test_o_que_nao_da(self):
        for key, value in (("Ana", 10), ("ana@exemplo.com", 0), ("ana@exemplo.com", "x"), ("ana@exemplo.com", 1e9)):
            with self.assertRaises(ValueError):
                A.charge(key, "Ana", value)

    def test_a_rota(self):
        from tests.base import Server
        s = Server()
        self.addCleanup(s.stop)
        st, _, r = s.post("/api/pix", {"chave": "ana@exemplo.com", "nome": "Ana", "valor": 60})
        self.assertEqual((st, r["tipo"], r["codigo"][:6]), (200, "e-mail", "000201"))
        st, _, r = s.post("/api/pix", {"chave": "ana", "nome": "Ana", "valor": 60})
        self.assertEqual((st, r["erro"]), (400, "Essa chave não parece uma chave Pix. Confira os números, o e-mail ou a chave aleatória."))

    def test_os_ajustes(self):
        aj = {"dividir": "sim", "pix": {"Ana": "51999991234", "Beto": "não é", "": "ana@exemplo.com", "Carla": 3}}
        A.clean_settings(aj)
        self.assertEqual(aj, {"dividir": False, "pix": {"Ana": "(51) 99999-1234"}})
        aj = {"dividir": True, "pix": []}
        A.clean_settings(aj)
        self.assertEqual(aj, {"dividir": True, "pix": {}})


class Tools(unittest.TestCase):
    def asks(self, name, d, **a):
        return F.call_fn(name, a, d, TODAY)

    def test_ler_e_acertar(self):
        d = home(expense("jantar", 120), month("2026-09", cartao=True), recurrings=[recurring(cartao=True)], pix={"Ana": "ana@exemplo.com"})
        t, changed = self.asks("acerto", d)
        self.assertFalse(changed)
        self.assertNotIn("exemplo.com", t, "a chave Pix não sai do app")
        r = json.loads(t)["acertos"][0]
        self.assertEqual((r["deve"], r["recebe"], r["valor"], r["quantos_gastos"]), ("Beto", "Ana", 160, 3))
        self.assertIn("Acertado: Beto e Ana, R$ 160,00 de 3 gastos.", self.asks("acertar", d, quem_deve="ana", quem_recebe="BETO")[0].replace("\u00a0", " "))
        self.assertEqual(json.loads(self.asks("acerto", d)[0]), {"acertos": [], "aviso": "Ninguém deve nada."})
        self.assertEqual([x["racha"]["ok"] for x in d["lancamentos"]], ["2026-11-02"] * 3, "o mês do fixo no cartão passou a estar lançado")
        self.assertEqual(d["lancamentos"][-1]["competencia"], "2026-10")
        with self.assertRaises(definitions.ToolError):
            self.asks("acertar", d, quem_deve="Beto", quem_recebe="Ana")

    def test_dividir_ao_lancar(self):
        d = home()
        self.asks("lancar", d, tipo="despesa", descricao="Jantar", valor=90, conta="k-ana", pago=True, data="2026-11-01", dividir_com="Beto")
        self.assertEqual(d["lancamentos"][0]["racha"], {"com": "Beto", "quanto": "metade"})
        self.asks("lancar", d, tipo="despesa", descricao="Sofá", valor=100, valor_total=1000, parcelas=3, conta="k-ana", cartao=True, dividir_com="Beto", parte_de_quem_divide="400", quem_pagou="Ana")
        self.assertEqual([x["racha"] for x in d["lancamentos"][1:]], [{"com": "Beto", "quanto": "valor", "valor": v} for v in (133.33, 133.33, 133.34)])
        for a in ({"dividir_com": "Ana"}, {"dividir_com": "Beto", "conta": ""}, {"quem_pagou": "Ana"}, {"dividir_com": "Beto", "parte_de_quem_divide": "500"}):
            with self.assertRaises(definitions.ToolError):
                self.asks("lancar", d, **{"tipo": "despesa", "descricao": "X", "valor": 90, "conta": "k-ana", **a})
        with self.assertRaises(definitions.ToolError):
            self.asks("lancar", d, tipo="receita", descricao="X", valor=90, dividir_com="Beto")
        self.assertEqual(len(d["lancamentos"]), 4, "o que não vale não muda nada")
        with self.assertRaisesRegex(definitions.ToolError, "desligado"):
            self.asks("lancar", home(split=False), tipo="despesa", descricao="X", valor=90, conta="k-ana", dividir_com="Beto")

    def test_editar_um_mes_do_fixo_e_o_fixo(self):
        d = home(month("2026-10"), recurrings=[recurring()])
        self.asks("editar_lancamento", d, id="l-2026-10", parte_de_quem_divide="tudo")
        self.assertEqual(d["lancamentos"][0]["racha"], {"com": "Beto", "quanto": "tudo"})
        self.asks("editar_lancamento", d, id="l-2026-10", dividir_com="")
        self.assertIsNone(d["lancamentos"][0]["racha"])
        self.assertIn("divisão", self.asks("editar_fixo", d, id="r-net", parte_de_quem_divide="20", quem_pagou="Carla")[0])
        self.assertEqual(d["recorrencias"][0]["racha"], {"com": "Beto", "quanto": "valor", "valor": 20, "pagou": "Carla", "desde": "2026-09"})
        self.asks("editar_fixo", d, id="r-net", dividir_com="")
        self.assertNotIn("racha", d["recorrencias"][0])
        self.asks("novo_fixo", d, tipo="despesa", descricao="Gás", valor=80, data="2026-11-15", conta="k-beto", dividir_com="Ana")
        self.assertEqual(d["recorrencias"][-1]["racha"], {"com": "Ana", "quanto": "metade", "desde": "2026-11"})

    def test_desligado(self):
        self.assertIn("desligado", self.asks("acerto", home(expense("a", 10), split=False))[0])


if __name__ == "__main__":
    unittest.main()
