"""Quem pagou e quem deve (who_owes.py), o QR Code do Pix e as ferramentas do CorrerIA. Pessoas, contas e chaves inventadas."""
import json
import unittest
from datetime import date

from tests.base import importar_servidor
S = importar_servidor()
from services import who_owes as A  # noqa: E402
from services import payment_code  # noqa: E402
from ai import tools_gerencia as F  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

HOJE = date(2026, 11, 2)
BANCOS = [{"id": "b-azul", "nome": "Banco Azul", "contas": [{"id": "k-ana", "pessoa": "Ana", "cartao": {"fecha": 25, "vence": 5}}, {"id": "k-beto", "pessoa": "Beto"}, {"id": "k-casa", "pessoa": ""}]}]


def gasto(id, valor, conta="k-ana", data="2026-10-20", com="Beto", quanto="metade", pago=True, **mais):
    x = {k: mais.pop(k) for k in ("pagou", "ok") if k in mais}
    if "parte" in mais:
        x["valor"] = mais.pop("parte")
    return {"id": id, "tipo": "despesa", "descricao": id.capitalize(), "valor": valor, "categoria": "c-lazer", "conta": conta, "cartao": False, "data": data, "pago": pago,
            "racha": {"com": com, "quanto": quanto, **x}, **mais}


def fixo(id="r-net", valor=100, desde="2026-09", **mais):
    return {"id": id, "tipo": "despesa", "descricao": "Internet", "valor": valor, "dia": 10, "inicio": "2026-01", "fim": None, "categoria": "", "conta": "k-ana", "cartao": False,
            "racha": {"com": "Beto", "quanto": "metade", "desde": desde}, **mais}


def mes(ym, rid="r-net", valor=100, **mais):
    return {"id": f"l-{ym}", "tipo": "despesa", "descricao": "Internet", "valor": valor, "data": f"{ym}-10", "pago": True, "conta": "k-ana", "recorrencia": rid, "competencia": ym, **mais}


def casa(*lancs, fixos=(), dividir=True, **ajustes):
    d = S.vazio()
    d.update(bancos=json.loads(json.dumps(BANCOS)), lancamentos=[json.loads(json.dumps(x)) for x in lancs], recorrencias=[json.loads(json.dumps(x)) for x in fixos])
    d["ajustes"].update(dividir=dividir, **ajustes)
    return d


def curto(d, hoje=HOJE):
    return [(p["deve"], p["recebe"], p["valor"], [i["id"] for i in p["itens"]]) for p in A.acertos(d, hoje)]


class Contas(unittest.TestCase):
    def test_um_desconta_o_que_o_outro_pagou(self):
        d = casa(gasto("jantar", 120), gasto("luz", 200, "k-beto", "2026-10-25", com="Ana"), gasto("mercado", 300, data="2026-10-28"))
        self.assertEqual(curto(d), [("Beto", "Ana", 110, ["mercado", "luz", "jantar"])])
        self.assertEqual([i["parte"] for i in A.acertos(d, HOJE)[0]["itens"]], [150, -100, 60])
        d["lancamentos"][1]["valor"] = 900
        self.assertEqual(curto(d)[0][:3], ("Ana", "Beto", 240))
        self.assertEqual([i["parte"] for i in A.acertos(d, HOJE)[0]["itens"]], [-150, 450, -60])

    def test_quanto_e_de_quem_divide(self):
        for quanto, parte, valor, certo in (("metade", None, 10.01, 5), ("tudo", None, 80.5, 80.5), ("valor", 30, 100, 30), ("valor", 130, 100, 100), ("valor", -3, 100, 0)):
            self.assertEqual(A.parte({"valor": valor}, {"quanto": quanto, "valor": parte}), certo)

    def test_quites(self):
        self.assertEqual(curto(casa(gasto("jantar", 100), gasto("luz", 100, "k-beto", com="Ana")))[0][2], 0)

    def test_o_que_fica_de_fora(self):
        for x in (gasto("a", 10, pago=False), gasto("b", 10, data="2026-11-03"), gasto("c", 10, ok="2026-10-30"), gasto("d", 10, pulado=True), gasto("e", 10, aporte=True),
                  gasto("f", 10, ajuste=True), gasto("g", 10, conta="k-casa"), gasto("h", 10, com="ana"), gasto("i", 10, com=""), dict(gasto("j", 10), tipo="receita"), dict(gasto("k", 10), racha=None),
                  gasto("l", 10, data="")):
            self.assertEqual(A.acertos(casa(x), HOJE), [], x["id"])
        self.assertEqual(curto(casa(gasto("m", 10, pago=False, cartao=True))), [("Beto", "Ana", 5, ["m"])], "a compra no cartão vale no dia dela")
        self.assertEqual(curto(casa(gasto("n", 10, conta="k-casa", pagou="Carla"))), [("Beto", "Carla", 5, ["n"])], "a conta sem pessoa, com quem pagou escrito")

    def test_o_fixo_vale_do_mes_em_que_comecou(self):
        d = casa(mes("2026-08"), mes("2026-09"), mes("2026-10", racha=None), fixos=[fixo()])
        self.assertEqual(curto(d), [("Beto", "Ana", 50, ["l-2026-09"])])
        d["recorrencias"][0]["racha"]["desde"] = "2026-08"
        self.assertEqual(curto(d)[0][2], 100)

    def test_o_fixo_no_cartao_nao_precisa_ser_lancado(self):
        d = casa(mes("2026-09", cartao=True), fixos=[fixo(cartao=True)])
        self.assertEqual(curto(d), [("Beto", "Ana", 100, ["v:r-net:2026-10", "l-2026-09"])])

    def test_um_par_de_cada_vez(self):
        self.assertEqual(curto(casa(gasto("a", 10), gasto("b", 90, com="Carla"), gasto("c", 30, "k-beto", com="Carla"))),
                         [("Carla", "Ana", 45, ["b"]), ("Carla", "Beto", 15, ["c"]), ("Beto", "Ana", 5, ["a"])])


class Pix(unittest.TestCase):
    def test_as_chaves(self):
        for texto, certo in (("(51) 99999-1234", ("+5551999991234", "celular")), ("51999991234", ("+5551999991234", "celular")), ("+55 51 99999-1234", ("+5551999991234", "celular")),
                             ("529.982.247-25", ("52998224725", "CPF")), ("11.222.333/0001-81", ("11222333000181", "CNPJ")), (" Ana@Exemplo.com ", ("ana@exemplo.com", "e-mail")),
                             ("123E4567-e89b-12d3-a456-426614174000", ("123e4567-e89b-12d3-a456-426614174000", "chave aleatória")), ("", ("", "")), ("Ana", ("", "")), ("529.982.247-24", ("", "")), ("a#b", ("", ""))):
            self.assertEqual(A.chave_pix(texto), certo, texto)
        self.assertEqual(A.chave_escrita("+5551999991234", "celular"), "(51) 99999-1234")

    def test_o_codigo_que_o_banco_le(self):
        r = A.cobrar("ana@exemplo.com", "Ana Conceição", 230.5)
        lido = payment_code.ler(r["codigo"])
        self.assertEqual((lido["tipo"], lido["valor"]), ("pix", 230.5))
        campos = payment_code._tlv(r["codigo"])
        self.assertEqual((campos["59"], campos["60"], campos["58"], campos["53"]), ("Ana Conceicao", "BRASIL", "BR", "986"))
        self.assertEqual(payment_code._tlv(campos["26"]), {"00": "br.gov.bcb.pix", "01": "ana@exemplo.com"})
        self.assertRegex(r["desenho"], r"^(M\d+ \d+h\d+v1h-\d+z)+$")
        self.assertEqual(payment_code._tlv(A.codigo_pix("x@y.com", "Ç" * 3 + "é, José da Silva Santos Oliveira", 1))["59"], "CCCe Jose da Silva Santos")
        self.assertEqual(payment_code._tlv(A.codigo_pix("x@y.com", "🙂", 1))["59"], "PIX")

    def test_o_que_nao_da(self):
        for chave, valor in (("Ana", 10), ("ana@exemplo.com", 0), ("ana@exemplo.com", "x"), ("ana@exemplo.com", 1e9)):
            with self.assertRaises(ValueError):
                A.cobrar(chave, "Ana", valor)

    def test_a_rota(self):
        from tests.base import Servidor
        s = Servidor()
        self.addCleanup(s.parar)
        st, _, r = s.post("/api/pix", {"chave": "ana@exemplo.com", "nome": "Ana", "valor": 60})
        self.assertEqual((st, r["tipo"], r["codigo"][:6]), (200, "e-mail", "000201"))
        st, _, r = s.post("/api/pix", {"chave": "ana", "nome": "Ana", "valor": 60})
        self.assertEqual((st, r["erro"]), (400, "Essa chave não parece uma chave Pix. Confira os números, o e-mail ou a chave aleatória."))

    def test_os_ajustes(self):
        aj = {"dividir": "sim", "pix": {"Ana": "51999991234", "Beto": "não é", "": "ana@exemplo.com", "Carla": 3}}
        A.limpar_ajustes(aj)
        self.assertEqual(aj, {"dividir": False, "pix": {"Ana": "(51) 99999-1234"}})
        aj = {"dividir": True, "pix": []}
        A.limpar_ajustes(aj)
        self.assertEqual(aj, {"dividir": True, "pix": {}})


class Ferramentas(unittest.TestCase):
    def pede(self, nome, d, **a):
        return F.chamar(nome, a, d, HOJE)

    def test_ler_e_acertar(self):
        d = casa(gasto("jantar", 120), mes("2026-09", cartao=True), fixos=[fixo(cartao=True)], pix={"Ana": "ana@exemplo.com"})
        t, mudou = self.pede("acerto", d)
        self.assertFalse(mudou)
        self.assertNotIn("exemplo.com", t, "a chave Pix não sai do app")
        r = json.loads(t)["acertos"][0]
        self.assertEqual((r["deve"], r["recebe"], r["valor"], r["quantos_gastos"]), ("Beto", "Ana", 160, 3))
        self.assertIn("Acertado: Beto e Ana, R$ 160,00 de 3 gastos.", self.pede("acertar", d, quem_deve="ana", quem_recebe="BETO")[0].replace("\u00a0", " "))
        self.assertEqual(json.loads(self.pede("acerto", d)[0]), {"acertos": [], "aviso": "Ninguém deve nada."})
        self.assertEqual([x["racha"]["ok"] for x in d["lancamentos"]], ["2026-11-02"] * 3, "o mês do fixo no cartão passou a estar lançado")
        self.assertEqual(d["lancamentos"][-1]["competencia"], "2026-10")
        with self.assertRaises(definitions.ErroFerramenta):
            self.pede("acertar", d, quem_deve="Beto", quem_recebe="Ana")

    def test_dividir_ao_lancar(self):
        d = casa()
        self.pede("lancar", d, tipo="despesa", descricao="Jantar", valor=90, conta="k-ana", pago=True, data="2026-11-01", dividir_com="Beto")
        self.assertEqual(d["lancamentos"][0]["racha"], {"com": "Beto", "quanto": "metade"})
        self.pede("lancar", d, tipo="despesa", descricao="Sofá", valor=100, valor_total=1000, parcelas=3, conta="k-ana", cartao=True, dividir_com="Beto", parte_de_quem_divide="400", quem_pagou="Ana")
        self.assertEqual([x["racha"] for x in d["lancamentos"][1:]], [{"com": "Beto", "quanto": "valor", "valor": v} for v in (133.33, 133.33, 133.34)])
        for a in ({"dividir_com": "Ana"}, {"dividir_com": "Beto", "conta": ""}, {"quem_pagou": "Ana"}, {"dividir_com": "Beto", "parte_de_quem_divide": "500"}):
            with self.assertRaises(definitions.ErroFerramenta):
                self.pede("lancar", d, **{"tipo": "despesa", "descricao": "X", "valor": 90, "conta": "k-ana", **a})
        with self.assertRaises(definitions.ErroFerramenta):
            self.pede("lancar", d, tipo="receita", descricao="X", valor=90, dividir_com="Beto")
        self.assertEqual(len(d["lancamentos"]), 4, "o que não vale não muda nada")
        with self.assertRaisesRegex(definitions.ErroFerramenta, "desligado"):
            self.pede("lancar", casa(dividir=False), tipo="despesa", descricao="X", valor=90, conta="k-ana", dividir_com="Beto")

    def test_editar_um_mes_do_fixo_e_o_fixo(self):
        d = casa(mes("2026-10"), fixos=[fixo()])
        self.pede("editar_lancamento", d, id="l-2026-10", parte_de_quem_divide="tudo")
        self.assertEqual(d["lancamentos"][0]["racha"], {"com": "Beto", "quanto": "tudo"})
        self.pede("editar_lancamento", d, id="l-2026-10", dividir_com="")
        self.assertIsNone(d["lancamentos"][0]["racha"])
        self.assertIn("divisão", self.pede("editar_fixo", d, id="r-net", parte_de_quem_divide="20", quem_pagou="Carla")[0])
        self.assertEqual(d["recorrencias"][0]["racha"], {"com": "Beto", "quanto": "valor", "valor": 20, "pagou": "Carla", "desde": "2026-09"})
        self.pede("editar_fixo", d, id="r-net", dividir_com="")
        self.assertNotIn("racha", d["recorrencias"][0])
        self.pede("novo_fixo", d, tipo="despesa", descricao="Gás", valor=80, data="2026-11-15", conta="k-beto", dividir_com="Ana")
        self.assertEqual(d["recorrencias"][-1]["racha"], {"com": "Ana", "quanto": "metade", "desde": "2026-11"})

    def test_desligado(self):
        self.assertIn("desligado", self.pede("acerto", casa(gasto("a", 10), dividir=False))[0])


if __name__ == "__main__":
    unittest.main()
