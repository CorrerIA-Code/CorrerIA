"""O código do boleto: a linha digitável, o código de barras e o Pix copia e cola. Todos os códigos daqui são inventados e montados pelo próprio
teste, menos os exemplos numéricos do layout da Febraban."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))
from services import payment_code as B  # noqa: E402
from assistant import analysis  # noqa: E402
from shared import pix_payload  # noqa: E402


def of_bank(value=12345, factor="1692", free="1" * 5 + "2" * 10 + "3" * 10, bank="0019"):
    """O código de barras de um boleto inventado, com o dígito geral certo."""
    body = factor + f"{value:010d}" + free
    return bank + str(B._mod11(bank + body, True)) + body


def from_usage(value=8990, kind="6", free="0" * 4 + "7" * 25):
    body = f"{value:011d}" + free
    dv = B._mod10("83" + kind + body) if kind in "67" else B._mod11("83" + kind + body, False)
    return "83" + kind + str(dv) + body


def pix(value="230.00", name="ANA EXEMPLO"):
    def c(i, v):
        return f"{i}{len(v):02d}{v}"
    s = c("00", "01") + c("26", c("00", "br.gov.bcb.pix") + c("01", "ana@exemplo.com")) + c("52", "0000") + c("53", "986")
    s += (c("54", value) if value else "") + c("58", "BR") + c("59", name) + c("60", "SAO PAULO") + c("62", c("05", "***")) + "6304"
    return s + pix_payload.checksum(s)


class Boleto(unittest.TestCase):
    def refusal(self, text, reason):
        with self.assertRaises(B.WrongCode) as e:
            B.read(text)
        self.assertEqual(str(e.exception), reason, text)

    def test_os_exemplos_da_febraban(self):
        self.assertEqual(B._mod10("01230067896"), 3)
        self.assertEqual(B._mod11("01230067896", False), 0)
        forty = "0000215048200974123220154098290108605940"
        self.assertEqual(B._mod10("822" + forty), 1)
        self.assertEqual(B._mod11("822" + forty, False), 0)

    def test_o_boleto_do_banco_pela_camera_e_pela_linha(self):
        bars = of_bank()
        r = B.read(bars)
        self.assertEqual((r["tipo"], r["valor"], r["vence"], len(r["codigo"])), ("banco", 123.45, "2027-01-15", 47))
        row = r["codigo"]
        pretty = f"{row[:5]}.{row[5:10]} {row[10:15]}.{row[15:21]} {row[21:26]}.{row[26:32]} {row[32]} {row[33:]}"
        self.assertEqual(B.read(pretty), r)
        self.assertEqual(B.read(f"  {row}\n"), r)

    def test_o_vencimento_recomeca_em_1000(self):
        self.assertEqual(B.read(of_bank(factor="1000"))["vence"], "2025-02-22")
        self.assertIsNone(B.read(of_bank(factor="0000"))["vence"])
        self.assertIsNone(B.read(of_bank(value=0))["valor"])

    def test_a_conta_de_consumo(self):
        for kind, value in (("6", 89.9), ("8", 89.9), ("7", None), ("9", None)):
            bars = from_usage(kind=kind)
            r = B.read(bars)
            self.assertEqual((r["tipo"], r["valor"], r["vence"], len(r["codigo"])), ("consumo", value, None, 48), kind)
            row = r["codigo"]
            self.assertEqual(B.read(" ".join(f"{row[i:i + 11]}-{row[i + 11]}" for i in range(0, 48, 12))), r)
            wrong = row[:5] + str((int(row[5]) + 1) % 10) + row[6:]
            self.refusal(wrong, B.DOES_NOT_MATCH)
        bad = from_usage()
        self.refusal(bad[:3] + str((int(bad[3]) + 1) % 10) + bad[4:], B.DOES_NOT_MATCH)
        self.refusal(bad[:2] + "5" + bad[3:], B.DOES_NOT_MATCH)

    def test_o_pix(self):
        r = B.read(pix())
        self.assertEqual((r["tipo"], r["valor"], r["vence"], r["codigo"]), ("pix", 230, None, pix()))
        self.assertIsNone(B.read(pix(value=""))["valor"])
        self.assertIsNone(B.read(pix(value="0.00"))["valor"])
        self.assertIsNone(B.read(pix(value="abc"))["valor"])
        self.assertEqual(B.read(pix(name="JOSÉ"))["valor"], 230)
        self.refusal(pix()[:-3], B.INCOMPLETE)
        self.refusal(pix().replace("230.00", "930.00"), B.DOES_NOT_MATCH)
        # o nome contado em bytes: o valor, que vem antes, vale
        s = pix(name="JOSÉ")[:-4].replace("5904JOSÉ", "5905JOSÉ")
        self.assertEqual(B.read(s + pix_payload.checksum(s))["valor"], 230)
        for crooked in ("000201" + "26xx", "00020126", "0002015499123"):
            s = crooked + "6304"
            self.assertIsNone(B.read(s + pix_payload.checksum(s))["valor"])

    def test_um_numero_trocado_ou_faltando(self):
        row = B.read(of_bank())["codigo"]
        for i in (0, 12, 25, 32, 40):
            self.refusal(row[:i] + str((int(row[i]) + 1) % 10) + row[i + 1:], B.DOES_NOT_MATCH)
        self.refusal(row[:-1], B.INCOMPLETE)
        self.refusal(row + "1", B.INCOMPLETE)

    def test_o_que_nao_e_codigo(self):
        for t in ("", None, "   ", "pagar a luz", "123", "https://exemplo.com/" + "9" * 40, "9" * 800):
            self.refusal(t, B.IS_NOT)

    def test_o_que_conferir_antes_de_pagar(self):
        l = {"codigo": B.read(of_bank())["codigo"], "valor": 123.45, "data": "2027-01-15"}
        self.assertEqual(B.check(l), "")
        self.assertEqual(B.check({**l, "valor": 120}), "Confira antes de pagar: o código é de R$ 123,45.")
        self.assertEqual(B.check({**l, "data": "2027-01-10"}), "Confira antes de pagar: o código vence em 15/01/2027.")
        self.assertEqual(B.check({**l, "valor": 1, "data": ""}), "Confira antes de pagar: o código é de R$ 123,45 e vence em 15/01/2027.")
        # 16/01/2027 é sábado: a conta na sexta ou na segunda é a mesma
        sab = {**l, "codigo": B.read(of_bank(factor="1693"))["codigo"]}
        self.assertEqual([B.check({**sab, "data": x}) for x in ("2027-01-15", "2027-01-16", "2027-01-18")], ["", "", ""])
        self.assertTrue(B.check({**sab, "data": "2027-01-19"}))
        self.assertEqual(B.check({**l, "codigo": pix(value="")}), "O Pix não traz o valor. Confira no banco.")
        self.assertEqual(B.check({**l, "codigo": from_usage(kind="7")}), "O código não traz o valor. Confira no banco.")
        self.assertEqual(B.check({**l, "codigo": "123"}), B.IS_NOT)

    def test_o_que_vai_ao_cronologia_e_as_ias(self):
        import json
        from datetime import date
        from ai import tools_gerencia as tools
        from integrations import shared_data
        code_id = B.read(of_bank())["codigo"]
        base = {"tipo": "despesa", "valor": 123.45, "categoria": "", "conta": "", "cartao": False, "data": "2027-01-15", "pago": False}
        d = {"lancamentos": [{**base, "id": "a", "descricao": "Curso", "codigo": code_id}, {**base, "id": "b", "descricao": "Outra", "valor": 10, "codigo": code_id},
                             {**base, "id": "c", "descricao": "Paga", "codigo": code_id, "pago": True}, {**base, "id": "d", "descricao": "Sem"}],
             "recorrencias": [], "contas": [], "categorias": [], "bancos": [], "ajustes": {}}
        cs = {c["descricao"]: c for c in shared_data.list_items(d, date(2027, 1, 1), date(2027, 1, 31), date(2027, 1, 2))["contas"]}
        self.assertEqual({k: (c.get("codigo"), c.get("codigo_aviso")) for k, c in cs.items()},
                         {"Curso": (code_id, None), "Outra": (code_id, "Confira antes de pagar: o código é de R$ 123,45."), "Paga": (None, None), "Sem": (None, None)})
        r = analysis._bills_to_pay(d, {"de": "2027-01-01", "ate": "2027-01-31"}, date(2027, 1, 2))
        txt = r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)
        self.assertNotIn(code_id, txt)
        self.assertIn("Guardado: copie nas Contas a pagar", txt)
        self.assertIn("Confira antes de pagar: o código é de R$ 123,45.", txt)


if __name__ == "__main__":
    unittest.main()
